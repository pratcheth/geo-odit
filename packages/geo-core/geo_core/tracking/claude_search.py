"""Claude with web_search tool — platform client for brand tracking.

Uses the Anthropic Messages API with the built-in `web_search` server tool
so Claude can actually look up current information before answering. The
response contains both the final text and the web_search_tool_result blocks
which carry the URLs that Claude cited.

Docs: https://docs.anthropic.com/en/docs/build-with-claude/tool-use/web-search-tool
"""

from __future__ import annotations

import asyncio
import logging
import os

import anthropic

from geo_core.tracking.base import (
    Mention,
    PlatformClient,
    PlatformNotConfiguredError,
)
from geo_core.tracking.config import (
    CLAUDE_COST_PER_QUERY,
    CLAUDE_MODEL,
    EXCERPT_WINDOW,
    QUERY_TIMEOUT,
)
from geo_core.tracking.parser import populate_mention

log = logging.getLogger(__name__)


class ClaudeSearchClient(PlatformClient):
    platform_name = "claude"

    def __init__(self, api_key: str | None = None):
        key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        if not key:
            raise PlatformNotConfiguredError(
                "ANTHROPIC_API_KEY not set — claude client disabled"
            )
        # Disable the SDK's built-in retry loop so we surface errors fast.
        # Brand tracking runs 30+ queries in parallel; we don't want each
        # one retrying independently and blowing up the rate limit.
        self.client = anthropic.AsyncAnthropic(api_key=key, max_retries=0)

    async def query(
        self,
        prompt: str,
        brand_name: str,
        competitors: list[str],
        brand_domain: str | None = None,
    ) -> Mention:
        mention = Mention(prompt=prompt, platform=self.platform_name)

        try:
            message = await asyncio.wait_for(
                self.client.messages.create(
                    model=CLAUDE_MODEL,
                    max_tokens=2048,
                    temperature=0.2,
                    tools=[
                        {
                            "type": "web_search_20250305",
                            "name": "web_search",
                            "max_uses": 5,
                        }
                    ],
                    messages=[{"role": "user", "content": prompt}],
                ),
                timeout=QUERY_TIMEOUT * 2,  # web search adds latency
            )
        except asyncio.TimeoutError:
            mention.error = "claude timeout"
            return mention
        except anthropic.APIError as exc:
            mention.error = f"claude API error: {exc}"
            return mention
        except Exception as exc:  # noqa: BLE001
            log.exception("Claude query failed")
            mention.error = f"claude unexpected error: {exc}"
            return mention

        mention.api_cost_usd = CLAUDE_COST_PER_QUERY

        # Extract final answer text + cited URLs from the content blocks.
        # Claude returns a mix of text blocks, tool_use (web_search calls),
        # and tool_result (search results). We want the final text + all
        # URLs that showed up in tool_result blocks.
        text_parts: list[str] = []
        citations: list[str] = []
        for block in message.content:
            btype = getattr(block, "type", None)
            if btype == "text":
                text_parts.append(getattr(block, "text", ""))
            elif btype == "web_search_tool_result":
                # Block has a `content` list of search results, each with
                # `url` and sometimes `title`/`encrypted_content`.
                results = getattr(block, "content", None) or []
                for result in results:
                    url = getattr(result, "url", None)
                    if url:
                        citations.append(url)

        content_text = "\n".join(text_parts)
        populate_mention(
            mention=mention,
            text=content_text,
            citations=citations,
            brand_name=brand_name,
            competitors=competitors,
            brand_domain=brand_domain,
            excerpt_window=EXCERPT_WINDOW,
        )
        return mention
