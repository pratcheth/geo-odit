"""Perplexity Sonar platform client.

Perplexity provides a lightweight chat-completions-compatible API with
built-in web search. We query with the user's prompt and parse the
`choices[0].message.content` + `citations` array to detect brand mentions.

Docs: https://docs.perplexity.ai/api-reference/chat-completions
"""

from __future__ import annotations

import asyncio
import logging
import os

import aiohttp

from geo_core.tracking.base import (
    Mention,
    PlatformClient,
    PlatformNotConfiguredError,
)
from geo_core.tracking.config import (
    EXCERPT_WINDOW,
    PERPLEXITY_COST_PER_QUERY,
    PERPLEXITY_MODEL,
    QUERY_TIMEOUT,
)
from geo_core.tracking.parser import populate_mention

log = logging.getLogger(__name__)

API_URL = "https://api.perplexity.ai/chat/completions"


class PerplexityClient(PlatformClient):
    platform_name = "perplexity"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("PERPLEXITY_API_KEY", "")
        if not self.api_key:
            raise PlatformNotConfiguredError(
                "PERPLEXITY_API_KEY not set — perplexity client disabled"
            )

    async def query(
        self,
        prompt: str,
        brand_name: str,
        competitors: list[str],
        brand_domain: str | None = None,
    ) -> Mention:
        mention = Mention(prompt=prompt, platform=self.platform_name)

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": PERPLEXITY_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a helpful assistant. Answer the user's question "
                        "with concrete, factual information. Cite your sources."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    API_URL,
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=QUERY_TIMEOUT),
                ) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        mention.error = f"perplexity HTTP {resp.status}: {body[:200]}"
                        return mention
                    data = await resp.json()
        except asyncio.TimeoutError:
            mention.error = "perplexity timeout"
            return mention
        except aiohttp.ClientError as exc:
            mention.error = f"perplexity network error: {exc}"
            return mention
        except Exception as exc:  # noqa: BLE001
            log.exception("Perplexity query failed")
            mention.error = f"perplexity unexpected error: {exc}"
            return mention

        # Charge the query even on partial parse failures — the API call
        # did happen and we were billed for it.
        mention.api_cost_usd = PERPLEXITY_COST_PER_QUERY

        try:
            content: str = data["choices"][0]["message"]["content"] or ""
            # `citations` is a top-level list of URLs on Sonar responses.
            citations: list[str] = data.get("citations", []) or []
        except (KeyError, IndexError, TypeError) as exc:
            mention.error = f"perplexity malformed response: {exc}"
            return mention

        populate_mention(
            mention=mention,
            text=content,
            citations=citations,
            brand_name=brand_name,
            competitors=competitors,
            brand_domain=brand_domain,
            excerpt_window=EXCERPT_WINDOW,
        )
        return mention
