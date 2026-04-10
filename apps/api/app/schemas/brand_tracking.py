"""Pydantic schemas for brand tracking routes."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.models.brand_tracker import TrackingFrequency, TrackingPlatform


# Hard cap — per-plan caps are enforced by usage_service before this ever
# fires. Pydantic only enforces the absolute maximum across all plans.
MAX_PROMPTS_ABSOLUTE = 30
MAX_COMPETITORS = 10
MAX_PLATFORMS = 3


class BrandTrackerCreate(BaseModel):
    brand_name: str = Field(..., min_length=1, max_length=255)
    competitors: list[str] = Field(default_factory=list, max_length=MAX_COMPETITORS)
    prompts: list[str] = Field(..., min_length=1, max_length=MAX_PROMPTS_ABSOLUTE)
    platforms: list[TrackingPlatform] = Field(..., min_length=1, max_length=MAX_PLATFORMS)
    frequency: TrackingFrequency = TrackingFrequency.weekly
    enabled: bool = True

    @field_validator("prompts")
    @classmethod
    def validate_prompts(cls, value: list[str]) -> list[str]:
        cleaned = [p.strip() for p in value if p.strip()]
        if not cleaned:
            raise ValueError("at least one non-empty prompt is required")
        for p in cleaned:
            if len(p) > 500:
                raise ValueError("prompt must be ≤500 characters")
        return cleaned

    @field_validator("competitors")
    @classmethod
    def validate_competitors(cls, value: list[str]) -> list[str]:
        return [c.strip() for c in value if c.strip()][:MAX_COMPETITORS]


class BrandTrackerUpdate(BaseModel):
    """Partial update — all fields optional. Used for PATCH."""
    brand_name: Optional[str] = Field(None, min_length=1, max_length=255)
    competitors: Optional[list[str]] = Field(None, max_length=MAX_COMPETITORS)
    prompts: Optional[list[str]] = Field(None, min_length=1, max_length=MAX_PROMPTS_ABSOLUTE)
    platforms: Optional[list[TrackingPlatform]] = Field(None, min_length=1, max_length=MAX_PLATFORMS)
    frequency: Optional[TrackingFrequency] = None
    enabled: Optional[bool] = None

    @field_validator("prompts")
    @classmethod
    def validate_prompts(cls, value: Optional[list[str]]) -> Optional[list[str]]:
        if value is None:
            return None
        cleaned = [p.strip() for p in value if p.strip()]
        if not cleaned:
            raise ValueError("at least one non-empty prompt is required")
        for p in cleaned:
            if len(p) > 500:
                raise ValueError("prompt must be ≤500 characters")
        return cleaned


class BrandTrackerResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    brand_name: str
    competitors: list[str]
    prompts: list[str]
    platforms: list[str]
    frequency: str
    enabled: bool
    next_run_at: Optional[datetime] = None
    last_run_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class BrandMentionResponse(BaseModel):
    id: uuid.UUID
    prompt: str
    platform: str
    was_mentioned: bool
    position: Optional[int] = None
    citation_url: Optional[str] = None
    sentiment: Optional[float] = None
    competitors_mentioned: list[str]
    raw_response_excerpt: Optional[str] = None
    mention_summary: Optional[str] = None
    api_cost_usd: float
    error: Optional[str] = None

    model_config = {"from_attributes": True}


class BrandTrackingSnapshotResponse(BaseModel):
    id: uuid.UUID
    tracker_id: uuid.UUID
    captured_at: datetime
    status: str
    share_of_voice: Optional[float] = None
    citation_rate: Optional[float] = None
    avg_position: Optional[float] = None
    sentiment_score: Optional[float] = None
    total_queries: int
    successful_queries: int
    cost_usd: float
    results: Optional[dict] = None
    error_message: Optional[str] = None

    model_config = {"from_attributes": True}


class BrandTrackingSnapshotDetailResponse(BrandTrackingSnapshotResponse):
    """Snapshot with its full mentions list."""
    mentions: list[BrandMentionResponse] = []


class TrendPoint(BaseModel):
    """One point on a SoV trend chart."""
    captured_at: datetime
    share_of_voice: Optional[float] = None
    citation_rate: Optional[float] = None
    sentiment_score: Optional[float] = None


class BrandTrackingTrendResponse(BaseModel):
    tracker_id: uuid.UUID
    points: list[TrendPoint]


class PromptSuggestionRequest(BaseModel):
    brand_name: str = Field(..., min_length=2, max_length=255)
    existing_prompts: list[str] = Field(default_factory=list, max_length=30)
    language: str = Field(default="bg", pattern=r"^(bg|en|auto)$")


class PromptSuggestionResponse(BaseModel):
    suggestions: list[str]
