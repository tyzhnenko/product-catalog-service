# ruff: noqa: S101, S603, D100, D101, D102, D103
"""The first migration fills `refs` from `seo.slug` and swaps the old slug indexes for the `refs` ones."""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from bson import ObjectId
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

REPO_ROOT = Path(__file__).resolve().parents[2]
DB_NAME = "refs_migration_test"

# collection -> (scope fields, old unique `seo.slug` index spec)
SCOPES = {
    "stores": [],
    "categories": ["store_id"],
    "locations": ["store_id"],
    "products": ["store_id"],
    "variants": ["store_id", "product_id"],
    "bundles": ["store_id"],
}


@pytest.fixture
def db(mongo_proc):
    client = MongoClient(mongo_proc.host, mongo_proc.port)
    client.drop_database(DB_NAME)
    yield client[DB_NAME]
    client.drop_database(DB_NAME)
    client.close()


def seed(db, collection: str, scope: list[str]):
    """Create the pre-migration state: the old unique index and documents without `refs`."""
    db[collection].create_index(
        [*((field, 1) for field in scope), ("seo.slug", 1)],
        unique=True,
        partialFilterExpression={"seo.slug": {"$exists": True}, "deleted_at": None},
    )
    scope_values = {field: ObjectId() for field in scope}
    ids = {
        "slugged": insert(db, collection, scope_values, seo={"slug": "coffee"}),
        "null_slug": insert(db, collection, scope_values, seo={"slug": None}),
    }
    return scope_values, ids


def insert(db, collection: str, scope_values: dict, **fields):
    # a unique `name` keeps the models' other unique indexes (stores, locations) out of the way
    doc = {**scope_values, "name": str(ObjectId()), "deleted_at": None, **fields}
    return db[collection].insert_one(doc).inserted_id


def migrate(mongo_proc, *flags: str):
    beanie = Path(sys.executable).parent / "beanie"
    return subprocess.run(
        [
            str(beanie),
            "migrate",
            *flags,
            "-uri",
            f"mongodb://{mongo_proc.host}:{mongo_proc.port}",
            "-db",
            DB_NAME,
            "-p",
            "migrations",
            "--no-use-transaction",
        ],
        cwd=REPO_ROOT,
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT)},
        capture_output=True,
        text=True,
        check=False,
    )


def test_migration_fills_refs_and_swaps_indexes(db, mongo_proc):
    seeded = {collection: seed(db, collection, scope) for collection, scope in SCOPES.items()}

    result = migrate(mongo_proc)

    assert result.returncode == 0, result.stdout + result.stderr
    for collection, scope in SCOPES.items():
        scope_values, ids = seeded[collection]
        slugged = db[collection].find_one({"_id": ids["slugged"]})
        null_slug = db[collection].find_one({"_id": ids["null_slug"]})
        assert slugged["refs"] == ["s-coffee"], collection
        assert "refs" not in null_slug, collection

        indexes = db[collection].index_information()
        assert not any(list(info["key"]) == [*((f, 1) for f in scope), ("seo.slug", 1)] for info in indexes.values())
        (refs_index,) = (info for info in indexes.values() if ("refs", 1) in info["key"])
        assert list(refs_index["key"]) == [*((field, 1) for field in scope), ("refs", 1)], collection
        assert refs_index["unique"] is True
        assert refs_index["partialFilterExpression"] == {"refs": {"$exists": True}, "deleted_at": None}

        # the old `$exists` index treated a null slug as a value, so a second one used to conflict
        insert(db, collection, scope_values, seo={"slug": None})
        with pytest.raises(DuplicateKeyError):
            insert(db, collection, scope_values, refs=["s-coffee"])


def test_rerun_keeps_existing_refs_and_their_aliases(db, mongo_proc):
    seeded = {collection: seed(db, collection, scope) for collection, scope in SCOPES.items()}
    assert migrate(mongo_proc).returncode == 0
    for collection, (_, ids) in seeded.items():
        db[collection].update_one({"_id": ids["slugged"]}, {"$set": {"refs": ["s-coffee", "s-old"]}})
    db["migrations_log"].drop()  # as after a failed run, which is not recorded either

    result = migrate(mongo_proc)

    assert result.returncode == 0, result.stdout + result.stderr
    for collection, (_, ids) in seeded.items():
        assert db[collection].find_one({"_id": ids["slugged"]})["refs"] == ["s-coffee", "s-old"], collection


def test_backward_unsets_refs_and_recreates_the_old_slug_indexes(db, mongo_proc):
    seeded = {collection: seed(db, collection, scope) for collection, scope in SCOPES.items()}
    old_indexes = {collection: db[collection].index_information() for collection in SCOPES}
    assert migrate(mongo_proc).returncode == 0

    result = migrate(mongo_proc, "--backward")

    assert result.returncode == 0, result.stdout + result.stderr
    for collection in SCOPES:
        _, ids = seeded[collection]
        assert "refs" not in db[collection].find_one({"_id": ids["slugged"]}), collection
        indexes = db[collection].index_information()
        (old_name,) = (name for name in old_indexes[collection] if name != "_id_")
        assert indexes.get(old_name) == old_indexes[collection][old_name], collection


def test_migration_is_safe_on_an_empty_database(db, mongo_proc):
    result = migrate(mongo_proc)

    assert result.returncode == 0, result.stdout + result.stderr
