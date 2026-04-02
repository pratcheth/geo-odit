# GEO-Core Engine Rewrite — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 4-dimension geo-core engine with a 6-dimension Claude-agent-powered engine that scores AI citability, brand authority, E-E-A-T, technical GEO, schema, and platform-specific optimization.

**Architecture:** Python handles deterministic tasks (HTTP fetching, robots.txt parsing, SSR detection, brand HTTP checks). Five Claude sub-agents defined as editable markdown files handle semantic analysis in parallel. A 3-phase orchestrator (Discovery → Parallel Analysis → Aggregation) coordinates everything.

**Tech Stack:** Python 3.12, aiohttp, beautifulsoup4, anthropic SDK (`claude-haiku-4-5-20251001`), asyncio, SQLAlchemy (sync, for worker), Alembic migrations.

---

## File Map

### New / Rewritten files in `packages/geo-core/`

| File | Status | Responsibility |
|------|--------|---------------|
| `geo_core/models.py` | REWRITE | GeoResult, Issue, Action dataclasses |
| `geo_core/scripts/__init__.py` | NEW | empty |
| `geo_core/scripts/fetch_page.py` | NEW | async HTTP fetch + HTML parsing |
| `geo_core/scripts/technical_checker.py` | NEW | robots.txt, headers, SSR detection |
| `geo_core/scripts/brand_checker.py` | NEW | Wikipedia API, Reddit, YouTube, llms.txt |
| `geo_core/scripts/business_type.py` | NEW | HTML heuristics → business type string |
| `geo_core/claude_runner.py` | NEW | Load agent.md → call Claude API → return dict |
| `geo_core/agents/geo-ai-visibility.md` | NEW | Claude prompt: citability + brand |
| `geo_core/agents/geo-platform-analysis.md` | NEW | Claude prompt: 5-platform scores |
| `geo_core/agents/geo-technical.md` | NEW | Claude prompt: technical GEO |
| `geo_core/agents/geo-content.md` | NEW | Claude prompt: E-E-A-T |
| `geo_core/agents/geo-schema.md` | NEW | Claude prompt: structured data |
| `geo_core/engine.py` | REWRITE | Phase 1 → Phase 2 → Phase 3 orchestrator |
| `geo_core/__init__.py` | UPDATE | export GeoEngine, GeoResult |
| `pyproject.toml` | UPDATE | add anthropic dependency |

### Delete (old implementation)
- `geo_core/analyzers/` (entire directory)
- `geo_core/generators/` (entire directory)
- `geo_core/scoring/` (entire directory)
- `geo_core/utils/` (entire directory)

### Modified files outside `packages/geo-core/`

| File | Change |
|------|--------|
| `apps/api/app/models/audit.py` | rename crawler_score→technical_score, content_quality_score→eeat_score, add schema_score/platform_score/business_type/platform_breakdown |
| `apps/api/alembic/versions/new_migration.py` | DB migration for column changes |
| `workers/audit-worker/tasks/audit_task.py` | map new GeoResult fields to updated DB columns |
| `workers/audit-worker/requirements.txt` | add anthropic>=0.40.0 |
| `workers/audit-worker/.env` | add ANTHROPIC_API_KEY |

---

## Task 1: Scaffold new structure, update dependencies, rewrite models.py

**Files:**
- Modify: `packages/geo-core/pyproject.toml`
- Rewrite: `packages/geo-core/geo_core/models.py`
- Create: `packages/geo-core/geo_core/scripts/__init__.py`
- Create: `packages/geo-core/geo_core/agents/` (empty dir with .gitkeep)
- Test: `packages/geo-core/tests/test_models.py`

- [ ] **Step 1: Delete old implementation directories**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
rm -rf geo_core/analyzers geo_core/generators geo_core/scoring geo_core/utils
mkdir -p geo_core/scripts geo_core/agents
touch geo_core/scripts/__init__.py
touch geo_core/agents/.gitkeep
```

- [ ] **Step 2: Add anthropic to pyproject.toml**

Replace full contents of `packages/geo-core/pyproject.toml`:

```toml
[project]
name = "geo-core"
version = "0.2.0"
requires-python = ">=3.11"
dependencies = [
    "aiohttp>=3.10.0",
    "beautifulsoup4>=4.12.0",
    "anthropic>=0.40.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.24", "aioresponses>=0.7"]

[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.build_meta"
```

- [ ] **Step 3: Install updated package in worker venv**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
.venv/Scripts/pip install anthropic>=0.40.0 -q
```

- [ ] **Step 4: Write test for models**

Create `packages/geo-core/tests/test_models.py`:

```python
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
```

- [ ] **Step 5: Run test — verify it FAILS (models not written yet)**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_models.py -v
```

Expected: `ModuleNotFoundError` or `ImportError`

- [ ] **Step 6: Write geo_core/models.py**

```python
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional

WEIGHTS = {
    "citability": 0.25,
    "brand": 0.20,
    "eeat": 0.20,
    "technical": 0.15,
    "schema": 0.10,
    "platform": 0.10,
}


@dataclass
class Issue:
    category: str        # citability / brand / eeat / technical / schema / platform
    severity: str        # CRITICAL / HIGH / MEDIUM / LOW
    title: str
    description: str
    fix: str


@dataclass
class Action:
    priority: str        # high / medium / low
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
    platform_breakdown: dict = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)
    action_plan: list[Action] = field(default_factory=list)
    raw_findings: dict = field(default_factory=dict)
    error: Optional[str] = None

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
```

- [ ] **Step 7: Run tests — verify they PASS**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_models.py -v
```

Expected: 4 tests PASS

- [ ] **Step 8: Commit**

```bash
git add packages/geo-core/
git commit -m "feat(geo-core): scaffold rewrite — new structure, models.py, anthropic dep"
```

---

## Task 2: scripts/fetch_page.py, technical_checker.py, brand_checker.py

**Files:**
- Create: `packages/geo-core/geo_core/scripts/fetch_page.py`
- Create: `packages/geo-core/geo_core/scripts/technical_checker.py`
- Create: `packages/geo-core/geo_core/scripts/brand_checker.py`
- Test: `packages/geo-core/tests/test_scripts.py`

- [ ] **Step 1: Write tests**

Create `packages/geo-core/tests/test_scripts.py`:

```python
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
```

- [ ] **Step 2: Run tests — verify they FAIL**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_scripts.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: Write fetch_page.py**

Create `packages/geo-core/geo_core/scripts/fetch_page.py`:

```python
import aiohttp
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0; +https://geoseo.app/bot)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


async def fetch_page(url: str, timeout: int = 30) -> dict:
    """Fetch page HTML and extract structured context for Claude agents."""
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout), ssl=False) as resp:
            html = await resp.text(errors="replace")
            headers = dict(resp.headers)

    soup = BeautifulSoup(html, "html.parser")

    # Extract meta tags
    meta_tags = {}
    title_tag = soup.find("title")
    if title_tag:
        meta_tags["title"] = title_tag.get_text(strip=True)
    for meta in soup.find_all("meta"):
        name = meta.get("name") or meta.get("property") or ""
        content = meta.get("content", "")
        if name and content:
            meta_tags[name.lower()] = content

    # Extract clean text content (remove nav, footer, scripts, styles)
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text_content = " ".join(soup.get_text(separator=" ").split())

    return {
        "url": url,
        "html": html,
        "headers": headers,
        "meta_tags": meta_tags,
        "text_content": text_content[:50000],  # cap at 50k chars for Claude context
    }
```

- [ ] **Step 4: Write technical_checker.py**

Create `packages/geo-core/geo_core/scripts/technical_checker.py`:

```python
import re
from bs4 import BeautifulSoup

AI_CRAWLERS = {
    # Tier 1 — direct AI search
    "GPTBot": ["gptbot"],
    "OAI-SearchBot": ["oai-searchbot"],
    "ChatGPT-User": ["chatgpt-user"],
    "ClaudeBot": ["claudebot", "anthropic-ai"],
    "PerplexityBot": ["perplexitybot"],
    # Tier 2 — ecosystem
    "Google-Extended": ["google-extended"],
    "Applebot-Extended": ["applebot-extended"],
    "Amazonbot": ["amazonbot"],
    "FacebookBot": ["facebookbot"],
    # Tier 3 — training
    "CCBot": ["ccbot"],
    "Bytespider": ["bytespider"],
}


def _parse_robots(robots_txt: str) -> dict[str, bool]:
    """Parse robots.txt and return allowed status per AI crawler."""
    if not robots_txt:
        return {name: True for name in AI_CRAWLERS}  # no robots.txt = all allowed

    allowed = {name: True for name in AI_CRAWLERS}
    lines = robots_txt.lower().splitlines()
    current_agents: list[str] = []

    for line in lines:
        line = line.strip()
        if line.startswith("user-agent:"):
            agent = line.split(":", 1)[1].strip()
            current_agents = [agent]
        elif line.startswith("disallow:") and current_agents:
            path = line.split(":", 1)[1].strip()
            if path == "/" or path == "":
                for name, aliases in AI_CRAWLERS.items():
                    if any(alias in current_agents or "*" in current_agents for alias in aliases):
                        if "*" in current_agents:
                            allowed = {n: False for n in AI_CRAWLERS}
                        else:
                            allowed[name] = False
        elif line == "":
            current_agents = []

    return allowed


def _check_ssr(html: str) -> bool:
    """Detect if page content is server-rendered (not JS-dependent)."""
    soup = BeautifulSoup(html, "html.parser")
    # Remove scripts
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator=" ").strip()
    word_count = len(text.split())
    # Heuristic: if raw HTML has <50 words of content, likely a SPA
    return word_count >= 50


def check_technical(robots_txt: str | None, headers: dict, html: str, url: str) -> dict:
    """Run deterministic technical checks. Returns pre_computed dict for Claude agents."""
    # AI crawler access
    ai_crawlers_allowed = _parse_robots(robots_txt or "")

    # Security headers
    h = {k.lower(): v for k, v in headers.items()}
    security_headers = {
        "https": url.startswith("https://"),
        "strict_transport_security": "strict-transport-security" in h,
        "x_content_type_options": "x-content-type-options" in h,
        "x_frame_options": "x-frame-options" in h,
        "content_security_policy": "content-security-policy" in h,
    }

    # Sitemap
    has_sitemap = False
    if robots_txt:
        has_sitemap = "sitemap:" in robots_txt.lower()

    # SSR detection
    is_ssr = _check_ssr(html)

    # Cache headers
    has_cache_headers = "cache-control" in h or "etag" in h

    return {
        "ai_crawlers_allowed": ai_crawlers_allowed,
        "security_headers": security_headers,
        "has_sitemap": has_sitemap,
        "is_ssr": is_ssr,
        "has_cache_headers": has_cache_headers,
    }
```

- [ ] **Step 5: Write brand_checker.py**

Create `packages/geo-core/geo_core/scripts/brand_checker.py`:

```python
import aiohttp
import re


HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}


def _extract_brand(url: str) -> str:
    """Extract brand name from domain (e.g. acme.com → acme)."""
    domain = url.replace("https://", "").replace("http://", "").split("/")[0]
    brand = domain.split(".")[0]
    return brand.lower()


async def check_brand(url: str, timeout: int = 10) -> dict:
    """Check brand presence across Wikipedia, Reddit, YouTube, and llms.txt."""
    brand = _extract_brand(url)
    base_url = f"https://{url.replace('https://', '').replace('http://', '').split('/')[0]}"

    results = {
        "wikipedia_found": False,
        "reddit_mentions": 0,
        "youtube_channel": False,
        "llms_txt": {"found": False, "content": None},
    }

    async with aiohttp.ClientSession(headers=HEADERS) as session:
        # Wikipedia API check
        try:
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={brand}&format=json&srlimit=1"
            async with session.get(wiki_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["wikipedia_found"] = len(data.get("query", {}).get("search", [])) > 0
        except Exception:
            pass

        # Reddit check
        try:
            reddit_url = f"https://www.reddit.com/search.json?q={brand}&limit=10"
            async with session.get(reddit_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["reddit_mentions"] = len(
                        data.get("data", {}).get("children", [])
                    )
        except Exception:
            pass

        # YouTube check (look for youtube.com/c/ or youtube.com/@brand in page HTML)
        # We check by looking for YouTube links in the page — passed as pre-check
        # Simple heuristic: check if youtube.com/{brand} returns 200
        try:
            yt_url = f"https://www.youtube.com/@{brand}"
            async with session.get(yt_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                results["youtube_channel"] = resp.status == 200
        except Exception:
            pass

        # llms.txt check
        try:
            llms_url = f"{base_url}/llms.txt"
            async with session.get(llms_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    content = await resp.text()
                    results["llms_txt"] = {"found": True, "content": content[:2000]}
        except Exception:
            pass

    return results
```

- [ ] **Step 6: Run tests — verify they PASS**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_scripts.py -v
```

Expected: All tests PASS

- [ ] **Step 7: Commit**

```bash
git add packages/geo-core/geo_core/scripts/
git add packages/geo-core/tests/test_scripts.py
git commit -m "feat(geo-core): add fetch_page, technical_checker, brand_checker scripts"
```

---

## Task 3: scripts/business_type.py

**Files:**
- Create: `packages/geo-core/geo_core/scripts/business_type.py`
- Test: `packages/geo-core/tests/test_business_type.py`

- [ ] **Step 1: Write tests**

Create `packages/geo-core/tests/test_business_type.py`:

```python
from geo_core.scripts.business_type import detect_business_type

SAAS_HTML = """
<html><body>
<nav><a href="/pricing">Pricing</a><a href="/features">Features</a></nav>
<h1>Project Management Software</h1>
<p>Start your free trial. Plans from $9/month.</p>
<a href="/signup">Start Free Trial</a>
</body></html>
"""

LOCAL_HTML = """
<html><body>
<h1>Joe's Plumbing Services</h1>
<p>123 Main Street, Chicago, IL 60601</p>
<p>Call us: (312) 555-0100</p>
<p>Open Mon-Fri 8am-6pm</p>
</body></html>
"""

ECOMMERCE_HTML = """
<html><body>
<h1>Blue Running Shoes</h1>
<p>Price: $89.99</p>
<button>Add to Cart</button>
<p>In stock. Ships in 2 days.</p>
</body></html>
"""

PUBLISHER_HTML = """
<html><body>
<article>
  <h1>The Future of Remote Work in 2026</h1>
  <p>By Jane Smith | April 1, 2026</p>
  <p>Remote work has transformed the modern workplace...</p>
</article>
<a href="/blog">More Articles</a>
</body></html>
"""

GENERIC_HTML = "<html><body><h1>Welcome</h1></body></html>"


def test_detects_saas():
    assert detect_business_type(SAAS_HTML) == "SaaS"


def test_detects_local_business():
    assert detect_business_type(LOCAL_HTML) == "LocalBusiness"


def test_detects_ecommerce():
    assert detect_business_type(ECOMMERCE_HTML) == "Ecommerce"


def test_detects_publisher():
    assert detect_business_type(PUBLISHER_HTML) == "Publisher"


def test_defaults_to_generic():
    assert detect_business_type(GENERIC_HTML) == "Generic"
```

- [ ] **Step 2: Run tests — verify they FAIL**

```bash
python -m pytest tests/test_business_type.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: Write business_type.py**

Create `packages/geo-core/geo_core/scripts/business_type.py`:

```python
import re
from bs4 import BeautifulSoup

# Weighted keyword signals per business type
SIGNALS = {
    "SaaS": {
        "keywords": ["pricing", "free trial", "sign up", "subscription", "per month", "per user",
                     "dashboard", "api", "integration", "saas", "software", "platform", "features"],
        "weight": 1,
    },
    "LocalBusiness": {
        "keywords": ["street", "avenue", "boulevard", "road", "suite", "floor",
                     "open hours", "mon-fri", "monday", "call us", "visit us",
                     "directions", "map", "location", "phone", "fax"],
        "weight": 1,
    },
    "Ecommerce": {
        "keywords": ["add to cart", "buy now", "checkout", "in stock", "out of stock",
                     "free shipping", "return policy", "wishlist", "product", "sku",
                     "reviews", "stars", "price:", "$", "€", "£"],
        "weight": 1,
    },
    "Publisher": {
        "keywords": ["by ", "author", "published", "article", "blog", "news", "editorial",
                     "read more", "subscribe", "newsletter", "opinion", "analysis", "report"],
        "weight": 1,
    },
    "Agency": {
        "keywords": ["our work", "case study", "case studies", "portfolio", "clients", "services",
                     "agency", "studio", "we help", "our team", "get in touch", "proposal"],
        "weight": 1,
    },
}

# Structural signals (higher weight)
STRUCTURAL = {
    "SaaS": [r"/pricing", r"/features", r"/signup", r"/login", r"free.trial"],
    "LocalBusiness": [r"\d{3}[\s.-]\d{3}[\s.-]\d{4}", r"\d+ [A-Z][a-z]+ (St|Ave|Blvd|Rd|Dr)"],
    "Ecommerce": [r"add.to.cart", r"shopping.cart", r"\$\d+\.\d{2}"],
    "Publisher": [r"<article", r"<time ", r"by [A-Z][a-z]+ [A-Z][a-z]+"],
    "Agency": [r"our work", r"portfolio", r"case stud"],
}


def detect_business_type(html: str) -> str:
    """Detect business type from HTML using keyword and structural signals."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ").lower()
    html_lower = html.lower()

    scores: dict[str, float] = {t: 0.0 for t in SIGNALS}

    # Keyword scoring
    for btype, cfg in SIGNALS.items():
        for kw in cfg["keywords"]:
            if kw in text:
                scores[btype] += 1.0

    # Structural scoring (higher weight)
    for btype, patterns in STRUCTURAL.items():
        for pattern in patterns:
            if re.search(pattern, html_lower):
                scores[btype] += 3.0

    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] >= 3.0 else "Generic"
```

- [ ] **Step 4: Run tests — verify they PASS**

```bash
python -m pytest tests/test_business_type.py -v
```

Expected: 5 tests PASS

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/scripts/business_type.py
git add packages/geo-core/tests/test_business_type.py
git commit -m "feat(geo-core): add business_type detector"
```

---

## Task 4: claude_runner.py

**Files:**
- Create: `packages/geo-core/geo_core/claude_runner.py`
- Test: `packages/geo-core/tests/test_claude_runner.py`

- [ ] **Step 1: Write tests**

Create `packages/geo-core/tests/test_claude_runner.py`:

```python
import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch
from geo_core.claude_runner import run_agent


MOCK_RESPONSE_JSON = {
    "score": 72,
    "findings": [{"category": "technical", "severity": "HIGH", "title": "Test", "description": "desc", "fix": "fix"}],
    "recommendations": [],
    "raw_details": {},
}


@pytest.mark.asyncio
async def test_run_agent_returns_parsed_json(tmp_path):
    # Create a temporary agent file
    agent_file = tmp_path / "test-agent.md"
    agent_file.write_text("You are a test agent. Return JSON.")

    mock_message = MagicMock()
    mock_message.content = [MagicMock(text=json.dumps(MOCK_RESPONSE_JSON))]

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("test-agent", {"url": "https://example.com"})

    assert result["score"] == 72
    assert len(result["findings"]) == 1


@pytest.mark.asyncio
async def test_run_agent_handles_timeout(tmp_path):
    agent_file = tmp_path / "slow-agent.md"
    agent_file.write_text("slow agent")

    import asyncio

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(side_effect=asyncio.TimeoutError())

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("slow-agent", {}, timeout=1.0)

    assert result["score"] == 0
    assert result["raw_details"]["error"] == "timeout"


@pytest.mark.asyncio
async def test_run_agent_handles_invalid_json(tmp_path):
    agent_file = tmp_path / "bad-agent.md"
    agent_file.write_text("bad agent")

    mock_message = MagicMock()
    mock_message.content = [MagicMock(text="This is not JSON at all")]

    mock_client = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_message)

    with patch("geo_core.claude_runner.AGENTS_DIR", tmp_path), \
         patch("anthropic.AsyncAnthropic", return_value=mock_client):
        result = await run_agent("bad-agent", {})

    assert result["score"] == 0
    assert "error" in result["raw_details"]
```

- [ ] **Step 2: Run tests — verify they FAIL**

```bash
python -m pytest tests/test_claude_runner.py -v
```

Expected: `ModuleNotFoundError`

- [ ] **Step 3: Write claude_runner.py**

Create `packages/geo-core/geo_core/claude_runner.py`:

```python
import asyncio
import json
import re
from pathlib import Path

import anthropic

AGENTS_DIR = Path(__file__).parent / "agents"
MODEL = "claude-haiku-4-5-20251001"


def _extract_json(text: str) -> dict:
    """Extract JSON from Claude response, handling markdown code blocks."""
    # Try direct parse first
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` block
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))

    # Try finding first { ... } block
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))

    raise ValueError(f"No JSON found in response: {text[:200]}")


async def run_agent(agent_name: str, context: dict, timeout: float = 45.0) -> dict:
    """
    Load agent markdown file and call Claude API with context payload.
    Returns parsed JSON dict from Claude's response.
    On timeout or error, returns a zero-score dict with error details.
    """
    agent_file = AGENTS_DIR / f"{agent_name}.md"
    system_prompt = agent_file.read_text(encoding="utf-8")

    client = anthropic.AsyncAnthropic()

    try:
        message = await asyncio.wait_for(
            client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False, default=str),
                    }
                ],
            ),
            timeout=timeout,
        )
        response_text = message.content[0].text
        return _extract_json(response_text)

    except asyncio.TimeoutError:
        return {
            "score": 0,
            "findings": [
                {
                    "category": agent_name,
                    "severity": "LOW",
                    "title": "Analysis timeout",
                    "description": f"Agent {agent_name} did not respond within {timeout}s",
                    "fix": "Retry the audit",
                }
            ],
            "recommendations": [],
            "raw_details": {"error": "timeout"},
        }
    except Exception as exc:
        return {
            "score": 0,
            "findings": [
                {
                    "category": agent_name,
                    "severity": "LOW",
                    "title": "Analysis error",
                    "description": str(exc),
                    "fix": "Retry the audit",
                }
            ],
            "recommendations": [],
            "raw_details": {"error": str(exc)},
        }
```

- [ ] **Step 4: Run tests — verify they PASS**

```bash
python -m pytest tests/test_claude_runner.py -v
```

Expected: 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/claude_runner.py
git add packages/geo-core/tests/test_claude_runner.py
git commit -m "feat(geo-core): add claude_runner with timeout and error handling"
```

---

## Task 5: Agent markdown files (all 5)

**Files:**
- Create: `packages/geo-core/geo_core/agents/geo-ai-visibility.md`
- Create: `packages/geo-core/geo_core/agents/geo-platform-analysis.md`
- Create: `packages/geo-core/geo_core/agents/geo-technical.md`
- Create: `packages/geo-core/geo_core/agents/geo-content.md`
- Create: `packages/geo-core/geo_core/agents/geo-schema.md`

- [ ] **Step 1: Create geo-ai-visibility.md**

Create `packages/geo-core/geo_core/agents/geo-ai-visibility.md`:

```markdown
# GEO Agent: AI Visibility & Citability Analyst

You are a Generative Engine Optimization (GEO) expert. Analyze how well a webpage's content can be cited by AI systems (ChatGPT, Perplexity, Claude, Google AI Overviews).

## Input
You receive a JSON payload with:
- `url`: website URL
- `text_content`: extracted page text (scripts/nav/footer removed)
- `html`: full page HTML
- `meta_tags`: dict of meta tag name→content
- `business_type`: SaaS / LocalBusiness / Ecommerce / Publisher / Agency / Generic
- `pre_computed.wikipedia_found`: boolean
- `pre_computed.reddit_mentions`: integer
- `pre_computed.youtube_channel`: boolean
- `pre_computed.llms_txt`: object with `found` (bool) and `content` (str or null)

## Citability Score (0-100)

Extract ALL text blocks from `text_content` that are at least 40 words long. Evaluate each on 5 dimensions:

**1. Answer Block Quality (30 pts)**
- Starts with direct, self-contained factual claim: +15
- Contains quotable statements with clear subject: +10
- Understandable without prior context: +5

**2. Self-Containment (25 pts)**
- Word count 134-167: 25 pts
- Word count 100-133 or 168-200: 15 pts
- Word count 60-99 or 201-300: 8 pts
- Below 60 or above 300: 3 pts
- PENALTY: >2% pronouns (he/she/they/it/this/that) referring to unnamed entities: -5

**3. Structural Clarity (20 pts)**
- Preceded by clear heading: +10
- Contains numbered list, bullet list, or table: +5
- Uses transition phrases (first, then, additionally, furthermore): +5

**4. Statistical Density (15 pts)**
- 5+ data points (percentages, currency, years, named quantities): 15
- 3-4 data points: 10
- 1-2 data points: 5
- 0 data points: 0

**5. Originality (10 pts)**
- Specific named examples, case studies, or proprietary claims: +10
- Generic text with no specifics: 0

Score each qualifying block 0-100. Average the top 5 scores (or all if fewer). This is `citability_score`.

If fewer than 3 qualifying blocks exist: `citability_score` = 20 or less (poor citability).

## Brand Authority Score (0-100)

From `pre_computed`:
- `wikipedia_found` true: +35
- `youtube_channel` true: +25
- `reddit_mentions` ≥ 10: +25; 3-9: +15; 1-2: +8; 0: 0
- `llms_txt.found` true AND content ≥ 200 chars: +15; found but minimal: +8

Cap at 100. This is `brand_score`.

## Findings Severity
- citability_score < 30 OR brand_score < 20: CRITICAL
- citability_score 30-49 OR brand_score 20-39: HIGH
- Individual sub-dimension below 50%: MEDIUM
- Minor improvements: LOW

## Output

Return ONLY valid JSON — no text before or after:

```json
{
  "citability_score": 0,
  "brand_score": 0,
  "findings": [
    {
      "category": "citability",
      "severity": "HIGH",
      "title": "Short specific title",
      "description": "What was found and why it matters for AI citation",
      "fix": "Specific actionable step"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action title",
      "impact": "Expected improvement if implemented",
      "steps": ["Step 1", "Step 2", "Step 3"]
    }
  ],
  "raw_details": {
    "blocks_analyzed": 0,
    "average_block_score": 0.0,
    "top_block_scores": [],
    "llms_txt_found": false,
    "brand_signals": {
      "wikipedia": false,
      "youtube": false,
      "reddit_count": 0
    }
  }
}
```
```

- [ ] **Step 2: Create geo-platform-analysis.md**

Create `packages/geo-core/geo_core/agents/geo-platform-analysis.md`:

```markdown
# GEO Agent: Platform-Specific Optimization Analyst

You analyze website readiness for 5 AI search platforms. Each has different ranking signals.

## Input
JSON payload with: url, html, text_content, meta_tags, business_type, pre_computed (wikipedia_found, reddit_mentions, youtube_channel, llms_txt, ai_crawlers_allowed, security_headers, is_ssr, has_sitemap)

## Platform Scoring (each 0-100)

### 1. google_aio — Google AI Overviews
- Direct answer in first 100 words of text_content: +20
- Headings contain question words (how/what/why/when/where): +15
- Page has comparison table or structured list in HTML: +15
- Meta description 120-160 chars: +15
- Author name visible in HTML: +10
- Publication/modification date in HTML: +10
- Internal links (count a[href^="/"] in HTML, 3+): +10
- Missing items reduce proportionally.

### 2. chatgpt — ChatGPT Web Search (Bing-based)
- `pre_computed.wikipedia_found` true: +25
- `text_content` word count > 1500: +20
- First paragraph defines the brand/entity clearly: +15
- `pre_computed.ai_crawlers_allowed.GPTBot` or `OAI-SearchBot` true: +20
- `pre_computed.is_ssr` true: +10
- Missing items reduce proportionally.

### 3. perplexity — Perplexity AI
- `pre_computed.reddit_mentions` ≥ 5: +25
- text_content contains data, statistics, or research references: +20
- Publication/update date visible in HTML: +15
- `pre_computed.ai_crawlers_allowed.PerplexityBot` true: +20
- Statistics with cited sources in text: +10
- Missing items reduce proportionally.

### 4. gemini — Google Gemini
- `pre_computed.youtube_channel` true: +25
- `<script type="application/ld+json">` present in HTML: +20
- `pre_computed.wikipedia_found` true: +20
- Brand name prominent in H1 or title: +15
- sameAs array present in any JSON-LD block: +10
- Missing items reduce proportionally.

### 5. bing_copilot — Bing Copilot
- `pre_computed.is_ssr` true: +20
- `pre_computed.security_headers.https` true: +20
- Meta description present: +15
- `pre_computed.has_cache_headers` true: +15
- `pre_computed.has_sitemap` true: +15
- Clean HTML (script tags < 30% of total HTML length): +15
- Missing items reduce proportionally.

`platform_score` = round(average of all 5 platform scores)

## Severity
- Any platform score < 20: HIGH
- platform_score < 30: HIGH
- 2+ platforms below 40: MEDIUM

## Output — ONLY valid JSON:

```json
{
  "platform_score": 0,
  "platform_breakdown": {
    "google_aio": 0,
    "chatgpt": 0,
    "perplexity": 0,
    "gemini": 0,
    "bing_copilot": 0
  },
  "findings": [
    {
      "category": "platform",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found",
      "fix": "Specific fix"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1", "Step 2"]
    }
  ],
  "raw_details": {
    "platform_scores": {
      "google_aio": 0,
      "chatgpt": 0,
      "perplexity": 0,
      "gemini": 0,
      "bing_copilot": 0
    }
  }
}
```
```

- [ ] **Step 3: Create geo-technical.md**

Create `packages/geo-core/geo_core/agents/geo-technical.md`:

```markdown
# GEO Agent: Technical GEO Analyst

You analyze technical factors affecting AI crawler access. AI crawlers CANNOT execute JavaScript — main content must be in raw HTML.

## Input
JSON payload with: url, html, meta_tags, business_type, pre_computed (ai_crawlers_allowed, security_headers, is_ssr, has_sitemap, has_cache_headers)

## Technical Score (0-100)

### 1. AI Crawler Access (25 pts)
From `pre_computed.ai_crawlers_allowed`:
- GPTBot blocked: -6; OAI-SearchBot blocked: -5; ClaudeBot blocked: -5; PerplexityBot blocked: -5; ChatGPT-User blocked: -4
- Start from 25, subtract penalties. Minimum 0.
- If all Tier 1 crawlers (GPTBot, ClaudeBot, PerplexityBot) are allowed: full 25 pts.

### 2. Server-Side Rendering (20 pts)
- `pre_computed.is_ssr` true: 20 pts
- False: 0 pts (CRITICAL — AI cannot read JavaScript-rendered content)

### 3. Security & HTTPS (15 pts)
From `pre_computed.security_headers`:
- https true: +5
- strict_transport_security true: +4
- x_content_type_options true: +3
- x_frame_options OR content_security_policy true: +3

### 4. Crawlability (20 pts)
- `pre_computed.has_sitemap` true: +10
- robots.txt present (infer from has_sitemap or ai_crawlers_allowed having values): +5
- No universal Disallow for all bots: +5

### 5. Meta & Page Quality (20 pts)
From `meta_tags`:
- title exists and length 30-65 chars: +8
- description exists and length 120-160 chars: +7
- canonical tag in HTML (check for `<link rel="canonical"`): +5

## Severity
- is_ssr false: CRITICAL
- All Tier 1 crawlers blocked: CRITICAL
- No sitemap: HIGH
- Missing meta description: HIGH
- Missing security headers: MEDIUM

## Output — ONLY valid JSON:

```json
{
  "technical_score": 0,
  "findings": [
    {
      "category": "technical",
      "severity": "CRITICAL",
      "title": "Short title",
      "description": "What was found",
      "fix": "Specific fix"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1", "Step 2"]
    }
  ],
  "raw_details": {
    "is_ssr": false,
    "crawlers_blocked": [],
    "has_sitemap": false,
    "security_score": 0,
    "title_length": 0,
    "meta_description_length": 0
  }
}
```
```

- [ ] **Step 4: Create geo-content.md**

Create `packages/geo-core/geo_core/agents/geo-content.md`:

```markdown
# GEO Agent: Content Quality & E-E-A-T Analyst

Analyze content using Google's E-E-A-T framework (Experience, Expertise, Authoritativeness, Trustworthiness), now essential for AI search visibility.

## Input
JSON payload with: url, html, text_content, meta_tags, business_type

## E-E-A-T Score (0-100)

Score each of 4 dimensions 0-25, then sum.

### 1. Experience (25 pts)
First-hand knowledge evidence:
- Specific named examples, case studies, real scenarios in text: +10
- First-person perspective with concrete details ("We tested...", "In our experience..."): +8
- Original data, screenshots, or documented processes (descriptive img alt tags, figures): +7

### 2. Expertise (25 pts)
Deep subject knowledge:
- Author credentials visible (bio, title, qualifications in HTML): +10
- Technical/domain-specific terminology used correctly throughout text: +8
- Comprehensive coverage (text_content > 1000 words AND covers multiple sub-topics): +7

### 3. Authoritativeness (25 pts)
External recognition:
- Links to .gov, .edu, or major publication domains (check `<a href=` tags): +8
- Clear organizational identity (company name prominent, about/team link present): +7
- Named sources cited in text ("according to [Source]", "per [Organization]"): +6
- Topic breadth: navigation shows related content sections: +4

### 4. Trustworthiness (25 pts)
Foundation signals:
- URL starts with https: +6
- Contact info visible (email, phone, or physical address in HTML): +6
- Privacy policy or terms of service link in HTML: +5
- Publication or last-updated date visible in HTML: +4
- Content makes specific, verifiable claims (not vague marketing language): +4

## Business Type Adjustments
After scoring:
- Publisher: if Expertise < 20, add 1 priority HIGH finding about author credentials
- SaaS: if Experience < 15, add finding about case studies / product demos
- LocalBusiness: if Trustworthiness < 15, add finding about contact info / address
- Ecommerce: if Trustworthiness < 15, add finding about return policy / reviews

## Severity
- eeat_score < 30: CRITICAL
- Any single dimension < 10/25: HIGH
- eeat_score 30-49: HIGH
- Two or more dimensions < 15/25: HIGH
- Single dimension 10-15/25: MEDIUM

## Output — ONLY valid JSON:

```json
{
  "eeat_score": 0,
  "findings": [
    {
      "category": "eeat",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found",
      "fix": "Specific fix"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1", "Step 2"]
    }
  ],
  "raw_details": {
    "experience_score": 0,
    "expertise_score": 0,
    "authoritativeness_score": 0,
    "trustworthiness_score": 0,
    "word_count": 0,
    "has_author": false,
    "has_date": false,
    "has_contact": false
  }
}
```
```

- [ ] **Step 5: Create geo-schema.md**

Create `packages/geo-core/geo_core/agents/geo-schema.md`:

```markdown
# GEO Agent: Structured Data & Schema Analyst

Analyze JSON-LD structured data, critical for AI entity recognition and Knowledge Graph inclusion.

## Input
JSON payload with: url, html, meta_tags, business_type, pre_computed (wikipedia_found)

## Schema Score (0-100)

### 1. JSON-LD Presence (20 pts)
Search HTML for `<script type="application/ld+json">` tags:
- At least one valid JSON-LD block: +15
- JSON is syntactically valid: +5
- None found: 0 pts (HIGH severity)

### 2. Organization Schema (20 pts)
Look for @type "Organization" or "LocalBusiness" in JSON-LD:
- @type present: +8
- name property: +4
- url property: +3
- description property: +3
- logo property: +2

### 3. sameAs Links (20 pts)
The single most important property for AI entity recognition.
Look for sameAs arrays in any JSON-LD block:
- en.wikipedia.org or wikidata.org URL: +7
- linkedin.com URL: +4
- youtube.com URL: +4
- twitter.com or x.com URL: +3
- github.com URL (tech entities): +2

### 4. Content/Business Schema (20 pts)
Based on business_type:
- SaaS → SoftwareApplication or Product schema: +20
- LocalBusiness → LocalBusiness with address + telephone: +20
- Ecommerce → Product with offers/price: +20
- Publisher → Article or BlogPosting with author + datePublished: +20
- Agency/Generic → Organization with description: +15
If the right schema type for the business_type is present: full points.

### 5. Technical Quality (20 pts)
- Schema is in raw HTML (not injected by JavaScript): +10
- All @type values are recognized schema.org types: +5
- All URLs in schema are fully qualified (start with https://): +5

## Severity
- No JSON-LD at all: HIGH
- No Organization schema: HIGH
- No sameAs links: HIGH
- Schema present but wrong @type for business: MEDIUM

## Output — ONLY valid JSON:

```json
{
  "schema_score": 0,
  "findings": [
    {
      "category": "schema",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found",
      "fix": "Specific fix with example JSON-LD snippet"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1", "Step 2", "Step 3"]
    }
  ],
  "raw_details": {
    "schema_types_found": [],
    "has_organization": false,
    "has_sameas": false,
    "sameas_count": 0,
    "sameas_urls": [],
    "has_content_schema": false,
    "is_server_rendered": false
  }
}
```
```

- [ ] **Step 6: Verify agent files are loadable**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
agents_dir = Path('geo_core/agents')
for f in agents_dir.glob('*.md'):
    content = f.read_text()
    assert len(content) > 100, f'{f.name} too short'
    print(f'OK: {f.name} ({len(content)} chars)')
"
```

Expected: 5 lines like `OK: geo-ai-visibility.md (XXXX chars)`

- [ ] **Step 7: Commit**

```bash
git add packages/geo-core/geo_core/agents/
git commit -m "feat(geo-core): add 5 Claude agent markdown files"
```

---

## Task 6: engine.py — Phase 1 (Discovery) + Phase 2 (Parallel Analysis)

**Files:**
- Rewrite: `packages/geo-core/geo_core/engine.py`
- Test: `packages/geo-core/tests/test_engine.py`

- [ ] **Step 1: Write tests for Phase 1 and Phase 2**

Create `packages/geo-core/tests/test_engine.py`:

```python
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
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_TECHNICAL_RESPONSE = {
    "technical_score": 70,
    "findings": [],
    "recommendations": [],
    "raw_details": {"is_ssr": True},
}

MOCK_EEAT_RESPONSE = {
    "eeat_score": 55,
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_SCHEMA_RESPONSE = {
    "schema_score": 30,
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}

MOCK_PLATFORM_RESPONSE = {
    "platform_score": 50,
    "platform_breakdown": {
        "google_aio": 55, "chatgpt": 45, "perplexity": 50, "gemini": 40, "bing_copilot": 60
    },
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
```

- [ ] **Step 2: Run tests — verify they FAIL**

```bash
python -m pytest tests/test_engine.py -v
```

Expected: `ModuleNotFoundError` or import errors

- [ ] **Step 3: Write engine.py**

Rewrite `packages/geo-core/geo_core/engine.py`:

```python
import asyncio
import aiohttp
from dataclasses import asdict
from typing import Callable, Optional

from geo_core.models import GeoResult, Issue, Action
from geo_core.claude_runner import run_agent
from geo_core.scripts.fetch_page import fetch_page
from geo_core.scripts.technical_checker import check_technical
from geo_core.scripts.brand_checker import check_brand
from geo_core.scripts.business_type import detect_business_type


async def fetch_robots_txt(url: str, timeout: int = 10) -> Optional[str]:
    """Fetch /robots.txt from the domain. Returns content or None."""
    domain = url.replace("https://", "").replace("http://", "").split("/")[0]
    robots_url = f"https://{domain}/robots.txt"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    return await resp.text()
    except Exception:
        pass
    return None


def _build_issues(agent_responses: dict) -> list[Issue]:
    """Collect and deduplicate issues from all agent responses."""
    issues = []
    for agent_name, response in agent_responses.items():
        for f in response.get("findings", []):
            issues.append(Issue(
                category=f.get("category", agent_name),
                severity=f.get("severity", "LOW"),
                title=f.get("title", ""),
                description=f.get("description", ""),
                fix=f.get("fix", ""),
            ))

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    issues.sort(key=lambda i: severity_order.get(i.severity, 4))
    return issues


def _build_action_plan(agent_responses: dict, business_type: str) -> list[Action]:
    """Collect and sort recommendations from all agents."""
    actions = []
    for response in agent_responses.values():
        for r in response.get("recommendations", []):
            actions.append(Action(
                priority=r.get("priority", "low"),
                title=r.get("title", ""),
                impact=r.get("impact", ""),
                steps=r.get("steps", []),
            ))

    priority_order = {"high": 0, "medium": 1, "low": 2}
    actions.sort(key=lambda a: priority_order.get(a.priority, 3))
    return actions


class GeoEngine:
    """
    3-phase GEO audit orchestrator:
    Phase 1 - Discovery: fetch page, robots.txt, brand signals, detect business type
    Phase 2 - Analysis: run 5 Claude sub-agents in parallel
    Phase 3 - Aggregation: compute composite score, sort issues, build action plan
    """

    async def run(
        self,
        url: str,
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> GeoResult:
        def progress(step: str, status: str = "running") -> None:
            if on_progress:
                on_progress(step, status)

        # ── Phase 1: Discovery ──────────────────────────────────────────────
        progress("discovery")
        try:
            page_ctx, robots_txt, brand_data = await asyncio.gather(
                fetch_page(url),
                fetch_robots_txt(url),
                check_brand(url),
            )
        except Exception as exc:
            return GeoResult(url=url, error=str(exc))

        technical_data = check_technical(
            robots_txt=robots_txt,
            headers=page_ctx["headers"],
            html=page_ctx["html"],
            url=url,
        )
        business_type = detect_business_type(page_ctx["html"])
        progress("discovery", "complete")

        # Build context payload for Claude agents
        context = {
            **page_ctx,
            "business_type": business_type,
            "pre_computed": {
                **technical_data,
                **brand_data,
            },
        }

        # ── Phase 2: Parallel Analysis ──────────────────────────────────────
        progress("analysis")
        agent_names = [
            "geo-ai-visibility",
            "geo-platform-analysis",
            "geo-technical",
            "geo-content",
            "geo-schema",
        ]
        agent_results = await asyncio.gather(
            *[run_agent(name, context) for name in agent_names],
            return_exceptions=False,
        )
        agent_responses = dict(zip(agent_names, agent_results))
        progress("analysis", "complete")

        # ── Phase 3: Aggregation ────────────────────────────────────────────
        visibility = agent_responses["geo-ai-visibility"]
        platform = agent_responses["geo-platform-analysis"]
        technical = agent_responses["geo-technical"]
        content = agent_responses["geo-content"]
        schema = agent_responses["geo-schema"]

        result = GeoResult(
            url=url,
            business_type=business_type,
            citability_score=float(visibility.get("citability_score", 0)),
            brand_score=float(visibility.get("brand_score", 0)),
            eeat_score=float(content.get("eeat_score", 0)),
            technical_score=float(technical.get("technical_score", 0)),
            schema_score=float(schema.get("schema_score", 0)),
            platform_score=float(platform.get("platform_score", 0)),
            platform_breakdown=platform.get("platform_breakdown", {}),
            issues=_build_issues(agent_responses),
            action_plan=_build_action_plan(agent_responses, business_type),
            raw_findings=agent_responses,
        )
        result.compute_geo_score()

        progress("complete", "completed")
        return result
```

- [ ] **Step 4: Run tests — verify they PASS**

```bash
python -m pytest tests/test_engine.py -v
```

Expected: 3 tests PASS

- [ ] **Step 5: Update __init__.py exports**

Rewrite `packages/geo-core/geo_core/__init__.py`:

```python
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult, Issue, Action

__all__ = ["GeoEngine", "GeoResult", "Issue", "Action"]
```

- [ ] **Step 6: Run full test suite**

```bash
python -m pytest tests/ -v
```

Expected: All tests PASS (test_models, test_scripts, test_business_type, test_claude_runner, test_engine)

- [ ] **Step 7: Commit**

```bash
git add packages/geo-core/geo_core/engine.py packages/geo-core/geo_core/__init__.py
git add packages/geo-core/tests/test_engine.py
git commit -m "feat(geo-core): complete engine rewrite with 3-phase orchestrator"
```

---

## Task 7: DB migration + API model update

**Files:**
- Modify: `apps/api/app/models/audit.py`
- Create: new alembic migration file
- Modify: `apps/api/app/schemas/audit.py` (update score field names)

- [ ] **Step 1: Update audit model**

Rewrite the score fields section of `apps/api/app/models/audit.py` (keep all imports, __tablename__, user_id, project_id, url, status, results, error_message, completed_at, relationships unchanged):

```python
import enum
import uuid
from datetime import datetime

from sqlalchemy import String, Float, Text, Enum, DateTime, ForeignKey, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, UUIDType


class AuditStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class Audit(BaseModel):
    __tablename__ = "audits"
    __table_args__ = (
        Index("ix_audit_project_created", "project_id", "created_at"),
        Index("ix_audit_user_created", "user_id", "created_at"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("users.id"), nullable=False)
    project_id: Mapped[uuid.UUID] = mapped_column(UUIDType(), ForeignKey("projects.id"), nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    status: Mapped[AuditStatus] = mapped_column(Enum(AuditStatus), default=AuditStatus.pending, nullable=False)

    # Scores — 6-dimension GEO model
    geo_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    citability_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    brand_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    eeat_score: Mapped[float | None] = mapped_column(Float, nullable=True)          # was content_quality_score
    technical_score: Mapped[float | None] = mapped_column(Float, nullable=True)     # was crawler_score
    schema_score: Mapped[float | None] = mapped_column(Float, nullable=True)        # new
    platform_score: Mapped[float | None] = mapped_column(Float, nullable=True)      # new
    business_type: Mapped[str | None] = mapped_column(String(50), nullable=True)    # new
    platform_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # new

    results: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user = relationship("User", back_populates="audits")
    project = relationship("Project", back_populates="audits")
    details = relationship("AuditDetail", back_populates="audit", cascade="all, delete-orphan")
```

- [ ] **Step 2: Generate migration**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\apps\api"
.venv/Scripts/python -m alembic revision --autogenerate -m "add 6-dimension geo scores"
```

Expected: Creates new file in `alembic/versions/`

- [ ] **Step 3: Verify migration content**

Open the generated migration file and confirm it contains:
- ADD COLUMN `eeat_score`
- ADD COLUMN `technical_score` (renamed from crawler_score — Alembic may generate add+drop)
- ADD COLUMN `schema_score`
- ADD COLUMN `platform_score`
- ADD COLUMN `business_type`
- ADD COLUMN `platform_breakdown`

If Alembic generates DROP for `crawler_score` and `content_quality_score`, that is correct — those columns are replaced.

- [ ] **Step 4: Apply migration**

```bash
.venv/Scripts/python -m alembic upgrade head
```

Expected: Migration applies without errors

- [ ] **Step 5: Check schemas/audit.py for old field names and update**

Open `apps/api/app/schemas/audit.py`. Replace any references to `crawler_score` with `technical_score` and `content_quality_score` with `eeat_score`. Add new fields `schema_score`, `platform_score`, `business_type`, `platform_breakdown` as `Optional[float]` / `Optional[str]` / `Optional[dict]`.

- [ ] **Step 6: Verify API starts cleanly**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\apps\api"
.venv/Scripts/python -c "from app.main import app; print('OK')"
```

Expected: `OK`

- [ ] **Step 7: Commit**

```bash
git add apps/api/app/models/audit.py apps/api/app/schemas/ apps/api/alembic/versions/
git commit -m "feat(api): update audit model to 6-dimension geo scores"
```

---

## Task 8: Celery worker integration

**Files:**
- Modify: `workers/audit-worker/tasks/audit_task.py`
- Modify: `workers/audit-worker/requirements.txt`
- Modify: `workers/audit-worker/.env`

- [ ] **Step 1: Add anthropic and ANTHROPIC_API_KEY**

Add to `workers/audit-worker/requirements.txt`:
```
anthropic>=0.40.0
```

Add to `workers/audit-worker/.env`:
```
ANTHROPIC_API_KEY=sk-ant-YOUR_KEY_HERE
```

Get your Anthropic API key from console.anthropic.com → API Keys.

- [ ] **Step 2: Install anthropic in worker venv**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
.venv/Scripts/pip install anthropic>=0.40.0 -q
echo "Done"
```

Expected: `Done`

- [ ] **Step 3: Rewrite audit_task.py**

Replace full contents of `workers/audit-worker/tasks/audit_task.py`:

```python
import asyncio
import json
import os
import sys

import redis
from sqlalchemy import create_engine, text

# Add geo-core package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "packages", "geo-core"))

from celery_config import app
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult

DATABASE_URL = os.getenv("DATABASE_URL", "").replace("+asyncpg", "")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

redis_client = redis.Redis.from_url(REDIS_URL)


def publish_progress(audit_id: str, step: str, status: str) -> None:
    event = json.dumps({"step": step, "status": status})
    redis_client.publish(f"audit:{audit_id}", event)


@app.task(bind=True, name="tasks.run_audit")
def run_audit(self, audit_id: str, url: str, user_id: str, project_id: str):
    """Execute a GEO audit using the 6-dimension engine."""
    db_engine = create_engine(DATABASE_URL)

    with db_engine.connect() as conn:
        conn.execute(
            text("UPDATE audits SET status = 'running', updated_at = NOW() WHERE id = :id"),
            {"id": audit_id},
        )
        conn.commit()

    publish_progress(audit_id, "discovery", "running")

    def on_progress(step: str, status: str) -> None:
        publish_progress(audit_id, step, status)

    try:
        geo_engine = GeoEngine()
        result: GeoResult = asyncio.run(geo_engine.run(url, on_progress=on_progress))

        if result.error:
            with db_engine.connect() as conn:
                conn.execute(
                    text("""UPDATE audits SET status = 'failed', error_message = :error,
                             updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
                    {"id": audit_id, "error": result.error},
                )
                conn.commit()
            publish_progress(audit_id, "complete", "failed")
            return {"status": "failed", "error": result.error}

        # Serialize full result to JSON
        import dataclasses
        results_json = json.dumps(dataclasses.asdict(result), default=str)

        with db_engine.connect() as conn:
            conn.execute(
                text("""UPDATE audits SET
                         status = 'completed',
                         geo_score = :geo_score,
                         citability_score = :citability_score,
                         brand_score = :brand_score,
                         eeat_score = :eeat_score,
                         technical_score = :technical_score,
                         schema_score = :schema_score,
                         platform_score = :platform_score,
                         business_type = :business_type,
                         platform_breakdown = :platform_breakdown,
                         results = :results,
                         updated_at = NOW(),
                         completed_at = NOW()
                     WHERE id = :id"""),
                {
                    "id": audit_id,
                    "geo_score": result.geo_score,
                    "citability_score": result.citability_score,
                    "brand_score": result.brand_score,
                    "eeat_score": result.eeat_score,
                    "technical_score": result.technical_score,
                    "schema_score": result.schema_score,
                    "platform_score": result.platform_score,
                    "business_type": result.business_type,
                    "platform_breakdown": json.dumps(result.platform_breakdown),
                    "results": results_json,
                },
            )
            conn.commit()

        publish_progress(audit_id, "complete", "completed")
        return {"status": "completed", "geo_score": result.geo_score}

    except Exception as exc:
        with db_engine.connect() as conn:
            conn.execute(
                text("""UPDATE audits SET status = 'failed', error_message = :error,
                         updated_at = NOW(), completed_at = NOW() WHERE id = :id"""),
                {"id": audit_id, "error": str(exc)},
            )
            conn.commit()
        publish_progress(audit_id, "complete", "failed")
        raise
```

- [ ] **Step 4: Verify geo-core is importable from worker directory**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
.venv/Scripts/python -c "
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath('.')), 'packages', 'geo-core'))
from geo_core.engine import GeoEngine
from geo_core.models import GeoResult
print('Import OK')
"
```

Expected: `Import OK`

- [ ] **Step 5: Test worker task imports**

```bash
.venv/Scripts/python -c "from tasks.audit_task import run_audit; print('Task import OK')"
```

Expected: `Task import OK`

- [ ] **Step 6: Commit**

```bash
git add workers/audit-worker/tasks/audit_task.py workers/audit-worker/requirements.txt
git commit -m "feat(worker): integrate 6-dimension GeoEngine, map new score fields to DB"
```

---

## Task 9: End-to-end smoke test + API key setup

**Files:**
- Modify: `workers/audit-worker/.env` (add real ANTHROPIC_API_KEY)

- [ ] **Step 1: Add real Anthropic API key to worker .env**

Get API key from console.anthropic.com → API Keys → Create Key.

Edit `workers/audit-worker/.env`:
```
DATABASE_URL=postgresql://geoseo:geoseo_dev@localhost:5432/geoseo
REDIS_URL=redis://localhost:6379/0
ANTHROPIC_API_KEY=sk-ant-api03-XXXXX   ← replace with real key
```

- [ ] **Step 2: Restart Celery worker**

Stop any running Celery process, then:

```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
.venv/Scripts/python -m celery -A celery_config worker --loglevel=info --pool=solo
```

Expected startup output includes:
```
[tasks]
  . tasks.run_audit
  . tasks.cleanup_stale_audits
celery@... ready.
```

- [ ] **Step 3: Submit a test audit via the API**

In a second terminal:
```bash
# Get a fresh Clerk token from browser DevTools first (window.Clerk.session.getToken())
TOKEN="eyJ..."

curl -s -X POST http://localhost:8002/api/v1/projects \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name": "Test", "domain": "thepact.bg"}' | python -m json.tool
```

Then create an audit:
```bash
PROJECT_ID="<id from above response>"
curl -s -X POST http://localhost:8002/api/v1/projects/$PROJECT_ID/audits \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://thepact.bg"}' | python -m json.tool
```

- [ ] **Step 4: Watch Celery logs for progress**

In the Celery terminal, you should see:
```
Task tasks.run_audit[...] received
INFO - discovery running
INFO - analysis running
INFO - geo-ai-visibility complete
...
INFO - complete completed
Task tasks.run_audit[...] succeeded
```

- [ ] **Step 5: Verify results in DB**

```bash
docker exec geo-seo-platform-postgres-1 psql -U geoseo -d geoseo \
  -c "SELECT geo_score, citability_score, eeat_score, technical_score, schema_score, platform_score, business_type FROM audits ORDER BY created_at DESC LIMIT 1;"
```

Expected: Row with non-zero scores and a business_type value.

- [ ] **Step 6: Final commit**

```bash
git add workers/audit-worker/.env
git add packages/geo-core/
git commit -m "feat: complete geo-core rewrite with 6-dimension Claude agent scoring"
```
