"""Lightweight sentiment scoring for brand mentions.

Uses Claude Haiku 4.5 with a ±200 char window around the brand mention to
score sentiment from -1 (negative) to +1 (positive). Haiku is ~$0.0001
per call — negligible next to the platform query itself.

Sentiment is optional: if ANTHROPIC_API_KEY is not configured or the call
fails, returns 0.0 (neutral) without failing the whole mention.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re

import anthropic

log = logging.getLogger(__name__)

HAIKU_MODEL = "claude-haiku-4-5-20251001"

_SENTIMENT_PROMPT = (
    "You are a sentiment classifier. Read the excerpt below and determine "
    "the sentiment toward the brand \"{brand}\" on a scale from -1 (very "
    "negative) to 1 (very positive), with 0 as neutral. Consider only what "
    "is said about \"{brand}\" specifically, not the overall tone.\n\n"
    "Respond with ONLY a JSON object like: {{\"score\": 0.5}}\n\n"
    "Excerpt:\n{excerpt}"
)


async def score_sentiment(
    excerpt: str,
    brand_name: str,
    client: anthropic.AsyncAnthropic | None = None,
) -> float:
    """Return sentiment score -1..1 for `brand_name` in `excerpt`.

    Failsafe: returns 0.0 (neutral) on any error instead of raising.
    """
    if not excerpt or not brand_name.strip():
        return 0.0

    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key and client is None:
        return 0.0

    own_client = client or anthropic.AsyncAnthropic(api_key=key, max_retries=0)

    prompt = _SENTIMENT_PROMPT.format(brand=brand_name, excerpt=excerpt[:1000])

    try:
        message = await asyncio.wait_for(
            own_client.messages.create(
                model=HAIKU_MODEL,
                max_tokens=64,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=20.0,
        )
    except Exception as exc:  # noqa: BLE001
        log.debug("sentiment scoring failed: %s", exc)
        return 0.0

    try:
        text = "".join(
            getattr(b, "text", "") for b in message.content if getattr(b, "type", "") == "text"
        )
        match = re.search(r"\{[^{}]*\"score\"[^{}]*\}", text)
        if not match:
            return 0.0
        data = json.loads(match.group(0))
        score = float(data.get("score", 0))
        return max(-1.0, min(1.0, score))
    except (ValueError, json.JSONDecodeError):
        return 0.0
