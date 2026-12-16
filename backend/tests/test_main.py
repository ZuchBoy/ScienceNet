import httpx
import pytest
from fastapi.testclient import TestClient

from main import app
from models.nasa_client import NasaApiClient
from models.translation_service import ItemTranslationResult, TranslationStatus

client = TestClient(app)


class StubSearchRepository:
    async def get_search_cache(self, _query: str):
        return None

    async def get_media_by_ids(self, _nasa_ids: list[str]):
        return {}

    async def upsert_media_item(self, _document: dict):
        return None

    async def upsert_search_cache(self, *_args, **_kwargs):
        return None


class StubTranslationService:
    async def translate_item_fields(self, title: str, description: str):
        return ItemTranslationResult(
            status=TranslationStatus.COMPLETED,
            title=f"PL:{title}",
            description=f"PL:{description}",
        )


@pytest.fixture
def mock_search_storage():
    from main import search_controller

    original_repository = search_controller._repository
    original_translation_service = search_controller._translation_service
    search_controller._repository = StubSearchRepository()
    search_controller._translation_service = StubTranslationService()
    yield
    search_controller._repository = original_repository
    search_controller._translation_service = original_translation_service


def test_welcome_endpoint():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to FastAPI"}


def test_cors_allows_frontend_origin():
    response = client.get("/", headers={"Origin": "http://127.0.0.1:3000"})
    assert response.status_code == 200
    assert (
        response.headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"
    )


def test_cors_allows_article_mutation_methods():
    response = client.options(
        "/articles",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == (
        "http://localhost:3000"
    )
    assert "POST" in response.headers.get("access-control-allow-methods", "")


def test_search_endpoint_returns_nasa_data(mock_search_storage):
    expected = {
        "collection": {
            "version": "1.0",
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-1",
                            "title": "Supernova Remnant",
                            "description": "Original description",
                        }
                    ]
                }
            ],
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("q") == "supernova"
        return httpx.Response(200, json=expected)

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search", params={"q": "Supernova"})
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 200
    result_item = response.json()["collection"]["items"][0]["data"][0]
    assert result_item["title"] == "PL:Supernova Remnant"
    assert result_item["title_en"] == "Supernova Remnant"
    assert result_item["translation_status"] == "completed"


def test_search_endpoint_requires_query_param():
    response = client.get("/search")
    assert response.status_code == 422


def test_search_endpoint_rejects_blank_query():
    response = client.get("/search", params={"q": "   "})
    assert response.status_code == 400
    assert response.json() == {"detail": "Query parameter 'q' must not be empty."}


def test_search_endpoint_handles_upstream_error(mock_search_storage):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "Internal Server Error"})

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search", params={"q": "Supernova"})
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 502


def test_lifespan_connects_and_closes_database(monkeypatch):
    from models.database import DatabaseManager

    events: list[str] = []
    manager = DatabaseManager()

    async def fake_connect():
        events.append("connect")

    async def fake_close():
        events.append("close")

    monkeypatch.setattr(manager, "connect", fake_connect)
    monkeypatch.setattr(manager, "close", fake_close)

    with TestClient(app) as lifespan_client:
        response = lifespan_client.get("/")
        assert response.status_code == 200

    assert events == ["connect", "close"]


def test_lifespan_closes_database_when_connect_fails(monkeypatch):
    import pytest
    from pymongo.errors import ServerSelectionTimeoutError

    from models.database import DatabaseManager

    events: list[str] = []
    manager = DatabaseManager()

    async def failing_connect():
        events.append("connect")
        raise ServerSelectionTimeoutError("MongoDB unreachable")

    async def fake_close():
        events.append("close")

    monkeypatch.setattr(manager, "connect", failing_connect)
    monkeypatch.setattr(manager, "close", fake_close)

    with pytest.raises(ServerSelectionTimeoutError, match="MongoDB unreachable"):
        with TestClient(app):
            pass

    assert events == ["connect", "close"]
