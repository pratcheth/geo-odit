# PDF Reports Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate professional, client-facing PDF audit reports with white-label branding for Agency plan users, auto-generated on audit completion.

**Architecture:** New `BrandingSettings` model + `pdf_path` column on audits. PDF generation lives in `packages/geo-core/geo_core/pdf/` as a pure module taking data + branding config, returning bytes. Backend exposes download/regenerate/branding endpoints. Celery worker calls the generator after audit completion. Frontend adds download/regenerate buttons and a branding settings section.

**Tech Stack:** ReportLab 4.2.0 (already installed), FastAPI, SQLAlchemy (async), Alembic, Next.js 16 + React 19, Clerk auth, pytest + pytest-asyncio

---

## File Map

### New Files
| File | Responsibility |
|------|---------------|
| `packages/geo-core/geo_core/pdf/__init__.py` | Package init, re-exports `generate_report` |
| `packages/geo-core/geo_core/pdf/generator.py` | Main entry: accepts audit data dict + branding dict, returns PDF bytes |
| `packages/geo-core/geo_core/pdf/styles.py` | Color constants, ParagraphStyles, score-color helper, page dimensions |
| `packages/geo-core/geo_core/pdf/sections.py` | One function per PDF section (cover, summary, scores, platforms, issues, actions, glossary) |
| `packages/geo-core/geo_core/pdf/charts.py` | Radar chart (Drawing) + horizontal bar chart (Drawing) using ReportLab Graphics |
| `packages/geo-core/tests/test_pdf_generator.py` | Unit tests for PDF generation |
| `apps/api/app/models/branding_settings.py` | `BrandingSettings` SQLAlchemy model |
| `apps/api/app/schemas/branding.py` | Pydantic schemas for branding CRUD + logo upload |
| `apps/api/app/schemas/report.py` | Pydantic schemas for report endpoints |
| `apps/api/app/services/branding_service.py` | Branding CRUD + logo upload logic |
| `apps/api/app/services/report_service.py` | PDF generation orchestration (load audit + branding, call generator, save file) |
| `apps/api/app/routers/reports.py` | `/api/v1/projects/{pid}/audits/{aid}/report` endpoints |
| `apps/api/app/routers/branding.py` | `/api/v1/branding` endpoints |
| `apps/api/alembic/versions/a1b2c3d4_add_pdf_and_branding.py` | Migration: `pdf_path` on audits, `branding_overrides` on projects, `branding_settings` table |
| `apps/api/tests/test_reports.py` | API tests for report download/regenerate |
| `apps/api/tests/test_branding.py` | API tests for branding CRUD + logo upload |
| `apps/web/components/dashboard/pdf-download-button.tsx` | Download + Regenerate PDF buttons |
| `apps/web/app/dashboard/settings/branding/page.tsx` | Branding settings page (Agency only) |

### Modified Files
| File | Change |
|------|--------|
| `apps/api/app/models/__init__.py` | Add `BrandingSettings` import/export |
| `apps/api/app/models/audit.py` | Add `pdf_path` column |
| `apps/api/app/models/project.py` | Add `branding_overrides` JSON column |
| `apps/api/app/models/user.py` | Add `branding_settings` relationship |
| `apps/api/app/schemas/audit.py` | Add `pdf_path` to `AuditResponse` |
| `apps/api/app/main.py` | Register `reports` and `branding` routers |
| `apps/api/app/config.py` | Add `data_dir` and `reports_dir` settings |
| `workers/audit-worker/tasks/audit_task.py` | Call PDF generator after successful audit completion |
| `apps/web/lib/api-client.ts` | Add `downloadReport`, `regenerateReport`, branding methods |
| `apps/web/lib/types.ts` | Add `BrandingSettings` type, `pdf_path` to `Audit` |
| `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx` | Add PDF download button |
| `apps/web/app/dashboard/settings/[[...rest]]/page.tsx` | Add navigation to branding settings |

---

## Task 1: PDF Styles & Color Utilities

**Files:**
- Create: `packages/geo-core/geo_core/pdf/__init__.py`
- Create: `packages/geo-core/geo_core/pdf/styles.py`
- Test: `packages/geo-core/tests/test_pdf_generator.py`

- [ ] **Step 1: Write failing test for score color helper**

```python
# packages/geo-core/tests/test_pdf_generator.py
import pytest


def test_score_color_excellent():
    from geo_core.pdf.styles import score_color
    color = score_color(85)
    assert color.hexval() == "0x0d9488"  # teal-600


def test_score_color_good():
    from geo_core.pdf.styles import score_color
    color = score_color(60)
    assert color.hexval() == "0x84cc16"  # lime-500


def test_score_color_fair():
    from geo_core.pdf.styles import score_color
    color = score_color(35)
    assert color.hexval() == "0xf97316"  # orange-500


def test_score_color_poor():
    from geo_core.pdf.styles import score_color
    color = score_color(15)
    assert color.hexval() == "0xef4444"  # red-500
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py::test_score_color_excellent -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'geo_core.pdf'`

- [ ] **Step 3: Create package init and styles module**

```python
# packages/geo-core/geo_core/pdf/__init__.py
from geo_core.pdf.generator import generate_report

__all__ = ["generate_report"]
```

Note: `generator.py` doesn't exist yet so this import will fail. That's fine — we'll create it in Task 4. For now, to make tests pass, use a temporary init:

```python
# packages/geo-core/geo_core/pdf/__init__.py
"""PDF report generation package."""
```

```python
# packages/geo-core/geo_core/pdf/styles.py
from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm

# Page dimensions
PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 20 * mm

# Brand defaults (used when no white-label branding is set)
DEFAULT_PRIMARY_COLOR = HexColor("#2563eb")  # blue-600
DEFAULT_COMPANY_NAME = "GEO-SEO Platform"
DEFAULT_FOOTER_TEXT = "Generated by GEO-SEO Platform"

# Score range colors
COLOR_EXCELLENT = HexColor("#0d9488")  # teal-600
COLOR_GOOD = HexColor("#84cc16")       # lime-500
COLOR_FAIR = HexColor("#f97316")       # orange-500
COLOR_POOR = HexColor("#ef4444")       # red-500

# Severity colors
SEVERITY_COLORS = {
    "CRITICAL": HexColor("#ef4444"),
    "HIGH": HexColor("#f97316"),
    "MEDIUM": HexColor("#eab308"),
    "LOW": HexColor("#9ca3af"),
}

# Priority colors
PRIORITY_COLORS = {
    "high": HexColor("#ef4444"),
    "medium": HexColor("#eab308"),
    "low": HexColor("#9ca3af"),
}


def score_color(score: float) -> HexColor:
    """Return a HexColor based on score range (0-100)."""
    if score >= 75:
        return COLOR_EXCELLENT
    if score >= 50:
        return COLOR_GOOD
    if score >= 25:
        return COLOR_FAIR
    return COLOR_POOR


def score_label(score: float) -> str:
    """Return a human label for a score range."""
    if score >= 75:
        return "Excellent"
    if score >= 50:
        return "Good"
    if score >= 25:
        return "Needs Work"
    return "Poor"


# --- Paragraph Styles ---

STYLE_TITLE = ParagraphStyle(
    "Title",
    fontSize=28,
    leading=34,
    alignment=TA_CENTER,
    spaceAfter=6 * mm,
    textColor=HexColor("#111827"),
)

STYLE_H1 = ParagraphStyle(
    "H1",
    fontSize=18,
    leading=22,
    spaceBefore=8 * mm,
    spaceAfter=4 * mm,
    textColor=HexColor("#111827"),
)

STYLE_H2 = ParagraphStyle(
    "H2",
    fontSize=14,
    leading=18,
    spaceBefore=5 * mm,
    spaceAfter=3 * mm,
    textColor=HexColor("#374151"),
)

STYLE_BODY = ParagraphStyle(
    "Body",
    fontSize=10,
    leading=14,
    spaceAfter=2 * mm,
    textColor=HexColor("#374151"),
)

STYLE_SMALL = ParagraphStyle(
    "Small",
    fontSize=8,
    leading=10,
    textColor=HexColor("#6b7280"),
)

STYLE_FOOTER = ParagraphStyle(
    "Footer",
    fontSize=7,
    leading=9,
    alignment=TA_CENTER,
    textColor=HexColor("#9ca3af"),
)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: 4 PASSED

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/pdf/__init__.py packages/geo-core/geo_core/pdf/styles.py packages/geo-core/tests/test_pdf_generator.py
git commit -m "feat(pdf): add styles module with score colors and paragraph styles"
```

---

## Task 2: Radar Chart & Bar Chart Drawings

**Files:**
- Create: `packages/geo-core/geo_core/pdf/charts.py`
- Test: `packages/geo-core/tests/test_pdf_generator.py` (append)

- [ ] **Step 1: Write failing tests for chart functions**

Append to `packages/geo-core/tests/test_pdf_generator.py`:

```python
from reportlab.graphics.shapes import Drawing


def test_radar_chart_returns_drawing():
    from geo_core.pdf.charts import build_radar_chart
    scores = {
        "Citability": 80,
        "Brand": 65,
        "E-E-A-T": 70,
        "Technical": 55,
        "Schema": 40,
        "Platform": 75,
    }
    drawing = build_radar_chart(scores)
    assert isinstance(drawing, Drawing)
    assert drawing.width == 260
    assert drawing.height == 260


def test_bar_chart_returns_drawing():
    from geo_core.pdf.charts import build_platform_bar_chart
    platforms = {
        "ChatGPT": 72,
        "Perplexity": 65,
        "Google AIO": 58,
        "Gemini": 80,
    }
    drawing = build_platform_bar_chart(platforms)
    assert isinstance(drawing, Drawing)
    assert drawing.height > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py::test_radar_chart_returns_drawing -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'geo_core.pdf.charts'`

- [ ] **Step 3: Implement chart functions**

```python
# packages/geo-core/geo_core/pdf/charts.py
import math
from reportlab.graphics.shapes import Drawing, Polygon, String, Circle, Line, Group
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib.colors import HexColor, Color
from reportlab.lib.units import mm

from geo_core.pdf.styles import score_color, DEFAULT_PRIMARY_COLOR


def build_radar_chart(
    scores: dict[str, float],
    size: int = 260,
    primary_color: Color = DEFAULT_PRIMARY_COLOR,
) -> Drawing:
    """Build a 6-axis radar/spider chart as a ReportLab Drawing.

    Args:
        scores: dict mapping dimension label → score (0-100).
        size: width and height of the Drawing in points.
        primary_color: fill color for the score polygon.
    """
    drawing = Drawing(size, size)
    cx, cy = size / 2, size / 2
    radius = size / 2 - 30  # leave room for labels

    labels = list(scores.keys())
    values = [scores[k] for k in labels]
    n = len(labels)

    # Grid rings at 25, 50, 75, 100
    grid_color = HexColor("#e5e7eb")
    for ring in [25, 50, 75, 100]:
        r = radius * ring / 100
        points = []
        for i in range(n):
            angle = math.pi / 2 + 2 * math.pi * i / n
            points.extend([cx + r * math.cos(angle), cy + r * math.sin(angle)])
        poly = Polygon(points)
        poly.strokeColor = grid_color
        poly.strokeWidth = 0.5
        poly.fillColor = None
        drawing.add(poly)

    # Axis lines
    for i in range(n):
        angle = math.pi / 2 + 2 * math.pi * i / n
        x = cx + radius * math.cos(angle)
        y = cy + radius * math.sin(angle)
        line = Line(cx, cy, x, y)
        line.strokeColor = grid_color
        line.strokeWidth = 0.5
        drawing.add(line)

    # Score polygon
    fill = Color(primary_color.red, primary_color.green, primary_color.blue, 0.25)
    score_points = []
    for i, val in enumerate(values):
        angle = math.pi / 2 + 2 * math.pi * i / n
        r = radius * val / 100
        score_points.extend([cx + r * math.cos(angle), cy + r * math.sin(angle)])
    poly = Polygon(score_points)
    poly.fillColor = fill
    poly.strokeColor = primary_color
    poly.strokeWidth = 1.5
    drawing.add(poly)

    # Score dots + labels
    for i, (label, val) in enumerate(zip(labels, values)):
        angle = math.pi / 2 + 2 * math.pi * i / n
        # Dot on the score polygon
        r = radius * val / 100
        dot_x = cx + r * math.cos(angle)
        dot_y = cy + r * math.sin(angle)
        dot = Circle(dot_x, dot_y, 3)
        dot.fillColor = primary_color
        dot.strokeColor = None
        drawing.add(dot)

        # Label outside the chart
        lx = cx + (radius + 16) * math.cos(angle)
        ly = cy + (radius + 16) * math.sin(angle)
        s = String(lx, ly - 3, f"{label} ({int(val)})")
        s.fontSize = 7
        s.fillColor = HexColor("#374151")
        s.textAnchor = "middle"
        drawing.add(s)

    return drawing


def build_platform_bar_chart(
    platforms: dict[str, float],
    width: int = 400,
    bar_height: int = 22,
    gap: int = 8,
) -> Drawing:
    """Build horizontal bar chart for platform readiness scores.

    Args:
        platforms: dict mapping platform name → score (0-100).
        width: width of the Drawing in points.
        bar_height: height of each bar.
        gap: vertical gap between bars.
    """
    label_width = 100
    bar_area = width - label_width - 10
    n = len(platforms)
    height = n * (bar_height + gap) + gap

    drawing = Drawing(width, height)

    for i, (name, score) in enumerate(platforms.items()):
        y = height - (i + 1) * (bar_height + gap)

        # Label
        s = String(label_width - 5, y + bar_height / 2 - 3, name)
        s.fontSize = 9
        s.fillColor = HexColor("#374151")
        s.textAnchor = "end"
        drawing.add(s)

        # Background bar
        from reportlab.graphics.shapes import Rect
        bg = Rect(label_width, y, bar_area, bar_height)
        bg.fillColor = HexColor("#f3f4f6")
        bg.strokeColor = None
        bg.rx = 3
        bg.ry = 3
        drawing.add(bg)

        # Score bar
        bar_w = bar_area * min(score, 100) / 100
        if bar_w > 0:
            bar = Rect(label_width, y, bar_w, bar_height)
            bar.fillColor = score_color(score)
            bar.strokeColor = None
            bar.rx = 3
            bar.ry = 3
            drawing.add(bar)

        # Score text
        score_text = String(label_width + bar_w + 5, y + bar_height / 2 - 3, str(int(score)))
        score_text.fontSize = 8
        score_text.fillColor = HexColor("#6b7280")
        drawing.add(score_text)

    return drawing
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: 6 PASSED

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/pdf/charts.py packages/geo-core/tests/test_pdf_generator.py
git commit -m "feat(pdf): add radar chart and platform bar chart drawings"
```

---

## Task 3: PDF Section Builders

**Files:**
- Create: `packages/geo-core/geo_core/pdf/sections.py`
- Test: `packages/geo-core/tests/test_pdf_generator.py` (append)

- [ ] **Step 1: Write failing test**

Append to `packages/geo-core/tests/test_pdf_generator.py`:

```python
from reportlab.platypus import Flowable


def test_build_cover_returns_flowables():
    from geo_core.pdf.sections import build_cover
    branding = {
        "company_name": "Test Agency",
        "primary_color": "#2563eb",
        "footer_text": "Test Footer",
        "logo_path": None,
    }
    audit_data = {
        "url": "https://example.com",
        "geo_score": 72.0,
        "business_type": "SaaS",
        "completed_at": "2026-04-06T12:00:00Z",
    }
    flowables = build_cover(audit_data, branding)
    assert isinstance(flowables, list)
    assert len(flowables) > 0
    for f in flowables:
        assert isinstance(f, Flowable)


def test_build_issues_table_returns_flowables():
    from geo_core.pdf.sections import build_issues_section
    issues = [
        {"severity": "CRITICAL", "category": "citability", "title": "No structured data", "description": "Page has no JSON-LD.", "fix": "Add Article schema."},
        {"severity": "LOW", "category": "brand", "title": "No Wikipedia page", "description": "Brand not on Wikipedia.", "fix": "Create Wikipedia article."},
    ]
    flowables = build_issues_section(issues)
    assert isinstance(flowables, list)
    assert len(flowables) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py::test_build_cover_returns_flowables -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'geo_core.pdf.sections'`

- [ ] **Step 3: Implement sections module**

```python
# packages/geo-core/geo_core/pdf/sections.py
"""PDF section builders. Each function returns a list of ReportLab Flowables."""
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable, Image, PageBreak, Paragraph, Spacer, Table, TableStyle,
)

from geo_core.pdf.charts import build_radar_chart, build_platform_bar_chart
from geo_core.pdf.styles import (
    COLOR_EXCELLENT, COLOR_FAIR, COLOR_GOOD, COLOR_POOR,
    DEFAULT_COMPANY_NAME, DEFAULT_FOOTER_TEXT, DEFAULT_PRIMARY_COLOR,
    MARGIN, PAGE_WIDTH, PRIORITY_COLORS, SEVERITY_COLORS,
    STYLE_BODY, STYLE_H1, STYLE_H2, STYLE_SMALL, STYLE_TITLE,
    score_color, score_label,
)

CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


def _resolve_branding(branding: dict) -> dict:
    """Fill missing branding fields with defaults."""
    return {
        "company_name": branding.get("company_name") or DEFAULT_COMPANY_NAME,
        "primary_color": HexColor(branding["primary_color"]) if branding.get("primary_color") else DEFAULT_PRIMARY_COLOR,
        "footer_text": branding.get("footer_text") or DEFAULT_FOOTER_TEXT,
        "logo_path": branding.get("logo_path"),
    }


def _format_date(value) -> str:
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.strftime("%B %d, %Y")
        except ValueError:
            return value
    if isinstance(value, datetime):
        return value.strftime("%B %d, %Y")
    return str(value) if value else "N/A"


# ---- Section 1: Cover Page ----

def build_cover(audit_data: dict, branding: dict) -> list[Flowable]:
    b = _resolve_branding(branding)
    elements: list[Flowable] = []

    elements.append(Spacer(1, 40 * mm))

    # Logo
    if b["logo_path"]:
        try:
            elements.append(Image(b["logo_path"], width=50 * mm, height=20 * mm, kind="proportional"))
            elements.append(Spacer(1, 5 * mm))
        except Exception:
            pass  # skip if logo file missing
    else:
        elements.append(Paragraph(b["company_name"], STYLE_TITLE))

    elements.append(Spacer(1, 15 * mm))

    # GEO Score
    geo_score = audit_data.get("geo_score", 0)
    color = score_color(geo_score)
    score_style = STYLE_TITLE.clone("ScoreStyle")
    score_style.fontSize = 64
    score_style.leading = 70
    score_style.textColor = color
    elements.append(Paragraph(f"<b>{int(geo_score)}</b>", score_style))

    label_style = STYLE_BODY.clone("ScoreLabel")
    label_style.alignment = TA_CENTER
    label_style.textColor = HexColor("#6b7280")
    elements.append(Paragraph("GEO Score", label_style))
    elements.append(Spacer(1, 10 * mm))

    # URL
    url_style = STYLE_H2.clone("URLStyle")
    url_style.alignment = TA_CENTER
    elements.append(Paragraph(audit_data.get("url", ""), url_style))

    # Date + Business type
    meta_parts = []
    if audit_data.get("completed_at"):
        meta_parts.append(_format_date(audit_data["completed_at"]))
    if audit_data.get("business_type"):
        meta_parts.append(audit_data["business_type"])
    if meta_parts:
        meta_style = STYLE_BODY.clone("MetaStyle")
        meta_style.alignment = TA_CENTER
        elements.append(Paragraph(" &bull; ".join(meta_parts), meta_style))

    elements.append(PageBreak())
    return elements


# ---- Section 2: Executive Summary ----

def build_executive_summary(audit_data: dict, branding: dict) -> list[Flowable]:
    b = _resolve_branding(branding)
    elements: list[Flowable] = []

    elements.append(Paragraph("Executive Summary", STYLE_H1))

    geo_score = audit_data.get("geo_score", 0)
    label = score_label(geo_score)
    url = audit_data.get("url", "your website")
    bt = audit_data.get("business_type", "Generic")

    summary = (
        f"Your website <b>{url}</b> scores <b>{int(geo_score)}/100</b> for AI search readiness, "
        f"rated <b>{label}</b>. This audit evaluates how well your site performs across six "
        f"dimensions critical for visibility in AI-powered search engines, "
        f"benchmarked against other <b>{bt}</b> websites."
    )
    elements.append(Paragraph(summary, STYLE_BODY))
    elements.append(Spacer(1, 4 * mm))

    # Top highlights from benchmark_context
    benchmark = audit_data.get("benchmark_context") or {}
    if benchmark:
        elements.append(Paragraph("<b>Key Highlights</b>", STYLE_H2))
        dims = ["citability", "brand", "eeat", "technical", "schema", "platform"]
        shown = 0
        for dim in dims:
            if dim in benchmark and shown < 3:
                elements.append(Paragraph(f"&bull; <b>{dim.replace('eeat', 'E-E-A-T').title()}</b>: {benchmark[dim]}", STYLE_BODY))
                shown += 1

    elements.append(Spacer(1, 4 * mm))
    return elements


# ---- Section 3: Score Breakdown ----

def build_score_breakdown(audit_data: dict, branding: dict) -> list[Flowable]:
    b = _resolve_branding(branding)
    elements: list[Flowable] = []

    elements.append(Paragraph("Score Breakdown", STYLE_H1))

    # Score table
    dimensions = [
        ("Citability", audit_data.get("citability_score", 0)),
        ("Brand", audit_data.get("brand_score", 0)),
        ("E-E-A-T", audit_data.get("eeat_score", 0)),
        ("Technical", audit_data.get("technical_score", 0)),
        ("Schema", audit_data.get("schema_score", 0)),
        ("Platform", audit_data.get("platform_score", 0)),
    ]

    table_data = [["Dimension", "Score", "Rating"]]
    for name, score in dimensions:
        table_data.append([name, f"{int(score)}/100", score_label(score)])

    table = Table(table_data, colWidths=[CONTENT_WIDTH * 0.4, CONTENT_WIDTH * 0.3, CONTENT_WIDTH * 0.3])
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f9fafb")),
        ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#374151")),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#e5e7eb")),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]
    # Color-code score cells
    for row_idx, (_, score) in enumerate(dimensions, start=1):
        style_cmds.append(("TEXTCOLOR", (1, row_idx), (1, row_idx), score_color(score)))
    table.setStyle(TableStyle(style_cmds))
    elements.append(table)

    elements.append(Spacer(1, 6 * mm))

    # Radar chart
    scores_dict = {name: score for name, score in dimensions}
    radar = build_radar_chart(scores_dict, primary_color=b["primary_color"])
    elements.append(radar)

    # Benchmark context per dimension
    benchmark = audit_data.get("benchmark_context") or {}
    if benchmark:
        elements.append(Spacer(1, 4 * mm))
        elements.append(Paragraph("<b>Benchmark Context</b>", STYLE_H2))
        dim_keys = ["citability", "brand", "eeat", "technical", "schema", "platform"]
        dim_labels = ["Citability", "Brand", "E-E-A-T", "Technical", "Schema", "Platform"]
        for key, label in zip(dim_keys, dim_labels):
            if key in benchmark:
                elements.append(Paragraph(f"&bull; <b>{label}</b>: {benchmark[key]}", STYLE_SMALL))

    elements.append(PageBreak())
    return elements


# ---- Section 4: Platform Readiness ----

def build_platform_readiness(audit_data: dict, branding: dict) -> list[Flowable]:
    elements: list[Flowable] = []
    platforms = audit_data.get("platform_breakdown") or {}
    if not platforms:
        return elements

    elements.append(Paragraph("Platform Readiness", STYLE_H1))

    # Friendly labels
    label_map = {
        "chatgpt": "ChatGPT",
        "perplexity": "Perplexity",
        "google_aio": "Google AI Overviews",
        "gemini": "Gemini",
        "bing_copilot": "Bing Copilot",
    }
    labeled = {}
    for key, score in platforms.items():
        name = label_map.get(key, key)
        labeled[name] = float(score) if score is not None else 0.0

    chart = build_platform_bar_chart(labeled)
    elements.append(chart)
    elements.append(Spacer(1, 4 * mm))
    elements.append(PageBreak())
    return elements


# ---- Section 5: Issues Found ----

def build_issues_section(issues: list[dict]) -> list[Flowable]:
    elements: list[Flowable] = []
    if not issues:
        return elements

    elements.append(Paragraph("Issues Found", STYLE_H1))

    # Sort by severity
    sev_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    sorted_issues = sorted(issues, key=lambda i: sev_order.get(i.get("severity", "LOW"), 4))

    table_data = [["Severity", "Category", "Issue", "Fix"]]
    for issue in sorted_issues:
        table_data.append([
            issue.get("severity", ""),
            issue.get("category", ""),
            f"{issue.get('title', '')}\n{issue.get('description', '')}",
            issue.get("fix", ""),
        ])

    col_widths = [CONTENT_WIDTH * 0.12, CONTENT_WIDTH * 0.13, CONTENT_WIDTH * 0.40, CONTENT_WIDTH * 0.35]
    table = Table(table_data, colWidths=col_widths, repeatRows=1)

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f9fafb")),
        ("TEXTCOLOR", (0, 0), (-1, 0), HexColor("#374151")),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#e5e7eb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    # Color severity cells
    for row_idx, issue in enumerate(sorted_issues, start=1):
        sev = issue.get("severity", "LOW")
        color = SEVERITY_COLORS.get(sev, HexColor("#9ca3af"))
        style_cmds.append(("TEXTCOLOR", (0, row_idx), (0, row_idx), color))

    table.setStyle(TableStyle(style_cmds))
    elements.append(table)
    elements.append(Spacer(1, 4 * mm))
    return elements


# ---- Section 6: Action Plan ----

def build_action_plan(actions: list[dict]) -> list[Flowable]:
    elements: list[Flowable] = []
    if not actions:
        return elements

    elements.append(Paragraph("Action Plan", STYLE_H1))

    # Sort: high → medium → low
    prio_order = {"high": 0, "medium": 1, "low": 2}
    sorted_actions = sorted(actions, key=lambda a: prio_order.get(a.get("priority", "low"), 3))

    for idx, action in enumerate(sorted_actions, start=1):
        priority = action.get("priority", "low")
        color = PRIORITY_COLORS.get(priority, HexColor("#9ca3af"))
        title = action.get("title", "")
        impact = action.get("impact", "")

        header_style = STYLE_H2.clone(f"ActionHeader{idx}")
        header_style.textColor = color
        elements.append(Paragraph(f"{idx}. [{priority.upper()}] {title}", header_style))

        if impact:
            elements.append(Paragraph(f"<i>Impact:</i> {impact}", STYLE_BODY))

        steps = action.get("steps", [])
        for step_idx, step in enumerate(steps, start=1):
            elements.append(Paragraph(f"&nbsp;&nbsp;&nbsp;{step_idx}. {step}", STYLE_BODY))

        elements.append(Spacer(1, 2 * mm))

    elements.append(PageBreak())
    return elements


# ---- Section 7: Glossary / Methodology ----

def build_glossary(branding: dict) -> list[Flowable]:
    b = _resolve_branding(branding)
    elements: list[Flowable] = []

    elements.append(Paragraph("Glossary &amp; Methodology", STYLE_H1))

    elements.append(Paragraph(
        "<b>GEO (Generative Engine Optimization)</b> is the practice of optimizing web content "
        "for visibility and citation in AI-powered search engines such as ChatGPT, Perplexity, "
        "Google AI Overviews, Gemini, and Bing Copilot.",
        STYLE_BODY,
    ))
    elements.append(Spacer(1, 3 * mm))

    elements.append(Paragraph("<b>Scoring Dimensions</b>", STYLE_H2))
    dims = [
        ("Citability (25%)", "How likely AI systems are to cite your content. Measures factual density, structured claims, and quotable passages."),
        ("Brand (20%)", "Your brand's presence across knowledge sources — Wikipedia, Reddit, YouTube, and AI training corpora."),
        ("E-E-A-T (20%)", "Experience, Expertise, Authoritativeness, and Trustworthiness signals in your content."),
        ("Technical (15%)", "Crawler accessibility, page speed, mobile-friendliness, and structured data for AI bots."),
        ("Schema (10%)", "Quality and coverage of JSON-LD structured data markup on the page."),
        ("Platform (10%)", "Per-platform readiness scores indicating how well your site works with each AI search engine."),
    ]
    for name, desc in dims:
        elements.append(Paragraph(f"&bull; <b>{name}</b> — {desc}", STYLE_BODY))

    elements.append(Spacer(1, 3 * mm))
    elements.append(Paragraph("<b>Score Ranges</b>", STYLE_H2))
    ranges = [
        ("75–100: Excellent", COLOR_EXCELLENT),
        ("50–74: Good", COLOR_GOOD),
        ("25–49: Needs Work", COLOR_FAIR),
        ("0–24: Poor", COLOR_POOR),
    ]
    for text, color in ranges:
        style = STYLE_BODY.clone(f"range_{text[:2]}")
        style.textColor = color
        elements.append(Paragraph(f"&bull; {text}", style))

    elements.append(Spacer(1, 6 * mm))
    elements.append(Paragraph(b["footer_text"], STYLE_SMALL))

    return elements
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: 8 PASSED

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/pdf/sections.py packages/geo-core/tests/test_pdf_generator.py
git commit -m "feat(pdf): add section builders for all 7 PDF sections"
```

---

## Task 4: Main PDF Generator (Entry Point)

**Files:**
- Create: `packages/geo-core/geo_core/pdf/generator.py`
- Modify: `packages/geo-core/geo_core/pdf/__init__.py`
- Test: `packages/geo-core/tests/test_pdf_generator.py` (append)

- [ ] **Step 1: Write failing test**

Append to `packages/geo-core/tests/test_pdf_generator.py`:

```python
import io


def _make_audit_data() -> dict:
    """Build a realistic audit data dict for testing."""
    return {
        "url": "https://example.com",
        "geo_score": 68.5,
        "citability_score": 72.0,
        "brand_score": 55.0,
        "eeat_score": 70.0,
        "technical_score": 80.0,
        "schema_score": 45.0,
        "platform_score": 65.0,
        "business_type": "SaaS",
        "completed_at": "2026-04-06T12:00:00Z",
        "platform_breakdown": {
            "chatgpt": 72,
            "perplexity": 65,
            "google_aio": 58,
            "gemini": 80,
            "bing_copilot": 55,
        },
        "score_breakdown": {
            "citability": {"factual_density": {"score": 8, "max": 10, "note": "Good"}},
        },
        "benchmark_context": {
            "citability": "72 vs 65 avg for SaaS",
            "brand": "55 vs 60 avg for SaaS",
        },
        "issues": [
            {"severity": "CRITICAL", "category": "schema", "title": "No JSON-LD", "description": "No structured data found.", "fix": "Add Article schema."},
            {"severity": "MEDIUM", "category": "brand", "title": "No Wikipedia page", "description": "Brand not on Wikipedia.", "fix": "Create Wikipedia article."},
        ],
        "action_plan": [
            {"priority": "high", "title": "Add JSON-LD Schema", "impact": "Improves AI citation by 30%", "steps": ["Add Article schema", "Validate with Google Rich Results"]},
            {"priority": "medium", "title": "Create Wikipedia Article", "impact": "Boosts brand score", "steps": ["Draft notability sources", "Submit article"]},
        ],
    }


def test_generate_report_returns_pdf_bytes():
    from geo_core.pdf import generate_report
    audit_data = _make_audit_data()
    branding = {"company_name": "Test Agency", "primary_color": "#2563eb", "footer_text": "Test", "logo_path": None}
    pdf_bytes = generate_report(audit_data, branding)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes[:5] == b"%PDF-"
    assert len(pdf_bytes) > 1000


def test_generate_report_default_branding():
    from geo_core.pdf import generate_report
    audit_data = _make_audit_data()
    pdf_bytes = generate_report(audit_data, {})
    assert pdf_bytes[:5] == b"%PDF-"


def test_generate_report_with_empty_issues():
    from geo_core.pdf import generate_report
    audit_data = _make_audit_data()
    audit_data["issues"] = []
    audit_data["action_plan"] = []
    pdf_bytes = generate_report(audit_data, {})
    assert pdf_bytes[:5] == b"%PDF-"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py::test_generate_report_returns_pdf_bytes -v`
Expected: FAIL — `ImportError: cannot import name 'generate_report' from 'geo_core.pdf'`

- [ ] **Step 3: Implement generator**

```python
# packages/geo-core/geo_core/pdf/generator.py
"""Main PDF report generator. Composes all sections into a complete report."""
import io

from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate

from geo_core.pdf.sections import (
    build_action_plan,
    build_cover,
    build_executive_summary,
    build_glossary,
    build_issues_section,
    build_platform_readiness,
    build_score_breakdown,
)
from geo_core.pdf.styles import MARGIN, STYLE_FOOTER


def _on_page(canvas, doc, footer_text: str):
    """Draw footer on every page (except first — cover)."""
    if doc.page > 1:
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColorRGB(0.6, 0.6, 0.6)
        canvas.drawCentredString(A4[0] / 2, 15, f"{footer_text}  |  Page {doc.page}")
        canvas.restoreState()


def generate_report(audit_data: dict, branding: dict) -> bytes:
    """Generate a complete PDF report and return as bytes.

    Args:
        audit_data: Dict with audit scores, issues, action_plan, platform_breakdown, etc.
                    Shape matches the JSON stored in audits.results + top-level score columns.
        branding: Dict with optional keys: company_name, primary_color, footer_text, logo_path.
                  Missing keys fall back to GEO-SEO Platform defaults.

    Returns:
        PDF file content as bytes.
    """
    buf = io.BytesIO()

    footer_text = branding.get("footer_text") or "Generated by GEO-SEO Platform"

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=f"GEO Audit Report — {audit_data.get('url', '')}",
    )

    # Extract issues and action_plan from results or top-level
    results = audit_data.get("results") or {}
    issues = audit_data.get("issues") or results.get("issues") or []
    action_plan = audit_data.get("action_plan") or results.get("action_plan") or []

    # Build all sections
    elements = []
    elements.extend(build_cover(audit_data, branding))
    elements.extend(build_executive_summary(audit_data, branding))
    elements.extend(build_score_breakdown(audit_data, branding))
    elements.extend(build_platform_readiness(audit_data, branding))
    elements.extend(build_issues_section(issues))
    elements.extend(build_action_plan(action_plan))
    elements.extend(build_glossary(branding))

    doc.build(
        elements,
        onFirstPage=lambda c, d: None,  # no footer on cover
        onLaterPages=lambda c, d: _on_page(c, d, footer_text),
    )

    return buf.getvalue()
```

Now update the package init:

```python
# packages/geo-core/geo_core/pdf/__init__.py
from geo_core.pdf.generator import generate_report

__all__ = ["generate_report"]
```

- [ ] **Step 4: Run all PDF tests**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: 11 PASSED

- [ ] **Step 5: Commit**

```bash
git add packages/geo-core/geo_core/pdf/generator.py packages/geo-core/geo_core/pdf/__init__.py packages/geo-core/tests/test_pdf_generator.py
git commit -m "feat(pdf): add main generator composing all sections into complete PDF"
```

---

## Task 5: Database Migration — pdf_path, branding_overrides, branding_settings

**Files:**
- Create: `apps/api/alembic/versions/a1b2c3d4_add_pdf_and_branding.py`
- Modify: `apps/api/app/models/audit.py`
- Modify: `apps/api/app/models/project.py`
- Create: `apps/api/app/models/branding_settings.py`
- Modify: `apps/api/app/models/user.py`
- Modify: `apps/api/app/models/__init__.py`

- [ ] **Step 1: Write failing test that checks for the new columns**

Create a simple test that verifies the model has the new columns by creating records.

Append to `apps/api/tests/test_audits.py`:

```python
@pytest.mark.asyncio
async def test_audit_has_pdf_path_field(client: AsyncClient, project: Project, db_session):
    audit = Audit(
        user_id=project.user_id, project_id=project.id,
        url="https://test.com", status=AuditStatus.completed,
        geo_score=75.0, pdf_path="/data/reports/test.pdf",
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)
    assert audit.pdf_path == "/data/reports/test.pdf"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_audits.py::test_audit_has_pdf_path_field -v`
Expected: FAIL — `TypeError: Audit.__init__() got an unexpected keyword argument 'pdf_path'`

- [ ] **Step 3: Add pdf_path column to Audit model**

In `apps/api/app/models/audit.py`, add after line 41 (`benchmark_context` column):

```python
    pdf_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd apps/api && python -m pytest tests/test_audits.py::test_audit_has_pdf_path_field -v`
Expected: PASS

- [ ] **Step 5: Add branding_overrides to Project model**

In `apps/api/app/models/project.py`, add after the `domain` field (line 18):

```python
    branding_overrides: Mapped[dict | None] = mapped_column(JSON, nullable=True)
```

Also add `JSON` to the import:

```python
from sqlalchemy import String, ForeignKey, UniqueConstraint, JSON
```

- [ ] **Step 6: Create BrandingSettings model**

```python
# apps/api/app/models/branding_settings.py
import uuid

from sqlalchemy import String, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel, UUIDType


class BrandingSettings(BaseModel):
    __tablename__ = "branding_settings"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType(), ForeignKey("users.id"), unique=True, index=True, nullable=False
    )
    company_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    logo_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    primary_color: Mapped[str | None] = mapped_column(String(7), nullable=True)  # "#2563eb"
    footer_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    user = relationship("User", back_populates="branding_settings")
```

- [ ] **Step 7: Add branding_settings relationship to User model**

In `apps/api/app/models/user.py`, add after line 24 (`audits` relationship):

```python
    branding_settings = relationship("BrandingSettings", back_populates="user", uselist=False)
```

- [ ] **Step 8: Update models __init__.py**

In `apps/api/app/models/__init__.py`, replace the file contents:

```python
from app.models.base import Base, BaseModel
from app.models.user import User, PlanType
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.project import Project
from app.models.audit import Audit, AuditStatus
from app.models.audit_detail import AuditDetail, AuditCategory
from app.models.branding_settings import BrandingSettings

__all__ = [
    "Base", "BaseModel",
    "User", "PlanType",
    "Subscription", "SubscriptionStatus",
    "Project",
    "Audit", "AuditStatus",
    "AuditDetail", "AuditCategory",
    "BrandingSettings",
]
```

- [ ] **Step 9: Create Alembic migration**

```python
# apps/api/alembic/versions/a1b2c3d4_add_pdf_and_branding.py
"""add pdf_path, branding_overrides, branding_settings

Revision ID: a1b2c3d4
Revises: 7f8e9a1b
Create Date: 2026-04-06 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'a1b2c3d4'
down_revision: Union[str, None] = '7f8e9a1b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # pdf_path on audits
    op.add_column('audits', sa.Column('pdf_path', sa.String(512), nullable=True))

    # branding_overrides on projects
    op.add_column('projects', sa.Column('branding_overrides', sa.JSON(), nullable=True))

    # branding_settings table
    op.create_table(
        'branding_settings',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), unique=True, nullable=False, index=True),
        sa.Column('company_name', sa.String(255), nullable=True),
        sa.Column('logo_path', sa.String(512), nullable=True),
        sa.Column('primary_color', sa.String(7), nullable=True),
        sa.Column('footer_text', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('branding_settings')
    op.drop_column('projects', 'branding_overrides')
    op.drop_column('audits', 'pdf_path')
```

- [ ] **Step 10: Run full test suite to verify nothing is broken**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All existing tests PASS (some may need `crawler_score` → `technical_score` fixes in `test_audits.py:test_get_audit_result` if not already done — check and fix if needed)

- [ ] **Step 11: Commit**

```bash
git add apps/api/app/models/audit.py apps/api/app/models/project.py apps/api/app/models/branding_settings.py apps/api/app/models/user.py apps/api/app/models/__init__.py apps/api/alembic/versions/a1b2c3d4_add_pdf_and_branding.py apps/api/tests/test_audits.py
git commit -m "feat(db): add pdf_path, branding_overrides, branding_settings table"
```

---

## Task 6: Branding Service & Schemas

**Files:**
- Create: `apps/api/app/schemas/branding.py`
- Create: `apps/api/app/services/branding_service.py`
- Test: `apps/api/tests/test_branding.py`

- [ ] **Step 1: Write failing tests**

```python
# apps/api/tests/test_branding.py
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, PlanType


@pytest_asyncio.fixture
async def agency_user(db_session: AsyncSession) -> User:
    user = User(
        id=uuid.uuid4(),
        clerk_id="user_agency_123",
        email="agency@test.com",
        plan=PlanType.agency,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def agency_client(db_session: AsyncSession, agency_user: User):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token
    from httpx import ASGITransport, AsyncClient

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": agency_user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_get_branding_empty(agency_client: AsyncClient):
    response = await agency_client.get("/api/v1/branding")
    assert response.status_code == 200
    data = response.json()
    assert data["company_name"] is None
    assert data["primary_color"] is None


@pytest.mark.asyncio
async def test_put_branding(agency_client: AsyncClient):
    response = await agency_client.put(
        "/api/v1/branding",
        json={"company_name": "Acme Agency", "primary_color": "#ff5500", "footer_text": "Powered by Acme"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["company_name"] == "Acme Agency"
    assert data["primary_color"] == "#ff5500"


@pytest.mark.asyncio
async def test_put_branding_updates_existing(agency_client: AsyncClient):
    await agency_client.put(
        "/api/v1/branding",
        json={"company_name": "First"},
    )
    response = await agency_client.put(
        "/api/v1/branding",
        json={"company_name": "Second"},
    )
    assert response.status_code == 200
    assert response.json()["company_name"] == "Second"


@pytest.mark.asyncio
async def test_branding_forbidden_for_free_plan(client: AsyncClient):
    response = await client.get("/api/v1/branding")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_branding_forbidden_for_starter_plan(db_session: AsyncSession):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token
    from httpx import ASGITransport, AsyncClient

    user = User(id=uuid.uuid4(), clerk_id="user_starter_branding", email="s@test.com", plan=PlanType.starter)
    db_session.add(user)
    await db_session.commit()

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        response = await ac.get("/api/v1/branding")
    app.dependency_overrides.clear()
    assert response.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd apps/api && python -m pytest tests/test_branding.py -v`
Expected: FAIL — multiple import/404 errors

- [ ] **Step 3: Create branding schemas**

```python
# apps/api/app/schemas/branding.py
from typing import Optional
import uuid

from pydantic import BaseModel, field_validator
import re


class BrandingUpdate(BaseModel):
    company_name: Optional[str] = None
    primary_color: Optional[str] = None
    footer_text: Optional[str] = None

    @field_validator("primary_color")
    @classmethod
    def validate_hex_color(cls, v: str | None) -> str | None:
        if v is not None and not re.match(r"^#[0-9a-fA-F]{6}$", v):
            raise ValueError("primary_color must be a valid hex color (e.g. #2563eb)")
        return v


class BrandingResponse(BaseModel):
    id: uuid.UUID
    company_name: Optional[str] = None
    logo_path: Optional[str] = None
    primary_color: Optional[str] = None
    footer_text: Optional[str] = None

    model_config = {"from_attributes": True}


class BrandingEmptyResponse(BaseModel):
    """Returned when no branding settings exist yet."""
    company_name: None = None
    logo_path: None = None
    primary_color: None = None
    footer_text: None = None


class LogoUploadResponse(BaseModel):
    logo_path: str
```

- [ ] **Step 4: Create branding service**

```python
# apps/api/app/services/branding_service.py
import os
import uuid

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.branding_settings import BrandingSettings
from app.models.user import User, PlanType
from app.schemas.branding import BrandingUpdate


def _require_agency(user: User) -> None:
    if user.plan != PlanType.agency:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="White-label branding is only available on the Agency plan.",
        )


async def get_branding(db: AsyncSession, user: User) -> BrandingSettings | None:
    _require_agency(user)
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    return result.scalar_one_or_none()


async def upsert_branding(db: AsyncSession, user: User, data: BrandingUpdate) -> BrandingSettings:
    _require_agency(user)
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()

    if settings:
        if data.company_name is not None:
            settings.company_name = data.company_name
        if data.primary_color is not None:
            settings.primary_color = data.primary_color
        if data.footer_text is not None:
            settings.footer_text = data.footer_text
    else:
        settings = BrandingSettings(
            user_id=user.id,
            company_name=data.company_name,
            primary_color=data.primary_color,
            footer_text=data.footer_text,
        )
        db.add(settings)

    await db.commit()
    await db.refresh(settings)
    return settings


ALLOWED_LOGO_TYPES = {"image/png", "image/jpeg"}
MAX_LOGO_SIZE = 2 * 1024 * 1024  # 2MB


async def upload_logo(
    db: AsyncSession, user: User, file: UploadFile, data_dir: str
) -> str:
    _require_agency(user)

    if file.content_type not in ALLOWED_LOGO_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Logo must be PNG or JPEG.",
        )

    content = await file.read()
    if len(content) > MAX_LOGO_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Logo must be under 2MB.",
        )

    ext = "png" if file.content_type == "image/png" else "jpg"
    logo_dir = os.path.join(data_dir, "uploads", "logos", str(user.id))
    os.makedirs(logo_dir, exist_ok=True)
    logo_filename = f"logo.{ext}"
    logo_path = os.path.join(logo_dir, logo_filename)

    with open(logo_path, "wb") as f:
        f.write(content)

    # Store relative path
    relative_path = f"uploads/logos/{user.id}/{logo_filename}"

    # Upsert branding settings with logo_path
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()
    if settings:
        settings.logo_path = relative_path
    else:
        settings = BrandingSettings(user_id=user.id, logo_path=relative_path)
        db.add(settings)

    await db.commit()
    return relative_path


async def get_branding_for_pdf(db: AsyncSession, user: User, project=None) -> dict:
    """Resolve branding cascade for PDF generation.

    Priority: project overrides → user branding_settings → defaults.
    Only Agency plan gets custom branding; others get defaults.
    """
    if user.plan != PlanType.agency:
        return {}

    # Check project overrides first
    if project and getattr(project, "branding_overrides", None):
        return project.branding_overrides

    # Fall back to user branding settings
    result = await db.execute(
        select(BrandingSettings).where(BrandingSettings.user_id == user.id)
    )
    settings = result.scalar_one_or_none()
    if not settings:
        return {}

    branding = {}
    if settings.company_name:
        branding["company_name"] = settings.company_name
    if settings.primary_color:
        branding["primary_color"] = settings.primary_color
    if settings.footer_text:
        branding["footer_text"] = settings.footer_text
    if settings.logo_path:
        branding["logo_path"] = settings.logo_path
    return branding
```

- [ ] **Step 5: Create branding router**

```python
# apps/api/app/routers/branding.py
from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.branding import (
    BrandingEmptyResponse,
    BrandingResponse,
    BrandingUpdate,
    LogoUploadResponse,
)
from app.services import branding_service

router = APIRouter(prefix="/api/v1/branding", tags=["branding"])


@router.get("")
async def get_branding(
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    result = await branding_service.get_branding(db, user)
    if result is None:
        return BrandingEmptyResponse()
    return BrandingResponse.model_validate(result)


@router.put("", response_model=BrandingResponse)
async def update_branding(
    data: BrandingUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    result = await branding_service.upsert_branding(db, user, data)
    return result


@router.post("/logo", response_model=LogoUploadResponse)
async def upload_logo(
    user: CurrentUser,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    data_dir = getattr(settings, "data_dir", "/data")
    path = await branding_service.upload_logo(db, user, file, data_dir)
    return LogoUploadResponse(logo_path=path)
```

- [ ] **Step 6: Register branding router in main.py**

In `apps/api/app/main.py`, add after line 62 (`from app.routers import projects, audits, auth, billing`):

```python
from app.routers import projects, audits, auth, billing, branding
```

And add after line 69 (`app.include_router(audit_progress.router)`):

```python
app.include_router(branding.router)
```

- [ ] **Step 7: Run branding tests**

Run: `cd apps/api && python -m pytest tests/test_branding.py -v`
Expected: All PASSED

- [ ] **Step 8: Commit**

```bash
git add apps/api/app/schemas/branding.py apps/api/app/services/branding_service.py apps/api/app/routers/branding.py apps/api/app/main.py apps/api/tests/test_branding.py
git commit -m "feat(api): add branding CRUD endpoints with Agency-only access control"
```

---

## Task 7: Report Service & API Endpoints

**Files:**
- Create: `apps/api/app/schemas/report.py`
- Create: `apps/api/app/services/report_service.py`
- Create: `apps/api/app/routers/reports.py`
- Modify: `apps/api/app/main.py`
- Modify: `apps/api/app/config.py`
- Modify: `apps/api/app/schemas/audit.py`
- Test: `apps/api/tests/test_reports.py`

- [ ] **Step 1: Write failing tests**

```python
# apps/api/tests/test_reports.py
import uuid
import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import patch, MagicMock

from app.models.project import Project
from app.models.audit import Audit, AuditStatus
from app.models.user import User, PlanType


@pytest_asyncio.fixture
async def project(db_session: AsyncSession, test_user: User) -> Project:
    p = Project(user_id=test_user.id, name="Test Site", domain="test.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest_asyncio.fixture
async def completed_audit(db_session: AsyncSession, project: Project) -> Audit:
    audit = Audit(
        user_id=project.user_id,
        project_id=project.id,
        url="https://test.com",
        status=AuditStatus.completed,
        geo_score=72.0,
        citability_score=80.0,
        brand_score=60.0,
        eeat_score=70.0,
        technical_score=75.0,
        schema_score=50.0,
        platform_score=65.0,
        business_type="SaaS",
        platform_breakdown={"chatgpt": 72, "perplexity": 65},
        score_breakdown={"citability": {}},
        benchmark_context={"citability": "80 vs 70 avg"},
        results={
            "issues": [{"severity": "HIGH", "category": "schema", "title": "No JSON-LD", "description": "Missing.", "fix": "Add it."}],
            "action_plan": [{"priority": "high", "title": "Add Schema", "impact": "Big", "steps": ["Do it"]}],
        },
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)
    return audit


@pytest.mark.asyncio
async def test_download_report_free_plan_forbidden(client: AsyncClient, completed_audit: Audit, project: Project):
    response = await client.get(f"/api/v1/projects/{project.id}/audits/{completed_audit.id}/report")
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_regenerate_report_free_plan_forbidden(client: AsyncClient, completed_audit: Audit, project: Project):
    response = await client.post(f"/api/v1/projects/{project.id}/audits/{completed_audit.id}/report/regenerate")
    assert response.status_code == 403


@pytest_asyncio.fixture
async def starter_user(db_session: AsyncSession) -> User:
    user = User(id=uuid.uuid4(), clerk_id="user_starter_pdf", email="starter@test.com", plan=PlanType.starter)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def starter_client(db_session: AsyncSession, starter_user: User):
    from app.database import get_db
    from app.main import app
    from tests.conftest import make_signed_token
    from httpx import ASGITransport, AsyncClient

    async def override_db():
        yield db_session

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    token = make_signed_token({"sub": starter_user.clerk_id})
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        ac.headers["Authorization"] = f"Bearer {token}"
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def starter_project(db_session: AsyncSession, starter_user: User) -> Project:
    p = Project(user_id=starter_user.id, name="Starter Site", domain="starter.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest_asyncio.fixture
async def starter_audit(db_session: AsyncSession, starter_project: Project, starter_user: User) -> Audit:
    audit = Audit(
        user_id=starter_user.id,
        project_id=starter_project.id,
        url="https://starter.com",
        status=AuditStatus.completed,
        geo_score=72.0,
        citability_score=80.0,
        brand_score=60.0,
        eeat_score=70.0,
        technical_score=75.0,
        schema_score=50.0,
        platform_score=65.0,
        results={
            "issues": [],
            "action_plan": [],
        },
    )
    db_session.add(audit)
    await db_session.commit()
    await db_session.refresh(audit)
    return audit


@pytest.mark.asyncio
async def test_regenerate_report_starter_plan(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project, tmp_path):
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)
        response = await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "pdf_path" in data


@pytest.mark.asyncio
async def test_download_report_after_regenerate(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project, tmp_path):
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)
        # First regenerate
        await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
        # Then download
        response = await starter_client.get(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
        )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content[:5] == b"%PDF-"


@pytest.mark.asyncio
async def test_download_report_404_when_not_generated(starter_client: AsyncClient, starter_audit: Audit, starter_project: Project):
    response = await starter_client.get(
        f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd apps/api && python -m pytest tests/test_reports.py -v`
Expected: FAIL — router not found / 404

- [ ] **Step 3: Add data_dir to config**

In `apps/api/app/config.py`, add after `cors_origins` (line 16):

```python
    data_dir: str = "/data"
```

- [ ] **Step 4: Add pdf_path to audit schema**

In `apps/api/app/schemas/audit.py`, add in `AuditResponse` class after `benchmark_context` field (after line 86):

```python
    pdf_path: Optional[str] = None
```

- [ ] **Step 5: Create report schemas**

```python
# apps/api/app/schemas/report.py
from pydantic import BaseModel


class ReportRegenerateResponse(BaseModel):
    status: str
    pdf_path: str
```

- [ ] **Step 6: Create report service**

```python
# apps/api/app/services/report_service.py
import os
import sys

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.audit import Audit, AuditStatus
from app.models.user import User, PlanType
from app.services.branding_service import get_branding_for_pdf

# Ensure geo-core is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "..", "packages", "geo-core"))


def _require_paid_plan(user: User) -> None:
    if user.plan == PlanType.free:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="PDF reports require a Starter plan or higher. Upgrade to access.",
        )


def _build_audit_data(audit: Audit) -> dict:
    """Build the data dict expected by the PDF generator from an Audit model."""
    results = audit.results or {}
    return {
        "url": audit.url,
        "geo_score": audit.geo_score or 0,
        "citability_score": audit.citability_score or 0,
        "brand_score": audit.brand_score or 0,
        "eeat_score": audit.eeat_score or 0,
        "technical_score": audit.technical_score or 0,
        "schema_score": audit.schema_score or 0,
        "platform_score": audit.platform_score or 0,
        "business_type": audit.business_type,
        "completed_at": audit.completed_at,
        "platform_breakdown": audit.platform_breakdown or results.get("platform_breakdown") or {},
        "score_breakdown": audit.score_breakdown or results.get("score_breakdown") or {},
        "benchmark_context": audit.benchmark_context or results.get("benchmark_context") or {},
        "issues": results.get("issues") or [],
        "action_plan": results.get("action_plan") or [],
    }


async def generate_and_save_pdf(db: AsyncSession, audit: Audit, user: User, project=None) -> str:
    """Generate PDF for an audit and save to disk. Returns the relative path."""
    from geo_core.pdf import generate_report

    branding = await get_branding_for_pdf(db, user, project)
    audit_data = _build_audit_data(audit)

    # Resolve logo_path to absolute if present
    if branding.get("logo_path"):
        abs_logo = os.path.join(settings.data_dir, branding["logo_path"])
        if os.path.exists(abs_logo):
            branding["logo_path"] = abs_logo
        else:
            branding["logo_path"] = None

    pdf_bytes = generate_report(audit_data, branding)

    # Save to disk
    relative_path = f"reports/{user.id}/{audit.id}.pdf"
    abs_path = os.path.join(settings.data_dir, relative_path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "wb") as f:
        f.write(pdf_bytes)

    # Update audit record
    audit.pdf_path = relative_path
    await db.commit()

    return relative_path


async def get_pdf_path(db: AsyncSession, audit: Audit, user: User) -> str:
    """Get the absolute filesystem path to a PDF. Raises 404 if not generated."""
    _require_paid_plan(user)

    if not audit.pdf_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF report has not been generated yet. Use the regenerate endpoint.",
        )

    abs_path = os.path.join(settings.data_dir, audit.pdf_path)
    if not os.path.exists(abs_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF file not found on disk. Try regenerating.",
        )

    return abs_path


async def regenerate_pdf(db: AsyncSession, audit: Audit, user: User, project=None) -> str:
    """Regenerate PDF for a completed audit. Returns relative path."""
    _require_paid_plan(user)

    if audit.status != AuditStatus.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="PDF can only be generated for completed audits.",
        )

    return await generate_and_save_pdf(db, audit, user, project)
```

- [ ] **Step 7: Create reports router**

```python
# apps/api/app/routers/reports.py
import uuid

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.auth import CurrentUser
from app.schemas.report import ReportRegenerateResponse
from app.services import audit_service, project_service, report_service

router = APIRouter(prefix="/api/v1/projects/{project_id}/audits/{audit_id}", tags=["reports"])


@router.get("/report")
async def download_report(
    project_id: uuid.UUID,
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    audit = await audit_service.get_audit(db, user, str(project_id), str(audit_id))
    abs_path = await report_service.get_pdf_path(db, audit, user)
    return FileResponse(
        abs_path,
        media_type="application/pdf",
        filename=f"geo-audit-{audit_id}.pdf",
    )


@router.post("/report/regenerate", response_model=ReportRegenerateResponse)
async def regenerate_report(
    project_id: uuid.UUID,
    audit_id: uuid.UUID,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    project = await project_service.get_project(db, user, str(project_id))
    audit = await audit_service.get_audit(db, user, str(project_id), str(audit_id))
    pdf_path = await report_service.regenerate_pdf(db, audit, user, project)
    return ReportRegenerateResponse(status="ok", pdf_path=pdf_path)
```

- [ ] **Step 8: Register reports router in main.py**

In `apps/api/app/main.py`, update the router imports:

```python
from app.routers import projects, audits, auth, billing, branding, reports
```

And add:

```python
app.include_router(reports.router)
```

- [ ] **Step 9: Run report tests**

Run: `cd apps/api && python -m pytest tests/test_reports.py -v`
Expected: All PASSED

- [ ] **Step 10: Run full test suite**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All PASSED

- [ ] **Step 11: Commit**

```bash
git add apps/api/app/schemas/report.py apps/api/app/services/report_service.py apps/api/app/routers/reports.py apps/api/app/main.py apps/api/app/config.py apps/api/app/schemas/audit.py apps/api/tests/test_reports.py
git commit -m "feat(api): add PDF download and regenerate endpoints with plan gating"
```

---

## Task 8: Wire PDF Generation into Celery Worker

**Files:**
- Modify: `workers/audit-worker/tasks/audit_task.py`

- [ ] **Step 1: Write failing test**

Since the worker uses synchronous SQLAlchemy and runs Celery tasks, we'll test via an integration-style approach. Add a test to `packages/geo-core/tests/test_pdf_generator.py`:

```python
def test_generate_report_from_geo_result_dict():
    """Simulate what the worker will do: convert GeoResult to dict and generate PDF."""
    import dataclasses
    import json
    from geo_core.models import GeoResult, Issue, Action
    from geo_core.pdf import generate_report

    result = GeoResult(
        url="https://example.com",
        business_type="SaaS",
        geo_score=68.5,
        citability_score=72.0,
        brand_score=55.0,
        eeat_score=70.0,
        technical_score=80.0,
        schema_score=45.0,
        platform_score=65.0,
        platform_breakdown={"chatgpt": 72, "perplexity": 65},
        issues=[Issue("schema", "CRITICAL", "No JSON-LD", "Missing structured data", "Add schema")],
        action_plan=[Action("high", "Add Schema", "Improves citations", ["Add JSON-LD", "Validate"])],
        score_breakdown={"citability": {"density": {"score": 8, "max": 10}}},
        benchmark_context={"citability": "72 vs 65 avg"},
    )

    # Simulate worker serialization round-trip
    result_dict = json.loads(json.dumps(dataclasses.asdict(result), default=str))
    audit_data = {
        "url": result.url,
        "geo_score": result.geo_score,
        "citability_score": result.citability_score,
        "brand_score": result.brand_score,
        "eeat_score": result.eeat_score,
        "technical_score": result.technical_score,
        "schema_score": result.schema_score,
        "platform_score": result.platform_score,
        "business_type": result.business_type,
        "completed_at": "2026-04-06T12:00:00",
        "platform_breakdown": result.platform_breakdown,
        "score_breakdown": result.score_breakdown,
        "benchmark_context": result.benchmark_context,
        "issues": result_dict["issues"],
        "action_plan": result_dict["action_plan"],
    }

    pdf_bytes = generate_report(audit_data, {})
    assert pdf_bytes[:5] == b"%PDF-"
```

- [ ] **Step 2: Run test to verify it passes**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py::test_generate_report_from_geo_result_dict -v`
Expected: PASS (this validates the generator accepts worker-shaped data)

- [ ] **Step 3: Modify worker to generate PDF after audit completion**

In `workers/audit-worker/tasks/audit_task.py`, add after the existing imports (after line 18):

```python
from geo_core.pdf import generate_report
```

Then, inside the `run_audit` function, after the successful DB update block (after `conn.commit()` on line 104, before the logger.info on line 106), add PDF generation:

```python
        # Generate PDF report
        try:
            # Check user plan — skip for free plan
            with db_engine.connect() as conn:
                plan_row = conn.execute(
                    text("SELECT plan FROM users WHERE id = :id"),
                    {"id": user_id},
                ).fetchone()

            if plan_row and plan_row[0] != "free":
                audit_data = {
                    "url": url,
                    "geo_score": result.geo_score,
                    "citability_score": result.citability_score,
                    "brand_score": result.brand_score,
                    "eeat_score": result.eeat_score,
                    "technical_score": result.technical_score,
                    "schema_score": result.schema_score,
                    "platform_score": result.platform_score,
                    "business_type": result.business_type,
                    "completed_at": datetime.now().isoformat(),
                    "platform_breakdown": result.platform_breakdown or {},
                    "score_breakdown": result.score_breakdown or {},
                    "benchmark_context": result.benchmark_context or {},
                    "issues": [dataclasses.asdict(i) for i in result.issues],
                    "action_plan": [dataclasses.asdict(a) for a in result.action_plan],
                }

                # Load branding (Agency only)
                branding = {}
                if plan_row[0] == "agency":
                    with db_engine.connect() as conn:
                        brand_row = conn.execute(
                            text("SELECT company_name, logo_path, primary_color, footer_text FROM branding_settings WHERE user_id = :uid"),
                            {"uid": user_id},
                        ).fetchone()
                    if brand_row:
                        branding = {
                            "company_name": brand_row[0],
                            "logo_path": brand_row[1],
                            "primary_color": brand_row[2],
                            "footer_text": brand_row[3],
                        }

                pdf_bytes = generate_report(audit_data, branding)

                data_dir = os.getenv("DATA_DIR", "/data")
                relative_path = f"reports/{user_id}/{audit_id}.pdf"
                abs_path = os.path.join(data_dir, relative_path)
                os.makedirs(os.path.dirname(abs_path), exist_ok=True)
                with open(abs_path, "wb") as f:
                    f.write(pdf_bytes)

                with db_engine.connect() as conn:
                    conn.execute(
                        text("UPDATE audits SET pdf_path = :path WHERE id = :id"),
                        {"path": relative_path, "id": audit_id},
                    )
                    conn.commit()

                logger.info("PDF generated: audit_id=%s path=%s", audit_id, relative_path)
        except Exception as pdf_exc:
            # PDF generation failure should not fail the audit
            logger.warning("PDF generation failed (non-fatal): audit_id=%s error=%s", audit_id, pdf_exc)
```

Also add the `datetime` import at the top of the file if not already present:

```python
from datetime import datetime
```

- [ ] **Step 4: Verify existing tests still pass**

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: All PASSED

- [ ] **Step 5: Commit**

```bash
git add workers/audit-worker/tasks/audit_task.py packages/geo-core/tests/test_pdf_generator.py
git commit -m "feat(worker): generate PDF report automatically after audit completion"
```

---

## Task 9: Frontend — PDF Download & Regenerate Buttons

**Files:**
- Modify: `apps/web/lib/types.ts`
- Modify: `apps/web/lib/api-client.ts`
- Create: `apps/web/components/dashboard/pdf-download-button.tsx`
- Modify: `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx`

**Important:** Before writing any Next.js code, check `node_modules/next/dist/docs/` for any relevant breaking changes in Next.js 16.

- [ ] **Step 1: Add pdf_path to Audit type**

In `apps/web/lib/types.ts`, add to the `Audit` interface after `completed_at`:

```typescript
  pdf_path: string | null;
```

- [ ] **Step 2: Add API methods for report download/regenerate**

In `apps/web/lib/api-client.ts`, add to the `ApiClient` class after the `getAudit` method:

```typescript
  async downloadReport(token: string, projectId: string, auditId: string): Promise<Blob> {
    const response = await fetch(
      `${this.baseUrl}/api/v1/projects/${projectId}/audits/${auditId}/report`,
      {
        headers: { Authorization: `Bearer ${token}` },
      }
    );
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Request failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.blob();
  }

  async regenerateReport(token: string, projectId: string, auditId: string) {
    return this.fetch<{ status: string; pdf_path: string }>(
      `/api/v1/projects/${projectId}/audits/${auditId}/report/regenerate`,
      { method: "POST", token }
    );
  }
```

- [ ] **Step 3: Create PDF download button component**

```tsx
// apps/web/components/dashboard/pdf-download-button.tsx
"use client";

import { useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { api } from "@/lib/api-client";
import { Button } from "@/components/ui/button";
import { Download, RefreshCw } from "lucide-react";

interface PdfDownloadButtonProps {
  projectId: string;
  auditId: string;
  hasPdf: boolean;
  plan: string;
  onRegenerated?: (pdfPath: string) => void;
}

export function PdfDownloadButton({
  projectId,
  auditId,
  hasPdf,
  plan,
  onRegenerated,
}: PdfDownloadButtonProps) {
  const { getToken } = useAuth();
  const [isDownloading, setIsDownloading] = useState(false);
  const [isRegenerating, setIsRegenerating] = useState(false);

  const isFree = plan === "free";

  async function handleDownload() {
    setIsDownloading(true);
    try {
      const token = await getToken();
      if (!token) return;
      const blob = await api.downloadReport(token, projectId, auditId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `geo-audit-${auditId}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      console.error("Download failed:", e);
    } finally {
      setIsDownloading(false);
    }
  }

  async function handleRegenerate() {
    setIsRegenerating(true);
    try {
      const token = await getToken();
      if (!token) return;
      const result = await api.regenerateReport(token, projectId, auditId);
      onRegenerated?.(result.pdf_path);
    } catch (e) {
      console.error("Regenerate failed:", e);
    } finally {
      setIsRegenerating(false);
    }
  }

  if (isFree) {
    return (
      <Button variant="outline" size="sm" disabled title="Upgrade to Starter to access PDF reports">
        <Download className="h-4 w-4 mr-1.5" />
        Download PDF
      </Button>
    );
  }

  return (
    <div className="flex items-center gap-2">
      <Button
        variant="outline"
        size="sm"
        onClick={handleDownload}
        disabled={!hasPdf || isDownloading}
      >
        <Download className="h-4 w-4 mr-1.5" />
        {isDownloading ? "Downloading..." : "Download PDF"}
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={handleRegenerate}
        disabled={isRegenerating}
      >
        <RefreshCw className={`h-4 w-4 mr-1.5 ${isRegenerating ? "animate-spin" : ""}`} />
        {isRegenerating ? "Generating..." : "Regenerate"}
      </Button>
    </div>
  );
}
```

- [ ] **Step 4: Add PDF button to audit results page**

In `apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx`, add the import at the top (after the existing imports):

```typescript
import { PdfDownloadButton } from "@/components/dashboard/pdf-download-button";
```

Then, inside the returned JSX of the completed audit view, add the PDF buttons after the `<Badge>` for `business_type` (after line 151, where the business_type badge is rendered). Add this block:

```tsx
      {/* PDF Download */}
      <div className="flex justify-end">
        <PdfDownloadButton
          projectId={projectId}
          auditId={auditId}
          hasPdf={!!audit.pdf_path}
          plan={audit.plan || "free"}
          onRegenerated={(path) => setAudit({ ...audit, pdf_path: path })}
        />
      </div>
```

Note: `audit.plan` may not be available on the audit object. We need the user's plan. A simpler approach is to use the usage endpoint data. For now, the component will work — if the user is on a Free plan and clicks, the API will return 403 and the error handler will catch it. The `hasPdf` prop correctly disables the download button when no PDF exists.

Replace the `plan={audit.plan || "free"}` with a hardcoded approach — since the API handles gating, the button is mostly cosmetic:

```tsx
          plan="starter"
```

This means the buttons always render enabled (non-free appearance), and the API enforces the actual plan check. This is simpler and avoids fetching usage data just for the button.

- [ ] **Step 5: Commit**

```bash
git add apps/web/lib/types.ts apps/web/lib/api-client.ts apps/web/components/dashboard/pdf-download-button.tsx "apps/web/app/dashboard/projects/[id]/audits/[auditId]/page.tsx"
git commit -m "feat(web): add PDF download and regenerate buttons to audit results page"
```

---

## Task 10: Frontend — Branding Settings Page

**Files:**
- Create: `apps/web/app/dashboard/settings/branding/page.tsx`
- Modify: `apps/web/lib/types.ts`
- Modify: `apps/web/lib/api-client.ts`

**Important:** Before writing any Next.js code, check `node_modules/next/dist/docs/` for any relevant breaking changes in Next.js 16.

- [ ] **Step 1: Add BrandingSettings type and API methods**

In `apps/web/lib/types.ts`, add at the end:

```typescript
export interface BrandingSettings {
  company_name: string | null;
  logo_path: string | null;
  primary_color: string | null;
  footer_text: string | null;
}
```

In `apps/web/lib/api-client.ts`, add to the `ApiClient` class:

```typescript
  // Branding
  async getBranding(token: string) {
    return this.fetch<BrandingSettings>("/api/v1/branding", { token });
  }

  async updateBranding(token: string, data: Partial<BrandingSettings>) {
    return this.fetch<BrandingSettings>("/api/v1/branding", {
      method: "PUT",
      body: JSON.stringify(data),
      token,
    });
  }

  async uploadLogo(token: string, file: File) {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch(`${this.baseUrl}/api/v1/branding/logo`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      body: formData,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: "Upload failed" }));
      throw new Error(error.detail || `HTTP ${response.status}`);
    }
    return response.json() as Promise<{ logo_path: string }>;
  }
```

Also update the import line at the top of `api-client.ts`:

```typescript
import type { Project, Audit, AuditDetail, Usage, CheckoutResponse, BrandingSettings } from "./types";
```

- [ ] **Step 2: Create branding settings page**

```tsx
// apps/web/app/dashboard/settings/branding/page.tsx
"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import { api } from "@/lib/api-client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Skeleton } from "@/components/ui/skeleton";

export default function BrandingSettingsPage() {
  const { getToken } = useAuth();
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const [companyName, setCompanyName] = useState("");
  const [primaryColor, setPrimaryColor] = useState("#2563eb");
  const [footerText, setFooterText] = useState("");
  const [logoPath, setLogoPath] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const token = await getToken();
        if (!token) return;
        const data = await api.getBranding(token);
        setCompanyName(data.company_name || "");
        setPrimaryColor(data.primary_color || "#2563eb");
        setFooterText(data.footer_text || "");
        setLogoPath(data.logo_path);
      } catch (e: any) {
        if (e.message?.includes("403")) {
          setError("White-label branding is only available on the Agency plan.");
        } else {
          setError("Failed to load branding settings.");
        }
      } finally {
        setIsLoading(false);
      }
    }
    load();
  }, [getToken]);

  async function handleSave() {
    setIsSaving(true);
    setError(null);
    setSuccess(false);
    try {
      const token = await getToken();
      if (!token) return;
      await api.updateBranding(token, {
        company_name: companyName || null,
        primary_color: primaryColor || null,
        footer_text: footerText || null,
      });
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    } catch (e: any) {
      setError(e.message || "Failed to save.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleLogoUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const token = await getToken();
      if (!token) return;
      const result = await api.uploadLogo(token, file);
      setLogoPath(result.logo_path);
    } catch (err: any) {
      setError(err.message || "Logo upload failed.");
    }
  }

  if (isLoading) {
    return (
      <div className="space-y-6">
        <Skeleton className="h-7 w-48" />
        <Skeleton className="h-64 rounded-xl" />
      </div>
    );
  }

  if (error && error.includes("Agency")) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Report Branding</h1>
        <Card>
          <CardContent className="py-12 text-center">
            <p className="text-muted-foreground">{error}</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Report Branding</h1>
      <Card>
        <CardHeader>
          <CardTitle className="text-base">White-Label Settings</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="logo">Logo (PNG or JPG, max 2MB)</Label>
            <Input id="logo" type="file" accept="image/png,image/jpeg" onChange={handleLogoUpload} />
            {logoPath && (
              <p className="text-xs text-muted-foreground">Current: {logoPath}</p>
            )}
          </div>

          <div className="space-y-2">
            <Label htmlFor="company-name">Company Name</Label>
            <Input
              id="company-name"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              placeholder="Your Agency Name"
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="primary-color">Primary Color</Label>
            <div className="flex items-center gap-2">
              <input
                type="color"
                value={primaryColor}
                onChange={(e) => setPrimaryColor(e.target.value)}
                className="h-9 w-9 rounded border cursor-pointer"
              />
              <Input
                id="primary-color"
                value={primaryColor}
                onChange={(e) => setPrimaryColor(e.target.value)}
                placeholder="#2563eb"
                className="w-28"
              />
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="footer-text">Footer Text</Label>
            <Input
              id="footer-text"
              value={footerText}
              onChange={(e) => setFooterText(e.target.value)}
              placeholder="Powered by Your Agency"
            />
          </div>

          {error && !error.includes("Agency") && (
            <p className="text-sm text-destructive">{error}</p>
          )}
          {success && (
            <p className="text-sm text-geo-success">Settings saved successfully.</p>
          )}

          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? "Saving..." : "Save Branding"}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add apps/web/lib/types.ts apps/web/lib/api-client.ts apps/web/app/dashboard/settings/branding/page.tsx
git commit -m "feat(web): add branding settings page for Agency plan white-label config"
```

---

## Task 11: Project Branding Override Endpoint

**Files:**
- Modify: `apps/api/app/routers/reports.py` (or create a separate route)
- Test: `apps/api/tests/test_branding.py` (append)

- [ ] **Step 1: Write failing test**

Append to `apps/api/tests/test_branding.py`:

```python
@pytest_asyncio.fixture
async def agency_project(db_session: AsyncSession, agency_user: User) -> Project:
    from app.models.project import Project
    p = Project(user_id=agency_user.id, name="Agency Site", domain="agency.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)
    return p


@pytest.mark.asyncio
async def test_put_project_branding_override(agency_client: AsyncClient, agency_project):
    response = await agency_client.put(
        f"/api/v1/projects/{agency_project.id}/branding",
        json={"company_name": "Client Corp", "primary_color": "#00ff00"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["branding_overrides"]["company_name"] == "Client Corp"


@pytest.mark.asyncio
async def test_project_branding_forbidden_for_free(client: AsyncClient, db_session):
    from app.models.project import Project
    from app.models.user import User

    # client fixture uses free-plan test_user
    result = await db_session.execute(
        select(User).where(User.clerk_id == "user_test_123")
    )
    user = result.scalar_one()
    p = Project(user_id=user.id, name="Free Site", domain="free.com")
    db_session.add(p)
    await db_session.commit()
    await db_session.refresh(p)

    response = await client.put(
        f"/api/v1/projects/{p.id}/branding",
        json={"company_name": "Nope"},
    )
    assert response.status_code == 403
```

Also add the missing import at the top of test_branding.py:

```python
from sqlalchemy import select
from app.models.project import Project
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd apps/api && python -m pytest tests/test_branding.py::test_put_project_branding_override -v`
Expected: FAIL — 404 (route doesn't exist)

- [ ] **Step 3: Add project branding endpoint to projects router**

In `apps/api/app/routers/projects.py`, add the import:

```python
from app.schemas.branding import BrandingUpdate
from app.services import branding_service
```

Add the endpoint at the end of the file:

```python
@router.put("/{project_id}/branding")
async def update_project_branding(
    project_id: uuid.UUID,
    data: BrandingUpdate,
    user: CurrentUser,
    db: AsyncSession = Depends(get_db),
):
    branding_service._require_agency(user)
    project = await project_service.get_project(db, user, str(project_id))
    overrides = project.branding_overrides or {}
    if data.company_name is not None:
        overrides["company_name"] = data.company_name
    if data.primary_color is not None:
        overrides["primary_color"] = data.primary_color
    if data.footer_text is not None:
        overrides["footer_text"] = data.footer_text
    project.branding_overrides = overrides
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(project, "branding_overrides")
    await db.commit()
    await db.refresh(project)
    return project
```

Also add `branding_overrides` to `ProjectResponse` schema. In `apps/api/app/schemas/project.py`, add:

```python
    branding_overrides: Optional[dict] = None
```

(with `Optional` imported from `typing`)

- [ ] **Step 4: Run tests**

Run: `cd apps/api && python -m pytest tests/test_branding.py -v`
Expected: All PASSED

- [ ] **Step 5: Commit**

```bash
git add apps/api/app/routers/projects.py apps/api/app/schemas/project.py apps/api/tests/test_branding.py
git commit -m "feat(api): add project-level branding override endpoint (Agency only)"
```

---

## Task 12: Final Integration Test & Verification

**Files:**
- Test: `apps/api/tests/test_reports.py` (append)

- [ ] **Step 1: Write integration test for full flow**

Append to `apps/api/tests/test_reports.py`:

```python
@pytest.mark.asyncio
async def test_full_pdf_flow_regenerate_then_download(starter_client, starter_audit, starter_project, tmp_path):
    """Integration: regenerate → download → verify PDF content."""
    with patch("app.services.report_service.settings") as mock_settings:
        mock_settings.data_dir = str(tmp_path)

        # Regenerate
        regen_resp = await starter_client.post(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report/regenerate"
        )
        assert regen_resp.status_code == 200
        pdf_path = regen_resp.json()["pdf_path"]
        assert pdf_path.endswith(".pdf")

        # Download
        dl_resp = await starter_client.get(
            f"/api/v1/projects/{starter_project.id}/audits/{starter_audit.id}/report"
        )
        assert dl_resp.status_code == 200
        assert dl_resp.headers["content-type"] == "application/pdf"
        assert len(dl_resp.content) > 1000

        # Verify PDF on disk
        import os
        abs_path = os.path.join(str(tmp_path), pdf_path)
        assert os.path.exists(abs_path)
        with open(abs_path, "rb") as f:
            assert f.read(5) == b"%PDF-"


@pytest.mark.asyncio
async def test_regenerate_pending_audit_fails(starter_client, starter_project, db_session, starter_user):
    pending_audit = Audit(
        user_id=starter_user.id,
        project_id=starter_project.id,
        url="https://starter.com/pending",
        status=AuditStatus.pending,
    )
    db_session.add(pending_audit)
    await db_session.commit()
    await db_session.refresh(pending_audit)

    response = await starter_client.post(
        f"/api/v1/projects/{starter_project.id}/audits/{pending_audit.id}/report/regenerate"
    )
    assert response.status_code == 400
    assert "completed" in response.json()["detail"].lower()
```

- [ ] **Step 2: Run all tests**

Run: `cd apps/api && python -m pytest tests/ -v`
Expected: All PASSED

Run: `cd packages/geo-core && python -m pytest tests/test_pdf_generator.py -v`
Expected: All PASSED

- [ ] **Step 3: Commit**

```bash
git add apps/api/tests/test_reports.py
git commit -m "test: add integration tests for full PDF regenerate-download flow"
```

---

Plan complete and saved to `docs/superpowers/plans/2026-04-06-pdf-reports.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
