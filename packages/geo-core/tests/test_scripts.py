import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from geo_core.scripts.fetch_page import fetch_page
from geo_core.scripts.technical_checker import check_technical
from geo_core.scripts.brand_checker import check_brand


SAMPLE_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Acme SaaS — Project Management Software</title>
  <meta name="description" content="Acme helps teams manage projects efficiently.">
  <script type="application/ld+json">{"@type": "Organization", "name": "Acme"}</script>
</head>
<body>
  <h1>Welcome to Acme</h1>
  <p>Acme is a project management tool used by 10,000 teams worldwide.</p>
  <p>We help you track tasks, manage deadlines, and collaborate in real-time.</p>
</body>
</html>"""


@pytest.mark.asyncio
async def test_fetch_page_returns_context():
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.headers = {"content-type": "text/html", "x-frame-options": "SAMEORIGIN"}
    mock_response.text = AsyncMock(return_value=SAMPLE_HTML)
    mock_response.__aenter__ = AsyncMock(return_value=mock_response)
    mock_response.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.get = MagicMock(return_value=mock_response)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        ctx = await fetch_page("https://acme.com")

    assert ctx["url"] == "https://acme.com"
    assert "html" in ctx
    assert ctx["meta_tags"]["title"] == "Acme SaaS — Project Management Software"
    assert "project management" in ctx["text_content"].lower()
    assert ctx["headers"]["x-frame-options"] == "SAMEORIGIN"


def test_check_technical_all_allowed():
    robots = "User-agent: *\nAllow: /\nSitemap: https://acme.com/sitemap.xml"
    headers = {"strict-transport-security": "max-age=31536000", "x-content-type-options": "nosniff"}
    result = check_technical(robots_txt=robots, headers=headers, html=SAMPLE_HTML, url="https://acme.com")
    assert result["ai_crawlers_allowed"]["GPTBot"] is True
    assert result["ai_crawlers_allowed"]["ClaudeBot"] is True
    assert result["security_headers"]["https"] is True
    assert result["has_sitemap"] is True


def test_check_technical_blocked_crawlers():
    robots = "User-agent: GPTBot\nDisallow: /\nUser-agent: ClaudeBot\nDisallow: /"
    result = check_technical(robots_txt=robots, headers={}, html=SAMPLE_HTML, url="https://acme.com")
    assert result["ai_crawlers_allowed"]["GPTBot"] is False
    assert result["ai_crawlers_allowed"]["ClaudeBot"] is False


def test_check_technical_ssr_detection():
    ssr_html = "<html><body><h1>Hello</h1><p>Real content here.</p></body></html>"
    spa_html = "<html><body><div id='root'></div><script src='bundle.js'></script></body></html>"
    result_ssr = check_technical(robots_txt=None, headers={}, html=ssr_html, url="https://acme.com")
    result_spa = check_technical(robots_txt=None, headers={}, html=spa_html, url="https://acme.com")
    assert result_ssr["is_ssr"] is True
    assert result_spa["is_ssr"] is False


@pytest.mark.asyncio
async def test_check_brand_wikipedia_found():
    mock_resp = MagicMock()
    mock_resp.status = 200
    mock_resp.json = AsyncMock(return_value={"query": {"search": [{"title": "Acme Corporation"}]}})
    mock_resp.__aenter__ = AsyncMock(return_value=mock_resp)
    mock_resp.__aexit__ = AsyncMock(return_value=False)

    mock_session = MagicMock()
    mock_session.get = MagicMock(return_value=mock_resp)
    mock_session.__aenter__ = AsyncMock(return_value=mock_session)
    mock_session.__aexit__ = AsyncMock(return_value=False)

    with patch("aiohttp.ClientSession", return_value=mock_session):
        result = await check_brand("acme.com")

    assert "wikipedia_found" in result
    assert "reddit_mentions" in result
    assert "youtube_channel" in result
    assert "llms_txt" in result
