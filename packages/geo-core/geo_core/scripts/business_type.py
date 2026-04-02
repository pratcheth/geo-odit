import re
from bs4 import BeautifulSoup

SIGNALS = {
    "SaaS": {
        "keywords": ["pricing", "free trial", "sign up", "subscription", "per month", "per user",
                     "dashboard", "api", "integration", "saas", "software", "platform", "features"],
        "weight": 1,
    },
    "LocalBusiness": {
        "keywords": ["street", "avenue", "boulevard", "road", "suite", "floor",
                     "open hours", "mon-fri", "monday", "call us", "visit us",
                     "directions", "map", "location", "phone", "fax"],
        "weight": 1,
    },
    "Ecommerce": {
        "keywords": ["add to cart", "buy now", "checkout", "in stock", "out of stock",
                     "free shipping", "return policy", "wishlist", "product", "sku",
                     "reviews", "stars", "price:", "$", "€", "£"],
        "weight": 1,
    },
    "Publisher": {
        "keywords": ["by ", "author", "published", "article", "blog", "news", "editorial",
                     "read more", "subscribe", "newsletter", "opinion", "analysis", "report"],
        "weight": 1,
    },
    "Agency": {
        "keywords": ["our work", "case study", "case studies", "portfolio", "clients", "services",
                     "agency", "studio", "we help", "our team", "get in touch", "proposal"],
        "weight": 1,
    },
}

STRUCTURAL = {
    "SaaS": [r"/pricing", r"/features", r"/signup", r"/login", r"free.trial"],
    "LocalBusiness": [r"\d{3}[\s.-]\d{3}[\s.-]\d{4}", r"\d+ [A-Z][a-z]+ (St|Ave|Blvd|Rd|Dr)"],
    "Ecommerce": [r"add.to.cart", r"shopping.cart", r"\$\d+\.\d{2}"],
    "Publisher": [r"<article", r"<time ", r"by [A-Z][a-z]+ [A-Z][a-z]+"],
    "Agency": [r"our work", r"portfolio", r"case stud"],
}


def detect_business_type(html: str) -> str:
    """Detect business type from HTML using keyword and structural signals."""
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ").lower()
    html_lower = html.lower()

    scores: dict[str, float] = {t: 0.0 for t in SIGNALS}

    for btype, cfg in SIGNALS.items():
        for kw in cfg["keywords"]:
            if kw in text:
                scores[btype] += 1.0

    for btype, patterns in STRUCTURAL.items():
        for pattern in patterns:
            if re.search(pattern, html_lower):
                scores[btype] += 3.0

    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] >= 3.0 else "Generic"
