from pymongo import IndexModel

from src.domain.types.attributes import AttributesMap
from src.domain.types.bundles import (
    BundleCategories,
    BundleComponents,
    BundleDescription,
    BundleImages,
    BundleName,
)
from src.domain.types.prices import LocationPriceMap, PriceMap, RegionPriceMap
from src.domain.types.stores import StoreID
from src.models.base import BaseAppDocument


class BundleModel(BaseAppDocument):
    store_id: StoreID
    name: BundleName
    # Nullable fields default to None: `keep_nulls = False` leaves them out of the stored document
    description: BundleDescription | None = None
    components: BundleComponents | None = None
    attributes: AttributesMap
    categories: BundleCategories | None = None
    price: PriceMap | None = None
    location_price: LocationPriceMap | None = None
    region_price: RegionPriceMap | None = None
    images: BundleImages | None = None

    class Settings:
        name = "bundles"
        keep_nulls = False  # `refs` must be unset, not null, when empty
        use_revision = True  # a stale `save()` raises `RevisionIdWasChanged`; writes bypassing `save()` set a new one
        indexes: list[IndexModel] = [
            IndexModel(["store_id", "deleted_at"]),
            # Serve the `sort` param (created_at / name); _id is the implicit tie-breaker
            IndexModel(["store_id", "deleted_at", "created_at"]),
            IndexModel(["store_id", "deleted_at", "name"]),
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
                ["store_id", "refs"],
                unique=True,
                partialFilterExpression={"refs": {"$exists": True}, "deleted_at": None},
            ),
        ]
