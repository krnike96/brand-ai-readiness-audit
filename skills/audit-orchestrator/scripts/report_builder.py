"""Finding assembly module for crawl-render-audit skill results."""

import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

# Add crawl-render-audit scripts directory to sys.path to handle hyphenated folder names
CRA_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "crawl-render-audit" / "scripts"
if str(CRA_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(CRA_SCRIPTS_DIR))

# Add freshness-corroboration scripts directory to sys.path
FRESHNESS_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "freshness-corroboration" / "scripts"
if str(FRESHNESS_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(FRESHNESS_SCRIPTS_DIR))

from entity_corroborator import (  # type: ignore[import-not-found]
    EntityCorroborationResult,
    FreshnessSignal,
    SameAsCheck,
)
from extract_schema import SchemaExtractionResult  # type: ignore[import-not-found]
from fact_consistency import (  # type: ignore[import-not-found]
    FactComparison,
    FactConsistencyResult,
)
from legacy_url_discovery import (  # type: ignore[import-not-found]
    LegacyDiscoveryResult,
)
from render_diff import RenderDiffResult  # type: ignore[import-not-found]
from robots_sitemap import SitemapResult  # type: ignore[import-not-found]

SOURCE_SKILL_CRAWL_RENDER = "crawl-render-audit"
SCHEMA_MISSING_HIGH_SEVERITY_THRESHOLD = 0.50
HEURISTIC_CORROBORATION_PAGE_THRESHOLD = 2

SOURCE_SKILL_FRESHNESS = "freshness-corroboration"
STALE_AGE_DAYS_FOR_CORROBORATION = 365
MISMATCHED_FACTS_HIGH_SEVERITY_THRESHOLD = 2

Severity = Literal["critical", "high", "medium"]


class SuggestedAction(BaseModel):
    summary: str
    priority: Severity


class Finding(BaseModel):
    id: str
    title: str
    severity: Severity
    evidence: str
    suggested_action: SuggestedAction
    source_skill: str
    confidence: Literal["high", "low"]


def _build_robots_findings(sitemap_result: SitemapResult) -> list[Finding]:
    """Generates robots.txt and sitemap findings from SitemapResult."""
    findings: list[Finding] = []

    if sitemap_result.status == "partial":
        return findings

    if not sitemap_result.robots_txt_present:
        # Priority rule: If no robots.txt exists, create one finding for missing robots.txt
        findings.append(
            Finding(
                id="F-ROB-001",
                title="Missing robots.txt file",
                severity="medium",
                evidence="No robots.txt file was found on the domain.",
                suggested_action=SuggestedAction(
                    summary="Create a robots.txt file declaring crawl rules and sitemap location.",
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="high",
            )
        )
    elif not sitemap_result.sitemap_urls_declared and not sitemap_result.discovered_page_urls:
        # robots.txt is present, but no sitemap is declared or discoverable
        findings.append(
            Finding(
                id="F-ROB-001",
                title="No sitemap declared or discoverable",
                severity="medium",
                evidence="robots.txt exists but declares no sitemap, and default /sitemap.xml fallback returned no pages.",
                suggested_action=SuggestedAction(
                    summary="Add a Sitemap: directive to robots.txt pointing to a valid sitemap.xml",
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="high",
            )
        )

    return findings


def _build_render_diff_findings(render_diff_results: list[RenderDiffResult]) -> list[Finding]:
    """Generates client-side rendering gap findings from RenderDiffResult objects."""
    findings: list[Finding] = []

    real_render_gaps = [r for r in render_diff_results if r.render_gap_detected and r.method == "real_render"]
    heuristic_gaps = [r for r in render_diff_results if r.render_gap_detected and r.method == "static_heuristic"]

    real_count = len(real_render_gaps)
    heuristic_count = len(heuristic_gaps)
    total_gaps = real_count + heuristic_count

    if total_gaps == 0:
        return findings

    if real_count >= 1:
        if heuristic_count > 0:
            evidence = (
                f"Client-side rendering content gap confirmed via headless browser DOM rendering on {real_count} page(s); "
                f"an additional {heuristic_count} page(s) show the same pattern via static heuristic (lower confidence)."
            )
        else:
            evidence = f"Client-side rendering content gap confirmed via headless browser DOM rendering on {real_count} page(s)."

        findings.append(
            Finding(
                id="F-CSR-001",
                title="Client-side rendering content gap detected",
                severity="high",
                evidence=evidence,
                suggested_action=SuggestedAction(
                    summary="Implement server-side rendering (SSR) or static pre-rendering for core page content.",
                    priority="high",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="high",
            )
        )
    elif heuristic_count >= HEURISTIC_CORROBORATION_PAGE_THRESHOLD:
        findings.append(
            Finding(
                id="F-CSR-001",
                title="Client-side rendering content gap detected (static heuristic)",
                severity="high",
                evidence=f"Client-side rendering content gap detected across {heuristic_count} pages via static bundle and text sparsity heuristics.",
                suggested_action=SuggestedAction(
                    summary="Implement server-side rendering (SSR) or static pre-rendering for core page content.",
                    priority="high",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="high",
            )
        )
    elif heuristic_count == 1:
        findings.append(
            Finding(
                id="F-CSR-001",
                title="Client-side rendering content gap detected (single page)",
                severity="medium",
                evidence="(single-signal, lower confidence): Client-side rendering content gap detected on 1 page via static bundle heuristic.",
                suggested_action=SuggestedAction(
                    summary="Verify whether client-side JavaScript rendering obscures core page content from crawlers.",
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="low",
            )
        )

    return findings


def _build_schema_findings(schema_results: list[SchemaExtractionResult]) -> list[Finding]:
    """Generates Product schema completeness findings from SchemaExtractionResult objects."""
    findings: list[Finding] = []

    product_pages = [s for s in schema_results if s.page_type == "product"]
    total_product_pages = len(product_pages)

    if total_product_pages == 0:
        return findings

    complete_pages = 0
    for s_res in product_pages:
        product_schemas = [sc for sc in s_res.schemas if sc.schema_type == "Product"]
        if product_schemas and product_schemas[0].present and not product_schemas[0].required_props_missing:
            complete_pages += 1

    missing_pages = total_product_pages - complete_pages

    if missing_pages > 0:
        fraction_missing = missing_pages / total_product_pages
        severity: Severity = "high" if fraction_missing >= SCHEMA_MISSING_HIGH_SEVERITY_THRESHOLD else "medium"

        findings.append(
            Finding(
                id="F-SCH-001",
                title="Missing or incomplete Product structured data",
                severity=severity,
                evidence=f"Crawled {total_product_pages} product pages; {complete_pages}/{total_product_pages} contain complete Product schema markup.",
                suggested_action=SuggestedAction(
                    summary=f"Add Product/Offer JSON-LD with name and offers to the {missing_pages} product page(s) currently missing it.",
                    priority=severity,
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="high",
            )
        )

    return findings


def build_crawl_render_findings(
    site_url: str,
    sitemap_result: SitemapResult,
    render_diff_results: list[RenderDiffResult],
    schema_results: list[SchemaExtractionResult],
) -> list[Finding]:
    """Turns crawl-render-audit's raw script outputs into Finding objects."""
    findings: list[Finding] = []

    findings.extend(_build_robots_findings(sitemap_result))
    findings.extend(_build_render_diff_findings(render_diff_results))
    findings.extend(_build_schema_findings(schema_results))

    return findings


def _build_legacy_url_findings(legacy_result: LegacyDiscoveryResult) -> list[Finding]:
    """Generates legacy URL findings from LegacyDiscoveryResult."""
    findings: list[Finding] = []

    if legacy_result.status == "partial" or not legacy_result.candidates:
        return findings

    count = len(legacy_result.candidates)
    tier = legacy_result.tier_used or "unknown_tier"

    findings.append(
        Finding(
            id="F-STALE-001",
            title="Reachable legacy URLs detected",
            severity="medium",
            evidence=f"Found {count} legacy URL(s) still reachable and absent from current navigation, discovered via {tier}.",
            suggested_action=SuggestedAction(
                summary=f"Implement 301 redirects or deprecate the {count} legacy URL(s) discovered via {tier}.",
                priority="medium",
            ),
            source_skill=SOURCE_SKILL_FRESHNESS,
            confidence="high",
        )
    )

    return findings


def _build_staleness_findings(
    entity_results: list[EntityCorroborationResult],
    fact_results: list[FactConsistencyResult],
) -> list[Finding]:
    """Generates content staleness findings by combining freshness signals and fact consistency results.

    Per SSOT §6.3, a staleness finding requires actual evidence of content mismatch;
    a stale metadata signal alone does NOT produce a finding.
    """
    findings: list[Finding] = []

    stale_signals: list[FreshnessSignal] = []
    max_age_days: int | None = None

    for e_res in entity_results:
        for signal in e_res.freshness_signals:
            if signal.age_days is not None and signal.age_days > STALE_AGE_DAYS_FOR_CORROBORATION:
                stale_signals.append(signal)
                if max_age_days is None or signal.age_days > max_age_days:
                    max_age_days = signal.age_days

    mismatched_comparisons: list[FactComparison] = []
    for f_res in fact_results:
        for comp in f_res.comparisons:
            if comp.matches is False:
                mismatched_comparisons.append(comp)

    has_stale_signal = len(stale_signals) > 0
    has_fact_mismatch = len(mismatched_comparisons) > 0

    # Rule: Stale signal alone with NO fact mismatch -> no finding!
    if not has_fact_mismatch:
        return findings

    mismatch_count = len(mismatched_comparisons)
    if has_stale_signal:
        severity: Severity = "high" if mismatch_count >= MISMATCHED_FACTS_HIGH_SEVERITY_THRESHOLD else "medium"
        mismatch_details = "; ".join(
            f"{c.fact_type}: page states '{c.target_value}', but external source states '{c.external_value}'"
            for c in mismatched_comparisons
        )
        evidence = f"{mismatch_details}. Page metadata age: {max_age_days} days."
    else:
        severity = "medium"
        mismatch_details = "; ".join(
            f"{c.fact_type}: page states '{c.target_value}', but external source states '{c.external_value}'"
            for c in mismatched_comparisons
        )
        evidence = f"{mismatch_details}. Note: No corroborating age signal was found in page metadata."

    findings.append(
        Finding(
            id="F-FRESH-001",
            title="Outdated page content detected via cross-source corroboration",
            severity=severity,
            evidence=evidence,
            suggested_action=SuggestedAction(
                summary="Audit and update conflicting page facts to align with authoritative external brand sources.",
                priority=severity,
            ),
            source_skill=SOURCE_SKILL_FRESHNESS,
            confidence="high",
        )
    )

    return findings


def _build_entity_ambiguity_findings(
    entity_results: list[EntityCorroborationResult],
) -> list[Finding]:
    """Generates entity ambiguity findings for broken or mismatched sameAs schema links."""
    findings: list[Finding] = []

    broken_checks: list[SameAsCheck] = []
    mismatched_checks: list[SameAsCheck] = []

    for e_res in entity_results:
        for check in e_res.same_as_checks:
            if not check.resolves:
                broken_checks.append(check)
            elif check.entity_name_match is False:
                mismatched_checks.append(check)

    finding_index = 1

    if mismatched_checks:
        first_mismatch = mismatched_checks[0]
        evidence = f"sameAs entity link '{first_mismatch.url}' resolved but entity name did not match expected brand."
        if len(mismatched_checks) > 1:
            evidence += f" ({len(mismatched_checks)} mismatched entity link(s) found)."

        findings.append(
            Finding(
                id=f"F-ENT-{finding_index:03d}",
                title="Mismatched entity sameAs link",
                severity="high",
                evidence=evidence,
                suggested_action=SuggestedAction(
                    summary="Update sameAs schema links to point to verified official Wikipedia/Wikidata entity pages.",
                    priority="high",
                ),
                source_skill=SOURCE_SKILL_FRESHNESS,
                confidence="high",
            )
        )
        finding_index += 1

    if broken_checks:
        first_broken = broken_checks[0]
        evidence = f"sameAs entity link '{first_broken.url}' failed to resolve."
        if len(broken_checks) > 1:
            evidence += f" ({len(broken_checks)} broken entity link(s) found)."

        findings.append(
            Finding(
                id=f"F-ENT-{finding_index:03d}",
                title="Unreachable entity sameAs link",
                severity="medium",
                evidence=evidence,
                suggested_action=SuggestedAction(
                    summary="Fix or remove broken sameAs URLs in Organization/Brand structured data.",
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_FRESHNESS,
                confidence="high",
            )
        )

    return findings


def build_freshness_corroboration_findings(
    legacy_result: LegacyDiscoveryResult,
    entity_results: list[EntityCorroborationResult],
    fact_results: list[FactConsistencyResult],
) -> list[Finding]:
    """Turns freshness-corroboration's raw script outputs into Finding objects."""
    findings: list[Finding] = []

    findings.extend(_build_legacy_url_findings(legacy_result))
    findings.extend(_build_staleness_findings(entity_results, fact_results))
    findings.extend(_build_entity_ambiguity_findings(entity_results))

    return findings

