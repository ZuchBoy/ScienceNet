from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from controllers.search_controller import SearchController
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
    allow_methods=["GET"],
    allow_headers=["*"],
)
search_controller = SearchController()


@app.get("/")
def welcome():
    return {"message": "Welcome to FastAPI"}


@app.get("/search")
async def search_nasa_images(q: str):
    """Search the NASA Image and Video Library API by query string."""
    return await search_controller.search_images(q)
