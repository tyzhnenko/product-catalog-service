"""Fill `refs` from `seo.slug` and drop the old unique `seo.slug` indexes.

Runs without transactions (`beanie migrate --no-use-transaction`), so a failed run can simply be repeated:
only documents without `refs` are filled, which leaves the aliases of an earlier run alone, and dropping an
index that is already gone is fine.
"""

from beanie import free_fall_migration
from pymongo import IndexModel
from pymongo.errors import OperationFailure

from src.models.base import SLUG_PREFIX
from src.models.bundles import BundleModel
from src.models.categories import CategoryModel
from src.models.locations import LocationModel
from src.models.products import ProductModel
from src.models.stores import StoreModel
from src.models.variants import VariantModel

MODELS = [StoreModel, CategoryModel, LocationModel, ProductModel, VariantModel, BundleModel]

INDEX_NOT_FOUND = 27

# Keys of the unique `seo.slug` indexes the models used to declare
OLD_SLUG_INDEXES = {
    StoreModel: ["seo.slug"],
    CategoryModel: ["store_id", "seo.slug"],
    LocationModel: ["store_id", "seo.slug"],
    ProductModel: ["store_id", "seo.slug"],
    VariantModel: ["store_id", "product_id", "seo.slug"],
    BundleModel: ["store_id", "seo.slug"],
}


class Forward:
    @free_fall_migration(document_models=MODELS)
    async def fill_refs_and_drop_old_indexes(self, session):
        for model, keys in OLD_SLUG_INDEXES.items():
            collection = model.get_pymongo_collection()
            await collection.update_many(
                {"seo.slug": {"$type": "string"}, "refs": {"$exists": False}},
                [{"$set": {"refs": [{"$concat": [SLUG_PREFIX, "$seo.slug"]}]}}],
                session=session,
            )
            try:
                await collection.drop_index("_".join(f"{key}_1" for key in keys), session=session)
            except OperationFailure as exc:
                if exc.code != INDEX_NOT_FOUND:
                    raise


class Backward:
    @free_fall_migration(document_models=MODELS)
    async def unset_refs_and_restore_old_indexes(self, session):
        for model, keys in OLD_SLUG_INDEXES.items():
            collection = model.get_pymongo_collection()
            await collection.update_many({}, {"$unset": {"refs": ""}}, session=session)
            await collection.create_indexes(
                [
                    IndexModel(
                        keys,
                        unique=True,
                        partialFilterExpression={"seo.slug": {"$exists": True}, "deleted_at": None},
                    )
                ],
                session=session,
            )
