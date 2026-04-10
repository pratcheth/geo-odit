"""Google Gemini with Google Search grounding — platform client.

Uses the Google Generative AI SDK with the google_search_retrieval tool
so Gemini grounds its answers on Google Search results. Free tier allows
15 RPM / 1M tokens per day on gemini-2.0-flash.

Docs: https://ai.google.dev/gemini-api/docs/grounding
"""

from __future__ import annotations

import asyncio
import logging
import os

from geo_core.tracking.base import (
    Mention,
    PlatformClient,
    PlatformNotConfiguredError,
)
from geo_core.tracking.config import (
    EXCERPT_WINDOW,
    GEMINI_COST_PER_QUERY,
    GEMINI_MODEL,
    QUERY_TIMEOUT,
)
from geo_core.tracking.parser import populate_mention

log = logging.getLogger(__name__)

# Retry config for 429 rate-limit errors (Gemini free tier = 15 RPM).
_MAX_RETRIES = 3
_RETRY_BASE_DELAY = 2.0  # seconds, doubles each retry: 2, 4, 8


class GeminiSearchClient(PlatformClient):
    platform_name = "gemini"

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("GOOGLE_API_KEY", "")
        if not self.api_key:
            raise PlatformNotConfiguredError(
                "GOOGLE_API_KEY not set — gemini client disabled"
            )

    async def query(
        self,
        prompt: str,
        brand_name: str,
        competitors: list[str],
        brand_domain: str | None = None,
    ) -> Mention:
        mention = Mention(prompt=prompt, platform=self.platform_name)

        from google import genai
        from google.genai import types

        client = genai.Client(api_key=self.api_key)
        response = None

        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        client.models.generate_content,
                        model=GEMINI_MODEL,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            tools=[types.Tool(google_search=types.GoogleSearch())],
                            temperature=0.2,
                        ),
                    ),
                    timeout=QUERY_TIMEOUT,
                )
                break  # success
            except asyncio.TimeoutError:
                mention.error = "gemini timeout"
                return mention
            except Exception as exc:  # noqa: BLE001
                err_str = str(exc).lower()
                is_rate_limit = "429" in err_str or "resource_exhausted" in err_str or "too many requests" in err_str
                if is_rate_limit and attempt < _MAX_RETRIES:
                    delay = _RETRY_BASE_DELAY * (2 ** attempt)
                    log.warning("Gemini 429 on attempt %d, retrying in %.0fs", attempt + 1, delay)
                    await asyncio.sleep(delay)
                    continue
                log.exception("Gemini query failed")
                mention.error = f"gemini error: {exc}"
                return mention

        mention.api_cost_usd = GEMINI_COST_PER_QUERY

        try:
            content_text = response.text or ""
        except (AttributeError, ValueError):
            mention.error = "gemini empty response"
            return mention

        # Extract grounding URLs from search metadata
        citations: list[str] = []
        try:
            metadata = response.candidates[0].grounding_metadata
            if metadata and metadata.grounding_chunks:
                for chunk in metadata.grounding_chunks:
                    if hasattr(chunk, "web") and chunk.web and chunk.web.uri:
                        citations.append(chunk.web.uri)
        except (AttributeError, IndexError, TypeError):
            pass  # no grounding metadata — still have the text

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
