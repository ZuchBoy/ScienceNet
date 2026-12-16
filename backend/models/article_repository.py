from datetime import datetime, timezone
from typing import Any

from bson import ObjectId

from models.database import DatabaseManager

ARTICLES_COLLECTION = "articles"


class ArticleRepository:
    """Singleton repository for manually created articles."""

    _instance: "ArticleRepository | None" = None

    def __new__(cls, db_manager: DatabaseManager | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._db_manager = DatabaseManager()
        if db_manager is not None:
            cls._instance._db_manager = db_manager
        return cls._instance

    def _collection(self) -> Any:
        return self._db_manager.get_collection(ARTICLES_COLLECTION)

    async def list_articles(self) -> list[dict[str, Any]]:
        cursor = self._collection().find({}).sort("created_at", -1)
        return await cursor.to_list(length=None)

    async def get_article_by_id(self, article_id: ObjectId) -> dict[str, Any] | None:
        return await self._collection().find_one({"_id": article_id})

    async def create_article(self, article_data: dict[str, str]) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        document: dict[str, Any] = {
            **article_data,
            "created_at": now,
            "updated_at": now,
        }
        result = await self._collection().insert_one(document)
        document["_id"] = result.inserted_id
        return document

    async def replace_article(
        self,
        article_id: ObjectId,
        article_data: dict[str, str],
    ) -> dict[str, Any] | None:
        collection = self._collection()
        existing = await collection.find_one({"_id": article_id})
        if existing is None:
            return None

        replacement = {
            "_id": article_id,
            **article_data,
            "created_at": existing["created_at"],
            "updated_at": datetime.now(timezone.utc),
        }
        result = await collection.replace_one(
            {"_id": article_id},
            replacement,
        )
        if result.matched_count == 0:
            return None
        return await collection.find_one({"_id": article_id})

    async def delete_article(self, article_id: ObjectId) -> bool:
        result = await self._collection().delete_one({"_id": article_id})
        return result.deleted_count > 0
