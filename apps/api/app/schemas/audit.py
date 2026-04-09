import ipaddress
import uuid
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, HttpUrl, field_validator


# Private/reserved IPv4 and IPv6 networks that must be blocked (SSRF)
_BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),       # loopback
    ipaddress.ip_network("10.0.0.0/8"),        # RFC-1918 class A
    ipaddress.ip_network("172.16.0.0/12"),     # RFC-1918 class B
    ipaddress.ip_network("192.168.0.0/16"),    # RFC-1918 class C
    ipaddress.ip_network("169.254.0.0/16"),    # link-local / cloud metadata
    ipaddress.ip_network("::1/128"),           # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),          # IPv6 unique-local
    ipaddress.ip_network("fe80::/10"),         # IPv6 link-local
]

# Cloud / internal hostnames that must be blocked regardless of resolution
_BLOCKED_HOSTNAMES = {
    "localhost",
    "169.254.169.254",          # AWS / Azure / DO metadata
    "metadata.google.internal", # GCP metadata
}


def _validate_url(value: str) -> str:
    value = value.strip()

    if len(value) > 2048:
        raise ValueError("URL must not exceed 2048 characters")

    parsed = urlparse(value)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("URL scheme must be http or https")

    netloc = parsed.hostname  # lowercased, strips port
    if not netloc:
        raise ValueError("URL must contain a valid host")

    if netloc in _BLOCKED_HOSTNAMES:
        raise ValueError(f"URL host '{netloc}' is not allowed")

    # Try to parse the host as an IP address and check against blocked networks
    try:
        addr = ipaddress.ip_address(netloc)
        for network in _BLOCKED_NETWORKS:
            if addr in network:
                raise ValueError(f"URL resolves to a private/reserved IP address")
    except ValueError as exc:
        # Re-raise only our own SSRF errors; ignore the "not a valid IP" case
        if "private/reserved" in str(exc):
            raise

    return value


class AuditCreate(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        return _validate_url(value)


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
    pdf_path: Optional[str] = None
    failed_agents: Optional[list] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditDetailResponse(AuditResponse):
    results: Optional[dict] = None
