import json
import re

from geo_core.analyzers.base import AnalyzerResult, BaseAnalyzer
from geo_core.utils.parser import extract_headings, extract_meta, extract_text_passages, parse_html


class ContentQualityAnalyzer(BaseAnalyzer):
    async def analyze(self, url: str, html: str, **kwargs) -> AnalyzerResult:
        soup = parse_html(html)
        headings = extract_headings(html)
        meta = extract_meta(html)
        passages = extract_text_passages(html)

        scores = {}
        findings = {}
        recommendations = []

        # 1. Title tag (0-15 points)
        title = meta.get("title", "")
        if title:
            title_len = len(title)
            if 30 <= title_len <= 60:
                scores["title"] = 15
            elif title_len > 0:
                scores["title"] = 8
            else:
                scores["title"] = 0
        else:
            scores["title"] = 0
            recommendations.append("Add a title tag (30-60 characters).")
        findings["title"] = title

        # 2. Meta description (0-10 points)
        desc = meta.get("description", "")
        if desc:
            desc_len = len(desc)
            if 120 <= desc_len <= 160:
                scores["meta_description"] = 10
            elif desc_len > 0:
                scores["meta_description"] = 5
            else:
                scores["meta_description"] = 0
        else:
            scores["meta_description"] = 0
            recommendations.append("Add a meta description (120-160 characters).")
        findings["meta_description"] = desc

        # 3. Heading structure (0-20 points)
        h1_count = sum(1 for h in headings if h["level"] == 1)
        if h1_count == 1:
            scores["headings"] = 10
        elif h1_count == 0:
            scores["headings"] = 0
            recommendations.append("Add exactly one H1 tag.")
        else:
            scores["headings"] = 5
            recommendations.append(f"Found {h1_count} H1 tags. Use exactly one.")

        if any(h["level"] == 2 for h in headings):
            scores["headings"] += 5
        else:
            recommendations.append("Add H2 subheadings to structure your content.")

        if len(headings) >= 3:
            scores["headings"] += 5
        findings["headings"] = headings[:10]

        # 4. Content length (0-20 points)
        total_words = sum(p["word_count"] for p in passages)
        if total_words >= 1500:
            scores["content_length"] = 20
        elif total_words >= 800:
            scores["content_length"] = 15
        elif total_words >= 300:
            scores["content_length"] = 10
        else:
            scores["content_length"] = 5
            recommendations.append(
                f"Content is only {total_words} words. Aim for 1500+ words for comprehensive coverage."
            )
        findings["total_words"] = total_words

        # 5. Schema.org markup (0-20 points)
        schema_scripts = soup.find_all("script", type="application/ld+json")
        if schema_scripts:
            scores["schema"] = 20
            try:
                schema_data = [json.loads(s.string) for s in schema_scripts if s.string]
                findings["schema_types"] = [
                    s.get("@type", "unknown") for s in schema_data if isinstance(s, dict)
                ]
            except json.JSONDecodeError:
                findings["schema_types"] = ["parse_error"]
                scores["schema"] = 10
        else:
            scores["schema"] = 0
            recommendations.append(
                "Add Schema.org JSON-LD markup (Article, FAQ, HowTo, etc.) for better AI understanding."
            )
        findings["has_schema"] = len(schema_scripts) > 0

        # 6. Internal/external links (0-15 points)
        links = soup.find_all("a", href=True)
        internal = sum(1 for l in links if l["href"].startswith("/") or url.split("/")[2] in l["href"])
        external = len(links) - internal
        if external >= 3:
            scores["links"] = 8
        elif external >= 1:
            scores["links"] = 4
        else:
            scores["links"] = 0
            recommendations.append("Add external links to authoritative sources.")

        if internal >= 3:
            scores["links"] += 7
        elif internal >= 1:
            scores["links"] += 3
        findings["internal_links"] = internal
        findings["external_links"] = external

        total_score = sum(scores.values())
        findings["score_breakdown"] = scores

        return AnalyzerResult(
            score=round(total_score, 1),
            findings=findings,
            recommendations=recommendations,
        )
