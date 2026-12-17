import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import StreamingResponse

from controllers.article_controller import ArticleController
from controllers.search_controller import SearchController
from models.article import ArticleInput, ArticleResponse
from models.database import DatabaseManager

# https://images-api.nasa.gov/search?q=Supernova


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db_manager = DatabaseManager()
    try:
        await db_manager.connect()
        yield
    finally:
        await db_manager.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
search_controller = SearchController()
article_controller = ArticleController()


@app.get("/")
def welcome():
    return {"message": "Next-gen development course"}


@app.get("/search")
async def search_nasa_images(
    q: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=100),
):
    """Search the NASA Image and Video Library API by query string."""
    return await search_controller.search_images(q, page, page_size)


async def _encode_search_events(
    events: AsyncGenerator[dict[str, Any], None],
) -> AsyncIterator[bytes]:
    try:
        async for event in events:
            public_event = {
                key: value for key, value in event.items() if key != "_status_code"
            }
            yield (
                json.dumps(public_event, ensure_ascii=False, separators=(",", ":"))
                + "\n"
            ).encode("utf-8")
    finally:
        await events.aclose()


@app.get(
    "/search/stream",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/x-ndjson": {}}}},
)
async def stream_search_nasa_images(q: str):
    """Stream NASA search metadata and items as newline-delimited JSON events."""
    normalized_query = search_controller.normalize_query(q)
    events = search_controller.stream_images(normalized_query)
    try:
        first_event = await anext(events)
    except StopAsyncIteration as exc:
        raise HTTPException(
            status_code=500,
            detail="The search stream could not be started.",
        ) from exc

    if first_event["type"] == "error":
        status_code = first_event.pop("_status_code", 500)
        await events.aclose()
        raise HTTPException(
            status_code=status_code,
            detail=first_event["message"],
        )

    async def stream_with_first_event() -> AsyncGenerator[dict[str, Any], None]:
        try:
            yield first_event
            async for event in events:
                yield event
        finally:
            await events.aclose()

    return StreamingResponse(
        _encode_search_events(stream_with_first_event()),
        media_type="application/x-ndjson",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/articles", response_model=list[ArticleResponse])
async def list_articles():
    return await article_controller.list_articles()


@app.get("/articles/{article_id}", response_model=ArticleResponse)
async def get_article(article_id: str):
    return await article_controller.get_article(article_id)


@app.post(
    "/articles",
    response_model=ArticleResponse,
    status_code=201,
)
async def create_article(article: ArticleInput):
    return await article_controller.create_article(article)


@app.put("/articles/{article_id}", response_model=ArticleResponse)
async def replace_article(article_id: str, article: ArticleInput):
    return await article_controller.replace_article(article_id, article)


@app.delete("/articles/{article_id}", status_code=204)
async def delete_article(article_id: str):
    await article_controller.delete_article(article_id)
    return Response(status_code=204)
