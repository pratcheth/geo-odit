import logging

import aiohttp


HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; GeoSEOBot/1.0)"}

logger = logging.getLogger(__name__)


def _extract_brand(url: str) -> str:
    """Extract brand name from domain (e.g. acme.com → acme)."""
    domain = url.replace("https://", "").replace("http://", "").split("/")[0]
    brand = domain.split(".")[0]
    return brand.lower()


async def check_brand(url: str, timeout: int = 10) -> dict:
    """Check brand presence across Wikipedia, Reddit, YouTube, and llms.txt."""
    brand = _extract_brand(url)
    base_url = f"https://{url.replace('https://', '').replace('http://', '').split('/')[0]}"

    results = {
        "wikipedia_found": False,
        "reddit_mentions": 0,
        "youtube_channel": False,
        "llms_txt": {"found": False, "content": None},
    }

    async with aiohttp.ClientSession(headers=HEADERS) as session:
        try:
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={brand}&format=json&srlimit=1"
            async with session.get(wiki_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["wikipedia_found"] = len(data.get("query", {}).get("search", [])) > 0
        except aiohttp.ClientError as exc:
            logger.warning("Wikipedia check failed for brand %r: %s", brand, exc)
        except Exception as exc:
            logger.error("Unexpected error during Wikipedia check for brand %r", brand, exc_info=exc)

        try:
            reddit_url = f"https://www.reddit.com/search.json?q={brand}&limit=10"
            async with session.get(reddit_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results["reddit_mentions"] = len(data.get("data", {}).get("children", []))
        except aiohttp.ClientError as exc:
            logger.warning("Reddit check failed for brand %r: %s", brand, exc)
        except Exception as exc:
            logger.error("Unexpected error during Reddit check for brand %r", brand, exc_info=exc)

        try:
            yt_url = f"https://www.youtube.com/@{brand}"
            async with session.get(yt_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                results["youtube_channel"] = resp.status == 200
        except aiohttp.ClientError as exc:
            logger.warning("YouTube check failed for brand %r: %s", brand, exc)
        except Exception as exc:
            logger.error("Unexpected error during YouTube check for brand %r", brand, exc_info=exc)

        try:
            llms_url = f"{base_url}/llms.txt"
            async with session.get(llms_url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status == 200:
                    content = await resp.text()
                    results["llms_txt"] = {"found": True, "content": content[:2000]}
        except aiohttp.ClientError as exc:
            logger.warning("llms.txt fetch failed for %r: %s", base_url, exc)
        except Exception as exc:
            logger.error("Unexpected error fetching llms.txt for %r", base_url, exc_info=exc)

    return results
