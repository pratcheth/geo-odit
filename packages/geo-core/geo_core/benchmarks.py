"""
Static industry benchmark averages for GEO audit scores.
Values are estimates based on typical content quality across business types.
Each dimension has: avg (industry average), good (target score), label (Bulgarian display text).
"""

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

__all__ = ["get_benchmarks"]


def get_benchmarks(business_type: str) -> dict:
    """Return benchmark averages for a given business type. Falls back to Generic."""
    return BENCHMARKS.get(business_type, BENCHMARKS["Generic"])
