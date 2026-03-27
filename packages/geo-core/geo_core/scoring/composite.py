from geo_core.scoring.weights import WEIGHTS


def calculate_composite_score(scores: dict[str, float]) -> float:
    """Calculate weighted composite GEO score (0-100)."""
    total = 0.0
    total_weight = 0.0

    for key, weight in WEIGHTS.items():
        if key in scores and scores[key] is not None:
            total += scores[key] * weight
            total_weight += weight

    if total_weight == 0:
        return 0.0

    # Normalize if some analyzers didn't run
    return round(total / total_weight, 1)
