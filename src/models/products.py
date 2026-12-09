from pymongo import IndexModel

from src.domain.types.attributes import AttributesMap
from src.domain.types.categories import CategoryID
from src.domain.types.products import (
    ProductBrand,
    ProductDescription,
    ProductName,
    ProductStatus,
    ProductTags,
)
from src.domain.types.stores import StoreID
from src.models.base import BaseAppDocument


class ProductModel(BaseAppDocument):
    store_id: StoreID
    name: ProductName
    description: ProductDescription | None = None
    brand: ProductBrand | None = None
    tags: ProductTags
    status: ProductStatus
    attributes: AttributesMap
    categories: list[CategoryID] = []

    class Settings:
        name = "products"
        keep_nulls = False  # `refs` must be unset, not null, when empty
        use_revision = True  # a stale `save()` raises `RevisionIdWasChanged`; writes bypassing `save()` set a new one
        indexes: list[IndexModel] = [
            IndexModel(["store_id", "deleted_at"]),  # Optimize list queries with soft delete filtering
            # Serve the `sort` param (created_at / name); _id is the implicit tie-breaker
            IndexModel(["store_id", "deleted_at", "created_at"]),
            IndexModel(["store_id", "deleted_at", "name"]),
            IndexModel(
                ["attributes.$**"],
                name="attributes_wildcard_idx",
            ),
            IndexModel(
                ["store_id", "refs"],
                unique=True,
                partialFilterExpression={"refs": {"$exists": True}, "deleted_at": None},
            ),
        ]
