from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["영화·드라마", "웹툰", "웹소설"]
Platform = Literal["x", "reddit"]
Sentiment = Literal["positive", "negative", "neutral"]


class MentionIn(BaseModel):
    work_id: int
    platform: Platform
    country: str = Field(min_length=2, max_length=10)
    author_handle: str = Field(min_length=1, max_length=100)
    original_text: str = Field(min_length=1)
    translated_text: str = Field(min_length=1)
    episode: int | None = Field(default=None, ge=1)
    posted_at: datetime
    external_id: str = Field(min_length=1, max_length=200)


class BulkMentionIn(BaseModel):
    mentions: list[MentionIn] = Field(min_length=1, max_length=1000)


class IngestResult(BaseModel):
    created_count: int
    skipped_count: int
    created_ids: list[int]
