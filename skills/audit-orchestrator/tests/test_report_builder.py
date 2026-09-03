"""Tests for skills/audit-orchestrator/scripts/report_builder.py."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

# Add skill scripts directories to sys.path to handle hyphenated folder names
AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
CRA_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "crawl-render-audit" / "scripts"
FRE_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "freshness-corroboration" / "scripts"

for p in (AO_SCRIPTS_DIR, CRA_SCRIPTS_DIR, FRE_SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from entity_corroborator import EntityCorroborationResult, FreshnessSignal, SameAsCheck
from extract_schema import SchemaCompleteness, SchemaExtractionResult
from fact_consistency import FactComparison, FactConsistencyResult
from legacy_url_discovery import LegacyDiscoveryResult, LegacyUrlCandidate
from render_diff import RenderDiffResult
from report_builder import (
    Finding,
    SuggestedAction,
    build_crawl_render_findings,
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

