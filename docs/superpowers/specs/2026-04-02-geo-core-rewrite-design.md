# GEO-Core Engine Rewrite — Design Spec
Date: 2026-04-02

## Overview

Full rewrite of `packages/geo-core` to implement a 6-dimensional GEO scoring model aligned with the reference implementation at github.com/zubair-trabzada/geo-seo-claude. The engine uses Claude API sub-agents (defined as editable markdown files) for semantic analysis, and Python for deterministic HTTP/parsing tasks.

---

## Goals

- Replace 4-dimension scoring (citability, content, crawlers, brand) with the 6-dimension model
- Use Claude sub-agents loaded from markdown files — editable without code changes
- Support business type detection (SaaS / LocalBusiness / Ecommerce / Publisher / Agency)
- Full HTTP analysis: real requests to external platforms per audit (~60-90 sec)
- Platform-specific scores for ChatGPT, Perplexity, Google AI Overviews, Gemini, Bing Copilot
- Structured so the user can upgrade analysis by editing markdown agent files

---

## Package Structure

```
packages/geo-core/
  agents/
    geo-ai-visibility.md       # citability + brand authority + llms.txt
    geo-platform-analysis.md   # platform-specific scores (5 platforms)
    geo-technical.md           # SSR, crawlers, security headers, Core Web Vitals
    geo-content.md             # E-E-A-T, authorship, content structure
    geo-schema.md              # JSON-LD validation, sameAs, schema types
  scripts/
    fetch_page.py              # async HTTP fetch + HTML parsing (no Claude)
    technical_checker.py       # robots.txt, response headers, SSR detection
    business_type.py           # business type detection heuristics
  engine.py                    # main orchestrator (Phase 1 → 2 → 3)
  models.py                    # GeoResult, Issue, Action dataclasses
  claude_runner.py             # Claude API wrapper (loads agent file, calls API)
  __init__.py
```

**Key principle:** `agents/` are pure markdown files. Editing them changes analysis behavior immediately — no code deploy needed.

---

## Scoring Model

```
GEO_Score = (citability × 0.25)
          + (brand      × 0.20)
          + (eeat       × 0.20)
          + (technical  × 0.15)
          + (schema     × 0.10)
          + (platform   × 0.10)
```

Score bands:
- 90-100: Excellent
- 75-89:  Good
- 60-74:  Fair
- 40-59:  Poor
- 0-39:   Critical

---

## Engine Flow

### Phase 1 — Discovery (sequential, ~5-10 sec)

1. Async fetch homepage HTML + response headers
2. Fetch robots.txt
3. Detect business type via Python heuristics:
   - Pricing page + SaaS keywords → SaaS
   - Street address / phone → LocalBusiness
   - Product pages / cart → Ecommerce
   - Blog/article heavy → Publisher
   - Portfolio / case studies → Agency
   - Fallback → Generic
4. Build context payload:
   ```json
   {
     "url": "...",
     "html": "...",
     "headers": {...},
     "robots_txt": "...",
     "meta_tags": {...},
     "text_content": "...",
     "business_type": "SaaS"
   }
   ```

### Phase 2 — Analysis (5 sub-agents in parallel, ~30-60 sec)

Each sub-agent receives:
- **System prompt:** full content of the corresponding `agents/*.md` file
- **User message:** context payload as JSON

Each sub-agent returns structured JSON:
```json
{
  "score": 72,
  "findings": [...],
  "recommendations": [...],
  "raw_details": {...}
}
```

Sub-agents run concurrently via `asyncio.gather`.

| Agent file                  | Measures                                   |
|-----------------------------|--------------------------------------------|
| geo-ai-visibility.md        | AI citability, brand authority, llms.txt   |
| geo-platform-analysis.md    | ChatGPT / Perplexity / Google / Gemini / Bing |
| geo-technical.md            | SSR, AI crawlers, security, Core Web Vitals |
| geo-content.md              | E-E-A-T (Experience/Expertise/Auth/Trust)  |
| geo-schema.md               | JSON-LD validity, sameAs links, schema types |

### Phase 3 — Aggregation (sequential, ~1 sec)

1. Calculate weighted composite score
2. Collect all issues → sort by severity (CRITICAL → HIGH → MEDIUM → LOW)
3. Adapt action plan to business type (e.g. LocalBusiness → prioritize LocalBusiness schema)
4. Return `GeoResult`

### Progress Events (Redis pub/sub for WebSocket)

```
discovery/start
discovery/complete
analysis/start
analysis/[agent_name]/complete   (×5 as each finishes)
aggregation/complete
```

---

## Data Models

```python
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
    steps: list[str]

@dataclass
class GeoResult:
    url: str
    business_type: str          # SaaS / LocalBusiness / Ecommerce / Publisher / Agency
    geo_score: float
    citability_score: float
    brand_score: float
    eeat_score: float
    technical_score: float
    schema_score: float
    platform_score: float
    platform_breakdown: dict    # {"chatgpt": 45, "perplexity": 62, "google_aio": 58, "gemini": 40, "bing": 55}
    issues: list[Issue]
    action_plan: list[Action]
    raw_findings: dict          # full sub-agent responses for debugging
```

---

## Claude API Integration

- **Model:** `claude-haiku-4-5` (cost-efficient, ~$0.03-0.08 per full audit)
- **Timeout:** 30 seconds per sub-agent
- **Failure handling:** if a sub-agent fails or times out, that dimension scores 0 and an issue is added to findings noting the analysis failed
- **claude_runner.py** loads the markdown file, sends it as system prompt, parses JSON from response

---

## Database Migration

Changes to `audits` table:

| Old column            | New column         | Change      |
|-----------------------|--------------------|-------------|
| `crawler_score`       | `technical_score`  | rename      |
| `content_quality_score` | `eeat_score`     | rename      |
| —                     | `schema_score`     | add (float) |
| —                     | `platform_score`   | add (float) |
| —                     | `business_type`    | add (str)   |
| —                     | `platform_breakdown` | add (JSON) |

`results` JSON column remains for full findings storage.

---

## Integration with Celery Worker

- Worker imports `GeoEngine` from `packages/geo-core`
- Passes `url`, `audit_id`, `progress_callback`
- Engine publishes progress events via callback
- Worker saves `GeoResult` fields to DB on completion

The Celery worker itself requires no logic changes — only the engine package changes.

---

## Agent Files (from reference repo)

The 5 markdown agent files are copied from `github.com/zubair-trabzada/geo-seo-claude/agents/` and adapted for JSON output format. They define:
- What to analyze
- How to score (0-100)
- What findings to extract
- What recommendations to generate
- How to adapt to business type

These files are the primary interface for upgrading analysis quality.

---

## Out of Scope

- PDF report generation (separate future task)
- Email notifications
- Admin dashboard
- Multi-page crawling (50-page limit from reference — future iteration)
- Frontend UI changes for new score dimensions (separate task after engine is done)
