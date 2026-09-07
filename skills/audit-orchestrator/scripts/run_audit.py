"""Entrypoint for the brand AI-readiness audit marketplace.

Callable two ways, so the invoking agent can use whichever its
environment supports:

1. As a subprocess: ``python3 run_audit.py <url>`` — prints the final
   JSON report to stdout, and ONLY the JSON report (no other output on
   stdout; diagnostics go to stderr) so a calling agent can safely
   capture and parse stdout directly.
2. As an importable function: ``from run_audit import run_audit;
   report = run_audit("https://example.com")`` — returns the report as
   a Python dict (already JSON-serializable), for an agent that
   executes Python directly rather than shelling out.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# sys.path wiring for hyphenated directories and shared modules
AO_SCRIPTS_DIR = Path(__file__).resolve().parent
SKILLS_DIR = AO_SCRIPTS_DIR.parent.parent
PROJECT_ROOT = SKILLS_DIR.parent

_CRAWL_RENDER_SCRIPTS = SKILLS_DIR / "crawl-render-audit" / "scripts"
_FRESHNESS_SCRIPTS = SKILLS_DIR / "freshness-corroboration" / "scripts"
_ENGAGEMENT_SCRIPTS = SKILLS_DIR / "engagement-audit" / "scripts"
_IDENTITY_SCRIPTS = SKILLS_DIR / "identity-clarity-audit" / "scripts"

for _p in (
    AO_SCRIPTS_DIR,
    _CRAWL_RENDER_SCRIPTS,
    _FRESHNESS_SCRIPTS,
    _ENGAGEMENT_SCRIPTS,
    _IDENTITY_SCRIPTS,
    PROJECT_ROOT,
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import crawl_site
from legacy_url_discovery import (  # type: ignore[import-not-found]
    LegacyDiscoveryResult,
)
from report_aggregation import (
    CRAWL_PHASE_BUDGET_SECONDS,
    assemble_final_report,
    compute_audit_confidence,
    deduplicate_findings,
)
from report_builder import (
    _build_crawl_access_findings,
    build_crawl_render_findings,
    build_engagement_and_identity_findings,
    build_freshness_corroboration_findings,
)
from robots_sitemap import SitemapResult  # type: ignore[import-not-found]
from skill_invocation import SiteSkillResults, run_all_skills

from shared.http_client import HttpClient

DEFAULT_SCHEME = "https"


def validate_url(url: str) -> str:
    """Validates and normalizes the input URL.

    Raises ValueError with a clear, agent-readable message on invalid
    input (missing scheme, empty string, etc.) rather than letting a
    downstream component fail confusingly.

    A bare domain (e.g. ``example.com``) is automatically normalized to
    ``https://example.com``.
    """
    if not url or not isinstance(url, str) or not url.strip():
        msg = "URL must be a non-empty string."
        raise ValueError(msg)

    cleaned = url.strip()

    # Normalize bare domains (no scheme)
    if "://" not in cleaned:
        cleaned = f"{DEFAULT_SCHEME}://{cleaned}"

    parsed = urlparse(cleaned)

    if parsed.scheme not in ("http", "https"):
        msg = f"URL scheme must be http or https, got '{parsed.scheme}'."
        raise ValueError(msg)

    if not parsed.netloc:
        msg = f"URL must have a valid domain/netloc, got '{cleaned}'."
        raise ValueError(msg)

    return cleaned


def _domain_from_url(url: str) -> str:
    """Extracts netloc domain from a validated URL."""
    return urlparse(url).netloc


def _build_skills_run_summary(site_results: SiteSkillResults) -> list[dict[str, Any]]:
    """Builds a summary list of the 4 skills and their execution status."""
    skill_attrs = {
        "crawl-render-audit": ["render_diff", "schema_extraction"],
        "freshness-corroboration": ["entity_corroboration", "fact_consistency"],
        "engagement-audit": ["orientation", "mobile_perf"],
        "identity-clarity-audit": ["entity_disambiguation"],
    }

    summary: list[dict[str, Any]] = []

    for skill_name, attrs in skill_attrs.items():
        status = "ok"
        if not site_results.per_page:
            status = "partial"
        else:
            for page in site_results.per_page:
                for attr in attrs:
                    res = getattr(page, attr, None)
                    if res is None or getattr(res, "status", None) != "ok":
                        status = "partial"
                        break
                if status == "partial":
                    break

        if skill_name == "freshness-corroboration" and status == "ok":
            leg = site_results.legacy_url_discovery
            if leg is None or getattr(leg, "status", None) != "ok":
                status = "partial"

        summary.append({"skill": skill_name, "status": status})

    return summary


def run_audit(url: str) -> dict[str, Any]:
    """Runs a full brand AI-readiness audit against the given URL.

    Returns a dict matching the fixed report schema (see
    ``references/report_schema.json``).
    """
    validated_url = validate_url(url)
    domain = _domain_from_url(validated_url)
    start_time = time.monotonic()

    client = HttpClient()
    crawl_result = crawl_site(domain, client)

    access_findings = _build_crawl_access_findings(crawl_result)
    if access_findings:
        empty_site_results = SiteSkillResults()
        confidence = compute_audit_confidence(empty_site_results)
        skills_run = _build_skills_run_summary(empty_site_results)
        return assemble_final_report(
            validated_url,
            findings=access_findings,
            audit_confidence=confidence,
            skills_run=skills_run,
        )

    elapsed = time.monotonic() - start_time
    if elapsed > CRAWL_PHASE_BUDGET_SECONDS:
        # Crawl alone blew its budget — skip skill invocation entirely,
        # return an honest, low-confidence report rather than risk
        # exceeding global ceiling.
        return assemble_final_report(
            validated_url,
            findings=[],
            audit_confidence="low",
            skills_run=[],
        )

    site_results = run_all_skills(crawl_result, client)

    render_diff_results = [
        p.render_diff for p in site_results.per_page if p.render_diff is not None
    ]
    schema_results = [
        p.schema_extraction for p in site_results.per_page if p.schema_extraction is not None
    ]
    entity_results = [
        p.entity_corroboration for p in site_results.per_page if p.entity_corroboration is not None
    ]
    fact_results = [
        p.fact_consistency for p in site_results.per_page if p.fact_consistency is not None
    ]
    orientation_results = [
        p.orientation for p in site_results.per_page if p.orientation is not None
    ]
    mobile_results = [
        p.mobile_perf for p in site_results.per_page if p.mobile_perf is not None
    ]
    identity_results = [
        p.entity_disambiguation for p in site_results.per_page if p.entity_disambiguation is not None
    ]

    sitemap_result = crawl_result.sitemap_result or SitemapResult(
        robots_txt_present=False, robots_txt_url=None, status="partial"
    )
    legacy_result = site_results.legacy_url_discovery or LegacyDiscoveryResult(
        status="partial"
    )

    all_findings = (
        build_crawl_render_findings(
            validated_url, sitemap_result, render_diff_results, schema_results
        )
        + build_freshness_corroboration_findings(
            legacy_result, entity_results, fact_results
        )
        + build_engagement_and_identity_findings(
            orientation_results, mobile_results, identity_results
        )
    )

    deduped = deduplicate_findings(all_findings)
    confidence = compute_audit_confidence(site_results)
    skills_run = _build_skills_run_summary(site_results)

    return assemble_final_report(validated_url, deduped, confidence, skills_run)


def main() -> int:
    """CLI entrypoint. Prints ONLY the JSON report to stdout.

    Exit code 0 on success, 1 on invalid input or an unhandled error,
    with the error message on stderr, never stdout.
    """
    if len(sys.argv) < 2:
        print("Error: missing required URL argument.", file=sys.stderr)
        print("Usage: python3 run_audit.py <url>", file=sys.stderr)
        return 1

    url = sys.argv[1]

    try:
        report = run_audit(url)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1

    # Stdout contains ONLY the JSON report — no other text.
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
