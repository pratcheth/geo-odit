import re
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator

DOMAIN_REGEX = re.compile(
    r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})*\.[A-Za-z]{2,}$"
)


class ProjectCreate(BaseModel):
    name: str
    domain: str

    @field_validator("domain")
    @classmethod
    def validate_domain(cls, v: str) -> str:
        v = v.strip().lower()
        v = re.sub(r"^https?://", "", v)
        v = v.rstrip("/")
        if not DOMAIN_REGEX.match(v):
            raise ValueError("Invalid domain format")
        return v


class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    domain: str
    created_at: datetime
    updated_at: datetime
    branding_overrides: Optional[dict] = None

    model_config = {"from_attributes": True}
