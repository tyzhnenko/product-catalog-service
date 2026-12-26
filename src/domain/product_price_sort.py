"""Order a store's products by their Lowest matching price under one price-map key.

A variant-first aggregation: live variants are grouped by product with the minimum price, and the grouped rows are
keyset-paginated on `(price, _id)`. Fetching the page's products is the caller's job.
"""

from dataclasses import dataclass, replace
from typing import Any

from beanie import PydanticObjectId
from bson import Decimal128

from src.core.pagination import PaginationParams
from src.core.sorting import SortKey, SortSpec
from src.core.utils import KeysetPage, keyset_page
from src.domain.types.stores import StoreID
from src.models.variants import VariantModel


@dataclass(frozen=True)
class PricedProduct:
    """One grouped row: a product and its Lowest matching price."""

    id: PydanticObjectId
    price: Decimal128


def variant_match(
    store_id: StoreID,
    price_path: str,
    variant_filters: dict[str, Any] | None,
    product_ids: list[PydanticObjectId] | None,
) -> dict[str, Any]:
    """Find filter selecting the Matching variants that have an entry at `price_path`.

    `product_ids`, if not None, limits them to the variants of those products.
    """
    conditions: list[dict[str, Any]] = [{"store_id": store_id, "deleted_at": None}, {price_path: {"$exists": True}}]
    if variant_filters:
        conditions.append(variant_filters)
    if product_ids is not None:
        conditions.append({"product_id": {"$in": product_ids}})
    # `$and`, so that a filter on `price_path` and the presence check can't overwrite each other
    return {"$and": conditions}


def effective_price(price_path: str) -> dict[str, Any]:
    """Build the expression for what a variant's entry at `price_path` costs; null if it counts as no price."""
    price_type = f"${price_path}.type"
    return {
        "$switch": {
            "branches": [
                {"case": {"$eq": [price_type, "decimal"]}, "then": f"${price_path}.value"},
                {"case": {"$eq": [price_type, "decimal_range"]}, "then": f"${price_path}.min_value"},
                {
                    # A price that needs more than one unit isn't what the product can be bought for
                    "case": {
                        "$and": [
                            {"$eq": [price_type, "decimal_quantity"]},
                            {"$lte": [f"${price_path}.min_quantity", 1]},
                        ]
                    },
                    "then": f"${price_path}.value",
                },
            ],
            "default": None,
        }
    }


async def lowest_price_page(
    store_id: StoreID,
    key: SortKey,
    pagination: PaginationParams,
    variant_filters: dict[str, Any] | None = None,
    product_ids: list[PydanticObjectId] | None = None,
) -> KeysetPage[PricedProduct]:
    """Page through the priced products in the order of `key`, a price-map sort key."""
    price_path = key.entry_path
    # A find, so that Beanie encodes the match values (e.g. `Decimal`) the way they are stored
    variants = VariantModel.find(variant_match(store_id, price_path, variant_filters, product_ids))
    grouped: list[dict[str, Any]] = [
        {"$group": {"_id": "$product_id", "price": {"$min": effective_price(price_path)}}},
        {"$match": {"price": {"$ne": None}}},
    ]
    # Same field and direction, so the cursor signature is the requested sort; the value now lives on the row
    sort = SortSpec((replace(key, path="price", nullable=False),))

    async def fetch(keyset: dict[str, Any] | None, reverse: bool, fetch_limit: int) -> list[PricedProduct]:
        pipeline = [*grouped, {"$match": keyset or {}}, {"$sort": sort.sort_document(reverse)}, {"$limit": fetch_limit}]
        rows = await variants.aggregate(pipeline).to_list()
        return [PricedProduct(id=PydanticObjectId(row["_id"]), price=row["price"]) for row in rows]

    async def count() -> int:
        rows = await variants.aggregate([*grouped, {"$count": "total"}]).to_list()
        return rows[0]["total"] if rows else 0

    return await keyset_page(fetch, count, pagination.after, pagination.before, pagination.limit, sort)
