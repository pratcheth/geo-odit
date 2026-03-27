from dataclasses import dataclass


@dataclass
class ActionItem:
    priority: str  # "high", "medium", "low"
    category: str
    action: str
    impact: str


def generate_action_plan(
    citability_result: dict,
    crawler_result: dict,
    brand_result: dict,
    content_result: dict,
) -> list[dict]:
    """Generate prioritized action plan from analyzer results."""
    items = []

    # Collect all recommendations with priority
    for rec in citability_result.get("recommendations", []):
        items.append({
            "priority": "high",
            "category": "citability",
            "action": rec,
            "impact": "Directly improves AI citation likelihood",
        })

    for rec in crawler_result.get("recommendations", []):
        items.append({
            "priority": "high",
            "category": "crawlers",
            "action": rec,
            "impact": "Enables AI crawlers to index your content",
        })

    for rec in content_result.get("recommendations", []):
        items.append({
            "priority": "medium",
            "category": "content_quality",
            "action": rec,
            "impact": "Improves content structure for AI understanding",
        })

    for rec in brand_result.get("recommendations", []):
        items.append({
            "priority": "medium",
            "category": "brand_mentions",
            "action": rec,
            "impact": "Increases brand authority signals for AI",
        })

    # Sort: high first, then medium, then low
    priority_order = {"high": 0, "medium": 1, "low": 2}
    items.sort(key=lambda x: priority_order.get(x["priority"], 99))

    return items
