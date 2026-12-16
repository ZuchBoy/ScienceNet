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
    TranslationService,
    TranslationStatus,
)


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

    async def search_images(self, query: str) -> dict[str, Any]:
        """Return NASA search items from today's cache or refresh them from NASA."""
        normalized_query = " ".join(query.split()).casefold()
        if not normalized_query:
            raise HTTPException(
                status_code=400,
                detail="Query parameter 'q' must not be empty.",
            )

        try:
            return await self._search_normalized_query(normalized_query)
        except (DatabaseNotConnectedError, PyMongoError) as exc:
            raise HTTPException(
                status_code=503,
                detail="NASA search storage is temporarily unavailable.",
            ) from exc

    async def _search_normalized_query(self, query: str) -> dict[str, Any]:
        now = self._utc_now()
        cache = await self._repository.get_search_cache(query)
        if self._cache_is_current(cache, now):
            nasa_ids = cache["nasa_ids"]
            documents = await self._repository.get_media_by_ids(nasa_ids)
            if self._cache_documents_are_complete(nasa_ids, documents):
                for nasa_id in nasa_ids:
                    document = documents[nasa_id]
                    if not self._has_valid_translation(document):
                        original_item = document.get("nasa_item")
                        if self._item_metadata(original_item) is None:
                            break
                        document = await self._process_item(
                            original_item,
                            document,
                            now,
                        )
                        await self._repository.upsert_media_item(document)
                        documents[nasa_id] = document
                else:
                    return self._build_cached_response(cache, nasa_ids, documents)

        nasa_response = await self._client.search(query)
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
        response_items: list[dict[str, Any]] = []
        processed_documents: dict[str, dict[str, Any]] = {}
        cacheable = True

        for item in raw_items:
            metadata = self._item_metadata(item)
            nasa_id = self._nasa_id(metadata)
            if nasa_id is None:
                cacheable = False
                response_items.append(self._mark_unidentified_item(item))
                continue
            if nasa_id in processed_documents:
                continue

            document = await self._process_item(
                item,
                existing_documents.get(nasa_id),
                now,
            )
            await self._repository.upsert_media_item(document)
            processed_documents[nasa_id] = document
            response_items.append(self._build_response_item(document))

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
            )

        return response

    async def _process_item(
        self,
        item: dict[str, Any],
        existing: dict[str, Any] | None,
        updated_at: datetime,
    ) -> dict[str, Any]:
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
            translation = await self._translation_service.translate_item_fields(
                title_en,
                description_en,
            )
            title_pl, description_pl, translation_status = self._translation_values(
                title_en,
                description_en,
                translation,
            )

        return {
            "nasa_id": nasa_id,
            "nasa_item": deepcopy(item),
            "title_en": title_en,
            "description_en": description_en,
            "title_pl": title_pl,
            "description_pl": description_pl,
            "translation_status": translation_status.value,
            "updated_at": updated_at,
        }

    def _translation_values(
        self,
        title_en: str,
        description_en: str,
        translation: ItemTranslationResult,
    ) -> tuple[str | None, str | None, TranslationStatus]:
        if (
            translation.status == TranslationStatus.COMPLETED
            and isinstance(translation.title, str)
            and isinstance(translation.description, str)
            and self._is_valid_translation(title_en, translation.title)
            and self._is_valid_translation(description_en, translation.description)
        ):
            return (
                translation.title,
                translation.description,
                TranslationStatus.COMPLETED,
            )
        return None, None, TranslationStatus.TRANSLATION_FAILED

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
            return {"data": [], "translation_status": "translation_failed"}
        response_item = deepcopy(item)
        metadata = self._item_metadata(response_item)
        if metadata is not None:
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
