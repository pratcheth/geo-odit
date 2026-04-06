from typing import Optional
import uuid
import re

from pydantic import BaseModel, field_validator


class BrandingUpdate(BaseModel):
    company_name: Optional[str] = None
    primary_color: Optional[str] = None
    footer_text: Optional[str] = None

    @field_validator("primary_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9a-fA-F]{6}$", v):
            raise ValueError("primary_color must be a valid hex color (e.g. #2563eb)")
        return v


class BrandingResponse(BaseModel):
    id: uuid.UUID
    company_name: Optional[str] = None
    logo_path: Optional[str] = None
    primary_color: Optional[str] = None
    footer_text: Optional[str] = None

    model_config = {"from_attributes": True}


class BrandingEmptyResponse(BaseModel):
    company_name: None = None
    logo_path: None = None
    primary_color: None = None
    footer_text: None = None


class LogoUploadResponse(BaseModel):
    logo_path: str
