import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.audit import AuditResponse, _validate_url


class SiteAuditCreate(BaseModel):
    """Create a multi-page site audit on the seed URL's domain."""
    name: str = Field(..., min_length=1, max_length=255)
    seed_url: str
    max_pages: int = Field(default=5, ge=1, le=50)

    @field_validator("seed_url")
    @classmethod
    def validate_seed_url(cls, value: str) -> str:
        return _validate_url(value)


class CompetitorComparisonCreate(BaseModel):
    """Create a competitor comparison audit.

    `primary_url` is the user's own site. `competitor_urls` are the competitors
    (up to 4 depending on plan). Each becomes a child audit with the
    appropriate role.
    """
    name: str = Field(..., min_length=1, max_length=255)
    primary_url: str
    competitor_urls: list[str] = Field(..., min_length=1, max_length=4)

    @field_validator("primary_url")
    @classmethod
    def validate_primary(cls, value: str) -> str:
        return _validate_url(value)

    @field_validator("competitor_urls")
    @classmethod
    def validate_competitors(cls, value: list[str]) -> list[str]:
        return [_validate_url(v) for v in value]


class SiteAuditResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    audit_type: str
    seed_url: str
    status: str
    max_pages: int
    aggregate_scores: Optional[dict] = None
    pdf_path: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class SiteAuditDetailResponse(SiteAuditResponse):
    """Detail view includes child audits."""
    audits: list[AuditResponse] = []
