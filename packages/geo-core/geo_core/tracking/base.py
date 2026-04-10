"""Base types for platform clients and result aggregation.

All platform clients (Perplexity, Claude, OpenAI) return a Mention object —
a normalized record of what happened when we queried one platform with one
prompt. The orchestrator collects Mentions into a SnapshotResult which is
persisted by the worker task.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


class PlatformNotConfiguredError(Exception):
    """Raised when a platform client is instantiated without an API key.

    The orchestrator catches this and skips the platform gracefully so that
    missing credentials degrade the snapshot (fewer platforms) rather than
    failing it entirely.
    """


@dataclass
class Mention:
    """Single (prompt × platform) query result.

    Fields mirror the columns of the brand_mentions table.
    """
    prompt: str
    platform: str  # "perplexity" | "claude" | "openai"
    was_mentioned: bool = False
    position: int | None = None  # 1-based rank in the answer text
    citation_url: str | None = None  # link to brand's domain if cited
    sentiment: float | None = None  # -1..1, None if not mentioned
    competitors_mentioned: list[str] = field(default_factory=list)
    raw_response_excerpt: str | None = None  # ≤500 chars around brand mention
    summary: str | None = None  # AI-generated one-line summary of this mention
    api_cost_usd: float = 0.0
    error: str | None = None  # set if the platform call failed


@dataclass
class SnapshotResult:
    """Aggregate result of running a tracker once across all platforms.

    Mirrors the brand_tracking_snapshots table columns plus the raw mentions.
    """
    mentions: list[Mention]
    share_of_voice: float | None = None  # 0..100
    citation_rate: float | None = None  # 0..100
    avg_position: float | None = None
    sentiment_score: float | None = None  # -1..1
    total_queries: int = 0
    successful_queries: int = 0
    cost_usd: float = 0.0
    # {"by_platform": {...}, "competitor_sov": {...}}
    results: dict = field(default_factory=dict)
    error_message: str | None = None


class PlatformClient(ABC):
    """Abstract base for platform clients.

    Implementations must be async and perform one query per call. They
    return a Mention object — either successful (fields populated) or
    failed (`error` set, other fields at defaults).

    Implementations should NOT raise on transient errors — catch them and
    return a Mention with `error` set. Only raise for programmer mistakes
    like missing API keys (PlatformNotConfiguredError at init time).
    """

    platform_name: str = ""

    @abstractmethod
    async def query(
        self,
        prompt: str,
        brand_name: str,
        competitors: list[str],
        brand_domain: str | None = None,
    ) -> Mention:
        """Execute one query against the platform and return a Mention.

        Args:
            prompt: The user-defined prompt to ask the platform.
            brand_name: The brand the user is tracking.
            competitors: List of competitor brand names to also watch for.
            brand_domain: Optional domain for citation URL matching
                (e.g., "example.com"). If provided, citation_url is only
                populated when a link to this domain appears in sources.
        """
        raise NotImplementedError
