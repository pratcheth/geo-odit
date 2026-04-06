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
