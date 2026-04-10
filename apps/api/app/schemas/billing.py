from pydantic import BaseModel
from typing import List, Literal, Optional


class UsageResponse(BaseModel):
    plan: str
    audits_used: int
    audits_limit: Optional[int]
    can_run_audit: bool
    site_audits_used: int
    site_audits_limit: int
    site_audit_max_pages: int
    site_audit_max_competitors: int
    trackers_used: int
    trackers_limit: int
    tracker_max_prompts: int
    tracker_max_platforms: int
    tracker_allowed_frequencies: List[str]


class CheckoutSessionRequest(BaseModel):
    plan: Literal["starter", "pro", "agency"]


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
