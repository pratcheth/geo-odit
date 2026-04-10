"""AI-powered snapshot summary and per-mention summaries.

After sentiment scoring, the orchestrator calls generate_snapshot_summary()
to produce:
  - An executive summary (3-5 sentences)
  - 2-3 actionable recommendations
  - A one-line summary per mention (replacing the raw 500-char excerpt)

Uses Claude Haiku for speed and low cost (~$0.001 per snapshot).
Language is auto-detected from the prompts.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import anthropic

from geo_core.tracking.base import Mention

log = logging.getLogger(__name__)

HAIKU_MODEL = "claude-haiku-4-5-20251001"

_SUMMARY_PROMPT = """\
You are a brand visibility analyst. Analyze the following brand tracking data and produce a JSON response.

Brand: "{brand}"
Competitors: {competitors}

Query results (prompt | platform | mentioned | position | competitors_also_mentioned | excerpt):
{mention_rows}

Respond with ONLY a valid JSON object with these fields:
{{
  "executive_summary": "3-5 sentence summary of the brand's AI visibility. Include key findings: which platforms mention the brand, how it compares to competitors, and notable patterns. Write in the same language as the prompts above.",
  "recommendations": ["2-3 specific, actionable recommendations to improve AI visibility. Write in the same language as the prompts."],
  "mention_summaries": {{
    "prompt_text|platform": "One concise sentence summarizing what this AI said about the brand. Write in the same language as the prompt."
  }}
}}

Important:
- Match the language of the prompts (if prompts are in Bulgarian, respond in Bulgarian)
- Be specific and data-driven, not generic
- Recommendations should reference actual findings from the data
- Each mention_summary should be max 120 characters
"""


async def generate_snapshot_summary(
    mentions: list[Mention],
    brand_name: str,
    competitors: list[str],
    client: anthropic.AsyncAnthropic | None = None,
) -> dict:
    """Generate AI summary for a snapshot. Returns {} on any error."""
    successful = [m for m in mentions if m.error is None]
    if not successful:
        return {}

    import os
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if not key and client is None:
        return {}

    own_client = client or anthropic.AsyncAnthropic(api_key=key, max_retries=0)

    mention_rows = []
    for m in mentions:
        if m.error:
            mention_rows.append(
                f"{m.prompt} | {m.platform} | ERROR | - | - | {m.error[:80]}"
            )
        else:
            excerpt = (m.raw_response_excerpt or "")[:200]
            mention_rows.append(
                f"{m.prompt} | {m.platform} | {'YES' if m.was_mentioned else 'NO'} | "
                f"#{m.position or '-'} | {', '.join(m.competitors_mentioned) or 'none'} | "
                f"{excerpt}"
            )

    prompt = _SUMMARY_PROMPT.format(
        brand=brand_name,
        competitors=", ".join(competitors) if competitors else "none specified",
        mention_rows="\n".join(mention_rows),
    )

    try:
        message = await asyncio.wait_for(
            own_client.messages.create(
                model=HAIKU_MODEL,
                max_tokens=1024,
                temperature=0,
                messages=[{"role": "user", "content": prompt}],
            ),
            timeout=30.0,
        )
    except Exception as exc:  # noqa: BLE001
        log.warning("snapshot summary generation failed: %s", exc)
        return {}

    try:
        text = "".join(
            getattr(b, "text", "")
            for b in message.content
            if getattr(b, "type", "") == "text"
        )
        # Extract JSON from response (may have markdown fences)
        match = re.search(r"\{[\s\S]*\}", text)
        if not match:
            return {}
        data = json.loads(match.group(0))

        result = {}
        if "executive_summary" in data and isinstance(data["executive_summary"], str):
            result["executive_summary"] = data["executive_summary"]
        if "recommendations" in data and isinstance(data["recommendations"], list):
            result["recommendations"] = [
                r for r in data["recommendations"] if isinstance(r, str)
            ][:5]
        if "mention_summaries" in data and isinstance(data["mention_summaries"], dict):
            result["mention_summaries"] = {
                k: str(v)[:200] for k, v in data["mention_summaries"].items()
            }
        return result
    except (ValueError, json.JSONDecodeError) as exc:
        log.warning("failed to parse snapshot summary: %s", exc)
        return {}
