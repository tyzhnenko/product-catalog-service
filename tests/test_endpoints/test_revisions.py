# ruff: noqa: S101, D100, D101, D102, D103
"""Optimistic concurrency: every write to a model changes its `revision_id`, and a stale `save()` is refused."""

import pytest
from beanie.exceptions import RevisionIdWasChanged
from bson import Binary, ObjectId

from src.db import init_db
from src.models.stores import StoreModel
from tests.test_endpoints.test_aliases import alias_url, make, put_alias
from tests.test_endpoints.test_refs import KINDS, Kind, Scope


@pytest.fixture
def scope(api_client) -> Scope:
    return Scope(api_client)


@pytest.fixture(params=list(KINDS))
def kind(request) -> Kind:
    return KINDS[request.param]


def stored(raw_db, collection: str, entity_id: str) -> dict:
    doc = raw_db[collection].find_one({"_id": ObjectId(entity_id)})
    assert doc is not None
    return doc


def revision(raw_db, collection: str, entity_id: str) -> Binary:
    return stored(raw_db, collection, entity_id)["revision_id"]


class TestRevisionIsStored:
    def test_created_entity_has_a_uuid_revision(self, scope, kind, raw_db):
        entity = make(scope, kind)

        stored_revision = revision(raw_db, kind.collection, entity["id"])

        assert isinstance(stored_revision, Binary)
        assert stored_revision.subtype == 4  # the standard UUID encoding, as Beanie writes it

    def test_put_alias_changes_the_revision(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        before = revision(raw_db, kind.collection, entity["id"])

        assert put_alias(scope, kind, "s-old", "s-current").status_code == 200

        after = revision(raw_db, kind.collection, entity["id"])
        assert isinstance(after, Binary)
        assert after.subtype == 4
        assert after != before

    def test_delete_alias_changes_the_revision(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        put_alias(scope, kind, "s-old", "s-current")
        before = revision(raw_db, kind.collection, entity["id"])

        response = scope.api_client.delete(alias_url(scope, kind, "/s-old"))

        assert response.status_code in (200, 204), response.text
        after = revision(raw_db, kind.collection, entity["id"])
        assert isinstance(after, Binary)
        assert after != before

    def test_update_changes_the_revision(self, scope, kind, raw_db):
        entity = make(scope, kind, "before")
        before = revision(raw_db, kind.collection, entity["id"])

        assert scope.set_slug(kind, entity["id"], "after").status_code == 200

        assert revision(raw_db, kind.collection, entity["id"]) != before


class TestCascadingDeletes:
    def seed(self, scope) -> dict[str, str]:
        """Create one entity of each kind that lives in a store, and return the ids by kind name."""
        ids = {name: make(scope, KINDS[name])["id"] for name in ("categories", "locations", "bundles", "variants")}
        return {**ids, "products": scope.product}

    def test_deleting_a_store_changes_the_revision_of_everything_in_it(self, scope, raw_db):
        ids = self.seed(scope)
        before = {name: revision(raw_db, name, entity_id) for name, entity_id in ids.items()}

        assert scope.api_client.delete(f"/api/v1/stores/{scope.store}").status_code in (200, 204)

        after = {name: revision(raw_db, name, entity_id) for name, entity_id in ids.items()}
        for name in ids:
            assert after[name] != before[name], name
            assert isinstance(after[name], Binary)
            assert after[name].subtype == 4

    def test_deleting_a_product_changes_the_revision_of_its_variants(self, scope, raw_db):
        variant = make(scope, KINDS["variants"])["id"]
        before = revision(raw_db, "variants", variant)

        assert scope.api_client.delete(f"/api/v1/products/{scope.store}/{scope.product}").status_code in (200, 204)

        after = revision(raw_db, "variants", variant)
        assert isinstance(after, Binary)
        assert after != before
        assert stored(raw_db, "variants", variant)["deleted_at"] is not None


class TestLegacyDocuments:
    def test_a_document_without_a_revision_still_updates(self, scope, kind, raw_db):
        entity = make(scope, kind, "before")
        raw_db[kind.collection].update_one({"_id": ObjectId(entity["id"])}, {"$unset": {"revision_id": ""}})
        assert "revision_id" not in stored(raw_db, kind.collection, entity["id"])

        response = scope.set_slug(kind, entity["id"], "after")

        assert response.status_code == 200, response.text
        assert isinstance(revision(raw_db, kind.collection, entity["id"]), Binary)

    def test_a_document_without_a_revision_still_takes_an_alias(self, scope, kind, raw_db):
        entity = make(scope, kind, "current")
        raw_db[kind.collection].update_one({"_id": ObjectId(entity["id"])}, {"$unset": {"revision_id": ""}})

        assert put_alias(scope, kind, "s-old", "s-current").status_code == 200
        assert isinstance(revision(raw_db, kind.collection, entity["id"]), Binary)


class TestNotInResponses:
    def test_revision_is_never_returned(self, scope, kind):
        created = make(scope, kind, "current")
        url = scope.url(kind, f"/{created['id']}")
        responses = [
            scope.api_client.get(url),
            scope.api_client.get(scope.url(kind) + ("/" if kind.collection == "stores" else "")),
            scope.api_client.get(url, params={"fields": "id,seo"}),
            scope.api_client.get(url, params={"fields": "-seo"}),
            scope.set_slug(kind, created["id"], "next"),
        ]

        assert "revision_id" not in created
        for response in responses:
            assert "revision_id" not in response.text, response.url


class TestRevisionConflict:
    async def test_stale_save_is_refused_by_the_model(self, mongodb, app_settings, raw_db):
        client = await init_db(app_settings)
        try:
            store = StoreModel(name="Stale", url="https://stale.example.com/")  # type: ignore[arg-type]
            await store.insert()
            loaded = await StoreModel.get(store.id)
            assert loaded is not None
            raw_db["stores"].update_one({"_id": store.id}, {"$set": {"revision_id": Binary(bytes(16), 4)}})

            loaded.name = "Overwritten"  # type: ignore[assignment]
            with pytest.raises(RevisionIdWasChanged):
                await loaded.save()

            assert stored(raw_db, "stores", str(store.id))["name"] == "Stale"
        finally:
            await client.close()

    def test_revision_conflict_is_a_409(self, scope, monkeypatch):
        async def stale_save(self, *args, **kwargs):
            raise RevisionIdWasChanged

        monkeypatch.setattr(StoreModel, "save", stale_save)

        response = scope.api_client.put(
            f"/api/v1/stores/{scope.store}", json={"name": "Renamed", "url": "https://renamed.example.com/"}
        )

        assert response.status_code == 409
        assert response.json() == {"detail": "The entity was changed concurrently; retry the request"}
