# Better Analyses Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade the 5 Claude sub-agents to produce specific, explainable, business-type-aware audit results with industry benchmarks, using Sonnet at temperature=0.

**Architecture:** Static benchmark data is injected into agent context by the engine; all 5 agent prompts are rewritten to output score_breakdown sub-scores with explanatory notes and benchmark_context comparisons; model is upgraded from Haiku to Sonnet with temperature=0 for consistency.

**Tech Stack:** Python (geo-core), claude-sonnet-4-6, FastAPI + SQLAlchemy, Next.js (React)

---

## File Map

| File | Change |
|------|--------|
| `packages/geo-core/geo_core/benchmarks.py` | CREATE — static benchmark dict |
| `packages/geo-core/geo_core/models.py` | MODIFY — add score_breakdown + benchmark_context fields |
| `packages/geo-core/geo_core/claude_runner.py` | MODIFY — Sonnet model + temperature=0 |
| `packages/geo-core/geo_core/engine.py` | MODIFY — inject benchmarks, aggregate new fields |
| `packages/geo-core/geo_core/agents/geo-ai-visibility.md` | REWRITE |
| `packages/geo-core/geo_core/agents/geo-content.md` | REWRITE |
| `packages/geo-core/geo_core/agents/geo-technical.md` | REWRITE |
| `packages/geo-core/geo_core/agents/geo-schema.md` | REWRITE |
| `packages/geo-core/geo_core/agents/geo-platform-analysis.md` | REWRITE |
| `apps/api/app/models/audit.py` | MODIFY — add 2 JSON columns |
| `apps/api/app/schemas/audit.py` | MODIFY — expose new fields |
| `apps/api/alembic/versions/<new>.py` | CREATE — migration |
| `workers/audit-worker/tasks/audit_task.py` | MODIFY — store new fields |
| `apps/web/components/dashboard/score-breakdown.tsx` | CREATE — collapsible sub-score display |
| `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx` | MODIFY — add breakdown under each score card |
| `packages/geo-core/tests/test_benchmarks.py` | CREATE |
| `packages/geo-core/tests/test_engine.py` | MODIFY — update mocks for new fields |

---

### Task 1: benchmarks.py + models.py

**Files:**
- Create: `packages/geo-core/geo_core/benchmarks.py`
- Modify: `packages/geo-core/geo_core/models.py`
- Create: `packages/geo-core/tests/test_benchmarks.py`

- [ ] **Step 1: Write the failing tests**

```python
# packages/geo-core/tests/test_benchmarks.py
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
```

- [ ] **Step 2: Run tests — verify they fail**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_benchmarks.py -v
```
Expected: 4 failures — `ModuleNotFoundError` or `AttributeError`.

- [ ] **Step 3: Create benchmarks.py**

```python
# packages/geo-core/geo_core/benchmarks.py
BENCHMARKS: dict[str, dict[str, dict]] = {
    "SaaS": {
        "citability": {"avg": 58, "good": 72, "label": "средното за SaaS"},
        "brand":       {"avg": 35, "good": 60, "label": "средното за SaaS"},
        "eeat":        {"avg": 62, "good": 78, "label": "средното за SaaS"},
        "technical":   {"avg": 55, "good": 75, "label": "средното за SaaS"},
        "schema":      {"avg": 40, "good": 65, "label": "средното за SaaS"},
        "platform":    {"avg": 52, "good": 70, "label": "средното за SaaS"},
    },
    "LocalBusiness": {
        "citability": {"avg": 42, "good": 60, "label": "средното за LocalBusiness"},
        "brand":       {"avg": 31, "good": 55, "label": "средното за LocalBusiness"},
        "eeat":        {"avg": 55, "good": 72, "label": "средното за LocalBusiness"},
        "technical":   {"avg": 48, "good": 68, "label": "средното за LocalBusiness"},
        "schema":      {"avg": 35, "good": 58, "label": "средното за LocalBusiness"},
        "platform":    {"avg": 45, "good": 65, "label": "средното за LocalBusiness"},
    },
    "Ecommerce": {
        "citability": {"avg": 50, "good": 68, "label": "средното за Ecommerce"},
        "brand":       {"avg": 38, "good": 62, "label": "средното за Ecommerce"},
        "eeat":        {"avg": 58, "good": 74, "label": "средното за Ecommerce"},
        "technical":   {"avg": 60, "good": 78, "label": "средното за Ecommerce"},
        "schema":      {"avg": 55, "good": 75, "label": "средното за Ecommerce"},
        "platform":    {"avg": 50, "good": 68, "label": "средното за Ecommerce"},
    },
    "Publisher": {
        "citability": {"avg": 68, "good": 82, "label": "средното за Publisher"},
        "brand":       {"avg": 42, "good": 65, "label": "средното за Publisher"},
        "eeat":        {"avg": 70, "good": 85, "label": "средното за Publisher"},
        "technical":   {"avg": 52, "good": 70, "label": "средното за Publisher"},
        "schema":      {"avg": 38, "good": 60, "label": "средното за Publisher"},
        "platform":    {"avg": 60, "good": 76, "label": "средното за Publisher"},
    },
    "Agency": {
        "citability": {"avg": 52, "good": 68, "label": "средното за Agency"},
        "brand":       {"avg": 40, "good": 62, "label": "средното за Agency"},
        "eeat":        {"avg": 60, "good": 76, "label": "средното за Agency"},
        "technical":   {"avg": 55, "good": 72, "label": "средното за Agency"},
        "schema":      {"avg": 38, "good": 60, "label": "средното за Agency"},
        "platform":    {"avg": 48, "good": 66, "label": "средното за Agency"},
    },
    "Generic": {
        "citability": {"avg": 48, "good": 65, "label": "средното"},
        "brand":       {"avg": 33, "good": 58, "label": "средното"},
        "eeat":        {"avg": 55, "good": 72, "label": "средното"},
        "technical":   {"avg": 50, "good": 68, "label": "средното"},
        "schema":      {"avg": 35, "good": 58, "label": "средното"},
        "platform":    {"avg": 48, "good": 65, "label": "средното"},
    },
}


def get_benchmarks(business_type: str) -> dict:
    """Return benchmark averages for a given business type. Falls back to Generic."""
    return BENCHMARKS.get(business_type, BENCHMARKS["Generic"])
```

- [ ] **Step 4: Update models.py — add score_breakdown and benchmark_context fields**

Add two fields to `GeoResult` after `raw_findings`:

```python
# packages/geo-core/geo_core/models.py  (full file)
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
    score_breakdown: dict[str, Any] = field(default_factory=dict)
    benchmark_context: dict[str, Any] = field(default_factory=dict)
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
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_benchmarks.py -v
```
Expected: 4 PASSED.

- [ ] **Step 6: Commit**

```bash
git add packages/geo-core/geo_core/benchmarks.py packages/geo-core/geo_core/models.py packages/geo-core/tests/test_benchmarks.py
git commit -m "feat(geo-core): add benchmark data and score_breakdown fields to GeoResult"
```

---

### Task 2: Upgrade claude_runner.py to Sonnet + temperature=0

**Files:**
- Modify: `packages/geo-core/geo_core/claude_runner.py`

- [ ] **Step 1: Update MODEL constant and add temperature=0**

Change line 9 and the `client.messages.create()` call:

```python
# packages/geo-core/geo_core/claude_runner.py  (full file)
import asyncio
import json
import re
from pathlib import Path

import anthropic

AGENTS_DIR = Path(__file__).parent / "agents"
MODEL = "claude-sonnet-4-6"


def _extract_json(text: str) -> dict:
    """Extract JSON from Claude response, handling markdown code blocks."""
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Greedy inner group — captures the full (possibly nested) JSON object inside the code fence
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Fallback: find the last '}' and scan backwards for the matching opening '{'
    last_close = text.rfind("}")
    if last_close != -1:
        first_open = text.find("{")
        if first_open != -1 and first_open < last_close:
            try:
                return json.loads(text[first_open : last_close + 1])
            except json.JSONDecodeError:
                pass

    raise ValueError(f"No JSON found in response: {text[:200]}")


async def run_agent(agent_name: str, context: dict, timeout: float = 60.0) -> dict:
    """
    Load agent markdown file and call Claude API with context payload.
    Returns parsed JSON dict from Claude's response.
    On timeout or error, returns a zero-score dict with error details.
    """
    agent_file = AGENTS_DIR / f"{agent_name}.md"
    system_prompt = agent_file.read_text(encoding="utf-8")

    # Strip raw HTML — agents only need clean text, meta, headers, and pre_computed signals.
    agent_context = {k: v for k, v in context.items() if k != "html"}
    # Cap text_content to 8k chars to keep prompts manageable
    if "text_content" in agent_context:
        agent_context["text_content"] = agent_context["text_content"][:8000]

    client = anthropic.AsyncAnthropic()

    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            message = await asyncio.wait_for(
                client.messages.create(
                    model=MODEL,
                    max_tokens=4096,
                    temperature=0,
                    system=system_prompt,
                    messages=[
                        {
                            "role": "user",
                            "content": json.dumps(agent_context, ensure_ascii=False, default=str),
                        }
                    ],
                ),
                timeout=timeout,
            )
            response_text = message.content[0].text
            return _extract_json(response_text)
        except Exception as exc:
            last_exc = exc
            if "429" in str(exc) or "rate_limit" in str(exc).lower():
                wait = 65  # wait for rate limit window to fully reset
                await asyncio.sleep(wait)
                continue
            break  # non-rate-limit error, don't retry

    exc = last_exc

    if isinstance(exc, asyncio.TimeoutError):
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

Note: timeout increased from 45s to 60s — Sonnet is slightly slower than Haiku.

- [ ] **Step 2: Verify the change**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "from geo_core.claude_runner import MODEL; print(MODEL)"
```
Expected: `claude-sonnet-4-6`

- [ ] **Step 3: Run existing tests**

```bash
python -m pytest tests/ -v --ignore=tests/test_engine.py -x
```
Expected: all tests pass (claude_runner tests mock the API so model name doesn't matter).

- [ ] **Step 4: Commit**

```bash
git add packages/geo-core/geo_core/claude_runner.py
git commit -m "feat(geo-core): upgrade agents to claude-sonnet-4-6 with temperature=0"
```

---

### Task 3: engine.py — inject benchmarks + aggregate score_breakdown

**Files:**
- Modify: `packages/geo-core/geo_core/engine.py`
- Modify: `packages/geo-core/tests/test_engine.py`

- [ ] **Step 1: Update test mocks to include score_breakdown and benchmark_context**

In `test_engine.py`, update `MOCK_AGENT_RESPONSE` and add new mock responses. Add a new test for score_breakdown propagation. Replace the top of the file (constants section) with:

```python
# packages/geo-core/tests/test_engine.py  (replace constants block, lines 22-59)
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
        "google_aio": 55, "chatgpt": 45, "perplexity": 50, "gemini": 40, "bing_copilot": 60
    },
    "score_breakdown": {"chatgpt_readiness": {"score": 9, "max": 20, "note": "no Wikipedia"}},
    "benchmark_context": {"platform": "50 — average"},
    "findings": [],
    "recommendations": [],
    "raw_details": {},
}
```

Add a new test at the bottom of `test_engine.py`:

```python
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
```

- [ ] **Step 2: Run the new test — verify it fails**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_engine.py::test_engine_propagates_score_breakdown -v
```
Expected: FAIL — `AssertionError` because engine doesn't yet aggregate score_breakdown.

- [ ] **Step 3: Update engine.py**

```python
# packages/geo-core/geo_core/engine.py  (full file)
import asyncio
import aiohttp
from urllib.parse import urlparse
from typing import Callable, Optional

from geo_core.models import GeoResult, Issue, Action
from geo_core.claude_runner import run_agent
from geo_core.benchmarks import get_benchmarks
from geo_core.scripts.fetch_page import fetch_page
from geo_core.scripts.technical_checker import check_technical
from geo_core.scripts.brand_checker import check_brand
from geo_core.scripts.business_type import detect_business_type

_EMPTY_BRAND: dict = {"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}}


async def fetch_robots_txt(url: str, timeout: int = 10) -> Optional[str]:
    """Fetch /robots.txt from the domain. Returns content or None."""
    parsed = urlparse(url)
    domain = parsed.netloc or parsed.path.split("/")[0]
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


def _safe_score(value, default: float = 0.0) -> float:
    """Coerce agent score to float, returning default on failure."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _build_issues(agent_responses: dict) -> list[Issue]:
    """Collect and sort issues from all agent responses."""
    issues = []
    for agent_name, response in agent_responses.items():
        if isinstance(response, Exception):
            continue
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


def _build_action_plan(agent_responses: dict) -> list[Action]:
    """Collect and sort recommendations from all agents."""
    actions = []
    for response in agent_responses.values():
        if isinstance(response, Exception):
            continue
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
    Phase 1 - Discovery: fetch page (fatal), robots.txt + brand signals (recoverable)
    Phase 2 - Analysis: run 5 Claude sub-agents in parallel; individual failures score 0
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
            page_ctx = await fetch_page(url)
        except Exception as exc:
            return GeoResult(url=url, error=str(exc))

        robots_txt, brand_data = await asyncio.gather(
            fetch_robots_txt(url),
            check_brand(url),
            return_exceptions=True,
        )
        if isinstance(robots_txt, Exception):
            robots_txt = None
        if isinstance(brand_data, Exception):
            brand_data = _EMPTY_BRAND

        technical_data = check_technical(
            robots_txt=robots_txt,
            headers=page_ctx["headers"],
            html=page_ctx["html"],
            url=url,
        )
        business_type = detect_business_type(page_ctx["html"])
        benchmarks = get_benchmarks(business_type)
        progress("discovery", "complete")

        # Build context payload for Claude agents
        context = {
            **page_ctx,
            "business_type": business_type,
            "benchmarks": benchmarks,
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

        async def run_agent_staggered(name: str, delay: float) -> dict:
            await asyncio.sleep(delay)
            return await run_agent(name, context)

        agent_results = await asyncio.gather(
            *[run_agent_staggered(name, i * 3) for i, name in enumerate(agent_names)],
            return_exceptions=True,
        )
        agent_responses = dict(zip(agent_names, agent_results))
        progress("analysis", "complete")

        # ── Phase 3: Aggregation ────────────────────────────────────────────
        def get(name: str) -> dict:
            r = agent_responses[name]
            return r if not isinstance(r, Exception) else {}

        visibility = get("geo-ai-visibility")
        platform = get("geo-platform-analysis")
        technical = get("geo-technical")
        content = get("geo-content")
        schema = get("geo-schema")

        result = GeoResult(
            url=url,
            business_type=business_type,
            citability_score=_safe_score(visibility.get("citability_score")),
            brand_score=_safe_score(visibility.get("brand_score")),
            eeat_score=_safe_score(content.get("eeat_score")),
            technical_score=_safe_score(technical.get("technical_score")),
            schema_score=_safe_score(schema.get("schema_score")),
            platform_score=_safe_score(platform.get("platform_score")),
            platform_breakdown=platform.get("platform_breakdown", {}),
            issues=_build_issues(agent_responses),
            action_plan=_build_action_plan(agent_responses),
            raw_findings=agent_responses,
            score_breakdown={
                "citability": visibility.get("score_breakdown", {}).get("citability", {}),
                "brand":      visibility.get("score_breakdown", {}).get("brand", {}),
                "eeat":       content.get("score_breakdown", {}),
                "technical":  technical.get("score_breakdown", {}),
                "schema":     schema.get("score_breakdown", {}),
                "platform":   platform.get("score_breakdown", {}),
            },
            benchmark_context={
                **visibility.get("benchmark_context", {}),
                "eeat":      content.get("benchmark_context", {}).get("eeat", ""),
                "technical": technical.get("benchmark_context", {}).get("technical", ""),
                "schema":    schema.get("benchmark_context", {}).get("schema", ""),
                "platform":  platform.get("benchmark_context", {}).get("platform", ""),
            },
        )
        result.compute_geo_score()

        progress("complete", "completed")
        return result
```

- [ ] **Step 4: Run all engine tests**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -m pytest tests/test_engine.py -v
```
Expected: all 5 tests PASS (including new `test_engine_propagates_score_breakdown`).

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/engine.py packages/geo-core/tests/test_engine.py
git commit -m "feat(geo-core): inject benchmarks into agent context, aggregate score_breakdown"
```

---

### Task 4: Rewrite geo-ai-visibility.md

**Files:**
- Modify: `packages/geo-core/geo_core/agents/geo-ai-visibility.md`

- [ ] **Step 1: Replace the entire file**

```markdown
# GEO Agent: AI Visibility & Citability Analyst

You are a Generative Engine Optimization (GEO) expert. Analyze how well a webpage's content can be cited by AI systems (ChatGPT, Perplexity, Claude, Google AI Overviews).

## Input
JSON payload with:
- `url`, `text_content`, `meta_tags`, `business_type`
- `pre_computed.wikipedia_found`, `pre_computed.reddit_mentions`, `pre_computed.youtube_channel`, `pre_computed.llms_txt`
- `benchmarks`: dict with `citability` and `brand` keys, each containing `avg`, `good`, `label`

## Citability Score (0-100)

Extract ALL text blocks from `text_content` at least 40 words long. Evaluate each on 5 dimensions:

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

If fewer than 3 qualifying blocks exist: `citability_score` = 20 or less.

**Business-type adjustments to citability:**
- `Ecommerce`: Measure product description specificity (materials, dimensions, use cases, comparisons). A 150-word product description with 3+ specific attributes scores full Answer Block Quality (30 pts).
- `SaaS`: Deduct 10 pts from final citability_score if the product/service is NOT explained in ≤3 sentences without jargon within the first 300 chars of text_content.
- `LocalBusiness`: Apply lenient Statistical Density scoring — local service descriptions rarely have statistics. Minimum citability_score for a complete, well-described local service: 15.

## Brand Authority Score (0-100)

**Standard scoring from `pre_computed`:**
- `wikipedia_found` true: +35
- `youtube_channel` true: +25
- `reddit_mentions` ≥ 10: +25; 3-9: +15; 1-2: +8; 0: 0
- `llms_txt.found` true AND content ≥ 200 chars: +15; found but minimal: +8

**Business-type adjustments to brand:**
- `LocalBusiness`: Wikipedia is not expected. Redistribute: `llms_txt.found` true → +20 (instead of +15), `reddit_mentions ≥ 5` → +15 additional. Maximum still 100.
- Other types: use standard scoring.

Cap at 100. This is `brand_score`.

## Findings Severity
- citability_score < 30 OR brand_score < 20: CRITICAL
- citability_score 30-49 OR brand_score 20-39: HIGH
- Individual sub-dimension below 50%: MEDIUM
- Minor improvements: LOW

## Recommendations — MANDATORY page-specific rule
Every recommendation MUST reference actual content from `text_content` or `url`.
- FORBIDDEN: "Add more statistics to your content"
- REQUIRED: "Your opening paragraph ('Помагаме на бизнеси да...') contains no numerical data — add 2-3 specific figures such as years in business, number of clients, or measurable results"

## Benchmark Context
Using `benchmarks.citability` and `benchmarks.brand` from input, generate one sentence per score:
- score < avg: "[score] — под [label] (avg: [avg])"
- avg ≤ score < good: "[score] — на нивото на [label] (avg: [avg])"
- score ≥ good: "[score] — над [label] (avg: [avg], добро: [good])"
Write in Bulgarian.

## Output — ONLY valid JSON, no text before or after:

```json
{
  "citability_score": 0,
  "brand_score": 0,
  "score_breakdown": {
    "citability": {
      "answer_block_quality": {"score": 0, "max": 30, "note": "..."},
      "self_containment": {"score": 0, "max": 25, "note": "..."},
      "structural_clarity": {"score": 0, "max": 20, "note": "..."},
      "statistical_density": {"score": 0, "max": 15, "note": "..."},
      "originality": {"score": 0, "max": 10, "note": "..."}
    },
    "brand": {
      "wikipedia": {"score": 0, "max": 35, "note": "..."},
      "youtube": {"score": 0, "max": 25, "note": "..."},
      "reddit": {"score": 0, "max": 25, "note": "..."},
      "llms_txt": {"score": 0, "max": 15, "note": "..."}
    }
  },
  "benchmark_context": {
    "citability": "...",
    "brand": "..."
  },
  "findings": [
    {
      "category": "citability",
      "severity": "HIGH",
      "title": "Short specific title",
      "description": "What was found and why it matters for AI citation",
      "fix": "Specific actionable step referencing actual page content"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action title",
      "impact": "Expected improvement if implemented",
      "steps": ["Step 1 with specific details", "Step 2 with specific details"]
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

- [ ] **Step 2: Verify the file was saved correctly**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
content = (Path('geo_core/agents/geo-ai-visibility.md')).read_text(encoding='utf-8')
assert 'benchmarks' in content, 'benchmarks not in prompt'
assert 'score_breakdown' in content, 'score_breakdown not in prompt'
assert 'benchmark_context' in content, 'benchmark_context not in prompt'
assert 'MANDATORY' in content, 'page-specific rule missing'
print('OK')
"
```
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add packages/geo-core/geo_core/agents/geo-ai-visibility.md
git commit -m "feat(agents): rewrite geo-ai-visibility with score_breakdown, benchmarks, business-type rules"
```

---

### Task 5: Rewrite geo-content.md

**Files:**
- Modify: `packages/geo-core/geo_core/agents/geo-content.md`

- [ ] **Step 1: Replace the entire file**

```markdown
# GEO Agent: Content Quality & E-E-A-T Analyst

Analyze content using Google's E-E-A-T framework (Experience, Expertise, Authoritativeness, Trustworthiness), now essential for AI search visibility.

## Input
JSON payload with: `url`, `text_content`, `meta_tags`, `business_type`, `benchmarks`
(`benchmarks.eeat` contains `avg`, `good`, `label`)

## E-E-A-T Score (0-100)

Score each of 4 dimensions 0-25, then sum.

### 1. Experience (25 pts)
First-hand knowledge evidence:
- Specific named examples, case studies, real scenarios in text: +10
- First-person perspective with concrete details ("We tested...", "In our experience..."): +8
- Original data, screenshots, or documented processes (descriptive img alt tags, figures): +7

**business_type adjustments:**
- `LocalBusiness`: Score +8 for named staff, physical premises references, or "since [year]" mentions — these are first-hand local experience signals.
- `SaaS`: Score +8 for live product demo descriptions, specific user workflows, or version-specific features.

### 2. Expertise (25 pts)
Deep subject knowledge:
- Author credentials visible (bio, title, qualifications in HTML): +10
- Technical/domain-specific terminology used correctly throughout text: +8
- Comprehensive coverage (text_content > 1000 words AND covers multiple sub-topics): +7

**business_type adjustments:**
- `Publisher`: Author credentials are critical. If no byline found in HTML, score max 5/25 and add HIGH finding.
- `SaaS`: Technical depth in product description counts as expertise — specific API mentions, integration descriptions, security certifications: +8.
- `LocalBusiness`: Industry certifications, trade body memberships, or licensed professional mentions count as credentials: +10.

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

**business_type adjustments:**
- `Ecommerce`: Return policy and customer review links count as trust signals (+5 combined if both present).
- `LocalBusiness`: Physical address and phone number together score full contact points (+6); missing either halves the contact score.

## Severity
- eeat_score < 30: CRITICAL
- Any single dimension < 10/25: HIGH
- eeat_score 30-49: HIGH
- Two or more dimensions < 15/25: HIGH
- Single dimension 10-15/25: MEDIUM

## Recommendations — MANDATORY page-specific rule
Every recommendation MUST reference actual content from `text_content`.
- FORBIDDEN: "Add author credentials to improve E-E-A-T"
- REQUIRED: "Your about page mentions the company but no individual author or credentials are visible on this page — add a byline ('Written by [Name], [Title]') near the top of the content"

## Benchmark Context
Using `benchmarks.eeat` from input:
- score < avg: "[score] — под [label] (avg: [avg])"
- avg ≤ score < good: "[score] — на нивото на [label] (avg: [avg])"
- score ≥ good: "[score] — над [label] (avg: [avg], добро: [good])"
Write in Bulgarian.

## Output — ONLY valid JSON, no text before or after:

```json
{
  "eeat_score": 0,
  "score_breakdown": {
    "experience": {"score": 0, "max": 25, "note": "..."},
    "expertise": {"score": 0, "max": 25, "note": "..."},
    "authoritativeness": {"score": 0, "max": 25, "note": "..."},
    "trustworthiness": {"score": 0, "max": 25, "note": "..."}
  },
  "benchmark_context": {
    "eeat": "..."
  },
  "findings": [
    {
      "category": "eeat",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found, referencing specific page content",
      "fix": "Specific fix with reference to actual page content"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1 with specific details", "Step 2 with specific details"]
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

- [ ] **Step 2: Verify**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
c = Path('geo_core/agents/geo-content.md').read_text(encoding='utf-8')
assert 'benchmarks' in c and 'score_breakdown' in c and 'MANDATORY' in c
print('OK')
"
```

- [ ] **Step 3: Commit**

```bash
git add packages/geo-core/geo_core/agents/geo-content.md
git commit -m "feat(agents): rewrite geo-content with score_breakdown, benchmarks, business-type rules"
```

---

### Task 6: Rewrite geo-technical.md

**Files:**
- Modify: `packages/geo-core/geo_core/agents/geo-technical.md`

- [ ] **Step 1: Replace the entire file**

```markdown
# GEO Agent: Technical GEO Analyst

You analyze technical factors affecting AI crawler access. AI crawlers CANNOT execute JavaScript — main content must be in raw HTML.

## Input
JSON payload with: `url`, `meta_tags`, `business_type`, `benchmarks`, `pre_computed` (ai_crawlers_allowed, security_headers, is_ssr, has_sitemap, has_cache_headers)

Note: `html` is not provided to save tokens. Use `meta_tags` and `pre_computed` signals only.

(`benchmarks.technical` contains `avg`, `good`, `label`)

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
- robots.txt present (infer from ai_crawlers_allowed having values): +5
- No universal Disallow for all bots: +5

### 5. Meta & Page Quality (20 pts)
From `meta_tags`:
- title exists and length 30-65 chars: +8
- description exists and length 120-160 chars: +7
- canonical tag present (check for `canonical` in meta_tags keys): +5

## Severity
- is_ssr false: CRITICAL
- All Tier 1 crawlers blocked: CRITICAL
- No sitemap: HIGH
- Missing meta description: HIGH
- Missing security headers: MEDIUM

## Recommendations — MANDATORY page-specific rule
Every recommendation MUST reference actual pre_computed values or meta_tags.
- FORBIDDEN: "Add a sitemap to improve crawlability"
- REQUIRED: "No sitemap was detected at /sitemap.xml — add one covering all pages. Your current robots.txt [does/does not] reference it."

## Benchmark Context
Using `benchmarks.technical` from input:
- score < avg: "[score] — под [label] (avg: [avg])"
- avg ≤ score < good: "[score] — на нивото на [label] (avg: [avg])"
- score ≥ good: "[score] — над [label] (avg: [avg], добро: [good])"
Write in Bulgarian.

## Output — ONLY valid JSON, no text before or after:

```json
{
  "technical_score": 0,
  "score_breakdown": {
    "ai_crawler_access": {"score": 0, "max": 25, "note": "..."},
    "server_side_rendering": {"score": 0, "max": 20, "note": "..."},
    "security_https": {"score": 0, "max": 15, "note": "..."},
    "crawlability": {"score": 0, "max": 20, "note": "..."},
    "meta_page_quality": {"score": 0, "max": 20, "note": "..."}
  },
  "benchmark_context": {
    "technical": "..."
  },
  "findings": [
    {
      "category": "technical",
      "severity": "CRITICAL",
      "title": "Short title",
      "description": "What was found with specific pre_computed values",
      "fix": "Specific fix referencing detected values"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1 with specific details", "Step 2 with specific details"]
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

- [ ] **Step 2: Verify**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
c = Path('geo_core/agents/geo-technical.md').read_text(encoding='utf-8')
assert 'score_breakdown' in c and 'benchmark_context' in c and 'MANDATORY' in c
print('OK')
"
```

- [ ] **Step 3: Commit**

```bash
git add packages/geo-core/geo_core/agents/geo-technical.md
git commit -m "feat(agents): rewrite geo-technical with score_breakdown and benchmarks"
```

---

### Task 7: Rewrite geo-schema.md

**Files:**
- Modify: `packages/geo-core/geo_core/agents/geo-schema.md`

- [ ] **Step 1: Replace the entire file**

```markdown
# GEO Agent: Structured Data & Schema Analyst

Analyze JSON-LD structured data, critical for AI entity recognition and Knowledge Graph inclusion.

## Input
JSON payload with: `url`, `html`, `meta_tags`, `business_type`, `benchmarks`, `pre_computed` (wikipedia_found)

(`benchmarks.schema` contains `avg`, `good`, `label`)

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
Based on business_type — recommend and score the CORRECT schema type:
- `SaaS` → SoftwareApplication or Product schema: +20
- `LocalBusiness` → LocalBusiness with address + telephone: +20
- `Ecommerce` → Product with offers/price: +20
- `Publisher` → Article or BlogPosting with author + datePublished: +20
- `Agency` / `Generic` → Organization with description: +15
If the right schema type for the business_type is present: full points. If wrong type: 5 pts.

### 5. Technical Quality (20 pts)
- Schema is in raw HTML (not injected by JavaScript): +10
- All @type values are recognized schema.org types: +5
- All URLs in schema are fully qualified (start with https://): +5

## Severity
- No JSON-LD at all: HIGH
- No Organization schema: HIGH
- No sameAs links: HIGH
- Schema present but wrong @type for business: MEDIUM

## Recommendations — MANDATORY page-specific rule
Every recommendation MUST include an actual JSON-LD code snippet that the user can copy-paste, using the real domain from `url` and actual page details from `text_content` where available.
- FORBIDDEN: "Add LocalBusiness schema markup"
- REQUIRED: "Add this JSON-LD to your homepage <head>: { \"@context\": \"https://schema.org\", \"@type\": \"LocalBusiness\", \"name\": \"[extracted name]\", \"url\": \"[url]\", \"telephone\": \"[if visible in content]\", \"address\": {...} }"

## Benchmark Context
Using `benchmarks.schema` from input:
- score < avg: "[score] — под [label] (avg: [avg])"
- avg ≤ score < good: "[score] — на нивото на [label] (avg: [avg])"
- score ≥ good: "[score] — над [label] (avg: [avg], добро: [good])"
Write in Bulgarian.

## Output — ONLY valid JSON, no text before or after:

```json
{
  "schema_score": 0,
  "score_breakdown": {
    "schema_presence": {"score": 0, "max": 20, "note": "..."},
    "organization_schema": {"score": 0, "max": 20, "note": "..."},
    "sameas_links": {"score": 0, "max": 20, "note": "..."},
    "content_business_schema": {"score": 0, "max": 20, "note": "..."},
    "technical_quality": {"score": 0, "max": 20, "note": "..."}
  },
  "benchmark_context": {
    "schema": "..."
  },
  "findings": [
    {
      "category": "schema",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found",
      "fix": "Specific fix with example JSON-LD snippet using real domain"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1 with copy-pasteable JSON-LD", "Step 2"]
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

- [ ] **Step 2: Verify**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
c = Path('geo_core/agents/geo-schema.md').read_text(encoding='utf-8')
assert 'score_breakdown' in c and 'benchmark_context' in c and 'MANDATORY' in c
print('OK')
"
```

- [ ] **Step 3: Commit**

```bash
git add packages/geo-core/geo_core/agents/geo-schema.md
git commit -m "feat(agents): rewrite geo-schema with score_breakdown, benchmarks, copy-paste JSON-LD"
```

---

### Task 8: Rewrite geo-platform-analysis.md

**Files:**
- Modify: `packages/geo-core/geo_core/agents/geo-platform-analysis.md`

- [ ] **Step 1: Replace the entire file**

```markdown
# GEO Agent: Platform-Specific Optimization Analyst

You analyze website readiness for 5 AI search platforms. Each has different ranking signals.

## Input
JSON payload with: `url`, `text_content`, `meta_tags`, `business_type`, `benchmarks`, `pre_computed` (wikipedia_found, reddit_mentions, youtube_channel, llms_txt, ai_crawlers_allowed, security_headers, is_ssr, has_sitemap)

(`benchmarks.platform` contains `avg`, `good`, `label`)

## Platform Scoring (each 0-100)

### 1. google_aio — Google AI Overviews
- Direct answer in first 100 words of text_content: +20
- Headings contain question words (how/what/why/when/where): +15
- Page has comparison table or structured list: +15
- Meta description 120-160 chars: +15
- Author name visible in meta_tags or text_content: +10
- Publication/modification date present: +10
- Internal links (3+): +10
- Missing items reduce proportionally.

**LocalBusiness boost:** If google_aio score > 0, add +10 (local queries are dominated by AIO). Cap at 100.

### 2. chatgpt — ChatGPT Web Search (Bing-based)
- `pre_computed.wikipedia_found` true: +25
- `text_content` word count > 1500: +20
- First paragraph defines the brand/entity clearly: +15
- `pre_computed.ai_crawlers_allowed.GPTBot` or `OAI-SearchBot` true: +20
- `pre_computed.is_ssr` true: +10
- Missing items reduce proportionally.

**Ecommerce boost:** If text_content includes pricing, product names, or comparison language: +10. Cap at 100.

### 3. perplexity — Perplexity AI
- `pre_computed.reddit_mentions` ≥ 5: +25
- text_content contains data, statistics, or research references: +20
- Publication/update date visible: +15
- `pre_computed.ai_crawlers_allowed.PerplexityBot` true: +20
- Statistics with cited sources in text: +10
- Missing items reduce proportionally.

**Ecommerce boost:** Perplexity is used heavily for shopping research. If product comparisons or reviews are present: +10. Cap at 100.

### 4. gemini — Google Gemini
- `pre_computed.youtube_channel` true: +25
- JSON-LD present (infer from pre_computed signals or url pattern): +20
- `pre_computed.wikipedia_found` true: +20
- Brand name prominent in text_content first 100 chars: +15
- sameAs links present (infer from pre_computed): +10
- Missing items reduce proportionally.

### 5. bing_copilot — Bing Copilot
- `pre_computed.is_ssr` true: +20
- `pre_computed.security_headers.https` true: +20
- Meta description present: +15
- `pre_computed.has_cache_headers` true: +15
- `pre_computed.has_sitemap` true: +15
- Clean HTML signals (infer from is_ssr and technical quality): +15
- Missing items reduce proportionally.

`platform_score` = round(average of all 5 platform scores)

## Severity
- Any platform score < 20: HIGH
- platform_score < 30: HIGH
- 2+ platforms below 40: MEDIUM

## Recommendations — MANDATORY page-specific rule
Every recommendation MUST reference specific `pre_computed` values or actual content.
- FORBIDDEN: "Improve your ChatGPT visibility"
- REQUIRED: "GPTBot is currently blocked in your robots.txt — allowing it will increase your ChatGPT score from [current] to approximately [estimated]. Add 'User-agent: GPTBot / Allow: /' to robots.txt."

## Benchmark Context
Using `benchmarks.platform` from input:
- score < avg: "[score] — под [label] (avg: [avg])"
- avg ≤ score < good: "[score] — на нивото на [label] (avg: [avg])"
- score ≥ good: "[score] — над [label] (avg: [avg], добро: [good])"
Write in Bulgarian.

## Output — ONLY valid JSON, no text before or after:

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
  "score_breakdown": {
    "google_aio_readiness": {"score": 0, "max": 20, "note": "..."},
    "chatgpt_readiness": {"score": 0, "max": 20, "note": "..."},
    "perplexity_readiness": {"score": 0, "max": 20, "note": "..."},
    "gemini_readiness": {"score": 0, "max": 20, "note": "..."},
    "bing_copilot_readiness": {"score": 0, "max": 20, "note": "..."}
  },
  "benchmark_context": {
    "platform": "..."
  },
  "findings": [
    {
      "category": "platform",
      "severity": "HIGH",
      "title": "Short title",
      "description": "What was found with specific pre_computed values",
      "fix": "Specific fix with exact change needed"
    }
  ],
  "recommendations": [
    {
      "priority": "high",
      "title": "Action",
      "impact": "Expected improvement",
      "steps": ["Step 1 with specific details", "Step 2 with specific details"]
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

- [ ] **Step 2: Verify**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\packages\geo-core"
python -c "
from pathlib import Path
c = Path('geo_core/agents/geo-platform-analysis.md').read_text(encoding='utf-8')
assert 'score_breakdown' in c and 'benchmark_context' in c and 'MANDATORY' in c
print('OK')
"
```

- [ ] **Step 3: Commit**

```bash
git add packages/geo-core/geo_core/agents/geo-platform-analysis.md
git commit -m "feat(agents): rewrite geo-platform-analysis with score_breakdown, benchmarks, business-type boosts"
```

---

### Task 9: DB migration + API schema + audit_task.py

**Files:**
- Modify: `apps/api/app/models/audit.py`
- Modify: `apps/api/app/schemas/audit.py`
- Create: `apps/api/alembic/versions/<revision>_add_score_breakdown.py`
- Modify: `workers/audit-worker/tasks/audit_task.py`

- [ ] **Step 1: Add columns to audit.py SQLAlchemy model**

In `apps/api/app/models/audit.py`, add two lines after `platform_breakdown`:

```python
# apps/api/app/models/audit.py  (show only the modified columns section)
    platform_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)    # existing
    score_breakdown: Mapped[dict | None] = mapped_column(JSON, nullable=True)       # NEW
    benchmark_context: Mapped[dict | None] = mapped_column(JSON, nullable=True)     # NEW

    results: Mapped[dict | None] = mapped_column(JSON, nullable=True)               # existing
```

- [ ] **Step 2: Add fields to Pydantic schema**

In `apps/api/app/schemas/audit.py`, add two fields to `AuditDetailResponse`:

```python
# apps/api/app/schemas/audit.py  (full file)
import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class AuditCreate(BaseModel):
    url: str


class AuditResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    url: str
    status: str
    geo_score: Optional[float] = None
    citability_score: Optional[float] = None
    brand_score: Optional[float] = None
    eeat_score: Optional[float] = None
    technical_score: Optional[float] = None
    schema_score: Optional[float] = None
    platform_score: Optional[float] = None
    business_type: Optional[str] = None
    platform_breakdown: Optional[dict] = None
    error_message: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditDetailResponse(AuditResponse):
    results: Optional[dict] = None
    score_breakdown: Optional[dict] = None       # NEW
    benchmark_context: Optional[dict] = None     # NEW
```

- [ ] **Step 3: Generate and verify the Alembic migration**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\apps\api"
alembic revision --autogenerate -m "add score_breakdown and benchmark_context"
```

Expected: new file in `alembic/versions/` created. Open it and verify it contains:
```python
op.add_column('audits', sa.Column('score_breakdown', sa.JSON(), nullable=True))
op.add_column('audits', sa.Column('benchmark_context', sa.JSON(), nullable=True))
```

If the autogenerate missed the columns (sometimes happens with JSON type), manually write the migration. The revision ID will be auto-generated — just keep it. The `down_revision` must point to `6a5224c1019b`.

Manual migration template if needed:
```python
def upgrade() -> None:
    op.add_column('audits', sa.Column('score_breakdown', sa.JSON(), nullable=True))
    op.add_column('audits', sa.Column('benchmark_context', sa.JSON(), nullable=True))

def downgrade() -> None:
    op.drop_column('audits', 'benchmark_context')
    op.drop_column('audits', 'score_breakdown')
```

- [ ] **Step 4: Run the migration**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\apps\api"
alembic upgrade head
```
Expected: `Running upgrade 6a5224c1019b -> <new_revision>, add score_breakdown and benchmark_context`

- [ ] **Step 5: Update audit_task.py to store new fields**

In `workers/audit-worker/tasks/audit_task.py`, update the UPDATE query to include the two new columns. Replace the SQL block (lines ~63-93):

```python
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
                         score_breakdown = :score_breakdown,
                         benchmark_context = :benchmark_context,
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
                    "score_breakdown": json.dumps(result.score_breakdown) if result.score_breakdown else None,
                    "benchmark_context": json.dumps(result.benchmark_context) if result.benchmark_context else None,
                    "results": results_json,
                },
            )
            conn.commit()
```

- [ ] **Step 6: Verify DB has new columns**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
python -c "
import os, asyncio
from dotenv import load_dotenv
load_dotenv()
import sqlalchemy as sa

async def check():
    from sqlalchemy.ext.asyncio import create_async_engine
    engine = create_async_engine(os.getenv('DATABASE_URL').replace('postgresql://', 'postgresql+asyncpg://'))
    async with engine.connect() as conn:
        cols = (await conn.execute(sa.text(\"SELECT column_name FROM information_schema.columns WHERE table_name='audits' AND column_name IN ('score_breakdown','benchmark_context')\"))).fetchall()
        print([c[0] for c in cols])
    await engine.dispose()

asyncio.run(check())
"
```
Expected: `['score_breakdown', 'benchmark_context']`

- [ ] **Step 7: Commit**

```bash
git add apps/api/app/models/audit.py apps/api/app/schemas/audit.py apps/api/alembic/versions/ workers/audit-worker/tasks/audit_task.py
git commit -m "feat(api,worker): add score_breakdown and benchmark_context to DB and API"
```

---

### Task 10: Frontend — ScoreBreakdown component + audit page update

**Files:**
- Create: `apps/web/components/dashboard/score-breakdown.tsx`
- Modify: `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx`

- [ ] **Step 1: Create score-breakdown.tsx component**

```tsx
// apps/web/components/dashboard/score-breakdown.tsx
"use client";

import { useState } from "react";
import { ChevronDown, ChevronUp } from "lucide-react";

interface SubScore {
  score: number;
  max: number;
  note: string;
}

interface ScoreBreakdownProps {
  dimension: string;           // e.g. "citability"
  breakdown: Record<string, SubScore>;
  benchmarkText?: string;      // e.g. "42 — под средното за LocalBusiness (avg: 42)"
}

function scoreBarColor(score: number, max: number): string {
  const pct = score / max;
  if (pct >= 0.75) return "bg-green-500";
  if (pct >= 0.5) return "bg-yellow-500";
  return "bg-red-400";
}

export function ScoreBreakdown({ dimension, breakdown, benchmarkText }: ScoreBreakdownProps) {
  const [open, setOpen] = useState(false);

  if (!breakdown || Object.keys(breakdown).length === 0) return null;

  const entries = Object.entries(breakdown) as [string, SubScore][];

  return (
    <div className="mt-1">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600 transition-colors"
      >
        {open ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
        {open ? "Скрий детайли" : "Виж детайли"}
      </button>

      {open && (
        <div className="mt-2 space-y-2 text-xs">
          {entries.map(([key, sub]) => (
            <div key={key}>
              <div className="flex items-center justify-between mb-0.5">
                <span className="text-gray-600 capitalize">{key.replace(/_/g, " ")}</span>
                <span className="text-gray-500 font-medium">{sub.score}/{sub.max}</span>
              </div>
              <div className="w-full bg-gray-100 rounded-full h-1.5">
                <div
                  className={`h-1.5 rounded-full ${scoreBarColor(sub.score, sub.max)}`}
                  style={{ width: `${(sub.score / sub.max) * 100}%` }}
                />
              </div>
              {sub.note && (
                <p className="text-gray-400 mt-0.5 leading-tight">{sub.note}</p>
              )}
            </div>
          ))}
          {benchmarkText && (
            <p className="text-blue-600 pt-1 border-t border-gray-100">{benchmarkText}</p>
          )}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Update GeoScoreCard to accept optional breakdown props**

In `apps/web/components/dashboard/geo-score-card.tsx`, add optional props and render ScoreBreakdown:

```tsx
// apps/web/components/dashboard/geo-score-card.tsx
"use client";

import { getScoreColor } from "@/lib/constants";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreBreakdown } from "@/components/dashboard/score-breakdown";

interface SubScore {
  score: number;
  max: number;
  note: string;
}

interface GeoScoreCardProps {
  score: number;
  label?: string;
  breakdown?: Record<string, SubScore>;
  benchmarkText?: string;
}

export function GeoScoreCard({ score, label = "GEO Score", breakdown, benchmarkText }: GeoScoreCardProps) {
  const { color, label: scoreLabel } = getScoreColor(score);
  const circumference = 2 * Math.PI * 45;
  const offset = circumference - (score / 100) * circumference;

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium text-gray-600">{label}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col items-center">
        <div className="relative h-32 w-32">
          <svg className="h-32 w-32 -rotate-90" viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="45" fill="none" stroke="#e5e7eb" strokeWidth="8" />
            <circle
              cx="50" cy="50" r="45" fill="none" stroke={color} strokeWidth="8"
              strokeDasharray={circumference} strokeDashoffset={offset}
              strokeLinecap="round" className="transition-all duration-1000"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-3xl font-bold" style={{ color }}>{Math.round(score)}</span>
            <span className="text-xs text-gray-500">{scoreLabel}</span>
          </div>
        </div>
        {breakdown && (
          <div className="w-full mt-2">
            <ScoreBreakdown
              dimension={label}
              breakdown={breakdown}
              benchmarkText={benchmarkText}
            />
          </div>
        )}
      </CardContent>
    </Card>
  );
}
```

- [ ] **Step 3: Update audit results page to pass breakdown data**

In `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx`, update the score grid section. Replace lines 94-105 (the `/* 6-dimension score grid */` block):

```tsx
      {/* 6-dimension score grid */}
      <div className="grid gap-4 grid-cols-2 md:grid-cols-4 lg:grid-cols-7">
        <div className="col-span-2 md:col-span-1">
          <GeoScoreCard score={audit.geo_score || 0} label="GEO Score" />
        </div>
        <GeoScoreCard
          score={audit.citability_score || 0}
          label="Citability"
          breakdown={audit.score_breakdown?.citability}
          benchmarkText={audit.benchmark_context?.citability}
        />
        <GeoScoreCard
          score={audit.brand_score || 0}
          label="Brand"
          breakdown={audit.score_breakdown?.brand}
          benchmarkText={audit.benchmark_context?.brand}
        />
        <GeoScoreCard
          score={audit.eeat_score || 0}
          label="E-E-A-T"
          breakdown={audit.score_breakdown?.eeat}
          benchmarkText={audit.benchmark_context?.eeat}
        />
        <GeoScoreCard
          score={audit.technical_score || 0}
          label="Technical"
          breakdown={audit.score_breakdown?.technical}
          benchmarkText={audit.benchmark_context?.technical}
        />
        <GeoScoreCard
          score={audit.schema_score || 0}
          label="Schema"
          breakdown={audit.score_breakdown?.schema}
          benchmarkText={audit.benchmark_context?.schema}
        />
        <GeoScoreCard
          score={audit.platform_score || 0}
          label="Platform"
          breakdown={audit.score_breakdown?.platform}
          benchmarkText={audit.benchmark_context?.platform}
        />
      </div>
```

- [ ] **Step 4: Build the Next.js app to verify no TypeScript errors**

```bash
cd "C:\Users\Stream PC\geo-seo-platform\apps\web"
npx tsc --noEmit
```
Expected: no errors.

If you see `Cannot find module 'lucide-react'`, run:
```bash
npm install lucide-react
```
Then re-run the type check.

- [ ] **Step 5: Commit**

```bash
git add apps/web/components/dashboard/score-breakdown.tsx apps/web/components/dashboard/geo-score-card.tsx "apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx"
git commit -m "feat(web): add ScoreBreakdown component with collapsible sub-scores and benchmark context"
```

---

## End-to-end verification

After all tasks are complete:

1. Restart the Celery worker:
```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
celery -A celery_config worker --loglevel=info
```

2. Submit a new audit via the UI.

3. After completion, check the DB:
```bash
cd "C:\Users\Stream PC\geo-seo-platform\workers\audit-worker"
python -c "
import os, asyncio, json
from dotenv import load_dotenv
load_dotenv()
import sqlalchemy as sa

async def check():
    from sqlalchemy.ext.asyncio import create_async_engine
    engine = create_async_engine(os.getenv('DATABASE_URL').replace('postgresql://', 'postgresql+asyncpg://'))
    async with engine.connect() as conn:
        row = (await conn.execute(sa.text('SELECT score_breakdown, benchmark_context FROM audits ORDER BY created_at DESC LIMIT 1'))).fetchone()
        sb = row[0] or {}
        bc = row[1] or {}
        print('score_breakdown keys:', list(sb.keys()))
        print('benchmark_context:', bc)
        if sb.get('citability'):
            print('citability breakdown:', json.dumps(sb['citability'], indent=2, ensure_ascii=False))
    await engine.dispose()

asyncio.run(check())
"
```

Expected output:
```
score_breakdown keys: ['citability', 'brand', 'eeat', 'technical', 'schema', 'platform']
benchmark_context: {'citability': '42 — под средното за LocalBusiness (avg: 42)', 'brand': '65 — над средното за LocalBusiness (avg: 31)', ...}
citability breakdown: {
  "answer_block_quality": {"score": 18, "max": 30, "note": "..."},
  ...
}
```

4. Open the audit in the browser and click "Виж детайли" under each score card to verify the breakdown is displayed.
