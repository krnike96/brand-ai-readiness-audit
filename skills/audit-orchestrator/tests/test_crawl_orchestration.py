"""Tests for skills/audit-orchestrator/scripts/crawl_orchestration.py.

All HTTP calls are mocked — no live network traffic.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock

# ── sys.path wiring ──────────────────────────────────────────────
AO_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
if str(AO_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(AO_SCRIPTS))

CRAWL_RENDER_SCRIPTS = (
    Path(__file__).resolve().parent.parent.parent
    / "crawl-render-audit"
    / "scripts"
)
if str(CRAWL_RENDER_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(CRAWL_RENDER_SCRIPTS))

SHARED_PARENT = Path(__file__).resolve().parent.parent.parent.parent
if str(SHARED_PARENT) not in sys.path:
    sys.path.insert(0, str(SHARED_PARENT))

from crawl_orchestration import (
    MAX_SAMPLE_PAGES,
    CrawlResult,
    crawl_site,
)

from shared.http_client import FetchResult

# ── Helpers ──────────────────────────────────────────────────────

_MINIMAL_HTML = "<html><body><p>Hello</p></body></html>"
_ROBOTS_WITH_SITEMAP = "User-agent: *\nAllow: /\nSitemap: https://example.com/sitemap.xml"


def _make_sitemap_xml(urls: list[str]) -> str:
    """Build a trivial sitemap XML containing the given URLs."""
    locs = "\n".join(f"<url><loc>{u}</loc></url>" for u in urls)
    return f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locs}</urlset>'


def _build_mock_client(
    responses: dict[str, FetchResult],
    *,
    default_status: str = "error",
    default_reason: str = "not mocked",
) -> MagicMock:
    """Build a mock HttpClient whose ``fetch()`` returns URL-keyed responses."""
    client = MagicMock()

    def _fetch(url: str) -> FetchResult:
        if url in responses:
            return responses[url]
        return FetchResult(status=default_status, url=url, reason=default_reason)

    client.fetch.side_effect = _fetch
    return client


def _ok_fetch(url: str, text: str = _MINIMAL_HTML) -> FetchResult:
    return FetchResult(status="ok", url=url, status_code=200, text=text, headers={})


def _error_fetch(url: str, reason: str = "DNS failure") -> FetchResult:
    return FetchResult(status="error", url=url, reason=reason)


def _generate_urls(domain: str, count: int) -> list[str]:
    """Generate a list of deterministic page URLs."""
    return [f"https://{domain}/page-{i}" for i in range(count)]


# ── Test 1: Successful crawl with capped sample ─────────────────
def test_successful_crawl_caps_at_max_sample_pages():
    """Homepage ok, sitemap has 20 URLs → only MAX_SAMPLE_PAGES sampled."""
    domain = "example.com"
    sitemap_urls = _generate_urls(domain, 20)
    sitemap_xml = _make_sitemap_xml(sitemap_urls)

    responses = {
        f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
        f"https://{domain}/robots.txt": _ok_fetch(
            f"https://{domain}/robots.txt", _ROBOTS_WITH_SITEMAP,
        ),
        f"https://{domain}/sitemap.xml": _ok_fetch(
            f"https://{domain}/sitemap.xml", sitemap_xml,
        ),
    }
    for u in sitemap_urls:
        responses[u] = _ok_fetch(u)

    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert isinstance(result, CrawlResult)
    assert result.homepage is not None
    assert result.homepage.fetch_status == "ok"
    assert len(result.sample_pages) == MAX_SAMPLE_PAGES
    assert result.status == "ok"
    assert result.sitemap_result is not None

    for page in result.sample_pages:
        assert page.classification is not None


# ── Test 2: Fewer than MAX_SAMPLE_PAGES discovered ──────────────
def test_fewer_than_max_sample_pages():
    """Sitemap has 5 URLs → all 5 sampled, not padded."""
    domain = "small.com"
    sitemap_urls = _generate_urls(domain, 5)
    sitemap_xml = _make_sitemap_xml(sitemap_urls)

    responses = {
        f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
        f"https://{domain}/robots.txt": _ok_fetch(
            f"https://{domain}/robots.txt",
            f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml",
        ),
        f"https://{domain}/sitemap.xml": _ok_fetch(
            f"https://{domain}/sitemap.xml", sitemap_xml,
        ),
    }
    for u in sitemap_urls:
        responses[u] = _ok_fetch(u)

    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert len(result.sample_pages) == 5
    assert result.status == "ok"


# ── Test 3: Zero discovered pages ───────────────────────────────
def test_zero_discovered_pages():
    """Empty sitemap → sample_pages=[], homepage still present, status ok."""
    domain = "empty.com"
    empty_sitemap = _make_sitemap_xml([])

    responses = {
        f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
        f"https://{domain}/robots.txt": _ok_fetch(
            f"https://{domain}/robots.txt",
            f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml",
        ),
        f"https://{domain}/sitemap.xml": _ok_fetch(
            f"https://{domain}/sitemap.xml", empty_sitemap,
        ),
    }
    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert result.homepage is not None
    assert result.homepage.fetch_status == "ok"
    assert result.sample_pages == []
    assert result.status == "ok"


# ── Test 4: Homepage fetch fails ────────────────────────────────
def test_homepage_fetch_fails():
    """Homepage returns error → homepage.fetch_status='error', status='partial'."""
    domain = "unreachable.com"
    responses = {
        f"https://{domain}/": _error_fetch(f"https://{domain}/", "DNS failure"),
        f"https://{domain}/robots.txt": _error_fetch(
            f"https://{domain}/robots.txt", "DNS failure",
        ),
    }
    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert result.homepage is not None
    assert result.homepage.fetch_status == "error"
    assert result.homepage.html == ""
    assert result.status == "partial"
    assert result.reason is not None


# ── Test 5: One sample page fails, rest succeed ─────────────────
def test_one_sample_page_fails_rest_succeed():
    """One sample page errors; it's still recorded, overall status stays ok."""
    domain = "mostly-ok.com"
    sitemap_urls = _generate_urls(domain, 5)
    sitemap_xml = _make_sitemap_xml(sitemap_urls)

    responses = {
        f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
        f"https://{domain}/robots.txt": _ok_fetch(
            f"https://{domain}/robots.txt",
            f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml",
        ),
        f"https://{domain}/sitemap.xml": _ok_fetch(
            f"https://{domain}/sitemap.xml", sitemap_xml,
        ),
    }
    for i, u in enumerate(sitemap_urls):
        if i == 2:
            responses[u] = _error_fetch(u, "Connection reset")
        else:
            responses[u] = _ok_fetch(u)

    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert len(result.sample_pages) == 5
    assert result.sample_pages[2].fetch_status == "error"
    assert result.sample_pages[2].html == ""
    assert result.status == "ok"


# ── Test 6: Sitemap discovery returns partial ────────────────────
def test_sitemap_partial_propagates():
    """robots.txt blocked → sitemap returns partial → crawl status partial."""
    domain = "blocked-robots.com"
    responses = {
        f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
        f"https://{domain}/robots.txt": FetchResult(
            status="blocked", url=f"https://{domain}/robots.txt",
            status_code=403, reason="WAF or anti-bot challenge detected",
        ),
    }
    client = _build_mock_client(responses)
    result = crawl_site(domain, client)

    assert result.status == "partial"
    assert result.reason is not None
    assert result.homepage is not None
    assert result.homepage.fetch_status == "ok"


# ── Test 7: Sample selection is deterministic ────────────────────
def test_sample_selection_deterministic():
    """Two runs with the same 20-URL sitemap select the same 15 URLs in order."""
    domain = "deterministic.com"
    sitemap_urls = _generate_urls(domain, 20)
    sitemap_xml = _make_sitemap_xml(sitemap_urls)

    def _make_client() -> MagicMock:
        responses = {
            f"https://{domain}/": _ok_fetch(f"https://{domain}/"),
            f"https://{domain}/robots.txt": _ok_fetch(
                f"https://{domain}/robots.txt",
                f"User-agent: *\nAllow: /\nSitemap: https://{domain}/sitemap.xml",
            ),
            f"https://{domain}/sitemap.xml": _ok_fetch(
                f"https://{domain}/sitemap.xml", sitemap_xml,
            ),
        }
        for u in sitemap_urls:
            responses[u] = _ok_fetch(u)
        return _build_mock_client(responses)

    result_a = crawl_site(domain, _make_client())
    result_b = crawl_site(domain, _make_client())

    urls_a = [p.url for p in result_a.sample_pages]
    urls_b = [p.url for p in result_b.sample_pages]

    assert len(urls_a) == MAX_SAMPLE_PAGES
    assert urls_a == urls_b
