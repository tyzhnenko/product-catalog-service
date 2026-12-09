from http import HTTPStatus
from typing import Any
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_redirect import AliasRedirect
from ...models.http_validation_error import HTTPValidationError
from ...models.paginated_response_alias_group import PaginatedResponseAliasGroup
from ...types import UNSET, Response, Unset


def _get_kwargs(
    store_id: str,
    product_id: str,
    *,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    json_after: None | str | Unset
    if isinstance(after, Unset):
        json_after = UNSET
    else:
        json_after = after
    params["after"] = json_after

    json_before: None | str | Unset
    if isinstance(before, Unset):
        json_before = UNSET
    else:
        json_before = before
    params["before"] = json_before

    params["limit"] = limit

    json_sort: None | str | Unset
    if isinstance(sort, Unset):
        json_sort = UNSET
    else:
        json_sort = sort
    params["sort"] = json_sort

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/aliases/variants/{store_id}/{product_id}".format(
            store_id=quote(str(store_id), safe=""),
            product_id=quote(str(product_id), safe=""),
        ),
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup | None:
    if response.status_code == 200:
        response_200 = PaginatedResponseAliasGroup.from_dict(response.json())

        return response_200

    if response.status_code == 308:
        response_308 = AliasRedirect.from_dict(response.json())

        return response_308

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    store_id: str,
    product_id: str,
    *,
    client: AuthenticatedClient,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
) -> Response[AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup]:
    """List Variant Alias Groups

     List the variants of a product that have at least one Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: . Defaults to creation order. A cursor is only
            valid with the `sort` it was issued for.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    store_id: str,
    product_id: str,
    *,
    client: AuthenticatedClient,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
) -> AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup | None:
    """List Variant Alias Groups

     List the variants of a product that have at least one Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: . Defaults to creation order. A cursor is only
            valid with the `sort` it was issued for.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup
    """

    return sync_detailed(
        store_id=store_id,
        product_id=product_id,
        client=client,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
    ).parsed


async def asyncio_detailed(
    store_id: str,
    product_id: str,
    *,
    client: AuthenticatedClient,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
) -> Response[AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup]:
    """List Variant Alias Groups

     List the variants of a product that have at least one Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: . Defaults to creation order. A cursor is only
            valid with the `sort` it was issued for.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    store_id: str,
    product_id: str,
    *,
    client: AuthenticatedClient,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
) -> AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup | None:
    """List Variant Alias Groups

     List the variants of a product that have at least one Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: . Defaults to creation order. A cursor is only
            valid with the `sort` it was issued for.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | PaginatedResponseAliasGroup
    """

    return (
        await asyncio_detailed(
            store_id=store_id,
            product_id=product_id,
            client=client,
            after=after,
            before=before,
            limit=limit,
            sort=sort,
        )
    ).parsed
