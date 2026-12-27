"""Crawl orchestration for the brand AI-readiness audit.

Given a validated domain, fetches the homepage, discovers additional
pages via ``robots_sitemap.py``, selects a bounded deterministic
sample, and classifies each via ``page_classifier.py``.  Produces
the shared crawled-page set that per-skill invocation (Step 19) will
run against — no detection logic is invoked here.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

# ── sys.path wiring (supports both repo layout and standalone _vendor bundle) ─
_AO_SCRIPTS_DIR = Path(__file__).resolve().parent
_VENDOR_DIR = _AO_SCRIPTS_DIR / "_vendor"
_CRAWL_RENDER_SCRIPTS = _AO_SCRIPTS_DIR.parent.parent / "crawl-render-audit" / "scripts"
_SHARED_PARENT = _AO_SCRIPTS_DIR.parent.parent.parent

for _p in (_VENDOR_DIR, _CRAWL_RENDER_SCRIPTS, _SHARED_PARENT):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from robots_sitemap import (
    SitemapResult,
    audit_robots_and_sitemap,
)

from shared.http_client import FetchResult, HttpClient
from shared.page_classifier import ClassificationResult, classify_page

# ── Named constants ──────────────────────────────────────────────
MAX_SAMPLE_PAGES: int = 15
"""Maximum number of additional pages to sample beyond the homepage.

Bounds runtime per SSOT §7.2 (90 s crawl budget) and the overall
5-minute audit ceiling.  The homepage is always attempted separately
and does not count against this cap.
"""

_NON_PAGE_EXTENSIONS: tuple[str, ...] = (
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".css", ".js", ".mjs", ".map", ".json", ".xml", ".txt",
    ".pdf", ".zip", ".tar", ".gz", ".mp4", ".mp3", ".woff", ".woff2", ".ttf",
)


# ── Data classes ─────────────────────────────────────────────────
@dataclass
class CrawledPage:
    """A single page that the crawl attempted to fetch."""

    url: str
    html: str
    classification: ClassificationResult
    fetch_status: str  # "ok" | "blocked" | "error" | "skipped_robots"
    fetch_reason: str | None = None


@dataclass
class CrawlResult:
    """Aggregate output of a full site crawl."""

    homepage: CrawledPage | None
    sample_pages: list[CrawledPage] = field(default_factory=list)
    sitemap_result: SitemapResult | None = None
    status: str = "ok"  # "ok" | "partial"
    reason: str | None = None


# ── Internal helpers (SRP: one concern each) ─────────────────────
def _normalise_domain(domain: str) -> str:
    """Strip scheme and trailing slash from a domain-or-URL string."""
    d = domain.strip()
    if d.startswith("https://"):
        d = d[len("https://"):]
    elif d.startswith("http://"):
        d = d[len("http://"):]
    return d.rstrip("/")


def _fetch_and_wrap(url: str, client: HttpClient) -> CrawledPage:
    """Fetch a single URL and wrap the outcome in a ``CrawledPage``.

    Never raises.  On any fetch failure the returned ``CrawledPage``
    has ``html=""`` and its ``fetch_status`` reflects the failure mode
    reported by ``HttpClient``.
    """
    result: FetchResult = client.fetch(url)

    html = result.text or ""
    fetch_status = result.status

    classification = classify_page(html, url) if html else ClassificationResult(
        page_type="unknown", confidence="low", signals_matched=[],
    )

    return CrawledPage(
        url=url,
        html=html,
        classification=classification,
        fetch_status=fetch_status,
        fetch_reason=result.reason,
    )


def _extract_homepage_fallback_urls(homepage_url: str, html: str, domain: str) -> list[str]:
    """Extracts deterministic same-host internal page URLs from the homepage when no sitemap exists."""
    if not html:
        return []
    base_host = domain.lower().removeprefix("www.")
    seen: set[str] = set()
    urls: list[str] = []
    home_norm = homepage_url.rstrip("/")

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:  # noqa: BLE001
        return []

    for a_tag in soup.find_all("a", href=True):
        raw_href = a_tag.get("href")
        if not isinstance(raw_href, str):
            continue
        href = raw_href.strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
            continue
        full_url, _ = urldefrag(urljoin(homepage_url, href))
        parsed = urlparse(full_url)
        if parsed.scheme not in ("http", "https"):
            continue
        link_host = parsed.netloc.lower().removeprefix("www.")
        if link_host != base_host:
            continue
        path_lower = parsed.path.lower()
        if path_lower.endswith(_NON_PAGE_EXTENSIONS):
            continue
        if full_url.rstrip("/") == home_norm or full_url in seen:
            continue
        seen.add(full_url)
        urls.append(full_url)

    return urls


def _select_sample_urls(
    discovered_urls: list[str],
    *,
    exclude_url: str,
    max_pages: int = MAX_SAMPLE_PAGES,
) -> list[str]:
    """Select a deterministic bounded sample from discovered URLs.

    Removes ``exclude_url`` (the homepage) if present in the list,
    then takes the first ``max_pages`` entries.  No
    randomisation — determinism is an explicit rubric criterion.
    """
    filtered = [u for u in discovered_urls if u != exclude_url]
    return filtered[:max(0, max_pages)]


def _fetch_and_classify_pages(
    urls: list[str],
    client: HttpClient,
) -> list[CrawledPage]:
    """Fetch and classify each URL, tolerating per-page failures.

    A single page's failure does not abort the loop — the failed page
    is still recorded with its actual ``fetch_status``.
    """
    pages: list[CrawledPage] = []
    for url in urls:
        page = _fetch_and_wrap(url, client)
        pages.append(page)
    return pages


def _is_network_unreachable_failure(page: CrawledPage) -> bool:
    """Returns True only for DNS/connection/TLS failures, never WAF blocks or robots Disallow."""
    reason_lower = (page.fetch_reason or "").lower()
    if page.fetch_status == "blocked":
        return False
    if page.fetch_status == "skipped_robots":
        return any(
            token in reason_lower
            for token in ("network/tls error", "timed out", "connection", "name resolution")
        )
    if page.fetch_status == "error":
        return "http " not in reason_lower
    return False


# ── Public API ───────────────────────────────────────────────────
def crawl_site(
    domain: str,
    client: HttpClient,
    *,
    max_sample_pages: int = MAX_SAMPLE_PAGES,
) -> CrawlResult:
    """Crawl a site: homepage + bounded sample of discovered pages.

    Parameters
    ----------
    domain:
        A bare domain (e.g. ``"example.com"``) or a full URL.  The
        homepage is always ``https://{domain}/`` after normalisation,
        with a ``www.`` fallback only on DNS/network/TLS failures
        (never on WAF blocks or robots.txt Disallow directives).
    client:
        Pre-constructed ``HttpClient`` — this module never creates its
        own.
    max_sample_pages:
        Maximum number of additional pages to fetch beyond the homepage.

    Returns
    -------
    CrawlResult
        Always returns a well-formed result; never raises.  A totally
        unreachable domain still produces a ``CrawlResult`` whose
        ``homepage`` records the failure, ``sample_pages`` is empty,
        and ``status`` is ``"partial"``.
    """
    # Normalise domain ──────────────────────────────────────
    clean_domain = _normalise_domain(domain)
    homepage_url = f"https://{clean_domain}/"

    # 1. Fetch homepage (always attempted) ──────────────────
    homepage = _fetch_and_wrap(homepage_url, client)

    # Fallback to https://www.<domain>/ only if bare host failed at network/TLS level
    if (
        homepage.fetch_status != "ok"
        and not clean_domain.lower().startswith("www.")
        and _is_network_unreachable_failure(homepage)
    ):
        www_domain = f"www.{clean_domain}"
        www_homepage = _fetch_and_wrap(f"https://{www_domain}/", client)
        if www_homepage.fetch_status == "ok":
            clean_domain = www_domain
            homepage_url = www_homepage.url
            homepage = www_homepage

    status = "ok"
    reason: str | None = None

    if homepage.fetch_status not in ("ok",):
        status = "partial"
        detail = f" ({homepage.fetch_reason})" if homepage.fetch_reason else ""
        reason = f"Homepage fetch failed: status={homepage.fetch_status}{detail}"

    # 2. Discover pages via robots/sitemap (reserve budget for sample page crawling)
    reserve_for_crawl = 0
    try:
        rem = client.requests_remaining()
        if isinstance(rem, int) and rem > 0:
            reserve_for_crawl = min(max(max_sample_pages, 4), rem // 2)
    except Exception:  # noqa: BLE001
        reserve_for_crawl = 0

    sitemap_result = audit_robots_and_sitemap(
        clean_domain, client, reserve_requests=reserve_for_crawl
    )

    if sitemap_result.status == "partial":
        status = "partial"
        reason = sitemap_result.reason or "Sitemap discovery partial"

    # 3. Select bounded sample (fall back to homepage links when sitemap yields none)
    candidate_urls = sitemap_result.discovered_page_urls
    if not candidate_urls and homepage.fetch_status == "ok" and homepage.html:
        candidate_urls = _extract_homepage_fallback_urls(homepage_url, homepage.html, clean_domain)

    sample_urls = _select_sample_urls(
        candidate_urls,
        exclude_url=homepage_url,
        max_pages=max_sample_pages,
    )

    # 4. Fetch + classify each sample page ──────────────────
    sample_pages = _fetch_and_classify_pages(sample_urls, client)

    return CrawlResult(
        homepage=homepage,
        sample_pages=sample_pages,
        sitemap_result=sitemap_result,
        status=status,
        reason=reason,
    )
