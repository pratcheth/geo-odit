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


def _pick(d: dict, *keys: str, default: str = "") -> str:
    """Return the first non-empty value among the given keys, coerced to str.

    Different Claude agents drift and use different field names
    (title/issue/action/finding, description/detail/note, etc.). This lets
    the parser tolerate any of them without losing data.
    """
    for k in keys:
        v = d.get(k)
        if v is None or v == "":
            continue
        if isinstance(v, (list, tuple)):
            joined = " ".join(str(x) for x in v if x)
            if joined:
                return joined
        else:
            return str(v)
    return default


def _build_issues(agent_responses: dict) -> list[Issue]:
    """Collect and sort issues from all agent responses.

    Uses alias lookup to handle schema drift — Claude agents use inconsistent
    field names (title/issue/finding, description/detail/note, etc.). Plain
    strings are also accepted and treated as titles.
    """
    issues = []
    for agent_name, response in agent_responses.items():
        if isinstance(response, Exception) or not isinstance(response, dict):
            continue
        for f in response.get("findings", []) or []:
            if isinstance(f, str):
                # Agent returned a bare string — treat it as a title
                issues.append(Issue(
                    category=agent_name,
                    severity="LOW",
                    title=f,
                    description="",
                    fix="",
                ))
            elif isinstance(f, dict):
                issues.append(Issue(
                    category=_pick(f, "category", "dimension", "area", default=agent_name),
                    severity=_pick(f, "severity", "level", default="LOW").upper(),
                    title=_pick(f, "title", "issue", "finding", "name", "summary"),
                    description=_pick(f, "description", "detail", "details", "explanation", "note"),
                    fix=_pick(f, "fix", "remediation", "suggestion", "recommendation"),
                ))

    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    issues.sort(key=lambda i: severity_order.get(i.severity, 4))
    return issues


def _build_action_plan(agent_responses: dict) -> list[Action]:
    """Collect and sort recommendations from all agents.

    Uses alias lookup (see _build_issues). Notably, NO agent prompt actually
    emits `title` — they all use `action`. Same for `description`/`detail`.
    """
    actions = []
    for response in agent_responses.values():
        if isinstance(response, Exception) or not isinstance(response, dict):
            continue
        for r in response.get("recommendations", []) or []:
            if isinstance(r, str):
                actions.append(Action(
                    priority="low",
                    title=r,
                    impact="",
                    steps=[],
                ))
            elif isinstance(r, dict):
                steps_raw = r.get("steps") or r.get("code") or r.get("example") or []
                if isinstance(steps_raw, str):
                    steps = [steps_raw]
                elif isinstance(steps_raw, list):
                    steps = [str(s) for s in steps_raw if s]
                else:
                    steps = []
                actions.append(Action(
                    priority=_pick(r, "priority", "urgency", default="low").lower(),
                    title=_pick(r, "title", "action", "name", "summary"),
                    impact=_pick(r, "impact", "detail", "details", "explanation", "note", "outcome"),
                    steps=steps,
                ))

    priority_order = {"high": 0, "medium": 1, "low": 2, "critical": 0}
    actions.sort(key=lambda a: priority_order.get(a.priority, 3))
    return actions


class GeoEngine:
    """
    3-phase GEO audit orchestrator:
    Phase 1 - Discovery: fetch page (fatal), robots.txt + brand signals (recoverable)
    Phase 2 - Analysis: run 5 Claude sub-agents in parallel; individual failures score 0
    Phase 3 - Aggregation: compute composite score, sort issues, build action plan

    `discovery_cache` is an optional dict shared across multiple GeoEngine.run()
    calls for the same domain (used by multi-page audits). It stores the
    per-domain signals that don't change between pages: robots_txt, brand_data,
    business_type, benchmarks. fetch_page and technical_checker still run
    per-page since those depend on the specific URL.
    """

    async def run(
        self,
        url: str,
        on_progress: Optional[Callable[[str, str], None]] = None,
        discovery_cache: Optional[dict] = None,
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

        # Per-domain signals: reuse from cache if available, otherwise fetch
        # and populate the cache for subsequent pages of the same site.
        cache = discovery_cache if discovery_cache is not None else {}
        if "robots_txt" in cache and "brand_data" in cache:
            robots_txt = cache["robots_txt"]
            brand_data = cache["brand_data"]
            logger.debug("Reused cached discovery signals for %s", url)
        else:
            robots_txt, brand_data = await asyncio.gather(
                fetch_robots_txt(url),
                check_brand(url),
                return_exceptions=True,
            )
            if isinstance(robots_txt, Exception):
                robots_txt = None
            if isinstance(brand_data, Exception):
                brand_data = _EMPTY_BRAND
            cache["robots_txt"] = robots_txt
            cache["brand_data"] = brand_data

        # Technical data is per-page (headers, HTML vary) — always computed
        technical_data = check_technical(
            robots_txt=robots_txt,
            headers=page_ctx["headers"],
            html=page_ctx["html"],
            url=url,
        )
        # Business type is per-domain but detected from HTML — cache on first run
        if "business_type" in cache:
            business_type = cache["business_type"]
            benchmarks = cache["benchmarks"]
        else:
            business_type = detect_business_type(page_ctx["html"])
            benchmarks = get_benchmarks(business_type)
            cache["business_type"] = business_type
            cache["benchmarks"] = benchmarks
        progress("discovery", "completed")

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
        # Map internal agent names → step names the frontend displays
        agent_step_map = {
            "geo-ai-visibility":      "ai_visibility",
            "geo-platform-analysis":  "platform",
            "geo-technical":          "technical",
            "geo-content":            "content",
            "geo-schema":             "schema",
        }
        agent_names = list(agent_step_map.keys())

        # Emit "running" for all agents up front so the UI shows them as in-progress
        for name in agent_names:
            progress(agent_step_map[name], "running")

        async def run_agent_staggered(name: str, delay: float) -> dict:
            await asyncio.sleep(delay)
            try:
                result = await run_agent(name, context)
                progress(agent_step_map[name], "completed")
                return result
            except Exception:
                progress(agent_step_map[name], "failed")
                raise

        agent_results = await asyncio.gather(
            *[run_agent_staggered(name, i * 3) for i, name in enumerate(agent_names)],
            return_exceptions=True,
        )
        agent_responses = dict(zip(agent_names, agent_results))
        progress("analysis", "completed")

        # ── Phase 3: Aggregation ────────────────────────────────────────────
        def get(name: str) -> dict:
            r = agent_responses[name]
            return r if not isinstance(r, Exception) else {}

        visibility = get("geo-ai-visibility")
        platform = get("geo-platform-analysis")
        technical = get("geo-technical")
        content = get("geo-content")
        schema = get("geo-schema")

        # Collect failed agents (API errors, timeouts) for the frontend to surface
        # as "Partial results" warnings with a retry option.
        agent_dimension_map = {
            "geo-ai-visibility":     "citability/brand",
            "geo-platform-analysis": "platform",
            "geo-technical":         "technical",
            "geo-content":           "eeat",
            "geo-schema":            "schema",
        }
        failed_agents: list[dict[str, str]] = []
        for agent_name, dim in agent_dimension_map.items():
            response = agent_responses.get(agent_name)
            if isinstance(response, Exception):
                failed_agents.append({
                    "agent": agent_name,
                    "dimension": dim,
                    "error": str(response)[:200],
                })
            elif isinstance(response, dict) and response.get("_failed"):
                failed_agents.append({
                    "agent": agent_name,
                    "dimension": dim,
                    "error": response.get("_error", "unknown error"),
                })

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
            failed_agents=failed_agents,
        )
        result.compute_geo_score()

        progress("complete", "completed")
        return result
