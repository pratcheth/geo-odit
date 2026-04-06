from pydantic import BaseModel
from typing import Literal, Optional


class UsageResponse(BaseModel):
    plan: str
    audits_used: int
    audits_limit: Optional[int]
    can_run_audit: bool


class CheckoutSessionRequest(BaseModel):
    plan: Literal["starter", "pro", "agency"]


class CheckoutSessionResponse(BaseModel):
    checkout_url: str
