"""Tests for skills/audit-orchestrator/scripts/report_builder.py."""

from pathlib import Path
import sys
from pydantic import ValidationError
import pytest

# Add skill scripts directories to sys.path to handle hyphenated folder names
AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
CRA_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "crawl-render-audit" / "scripts"

for p in (AO_SCRIPTS_DIR, CRA_SCRIPTS_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from extract_schema import SchemaCompleteness, SchemaExtractionResult
from render_diff import RenderDiffResult
from report_builder import Finding, SuggestedAction, build_crawl_render_findings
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
