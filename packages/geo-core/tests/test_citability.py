import pytest
from geo_core.analyzers.citability import CitabilityAnalyzer, OPTIMAL_MIN_WORDS, OPTIMAL_MAX_WORDS


@pytest.fixture
def analyzer():
    return CitabilityAnalyzer()


def _make_html(word_counts: list[int]) -> str:
    paragraphs = []
    for wc in word_counts:
        text = " ".join(["word"] * wc)
        paragraphs.append(f"<p>{text}</p>")
    return f"<html><body>{''.join(paragraphs)}</body></html>"


@pytest.mark.asyncio
async def test_optimal_passage_scores_100(analyzer):
    html = _make_html([150])  # In optimal range
    result = await analyzer.analyze("https://example.com", html)
    assert result.score == 100.0
    assert result.findings["optimal_passages"] == 1


@pytest.mark.asyncio
async def test_short_passage_scores_lower(analyzer):
    html = _make_html([50])
    result = await analyzer.analyze("https://example.com", html)
    assert result.score < 80.0


@pytest.mark.asyncio
async def test_no_content_scores_zero(analyzer):
    html = "<html><body><p>Short.</p></body></html>"
    result = await analyzer.analyze("https://example.com", html)
    assert result.score == 0.0
    assert len(result.recommendations) > 0


@pytest.mark.asyncio
async def test_mixed_passages(analyzer):
    html = _make_html([150, 50, 200])
    result = await analyzer.analyze("https://example.com", html)
    assert 0 < result.score < 100
    assert result.findings["total_passages"] == 3
    assert result.findings["optimal_passages"] == 1
