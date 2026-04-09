"""Page discovery for multi-page audits.

Fallback chain:
    1. /sitemap.xml
    2. /robots.txt `Sitemap:` directives
    3. Crawl internal links from homepage (1 level deep)

Returns at most `max_pages` URLs, always including the seed URL as the first
element. Filters out noise (tag pages, pagination, duplicates, off-domain).
"""
import asyncio
import logging
import re
from typing import Optional
from urllib.parse import urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0; +https://geoseo.app/bot)",
}

# Path fragments to skip during discovery. These are typically low-value for
# GEO audits (tag/author archives, paginated lists, filter URLs).
_NOISE_PATTERNS = re.compile(
    r"/(tag|tags|author|category|page|comments|feed|wp-json|wp-admin|wp-content|wp-includes|cdn-cgi|search|cart|checkout|my-account|login|logout|register|privacy|terms|cookies)(/|$)",
    re.IGNORECASE,
)

_SKIP_EXTENSIONS = (
    ".pdf", ".zip", ".tar", ".gz", ".rar",
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico",
    ".mp4", ".mp3", ".avi", ".mov", ".webm",
    ".css", ".js", ".xml", ".json",
)


def _same_domain(url: str, seed_domain: str) -> bool:
    try:
        host = urlparse(url).netloc.lower()
        return host == seed_domain or host.endswith("." + seed_domain)
    except Exception:
        return False


def _is_useful_page(url: str) -> bool:
    """Reject noise URLs (assets, tag archives, paginated lists, etc.)."""
    lowered = url.lower()
    if any(lowered.endswith(ext) for ext in _SKIP_EXTENSIONS):
        return False
    if _NOISE_PATTERNS.search(lowered):
        return False
    if "#" in url:
        # Same page, fragment only
        return False
    return True


async def _fetch_text(session: aiohttp.ClientSession, url: str, timeout: int = 10) -> Optional[str]:
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            if resp.status == 200:
                return await resp.text(errors="replace")
    except aiohttp.ClientError as exc:
        logger.debug("fetch failed: %s: %s", url, exc)
    except asyncio.TimeoutError:
        logger.debug("fetch timeout: %s", url)
    except Exception as exc:
        logger.debug("fetch unexpected error: %s: %s", url, exc)
    return None


def _parse_sitemap_xml(xml: str) -> list[str]:
    """Extract <loc> URLs from a sitemap or sitemap index.

    Uses regex instead of BeautifulSoup so we don't force an lxml dependency.
    Sitemap XML is structurally simple — a regex is both faster and avoids
    the XMLParsedAsHTMLWarning when lxml isn't installed.
    """
    return [m.strip() for m in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml, re.IGNORECASE)]


async def _discover_from_sitemap(
    session: aiohttp.ClientSession, sitemap_url: str, seed_domain: str, depth: int = 0
) -> list[str]:
    """Recursively expand a sitemap. Handles sitemap-index → sitemap → pages."""
    if depth > 2:
        return []
    xml = await _fetch_text(session, sitemap_url)
    if not xml:
        return []

    raw_urls = _parse_sitemap_xml(xml)
    pages: list[str] = []

    # Separate nested sitemaps (e.g. sitemap-index.xml) from actual pages
    nested_sitemaps = [u for u in raw_urls if u.endswith(".xml") or "sitemap" in u.lower()]
    page_urls = [u for u in raw_urls if u not in nested_sitemaps]

    for page in page_urls:
        if _same_domain(page, seed_domain) and _is_useful_page(page):
            pages.append(page)

    for nested in nested_sitemaps[:5]:  # cap nested fetches to prevent sitemap-bomb
        pages.extend(await _discover_from_sitemap(session, nested, seed_domain, depth + 1))
        if len(pages) > 500:
            break

    return pages


async def _discover_from_robots(
    session: aiohttp.ClientSession, domain: str, seed_domain: str
) -> list[str]:
    """Extract Sitemap: directives from /robots.txt and crawl them."""
    robots_text = await _fetch_text(session, f"https://{domain}/robots.txt")
    if not robots_text:
        return []

    pages: list[str] = []
    for line in robots_text.splitlines():
        line = line.strip()
        if line.lower().startswith("sitemap:"):
            sitemap_url = line.split(":", 1)[1].strip()
            pages.extend(await _discover_from_sitemap(session, sitemap_url, seed_domain))
    return pages


async def _discover_from_homepage(
    session: aiohttp.ClientSession, seed_url: str, seed_domain: str
) -> list[str]:
    """Last-resort: parse homepage and collect internal <a href> links."""
    html = await _fetch_text(session, seed_url)
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    pages: list[str] = []
    seen: set[str] = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("javascript:", "mailto:", "tel:", "#")):
            continue
        absolute = urljoin(seed_url, href)
        # Strip fragments
        absolute = absolute.split("#", 1)[0]
        if absolute in seen:
            continue
        seen.add(absolute)
        if _same_domain(absolute, seed_domain) and _is_useful_page(absolute):
            pages.append(absolute)
    return pages


async def discover_pages(seed_url: str, max_pages: int = 20) -> list[str]:
    """Discover up to `max_pages` URLs from the same domain as `seed_url`.

    The seed URL is always the first element of the result (even if max_pages=1).
    Returns deduplicated list preserving discovery order.
    """
    parsed = urlparse(seed_url)
    seed_domain = parsed.netloc.lower()
    if not seed_domain:
        raise ValueError(f"Could not extract domain from URL: {seed_url}")

    if max_pages < 1:
        return []

    async with aiohttp.ClientSession(headers=HEADERS) as session:
        # Strategy 1: well-known sitemap locations
        candidates: list[str] = []
        for path in ("/sitemap.xml", "/sitemap_index.xml", "/sitemap-index.xml"):
            sitemap_url = f"https://{seed_domain}{path}"
            found = await _discover_from_sitemap(session, sitemap_url, seed_domain)
            if found:
                logger.info("Discovered %d pages from %s", len(found), sitemap_url)
                candidates.extend(found)
                break

        # Strategy 2: robots.txt Sitemap: directive
        if not candidates:
            candidates = await _discover_from_robots(session, seed_domain, seed_domain)
            if candidates:
                logger.info("Discovered %d pages from robots.txt", len(candidates))

        # Strategy 3: crawl homepage links
        if not candidates:
            candidates = await _discover_from_homepage(session, seed_url, seed_domain)
            logger.info("Discovered %d pages from homepage crawl", len(candidates))

    # Seed URL always comes first, then unique discovered pages
    seen: set[str] = {seed_url}
    result: list[str] = [seed_url]
    for url in candidates:
        if url not in seen:
            seen.add(url)
            result.append(url)
        if len(result) >= max_pages:
            break

    return result
