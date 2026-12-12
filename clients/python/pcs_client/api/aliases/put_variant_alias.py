from http import HTTPStatus
from typing import Any
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_group import AliasGroup
from ...models.alias_redirect import AliasRedirect
from ...models.http_validation_error import HTTPValidationError
from ...models.new_alias import NewAlias
from ...types import Response


def _get_kwargs(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    body: NewAlias,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/api/v1/aliases/variants/{store_id}/{product_id}/{ref}".format(
            store_id=quote(str(store_id), safe=""),
            product_id=quote(str(product_id), safe=""),
            ref=quote(str(ref), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AliasGroup | AliasRedirect | HTTPValidationError | None:
    if response.status_code == 200:
        response_200 = AliasGroup.from_dict(response.json())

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
) -> Response[AliasGroup | AliasRedirect | HTTPValidationError]:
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
    body: NewAlias,
) -> Response[AliasGroup | AliasRedirect | HTTPValidationError]:
    """Add Variant Alias

     Make `ref` an Alias of the variant that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasGroup | AliasRedirect | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
        body=body,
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
    body: NewAlias,
) -> AliasGroup | AliasRedirect | HTTPValidationError | None:
    """Add Variant Alias

     Make `ref` an Alias of the variant that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasGroup | AliasRedirect | HTTPValidationError
    """

    return sync_detailed(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> Response[AliasGroup | AliasRedirect | HTTPValidationError]:
    """Add Variant Alias

     Make `ref` an Alias of the variant that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasGroup | AliasRedirect | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        ref=ref,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    store_id: str,
    product_id: str,
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> AliasGroup | AliasRedirect | HTTPValidationError | None:
    """Add Variant Alias

     Make `ref` an Alias of the variant that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasGroup | AliasRedirect | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            store_id=store_id,
            product_id=product_id,
            ref=ref,
            client=client,
            body=body,
        )
    ).parsed
