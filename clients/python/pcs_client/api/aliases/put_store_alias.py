from http import HTTPStatus
from typing import Any
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_group import AliasGroup
from ...models.http_validation_error import HTTPValidationError
from ...models.new_alias import NewAlias
from ...types import Response


def _get_kwargs(
    ref: str,
    *,
    body: NewAlias,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "put",
        "url": "/api/v1/aliases/stores/{ref}".format(
            ref=quote(str(ref), safe=""),
        ),
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AliasGroup | HTTPValidationError | None:
    if response.status_code == 200:
        response_200 = AliasGroup.from_dict(response.json())

        return response_200

    if response.status_code == 422:
        response_422 = HTTPValidationError.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AliasGroup | HTTPValidationError]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> Response[AliasGroup | HTTPValidationError]:
    """Add Store Alias

     Make `ref` an Alias of the store that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasGroup | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        ref=ref,
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> AliasGroup | HTTPValidationError | None:
    """Add Store Alias

     Make `ref` an Alias of the store that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasGroup | HTTPValidationError
    """

    return sync_detailed(
        ref=ref,
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> Response[AliasGroup | HTTPValidationError]:
    """Add Store Alias

     Make `ref` an Alias of the store that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasGroup | HTTPValidationError]
    """

    kwargs = _get_kwargs(
        ref=ref,
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    ref: str,
    *,
    client: AuthenticatedClient,
    body: NewAlias,
) -> AliasGroup | HTTPValidationError | None:
    """Add Store Alias

     Make `ref` an Alias of the store that `target` names. Adding an Alias the target already has is a
    no-op. To move an Alias, delete it first.

    Args:
        ref (str): Alias: a slug Ref (`s-` plus a slug) or a 24-character hex ObjectId
        body (NewAlias):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasGroup | HTTPValidationError
    """

    return (
        await asyncio_detailed(
            ref=ref,
            client=client,
            body=body,
        )
    ).parsed
