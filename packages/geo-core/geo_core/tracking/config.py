"""Platform configuration — model names, timeouts, costs.

Costs are rough per-query estimates used for budgeting and are stored with
each mention. They should be updated periodically as provider pricing
changes (all platforms price per input/output token so actual cost varies).
"""

from __future__ import annotations

# Seconds to wait for a single platform query before giving up.
QUERY_TIMEOUT = 60.0

# Maximum concurrent queries per platform within a single snapshot run.
# Prevents hammering one provider while fanning out a 30-prompt × 3-platform
# snapshot. Tuned conservatively — Perplexity's rate limit is lower than
# Anthropic/OpenAI.
PLATFORM_CONCURRENCY = 3

# Perplexity Sonar — cheap, built-in web search, fast.
PERPLEXITY_MODEL = "sonar"
PERPLEXITY_COST_PER_QUERY = 0.006  # rough avg, usage-based

# Claude with web_search tool — highest quality, slowest, most expensive.
CLAUDE_MODEL = "claude-sonnet-4-5-20250929"
CLAUDE_COST_PER_QUERY = 0.031

# OpenAI GPT-4o-mini with search tool — middle ground.
OPENAI_MODEL = "gpt-4o-mini-search-preview"
OPENAI_COST_PER_QUERY = 0.026

# Google Gemini with Google Search grounding — free tier, Google's own index.
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_COST_PER_QUERY = 0.0  # free tier
GEMINI_CONCURRENCY = 1  # free tier = 15 RPM, serialize to avoid 429

# Excerpt window around brand mention (chars before and after).
EXCERPT_WINDOW = 250
