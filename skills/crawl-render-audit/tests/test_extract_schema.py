"""Tests for skills/crawl-render-audit/scripts/extract_schema.py."""

from pathlib import Path
import sys
import pytest

# Add skill scripts directory to sys.path to handle hyphenated folder names
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from extract_schema import SchemaExtractionResult, audit_structured_data
from shared.page_classifier import classify_page

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def read_fixture(filename: str) -> str:
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_complete_schema_on_product_page():
    html = read_fixture("product_page_complete_schema.html")
    url = "https://example.com/products/superwidget"
    classification = classify_page(html, url)

    assert classification.page_type == "product"

    res = audit_structured_data(url, html, classification)

    assert isinstance(res, SchemaExtractionResult)
    assert res.page_url == url
    assert res.page_type == "product"
    assert res.json_ld_found is True
    assert res.status == "ok"
    assert len(res.schemas) == 1
    assert res.schemas[0].schema_type == "Product"
    assert res.schemas[0].present is True
    assert res.schemas[0].required_props_missing == []


def test_missing_schema_entirely_on_product_page():
    html = read_fixture("product_page_missing_schema.html")
    url = "https://example.com/products/gizmo"
    classification = classify_page(html, url)

    assert classification.page_type == "product"

    res = audit_structured_data(url, html, classification)

    assert isinstance(res, SchemaExtractionResult)
    assert res.page_url == url
    assert res.page_type == "product"
    assert res.json_ld_found is False
    assert res.microdata_found is False
    assert res.status == "ok"
    assert len(res.schemas) == 1
    assert res.schemas[0].schema_type == "Product"
    assert res.schemas[0].present is False
    assert res.schemas[0].required_props_missing == ["name", "offers"]


def test_incomplete_schema_on_product_page():
    html = read_fixture("product_page_incomplete_schema.html")
    url = "https://example.com/products/progadget"
    classification = classify_page(html, url)

    assert classification.page_type == "product"

    res = audit_structured_data(url, html, classification)

    assert isinstance(res, SchemaExtractionResult)
    assert res.page_url == url
    assert res.page_type == "product"
    assert res.json_ld_found is True
    assert res.status == "ok"
    assert len(res.schemas) == 1
    assert res.schemas[0].schema_type == "Product"
    assert res.schemas[0].present is True
    assert res.schemas[0].required_props_missing == ["offers"]


def test_non_product_page_never_flags_missing_product_schema():
    """Flaw 5 Gate Proof: Non-product pages must never report a missing Product schema."""
    html = read_fixture("article_page_no_product_schema_expected.html")
    url = "https://example.com/blog/automation-trends"
    classification = classify_page(html, url)

    assert classification.page_type == "article"

    res = audit_structured_data(url, html, classification)

    assert isinstance(res, SchemaExtractionResult)
    assert res.page_type == "article"
    assert res.status == "ok"

    # Explicitly verify NO schema in result asserts a missing Product schema
    missing_product_schemas = [
        s for s in res.schemas if s.schema_type == "Product" and s.present is False
    ]
    assert len(missing_product_schemas) == 0


def test_malformed_unparseable_markup_never_raises():
    html = "<html><body><script type='application/ld+json'>{{invalid json schema...</script></body></html>"
    url = "https://example.com/bad-markup"
    html_class = read_fixture("product_page_missing_schema.html")
    classification = classify_page(html_class, url)

    res = audit_structured_data(url, html, classification)

    assert isinstance(res, SchemaExtractionResult)
    assert res.page_url == url
    assert res.status in ("ok", "partial")


def test_complete_schema_microdata_only():
    """Proves microdata Product blocks are validated correctly, not
    misread as missing properties due to extruct's nested shape."""
    html = read_fixture("product_page_microdata_complete.html")
    url = "https://example.com/products/microdata-widget"
    classification = classify_page(html, url)

    assert classification.page_type == "product"

    res = audit_structured_data(url, html, classification)

    assert res.microdata_found is True
    assert res.json_ld_found is False
    assert len(res.schemas) == 1
    assert res.schemas[0].schema_type == "Product"
    assert res.schemas[0].present is True
    assert res.schemas[0].required_props_missing == []

