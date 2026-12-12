"""Alias-aware Ref resolution, generic over the six entity types.

A Ref is a Slug (`s-…`), an id, or an Alias. An entity's Aliases are its `refs` minus `s-{seo.slug}`.
Services resolve their path segments with `EntityKind.resolve`, which raises `AliasHit` when a Ref is an Alias.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Generic, NamedTuple, TypeVar, cast, overload

from beanie import PydanticObjectId
from pydantic import BaseModel

from src.core.fields import projection_model
from src.core.utils import parse_ref
from src.models.base import BaseAppDocument, canonical_ref_of, slug_ref
from src.models.bundles import BundleModel
from src.models.categories import CategoryModel
from src.models.locations import LocationModel
from src.models.products import ProductModel
from src.models.stores import StoreModel
from src.models.variants import VariantModel

# Mongo filter on the parent ref fields, e.g. `{"store_id": …, "product_id": …}` for variants
type ScopeFilter = dict[str, PydanticObjectId | None]

# Covariant, so `EntityKind[ProductModel]` is an `AnyKind`. Declared explicitly: on Python 3.13 dataclasses get a
# `__replace__` taking the fields, from which PEP 695 variance inference would make them invariant.
D = TypeVar("D", bound=BaseAppDocument, covariant=True)  # the kind's documents
P = TypeVar("P", bound=BaseAppDocument, covariant=True)  # its parent kind's documents


@dataclass(frozen=True)
class Match[T: BaseModel]:
    doc: T  # the whole document, or a projection of it (see `EntityKind.find_ref`)
    via_alias: bool  # matched through an Alias, not as the live id or Slug
    doc_id: PydanticObjectId
    canonical_ref: str

    @classmethod
    def of(cls, doc: T, via_alias: bool) -> "Match[T]":
        doc_id, slug = _identity(doc)
        return cls(doc, via_alias, doc_id, canonical_ref_of(slug, doc_id))


# A free function: it reads both whole documents and dynamic projection models, which have no class of ours.
def _identity(doc: BaseModel) -> tuple[PydanticObjectId, str | None]:
    """Return the `_id` and Slug of a fetched entity, whole or projected (`seo` is then a raw dict or None)."""
    if isinstance(doc, BaseAppDocument):
        return cast(PydanticObjectId, doc.id), doc.slug  # a stored document has its id
    values = dict(doc)
    seo = values["seo"]
    slug = seo.get("slug") if isinstance(seo, dict) else None
    # a projection model always has `id` (from `_id`) and `seo`: `find_ref` adds `seo` to what it fetches
    return cast(PydanticObjectId, values["id"]), slug if isinstance(slug, str) else None


class Swap(NamedTuple):
    kind: "AnyKind"
    ref: str  # the Canonical ref that replaces the Alias in the path


class Resolved(NamedTuple, Generic[P, D]):
    """A path resolved with its parent: the parent entity and this kind's entity."""

    parent: P
    doc: D


class AliasHit(Exception):  # noqa: N818
    """A Ref in the path is an Alias. Raised once the whole path is resolved, so it covers every Alias segment."""

    def __init__(self, swaps: list[Swap], target_id: PydanticObjectId):
        super().__init__(swaps)
        self.swaps = swaps  # each Alias segment's kind and its Canonical ref
        self.target_id = target_id  # the entity the last Alias segment resolved to


@dataclass(frozen=True)
class EntityKind(Generic[D]):
    """An entity type with no parent (stores): its model, whose documents are `D`, inferred from `model`."""

    name: str
    singular: str
    model: type[D]
    ref_field: str | None = None  # the field children use to point at this kind

    @property
    def chain(self) -> "list[AnyKind]":
        """The kinds a full path names, outermost first: stores, then products, then variants."""
        return [self]

    @overload
    async def find_ref(self, ref: str, scope: ScopeFilter) -> Match[D] | None: ...

    @overload
    async def find_ref(self, ref: str, scope: ScopeFilter, fetch: frozenset[str]) -> Match[BaseModel] | None: ...

    async def find_ref(
        self, ref: str, scope: ScopeFilter, fetch: frozenset[str] | None = None
    ) -> Match[D] | Match[BaseModel] | None:
        """Find a live entity by any Ref within `scope`: live id or Slug first, then Aliases.

        With `fetch`, the match holds a projection of those top-level fields (plus `_id` and `seo`, which tell a
        Slug from an Alias) instead of the whole document.
        """
        base = {**scope, "deleted_at": None}
        try:
            clause = parse_ref(ref)
        except ValueError:
            return None
        projection = None if fetch is None else projection_model(self.model, fetch | {"seo"})
        docs: Sequence[BaseModel]
        if "_id" in clause:
            # one round-trip: the live id, or an entity holding it as an Alias; the live id wins
            oid = clause["_id"]
            query = self.model.find({**base, "$or": [{"_id": oid}, {"refs": str(oid)}]}, projection_model=projection)
            docs = await query.limit(2).to_list()
            live = next((d for d in docs if _identity(d)[0] == oid), None)
            if live is not None:
                return Match.of(live, via_alias=False)
            return Match.of(docs[0], via_alias=True) if docs else None
        doc = await self.model.find_one({**base, **clause}, projection_model=projection)
        if doc is None:
            return None
        # `refs` also holds Aliases, so a `s-` Ref is live only if it is the entity's own Slug
        return Match.of(doc, via_alias=slug_ref(_identity(doc)[1] or "") != ref)

    @overload
    async def resolve(self, *segments: str) -> D | None: ...

    @overload
    async def resolve(self, *segments: str, fetch: frozenset[str]) -> BaseModel | None: ...

    async def resolve(self, *segments: str, fetch: frozenset[str] | None = None) -> D | BaseModel | None:
        """Resolve a full path (one segment per kind in `chain`) to this kind's entity.

        Each segment is looked up within the entities resolved before it. Returns None if a segment names
        nothing. Once the whole path is resolved, raises `AliasHit` if any segment went through an Alias.
        List and create routes, which name only the parents, call `resolve` on the parent kind.

        With `fetch` (top-level field names, e.g. from `FieldSelection.fetch_names`), the last segment's
        lookup fetches just those fields, as a projection model, so a sparse read costs no extra query. The
        parent segments are always resolved whole.
        """
        docs = await _resolve_chain(self.chain, segments, fetch)
        # without `fetch` the chain ends with this kind, whose model is `type[D]`
        return None if docs is None else docs[-1]

    async def resolve_scope(self, *parent_segments: str) -> ScopeFilter | None:
        """Resolve the parent segments as `resolve` does, into the Mongo filter confining this kind to them."""
        ancestors = self.chain[:-1]
        docs = await _resolve_chain(ancestors, parent_segments)
        # no `fetch`, so every resolved document is whole
        return None if docs is None else _scope(ancestors, cast(list[BaseAppDocument], docs))


@dataclass(frozen=True, kw_only=True)
class ChildKind(EntityKind[D], Generic[D, P]):
    """An entity type scoped by a parent kind, whose documents are `P`, inferred from `parent`."""

    parent: EntityKind[P]

    @property
    def chain(self) -> "list[AnyKind]":
        return [*self.parent.chain, self]

    async def resolve_with_parent(self, *segments: str) -> Resolved[P, D] | None:
        """`resolve`, also returning the parent entity, for writes that touch it too."""
        docs = await _resolve_chain(self.chain, segments)
        # the chain ends with the parent kind (model `type[P]`), then this kind (model `type[D]`)
        return None if docs is None else Resolved(cast(P, docs[-2]), cast(D, docs[-1]))


type AnyKind = EntityKind[BaseAppDocument]


def _scope(ancestors: list[AnyKind], docs: list[BaseAppDocument]) -> ScopeFilter:
    """Mongo filter on the ref fields of the ancestor documents resolved so far, outermost first."""
    scope: ScopeFilter = {}
    for kind, doc in zip(ancestors, docs, strict=True):
        if kind.ref_field is None:
            raise ValueError(f"{kind.name} is a parent kind but has no ref_field")
        scope[kind.ref_field] = doc.id
    return scope


async def _resolve_chain(
    chain: list[AnyKind], segments: tuple[str, ...], fetch: frozenset[str] | None = None
) -> list[BaseModel] | None:
    """Resolve one segment per kind of `chain`, left to right; see `EntityKind.resolve`.

    Returns the whole document of every segment but the last, which is a projection when `fetch` is given.
    """
    if len(segments) != len(chain):
        raise ValueError(f"expected {len(chain)} path segments, got {len(segments)}")
    if not chain:  # the scope of a kind with no parent
        return []
    parents = chain[:-1]
    docs: list[BaseAppDocument] = []
    swaps: list[Swap] = []
    target_id: PydanticObjectId | None = None
    for kind, segment in zip(parents, segments, strict=False):
        match = await kind.find_ref(segment, _scope(chain[: len(docs)], docs))
        if match is None:
            return None
        docs.append(match.doc)
        if match.via_alias:
            swaps.append(Swap(kind, match.canonical_ref))
            target_id = match.doc_id
    last_kind, last_segment = chain[-1], segments[-1]
    scope = _scope(parents, docs)
    last = (
        await last_kind.find_ref(last_segment, scope)
        if fetch is None
        else await last_kind.find_ref(last_segment, scope, fetch)
    )
    if last is None:
        return None
    if last.via_alias:
        swaps.append(Swap(last_kind, last.canonical_ref))
        target_id = last.doc_id
    if swaps and target_id is not None:
        raise AliasHit(swaps, target_id)
    return [*docs, last.doc]


STORES = EntityKind("stores", "store", StoreModel, ref_field="store_id")
CATEGORIES = ChildKind("categories", "category", CategoryModel, parent=STORES)
LOCATIONS = ChildKind("locations", "location", LocationModel, parent=STORES)
PRODUCTS = ChildKind("products", "product", ProductModel, parent=STORES, ref_field="product_id")
VARIANTS = ChildKind("variants", "variant", VariantModel, parent=PRODUCTS)
BUNDLES = ChildKind("bundles", "bundle", BundleModel, parent=STORES)

KINDS: dict[str, AnyKind] = {kind.name: kind for kind in (STORES, CATEGORIES, LOCATIONS, PRODUCTS, VARIANTS, BUNDLES)}
