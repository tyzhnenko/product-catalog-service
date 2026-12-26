# Pagination and sorting

## Pagination

Cursor-based, implemented once in `src/core/utils.py::keyset_page()`, which takes whatever fetches and counts the rows. `paginate()` wraps it for a Beanie find and is what services' `list_*` methods use; the [products price sort](#variant-price-keys-on-products) calls it over an aggregation. Cursors are base64-encoded Mongo `ObjectId`s (`encode_cursor`/`decode_cursor`); `after`/`before` query params page forward/backward. Returns `PaginatedResponse[T]` (`src/core/types.py`) with `items`, `start_cursor`, `end_cursor`, `has_next`, `has_prev`.

## Sorting

List endpoints take `sort=-created_at,name` (comma-separated, `-` = descending, max 3 keys), parsed in `src/core/sorting.py::parse_sort` against a per-controller `SORT_FIELDS` whitelist of top-level, non-nullable fields. Controllers get it via `pagination_with_sort(SORT_FIELDS)` (`src/core/pagination.py`), which puts a `SortSpec` on `PaginationParams`; services just pass `sort=pagination.sort` to `paginate()`. `_id` is always the implicit last sort column, so order is total.

With a non-default sort, cursors are keyset cursors (sort values + `_id`, signature-checked → 400 if reused with a different `sort`); the default order still uses bare-`_id` cursors. Under `fields=`, sort fields are fetched for cursors via `fetch_names(..., pagination.sort.fields)` and stripped again by `to_partial`.

To make a field sortable, add it to the controller's `SORT_FIELDS` (and consider a compound index in the model).

### Dynamic sort keys

Controllers also opt into dynamic keys via `SORT_KEYS` (`attr:<key>` on all but stores; `price:<key>`, `region_price:<code>:<key>`, `loc_price:<id>:<key>` on variants/bundles and, with another meaning, [on products](#variant-price-keys-on-products)), which sort by `<map>.<...>.value`. Those are nullable: missing/null counts as lowest (first ascending, last descending), the keyset filter in `keyset_filter` handles that explicitly, they aren't index-backed, and a key should hold one value type, a scalar one: `decode_sort_cursor` rejects (400) cursors whose values aren't BSON scalars, since they end up in raw Mongo conditions (list/map/range attributes have no `value`, so they just sort as missing). Cursor values are read with `extract_sort_value` (Decimal → `Decimal128`, date → datetime).

`loc_price:` / `region_price:` address the `location_price` / `region_price` maps. They were spelled `loc:` / `region:`, which variants and bundles still accept as deprecated: `parse_sort` (and `decode_sort_cursor`) rewrite them to the current spelling, so a cursor made with either one works with the other. Products don't accept them (422). The `price=` filter keeps `loc:` / `region:`. `*` is not a wildcard in `loc_price:` / `region_price:`: it is taken literally, so such a key matches nothing.

### Variant-price keys on products

Products have no prices of their own, so on `GET /products/{store}` `price:<key>`, `loc_price:<id>:<key>` and `region_price:<code>:<key>` sort by the **Lowest matching price**: the lowest price under that key among the product's live variants that pass the request's variant filters (`variants_attrs`, `variants_availability`, `price=`; with none, all of them). `attr:<key>` still means the product's own attributes.

- A `decimal` price counts by its `value`, a `decimal_range` by its `min_value`, a `decimal_quantity` by its `value` only when `min_quantity <= 1`. Anything else under the key is no price.
- A product without a Lowest matching price is not listed, and `total` counts only listed products.
- The key must be the only `sort=` key (else 422, checked by `pagination_with_sort(..., variant_prices=True)` before the store is resolved); `_id` still breaks ties.
- No computed price is added to the response, and `include=variants` embeds every live variant, not only the matching ones.

These keys don't go through `paginate()` on the product query but through a variant-first aggregation (`src/domain/product_price_sort.py`): product `attrs=` are first resolved to product ids (so pages stay full); the matching live variants of the store are grouped by `product_id` with the minimum effective price; the keyset on `(price, _id)`, sort and limit apply to the grouped rows, which also give `total` and the cursors; then the page's products are fetched by id and put back in row order. A variant is taken to have a live product, since deleting a product or store soft-deletes its variants; a row whose product is missing anyway is dropped with a warning.
