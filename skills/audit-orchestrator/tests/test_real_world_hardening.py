"""Regression tests for real-world hardening fixes (Step 37)."""

from __future__ import annotations

import gzip
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

AO_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SKILLS_DIR = AO_SCRIPTS.parent.parent
PROJECT_ROOT = SKILLS_DIR.parent

for _p in (
    AO_SCRIPTS,
    SKILLS_DIR / "crawl-render-audit" / "scripts",
    SKILLS_DIR / "freshness-corroboration" / "scripts",
    SKILLS_DIR / "engagement-audit" / "scripts",
    SKILLS_DIR / "identity-clarity-audit" / "scripts",
    PROJECT_ROOT,
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import CrawledPage, crawl_site
from entity_corroborator import EntityCorroborationResult, FreshnessSignal
from fact_consistency import FactComparison, FactConsistencyResult, audit_fact_consistency
from legacy_url_discovery import LegacyDiscoveryResult, discover_legacy_urls
from orientation_signals import audit_orientation_signals
from report_builder import _build_crawl_access_findings, build_freshness_corroboration_findings
from robots_sitemap import SitemapResult, audit_robots_and_sitemap
from skill_invocation import _extract_same_host_links

from shared.confidence import compute_completion_confidence
from shared.http_client import FetchResult, HttpClient
from shared.page_classifier import ClassificationResult


def test_navbar_ul_is_not_counted_as_breadcrumb() -> None:
    html = (
        "<html><body>"
        "<header><nav><ul><li>Products</li><li>Pricing</li><li>Docs</li></ul></nav></header>"
        "<h1>Widget Pro</h1>"
        "</body></html>"
    )
    res = audit_orientation_signals(
        "https://example.com/products/widget-pro",
        html,
        ClassificationResult(page_type="product", confidence="high"),
    )
    assert res.has_breadcrumbs is False
    assert res.breadcrumb_source is None


def test_aria_label_breadcrumb_ul_is_detected() -> None:
    html = (
        "<html><body>"
        '<nav aria-label="Breadcrumb"><ul><li>Home</li><li>Shoes</li><li>Boots</li></ul></nav>'
        "<h1>Boots</h1>"
        "</body></html>"
    )
    res = audit_orientation_signals(
        "https://example.com/products/boots",
        html,
        ClassificationResult(page_type="product", confidence="high"),
    )
    assert res.has_breadcrumbs is True
    assert res.breadcrumb_source == "visible_text"


def test_graph_jsonld_breadcrumb_is_detected() -> None:
    html = """<html><head><script type="application/ld+json">
    {
      "@context": "https://schema.org",
      "@graph": [
        {"@type": "WebPage", "name": "Boots"},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Home"}]}
      ]
    }
    </script></head><body><h1>Boots</h1></body></html>"""
    res = audit_orientation_signals(
        "https://example.com/products/boots",
        html,
        ClassificationResult(page_type="product", confidence="high"),
    )
    assert res.has_breadcrumbs is True
    assert res.breadcrumb_source == "schema"


def test_price_inside_script_not_counted_as_visible() -> None:
    html = (
        '<html><head><script>window.__DATA__ = {"price": "$99.99"};</script></head>'
        "<body><h1>Widget Pro</h1><p>Click to reveal pricing.</p></body></html>"
    )
    res = audit_orientation_signals(
        "https://example.com/products/widget-pro",
        html,
        ClassificationResult(page_type="product", confidence="high"),
    )
    assert res.key_facts_visible_without_interaction is False


def test_fact_consistency_prefers_og_site_name_over_title_tagline() -> None:
    html = (
        '<html><head>'
        '<meta property="og:site_name" content="Acme">'
        "<title>Acme: Next-Gen Cloud Platform for Global Teams</title>"
        "</head><body></body></html>"
    )
    client = MagicMock(spec=HttpClient)
    res = audit_fact_consistency("https://example.com/", html, client)
    brand_values = [f.value for f in res.target_facts if f.fact_type == "brand_name"]
    assert brand_values == ["Acme"]


def test_fact_consistency_extracts_clean_brand_from_title_fallback() -> None:
    html = "<html><head><title>Pricing | Acme</title></head><body></body></html>"
    client = MagicMock(spec=HttpClient)
    res = audit_fact_consistency("https://example.com/pricing", html, client)
    brand_values = [f.value for f in res.target_facts if f.fact_type == "brand_name"]
    assert brand_values == ["Acme"]


def test_sitemap_gzip_and_same_host_and_410_robots() -> None:
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://example.com/a</loc></url>"
        "<url><loc>https://www.example.com/b</loc></url>"
        "<url><loc>https://other-domain.com/c</loc></url>"
        "</urlset>"
    )
    gz_latin1 = gzip.compress(xml.encode("utf-8")).decode("latin-1")

    client = MagicMock(spec=HttpClient)

    def fake_fetch(url: str) -> FetchResult:
        if url.endswith("/robots.txt"):
            return FetchResult(status="error", url=url, status_code=410, reason="HTTP 410")
        if url.endswith("/sitemap.xml"):
            return FetchResult(status="ok", url=url, status_code=200, text=gz_latin1)
        return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")

    client.fetch.side_effect = fake_fetch
    res = audit_robots_and_sitemap("example.com", client)
    assert res.status == "ok"
    assert res.robots_txt_present is False
    assert res.discovered_page_urls == ["https://example.com/a", "https://www.example.com/b"]


def test_legacy_url_normalizes_www_slash_and_fragment_and_no_wayback() -> None:
    sitemap = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=["https://www.example.com/about/#team"],
        status="ok",
    )
    client = MagicMock(spec=HttpClient)
    res = discover_legacy_urls(
        "example.com",
        client,
        sitemap,
        current_nav_links=["https://example.com/about"],
        enable_wayback=False,
    )
    assert res.candidates == []
    assert res.status == "partial"
    assert "Wayback disabled" in (res.reason or "")
    client.fetch.assert_not_called()


def test_extract_same_host_links_collects_sample_page_links() -> None:
    page = CrawledPage(
        url="https://example.com/products",
        html=(
            '<html><body>'
            '<a href="/products/item-1#specs">Item 1</a>'
            '<a href="https://external.org/out">External</a>'
            "</body></html>"
        ),
        classification=ClassificationResult(page_type="category", confidence="high"),
        fetch_status="ok",
    )
    links = _extract_same_host_links([page], "example.com")
    assert "https://example.com/products" in links
    assert "https://example.com/products/item-1" in links
    assert "https://external.org/out" not in links


def test_crawl_site_www_fallback_on_network_error_only() -> None:
    client = MagicMock(spec=HttpClient)

    def fake_fetch(url: str) -> FetchResult:
        if url == "https://example.com/":
            return FetchResult(status="error", url=url, reason="Request failed: DNS resolution error")
        if url == "https://www.example.com/":
            return FetchResult(status="ok", url=url, status_code=200, text="<html><body><h1>Hi</h1></body></html>")
        return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")

    client.fetch.side_effect = fake_fetch
    res = crawl_site("example.com", client)
    assert res.homepage is not None
    assert res.homepage.url == "https://www.example.com/"
    assert res.homepage.fetch_status == "ok"


def test_crawl_site_no_www_fallback_on_waf_block() -> None:
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="blocked", url="https://example.com/", status_code=403, reason="WAF or anti-bot challenge detected"
    )
    res = crawl_site("example.com", client)
    assert res.homepage is not None
    assert res.homepage.fetch_status == "blocked"
    assert res.homepage.url == "https://example.com/"
    # Homepage fetch once + robots.txt fetch once (no www. retry on WAF block)
    called_urls = [call.args[0] for call in client.fetch.call_args_list]
    assert "https://www.example.com/" not in called_urls


def test_freshness_mismatch_without_stale_date_title_is_accurate() -> None:
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2026-12-01", age_days=20)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(
                    fact_type="brand_name",
                    target_value="OldAcme",
                    external_value="Acme",
                    matches=False,
                )
            ],
        )
    ]
    findings = build_freshness_corroboration_findings(
        LegacyDiscoveryResult(status="partial"),
        entity_results,
        fact_results,
    )
    assert len(findings) == 1
    assert findings[0].title == "Cross-source brand/fact mismatch detected"
    assert findings[0].severity == "medium"


def test_crawl_access_finding_distinguishes_explicit_disallow() -> None:
    from crawl_orchestration import CrawlResult

    crawl_res = CrawlResult(
        homepage=CrawledPage(
            url="https://example.com/",
            html="",
            classification=ClassificationResult(page_type="unknown", confidence="low"),
            fetch_status="skipped_robots",
            fetch_reason="Disallowed by robots.txt for User-Agent 'BrandAIReadinessAudit/1.0'",
        ),
        status="partial",
    )
    findings = _build_crawl_access_findings(crawl_res)
    assert len(findings) == 1
    assert "explicitly disallows" in findings[0].evidence


def test_shared_confidence_helper() -> None:
    assert compute_completion_confidence(0, 0) == "low"
    assert compute_completion_confidence(10, 0) == "high"
    assert compute_completion_confidence(10, 2) == "medium"
    assert compute_completion_confidence(10, 5) == "low"


def test_orchestrator_check_deps_and_standalone_subskill_help() -> None:
    proc = subprocess.run(
        [sys.executable, str(AO_SCRIPTS / "run_audit.py"), "--check-deps"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["ok"] is True

    for skill in (
        "crawl-render-audit",
        "freshness-corroboration",
        "engagement-audit",
        "identity-clarity-audit",
    ):
        script = SKILLS_DIR / skill / "scripts" / "run_skill.py"
        hproc = subprocess.run(
            [sys.executable, str(script), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert hproc.returncode == 0, f"{skill} --help failed: {hproc.stderr}"
