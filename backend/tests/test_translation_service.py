import httpx
import pytest

from config import Settings
from models.translation_service import (
    MAX_SEGMENT_BYTES,
    TranslationError,
    TranslationService,
    TranslationStatus,
    split_into_byte_chunks,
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


def test_split_into_byte_chunks_empty_and_validation():
    assert split_into_byte_chunks("") == []
    assert split_into_byte_chunks("   \n\t  ") == []
    with pytest.raises(ValueError, match="max_bytes must be positive."):
        split_into_byte_chunks("Hello", max_bytes=0)


def test_split_into_byte_chunks_sentence_aware_and_byte_limit():
    text = (
        "First sentence about a supernova. "
        "Second sentence about cosmic rays. "
        "Third sentence about neutron stars."
    )
    chunks = split_into_byte_chunks(text, max_bytes=75)
    assert len(chunks) == 2
    assert chunks[0] == (
        "First sentence about a supernova. Second sentence about cosmic rays."
    )
    assert chunks[1] == "Third sentence about neutron stars."
    for chunk in chunks:
        assert len(chunk.encode("utf-8")) <= 75


def test_split_into_byte_chunks_long_sentence_and_multibyte_word():
    long_sentence = " ".join(["supernova"] * 80)
    chunks = split_into_byte_chunks(long_sentence, max_bytes=MAX_SEGMENT_BYTES)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk.encode("utf-8")) <= MAX_SEGMENT_BYTES

    multibyte = "ż" * 300
    mb_chunks = split_into_byte_chunks(multibyte, max_bytes=50)
    assert len(mb_chunks) > 1
    for chunk in mb_chunks:
        assert len(chunk.encode("utf-8")) <= 50


@pytest.mark.anyio
async def test_translate_text_success_with_contact_email(reset_translation_service):
    captured: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(dict(request.url.params))
        return httpx.Response(
            200,
            json={
                "responseStatus": 200,
                "responseData": {"translatedText": "Wybuch supernowej"},
            },
        )

    settings = Settings(
        _env_file=None,
        mymemory_contact_email="contact@example.com",
        mymemory_api_url="https://api.mymemory.translated.net/get",
    )
    service = TranslationService(
        transport=httpx.MockTransport(handler),
        settings=settings,
    )

    result = await service.translate_text("Supernova explosion")

    assert result == "Wybuch supernowej"
    assert captured == [
        {
            "q": "Supernova explosion",
            "langpair": "en|pl",
            "de": "contact@example.com",
        }
    ]


@pytest.mark.anyio
async def test_translate_text_omits_blank_email_and_skips_empty(
    reset_translation_service,
):
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert "de" not in request.url.params
        return httpx.Response(
            200,
            json={
                "responseStatus": 200,
                "responseData": {"translatedText": "Mgławica"},
            },
        )

    settings = Settings(_env_file=None, mymemory_contact_email="   ")
    service = TranslationService(
        transport=httpx.MockTransport(handler),
        settings=settings,
    )

    assert await service.translate_text("   ") == ""
    assert calls == 0
    assert await service.translate_text("Nebula") == "Mgławica"
    assert calls == 1


@pytest.mark.anyio
async def test_translate_text_splits_long_text_into_multiple_requests(
    reset_translation_service,
):
    queries: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params["q"]
        queries.append(q)
        return httpx.Response(
            200,
            json={
                "responseStatus": 200,
                "responseData": {"translatedText": f"PL:{len(queries)}"},
            },
        )

    service = TranslationService(
        transport=httpx.MockTransport(handler),
        settings=Settings(_env_file=None),
    )
    long_text = ". ".join([f"Sentence number {i} about astronomy" for i in range(25)])
    result = await service.translate_text(long_text)

    assert len(queries) > 1
    for q in queries:
        assert len(q.encode("utf-8")) <= MAX_SEGMENT_BYTES
    assert result == " ".join(f"PL:{i}" for i in range(1, len(queries) + 1))


@pytest.mark.anyio
@pytest.mark.parametrize(
    "status_code,json_body,expected_msg",
    [
        (429, {"error": "Too Many Requests"}, "rate limit exceeded"),
        (500, {"error": "Server error"}, "HTTP status 500"),
        (
            200,
            {"quotaFinished": True, "responseStatus": 403},
            "quota finished",
        ),
        (
            200,
            {"responseStatus": 403, "responseDetails": "INVALID EMAIL"},
            "INVALID EMAIL",
        ),
        (200, {"responseStatus": 200, "responseData": None}, "missing responseData"),
        (
            200,
            {"responseStatus": 200, "responseData": {"translatedText": "   "}},
            "missing translatedText",
        ),
        (
            200,
            {
                "responseStatus": 200,
                "responseData": {
                    "translatedText": (
                        "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS"
                    )
                },
            },
            "MyMemory quota warning returned",
        ),
        (
            200,
            {
                "responseStatus": 200,
                "responseData": {"translatedText": "mymemory warning: quota exceeded"},
            },
            "MyMemory quota warning returned",
        ),
    ],
)
async def test_translate_text_raises_on_api_errors(
    reset_translation_service, status_code, json_body, expected_msg
):
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=json_body)

    service = TranslationService(
        transport=httpx.MockTransport(handler),
        settings=Settings(_env_file=None),
    )

    with pytest.raises(TranslationError, match=expected_msg):
        await service.translate_text("Supernova")


@pytest.mark.anyio
async def test_translate_text_raises_on_timeout_and_request_error(
    reset_translation_service,
):
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    service = TranslationService(
        transport=httpx.MockTransport(timeout_handler),
        settings=Settings(_env_file=None),
    )
    with pytest.raises(TranslationError, match="timed out"):
        await service.translate_text("Supernova")

    def connect_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Network down", request=request)

    service = TranslationService(
        transport=httpx.MockTransport(connect_handler),
        settings=Settings(_env_file=None),
    )
    with pytest.raises(TranslationError, match="request failed"):
        await service.translate_text("Supernova")


@pytest.mark.anyio
async def test_translate_item_fields_success_and_partial_failure(
    reset_translation_service,
):
    def ok_handler(request: httpx.Request) -> httpx.Response:
        q = request.url.params["q"]
        mapping = {
            "Supernova": "Supernowa",
            "A bright star explosion.": "Jasna eksplozja gwiazdy.",
        }
        return httpx.Response(
            200,
            json={
                "responseStatus": 200,
                "responseData": {"translatedText": mapping[q]},
            },
        )

    service = TranslationService(
        transport=httpx.MockTransport(ok_handler),
        settings=Settings(_env_file=None),
    )
    ok_result = await service.translate_item_fields(
        "Supernova", "A bright star explosion."
    )
    assert ok_result.status == TranslationStatus.COMPLETED
    assert ok_result.title == "Supernowa"
    assert ok_result.description == "Jasna eksplozja gwiazdy."
    assert ok_result.error is None

    def failing_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": "rate limited"})

    service = TranslationService(
        transport=httpx.MockTransport(failing_handler),
        settings=Settings(_env_file=None),
    )
    failed_result = await service.translate_item_fields(
        "Supernova", "A bright star explosion."
    )
    assert failed_result.status == TranslationStatus.TRANSLATION_FAILED
    assert failed_result.title is None
    assert failed_result.description is None
    assert failed_result.error is not None

    def warning_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "responseStatus": 200,
                "responseData": {
                    "translatedText": (
                        "MYMEMORY WARNING: YOU USED ALL AVAILABLE FREE TRANSLATIONS"
                    )
                },
            },
        )

    service = TranslationService(
        transport=httpx.MockTransport(warning_handler),
        settings=Settings(_env_file=None),
    )
    warning_result = await service.translate_item_fields(
        "Supernova", "A bright star explosion."
    )
    assert warning_result.status == TranslationStatus.TRANSLATION_FAILED
    assert warning_result.title is None
    assert warning_result.description is None
    assert "quota warning" in (warning_result.error or "")
