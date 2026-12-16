from collections.abc import Awaitable
from datetime import datetime, timezone
from typing import Any, TypeVar

from bson import ObjectId
from fastapi import HTTPException
from pymongo.errors import PyMongoError

from models.article import ArticleInput, ArticleResponse
from models.article_repository import ArticleRepository
from models.database import DatabaseNotConnectedError

Result = TypeVar("Result")


class ArticleController:
    """Singleton controller for manual article CRUD operations."""

    _instance: "ArticleController | None" = None

    def __new__(cls, repository: ArticleRepository | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._repository = ArticleRepository()
        if repository is not None:
            cls._instance._repository = repository
        return cls._instance

    async def list_articles(self) -> list[ArticleResponse]:
        articles = await self._run_database_operation(self._repository.list_articles())
        return [self._to_response(article) for article in articles]

    async def get_article(self, article_id: str) -> ArticleResponse:
        object_id = self._parse_article_id(article_id)
        article = await self._run_database_operation(
            self._repository.get_article_by_id(object_id)
        )
        if article is None:
            raise HTTPException(status_code=404, detail="Article not found.")
        return self._to_response(article)

    async def create_article(self, article: ArticleInput) -> ArticleResponse:
        document = await self._run_database_operation(
            self._repository.create_article(article.model_dump())
        )
        return self._to_response(document)

    async def replace_article(
        self,
        article_id: str,
        article: ArticleInput,
    ) -> ArticleResponse:
        object_id = self._parse_article_id(article_id)
        document = await self._run_database_operation(
            self._repository.replace_article(object_id, article.model_dump())
        )
        if document is None:
            raise HTTPException(status_code=404, detail="Article not found.")
        return self._to_response(document)

    async def delete_article(self, article_id: str) -> None:
        object_id = self._parse_article_id(article_id)
        deleted = await self._run_database_operation(
            self._repository.delete_article(object_id)
        )
        if not deleted:
            raise HTTPException(status_code=404, detail="Article not found.")

    @staticmethod
    def _parse_article_id(article_id: str) -> ObjectId:
        if not ObjectId.is_valid(article_id):
            raise HTTPException(
                status_code=400,
                detail="Article ID must be a valid MongoDB ObjectId.",
            )
        return ObjectId(article_id)

    async def _run_database_operation(self, operation: Awaitable[Result]) -> Result:
        try:
            return await operation
        except (DatabaseNotConnectedError, PyMongoError) as exc:
            raise HTTPException(
                status_code=503,
                detail="Article storage is temporarily unavailable.",
            ) from exc

    @classmethod
    def _to_response(cls, article: dict[str, Any]) -> ArticleResponse:
        return ArticleResponse(
            id=str(article["_id"]),
            title=article["title"],
            content=article["content"],
            created_at=cls._as_utc(article["created_at"]),
            updated_at=cls._as_utc(article["updated_at"]),
        )

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
