"""Finding aggregation, deduplication, confidence computation, and report validation.

Implements Step 20 of the audit orchestrator pipeline:
- Deduplication of findings (exact title + source_skill matching)
- Aggregate confidence computation (worst-status-wins completion ratio)
- Final report assembly and Pydantic schema validation
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel

# Ensure scripts directory, standalone _vendor bundle, and project root are in sys.path
AO_SCRIPTS_DIR = Path(__file__).resolve().parent
VENDOR_DIR = AO_SCRIPTS_DIR / "_vendor"
SKILLS_DIR = AO_SCRIPTS_DIR.parent.parent
PROJECT_ROOT = SKILLS_DIR.parent

for _p in (AO_SCRIPTS_DIR, VENDOR_DIR, PROJECT_ROOT):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from report_builder import Finding
from skill_invocation import SiteSkillResults

from shared.confidence import (
    DEFAULT_LOW_CONFIDENCE_RATIO_THRESHOLD,
    compute_completion_confidence,
)

# ── Named constants ──────────────────────────────────────────────
CRAWL_PHASE_BUDGET_SECONDS: int = 90
GLOBAL_AUDIT_BUDGET_SECONDS: int = 270
PARTIAL_RATIO_LOW_CONFIDENCE_THRESHOLD: float = DEFAULT_LOW_CONFIDENCE_RATIO_THRESHOLD


# ── Pydantic models for final validation ────────────────────────
class ReportSummary(BaseModel):
    """Aggregate breakdown of findings by severity count."""

    total_findings: int
    critical: int
    high: int
    medium: int


class AuditReport(BaseModel):
    """Top-level Pydantic model for the brand AI-readiness audit report.

    Matches SSOT §5.1 floor schema plus §5.1.2 extension fields.
    """

    site: str
    audited_at: str
    summary: ReportSummary
    findings: list[Finding]
    audit_confidence: Literal["high", "medium", "low"]
    skills_run: list[dict[str, Any]]


# ── Internal helpers ─────────────────────────────────────────────
def _current_utc_iso() -> str:
    """Returns current UTC timestamp in ISO 8601 format."""
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── Public API ───────────────────────────────────────────────────
def deduplicate_findings(findings: list[Finding]) -> list[Finding]:
    """Removes exact (title, source_skill) duplicates, keeping first occurrence.

    Deliberately does NOT do fuzzy/similarity matching — a narrow, safe rule is
    preferred over a clever one that risks silently dropping distinct findings.
    """
    seen: set[tuple[str, str]] = set()
    deduped: list[Finding] = []

    for finding in findings:
        key = (finding.title, finding.source_skill)
        if key not in seen:
            seen.add(key)
            deduped.append(finding)

    return deduped


_BENIGN_PARTIAL_REASONS: frozenset[str] = frozenset({
    "no external corroboration source URL available",
    "no legacy-URL evidence discoverable via sitemap, internal links, or Wayback",
    "no legacy-URL evidence in sitemap/internal links (Wayback disabled)",
})


def is_benign_not_applicable(res: Any) -> bool:
    """Returns True when a 'partial' result reflects missing external data, not a failure."""
    if res is None or getattr(res, "status", None) != "partial":
        return False
    reason = getattr(res, "reason", None)
    return isinstance(reason, str) and reason in _BENIGN_PARTIAL_REASONS


def compute_audit_confidence(site_results: SiteSkillResults) -> str:
    """Worst-status-wins aggregate confidence across all raw results.

    Counts, across every PageSkillResults and the one
    SiteSkillResults.legacy_url_discovery, how many individual raw results
    failed or were partial due to errors/blocks versus completing cleanly.
    Benign 'not applicable' results (e.g. site has no Wikipedia sameAs link)
    are not penalized as audit failures.
    """
    total_slots = 0
    partial_or_none_count = 0

    skill_attr_names = [
        "render_diff",
        "schema_extraction",
        "entity_corroboration",
        "fact_consistency",
        "orientation",
        "mobile_perf",
        "entity_disambiguation",
    ]

    for page_res in site_results.per_page:
        for attr in skill_attr_names:
            total_slots += 1
            res = getattr(page_res, attr, None)
            if res is None or (getattr(res, "status", None) != "ok" and not is_benign_not_applicable(res)):
                partial_or_none_count += 1

    total_slots += 1
    legacy_res = site_results.legacy_url_discovery
    if legacy_res is None or (
        getattr(legacy_res, "status", None) != "ok" and not is_benign_not_applicable(legacy_res)
    ):
        partial_or_none_count += 1

    return compute_completion_confidence(
        total_slots,
        partial_or_none_count,
        low_threshold=PARTIAL_RATIO_LOW_CONFIDENCE_THRESHOLD,
    )


def assemble_final_report(
    site_url: str,
    findings: list[Finding],
    audit_confidence: str,
    skills_run: list[dict[str, Any]],
) -> dict[str, Any]:
    """Builds the final report dict and validates it against AuditReport schema.

    Raises ValidationError on schema violation — per SSOT §6.6, a schema
    violation is a build failure, not a runtime warning.
    """
    total_findings = len(findings)
    critical = sum(1 for f in findings if f.severity == "critical")
    high = sum(1 for f in findings if f.severity == "high")
    medium = sum(1 for f in findings if f.severity == "medium")

    summary = ReportSummary(
        total_findings=total_findings,
        critical=critical,
        high=high,
        medium=medium,
    )

    report_model = AuditReport(
        site=site_url,
        audited_at=_current_utc_iso(),
        summary=summary,
        findings=findings,
        audit_confidence=audit_confidence,  # type: ignore[arg-type]
        skills_run=skills_run,
    )

    return report_model.model_dump()
