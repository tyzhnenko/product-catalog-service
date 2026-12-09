# from uuid import uuid7

from typing import overload

import pendulum
from pymongo.errors import DuplicateKeyError

from src.core.fields import FieldSelection, projection_model, to_partial
from src.core.pagination import PaginationParams
from src.core.types import PaginatedResponse
from src.core.utils import paginate, raise_for_duplicate_key
from src.domain.aliases import CATEGORIES, STORES
from src.domain.types.categories import Category, NewCategory, PartialCategory, UpdateCategory
from src.models.categories import CategoryModel


class CategoriesService:
    async def create_category(self, store_id: str, new_category: NewCategory) -> Category | None:
        store = await STORES.resolve(store_id)
        if store is None:
            return None

        category = CategoryModel(
            # id=uuid7(),
            store_id=store.id,
            name=new_category.name,
            description=new_category.description,
            status=new_category.status,
            path=new_category.path,
            paths=new_category.paths,
            seo=new_category.seo,
            attributes=new_category.attributes or {},
            images=new_category.images,
        )
        try:
            category = await category.create()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)

        return Category.model_validate(category.model_dump())

    @overload
    async def list_categories(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: None = None,
    ) -> PaginatedResponse[Category] | None: ...

    @overload
    async def list_categories(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: FieldSelection = ...,
    ) -> PaginatedResponse[PartialCategory] | None: ...

    async def list_categories(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        fields: FieldSelection | None = None,
    ) -> PaginatedResponse[Category] | PaginatedResponse[PartialCategory] | None:
        store = await STORES.resolve(store_id)
        if store is None:
            return None

        query_filter = {**(filters or {}), "store_id": store.id, "deleted_at": None}
        if fields:
            return await paginate(
                CategoryModel.find(query_filter).project(
                    projection_model(Category, fields.fetch_names(Category, pagination.sort.fields))
                ),
                pagination.after,
                pagination.before,
                pagination.limit,
                transform=lambda doc: to_partial(PartialCategory, doc, fields),
                sort=pagination.sort,
            )

        return await paginate(
            CategoryModel.find(query_filter),
            pagination.after,
            pagination.before,
            pagination.limit,
            transform=Category.model_validate,
            sort=pagination.sort,
        )

    @overload
    async def get_category(self, store_id: str, category_id: str, fields: None = None) -> Category | None: ...

    @overload
    async def get_category(
        self, store_id: str, category_id: str, fields: FieldSelection = ...
    ) -> PartialCategory | None: ...

    async def get_category(
        self, store_id: str, category_id: str, fields: FieldSelection | None = None
    ) -> Category | PartialCategory | None:
        if fields:
            partial = await CATEGORIES.resolve(store_id, category_id, fetch=fields.fetch_names(Category))
            return None if partial is None else to_partial(PartialCategory, partial, fields)

        category = await CATEGORIES.resolve(store_id, category_id)
        return None if category is None else Category.model_validate(category.model_dump())

    async def update_category(
        self,
        store_id: str,
        category_id: str,
        update_data: UpdateCategory,
        alias_old_slug: bool = False,
    ) -> Category | None:
        category = await CATEGORIES.resolve(store_id, category_id)
        if category is None:
            return None

        # Update only fields that were explicitly set
        update_dict = update_data.model_dump(exclude_unset=True)

        # Handle path update specially to regenerate paths
        if "path" in update_dict:
            category.path = update_dict["path"]
            category.paths = CategoryModel.parse_path(update_dict["path"])
            update_dict.pop("path")  # Remove so it's not set again in the loop

        for field, value in update_dict.items():
            setattr(category, field, value)

        category.keep_old_slug_as_alias(alias_old_slug)
        try:
            await category.save()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)
        return Category.model_validate(category.model_dump())

    async def delete_category(self, store_id: str, category_id: str) -> bool:
        category = await CATEGORIES.resolve(store_id, category_id)
        if category is None:
            return False

        category.deleted_at = pendulum.now()
        await category.save()
        return True
