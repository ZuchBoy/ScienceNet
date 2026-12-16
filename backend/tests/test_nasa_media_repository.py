from datetime import datetime, timezone

import pytest
from pymongo.errors import DuplicateKeyError

from models.nasa_media_repository import NasaMediaRepository


class FakeCollection:
    def __init__(self, fail_duplicate_upsert: bool = False):
        self.fail_duplicate_upsert = fail_duplicate_upsert
        self.updates: list[tuple[dict, dict, dict]] = []

    async def update_one(self, filter_doc: dict, update_doc: dict, **options):
        self.updates.append((filter_doc, update_doc, options))
        if self.fail_duplicate_upsert and options.get("upsert") is True:
            self.fail_duplicate_upsert = False
            raise DuplicateKeyError("concurrent insert created duplicate key")


class FakeDatabaseManager:
    def __init__(self, fail_duplicate_upsert: bool = False):
        self.collection = FakeCollection(fail_duplicate_upsert)

    def get_collection(self, _name: str):
        return self.collection


@pytest.fixture
def repository():
    instance = NasaMediaRepository()
    original_manager = instance._db_manager
    manager = FakeDatabaseManager(fail_duplicate_upsert=True)
    instance._db_manager = manager
    yield instance, manager.collection
    instance._db_manager = original_manager


@pytest.mark.anyio
async def test_media_upsert_recovers_from_concurrent_duplicate_key(repository):
    repo, collection = repository
    document = {"nasa_id": "NASA-1", "title_en": "Supernova"}

    await repo.upsert_media_item(document)

    assert len(collection.updates) == 2
    assert collection.updates[0][0] == {"nasa_id": "NASA-1"}
    assert collection.updates[0][2] == {"upsert": True}
    assert collection.updates[1][0] == {"nasa_id": "NASA-1"}
    assert collection.updates[1][2] == {"upsert": False}
    assert collection.updates[1][1] == {"$set": document}


@pytest.mark.anyio
async def test_search_cache_upsert_recovers_from_concurrent_duplicate_key(repository):
    repo, collection = repository
    fetched_at = datetime(2025, 5, 10, 23, 55)

    await repo.upsert_search_cache(
        "supernova",
        ["NASA-1"],
        fetched_at,
        response_metadata={"trace": "nasa"},
        collection_metadata={"version": "1.0"},
    )

    assert len(collection.updates) == 2
    assert collection.updates[0][2] == {"upsert": True}
    assert collection.updates[1][2] == {"upsert": False}
    stored = collection.updates[1][1]["$set"]
    assert stored["fetched_at"] == fetched_at.replace(tzinfo=timezone.utc)
    assert stored["fetched_date"] == "2025-05-10"
    assert stored["response_metadata"] == {"trace": "nasa"}
    assert stored["collection_metadata"] == {"version": "1.0"}
