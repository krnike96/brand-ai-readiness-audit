"""Tests for skills/audit-orchestrator/scripts/skill_invocation.py.

Mock each skill's actual detection function to test wiring correctness,
argument shapes, ordering dependencies, and graceful exception handling.
"""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

# ── sys.path wiring ──────────────────────────────────────────────
AO_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SKILLS_DIR = AO_SCRIPTS.parent.parent

for _p in (
    AO_SCRIPTS,
    SKILLS_DIR / "crawl-render-audit" / "scripts",
    SKILLS_DIR / "freshness-corroboration" / "scripts",
    SKILLS_DIR / "engagement-audit" / "scripts",
    SKILLS_DIR / "identity-clarity-audit" / "scripts",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SHARED_PARENT = SKILLS_DIR.parent
if str(SHARED_PARENT) not in sys.path:
    sys.path.insert(0, str(SHARED_PARENT))

from crawl_orchestration import CrawledPage, CrawlResult
from entity_corroborator import (
    EntityCorroborationResult,
    SameAsCheck,
)
from entity_disambiguation import (
    BrandDisambiguation,
    EntityDisambiguationResult,
)
from robots_sitemap import SitemapResult
from skill_invocation import (
    _extract_nav_links,
    run_all_skills,
)

from shared.page_classifier import ClassificationResult

# ── Helpers ──────────────────────────────────────────────────────

_CLASSIFICATION = ClassificationResult(
    page_type="product", confidence="high", signals_matched=["product:price_pattern"]
)

_SAMPLE_HTML = """<html>
<body>
    <nav>
        <a href="https://example.com/about">About</a>
        <a href="https://example.com/products">Products</a>
        <a href="/contact">Contact</a>
    </nav>
    <h1>Product Page</h1>
</body>
</html>"""


def _make_crawl_result(
    homepage_url: str = "https://example.com/",
    sample_urls: list[str] | None = None,
    failed_sample_url: str | None = None,
) -> CrawlResult:
    homepage = CrawledPage(
        url=homepage_url,
        html=_SAMPLE_HTML,
        classification=_CLASSIFICATION,
        fetch_status="ok",
    )

    sample_pages: list[CrawledPage] = []
    if sample_urls:
        for u in sample_urls:
            if u == failed_sample_url:
                sample_pages.append(
                    CrawledPage(
                        url=u,
                        html="",
                        classification=ClassificationResult(
                            page_type="unknown", confidence="low"
                        ),
                        fetch_status="error",
                    )
                )
            else:
                sample_pages.append(
                    CrawledPage(
                        url=u,
                        html=_SAMPLE_HTML,
                        classification=_CLASSIFICATION,
                        fetch_status="ok",
                    )
                )

    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=[homepage_url] + (sample_urls or []),
        status="ok",
    )

    return CrawlResult(
        homepage=homepage,
        sample_pages=sample_pages,
        sitemap_result=sitemap_res,
        status="ok",
    )


# ── Test 1: Signature check & argument shape ─────────────────────
@patch("skill_invocation.audit_entity_disambiguation")
@patch("skill_invocation.audit_mobile_perf")
@patch("skill_invocation.audit_orientation_signals")
@patch("skill_invocation.audit_fact_consistency")
@patch("skill_invocation.audit_entity_corroboration")
@patch("skill_invocation.discover_legacy_urls")
@patch("skill_invocation.audit_structured_data")
@patch("skill_invocation.audit_render_gap")
def test_all_skills_called_with_exact_signatures(
    mock_render_gap: MagicMock,
    mock_structured_data: MagicMock,
    mock_legacy: MagicMock,
    mock_entity_corroboration: MagicMock,
    mock_fact_consistency: MagicMock,
    mock_orientation: MagicMock,
    mock_mobile_perf: MagicMock,
    mock_entity_disambig: MagicMock,
):
    """Every script for a page is called with exact argument shape matching the reference table."""
    client = MagicMock()
    crawl_res = _make_crawl_result("https://example.com/", ["https://example.com/p1"])

    mock_entity_disambig.return_value = EntityDisambiguationResult(
        page_url="https://example.com/",
        page_type="product",
        brand=BrandDisambiguation(
            brand_name="Acme", is_generic_name=False, has_disambiguating_schema=True
        ),
        category=None,
    )
    mock_entity_corroboration.return_value = EntityCorroborationResult(
        page_url="https://example.com/",
        expected_entity_name="Acme",
        same_as_checks=[
            SameAsCheck(
                url="https://en.wikipedia.org/wiki/Acme",
                resolves=True,
                entity_name_match=True,
            )
        ],
    )

    run_all_skills(crawl_res, client)

    # 1. audit_render_gap(url, client, html=html)
    assert mock_render_gap.call_count == 2
    mock_render_gap.assert_any_call(
        "https://example.com/", client, html=_SAMPLE_HTML
    )

    # 2. audit_structured_data(url, html, classification)
    assert mock_structured_data.call_count == 2
    mock_structured_data.assert_any_call(
        "https://example.com/", _SAMPLE_HTML, _CLASSIFICATION
    )

    # 3. audit_entity_disambiguation(url, html, classification)
    assert mock_entity_disambig.call_count == 2
    mock_entity_disambig.assert_any_call(
        "https://example.com/", _SAMPLE_HTML, _CLASSIFICATION
    )

    # 4. audit_entity_corroboration(url, html, client, expected_entity_name=expected_entity_name)
    assert mock_entity_corroboration.call_count == 2
    mock_entity_corroboration.assert_any_call(
        "https://example.com/",
        _SAMPLE_HTML,
        client,
        expected_entity_name="Acme",
        same_as_cache={},
    )

    # 5. audit_fact_consistency(url, html, client, external_source_url=external_source_url)
    assert mock_fact_consistency.call_count == 2
    mock_fact_consistency.assert_any_call(
        "https://example.com/",
        _SAMPLE_HTML,
        client,
        external_source_url="https://en.wikipedia.org/wiki/Acme",
    )

    # 6. audit_orientation_signals(url, html, classification)
    assert mock_orientation.call_count == 2
    mock_orientation.assert_any_call(
        "https://example.com/", _SAMPLE_HTML, _CLASSIFICATION
    )

    # 7. audit_mobile_perf(url, html)
    assert mock_mobile_perf.call_count == 2
    mock_mobile_perf.assert_any_call("https://example.com/", _SAMPLE_HTML)

    # 8. discover_legacy_urls(domain, client, sitemap_result, current_nav_links, crawled_internal_links=...)
    assert mock_legacy.call_count == 1


# ── Test 2: Ordering & sameAs resolution dependency ──────────────
@patch("skill_invocation.audit_fact_consistency")
@patch("skill_invocation.audit_entity_corroboration")
def test_fact_consistency_gets_resolved_wikipedia_sameas(
    mock_corroboration: MagicMock,
    mock_fact: MagicMock,
):
    """entity_corroborator runs before fact_consistency and passes resolved Wikipedia sameAs."""
    client = MagicMock()
    crawl_res = _make_crawl_result("https://example.com/")

    wiki_url = "https://en.wikipedia.org/wiki/TestBrand"
    mock_corroboration.return_value = EntityCorroborationResult(
        page_url="https://example.com/",
        expected_entity_name=None,
        same_as_checks=[
            SameAsCheck(
                url="https://twitter.com/testbrand",
                resolves=True,
                entity_name_match=True,
            ),
            SameAsCheck(url=wiki_url, resolves=True, entity_name_match=True),
        ],
    )

    run_all_skills(crawl_res, client)

    mock_fact.assert_called_once_with(
        "https://example.com/",
        _SAMPLE_HTML,
        client,
        external_source_url=wiki_url,
    )


# ── Test 3: No resolved Wikipedia sameAs ──────────────────────────
@patch("skill_invocation.audit_fact_consistency")
@patch("skill_invocation.audit_entity_corroboration")
def test_fact_consistency_external_source_none_when_no_wikipedia(
    mock_corroboration: MagicMock,
    mock_fact: MagicMock,
):
    """No resolved Wikipedia sameAs -> fact_consistency receives external_source_url=None."""
    client = MagicMock()
    crawl_res = _make_crawl_result("https://example.com/")

    mock_corroboration.return_value = EntityCorroborationResult(
        page_url="https://example.com/",
        expected_entity_name=None,
        same_as_checks=[
            SameAsCheck(
                url="https://twitter.com/testbrand",
                resolves=True,
                entity_name_match=True,
            ),
            SameAsCheck(
                url="https://en.wikipedia.org/wiki/Unresolved",
                resolves=False,
                entity_name_match=None,
            ),
        ],
    )

    run_all_skills(crawl_res, client)

    mock_fact.assert_called_once_with(
        "https://example.com/",
        _SAMPLE_HTML,
        client,
        external_source_url=None,
    )


# ── Test 4: Brand name derivation ─────────────────────────────────
@patch("skill_invocation.audit_entity_corroboration")
@patch("skill_invocation.audit_entity_disambiguation")
def test_expected_entity_name_derived_from_entity_disambiguation(
    mock_disambig: MagicMock,
    mock_corroboration: MagicMock,
):
    """expected_entity_name is derived from entity_disambiguation brand_name."""
    client = MagicMock()
    crawl_res = _make_crawl_result("https://example.com/")

    mock_disambig.return_value = EntityDisambiguationResult(
        page_url="https://example.com/",
        page_type="product",
        brand=BrandDisambiguation(
            brand_name="SuperBrand",
            is_generic_name=False,
            has_disambiguating_schema=True,
        ),
        category=None,
    )

    run_all_skills(crawl_res, client)

    mock_corroboration.assert_called_once_with(
        "https://example.com/",
        _SAMPLE_HTML,
        client,
        expected_entity_name="SuperBrand",
        same_as_cache={},
    )


# ── Test 5: Legacy URL discovery runs once per site ──────────────
@patch("skill_invocation.discover_legacy_urls")
def test_legacy_url_discovery_called_once_per_site(mock_legacy: MagicMock):
    """discover_legacy_urls is called exactly once per site, regardless of page count."""
    client = MagicMock()
    crawl_res = _make_crawl_result(
        "https://example.com/",
        ["https://example.com/p1", "https://example.com/p2", "https://example.com/p3"],
    )

    run_all_skills(crawl_res, client)

    assert mock_legacy.call_count == 1


# ── Test 6: Nav links extraction ──────────────────────────────────
def test_extract_nav_links_resolves_relative_urls():
    """_extract_nav_links resolves relative hrefs against base_url."""
    html = """<div>
        <a href="https://example.com/abs1">Abs 1</a>
        <a href="/rel1">Rel 1</a>
        <a href="https://example.com/abs2">Abs 2</a>
    </div>"""
    base_url = "https://example.com/sub/"

    links = _extract_nav_links(html, base_url)

    assert links == [
        "https://example.com/abs1",
        "https://example.com/rel1",
        "https://example.com/abs2",
    ]


# ── Test 7: Exception resilience ──────────────────────────────────
@patch("skill_invocation.audit_render_gap")
@patch("skill_invocation.audit_structured_data")
def test_single_script_exception_does_not_abort_run(
    mock_structured_data: MagicMock,
    mock_render_gap: MagicMock,
):
    """One script raising on one page leaves its slot None but lets rest complete."""
    client = MagicMock()
    crawl_res = _make_crawl_result(
        "https://example.com/", ["https://example.com/p1"]
    )

    # Render gap raises for homepage only
    def _render_side_effect(url: str, client: MagicMock, html: str | None = None):
        if url == "https://example.com/":
            raise RuntimeError("Unexpected failure")
        return MagicMock()

    mock_render_gap.side_effect = _render_side_effect
    mock_structured_data.return_value = MagicMock()

    results = run_all_skills(crawl_res, client)

    assert len(results.per_page) == 2
    # Homepage render_diff is None due to exception
    assert results.per_page[0].render_diff is None
    # Homepage schema_extraction still ran
    assert results.per_page[0].schema_extraction is not None
    # Page 1 render_diff populated normally
    assert results.per_page[1].render_diff is not None


# ── Test 8: Empty HTML page skipped ───────────────────────────────
def test_empty_html_page_skipped_for_detection():
    """Page with empty HTML is skipped for detection, fields set to None."""
    client = MagicMock()
    crawl_res = _make_crawl_result(
        "https://example.com/",
        ["https://example.com/failed"],
        failed_sample_url="https://example.com/failed",
    )

    results = run_all_skills(crawl_res, client)

    assert len(results.per_page) == 2
    failed_page_res = results.per_page[1]

    assert failed_page_res.page_url == "https://example.com/failed"
    assert failed_page_res.render_diff is None
    assert failed_page_res.schema_extraction is None
    assert failed_page_res.entity_corroboration is None
    assert failed_page_res.fact_consistency is None
    assert failed_page_res.orientation is None
    assert failed_page_res.mobile_perf is None
    assert failed_page_res.entity_disambiguation is None
