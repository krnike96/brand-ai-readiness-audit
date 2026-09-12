"""Unit tests for legacy_url_discovery.py script."""

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

# Add crawl-render-audit scripts directory to sys.path to access SitemapResult
CRA_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "crawl-render-audit" / "scripts"
if str(CRA_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(CRA_SCRIPTS_DIR))

from legacy_url_discovery import (
    LegacyUrlCandidate,
    discover_legacy_urls,
)
from robots_sitemap import SitemapResult

from shared.http_client import FetchResult, HttpClient


def test_tier1_sitemap_orphans_fire() -> None:
    """Tier 1 fires when sitemap orphans exist; client.fetch is not called."""
    client = MagicMock(spec=HttpClient)
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=[
            "https://example.com/nav1",
            "https://example.com/orphan1",
            "https://example.com/orphan2",
        ],
    )
    current_nav_links = ["https://example.com/nav1"]

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "ok"
    assert res.tier_used == "sitemap_orphan"
    assert len(res.candidates) == 2
    assert res.candidates == [
        LegacyUrlCandidate(url="https://example.com/orphan1", source="sitemap_orphan"),
        LegacyUrlCandidate(url="https://example.com/orphan2", source="sitemap_orphan"),
    ]
    client.fetch.assert_not_called()


def test_tier1_sitemap_orphan_checks_full_crawled_internal_links() -> None:
    """Sitemap URL absent from homepage nav but present in crawled_internal_links is NOT flagged as an orphan."""
    client = MagicMock(spec=HttpClient)
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=[
            "https://example.com/homepage-link",
            "https://example.com/inner-page-link",
        ],
    )
    current_nav_links = ["https://example.com/homepage-link"]
    crawled_internal_links = [
        "https://example.com/homepage-link",
        "https://example.com/inner-page-link",
    ]

    res = discover_legacy_urls(
        "example.com",
        client,
        sitemap_res,
        current_nav_links,
        crawled_internal_links=crawled_internal_links,
    )

    assert res.tier_used != "sitemap_orphan"
    assert not any(c.source == "sitemap_orphan" for c in res.candidates)


def test_tier2_internal_link_orphans_fire() -> None:
    """Tier 1 empty, tier 2 fires when crawled_internal_links contain orphans."""
    client = MagicMock(spec=HttpClient)
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=["https://example.com/nav1"],
    )
    current_nav_links = ["https://example.com/nav1"]
    crawled_internal_links = ["https://example.com/nav1", "https://example.com/internal_orphan"]

    res = discover_legacy_urls(
        "example.com",
        client,
        sitemap_res,
        current_nav_links,
        crawled_internal_links=crawled_internal_links,
    )

    assert res.status == "ok"
    assert res.tier_used == "internal_link_orphan"
    assert len(res.candidates) == 1
    assert res.candidates == [
        LegacyUrlCandidate(url="https://example.com/internal_orphan", source="internal_link_orphan")
    ]
    client.fetch.assert_not_called()


def test_tier3_wayback_cdx_fires() -> None:
    """Tiers 1 & 2 empty; Tier 3 Wayback CDX API fires and excludes current_nav_links."""
    client = MagicMock(spec=HttpClient)
    cdx_payload = json.dumps([
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"],
        ["com,example)/nav1", "20200101", "https://example.com/nav1", "text/html", "200", "abc", "100"],
        ["com,example)/old1", "20200101", "https://example.com/old1", "text/html", "200", "xyz", "200"],
    ])
    client.fetch.return_value = FetchResult(
        status="ok",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        status_code=200,
        text=cdx_payload,
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=["https://example.com/nav1"],
    )
    current_nav_links = ["https://example.com/nav1"]

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "ok"
    assert res.tier_used == "wayback"
    assert len(res.candidates) == 1
    assert res.candidates == [
        LegacyUrlCandidate(url="https://example.com/old1", source="wayback")
    ]
    client.fetch.assert_called_once()


def test_all_tiers_empty() -> None:
    """All tiers yield zero candidates; returns partial status with documented reason."""
    client = MagicMock(spec=HttpClient)
    cdx_payload = json.dumps([
        ["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"]
    ])
    client.fetch.return_value = FetchResult(
        status="ok",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        status_code=200,
        text=cdx_payload,
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=["https://example.com/nav1"],
    )
    current_nav_links = ["https://example.com/nav1"]

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "partial"
    assert res.tier_used is None
    assert res.candidates == []
    assert res.reason == "no legacy-URL evidence discoverable via sitemap, internal links, or Wayback"


def test_wayback_fetch_blocked_graceful() -> None:
    """Wayback fetch blocked by robots/WAF does not raise and returns partial result."""
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="blocked",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        reason="Blocked by WAF",
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=[],
    )
    current_nav_links = ["https://example.com/nav1"]

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "partial"
    assert res.tier_used is None
    assert res.candidates == []
    assert "Wayback CDX API fetch failed or blocked" in (res.reason or "")


def test_malformed_wayback_json_graceful() -> None:
    """Malformed Wayback JSON response body degrades gracefully to partial status without exception."""
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        status_code=200,
        text="NOT VALID JSON {{{",
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=[],
    )
    current_nav_links = ["https://example.com/nav1"]

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "partial"
    assert res.tier_used is None
    assert res.candidates == []
    assert "Failed to parse Wayback CDX JSON" in (res.reason or "")


def test_candidate_cap_enforced() -> None:
    """Wayback response with 100+ candidates is capped at 50."""
    client = MagicMock(spec=HttpClient)
    rows = [["urlkey", "timestamp", "original", "mimetype", "statuscode", "digest", "length"]]
    for i in range(100):
        rows.append([
            f"com,example)/page{i}",
            "20200101",
            f"https://example.com/page{i}",
            "text/html",
            "200",
            "hash",
            "100",
        ])

    client.fetch.return_value = FetchResult(
        status="ok",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        status_code=200,
        text=json.dumps(rows),
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=[],
    )
    current_nav_links = []

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "ok"
    assert res.tier_used == "wayback"
    assert len(res.candidates) == 50


def test_wayback_slow_fetch_bounded_by_sub_timeout() -> None:
    """A client.fetch() that hangs past WAYBACK_SUB_TIMEOUT_SECONDS does not block discover_legacy_urls() past that bound."""
    import time
    from unittest.mock import MagicMock

    def slow_fetch(url: str) -> FetchResult:
        time.sleep(30)  # far longer than WAYBACK_SUB_TIMEOUT_SECONDS
        return FetchResult(status="ok", url=url, status_code=200, text="[]")

    client = MagicMock(spec=HttpClient)
    client.fetch.side_effect = slow_fetch

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=[],
    )
    current_nav_links: list[str] = []

    start = time.monotonic()
    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)
    elapsed = time.monotonic() - start

    assert elapsed < 10.0  # well under the 30s the mock would otherwise force
    assert res.status == "partial"
    assert "timed out" in (res.reason or "")


def test_total_discovered_count_over_cap() -> None:
    """total_discovered_count reflects pre-truncation count (75) when candidate cap (50) is enforced."""
    client = MagicMock(spec=HttpClient)
    sitemap_urls = [f"https://example.com/orphan{i}" for i in range(75)]
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=sitemap_urls,
    )
    current_nav_links: list[str] = []

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "ok"
    assert res.tier_used == "sitemap_orphan"
    assert len(res.candidates) == 50
    assert res.total_discovered_count == 75


def test_total_discovered_count_under_cap() -> None:
    """total_discovered_count equals len(candidates) when count is under cap."""
    client = MagicMock(spec=HttpClient)
    sitemap_urls = [f"https://example.com/orphan{i}" for i in range(10)]
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=sitemap_urls,
    )
    current_nav_links: list[str] = []

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "ok"
    assert res.tier_used == "sitemap_orphan"
    assert len(res.candidates) == 10
    assert res.total_discovered_count == 10


def test_total_discovered_count_tier4_defaults_to_zero() -> None:
    """total_discovered_count defaults to 0 on Tier 4 (no evidence discoverable)."""
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok",
        url="http://web.archive.org/cdx/search/cdx?url=example.com/*",
        status_code=200,
        text="[]",
    )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url=None,
        discovered_page_urls=[],
    )
    current_nav_links: list[str] = []

    res = discover_legacy_urls("example.com", client, sitemap_res, current_nav_links)

    assert res.status == "partial"
    assert res.candidates == []
    assert res.total_discovered_count == 0

