import httpx
from fastapi.testclient import TestClient

from main import app
from models.nasa_client import NasaApiClient

client = TestClient(app)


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


def test_search_endpoint_returns_nasa_data():
    expected = {
        "collection": {
            "version": "1.0",
            "items": [{"data": [{"title": "Supernova Remnant"}]}],
        }
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("q") == "Supernova"
        return httpx.Response(200, json=expected)

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search", params={"q": "Supernova"})
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 200
    assert response.json() == expected


def test_search_endpoint_requires_query_param():
    response = client.get("/search")
    assert response.status_code == 422


def test_search_endpoint_rejects_blank_query():
    response = client.get("/search", params={"q": "   "})
    assert response.status_code == 400
    assert response.json() == {"detail": "Query parameter 'q' must not be empty."}


def test_search_endpoint_handles_upstream_error():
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
