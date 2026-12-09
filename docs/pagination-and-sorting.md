# Pagination and sorting

## Pagination

Cursor-based, implemented once in `src/core/utils.py::paginate()` and reused by every service's `list_*` method. Cursors are base64-encoded Mongo `ObjectId`s (`encode_cursor`/`decode_cursor`); `after`/`before` query params page forward/backward. Returns `PaginatedResponse[T]` (`src/core/types.py`) with `items`, `start_cursor`, `end_cursor`, `has_next`, `has_prev`.

## Sorting

List endpoints take `sort=-created_at,name` (comma-separated, `-` = descending, max 3 keys), parsed in `src/core/sorting.py::parse_sort` against a per-controller `SORT_FIELDS` whitelist of top-level, non-nullable fields. Controllers get it via `pagination_with_sort(SORT_FIELDS)` (`src/core/pagination.py`), which puts a `SortSpec` on `PaginationParams`; services just pass `sort=pagination.sort` to `paginate()`. `_id` is always the implicit last sort column, so order is total.

With a non-default sort, cursors are keyset cursors (sort values + `_id`, signature-checked → 400 if reused with a different `sort`); the default order still uses bare-`_id` cursors. Under `fields=`, sort fields are fetched for cursors via `fetch_names(..., pagination.sort.fields)` and stripped again by `to_partial`.

To make a field sortable, add it to the controller's `SORT_FIELDS` (and consider a compound index in the model).

### Dynamic sort keys

Controllers also opt into dynamic keys via `SORT_KEYS` (`attr:<key>` on all but stores; `price:<key>`, `region:<code>:<key>`, `loc:<id>:<key>` on variants/bundles), which sort by `<map>.<...>.value`. Those are nullable: missing/null counts as lowest (first ascending, last descending), the keyset filter in `keyset_filter` handles that explicitly, they aren't index-backed, and a key should hold one value type, a scalar one: `decode_sort_cursor` rejects (400) cursors whose values aren't BSON scalars, since they end up in raw Mongo conditions (list/map/range attributes have no `value`, so they just sort as missing). Cursor values are read with `extract_sort_value` (Decimal → `Decimal128`, date → datetime).
