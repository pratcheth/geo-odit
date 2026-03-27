from geo_core.analyzers.crawlers import parse_robots_txt, AI_CRAWLERS


def test_empty_robots_allows_all():
    access = parse_robots_txt("")
    assert len(access) == 0  # No explicit blocks = all allowed by default


def test_block_gptbot():
    content = """
User-agent: GPTBot
Disallow: /
"""
    access = parse_robots_txt(content)
    assert access.get("GPTBot") is False


def test_wildcard_blocks_all():
    content = """
User-agent: *
Disallow: /
"""
    access = parse_robots_txt(content)
    for crawler in AI_CRAWLERS:
        assert access.get(crawler) is False


def test_specific_allow_overrides():
    content = """
User-agent: GPTBot
Allow: /

User-agent: *
Disallow: /
"""
    access = parse_robots_txt(content)
    assert access.get("GPTBot") is True


def test_multiple_blocks():
    content = """
User-agent: GPTBot
Disallow: /

User-agent: ClaudeBot
Disallow: /
"""
    access = parse_robots_txt(content)
    assert access.get("GPTBot") is False
    assert access.get("ClaudeBot") is False
    assert "PerplexityBot" not in access  # Not mentioned = allowed
