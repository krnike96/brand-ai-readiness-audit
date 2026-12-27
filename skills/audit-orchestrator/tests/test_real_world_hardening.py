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


# ── Step 38 regression tests (from live 5-site audit) ─────────────────────────


def test_sameas_unverifiable_statuses_do_not_emit_broken_finding() -> None:
    from entity_corroborator import SameAsCheck, audit_entity_corroboration

    html = """<html><head><script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Organization", "sameAs": [
      "https://www.linkedin.com/company/acme",
      "http://www.wikidata.org/entity/Q123",
      "https://twitter.com/acme",
      "https://dead.example.com/missing"
    ]}
    </script></head><body></body></html>"""

    client = MagicMock(spec=HttpClient)

    def fake_fetch(url: str) -> FetchResult:
        if "linkedin.com" in url:
            return FetchResult(status="skipped_robots", url=url, reason="Disallowed by robots.txt")
        if "wikidata.org" in url:
            return FetchResult(status="budget_exhausted", url=url, reason="Request budget exhausted")
        if "twitter.com" in url:
            return FetchResult(status="blocked", url=url, status_code=403, reason="WAF challenge")
        return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")

    client.fetch.side_effect = fake_fetch
    cache: dict[str, SameAsCheck] = {}

    res1 = audit_entity_corroboration("https://example.com/", html, client, same_as_cache=cache)
    res2 = audit_entity_corroboration("https://example.com/about", html, client, same_as_cache=cache)

    # Cached across pages: each unique sameAs URL fetched exactly once
    assert client.fetch.call_count == 4

    by_url = {c.url: c for c in res1.same_as_checks}
    assert by_url["https://www.linkedin.com/company/acme"].check_status == "unverifiable_robots"
    assert by_url["http://www.wikidata.org/entity/Q123"].check_status == "unverifiable_budget"
    assert by_url["https://twitter.com/acme"].check_status == "unverifiable_waf"
    assert by_url["https://dead.example.com/missing"].check_status == "broken"

    findings = build_freshness_corroboration_findings(
        LegacyDiscoveryResult(status="partial"), [res1, res2], []
    )
    ent_findings = [f for f in findings if f.id.startswith("F-ENT-")]
    assert len(ent_findings) == 1
    assert "dead.example.com/missing" in ent_findings[0].evidence
    # Deduplicated across res1 and res2: not "2 broken entity link(s)"
    assert "broken entity link(s)" not in ent_findings[0].evidence


def test_crawl_site_falls_back_to_homepage_links_when_no_sitemap() -> None:
    home_html = (
        "<html><body>"
        '<a href="/books/a">Book A</a>'
        '<a href="/books/b#reviews">Book B</a>'
        '<a href="/logo.png">Logo</a>'
        '<a href="https://external.org/x">External</a>'
        "</body></html>"
    )
    client = MagicMock(spec=HttpClient)

    def fake_fetch(url: str) -> FetchResult:
        if url == "https://example.com/":
            return FetchResult(status="ok", url=url, status_code=200, text=home_html)
        if url.endswith(("/robots.txt", "/sitemap.xml")):
            return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")
        return FetchResult(status="ok", url=url, status_code=200, text="<html><body><h1>Book</h1></body></html>")

    client.fetch.side_effect = fake_fetch
    res = crawl_site("example.com", client, max_sample_pages=5)
    sample_urls = [p.url for p in res.sample_pages]
    assert sample_urls == ["https://example.com/books/a", "https://example.com/books/b"]


def test_storefront_homepage_not_classified_as_single_product() -> None:
    from shared.page_classifier import classify_page

    html = (
        "<html><head><title>All products | Store</title></head><body>"
        "<nav><a href='/1'>1</a><a href='/2'>2</a><a href='/3'>3</a><a href='/4'>4</a><a href='/5'>5</a></nav>"
        "<div class='card'><p>£19.99</p><button>Add to basket</button></div>"
        "<div class='card'><p>£29.99</p><button>Add to basket</button></div>"
        "<div class='card'><p>£39.99</p><button>Add to basket</button></div>"
        "</body></html>"
    )
    cls = classify_page(html, "https://store.example.com/")
    assert cls.page_type != "product"


def test_crawl_access_finding_dns_error_does_not_blame_waf() -> None:
    from crawl_orchestration import CrawlResult

    crawl_res = CrawlResult(
        homepage=CrawledPage(
            url="https://nonexistent.invalid/",
            html="",
            classification=ClassificationResult(page_type="unknown", confidence="low"),
            fetch_status="skipped_robots",
            fetch_reason="robots.txt unreachable (network/TLS error: NameResolutionError)",
        ),
        status="partial",
    )
    findings = _build_crawl_access_findings(crawl_res)
    assert len(findings) == 1
    assert "waf" not in findings[0].evidence.lower()
    assert "dns" in findings[0].evidence.lower()


def test_benign_partial_not_penalized_in_audit_confidence() -> None:
    from report_aggregation import compute_audit_confidence
    from skill_invocation import PageSkillResults, SiteSkillResults

    ok_obj = type("Ok", (), {"status": "ok"})()
    page_res = PageSkillResults(
        page_url="https://example.com/",
        render_diff=ok_obj,  # type: ignore[arg-type]
        schema_extraction=ok_obj,  # type: ignore[arg-type]
        entity_corroboration=ok_obj,  # type: ignore[arg-type]
        fact_consistency=FactConsistencyResult(
            page_url="https://example.com/",
            external_source_url=None,
            status="partial",
            reason="no external corroboration source URL available",
        ),
        orientation=ok_obj,  # type: ignore[arg-type]
        mobile_perf=ok_obj,  # type: ignore[arg-type]
        entity_disambiguation=ok_obj,  # type: ignore[arg-type]
    )
    site_res = SiteSkillResults(
        per_page=[page_res],
        legacy_url_discovery=LegacyDiscoveryResult(
            status="partial",
            reason="no legacy-URL evidence discoverable via sitemap, internal links, or Wayback",
        ),
    )
    assert compute_audit_confidence(site_res) == "high"


def test_stale_finding_evidence_reports_sampled_page_count() -> None:
    from legacy_url_discovery import LegacyUrlCandidate

    legacy_res = LegacyDiscoveryResult(
        status="ok",
        tier_used="sitemap_orphan",
        total_discovered_count=10,
        candidates=[LegacyUrlCandidate(url=f"https://example.com/u{i}", source="sitemap_orphan") for i in range(10)],
    )
    findings = build_freshness_corroboration_findings(legacy_res, [], [], sampled_page_count=8)
    assert len(findings) == 1
    assert "8 crawled page(s) (partial sample)" in findings[0].evidence


# ── Step 39 regression tests (Tier 2 noise + sitemap budget cap) ──────────────


def test_tier1_known_links_do_not_pollute_tier2_internal_orphans() -> None:
    sitemap = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=[],
        status="ok",
    )
    client = MagicMock(spec=HttpClient)
    res = discover_legacy_urls(
        "example.com",
        client,
        sitemap,
        current_nav_links=["https://example.com/downloads/"],
        crawled_internal_links=["https://example.com/downloads/"],
        enable_wayback=False,
        tier1_known_links=["https://example.com/downloads/release/python-312/"],
    )
    # Normal deep links found on subpages must NOT become Tier 2 orphans
    assert res.candidates == []
    assert res.tier_used is None


def test_sitemap_harvesting_respects_budget_reserve() -> None:
    robots_text = "\n".join(f"Sitemap: https://example.com/sm{i}.xml" for i in range(10))
    sm_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<url><loc>https://example.com/p1</loc></url>"
        "</urlset>"
    )
    client = MagicMock(spec=HttpClient)
    remaining = {"n": 10}

    def fake_remaining() -> int:
        return remaining["n"]

    def fake_fetch(url: str) -> FetchResult:
        remaining["n"] -= 1
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text=robots_text)
        return FetchResult(status="ok", url=url, status_code=200, text=sm_xml)

    client.requests_remaining.side_effect = fake_remaining
    client.fetch.side_effect = fake_fetch

    res = audit_robots_and_sitemap("example.com", client, reserve_requests=7)
    # Initial 10 - robots.txt(1) = 9; fetches sm0 (8), sm1 (7), then stops to protect reserve=7
    assert res.status == "ok"
    assert res.discovered_page_urls == ["https://example.com/p1"]
    assert remaining["n"] == 7
    assert client.fetch.call_count <= 3


def test_wikidata_entitydata_json_matches_expected_brand() -> None:
    from entity_corroborator import audit_entity_corroboration

    html = """<html><head><script type="application/ld+json">
    {"@context": "https://schema.org", "@type": "Organization", "name": "Apple", "sameAs": "http://www.wikidata.org/entity/Q312"}
    </script></head><body></body></html>"""
    wikidata_json = json.dumps({
        "entities": {
            "Q312": {
                "labels": {"en": {"language": "en", "value": "Apple Inc."}},
                "aliases": {"en": [{"language": "en", "value": "Apple"}]},
            }
        }
    })
    client = MagicMock(spec=HttpClient)
    client.fetch.return_value = FetchResult(
        status="ok", url="http://www.wikidata.org/entity/Q312", status_code=200, text=wikidata_json
    )
    res = audit_entity_corroboration("https://www.apple.com/", html, client, expected_entity_name="Apple")
    assert len(res.same_as_checks) == 1
    assert res.same_as_checks[0].resolves is True
    assert res.same_as_checks[0].check_status == "resolved"
    assert res.same_as_checks[0].entity_name_match is True


# ── Step 40 regression tests (portability, _vendor sync, offline mode) ────────


def test_vendor_bundles_are_in_sync() -> None:
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "scripts" / "sync_bundles.py"), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


def test_offline_html_mode_orchestrator_and_subskills(tmp_path: Path) -> None:
    sample = tmp_path / "page.html"
    sample.write_text(
        '<html><head><title>Widget | Acme</title>'
        '<meta name="viewport" content="width=device-width"></head>'
        "<body><h1>Widget</h1><p>$19.99</p><button>Add to cart</button></body></html>",
        encoding="utf-8",
    )

    ao_proc = subprocess.run(
        [
            sys.executable,
            str(AO_SCRIPTS / "run_audit.py"),
            "https://example.com/products/widget",
            "--html-file",
            str(sample),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ao_proc.returncode == 0, ao_proc.stderr
    report = json.loads(ao_proc.stdout)
    assert report["site"] == "https://example.com/products/widget"
    assert report["audit_confidence"] in ("medium", "low")
    assert any(f["id"] == "F-SCH-001" for f in report["findings"])

    # Also test stdin mode ('-') on engagement-audit
    eng_proc = subprocess.run(
        [
            sys.executable,
            str(SKILLS_DIR / "engagement-audit" / "scripts" / "run_skill.py"),
            "https://example.com/products/widget",
            "--html-file",
            "-",
        ],
        input=sample.read_text(encoding="utf-8"),
        capture_output=True,
        text=True,
        check=False,
    )
    assert eng_proc.returncode == 0, eng_proc.stderr
    eng_data = json.loads(eng_proc.stdout)
    assert eng_data["skill"] == "engagement-audit"
    assert eng_data["orientation"]["heading_matches_intent"] is True


def test_plugin_manifests_are_valid_json() -> None:
    for rel in ("plugin.json", ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
        path = PROJECT_ROOT / rel
        assert path.is_file(), f"Missing manifest: {rel}"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data.get("name") == "brand-ai-readiness-audit"
