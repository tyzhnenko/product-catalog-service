# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Package management and task running use `uv` and `just` (see `Justfile`).

```bash
just run                # uv run python run_server.py
just lint               # ruff check src/ tests/
just format             # ruff format src/ tests/
just test               # pytest tests/
just pre-commit-install # uv run prek install --allow-missing-config
just pre-commit-run     # uv run prek run --all-files
just fetch-openapi       # regenerate openapi.json from the running app definition
just generate-client     # fetch-openapi + regenerate clients/python, keeping its pyproject.toml (bump the version by hand)
```

Run a single test:
```bash
uv run pytest tests/test_endpoints/test_products.py::test_create_product -vv
```

Type checking is via mypy (run through pre-commit, not a `just` target):
```bash
uv run mypy src/
```

Tests spin up a real MongoDB (via `pytest-mongo`), not mocks — see `tests/conftest.py`. Locally it launches `mongod` (path configured in `pytest.ini` via `mongo_exec`/`mongo_port`); in CI (`CI` env var set) it uses `mongo_noproc` against a service container instead (`pytest-ci.ini`). Both configs force `APP_SETTINGS_FILE=settings.test.yaml`. There is no unit-test layer that mocks the DB — endpoint tests go through the real `TestClient` + Beanie + Mongo.

Docker Compose stack (app + Mongo + Mongo Express) for local exploration:
```bash
docker compose -p catalog -f docker/docker-compose.yaml up --build
```

## Architecture

FastAPI + Beanie (async MongoDB ODM) service with a strict layered structure repeated per resource (stores, categories, locations, products, variants, bundles):

```
src/controllers/<resource>.py   FastAPI routes: request/response wiring, HTTP status codes, calls into domain service
src/domain/<resource>.py        <Resource>Service class: business logic, orchestrates model queries
src/domain/types/<resource>.py  Pydantic API schemas (NewX, X, UpdateX, XID, enums) — what crosses the HTTP boundary
src/models/<resource>.py        Beanie Document classes — what's persisted in Mongo, extends BaseAppDocument
```

Controllers depend on domain services via `Depends(XService)` (services are stateless, instantiated per-request). Domain services never receive the request directly — they take plain values/schema objects and query models directly (no repository layer in between).

### Request flow
`src/main.py` builds the app: `configure_services()` (wires up Beanie lifespan via `src/core/services.py` + `src/db.py`) then `configure_application()` (docs, CORS, gzip, mounts `api_router` from `src/api_v1.py` at `/api/v1`). Each resource router is registered there with its own path prefix and OpenAPI tag.

### Auth
API-key based, via `x-api-key` header (`src/core/auth.py`). Two dependency functions gate routes: `rw_access` (must match `auth.rw_x_api_key`) for mutating endpoints, `ro_access` (matches either the RW or RO key) for reads. Applied per-route as `dependencies=[Security(rw_access)]` / `[Security(ro_access)]`.

### Settings
`src/settings.py` uses `pydantic-settings` layered from (highest to lowest precedence): init kwargs → env vars (`APP_` prefix, `__` nested delimiter) → `.env` → YAML file. The YAML file path comes from `APP_SETTINGS_FILE` (defaults to `settings.yaml`) — `settings.example.yaml` is the template to copy locally, `settings.test.yaml` is forced during tests. Settings sections: `info`, `app`, `auth`, `db`, `pagination`.

### Reference docs
- Attribute or price types, or the `attrs=` / `price=` filters: read `docs/attributes-and-filtering.md`.
- Pagination cursors, `sort=`, `SORT_FIELDS` / `SORT_KEYS`: read `docs/pagination-and-sorting.md`.
- Refs, slugs and aliases, resolving a path (`EntityKind.resolve`, `AliasHit`, the 308) or the `/aliases` endpoints: read `docs/refs-and-aliases.md`.

### Soft deletes and store scoping
All documents extend `BaseAppDocument` (`src/models/base.py`) with `created_at`/`updated_at`/`deleted_at`. Deletes set `deleted_at` rather than removing the row; every query filters `deleted_at: None`. Most resources (products, variants, bundles) are scoped under a `store_id` and every service method re-checks the parent store exists (and isn't soft-deleted) before touching the resource, by resolving its whole path through the resolver (see `docs/refs-and-aliases.md`) — follow this pattern for new store-scoped resources rather than trusting the path param alone. Models use Beanie revisions (`use_revision`): any write that bypasses `save()` must set a new `revision_id` (see `soft_delete_update`), and a stale `save()` gives a 409.

### Migrations
Schema changes that touch existing data are Beanie free-fall migrations in `migrations/`, applied with `beanie migrate` (no transactions: the compose Mongo is standalone, so write them re-runnable). The compose `migrate` service is a one-shot (`python -m src.migrate`, building the connection string from the app settings like the app does) that the app waits for via `service_completed_successfully`. The first migration fills `refs` from `seo.slug` and swaps the old unique `seo.slug` indexes for the `refs` ones.

### FastAPI lifespan composition
`src/core/types.py::FastAPIServices` lets independent modules register their own async lifespan context managers (currently just Beanie/Mongo init in `src/db.py::use_beanie`) which get combined into one `AsyncExitStack`-based lifespan in `build_combined_lifespan()`. Add new startup/shutdown resources (caches, other clients) by registering a lifespan here rather than hand-rolling FastAPI `@app.on_event`.

### Generated Python client
`clients/python` is generated output (via `just generate-client`), driven by `openapi.json` (fetched via `get_openapi.py`) and `openapi-python-client-config.yaml`. Don't hand-edit files under `clients/python` — regenerate instead.

## Conventions

- Commit messages follow Conventional Commits (`feat:`, `fix:`, `chore:`, `refactor:`, `test:`, etc. — see README for the full list); releases are automated via release-please based on these.
- Ruff line length 120, double quotes, target py313. Docstrings are optional (`D100-D107` ignored) but when present follow Google style (see `split_path` in `src/core/utils.py` for the expected format).
- `mypy` runs via pre-commit against `.venv/bin/python`, not standalone — install hooks with `just pre-commit-install` before relying on it locally.
