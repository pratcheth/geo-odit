"""Brand + competitor detection in platform responses.

Primary strategy: case-insensitive word-boundary matching. Cyrillic-aware
(uses \\b only for ASCII; falls back to whitespace/punctuation bounds for
Cyrillic brands).

Secondary strategy: citation URL matching against the brand's domain.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse


# Characters that count as word boundaries when checking brand mentions.
# We use this instead of \b because \b is ASCII-only — "АйТи" followed by
# a period wouldn't match with \b on the Cyrillic 'и'.
_BOUNDARY_CLASS = r"[\s\.,;:!?\"'()\[\]{}<>\-–—/\\|&]"


def _normalize(s: str) -> str:
    return " ".join(s.lower().split())


def _make_pattern(name: str) -> re.Pattern[str]:
    """Build a case-insensitive pattern that matches `name` at word bounds."""
    escaped = re.escape(name.strip())
    # Bound on either side with boundary chars OR start/end of string
    pattern = rf"(?:^|{_BOUNDARY_CLASS}){escaped}(?:{_BOUNDARY_CLASS}|$)"
    return re.compile(pattern, re.IGNORECASE | re.UNICODE)


@dataclass
class MatchResult:
    found: bool
    position: int | None = None  # 1-based char index / 100 (rough paragraph index)
    first_index: int | None = None  # raw char index of first occurrence


def find_brand(text: str, brand_name: str) -> MatchResult:
    """Check if `brand_name` appears in `text`. Returns position info."""
    if not text or not brand_name.strip():
        return MatchResult(found=False)

    pattern = _make_pattern(brand_name)
    match = pattern.search(text)
    if not match:
        return MatchResult(found=False)

    # "Position" is roughly which 100-char chunk the brand first appears in.
    # 1 = first 100 chars (top of the answer), higher = later. This gives a
    # rough ranking signal without needing proper tokenization.
    first_index = match.start()
    position = (first_index // 100) + 1
    return MatchResult(found=True, position=position, first_index=first_index)


def find_competitors(text: str, competitors: list[str]) -> list[str]:
    """Return the subset of `competitors` that appear in `text`."""
    if not text:
        return []
    found: list[str] = []
    for comp in competitors:
        if not comp.strip():
            continue
        if _make_pattern(comp).search(text):
            found.append(comp)
    return found


def extract_excerpt(text: str, brand_name: str, window: int = 250) -> str | None:
    """Extract ±250 chars around the first brand mention. Returns None if
    the brand isn't mentioned. Result is ≤500 chars to fit DB column cap.
    """
    if not text:
        return None
    match = _make_pattern(brand_name).search(text)
    if not match:
        return None
    start = max(0, match.start() - window)
    end = min(len(text), match.end() + window)
    excerpt = text[start:end].strip()
    # Mark truncation for debugging
    if start > 0:
        excerpt = "…" + excerpt
    if end < len(text):
        excerpt = excerpt + "…"
    return excerpt[:500]


def populate_mention(
    *,
    mention,
    text: str,
    citations: list[str],
    brand_name: str,
    competitors: list[str],
    brand_domain: str | None,
    excerpt_window: int = 250,
) -> None:
    """Shared post-processing used by every platform client.

    Scans `text` for brand + competitor mentions, picks a citation URL from
    `citations` that points at the brand's domain, and mutates the mention
    in place. Kept in parser.py so platform clients don't have to
    duplicate this logic.
    """
    match = find_brand(text, brand_name)
    mention.was_mentioned = match.found
    if match.found:
        mention.position = match.position
        mention.raw_response_excerpt = extract_excerpt(
            text, brand_name, window=excerpt_window
        )

    mention.competitors_mentioned = find_competitors(text, competitors)
    mention.citation_url = find_citation_url(citations, brand_domain)


def find_citation_url(
    citations: list[str], brand_domain: str | None
) -> str | None:
    """Return the first citation URL that points to the brand's domain.

    `citations` is a list of URLs returned by the platform. `brand_domain`
    is the user's domain (e.g., "example.com"). Returns None if no citation
    matches or `brand_domain` is not provided.
    """
    if not brand_domain or not citations:
        return None

    # Strip scheme and www. for matching
    target = brand_domain.lower().replace("www.", "").strip("/")
    if not target:
        return None

    for url in citations:
        if not url:
            continue
        try:
            parsed = urlparse(url)
            host = parsed.netloc.lower().replace("www.", "")
            if host == target or host.endswith("." + target):
                return url
        except Exception:
            continue
    return None
