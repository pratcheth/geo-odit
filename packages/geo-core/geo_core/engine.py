import asyncio
from dataclasses import dataclass, field
from typing import Callable, Optional

from geo_core.analyzers.citability import CitabilityAnalyzer
from geo_core.analyzers.crawlers import CrawlerAnalyzer
from geo_core.analyzers.brand_mentions import BrandMentionAnalyzer
from geo_core.analyzers.content_quality import ContentQualityAnalyzer
from geo_core.generators.action_plan import generate_action_plan
from geo_core.scoring.composite import calculate_composite_score
from geo_core.utils.fetcher import fetch_url


@dataclass
class AuditResult:
    url: str
    geo_score: float
    citability_score: float
    crawler_score: float
    brand_score: float
    content_quality_score: float
    citability: dict = field(default_factory=dict)
    crawlers: dict = field(default_factory=dict)
    brand_mentions: dict = field(default_factory=dict)
    content_quality: dict = field(default_factory=dict)
    action_plan: list = field(default_factory=list)
    error: str | None = None


ProgressCallback = Optional[Callable[[str, str], None]]


class GeoEngine:
    def __init__(self):
        self.citability = CitabilityAnalyzer()
        self.crawlers = CrawlerAnalyzer()
        self.brand = BrandMentionAnalyzer()
        self.content = ContentQualityAnalyzer()

    async def run(self, url: str, on_progress: ProgressCallback = None) -> AuditResult:
        """Run a full GEO audit on the given URL."""

        # Step 1: Fetch
        if on_progress:
            on_progress("fetch", "running")
        try:
            html = await fetch_url(url)
        except Exception as e:
            return AuditResult(
                url=url, geo_score=0, citability_score=0, crawler_score=0,
                brand_score=0, content_quality_score=0,
                error=f"Failed to fetch URL: {str(e)}",
            )
        if on_progress:
            on_progress("fetch", "completed")

        # Step 2: Run analyzers in parallel
        if on_progress:
            on_progress("analyze", "running")

        citability_result, crawler_result, brand_result, content_result = await asyncio.gather(
            self.citability.analyze(url, html),
            self.crawlers.analyze(url, html),
            self.brand.analyze(url, html),
            self.content.analyze(url, html),
            return_exceptions=True,
        )

        # Handle analyzer failures gracefully
        def safe_result(result, name):
            if isinstance(result, Exception):
                from geo_core.analyzers.base import AnalyzerResult
                return AnalyzerResult(score=0, findings={"error": str(result)}, recommendations=[])
            return result

        citability_result = safe_result(citability_result, "citability")
        crawler_result = safe_result(crawler_result, "crawlers")
        brand_result = safe_result(brand_result, "brand_mentions")
        content_result = safe_result(content_result, "content_quality")

        if on_progress:
            on_progress("analyze", "completed")

        # Step 3: Calculate composite score
        if on_progress:
            on_progress("score", "running")

        scores = {
            "citability": citability_result.score,
            "crawlers": crawler_result.score,
            "brand_mentions": brand_result.score,
            "content_quality": content_result.score,
        }
        geo_score = calculate_composite_score(scores)

        if on_progress:
            on_progress("score", "completed")

        # Step 4: Generate action plan
        if on_progress:
            on_progress("plan", "running")

        action_plan = generate_action_plan(
            citability_result.__dict__,
            crawler_result.__dict__,
            brand_result.__dict__,
            content_result.__dict__,
        )

        if on_progress:
            on_progress("plan", "completed")

        return AuditResult(
            url=url,
            geo_score=geo_score,
            citability_score=citability_result.score,
            crawler_score=crawler_result.score,
            brand_score=brand_result.score,
            content_quality_score=content_result.score,
            citability=citability_result.findings,
            crawlers=crawler_result.findings,
            brand_mentions=brand_result.findings,
            content_quality=content_result.findings,
            action_plan=action_plan,
        )
