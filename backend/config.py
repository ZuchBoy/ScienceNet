import math
from urllib.parse import urlsplit

from pydantic import Field, field_validator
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
    groq_api_key: str = ""
    groq_api_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = Field(default="openai/gpt-oss-20b", min_length=1)
    groq_batch_size: int = Field(default=5, gt=0)
    groq_timeout_seconds: float = Field(default=30.0, gt=0)
    groq_max_retries: int = Field(default=3, ge=0, le=5)

    @field_validator("groq_api_url")
    @classmethod
    def validate_groq_api_url(cls, value: str) -> str:
        try:
            parsed_url = urlsplit(value)
            _ = parsed_url.port
        except ValueError as exc:
            raise ValueError("GROQ_API_URL must be a valid HTTPS base URL.") from exc
        if (
            parsed_url.scheme != "https"
            or not parsed_url.netloc
            or parsed_url.username is not None
            or parsed_url.password is not None
            or parsed_url.query
            or parsed_url.fragment
        ):
            raise ValueError("GROQ_API_URL must be a valid HTTPS base URL.")
        return value.rstrip("/")

    @field_validator("groq_model")
    @classmethod
    def validate_groq_model(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("GROQ_MODEL must not be empty.")
        return value.strip()

    @field_validator("groq_timeout_seconds")
    @classmethod
    def validate_groq_timeout(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("GROQ_TIMEOUT_SECONDS must be a positive finite number.")
        return value
