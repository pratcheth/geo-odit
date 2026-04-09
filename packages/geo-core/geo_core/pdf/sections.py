"""PDF section builders for GEO audit reports.

Each public function returns a list[Flowable] that can be assembled
by the main document generator (Task 4).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from xml.sax.saxutils import escape as _xml_escape


def _esc(text: Any) -> str:
    """XML-escape user-generated text before interpolating into a Paragraph.

    ReportLab's Paragraph treats `<...>` as mini-HTML — raw content from
    Claude may include literal `<link rel='canonical'>`, `<script>`, etc.,
    which crashes paraparser with "invalid attribute name" errors. Always
    escape any user-content substring before embedding it in a markup string.
    """
    return _xml_escape(str(text or ""), {'"': "&quot;", "'": "&#39;"})

from reportlab.lib import colors
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.platypus import (
    Flowable,
    Image,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from geo_core.pdf.charts import build_platform_bar_chart, build_radar_chart
from geo_core.pdf.styles import (
    MARGIN,
    PAGE_WIDTH,
    COLOR_EXCELLENT,
    COLOR_GOOD,
    COLOR_FAIR,
    COLOR_POOR,
    DEFAULT_COMPANY_NAME,
    DEFAULT_FOOTER_TEXT,
    DEFAULT_PRIMARY_COLOR,
    PRIORITY_COLORS,
    SEVERITY_COLORS,
    STYLE_BODY,
    STYLE_FOOTER,
    STYLE_H1,
    UNICODE_FONT,
    UNICODE_FONT_BOLD,
    STYLE_H2,
    STYLE_SMALL,
    STYLE_TITLE,
    score_color,
    score_label,
)

CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN

# Severity ordering for sort key
_SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
_PRIORITY_ORDER = {"high": 0, "medium": 1, "low": 2}

# Dimension definitions
_DIMENSIONS = [
    ("Citability", "citability_score", 0.25, "How often AI cites your content as a source."),
    ("Brand", "brand_score", 0.20, "Brand recognition and entity consistency across the web."),
    ("E-E-A-T", "eeat_score", 0.20, "Experience, Expertise, Authoritativeness, and Trust signals."),
    ("Technical", "technical_score", 0.15, "Technical accessibility and crawlability for AI agents."),
    ("Schema", "schema_score", 0.10, "Structured data completeness and correctness."),
    ("Platform", "platform_score", 0.10, "Readiness across specific AI platforms."),
]

_PLATFORM_LABEL_MAP = {
    "chatgpt": "ChatGPT",
    "perplexity": "Perplexity",
    "google_aio": "Google AI Overviews",
    "gemini": "Gemini",
    "bing_copilot": "Bing Copilot",
    "claude": "Claude",
}

_SCORE_LEGEND = [
    (75, 100, COLOR_EXCELLENT, "Excellent — AI agents cite you regularly"),
    (50, 74, COLOR_GOOD, "Good — Solid GEO presence with room to grow"),
    (25, 49, COLOR_FAIR, "Needs Work — Limited AI visibility"),
    (0, 24, COLOR_POOR, "Poor — Rarely cited by AI"),
]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _resolve_branding(branding: dict | None) -> dict:
    """Fill missing branding fields with platform defaults."""
    b = branding or {}
    return {
        "company_name": b.get("company_name") or DEFAULT_COMPANY_NAME,
        "primary_color": b.get("primary_color") or "#2563eb",
        "footer_text": b.get("footer_text") or DEFAULT_FOOTER_TEXT,
        "logo_path": b.get("logo_path"),
    }


def _format_date(value: str | datetime | None) -> str:
    """Convert an ISO date string or datetime object to 'Month DD, YYYY'."""
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            # Strip trailing Z and parse
            clean = value.replace("Z", "+00:00")
            dt = datetime.fromisoformat(clean)
        except ValueError:
            return value
    else:
        dt = value
    return dt.strftime("%B %d, %Y")


def _primary_hex_color(branding: dict) -> HexColor:
    """Return a HexColor from the branding primary_color string."""
    raw = branding.get("primary_color") or "#2563eb"
    try:
        return HexColor(raw)
    except Exception:
        return DEFAULT_PRIMARY_COLOR


def _cell_style(color: HexColor) -> list:
    """Return TableStyle commands to color a single data cell [0,0]."""
    return [
        ("BACKGROUND", (0, 0), (0, 0), color),
        ("TEXTCOLOR", (0, 0), (0, 0), colors.white),
    ]


# ---------------------------------------------------------------------------
# 1. Cover page
# ---------------------------------------------------------------------------


def build_cover(audit_data: dict, branding: dict | None = None) -> list[Flowable]:
    """Cover page: logo/company name, GEO score, URL, date, business type, PageBreak."""
    b = _resolve_branding(branding)
    primary = _primary_hex_color(b)
    flowables: list[Flowable] = []

    flowables.append(Spacer(1, 20 * mm))

    # Logo or company name
    logo_path = b.get("logo_path")
    if logo_path:
        try:
            img = Image(logo_path, width=50 * mm, height=15 * mm)
            img.hAlign = "CENTER"
            flowables.append(img)
        except Exception:
            flowables.append(Paragraph(_esc(b["company_name"]), STYLE_TITLE))
    else:
        flowables.append(Paragraph(_esc(b["company_name"]), STYLE_TITLE))

    flowables.append(Spacer(1, 8 * mm))

    # Report title
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER

    subtitle_style = ParagraphStyle(
        "Subtitle",
        fontName=UNICODE_FONT,
        fontSize=14,
        leading=18,
        alignment=TA_CENTER,
        textColor=HexColor("#6b7280"),
        spaceAfter=10 * mm,
    )
    flowables.append(Paragraph("GEO Readiness Report", subtitle_style))

    # GEO score — large, color-coded
    geo_score = float(audit_data.get("geo_score") or 0)
    score_c = score_color(geo_score)
    label = score_label(geo_score)

    score_style = ParagraphStyle(
        "ScoreBig",
        fontName=UNICODE_FONT_BOLD,
        fontSize=72,
        leading=80,
        alignment=TA_CENTER,
        textColor=score_c,
        spaceAfter=2 * mm,
    )
    flowables.append(Paragraph(f"{int(geo_score)}", score_style))

    label_style = ParagraphStyle(
        "ScoreLabel",
        fontName=UNICODE_FONT_BOLD,
        fontSize=16,
        leading=20,
        alignment=TA_CENTER,
        textColor=score_c,
        spaceAfter=8 * mm,
    )
    flowables.append(Paragraph(label, label_style))

    # URL
    url = audit_data.get("url") or ""
    if url:
        url_style = ParagraphStyle(
            "URL",
            fontName=UNICODE_FONT,
            fontSize=11,
            leading=14,
            alignment=TA_CENTER,
            textColor=primary,
            spaceAfter=4 * mm,
        )
        flowables.append(Paragraph(_esc(url), url_style))

    # Date
    completed_at = audit_data.get("completed_at")
    date_str = _format_date(completed_at)
    if date_str:
        flowables.append(Paragraph(date_str, _centered_small()))

    # Business type badge
    business_type = audit_data.get("business_type") or ""
    if business_type:
        badge_data = [[Paragraph(f"  {_esc(business_type)}  ", _white_para())]]
        badge_table = Table(badge_data, hAlign="CENTER")
        badge_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), primary),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("ROUNDEDCORNERS", [4]),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ])
        )
        flowables.append(Spacer(1, 4 * mm))
        flowables.append(badge_table)

    flowables.append(PageBreak())
    return flowables


def _centered_small():
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER

    return ParagraphStyle(
        "SmallCenter",
        fontName=UNICODE_FONT,
        fontSize=9,
        leading=12,
        alignment=TA_CENTER,
        textColor=HexColor("#6b7280"),
        spaceAfter=3 * mm,
    )


def _white_para():
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.enums import TA_CENTER

    return ParagraphStyle(
        "WhitePara",
        fontName=UNICODE_FONT_BOLD,
        fontSize=10,
        leading=13,
        alignment=TA_CENTER,
        textColor=colors.white,
    )


# ---------------------------------------------------------------------------
# 2. Executive Summary
# ---------------------------------------------------------------------------


def build_executive_summary(audit_data: dict, branding: dict | None = None) -> list[Flowable]:
    """H1, paragraph with score/rating/business type, top 3 benchmark highlights."""
    b = _resolve_branding(branding)
    flowables: list[Flowable] = []

    flowables.append(Paragraph("Executive Summary", STYLE_H1))

    geo_score = float(audit_data.get("geo_score") or 0)
    label = score_label(geo_score)
    business_type = _esc(audit_data.get("business_type") or "your business")
    url = _esc(audit_data.get("url") or "the audited site")

    summary_text = (
        f"<b>{url}</b> achieved a GEO Readiness Score of <b>{int(geo_score)}/100</b> "
        f"({label}). This assessment evaluates how well {business_type} content is "
        f"positioned to be discovered, cited, and recommended by AI-powered search "
        f"engines and conversational assistants."
    )
    flowables.append(Paragraph(summary_text, STYLE_BODY))
    flowables.append(Spacer(1, 4 * mm))

    # Top 3 dimension highlights
    scores_by_dim = []
    for dim_name, field, _weight, _desc in _DIMENSIONS:
        val = audit_data.get(field)
        if val is not None:
            scores_by_dim.append((dim_name, float(val)))

    if scores_by_dim:
        flowables.append(Paragraph("Top Benchmark Highlights", STYLE_H2))
        top3 = sorted(scores_by_dim, key=lambda x: x[1], reverse=True)[:3]
        for dim_name, val in top3:
            lbl = score_label(val)
            c = score_color(val)
            hex_str = c.hexval().replace("0x", "#")
            text = f'<font color="{hex_str}"><b>{dim_name}</b>: {int(val)}/100 — {lbl}</font>'
            flowables.append(Paragraph(text, STYLE_BODY))

    return flowables


# ---------------------------------------------------------------------------
# 3. Score Breakdown
# ---------------------------------------------------------------------------


def build_score_breakdown(audit_data: dict, branding: dict | None = None) -> list[Flowable]:
    """H1, 6-dimension table with color-coded scores, radar chart, benchmark context, PageBreak."""
    b = _resolve_branding(branding)
    primary = _primary_hex_color(b)
    flowables: list[Flowable] = []

    flowables.append(Paragraph("Score Breakdown", STYLE_H1))

    # Build table data
    header = [
        Paragraph("<b>Dimension</b>", STYLE_SMALL),
        Paragraph("<b>Score</b>", STYLE_SMALL),
        Paragraph("<b>Weight</b>", STYLE_SMALL),
        Paragraph("<b>Rating</b>", STYLE_SMALL),
        Paragraph("<b>Description</b>", STYLE_SMALL),
    ]
    rows = [header]
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f3f4f6")),
        ("FONTNAME", (0, 0), (-1, 0), UNICODE_FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#e5e7eb")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]

    for row_idx, (dim_name, field, weight, desc) in enumerate(
        _DIMENSIONS, start=1
    ):
        val = float(audit_data.get(field) or 0)
        lbl = score_label(val)
        c = score_color(val)
        score_para = Paragraph(
            f'<font color="{c.hexval().replace("0x","#")}"><b>{int(val)}</b></font>',
            STYLE_SMALL,
        )
        rows.append(
            [
                Paragraph(dim_name, STYLE_SMALL),
                score_para,
                Paragraph(f"{int(weight * 100)}%", STYLE_SMALL),
                Paragraph(lbl, STYLE_SMALL),
                Paragraph(desc, STYLE_SMALL),
            ]
        )
        style_cmds.append(
            ("BACKGROUND", (1, row_idx), (1, row_idx), c)
        )
        style_cmds.append(
            ("TEXTCOLOR", (1, row_idx), (1, row_idx), colors.white)
        )

    col_widths = [
        CONTENT_WIDTH * 0.15,
        CONTENT_WIDTH * 0.10,
        CONTENT_WIDTH * 0.10,
        CONTENT_WIDTH * 0.12,
        CONTENT_WIDTH * 0.53,
    ]
    tbl = Table(rows, colWidths=col_widths)
    tbl.setStyle(TableStyle(style_cmds))
    flowables.append(tbl)
    flowables.append(Spacer(1, 6 * mm))

    # Radar chart
    radar_scores = {}
    for dim_name, field, _weight, _desc in _DIMENSIONS:
        val = audit_data.get(field)
        if val is not None:
            radar_scores[dim_name] = float(val)

    if radar_scores:
        drawing = build_radar_chart(radar_scores, primary_color=primary)
        drawing.hAlign = "CENTER"
        flowables.append(drawing)
        flowables.append(Spacer(1, 4 * mm))

    # Benchmark context per dimension
    flowables.append(Paragraph("Dimension Context", STYLE_H2))
    for dim_name, field, weight, desc in _DIMENSIONS:
        val = float(audit_data.get(field) or 0)
        flowables.append(
            Paragraph(
                f"<b>{dim_name} ({int(weight*100)}%)</b> — Score: {int(val)}/100. {desc}",
                STYLE_BODY,
            )
        )

    flowables.append(PageBreak())
    return flowables


# ---------------------------------------------------------------------------
# 4. Platform Readiness
# ---------------------------------------------------------------------------


def build_platform_readiness(audit_data: dict, branding: dict | None = None) -> list[Flowable]:
    """H1, horizontal bar chart from platform_breakdown. Empty list if no platform data."""
    platform_breakdown = audit_data.get("platform_breakdown") or {}
    if not platform_breakdown:
        return []

    b = _resolve_branding(branding)
    flowables: list[Flowable] = []

    flowables.append(Paragraph("Platform Readiness", STYLE_H1))
    flowables.append(
        Paragraph(
            "How well your content is optimized for each AI platform's citation and recommendation patterns.",
            STYLE_BODY,
        )
    )
    flowables.append(Spacer(1, 4 * mm))

    # Map raw keys to friendly labels
    labeled: dict[str, float] = {}
    for key, val in platform_breakdown.items():
        friendly = _PLATFORM_LABEL_MAP.get(key, key)
        labeled[friendly] = float(val)

    bar_chart = build_platform_bar_chart(labeled, width=int(CONTENT_WIDTH))
    bar_chart.hAlign = "LEFT"
    flowables.append(bar_chart)

    flowables.append(PageBreak())
    return flowables


# ---------------------------------------------------------------------------
# 5. Issues section
# ---------------------------------------------------------------------------


def build_issues_section(issues: list[dict]) -> list[Flowable]:
    """H1, table sorted by severity (CRITICAL→LOW). Empty list if no issues."""
    if not issues:
        return []

    flowables: list[Flowable] = []
    flowables.append(Paragraph("Issues Found", STYLE_H1))
    flowables.append(
        Paragraph(
            "Issues are sorted by severity. Address CRITICAL and HIGH items first for the greatest impact on AI visibility.",
            STYLE_BODY,
        )
    )
    flowables.append(Spacer(1, 4 * mm))

    sorted_issues = sorted(
        issues,
        key=lambda x: _SEVERITY_ORDER.get(str(x.get("severity") or "LOW").upper(), 99),
    )

    header = [
        Paragraph("<b>Severity</b>", STYLE_SMALL),
        Paragraph("<b>Category</b>", STYLE_SMALL),
        Paragraph("<b>Issue</b>", STYLE_SMALL),
        Paragraph("<b>Recommended Fix</b>", STYLE_SMALL),
    ]
    rows = [header]
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), HexColor("#f3f4f6")),
        ("FONTNAME", (0, 0), (-1, 0), UNICODE_FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#e5e7eb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]

    for row_idx, issue in enumerate(sorted_issues, start=1):
        severity = str(issue.get("severity") or "LOW").upper()
        sev_color = SEVERITY_COLORS.get(severity, HexColor("#9ca3af"))
        category = str(issue.get("category") or "").replace("_", " ").title()
        title = _esc(issue.get("title"))
        desc = _esc(issue.get("description"))
        fix = _esc(issue.get("fix"))

        issue_text = f"<b>{title}</b><br/>{desc}" if desc else f"<b>{title}</b>"

        rows.append(
            [
                Paragraph(_esc(severity), STYLE_SMALL),
                Paragraph(_esc(category), STYLE_SMALL),
                Paragraph(issue_text, STYLE_SMALL),
                Paragraph(fix, STYLE_SMALL),
            ]
        )
        style_cmds.append(
            ("BACKGROUND", (0, row_idx), (0, row_idx), sev_color)
        )
        style_cmds.append(
            ("TEXTCOLOR", (0, row_idx), (0, row_idx), colors.white)
        )
        style_cmds.append(
            ("FONTNAME", (0, row_idx), (0, row_idx), UNICODE_FONT_BOLD)
        )

    col_widths = [
        CONTENT_WIDTH * 0.12,
        CONTENT_WIDTH * 0.14,
        CONTENT_WIDTH * 0.40,
        CONTENT_WIDTH * 0.34,
    ]
    tbl = Table(rows, colWidths=col_widths)
    tbl.setStyle(TableStyle(style_cmds))
    flowables.append(tbl)

    return flowables


# ---------------------------------------------------------------------------
# 6. Action Plan
# ---------------------------------------------------------------------------


def build_action_plan(actions: list[dict]) -> list[Flowable]:
    """H1, sorted by priority (high→low), each item with badge, title, impact, steps. Empty list if no actions."""
    if not actions:
        return []

    flowables: list[Flowable] = []
    flowables.append(Paragraph("Action Plan", STYLE_H1))
    flowables.append(
        Paragraph(
            "Prioritized recommendations to improve your GEO Readiness Score.",
            STYLE_BODY,
        )
    )
    flowables.append(Spacer(1, 4 * mm))

    sorted_actions = sorted(
        actions,
        key=lambda x: _PRIORITY_ORDER.get(str(x.get("priority") or "low").lower(), 99),
    )

    for action in sorted_actions:
        priority = str(action.get("priority") or "low").lower()
        p_color = PRIORITY_COLORS.get(priority, HexColor("#9ca3af"))
        title = _esc(action.get("title") or "Untitled Action")
        impact = _esc(action.get("impact") or "")
        steps = action.get("steps") or []

        hex_c = p_color.hexval().replace("0x", "#")
        header_text = (
            f'<font color="{hex_c}"><b>[{priority.upper()}]</b></font>  <b>{title}</b>'
        )
        flowables.append(Paragraph(header_text, STYLE_H2))

        if impact:
            flowables.append(Paragraph(f"<i>Impact: {impact}</i>", STYLE_BODY))

        if isinstance(steps, list):
            for i, step in enumerate(steps, start=1):
                flowables.append(Paragraph(f"{i}. {_esc(step)}", STYLE_BODY))
        elif isinstance(steps, str):
            flowables.append(Paragraph(_esc(steps), STYLE_BODY))

        flowables.append(Spacer(1, 3 * mm))

    flowables.append(PageBreak())
    return flowables


# ---------------------------------------------------------------------------
# 7. Glossary
# ---------------------------------------------------------------------------


def build_glossary(branding: dict | None = None) -> list[Flowable]:
    """H1, GEO explanation, 6 dimension descriptions with weights, score range legend, footer."""
    b = _resolve_branding(branding)
    flowables: list[Flowable] = []

    flowables.append(Paragraph("Glossary & Methodology", STYLE_H1))

    flowables.append(Paragraph("<b>What is GEO Readiness?</b>", STYLE_H2))
    flowables.append(
        Paragraph(
            "Generative Engine Optimization (GEO) measures how well your web content is "
            "positioned to be discovered, cited, and recommended by AI-powered search "
            "engines such as ChatGPT, Perplexity, Google AI Overviews, Gemini, and "
            "Bing Copilot. Unlike traditional SEO, GEO focuses on authority signals, "
            "structured data, and entity clarity that AI models use when deciding what "
            "to reference in their responses.",
            STYLE_BODY,
        )
    )
    flowables.append(Spacer(1, 4 * mm))

    # Dimension descriptions
    flowables.append(Paragraph("<b>Scoring Dimensions</b>", STYLE_H2))
    for dim_name, _field, weight, desc in _DIMENSIONS:
        flowables.append(
            Paragraph(
                f"<b>{dim_name} ({int(weight * 100)}%)</b> — {desc}",
                STYLE_BODY,
            )
        )
    flowables.append(Spacer(1, 4 * mm))

    # Score range legend
    flowables.append(Paragraph("<b>Score Range Legend</b>", STYLE_H2))
    legend_data = []
    legend_style_cmds = [
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#e5e7eb")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    for row_idx, (low, high, c, meaning) in enumerate(_SCORE_LEGEND):
        legend_data.append(
            [
                Paragraph(f"{low}–{high}", STYLE_SMALL),
                Paragraph(meaning, STYLE_SMALL),
            ]
        )
        legend_style_cmds.append(
            ("BACKGROUND", (0, row_idx), (0, row_idx), c)
        )
        legend_style_cmds.append(
            ("TEXTCOLOR", (0, row_idx), (0, row_idx), colors.white)
        )

    legend_tbl = Table(
        legend_data,
        colWidths=[CONTENT_WIDTH * 0.15, CONTENT_WIDTH * 0.85],
    )
    legend_tbl.setStyle(TableStyle(legend_style_cmds))
    flowables.append(legend_tbl)

    # Footer text
    flowables.append(Spacer(1, 8 * mm))
    flowables.append(Paragraph(b["footer_text"], STYLE_FOOTER))

    return flowables
