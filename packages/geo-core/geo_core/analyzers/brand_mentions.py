import asyncio
import re
from urllib.parse import quote_plus

import aiohttp

from geo_core.analyzers.base import AnalyzerResult, BaseAnalyzer

PLATFORMS = {
    "wikipedia": "https://en.wikipedia.org/w/index.php?search={query}&ns0=1",
    "reddit": "https://www.reddit.com/search.json?q={query}&limit=5",
    "youtube": "https://www.youtube.com/results?search_query={query}",
    "linkedin": "https://www.linkedin.com/search/results/all/?keywords={query}",
}


class BrandMentionAnalyzer(BaseAnalyzer):
    async def analyze(self, url: str, html: str, **kwargs) -> AnalyzerResult:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
        brand = domain.replace("www.", "").split(".")[0]

        # For MVP: simplified check - search for brand presence indicators
        # Full implementation would use APIs or headless browsers
        mentions = {}
        found_count = 0

        headers = {"User-Agent": "GeoSEO-Auditor/1.0"}

        async with aiohttp.ClientSession(headers=headers) as session:
            tasks = {}
            for platform, url_template in PLATFORMS.items():
                search_url = url_template.format(query=quote_plus(brand))
                tasks[platform] = self._check_platform(session, platform, search_url, brand)

            results = await asyncio.gather(*tasks.values(), return_exceptions=True)

            for platform, result in zip(tasks.keys(), results):
                if isinstance(result, Exception):
                    mentions[platform] = {"found": False, "error": str(result)}
                else:
                    mentions[platform] = result
                    if result.get("found"):
                        found_count += 1

        total = len(PLATFORMS)
        score = (found_count / total) * 100 if total > 0 else 0

        recommendations = []
        missing = [p for p, m in mentions.items() if not m.get("found")]
        if missing:
            recommendations.append(
                f"Brand not found on: {', '.join(missing)}. "
                "Establish presence on these platforms to improve AI citation likelihood."
            )

        return AnalyzerResult(
            score=round(score, 1),
            findings={
                "brand": brand,
                "platforms_checked": total,
                "platforms_found": found_count,
                "mentions": mentions,
            },
            recommendations=recommendations,
        )

    async def _check_platform(
        self, session: aiohttp.ClientSession, platform: str, url: str, brand: str
    ) -> dict:
        try:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if platform == "reddit":
                    data = await resp.json()
                    children = data.get("data", {}).get("children", [])
                    found = any(
                        brand.lower() in child.get("data", {}).get("title", "").lower()
                        for child in children
                    )
                else:
                    text = await resp.text()
                    found = brand.lower() in text.lower()

                return {"found": found, "platform": platform}
        except Exception as e:
            return {"found": False, "platform": platform, "error": str(type(e).__name__)}
