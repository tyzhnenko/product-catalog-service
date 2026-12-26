from collections.abc import Callable
from dataclasses import dataclass, field

from fastapi import Query

from src.core.sorting import DEPRECATED_KINDS, SortSpec, describe_sort, parse_sort
from src.settings import load_settings

_settings = load_settings()


@dataclass
class PaginationParams:
    after: str | None = None
    before: str | None = None
    limit: int = _settings.pagination.default_limit
    sort: SortSpec = field(default_factory=SortSpec)


def pagination_with_sort(
    allowed: tuple[str, ...], dynamic: tuple[str, ...] = (), *, variant_prices: bool = False
) -> Callable[..., PaginationParams]:
    """Build the pagination dependency for a list endpoint.

    `allowed` are the top-level fields it can be sorted by; `dynamic` the store-defined key kinds
    (`attr`, `price`, `region_price`, `loc_price`, and `region`, `loc` to accept their deprecated spellings) it
    additionally accepts, see `src.core.sorting.DYNAMIC_KINDS`. With `variant_prices` the price kinds sort by the
    prices of the resource's variants rather than its own: they are described so, and must be the only `sort` key.
    """
    description = (
        "Comma-separated sort fields, up to 3; a `-` prefix sorts descending (`-created_at,name`). "
        f"Allowed: {describe_sort(allowed, dynamic)}. Defaults to creation order. A cursor is only valid with the "
        "`sort` it was issued for."
    )
    if variant_prices:
        description += (
            " `attr:<key>` sorts by the product's own attribute (e.g. `attr:weight`); products without it count as "
            "lowest, so come first ascending and last descending. `price:`/`loc_price:`/`region_price:` keys sort by "
            "the lowest price under that key among the product's variants matching the variant filters (e.g. "
            "`price:retail`, `-region_price:US:retail`); products without such a price are not listed, and such a key "
            "must be the only `sort` field. Dynamic-key sorts are not index-backed, and an `attr:` key should hold a "
            "single value type."
        )
    elif dynamic:
        description += (
            " `attr:`/`price:`/`region_price:`/`loc_price:` keys sort by a store-defined value (e.g. `-price:retail`, "
            "`attr:weight`, `region_price:US:retail`); documents without it count as lowest, so come first ascending "
            "and last descending. Such sorts are not index-backed, and a key should hold a single value type."
        )
    if any(kind in DEPRECATED_KINDS for kind in dynamic):
        description += " `loc:` / `region:` are deprecated spellings of `loc_price:` / `region_price:`."

    def dependency(
        after: str | None = Query(None, description="Cursor for forward pagination"),
        before: str | None = Query(None, description="Cursor for backward pagination"),
        limit: int = Query(_settings.pagination.default_limit, ge=1, le=_settings.pagination.max_limit),
        sort: str | None = Query(None, description=description),
    ) -> PaginationParams:
        spec = parse_sort(sort, allowed, dynamic)
        if variant_prices:
            spec.require_lone_price_key()
        return PaginationParams(after=after, before=before, limit=limit, sort=spec)

    return dependency
