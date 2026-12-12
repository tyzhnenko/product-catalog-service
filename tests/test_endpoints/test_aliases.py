# ruff: noqa: S101, D100, D101, D102, D103
"""The `/aliases/{type}/...` endpoints, run against all six entity types."""

import pytest
from bson import ObjectId

from test_endpoints.test_refs import KINDS, Kind, Scope


@pytest.fixture
def scope(api_client) -> Scope:
    return Scope(api_client)


@pytest.fixture(params=list(KINDS))
def kind(request) -> Kind:
    return KINDS[request.param]


@pytest.fixture(params=[name for name in KINDS if name != "stores"])
def scoped_kind(request) -> Kind:
    """Return a kind that lives under a parent, so it has a scope to be isolated in (stores have none)."""
    return KINDS[request.param]


def alias_url(scope: Scope, kind: Kind, suffix: str = "") -> str:
    return scope.url(kind, suffix).replace("/api/v1", "/api/v1/aliases", 1)


def make(scope: Scope, kind: Kind, slug: str | None = None) -> dict:
    response = scope.create(kind, seo={"slug": slug} if slug else None)
    assert response.status_code == 200, response.text
    return response.json()


def put_alias(scope: Scope, kind: Kind, alias: str, target: str):
    return scope.api_client.put(alias_url(scope, kind, f"/{alias}"), json={"target": target})


def group(scope: Scope, kind: Kind, ref: str):
    return scope.api_client.get(alias_url(scope, kind, f"/{ref}"))


class TestGetAliasGroup:
    def test_same_group_for_slug_id_and_alias(self, scope, kind):
        entity = make(scope, kind, "current")
        assert put_alias(scope, kind, "s-old", "s-current").status_code == 200
        expected = {"target": {"id": entity["id"], "ref": "s-current"}, "aliases": ["s-old"]}

        for ref in ("s-current", entity["id"], "s-old"):
            response = group(scope, kind, ref)
            assert response.status_code == 200, response.text
            assert response.json() == expected

    def test_canonical_ref_is_the_id_without_a_slug(self, scope, kind):
        entity = make(scope, kind)

        response = group(scope, kind, entity["id"])

        assert response.json() == {"target": {"id": entity["id"], "ref": entity["id"]}, "aliases": []}

    def test_unknown_ref_returns_404(self, scope, kind):
        make(scope, kind, "exists")

        assert group(scope, kind, "s-missing").status_code == 404
        assert group(scope, kind, str(ObjectId())).status_code == 404

    def test_unknown_parent_returns_404(self, scope, scoped_kind):
        entity = make(scope, scoped_kind, "x")
        broken = alias_url(scope, scoped_kind, f"/{entity['id']}").replace(scope.store, str(ObjectId()))

        assert scope.api_client.get(broken).status_code == 404


class TestPutAlias:
    def test_adds_an_alias_and_returns_the_group(self, scope, kind):
        entity = make(scope, kind, "current")

        response = put_alias(scope, kind, "s-old", entity["id"])

        assert response.status_code == 200, response.text
        assert response.json() == {"target": {"id": entity["id"], "ref": "s-current"}, "aliases": ["s-old"]}

    def test_adding_an_existing_alias_is_a_no_op(self, scope, kind):
        make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")

        response = put_alias(scope, kind, "s-old", "s-current")

        assert response.status_code == 200
        assert response.json()["aliases"] == ["s-old"]

    def test_object_id_alias(self, scope, kind):
        entity = make(scope, kind, "current")
        alias = str(ObjectId())

        assert put_alias(scope, kind, alias, "s-current").status_code == 200

        response = group(scope, kind, alias)
        assert response.json() == {"target": {"id": entity["id"], "ref": "s-current"}, "aliases": [alias]}

    def test_object_id_alias_is_lowercased(self, scope, kind):
        entity = make(scope, kind, "current")
        alias = str(ObjectId())

        response = put_alias(scope, kind, alias.upper(), "s-current")

        assert response.status_code == 200, response.text
        assert response.json() == {"target": {"id": entity["id"], "ref": "s-current"}, "aliases": [alias]}

    def test_target_may_be_an_alias(self, scope, kind):
        entity = make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")

        response = put_alias(scope, kind, "s-older", "s-old")

        assert response.status_code == 200, response.text
        assert response.json() == {
            "target": {"id": entity["id"], "ref": "s-current"},
            "aliases": ["s-old", "s-older"],
        }

    def test_slug_of_another_entity_returns_409(self, scope, kind):
        make(scope, kind, "taken")
        other = make(scope, kind, "other")

        assert put_alias(scope, kind, "s-taken", other["id"]).status_code == 409

    def test_alias_of_another_entity_returns_409(self, scope, kind):
        make(scope, kind, "first")
        other = make(scope, kind, "second")
        put_alias(scope, kind, "s-shared", "s-first")

        assert put_alias(scope, kind, "s-shared", other["id"]).status_code == 409

    def test_object_id_alias_of_another_entity_says_alias_not_slug(self, scope, kind):
        make(scope, kind, "first")
        other = make(scope, kind, "second")
        alias = str(ObjectId())
        put_alias(scope, kind, alias, "s-first")

        response = put_alias(scope, kind, alias, other["id"])

        assert response.status_code == 409
        assert response.json()["detail"] == "Alias is already in use as a slug or alias of another entity"

    def test_own_slug_returns_409(self, scope, kind):
        make(scope, kind, "current")

        assert put_alias(scope, kind, "s-current", "s-current").status_code == 409

    def test_live_id_returns_409(self, scope, kind):
        entity = make(scope, kind, "current")
        other = make(scope, kind, "other")

        assert put_alias(scope, kind, other["id"], "s-current").status_code == 409
        assert put_alias(scope, kind, entity["id"], "s-current").status_code == 409

    def test_unknown_target_returns_404(self, scope, kind):
        make(scope, kind, "current")

        assert put_alias(scope, kind, "s-old", "s-missing").status_code == 404
        assert put_alias(scope, kind, "s-old", str(ObjectId())).status_code == 404

    def test_unknown_parent_returns_404(self, scope, scoped_kind):
        make(scope, scoped_kind, "current")
        broken = alias_url(scope, scoped_kind, "/s-old").replace(scope.store, str(ObjectId()))

        assert scope.api_client.put(broken, json={"target": "s-current"}).status_code == 404
        assert group(scope, scoped_kind, "s-current").json()["aliases"] == []

    @pytest.mark.parametrize("alias", ["s-", "x" * 30, "s-" + "a" * 513, "abc"])
    def test_malformed_alias_returns_422(self, scope, kind, alias):
        make(scope, kind, "current")

        assert put_alias(scope, kind, alias, "s-current").status_code == 422

    def test_malformed_target_returns_422(self, scope, kind):
        make(scope, kind, "current")

        assert put_alias(scope, kind, "s-old", "nonsense").status_code == 422

    def test_alias_cannot_be_moved_without_deleting_it_first(self, scope, kind):
        make(scope, kind, "first")
        make(scope, kind, "second")
        put_alias(scope, kind, "s-old", "s-first")

        assert put_alias(scope, kind, "s-old", "s-second").status_code == 409
        assert scope.api_client.delete(alias_url(scope, kind, "/s-old")).status_code == 204
        assert put_alias(scope, kind, "s-old", "s-second").status_code == 200

    def test_aliases_do_not_clash_across_scopes(self, api_client, scope, scoped_kind):
        make(scope, scoped_kind, "current")
        put_alias(scope, scoped_kind, "s-old", "s-current")
        other_scope = Scope(api_client, other=True)
        make(other_scope, scoped_kind, "current")

        assert put_alias(other_scope, scoped_kind, "s-old", "s-current").status_code == 200


class TestDeleteAlias:
    def test_removes_the_alias(self, scope, kind):
        make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")

        response = scope.api_client.delete(alias_url(scope, kind, "/s-old"))

        assert response.status_code == 204
        assert group(scope, kind, "s-old").status_code == 404
        assert group(scope, kind, "s-current").json()["aliases"] == []

    def test_not_an_alias_returns_404(self, scope, kind):
        entity = make(scope, kind, "current")

        assert scope.api_client.delete(alias_url(scope, kind, "/s-missing")).status_code == 404
        assert scope.api_client.delete(alias_url(scope, kind, "/s-current")).status_code == 404
        assert scope.api_client.delete(alias_url(scope, kind, f"/{entity['id']}")).status_code == 404
        assert group(scope, kind, "s-current").status_code == 200

    def test_unknown_parent_returns_404(self, scope, scoped_kind):
        make(scope, scoped_kind, "current")
        put_alias(scope, scoped_kind, "s-old", "s-current")
        broken = alias_url(scope, scoped_kind, "/s-old").replace(scope.store, str(ObjectId()))

        assert scope.api_client.delete(broken).status_code == 404
        assert group(scope, scoped_kind, "s-current").json()["aliases"] == ["s-old"]


class TestAliasWrites:
    """`refs` and `updated_at` are internal to the stored document, so they are read back from it."""

    def stored(self, raw_db, kind, entity_id) -> dict:
        doc = raw_db[kind.collection].find_one({"_id": ObjectId(entity_id)})
        assert doc is not None
        return doc

    def test_adding_an_alias_bumps_updated_at(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        before = self.stored(raw_db, kind, entity["id"])["updated_at"]

        assert put_alias(scope, kind, "s-old", "s-current").status_code == 200

        assert self.stored(raw_db, kind, entity["id"])["updated_at"] > before

    def test_removing_an_alias_bumps_updated_at(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")
        before = self.stored(raw_db, kind, entity["id"])["updated_at"]

        assert scope.api_client.delete(alias_url(scope, kind, "/s-old")).status_code == 204

        stored = self.stored(raw_db, kind, entity["id"])
        assert stored["updated_at"] > before
        assert stored["refs"] == ["s-current"]

    def test_removing_the_last_alias_of_a_slugless_entity_unsets_refs(self, scope, kind, raw_db):
        entity = make(scope, kind)
        put_alias(scope, kind, "s-old", entity["id"])
        assert self.stored(raw_db, kind, entity["id"])["refs"] == ["s-old"]

        assert scope.api_client.delete(alias_url(scope, kind, "/s-old")).status_code == 204

        assert "refs" not in self.stored(raw_db, kind, entity["id"])


class TestListAliasGroups:
    def test_lists_only_entities_with_aliases(self, scope, kind):
        with_alias = make(scope, kind, "with-alias")
        make(scope, kind, "plain")
        make(scope, kind)
        put_alias(scope, kind, "s-old", "s-with-alias")
        put_alias(scope, kind, "s-older", "s-with-alias")

        response = scope.api_client.get(alias_url(scope, kind))

        assert response.status_code == 200, response.text
        body = response.json()
        assert body["total"] == 1
        assert body["items"] == [
            {"target": {"id": with_alias["id"], "ref": "s-with-alias"}, "aliases": ["s-old", "s-older"]}
        ]

    def test_is_paginated(self, scope, kind):
        for n in range(3):
            make(scope, kind, f"e{n}")
            put_alias(scope, kind, f"s-a{n}", f"s-e{n}")

        first = scope.api_client.get(alias_url(scope, kind), params={"limit": 2}).json()
        second = scope.api_client.get(alias_url(scope, kind), params={"limit": 2, "after": first["end_cursor"]}).json()

        assert [item["target"]["ref"] for item in first["items"]] == ["s-e0", "s-e1"]
        assert first["has_next"] is True
        assert [item["target"]["ref"] for item in second["items"]] == ["s-e2"]

    def test_empty_scope_returns_an_empty_page(self, scope, kind):
        response = scope.api_client.get(alias_url(scope, kind))

        assert response.status_code == 200
        assert response.json()["items"] == []

    def test_unknown_parent_returns_404(self, scope, scoped_kind):
        broken = alias_url(scope, scoped_kind).replace(scope.store, str(ObjectId()))

        assert scope.api_client.get(broken).status_code == 404

    def test_does_not_list_other_scopes(self, api_client, scope, scoped_kind):
        make(scope, scoped_kind, "current")
        put_alias(scope, scoped_kind, "s-old", "s-current")
        other_scope = Scope(api_client, other=True)

        assert api_client.get(alias_url(other_scope, scoped_kind)).json()["items"] == []


class TestSoftDelete:
    def test_aliases_are_gone_and_can_be_reused(self, scope, kind):
        entity = make(scope, kind, "current")
        other = make(scope, kind, "other")
        put_alias(scope, kind, "s-old", "s-current")
        scope.api_client.delete(scope.url(kind, f"/{entity['id']}"))

        assert group(scope, kind, "s-old").status_code == 404
        assert scope.api_client.get(alias_url(scope, kind)).json()["items"] == []
        assert put_alias(scope, kind, "s-old", other["id"]).status_code == 200

    def test_deleting_a_product_frees_its_variants_aliases(self, scope):
        variants = KINDS["variants"]
        make(scope, variants, "v")
        put_alias(scope, variants, "s-old-v", "s-v")
        scope.api_client.delete(f"/api/v1/products/{scope.store}/{scope.product}")

        assert group(scope, variants, "s-old-v").status_code == 404


class TestAuth:
    def test_read_only_key_can_read_but_not_write(self, scope, kind, app_settings):
        make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")
        headers = {"x-api-key": str(app_settings.auth.ro_x_api_key)}

        assert scope.api_client.get(alias_url(scope, kind, "/s-old"), headers=headers).status_code == 200
        assert scope.api_client.get(alias_url(scope, kind), headers=headers).status_code == 200
        put = scope.api_client.put(alias_url(scope, kind, "/s-new"), json={"target": "s-current"}, headers=headers)
        assert put.status_code in (401, 403)
        delete = scope.api_client.delete(alias_url(scope, kind, "/s-old"), headers=headers)
        assert delete.status_code in (401, 403)


class TestParentAlias:
    """An Alias in a parent segment answers 308 on every method; stores have no parent segment."""

    @pytest.fixture(params=[(name, "store") for name in KINDS if name != "stores"] + [("variants", "product")])
    def parent(self, request) -> tuple[Kind, str]:
        name, segment = request.param
        return KINDS[name], segment

    def alias_parent(self, scope, raw_db, parent: tuple[Kind, str], suffix: str) -> tuple[str, str]:
        """Give the parent of `scope` an Alias; return the URL using it and the URL a redirect must point to."""
        kind, segment = parent
        collection, entity_id = ("stores", scope.store) if segment == "store" else ("products", scope.product)
        alias = f"s-old-{segment}"
        result = raw_db[collection].update_one({"_id": ObjectId(entity_id)}, {"$addToSet": {"refs": alias}})
        assert result.modified_count == 1
        canonical = alias_url(scope, kind, suffix)
        return canonical.replace(entity_id, alias), canonical

    @pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
    def test_redirects_to_the_canonical_parent(self, scope, parent, method, raw_db):
        kind, _ = parent
        make(scope, kind, "current")
        url, canonical = self.alias_parent(scope, raw_db, parent, "/s-new")
        kwargs = {"json": {"target": "s-current"}} if method == "PUT" else {}

        response = scope.api_client.request(method, url, follow_redirects=False, **kwargs)

        assert response.status_code == 308
        assert response.headers["location"] == canonical
        assert response.json()["detail"] == "Permanent Redirect"
        assert group(scope, kind, "s-new").status_code == 404  # nothing was executed

    def test_list_redirects_to_the_canonical_parent(self, scope, parent, raw_db):
        kind, _ = parent
        url, canonical = self.alias_parent(scope, raw_db, parent, "")

        response = scope.api_client.get(url, follow_redirects=False)

        assert response.status_code == 308
        assert response.headers["location"] == canonical

    def test_redirect_keeps_the_query_string(self, scope, parent, raw_db):
        kind, _ = parent
        url, canonical = self.alias_parent(scope, raw_db, parent, "")

        response = scope.api_client.get(url + "?limit=2", follow_redirects=False)

        assert response.headers["location"] == canonical + "?limit=2"
