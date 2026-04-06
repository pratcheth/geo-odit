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
