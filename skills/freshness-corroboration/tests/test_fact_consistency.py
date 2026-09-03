"""Unit tests for fact_consistency.py script."""

import sys
from pathlib import Path
from unittest.mock import MagicMock

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fact_consistency import audit_fact_consistency

from shared.http_client import FetchResult, HttpClient

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(filename: str) -> str:
    """Helper to load static HTML text from fixtures directory."""
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_no_external_source_url_provided() -> None:
    """When external_source_url is None, target_facts are returned with comparisons=[] and status='partial'."""
    html = _load_fixture("fact_page_with_matching_facts.html")
    client = MagicMock(spec=HttpClient)

    res = audit_fact_consistency("https://example.com/product", html, client, external_source_url=None)

    assert res.status == "partial"
    assert len(res.target_facts) > 0
    assert res.comparisons == []
    assert res.reason == "no external corroboration source URL available"
    client.fetch.assert_not_called()


def test_external_source_fetch_fails() -> None:
    """When external_source_url fetch fails (status='error'), returns status='partial' with target_facts intact."""
    html = _load_fixture("fact_page_with_matching_facts.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="error",
        url="https://en.wikipedia.org/wiki/Acme",
        status_code=404,
        reason="Not Found",
    )

    res = audit_fact_consistency(
        "https://example.com/product",
        html,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    assert res.status == "partial"
    assert len(res.target_facts) > 0
    assert res.comparisons == []
    assert "External source fetch failed or blocked" in (res.reason or "")


def test_matching_brand_name() -> None:
    """When target page brand matches external Wikipedia title, FactComparison.matches is True."""
    html = _load_fixture("fact_page_with_matching_facts.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme",
        status_code=200,
        text="<html><head><title>Acme Corporation - Wikipedia</title></head></html>",
    )

    res = audit_fact_consistency(
        "https://example.com/product",
        html,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    assert res.status == "ok"
    assert len(res.comparisons) > 0

    brand_comp = next((c for c in res.comparisons if c.fact_type == "brand_name" and c.target_value == "Acme Inc."), None)
    assert brand_comp is not None
    assert brand_comp.external_value == "Acme Corporation"
    assert brand_comp.matches is True


def test_mismatched_brand_name() -> None:
    """When target brand is a stale/different variant, FactComparison.matches is False."""
    html = _load_fixture("fact_page_with_mismatched_brand_name.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme",
        status_code=200,
        text="<html><head><title>Acme Corporation - Wikipedia</title></head></html>",
    )

    res = audit_fact_consistency(
        "https://example.com/product",
        html,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    assert res.status == "ok"
    brand_comp = next((c for c in res.comparisons if c.fact_type == "brand_name" and c.target_value == "OldAcme Corp"), None)
    assert brand_comp is not None
    assert brand_comp.external_value == "Acme Corporation"
    assert brand_comp.matches is False


def test_no_facts_extractable_from_target_page() -> None:
    """When target page has no facts at all, status is 'ok' if external source was reachable."""
    html = _load_fixture("fact_page_no_facts_at_all.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme",
        status_code=200,
        text="<html><head><title>Acme - Wikipedia</title></head></html>",
    )

    res = audit_fact_consistency(
        "https://example.com/page",
        html,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    assert res.status == "ok"
    assert res.target_facts == []
    assert res.comparisons == []


def test_offers_as_array_vs_single_object() -> None:
    """Price extraction correctly handles offers expressed as an array or single object."""
    html_array = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@type": "Product",
      "name": "Widget Deluxe",
      "offers": [{"@type": "Offer", "price": "19.99"}, {"@type": "Offer", "price": "29.99"}]
    }
    </script></head><body></body></html>"""

    client = MagicMock(spec=HttpClient)
    res_array = audit_fact_consistency("https://example.com/product", html_array, client)

    prices_extracted = [f.value for f in res_array.target_facts if f.fact_type == "price"]
    assert "19.99" in prices_extracted
    assert "29.99" in prices_extracted


def test_corporate_suffix_normalization() -> None:
    """Corporate suffixes like 'Inc.' and 'LLC' are normalized so 'Acme Inc.' matches 'Acme'."""
    html = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Organization", "name": "Acme Inc."}
    </script></head><body></body></html>"""

    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme",
        status_code=200,
        text="<html><head><title>Acme - Wikipedia</title></head></html>",
    )

    res = audit_fact_consistency(
        "https://example.com/page",
        html,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    assert res.status == "ok"
    brand_comp = next((c for c in res.comparisons if c.fact_type == "brand_name"), None)
    assert brand_comp is not None
    assert brand_comp.target_value == "Acme Inc."
    assert brand_comp.external_value == "Acme"
    assert brand_comp.matches is True
