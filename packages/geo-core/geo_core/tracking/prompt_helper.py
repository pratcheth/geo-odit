"""AI-powered prompt suggestions for brand tracking.

Generates contextually relevant prompts in the target language so users
can test their brand visibility in queries a real person would ask.
Uses Claude Haiku for speed and low cost (~$0.0005 per request).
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

_SUGGEST_PROMPT = """\
You are a brand visibility research expert. Generate exactly {count} search prompts \
that a real person would type into an AI assistant (like ChatGPT, Claude, or Gemini) \
when looking for products or services related to the brand below.

Brand name: "{brand_name}"
Industry/context (inferred from name): auto-detect

Language: {language_instruction}

Requirements:
- Prompts should be realistic queries a consumer would ask
- Mix of: comparison queries, "best X" queries, recommendation queries, how-to queries
- Each prompt should be 10-80 characters
- Do NOT include the brand name in the prompts (we're testing if AI mentions it organically)
- Focus on purchase-intent and decision-making queries

{existing_note}

Respond with ONLY a valid JSON array of strings. Example:
["prompt one", "prompt two", "prompt three"]
"""


async def suggest_prompts(
    brand_name: str,
    existing_prompts: list[str] | None = None,
    language: str = "bg",
    count: int = 5,
) -> list[str]:
    """Generate prompt suggestions for a brand tracker.

    Returns a list of suggested prompts, or [] on any error.
    """
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key:
        return []

    language_map = {
        "bg": "Write ALL prompts in Bulgarian (Cyrillic script).",
        "en": "Write ALL prompts in English.",
        "auto": "Write prompts in the same language as the brand name and existing prompts. If the brand name appears Bulgarian or from a non-English country, write in that country's language.",
    }
    language_instruction = language_map.get(language, language_map["auto"])

    existing_note = ""
    if existing_prompts:
        existing_note = (
            f"The user already has these prompts (do NOT repeat them):\n"
            + "\n".join(f"- {p}" for p in existing_prompts[:10])
        )

    prompt = _SUGGEST_PROMPT.format(
        brand_name=brand_name,
        language_instruction=language_instruction,
        existing_note=existing_note,
        count=count,
    )

    client = anthropic.AsyncAnthropic(api_key=key, max_retries=0)

    try:
        message = await asyncio.wait_for(
            client.messages.create(
                model=HAIKU_MODEL,
                max_tokens=512,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=15.0,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("prompt suggestion failed: %s", exc)
        return []

    try:
        text = "".join(
            getattr(b, "text", "")
            for b in message.content
            if getattr(b, "type", "") == "text"
        )
        match = re.search(r"\[[\s\S]*\]", text)
        if not match:
            return []
        suggestions = json.loads(match.group(0))
        return [
            s.strip() for s in suggestions
            if isinstance(s, str) and 5 <= len(s.strip()) <= 200
        ][:count]
    except (ValueError, json.JSONDecodeError) as exc:
        log.warning("failed to parse prompt suggestions: %s", exc)
        return []
