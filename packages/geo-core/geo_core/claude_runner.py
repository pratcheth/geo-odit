import asyncio
import json
import random
import re
from pathlib import Path

import anthropic

AGENTS_DIR = Path(__file__).parent / "agents"
MODEL = "claude-sonnet-4-6"


def _extract_json(text: str) -> dict:
    """Extract JSON from Claude response, handling markdown code blocks."""
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    # Greedy inner group — captures the full (possibly nested) JSON object inside the code fence
    match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    # Fallback: find the last '}' and scan backwards for the matching opening '{'
    last_close = text.rfind("}")
    if last_close != -1:
        first_open = text.find("{")
        if first_open != -1 and first_open < last_close:
            try:
                return json.loads(text[first_open : last_close + 1])
            except json.JSONDecodeError:
                pass

    raise ValueError(f"No JSON found in response: {text[:200]}")


async def run_agent(agent_name: str, context: dict, timeout: float = 180.0) -> dict:
    """
    Load agent markdown file and call Claude API with context payload.
    Returns parsed JSON dict from Claude's response.
    On timeout or error, returns a zero-score dict with error details.
    """
    agent_file = AGENTS_DIR / f"{agent_name}.md"
    system_prompt = agent_file.read_text(encoding="utf-8")

    # Strip raw HTML — agents only need clean text, meta, headers, and pre_computed signals.
    agent_context = {k: v for k, v in context.items() if k != "html"}
    # Cap text_content to 8k chars to keep prompts manageable
    if "text_content" in agent_context:
        agent_context["text_content"] = agent_context["text_content"][:8000]

    # max_retries=0 disables the SDK's built-in retries so we can do our own
    # smarter retry loop below (with longer backoff for 529 Overloaded errors).
    client = anthropic.AsyncAnthropic(max_retries=0)

    # Backoff schedule: wait longer each attempt to give Anthropic time to recover
    # from transient overload (529) or rate-limit (429). We've observed outages
    # lasting ~2 minutes, so budget for them. Worst case: 5 attempts, ~200s total
    # wait, fits inside Celery's 270s soft time limit once discovery is done.
    backoff_schedule = [5, 15, 30, 60, 90]  # seconds between attempts
    max_attempts = len(backoff_schedule) + 1

    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            message = await asyncio.wait_for(
                client.messages.create(
                    model=MODEL,
                    # Bumped from 8192 to 16384 after observing geo-ai-visibility
                    # truncation on content-heavy sites (thepact.bg hit 21365 chars).
                    # Sonnet 4.6 supports up to 64k output tokens so this is safe.
                    max_tokens=16384,
                    temperature=0,
                    system=system_prompt,
                    messages=[
                        {
                            "role": "user",
                            "content": json.dumps(agent_context, ensure_ascii=False, default=str),
                        }
                    ],
                ),
                timeout=timeout,
            )
            response_text = message.content[0].text
            # Diagnostic: surface truncation so we can bump max_tokens if this
            # becomes a recurring problem. Raise as a non-transient error so
            # the engine marks this agent as failed rather than silently
            # returning garbage scores from a half-formed JSON.
            if getattr(message, "stop_reason", None) == "max_tokens":
                raise ValueError(
                    f"Response truncated at max_tokens ({len(response_text)} chars). "
                    f"Bump max_tokens in claude_runner.py."
                )
            return _extract_json(response_text)
        except Exception as exc:
            last_exc = exc
            err_str = str(exc).lower()
            is_overloaded = "529" in err_str or "overloaded" in err_str
            is_rate_limit = "429" in err_str or "rate_limit" in err_str
            is_timeout = isinstance(exc, asyncio.TimeoutError)
            is_transient = is_overloaded or is_rate_limit or is_timeout

            # Non-transient error (auth, bad request, etc.) — don't retry
            if not is_transient:
                break

            # Out of retry budget
            if attempt >= len(backoff_schedule):
                break

            # Timeouts retry at most once — a 180s timeout retried 5× would
            # blow Celery's 450s soft limit. One retry is enough to handle
            # transient slowness without starving the rest of the audit.
            if is_timeout and attempt >= 1:
                break

            wait = backoff_schedule[attempt]
            # Rate limit needs a longer wait to reset the window
            if is_rate_limit:
                wait = max(wait, 65)
            # Jitter: 5 agents all retrying in sync make the thundering-herd
            # problem worse — spread them out across a ±25% window.
            wait = wait * (0.75 + random.random() * 0.5)
            await asyncio.sleep(wait)
            continue

    exc = last_exc

    # _failed=True marks this as an incomplete analysis (API error, not a real zero score).
    # The engine inspects this flag to build the `failed_agents` list in GeoResult.
    if isinstance(exc, asyncio.TimeoutError):
        return {
            "_failed": True,
            "_error": f"timeout after {timeout}s",
            "score": 0,
            "findings": [],
            "recommendations": [],
            "raw_details": {"error": "timeout"},
        }

    return {
        "_failed": True,
        "_error": str(exc)[:200],
        "score": 0,
        "findings": [],
        "recommendations": [],
        "raw_details": {"error": str(exc)[:500]},
    }
