from geo_core.benchmarks import get_benchmarks
from geo_core.models import GeoResult


def test_get_benchmarks_saas():
    b = get_benchmarks("SaaS")
    assert b["citability"]["avg"] == 58
    assert b["brand"]["avg"] == 35
    assert "good" in b["citability"]
    assert "label" in b["citability"]


def test_get_benchmarks_local_business():
    b = get_benchmarks("LocalBusiness")
    assert b["citability"]["avg"] == 42
    assert b["brand"]["avg"] == 31


def test_get_benchmarks_unknown_falls_back_to_generic():
    b = get_benchmarks("Unknown")
    generic = get_benchmarks("Generic")
    assert b == generic


def test_geo_result_has_score_breakdown():
    r = GeoResult(url="https://example.com")
    assert hasattr(r, "score_breakdown")
    assert hasattr(r, "benchmark_context")
    assert r.score_breakdown == {}
    assert r.benchmark_context == {}
