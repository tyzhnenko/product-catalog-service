from typing import Annotated

from fastapi import Depends, HTTPException, Response, Security, status
from fastapi.routing import APIRouter

from src.controllers.alias_redirect import ALIAS_REDIRECT_RESPONSES
from src.core.auth import ro_access, rw_access
from src.core.pagination import PaginationParams, pagination_with_sort
from src.core.types import PaginatedResponse
from src.domain.alias_service import AliasService
from src.domain.aliases import CATEGORIES
from src.domain.types.aliases import AliasGroup, AliasValue, AnyRef, NewAlias
from src.domain.types.stores import StoreRef

# `{store_id}` is named after its kind: the 308 handler finds the segment to swap by that name
router = APIRouter(responses=ALIAS_REDIRECT_RESPONSES)


@router.get(
    "/{store_id}",
    name="List Category Alias Groups",
    description="List the categories of a store that have at least one Alias.",
    operation_id="list_category_aliases",
    dependencies=[Security(ro_access)],
)
async def list_category_aliases(
    store_id: StoreRef,
    service: Annotated[AliasService, Depends(AliasService)],
    pagination: Annotated[PaginationParams, Depends(pagination_with_sort(()))],
) -> PaginatedResponse[AliasGroup]:
    """List the categories of a store that have at least one Alias."""
    result = await service.list_groups(CATEGORIES, [store_id], pagination)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return result


@router.get(
    "/{store_id}/{ref}",
    name="Get Category Alias Group",
    description="Get the Aliases of a category. `ref` is its Slug, id or any of its Aliases.",
    operation_id="get_category_aliases",
    dependencies=[Security(ro_access)],
)
async def get_category_aliases(
    store_id: StoreRef,
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Get the Aliases of a category."""
    group = await service.get_group(CATEGORIES, [store_id], ref)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return group


@router.put(
    "/{store_id}/{ref}",
    name="Add Category Alias",
    description=(
        "Make `ref` an Alias of the category that `target` names. Adding an Alias the target already has is a "
        "no-op. To move an Alias, delete it first."
    ),
    operation_id="put_category_alias",
    dependencies=[Security(rw_access)],
)
async def put_category_alias(
    store_id: StoreRef,
    ref: AliasValue,
    new_alias: NewAlias,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Add an Alias to a category."""
    group = await service.add(CATEGORIES, [store_id], ref, new_alias.target)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return group


@router.delete(
    "/{store_id}/{ref}",
    name="Delete Category Alias",
    description="Remove an Alias of a category. A current Slug is not an Alias.",
    operation_id="delete_category_alias",
    dependencies=[Security(rw_access)],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_category_alias(
    store_id: StoreRef,
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> Response:
    """Remove an Alias of a category."""
    if not await service.remove(CATEGORIES, [store_id], ref):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alias not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
