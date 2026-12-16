from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator


class ArticleInput(BaseModel):
    """Validated request data for creating or fully replacing an article."""

    model_config = ConfigDict(extra="forbid")

    title: str
    content: str

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        normalized_title = value.strip()
        if not normalized_title:
            raise ValueError("Article title must not be blank.")
        return normalized_title

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Article content must not be blank.")
        return value


class ArticleResponse(BaseModel):
    """Public article representation without MongoDB-specific fields."""

    id: str
    title: str
    content: str
    created_at: datetime
    updated_at: datetime
