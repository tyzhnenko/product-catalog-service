# from uuid import uuid7

from typing import cast, overload

import pendulum
from beanie import PydanticObjectId
from pydantic import BaseModel, Field
from pymongo.errors import DuplicateKeyError

from src.core.fields import FieldSelection, projection_model, to_partial
from src.core.logging import logger
from src.core.pagination import PaginationParams
from src.core.sorting import SortKey
from src.core.types import PaginatedResponse
from src.core.utils import paginate, raise_for_duplicate_key
from src.domain.aliases import PRODUCTS, STORES
from src.domain.product_price_sort import lowest_price_page
from src.domain.types.categories import CategoryID
from src.domain.types.products import (
    NewProduct,
    PartialProduct,
    Product,
    ProductID,
    ProductStatusEnum,
    UpdateProduct,
)
from src.domain.types.stores import StoreID
from src.domain.types.variants import PartialProductWithVariants, ProductVariant, ProductWithVariants
from src.models.base import soft_delete_update
from src.models.categories import CategoryModel
from src.models.products import ProductModel
from src.models.variants import VariantModel


class _VariantProductIdProjection(BaseModel):
    product_id: ProductID


class _ProductIdProjection(BaseModel):
    id: PydanticObjectId = Field(alias="_id")


class ProductsService:
    async def _sanitize_categories(self, store_id: StoreID, category_ids: list[CategoryID]) -> list[CategoryID]:
        """Filter category IDs to only include valid ones that exist and belong to the specified store."""
        if not category_ids:
            return []

        # Get all categories in one query
        categories = await CategoryModel.find(
            {"_id": {"$in": category_ids}, "store_id": store_id, "deleted_at": None}
        ).to_list()

        # Return only valid category IDs
        valid_ids: list[CategoryID] = [cat.id for cat in categories]  # type: ignore[misc]

        # Log if any categories were filtered out
        if len(valid_ids) != len(category_ids):
            found_ids = {str(cat.id) for cat in categories}
            requested_ids = {str(cat_id) for cat_id in category_ids}
            filtered_ids = requested_ids - found_ids
            logger.info(
                f"Filtered out invalid categories for store {store_id}: {filtered_ids}. "
                f"Kept {len(valid_ids)} valid categories."
            )

        return valid_ids

    async def _fetch_variants_by_product(
        self, store_id: StoreID, product_ids: list[ProductID]
    ) -> dict[ProductID, list[ProductVariant]]:
        """Batch-fetch non-deleted variants for a set of products, grouped by product_id."""
        if not product_ids:
            return {}

        variants = await VariantModel.find(
            {"store_id": store_id, "product_id": {"$in": product_ids}, "deleted_at": None}
        ).to_list()

        grouped: dict[ProductID, list[ProductVariant]] = {}
        for variant in variants:
            grouped.setdefault(variant.product_id, []).append(ProductVariant.model_validate(variant))
        return grouped

    def _with_variants(
        self, product: Product | PartialProduct, variants: list[ProductVariant]
    ) -> ProductWithVariants | PartialProductWithVariants:
        """Attach embedded variants to a `Product`/`PartialProduct`, preserving `fields`-narrowed unset tracking."""
        target_cls = PartialProductWithVariants if isinstance(product, PartialProduct) else ProductWithVariants
        return target_cls.model_validate({**product.model_dump(exclude_unset=True), "variants": variants})

    async def _fetch_page_products(
        self, store_id: StoreID, product_ids: list[PydanticObjectId], fields: FieldSelection | None
    ) -> list[BaseModel]:
        """Fetch the live products of a page, keeping the order of `product_ids`; narrowed to `fields` if given."""
        query = ProductModel.find({"_id": {"$in": product_ids}, "store_id": store_id, "deleted_at": None})
        if fields:
            query = query.project(projection_model(Product, fields.fetch_names(Product)))
        by_id = {doc.id: doc for doc in await query.to_list()}
        if missing := [str(product_id) for product_id in product_ids if product_id not in by_id]:
            logger.warning(f"Priced variants of store {store_id} point at missing products: {missing}")
        return [by_id[product_id] for product_id in product_ids if product_id in by_id]

    async def _list_products_by_price(
        self,
        store_id: StoreID,
        price_key: SortKey,
        pagination: PaginationParams,
        filters: dict | None,
        variant_filters: dict | None,
        fields: FieldSelection | None,
    ) -> PaginatedResponse[Product] | PaginatedResponse[PartialProduct]:
        # Product filters are resolved to ids up front, so that the limit applies after them and pages stay full
        product_ids = None
        if filters:
            query = ProductModel.find({**filters, "store_id": store_id, "deleted_at": None})
            product_ids = [product.id for product in await query.project(_ProductIdProjection).to_list()]
        page = await lowest_price_page(store_id, price_key, pagination, variant_filters, product_ids)
        docs = await self._fetch_page_products(store_id, [row.id for row in page.rows], fields)
        if fields:
            return page.respond([to_partial(PartialProduct, doc, fields) for doc in docs])
        return page.respond([Product.model_validate(doc) for doc in docs])

    async def create_product(self, store_id: str, new_product: NewProduct) -> Product | None:
        store = await STORES.resolve(store_id)
        if store is None:
            logger.warning(f"Store not found: {store_id}")
            return None

        # Sanitize categories - keep only valid ones
        valid_categories = await self._sanitize_categories(cast(StoreID, store.id), new_product.categories or [])

        product = ProductModel(
            # id=uuid7(),
            store_id=store.id,
            name=new_product.name,
            description=new_product.description,
            brand=new_product.brand,
            tags=new_product.tags,
            seo=new_product.seo,
            status=ProductStatusEnum.ACTIVE,
            attributes=new_product.attributes or {},
            categories=valid_categories,
        )
        try:
            product = await product.create()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)
        logger.info(f"Created product {product.id} for store {store.id}")

        return Product.model_validate(product)

    @overload
    async def list_products(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        variant_filters: dict | None = None,
        fields: None = None,
        include_variants: bool = False,
    ) -> PaginatedResponse[Product] | None: ...

    @overload
    async def list_products(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        variant_filters: dict | None = None,
        fields: FieldSelection = ...,
        include_variants: bool = False,
    ) -> PaginatedResponse[PartialProduct] | None: ...

    async def list_products(
        self,
        store_id: str,
        pagination: PaginationParams,
        filters: dict | None = None,
        variant_filters: dict | None = None,
        fields: FieldSelection | None = None,
        include_variants: bool = False,
    ) -> PaginatedResponse[Product] | PaginatedResponse[PartialProduct] | None:
        store = await STORES.resolve(store_id)
        if store is None:
            logger.warning(f"Store not found: {store_id}")
            return None

        query_filter = {**(filters or {}), "store_id": store.id, "deleted_at": None}
        price_key = pagination.sort.price_key()

        # A price sort applies `variant_filters` in its own aggregation
        if variant_filters and price_key is None:
            variant_query = {**variant_filters, "store_id": store.id, "deleted_at": None}
            variants = await VariantModel.find(variant_query).project(_VariantProductIdProjection).to_list()
            product_ids = list({variant.product_id for variant in variants})
            query_filter["_id"] = {"$in": product_ids}

        result: PaginatedResponse[Product] | PaginatedResponse[PartialProduct]
        if price_key is not None:
            # `store` was loaded from the database, so it has an id, and a store document's id is a `StoreID`
            result = await self._list_products_by_price(
                cast(StoreID, store.id), price_key, pagination, filters, variant_filters, fields
            )
        elif fields:
            result = await paginate(
                ProductModel.find(query_filter).project(
                    projection_model(Product, fields.fetch_names(Product, pagination.sort.fields))
                ),
                pagination.after,
                pagination.before,
                pagination.limit,
                transform=lambda doc: to_partial(PartialProduct, doc, fields),
                sort=pagination.sort,
            )
        else:
            result = await paginate(
                ProductModel.find(query_filter),
                pagination.after,
                pagination.before,
                pagination.limit,
                transform=Product.model_validate,
                sort=pagination.sort,
            )

        if not include_variants or not result.items:
            return result

        variants_by_product = await self._fetch_variants_by_product(
            cast(StoreID, store.id), [item.id for item in result.items]
        )
        new_items = [self._with_variants(item, variants_by_product.get(item.id, [])) for item in result.items]
        item_type = type(new_items[0])
        return PaginatedResponse[item_type](  # type: ignore[valid-type]
            items=new_items,
            start_cursor=result.start_cursor,
            end_cursor=result.end_cursor,
            has_next=result.has_next,
            has_prev=result.has_prev,
            total=result.total,
        )

    @overload
    async def get_product(
        self, store_id: str, product_id: str, fields: None = None, include_variants: bool = False
    ) -> Product | None: ...

    @overload
    async def get_product(
        self, store_id: str, product_id: str, fields: FieldSelection = ..., include_variants: bool = False
    ) -> PartialProduct | None: ...

    async def get_product(
        self,
        store_id: str,
        product_id: str,
        fields: FieldSelection | None = None,
        include_variants: bool = False,
    ) -> Product | PartialProduct | None:
        product: Product | PartialProduct
        if fields:
            # `store_id` is only for the variants: `to_partial` drops it unless selected
            partial = await PRODUCTS.resolve(
                store_id, product_id, fetch=fields.fetch_names(Product, extra=["store_id"])
            )
            if partial is None:
                logger.warning(f"Product not found or access denied: product_id={product_id}, store_id={store_id}")
                return None
            product = to_partial(PartialProduct, partial, fields)
            # a projection model always has the `store_id` it was asked to fetch
            owner_id = cast(StoreID, dict(partial)["store_id"])
        else:
            doc = await PRODUCTS.resolve(store_id, product_id)
            if doc is None:
                logger.warning(f"Product not found or access denied: product_id={product_id}, store_id={store_id}")
                return None
            product = Product.model_validate(doc)
            owner_id = doc.store_id

        if not include_variants:
            return product

        variants_by_product = await self._fetch_variants_by_product(owner_id, [product.id])
        return self._with_variants(product, variants_by_product.get(product.id, []))

    async def update_product(
        self,
        store_id: str,
        product_id: str,
        update_data: UpdateProduct,
        alias_old_slug: bool = False,
    ) -> Product | None:
        found = await PRODUCTS.resolve_with_parent(store_id, product_id)
        if found is None:
            logger.warning(f"Product not found or access denied: product_id={product_id}, store_id={store_id}")
            return None
        store, product = found.parent, found.doc

        # Update only fields that were explicitly set
        update_dict = update_data.model_dump(exclude_unset=True)

        # Sanitize categories if they are being updated
        if "categories" in update_dict and update_dict["categories"] is not None:
            update_dict["categories"] = await self._sanitize_categories(
                cast(StoreID, store.id), update_dict["categories"]
            )

        for field, value in update_dict.items():
            setattr(product, field, value)

        product.keep_old_slug_as_alias(alias_old_slug)
        try:
            await product.save()
        except DuplicateKeyError as exc:
            raise_for_duplicate_key(exc)
        logger.info(f"Updated product {product_id} for store {store.id}")
        return Product.model_validate(product)

    async def delete_product(self, store_id: str, product_id: str) -> bool:
        found = await PRODUCTS.resolve_with_parent(store_id, product_id)
        if found is None:
            logger.warning(f"Product not found or access denied: product_id={product_id}, store_id={store_id}")
            return False
        store, product = found.parent, found.doc

        now = pendulum.now()

        # Soft delete all variants of this product
        variants_result = await VariantModel.find({"product_id": product.id, "deleted_at": None}).update_many(
            soft_delete_update(now)
        )
        logger.info(f"Soft deleted {getattr(variants_result, 'modified_count', 0)} variants for product {product_id}")

        # Delete the product itself
        product.deleted_at = now
        await product.save()
        logger.info(f"Deleted product {product_id} for store {store.id}")
        return True
