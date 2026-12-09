from http import HTTPStatus
from typing import Any, cast
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_redirect import AliasRedirect
from ...models.http_validation_error import HTTPValidationError
from ...types import Response


def _get_kwargs(
    store_id: str,
    product_id: str,
    ref: str,
) -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "delete",
        "url": "/api/v1/aliases/variants/{store_id}/{product_id}/{ref}".format(
            store_id=quote(str(store_id), safe=""),
            product_id=quote(str(product_id), safe=""),
            ref=quote(str(ref), safe=""),
        ),
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AliasRedirect | Any | HTTPValidationError | None:
    if response.status_code == 204:
        response_204 = cast(Any, None)
        return response_204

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
) -> Response[AliasRedirect | Any | HTTPValidationError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
) -> Response[AliasRedirect | Any | HTTPValidationError]:
    """Delete Variant Alias

     Remove an Alias of a variant. A current Slug is not an Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | Any | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
) -> AliasRedirect | Any | HTTPValidationError | None:
    """Delete Variant Alias

     Remove an Alias of a variant. A current Slug is not an Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | Any | HTTPValidationError
    """

    return sync_detailed(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
        client=client,
    ).parsed


async def asyncio_detailed(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
) -> Response[AliasRedirect | Any | HTTPValidationError]:
    """Delete Variant Alias

     Remove an Alias of a variant. A current Slug is not an Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | Any | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
) -> AliasRedirect | Any | HTTPValidationError | None:
    """Delete Variant Alias

     Remove an Alias of a variant. A current Slug is not an Alias.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | Any | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            store_id=store_id,
            product_id=product_id,
            ref=ref,
            client=client,
        )
    ).parsed
