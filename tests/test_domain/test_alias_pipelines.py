# ruff: noqa: S101, D100, D101, D102, D103
"""The alias pipelines store the alias literally, even a value that would read as a field path or variable."""

import pytest
from bson import ObjectId
from bson.binary import UuidRepresentation
from bson.codec_options import CodecOptions

from src.domain.alias_service import add_ref, remove_ref


@pytest.fixture
def collection(mongodb, raw_db):  # `mongodb` starts the server `raw_db` connects to
    # the pipelines set a `uuid4()` revision, so encode UUIDs as the app's client does
    coll = raw_db.get_collection(
        "alias_pipeline_probe", codec_options=CodecOptions(uuid_representation=UuidRepresentation.STANDARD)
    )
    yield coll
    coll.drop()


@pytest.mark.parametrize("value", ["$name", "$$NOW", "$refs"])
def test_add_ref_stores_the_value_literally(collection, value):
    doc_id = ObjectId()
    collection.insert_one({"_id": doc_id, "name": "probe", "refs": ["s-a"]})

    collection.update_one({"_id": doc_id}, add_ref(value))

    assert collection.find_one({"_id": doc_id})["refs"] == ["s-a", value]


@pytest.mark.parametrize("value", ["$name", "$$NOW", "$refs"])
def test_remove_ref_matches_the_value_literally(collection, value):
    doc_id = ObjectId()
    collection.insert_one({"_id": doc_id, "name": "probe", "refs": ["s-a", value]})

    collection.update_one({"_id": doc_id}, remove_ref(value))

    assert collection.find_one({"_id": doc_id})["refs"] == ["s-a"]
