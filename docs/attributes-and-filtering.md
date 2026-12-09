# Dynamic attributes, pricing and filtering

Products, variants, and bundles support open-ended, typed attribute maps rather than fixed columns. `src/domain/types/attributes.py` defines a tagged union `Attribute` (string/text/integer/float/decimal/bool/date/datetime/uuid/object_id/url, plus range and list/map variants of each) discriminated by a `type` literal, stored as `AttributesMap = dict[str, Attribute]`. Pricing follows the same shape in `src/domain/types/prices.py`: a tagged `Price` union (`decimal` / `decimal_range` / `decimal_quantity`) stored as `PriceMap`, with `LocationPriceMap` and `RegionPriceMap` nesting a `PriceMap` per location/country code. When adding a new attribute or price type, add the `BaseModel` variant and include it in the corresponding `type Attribute = Annotated[... | NewType, ...]` union — everything else (validation, OpenAPI schema, Mongo storage) follows from that.

## Filtering

Filtering on these dynamic maps happens via query-string mini-DSLs parsed in `src/core/utils.py`, which build raw Mongo filter dicts.

`build_attribute_filter` handles the repeated `attrs=key:value` param (e.g. `attrs=color:red&attrs=color:blue` → OR via `$in`; different keys → AND); a value prefixed with `>`/`>=`/`<`/`<=` is a range on numbers or ISO 8601 dates (`attrs=weight:>=200&attrs=weight:<500`, `attrs=harvested:>2025-01-01`), merged per key. A `!` value prefix excludes (`attrs=color:!red` → `$ne`; repeated on one key → `$nin`), merged with equality/range operators on the same key; exclusions also match documents lacking the attribute (plain Mongo semantics) and can't use the wildcard index efficiently.

`build_price_search_filter` handles the single `price` string param, shlex-split into whitespace-separated tokens: `<key>>=<value>` / `<key><=<value>` for the top-level price map, and `loc:<id>[:<key>[<op><value>]]` / `region:<code>[:<key>[<op><value>]]` for `location_price`/`region_price` (id alone or id+key with no operator means an existence check; `>=`/`<=` tokens on the same path merge into one range condition).

Every key/id that ends up in a Mongo path must pass `valid_segment` (`src/core/sorting.py`): non-empty, no `.`, `$` or NUL, else 400. Products have a wildcard Mongo index on `attributes.$**` to support this.
