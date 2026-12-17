import logging
import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from fastapi import HTTPException
from pymongo.errors import PyMongoError

from config import Settings
from controllers.search_controller import SearchController
from models.database import DatabaseNotConnectedError
from models.translation_service import (
    ItemTranslationResult,
    TranslationRequest,
    TranslationService,
    TranslationStatus,
)

NOW = datetime(2025, 5, 10, 23, 55, tzinfo=timezone.utc)


def nasa_item(nasa_id: str, title: str, description: str = "English description"):
    return {
        "data": [
            {
                "nasa_id": nasa_id,
                "title": title,
                "description": description,
                "date_created": "2025-05-01T00:00:00Z",
                "center": "JPL",
                "media_type": "image",
            }
        ],
        "links": [{"href": f"https://example.test/{nasa_id}.jpg", "rel": "preview"}],
    }


def nasa_response(*items):
    return {
        "collection": {
            "version": "1.0",
            "items": list(items),
        }
    }


def stored_media(item, status=TranslationStatus.COMPLETED):
    metadata = item["data"][0]
    return {
        "nasa_id": metadata["nasa_id"],
        "nasa_item": deepcopy(item),
        "title_en": metadata["title"],
        "description_en": metadata["description"],
        "title_pl": (
            f"PL:{metadata['title']}" if status == TranslationStatus.COMPLETED else None
        ),
        "description_pl": (
            f"PL:{metadata['description']}"
            if status == TranslationStatus.COMPLETED
            else None
        ),
        "translation_status": status.value,
    }


class StubNasaClient:
    def __init__(self, payload=None, error=None):
        self.payload = payload or nasa_response()
        self.payload_by_page: dict[int, dict] = {}
        self.error = error
        self.queries: list[str] = []
        self.requests: list[tuple[str, int | None, int | None]] = []

    async def search(
        self,
        query: str,
        page: int | None = None,
        page_size: int | None = None,
    ):
        self.queries.append(query)
        self.requests.append((query, page, page_size))
        if self.error is not None:
            raise self.error
        return deepcopy(self.payload_by_page.get(page or 1, self.payload))


class StubRepository:
    def __init__(self):
        self.cache = None
        self.caches: dict[tuple[str, int, int], dict] = {}
        self.media: dict[str, dict] = {}
        self.cache_queries: list[str] = []
        self.cache_requests: list[tuple[str, int, int]] = []
        self.media_queries: list[list[str]] = []
        self.media_upserts: list[dict] = []
        self.cache_upserts: list[dict] = []
        self.fail_get_cache = None
        self.fail_upsert_media = False

    async def get_search_cache(
        self,
        query: str,
        page: int = 1,
        page_size: int = 100,
    ):
        self.cache_queries.append(query)
        self.cache_requests.append((query, page, page_size))
        if self.fail_get_cache is not None:
            raise self.fail_get_cache
        cache = self.caches.get((query, page, page_size), self.cache)
        if (
            cache
            and cache.get("query") == query
            and cache.get("page", 1) == page
            and cache.get("page_size", 100) == page_size
        ):
            return deepcopy(cache)
        return None

    async def get_media_by_ids(self, nasa_ids: list[str]):
        self.media_queries.append(list(nasa_ids))
        return {
            nasa_id: deepcopy(self.media[nasa_id])
            for nasa_id in nasa_ids
            if nasa_id in self.media
        }

    async def upsert_media_item(self, document: dict):
        if self.fail_upsert_media:
            raise PyMongoError("MongoDB unavailable")
        saved = deepcopy(document)
        self.media_upserts.append(saved)
        self.media[saved["nasa_id"]] = saved

    async def upsert_search_cache(
        self,
        query: str,
        nasa_ids: list[str],
        fetched_at: datetime,
        response_metadata=None,
        collection_metadata=None,
        page: int = 1,
        page_size: int = 100,
    ):
        saved = {
            "query": query,
            "page": page,
            "page_size": page_size,
            "nasa_ids": list(nasa_ids),
            "fetched_at": fetched_at,
            "fetched_date": fetched_at.date().isoformat(),
            "response_metadata": deepcopy(response_metadata or {}),
            "collection_metadata": deepcopy(collection_metadata or {}),
        }
        self.cache_upserts.append(saved)
        self.cache = saved
        self.caches[(query, page, page_size)] = saved


class StubTranslationService:
    batch_size = 5

    def __init__(self, failed_titles=None):
        self.failed_titles = set(failed_titles or [])
        self.calls: list[tuple[str, str]] = []

    async def translate_items(self, items: list[TranslationRequest]):
        results = {}
        for item in items:
            self.calls.append((item.title, item.description))
            if item.title in self.failed_titles:
                results[item.nasa_id] = ItemTranslationResult(
                    status=TranslationStatus.TRANSLATION_FAILED,
                    error="translation unavailable",
                )
            else:
                results[item.nasa_id] = ItemTranslationResult(
                    status=TranslationStatus.COMPLETED,
                    title=f"PL:{item.title}" if item.title else "",
                    description=f"PL:{item.description}" if item.description else "",
                )
        return results


@pytest.fixture
def search_setup():
    controller = SearchController()
    original_client = controller._client
    original_repository = controller._repository
    original_translation_service = controller._translation_service
    original_clock = controller.__dict__.get("_utc_now")

    client = StubNasaClient()
    repository = StubRepository()
    translator = StubTranslationService()
    clock = [NOW]
    controller = SearchController(
        client=client,
        repository=repository,
        translation_service=translator,
    )
    controller._utc_now = lambda: clock[0]

    yield controller, client, repository, translator, clock

    controller._client = original_client
    controller._repository = original_repository
    controller._translation_service = original_translation_service
    if original_clock is None:
        del controller._utc_now
    else:
        controller._utc_now = original_clock


def cache_entry(
    query: str,
    nasa_ids: list[str],
    fetched_at: datetime,
    page: int = 1,
    page_size: int = 100,
):
    return {
        "query": query,
        "page": page,
        "page_size": page_size,
        "nasa_ids": nasa_ids,
        "fetched_at": fetched_at,
        "response_metadata": {"source": "NASA"},
        "collection_metadata": {"version": "1.0"},
    }


def response_item_id(item):
    return item["data"][0]["nasa_id"]


def test_search_controller_is_singleton():
    assert SearchController() is SearchController()


@pytest.mark.anyio
async def test_cache_miss_fetches_translates_and_caches_ordered_items(search_setup):
    controller, client, repository, translator, _clock = search_setup
    first = nasa_item("NASA-1", "Supernova")
    second = nasa_item("NASA-2", "Nebula")
    client.payload = nasa_response(first, second)

    result = await controller.search_images("  Supernova \n   Remnant ")

    assert client.queries == ["supernova remnant"]
    assert client.requests == [("supernova remnant", 1, 100)]
    assert repository.cache_queries == ["supernova remnant"]
    assert translator.calls == [
        ("Supernova", "English description"),
        ("Nebula", "English description"),
    ]
    assert [doc["nasa_id"] for doc in repository.media_upserts] == [
        "NASA-1",
        "NASA-2",
    ]
    assert repository.cache["nasa_ids"] == ["NASA-1", "NASA-2"]
    assert repository.cache["fetched_at"] == NOW
    assert result["collection"]["items"][0]["data"][0]["title"] == "PL:Supernova"
    assert result["collection"]["items"][0]["data"][0]["title_en"] == "Supernova"
    assert result["collection"]["items"][0]["data"][0]["title_pl"] == "PL:Supernova"
    assert (
        result["collection"]["items"][0]["data"][0]["translation_status"] == "completed"
    )


@pytest.mark.anyio
async def test_paginated_searches_use_distinct_cache_entries_and_nasa_pages(
    search_setup,
):
    controller, client, repository, translator, _clock = search_setup
    client.payload_by_page = {
        1: nasa_response(nasa_item("NASA-1", "First page")),
        2: nasa_response(nasa_item("NASA-2", "Second page")),
    }

    first_page = await controller.search_images("Mars", page=1, page_size=5)
    second_page = await controller.search_images("Mars", page=2, page_size=5)

    assert client.requests == [("mars", 1, 5), ("mars", 2, 5)]
    assert [response_item_id(item) for item in first_page["collection"]["items"]] == [
        "NASA-1"
    ]
    assert [response_item_id(item) for item in second_page["collection"]["items"]] == [
        "NASA-2"
    ]
    assert repository.cache_requests == [("mars", 1, 5), ("mars", 2, 5)]
    assert set(repository.caches) == {("mars", 1, 5), ("mars", 2, 5)}
    assert [title for title, _description in translator.calls] == [
        "First page",
        "Second page",
    ]

    await controller.search_images("Mars", page=1, page_size=5)
    assert client.requests == [("mars", 1, 5), ("mars", 2, 5)]
    assert len(translator.calls) == 2


@pytest.mark.anyio
async def test_same_utc_day_cache_hit_returns_stored_items_without_nasa_or_translation(
    search_setup,
):
    controller, client, repository, translator, _clock = search_setup
    first = stored_media(nasa_item("NASA-1", "First"))
    second = stored_media(nasa_item("NASA-2", "Second"))
    repository.cache = cache_entry("supernova", ["NASA-2", "NASA-1"], NOW)
    repository.media = {"NASA-1": first, "NASA-2": second}

    result = await controller.search_images(" Supernova ")

    items = result["collection"]["items"]
    assert [response_item_id(item) for item in items] == ["NASA-2", "NASA-1"]
    assert items[0]["data"][0]["title"] == "PL:Second"
    assert result["source"] == "NASA"
    assert client.queries == []
    assert translator.calls == []


@pytest.mark.anyio
async def test_stream_cache_hit_yields_cached_items_without_fetching_or_translating(
    search_setup,
):
    controller, client, repository, translator, _clock = search_setup
    repository.cache = cache_entry("supernova", ["NASA-2", "NASA-1"], NOW)
    repository.media = {
        "NASA-1": stored_media(nasa_item("NASA-1", "First")),
        "NASA-2": stored_media(nasa_item("NASA-2", "Second")),
    }

    events = [event async for event in controller.stream_images("Supernova")]

    items = [event["item"] for event in events if event["type"] == "item"]
    assert [response_item_id(item) for item in items] == ["NASA-2", "NASA-1"]
    assert events[0]["type"] == "metadata"
    assert events[-1] == {"type": "done", "count": 2}
    assert client.queries == []
    assert translator.calls == []


@pytest.mark.anyio
async def test_cache_expiring_at_utc_day_boundary_fetches_nasa_and_reuses_translation(
    search_setup,
):
    controller, client, repository, translator, clock = search_setup
    existing = stored_media(nasa_item("NASA-1", "Supernova"))
    repository.cache = cache_entry("supernova", ["NASA-1"], NOW - timedelta(minutes=1))
    repository.media["NASA-1"] = existing
    clock[0] = datetime(2025, 5, 11, 0, 1, tzinfo=timezone.utc)
    client.payload = nasa_response(nasa_item("NASA-1", "Supernova"))

    result = await controller.search_images("Supernova")

    assert client.queries == ["supernova"]
    assert translator.calls == []
    assert repository.cache["fetched_date"] == "2025-05-11"
    assert result["collection"]["items"][0]["data"][0]["title"] == "PL:Supernova"


@pytest.mark.anyio
async def test_duplicate_nasa_ids_are_upserted_and_returned_once(search_setup):
    controller, client, repository, translator, _clock = search_setup
    client.payload = nasa_response(
        nasa_item("NASA-1", "First title"),
        nasa_item("NASA-1", "Duplicate title"),
    )

    result = await controller.search_images("Supernova")

    assert len(result["collection"]["items"]) == 1
    assert len(repository.media_upserts) == 1
    assert repository.cache["nasa_ids"] == ["NASA-1"]
    assert translator.calls == [("First title", "English description")]


@pytest.mark.anyio
async def test_completed_translations_are_reused_after_cache_expiration(search_setup):
    controller, client, repository, translator, clock = search_setup
    repository.cache = cache_entry("supernova", ["NASA-1"], NOW - timedelta(days=1))
    repository.media["NASA-1"] = stored_media(nasa_item("NASA-1", "Supernova"))
    client.payload = nasa_response(nasa_item("NASA-1", "Supernova"))
    clock[0] = NOW + timedelta(days=1)

    await controller.search_images("Supernova")

    assert client.queries == ["supernova"]
    assert translator.calls == []


@pytest.mark.anyio
async def test_cached_failed_translation_retries_from_stored_english_content(
    search_setup,
):
    controller, client, repository, translator, _clock = search_setup
    original_item = nasa_item("NASA-1", "Stored English title", "Stored description")
    repository.cache = cache_entry("supernova", ["NASA-1"], NOW)
    repository.media["NASA-1"] = stored_media(
        original_item, TranslationStatus.TRANSLATION_FAILED
    )

    result = await controller.search_images("Supernova")

    assert client.queries == []
    assert translator.calls == [("Stored English title", "Stored description")]
    assert repository.media["NASA-1"]["translation_status"] == "completed"
    assert result["collection"]["items"][0]["data"][0]["title"] == (
        "PL:Stored English title"
    )


@pytest.mark.anyio
async def test_partial_translation_failure_does_not_fail_search(search_setup):
    controller, client, repository, translator, _clock = search_setup
    client.payload = nasa_response(
        nasa_item("NASA-1", "Failure title"),
        nasa_item("NASA-2", "Success title"),
    )
    translator.failed_titles.add("Failure title")

    result = await controller.search_images("Supernova")

    items = result["collection"]["items"]
    assert len(items) == 2
    assert items[0]["data"][0]["translation_status"] == "translation_failed"
    assert items[0]["data"][0]["title"] == "Failure title"
    assert items[0]["data"][0]["title_pl"] is None
    assert items[1]["data"][0]["translation_status"] == "completed"
    assert items[1]["data"][0]["title"] == "PL:Success title"
    assert [doc["translation_status"] for doc in repository.media_upserts] == [
        "translation_failed",
        "completed",
    ]


@pytest.mark.anyio
async def test_invalid_completed_translation_is_logged_by_field(search_setup, caplog):
    controller, client, repository, _translator, _clock = search_setup
    title = "Untranslated English title"
    client.payload = nasa_response(nasa_item("NASA-1", title))

    class InvalidTranslationService:
        async def translate_items(self, items: list[TranslationRequest]):
            return {
                item.nasa_id: ItemTranslationResult(
                    status=TranslationStatus.COMPLETED,
                    title=title,
                    description="Przetłumaczony opis",
                )
                for item in items
            }

    controller._translation_service = InvalidTranslationService()
    caplog.set_level(logging.WARNING, logger="controllers.search_controller")

    response = await controller.search_images("Supernova")
    response_metadata = response["collection"]["items"][0]["data"][0]

    assert response_metadata["translation_status"] == "translation_failed"
    assert response_metadata["title_pl"] is None
    assert "field=title category=validation_error" in caplog.text
    assert title not in caplog.text
    assert repository.media["NASA-1"]["translation_status"] == "translation_failed"


@pytest.mark.anyio
async def test_description_limit_does_not_change_stored_english_content(search_setup):
    controller, client, repository, _translator, _clock = search_setup
    description = "English original description " * 20
    client.payload = nasa_response(nasa_item("NASA-1", "Stored title", description))
    requests: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        items = json.loads(body["messages"][1]["content"])
        requests.extend(items)
        translations = [
            {
                "nasa_id": item["nasa_id"],
                "title_pl": f"PL:{item['title_en']}",
                "description_pl": f"PL:{item['description_en']}",
            }
            for item in items
        ]
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"content": json.dumps({"translations": translations})}}
                ]
            },
        )

    service = TranslationService()
    original_transport = service._transport
    original_settings = service._settings
    controller._translation_service = TranslationService(
        transport=httpx.MockTransport(handler),
        settings=Settings(
            _env_file=None,
            groq_api_key="test-groq-key",
            groq_api_url="https://groq.example.test/openai/v1",
            groq_model="test/model",
            groq_max_retries=0,
        ),
    )

    try:
        await controller.search_images("Supernova")
    finally:
        service._transport = original_transport
        service._settings = original_settings

    document = repository.media["NASA-1"]
    metadata = document["nasa_item"]["data"][0]
    expected_description = description[:300].rsplit(" ", 1)[0].rstrip()

    assert requests == [
        {
            "nasa_id": "NASA-1",
            "title_en": "Stored title",
            "description_en": expected_description,
        }
    ]
    assert document["description_en"] == description
    assert metadata["description"] == description
    assert document["description_pl"] == f"PL:{expected_description}"


@pytest.mark.anyio
async def test_missing_media_document_invalidates_cache(search_setup):
    controller, client, repository, _translator, _clock = search_setup
    repository.cache = cache_entry("supernova", ["MISSING"], NOW)
    client.payload = nasa_response(nasa_item("NASA-1", "Fresh result"))

    result = await controller.search_images("Supernova")

    assert client.queries == ["supernova"]
    assert [response_item_id(item) for item in result["collection"]["items"]] == [
        "NASA-1"
    ]


@pytest.mark.anyio
async def test_nasa_api_error_is_propagated_without_cache_write(search_setup):
    controller, client, repository, _translator, _clock = search_setup
    client.error = HTTPException(status_code=502, detail="NASA unavailable")

    with pytest.raises(HTTPException) as exc_info:
        await controller.search_images("Supernova")

    assert exc_info.value.status_code == 502
    assert repository.cache_upserts == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    "database_error",
    [
        PyMongoError("MongoDB unavailable"),
        DatabaseNotConnectedError("Database is not connected."),
    ],
)
async def test_mongodb_error_returns_service_unavailable_without_calling_nasa(
    search_setup, database_error
):
    controller, client, repository, _translator, _clock = search_setup
    repository.fail_get_cache = database_error

    with pytest.raises(HTTPException) as exc_info:
        await controller.search_images("Supernova")

    assert exc_info.value.status_code == 503
    assert client.queries == []


@pytest.mark.anyio
async def test_mongodb_write_error_does_not_return_uncached_search_result(search_setup):
    controller, client, repository, _translator, _clock = search_setup
    client.payload = nasa_response(nasa_item("NASA-1", "Supernova"))
    repository.fail_upsert_media = True

    with pytest.raises(HTTPException) as exc_info:
        await controller.search_images("Supernova")

    assert exc_info.value.status_code == 503
    assert repository.cache_upserts == []
