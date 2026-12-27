"""Entrypoint for the brand AI-readiness audit marketplace.

Callable two ways, so the invoking agent can use whichever its
environment supports:

1. As a subprocess:
   - Live mode: ``python3 run_audit.py <url> [options]``
   - Offline mode (no network needed): ``python3 run_audit.py <url> --html-file page.html``
     (use ``-`` to read HTML from stdin)
   Prints ONLY the final JSON report to stdout (diagnostics go to stderr).
2. As an importable function:
   ``from run_audit import run_audit; report = run_audit("https://example.com")``
   or offline: ``run_audit("https://example.com", html="<html>...</html>")``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# sys.path wiring (supports both repo layout and standalone _vendor bundle)
AO_SCRIPTS_DIR = Path(__file__).resolve().parent
VENDOR_DIR = AO_SCRIPTS_DIR / "_vendor"
SKILLS_DIR = AO_SCRIPTS_DIR.parent.parent
PROJECT_ROOT = SKILLS_DIR.parent

for _p in (
    AO_SCRIPTS_DIR,
    VENDOR_DIR,
    SKILLS_DIR / "crawl-render-audit" / "scripts",
    SKILLS_DIR / "freshness-corroboration" / "scripts",
    SKILLS_DIR / "engagement-audit" / "scripts",
    SKILLS_DIR / "identity-clarity-audit" / "scripts",
    PROJECT_ROOT,
):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import MAX_SAMPLE_PAGES, CrawledPage, CrawlResult, crawl_site
from legacy_url_discovery import (  # type: ignore[import-not-found]
    LegacyDiscoveryResult,
)
from report_aggregation import (
    CRAWL_PHASE_BUDGET_SECONDS,
    assemble_final_report,
    compute_audit_confidence,
    deduplicate_findings,
    is_benign_not_applicable,
)
from report_builder import (
    _build_crawl_access_findings,
    build_crawl_render_findings,
    build_engagement_and_identity_findings,
    build_freshness_corroboration_findings,
)
from robots_sitemap import (  # type: ignore[import-not-found]
    SitemapResult,
    analyze_ai_crawler_access,
    parse_robots_sitemaps,
)
from skill_invocation import SiteSkillResults, run_all_skills

from shared.http_client import FetchResult, HttpClient
from shared.page_classifier import classify_page

DEFAULT_SCHEME = "https"
REQUIRED_MODULES: tuple[str, ...] = ("bs4", "extruct", "lxml", "pydantic", "requests")


class _OfflineHttpClient(HttpClient):
    """No-network HttpClient stub used for offline --html-file / stdin audits."""

    def fetch(self, url: str) -> FetchResult:
        return FetchResult(
            status="skipped_robots",
            url=url,
            reason="offline mode — outbound network disabled",
        )


def check_dependencies() -> list[str]:
    """Returns a list of missing required third-party Python module names."""
    return [mod for mod in REQUIRED_MODULES if importlib.util.find_spec(mod) is None]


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


def _read_text_file(file_path: str, label: str = "HTML") -> str:
    """Reads text content from a file path or '-' for stdin."""
    if file_path == "-":
        return sys.stdin.read()
    path = Path(file_path)
    if not path.is_file():
        raise ValueError(f"{label} file not found: '{file_path}'")
    return path.read_text(encoding="utf-8", errors="replace")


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
                    if res is None or (
                        getattr(res, "status", None) != "ok"
                        and not is_benign_not_applicable(res)
                    ):
                        status = "partial"
                        break
                if status == "partial":
                    break

        if skill_name == "freshness-corroboration" and status == "ok":
            leg = site_results.legacy_url_discovery
            if leg is None or (
                getattr(leg, "status", None) != "ok"
                and not is_benign_not_applicable(leg)
            ):
                status = "partial"

        summary.append({"skill": skill_name, "status": status})

    return summary


def run_audit(
    url: str,
    *,
    max_pages: int = MAX_SAMPLE_PAGES,
    timeout: float = 8.0,
    budget: int = 40,
    user_agent: str | None = None,
    enable_wayback: bool = True,
    html: str | None = None,
    robots_txt: str | None = None,
) -> dict[str, Any]:
    """Runs a full brand AI-readiness audit against the given URL.

    When ``html`` is provided, runs strictly offline against that single page
    (no outbound network requests — useful for sandboxed/web environments).
    Optionally pass ``robots_txt`` to run the full AI-crawler access matrix
    offline as well. Returns a dict matching the fixed report schema (see
    ``references/report_schema.json``).
    """
    validated_url = validate_url(url)
    domain = _domain_from_url(validated_url)
    start_time = time.monotonic()

    if html is not None:
        client: HttpClient = _OfflineHttpClient(timeout=timeout, request_budget=0)
        page = CrawledPage(
            url=validated_url,
            html=html,
            classification=classify_page(html, validated_url),
            fetch_status="ok",
        )
        if robots_txt is not None:
            offline_sitemap = SitemapResult(
                robots_txt_present=True,
                robots_txt_url=f"https://{domain}/robots.txt",
                sitemap_urls_declared=parse_robots_sitemaps(robots_txt),
                discovered_page_urls=[],
                status="ok",
                reason="offline mode — evaluated supplied robots.txt",
                ai_crawler_access=analyze_ai_crawler_access(robots_txt, domain),
            )
        else:
            offline_sitemap = SitemapResult(
                robots_txt_present=False,
                robots_txt_url=None,
                status="partial",
                reason="offline mode — robots.txt and sitemap not fetched",
            )
        crawl_result = CrawlResult(
            homepage=page,
            sample_pages=[],
            sitemap_result=offline_sitemap,
            status="ok",
        )
        enable_wayback = False
    else:
        client_kwargs: dict[str, Any] = {"timeout": timeout, "request_budget": budget}
        if user_agent:
            client_kwargs["user_agent"] = user_agent
        client = HttpClient(**client_kwargs)
        crawl_result = crawl_site(domain, client, max_sample_pages=max_pages)
        if robots_txt is not None and crawl_result.sitemap_result is not None:
            crawl_result.sitemap_result.robots_txt_present = True
            crawl_result.sitemap_result.robots_txt_url = f"https://{domain}/robots.txt"
            crawl_result.sitemap_result.sitemap_urls_declared = parse_robots_sitemaps(robots_txt)
            crawl_result.sitemap_result.ai_crawler_access = analyze_ai_crawler_access(robots_txt, domain)
            crawl_result.sitemap_result.status = "ok"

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
        return assemble_final_report(
            validated_url,
            findings=[],
            audit_confidence="low",
            skills_run=[],
        )

    site_results = run_all_skills(crawl_result, client, enable_wayback=enable_wayback)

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
            legacy_result,
            entity_results,
            fact_results,
            sampled_page_count=len(site_results.per_page),
        )
        + build_engagement_and_identity_findings(
            orientation_results, mobile_results, identity_results
        )
    )

    deduped = deduplicate_findings(all_findings)
    confidence = compute_audit_confidence(site_results)
    if html is not None and confidence == "high":
        confidence = "medium"
    skills_run = _build_skills_run_summary(site_results)

    return assemble_final_report(validated_url, deduped, confidence, skills_run)


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the brand AI-readiness audit marketplace against a target URL.",
    )
    parser.add_argument("url", nargs="?", help="Target website URL or bare domain")
    parser.add_argument(
        "--html-file",
        default=None,
        help="Offline mode: path to a saved HTML file (or '-' for stdin). Skips outbound network requests.",
    )
    parser.add_argument(
        "--robots-file",
        default=None,
        help="Optional path to a saved robots.txt file to run the AI-crawler access matrix offline.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=MAX_SAMPLE_PAGES,
        help=f"Max sample pages to crawl beyond the homepage (default: {MAX_SAMPLE_PAGES})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=8.0,
        help="Per-request HTTP timeout in seconds (default: 8.0)",
    )
    parser.add_argument(
        "--budget",
        type=int,
        default=40,
        help="Total HTTP request budget across the audit (default: 40)",
    )
    parser.add_argument(
        "--user-agent",
        default=None,
        help="Optional custom User-Agent header value",
    )
    parser.add_argument(
        "--no-wayback",
        action="store_true",
        help="Skip Wayback Machine CDX lookup during legacy URL discovery",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        help="Pretty-print JSON output (JSON is always indented by default for readability)",
    )
    parser.add_argument(
        "--check-deps",
        action="store_true",
        help="Verify required third-party Python dependencies are installed and exit",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint. Prints ONLY the JSON report to stdout.

    Exit code 0 on success, 1 on invalid input or an unhandled error,
    with the error message on stderr, never stdout.
    """
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.check_deps:
        missing = check_dependencies()
        payload = {"ok": not missing, "missing": missing, "required": list(REQUIRED_MODULES)}
        json.dump(payload, sys.stdout, indent=2)
        sys.stdout.write("\n")
        if missing:
            print(
                f"Error: missing required modules: {', '.join(missing)}. "
                "Install them with: pip install -r requirements.txt",
                file=sys.stderr,
            )
            return 1
        return 0

    if not args.url:
        print("Error: missing required URL argument.", file=sys.stderr)
        print("Usage: python3 run_audit.py <url> [--html-file page.html]", file=sys.stderr)
        return 1

    try:
        offline_html = _read_text_file(args.html_file, "HTML") if args.html_file else None
        offline_robots = _read_text_file(args.robots_file, "robots.txt") if args.robots_file else None
        report = run_audit(
            args.url,
            max_pages=args.max_pages,
            timeout=args.timeout,
            budget=args.budget,
            user_agent=args.user_agent,
            enable_wayback=not args.no_wayback,
            html=offline_html,
            robots_txt=offline_robots,
        )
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
