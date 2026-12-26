import asyncio
import base64
import os
import re
import shlex
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from itertools import accumulate
from pathlib import Path
from typing import Any, Awaitable, Callable, Generic, NoReturn, Protocol, TypeVar, overload

from beanie import Document, PydanticObjectId
from beanie.odm.queries.find import FindMany
from bson.errors import InvalidId
from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from src.core.sorting import (
    DEFAULT_SORT,
    SortSpec,
    decode_sort_cursor,
    encode_sort_cursor,
    keyset_filter,
    valid_segment,
)
from src.core.types import PaginatedResponse
from src.models.base import SLUG_PREFIX

DocT = TypeVar("DocT", bound=Document)
T = TypeVar("T")


def split_path(path: str) -> list[str]:
    """Return cumulative hierarchical paths for the given path.

    The input string is converted to a :class:`pathlib.Path`, and its
    components are combined left-to-right to produce a list of
    progressively longer paths.

    For example:

    - For a path: ``"/electronics/laptops"`` ->
      ``["/", "/electronics", "/electronics/laptops"]``.

    Args:
        path (str): The input path string.

    Returns:
        list[str]: A list of cumulative paths as strings.

    """
    _path = Path(path)
    return list(
        accumulate(
            _path.parts,
            lambda x, y: os.path.join(x, y),
        )
    )


def parse_ref(ref: str) -> dict[str, str | PydanticObjectId]:
    """Resolve a path-param ref to a Mongo filter clause.

    A value with the `SLUG_PREFIX` is looked up in the document's `refs` array (which holds `s-{slug}`);
    anything else is parsed as an ObjectId. A 24-hex-char ObjectId can never start with that prefix, so the
    two forms are unambiguous.
    """
    if ref.startswith(SLUG_PREFIX):
        return {"refs": ref}
    try:
        return {"_id": PydanticObjectId(ref)}
    except InvalidId:
        raise ValueError(f"Invalid reference: {ref}") from None


def raise_for_duplicate_key(exc: DuplicateKeyError) -> NoReturn:
    key_pattern = (exc.details or {}).get("keyPattern", {})
    if "refs" in key_pattern:  # `refs` is internal: a slug (or alias) already held by another entity
        detail = "Slug is already in use as a slug or alias of another entity"
        raise HTTPException(status_code=409, detail=detail) from exc
    fields = ", ".join(key_pattern.keys()) or "unknown field"
    raise HTTPException(status_code=409, detail=f"Duplicate value for: {fields}") from exc


def encode_cursor(object_id: PydanticObjectId) -> str:
    return base64.urlsafe_b64encode(str(object_id).encode()).decode()


def decode_cursor(cursor: str) -> PydanticObjectId:
    try:
        decoded = base64.urlsafe_b64decode(cursor.encode()).decode()
        return PydanticObjectId(decoded)
    except Exception as ex:
        raise HTTPException(status_code=400, detail="Invalid cursor") from ex


class _Identified(Protocol):
    @property
    def id(self) -> PydanticObjectId | None: ...


RowT = TypeVar("RowT", bound=_Identified)


@dataclass(frozen=True)
class KeysetPage(Generic[RowT]):
    """One page of rows in `sort` order, before they are turned into response items."""

    rows: list[RowT]
    sort: SortSpec
    total: int
    has_next: bool
    has_prev: bool

    def respond(self, items: list[T]) -> PaginatedResponse[T]:
        """Return the response holding `items`, what `rows` became; cursors still come from `rows`."""
        start_cursor = None
        end_cursor = None
        if self.rows and self.rows[0].id is not None:
            start_cursor = encode_sort_cursor(self.sort, self.rows[0])
        if self.rows and self.rows[-1].id is not None:
            end_cursor = encode_sort_cursor(self.sort, self.rows[-1])

        # Parametrize on the items' actual runtime type (all items share one, since they are built
        # uniformly) rather than returning a bare, unparametrized PaginatedResponse. Handlers whose response_model
        # is a union of PaginatedResponse[X] | PaginatedResponse[PartialX] rely on this: an unparametrized instance
        # isn't an exact match for either union member, so FastAPI falls back to structurally coercing `items` into
        # whichever member validates first — which can silently be the wrong one whenever the fields a partial
        # response omitted happen to be optional on the full model too, defeating `fields` for that response.
        item_type: type[Any] = type(items[0]) if items else object
        return PaginatedResponse[item_type](  # type: ignore[valid-type]
            items=items,
            start_cursor=start_cursor,
            end_cursor=end_cursor,
            has_next=self.has_next,
            has_prev=self.has_prev,
            total=self.total,
        )


async def keyset_page(
    fetch: Callable[[dict[str, Any] | None, bool, int], Awaitable[list[RowT]]],
    count: Callable[[], Awaitable[int]],
    after: str | None,
    before: str | None,
    limit: int,
    sort: SortSpec,
) -> KeysetPage[RowT]:
    """Fetch the page of rows after or before a cursor, whatever produces the rows.

    Args:
        fetch: `(keyset, reverse, limit)`: up to `limit` rows matching the `keyset` condition (None: all), in
            `sort` order, or the opposite order if `reverse`.
        count: Number of rows across all pages.
        after: Cursor to page forward from; wins over `before`.
        before: Cursor to page backward from.
        limit: Page size.
        sort: Order of the rows; they must expose every sort path, since cursors are built from them.

    """
    cursor = after if after is not None else before
    backward = after is None and before is not None

    keyset = None
    if cursor is not None:
        values, cursor_id = decode_sort_cursor(cursor, sort)
        keyset = keyset_filter(sort, values, cursor_id, forward=not backward)

    total, rows = await asyncio.gather(count(), fetch(keyset, backward, limit + 1))
    has_more = len(rows) > limit
    rows = rows[:limit]
    if backward:
        rows.reverse()

    return KeysetPage(
        rows=rows,
        sort=sort,
        total=total,
        has_next=True if backward else has_more,
        has_prev=has_more if backward else after is not None,
    )


@overload
async def paginate(
    query: FindMany[DocT],
    after: str | None,
    before: str | None,
    limit: int,
    transform: Callable[[DocT], T],
    sort: SortSpec = ...,
) -> PaginatedResponse[T]: ...


@overload
async def paginate(
    query: FindMany[DocT],
    after: str | None,
    before: str | None,
    limit: int,
    transform: None = None,
    sort: SortSpec = ...,
) -> PaginatedResponse[DocT]: ...


async def paginate(
    query: FindMany[DocT],
    after: str | None,
    before: str | None,
    limit: int,
    transform: Callable[[DocT], T] | None = None,
    sort: SortSpec = DEFAULT_SORT,
) -> PaginatedResponse[Any]:
    """Keyset-paginate `query` in `sort` order (default: `_id` ascending).

    Docs must expose every sort field as an attribute, since cursors are built from the first/last doc.
    """
    count_query = query.document_model.find(query.get_filter_query())

    async def fetch(keyset: dict[str, Any] | None, reverse: bool, fetch_limit: int) -> list[DocT]:
        found = query if keyset is None else query.find(keyset)
        return await found.sort(*sort.sort_args(reverse)).limit(fetch_limit).to_list()

    page = await keyset_page(fetch, count_query.count, after, before, limit, sort)
    return page.respond([transform(doc) for doc in page.rows] if transform is not None else page.rows)


def _parse_attr_value(raw: str) -> bool | int | float | str:
    lower = raw.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        pass
    return raw


_ATTR_RANGE_OPS = {">=": "$gte", "<=": "$lte", ">": "$gt", "<": "$lt"}


def _parse_range_value(raw: str, entry: str) -> int | float | datetime | str:
    """Parse the value of a range attribute filter: number, ISO 8601 date/datetime (UTC if naive), else string."""
    if not raw or raw.lower() in ("true", "false"):
        raise HTTPException(status_code=400, detail=f"Invalid attribute filter '{entry}'")
    for number_type in (int, float):
        try:
            return number_type(raw)
        except ValueError:
            pass
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        return raw
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _split_attr_entry(entry: str) -> tuple[str, str]:
    """Split a 'key:value' attribute filter entry, rejecting (400) a key that is unsafe in a Mongo path."""
    key, _, raw_value = entry.partition(":")
    if not valid_segment(key):
        raise HTTPException(status_code=400, detail=f"Invalid attribute filter '{entry}'")
    return key, raw_value


def build_attribute_filter(attrs: list[str]) -> dict:
    """Build a MongoDB filter dict from a list of 'key:value' attribute filter strings.

    Same key with multiple values → OR via $in.
    Different keys → AND (implicit MongoDB dict merge).
    A value prefixed with '>=', '<=', '>' or '<' (e.g. 'weight:>=200') is a range condition on a number or an
    ISO 8601 date/datetime; range conditions on the same key merge with each other and with any equality values.
    A value prefixed with '!' (e.g. 'color:!red') excludes that value: one → $ne, several on the same key → $nin.
    Exclusions also match documents lacking the attribute, and merge with equality and range conditions.
    Entries without a colon are silently ignored. Keys can't be empty or contain '.', '$' or NUL (400).
    """
    grouped: dict[str, list] = {}
    excluded: dict[str, list] = {}
    ranges: dict[str, dict] = {}
    for entry in attrs:
        if ":" not in entry:
            continue
        key, raw_value = _split_attr_entry(entry)
        if raw_value.startswith("!"):
            if len(raw_value) == 1:
                raise HTTPException(status_code=400, detail=f"Invalid attribute filter '{entry}'")
            excluded.setdefault(key, []).append(_parse_attr_value(raw_value[1:]))
            continue
        op = next((op for op in _ATTR_RANGE_OPS if raw_value.startswith(op)), None)
        if op is None:
            grouped.setdefault(key, []).append(_parse_attr_value(raw_value))
        else:
            ranges.setdefault(key, {})[_ATTR_RANGE_OPS[op]] = _parse_range_value(raw_value[len(op) :], entry)

    result: dict = {}
    for key, values in grouped.items():
        result[f"attributes.{key}.value"] = values[0] if len(values) == 1 else {"$in": values}
    for key, values in excluded.items():
        ranges.setdefault(key, {}).update({"$ne": values[0]} if len(values) == 1 else {"$nin": values})
    for key, conditions in ranges.items():
        mongo_key = f"attributes.{key}.value"
        if mongo_key in result:
            equality = result[mongo_key]
            conditions = {**(equality if isinstance(equality, dict) else {"$eq": equality}), **conditions}
        result[mongo_key] = conditions
    return result


_OBJECT_ID_RE = re.compile(r"[0-9a-fA-F]{24}")

# Aggregation-expression building blocks for the unscoped case, where location keys are not known up front.
_PRICED_LOCATIONS = {
    "$filter": {
        "input": {"$objectToArray": {"$ifNull": ["$location_price", {}]}},
        "as": "lp",
        "cond": {"$gt": [{"$size": {"$objectToArray": {"$ifNull": ["$$lp.v", {}]}}}, 0]},
    }
}
_OUT_OF_STOCK_LOCATIONS = {
    "$map": {
        "input": {
            "$filter": {
                "input": {"$objectToArray": {"$ifNull": ["$attributes.locations_availability.values", {}]}},
                "as": "av",
                "cond": {"$eq": ["$$av.v", "out_of_stock"]},
            }
        },
        "as": "out",
        "in": "$$out.k",
    }
}


def _parse_availability(value: str) -> tuple[str | None, bool]:
    """Parse an ``availability`` query value into ``(location_id, want_in_stock)``.

    Accepted: 'in_stock', 'out_of_stock', 'loc:<id>' (same as in stock), 'loc:<id>:in_stock',
    'loc:<id>:out_of_stock'. Anything else raises a 422.
    """
    if value in ("in_stock", "out_of_stock"):
        return None, value == "in_stock"

    scope, _, rest = value.partition(":")
    loc_id, _, state = rest.partition(":")
    if scope != "loc" or state not in ("", "in_stock", "out_of_stock") or not _OBJECT_ID_RE.fullmatch(loc_id):
        raise HTTPException(status_code=422, detail=f"Invalid availability filter: '{value}'")
    return loc_id.lower(), state != "out_of_stock"


def _build_priced_filter(location_id: str | None) -> dict:
    """Variant filter: has a price (an offer) at the location, or at any location when ``location_id`` is None."""
    if location_id is not None:
        return {f"location_price.{location_id}": {"$exists": True, "$ne": {}}}
    return {"$expr": {"$gt": [{"$size": _PRICED_LOCATIONS}, 0]}}


def _build_in_stock_filter(location_id: str | None) -> dict:
    """Variant filter: in stock at the location (or at any priced location when ``location_id`` is None).

    A variant is in stock at a priced location unless ``locations_availability`` explicitly says 'out_of_stock'
    for it. ``$ne`` also matches a missing attribute or a missing key, so nothing needs backfilling, and
    availability entries for locations without a price never count.
    """
    if location_id is not None:
        return {
            **_build_priced_filter(location_id),
            f"attributes.locations_availability.values.{location_id}": {"$ne": "out_of_stock"},
        }
    in_stock_at_loc = {"$not": [{"$in": ["$$loc.k", _OUT_OF_STOCK_LOCATIONS]}]}
    return {"$expr": {"$anyElementTrue": [{"$map": {"input": _PRICED_LOCATIONS, "as": "loc", "in": in_stock_at_loc}}]}}


def build_availability_filter(value: str | None) -> dict:
    """Build a MongoDB variant filter dict from an availability query value.

    Values: 'in_stock', 'out_of_stock', 'loc:<id>' (same as in stock), 'loc:<id>:in_stock',
    'loc:<id>:out_of_stock'. None means no filter; anything else raises a 422.
    Out of stock means the variant has an offer (at the location, or anywhere) but is not in stock there.
    """
    if value is None:
        return {}
    location_id, in_stock = _parse_availability(value)
    if in_stock:
        return _build_in_stock_filter(location_id)
    return {"$and": [_build_priced_filter(location_id), {"$nor": [_build_in_stock_filter(location_id)]}]}


_PRICE_OPS = (">=", "<=")


def _split_price_op(token: str) -> tuple[str, str | None, Decimal | None]:
    """Split a '<key><op><value>' token into (key, op, value), or (token, None, None) if no op is present."""
    for op in _PRICE_OPS:
        if op in token:
            key, _, raw_value = token.partition(op)
            try:
                return key, op, Decimal(raw_value)
            except InvalidOperation as ex:
                raise HTTPException(status_code=400, detail=f"Invalid price value in '{token}'") from ex
    return token, None, None


def split_price(price: str | None) -> list[str]:
    """Split the raw `price` query param into tokens, rejecting unbalanced quotes with a 400."""
    if not price:
        return []
    try:
        return shlex.split(price)
    except ValueError as ex:
        raise HTTPException(status_code=400, detail=f"Invalid price filter '{price}'") from ex


def build_price_search_filter(tokens: list[str]) -> dict:
    """Build a MongoDB filter dict from a list of price search tokens.

    Tokens:
    - '<key>>=<value>' / '<key><=<value>': top-level price.<key>.value range.
    - 'loc:<id>': variant priced at that location (any key).
    - 'loc:<id>:<key>': that key present for the location.
    - 'loc:<id>:<key>>=<value>' / '<=': ranged location price.
    - 'region:<code>[:<key>[<op><value>]]': same as 'loc:', scoped to region_price.

    A bare key with no operator is a no-op. >= and <= tokens targeting the same path merge
    into one $gte/$lte condition. Keys and ids can't be empty or contain '.', '$' or NUL (400); only an empty
    'loc:'/'region:' id is a no-op.
    """
    existence: dict[str, dict] = {}
    conditions: dict[str, dict] = {}

    for token in tokens:
        scope, sep, rest = token.partition(":")
        if sep and scope in ("loc", "region"):
            prefix = "location_price" if scope == "loc" else "region_price"
            scope_id, _, remainder = rest.partition(":")
            if not scope_id:
                continue
            if not valid_segment(scope_id):
                raise HTTPException(status_code=400, detail=f"Invalid price filter '{token}'")
            if not remainder:
                existence[f"{prefix}.{scope_id}"] = {"$exists": True, "$ne": {}}
                continue
            key, op, value = _split_price_op(remainder)
            if not valid_segment(key):
                raise HTTPException(status_code=400, detail=f"Invalid price filter '{token}'")
            if op is None:
                existence[f"{prefix}.{scope_id}.{key}"] = {"$exists": True}
                continue
            path = f"{prefix}.{scope_id}.{key}.value"
        else:
            key, op, value = _split_price_op(token)
            if op is None:
                continue
            if not valid_segment(key):
                raise HTTPException(status_code=400, detail=f"Invalid price filter '{token}'")
            path = f"price.{key}.value"

        conditions.setdefault(path, {})["$gte" if op == ">=" else "$lte"] = value

    return {**existence, **conditions}
