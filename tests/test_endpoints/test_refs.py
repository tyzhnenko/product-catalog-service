# ruff: noqa: S101, D100, D101, D102, D103
"""Slug uniqueness and slug lookup are backed by the internal `refs` array of each document."""

from collections.abc import Callable
from dataclasses import dataclass

import pytest


@dataclass(frozen=True)
class Kind:
    collection: str
    path: str  # `{store}` / `{product}` are filled in by `Scope.url`
    payload: Callable[[int], dict]  # the n-th entity: every one is distinct apart from its slug
    update_method: str  # HTTP verb of the update route


KINDS = {
    "stores": Kind("stores", "/stores", lambda n: {"name": f"S {n}", "url": f"https://s{n}.example.com/"}, "put"),
    "categories": Kind("categories", "/categories/{store}", lambda n: {"name": f"C {n}", "path": f"/c{n}"}, "put"),
    "locations": Kind("locations", "/locations/{store}", lambda n: {"name": f"L {n}"}, "put"),
    "products": Kind("products", "/products/{store}", lambda n: {"name": f"P {n}", "tags": []}, "patch"),
    "variants": Kind(
        "variants",
        "/variants/{store}/{product}",
        lambda n: {"title": f"V {n}", "options": [{"name": "Size", "value": str(n)}]},
        "patch",
    ),
    "bundles": Kind("bundles", "/bundles/{store}", lambda n: {"name": f"B {n}"}, "patch"),
}


class Scope:
    """A store (and a product, for variants) that the entities under test are created in."""

    def __init__(self, api_client, other: bool = False):
        self.api_client = api_client
        self.counter = 0
        suffix = "other" if other else "main"
        store = api_client.post(
            "/api/v1/stores/", json={"name": f"Scope {suffix}", "url": f"https://scope-{suffix}.example.com/"}
        )
        self.store = store.json()["id"]
        product = api_client.post(f"/api/v1/products/{self.store}", json={"name": "Scope product", "tags": []})
        self.product = product.json()["id"]

    def url(self, kind: Kind, suffix: str = "") -> str:
        return "/api/v1" + kind.path.format(store=self.store, product=self.product) + suffix

    def create(self, kind: Kind, seo: dict | None = None):
        self.counter += 1
        payload = kind.payload(self.counter)
        if seo is not None:
            payload["seo"] = seo
        # POST on the collection root needs the trailing slash for stores only
        return self.api_client.post(self.url(kind) + ("/" if kind.collection == "stores" else ""), json=payload)

    def set_slug(self, kind: Kind, entity_id: str, slug: str | None, alias_old_slug: bool | None = None):
        params = {} if alias_old_slug is None else {"alias_old_slug": alias_old_slug}
        return getattr(self.api_client, kind.update_method)(
            self.url(kind, f"/{entity_id}"), json={"seo": {"slug": slug}}, params=params
        )


@pytest.fixture
def scope(api_client) -> Scope:
    return Scope(api_client)


@pytest.fixture(params=list(KINDS))
def kind(request) -> Kind:
    return KINDS[request.param]


class TestSlugUniqueness:
    def test_entities_without_slug_do_not_conflict(self, scope, kind):
        first = scope.create(kind, seo={"slug": None})
        second = scope.create(kind, seo={"slug": None})
        third = scope.create(kind)

        assert first.status_code == 200, first.text
        assert second.status_code == 200, second.text
        assert third.status_code == 200, third.text

    def test_duplicate_slug_in_same_scope_returns_409(self, scope, kind):
        assert scope.create(kind, seo={"slug": "taken"}).status_code == 200

        response = scope.create(kind, seo={"slug": "taken"})

        assert response.status_code == 409
        assert response.json()["detail"] == "Slug is already in use as a slug or alias of another entity"

    def test_slug_is_freed_by_soft_delete(self, scope, kind):
        first = scope.create(kind, seo={"slug": "reusable"}).json()
        assert scope.api_client.delete(scope.url(kind, f"/{first['id']}")).status_code in (200, 204)

        assert scope.create(kind, seo={"slug": "reusable"}).status_code == 200

    def test_updating_to_the_slug_of_another_entity_returns_409(self, scope, kind):
        scope.create(kind, seo={"slug": "taken"})
        other = scope.create(kind, seo={"slug": "mine"}).json()

        response = scope.set_slug(kind, other["id"], "taken")

        assert response.status_code == 409
        assert "slug" in response.json()["detail"].lower()
        assert "alias" in response.json()["detail"].lower()


class TestSlugLookup:
    def test_get_by_slug_returns_the_entity(self, scope, kind):
        created = scope.create(kind, seo={"slug": "lookup-me"}).json()

        response = scope.api_client.get(scope.url(kind, "/s-lookup-me"))

        assert response.status_code == 200
        assert response.json()["id"] == created["id"]

    def test_get_by_unknown_slug_returns_404(self, scope, kind):
        scope.create(kind, seo={"slug": "exists"})

        assert scope.api_client.get(scope.url(kind, "/s-missing")).status_code == 404

    def test_renamed_slug_no_longer_resolves(self, scope, kind):
        created = scope.create(kind, seo={"slug": "before"}).json()
        update = scope.set_slug(kind, created["id"], "after")
        assert update.status_code == 200, update.text

        assert scope.api_client.get(scope.url(kind, "/s-before")).status_code == 404
        assert scope.api_client.get(scope.url(kind, "/s-after")).json()["id"] == created["id"]


class TestRefsStorage:
    """`refs` is internal, so it can only be observed in the stored document."""

    def stored_refs(self, raw_db, kind, entity_id):
        from bson import ObjectId

        doc = raw_db[kind.collection].find_one({"_id": ObjectId(entity_id)})
        assert doc is not None
        return doc.get("refs", "<unset>")

    def test_refs_holds_the_slug_in_url_form(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "stored"}).json()

        assert self.stored_refs(raw_db, kind, created["id"]) == ["s-stored"]

    def test_refs_is_unset_without_a_slug(self, scope, kind, raw_db):
        with_null = scope.create(kind, seo={"slug": None}).json()
        without_seo = scope.create(kind).json()

        assert self.stored_refs(raw_db, kind, with_null["id"]) == "<unset>"
        assert self.stored_refs(raw_db, kind, without_seo["id"]) == "<unset>"

    def test_refs_follows_a_slug_change(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "one"}).json()

        scope.set_slug(kind, created["id"], "two")
        assert self.stored_refs(raw_db, kind, created["id"]) == ["s-two"]

        scope.set_slug(kind, created["id"], None)
        assert self.stored_refs(raw_db, kind, created["id"]) == "<unset>"

    def test_refs_is_not_returned_by_the_api(self, scope, kind):
        created = scope.create(kind, seo={"slug": "hidden"}).json()

        assert "refs" not in created
        assert "refs" not in scope.api_client.get(scope.url(kind, f"/{created['id']}")).json()


class TestAliasOldSlug:
    """`refs` is internal, so Aliases are observed in (and seeded into) the stored document."""

    def refs(self, raw_db, kind, entity_id):
        from bson import ObjectId

        doc = raw_db[kind.collection].find_one({"_id": ObjectId(entity_id)})
        assert doc is not None
        return sorted(doc.get("refs", []))

    def add_alias(self, raw_db, kind, entity_id, alias):
        from bson import ObjectId

        raw_db[kind.collection].update_one({"_id": ObjectId(entity_id)}, {"$addToSet": {"refs": f"s-{alias}"}})

    def test_flag_keeps_the_old_slug_as_an_alias(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "old"}).json()

        response = scope.set_slug(kind, created["id"], "new", alias_old_slug=True)

        assert response.status_code == 200, response.text
        assert response.json()["seo"]["slug"] == "new"
        assert self.refs(raw_db, kind, created["id"]) == ["s-new", "s-old"]

    def test_without_the_flag_the_old_slug_is_gone(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "old"}).json()

        scope.set_slug(kind, created["id"], "new")
        scope.set_slug(kind, created["id"], "newer", alias_old_slug=False)

        assert self.refs(raw_db, kind, created["id"]) == ["s-newer"]

    def test_flag_applies_to_a_null_slug(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "old"}).json()

        response = scope.set_slug(kind, created["id"], None, alias_old_slug=True)

        assert response.status_code == 200, response.text
        assert self.refs(raw_db, kind, created["id"]) == ["s-old"]

    def test_flag_without_a_slug_change_is_a_noop(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "same"}).json()

        scope.set_slug(kind, created["id"], "same", alias_old_slug=True)

        assert self.refs(raw_db, kind, created["id"]) == ["s-same"]

    def test_flag_without_a_previous_slug_is_a_noop(self, scope, kind, raw_db):
        created = scope.create(kind).json()

        response = scope.set_slug(kind, created["id"], "first", alias_old_slug=True)

        assert response.status_code == 200, response.text
        assert self.refs(raw_db, kind, created["id"]) == ["s-first"]

    def test_back_and_forth_leaves_the_other_slug_as_an_alias(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "a"}).json()

        assert scope.set_slug(kind, created["id"], "b", alias_old_slug=True).status_code == 200
        assert scope.set_slug(kind, created["id"], "a", alias_old_slug=True).status_code == 200

        assert self.refs(raw_db, kind, created["id"]) == ["s-a", "s-b"]

    def test_taking_back_an_own_alias_uses_it_up(self, scope, kind, raw_db):
        created = scope.create(kind, seo={"slug": "current"}).json()
        self.add_alias(raw_db, kind, created["id"], "former")

        response = scope.set_slug(kind, created["id"], "former")

        assert response.status_code == 200, response.text
        assert self.refs(raw_db, kind, created["id"]) == ["s-former"]

    def test_alias_of_another_entity_returns_409(self, scope, kind, raw_db):
        holder = scope.create(kind, seo={"slug": "holder"}).json()
        self.add_alias(raw_db, kind, holder["id"], "reserved")
        other = scope.create(kind, seo={"slug": "mine"}).json()

        response = scope.set_slug(kind, other["id"], "reserved")

        assert response.status_code == 409
        assert "alias" in response.json()["detail"].lower()
        assert self.refs(raw_db, kind, other["id"]) == ["s-mine"]
