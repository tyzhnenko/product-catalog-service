# Refs and aliases

## Refs, slugs and aliases

Clients address each of the six resources by a Ref: its id, its slug as `s-{seo.slug}` (the prefix is `SLUG_PREFIX` in `src/models/base.py`), or one of its aliases.

Slugs and aliases are stored together in the `refs` array on `BaseAppDocument`. It's internal and never appears in an API schema. `sync_refs` writes the `s-{seo.slug}` entry on every save, and `doc.canonical_ref` and `doc.aliases` read it back. The aliases are `refs` minus the entity's own slug.

Each model has one unique index on (scope, `refs`), partial on `refs` existing and `deleted_at: None`. A slug and an alias can't collide within a scope, and soft-deleting an entity frees its slug and aliases for reuse. When `refs` would be empty it is unset, never `[]` or null, because a unique multikey index treats those as one shared key. That's why every model sets `keep_nulls = False` and gives its nullable fields a `None` default.

Changing a slug drops the old one from `refs`. Pass `?alias_old_slug=true` on an update route to keep it as an alias instead; the service calls `keep_old_slug_as_alias()` on the document before saving.

## Resolving Refs and the 308 redirect

Services never look Refs up by hand. Each resource has a kind in `src/domain/aliases.py`, typed by its model. `STORES` is an `EntityKind[StoreModel]`, and the store-scoped kinds are `ChildKind[Model, ParentModel]`, for example `VARIANTS: ChildKind[VariantModel, ProductModel]`. `KINDS` collects all six as `AnyKind`.

A service method resolves its whole path once, parents first, before any write:

- `KIND.resolve(*segments)` returns that kind's document, or `None` when any segment names nothing. The controller turns `None` into a 404.
- `KIND.resolve_with_parent(...)` returns `Resolved(parent, doc)`, for writes that also touch the parent.
- List and create routes have no entity segment, so they resolve the parent kind: `STORES.resolve(store_id)` or `PRODUCTS.resolve(store_id, product_id)`.
- `fields=` reads pass `fetch=names` to `resolve`. The last segment's query then returns a projection of those fields, plus the `_id` and `seo` the resolver needs to tell a slug from an alias. Every route costs one query per path segment.

The resolver is the only caller of `parse_ref` (`src/core/utils.py`), which turns a Ref into a Mongo clause.

A segment that matched an alias still scopes its children by the real entity. `resolve` raises `AliasHit` only after the whole path has resolved, with the canonical Ref of every aliased segment. `alias_hit_handler` (`src/controllers/alias_redirect.py`, registered in `src/main.py`) answers with a 308 to the same URL, query string included, with those segments swapped. It finds them by the route template's `{singular}_id` path params, so those param names are a contract.

The redirect comes before the service writes anything. Because detection lives in the service, auth and request validation run first: a missing key, or a read-only key on a write route, gets 401, and an invalid body gets 422, whether or not the path holds an alias.

Routers with a Ref in the path document the 308 with `responses=ALIAS_REDIRECT_RESPONSES`. The stores router adds it to its `/{store_id}` routes only, since its root list and create routes take no Ref.

## Alias endpoints

The `/api/v1/aliases` router manages aliases. It lives in `src/controllers/aliases/`: one module per resource, written with plain routes like the resource controllers (`/aliases/<resource>/<parent ids…>[/{ref}]`) and mounted in the package's `__init__.py`. All six modules call `AliasService` (`src/domain/alias_service.py`), which works over the `KINDS` registry. `PUT` adds an alias, `DELETE` removes one, and `GET` returns the group: the canonical target and its aliases. `GET /aliases/<resource>/<parent ids…>` (no ref) pages the entities in that scope that have at least one alias. Its `HAS_ALIASES` filter is a `$expr`, which no index can serve, so it scans the live documents in the scope rather than using an index.

Parent segments resolve like any other path, through `kind.resolve_scope(...)`, so an aliased parent gets the 308. The last segment is never redirected: on `GET` it can be any Ref, and on `PUT` and `DELETE` it is the alias itself (`PUT` names its target in the body, by any Ref). `add` and `remove` each write `refs` with a single aggregation-pipeline update that also bumps `updated_at` and sets a new `revision_id`, and both filter on `deleted_at: None`.

ObjectId aliases are stored in lowercase. `PUT` answers 409 when the value is a live slug or another entity's alias, the target's own slug, or a live `_id` in the scope, and does nothing for an alias the entity already has. `DELETE` answers 404 for a value that isn't an alias, the entity's current slug included.
