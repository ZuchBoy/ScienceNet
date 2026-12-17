import httpx
import pytest
from fastapi import HTTPException

from models.nasa_client import NASA_SEARCH_URL, NasaApiClient


def test_nasa_api_client_is_singleton():
    first = NasaApiClient()
    second = NasaApiClient()
    assert first is second


@pytest.mark.anyio
async def test_nasa_api_client_search_success():
    captured = {}
    expected_payload = {"collection": {"items": [{"data": [{"title": "Supernova"}]}]}}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["method"] = request.method
        return httpx.Response(200, json=expected_payload)

    transport = httpx.MockTransport(handler)
    client = NasaApiClient()
    original_transport = client._transport
    client = NasaApiClient(transport=transport)
    try:
        result = await client.search("Supernova")
    finally:
        client._transport = original_transport

    assert captured["method"] == "GET"
    assert captured["url"] == f"{NASA_SEARCH_URL}?q=Supernova"
    assert result == expected_payload


@pytest.mark.anyio
async def test_nasa_api_client_passes_page_and_page_size():
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["params"] = dict(request.url.params)
        return httpx.Response(200, json={"collection": {"items": []}})

    client = NasaApiClient(transport=httpx.MockTransport(handler))
    original_transport = client._transport
    try:
        await client.search("mars", page=2, page_size=5)
    finally:
        client._transport = original_transport

    assert captured["params"] == {"q": "mars", "page": "2", "page_size": "5"}


@pytest.mark.anyio
async def test_nasa_api_client_search_http_status_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"reason": "Service Unavailable"})

    transport = httpx.MockTransport(handler)
    client = NasaApiClient()
    original_transport = client._transport
    client = NasaApiClient(transport=transport)
    try:
        with pytest.raises(HTTPException) as exc_info:
            await client.search("Supernova")
    finally:
        client._transport = original_transport

    assert exc_info.value.status_code == 502
    assert "503" in exc_info.value.detail


@pytest.mark.anyio
async def test_nasa_api_client_search_request_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection failed", request=request)

    transport = httpx.MockTransport(handler)
    client = NasaApiClient()
    original_transport = client._transport
    client = NasaApiClient(transport=transport)
    try:
        with pytest.raises(HTTPException) as exc_info:
            await client.search("Supernova")
    finally:
        client._transport = original_transport

    assert exc_info.value.status_code == 502
    assert "Connection failed" in exc_info.value.detail
