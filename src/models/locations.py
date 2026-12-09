from pymongo import IndexModel

from src.domain.types.attributes import AttributesMap
from src.domain.types.locations import LocationName
from src.domain.types.stores import StoreID
from src.models.base import BaseAppDocument


class LocationModel(BaseAppDocument):
    name: LocationName
    store_id: StoreID
    attributes: AttributesMap

    class Settings:
        name = "locations"
        keep_nulls = False  # `refs` must be unset, not null, when empty
        use_revision = True  # a stale `save()` raises `RevisionIdWasChanged`; writes bypassing `save()` set a new one
        indexes: list[IndexModel] = [
            IndexModel(["store_id", "name"], unique=True),
            IndexModel(["store_id", "deleted_at"]),  # Optimize list queries with soft delete filtering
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
