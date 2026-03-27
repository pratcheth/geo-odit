import pytest
from unittest.mock import AsyncMock, patch
from geo_core.engine import GeoEngine

MOCK_HTML = """
<html>
<head>
    <title>Test Page - Great SEO Content</title>
    <meta name="description" content="This is a test page with enough content to demonstrate the GEO audit engine capabilities for testing purposes." />
</head>
<body>
    <h1>Main Heading</h1>
    <h2>Section One</h2>
    <p>""" + " ".join(["word"] * 150) + """</p>
    <h2>Section Two</h2>
    <p>""" + " ".join(["word"] * 140) + """</p>
    <p>""" + " ".join(["word"] * 100) + """</p>
    <a href="/internal">Internal Link</a>
    <a href="https://external.com">External</a>
</body>
</html>
"""


@pytest.fixture
def engine():
    return GeoEngine()


@pytest.mark.asyncio
@patch("geo_core.engine.fetch_url", new_callable=AsyncMock, return_value=MOCK_HTML)
@patch("geo_core.analyzers.crawlers.fetch_robots_txt", new_callable=AsyncMock, return_value=None)
@patch("geo_core.analyzers.brand_mentions.BrandMentionAnalyzer._check_platform", new_callable=AsyncMock, return_value={"found": False, "platform": "test"})
async def test_engine_returns_audit_result(mock_brand, mock_robots, mock_fetch, engine):
    result = await engine.run("https://example.com")
    assert result.url == "https://example.com"
    assert 0 <= result.geo_score <= 100
    assert result.citability_score >= 0
    assert result.crawler_score >= 0
    assert result.content_quality_score >= 0
    assert result.error is None
    assert isinstance(result.action_plan, list)


@pytest.mark.asyncio
@patch("geo_core.engine.fetch_url", new_callable=AsyncMock, side_effect=Exception("Connection error"))
async def test_engine_handles_fetch_error(mock_fetch, engine):
    result = await engine.run("https://doesnotexist.invalid")
    assert result.geo_score == 0
    assert result.error is not None
    assert "Failed to fetch" in result.error


@pytest.mark.asyncio
@patch("geo_core.engine.fetch_url", new_callable=AsyncMock, return_value=MOCK_HTML)
@patch("geo_core.analyzers.crawlers.fetch_robots_txt", new_callable=AsyncMock, return_value=None)
@patch("geo_core.analyzers.brand_mentions.BrandMentionAnalyzer._check_platform", new_callable=AsyncMock, return_value={"found": False, "platform": "test"})
async def test_engine_calls_progress_callback(mock_brand, mock_robots, mock_fetch, engine):
    progress_calls = []

    def on_progress(step, status):
        progress_calls.append((step, status))

    await engine.run("https://example.com", on_progress=on_progress)

    steps = [call[0] for call in progress_calls]
    assert "fetch" in steps
    assert "analyze" in steps
    assert "score" in steps
    assert "plan" in steps
