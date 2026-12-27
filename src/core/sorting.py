import base64
import re
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from beanie import PydanticObjectId
from bson import Binary, Decimal128, ObjectId, json_util
from bson.binary import UUID_SUBTYPE
from fastapi import HTTPException
from pydantic import AnyUrl

MAX_SORT_KEYS = 3

_LEGACY_CURSOR = re.compile(r"^[0-9a-f]{24}$")

# Cursor values go straight into Mongo conditions, so anything that could act as an operator (dicts, regexes,
# code, ...) must never be accepted from a client-supplied cursor. Matched by exact type: `bson.Code` is a `str`
# subclass and would slip through an `isinstance` check.
_CURSOR_SCALARS = frozenset({type(None), bool, int, float, str, datetime, Decimal128, ObjectId, Binary})

# Dynamic sort keys address a value inside a store-defined map: `<kind>:<segment>[:<segment>]`. Each maps to the
# document's top-level map field and how many `:`-separated segments follow the kind. The sorted value is the
# entry's `value` (so range/list/map entries, which have none, count as missing).
DYNAMIC_KINDS: dict[str, tuple[str, int]] = {
    "attr": ("attributes", 1),
    "price": ("price", 1),
    "region_price": ("region_price", 2),
    "loc_price": ("location_price", 2),
}

# Old spellings, rewritten while parsing. A resource accepts one only if it lists it among its dynamic kinds.
DEPRECATED_KINDS = {"region": "region_price", "loc": "loc_price"}

# Every dynamic map but the attributes holds prices
_PRICE_ROOTS = frozenset(root for kind, (root, _) in DYNAMIC_KINDS.items() if kind != "attr")


@dataclass(frozen=True)
class SortKey:
    """One sort column: a document field (or a path into a dynamic map) and its direction.

    `field` is the name as the client wrote it (`name`, `attr:weight`); `path` is the Mongo path it resolves to.
    `nullable` columns (dynamic keys) may be missing/null on some documents; Mongo orders those lowest, i.e.
    first ascending and last descending.
    """

    field: str
    descending: bool = False
    path: str = ""
    nullable: bool = False

    def __post_init__(self) -> None:
        if not self.path:
            object.__setattr__(self, "path", self.field)

    @property
    def root(self) -> str:
        """Top-level document field the value lives in; this is what must be fetched under a projection."""
        return self.path.split(".", 1)[0]

    @property
    def is_price(self) -> bool:
        """Whether this key sorts by a price map."""
        return self.root in _PRICE_ROOTS

    @property
    def entry_path(self) -> str:
        """For a dynamic key, the path of the map entry holding the sorted value."""
        return self.path.rsplit(".", 1)[0]

    def __str__(self) -> str:
        return f"-{self.field}" if self.descending else self.field


@dataclass(frozen=True)
class SortSpec:
    """Parsed `sort` param. An empty spec means the default order: `_id` ascending.

    `_id` is always the implicit last column so the order is total, which is what makes keyset cursors
    stable when sort values tie. It follows the direction of the last explicit key.
    """

    keys: tuple[SortKey, ...] = ()

    @property
    def signature(self) -> str:
        return ",".join(str(key) for key in self.keys)

    @property
    def fields(self) -> tuple[str, ...]:
        """Top-level document fields needed to read every sort value."""
        return tuple(dict.fromkeys(key.root for key in self.keys))

    @property
    def id_descending(self) -> bool:
        return self.keys[-1].descending if self.keys else False

    @property
    def columns(self) -> list[tuple[str, bool, bool]]:
        """`(mongo path, descending, nullable)` for every column, ending with the `_id` tie-breaker."""
        return [*((key.path, key.descending, key.nullable) for key in self.keys), ("_id", self.id_descending, False)]

    def sort_args(self, reverse: bool = False) -> list[str]:
        """Beanie `.sort(...)` arguments; `reverse` flips every direction (used for `before` paging)."""
        return [("+" if descending == reverse else "-") + path for path, descending, _ in self.columns]

    def sort_document(self, reverse: bool = False) -> dict[str, int]:
        """`sort_args` as an aggregation `$sort` document."""
        return {path: 1 if descending == reverse else -1 for path, descending, _ in self.columns}

    def price_key(self) -> SortKey | None:
        """Return the first key sorting by a price map, if any."""
        return next((key for key in self.keys if key.is_price), None)

    def require_lone_price_key(self) -> None:
        """Check the rule of resources that take prices from their variants: a price key sorts alone.

        Raises:
            HTTPException: 422 if a price-map key is combined with any other key.

        """
        key = self.price_key()
        if key is not None and len(self.keys) > 1:
            raise _invalid(f"`{key.field}` must be the only `sort` field")


DEFAULT_SORT = SortSpec()


def parse_sort(raw: str | None, allowed: tuple[str, ...], dynamic: tuple[str, ...] = ()) -> SortSpec:
    """Parse a comma-separated `sort` param, e.g. `-created_at,attr:weight`.

    Args:
        raw: The raw query value.
        allowed: Static, top-level fields the resource can be sorted by.
        dynamic: Dynamic key kinds (see `DYNAMIC_KINDS`) the resource supports, e.g. `("attr", "price")`.

    Raises:
        HTTPException: 422 on empty, unknown, malformed or duplicate fields, or more than `MAX_SORT_KEYS` keys.

    """
    if raw is None:
        return SortSpec()

    keys: list[SortKey] = []
    for token in (part.strip() for part in raw.split(",")):
        descending = token.startswith("-")
        field = token[1:] if descending else token
        if not field:
            raise _invalid("Empty field name in `sort`")
        if field.partition(":")[0] in dynamic:
            field = _current_spelling(field)
        key = SortKey(field, descending) if field in allowed else _parse_dynamic(field, descending, dynamic)
        if key is None:
            raise _invalid(f"Unknown sort field: {field!r}. Allowed: {describe_sort(allowed, dynamic)}")
        if any(existing.field == key.field for existing in keys):
            raise _invalid(f"Duplicate sort field: {field!r}")
        keys.append(key)

    if len(keys) > MAX_SORT_KEYS:
        raise _invalid(f"`sort` accepts at most {MAX_SORT_KEYS} fields")
    return SortSpec(tuple(keys))


def describe_sort(allowed: tuple[str, ...], dynamic: tuple[str, ...] = ()) -> str:
    """Human-readable list of the accepted sort fields, for error messages and the OpenAPI description."""
    forms = {
        "attr": "attr:<key>",
        "price": "price:<key>",
        "region_price": "region_price:<code>:<key>",
        "loc_price": "loc_price:<id>:<key>",
    }
    return ", ".join([*allowed, *(forms[kind] for kind in dynamic if kind not in DEPRECATED_KINDS)])


def _current_spelling(token: str) -> str:
    """Rewrite a deprecated kind in one `sort` token (`-loc:<id>:<key>` -> `-loc_price:<id>:<key>`)."""
    sign = "-" if token.startswith("-") else ""
    kind, colon, rest = token.removeprefix(sign).partition(":")
    return sign + DEPRECATED_KINDS.get(kind, kind) + colon + rest


def _parse_dynamic(field: str, descending: bool, dynamic: tuple[str, ...]) -> SortKey | None:
    kind, _, rest = field.partition(":")
    if kind not in dynamic or kind not in DYNAMIC_KINDS:
        return None
    root, count = DYNAMIC_KINDS[kind]
    segments = rest.split(":", count - 1)
    if len(segments) != count or not all(valid_segment(segment) for segment in segments):
        raise _invalid(f"Malformed sort field: {field!r}. Expected {describe_sort((), (kind,))}")
    # Never a real location id or country code, so taken literally it would silently match nothing
    if "*" in segments[:-1]:
        raise _invalid(f"Wildcards are not supported in `sort`: {field!r}. Expected {describe_sort((), (kind,))}")
    return SortKey(field, descending, path=".".join([root, *segments, "value"]), nullable=True)


def valid_segment(segment: str) -> bool:
    """Whether `segment` is safe as one part of a Mongo field path: non-empty, no '.', '$' or NUL."""
    return bool(segment) and not any(char in segment for char in ".$\x00")


def keyset_filter(spec: SortSpec, values: list[Any], cursor_id: PydanticObjectId, forward: bool) -> dict[str, Any]:
    """Mongo condition selecting documents strictly after (`forward`) or before the cursor in `spec` order."""
    columns = spec.columns
    cursor_values = [*values, cursor_id]
    branches: list[dict[str, Any]] = []
    for i, (path, descending, nullable) in enumerate(columns):
        beyond = _beyond(path, cursor_values[i], greater=descending != forward, nullable=nullable)
        if beyond is None:
            continue
        branch: dict[str, Any] = {columns[j][0]: cursor_values[j] for j in range(i)}
        branch.update(beyond)
        branches.append(branch)
    return branches[0] if len(branches) == 1 else {"$or": branches}


def _beyond(path: str, value: Any, greater: bool, nullable: bool) -> dict[str, Any] | None:
    """Condition for a column's value being strictly past `value`; None when nothing can be.

    Null and missing are treated alike and ordered lowest, matching Mongo's own sort. Mongo's range operators
    only match values of the same BSON type as the bound, so null needs explicit handling.
    """
    if not nullable:
        return {path: {"$gt" if greater else "$lt": value}}
    if greater:
        return {path: {"$ne": None}} if value is None else {path: {"$gt": value}}
    if value is None:
        return None
    return {"$or": [{path: {"$lt": value}}, {path: None}]}


def extract_sort_value(doc: Any, path: str) -> Any:
    """Read the value at a (possibly dotted) Mongo path from a model instance, a projection or a plain dict."""
    current = doc
    for segment in path.split("."):
        if current is None:
            return None
        if isinstance(current, dict):
            # Map keys are typed (e.g. ObjectId location ids) on full models, but the path segment is a string.
            current = (
                current[segment]
                if segment in current
                else next((v for k, v in current.items() if str(k) == segment), None)
            )
        else:
            current = getattr(current, segment, None)
    return _to_bson(current)


def _to_bson(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return Decimal128(value)
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime.combine(value, time.min)
    if isinstance(value, UUID):
        return Binary.from_uuid(value)
    if isinstance(value, AnyUrl):
        return str(value)
    return value


def _is_cursor_scalar(value: Any) -> bool:
    # Binary is allowed only as a UUID (subtype 4, what Beanie stores); other subtypes are rejected.
    if type(value) not in _CURSOR_SCALARS:
        return False
    return value.subtype == UUID_SUBTYPE if type(value) is Binary else True


def encode_sort_cursor(spec: SortSpec, doc: Any) -> str:
    """Cursor for `doc`: the bare `_id` for the default order, else sort values + `_id` as extended JSON."""
    if not spec.keys:
        return base64.urlsafe_b64encode(str(doc.id).encode()).decode()
    payload = {
        "s": spec.signature,
        "v": [extract_sort_value(doc, key.path) for key in spec.keys],
        "id": doc.id,
    }
    return base64.urlsafe_b64encode(json_util.dumps(payload).encode()).decode()


def decode_sort_cursor(cursor: str, spec: SortSpec) -> tuple[list[Any], PydanticObjectId]:
    """Return `(sort values, _id)` from a cursor issued for the same `spec`.

    Raises:
        HTTPException: 400 if the cursor is malformed, holds a non-scalar value or was issued for a different `sort`.

    """
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        if _LEGACY_CURSOR.match(decoded):
            signature, values, cursor_id = "", [], PydanticObjectId(decoded)
        else:
            payload = json_util.loads(decoded)
            if not isinstance(payload, dict) or not isinstance(payload["v"], list):
                raise ValueError("cursor payload must be an object with a list of values")
            if not all(_is_cursor_scalar(v) for v in payload["v"]):
                raise ValueError("cursor values must be scalars")
            signature, values, cursor_id = payload["s"], payload["v"], PydanticObjectId(payload["id"])
            signature = ",".join(_current_spelling(token) for token in signature.split(","))
    except Exception as ex:
        raise HTTPException(status_code=400, detail="Invalid cursor") from ex

    if signature != spec.signature or len(values) != len(spec.keys):
        raise HTTPException(status_code=400, detail="Cursor does not match the requested sort")
    return values, cursor_id


def _invalid(detail: str) -> HTTPException:
    return HTTPException(status_code=422, detail=detail)
