from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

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
    return {"message": "Welcome to FastAPI"}


@app.get("/search")
async def search_nasa_images(q: str):
    """Search the NASA Image and Video Library API by query string."""
    return await search_controller.search_images(q)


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
