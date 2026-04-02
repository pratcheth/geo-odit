import pytest
from dataclasses import asdict
from geo_core.models import GeoResult, Issue, Action


def test_geo_result_defaults():
    result = GeoResult(url="https://example.com")
    assert result.geo_score == 0.0
    assert result.business_type == "Generic"
    assert result.issues == []
    assert result.action_plan == []
    assert result.platform_breakdown == {}


def test_geo_result_composite_score():
    result = GeoResult(
        url="https://example.com",
        citability_score=80.0,
        brand_score=60.0,
        eeat_score=70.0,
        technical_score=90.0,
        schema_score=50.0,
        platform_score=55.0,
    )
    result.compute_geo_score()
    expected = (80*0.25 + 60*0.20 + 70*0.20 + 90*0.15 + 50*0.10 + 55*0.10)
    assert abs(result.geo_score - expected) < 0.01


def test_issue_creation():
    issue = Issue(
        category="technical",
        severity="CRITICAL",
        title="AI crawlers blocked",
        description="GPTBot is blocked in robots.txt",
        fix="Remove Disallow rule for GPTBot",
    )
    assert issue.severity == "CRITICAL"


def test_geo_result_to_dict():
    result = GeoResult(url="https://example.com", geo_score=72.5)
    d = asdict(result)
    assert d["url"] == "https://example.com"
    assert d["geo_score"] == 72.5
