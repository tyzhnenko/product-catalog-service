from typing import Annotated

from fastapi import Depends, HTTPException, Response, Security, status
from fastapi.routing import APIRouter

from src.controllers.alias_redirect import ALIAS_REDIRECT_RESPONSES
from src.core.auth import ro_access, rw_access
from src.core.pagination import PaginationParams, pagination_with_sort
from src.core.types import PaginatedResponse
from src.domain.alias_service import AliasService
from src.domain.aliases import VARIANTS
from src.domain.types.aliases import AliasGroup, AliasValue, AnyRef, NewAlias
from src.domain.types.products import ProductRef
from src.domain.types.stores import StoreRef

# `{store_id}` and `{product_id}` are named after their kinds: the 308 handler finds the segments to swap by name
router = APIRouter(responses=ALIAS_REDIRECT_RESPONSES)


@router.get(
    "/{store_id}/{product_id}",
    name="List Variant Alias Groups",
    description="List the variants of a product that have at least one Alias.",
    operation_id="list_variant_aliases",
    dependencies=[Security(ro_access)],
)
async def list_variant_aliases(
    store_id: StoreRef,
    product_id: ProductRef,
    service: Annotated[AliasService, Depends(AliasService)],
    pagination: Annotated[PaginationParams, Depends(pagination_with_sort(()))],
) -> PaginatedResponse[AliasGroup]:
    """List the variants of a product that have at least one Alias."""
    result = await service.list_groups(VARIANTS, [store_id, product_id], pagination)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product or store not found")
    return result


@router.get(
    "/{store_id}/{product_id}/{ref}",
    name="Get Variant Alias Group",
    description="Get the Aliases of a variant. `ref` is its Slug, id or any of its Aliases.",
    operation_id="get_variant_aliases",
    dependencies=[Security(ro_access)],
)
async def get_variant_aliases(
    store_id: StoreRef,
    product_id: ProductRef,
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Get the Aliases of a variant."""
    group = await service.get_group(VARIANTS, [store_id, product_id], ref)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    return group


@router.put(
    "/{store_id}/{product_id}/{ref}",
    name="Add Variant Alias",
    description=(
        "Make `ref` an Alias of the variant that `target` names. Adding an Alias the target already has is a "
        "no-op. To move an Alias, delete it first."
    ),
    operation_id="put_variant_alias",
    dependencies=[Security(rw_access)],
)
async def put_variant_alias(
    store_id: StoreRef,
    product_id: ProductRef,
    ref: AliasValue,
    new_alias: NewAlias,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Add an Alias to a variant."""
    group = await service.add(VARIANTS, [store_id, product_id], ref, new_alias.target)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found")
    return group


@router.delete(
    "/{store_id}/{product_id}/{ref}",
    name="Delete Variant Alias",
    description="Remove an Alias of a variant. A current Slug is not an Alias.",
    operation_id="delete_variant_alias",
    dependencies=[Security(rw_access)],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_variant_alias(
    store_id: StoreRef,
    product_id: ProductRef,
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> Response:
    """Remove an Alias of a variant."""
    if not await service.remove(VARIANTS, [store_id, product_id], ref):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alias not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
