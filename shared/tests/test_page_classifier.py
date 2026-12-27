"""Tests for shared/page_classifier.py."""

from pathlib import Path
import pytest
from shared.page_classifier import ClassificationResult, classify_page

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def read_fixture(filename: str) -> str:
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_classify_product_page():
    html = read_fixture("product_page.html")
    res = classify_page(html, "https://example.com/products/widget-1")

    assert isinstance(res, ClassificationResult)
    assert res.page_type == "product"
    assert res.confidence == "high"
    assert len(res.signals_matched) >= 2
    assert all(isinstance(s, str) and len(s) > 0 for s in res.signals_matched)


def test_classify_article_page():
    html = read_fixture("article_page.html")
    res = classify_page(html, "https://example.com/blog/2026/future-ai-auditing")

    assert isinstance(res, ClassificationResult)
    assert res.page_type == "article"
    assert res.confidence == "high"
    assert len(res.signals_matched) >= 2


def test_classify_category_page():
    html = read_fixture("category_page.html")
    res = classify_page(html, "https://example.com/category/gadgets")

    assert isinstance(res, ClassificationResult)
    assert res.page_type == "category"
    assert res.confidence == "high"
    assert len(res.signals_matched) >= 2


def test_classify_home_page():
    html = read_fixture("home_page.html")
    res = classify_page(html, "https://example.com/")

    assert isinstance(res, ClassificationResult)
    assert res.page_type == "home"
    assert res.confidence == "high"
    assert len(res.signals_matched) >= 2


def test_classify_contact_policy_page():
    html = read_fixture("contact_page.html")
    res = classify_page(html, "https://example.com/privacy-policy")

    assert isinstance(res, ClassificationResult)
    assert res.page_type == "contact_policy"
    assert res.confidence == "high"
    assert len(res.signals_matched) >= 2


def test_malformed_html_never_raises():
    malformed_html = read_fixture("malformed.html")
    res1 = classify_page(malformed_html, "https://example.com/")
    assert isinstance(res1, ClassificationResult)

    res2 = classify_page("", "https://example.com/")
    assert isinstance(res2, ClassificationResult)
    assert res2.page_type == "unknown"
    assert res2.confidence == "low"
    assert res2.signals_matched == []


def test_weak_signal_alone_never_high_confidence():
    """Proves original Flaw 5 is closed: /product/ URL path alone MUST NOT produce high confidence."""
    weak_html = read_fixture("ambiguous_weak_signal.html")
    res = classify_page(weak_html, "https://example.com/product/some-generic-page")

    assert isinstance(res, ClassificationResult)
    # Must NOT produce ("product", "high") from URL substring alone
    assert not (res.page_type == "product" and res.confidence == "high")
    if res.page_type == "product":
        assert res.confidence == "low"
        assert res.signals_matched == ["product:url_path"]


def test_news_article_with_nested_subscription_product_is_article():
    """Nested Product inside NewsArticle.isPartOf (Reader Revenue Manager) must not trigger product classification."""
    html = """<!DOCTYPE html><html><head>
    <meta property="og:type" content="article">
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "NewsArticle",
      "headline": "Major policy announcement today",
      "isPartOf": {
        "@type": ["CreativeWork", "Product"],
        "name": "Example Daily",
        "productID": "exampledaily.com:basic"
      }
    }
    </script></head><body>
    <h1>Major policy announcement today</h1>
    <p>Subscribe for $9.99/month to read full coverage.</p>
    </body></html>"""
    res = classify_page(html, "https://exampledaily.com/story/policy-update")
    assert res.page_type == "article"
    assert "product:json_ld_schema" not in res.signals_matched
    assert "article:json_ld_schema" in res.signals_matched


def test_top_level_product_in_jsonld_graph_is_product():
    """Top-level Product inside JSON-LD @graph is still recognized as a product page."""
    html = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {"@type": "WebPage", "name": "Widget"},
        {"@type": "Product", "name": "Widget Pro", "offers": {"@type": "Offer", "price": "49.00"}}
      ]
    }
    </script></head><body><h1>Widget Pro</h1><p>$49.00</p></body></html>"""
    res = classify_page(html, "https://shop.example.com/items/widget-pro")
    assert res.page_type == "product"
    assert "product:json_ld_schema" in res.signals_matched
