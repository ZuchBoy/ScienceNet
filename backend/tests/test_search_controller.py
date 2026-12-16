import pytest
from fastapi import HTTPException

from controllers.search_controller import SearchController


class StubNasaClient:
    def __init__(self, payload: dict):
        self.payload = payload
        self.queries: list[str] = []

    async def search(self, query: str) -> dict:
        self.queries.append(query)
        return self.payload


def test_search_controller_is_singleton():
    first = SearchController()
    second = SearchController()
    assert first is second


@pytest.mark.anyio
async def test_search_controller_strips_query_and_delegates():
    expected = {"collection": {"items": []}}
    stub_client = StubNasaClient(expected)
    controller = SearchController()
    original_client = controller._client
    controller = SearchController(client=stub_client)
    try:
        result = await controller.search_images("  Supernova  ")
    finally:
        controller._client = original_client

    assert stub_client.queries == ["Supernova"]
    assert result == expected


@pytest.mark.anyio
@pytest.mark.parametrize("blank_query", ["", "   ", "\t\n"])
async def test_search_controller_rejects_blank_query(blank_query: str):
    stub_client = StubNasaClient({})
    controller = SearchController()
    original_client = controller._client
    controller = SearchController(client=stub_client)
    try:
        with pytest.raises(HTTPException) as exc_info:
            await controller.search_images(blank_query)
    finally:
        controller._client = original_client

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Query parameter 'q' must not be empty."
    assert stub_client.queries == []
