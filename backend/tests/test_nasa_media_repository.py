from datetime import datetime, timezone

import pytest
from pymongo.errors import DuplicateKeyError

from models.nasa_media_repository import NasaMediaRepository


class FakeCollection:
    def __init__(self, fail_duplicate_upsert: bool = False):
        self.fail_duplicate_upsert = fail_duplicate_upsert
        self.updates: list[tuple[dict, dict, dict]] = []
        self.finds: list[dict] = []
        self.documents: list[dict] = []

    async def find_one(self, filter_doc: dict):
        self.finds.append(filter_doc)
        return next(
            (
                document
                for document in self.documents
                if all(
                    (
                        (key in document) is value["$exists"]
                        if isinstance(value, dict) and "$exists" in value
                        else document.get(key) == value
                    )
                    for key, value in filter_doc.items()
                )
            ),
            None,
        )

    async def update_one(self, filter_doc: dict, update_doc: dict, **options):
        self.updates.append((filter_doc, update_doc, options))
        if self.fail_duplicate_upsert and options.get("upsert") is True:
            self.fail_duplicate_upsert = False
            raise DuplicateKeyError("concurrent insert created duplicate key")
        existing = next(
            (
                document
                for document in self.documents
                if all(document.get(key) == value for key, value in filter_doc.items())
            ),
            None,
        )
        if existing is not None:
            existing.update(update_doc["$set"])
        elif options.get("upsert"):
            self.documents.append(dict(update_doc["$set"]))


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


@pytest.mark.anyio
async def test_search_cache_is_scoped_to_query_page_and_page_size(repository):
    repo, collection = repository
    collection.fail_duplicate_upsert = False
    fetched_at = datetime(2025, 5, 10, 23, 55, tzinfo=timezone.utc)

    await repo.upsert_search_cache(
        "mars",
        ["NASA-6"],
        fetched_at,
        page=2,
        page_size=5,
    )
    cached = await repo.get_search_cache("mars", page=2, page_size=5)

    assert collection.updates[-1][0] == {
        "query": "mars",
        "page": 2,
        "page_size": 5,
    }
    assert cached is not None
    assert cached["nasa_ids"] == ["NASA-6"]
    assert cached["page"] == 2
    assert cached["page_size"] == 5
    assert await repo.get_search_cache("mars", page=1, page_size=5) is None


@pytest.mark.anyio
async def test_default_search_can_reuse_legacy_query_only_cache(repository):
    repo, collection = repository
    collection.documents.append(
        {
            "query": "mars",
            "nasa_ids": ["NASA-1"],
            "fetched_date": "2025-05-10",
        }
    )

    cached = await repo.get_search_cache("mars")

    assert cached is not None
    assert cached["nasa_ids"] == ["NASA-1"]
    assert await repo.get_search_cache("mars", page=1, page_size=5) is None
