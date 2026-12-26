from http import HTTPStatus
from typing import Any
from urllib.parse import quote

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alias_redirect import AliasRedirect
from ...models.http_validation_error import HTTPValidationError
from ...models.paginated_response_partial_product_variant import PaginatedResponsePartialProductVariant
from ...models.paginated_response_product_variant import PaginatedResponseProductVariant
from ...types import UNSET, Response, Unset


def _get_kwargs(
    store_id: str,
    product_id: str,
    *,
    after: None | str | Unset = UNSET,
    before: None | str | Unset = UNSET,
    limit: int | Unset = 20,
    sort: None | str | Unset = UNSET,
    attrs: list[str] | Unset = UNSET,
    price: None | str | Unset = UNSET,
    availability: None | str | Unset = UNSET,
    fields: None | str | Unset = UNSET,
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

    json_attrs: list[str] | Unset = UNSET
    if not isinstance(attrs, Unset):
        json_attrs = attrs

    params["attrs"] = json_attrs

    json_price: None | str | Unset
    if isinstance(price, Unset):
        json_price = UNSET
    else:
        json_price = price
    params["price"] = json_price

    json_availability: None | str | Unset
    if isinstance(availability, Unset):
        json_availability = UNSET
    else:
        json_availability = availability
    params["availability"] = json_availability

    json_fields: None | str | Unset
    if isinstance(fields, Unset):
        json_fields = UNSET
    else:
        json_fields = fields
    params["fields"] = json_fields

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/v1/variants/{store_id}/{product_id}".format(
            store_id=quote(str(store_id), safe=""),
            product_id=quote(str(product_id), safe=""),
        ),
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> (
    AliasRedirect
    | HTTPValidationError
    | PaginatedResponsePartialProductVariant
    | PaginatedResponseProductVariant
    | None
):
    if response.status_code == 200:

        def _parse_response_200(
            data: object,
        ) -> PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant:
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                response_200_type_0 = PaginatedResponseProductVariant.from_dict(data)

                return response_200_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            if not isinstance(data, dict):
                raise TypeError()
            response_200_type_1 = PaginatedResponsePartialProductVariant.from_dict(data)

            return response_200_type_1

        response_200 = _parse_response_200(response.json())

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
) -> Response[
    AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant
]:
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
    attrs: list[str] | Unset = UNSET,
    price: None | str | Unset = UNSET,
    availability: None | str | Unset = UNSET,
    fields: None | str | Unset = UNSET,
) -> Response[
    AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant
]:
    """List Variants

     Retrieve a list of all variants for a specific product.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: title, created_at, updated_at, attr:<key>,
            price:<key>, region_price:<code>:<key>, loc_price:<id>:<key>. Defaults to creation order.
            A cursor is only valid with the `sort` it was issued for.
            `attr:`/`price:`/`region_price:`/`loc_price:` keys sort by a store-defined value (e.g.
            `-price:retail`, `attr:weight`, `region_price:US:retail`); documents without it count as
            lowest, so come first ascending and last descending. Such sorts are not index-backed, and
            a key should hold a single value type. `loc:` / `region:` are deprecated spellings of
            `loc_price:` / `region_price:`.
        attrs (list[str] | Unset): Attribute filters in 'key:value' format. Repeat for multiple
            values. Same key = OR, different keys = AND. Prefix the value with '>', '>=', '<' or '<='
            for a numeric or ISO 8601 date range, e.g. 'weight:>=200'. Prefix the value with '!' to
            exclude it (also matches variants lacking the attribute), e.g. 'color:!red'.
        price (None | str | Unset): Whitespace-separated price search tokens (shlex-quoted for
            values containing spaces). '<key>>=<value>' / '<key><=<value>' filter the top-level price
            map. 'loc:<id>', 'loc:<id>:<key>', 'loc:<id>:<key>>=<value>' filter location_price (id-
            only checks any key is set; id+key checks that key is set; +op adds a range).
            'region:<code>[:<key>[<op><value>]]' does the same for region_price. Example: 'USD>=10
            USD<=50 loc:LOC1:retail>=5 region:US:retail'
        availability (None | str | Unset): Filter by stock availability. A variant is in stock at
            a location unless its 'locations_availability' attribute marks that location
            'out_of_stock'; only locations where the variant has a price are considered. 'in_stock':
            in stock at any priced location. 'out_of_stock': has a priced location and none is in
            stock. 'loc:<id>' / 'loc:<id>:in_stock' / 'loc:<id>:out_of_stock' restrict this to one
            location. Combined with 'attrs' and 'price' using AND. Any other value returns 422.
        fields (None | str | Unset): Comma-separated response fields. Bare names include only
            those fields (`name,brand`); `-` prefixed names exclude them (`-seo,-attributes`). Mixing
            both is not allowed. Dotted paths address nested fields (`seo.slug`,
            `-attributes.roast_level`); keys inside store-defined maps such as `attributes`,
            `location_price` and `region_price` are not validated, since they aren't part of the fixed
            schema. `id` is always returned.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
        attrs=attrs,
        price=price,
        availability=availability,
        fields=fields,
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
    attrs: list[str] | Unset = UNSET,
    price: None | str | Unset = UNSET,
    availability: None | str | Unset = UNSET,
    fields: None | str | Unset = UNSET,
) -> (
    AliasRedirect
    | HTTPValidationError
    | PaginatedResponsePartialProductVariant
    | PaginatedResponseProductVariant
    | None
):
    """List Variants

     Retrieve a list of all variants for a specific product.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: title, created_at, updated_at, attr:<key>,
            price:<key>, region_price:<code>:<key>, loc_price:<id>:<key>. Defaults to creation order.
            A cursor is only valid with the `sort` it was issued for.
            `attr:`/`price:`/`region_price:`/`loc_price:` keys sort by a store-defined value (e.g.
            `-price:retail`, `attr:weight`, `region_price:US:retail`); documents without it count as
            lowest, so come first ascending and last descending. Such sorts are not index-backed, and
            a key should hold a single value type. `loc:` / `region:` are deprecated spellings of
            `loc_price:` / `region_price:`.
        attrs (list[str] | Unset): Attribute filters in 'key:value' format. Repeat for multiple
            values. Same key = OR, different keys = AND. Prefix the value with '>', '>=', '<' or '<='
            for a numeric or ISO 8601 date range, e.g. 'weight:>=200'. Prefix the value with '!' to
            exclude it (also matches variants lacking the attribute), e.g. 'color:!red'.
        price (None | str | Unset): Whitespace-separated price search tokens (shlex-quoted for
            values containing spaces). '<key>>=<value>' / '<key><=<value>' filter the top-level price
            map. 'loc:<id>', 'loc:<id>:<key>', 'loc:<id>:<key>>=<value>' filter location_price (id-
            only checks any key is set; id+key checks that key is set; +op adds a range).
            'region:<code>[:<key>[<op><value>]]' does the same for region_price. Example: 'USD>=10
            USD<=50 loc:LOC1:retail>=5 region:US:retail'
        availability (None | str | Unset): Filter by stock availability. A variant is in stock at
            a location unless its 'locations_availability' attribute marks that location
            'out_of_stock'; only locations where the variant has a price are considered. 'in_stock':
            in stock at any priced location. 'out_of_stock': has a priced location and none is in
            stock. 'loc:<id>' / 'loc:<id>:in_stock' / 'loc:<id>:out_of_stock' restrict this to one
            location. Combined with 'attrs' and 'price' using AND. Any other value returns 422.
        fields (None | str | Unset): Comma-separated response fields. Bare names include only
            those fields (`name,brand`); `-` prefixed names exclude them (`-seo,-attributes`). Mixing
            both is not allowed. Dotted paths address nested fields (`seo.slug`,
            `-attributes.roast_level`); keys inside store-defined maps such as `attributes`,
            `location_price` and `region_price` are not validated, since they aren't part of the fixed
            schema. `id` is always returned.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant
    """

    return sync_detailed(
        store_id=store_id,
        product_id=product_id,
        client=client,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
        attrs=attrs,
        price=price,
        availability=availability,
        fields=fields,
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
    attrs: list[str] | Unset = UNSET,
    price: None | str | Unset = UNSET,
    availability: None | str | Unset = UNSET,
    fields: None | str | Unset = UNSET,
) -> Response[
    AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant
]:
    """List Variants

     Retrieve a list of all variants for a specific product.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: title, created_at, updated_at, attr:<key>,
            price:<key>, region_price:<code>:<key>, loc_price:<id>:<key>. Defaults to creation order.
            A cursor is only valid with the `sort` it was issued for.
            `attr:`/`price:`/`region_price:`/`loc_price:` keys sort by a store-defined value (e.g.
            `-price:retail`, `attr:weight`, `region_price:US:retail`); documents without it count as
            lowest, so come first ascending and last descending. Such sorts are not index-backed, and
            a key should hold a single value type. `loc:` / `region:` are deprecated spellings of
            `loc_price:` / `region_price:`.
        attrs (list[str] | Unset): Attribute filters in 'key:value' format. Repeat for multiple
            values. Same key = OR, different keys = AND. Prefix the value with '>', '>=', '<' or '<='
            for a numeric or ISO 8601 date range, e.g. 'weight:>=200'. Prefix the value with '!' to
            exclude it (also matches variants lacking the attribute), e.g. 'color:!red'.
        price (None | str | Unset): Whitespace-separated price search tokens (shlex-quoted for
            values containing spaces). '<key>>=<value>' / '<key><=<value>' filter the top-level price
            map. 'loc:<id>', 'loc:<id>:<key>', 'loc:<id>:<key>>=<value>' filter location_price (id-
            only checks any key is set; id+key checks that key is set; +op adds a range).
            'region:<code>[:<key>[<op><value>]]' does the same for region_price. Example: 'USD>=10
            USD<=50 loc:LOC1:retail>=5 region:US:retail'
        availability (None | str | Unset): Filter by stock availability. A variant is in stock at
            a location unless its 'locations_availability' attribute marks that location
            'out_of_stock'; only locations where the variant has a price are considered. 'in_stock':
            in stock at any priced location. 'out_of_stock': has a priced location and none is in
            stock. 'loc:<id>' / 'loc:<id>:in_stock' / 'loc:<id>:out_of_stock' restrict this to one
            location. Combined with 'attrs' and 'price' using AND. Any other value returns 422.
        fields (None | str | Unset): Comma-separated response fields. Bare names include only
            those fields (`name,brand`); `-` prefixed names exclude them (`-seo,-attributes`). Mixing
            both is not allowed. Dotted paths address nested fields (`seo.slug`,
            `-attributes.roast_level`); keys inside store-defined maps such as `attributes`,
            `location_price` and `region_price` are not validated, since they aren't part of the fixed
            schema. `id` is always returned.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant]
    """

    kwargs = _get_kwargs(
        store_id=store_id,
        product_id=product_id,
        after=after,
        before=before,
        limit=limit,
        sort=sort,
        attrs=attrs,
        price=price,
        availability=availability,
        fields=fields,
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
    attrs: list[str] | Unset = UNSET,
    price: None | str | Unset = UNSET,
    availability: None | str | Unset = UNSET,
    fields: None | str | Unset = UNSET,
) -> (
    AliasRedirect
    | HTTPValidationError
    | PaginatedResponsePartialProductVariant
    | PaginatedResponseProductVariant
    | None
):
    """List Variants

     Retrieve a list of all variants for a specific product.

    Args:
        store_id (str): Store ID or slug ref (prefixed 's-')
        product_id (str): Product ID or slug ref (prefixed 's-')
        after (None | str | Unset): Cursor for forward pagination
        before (None | str | Unset): Cursor for backward pagination
        limit (int | Unset):  Default: 20.
        sort (None | str | Unset): Comma-separated sort fields, up to 3; a `-` prefix sorts
            descending (`-created_at,name`). Allowed: title, created_at, updated_at, attr:<key>,
            price:<key>, region_price:<code>:<key>, loc_price:<id>:<key>. Defaults to creation order.
            A cursor is only valid with the `sort` it was issued for.
            `attr:`/`price:`/`region_price:`/`loc_price:` keys sort by a store-defined value (e.g.
            `-price:retail`, `attr:weight`, `region_price:US:retail`); documents without it count as
            lowest, so come first ascending and last descending. Such sorts are not index-backed, and
            a key should hold a single value type. `loc:` / `region:` are deprecated spellings of
            `loc_price:` / `region_price:`.
        attrs (list[str] | Unset): Attribute filters in 'key:value' format. Repeat for multiple
            values. Same key = OR, different keys = AND. Prefix the value with '>', '>=', '<' or '<='
            for a numeric or ISO 8601 date range, e.g. 'weight:>=200'. Prefix the value with '!' to
            exclude it (also matches variants lacking the attribute), e.g. 'color:!red'.
        price (None | str | Unset): Whitespace-separated price search tokens (shlex-quoted for
            values containing spaces). '<key>>=<value>' / '<key><=<value>' filter the top-level price
            map. 'loc:<id>', 'loc:<id>:<key>', 'loc:<id>:<key>>=<value>' filter location_price (id-
            only checks any key is set; id+key checks that key is set; +op adds a range).
            'region:<code>[:<key>[<op><value>]]' does the same for region_price. Example: 'USD>=10
            USD<=50 loc:LOC1:retail>=5 region:US:retail'
        availability (None | str | Unset): Filter by stock availability. A variant is in stock at
            a location unless its 'locations_availability' attribute marks that location
            'out_of_stock'; only locations where the variant has a price are considered. 'in_stock':
            in stock at any priced location. 'out_of_stock': has a priced location and none is in
            stock. 'loc:<id>' / 'loc:<id>:in_stock' / 'loc:<id>:out_of_stock' restrict this to one
            location. Combined with 'attrs' and 'price' using AND. Any other value returns 422.
        fields (None | str | Unset): Comma-separated response fields. Bare names include only
            those fields (`name,brand`); `-` prefixed names exclude them (`-seo,-attributes`). Mixing
            both is not allowed. Dotted paths address nested fields (`seo.slug`,
            `-attributes.roast_level`); keys inside store-defined maps such as `attributes`,
            `location_price` and `region_price` are not validated, since they aren't part of the fixed
            schema. `id` is always returned.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AliasRedirect | HTTPValidationError | PaginatedResponsePartialProductVariant | PaginatedResponseProductVariant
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
            attrs=attrs,
            price=price,
            availability=availability,
            fields=fields,
        )
    ).parsed
