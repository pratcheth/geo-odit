from geo_core.analyzers.base import AnalyzerResult, BaseAnalyzer
from geo_core.utils.fetcher import fetch_robots_txt

AI_CRAWLERS = {
    "GPTBot": "OpenAI (ChatGPT)",
    "ChatGPT-User": "ChatGPT Browse",
    "Google-Extended": "Google AI / Gemini",
    "Googlebot": "Google Search",
    "anthropic-ai": "Anthropic (Claude)",
    "ClaudeBot": "Claude",
    "Claude-Web": "Claude Web",
    "PerplexityBot": "Perplexity",
    "Bytespider": "ByteDance",
    "CCBot": "Common Crawl",
    "FacebookBot": "Meta",
    "Applebot-Extended": "Apple Intelligence",
    "cohere-ai": "Cohere",
    "Amazonbot": "Amazon Alexa",
}


def parse_robots_txt(content: str) -> dict[str, bool]:
    """Parse robots.txt and return crawler access status."""
    access = {}
    current_agent = None
    lines = content.strip().split("\n")

    for line in lines:
        line = line.strip()
        if line.startswith("#") or not line:
            continue

        if line.lower().startswith("user-agent:"):
            current_agent = line.split(":", 1)[1].strip()
        elif line.lower().startswith("disallow:") and current_agent:
            path = line.split(":", 1)[1].strip()
            if path == "/" or path == "/*":
                # Check if this agent is one we track
                if current_agent in AI_CRAWLERS:
                    access[current_agent] = False
                elif current_agent == "*":
                    # Wildcard blocks all unspecified crawlers
                    for crawler in AI_CRAWLERS:
                        if crawler not in access:
                            access[crawler] = False
        elif line.lower().startswith("allow:") and current_agent:
            if current_agent in AI_CRAWLERS:
                access[current_agent] = True

    return access


class CrawlerAnalyzer(BaseAnalyzer):
    async def analyze(self, url: str, html: str, **kwargs) -> AnalyzerResult:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc

        robots_content = await fetch_robots_txt(domain)

        if robots_content is None:
            return AnalyzerResult(
                score=50.0,
                findings={
                    "robots_txt_found": False,
                    "crawlers": {name: {"allowed": True, "label": label}
                                 for name, label in AI_CRAWLERS.items()},
                },
                recommendations=[
                    "No robots.txt found. Create one to explicitly manage AI crawler access.",
                    "Consider allowing GPTBot, ClaudeBot, and PerplexityBot for maximum AI visibility.",
                ],
            )

        access = parse_robots_txt(robots_content)

        crawler_status = {}
        allowed_count = 0
        for name, label in AI_CRAWLERS.items():
            is_allowed = access.get(name, True)  # Default: allowed if not mentioned
            crawler_status[name] = {"allowed": is_allowed, "label": label}
            if is_allowed:
                allowed_count += 1

        total = len(AI_CRAWLERS)
        score = (allowed_count / total) * 100 if total > 0 else 0

        recommendations = []
        blocked = [f"{v['label']} ({k})" for k, v in crawler_status.items() if not v["allowed"]]
        if blocked:
            recommendations.append(
                f"Blocked AI crawlers: {', '.join(blocked)}. "
                "Consider allowing them to improve AI search visibility."
            )

        return AnalyzerResult(
            score=round(score, 1),
            findings={
                "robots_txt_found": True,
                "allowed_count": allowed_count,
                "blocked_count": total - allowed_count,
                "crawlers": crawler_status,
            },
            recommendations=recommendations,
        )
