from geo_core.scripts.business_type import detect_business_type

SAAS_HTML = """
<html><body>
<nav><a href="/pricing">Pricing</a><a href="/features">Features</a></nav>
<h1>Project Management Software</h1>
<p>Start your free trial. Plans from $9/month.</p>
<a href="/signup">Start Free Trial</a>
</body></html>
"""

LOCAL_HTML = """
<html><body>
<h1>Joe's Plumbing Services</h1>
<p>123 Main Street, Chicago, IL 60601</p>
<p>Call us: (312) 555-0100</p>
<p>Open Mon-Fri 8am-6pm</p>
</body></html>
"""

ECOMMERCE_HTML = """
<html><body>
<h1>Blue Running Shoes</h1>
<p>Price: $89.99</p>
<button>Add to Cart</button>
<p>In stock. Ships in 2 days.</p>
</body></html>
"""

PUBLISHER_HTML = """
<html><body>
<article>
  <h1>The Future of Remote Work in 2026</h1>
  <p>By Jane Smith | April 1, 2026</p>
  <p>Remote work has transformed the modern workplace...</p>
</article>
<a href="/blog">More Articles</a>
</body></html>
"""

GENERIC_HTML = "<html><body><h1>Welcome</h1></body></html>"


def test_detects_saas():
    assert detect_business_type(SAAS_HTML) == "SaaS"


def test_detects_local_business():
    assert detect_business_type(LOCAL_HTML) == "LocalBusiness"


def test_detects_ecommerce():
    assert detect_business_type(ECOMMERCE_HTML) == "Ecommerce"


def test_detects_publisher():
    assert detect_business_type(PUBLISHER_HTML) == "Publisher"


def test_defaults_to_generic():
    assert detect_business_type(GENERIC_HTML) == "Generic"
