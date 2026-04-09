"""Brand tracking platform integration layer.

This package queries AI search platforms (Perplexity, Claude with web_search,
OpenAI GPT-4o search) for user-defined prompts and measures Share of AI
Voice — the % of queries where the user's brand was mentioned by the model.

Public API:
    run_tracker_snapshot(tracker_config) -> SnapshotResult
    Mention, SnapshotResult dataclasses
    PlatformClient abstract base
"""

from geo_core.tracking.base import (
    Mention,
    SnapshotResult,
    PlatformClient,
    PlatformNotConfiguredError,
)
from geo_core.tracking.orchestrator import run_tracker_snapshot

__all__ = [
    "Mention",
    "SnapshotResult",
    "PlatformClient",
    "PlatformNotConfiguredError",
    "run_tracker_snapshot",
]
