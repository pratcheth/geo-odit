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
