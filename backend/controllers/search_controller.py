from typing import Any

from fastapi import HTTPException

from models.nasa_client import NasaApiClient


class SearchController:
    """Singleton controller handling NASA image search requests."""

    _instance: "SearchController | None" = None

    def __new__(cls, client: NasaApiClient | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._client = NasaApiClient()
        if client is not None:
            cls._instance._client = client
        return cls._instance

    async def search_images(self, query: str) -> dict[str, Any]:
        """Validate the search query and return results from the NASA client."""
        normalized_query = query.strip()
        if not normalized_query:
            raise HTTPException(
                status_code=400,
                detail="Query parameter 'q' must not be empty.",
            )
        return await self._client.search(normalized_query)
