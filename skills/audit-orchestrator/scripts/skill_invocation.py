"""Per-skill invocation module for brand AI-readiness audit.

Runs all 4 skills' detection scripts against each page in a CrawlResult
plus the one site-level legacy URL discovery check.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

from bs4 import BeautifulSoup

# ── sys.path wiring (supports both repo layout and standalone _vendor bundle) ─
_AO_SCRIPTS_DIR = Path(__file__).resolve().parent
_SKILLS_DIR = _AO_SCRIPTS_DIR.parent.parent
_VENDOR_DIR = _AO_SCRIPTS_DIR / "_vendor"

_CRAWL_RENDER_SCRIPTS = _SKILLS_DIR / "crawl-render-audit" / "scripts"
_FRESHNESS_SCRIPTS = _SKILLS_DIR / "freshness-corroboration" / "scripts"
_ENGAGEMENT_SCRIPTS = _SKILLS_DIR / "engagement-audit" / "scripts"
_IDENTITY_SCRIPTS = _SKILLS_DIR / "identity-clarity-audit" / "scripts"
_SHARED_PARENT = _SKILLS_DIR.parent

for _p in (
    _AO_SCRIPTS_DIR,
    _VENDOR_DIR,
    _CRAWL_RENDER_SCRIPTS,
    _FRESHNESS_SCRIPTS,
    _ENGAGEMENT_SCRIPTS,
    _IDENTITY_SCRIPTS,
    _SHARED_PARENT,
):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import CrawledPage, CrawlResult
from entity_corroborator import (
    EntityCorroborationResult,
    SameAsCheck,
    audit_entity_corroboration,
)
from entity_disambiguation import (
    EntityDisambiguationResult,
    audit_entity_disambiguation,
)
from extract_schema import (
    SchemaExtractionResult,
    audit_structured_data,
)
from fact_consistency import (
    FactConsistencyResult,
    audit_fact_consistency,
)
from legacy_url_discovery import (
    LegacyDiscoveryResult,
    discover_legacy_urls,
)
from mobile_perf_check import (
    MobilePerfResult,
    audit_mobile_perf,
)
from orientation_signals import (
    OrientationSignals,
    audit_orientation_signals,
)
from render_diff import RenderDiffResult, audit_render_gap

from shared.http_client import HttpClient


# ── Data classes ─────────────────────────────────────────────────
@dataclass
class PageSkillResults:
    """All per-skill raw results for one crawled page."""

    page_url: str
    render_diff: RenderDiffResult | None = None
    schema_extraction: SchemaExtractionResult | None = None
    entity_corroboration: EntityCorroborationResult | None = None
    fact_consistency: FactConsistencyResult | None = None
    orientation: OrientationSignals | None = None
    mobile_perf: MobilePerfResult | None = None
    entity_disambiguation: EntityDisambiguationResult | None = None


@dataclass
class SiteSkillResults:
    """All per-page results plus the one site-level result."""

    per_page: list[PageSkillResults] = field(default_factory=list)
    legacy_url_discovery: LegacyDiscoveryResult | None = None


# ── Helper functions (SRP) ───────────────────────────────────────
def _extract_nav_links(html: str, base_url: str) -> list[str]:
    """Extract links from HTML <a href="..."> tags, resolving relative URLs."""
    if not html or not isinstance(html, str) or not html.strip():
        return []

    links: list[str] = []
    seen: set[str] = set()

    try:
        soup = BeautifulSoup(html, "lxml")
        for a_tag in soup.find_all("a", href=True):
            href = a_tag.get("href")
            if not href or not isinstance(href, str):
                continue
            href_clean = href.strip()
            if not href_clean or href_clean.startswith(
                ("#", "javascript:", "mailto:", "tel:")
            ):
                continue
            full_url, _ = urldefrag(urljoin(base_url, href_clean))
            if full_url not in seen:
                seen.add(full_url)
                links.append(full_url)
    except Exception:  # noqa: BLE001
        return []

    return links


def _extract_same_host_links(pages: list[CrawledPage], domain: str) -> list[str]:
    """Collects sample page URLs plus same-host <a href> links extracted from their HTML."""
    normalized_domain = domain.lower().removeprefix("www.")
    seen: set[str] = set()
    collected: list[str] = []

    def _add(url: str) -> None:
        clean_url, _ = urldefrag(url)
        if clean_url and clean_url not in seen:
            seen.add(clean_url)
            collected.append(clean_url)

    for page in pages:
        if page.url:
            _add(page.url)
        if not page.html:
            continue
        for link in _extract_nav_links(page.html, page.url):
            link_host = urlparse(link).netloc.lower().removeprefix("www.")
            if link_host == normalized_domain:
                _add(link)

    return collected


def _derive_expected_entity_name(
    schema_res: SchemaExtractionResult | None,
    disambig_res: EntityDisambiguationResult | None,
) -> str | None:
    """Derive expected brand/organization name from prior page audit results."""
    if disambig_res and disambig_res.brand and disambig_res.brand.brand_name:
        return disambig_res.brand.brand_name
    return None


def _extract_wikipedia_sameas(
    corroboration_res: EntityCorroborationResult | None,
) -> str | None:
    """Extract a resolved Wikipedia/Wikidata sameAs URL from corroboration checks."""
    if not corroboration_res or not corroboration_res.same_as_checks:
        return None

    for check in corroboration_res.same_as_checks:
        if check.resolves and check.url:
            url_lower = check.url.lower()
            if any(dom in url_lower for dom in ("wikipedia.org", "wikidata.org")):
                return check.url
    return None


# ── Page-level skill invokers (SRP) ──────────────────────────────
def _run_crawl_render_for_page(
    page: CrawledPage,
    client: HttpClient,
) -> tuple[RenderDiffResult | None, SchemaExtractionResult | None]:
    """Run crawl-render-audit scripts for a single page."""
    render_diff: RenderDiffResult | None = None
    try:
        render_diff = audit_render_gap(page.url, client, html=page.html)
    except Exception:  # noqa: BLE001
        render_diff = None

    schema_extraction: SchemaExtractionResult | None = None
    try:
        schema_extraction = audit_structured_data(
            page.url, page.html, page.classification
        )
    except Exception:  # noqa: BLE001
        schema_extraction = None

    return render_diff, schema_extraction


def _run_identity_for_page(
    page: CrawledPage,
) -> EntityDisambiguationResult | None:
    """Run identity-clarity-audit script for a single page."""
    try:
        return audit_entity_disambiguation(
            page.url, page.html, page.classification
        )
    except Exception:  # noqa: BLE001
        return None


def _run_freshness_for_page(
    page: CrawledPage,
    client: HttpClient,
    expected_entity_name: str | None,
    same_as_cache: dict[str, SameAsCheck] | None = None,
) -> tuple[EntityCorroborationResult | None, FactConsistencyResult | None]:
    """Run freshness-corroboration scripts (entity corroboration & fact consistency) for a page."""
    corroboration_res: EntityCorroborationResult | None = None
    try:
        if same_as_cache is not None:
            corroboration_res = audit_entity_corroboration(
                page.url,
                page.html,
                client,
                expected_entity_name=expected_entity_name,
                same_as_cache=same_as_cache,
            )
        else:
            corroboration_res = audit_entity_corroboration(
                page.url, page.html, client, expected_entity_name=expected_entity_name
            )
    except Exception:  # noqa: BLE001
        corroboration_res = None

    external_source_url = _extract_wikipedia_sameas(corroboration_res)

    fact_res: FactConsistencyResult | None = None
    try:
        fact_res = audit_fact_consistency(
            page.url, page.html, client, external_source_url=external_source_url
        )
    except Exception:  # noqa: BLE001
        fact_res = None

    return corroboration_res, fact_res


def _run_engagement_for_page(
    page: CrawledPage,
) -> tuple[OrientationSignals | None, MobilePerfResult | None]:
    """Run engagement-audit scripts for a single page."""
    orientation: OrientationSignals | None = None
    try:
        orientation = audit_orientation_signals(
            page.url, page.html, page.classification
        )
    except Exception:  # noqa: BLE001
        orientation = None

    mobile_perf: MobilePerfResult | None = None
    try:
        mobile_perf = audit_mobile_perf(page.url, page.html)
    except Exception:  # noqa: BLE001
        mobile_perf = None

    return orientation, mobile_perf


def _run_page_skills(
    page: CrawledPage,
    client: HttpClient,
    same_as_cache: dict[str, SameAsCheck] | None = None,
) -> PageSkillResults:
    """Run all per-page skill detection scripts in strict order for one page."""
    if not page.html:
        return PageSkillResults(page_url=page.url)

    render_diff, schema_extraction = _run_crawl_render_for_page(page, client)
    entity_disambiguation = _run_identity_for_page(page)

    expected_entity_name = _derive_expected_entity_name(
        schema_extraction, entity_disambiguation
    )

    entity_corroboration, fact_consistency = _run_freshness_for_page(
        page, client, expected_entity_name, same_as_cache=same_as_cache
    )

    orientation, mobile_perf = _run_engagement_for_page(page)

    return PageSkillResults(
        page_url=page.url,
        render_diff=render_diff,
        schema_extraction=schema_extraction,
        entity_corroboration=entity_corroboration,
        fact_consistency=fact_consistency,
        orientation=orientation,
        mobile_perf=mobile_perf,
        entity_disambiguation=entity_disambiguation,
    )


# ── Site-level skill invoker ─────────────────────────────────────
def _run_site_legacy_discovery(
    crawl_result: CrawlResult,
    client: HttpClient,
    *,
    enable_wayback: bool = True,
) -> LegacyDiscoveryResult | None:
    """Run once-per-site legacy URL discovery check."""
    if not crawl_result.homepage:
        return None

    homepage_url = crawl_result.homepage.url
    homepage_html = crawl_result.homepage.html or ""

    # Derive domain from homepage URL
    domain = homepage_url.replace("https://", "").replace("http://", "").split("/")[0]

    current_nav_links = _extract_nav_links(homepage_html, homepage_url)
    # Keep Tier 2 candidates limited to actual crawled sample page URLs so normal
    # deep links found inside subpages are not falsely reported as legacy orphans.
    # Full extracted same-host links are passed separately for Tier 1 sitemap matching.
    crawled_internal_links = [p.url for p in crawl_result.sample_pages if p.url]
    tier1_known_links = _extract_same_host_links(crawl_result.sample_pages, domain)

    sitemap_res = crawl_result.sitemap_result
    if sitemap_res is None:
        # Fallback empty sitemap result if missing
        from robots_sitemap import SitemapResult

        sitemap_res = SitemapResult(
            robots_txt_present=False, robots_txt_url=None, status="ok"
        )

    try:
        return discover_legacy_urls(
            domain,
            client,
            sitemap_res,
            current_nav_links,
            crawled_internal_links=crawled_internal_links,
            enable_wayback=enable_wayback,
            tier1_known_links=tier1_known_links,
        )
    except Exception:  # noqa: BLE001
        return None


# ── Public API ───────────────────────────────────────────────────
def run_all_skills(
    crawl_result: CrawlResult,
    client: HttpClient,
    *,
    enable_wayback: bool = True,
) -> SiteSkillResults:
    """Run all 4 skills' detection scripts against every crawled page and site.

    Never raises unhandled exceptions.
    """
    pages_to_process: list[CrawledPage] = []
    if crawl_result.homepage:
        pages_to_process.append(crawl_result.homepage)
    pages_to_process.extend(crawl_result.sample_pages)

    same_as_cache: dict[str, SameAsCheck] = {}
    per_page_results: list[PageSkillResults] = []
    for page in pages_to_process:
        res = _run_page_skills(page, client, same_as_cache=same_as_cache)
        per_page_results.append(res)

    legacy_res = _run_site_legacy_discovery(
        crawl_result, client, enable_wayback=enable_wayback
    )

    return SiteSkillResults(
        per_page=per_page_results,
        legacy_url_discovery=legacy_res,
    )
