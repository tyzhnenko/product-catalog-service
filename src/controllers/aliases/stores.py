from typing import Annotated

from fastapi import Depends, HTTPException, Response, Security, status
from fastapi.routing import APIRouter

from src.core.auth import ro_access, rw_access
from src.core.pagination import PaginationParams, pagination_with_sort
from src.core.types import PaginatedResponse
from src.domain.alias_service import AliasService
from src.domain.aliases import STORES
from src.domain.types.aliases import AliasGroup, AliasValue, AnyRef, NewAlias

# stores have no parent segment, so no route here can answer 308
router = APIRouter()


@router.get(
    "",
    name="List Store Alias Groups",
    description="List the stores that have at least one Alias.",
    operation_id="list_store_aliases",
    dependencies=[Security(ro_access)],
)
async def list_store_aliases(
    service: Annotated[AliasService, Depends(AliasService)],
    pagination: Annotated[PaginationParams, Depends(pagination_with_sort(()))],
) -> PaginatedResponse[AliasGroup]:
    """List the stores that have at least one Alias."""
    result = await service.list_groups(STORES, [], pagination)
    if result is None:  # pragma: no cover - stores have no parent scope to miss; kept like the sibling routes
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return result


@router.get(
    "/{ref}",
    name="Get Store Alias Group",
    description="Get the Aliases of a store. `ref` is its Slug, id or any of its Aliases.",
    operation_id="get_store_aliases",
    dependencies=[Security(ro_access)],
)
async def get_store_aliases(
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Get the Aliases of a store."""
    group = await service.get_group(STORES, [], ref)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return group


@router.put(
    "/{ref}",
    name="Add Store Alias",
    description=(
        "Make `ref` an Alias of the store that `target` names. Adding an Alias the target already has is a "
        "no-op. To move an Alias, delete it first."
    ),
    operation_id="put_store_alias",
    dependencies=[Security(rw_access)],
)
async def put_store_alias(
    ref: AliasValue,
    new_alias: NewAlias,
    service: Annotated[AliasService, Depends(AliasService)],
) -> AliasGroup:
    """Add an Alias to a store."""
    group = await service.add(STORES, [], ref, new_alias.target)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store not found")
    return group


@router.delete(
    "/{ref}",
    name="Delete Store Alias",
    description="Remove an Alias of a store. A current Slug is not an Alias.",
    operation_id="delete_store_alias",
    dependencies=[Security(rw_access)],
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_store_alias(
    ref: AnyRef,
    service: Annotated[AliasService, Depends(AliasService)],
) -> Response:
    """Remove an Alias of a store."""
    if not await service.remove(STORES, [], ref):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alias not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
