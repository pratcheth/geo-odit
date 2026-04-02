import aiohttp
from bs4 import BeautifulSoup


HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0; +https://geoseo.app/bot)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


async def fetch_page(url: str, timeout: int = 30) -> dict:
    """Fetch page HTML and extract structured context for Claude agents."""
    async with aiohttp.ClientSession(headers=HEADERS) as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout), ssl=False) as resp:
            html = await resp.text(errors="replace")
            headers = dict(resp.headers)

    soup = BeautifulSoup(html, "html.parser")

    # Extract meta tags
    meta_tags = {}
    title_tag = soup.find("title")
    if title_tag:
        meta_tags["title"] = title_tag.get_text(strip=True)
    for meta in soup.find_all("meta"):
        name = meta.get("name") or meta.get("property") or ""
        content = meta.get("content", "")
        if name and content:
            meta_tags[name.lower()] = content

    # Extract clean text content (remove nav, footer, scripts, styles)
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()
    text_content = " ".join(soup.get_text(separator=" ").split())

    return {
        "url": url,
        "html": html,
        "headers": headers,
        "meta_tags": meta_tags,
        "text_content": text_content[:50000],
    }
