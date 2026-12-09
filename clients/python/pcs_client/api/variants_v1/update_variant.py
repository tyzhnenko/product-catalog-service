from http import HTTPStatus
from typing import Any
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_redirect import AliasRedirect
from ...models.http_validation_error import HTTPValidationError
from ...models.product_variant import ProductVariant
from ...models.update_product_variant import UpdateProductVariant
from ...types import UNSET, Response, Unset


def _get_kwargs(
    store_id: str,
    product_id: str,
    variant_id: str,
    *,
    body: UpdateProductVariant,
    alias_old_slug: bool | Unset = False,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    params: dict[str, Any] = {}

    params["alias_old_slug"] = alias_old_slug

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "patch",
        "url": "/api/v1/variants/{store_id}/{product_id}/{variant_id}".format(
            store_id=quote(str(store_id), safe=""),
            product_id=quote(str(product_id), safe=""),
            variant_id=quote(str(variant_id), safe=""),
        ),
        "params": params,
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AliasRedirect | HTTPValidationError | ProductVariant | None:
    if response.status_code == 200:
        response_200 = ProductVariant.from_dict(response.json())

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
) -> Response[AliasRedirect | HTTPValidationError | ProductVariant]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    store_id: str,
    product_id: str,
    variant_id: str,
    *,
    client: AuthenticatedClient,
    body: UpdateProductVariant,
    alias_old_slug: bool | Unset = False,
) -> Response[AliasRedirect | HTTPValidationError | ProductVariant]:
    """Update Variant

     Update a specific variant's information.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        variant_id (str): Variant ID or slug ref (prefixed 's-')
        alias_old_slug (bool | Unset): Keep the slug this update replaces (`null` included) as an
            alias of the entity. Default: False.
        body (UpdateProductVariant): Data required to update a product variant

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | ProductVariant]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        variant_id=variant_id,
        body=body,
        alias_old_slug=alias_old_slug,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    store_id: str,
    product_id: str,
    variant_id: str,
    *,
    client: AuthenticatedClient,
    body: UpdateProductVariant,
    alias_old_slug: bool | Unset = False,
) -> AliasRedirect | HTTPValidationError | ProductVariant | None:
    """Update Variant

     Update a specific variant's information.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        variant_id (str): Variant ID or slug ref (prefixed 's-')
        alias_old_slug (bool | Unset): Keep the slug this update replaces (`null` included) as an
            alias of the entity. Default: False.
        body (UpdateProductVariant): Data required to update a product variant

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | ProductVariant
    """

    return sync_detailed(
        store_id=store_id,
        product_id=product_id,
        variant_id=variant_id,
        client=client,
        body=body,
        alias_old_slug=alias_old_slug,
    ).parsed


async def asyncio_detailed(
    store_id: str,
    product_id: str,
    variant_id: str,
    *,
    client: AuthenticatedClient,
    body: UpdateProductVariant,
    alias_old_slug: bool | Unset = False,
) -> Response[AliasRedirect | HTTPValidationError | ProductVariant]:
    """Update Variant

     Update a specific variant's information.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        variant_id (str): Variant ID or slug ref (prefixed 's-')
        alias_old_slug (bool | Unset): Keep the slug this update replaces (`null` included) as an
            alias of the entity. Default: False.
        body (UpdateProductVariant): Data required to update a product variant

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | ProductVariant]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        variant_id=variant_id,
        body=body,
        alias_old_slug=alias_old_slug,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    store_id: str,
    product_id: str,
    variant_id: str,
    *,
    client: AuthenticatedClient,
    body: UpdateProductVariant,
    alias_old_slug: bool | Unset = False,
) -> AliasRedirect | HTTPValidationError | ProductVariant | None:
    """Update Variant

     Update a specific variant's information.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        variant_id (str): Variant ID or slug ref (prefixed 's-')
        alias_old_slug (bool | Unset): Keep the slug this update replaces (`null` included) as an
            alias of the entity. Default: False.
        body (UpdateProductVariant): Data required to update a product variant

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | ProductVariant
    """

    return (
        await asyncio_detailed(
            store_id=store_id,
            product_id=product_id,
            variant_id=variant_id,
            client=client,
            body=body,
            alias_old_slug=alias_old_slug,
        )
    ).parsed
