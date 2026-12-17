from datetime import datetime, timezone
from typing import Any

from pymongo.errors import DuplicateKeyError

from models.database import DatabaseManager

NASA_MEDIA_COLLECTION = "nasa_media"
NASA_SEARCH_CACHE_COLLECTION = "nasa_search_cache"


class NasaMediaRepository:
    """Singleton repository for NASA-synchronized media and daily search cache."""

    _instance: "NasaMediaRepository | None" = None

    def __new__(cls, db_manager: DatabaseManager | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._db_manager = DatabaseManager()
        if db_manager is not None:
            cls._instance._db_manager = db_manager
        return cls._instance

    async def get_search_cache(
        self,
        query: str,
        page: int = 1,
        page_size: int = 100,
    ) -> dict[str, Any] | None:
        """Fetch a cached search entry for the query and requested page."""
        collection = self._db_manager.get_collection(NASA_SEARCH_CACHE_COLLECTION)
        cache = await collection.find_one(
            {"query": query, "page": page, "page_size": page_size}
        )
        if cache is None and page == 1 and page_size == 100:
            cache = await collection.find_one(
                {
                    "query": query,
                    "page": {"$exists": False},
                    "page_size": {"$exists": False},
                }
            )
        return cache

    async def upsert_search_cache(
        self,
        query: str,
        nasa_ids: list[str],
        fetched_at: datetime,
        response_metadata: dict[str, Any] | None = None,
        collection_metadata: dict[str, Any] | None = None,
        page: int = 1,
        page_size: int = 100,
    ) -> None:
        """Insert or update the daily UTC cache entry for a query page."""
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        utc_dt = fetched_at.astimezone(timezone.utc)
        collection = self._db_manager.get_collection(NASA_SEARCH_CACHE_COLLECTION)
        await self._upsert_by_filter(
            collection,
            {"query": query, "page": page, "page_size": page_size},
            {
                "query": query,
                "page": page,
                "page_size": page_size,
                "nasa_ids": nasa_ids,
                "fetched_at": utc_dt,
                "fetched_date": utc_dt.date().isoformat(),
                "response_metadata": response_metadata or {},
                "collection_metadata": collection_metadata or {},
            },
        )

    async def get_media_by_ids(self, nasa_ids: list[str]) -> dict[str, dict[str, Any]]:
        """Fetch stored NASA media documents keyed by nasa_id."""
        if not nasa_ids:
            return {}
        collection = self._db_manager.get_collection(NASA_MEDIA_COLLECTION)
        cursor = collection.find({"nasa_id": {"$in": nasa_ids}})
        docs = await cursor.to_list(length=len(nasa_ids))
        return {doc["nasa_id"]: doc for doc in docs if "nasa_id" in doc}

    async def upsert_media_item(self, document: dict[str, Any]) -> None:
        """Insert or update a NASA media document using its stable nasa_id."""
        collection = self._db_manager.get_collection(NASA_MEDIA_COLLECTION)
        await self._upsert_by_unique_field(
            collection,
            "nasa_id",
            document["nasa_id"],
            document,
        )

    @staticmethod
    async def _upsert_by_unique_field(
        collection: Any,
        field: str,
        value: str,
        document: dict[str, Any],
    ) -> None:
        await NasaMediaRepository._upsert_by_filter(
            collection, {field: value}, document
        )

    @staticmethod
    async def _upsert_by_filter(
        collection: Any,
        filter_doc: dict[str, Any],
        document: dict[str, Any],
    ) -> None:
        update_doc = {"$set": document}
        try:
            await collection.update_one(filter_doc, update_doc, upsert=True)
        except DuplicateKeyError:
            await collection.update_one(filter_doc, update_doc, upsert=False)
