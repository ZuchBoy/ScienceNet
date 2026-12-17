import asyncio
import json
import logging

import httpx
import pytest

from config import Settings
from models.translation_service import (
    TranslationRequest,
    TranslationService,
    TranslationStatus,
)


@pytest.fixture
def reset_translation_service():
    service = TranslationService()
    original_transport = service._transport
    original_settings = service._settings
    yield service
    service._transport = original_transport
    service._settings = original_settings


def test_translation_service_is_singleton():
    assert TranslationService() is TranslationService()


def make_settings(**overrides) -> Settings:
    values = {
        "groq_api_key": "test-groq-key",
        "groq_api_url": "https://api.groq.test/openai/v1",
        "groq_model": "test/translation-model",
        "groq_batch_size": 5,
        "groq_timeout_seconds": 2.0,
        "groq_max_retries": 0,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def make_service(transport: httpx.AsyncBaseTransport, **settings) -> TranslationService:
    return TranslationService(transport=transport, settings=make_settings(**settings))


def input_items(request: httpx.Request) -> tuple[dict, list[dict[str, str]]]:
    body = json.loads(request.content)
    return body, json.loads(body["messages"][1]["content"])


def completion_response(translations: list[dict]) -> httpx.Response:
    content = json.dumps({"translations": translations}, ensure_ascii=False)
    return httpx.Response(
        200,
        json={"choices": [{"message": {"content": content}}]},
    )


def translated_record(item: dict[str, str]) -> dict[str, str]:
    return {
        "nasa_id": item["nasa_id"],
        "title_pl": f"PL:{item['title_en']}" if item["title_en"] else "",
        "description_pl": (
            f"PL:{item['description_en']}" if item["description_en"] else ""
        ),
    }


def make_requests(count: int) -> list[TranslationRequest]:
    return [
        TranslationRequest(
            nasa_id=f"NASA-{index}",
            title=f"Title {index}",
            description=f"Description {index}",
        )
        for index in range(count)
    ]


@pytest.mark.anyio
async def test_groq_request_uses_configured_auth_model_and_json_schema(
    reset_translation_service, caplog
):
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        _body, items = input_items(request)
        return completion_response([translated_record(item) for item in items])

    caplog.set_level(logging.INFO, logger="models.translation_service")
    service = make_service(
        httpx.MockTransport(handler),
        groq_api_url="https://groq.example.test/openai/v1/",
        groq_model="custom/translator",
    )
    requests = [
        TranslationRequest(
            nasa_id="NASA-41",
            title="Supernova",
            description="A stellar explosion.",
        )
    ]

    results = await service.translate_items(requests)

    assert len(captured) == 1
    request = captured[0]
    body, items = input_items(request)
    assert request.method == "POST"
    assert str(request.url) == ("https://groq.example.test/openai/v1/chat/completions")
    assert request.headers["Authorization"] == "Bearer test-groq-key"
    assert body["model"] == "custom/translator"
    assert body["response_format"] == {"type": "json_object"}
    assert items == [
        {
            "nasa_id": "NASA-41",
            "title_en": "Supernova",
            "description_en": "A stellar explosion.",
        }
    ]
    assert "scientific terminology" in body["messages"][0]["content"]
    assert results["NASA-41"].title == "PL:Supernova"
    assert results["NASA-41"].description == "PL:A stellar explosion."
    assert "test-groq-key" not in caplog.text
    assert "A stellar explosion." not in caplog.text


@pytest.mark.anyio
@pytest.mark.parametrize(
    "batch_size,expected_sizes",
    [
        (5, [5, 1]),
        (2, [2, 2, 2]),
    ],
)
async def test_items_are_grouped_by_configured_batch_size(
    reset_translation_service, batch_size, expected_sizes
):
    batch_sizes: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        batch_sizes.append(len(items))
        return completion_response([translated_record(item) for item in items])

    service = make_service(
        httpx.MockTransport(handler),
        groq_batch_size=batch_size,
    )

    results = await service.translate_items(make_requests(6))

    assert batch_sizes == expected_sizes
    assert len(results) == 6
    assert all(
        result.status == TranslationStatus.COMPLETED for result in results.values()
    )


@pytest.mark.anyio
async def test_translations_are_mapped_by_nasa_id_not_response_order(
    reset_translation_service,
):
    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        return completion_response(
            [
                {
                    "nasa_id": item["nasa_id"],
                    "title_pl": f"PL:{item['title_en']}",
                    "description_pl": f"PL:{item['description_en']}",
                }
                for item in reversed(items)
            ]
        )

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(make_requests(3))

    assert results["NASA-0"].title == "PL:Title 0"
    assert results["NASA-1"].title == "PL:Title 1"
    assert results["NASA-2"].description == "PL:Description 2"


@pytest.mark.anyio
async def test_description_is_truncated_at_word_boundary_but_title_is_full(
    reset_translation_service,
):
    captured: list[dict[str, str]] = []
    title = " ".join(["Astronomy"] * 40)
    description = "NASA description " * 30

    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        captured.extend(items)
        return completion_response([translated_record(item) for item in items])

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(
        [TranslationRequest("NASA-LONG", title, description)]
    )
    expected_description = description[:300].rsplit(" ", 1)[0].rstrip()

    assert captured[0]["title_en"] == title
    assert captured[0]["description_en"] == expected_description
    assert len(captured[0]["description_en"]) <= 300
    assert results["NASA-LONG"].title == f"PL:{title}"
    assert results["NASA-LONG"].description == f"PL:{expected_description}"


@pytest.mark.anyio
async def test_short_description_is_sent_completely(reset_translation_service):
    captured: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        captured.extend(items)
        return completion_response([translated_record(item) for item in items])

    service = make_service(httpx.MockTransport(handler))
    result = await service.translate_items(
        [TranslationRequest("NASA-SHORT", "Title", "A short NASA description.")]
    )

    assert captured[0]["description_en"] == "A short NASA description."
    assert result["NASA-SHORT"].description == "PL:A short NASA description."


@pytest.mark.anyio
async def test_unicode_description_is_limited_by_characters_without_corrupting_text(
    reset_translation_service,
):
    captured: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        captured.extend(items)
        return completion_response([translated_record(item) for item in items])

    service = make_service(httpx.MockTransport(handler))
    await service.translate_items(
        [TranslationRequest("NASA-UNICODE", "Galaxy", "🌌" * 320)]
    )

    assert captured[0]["description_en"] == "🌌" * 300
    assert len(captured[0]["description_en"]) == 300


@pytest.mark.anyio
async def test_empty_description_is_returned_as_empty_translation(
    reset_translation_service,
):
    captured: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        captured.extend(items)
        return completion_response([translated_record(item) for item in items])

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(
        [TranslationRequest("NASA-EMPTY", "A title", "")]
    )

    assert captured[0]["description_en"] == ""
    assert results["NASA-EMPTY"].status == TranslationStatus.COMPLETED
    assert results["NASA-EMPTY"].description == ""


@pytest.mark.anyio
async def test_malformed_model_json_fails_the_batch_without_retry(
    reset_translation_service,
):
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "not valid json"}}]},
        )

    service = make_service(
        httpx.MockTransport(handler),
        groq_max_retries=3,
    )
    results = await service.translate_items(make_requests(2))

    assert calls == 1
    assert all(
        result.status == TranslationStatus.TRANSLATION_FAILED
        for result in results.values()
    )


@pytest.mark.anyio
async def test_duplicate_json_keys_fail_the_batch(reset_translation_service):
    duplicate_key_content = (
        '{"translations":[{"nasa_id":"NASA-0","nasa_id":"NASA-1",'
        '"title_pl":"PL:title","description_pl":"PL:description"}]}'
    )

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": duplicate_key_content}}]},
        )

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(make_requests(2))

    assert all(
        result.status == TranslationStatus.TRANSLATION_FAILED
        for result in results.values()
    )


@pytest.mark.anyio
async def test_missing_translation_fails_only_the_missing_item(
    reset_translation_service,
):
    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        return completion_response([translated_record(items[0])])

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(make_requests(2))

    assert results["NASA-0"].status == TranslationStatus.COMPLETED
    assert results["NASA-1"].status == TranslationStatus.TRANSLATION_FAILED
    assert results["NASA-1"].title is None


@pytest.mark.anyio
@pytest.mark.parametrize(
    "invalid_title,invalid_description",
    [
        ("", "PL:Description 0"),
        ("Title 0", "PL:Description 0"),
        (None, "PL:Description 0"),
        ("PL:Title 0", None),
    ],
)
async def test_empty_unchanged_or_malformed_fields_fail_validation(
    reset_translation_service, invalid_title, invalid_description
):
    def handler(request: httpx.Request) -> httpx.Response:
        _body, items = input_items(request)
        return completion_response(
            [
                {
                    "nasa_id": items[0]["nasa_id"],
                    "title_pl": invalid_title,
                    "description_pl": invalid_description,
                }
            ]
        )

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(make_requests(1))

    assert results["NASA-0"].status == TranslationStatus.TRANSLATION_FAILED
    assert results["NASA-0"].title is None
    assert results["NASA-0"].description is None


@pytest.mark.anyio
async def test_unknown_nasa_id_fails_batch_instead_of_misassociating_results(
    reset_translation_service,
):
    def handler(_request: httpx.Request) -> httpx.Response:
        return completion_response(
            [
                {
                    "nasa_id": "NASA-UNKNOWN",
                    "title_pl": "PL:Title",
                    "description_pl": "PL:Description",
                }
            ]
        )

    service = make_service(httpx.MockTransport(handler))
    results = await service.translate_items(make_requests(2))

    assert all(
        result.status == TranslationStatus.TRANSLATION_FAILED
        for result in results.values()
    )


@pytest.mark.anyio
async def test_failure_in_one_batch_does_not_prevent_later_batches(
    reset_translation_service,
):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        _body, items = input_items(request)
        if calls == 1:
            return httpx.Response(500, json={"error": "server error"})
        return completion_response([translated_record(item) for item in items])

    service = make_service(
        httpx.MockTransport(handler),
        groq_batch_size=2,
    )
    results = await service.translate_items(make_requests(4))

    assert calls == 2
    assert results["NASA-0"].status == TranslationStatus.TRANSLATION_FAILED
    assert results["NASA-1"].status == TranslationStatus.TRANSLATION_FAILED
    assert results["NASA-2"].status == TranslationStatus.COMPLETED
    assert results["NASA-3"].status == TranslationStatus.COMPLETED


@pytest.mark.anyio
async def test_rate_limit_retry_respects_retry_after(
    reset_translation_service, monkeypatch
):
    calls = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(
                429,
                headers={"Retry-After": "2"},
                json={"error": "rate limited"},
            )
        _body, items = input_items(request)
        return completion_response([translated_record(item) for item in items])

    async def record_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(asyncio, "sleep", record_sleep)
    service = make_service(
        httpx.MockTransport(handler),
        groq_max_retries=2,
    )
    results = await service.translate_items(make_requests(1))

    assert calls == 2
    assert delays == [2.0]
    assert results["NASA-0"].status == TranslationStatus.COMPLETED


@pytest.mark.anyio
async def test_server_errors_retry_with_exponential_backoff(
    reset_translation_service, monkeypatch
):
    calls = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(503, json={"error": "unavailable"})
        _body, items = input_items(request)
        return completion_response([translated_record(item) for item in items])

    async def record_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(asyncio, "sleep", record_sleep)
    service = make_service(
        httpx.MockTransport(handler),
        groq_max_retries=2,
    )
    results = await service.translate_items(make_requests(1))

    assert calls == 3
    assert delays == [0.5, 1.0]
    assert results["NASA-0"].status == TranslationStatus.COMPLETED


@pytest.mark.anyio
async def test_timeout_and_network_errors_are_retried(
    reset_translation_service, monkeypatch
):
    calls = 0
    delays: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ReadTimeout("timeout", request=request)
        if calls == 2:
            raise httpx.ConnectError("network unavailable", request=request)
        _body, items = input_items(request)
        return completion_response([translated_record(item) for item in items])

    async def record_sleep(delay: float) -> None:
        delays.append(delay)

    monkeypatch.setattr(asyncio, "sleep", record_sleep)
    service = make_service(
        httpx.MockTransport(handler),
        groq_max_retries=2,
    )
    results = await service.translate_items(make_requests(1))

    assert calls == 3
    assert delays == [0.5, 1.0]
    assert results["NASA-0"].status == TranslationStatus.COMPLETED


@pytest.mark.anyio
@pytest.mark.parametrize("status_code", [401, 403])
async def test_authentication_errors_are_not_retried(
    reset_translation_service, status_code
):
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status_code, json={"error": "forbidden"})

    service = make_service(
        httpx.MockTransport(handler),
        groq_max_retries=3,
    )
    results = await service.translate_items(make_requests(1))

    assert calls == 1
    assert results["NASA-0"].status == TranslationStatus.TRANSLATION_FAILED
    assert "credentials" in (results["NASA-0"].error or "")


@pytest.mark.anyio
async def test_missing_api_key_fails_without_network_request(reset_translation_service):
    calls = 0

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return completion_response([])

    service = make_service(
        httpx.MockTransport(handler),
        groq_api_key=" ",
    )
    results = await service.translate_items(make_requests(2))

    assert calls == 0
    assert all(
        result.status == TranslationStatus.TRANSLATION_FAILED
        for result in results.values()
    )
