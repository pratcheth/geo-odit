from bs4 import BeautifulSoup


def parse_html(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


def extract_text_passages(html: str, min_words: int = 20) -> list[dict]:
    """Extract text passages from HTML content blocks.

    Returns list of dicts with 'text', 'word_count', 'tag' keys.
    """
    soup = parse_html(html)
    passages = []

    # Remove script, style, nav, footer
    for tag in soup.find_all(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    for element in soup.find_all(["p", "li", "blockquote", "td"]):
        text = element.get_text(strip=True)
        words = text.split()
        if len(words) >= min_words:
            passages.append({
                "text": text,
                "word_count": len(words),
                "tag": element.name,
            })

    return passages


def extract_headings(html: str) -> list[dict]:
    """Extract heading hierarchy."""
    soup = parse_html(html)
    headings = []
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        headings.append({
            "level": int(tag.name[1]),
            "text": tag.get_text(strip=True),
        })
    return headings


def extract_meta(html: str) -> dict:
    """Extract meta tags."""
    soup = parse_html(html)
    meta = {}
    title_tag = soup.find("title")
    if title_tag:
        meta["title"] = title_tag.get_text(strip=True)

    for tag in soup.find_all("meta"):
        name = tag.get("name", tag.get("property", ""))
        content = tag.get("content", "")
        if name and content:
            meta[name] = content

    return meta
