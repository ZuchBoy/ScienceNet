import asyncio
import logging
from collections.abc import AsyncGenerator, Iterator
from copy import deepcopy
from datetime import date, datetime, timezone
from typing import Any

from fastapi import HTTPException
from pymongo.errors import PyMongoError

from models.database import DatabaseNotConnectedError
from models.nasa_client import NasaApiClient
from models.nasa_media_repository import NasaMediaRepository
from models.translation_service import (
    ItemTranslationResult,
    TranslationRequest,
    TranslationService,
    TranslationStatus,
)

logger = logging.getLogger(__name__)


class SearchController:
    """Singleton controller handling cached NASA image searches."""

    _instance: "SearchController | None" = None

    def __new__(
        cls,
        client: NasaApiClient | None = None,
        repository: NasaMediaRepository | None = None,
        translation_service: TranslationService | None = None,
    ):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = NasaApiClient()
            cls._instance._repository = NasaMediaRepository()
            cls._instance._translation_service = TranslationService()
        if client is not None:
            cls._instance._client = client
        if repository is not None:
            cls._instance._repository = repository
        if translation_service is not None:
            cls._instance._translation_service = translation_service
        return cls._instance

    def _utc_now(self) -> datetime:
        return datetime.now(timezone.utc)

    @staticmethod
    def normalize_query(query: str) -> str:
        normalized_query = " ".join(query.split()).casefold()
        if not normalized_query:
            raise HTTPException(
                status_code=400,
                detail="Query parameter 'q' must not be empty.",
            )
        return normalized_query

    async def search_images(
        self,
        query: str,
        page: int = 1,
        page_size: int = 100,
    ) -> dict[str, Any]:
        """Return NASA search items from today's cache or refresh them from NASA."""
        normalized_query = self.normalize_query(query)
        try:
            return await self._search_normalized_query(
                normalized_query,
                page,
                page_size,
            )
        except (DatabaseNotConnectedError, PyMongoError) as exc:
            raise HTTPException(
                status_code=503,
                detail="NASA search storage is temporarily unavailable.",
            ) from exc

    async def stream_images(self, query: str) -> AsyncGenerator[dict[str, Any], None]:
        """Yield metadata, translated NASA items, and a terminal NDJSON event."""
        normalized_query = self.normalize_query(query)
        try:
            async for event in self._stream_normalized_query(normalized_query):
                yield event
        except asyncio.CancelledError:
            raise
        except (DatabaseNotConnectedError, PyMongoError):
            logger.exception("NASA search stream failed: category=storage_error.")
            yield {
                "type": "error",
                "message": "Search storage is temporarily unavailable.",
                "_status_code": 503,
            }
        except HTTPException as exc:
            logger.warning(
                "NASA search stream failed: category=upstream_error status=%d.",
                exc.status_code,
            )
            yield {
                "type": "error",
                "message": "NASA search is temporarily unavailable.",
                "_status_code": exc.status_code,
            }
        except Exception:
            logger.exception("NASA search stream failed: category=internal_error.")
            yield {
                "type": "error",
                "message": "The search could not be completed.",
                "_status_code": 500,
            }

    async def _stream_normalized_query(
        self,
        query: str,
    ) -> AsyncGenerator[dict[str, Any], None]:
        now = self._utc_now()
        cache = await self._repository.get_search_cache(query)
        if self._cache_is_current(cache, now):
            nasa_ids = cache["nasa_ids"]
            documents = await self._repository.get_media_by_ids(nasa_ids)
            if self._cache_documents_are_complete(nasa_ids, documents):
                retry_items: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
                cache_usable = True
                for nasa_id in nasa_ids:
                    document = documents[nasa_id]
                    if not self._has_valid_translation(document):
                        original_item = document.get("nasa_item")
                        if self._item_metadata(original_item) is None:
                            cache_usable = False
                            break
                        retry_items.append((original_item, document))
                if cache_usable:
                    response_metadata = cache.get("response_metadata")
                    collection_metadata = cache.get("collection_metadata")
                    yield {
                        "type": "metadata",
                        "response": (
                            deepcopy(response_metadata)
                            if isinstance(response_metadata, dict)
                            else {}
                        ),
                        "collection": (
                            deepcopy(collection_metadata)
                            if isinstance(collection_metadata, dict)
                            else {}
                        ),
                    }
                    retry_ids = {item[1]["nasa_id"] for item in retry_items}
                    processed_ids: set[str] = set()
                    response_sequence = [("nasa_id", nasa_id) for nasa_id in nasa_ids]
                    next_index = 0
                    for batch in self._item_batches(retry_items):
                        retried_documents = await self._process_items(batch, now)
                        for nasa_id, document in retried_documents.items():
                            await self._repository.upsert_media_item(document)
                            documents[nasa_id] = document
                            processed_ids.add(nasa_id)
                        for event in self._ready_stream_events(
                            response_sequence,
                            documents,
                            retry_ids - processed_ids,
                            next_index,
                        ):
                            yield event
                            next_index += 1
                    for event in self._ready_stream_events(
                        response_sequence,
                        documents,
                        retry_ids - processed_ids,
                        next_index,
                    ):
                        yield event
                        next_index += 1
                    yield {"type": "done", "count": next_index}
                    return

        nasa_response = await self._client.search(query)
        collection = nasa_response.get("collection")
        if not isinstance(collection, dict) or not isinstance(
            collection.get("items"), list
        ):
            yield {
                "type": "error",
                "message": "NASA returned an invalid search response.",
                "_status_code": 502,
            }
            return

        raw_items = collection["items"]
        nasa_ids: list[str] = []
        seen_ids: set[str] = set()
        for item in raw_items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if nasa_id is not None and nasa_id not in seen_ids:
                seen_ids.add(nasa_id)
                nasa_ids.append(nasa_id)

        existing_documents = await self._repository.get_media_by_ids(nasa_ids)
        processing_items: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
        response_sequence: list[tuple[str, Any]] = []
        seen_item_ids: set[str] = set()
        cacheable = True

        for item in raw_items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if nasa_id is None:
                cacheable = False
                response_sequence.append(("item", self._mark_unidentified_item(item)))
                continue
            if nasa_id in seen_item_ids:
                continue

            seen_item_ids.add(nasa_id)
            processing_items.append((item, existing_documents.get(nasa_id)))
            response_sequence.append(("nasa_id", nasa_id))

        yield {
            "type": "metadata",
            "response": {
                key: value
                for key, value in nasa_response.items()
                if key != "collection"
            },
            "collection": {
                key: value for key, value in collection.items() if key != "items"
            },
        }

        processed_documents: dict[str, dict[str, Any]] = {}
        pending_ids = {
            nasa_id for kind, nasa_id in response_sequence if kind == "nasa_id"
        }
        next_index = 0
        for batch in self._item_batches(processing_items):
            batch_documents = await self._process_items(batch, now)
            for nasa_id, document in batch_documents.items():
                await self._repository.upsert_media_item(document)
                processed_documents[nasa_id] = document
            for event in self._ready_stream_events(
                response_sequence,
                processed_documents,
                pending_ids - processed_documents.keys(),
                next_index,
            ):
                yield event
                next_index += 1

        for event in self._ready_stream_events(
            response_sequence,
            processed_documents,
            pending_ids - processed_documents.keys(),
            next_index,
        ):
            yield event
            next_index += 1

        if cacheable:
            fetched_at = self._utc_now()
            await self._repository.upsert_search_cache(
                query,
                nasa_ids,
                fetched_at,
                response_metadata={
                    key: value
                    for key, value in nasa_response.items()
                    if key != "collection"
                },
                collection_metadata={
                    key: value for key, value in collection.items() if key != "items"
                },
            )

        yield {"type": "done", "count": next_index}

    def _item_batches(
        self,
        items: list[tuple[dict[str, Any], dict[str, Any] | None]],
    ) -> Iterator[list[tuple[dict[str, Any], dict[str, Any] | None]]]:
        batch_size = self._translation_service.batch_size
        for start in range(0, len(items), batch_size):
            yield items[start : start + batch_size]

    def _ready_stream_events(
        self,
        response_sequence: list[tuple[str, Any]],
        documents: dict[str, dict[str, Any]],
        pending_ids: set[str],
        start_index: int,
    ) -> Iterator[dict[str, Any]]:
        for kind, value in response_sequence[start_index:]:
            if kind == "nasa_id":
                if value in pending_ids:
                    return
                item = self._build_response_item(documents[value])
            else:
                item = value
            yield {"type": "item", "item": item}

    async def _search_normalized_query(
        self,
        query: str,
        page: int,
        page_size: int,
    ) -> dict[str, Any]:
        now = self._utc_now()
        cache = await self._repository.get_search_cache(query, page, page_size)
        if self._cache_is_current(cache, now):
            nasa_ids = cache["nasa_ids"]
            documents = await self._repository.get_media_by_ids(nasa_ids)
            if self._cache_documents_are_complete(nasa_ids, documents):
                retry_items: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
                cache_usable = True
                for nasa_id in nasa_ids:
                    document = documents[nasa_id]
                    if not self._has_valid_translation(document):
                        original_item = document.get("nasa_item")
                        if self._item_metadata(original_item) is None:
                            cache_usable = False
                            break
                        retry_items.append((original_item, document))
                if cache_usable:
                    retried_documents = await self._process_items(retry_items, now)
                    for nasa_id, document in retried_documents.items():
                        await self._repository.upsert_media_item(document)
                        documents[nasa_id] = document
                    return self._build_cached_response(cache, nasa_ids, documents)

        nasa_response = await self._client.search(
            query,
            page=page,
            page_size=page_size,
        )
        collection = nasa_response.get("collection")
        if not isinstance(collection, dict) or not isinstance(
            collection.get("items"), list
        ):
            return nasa_response

        raw_items = collection["items"]
        nasa_ids: list[str] = []
        seen_ids: set[str] = set()
        for item in raw_items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if nasa_id is not None and nasa_id not in seen_ids:
                seen_ids.add(nasa_id)
                nasa_ids.append(nasa_id)

        existing_documents = await self._repository.get_media_by_ids(nasa_ids)
        processing_items: list[tuple[dict[str, Any], dict[str, Any] | None]] = []
        response_sequence: list[tuple[str, Any]] = []
        seen_item_ids: set[str] = set()
        cacheable = True

        for item in raw_items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if nasa_id is None:
                cacheable = False
                response_sequence.append(("item", self._mark_unidentified_item(item)))
                continue
            if nasa_id in seen_item_ids:
                continue

            seen_item_ids.add(nasa_id)
            processing_items.append((item, existing_documents.get(nasa_id)))
            response_sequence.append(("nasa_id", nasa_id))

        processed_documents = await self._process_items(processing_items, now)
        for document in processed_documents.values():
            await self._repository.upsert_media_item(document)

        response_items = [
            (
                self._build_response_item(processed_documents[value])
                if kind == "nasa_id"
                else value
            )
            for kind, value in response_sequence
        ]

        response = deepcopy(nasa_response)
        response["collection"]["items"] = response_items

        if cacheable:
            fetched_at = self._utc_now()
            await self._repository.upsert_search_cache(
                query,
                nasa_ids,
                fetched_at,
                response_metadata={
                    key: value
                    for key, value in nasa_response.items()
                    if key != "collection"
                },
                collection_metadata={
                    key: value for key, value in collection.items() if key != "items"
                },
                page=page,
                page_size=page_size,
            )

        return response

    async def _process_items(
        self,
        items: list[tuple[dict[str, Any], dict[str, Any] | None]],
        updated_at: datetime,
    ) -> dict[str, dict[str, Any]]:
        documents: dict[str, dict[str, Any]] = {}
        translation_requests: list[TranslationRequest] = []
        translation_sources: dict[str, tuple[str, str]] = {}

        for item, existing in items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if metadata is None or nasa_id is None:
                raise ValueError("NASA item is missing a stable nasa_id.")

            title_en = self._source_text(metadata.get("title"))
            description_en = self._source_text(metadata.get("description"))
            unchanged_content = (
                existing is not None
                and existing.get("title_en") == title_en
                and existing.get("description_en") == description_en
            )
            if unchanged_content and self._has_valid_translation(existing):
                title_pl = existing["title_pl"]
                description_pl = existing["description_pl"]
                translation_status = TranslationStatus.COMPLETED
            else:
                if unchanged_content:
                    title_en = self._source_text(existing.get("title_en"))
                    description_en = self._source_text(existing.get("description_en"))
                translation_requests.append(
                    TranslationRequest(
                        nasa_id=nasa_id,
                        title=title_en,
                        description=description_en,
                    )
                )
                translation_sources[nasa_id] = (title_en, description_en)
                title_pl = None
                description_pl = None
                translation_status = TranslationStatus.TRANSLATION_FAILED

            documents[nasa_id] = {
                "nasa_id": nasa_id,
                "nasa_item": deepcopy(item),
                "title_en": title_en,
                "description_en": description_en,
                "title_pl": title_pl,
                "description_pl": description_pl,
                "translation_status": translation_status.value,
                "updated_at": updated_at,
            }

        if translation_requests:
            translations = await self._translation_service.translate_items(
                translation_requests
            )
            for request in translation_requests:
                translation = translations.get(request.nasa_id)
                if translation is None:
                    translation = ItemTranslationResult(
                        status=TranslationStatus.TRANSLATION_FAILED,
                        error="Translation result was missing for this NASA item.",
                    )
                title_pl, description_pl, translation_status = self._translation_values(
                    *translation_sources[request.nasa_id],
                    translation,
                )
                documents[request.nasa_id].update(
                    {
                        "title_pl": title_pl,
                        "description_pl": description_pl,
                        "translation_status": translation_status.value,
                    }
                )
        return documents

    def _translation_values(
        self,
        title_en: str,
        description_en: str,
        translation: ItemTranslationResult,
    ) -> tuple[str | None, str | None, TranslationStatus]:
        if translation.status != TranslationStatus.COMPLETED:
            logger.warning(
                "Translation result rejected: field=item category=translation_failed."
            )
            return None, None, TranslationStatus.TRANSLATION_FAILED

        translated_fields = (
            ("title", title_en, translation.title),
            ("description", description_en, translation.description),
        )
        for field, source, translated in translated_fields:
            if not isinstance(translated, str):
                logger.warning(
                    "Translation result rejected: field=%s category=invalid_response.",
                    field,
                )
                return None, None, TranslationStatus.TRANSLATION_FAILED
            if not self._is_valid_translation(source, translated):
                logger.warning(
                    "Translation result rejected: field=%s category=validation_error.",
                    field,
                )
                return None, None, TranslationStatus.TRANSLATION_FAILED

        return (
            translation.title,
            translation.description,
            TranslationStatus.COMPLETED,
        )

    @staticmethod
    def _is_valid_translation(source: str, translated: str) -> bool:
        if not source.strip():
            return not translated.strip()
        return bool(translated.strip()) and (
            translated.strip().casefold() != source.strip().casefold()
        )

    @classmethod
    def _has_valid_translation(cls, document: dict[str, Any]) -> bool:
        if document.get("translation_status") != TranslationStatus.COMPLETED.value:
            return False
        title_en = document.get("title_en")
        description_en = document.get("description_en")
        title_pl = document.get("title_pl")
        description_pl = document.get("description_pl")
        return (
            isinstance(title_en, str)
            and isinstance(description_en, str)
            and isinstance(title_pl, str)
            and isinstance(description_pl, str)
            and cls._is_valid_translation(title_en, title_pl)
            and cls._is_valid_translation(description_en, description_pl)
        )

    def _build_response_item(self, document: dict[str, Any]) -> dict[str, Any]:
        item = deepcopy(document["nasa_item"])
        metadata = self._item_metadata(item)
        if metadata is None:
            return item

        is_translated = self._has_valid_translation(document)
        title_en = self._source_text(document.get("title_en"))
        description_en = self._source_text(document.get("description_en"))
        title_pl = document.get("title_pl") if is_translated else None
        description_pl = document.get("description_pl") if is_translated else None
        metadata.update(
            {
                "title_en": title_en,
                "description_en": description_en,
                "title_pl": title_pl,
                "description_pl": description_pl,
                "translation_status": (
                    TranslationStatus.COMPLETED.value
                    if is_translated
                    else TranslationStatus.TRANSLATION_FAILED.value
                ),
                "title": title_pl if is_translated else title_en,
                "description": (description_pl if is_translated else description_en),
            }
        )
        return item

    def _build_cached_response(
        self,
        cache: dict[str, Any],
        nasa_ids: list[str],
        documents: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        response_metadata = cache.get("response_metadata")
        response = (
            deepcopy(response_metadata) if isinstance(response_metadata, dict) else {}
        )
        collection_metadata = cache.get("collection_metadata")
        collection = (
            deepcopy(collection_metadata)
            if isinstance(collection_metadata, dict)
            else {}
        )
        collection["items"] = [
            self._build_response_item(documents[nasa_id]) for nasa_id in nasa_ids
        ]
        response["collection"] = collection
        return response

    def _mark_unidentified_item(self, item: Any) -> dict[str, Any]:
        if not isinstance(item, dict):
            logger.warning(
                "NASA item translation skipped: field=item category=invalid_response."
            )
            return {"data": [], "translation_status": "translation_failed"}
        response_item = deepcopy(item)
        metadata = self._item_metadata(response_item)
        if metadata is not None:
            logger.warning(
                "NASA item translation skipped: field=item category=missing_nasa_id."
            )
            title_en = self._source_text(metadata.get("title"))
            description_en = self._source_text(metadata.get("description"))
            metadata.update(
                {
                    "title_en": title_en,
                    "description_en": description_en,
                    "title_pl": None,
                    "description_pl": None,
                    "translation_status": TranslationStatus.TRANSLATION_FAILED.value,
                }
            )
        return response_item

    @staticmethod
    def _cache_documents_are_complete(
        nasa_ids: list[str],
        documents: dict[str, dict[str, Any]],
    ) -> bool:
        return all(
            nasa_id in documents
            and isinstance(documents[nasa_id].get("nasa_item"), dict)
            and SearchController._item_metadata(documents[nasa_id]["nasa_item"])
            is not None
            for nasa_id in nasa_ids
        )

    @classmethod
    def _cache_is_current(
        cls,
        cache: dict[str, Any] | None,
        now: datetime,
    ) -> bool:
        if cache is None:
            return False
        nasa_ids = cache.get("nasa_ids")
        if (
            not isinstance(nasa_ids, list)
            or any(not isinstance(nasa_id, str) or not nasa_id for nasa_id in nasa_ids)
            or len(nasa_ids) != len(set(nasa_ids))
        ):
            return False

        fetched_at = cache.get("fetched_at")
        if isinstance(fetched_at, datetime):
            if fetched_at.tzinfo is None:
                fetched_at = fetched_at.replace(tzinfo=timezone.utc)
            cache_day = fetched_at.astimezone(timezone.utc).date()
        else:
            try:
                cache_day = date.fromisoformat(cache.get("fetched_date", ""))
            except (TypeError, ValueError):
                return False

        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)
        return cache_day == now.astimezone(timezone.utc).date()

    @staticmethod
    def _item_metadata(item: Any) -> dict[str, Any] | None:
        if not isinstance(item, dict):
            return None
        data = item.get("data")
        if not isinstance(data, list) or not data or not isinstance(data[0], dict):
            return None
        return data[0]

    @staticmethod
    def _nasa_id(metadata: dict[str, Any] | None) -> str | None:
        if metadata is None:
            return None
        nasa_id = metadata.get("nasa_id")
        if not isinstance(nasa_id, str) or not nasa_id.strip():
            return None
        return nasa_id.strip()

    @staticmethod
    def _source_text(value: Any) -> str:
        return value if isinstance(value, str) else ""
