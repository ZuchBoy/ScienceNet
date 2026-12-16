import asyncio
import re
from dataclasses import dataclass
from enum import StrEnum

import httpx

from config import Settings

MAX_SEGMENT_BYTES = 500
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+|\n+")


class TranslationStatus(StrEnum):
    """Status values for persisted Polish translations."""

    COMPLETED = "completed"
    TRANSLATION_FAILED = "translation_failed"


class TranslationError(Exception):
    """Raised when MyMemory translation fails or returns an invalid response."""

    def __init__(self, message: str, retryable: bool = False):
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class ItemTranslationResult:
    """Outcome of translating a NASA item's title and description."""

    status: TranslationStatus
    title: str | None = None
    description: str | None = None
    error: str | None = None


def _utf8_len(text: str) -> int:
    return len(text.encode("utf-8"))


def _split_oversized_token(token: str, max_bytes: int) -> list[str]:
    """Split a single token that exceeds max_bytes into UTF-8 safe slices."""
    slices: list[str] = []
    current = ""
    for char in token:
        candidate = current + char
        if _utf8_len(candidate) <= max_bytes:
            current = candidate
        else:
            if current:
                slices.append(current)
            current = char
    if current:
        slices.append(current)
    return slices


def _split_long_segment(segment: str, max_bytes: int) -> list[str]:
    """Split a sentence exceeding max_bytes on word boundaries."""
    words = segment.split()
    chunks: list[str] = []
    current = ""
    for word in words:
        if _utf8_len(word) > max_bytes:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_oversized_token(word, max_bytes))
            continue
        candidate = word if not current else f"{current} {word}"
        if _utf8_len(candidate) <= max_bytes:
            current = candidate
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def split_into_byte_chunks(text: str, max_bytes: int = MAX_SEGMENT_BYTES) -> list[str]:
    """Split text into sentence-aware chunks each <= max_bytes in UTF-8."""
    stripped = text.strip()
    if not stripped:
        return []
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive.")

    sentences = [
        part.strip() for part in SENTENCE_SPLIT_PATTERN.split(stripped) if part.strip()
    ]
    chunks: list[str] = []
    current = ""

    for sentence in sentences:
        if _utf8_len(sentence) > max_bytes:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(_split_long_segment(sentence, max_bytes))
            continue

        candidate = sentence if not current else f"{current} {sentence}"
        if _utf8_len(candidate) <= max_bytes:
            current = candidate
        else:
            chunks.append(current)
            current = sentence

    if current:
        chunks.append(current)
    return chunks


class TranslationService:
    """Singleton client for translating English text to Polish via MyMemory."""

    _instance: "TranslationService | None" = None

    def __new__(
        cls,
        transport: httpx.AsyncBaseTransport | None = None,
        settings: Settings | None = None,
    ):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._transport = None
            cls._instance._settings = Settings()
        if transport is not None:
            cls._instance._transport = transport
        if settings is not None:
            cls._instance._settings = settings
        return cls._instance

    async def _translate_chunk(self, chunk: str) -> str:
        params: dict[str, str] = {
            "q": chunk,
            "langpair": "en|pl",
        }
        email = self._settings.mymemory_contact_email.strip()
        if email:
            params["de"] = email

        max_retries = self._settings.mymemory_max_retries
        for attempt in range(max_retries + 1):
            try:
                return await self._request_translation(chunk, params)
            except TranslationError as exc:
                if not exc.retryable or attempt == max_retries:
                    raise
                await asyncio.sleep(min(0.25 * (2**attempt), 2.0))

    async def _request_translation(self, chunk: str, params: dict[str, str]) -> str:
        try:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=self._settings.mymemory_timeout_seconds,
            ) as client:
                response = await client.get(
                    self._settings.mymemory_api_url,
                    params=params,
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            raise TranslationError(
                f"MyMemory request timed out: {exc}", retryable=True
            ) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status == 429:
                raise TranslationError(
                    "MyMemory rate limit exceeded (HTTP 429).",
                    retryable=True,
                ) from exc
            if status == 408:
                raise TranslationError(
                    "MyMemory request timed out (HTTP 408).",
                    retryable=True,
                ) from exc
            raise TranslationError(
                f"MyMemory API returned HTTP status {status}.",
                retryable=status >= 500,
            ) from exc
        except httpx.RequestError as exc:
            raise TranslationError(
                f"MyMemory request failed: {exc}", retryable=True
            ) from exc
        except ValueError as exc:
            raise TranslationError("MyMemory returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise TranslationError("MyMemory returned unexpected payload format.")

        if payload.get("quotaFinished") is True:
            raise TranslationError("MyMemory daily translation quota finished.")

        response_status = payload.get("responseStatus")
        if response_status != 200:
            details = payload.get("responseDetails") or "Unknown API error"
            raise TranslationError(
                f"MyMemory error (status {response_status}): {details}",
                retryable=(
                    isinstance(response_status, int)
                    and (response_status in (408, 429) or response_status >= 500)
                ),
            )

        response_data = payload.get("responseData")
        if not isinstance(response_data, dict):
            raise TranslationError("MyMemory response missing responseData.")

        translated = response_data.get("translatedText")
        if not isinstance(translated, str) or not translated.strip():
            raise TranslationError("MyMemory response missing translatedText.")

        normalized_translation = translated.strip()
        if normalized_translation.upper().startswith("MYMEMORY WARNING:"):
            raise TranslationError(
                f"MyMemory quota warning returned: {normalized_translation}"
            )
        if normalized_translation.casefold() == chunk.strip().casefold():
            raise TranslationError(
                "MyMemory returned unchanged source text; translation is invalid."
            )

        return normalized_translation

    async def translate_text(self, text: str) -> str:
        """Translate English text into Polish, splitting into <=500-byte chunks."""
        chunks = split_into_byte_chunks(text)
        if not chunks:
            return ""
        translated_parts = [await self._translate_chunk(chunk) for chunk in chunks]
        return " ".join(translated_parts)

    async def translate_item_fields(
        self, title: str, description: str
    ) -> ItemTranslationResult:
        """Translate a NASA item's title and description without silent fallback."""
        try:
            translated_title = await self.translate_text(title)
            translated_description = await self.translate_text(description)
        except TranslationError as exc:
            return ItemTranslationResult(
                status=TranslationStatus.TRANSLATION_FAILED,
                title=None,
                description=None,
                error=str(exc),
            )

        return ItemTranslationResult(
            status=TranslationStatus.COMPLETED,
            title=translated_title,
            description=translated_description,
            error=None,
        )
