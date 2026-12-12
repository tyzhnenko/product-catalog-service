from pymongo import IndexModel

from src.domain.types.base import HTTPURLField
from src.domain.types.stores import StoreName
from src.models.base import BaseAppDocument


class StoreModel(BaseAppDocument):
    name: StoreName
    url: HTTPURLField

    class Settings:
        name = "stores"
        keep_nulls = False  # `refs` must be unset, not null, when empty
        use_revision = True  # a stale `save()` raises `RevisionIdWasChanged`; writes bypassing `save()` set a new one
        indexes: list[IndexModel] = [
            IndexModel(["name"], unique=True),
            IndexModel(
                ["refs"],
                unique=True,
                partialFilterExpression={"refs": {"$exists": True}, "deleted_at": None},
            ),
        ]
