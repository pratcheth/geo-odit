import re
from bs4 import BeautifulSoup

AI_CRAWLERS = {
    "GPTBot": ["gptbot"],
    "OAI-SearchBot": ["oai-searchbot"],
    "ChatGPT-User": ["chatgpt-user"],
    "ClaudeBot": ["claudebot", "anthropic-ai"],
    "PerplexityBot": ["perplexitybot"],
    "Google-Extended": ["google-extended"],
    "Applebot-Extended": ["applebot-extended"],
    "Amazonbot": ["amazonbot"],
    "FacebookBot": ["facebookbot"],
    "CCBot": ["ccbot"],
    "Bytespider": ["bytespider"],
}


def _parse_robots(robots_txt: str) -> dict[str, bool]:
    """Parse robots.txt and return allowed status per AI crawler."""
    if not robots_txt:
        return {name: True for name in AI_CRAWLERS}

    allowed = {name: True for name in AI_CRAWLERS}
    lines = robots_txt.lower().splitlines()
    current_agents: list[str] = []

    for line in lines:
        line = line.strip()
        if line.startswith("user-agent:"):
            agent = line.split(":", 1)[1].strip()
            current_agents = [agent]
        elif line.startswith("disallow:") and current_agents:
            path = line.split(":", 1)[1].strip()
            if path == "/" or path == "":
                for name, aliases in AI_CRAWLERS.items():
                    if any(alias in current_agents or "*" in current_agents for alias in aliases):
                        if "*" in current_agents:
                            allowed = {n: False for n in AI_CRAWLERS}
                        else:
                            allowed[name] = False
        elif line == "":
            current_agents = []

    return allowed


def _check_ssr(html: str) -> bool:
    """Detect if page content is server-rendered (not JS-dependent)."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator=" ").strip()
    word_count = len(text.split())
    return word_count >= 3


def check_technical(robots_txt: str | None, headers: dict, html: str, url: str) -> dict:
    """Run deterministic technical checks. Returns pre_computed dict for Claude agents."""
    ai_crawlers_allowed = _parse_robots(robots_txt or "")

    h = {k.lower(): v for k, v in headers.items()}
    security_headers = {
        "https": url.startswith("https://"),
        "strict_transport_security": "strict-transport-security" in h,
        "x_content_type_options": "x-content-type-options" in h,
        "x_frame_options": "x-frame-options" in h,
        "content_security_policy": "content-security-policy" in h,
    }

    has_sitemap = False
    if robots_txt:
        has_sitemap = "sitemap:" in robots_txt.lower()

    is_ssr = _check_ssr(html)
    has_cache_headers = "cache-control" in h or "etag" in h

    return {
        "ai_crawlers_allowed": ai_crawlers_allowed,
        "security_headers": security_headers,
        "has_sitemap": has_sitemap,
        "is_ssr": is_ssr,
        "has_cache_headers": has_cache_headers,
    }
