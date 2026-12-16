from copy import deepcopy
from datetime import datetime, timezone

import pytest
from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from controllers.article_controller import ArticleController
from main import app
from models.database import DatabaseNotConnectedError


class FakeArticleRepository:
    def __init__(self):
        self.articles: dict[str, dict] = {}
        self.failure: Exception | None = None

    def _raise_if_failed(self):
        if self.failure is not None:
            raise self.failure

    async def list_articles(self):
        self._raise_if_failed()
        return sorted(
            (deepcopy(article) for article in self.articles.values()),
            key=lambda article: article["created_at"],
            reverse=True,
        )

    async def get_article_by_id(self, article_id: ObjectId):
        self._raise_if_failed()
        article = self.articles.get(str(article_id))
        return deepcopy(article) if article else None

    async def create_article(self, article_data: dict):
        self._raise_if_failed()
        now = datetime.now(timezone.utc)
        document = {
            "_id": ObjectId(),
            **article_data,
            "created_at": now,
            "updated_at": now,
        }
        self.articles[str(document["_id"])] = deepcopy(document)
        return document

    async def replace_article(self, article_id: ObjectId, article_data: dict):
        self._raise_if_failed()
        key = str(article_id)
        existing = self.articles.get(key)
        if existing is None:
            return None
        document = {
            "_id": article_id,
            **article_data,
            "created_at": existing["created_at"],
            "updated_at": datetime.now(timezone.utc),
        }
        self.articles[key] = deepcopy(document)
        return document

    async def delete_article(self, article_id: ObjectId):
        self._raise_if_failed()
        return self.articles.pop(str(article_id), None) is not None


@pytest.fixture
def articles_client():
    article_controller = ArticleController()
    original_repository = article_controller._repository
    repository = FakeArticleRepository()
    ArticleController(repository=repository)
    yield TestClient(app), repository
    article_controller._repository = original_repository


def test_articles_full_crud_flow_and_full_replacement(articles_client):
    client, repository = articles_client

    create_response = client.post(
        "/articles",
        json={"title": "Orbital mechanics", "content": "Article body"},
    )

    assert create_response.status_code == 201
    created = create_response.json()
    article_id = created["id"]
    assert created["title"] == "Orbital mechanics"
    assert created["content"] == "Article body"
    assert created["created_at"] == created["updated_at"]
    assert len(repository.articles) == 1

    list_response = client.get("/articles")
    assert list_response.status_code == 200
    assert [article["id"] for article in list_response.json()] == [article_id]

    get_response = client.get(f"/articles/{article_id}")
    assert get_response.status_code == 200
    assert get_response.json() == created

    update_response = client.put(
        f"/articles/{article_id}",
        json={"title": "Updated title", "content": "Replacement body"},
    )
    assert update_response.status_code == 200
    updated = update_response.json()
    assert updated["title"] == "Updated title"
    assert updated["content"] == "Replacement body"
    assert updated["created_at"] == created["created_at"]
    assert updated["updated_at"] >= created["updated_at"]

    delete_response = client.delete(f"/articles/{article_id}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""
    assert client.get(f"/articles/{article_id}").status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {"content": "Body"},
        {"title": "Title"},
        {"title": "   ", "content": "Body"},
        {"title": "Title", "content": "\n\t"},
        {"title": "Title", "content": "Body", "extra": "not allowed"},
    ],
)
def test_create_rejects_invalid_article_data(articles_client, payload):
    client, _repository = articles_client

    response = client.post("/articles", json=payload)

    assert response.status_code == 422


def test_put_requires_a_full_article_payload(articles_client):
    client, repository = articles_client
    article_id = str(ObjectId())
    repository.articles[article_id] = {
        "_id": ObjectId(article_id),
        "title": "Existing title",
        "content": "Existing body",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }

    response = client.put(
        f"/articles/{article_id}",
        json={"title": "Updated title"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_article_endpoints_reject_invalid_ids(articles_client, method):
    client, _repository = articles_client
    request = getattr(client, method)
    if method == "put":
        response = request(
            "/articles/not-an-object-id",
            json={"title": "Title", "content": "Body"},
        )
    else:
        response = request("/articles/not-an-object-id")

    assert response.status_code == 400


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_article_endpoints_return_not_found_for_missing_records(
    articles_client, method
):
    client, _repository = articles_client
    article_id = str(ObjectId())
    request = getattr(client, method)
    if method == "put":
        response = request(
            f"/articles/{article_id}",
            json={"title": "Title", "content": "Body"},
        )
    else:
        response = request(f"/articles/{article_id}")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "failure",
    [
        PyMongoError("MongoDB unavailable"),
        DatabaseNotConnectedError("Database is not connected."),
    ],
)
@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("get", "/articles", None),
        ("get", "/articles/507f1f77bcf86cd799439011", None),
        ("post", "/articles", {"title": "Title", "content": "Body"}),
        (
            "put",
            "/articles/507f1f77bcf86cd799439011",
            {"title": "Title", "content": "Body"},
        ),
        ("delete", "/articles/507f1f77bcf86cd799439011", None),
    ],
)
def test_article_endpoints_return_service_unavailable_on_database_errors(
    articles_client, failure, method, path, payload
):
    client, repository = articles_client
    repository.failure = failure

    response = (
        getattr(client, method)(path, json=payload)
        if payload
        else getattr(client, method)(path)
    )

    assert response.status_code == 503
