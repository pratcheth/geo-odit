"""OpenAI GPT-4o search — platform client for brand tracking.

Uses the Chat Completions API with GPT-4o-mini-search-preview which has
built-in web search. The response includes `annotations` with type
`url_citation` that carry the source URLs the model consulted.

Docs: https://platform.openai.com/docs/guides/tools-web-search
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
    OPENAI_COST_PER_QUERY,
    OPENAI_MODEL,
    QUERY_TIMEOUT,
)
from geo_core.tracking.parser import populate_mention

log = logging.getLogger(__name__)

API_URL = "https://api.openai.com/v1/chat/completions"


class OpenAISearchClient(PlatformClient):
    platform_name = "openai"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        if not self.api_key:
            raise PlatformNotConfiguredError(
                "OPENAI_API_KEY not set — openai client disabled"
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
        # The search-preview models don't support `temperature` — they run
        # deterministically-ish on their own. We omit it to avoid a 400.
        payload = {
            "model": OPENAI_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "web_search_options": {},
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    API_URL,
                    headers=headers,
                    json=payload,
                    timeout=aiohttp.ClientTimeout(total=QUERY_TIMEOUT * 2),
                ) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        mention.error = f"openai HTTP {resp.status}: {body[:200]}"
                        return mention
                    data = await resp.json()
        except asyncio.TimeoutError:
            mention.error = "openai timeout"
            return mention
        except aiohttp.ClientError as exc:
            mention.error = f"openai network error: {exc}"
            return mention
        except Exception as exc:  # noqa: BLE001
            log.exception("OpenAI query failed")
            mention.error = f"openai unexpected error: {exc}"
            return mention

        mention.api_cost_usd = OPENAI_COST_PER_QUERY

        try:
            message = data["choices"][0]["message"]
            content: str = message.get("content") or ""
            # GPT-4o search returns cited URLs as annotations on the message.
            annotations = message.get("annotations") or []
            citations: list[str] = []
            for ann in annotations:
                if ann.get("type") == "url_citation":
                    url = (ann.get("url_citation") or {}).get("url")
                    if url:
                        citations.append(url)
        except (KeyError, IndexError, TypeError) as exc:
            mention.error = f"openai malformed response: {exc}"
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
