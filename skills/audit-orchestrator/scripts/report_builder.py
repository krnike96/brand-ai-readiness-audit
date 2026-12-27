"""Finding assembly module for crawl-render-audit skill results."""

import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

# sys.path wiring (supports both repo layout and standalone _vendor bundle)
_AO_SCRIPTS_DIR = Path(__file__).resolve().parent
_SKILLS_DIR = _AO_SCRIPTS_DIR.parent.parent
_VENDOR_DIR = _AO_SCRIPTS_DIR / "_vendor"
for _p in (
    _VENDOR_DIR,
    _SKILLS_DIR / "crawl-render-audit" / "scripts",
    _SKILLS_DIR / "freshness-corroboration" / "scripts",
    _SKILLS_DIR / "engagement-audit" / "scripts",
    _SKILLS_DIR / "identity-clarity-audit" / "scripts",
):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import CrawlResult
from entity_corroborator import (  # type: ignore[import-not-found, import-untyped]
    EntityCorroborationResult,
    FreshnessSignal,
    SameAsCheck,
)
from entity_disambiguation import (  # type: ignore[import-not-found, import-untyped]
    EntityDisambiguationResult,
)
from extract_schema import (  # type: ignore[import-not-found, import-untyped]
    SchemaExtractionResult,
)
from fact_consistency import (  # type: ignore[import-not-found, import-untyped]
    FactComparison,
    FactConsistencyResult,
)
from legacy_url_discovery import (  # type: ignore[import-not-found, import-untyped]
    LegacyDiscoveryResult,
)
from mobile_perf_check import (  # type: ignore[import-not-found, import-untyped]
    MobilePerfResult,
)
from orientation_signals import (  # type: ignore[import-not-found, import-untyped]
    OrientationSignals,
)
from render_diff import (  # type: ignore[import-not-found, import-untyped]
    RenderDiffResult,
)
from robots_sitemap import (  # type: ignore[import-not-found, import-untyped]
    SitemapResult,
)

CRAWL_BLOCKED_FINDING_ID = "F-ACCESS-001"
SOURCE_SKILL_CRAWL_RENDER = "crawl-render-audit"
SCHEMA_MISSING_HIGH_SEVERITY_THRESHOLD = 0.50
HEURISTIC_CORROBORATION_PAGE_THRESHOLD = 2

SOURCE_SKILL_FRESHNESS = "freshness-corroboration"
STALE_AGE_DAYS_FOR_CORROBORATION = 365
MISMATCHED_FACTS_HIGH_SEVERITY_THRESHOLD = 2

SOURCE_SKILL_ENGAGEMENT = "engagement-audit"
SOURCE_SKILL_IDENTITY = "identity-clarity-audit"
ORIENTATION_ISSUE_HIGH_SEVERITY_PAGE_COUNT = 2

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


def _build_crawl_access_findings(crawl_result: CrawlResult) -> list[Finding]:
    """Flags when the homepage itself could not be accessed at all —
    e.g. robots.txt blocked/unreachable, or the domain itself failed
    to resolve — distinct from any per-skill detection finding, since
    none of the 4 skills can produce evidence about a page they never
    received.

    This is deliberately its own finding category rather than folded
    into crawl-render-audit's F-ROB- findings: F-ROB- findings describe
    problems *derived from* robots.txt/sitemap content that WAS
    successfully read; this finding describes the case where nothing
    could be read at all, which is a stronger, more fundamental
    signal and needs to be visible even when every other check has
    nothing to say.
    """
    homepage = crawl_result.homepage
    if homepage is None or homepage.fetch_status == "ok":
        return []

    detail_suffix = f" Detail: {homepage.fetch_reason}" if homepage.fetch_reason else ""
    reason_lower = (homepage.fetch_reason or "").lower()
    is_network_or_dns = any(
        tok in reason_lower
        for tok in (
            "nameresolutionerror",
            "name or service not known",
            "failed to resolve",
            "network/tls error",
            "connection refused",
            "connection reset",
            "request timed out",
        )
    )

    if homepage.fetch_status == "skipped_robots":
        if "disallowed by robots.txt" in reason_lower:
            evidence = (
                f"The homepage ({homepage.url}) was skipped because the site's "
                f"robots.txt explicitly disallows crawling this path for our "
                f"User-Agent.{detail_suffix} No other checks were run."
            )
            suggestion = (
                "If AI crawler visibility is desired, review the Disallow rules "
                "in robots.txt for your public pages."
            )
        elif is_network_or_dns and "blocked by waf" not in reason_lower:
            evidence = (
                f"The homepage ({homepage.url}) could not be crawled because the "
                f"domain/robots.txt could not be reached over the network (DNS, "
                f"connection, or timeout failure). Per this audit's fail-safe "
                f"policy, no further requests were sent.{detail_suffix} No other "
                f"checks were run."
            )
            suggestion = (
                "Verify local internet/DNS access, check that the domain name is "
                "spelled correctly and resolves publicly, and retry the audit."
            )
        else:
            evidence = (
                f"The homepage ({homepage.url}) could not be crawled: "
                f"robots.txt was unreachable or blocked (e.g. by a WAF or "
                f"anti-bot challenge), and per this audit's fail-safe "
                f"policy, the domain was treated as fully disallowed for "
                f"this run.{detail_suffix} Note: getting blocked here means "
                f"unverified automated clients are blocked — it does NOT "
                f"prove verified AI search crawlers (OAI-SearchBot, "
                f"Claude-SearchBot, PerplexityBot, Googlebot) are blocked."
            )
            suggestion = (
                "Check your WAF/CDN (Cloudflare, Akamai, Fastly, DataDome) to "
                "confirm verified AI search crawlers are allowlisted via "
                "official IP/rDNS verification rather than relying on "
                "User-Agent strings, and ensure /robots.txt is publicly "
                "readable. To audit page content anyway, re-run with "
                "--html-file <saved_page.html> and --robots-file <robots.txt>."
            )
    elif is_network_or_dns:
        evidence = (
            f"The homepage ({homepage.url}) could not be reached over the network "
            f"(status: {homepage.fetch_status}).{detail_suffix} No other checks were run."
        )
        suggestion = (
            "Verify local internet/DNS access and confirm the domain resolves "
            "and accepts HTTPS connections, then retry."
        )
    else:
        evidence = (
            f"The homepage ({homepage.url}) could not be reached "
            f"(status: {homepage.fetch_status}).{detail_suffix} Note: a WAF/anti-bot "
            f"block against this unverified audit client does NOT necessarily "
            f"mean verified AI crawlers (OAI-SearchBot, PerplexityBot, "
            f"Claude-SearchBot, Googlebot) are blocked."
        )
        suggestion = (
            "Verify in your WAF/CDN that verified AI search crawlers are "
            "allowlisted via official IP/rDNS verification, or re-run with "
            "--html-file <saved_page.html> to audit the rendered page offline."
        )

    return [
        Finding(
            id=CRAWL_BLOCKED_FINDING_ID,
            title="Site could not be crawled",
            severity="critical",
            evidence=evidence,
            suggested_action=SuggestedAction(summary=suggestion, priority="critical"),
            source_skill="crawl-render-audit",
            confidence="high",
        )
    ]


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
                evidence=(
                    f"Client-side rendering content gap detected across {heuristic_count} pages via static bundle and "
                    "text sparsity heuristics (no headless browser render performed; verify with real browser)."
                ),
                suggested_action=SuggestedAction(
                    summary="Verify rendered vs static HTML in a browser and implement SSR or static pre-rendering for core page content.",
                    priority="high",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="low",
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


def _build_geo_crawler_findings(sitemap_result: SitemapResult) -> list[Finding]:
    """Generates GEO AI-crawler access (F-GEO-001/002) and /llms.txt (F-GEO-003) findings."""
    findings: list[Finding] = []

    ai_access = getattr(sitemap_result, "ai_crawler_access", None)
    if ai_access is not None:
        if ai_access.search_bots_blocked:
            blocked_str = ", ".join(ai_access.search_bots_blocked)
            allowed_str = ", ".join(ai_access.search_bots_allowed) if ai_access.search_bots_allowed else "none"
            findings.append(
                Finding(
                    id="F-GEO-001",
                    title="robots.txt blocks AI search/citation crawlers",
                    severity="high",
                    evidence=(
                        f"robots.txt disallows root crawling for AI search/citation bot(s): {blocked_str}. "
                        f"Allowed search bot(s): {allowed_str}."
                    ),
                    suggested_action=SuggestedAction(
                        summary=(
                            f"If AI search visibility and citations are desired, add explicit "
                            f"Allow: / rules in robots.txt for: {blocked_str}."
                        ),
                        priority="high",
                    ),
                    source_skill=SOURCE_SKILL_CRAWL_RENDER,
                    confidence="high",
                )
            )

        if ai_access.training_tokens_blocked:
            blocked_str = ", ".join(ai_access.training_tokens_blocked)
            findings.append(
                Finding(
                    id="F-GEO-002",
                    title="robots.txt blocks AI training/control tokens",
                    severity="medium",
                    evidence=(
                        f"robots.txt disallows AI training/control token(s): {blocked_str}. "
                        "Note: blocking training bots is a valid policy choice and is separate "
                        "from AI search/citation crawling."
                    ),
                    suggested_action=SuggestedAction(
                        summary=(
                            "Confirm this opt-out is intentional. Keep search bots allowed "
                            "(OAI-SearchBot, Claude-SearchBot, PerplexityBot, Googlebot) if you "
                            "want live AI citations without permitting model training."
                        ),
                        priority="medium",
                    ),
                    source_skill=SOURCE_SKILL_CRAWL_RENDER,
                    confidence="high",
                )
            )

    llms_txt = getattr(sitemap_result, "llms_txt", None)
    if llms_txt is not None and llms_txt.checked and not llms_txt.present:
        detail = f" ({llms_txt.reason})" if llms_txt.reason else ""
        findings.append(
            Finding(
                id="F-GEO-003",
                title="No /llms.txt file found (optional GEO guide)",
                severity="medium",
                evidence=(
                    f"No valid plain-text /llms.txt file was found{detail}. "
                    "Note: /llms.txt is an emerging optional convention, not universally enforced."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Consider publishing a concise /llms.txt summarizing key brand facts, "
                        "product pages, documentation, and canonical links for AI agents."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_CRAWL_RENDER,
                confidence="low",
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
    findings.extend(_build_geo_crawler_findings(sitemap_result))
    findings.extend(_build_render_diff_findings(render_diff_results))
    findings.extend(_build_schema_findings(schema_results))

    return findings


def _build_legacy_url_findings(
    legacy_result: LegacyDiscoveryResult,
    *,
    sampled_page_count: int | None = None,
) -> list[Finding]:
    """Generates legacy URL findings from LegacyDiscoveryResult."""
    findings: list[Finding] = []

    if legacy_result.status == "partial" or not legacy_result.candidates:
        return findings

    count = len(legacy_result.candidates)
    tier = legacy_result.tier_used or "unknown_tier"

    if tier == "sitemap_orphan" and sampled_page_count is not None and sampled_page_count > 0:
        base_evidence = (
            f"Found {legacy_result.total_discovered_count} URL(s) in the sitemap absent "
            f"from links across {sampled_page_count} crawled page(s) (partial sample), "
            f"discovered via {tier}"
        )
    else:
        base_evidence = (
            f"Found {legacy_result.total_discovered_count} URL(s) absent from homepage and "
            f"sampled page navigation, discovered via {tier}"
        )

    evidence = f"{base_evidence} (showing first {count})." if legacy_result.total_discovered_count > count else f"{base_evidence}."

    findings.append(
        Finding(
            id="F-STALE-001",
            title="Unlinked sitemap or legacy URLs detected",
            severity="medium",
            evidence=evidence,
            suggested_action=SuggestedAction(
                summary=(
                    f"Review the {legacy_result.total_discovered_count} unlinked URL(s) discovered via {tier}: "
                    "add internal links to active pages, or redirect/remove outdated ones."
                ),
                priority="medium",
            ),
            source_skill=SOURCE_SKILL_FRESHNESS,
            confidence="low" if tier in ("sitemap_orphan", "internal_link_orphan") else "high",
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
        title = "Outdated page content detected via cross-source corroboration"
        mismatch_details = "; ".join(
            f"{c.fact_type}: page states '{c.target_value}', but external source states '{c.external_value}'"
            for c in mismatched_comparisons
        )
        evidence = f"{mismatch_details}. Page metadata age: {max_age_days} days."
    else:
        severity = "medium"
        title = "Cross-source brand/fact mismatch detected"
        mismatch_details = "; ".join(
            f"{c.fact_type}: page states '{c.target_value}', but external source states '{c.external_value}'"
            for c in mismatched_comparisons
        )
        evidence = f"{mismatch_details}. Note: No corroborating age signal was found in page metadata."

    findings.append(
        Finding(
            id="F-FRESH-001",
            title=title,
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


def _is_confirmed_broken_sameas(check: SameAsCheck) -> bool:
    """Returns True only when a sameAs check genuinely failed (not robots/WAF/budget unverifiable)."""
    if check.resolves:
        return False
    status = getattr(check, "check_status", None)
    if status is None:
        return True
    return status == "broken"


def _build_entity_ambiguity_findings(
    entity_results: list[EntityCorroborationResult],
) -> list[Finding]:
    """Generates entity ambiguity findings for confirmed broken or mismatched sameAs schema links.

    Deduplicates checks by URL so the same link repeated across pages is counted once.
    Skips unverifiable checks (robots.txt disallow, WAF block, budget exhausted) so valid
    official links are never falsely reported as broken.
    """
    findings: list[Finding] = []

    broken_checks: list[SameAsCheck] = []
    seen_broken: set[str] = set()
    mismatched_checks: list[SameAsCheck] = []
    seen_mismatched: set[str] = set()

    for e_res in entity_results:
        for check in e_res.same_as_checks:
            if _is_confirmed_broken_sameas(check):
                if check.url not in seen_broken:
                    seen_broken.add(check.url)
                    broken_checks.append(check)
            elif check.resolves and check.entity_name_match is False and check.url not in seen_mismatched:
                seen_mismatched.add(check.url)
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
    *,
    sampled_page_count: int | None = None,
) -> list[Finding]:
    """Turns freshness-corroboration's raw script outputs into Finding objects."""
    findings: list[Finding] = []

    findings.extend(
        _build_legacy_url_findings(legacy_result, sampled_page_count=sampled_page_count)
    )
    findings.extend(_build_staleness_findings(entity_results, fact_results))
    findings.extend(_build_entity_ambiguity_findings(entity_results))

    return findings


def _build_orientation_findings(
    orientation_results: list[OrientationSignals],
) -> list[Finding]:
    """Generates orientation signal findings from OrientationSignals objects across audited pages."""
    findings: list[Finding] = []
    if not orientation_results:
        return findings

    pa_pages = [
        o for o in orientation_results if o.page_type in ("product", "article")
    ]
    total_pa = len(pa_pages)
    idx = 1

    # 1. Breadcrumb navigation check (per-category aggregation on product/article pages)
    if total_pa > 0:
        missing_breadcrumbs = [o for o in pa_pages if not o.has_breadcrumbs]
        bc_count = len(missing_breadcrumbs)
        if bc_count > 0:
            sev: Severity = (
                "high"
                if bc_count >= ORIENTATION_ISSUE_HIGH_SEVERITY_PAGE_COUNT
                else "medium"
            )
            findings.append(
                Finding(
                    id=f"F-ENG-{idx:03d}",
                    title="Missing breadcrumb navigation",
                    severity=sev,
                    evidence=(
                        f"{bc_count} of {total_pa} audited product/article pages lack"
                        " breadcrumb navigation."
                    ),
                    suggested_action=SuggestedAction(
                        summary=(
                            "Add breadcrumb navigation (schema or visible text) to"
                            " product and article pages."
                        ),
                        priority=sev,
                    ),
                    source_skill=SOURCE_SKILL_ENGAGEMENT,
                    confidence="high",
                )
            )
            idx += 1

    # 2. Heading intent match check (per-category aggregation on product/article pages)
    if total_pa > 0:
        heading_mismatches = [
            o for o in pa_pages if o.heading_matches_intent is False
        ]
        hm_count = len(heading_mismatches)
        if hm_count > 0:
            sev = (
                "high"
                if hm_count >= ORIENTATION_ISSUE_HIGH_SEVERITY_PAGE_COUNT
                else "medium"
            )
            findings.append(
                Finding(
                    id=f"F-ENG-{idx:03d}",
                    title="Heading does not match page intent",
                    severity=sev,
                    evidence=(
                        f"{hm_count} of {total_pa} audited product/article pages have"
                        " main headings (H1) that do not match page URL intent."
                    ),
                    suggested_action=SuggestedAction(
                        summary=(
                            "Ensure main H1 headings accurately reflect page purpose"
                            " and match target URL intent."
                        ),
                        priority=sev,
                    ),
                    source_skill=SOURCE_SKILL_ENGAGEMENT,
                    confidence="high",
                )
            )
            idx += 1

    # 3. Key facts visibility check (product pages only)
    product_pages = [o for o in orientation_results if o.page_type == "product"]
    total_prod = len(product_pages)
    if total_prod > 0:
        key_facts_missing = [
            o
            for o in product_pages
            if o.key_facts_visible_without_interaction is False
        ]
        kf_count = len(key_facts_missing)
        if kf_count > 0:
            sev = (
                "high"
                if kf_count >= ORIENTATION_ISSUE_HIGH_SEVERITY_PAGE_COUNT
                else "medium"
            )
            findings.append(
                Finding(
                    id=f"F-ENG-{idx:03d}",
                    title="Key product facts hidden behind interaction",
                    severity=sev,
                    evidence=(
                        f"{kf_count} of {total_prod} audited product pages do not"
                        " display key facts (e.g. price) without user interaction."
                    ),
                    suggested_action=SuggestedAction(
                        summary=(
                            "Render core product attributes like price visibly on"
                            " initial page load without requiring clicks."
                        ),
                        priority=sev,
                    ),
                    source_skill=SOURCE_SKILL_ENGAGEMENT,
                    confidence="high",
                )
            )
            idx += 1

    # 4. On-page search box absence (site-wide aggregate signal)
    missing_search = [o for o in orientation_results if not o.has_onpage_search]
    search_count = len(missing_search)
    if search_count > 0:
        findings.append(
            Finding(
                id=f"F-ENG-{idx:03d}",
                title="Missing on-page search functionality",
                severity="medium",
                evidence=(
                    f"{search_count} of {len(orientation_results)} audited pages lack"
                    " an on-page search box."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Provide an accessible on-page search input to assist user"
                        " and AI crawler navigation."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_ENGAGEMENT,
                confidence="low",
            )
        )

    return findings


def _build_mobile_perf_findings(
    mobile_results: list[MobilePerfResult],
) -> list[Finding]:
    """Generates mobile performance proxy findings from MobilePerfResult objects.

    Per SSOT §6.5, structural mobile performance proxies (viewport meta and HTML document weight)
    are coarse signals capped at medium severity at most and never escalate to high.
    """
    findings: list[Finding] = []
    if not mobile_results:
        return findings

    idx = 1
    total_mobile = len(mobile_results)

    # 1. Viewport meta tag missing (site-wide/template proxy, capped at medium)
    missing_viewport = [m for m in mobile_results if not m.has_viewport_meta]
    mv_count = len(missing_viewport)
    if mv_count > 0:
        findings.append(
            Finding(
                id=f"F-MOB-{idx:03d}",
                title="Missing viewport meta tag",
                severity="medium",
                evidence=(
                    f"Missing viewport meta tag on {mv_count} of {total_mobile} audited"
                    " page(s)."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Add a standard <meta name='viewport'"
                        " content='width=device-width, initial-scale=1'> tag."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_ENGAGEMENT,
                confidence="high",
            )
        )
        idx += 1

    # 2. HTML page weight flagged (>500KB HTML payload proxy, capped at medium)
    flagged_pages = [m for m in mobile_results if m.page_weight_flagged]
    flag_count = len(flagged_pages)
    if flag_count > 0:
        findings.append(
            Finding(
                id=f"F-MOB-{idx:03d}",
                title="Excessive HTML document weight",
                severity="medium",
                evidence=(
                    "HTML document byte weight exceeded 500KB threshold on"
                    f" {flag_count} of {total_mobile} audited page(s)."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Optimize HTML payload size by pruning inline scripts,"
                        " styles, and bloated DOM elements."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_ENGAGEMENT,
                confidence="low",
            )
        )

    return findings


def _build_entity_disambiguation_findings(
    identity_results: list[EntityDisambiguationResult],
) -> list[Finding]:
    """Generates brand and category entity disambiguation findings.

    Per SSOT §6.5, findings for identity-clarity-audit are capped at medium severity by default:
    'capped at medium severity by default... this is a proactive/quality signal more than a hard defect'.
    Severity never exceeds medium here regardless of page count or issue recurrence.
    """
    findings: list[Finding] = []
    if not identity_results:
        return findings

    idx = 1

    # 0. Total absence of Organization/Brand schema on homepage (capped at medium)
    home_pages = [r for r in identity_results if r.page_type == "home"]
    if home_pages and not any(r.has_any_organization_schema for r in home_pages):
        findings.append(
            Finding(
                id=f"F-ID-{idx:03d}",
                title="No Organization/Brand structured data found",
                severity="medium",
                evidence="No Organization or Brand-typed JSON-LD schema was found on the homepage.",
                suggested_action=SuggestedAction(
                    summary=(
                        "Add Organization JSON-LD schema (name, sameAs, address, foundingDate)"
                        " to the homepage to establish a clear, disambiguated brand identity."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_IDENTITY,
                confidence="high",
            )
        )
        idx += 1

    # 1. Generic brand name without disambiguating schema (capped at medium)
    generic_unbound = [
        r
        for r in identity_results
        if r.brand and r.brand.is_generic_name and not r.brand.has_disambiguating_schema
    ]
    gb_count = len(generic_unbound)
    if gb_count > 0:
        brand_names = list(
            {r.brand.brand_name for r in generic_unbound if r.brand and r.brand.brand_name}
        )
        name_str = ", ".join(f"'{n}'" for n in brand_names) if brand_names else "brand"
        findings.append(
            Finding(
                id=f"F-ID-{idx:03d}",
                title="Generic brand name missing disambiguating schema",
                severity="medium",
                evidence=(
                    f"Generic brand name {name_str} identified without"
                    " disambiguating schema (sameAs, address, or foundingDate) on"
                    f" {gb_count} audited page(s)."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Add disambiguating Organization JSON-LD properties (sameAs,"
                        " address, foundingDate) to resolve entity ambiguity."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_IDENTITY,
                confidence="high",
            )
        )
        idx += 1

    # 2. Product category relies solely on descriptive copy (capped at medium)
    descriptive_copy_only = [
        r
        for r in identity_results
        if r.category and r.category.relies_on_descriptive_copy_only
    ]
    dc_count = len(descriptive_copy_only)
    product_pages = [r for r in identity_results if r.page_type == "product"]
    total_prod = len(product_pages)
    if dc_count > 0:
        findings.append(
            Finding(
                id=f"F-ID-{idx:03d}",
                title="Product category relies on unstructured marketing copy",
                severity="medium",
                evidence=(
                    f"{dc_count} of {total_prod} audited product pages rely solely on"
                    " descriptive marketing copy for category rather than"
                    " structured schema or breadcrumbs."
                ),
                suggested_action=SuggestedAction(
                    summary=(
                        "Implement schema.org Product category properties or"
                        " BreadcrumbList markup to explicitly define category"
                        " structure."
                    ),
                    priority="medium",
                ),
                source_skill=SOURCE_SKILL_IDENTITY,
                confidence="high",
            )
        )

    return findings


def build_engagement_and_identity_findings(
    orientation_results: list[OrientationSignals],
    mobile_results: list[MobilePerfResult],
    identity_results: list[EntityDisambiguationResult],
) -> list[Finding]:
    """Combines findings from engagement-audit and identity-clarity-audit skills."""
    findings: list[Finding] = []

    findings.extend(_build_orientation_findings(orientation_results))
    findings.extend(_build_mobile_perf_findings(mobile_results))
    findings.extend(_build_entity_disambiguation_findings(identity_results))

    return findings


