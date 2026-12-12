# ruff: noqa: S101, D100, D101, D102, D103
"""A Ref that is an Alias answers 308 on the routes of the types that resolve through `EntityKind.resolve`."""

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Mount

from test_endpoints.test_refs import KINDS as TEST_KINDS
from test_endpoints.test_refs import Kind, Scope

# the types whose services resolve their Refs through `EntityKind.resolve`
REDIRECTING = ("stores", "products", "categories", "locations", "bundles", "variants")
STORE_SCOPED = ("categories", "locations", "bundles")


@pytest.fixture
def scope(api_client) -> Scope:
    return Scope(api_client)


@pytest.fixture(params=REDIRECTING)
def kind(request) -> Kind:
    return TEST_KINDS[request.param]


def make(scope: Scope, kind: Kind, slug: str | None = None) -> dict:
    response = scope.create(kind, seo={"slug": slug} if slug else None)
    assert response.status_code == 200, response.text
    return response.json()


def label(kind: Kind) -> str:
    """Return a top-level field every type has, other than `id` and `seo`."""
    return "title" if kind.collection == "variants" else "name"


def add_alias(raw_db, kind: Kind, entity_id: str, alias: str) -> None:
    """Seed an Alias straight into `refs`: the alias API is not what is under test here."""
    result = raw_db[kind.collection].update_one({"_id": ObjectId(entity_id)}, {"$addToSet": {"refs": alias}})
    assert result.modified_count == 1


def request(scope: Scope, method: str, url: str, **kwargs):
    return scope.api_client.request(method, url, follow_redirects=False, **kwargs)


class TestAliasOnTheEntitySegment:
    def test_get_redirects_to_the_canonical_ref(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, "GET", scope.url(kind, "/s-old"))

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current")
        assert response.json() == {
            "detail": "Permanent Redirect",
            "id": entity["id"],
            "location": scope.url(kind, "/s-current"),
        }

    def test_old_slug_kept_by_an_update_redirects_to_the_new_slug(self, scope, kind):
        entity = make(scope, kind, "old")
        assert scope.set_slug(kind, entity["id"], "new", alias_old_slug=True).status_code == 200

        response = request(scope, "GET", scope.url(kind, "/s-old"))

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-new")
        assert response.json()["id"] == entity["id"]

    def test_client_follows_the_redirect_to_the_entity(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = scope.api_client.get(scope.url(kind, "/s-old"))

        assert response.status_code == 200
        assert response.json()["id"] == entity["id"]

    def test_query_string_is_kept(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, "GET", scope.url(kind, "/s-old") + "?fields=id&x=a%20b")

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current") + "?fields=id&x=a%20b"

    def test_object_id_alias_redirects(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        old_id = str(ObjectId())
        add_alias(raw_db, kind, entity["id"], old_id)

        response = request(scope, "GET", scope.url(kind, f"/{old_id}"))

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current")

    def test_redirect_goes_to_the_id_when_the_entity_has_no_slug(self, scope, kind, raw_db):
        entity = make(scope, kind)
        old_id = str(ObjectId())
        add_alias(raw_db, kind, entity["id"], old_id)

        response = request(scope, "GET", scope.url(kind, f"/{old_id}"))

        assert response.headers["location"] == scope.url(kind, f"/{entity['id']}")

    def test_update_through_an_alias_changes_nothing(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(
            scope, kind.update_method.upper(), scope.url(kind, "/s-old"), json={"seo": {"slug": "hijacked"}}
        )

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current")
        assert scope.api_client.get(scope.url(kind, "/s-current")).json()["id"] == entity["id"]
        assert scope.api_client.get(scope.url(kind, "/s-hijacked")).status_code == 404

    def test_delete_through_an_alias_changes_nothing(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, "DELETE", scope.url(kind, "/s-old"))

        assert response.status_code == 308
        assert scope.api_client.get(scope.url(kind, "/s-current")).status_code == 200

    def test_unknown_ref_is_404(self, scope, kind):
        make(scope, kind, "current")

        assert request(scope, "GET", scope.url(kind, "/s-nothing")).status_code == 404

    def test_unknown_object_id_is_404(self, scope, kind):
        make(scope, kind, "current")

        assert request(scope, "GET", scope.url(kind, f"/{ObjectId()}")).status_code == 404

    def test_live_slug_and_id_do_not_redirect(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        assert request(scope, "GET", scope.url(kind, "/s-current")).status_code == 200
        assert request(scope, "GET", scope.url(kind, f"/{entity['id']}")).status_code == 200

    def test_fields_read_through_an_alias_redirects(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, "GET", scope.url(kind, "/s-old") + "?fields=id")

        assert response.status_code == 308

    def test_fields_read_through_a_live_ref_returns_only_those_fields(self, scope, kind):
        make(scope, kind, "current")

        response = request(scope, "GET", scope.url(kind, "/s-current") + "?fields=id")

        assert response.status_code == 200
        assert set(response.json()) == {"id"}


class TestFieldsOnTheEntitySegment:
    """A `fields=` read tells a Slug from an Alias even when the selection leaves `seo` out."""

    def test_unknown_entity_returns_404(self, scope, kind):
        make(scope, kind, "current")
        query = f"?fields={label(kind)}"

        assert request(scope, "GET", scope.url(kind, "/s-missing") + query).status_code == 404
        assert request(scope, "GET", scope.url(kind, f"/{ObjectId()}") + query).status_code == 404

    def test_selection_without_seo_through_a_slug_alias_redirects(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")
        query = f"?fields={label(kind)}"

        response = request(scope, "GET", scope.url(kind, "/s-old") + query)

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current") + query

    def test_selection_without_seo_through_an_object_id_alias_redirects(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        old_id = str(ObjectId())
        add_alias(raw_db, kind, entity["id"], old_id)
        query = f"?fields={label(kind)}"

        response = request(scope, "GET", scope.url(kind, f"/{old_id}") + query)

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(kind, "/s-current") + query

    def test_selection_without_seo_through_the_live_refs_leaks_no_seo(self, scope, kind):
        entity = make(scope, kind, "current")

        for ref in ("s-current", entity["id"]):
            response = request(scope, "GET", scope.url(kind, f"/{ref}") + f"?fields={label(kind)}")

            assert response.status_code == 200
            assert set(response.json()) == {"id", label(kind)}

    def test_excluding_seo_returns_no_seo(self, scope, kind):
        make(scope, kind, "current")

        response = request(scope, "GET", scope.url(kind, "/s-current") + "?fields=-seo")

        assert response.status_code == 200
        assert "seo" not in response.json()
        assert "id" in response.json()

    def test_product_with_fields_still_includes_its_variants(self, scope):
        variant = scope.create(TEST_KINDS["variants"])
        assert variant.status_code == 200, variant.text

        # the variant lives under the scope's own product
        response = request(
            scope, "GET", f"/api/v1/products/{scope.store}/{scope.product}" + "?fields=name&include=variants"
        )

        assert response.status_code == 200
        body = response.json()
        assert set(body) == {"id", "name", "variants"}, body
        assert [v["id"] for v in body["variants"]] == [variant.json()["id"]]


class TestAuthAndValidationRunFirst:
    def test_wrong_key_is_401_before_the_redirect(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, "GET", scope.url(kind, "/s-old"), headers={"x-api-key": "wrong"})

        assert response.status_code == 401

    def test_read_only_key_on_a_write_route_through_an_alias_is_401(self, scope, kind, raw_db, app_settings):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")
        read_only = {"x-api-key": str(app_settings.auth.ro_x_api_key)}

        response = request(scope, "DELETE", scope.url(kind, "/s-old"), headers=read_only)

        assert response.status_code == 401
        assert scope.api_client.get(scope.url(kind, "/s-current")).json()["id"] == entity["id"]

    def test_invalid_body_through_an_alias_is_422(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        add_alias(raw_db, kind, entity["id"], "s-old")

        response = request(scope, kind.update_method.upper(), scope.url(kind, "/s-old"), json={"seo": 5})

        assert response.status_code == 422

    def test_a_segment_longer_than_a_slug_ref_is_422(self, scope, kind):
        response = request(scope, "GET", scope.url(kind, "/s-" + "a" * 513))

        assert response.status_code == 422


class TestAliasOnAParentSegment:
    def test_store_alias_on_a_list_route_keeps_the_query(self, scope, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", "/api/v1/products/s-old-store?limit=1")

        assert response.status_code == 308
        assert response.headers["location"] == f"/api/v1/products/{scope.store}?limit=1"
        assert response.json()["id"] == scope.store

    def test_store_alias_on_post_create_creates_nothing(self, scope, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")
        before = scope.api_client.get(f"/api/v1/products/{scope.store}").json()["items"]

        response = request(scope, "POST", "/api/v1/products/s-old-store?a=1", json={"name": "Nope", "tags": []})

        assert response.status_code == 308
        assert response.headers["location"] == f"/api/v1/products/{scope.store}?a=1"
        assert scope.api_client.get(f"/api/v1/products/{scope.store}").json()["items"] == before

    def test_store_alias_in_a_product_path(self, scope, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", f"/api/v1/products/s-old-store/{scope.product}")

        assert response.status_code == 308
        assert response.headers["location"] == f"/api/v1/products/{scope.store}/{scope.product}"
        assert response.json()["id"] == scope.store

    def test_store_and_product_alias_are_fixed_in_one_redirect(self, scope, raw_db):
        assert scope.set_slug(TEST_KINDS["stores"], scope.store, "st").status_code == 200
        assert scope.set_slug(TEST_KINDS["products"], scope.product, "prod").status_code == 200
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-st")
        add_alias(raw_db, TEST_KINDS["products"], scope.product, "s-old-prod")

        response = request(scope, "PATCH", "/api/v1/products/s-old-st/s-old-prod", json={})

        assert response.status_code == 308
        assert response.headers["location"] == "/api/v1/products/s-st/s-prod"
        assert response.json()["id"] == scope.product

    def test_unknown_product_under_an_aliased_store_is_404(self, scope, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        assert request(scope, "GET", "/api/v1/products/s-old-store/s-nothing").status_code == 404

    def test_alias_of_another_store_does_not_scope_the_product(self, scope, api_client, raw_db):
        other = Scope(api_client, other=True)
        add_alias(raw_db, TEST_KINDS["products"], other.product, "s-elsewhere")

        assert request(scope, "GET", f"/api/v1/products/{scope.store}/s-elsewhere").status_code == 404


class TestVariantPaths:
    @pytest.fixture
    def named(self, scope, raw_db):
        """Create a slugged store, product and variant, the product and variant with an Alias each."""
        stores, products, variants = TEST_KINDS["stores"], TEST_KINDS["products"], TEST_KINDS["variants"]
        assert scope.set_slug(stores, scope.store, "st").status_code == 200
        assert scope.set_slug(products, scope.product, "prod").status_code == 200
        variant = make(scope, variants, "var")
        add_alias(raw_db, products, scope.product, "s-old-product")
        add_alias(raw_db, variants, variant["id"], "s-old-var")
        return variant

    def test_product_alias_rewrites_only_the_product_segment(self, scope, named):
        response = request(scope, "GET", "/api/v1/variants/s-st/s-old-product/s-var")

        assert response.status_code == 308
        assert response.headers["location"] == "/api/v1/variants/s-st/s-prod/s-var"
        assert response.json()["id"] == scope.product

    def test_product_and_variant_alias_rewrite_both_in_one_redirect(self, scope, named):
        response = request(scope, "PATCH", "/api/v1/variants/s-st/s-old-product/s-old-var", json={})

        assert response.status_code == 308
        assert response.headers["location"] == "/api/v1/variants/s-st/s-prod/s-var"
        assert response.json()["id"] == named["id"]

    def test_product_alias_with_an_unknown_variant_is_404(self, scope, named):
        assert request(scope, "GET", "/api/v1/variants/s-st/s-old-product/s-missing").status_code == 404

    def test_unknown_product_is_404_even_with_a_variant_alias(self, scope, named):
        assert request(scope, "GET", "/api/v1/variants/s-st/s-missing/s-old-var").status_code == 404

    def test_product_alias_on_the_variant_list(self, scope, named):
        response = request(scope, "GET", "/api/v1/variants/s-st/s-old-product?limit=1")

        assert response.status_code == 308
        assert response.headers["location"] == "/api/v1/variants/s-st/s-prod?limit=1"

    def test_store_alias_on_the_variant_list(self, scope, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", f"/api/v1/variants/s-old-store/{scope.product}")

        assert response.status_code == 308
        assert response.headers["location"] == f"/api/v1/variants/{scope.store}/{scope.product}"

    def test_product_alias_on_create_creates_nothing(self, scope, named):
        before = scope.api_client.get(f"/api/v1/variants/{scope.store}/{scope.product}").json()["items"]

        response = request(scope, "POST", "/api/v1/variants/s-st/s-old-product", json={"title": "Nope"})

        assert response.status_code == 308
        assert scope.api_client.get(f"/api/v1/variants/{scope.store}/{scope.product}").json()["items"] == before

    def test_deleting_a_product_frees_the_aliases_of_its_variants(self, scope, raw_db):
        variants = TEST_KINDS["variants"]
        first = make(scope, variants, "var")
        add_alias(raw_db, variants, first["id"], "s-old-var")
        deleted = scope.api_client.delete(f"/api/v1/products/{scope.store}/{scope.product}")
        assert deleted.status_code == 204

        # a live twin under the same product would hit the unique index on (store, product, refs) if the
        # soft-deleted variant still held its Refs
        stored = raw_db[variants.collection].find_one({"_id": ObjectId(first["id"])})
        assert stored["deleted_at"] is not None
        twin = {**stored, "_id": ObjectId(), "deleted_at": None}
        raw_db[variants.collection].insert_one(twin)

        assert raw_db[variants.collection].count_documents({"refs": "s-old-var", "deleted_at": None}) == 1


class TestAliasOnTheStoreSegmentOfStoreScopedTypes:
    @pytest.fixture(params=STORE_SCOPED)
    def scoped(self, request) -> Kind:
        return TEST_KINDS[request.param]

    def test_list_route_redirects_and_keeps_the_query(self, scope, scoped, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", scope.url(scoped).replace(scope.store, "s-old-store") + "?limit=1")

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(scoped) + "?limit=1"
        assert response.json()["id"] == scope.store

    def test_create_redirects_and_creates_nothing(self, scope, scoped, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "POST", scope.url(scoped).replace(scope.store, "s-old-store"), json=scoped.payload(1))

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(scoped)
        assert scope.api_client.get(scope.url(scoped)).json()["items"] == []

    def test_entity_route_redirects(self, scope, scoped, raw_db):
        entity = make(scope, scoped)
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", scope.url(scoped, f"/{entity['id']}").replace(scope.store, "s-old-store"))

        assert response.status_code == 308
        assert response.headers["location"] == scope.url(scoped, f"/{entity['id']}")

    def test_unknown_entity_under_an_aliased_store_is_404(self, scope, scoped, raw_db):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-store")

        response = request(scope, "GET", scope.url(scoped, "/s-nothing").replace(scope.store, "s-old-store"))

        assert response.status_code == 404


class TestLocation:
    """The handler counts `{singular}_id` params from the end of the path, so a proxy prefix doesn't shift them."""

    def test_keeps_a_path_prefix_in_front_of_the_route(self, scope, raw_db, api_client):
        add_alias(raw_db, TEST_KINDS["stores"], scope.store, "s-old-st")
        add_alias(raw_db, TEST_KINDS["products"], scope.product, "s-old-prod")
        proxied = TestClient(
            Starlette(routes=[Mount("/proxy/catalog", app=api_client.app)]), headers=dict(api_client.headers)
        )
        proxied.portal = api_client.portal  # Mongo's async client is bound to the loop the app started in

        response = proxied.get("/proxy/catalog/api/v1/products/s-old-st/s-old-prod?a=1", follow_redirects=False)

        assert response.status_code == 308
        assert response.headers["location"] == f"/proxy/catalog/api/v1/products/{scope.store}/{scope.product}?a=1"


class TestOpenApi:
    @pytest.fixture
    def paths(self, api_client) -> dict:
        return api_client.get("/openapi.json").json()["paths"]

    def test_store_and_product_routes_with_a_ref_document_the_308(self, paths):
        missing = []
        for path, operations in paths.items():
            prefixes = tuple(f"/api/v1/{name}/" for name in REDIRECTING)
            if not path.startswith(prefixes) or path == "/api/v1/stores/":
                continue
            for method, operation in operations.items():
                content = operation["responses"].get("308", {}).get("content", {})
                ref = content.get("application/json", {}).get("schema", {}).get("$ref")
                if ref != "#/components/schemas/AliasRedirect":
                    missing.append(f"{method.upper()} {path}")
        assert missing == []

    def test_alias_routes_document_the_308_except_the_stores_ones(self, paths):
        documented, undocumented = [], []
        for path, operations in paths.items():
            if not path.startswith("/api/v1/aliases/"):
                continue
            for method, operation in operations.items():
                content = operation["responses"].get("308", {}).get("content", {})
                ref = content.get("application/json", {}).get("schema", {}).get("$ref")
                has_location = "Location" in operation["responses"].get("308", {}).get("headers", {})
                is_stores = path.startswith("/api/v1/aliases/stores")
                if is_stores and "308" in operation["responses"]:
                    documented.append(f"{method.upper()} {path}")
                if not is_stores and (ref != "#/components/schemas/AliasRedirect" or not has_location):
                    undocumented.append(f"{method.upper()} {path}")
        assert documented == []
        assert undocumented == []

    def test_the_stores_root_does_not(self, paths):
        for operation in paths["/api/v1/stores/"].values():
            assert "308" not in operation["responses"]

    def test_the_308_documents_the_location_header(self, paths):
        response = paths["/api/v1/stores/{store_id}"]["get"]["responses"]["308"]

        assert "Location" in response["headers"]

    def test_schema_has_detail_id_and_location(self, api_client):
        schema = api_client.get("/openapi.json").json()["components"]["schemas"]["AliasRedirect"]

        assert set(schema["properties"]) == {"detail", "id", "location"}
