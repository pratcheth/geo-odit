from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any

WEIGHTS = {
    "citability": 0.25,
    "brand": 0.20,
    "eeat": 0.20,
    "technical": 0.15,
    "schema": 0.10,
    "platform": 0.10,
}

assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9, "WEIGHTS must sum to 1.0"


@dataclass
class Issue:
    category: str
    severity: str
    title: str
    description: str
    fix: str


@dataclass
class Action:
    priority: str
    title: str
    impact: str
    steps: list[str] = field(default_factory=list)


@dataclass
class GeoResult:
    url: str
    business_type: str = "Generic"
    geo_score: float = 0.0
    citability_score: float = 0.0
    brand_score: float = 0.0
    eeat_score: float = 0.0
    technical_score: float = 0.0
    schema_score: float = 0.0
    platform_score: float = 0.0
    platform_breakdown: dict[str, Any] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)
    action_plan: list[Action] = field(default_factory=list)
    raw_findings: dict[str, Any] = field(default_factory=dict)
    # Shape: {"citability": {"sub_dim": {"score": int, "max": int, "note": str}, ...}, ...}
    score_breakdown: dict[str, Any] = field(default_factory=dict)
    # Shape: {"citability": "42 — под средното за LocalBusiness (avg: 42)", ...}
    benchmark_context: dict[str, Any] = field(default_factory=dict)
    # Agents that failed due to API errors (timeout, 529, etc.) — their dimensions
    # scored 0 but the failure is transient, not real. Frontend should show a
    # "Partial results" warning and offer a retry.
    # Shape: [{"agent": "geo-schema", "dimension": "schema", "error": "529 Overloaded"}, ...]
    failed_agents: list[dict[str, str]] = field(default_factory=list)
    error: str | None = None

    def compute_geo_score(self) -> None:
        """Calculate weighted composite score from dimension scores."""
        self.geo_score = round(
            self.citability_score * WEIGHTS["citability"]
            + self.brand_score * WEIGHTS["brand"]
            + self.eeat_score * WEIGHTS["eeat"]
            + self.technical_score * WEIGHTS["technical"]
            + self.schema_score * WEIGHTS["schema"]
            + self.platform_score * WEIGHTS["platform"],
            1,
        )
