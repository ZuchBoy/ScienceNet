from collections.abc import Callable
from typing import Any

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from config import Settings


class DatabaseNotConnectedError(RuntimeError):
    """Raised when database access is requested before connecting."""


class DatabaseManager:
    """Singleton managing the async MongoDB client, database handle, and indexes."""

    _instance: "DatabaseManager | None" = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = None
            cls._instance._db = None
        return cls._instance

    async def connect(
        self,
        uri: str | None = None,
        db_name: str | None = None,
        client_factory: Callable[..., Any] | None = None,
        server_selection_timeout_ms: int | None = None,
    ) -> None:
        """Initialize the MongoDB client, select the database, and ensure indexes."""
        if self._client is not None:
            return
        settings = Settings()
        target_uri = uri if uri is not None else settings.mongodb_uri
        target_db_name = db_name if db_name is not None else settings.mongodb_db_name
        target_timeout_ms = (
            server_selection_timeout_ms
            if server_selection_timeout_ms is not None
            else settings.mongodb_server_selection_timeout_ms
        )
        if client_factory is None:
            self._client = AsyncMongoClient(
                target_uri,
                serverSelectionTimeoutMS=target_timeout_ms,
            )
        else:
            self._client = client_factory(target_uri)
        self._db = self._client[target_db_name]
        try:
            await self.ensure_indexes()
        except BaseException:
            await self.close()
            raise

    async def ensure_indexes(self) -> None:
        """Create required unique indexes for NASA media and search cache."""
        db = self.get_database()
        await db["nasa_media"].create_index("nasa_id", unique=True)
        search_cache = db["nasa_search_cache"]
        await search_cache.create_index(
            [("query", 1), ("page", 1), ("page_size", 1)],
            unique=True,
        )
        indexes = await search_cache.index_information()
        for name, details in indexes.items():
            if (
                name != "_id_"
                and details.get("unique")
                and details.get("key") == [("query", 1)]
            ):
                await search_cache.drop_index(name)

    def get_database(self) -> Any:
        """Return the active database instance or raise if disconnected."""
        if self._db is None:
            raise DatabaseNotConnectedError("Database is not connected.")
        return self._db

    def get_collection(self, name: str) -> Any:
        """Return a named collection from the active database."""
        return self.get_database()[name]

    async def ping(self) -> bool:
        """Check whether the MongoDB server is reachable."""
        if self._client is None:
            return False
        try:
            await self._client.admin.command("ping")
            return True
        except PyMongoError:
            return False

    async def close(self) -> None:
        """Close the active MongoDB client and clear cached handles."""
        try:
            if self._client is not None:
                await self._client.close()
        finally:
            self._client = None
            self._db = None
