"""Legacy URL discovery script implementing tiered discovery chain per SSOT §6.3."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urldefrag, urlparse

from shared.http_client import FetchResult, HttpClient

# Add _vendor or sibling crawl-render-audit scripts directory to sys.path for SitemapResult
_THIS_DIR = Path(__file__).resolve().parent
_VENDOR_DIR = _THIS_DIR / "_vendor"
_CRA_SCRIPTS_DIR = _THIS_DIR.parent.parent / "crawl-render-audit" / "scripts"
for _p in (_VENDOR_DIR, _CRA_SCRIPTS_DIR):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from robots_sitemap import (  # type: ignore[import-not-found, import-untyped]
    SitemapResult,
)

MAX_LEGACY_CANDIDATES: int = 50
WAYBACK_SUB_TIMEOUT_SECONDS: float = 5.0
WAYBACK_CDX_ENDPOINT: str = "http://web.archive.org/cdx/search/cdx"
WAYBACK_LIMIT: int = 500
NO_EVIDENCE_REASON: str = (
    "no legacy-URL evidence discoverable via sitemap, internal links, or Wayback"
)


@dataclass
class LegacyUrlCandidate:
    """Discovered candidate legacy URL and its source tier."""

    url: str
    source: str  # "sitemap_orphan" | "internal_link_orphan" | "wayback"


@dataclass
class LegacyDiscoveryResult:
    """Result of legacy URL discovery chain."""

    candidates: list[LegacyUrlCandidate] = field(default_factory=list)
    tier_used: str | None = None  # "sitemap_orphan" | "internal_link_orphan" | "wayback" | None
    total_discovered_count: int = 0
    status: str = "ok"  # "ok" | "partial"
    reason: str | None = None


def _normalize_url_for_compare(url: str) -> str:
    """Normalizes a URL for set membership comparisons (strips fragment, trailing slash, www.)."""
    if not url or not isinstance(url, str):
        return ""
    clean, _ = urldefrag(url.strip())
    parsed = urlparse(clean)
    if not parsed.netloc:
        return clean.rstrip("/").lower()
    netloc = parsed.netloc.lower().removeprefix("www.")
    path = parsed.path.rstrip("/") or "/"
    query = f"?{parsed.query}" if parsed.query else ""
    return f"{netloc}{path}{query}"


def _tier1_from_sitemap(
    sitemap_result: SitemapResult,
    current_nav_set: set[str],
) -> list[LegacyUrlCandidate]:
    """Tier 1: Identify sitemap URLs absent from extracted homepage/sample navigation."""
    if not sitemap_result or not sitemap_result.discovered_page_urls:
        return []

    candidates: list[LegacyUrlCandidate] = []
    seen: set[str] = set()

    for url in sitemap_result.discovered_page_urls:
        norm = _normalize_url_for_compare(url)
        if norm not in current_nav_set and norm not in seen:
            seen.add(norm)
            candidates.append(LegacyUrlCandidate(url=url, source="sitemap_orphan"))

    return candidates


def _tier2_from_internal_links(
    crawled_internal_links: list[str] | None,
    current_nav_set: set[str],
) -> list[LegacyUrlCandidate]:
    """Tier 2: Identify internal link orphans (urls in crawled internal links but not in current nav)."""
    if not crawled_internal_links:
        return []

    candidates: list[LegacyUrlCandidate] = []
    seen: set[str] = set()

    for url in crawled_internal_links:
        norm = _normalize_url_for_compare(url)
        if norm not in current_nav_set and norm not in seen:
            seen.add(norm)
            candidates.append(LegacyUrlCandidate(url=url, source="internal_link_orphan"))

    return candidates


def _clean_domain(domain: str) -> str:
    """Extract clean domain/netloc from domain string."""
    cleaned = domain.strip()
    if cleaned.startswith(("http://", "https://")):
        parsed = urlparse(cleaned)
        cleaned = parsed.netloc or parsed.path
    return cleaned.rstrip("/")


def _parse_wayback_cdx_json(
    json_text: str,
    current_nav_set: set[str],
) -> list[LegacyUrlCandidate]:
    """Parses Wayback CDX JSON response and extracts orphaned original URLs."""
    data = json.loads(json_text)
    if not isinstance(data, list) or len(data) < 2:
        return []

    header = data[0]
    if not isinstance(header, list):
        return []

    try:
        url_idx = header.index("original")
    except ValueError:
        url_idx = 2 if len(header) > 2 else -1

    if url_idx < 0:
        return []

    candidates: list[LegacyUrlCandidate] = []
    seen: set[str] = set()

    for row in data[1:]:
        if isinstance(row, list) and len(row) > url_idx:
            orig_url = str(row[url_idx]).strip()
            norm = _normalize_url_for_compare(orig_url)
            if orig_url and norm not in current_nav_set and norm not in seen:
                seen.add(norm)
                candidates.append(LegacyUrlCandidate(url=orig_url, source="wayback"))

    return candidates


def _fetch_wayback_with_timeout(
    client: HttpClient,
    wayback_url: str,
) -> tuple[FetchResult | None, str | None]:
    """Fetches Wayback CDX API with a strict sub-timeout.

    Uses shutdown(wait=False) on timeout so this function returns
    promptly at WAYBACK_SUB_TIMEOUT_SECONDS regardless of how long the
    abandoned background fetch takes to actually resolve — the thread
    is not forcibly killed (Python cannot do this), but this function
    no longer blocks waiting for it.
    """
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(client.fetch, wayback_url)
    try:
        fetch_res = future.result(timeout=WAYBACK_SUB_TIMEOUT_SECONDS)
        executor.shutdown(wait=False)
        return fetch_res, None
    except FuturesTimeoutError:
        executor.shutdown(wait=False)
        return None, f"Wayback CDX API fetch timed out after {WAYBACK_SUB_TIMEOUT_SECONDS}s"
    except Exception as exc:  # noqa: BLE001
        executor.shutdown(wait=False)
        return None, f"Wayback CDX API fetch failed: {exc}"


def _tier3_from_wayback(
    domain: str,
    client: HttpClient,
    current_nav_set: set[str],
) -> tuple[list[LegacyUrlCandidate], str | None]:
    """Tier 3: Query Wayback Machine CDX API for historical domain URLs."""
    clean_dom = _clean_domain(domain)
    if not clean_dom:
        return [], "Invalid domain supplied for Wayback CDX query"

    wayback_url = (
        f"{WAYBACK_CDX_ENDPOINT}?url={clean_dom}/*"
        f"&output=json&filter=statuscode:200&collapse=urlkey&limit={WAYBACK_LIMIT}"
    )

    fetch_res, err_reason = _fetch_wayback_with_timeout(client, wayback_url)
    if err_reason or fetch_res is None:
        return [], err_reason or "Wayback CDX API fetch failed"

    if fetch_res.status != "ok" or not fetch_res.text:
        reason = fetch_res.reason or f"Wayback CDX fetch status: {fetch_res.status}"
        return [], f"Wayback CDX API fetch failed or blocked: {reason}"

    try:
        candidates = _parse_wayback_cdx_json(fetch_res.text, current_nav_set)
        return candidates, None
    except Exception as exc:  # noqa: BLE001
        return [], f"Failed to parse Wayback CDX JSON: {exc}"


def discover_legacy_urls(
    domain: str,
    client: HttpClient,
    sitemap_result: SitemapResult,
    current_nav_links: list[str],
    crawled_internal_links: list[str] | None = None,
    *,
    enable_wayback: bool = True,
    tier1_known_links: list[str] | None = None,
) -> LegacyDiscoveryResult:
    """Discovers legacy URLs for a domain using a 4-tier discovery chain per SSOT §6.3."""
    try:
        homepage_nav_set = {
            _normalize_url_for_compare(u) for u in (current_nav_links or []) if u
        }
        crawled_norm_set = {
            _normalize_url_for_compare(u) for u in (crawled_internal_links or []) if u
        }
        tier1_extra_set = {
            _normalize_url_for_compare(u) for u in (tier1_known_links or []) if u
        }
        nav_set = homepage_nav_set | crawled_norm_set | tier1_extra_set

        # Tier 1: Sitemap orphans
        t1_candidates = _tier1_from_sitemap(sitemap_result, nav_set)
        if t1_candidates:
            return LegacyDiscoveryResult(
                candidates=t1_candidates[:MAX_LEGACY_CANDIDATES],
                tier_used="sitemap_orphan",
                total_discovered_count=len(t1_candidates),
                status="ok",
                reason=None,
            )

        # Tier 2: Internal link orphans
        t2_candidates = _tier2_from_internal_links(crawled_internal_links, homepage_nav_set)
        if t2_candidates:
            return LegacyDiscoveryResult(
                candidates=t2_candidates[:MAX_LEGACY_CANDIDATES],
                tier_used="internal_link_orphan",
                total_discovered_count=len(t2_candidates),
                status="ok",
                reason=None,
            )

        # Tier 3: Wayback Machine CDX API
        if not enable_wayback:
            return LegacyDiscoveryResult(
                candidates=[],
                tier_used=None,
                total_discovered_count=0,
                status="partial",
                reason="no legacy-URL evidence in sitemap/internal links (Wayback disabled)",
            )

        t3_candidates, t3_err = _tier3_from_wayback(domain, client, nav_set)
        if t3_err:
            return LegacyDiscoveryResult(
                candidates=[],
                tier_used=None,
                total_discovered_count=0,
                status="partial",
                reason=t3_err,
            )

        if t3_candidates:
            return LegacyDiscoveryResult(
                candidates=t3_candidates[:MAX_LEGACY_CANDIDATES],
                tier_used="wayback",
                total_discovered_count=len(t3_candidates),
                status="ok",
                reason=None,
            )

        # Tier 4: No evidence available
        return LegacyDiscoveryResult(
            candidates=[],
            tier_used=None,
            total_discovered_count=0,
            status="partial",
            reason=NO_EVIDENCE_REASON,
        )
    except Exception as exc:  # noqa: BLE001
        return LegacyDiscoveryResult(
            candidates=[],
            tier_used=None,
            status="partial",
            reason=f"Unexpected error in legacy URL discovery: {exc}",
        )
