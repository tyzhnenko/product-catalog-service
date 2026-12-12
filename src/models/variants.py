from pymongo import IndexModel

from src.domain.types.attributes import AttributesMap
from src.domain.types.prices import LocationPriceMap, PriceMap, RegionPriceMap
from src.domain.types.products import ProductID
from src.domain.types.stores import StoreID
from src.domain.types.variants import (
    VariantEAN,
    VariantImages,
    VariantISBN,
    VariantJAN,
    VariantOptions,
    VariantSKU,
    VariantTitle,
    VariantUPC,
)
from src.models.base import BaseAppDocument


class VariantModel(BaseAppDocument):
    store_id: StoreID
    product_id: ProductID
    title: VariantTitle
    # Nullable fields default to None: `keep_nulls = False` leaves them out of the stored document
    sku: VariantSKU | None = None
    upc: VariantUPC | None = None
    ean: VariantEAN | None = None
    jan: VariantJAN | None = None
    isbn: VariantISBN | None = None
    attributes: AttributesMap
    options: VariantOptions
    price: PriceMap | None = None
    location_price: LocationPriceMap | None = None
    region_price: RegionPriceMap | None = None
    images: VariantImages | None = None

    class Settings:
        name = "variants"
        keep_nulls = False  # `refs` must be unset, not null, when empty
        use_revision = True  # a stale `save()` raises `RevisionIdWasChanged`; writes bypassing `save()` set a new one
        indexes: list[IndexModel] = [
            IndexModel(["store_id", "product_id", "deleted_at"]),
            # Serve the `sort` param (created_at / title); _id is the implicit tie-breaker
            IndexModel(["store_id", "product_id", "deleted_at", "created_at"]),
            IndexModel(["store_id", "product_id", "deleted_at", "title"]),
            IndexModel(
                ["attributes.$**"],
                name="attributes_wildcard_idx",
            ),
            IndexModel(
                ["price.$**"],
                name="price_wildcard_idx",
            ),
            IndexModel(
                ["location_price.$**"],
                name="location_price_wildcard_idx",
            ),
            IndexModel(
                ["region_price.$**"],
                name="region_price_wildcard_idx",
            ),
            IndexModel(
                ["store_id", "product_id", "refs"],
                unique=True,
                partialFilterExpression={"refs": {"$exists": True}, "deleted_at": None},
            ),
        ]
