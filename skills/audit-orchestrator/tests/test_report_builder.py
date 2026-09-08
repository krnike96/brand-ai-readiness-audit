"""Tests for skills/audit-orchestrator/scripts/report_builder.py."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

# Add skill scripts directories to sys.path to handle hyphenated folder names
AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
CRA_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "crawl-render-audit" / "scripts"
FRE_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "freshness-corroboration" / "scripts"
ENG_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "engagement-audit" / "scripts"
IDE_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "identity-clarity-audit" / "scripts"

for p in (AO_SCRIPTS_DIR, CRA_SCRIPTS_DIR, FRE_SCRIPTS_DIR, ENG_SCRIPTS_DIR, IDE_SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from entity_corroborator import EntityCorroborationResult, FreshnessSignal, SameAsCheck
from entity_disambiguation import BrandDisambiguation, CategoryDisambiguation, EntityDisambiguationResult
from extract_schema import SchemaCompleteness, SchemaExtractionResult
from fact_consistency import FactComparison, FactConsistencyResult
from legacy_url_discovery import LegacyDiscoveryResult, LegacyUrlCandidate
from mobile_perf_check import MobilePerfResult
from orientation_signals import OrientationSignals
from render_diff import RenderDiffResult
from crawl_orchestration import CrawledPage, CrawlResult
from report_builder import (
    CRAWL_BLOCKED_FINDING_ID,
    Finding,
    SuggestedAction,
    _build_crawl_access_findings,
    build_crawl_render_findings,
    build_engagement_and_identity_findings,
    build_freshness_corroboration_findings,
)
from robots_sitemap import SitemapResult


def test_no_robots_txt_produces_single_f_rob_finding():
    sitemap_res = SitemapResult(
        robots_txt_present=False,
        robots_txt_url=None,
        sitemap_urls_declared=[],
        discovered_page_urls=[],
        status="ok",
    )
    findings = build_crawl_render_findings("https://example.com", sitemap_res, [], [])

    rob_findings = [f for f in findings if f.id.startswith("F-ROB-")]
    assert len(rob_findings) == 1
    assert rob_findings[0].id == "F-ROB-001"
    assert rob_findings[0].severity == "medium"
    assert "robots.txt" in rob_findings[0].title.lower()


def test_robots_txt_present_no_sitemap_produces_sitemap_finding():
    sitemap_res = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        sitemap_urls_declared=[],
        discovered_page_urls=[],
        status="ok",
    )
    findings = build_crawl_render_findings("https://example.com", sitemap_res, [], [])

    rob_findings = [f for f in findings if f.id.startswith("F-ROB-")]
    assert len(rob_findings) == 1
    assert rob_findings[0].id == "F-ROB-001"
    assert rob_findings[0].severity == "medium"
    assert "sitemap" in rob_findings[0].title.lower()


def test_render_gap_single_page_static_heuristic():
    render_res = [
        RenderDiffResult(
            static_text_length=50,
            rendered_text_length=None,
            render_gap_detected=True,
            confidence="low",
            method="static_heuristic",
            status="ok",
        )
    ]
    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")

    findings = build_crawl_render_findings("https://example.com", sitemap_res, render_res, [])

    csr_findings = [f for f in findings if f.id.startswith("F-CSR-")]
    assert len(csr_findings) == 1
    assert csr_findings[0].id == "F-CSR-001"
    assert csr_findings[0].severity == "medium"
    assert csr_findings[0].confidence == "low"
    assert csr_findings[0].evidence.startswith("(single-signal, lower confidence):")


def test_render_gap_multi_page_static_heuristic():
    render_res = [
        RenderDiffResult(
            static_text_length=50,
            rendered_text_length=None,
            render_gap_detected=True,
            confidence="low",
            method="static_heuristic",
            status="ok",
        ),
        RenderDiffResult(
            static_text_length=30,
            rendered_text_length=None,
            render_gap_detected=True,
            confidence="low",
            method="static_heuristic",
            status="ok",
        ),
    ]
    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")

    findings = build_crawl_render_findings("https://example.com", sitemap_res, render_res, [])

    csr_findings = [f for f in findings if f.id.startswith("F-CSR-")]
    assert len(csr_findings) == 1
    assert csr_findings[0].id == "F-CSR-001"
    assert csr_findings[0].severity == "high"
    assert csr_findings[0].confidence == "high"
    assert not csr_findings[0].evidence.startswith("(single-signal, lower confidence):")


def test_render_gap_single_page_real_render():
    render_res = [
        RenderDiffResult(
            static_text_length=50,
            rendered_text_length=1500,
            render_gap_detected=True,
            confidence="high",
            method="real_render",
            status="ok",
        )
    ]
    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")

    findings = build_crawl_render_findings("https://example.com", sitemap_res, render_res, [])

    csr_findings = [f for f in findings if f.id.startswith("F-CSR-")]
    assert len(csr_findings) == 1
    assert csr_findings[0].id == "F-CSR-001"
    assert csr_findings[0].severity == "high"
    assert csr_findings[0].confidence == "high"
    assert "confirmed via headless browser DOM rendering on 1 page(s)" in csr_findings[0].evidence


def test_render_gap_mixed_real_and_heuristic():
    render_res = [
        RenderDiffResult(
            static_text_length=50,
            rendered_text_length=1500,
            render_gap_detected=True,
            confidence="high",
            method="real_render",
            status="ok",
        ),
        RenderDiffResult(
            static_text_length=40,
            rendered_text_length=None,
            render_gap_detected=True,
            confidence="low",
            method="static_heuristic",
            status="ok",
        ),
        RenderDiffResult(
            static_text_length=30,
            rendered_text_length=None,
            render_gap_detected=True,
            confidence="low",
            method="static_heuristic",
            status="ok",
        ),
    ]
    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")

    findings = build_crawl_render_findings("https://example.com", sitemap_res, render_res, [])

    csr_findings = [f for f in findings if f.id.startswith("F-CSR-")]
    assert len(csr_findings) == 1
    assert csr_findings[0].id == "F-CSR-001"
    assert csr_findings[0].severity == "high"
    assert csr_findings[0].confidence == "high"
    assert "1 page(s)" in csr_findings[0].evidence
    assert "2 page(s)" in csr_findings[0].evidence
    assert "static heuristic" in csr_findings[0].evidence


def test_validation_error_on_invalid_severity():
    with pytest.raises(ValidationError):
        Finding(
            id="F-TEST-001",
            title="Invalid Severity Finding",
            severity="not_a_valid_severity",  # type: ignore
            evidence="Some evidence",
            suggested_action=SuggestedAction(summary="Fix it", priority="high"),
            source_skill="crawl-render-audit",
            confidence="high",
        )


def test_schema_fraction_missing_findings():
    schema_results = []
    # 4 complete product pages
    for i in range(4):
        schema_results.append(
            SchemaExtractionResult(
                page_url=f"https://example.com/p{i}",
                page_type="product",
                json_ld_found=True,
                microdata_found=False,
                schemas=[SchemaCompleteness(schema_type="Product", present=True, required_props_missing=[])],
                status="ok",
            )
        )
    # 4 incomplete product pages
    for i in range(4, 8):
        schema_results.append(
            SchemaExtractionResult(
                page_url=f"https://example.com/p{i}",
                page_type="product",
                json_ld_found=False,
                microdata_found=False,
                schemas=[SchemaCompleteness(schema_type="Product", present=False, required_props_missing=["name", "offers"])],
                status="ok",
            )
        )

    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")
    findings = build_crawl_render_findings("https://example.com", sitemap_res, [], schema_results)

    sch_findings = [f for f in findings if f.id.startswith("F-SCH-")]
    assert len(sch_findings) == 1
    assert sch_findings[0].id == "F-SCH-001"
    assert sch_findings[0].severity == "high"
    assert sch_findings[0].evidence == "Crawled 8 product pages; 4/8 contain complete Product schema markup."


def test_schema_zero_product_pages_no_findings():
    schema_results = [
        SchemaExtractionResult(
            page_url="https://example.com/article",
            page_type="article",
            json_ld_found=True,
            microdata_found=False,
            schemas=[SchemaCompleteness(schema_type="Article", present=True, required_props_missing=[])],
            status="ok",
        )
    ]
    sitemap_res = SitemapResult(robots_txt_present=True, robots_txt_url="https://example.com/robots.txt")

    findings = build_crawl_render_findings("https://example.com", sitemap_res, [], schema_results)

    sch_findings = [f for f in findings if f.id.startswith("F-SCH-")]
    assert len(sch_findings) == 0


def test_mixed_scenario_sequential_prefixed_ids():
    sitemap_res = SitemapResult(robots_txt_present=False, robots_txt_url=None)
    render_res = [
        RenderDiffResult(
            static_text_length=50,
            rendered_text_length=1500,
            render_gap_detected=True,
            confidence="high",
            method="real_render",
            status="ok",
        )
    ]
    schema_results = [
        SchemaExtractionResult(
            page_url="https://example.com/product",
            page_type="product",
            json_ld_found=False,
            microdata_found=False,
            schemas=[SchemaCompleteness(schema_type="Product", present=False, required_props_missing=["name", "offers"])],
            status="ok",
        )
    ]

    findings = build_crawl_render_findings("https://example.com", sitemap_res, render_res, schema_results)

    assert len(findings) == 3
    finding_ids = [f.id for f in findings]
    assert finding_ids == ["F-ROB-001", "F-CSR-001", "F-SCH-001"]


def test_legacy_url_candidates_found_medium_finding():
    legacy_res = LegacyDiscoveryResult(
        status="ok",
        tier_used="sitemap_orphan",
        total_discovered_count=2,
        candidates=[
            LegacyUrlCandidate(url="https://example.com/old1", source="sitemap_orphan"),
            LegacyUrlCandidate(url="https://example.com/old2", source="sitemap_orphan"),
        ],
    )
    findings = build_freshness_corroboration_findings(legacy_res, [], [])

    stale_findings = [f for f in findings if f.id.startswith("F-STALE-")]
    assert len(stale_findings) == 1
    assert stale_findings[0].id == "F-STALE-001"
    assert stale_findings[0].severity == "medium"
    assert "2 legacy URL(s)" in stale_findings[0].evidence
    assert "sitemap_orphan" in stale_findings[0].evidence


def test_legacy_discovery_status_partial_no_finding():
    legacy_res = LegacyDiscoveryResult(status="partial", reason="no legacy-URL evidence discoverable")
    findings = build_freshness_corroboration_findings(legacy_res, [], [])

    stale_findings = [f for f in findings if f.id.startswith("F-STALE-")]
    assert len(stale_findings) == 0


def test_freshness_stale_and_single_fact_mismatch_medium():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2024-01-01", age_days=400)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(fact_type="brand_name", target_value="OldAcme Corp", external_value="Acme Corporation", matches=False)
            ],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, fact_results)

    fresh_findings = [f for f in findings if f.id.startswith("F-FRESH-")]
    assert len(fresh_findings) == 1
    assert fresh_findings[0].id == "F-FRESH-001"
    assert fresh_findings[0].severity == "medium"
    assert "brand_name: page states 'OldAcme Corp', but external source states 'Acme Corporation'" in fresh_findings[0].evidence
    assert "400 days" in fresh_findings[0].evidence


def test_freshness_stale_and_two_fact_mismatches_high():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2024-01-01", age_days=400)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(fact_type="brand_name", target_value="OldAcme Corp", external_value="Acme Corporation", matches=False),
                FactComparison(fact_type="product_name", target_value="Old Product", external_value="New Product", matches=False),
            ],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, fact_results)

    fresh_findings = [f for f in findings if f.id.startswith("F-FRESH-")]
    assert len(fresh_findings) == 1
    assert fresh_findings[0].id == "F-FRESH-001"
    assert fresh_findings[0].severity == "high"


def test_freshness_stale_no_fact_mismatch_no_finding():
    """Per SSOT §6.3, a stale dateModified signal alone with NO fact mismatch produces NO staleness finding."""
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2024-01-01", age_days=450)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(fact_type="brand_name", target_value="Acme Inc.", external_value="Acme", matches=True)
            ],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, fact_results)

    fresh_findings = [f for f in findings if f.id.startswith("F-FRESH-")]
    assert len(fresh_findings) == 0


def test_fact_mismatch_no_stale_signal_medium():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2026-08-01", age_days=30)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(fact_type="brand_name", target_value="OldAcme Corp", external_value="Acme Corporation", matches=False)
            ],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, fact_results)

    fresh_findings = [f for f in findings if f.id.startswith("F-FRESH-")]
    assert len(fresh_findings) == 1
    assert fresh_findings[0].id == "F-FRESH-001"
    assert fresh_findings[0].severity == "medium"
    assert "No corroborating age signal was found" in fresh_findings[0].evidence


def test_broken_sameas_link_medium():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            same_as_checks=[SameAsCheck(url="https://en.wikipedia.org/wiki/Broken", resolves=False, entity_name_match=None)],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, [])

    ent_findings = [f for f in findings if f.id.startswith("F-ENT-")]
    assert len(ent_findings) == 1
    assert ent_findings[0].id == "F-ENT-001"
    assert ent_findings[0].severity == "medium"
    assert "failed to resolve" in ent_findings[0].evidence


def test_mismatched_sameas_entity_high():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            same_as_checks=[SameAsCheck(url="https://en.wikipedia.org/wiki/Other", resolves=True, entity_name_match=False)],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, [])

    ent_findings = [f for f in findings if f.id.startswith("F-ENT-")]
    assert len(ent_findings) == 1
    assert ent_findings[0].id == "F-ENT-001"
    assert ent_findings[0].severity == "high"
    assert "did not match expected brand" in ent_findings[0].evidence


def test_no_sameas_links_no_finding():
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            same_as_checks=[],
        )
    ]

    findings = build_freshness_corroboration_findings(LegacyDiscoveryResult(), entity_results, [])

    ent_findings = [f for f in findings if f.id.startswith("F-ENT-")]
    assert len(ent_findings) == 0


def test_build_freshness_corroboration_findings_end_to_end():
    legacy_res = LegacyDiscoveryResult(
        status="ok",
        tier_used="sitemap_orphan",
        total_discovered_count=1,
        candidates=[LegacyUrlCandidate(url="https://example.com/old", source="sitemap_orphan")],
    )
    entity_results = [
        EntityCorroborationResult(
            page_url="https://example.com/p",
            expected_entity_name="Acme",
            freshness_signals=[FreshnessSignal(source="dateModified", raw_value="2024-01-01", age_days=400)],
            same_as_checks=[SameAsCheck(url="https://en.wikipedia.org/wiki/Broken", resolves=False, entity_name_match=None)],
        )
    ]
    fact_results = [
        FactConsistencyResult(
            page_url="https://example.com/p",
            external_source_url="https://en.wikipedia.org/wiki/Acme",
            comparisons=[
                FactComparison(fact_type="brand_name", target_value="OldAcme Corp", external_value="Acme Corporation", matches=False)
            ],
        )
    ]

    findings = build_freshness_corroboration_findings(legacy_res, entity_results, fact_results)

    assert len(findings) == 3
    finding_ids = [f.id for f in findings]
    assert finding_ids == ["F-STALE-001", "F-FRESH-001", "F-ENT-001"]


def test_orientation_single_missing_breadcrumb_medium_severity():
    orientation_res = [
        OrientationSignals(
            page_url="https://example.com/p1",
            page_type="product",
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        ),
        OrientationSignals(
            page_url="https://example.com/p2",
            page_type="product",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        ),
        OrientationSignals(
            page_url="https://example.com/p3",
            page_type="article",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=None,
        ),
    ]

    findings = build_engagement_and_identity_findings(orientation_res, [], [])

    eng_findings = [f for f in findings if f.id.startswith("F-ENG-")]
    assert len(eng_findings) == 1
    assert eng_findings[0].id == "F-ENG-001"
    assert eng_findings[0].severity == "medium"
    assert "1 of 3 audited product/article pages lack breadcrumb navigation." in eng_findings[0].evidence


def test_orientation_multiple_missing_breadcrumbs_high_severity():
    orientation_res = [
        OrientationSignals(
            page_url="https://example.com/p1",
            page_type="product",
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        ),
        OrientationSignals(
            page_url="https://example.com/p2",
            page_type="product",
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        ),
        OrientationSignals(
            page_url="https://example.com/p3",
            page_type="article",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=None,
        ),
    ]

    findings = build_engagement_and_identity_findings(orientation_res, [], [])

    eng_findings = [f for f in findings if f.id.startswith("F-ENG-")]
    assert len(eng_findings) == 1
    assert eng_findings[0].id == "F-ENG-001"
    assert eng_findings[0].severity == "high"
    assert "2 of 3 audited product/article pages lack breadcrumb navigation." in eng_findings[0].evidence


def test_orientation_missing_onpage_search_single_medium_finding():
    orientation_res = [
        OrientationSignals(
            page_url="https://example.com/p1",
            page_type="product",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=False,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        ),
        OrientationSignals(
            page_url="https://example.com/p2",
            page_type="article",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=False,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=None,
        ),
    ]

    findings = build_engagement_and_identity_findings(orientation_res, [], [])

    search_findings = [f for f in findings if "search" in f.title.lower()]
    assert len(search_findings) == 1
    assert search_findings[0].id == "F-ENG-001"
    assert search_findings[0].severity == "medium"
    assert search_findings[0].source_skill == "engagement-audit"


def test_orientation_zero_issues_no_findings():
    orientation_res = [
        OrientationSignals(
            page_url="https://example.com/p1",
            page_type="product",
            has_breadcrumbs=True,
            breadcrumb_source="schema",
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        )
    ]

    findings = build_engagement_and_identity_findings(orientation_res, [], [])
    assert len(findings) == 0


def test_mobile_perf_missing_viewport_medium_severity():
    mobile_res = [
        MobilePerfResult(
            page_url="https://example.com/p1",
            has_viewport_meta=False,
            viewport_content=None,
            page_weight_bytes=1000,
            page_weight_flagged=False,
        )
    ]

    findings = build_engagement_and_identity_findings([], mobile_res, [])

    mob_findings = [f for f in findings if f.id.startswith("F-MOB-")]
    assert len(mob_findings) == 1
    assert mob_findings[0].id == "F-MOB-001"
    assert mob_findings[0].severity == "medium"
    assert "Missing viewport meta tag" in mob_findings[0].title


def test_mobile_perf_page_weight_flagged_always_medium_never_high():
    mobile_res = [
        MobilePerfResult(
            page_url=f"https://example.com/p{i}",
            has_viewport_meta=True,
            viewport_content="width=device-width",
            page_weight_bytes=600_000,
            page_weight_flagged=True,
        )
        for i in range(10)
    ]

    findings = build_engagement_and_identity_findings([], mobile_res, [])

    mob_findings = [f for f in findings if f.id.startswith("F-MOB-")]
    assert len(mob_findings) == 1
    assert mob_findings[0].severity == "medium"
    assert mob_findings[0].severity != "high"
    assert "Excessive HTML document weight" in mob_findings[0].title


def test_identity_generic_brand_no_disambiguation_medium_severity():
    identity_res = [
        EntityDisambiguationResult(
            page_url="https://example.com/about",
            page_type="home",
            brand=BrandDisambiguation(
                brand_name="Shell",
                is_generic_name=True,
                has_disambiguating_schema=False,
                disambiguating_fields_found=[],
            ),
            category=None,
            has_any_organization_schema=True,
        )
    ]

    findings = build_engagement_and_identity_findings([], [], identity_res)

    id_findings = [f for f in findings if f.id.startswith("F-ID-")]
    assert len(id_findings) == 1
    assert id_findings[0].id == "F-ID-001"
    assert id_findings[0].severity == "medium"
    assert id_findings[0].severity != "high"
    assert "Generic brand name" in id_findings[0].title
    assert not any("No Organization/Brand structured data found" in f.title for f in id_findings)


def test_identity_no_organization_schema_on_homepage():
    """Test homepage with zero Organization/Brand schema triggers new finding, mutually exclusive with generic-brand."""
    identity_res = [
        EntityDisambiguationResult(
            page_url="https://example.com/",
            page_type="home",
            brand=None,
            category=None,
            has_any_organization_schema=False,
        )
    ]

    findings = build_engagement_and_identity_findings([], [], identity_res)

    id_findings = [f for f in findings if f.id.startswith("F-ID-")]
    assert len(id_findings) == 1
    assert id_findings[0].id == "F-ID-001"
    assert id_findings[0].severity == "medium"
    assert id_findings[0].title == "No Organization/Brand structured data found"
    assert id_findings[0].evidence == "No Organization or Brand-typed JSON-LD schema was found on the homepage."
    assert "Add Organization JSON-LD schema" in id_findings[0].suggested_action.summary
    assert not any("Generic brand name" in f.title for f in id_findings)


def test_identity_descriptive_copy_only_category_medium_severity():
    identity_res = [
        EntityDisambiguationResult(
            page_url="https://example.com/products/shoe",
            page_type="product",
            brand=None,
            category=CategoryDisambiguation(
                has_structured_category=False,
                category_source=None,
                relies_on_descriptive_copy_only=True,
            ),
        )
    ]

    findings = build_engagement_and_identity_findings([], [], identity_res)

    id_findings = [f for f in findings if f.id.startswith("F-ID-")]
    assert len(id_findings) == 1
    assert id_findings[0].id == "F-ID-001"
    assert id_findings[0].severity == "medium"
    assert id_findings[0].severity != "high"
    assert "Product category relies on unstructured marketing copy" in id_findings[0].title


def test_identity_zero_issues_no_findings():
    identity_res = [
        EntityDisambiguationResult(
            page_url="https://example.com/company",
            page_type="home",
            brand=BrandDisambiguation(
                brand_name="AcroTech Solutions",
                is_generic_name=False,
                has_disambiguating_schema=True,
                disambiguating_fields_found=["sameAs", "address"],
            ),
            category=None,
            has_any_organization_schema=True,
        )
    ]

    findings = build_engagement_and_identity_findings([], [], identity_res)
    assert len(findings) == 0


def test_build_engagement_and_identity_findings_end_to_end():
    orientation_res = [
        OrientationSignals(
            page_url="https://example.com/p1",
            page_type="product",
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=True,
            heading_matches_intent=True,
            key_facts_visible_without_interaction=True,
        )
    ]
    mobile_res = [
        MobilePerfResult(
            page_url="https://example.com/p1",
            has_viewport_meta=False,
            viewport_content=None,
            page_weight_bytes=1000,
            page_weight_flagged=False,
        )
    ]
    identity_res = [
        EntityDisambiguationResult(
            page_url="https://example.com/about",
            page_type="home",
            brand=BrandDisambiguation(
                brand_name="Shell",
                is_generic_name=True,
                has_disambiguating_schema=False,
                disambiguating_fields_found=[],
            ),
            category=None,
            has_any_organization_schema=True,
        )
    ]

    findings = build_engagement_and_identity_findings(orientation_res, mobile_res, identity_res)

    assert len(findings) == 3
    finding_ids = [f.id for f in findings]
    assert finding_ids == ["F-ENG-001", "F-MOB-001", "F-ID-001"]


def test_legacy_url_evidence_shows_showing_first_when_over_cap():
    """Evidence shows '(showing first 50)' when total_discovered_count > len(candidates)."""
    candidates = [
        LegacyUrlCandidate(url=f"https://example.com/old{i}", source="sitemap_orphan")
        for i in range(50)
    ]
    legacy_res = LegacyDiscoveryResult(
        status="ok",
        tier_used="sitemap_orphan",
        total_discovered_count=120,
        candidates=candidates,
    )
    findings = build_freshness_corroboration_findings(legacy_res, [], [])

    stale_findings = [f for f in findings if f.id.startswith("F-STALE-")]
    assert len(stale_findings) == 1
    evidence = stale_findings[0].evidence
    assert "120 legacy URL(s)" in evidence
    assert "(showing first 50)" in evidence
    summary = stale_findings[0].suggested_action.summary
    assert "120" in summary
    assert "50" not in summary


def test_legacy_url_evidence_does_not_show_showing_first_when_under_cap():
    """Evidence does NOT show '(showing first N)' when total_discovered_count <= len(candidates)."""
    candidates = [
        LegacyUrlCandidate(url=f"https://example.com/old{i}", source="sitemap_orphan")
        for i in range(12)
    ]
    legacy_res = LegacyDiscoveryResult(
        status="ok",
        tier_used="sitemap_orphan",
        total_discovered_count=12,
        candidates=candidates,
    )
    findings = build_freshness_corroboration_findings(legacy_res, [], [])

    stale_findings = [f for f in findings if f.id.startswith("F-STALE-")]
    assert len(stale_findings) == 1
    evidence = stale_findings[0].evidence
    assert "12 legacy URL(s)" in evidence
    assert "showing first" not in evidence


def test_crawl_access_findings_skipped_robots():
    """Homepage skipped_robots -> one F-ACCESS-001 finding, severity='critical', evidence mentions robots.txt specifically."""
    homepage = CrawledPage(
        url="https://example.com/",
        html="",
        classification=None,  # type: ignore[arg-type]
        fetch_status="skipped_robots",
    )
    crawl_res = CrawlResult(homepage=homepage, status="partial")
    findings = _build_crawl_access_findings(crawl_res)

    assert len(findings) == 1
    f = findings[0]
    assert f.id == CRAWL_BLOCKED_FINDING_ID
    assert f.severity == "critical"
    assert f.source_skill == "crawl-render-audit"
    assert f.confidence == "high"
    assert "robots.txt was unreachable or blocked" in f.evidence
    assert "robots.txt" in f.suggested_action.summary


def test_crawl_access_findings_generic_error():
    """Homepage error/other non-ok status -> one finding, evidence uses generic unreachable phrasing."""
    homepage = CrawledPage(
        url="https://example.com/",
        html="",
        classification=None,  # type: ignore[arg-type]
        fetch_status="error",
    )
    crawl_res = CrawlResult(homepage=homepage, status="partial")
    findings = _build_crawl_access_findings(crawl_res)

    assert len(findings) == 1
    f = findings[0]
    assert f.id == CRAWL_BLOCKED_FINDING_ID
    assert f.severity == "critical"
    assert "could not be reached (status: error)" in f.evidence
    assert "robots.txt was unreachable" not in f.evidence


def test_crawl_access_findings_homepage_ok_no_finding():
    """Homepage fetch_status == 'ok' -> no finding."""
    homepage = CrawledPage(
        url="https://example.com/",
        html="<html></html>",
        classification=None,  # type: ignore[arg-type]
        fetch_status="ok",
    )
    crawl_res = CrawlResult(homepage=homepage, status="ok")
    findings = _build_crawl_access_findings(crawl_res)

    assert len(findings) == 0


def test_crawl_access_findings_homepage_none_no_finding():
    """homepage is None -> no finding, no crash."""
    crawl_res = CrawlResult(homepage=None, status="partial")
    findings = _build_crawl_access_findings(crawl_res)

    assert len(findings) == 0

