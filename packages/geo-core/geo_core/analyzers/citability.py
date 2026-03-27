from geo_core.analyzers.base import AnalyzerResult, BaseAnalyzer
from geo_core.utils.parser import extract_text_passages

# AI search engines prefer passages of 134-167 words for citation
OPTIMAL_MIN_WORDS = 134
OPTIMAL_MAX_WORDS = 167


class CitabilityAnalyzer(BaseAnalyzer):
    async def analyze(self, url: str, html: str, **kwargs) -> AnalyzerResult:
        passages = extract_text_passages(html, min_words=20)

        if not passages:
            return AnalyzerResult(
                score=0.0,
                findings={"passages": [], "total_passages": 0},
                recommendations=["Add substantial text content to your page."],
            )

        scored_passages = []
        total_score = 0.0

        for p in passages:
            wc = p["word_count"]
            # Score each passage based on how close to optimal range
            if OPTIMAL_MIN_WORDS <= wc <= OPTIMAL_MAX_WORDS:
                passage_score = 100.0
            elif wc < OPTIMAL_MIN_WORDS:
                passage_score = max(0, (wc / OPTIMAL_MIN_WORDS) * 80)
            else:
                # Longer passages get diminishing scores
                over = wc - OPTIMAL_MAX_WORDS
                passage_score = max(20, 80 - (over / 10) * 5)

            scored_passages.append({
                **p,
                "citability_score": round(passage_score, 1),
                "in_optimal_range": OPTIMAL_MIN_WORDS <= wc <= OPTIMAL_MAX_WORDS,
            })
            total_score += passage_score

        avg_score = total_score / len(scored_passages) if scored_passages else 0
        optimal_count = sum(1 for p in scored_passages if p["in_optimal_range"])

        recommendations = []
        if optimal_count == 0:
            recommendations.append(
                f"No passages in the optimal citation range ({OPTIMAL_MIN_WORDS}-{OPTIMAL_MAX_WORDS} words). "
                "Restructure content into focused, self-contained paragraphs."
            )
        if any(p["word_count"] > 300 for p in passages):
            recommendations.append(
                "Some passages exceed 300 words. Break them into smaller, focused paragraphs."
            )

        return AnalyzerResult(
            score=round(avg_score, 1),
            findings={
                "total_passages": len(passages),
                "optimal_passages": optimal_count,
                "passages": scored_passages[:20],  # Top 20 only
            },
            recommendations=recommendations,
        )
