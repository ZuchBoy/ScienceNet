from copy import deepcopy
from datetime import timezone
from types import SimpleNamespace

import pytest
from bson import ObjectId

from models.article_repository import ARTICLES_COLLECTION, ArticleRepository


class FakeCursor:
    def __init__(self, documents):
        self.documents = documents
        self.sort_field = None
        self.sort_direction = None

    def sort(self, field: str, direction: int):
        self.sort_field = field
        self.sort_direction = direction
        self.documents.sort(
            key=lambda document: document[field],
            reverse=direction < 0,
        )
        return self

    async def to_list(self, length=None):
        return deepcopy(
            self.documents[:length] if length is not None else self.documents
        )


class FakeArticleCollection:
    def __init__(self):
        self.documents: dict[str, dict] = {}
        self.last_cursor = None

    def find(self, filter_document: dict):
        assert filter_document == {}
        self.last_cursor = FakeCursor(list(self.documents.values()))
        return self.last_cursor

    async def find_one(self, filter_document: dict):
        return deepcopy(self.documents.get(str(filter_document["_id"])))

    async def insert_one(self, document: dict):
        stored = deepcopy(document)
        stored["_id"] = ObjectId()
        self.documents[str(stored["_id"])] = stored
        return SimpleNamespace(inserted_id=stored["_id"])

    async def replace_one(self, filter_document: dict, replacement: dict):
        key = str(filter_document["_id"])
        if key not in self.documents:
            return SimpleNamespace(matched_count=0)
        self.documents[key] = deepcopy(replacement)
        return SimpleNamespace(matched_count=1)

    async def delete_one(self, filter_document: dict):
        deleted = self.documents.pop(str(filter_document["_id"]), None)
        return SimpleNamespace(deleted_count=int(deleted is not None))


class FakeDatabaseManager:
    def __init__(self):
        self.collection = FakeArticleCollection()
        self.requested_collections: list[str] = []

    def get_collection(self, name: str):
        self.requested_collections.append(name)
        return self.collection


@pytest.fixture
def article_repository():
    repository = ArticleRepository()
    original_manager = repository._db_manager
    manager = FakeDatabaseManager()
    repository._db_manager = manager
    yield repository, manager
    repository._db_manager = original_manager


@pytest.mark.anyio
async def test_article_repository_crud_uses_separate_articles_collection(
    article_repository,
):
    repository, manager = article_repository

    created = await repository.create_article(
        {"title": "Original title", "content": "Original content"}
    )
    article_id = created["_id"]
    assert isinstance(article_id, ObjectId)
    assert created["created_at"].tzinfo == timezone.utc
    assert created["updated_at"] == created["created_at"]

    fetched = await repository.get_article_by_id(article_id)
    assert fetched == created

    manager.collection.documents[str(article_id)]["legacy_field"] = "remove on PUT"
    replacement = await repository.replace_article(
        article_id,
        {"title": "Replacement title", "content": "Replacement content"},
    )
    assert replacement is not None
    assert replacement["title"] == "Replacement title"
    assert replacement["content"] == "Replacement content"
    assert replacement["created_at"] == created["created_at"]
    assert replacement["updated_at"] >= created["updated_at"]
    assert "legacy_field" not in replacement

    listed = await repository.list_articles()
    assert listed == [replacement]
    assert manager.collection.last_cursor.sort_field == "created_at"
    assert manager.collection.last_cursor.sort_direction == -1

    assert await repository.delete_article(article_id) is True
    assert await repository.get_article_by_id(article_id) is None
    assert await repository.delete_article(article_id) is False
    assert set(manager.requested_collections) == {ARTICLES_COLLECTION}


@pytest.mark.anyio
async def test_article_repository_returns_none_for_missing_replacement(
    article_repository,
):
    repository, _manager = article_repository

    result = await repository.replace_article(
        ObjectId(),
        {"title": "Title", "content": "Body"},
    )

    assert result is None
