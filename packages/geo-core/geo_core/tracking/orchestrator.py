"""Tracker snapshot orchestration.

Given a tracker config (brand + competitors + prompts + platforms), runs
every (prompt × platform) combination in parallel, scores sentiment for
successful brand mentions, and aggregates the result into a SnapshotResult.

Usage:
    result = await run_tracker_snapshot(
        brand_name="Econt",
        competitors=["Speedy", "Bulgarian Posts"],
        prompts=["What are the best courier services in Bulgaria?"],
        platforms=["perplexity", "claude"],
        brand_domain="econt.com",
    )
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict

import anthropic

from geo_core.tracking.base import (
    Mention,
    PlatformClient,
    PlatformNotConfiguredError,
    SnapshotResult,
)
from geo_core.tracking.config import GEMINI_CONCURRENCY, PLATFORM_CONCURRENCY
from geo_core.tracking.sentiment import score_sentiment
from geo_core.tracking.summarize import generate_snapshot_summary

log = logging.getLogger(__name__)


def _build_client(platform: str) -> PlatformClient | None:
    """Instantiate a platform client, or return None if not configured.

    Imports are local so a missing optional dep doesn't break all clients.
    Returns None on PlatformNotConfiguredError — missing key = skip platform,
    not fail snapshot.
    """
    try:
        if platform == "perplexity":
            from geo_core.tracking.perplexity import PerplexityClient
            return PerplexityClient()
        if platform == "claude":
            from geo_core.tracking.claude_search import ClaudeSearchClient
            return ClaudeSearchClient()
        if platform == "openai":
            from geo_core.tracking.openai_search import OpenAISearchClient
            return OpenAISearchClient()
        if platform == "gemini":
            from geo_core.tracking.gemini_search import GeminiSearchClient
            return GeminiSearchClient()
    except PlatformNotConfiguredError as exc:
        log.warning("Platform %s skipped: %s", platform, exc)
        return None
    log.warning("Unknown platform: %s", platform)
    return None


async def _run_one(
    client: PlatformClient,
    semaphore: asyncio.Semaphore,
    prompt: str,
    brand_name: str,
    competitors: list[str],
    brand_domain: str | None,
) -> Mention:
    async with semaphore:
        return await client.query(
            prompt=prompt,
            brand_name=brand_name,
            competitors=competitors,
            brand_domain=brand_domain,
        )


async def run_tracker_snapshot(
    *,
    brand_name: str,
    competitors: list[str],
    prompts: list[str],
    platforms: list[str],
    brand_domain: str | None = None,
) -> SnapshotResult:
    """Execute one full tracker snapshot and return aggregated results."""
    # Build clients. Missing keys -> skipped, not errored.
    clients: dict[str, PlatformClient] = {}
    for platform in platforms:
        client = _build_client(platform)
        if client is not None:
            clients[platform] = client

    if not clients:
        return SnapshotResult(
            mentions=[],
            error_message="No platforms available — check API keys",
        )

    # One semaphore per platform so one slow platform doesn't starve others.
    # Gemini free tier has tight rate limits — use lower concurrency.
    semaphores = {
        platform: asyncio.Semaphore(
            GEMINI_CONCURRENCY if platform == "gemini" else PLATFORM_CONCURRENCY
        )
        for platform in clients
    }

    # Fan out all (prompt × platform) combinations.
    tasks: list[asyncio.Task[Mention]] = []
    for platform, client in clients.items():
        for prompt in prompts:
            tasks.append(
                asyncio.create_task(
                    _run_one(
                        client=client,
                        semaphore=semaphores[platform],
                        prompt=prompt,
                        brand_name=brand_name,
                        competitors=competitors,
                        brand_domain=brand_domain,
                    )
                )
            )

    mentions: list[Mention] = await asyncio.gather(*tasks)

    # Score sentiment for every successful brand mention. Share one Haiku
    # client across all calls to avoid creating 30 HTTP sessions.
    import os
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    haiku_client = (
        anthropic.AsyncAnthropic(api_key=key, max_retries=0) if key else None
    )
    if haiku_client is not None:
        sentiment_tasks = [
            score_sentiment(m.raw_response_excerpt or "", brand_name, haiku_client)
            for m in mentions
            if m.was_mentioned and m.raw_response_excerpt
        ]
        scores = await asyncio.gather(*sentiment_tasks)
        it = iter(scores)
        for m in mentions:
            if m.was_mentioned and m.raw_response_excerpt:
                m.sentiment = next(it)

    # Generate AI summary and per-mention summaries.
    ai_summary = await generate_snapshot_summary(
        mentions=mentions,
        brand_name=brand_name,
        competitors=competitors,
        client=haiku_client,
    )

    # Apply per-mention summaries from the AI response.
    mention_summaries = ai_summary.pop("mention_summaries", {})
    for m in mentions:
        key = f"{m.prompt}|{m.platform}"
        if key in mention_summaries:
            m.summary = mention_summaries[key]

    result = _aggregate(mentions)
    if ai_summary:
        result.results["ai_summary"] = ai_summary
    return result


def _aggregate(mentions: list[Mention]) -> SnapshotResult:
    """Compute SoV, citation rate, avg position, sentiment, per-platform
    and per-competitor breakdowns from a list of Mentions.
    """
    total = len(mentions)
    successful = [m for m in mentions if m.error is None]
    successful_count = len(successful)

    if successful_count == 0:
        return SnapshotResult(
            mentions=mentions,
            total_queries=total,
            successful_queries=0,
            cost_usd=sum(m.api_cost_usd for m in mentions),
            error_message="All platform queries failed",
        )

    mentioned = [m for m in successful if m.was_mentioned]
    sov = (len(mentioned) / successful_count) * 100 if successful_count else 0.0

    cited = [m for m in mentioned if m.citation_url]
    citation_rate = (len(cited) / len(mentioned)) * 100 if mentioned else 0.0

    positions = [m.position for m in mentioned if m.position is not None]
    avg_position = sum(positions) / len(positions) if positions else None

    sentiments = [m.sentiment for m in mentioned if m.sentiment is not None]
    sentiment_score = sum(sentiments) / len(sentiments) if sentiments else None

    # Per-platform breakdown
    by_platform: dict[str, dict] = {}
    for platform in {m.platform for m in mentions}:
        platform_mentions = [m for m in successful if m.platform == platform]
        platform_mentioned = [m for m in platform_mentions if m.was_mentioned]
        by_platform[platform] = {
            "queries": len(platform_mentions),
            "mentioned": len(platform_mentioned),
            "sov": (
                (len(platform_mentioned) / len(platform_mentions)) * 100
                if platform_mentions
                else 0.0
            ),
        }

    # Per-competitor SoV (across all successful queries)
    competitor_counts: dict[str, int] = defaultdict(int)
    for m in successful:
        for comp in m.competitors_mentioned:
            competitor_counts[comp] += 1
    competitor_sov = {
        comp: (count / successful_count) * 100
        for comp, count in competitor_counts.items()
    }

    return SnapshotResult(
        mentions=mentions,
        share_of_voice=round(sov, 2),
        citation_rate=round(citation_rate, 2),
        avg_position=round(avg_position, 2) if avg_position is not None else None,
        sentiment_score=round(sentiment_score, 3) if sentiment_score is not None else None,
        total_queries=total,
        successful_queries=successful_count,
        cost_usd=round(sum(m.api_cost_usd for m in mentions), 6),
        results={
            "by_platform": by_platform,
            "competitor_sov": competitor_sov,
        },
    )
