import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, HttpUrl


class AuditCreate(BaseModel):
    url: str


class AuditResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    url: str
    status: str
    geo_score: Optional[float] = None
    citability_score: Optional[float] = None
    brand_score: Optional[float] = None
    eeat_score: Optional[float] = None          # was content_quality_score
    technical_score: Optional[float] = None     # was crawler_score
    schema_score: Optional[float] = None        # new
    platform_score: Optional[float] = None      # new
    business_type: Optional[str] = None         # new
    platform_breakdown: Optional[dict] = None   # new
    score_breakdown: Optional[dict] = None
    benchmark_context: Optional[dict] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditDetailResponse(AuditResponse):
    results: Optional[dict] = None
    score_breakdown: Optional[dict] = None
    benchmark_context: Optional[dict] = None
