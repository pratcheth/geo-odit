import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult

SAMPLE_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Acme SaaS — Project Management</title>
  <meta name="description" content="Manage projects with Acme. Start free trial.">
</head>
<body>
  <nav><a href="/pricing">Pricing</a></nav>
  <h1>Project Management Software</h1>
  <p>Acme helps 10,000 teams worldwide manage projects efficiently.
     Our platform integrates with 50+ tools and costs $9/user/month.
     Founded in 2018, we have helped companies reduce project delays by 40%.</p>
</body>
</html>"""

MOCK_AGENT_RESPONSE = {
    "citability_score": 65,
    "brand_score": 40,
    "score_breakdown": {
        "citability": {"answer_block_quality": {"score": 20, "max": 30, "note": "good"}},
        "brand": {"wikipedia": {"score": 0, "max": 35, "note": "not found"}},
    },
    "benchmark_context": {"citability": "65 — above average", "brand": "40 — above average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_TECHNICAL_RESPONSE = {
    "technical_score": 70,
    "score_breakdown": {"ai_crawler_access": {"score": 25, "max": 25, "note": "all allowed"}},
    "benchmark_context": {"technical": "70 — above average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {"is_ssr": True},
}

MOCK_EEAT_RESPONSE = {
    "eeat_score": 55,
    "score_breakdown": {"experience": {"score": 15, "max": 25, "note": "some case studies"}},
    "benchmark_context": {"eeat": "55 — average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_SCHEMA_RESPONSE = {
    "schema_score": 30,
    "score_breakdown": {"schema_presence": {"score": 15, "max": 20, "note": "one JSON-LD block"}},
    "benchmark_context": {"schema": "30 — below average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_PLATFORM_RESPONSE = {
    "platform_score": 50,
    "platform_breakdown": {
        "google_aio": 55, "chatgpt": 45, "perplexity": 50, "gemini": 40, "bing_copilot": 60, "claude": 52
    },
    "score_breakdown": {"chatgpt_readiness": {"score": 9, "max": 20, "note": "no Wikipedia"}},
    "benchmark_context": {"platform": "50 — average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}


@pytest.fixture
def mock_fetch():
    return {
        "url": "https://acme.com",
        "html": SAMPLE_HTML,
        "headers": {"content-type": "text/html"},
        "meta_tags": {"title": "Acme SaaS", "description": "Manage projects"},
        "text_content": "Acme helps 10,000 teams worldwide manage projects.",
    }


@pytest.fixture
def mock_technical():
    return {
        "ai_crawlers_allowed": {"GPTBot": True, "ClaudeBot": True, "PerplexityBot": True},
        "security_headers": {"https": True, "strict_transport_security": True},
        "has_sitemap": True,
        "is_ssr": True,
        "has_cache_headers": True,
    }


@pytest.mark.asyncio
async def test_engine_run_returns_geo_result(mock_fetch, mock_technical):
    engine = GeoEngine()

    agent_responses = {
        "geo-ai-visibility": MOCK_AGENT_RESPONSE,
        "geo-technical": MOCK_TECHNICAL_RESPONSE,
        "geo-content": MOCK_EEAT_RESPONSE,
        "geo-schema": MOCK_SCHEMA_RESPONSE,
        "geo-platform-analysis": MOCK_PLATFORM_RESPONSE,
    }

    with patch("geo_core.engine.fetch_page", AsyncMock(return_value=mock_fetch)), \
         patch("geo_core.engine.fetch_robots_txt", AsyncMock(return_value="User-agent: *\nAllow: /")), \
         patch("geo_core.engine.check_technical", return_value=mock_technical), \
         patch("geo_core.engine.check_brand", AsyncMock(return_value={"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}})), \
         patch("geo_core.engine.detect_business_type", return_value="SaaS"), \
         patch("geo_core.engine.run_agent", AsyncMock(side_effect=lambda name, ctx, **kw: agent_responses[name])):
        result = await engine.run("https://acme.com")

    assert isinstance(result, GeoResult)
    assert result.url == "https://acme.com"
    assert result.business_type == "SaaS"
    assert result.citability_score == 65
    assert result.brand_score == 40
    assert result.eeat_score == 55
    assert result.technical_score == 70
    assert result.schema_score == 30
    assert result.platform_score == 50
    assert result.geo_score > 0
    assert result.error is None


@pytest.mark.asyncio
async def test_engine_handles_fetch_error():
    engine = GeoEngine()

    with patch("geo_core.engine.fetch_page", AsyncMock(side_effect=Exception("Connection refused"))):
        result = await engine.run("https://unreachable.example.com")

    assert result.error is not None
    assert "Connection refused" in result.error


@pytest.mark.asyncio
async def test_engine_calls_progress_callback(mock_fetch, mock_technical):
    engine = GeoEngine()
    progress_calls = []

    def on_progress(step, status):
        progress_calls.append((step, status))

    agent_responses = {
        "geo-ai-visibility": MOCK_AGENT_RESPONSE,
        "geo-technical": MOCK_TECHNICAL_RESPONSE,
        "geo-content": MOCK_EEAT_RESPONSE,
        "geo-schema": MOCK_SCHEMA_RESPONSE,
        "geo-platform-analysis": MOCK_PLATFORM_RESPONSE,
    }

    with patch("geo_core.engine.fetch_page", AsyncMock(return_value=mock_fetch)), \
         patch("geo_core.engine.fetch_robots_txt", AsyncMock(return_value=None)), \
         patch("geo_core.engine.check_technical", return_value=mock_technical), \
         patch("geo_core.engine.check_brand", AsyncMock(return_value={"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}})), \
         patch("geo_core.engine.detect_business_type", return_value="Generic"), \
         patch("geo_core.engine.run_agent", AsyncMock(side_effect=lambda name, ctx, **kw: agent_responses[name])):
        await engine.run("https://acme.com", on_progress=on_progress)

    steps = [s for s, _ in progress_calls]
    assert "discovery" in steps
    assert "analysis" in steps
    assert "complete" in steps


@pytest.mark.asyncio
async def test_engine_agent_failure_scores_zero(mock_fetch, mock_technical):
    """A single agent failure should not crash the audit — that dimension scores 0."""
    engine = GeoEngine()

    def agent_side_effect(name, ctx, **kw):
        if name == "geo-schema":
            raise RuntimeError("Claude timeout")
        responses = {
            "geo-ai-visibility": MOCK_AGENT_RESPONSE,
            "geo-technical": MOCK_TECHNICAL_RESPONSE,
            "geo-content": MOCK_EEAT_RESPONSE,
            "geo-platform-analysis": MOCK_PLATFORM_RESPONSE,
        }
        return responses[name]

    with patch("geo_core.engine.fetch_page", AsyncMock(return_value=mock_fetch)), \
         patch("geo_core.engine.fetch_robots_txt", AsyncMock(return_value=None)), \
         patch("geo_core.engine.check_technical", return_value=mock_technical), \
         patch("geo_core.engine.check_brand", AsyncMock(return_value={"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}})), \
         patch("geo_core.engine.detect_business_type", return_value="SaaS"), \
         patch("geo_core.engine.run_agent", AsyncMock(side_effect=agent_side_effect)):
        result = await engine.run("https://acme.com")

    assert result.error is None
    assert result.schema_score == 0.0
    assert result.citability_score == 65  # other dimensions unaffected


@pytest.mark.asyncio
async def test_engine_builds_issues_and_actions(mock_fetch, mock_technical):
    """Findings and recommendations from agents are collected into issues and action_plan."""
    engine = GeoEngine()

    visibility_with_findings = {
        "citability_score": 40,
        "brand_score": 30,
        "findings": [
            {"category": "citability", "severity": "HIGH", "title": "No llms.txt", "description": "Missing", "fix": "Add llms.txt"},
            {"category": "brand", "severity": "CRITICAL", "title": "No Wikipedia", "description": "Not found", "fix": "Create article"},
        ],
        "recommendations": [
            {"priority": "high", "title": "Add llms.txt", "impact": "Improves AI visibility", "steps": ["Create /llms.txt", "Add brand info"]},
        ],
        "raw_details": {},
    }

    agent_responses = {
        "geo-ai-visibility": visibility_with_findings,
        "geo-technical": MOCK_TECHNICAL_RESPONSE,
        "geo-content": MOCK_EEAT_RESPONSE,
        "geo-schema": MOCK_SCHEMA_RESPONSE,
        "geo-platform-analysis": MOCK_PLATFORM_RESPONSE,
    }

    with patch("geo_core.engine.fetch_page", AsyncMock(return_value=mock_fetch)), \
         patch("geo_core.engine.fetch_robots_txt", AsyncMock(return_value=None)), \
         patch("geo_core.engine.check_technical", return_value=mock_technical), \
         patch("geo_core.engine.check_brand", AsyncMock(return_value={"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}})), \
         patch("geo_core.engine.detect_business_type", return_value="SaaS"), \
         patch("geo_core.engine.run_agent", AsyncMock(side_effect=lambda name, ctx, **kw: agent_responses[name])):
        result = await engine.run("https://acme.com")

    assert len(result.issues) == 2
    assert result.issues[0].severity == "CRITICAL"   # sorted: CRITICAL before HIGH
    assert result.issues[1].severity == "HIGH"
    assert len(result.action_plan) == 1
    assert result.action_plan[0].priority == "high"
    assert len(result.action_plan[0].steps) == 2


@pytest.mark.asyncio
async def test_engine_propagates_score_breakdown(mock_fetch, mock_technical):
    """score_breakdown and benchmark_context are aggregated from agent responses."""
    engine = GeoEngine()

    agent_responses = {
        "geo-ai-visibility": MOCK_AGENT_RESPONSE,
        "geo-technical": MOCK_TECHNICAL_RESPONSE,
        "geo-content": MOCK_EEAT_RESPONSE,
        "geo-schema": MOCK_SCHEMA_RESPONSE,
        "geo-platform-analysis": MOCK_PLATFORM_RESPONSE,
    }

    with patch("geo_core.engine.fetch_page", AsyncMock(return_value=mock_fetch)), \
         patch("geo_core.engine.fetch_robots_txt", AsyncMock(return_value=None)), \
         patch("geo_core.engine.check_technical", return_value=mock_technical), \
         patch("geo_core.engine.check_brand", AsyncMock(return_value={"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}})), \
         patch("geo_core.engine.detect_business_type", return_value="SaaS"), \
         patch("geo_core.engine.run_agent", AsyncMock(side_effect=lambda name, ctx, **kw: agent_responses[name])):
        result = await engine.run("https://acme.com")

    assert "citability" in result.score_breakdown
    assert "eeat" in result.score_breakdown
    assert "technical" in result.score_breakdown
    assert "schema" in result.score_breakdown
    assert "platform" in result.score_breakdown
    assert "citability" in result.benchmark_context
    assert "eeat" in result.benchmark_context
