# from uuid import uuid7

from typing import overload

import pendulum
from pymongo.errors import DuplicateKeyError

from src.core.fields import FieldSelection, projection_model, to_partial
from src.core.logging import logger
from src.core.pagination import PaginationParams
from src.core.types import PaginatedResponse
from src.core.utils import paginate, raise_for_duplicate_key
from src.domain.aliases import STORES
from src.domain.types.stores import NewStore, PartialStore, Store, UpdateStore
from src.models.base import soft_delete_update
from src.models.bundles import BundleModel
from src.models.categories import CategoryModel
from src.models.locations import LocationModel
from src.models.products import ProductModel
from src.models.stores import StoreModel
from src.models.variants import VariantModel


class StoresService:
    async def create_store(self, new_store: NewStore) -> Store:
        store = StoreModel(
            name=new_store.name,
            url=new_store.url,
            seo=new_store.seo,
        )
        try:
            store = await store.create()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)

        return Store.model_validate(store)

    @overload
    async def list_stores(self, pagination: PaginationParams, fields: None = None) -> PaginatedResponse[Store]: ...

    @overload
    async def list_stores(
        self, pagination: PaginationParams, fields: FieldSelection = ...
    ) -> PaginatedResponse[PartialStore]: ...

    async def list_stores(
        self,
        pagination: PaginationParams,
        fields: FieldSelection | None = None,
    ) -> PaginatedResponse[Store] | PaginatedResponse[PartialStore]:
        base_filter: dict = {"deleted_at": None}
        if fields:
            return await paginate(
                StoreModel.find(base_filter).project(
                    projection_model(Store, fields.fetch_names(Store, pagination.sort.fields))
                ),
                pagination.after,
                pagination.before,
                pagination.limit,
                transform=lambda doc: to_partial(PartialStore, doc, fields),
                sort=pagination.sort,
            )

        return await paginate(
            StoreModel.find(base_filter),
            pagination.after,
            pagination.before,
            pagination.limit,
            transform=Store.model_validate,
            sort=pagination.sort,
        )

    @overload
    async def get_store(self, store_id: str, fields: None = None) -> Store | None: ...

    @overload
    async def get_store(self, store_id: str, fields: FieldSelection = ...) -> PartialStore | None: ...

    async def get_store(self, store_id: str, fields: FieldSelection | None = None) -> Store | PartialStore | None:
        if fields:
            partial = await STORES.resolve(store_id, fetch=fields.fetch_names(Store))
            return None if partial is None else to_partial(PartialStore, partial, fields)
        store = await STORES.resolve(store_id)
        return None if store is None else Store.model_validate(store)

    async def update_store(
        self,
        store_id: str,
        update_data: UpdateStore,
        alias_old_slug: bool = False,
    ) -> Store | None:
        store = await STORES.resolve(store_id)
        if store is None:
            return None

        if update_data.name is not None:
            store.name = update_data.name
        if update_data.url is not None:
            store.url = update_data.url
        if update_data.seo is not None:
            store.seo = update_data.seo

        store.keep_old_slug_as_alias(alias_old_slug)
        try:
            await store.save()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)
        return Store.model_validate(store)

    async def delete_store(self, store_id: str) -> bool:
        store = await STORES.resolve(store_id)
        if store is None:
            return False

        now = pendulum.now()

        # Soft delete all nested resources
        # Delete bundles
        bundles_result = await BundleModel.find({"store_id": store.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(bundles_result, 'modified_count', 0)} bundles for store {store.id}")

        # Delete variants (must be before products)
        variants_result = await VariantModel.find({"store_id": store.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(variants_result, 'modified_count', 0)} variants for store {store.id}")

        # Delete products
        products_result = await ProductModel.find({"store_id": store.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(products_result, 'modified_count', 0)} products for store {store.id}")

        # Delete categories
        categories_result = await CategoryModel.find({"store_id": store.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(categories_result, 'modified_count', 0)} categories for store {store.id}")

        # Delete locations
        locations_result = await LocationModel.find({"store_id": store.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(locations_result, 'modified_count', 0)} locations for store {store.id}")

        # Finally, delete the store itself
        store.deleted_at = now
        await store.save()
        logger.info(f"Soft deleted store {store.id}")

        return True
