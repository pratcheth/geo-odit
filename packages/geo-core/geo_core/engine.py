import asyncio
import aiohttp
from typing import Callable, Optional

from geo_core.models import GeoResult, Issue, Action
from geo_core.claude_runner import run_agent
from geo_core.scripts.fetch_page import fetch_page
from geo_core.scripts.technical_checker import check_technical
from geo_core.scripts.brand_checker import check_brand
from geo_core.scripts.business_type import detect_business_type


async def fetch_robots_txt(url: str, timeout: int = 10) -> Optional[str]:
    """Fetch /robots.txt from the domain. Returns content or None."""
    domain = url.replace("https://", "").replace("http://", "").split("/")[0]
    robots_url = f"https://{domain}/robots.txt"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(robots_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    return await resp.text()
    except Exception:
        pass
    return None


def _build_issues(agent_responses: dict) -> list[Issue]:
    """Collect and sort issues from all agent responses."""
    issues = []
    for agent_name, response in agent_responses.items():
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


def _build_action_plan(agent_responses: dict, business_type: str) -> list[Action]:
    """Collect and sort recommendations from all agents."""
    actions = []
    for response in agent_responses.values():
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
    Phase 1 - Discovery: fetch page, robots.txt, brand signals, detect business type
    Phase 2 - Analysis: run 5 Claude sub-agents in parallel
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
            page_ctx, robots_txt, brand_data = await asyncio.gather(
                fetch_page(url),
                fetch_robots_txt(url),
                check_brand(url),
            )
        except Exception as exc:
            return GeoResult(url=url, error=str(exc))

        technical_data = check_technical(
            robots_txt=robots_txt,
            headers=page_ctx["headers"],
            html=page_ctx["html"],
            url=url,
        )
        business_type = detect_business_type(page_ctx["html"])
        progress("discovery", "complete")

        # Build context payload for Claude agents
        context = {
            **page_ctx,
            "business_type": business_type,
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
        agent_results = await asyncio.gather(
            *[run_agent(name, context) for name in agent_names],
            return_exceptions=False,
        )
        agent_responses = dict(zip(agent_names, agent_results))
        progress("analysis", "complete")

        # ── Phase 3: Aggregation ────────────────────────────────────────────
        visibility = agent_responses["geo-ai-visibility"]
        platform = agent_responses["geo-platform-analysis"]
        technical = agent_responses["geo-technical"]
        content = agent_responses["geo-content"]
        schema = agent_responses["geo-schema"]

        result = GeoResult(
            url=url,
            business_type=business_type,
            citability_score=float(visibility.get("citability_score", 0)),
            brand_score=float(visibility.get("brand_score", 0)),
            eeat_score=float(content.get("eeat_score", 0)),
            technical_score=float(technical.get("technical_score", 0)),
            schema_score=float(schema.get("schema_score", 0)),
            platform_score=float(platform.get("platform_score", 0)),
            platform_breakdown=platform.get("platform_breakdown", {}),
            issues=_build_issues(agent_responses),
            action_plan=_build_action_plan(agent_responses, business_type),
            raw_findings=agent_responses,
        )
        result.compute_geo_score()

        progress("complete", "completed")
        return result
