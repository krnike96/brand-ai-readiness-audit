"""Tests for skills/identity-clarity-audit/scripts/entity_disambiguation.py."""

from pathlib import Path
import sys
from unittest.mock import patch

# Add skill scripts directory to sys.path to handle hyphenated folder names
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from entity_disambiguation import (
    EntityDisambiguationResult,
    audit_entity_disambiguation,
)
from shared.page_classifier import ClassificationResult

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def read_fixture(filename: str) -> str:
    """Reads static HTML fixture content."""
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_generic_brand_no_disambiguation():
    """Test generic brand name without disambiguating schema fields."""
    html = read_fixture("entity_generic_brand_no_disambiguation.html")
    url = "https://example.com/about"
    classification = ClassificationResult(page_type="home", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.brand is not None
    assert res.brand.brand_name == "Shell"
    assert res.brand.is_generic_name is True
    assert res.brand.has_disambiguating_schema is False
    assert res.brand.disambiguating_fields_found == []
    assert res.has_any_organization_schema is True


def test_distinctive_brand_with_schema():
    """Test distinctive brand name with sameAs and address disambiguating schema."""
    html = read_fixture("entity_distinctive_brand_with_schema.html")
    url = "https://example.com/company"
    classification = ClassificationResult(page_type="home", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.brand is not None
    assert res.brand.brand_name == "AcroTech Solutions"
    assert res.brand.is_generic_name is False
    assert res.brand.has_disambiguating_schema is True
    assert "sameAs" in res.brand.disambiguating_fields_found
    assert "address" in res.brand.disambiguating_fields_found
    assert res.has_any_organization_schema is True


def test_no_brand_name_found():
    """Test page with no Organization or Brand schema block."""
    html = "<html><body><h1>Plain Page</h1></body></html>"
    url = "https://example.com/plain"
    classification = ClassificationResult(page_type="home", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.brand is None
    assert res.has_any_organization_schema is False


def test_non_home_page_no_schema_has_any_org_schema_false():
    """Test non-home page with no schema returns has_any_organization_schema=False."""
    html = "<html><body><h1>Plain Page</h1></body></html>"
    url = "https://example.com/plain"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.has_any_organization_schema is False


def test_structured_category_via_schema_property():
    """Test product page with a schema.org category property on Product block."""
    html = read_fixture("category_structured_schema.html")
    url = "https://example.com/products/alpine-jacket"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.category is not None
    assert res.category.has_structured_category is True
    assert res.category.category_source == "schema_category"
    assert res.category.relies_on_descriptive_copy_only is False


def test_structured_category_via_breadcrumb_only():
    """Test product page with BreadcrumbList schema but no Product category property."""
    html = read_fixture("category_breadcrumb_only.html")
    url = "https://example.com/products/trail-shoe"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.category is not None
    assert res.category.has_structured_category is True
    assert res.category.category_source == "breadcrumb"
    assert res.category.relies_on_descriptive_copy_only is False


def test_descriptive_copy_only_category_round2_q4_proof():
    """Test product page relying on descriptive marketing copy only (Round 2 Q4 proof)."""
    html = read_fixture("category_descriptive_copy_only.html")
    url = "https://example.com/products/trail-runner-x"
    classification = ClassificationResult(page_type="product", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.category is not None
    assert res.category.has_structured_category is False
    assert res.category.category_source is None
    assert res.category.relies_on_descriptive_copy_only is True


def test_non_product_page_category_is_none():
    """Test non-product page returns category = None."""
    html = read_fixture("category_structured_schema.html")
    url = "https://example.com/blog/alpine-jacket-review"
    classification = ClassificationResult(page_type="article", confidence="high")

    res = audit_entity_disambiguation(url, html, classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "ok"
    assert res.category is None


def test_malformed_html_never_raises():
    """Test malformed HTML or extruct exception degrades gracefully to status='partial'."""
    url = "https://example.com/bad"
    classification = ClassificationResult(page_type="product", confidence="high")

    with patch("extruct.extract", side_effect=Exception("Corrupted HTML syntax")):
        res = audit_entity_disambiguation(url, "<html>bad", classification)

    assert isinstance(res, EntityDisambiguationResult)
    assert res.status == "partial"
    assert res.reason is not None
    assert "Corrupted HTML syntax" in res.reason
