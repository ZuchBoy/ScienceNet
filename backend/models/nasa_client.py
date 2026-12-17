from typing import Any

import httpx
from fastapi import HTTPException

NASA_SEARCH_URL = "https://images-api.nasa.gov/search"


class NasaApiClient:
    """Singleton client for querying the NASA Image and Video Library API."""

    _instance: "NasaApiClient | None" = None

    def __new__(cls, transport: httpx.AsyncBaseTransport | None = None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._transport = None
        if transport is not None:
            cls._instance._transport = transport
        return cls._instance

    async def search(
        self,
        query: str,
        page: int | None = None,
        page_size: int | None = None,
    ) -> dict[str, Any]:
        """Fetch search results for the given query from the NASA API."""
        try:
            params: dict[str, str | int] = {"q": query}
            if page is not None:
                params["page"] = page
            if page_size is not None:
                params["page_size"] = page_size
            async with httpx.AsyncClient(
                transport=self._transport,
                timeout=10.0,
            ) as client:
                response = await client.get(NASA_SEARCH_URL, params=params)
                response.raise_for_status()
                return response.json()
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"NASA API returned status {exc.response.status_code}.",
            ) from exc
        except httpx.RequestError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"NASA API request failed: {exc}",
            ) from exc
