import asyncio
import json
import re
from pathlib import Path

import anthropic

AGENTS_DIR = Path(__file__).parent / "agents"
MODEL = "claude-haiku-4-5-20251001"


def _extract_json(text: str) -> dict:
    """Extract JSON from Claude response, handling markdown code blocks."""
    try:
        return json.loads(text.strip())
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        return json.loads(match.group(1))

    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))

    raise ValueError(f"No JSON found in response: {text[:200]}")


async def run_agent(agent_name: str, context: dict, timeout: float = 45.0) -> dict:
    """
    Load agent markdown file and call Claude API with context payload.
    Returns parsed JSON dict from Claude's response.
    On timeout or error, returns a zero-score dict with error details.
    """
    agent_file = AGENTS_DIR / f"{agent_name}.md"
    system_prompt = agent_file.read_text(encoding="utf-8")

    client = anthropic.AsyncAnthropic()

    try:
        message = await asyncio.wait_for(
            client.messages.create(
                model=MODEL,
                max_tokens=2048,
                system=system_prompt,
                messages=[
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False, default=str),
                    }
                ],
            ),
            timeout=timeout,
        )
        response_text = message.content[0].text
        return _extract_json(response_text)

    except asyncio.TimeoutError:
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
    except Exception as exc:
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
