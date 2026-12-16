from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "sciencenet"
    mongodb_server_selection_timeout_ms: int = 5000
    mymemory_contact_email: str = ""
    mymemory_api_url: str = "https://api.mymemory.translated.net/get"
    mymemory_timeout_seconds: float = 10.0
    mymemory_max_retries: int = Field(default=3, ge=0, le=5)
