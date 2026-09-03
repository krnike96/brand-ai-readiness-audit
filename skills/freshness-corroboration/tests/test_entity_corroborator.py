"""Unit tests for entity_corroborator.py script."""

import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from entity_corroborator import (
    audit_entity_corroboration,
)

from shared.http_client import FetchResult, HttpClient

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(filename: str) -> str:
    """Helper to load static HTML text from fixtures directory."""
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_sameas_resolves_wikipedia_name_matches() -> None:
    """sameAs resolves successfully and Wikipedia entity name matches title/H1."""
    html = _load_fixture("entity_page_with_valid_wikipedia_sameas.html")
    client = MagicMock(spec=HttpClient)

    def mock_fetch(url: str) -> FetchResult:
        if "wikipedia.org" in url:
            return FetchResult(
                status="ok",
                url=url,
                status_code=200,
                text="<html><head><title>Acme Corp - Wikipedia</title></head><body><h1>Acme Corp</h1></body></html>",
            )
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch.side_effect = mock_fetch

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name="Acme Corp")

    assert res.status == "ok"
    assert len(res.same_as_checks) == 1
    check = res.same_as_checks[0]
    assert check.url == "https://en.wikipedia.org/wiki/Acme_Corp"
    assert check.resolves is True
    assert check.entity_name_match is True


def test_sameas_resolves_wikipedia_name_does_not_match() -> None:
    """sameAs resolves but Wikipedia title/H1 does not contain expected entity name."""
    html = _load_fixture("entity_page_with_valid_wikipedia_sameas.html")
    client = MagicMock(spec=HttpClient)

    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme_Corp",
        status_code=200,
        text="<html><head><title>Beta Industries - Wikipedia</title></head><body><h1>Beta Industries</h1></body></html>",
    )

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name="Acme Corp")

    assert res.status == "ok"
    assert len(res.same_as_checks) == 1
    check = res.same_as_checks[0]
    assert check.resolves is True
    assert check.entity_name_match is False


def test_sameas_resolves_non_wikipedia_domain() -> None:
    """sameAs resolves on non-Wikipedia domain; entity_name_match stays None."""
    html = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Organization", "sameAs": "https://twitter.com/acme"}
    </script></head><body></body></html>"""

    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://twitter.com/acme",
        status_code=200,
        text="<html><head><title>Acme (@acme) / Twitter</title></head></html>",
    )

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name="Acme Corp")

    assert res.status == "ok"
    assert len(res.same_as_checks) == 1
    check = res.same_as_checks[0]
    assert check.url == "https://twitter.com/acme"
    assert check.resolves is True
    assert check.entity_name_match is None


def test_sameas_fails_to_resolve() -> None:
    """sameAs URL fails HTTP fetch (non-200 / status error); resolves is False."""
    html = _load_fixture("entity_page_with_valid_wikipedia_sameas.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="error",
        url="https://en.wikipedia.org/wiki/Acme_Corp",
        status_code=404,
        reason="Not Found",
    )

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name="Acme Corp")

    assert res.status == "ok"
    assert len(res.same_as_checks) == 1
    check = res.same_as_checks[0]
    assert check.resolves is False
    assert check.entity_name_match is None


def test_sameas_array_multiple_urls() -> None:
    """sameAs expressed as an array produces one SameAsCheck per URL."""
    html = _load_fixture("entity_page_sameas_array.html")
    client = MagicMock(spec=HttpClient)

    def mock_fetch(url: str) -> FetchResult:
        return FetchResult(
            status="ok",
            url=url,
            status_code=200,
            text="<html><head><title>Acme Corp</title></head></html>",
        )

    client.fetch.side_effect = mock_fetch

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name="Acme Corp")

    assert res.status == "ok"
    assert len(res.same_as_checks) == 3
    urls_checked = [check.url for check in res.same_as_checks]
    assert urls_checked == [
        "https://en.wikipedia.org/wiki/Acme_Corp",
        "https://wikidata.org/wiki/Q12345",
        "https://twitter.com/acme",
    ]


def test_datemodified_age_computed_dynamically() -> None:
    """dateModified age_days is computed dynamically from fixture date string."""
    html = _load_fixture("entity_page_with_stale_datemodified.html")
    client = MagicMock(spec=HttpClient)

    res = audit_entity_corroboration("https://example.com/page", html, client)

    assert res.status == "ok"
    assert len(res.freshness_signals) == 1
    signal = res.freshness_signals[0]
    assert signal.source == "dateModified"
    assert signal.raw_value == "2024-01-15T00:00:00Z"

    # Compute expected age dynamically from literal date in fixture
    expected_date = datetime(2024, 1, 15, 0, 0, 0, tzinfo=timezone.utc)
    expected_days = (datetime.now(timezone.utc) - expected_date).days

    assert signal.age_days is not None
    assert abs(signal.age_days - expected_days) <= 1  # Account for minor clock boundary shifts


def test_no_schema_at_all() -> None:
    """Page with no structured data returns status='ok' with empty lists."""
    html = _load_fixture("entity_page_no_schema_at_all.html")
    client = MagicMock(spec=HttpClient)

    res = audit_entity_corroboration("https://example.com/page", html, client)

    assert res.status == "ok"
    assert res.same_as_checks == []
    assert res.freshness_signals == []
    client.fetch.assert_not_called()


def test_malformed_unparseable_date_recorded_with_none_age() -> None:
    """Unparseable date string is recorded as a FreshnessSignal with age_days=None."""
    html = """<!DOCTYPE html><html><head>
    <script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Organization", "dateModified": "INVALID_GARBAGE_DATE"}
    </script></head><body></body></html>"""

    client = MagicMock(spec=HttpClient)
    res = audit_entity_corroboration("https://example.com/page", html, client)

    assert res.status == "ok"
    assert len(res.freshness_signals) == 1
    signal = res.freshness_signals[0]
    assert signal.source == "dateModified"
    assert signal.raw_value == "INVALID_GARBAGE_DATE"
    assert signal.age_days is None


def test_no_expected_entity_name_provided() -> None:
    """When expected_entity_name is None, entity_name_match is None for all checks."""
    html = _load_fixture("entity_page_with_valid_wikipedia_sameas.html")
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="https://en.wikipedia.org/wiki/Acme_Corp",
        status_code=200,
        text="<html><head><title>Acme Corp - Wikipedia</title></head></html>",
    )

    res = audit_entity_corroboration("https://example.com/page", html, client, expected_entity_name=None)

    assert res.status == "ok"
    assert len(res.same_as_checks) == 1
    check = res.same_as_checks[0]
    assert check.resolves is True
    assert check.entity_name_match is None
