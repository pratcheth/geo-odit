import asyncio
import json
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


async def run_agent(agent_name: str, context: dict, timeout: float = 60.0) -> dict:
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

    client = anthropic.AsyncAnthropic()

    last_exc: Exception | None = None
    for attempt in range(3):
        try:
            message = await asyncio.wait_for(
                client.messages.create(
                    model=MODEL,
                    max_tokens=4096,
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
            return _extract_json(response_text)
        except Exception as exc:
            last_exc = exc
            if "429" in str(exc) or "rate_limit" in str(exc).lower():
                wait = 65  # wait for rate limit window to fully reset
                await asyncio.sleep(wait)
                continue
            break  # non-rate-limit error, don't retry

    exc = last_exc

    if isinstance(exc, asyncio.TimeoutError):
        return {
            "score": 0,
            "findings": [
                {
                    "category": agent_name,
                    "severity": "LOW",
                    "title": "Analysis timeout",
                    "description": f"Agent {agent_name} did not respond within {timeout}s",
                    "fix": "Retry the audit",
                }
            ],
            "recommendations": [],
            "raw_details": {"error": "timeout"},
        }

    return {
        "score": 0,
        "findings": [
            {
                "category": agent_name,
                "severity": "LOW",
                "title": "Analysis error",
                "description": str(exc),
                "fix": "Retry the audit",
            }
        ],
        "recommendations": [],
        "raw_details": {"error": str(exc)},
    }
