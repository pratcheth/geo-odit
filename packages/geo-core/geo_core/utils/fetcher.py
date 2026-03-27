import aiohttp

DEFAULT_HEADERS = {
    "User-Agent": "GeoSEO-Auditor/1.0 (+https://geoseo.app)",
}


async def fetch_url(url: str, timeout: int = 30) -> str:
    """Fetch URL content. Returns HTML string."""
    async with aiohttp.ClientSession(headers=DEFAULT_HEADERS) as session:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            resp.raise_for_status()
            return await resp.text()


async def fetch_robots_txt(domain: str, timeout: int = 10) -> str | None:
    """Fetch robots.txt for a domain. Returns content or None."""
    url = f"https://{domain}/robots.txt"
    try:
        return await fetch_url(url, timeout=timeout)
    except Exception:
        return None
