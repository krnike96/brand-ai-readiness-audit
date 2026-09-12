"""Unit tests for orientation_signals.py script."""

import sys
from pathlib import Path

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from orientation_signals import OrientationSignals, audit_orientation_signals

from shared.page_classifier import ClassificationResult

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(filename: str) -> str:
    """Helper to load static HTML text from fixtures directory."""
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_full_orientation_signals_present() -> None:
    """Full orientation signals present: schema breadcrumbs, search, heading match, and price visibility."""
    html = _load_fixture("deep_page_full_orientation.html")
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals("https://example.com/products/wireless-mouse-x200", html, classification)

    assert res.status == "ok"
    assert res.has_breadcrumbs is True
    assert res.breadcrumb_source == "schema"
    assert res.has_onpage_search is True
    assert res.heading_matches_intent is True
    assert res.key_facts_visible_without_interaction is True


def test_no_orientation_signals_at_all() -> None:
    """Product page with no breadcrumbs, no search box, generic H1 'Welcome', but price present."""
    html = _load_fixture("deep_page_no_orientation_signals.html")
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals("https://example.com/products/wireless-mouse-x200", html, classification)

    assert res.status == "ok"
    assert res.has_breadcrumbs is False
    assert res.breadcrumb_source is None
    assert res.has_onpage_search is False
    assert res.heading_matches_intent is False
    assert res.key_facts_visible_without_interaction is True


def test_text_pattern_breadcrumbs_detected() -> None:
    """Breadcrumbs detected via visible text pattern fallback when schema is absent."""
    html = _load_fixture("deep_page_text_breadcrumbs_only.html")
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals("https://example.com/products/wireless-mouse-x200", html, classification)

    assert res.status == "ok"
    assert res.has_breadcrumbs is True
    assert res.breadcrumb_source == "visible_text"


def test_heading_clarity_assessed_on_article_page() -> None:
    """Heading clarity assessed on article page; key_facts_visible is None."""
    html = _load_fixture("article_page_for_heading_check.html")
    classification = ClassificationResult(page_type="article", confidence="high")

    res = audit_orientation_signals("https://example.com/blog/future-ai-technology", html, classification)

    assert res.status == "ok"
    assert res.heading_matches_intent is True
    assert res.key_facts_visible_without_interaction is None


def test_non_product_article_page_returns_nones() -> None:
    """Home or category pages return None for heading clarity and key facts visibility."""
    html = "<html><head><title>Home</title></head><body><h1>Welcome Home</h1></body></html>"
    classification = ClassificationResult(page_type="home", confidence="high")

    res = audit_orientation_signals("https://example.com/", html, classification)

    assert res.status == "ok"
    assert res.has_breadcrumbs is False
    assert res.breadcrumb_source is None
    assert res.heading_matches_intent is None
    assert res.key_facts_visible_without_interaction is None


def test_no_h1_at_all_returns_false() -> None:
    """Product page with no H1 element sets heading_matches_intent=False (not None)."""
    html = "<html><head><title>Product</title></head><body><p>No heading here</p></body></html>"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals("https://example.com/products/wireless-mouse-x200", html, classification)

    assert res.status == "ok"
    assert res.heading_matches_intent is False


def test_malformed_html_degrades_gracefully() -> None:
    """Malformed or empty HTML degrades gracefully to status='partial' without raising."""
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals("https://example.com/products/item", "", classification)

    assert isinstance(res, OrientationSignals)
    assert res.status == "partial"
    assert "invalid" in (res.reason or "").lower() or "empty" in (res.reason or "").lower()


def test_heading_clarity_generic_word_overlap_not_a_match() -> None:
    """A shared generic word (e.g. 'best') between an unrelated URL slug and H1 must not count as a heading-clarity match."""
    html = "<html><body><h1>Best Sellers This Week</h1></body></html>"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/products/best-running-shoes-2026", html, classification
    )

    assert res.heading_matches_intent is False


def test_heading_clarity_falls_back_when_last_segment_is_pure_id() -> None:
    """URL with numeric/ID suffix falls back to second-to-last path segment for heading match."""
    html = "<html><body><h1>Wireless Mouse Review: Full Breakdown</h1></body></html>"
    classification = ClassificationResult(page_type="article", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/category/wireless-mouse-review/article12345.ece", html, classification
    )

    assert res.heading_matches_intent is True


def test_heading_clarity_last_segment_still_used_when_meaningful() -> None:
    """URL with meaningful last path segment matches directly off last segment without fallback."""
    html = "<html><body><h1>Wireless Mouse X200 Overview</h1></body></html>"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/products/wireless-mouse-x200", html, classification
    )

    assert res.heading_matches_intent is True


def test_heading_clarity_no_meaningful_words_anywhere_still_false() -> None:
    """URL with no word overlap in last or second-to-last path segment returns False."""
    html = "<html><body><h1>Completely Different Heading Title</h1></body></html>"
    classification = ClassificationResult(page_type="article", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/category/unrelated-topic-words/article12345.ece", html, classification
    )

    assert res.heading_matches_intent is False


def test_heading_clarity_single_segment_url_no_fallback_possible() -> None:
    """Single segment URL with bare numeric ID returns heading_matches_intent=None (unmeasurable)."""
    html = "<html><body><h1>Any Heading Here</h1></body></html>"
    classification = ClassificationResult(page_type="article", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/12345", html, classification
    )

    assert res.heading_matches_intent is None


def test_list_based_breadcrumbs_without_separator_characters() -> None:
    """List-based breadcrumbs (<ol><li>...</li></ol> inside <nav>) detected without separator characters."""
    html = "<html><body><nav><ol><li>Home</li><li>Category</li><li>Product Name</li></ol></nav><h1>Product Name</h1></body></html>"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_orientation_signals(
        "https://example.com/products/product-name", html, classification
    )

    assert res.status == "ok"
    assert res.has_breadcrumbs is True
    assert res.breadcrumb_source == "visible_text"


def test_list_based_breadcrumbs_negative_cases() -> None:
    """Single <li> in <nav> or 2+ <li> in non-nav/non-breadcrumb element do not trigger breadcrumb detection."""
    classification = ClassificationResult(page_type="product", confidence="high")

    # Case A: <nav> with only 1 <li> item
    html_single_li = "<html><body><nav><ul><li>Home</li></ul></nav><h1>Product Name</h1></body></html>"
    res_single = audit_orientation_signals("https://example.com/products/product-name", html_single_li, classification)
    assert res_single.has_breadcrumbs is False

    # Case B: <ol> with 2+ <li> items in plain <div> (no <nav> or breadcrumb class)
    html_plain_list = "<html><body><div class='menu'><ol><li>Home</li><li>About</li></ol></div><h1>Product Name</h1></body></html>"
    res_plain = audit_orientation_signals("https://example.com/products/product-name", html_plain_list, classification)
    assert res_plain.has_breadcrumbs is False

