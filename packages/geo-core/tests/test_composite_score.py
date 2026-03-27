from geo_core.scoring.composite import calculate_composite_score


def test_perfect_score():
    scores = {
        "citability": 100.0,
        "content_quality": 100.0,
        "crawlers": 100.0,
        "brand_mentions": 100.0,
    }
    assert calculate_composite_score(scores) == 100.0


def test_zero_score():
    scores = {
        "citability": 0.0,
        "content_quality": 0.0,
        "crawlers": 0.0,
        "brand_mentions": 0.0,
    }
    assert calculate_composite_score(scores) == 0.0


def test_weighted_calculation():
    scores = {
        "citability": 80.0,      # 30% -> 24
        "content_quality": 60.0,  # 30% -> 18
        "crawlers": 100.0,       # 20% -> 20
        "brand_mentions": 40.0,  # 20% -> 8
    }
    # Expected: 24 + 18 + 20 + 8 = 70.0
    assert calculate_composite_score(scores) == 70.0


def test_partial_scores_normalize():
    scores = {
        "citability": 80.0,
        "crawlers": 100.0,
    }
    # Only citability (0.30) and crawlers (0.20) available
    # (80*0.30 + 100*0.20) / 0.50 = (24+20)/0.50 = 88.0
    assert calculate_composite_score(scores) == 88.0


def test_empty_scores():
    assert calculate_composite_score({}) == 0.0
