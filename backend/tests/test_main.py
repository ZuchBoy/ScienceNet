import asyncio
import json

import httpx
import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from pymongo.errors import PyMongoError

from main import app
from models.nasa_client import NasaApiClient
from models.translation_service import (
    ItemTranslationResult,
    TranslationRequest,
    TranslationStatus,
)

client = TestClient(app)


class StubSearchRepository:
    async def get_search_cache(
        self, _query: str, _page: int = 1, _page_size: int = 100
    ):
        return None

    async def get_media_by_ids(self, _nasa_ids: list[str]):
        return {}

    async def upsert_media_item(self, _document: dict):
        return None

    async def upsert_search_cache(self, *_args, **_kwargs):
        return None


class StubTranslationService:
    batch_size = 5

    def __init__(self):
        self.calls: list[list[str]] = []

    async def translate_items(self, items: list[TranslationRequest]):
        self.calls.append([item.nasa_id for item in items])
        return {
            item.nasa_id: ItemTranslationResult(
                status=TranslationStatus.COMPLETED,
                title=f"PL:{item.title}",
                description=f"PL:{item.description}",
            )
            for item in items
        }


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
    assert response.json() == {"message": "Next-gen development course"}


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
        assert request.url.params.get("page") == "1"
        assert request.url.params.get("page_size") == "100"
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


def test_search_endpoint_passes_requested_page_and_size(mock_search_storage):
    expected = {"collection": {"items": []}}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params.get("q") == "mars"
        assert request.url.params.get("page") == "2"
        assert request.url.params.get("page_size") == "5"
        return httpx.Response(200, json=expected)

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get(
            "/search",
            params={"q": "Mars", "page": 2, "page_size": 5},
        )
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 200
    assert response.json() == expected


@pytest.mark.parametrize(
    "params",
    [
        {"q": "mars", "page": 0},
        {"q": "mars", "page_size": 101},
    ],
)
def test_search_endpoint_rejects_invalid_pagination_parameters(params):
    response = client.get("/search", params=params)

    assert response.status_code == 422


def test_search_endpoint_requires_query_param():
    response = client.get("/search")
    assert response.status_code == 422


def test_search_endpoint_rejects_blank_query():
    response = client.get("/search", params={"q": "   "})
    assert response.status_code == 400
    assert response.json() == {"detail": "Query parameter 'q' must not be empty."}


def test_stream_search_route_returns_ndjson(mock_search_storage):
    expected = {
        "collection": {
            "version": "1.0",
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-STREAM",
                            "title": "Nebula",
                            "description": "A distant cloud.\nObserved by Hubble.",
                        }
                    ]
                }
            ],
        }
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=expected)

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search/stream", params={"q": "Nebula"})
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/x-ndjson"
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [event["type"] for event in events] == ["metadata", "item", "done"]
    assert events[1]["item"]["data"][0]["nasa_id"] == "NASA-STREAM"
    assert events[1]["item"]["data"][0]["description"] == (
        "PL:A distant cloud.\nObserved by Hubble."
    )
    assert events[-1]["count"] == 1


def test_stream_search_route_rejects_blank_query():
    response = client.get("/search/stream", params={"q": "   "})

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


def test_stream_upstream_error_before_first_event_returns_http_error(
    mock_search_storage,
):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "private upstream detail"})

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search/stream", params={"q": "Supernova"})
    finally:
        nasa_client._transport = original_transport

    assert response.status_code == 502
    assert response.json() == {"detail": "NASA search is temporarily unavailable."}


def test_stream_storage_error_before_first_event_returns_service_unavailable(
    mock_search_storage, monkeypatch
):
    from main import search_controller

    async def fail_get_cache(_query: str):
        raise PyMongoError("private database detail")

    monkeypatch.setattr(
        search_controller._repository,
        "get_search_cache",
        fail_get_cache,
    )
    response = client.get("/search/stream", params={"q": "Nebula"})

    assert response.status_code == 503
    assert response.json() == {"detail": "Search storage is temporarily unavailable."}


def test_stream_storage_error_after_metadata_returns_ndjson_error_event(
    mock_search_storage, monkeypatch
):
    from main import search_controller

    expected = {
        "collection": {
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-ERROR",
                            "title": "Nebula",
                            "description": "A distant cloud.",
                        }
                    ]
                }
            ]
        }
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=expected)

    async def fail_upsert(_document: dict):
        raise PyMongoError("private database detail")

    monkeypatch.setattr(
        search_controller._repository,
        "upsert_media_item",
        fail_upsert,
    )
    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = client.get("/search/stream", params={"q": "Nebula"})
    finally:
        nasa_client._transport = original_transport

    events = [json.loads(line) for line in response.text.splitlines()]
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/x-ndjson"
    assert [event["type"] for event in events] == ["metadata", "error"]
    assert events[-1] == {
        "type": "error",
        "message": "Search storage is temporarily unavailable.",
    }
    assert "private database detail" not in response.text


@pytest.mark.anyio
async def test_stream_search_endpoint_yields_results_incrementally(mock_search_storage):
    from main import search_controller, stream_search_nasa_images

    expected = {
        "collection": {
            "version": "1.0",
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-1",
                            "title": "First",
                            "description": "First description",
                        }
                    ]
                },
                {
                    "data": [
                        {
                            "nasa_id": "NASA-2",
                            "title": "Second",
                            "description": "Second description",
                        }
                    ]
                },
            ],
        }
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=expected)

    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    translator = search_controller._translation_service
    translator.batch_size = 1
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = await stream_search_nasa_images("Supernova")
        assert isinstance(response, StreamingResponse)
        assert response.media_type == "application/x-ndjson"
        assert response.headers["content-type"] == "application/x-ndjson"

        body = response.body_iterator
        metadata = json.loads(await anext(body))
        assert metadata["type"] == "metadata"
        assert translator.calls == []

        first_item = json.loads(await anext(body))
        assert first_item["type"] == "item"
        assert first_item["item"]["data"][0]["nasa_id"] == "NASA-1"
        assert translator.calls == [["NASA-1"]]

        second_item = json.loads(await anext(body))
        assert second_item["item"]["data"][0]["nasa_id"] == "NASA-2"
        assert translator.calls == [["NASA-1"], ["NASA-2"]]
        assert json.loads(await anext(body)) == {"type": "done", "count": 2}
        with pytest.raises(StopAsyncIteration):
            await anext(body)
    finally:
        nasa_client._transport = original_transport


@pytest.mark.anyio
async def test_stream_cancellation_releases_translation_request(mock_search_storage):
    from main import search_controller, stream_search_nasa_images

    expected = {
        "collection": {
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-BLOCKED",
                            "title": "Nebula",
                            "description": "A distant cloud.",
                        }
                    ]
                }
            ]
        }
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=expected)

    class BlockingTranslationService:
        batch_size = 1

        def __init__(self):
            self.started = asyncio.Event()
            self.closed = False

        async def translate_items(self, _items: list[TranslationRequest]):
            self.started.set()
            try:
                await asyncio.Event().wait()
            finally:
                self.closed = True

    translator = BlockingTranslationService()
    search_controller._translation_service = translator
    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = await stream_search_nasa_images("Nebula")
        body = response.body_iterator
        assert json.loads(await anext(body))["type"] == "metadata"

        next_event = asyncio.create_task(anext(body))
        await asyncio.wait_for(translator.started.wait(), timeout=1)
        next_event.cancel()
        with pytest.raises(asyncio.CancelledError):
            await next_event

        assert translator.closed
    finally:
        nasa_client._transport = original_transport
        await response.body_iterator.aclose()


def test_stream_continues_after_a_groq_batch_failure(mock_search_storage):
    from config import Settings
    from main import search_controller
    from models.translation_service import TranslationService

    nasa_payload = {
        "collection": {
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-1",
                            "title": "First",
                            "description": "First description",
                        }
                    ]
                },
                {
                    "data": [
                        {
                            "nasa_id": "NASA-2",
                            "title": "Second",
                            "description": "Second description",
                        }
                    ]
                },
            ]
        }
    }
    groq_item_ids: list[str] = []

    def nasa_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=nasa_payload)

    def groq_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        item = json.loads(body["messages"][1]["content"])[0]
        groq_item_ids.append(item["nasa_id"])
        if item["nasa_id"] == "NASA-1":
            return httpx.Response(500, json={"error": "private provider detail"})
        content = json.dumps(
            {
                "translations": [
                    {
                        "nasa_id": item["nasa_id"],
                        "title_pl": f"PL:{item['title_en']}",
                        "description_pl": f"PL:{item['description_en']}",
                    }
                ]
            }
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": content}}]},
        )

    nasa_client = NasaApiClient()
    original_nasa_transport = nasa_client._transport
    translation_service = TranslationService()
    original_groq_transport = translation_service._transport
    original_settings = translation_service._settings
    search_controller._translation_service = TranslationService(
        transport=httpx.MockTransport(groq_handler),
        settings=Settings(
            _env_file=None,
            groq_api_key="test-key",
            groq_api_url="https://groq.example.test/openai/v1",
            groq_model="test/model",
            groq_batch_size=1,
            groq_max_retries=0,
        ),
    )
    nasa_client._transport = httpx.MockTransport(nasa_handler)
    try:
        response = client.get("/search/stream", params={"q": "Nebula"})
    finally:
        nasa_client._transport = original_nasa_transport
        translation_service._transport = original_groq_transport
        translation_service._settings = original_settings

    events = [json.loads(line) for line in response.text.splitlines()]
    items = [event["item"] for event in events if event["type"] == "item"]
    assert response.status_code == 200
    assert groq_item_ids == ["NASA-1", "NASA-2"]
    assert [item["data"][0]["translation_status"] for item in items] == [
        "translation_failed",
        "completed",
    ]
    assert [event["type"] for event in events] == [
        "metadata",
        "item",
        "item",
        "done",
    ]


@pytest.mark.anyio
async def test_stream_search_partial_translation_failure_keeps_later_items(
    mock_search_storage,
):
    from main import search_controller, stream_search_nasa_images

    class PartialFailureTranslationService:
        batch_size = 1

        async def translate_items(self, items: list[TranslationRequest]):
            return {
                item.nasa_id: (
                    ItemTranslationResult(
                        status=TranslationStatus.TRANSLATION_FAILED,
                        error="private upstream detail",
                    )
                    if item.nasa_id == "NASA-1"
                    else ItemTranslationResult(
                        status=TranslationStatus.COMPLETED,
                        title=f"PL:{item.title}",
                        description=f"PL:{item.description}",
                    )
                )
                for item in items
            }

    expected = {
        "collection": {
            "items": [
                {
                    "data": [
                        {
                            "nasa_id": "NASA-1",
                            "title": "First",
                            "description": "First description",
                        }
                    ]
                },
                {
                    "data": [
                        {
                            "nasa_id": "NASA-2",
                            "title": "Second",
                            "description": "Second description",
                        }
                    ]
                },
            ]
        }
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=expected)

    search_controller._translation_service = PartialFailureTranslationService()
    nasa_client = NasaApiClient()
    original_transport = nasa_client._transport
    nasa_client._transport = httpx.MockTransport(handler)
    try:
        response = await stream_search_nasa_images("Supernova")
        events = [json.loads(chunk) async for chunk in response.body_iterator]
    finally:
        nasa_client._transport = original_transport

    items = [event["item"] for event in events if event["type"] == "item"]
    assert len(items) == 2
    assert items[0]["data"][0]["translation_status"] == "translation_failed"
    assert items[1]["data"][0]["translation_status"] == "completed"
    assert events[-1] == {"type": "done", "count": 2}
    assert "private upstream detail" not in "\n".join(
        json.dumps(event) for event in events
    )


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
