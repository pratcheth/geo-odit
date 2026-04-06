import asyncio
import logging
import aiohttp
from urllib.parse import urlparse
from typing import Callable, Optional

logger = logging.getLogger(__name__)

from geo_core.models import GeoResult, Issue, Action
from geo_core.claude_runner import run_agent
from geo_core.benchmarks import get_benchmarks
from geo_core.scripts.fetch_page import fetch_page
from geo_core.scripts.technical_checker import check_technical
from geo_core.scripts.brand_checker import check_brand
from geo_core.scripts.business_type import detect_business_type

_EMPTY_BRAND: dict = {"wikipedia_found": False, "reddit_mentions": 0, "youtube_channel": False, "llms_txt": {"found": False, "content": None}}


async def fetch_robots_txt(url: str, timeout: int = 10) -> Optional[str]:
    """Fetch /robots.txt from the domain. Returns content or None."""
    parsed = urlparse(url)
    domain = parsed.netloc or parsed.path.split("/")[0]
    robots_url = f"https://{domain}/robots.txt"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    return await resp.text()
    except aiohttp.ClientError as exc:
        logger.warning("Could not fetch robots.txt from %s: %s", robots_url, exc)
    except Exception as exc:
        logger.error("Unexpected error fetching robots.txt from %s", robots_url, exc_info=exc)
    return None


def _safe_score(value, default: float = 0.0) -> float:
    """Coerce agent score to float, returning default on failure."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _build_issues(agent_responses: dict) -> list[Issue]:
    """Collect and sort issues from all agent responses."""
    issues = []
    for agent_name, response in agent_responses.items():
        if isinstance(response, Exception):
            continue
        for f in response.get("findings", []):
            issues.append(Issue(
                category=f.get("category", agent_name),
                severity=f.get("severity", "LOW"),
                title=f.get("title", ""),
                description=f.get("description", ""),
                fix=f.get("fix", ""),
            ))

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    issues.sort(key=lambda i: severity_order.get(i.severity, 4))
    return issues


def _build_action_plan(agent_responses: dict) -> list[Action]:
    """Collect and sort recommendations from all agents."""
    actions = []
    for response in agent_responses.values():
        if isinstance(response, Exception):
            continue
        for r in response.get("recommendations", []):
            actions.append(Action(
                priority=r.get("priority", "low"),
                title=r.get("title", ""),
                impact=r.get("impact", ""),
                steps=r.get("steps", []),
            ))

    priority_order = {"high": 0, "medium": 1, "low": 2}
    actions.sort(key=lambda a: priority_order.get(a.priority, 3))
    return actions


class GeoEngine:
    """
    3-phase GEO audit orchestrator:
    Phase 1 - Discovery: fetch page (fatal), robots.txt + brand signals (recoverable)
    Phase 2 - Analysis: run 5 Claude sub-agents in parallel; individual failures score 0
    Phase 3 - Aggregation: compute composite score, sort issues, build action plan
    """

    async def run(
        self,
        url: str,
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> GeoResult:
        def progress(step: str, status: str = "running") -> None:
            if on_progress:
                on_progress(step, status)

        # ── Phase 1: Discovery ──────────────────────────────────────────────
        progress("discovery")

        try:
            page_ctx = await fetch_page(url)
        except Exception as exc:
            return GeoResult(url=url, error=str(exc))

        robots_txt, brand_data = await asyncio.gather(
            fetch_robots_txt(url),
            check_brand(url),
            return_exceptions=True,
        )
        if isinstance(robots_txt, Exception):
            robots_txt = None
        if isinstance(brand_data, Exception):
            brand_data = _EMPTY_BRAND

        technical_data = check_technical(
            robots_txt=robots_txt,
            headers=page_ctx["headers"],
            html=page_ctx["html"],
            url=url,
        )
        business_type = detect_business_type(page_ctx["html"])
        benchmarks = get_benchmarks(business_type)
        progress("discovery", "complete")

        # Build context payload for Claude agents
        context = {
            **page_ctx,
            "business_type": business_type,
            "benchmarks": benchmarks,
            "pre_computed": {
                **technical_data,
                **brand_data,
            },
        }

        # ── Phase 2: Parallel Analysis ──────────────────────────────────────
        progress("analysis")
        agent_names = [
            "geo-ai-visibility",
            "geo-platform-analysis",
            "geo-technical",
            "geo-content",
            "geo-schema",
        ]

        async def run_agent_staggered(name: str, delay: float) -> dict:
            await asyncio.sleep(delay)
            return await run_agent(name, context)

        agent_results = await asyncio.gather(
            *[run_agent_staggered(name, i * 3) for i, name in enumerate(agent_names)],
            return_exceptions=True,
        )
        agent_responses = dict(zip(agent_names, agent_results))
        progress("analysis", "complete")

        # ── Phase 3: Aggregation ────────────────────────────────────────────
        def get(name: str) -> dict:
            r = agent_responses[name]
            return r if not isinstance(r, Exception) else {}

        visibility = get("geo-ai-visibility")
        platform = get("geo-platform-analysis")
        technical = get("geo-technical")
        content = get("geo-content")
        schema = get("geo-schema")

        result = GeoResult(
            url=url,
            business_type=business_type,
            citability_score=_safe_score(visibility.get("citability_score")),
            brand_score=_safe_score(visibility.get("brand_score")),
            eeat_score=_safe_score(content.get("eeat_score")),
            technical_score=_safe_score(technical.get("technical_score")),
            schema_score=_safe_score(schema.get("schema_score")),
            platform_score=_safe_score(platform.get("platform_score")),
            platform_breakdown=platform.get("platform_breakdown", {}),
            issues=_build_issues(agent_responses),
            action_plan=_build_action_plan(agent_responses),
            raw_findings=agent_responses,
            score_breakdown={
                "citability": visibility.get("score_breakdown", {}).get("citability", {}),
                "brand":      visibility.get("score_breakdown", {}).get("brand", {}),
                "eeat":       content.get("score_breakdown", {}),
                "technical":  technical.get("score_breakdown", {}),
                "schema":     schema.get("score_breakdown", {}),
                "platform":   platform.get("score_breakdown", {}),
            },
            benchmark_context={
                **visibility.get("benchmark_context", {}),
                "eeat":      content.get("benchmark_context", {}).get("eeat", ""),
                "technical": technical.get("benchmark_context", {}).get("technical", ""),
                "schema":    schema.get("benchmark_context", {}).get("schema", ""),
                "platform":  platform.get("benchmark_context", {}).get("platform", ""),
            },
        )
        result.compute_geo_score()

        progress("complete", "completed")
        return result
