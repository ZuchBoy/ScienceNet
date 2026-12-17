import asyncio
import json
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from enum import StrEnum
from typing import Any

import httpx

from config import Settings

logger = logging.getLogger(__name__)
MAX_DESCRIPTION_CHARACTERS = 300

SYSTEM_PROMPT = (
    "Translate every supplied English title and description into natural Polish. "
    "Preserve scientific terminology, names, dates, numbers, and units. Do not "
    "summarize, simplify, omit, or add information. For an empty source field, "
    "return an empty string. Return only a JSON object with a 'translations' "
    "array. Each array item must contain exactly 'nasa_id', 'title_pl', and "
    "'description_pl', using the matching input nasa_id."
)


class TranslationStatus(StrEnum):
    """Status values for persisted Polish translations."""

    COMPLETED = "completed"
    TRANSLATION_FAILED = "translation_failed"


class TranslationError(Exception):
    """Raised when a Groq request fails or its response is invalid."""

    def __init__(
        self,
        message: str,
        retryable: bool = False,
        category: str = "translation_error",
        http_status: int | None = None,
        retry_after: float | None = None,
    ):
        super().__init__(message)
        self.retryable = retryable
        self.category = category
        self.http_status = http_status
        self.retry_after = retry_after


@dataclass(frozen=True)
class TranslationRequest:
    """English content for one NASA media record to translate."""

    nasa_id: str
    title: str
    description: str


@dataclass(frozen=True)
class ItemTranslationResult:
    """Outcome of translating a NASA item's title and description."""

    status: TranslationStatus
    title: str | None = None
    description: str | None = None
    error: str | None = None


class TranslationService:
    """Singleton client for batched English-to-Polish translations via Groq."""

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

    @property
    def batch_size(self) -> int:
        """Return the configured number of items translated per Groq request."""
        return self._settings.groq_batch_size

    @staticmethod
    def _truncate_description(text: str, max_length: int) -> str:
        if not text.strip():
            return ""
        if len(text) <= max_length:
            return text

        prefix = text[:max_length]
        if prefix[-1].isspace():
            return prefix.rstrip()

        boundary = next(
            (
                index
                for index in range(len(prefix) - 1, -1, -1)
                if prefix[index].isspace()
            ),
            -1,
        )
        return prefix[:boundary].rstrip() if boundary > 0 else prefix

    async def translate_items(
        self,
        items: list[TranslationRequest],
    ) -> dict[str, ItemTranslationResult]:
        """Translate NASA items in bounded batches, keyed by their NASA IDs."""
        if not items:
            return {}

        nasa_ids = [item.nasa_id for item in items]
        if any(not nasa_id.strip() for nasa_id in nasa_ids):
            raise ValueError("Every translation request must have a nasa_id.")
        if len(set(nasa_ids)) != len(nasa_ids):
            raise ValueError("Translation request nasa_id values must be unique.")

        if not self._settings.groq_api_key.strip():
            logger.error("Groq translation unavailable: category=configuration_error.")
            return {
                item.nasa_id: self._failed_result(
                    "Groq API key is not configured.",
                )
                for item in items
            }

        prepared_items = [
            TranslationRequest(
                nasa_id=item.nasa_id,
                title=item.title,
                description=self._truncate_description(
                    item.description,
                    MAX_DESCRIPTION_CHARACTERS,
                ),
            )
            for item in items
        ]
        results: dict[str, ItemTranslationResult] = {}
        batch_size = self._settings.groq_batch_size
        for start in range(0, len(prepared_items), batch_size):
            batch = prepared_items[start : start + batch_size]
            try:
                batch_results = await self._translate_batch(batch)
            except TranslationError as exc:
                logger.error(
                    "Groq translation batch failed: category=%s http_status=%s "
                    "item_count=%d.",
                    exc.category,
                    exc.http_status,
                    len(batch),
                )
                batch_results = {
                    item.nasa_id: self._failed_result(str(exc)) for item in batch
                }
            results.update(batch_results)
        return results

    async def _translate_batch(
        self,
        batch: list[TranslationRequest],
    ) -> dict[str, ItemTranslationResult]:
        max_retries = self._settings.groq_max_retries
        for attempt in range(max_retries + 1):
            logger.info(
                "Groq translation attempt started: attempt=%d/%d item_count=%d.",
                attempt + 1,
                max_retries + 1,
                len(batch),
            )
            try:
                content = await self._request_completion(batch)
                return self._parse_translations(batch, content)
            except TranslationError as exc:
                retrying = exc.retryable and attempt < max_retries
                logger.warning(
                    "Groq translation attempt failed: category=%s http_status=%s "
                    "attempt=%d/%d retrying=%s.",
                    exc.category,
                    exc.http_status,
                    attempt + 1,
                    max_retries + 1,
                    retrying,
                )
                if not retrying:
                    raise
                delay = (
                    exc.retry_after
                    if exc.retry_after is not None
                    else min(0.5 * (2**attempt), 8.0)
                )
                await asyncio.sleep(delay)

        raise RuntimeError("Groq translation retry loop exited unexpectedly.")

    async def _request_completion(self, batch: list[TranslationRequest]) -> str:
        if not self._settings.groq_model.strip():
            raise TranslationError(
                "Groq model is not configured.",
                category="configuration_error",
            )

        request_items = [
            {
                "nasa_id": item.nasa_id,
                "title_en": item.title,
                "description_en": item.description,
            }
            for item in batch
        ]
        request_body = {
            "model": self._settings.groq_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(request_items, ensure_ascii=False),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }
        endpoint = f"{self._settings.groq_api_url.rstrip('/')}/chat/completions"

        try:
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=self._settings.groq_timeout_seconds,
            ) as client:
                response = await client.post(
                    endpoint,
                    headers={
                        "Authorization": f"Bearer {self._settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_body,
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException as exc:
            raise TranslationError(
                "Groq request timed out.",
                retryable=True,
                category="timeout",
            ) from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in (401, 403):
                raise TranslationError(
                    "Groq rejected the configured API credentials or permissions.",
                    category="authentication_error",
                    http_status=status,
                ) from exc
            if status == 429:
                raise TranslationError(
                    "Groq rate limit was reached.",
                    retryable=True,
                    category="rate_limit",
                    http_status=status,
                    retry_after=self._parse_retry_after(
                        exc.response.headers.get("Retry-After")
                    ),
                ) from exc
            if status == 408:
                raise TranslationError(
                    "Groq request timed out.",
                    retryable=True,
                    category="timeout",
                    http_status=status,
                    retry_after=self._parse_retry_after(
                        exc.response.headers.get("Retry-After")
                    ),
                ) from exc
            if status >= 500:
                raise TranslationError(
                    "Groq server error.",
                    retryable=True,
                    category="server_error",
                    http_status=status,
                    retry_after=self._parse_retry_after(
                        exc.response.headers.get("Retry-After")
                    ),
                ) from exc
            raise TranslationError(
                "Groq returned an unsuccessful HTTP response.",
                category="http_error",
                http_status=status,
            ) from exc
        except httpx.RequestError as exc:
            raise TranslationError(
                "Groq network request failed.",
                retryable=True,
                category="network_error",
            ) from exc
        except ValueError as exc:
            raise TranslationError(
                "Groq returned invalid JSON.",
                category="invalid_response",
            ) from exc

        if not isinstance(payload, dict):
            raise TranslationError(
                "Groq returned an unexpected response format.",
                category="invalid_response",
            )
        choices = payload.get("choices")
        if (
            not isinstance(choices, list)
            or not choices
            or not isinstance(choices[0], dict)
        ):
            raise TranslationError(
                "Groq response did not contain a completion.",
                category="invalid_response",
            )
        message = choices[0].get("message")
        if not isinstance(message, dict) or not isinstance(message.get("content"), str):
            raise TranslationError(
                "Groq completion did not contain text.",
                category="invalid_response",
            )
        return message["content"]

    @staticmethod
    def _parse_retry_after(value: str | None) -> float | None:
        if value is None:
            return None
        try:
            seconds = float(value)
            return max(0.0, seconds) if math.isfinite(seconds) else None
        except ValueError:
            try:
                retry_at = parsedate_to_datetime(value)
            except (TypeError, ValueError, OverflowError):
                return None
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            return max(
                0.0,
                (retry_at - datetime.now(timezone.utc)).total_seconds(),
            )

    def _parse_translations(
        self,
        batch: list[TranslationRequest],
        content: str,
    ) -> dict[str, ItemTranslationResult]:
        try:
            payload: Any = json.loads(
                content,
                object_pairs_hook=self._json_object_without_duplicate_keys,
            )
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise TranslationError(
                "Groq returned malformed translation JSON.",
                category="invalid_response",
            ) from exc

        if (
            not isinstance(payload, dict)
            or set(payload) != {"translations"}
            or not isinstance(payload.get("translations"), list)
        ):
            raise TranslationError(
                "Groq response is missing its translations array.",
                category="invalid_response",
            )

        requested_ids = {item.nasa_id for item in batch}
        records: dict[str, dict[str, Any]] = {}
        duplicate_ids: set[str] = set()
        for record in payload["translations"]:
            if not isinstance(record, dict):
                raise TranslationError(
                    "Groq returned a malformed translation item.",
                    category="invalid_response",
                )
            nasa_id = record.get("nasa_id")
            if not isinstance(nasa_id, str) or nasa_id not in requested_ids:
                raise TranslationError(
                    "Groq returned an unknown NASA item identifier.",
                    category="invalid_response",
                )
            if nasa_id in records:
                duplicate_ids.add(nasa_id)
            else:
                records[nasa_id] = record

        results: dict[str, ItemTranslationResult] = {}
        for item in batch:
            record = records.get(item.nasa_id)
            if record is None:
                results[item.nasa_id] = self._failed_result(
                    "Groq response omitted this NASA item.",
                )
                continue
            if item.nasa_id in duplicate_ids:
                results[item.nasa_id] = self._failed_result(
                    "Groq response duplicated this NASA item.",
                )
                continue
            if set(record) != {"nasa_id", "title_pl", "description_pl"}:
                results[item.nasa_id] = self._failed_result(
                    "Groq returned malformed translation fields.",
                )
                continue

            title = self._validated_translation(item.title, record["title_pl"])
            description = self._validated_translation(
                item.description,
                record["description_pl"],
            )
            if title is None or description is None:
                results[item.nasa_id] = self._failed_result(
                    "Groq returned an empty or invalid translation.",
                )
                continue
            results[item.nasa_id] = ItemTranslationResult(
                status=TranslationStatus.COMPLETED,
                title=title,
                description=description,
            )
        return results

    @staticmethod
    def _json_object_without_duplicate_keys(
        pairs: list[tuple[str, Any]],
    ) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Groq JSON response contains duplicate keys.")
            result[key] = value
        return result

    @staticmethod
    def _validated_translation(source: str, value: Any) -> str | None:
        if not isinstance(value, str):
            return None
        translated = value.strip()
        if not source.strip():
            return "" if not translated else None
        if not translated or translated.casefold() == source.strip().casefold():
            return None
        return translated

    @staticmethod
    def _failed_result(error: str) -> ItemTranslationResult:
        return ItemTranslationResult(
            status=TranslationStatus.TRANSLATION_FAILED,
            error=error,
        )
