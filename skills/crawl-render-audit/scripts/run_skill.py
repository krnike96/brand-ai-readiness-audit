"""Standalone CLI entrypoint for the crawl-render-audit skill."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

_SCRIPTS_DIR = Path(__file__).resolve().parent
_VENDOR_DIR = _SCRIPTS_DIR / "_vendor"
_PROJECT_ROOT = _SCRIPTS_DIR.parent.parent.parent
for _p in (_SCRIPTS_DIR, _VENDOR_DIR, _PROJECT_ROOT):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from extract_schema import audit_structured_data  # type: ignore[import-not-found]
from render_diff import audit_render_gap  # type: ignore[import-not-found]
from robots_sitemap import (  # type: ignore[import-not-found]
    SitemapResult,
    analyze_ai_crawler_access,
    audit_robots_and_sitemap,
    parse_robots_sitemaps,
)

from shared.http_client import FetchResult, HttpClient
from shared.page_classifier import classify_page


class _OfflineHttpClient(HttpClient):
    def fetch(self, url: str) -> FetchResult:
        return FetchResult(status="skipped_robots", url=url, reason="offline mode")


def _normalize_url(raw: str) -> str:
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("URL must be a non-empty string.")
    if "://" not in cleaned:
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Invalid http/https URL: '{raw}'")
    return cleaned


def _read_text_file(file_path: str, label: str = "HTML") -> str:
    if file_path == "-":
        return sys.stdin.read()
    path = Path(file_path)
    if not path.is_file():
        raise ValueError(f"{label} file not found: '{file_path}'")
    return path.read_text(encoding="utf-8", errors="replace")


def run(
    url: str,
    *,
    timeout: float = 8.0,
    budget: int = 20,
    html: str | None = None,
    robots_txt: str | None = None,
) -> dict[str, Any]:
    target_url = _normalize_url(url)
    domain = urlparse(target_url).netloc

    if html is not None:
        client: HttpClient = _OfflineHttpClient(timeout=timeout, request_budget=0)
        page_html = html
        fetch_status = "ok"
        if robots_txt is not None:
            sitemap = SitemapResult(
                robots_txt_present=True,
                robots_txt_url=f"https://{domain}/robots.txt",
                sitemap_urls_declared=parse_robots_sitemaps(robots_txt),
                status="ok",
                reason="offline mode — evaluated supplied robots.txt",
                ai_crawler_access=analyze_ai_crawler_access(robots_txt, domain),
            )
        else:
            sitemap = SitemapResult(
                robots_txt_present=False,
                robots_txt_url=None,
                status="partial",
                reason="offline mode — robots.txt and sitemap not fetched",
            )
    else:
        client = HttpClient(timeout=timeout, request_budget=budget)
        page = client.fetch(target_url)
        sitemap = audit_robots_and_sitemap(domain, client)
        if robots_txt is not None:
            sitemap.robots_txt_present = True
            sitemap.robots_txt_url = f"https://{domain}/robots.txt"
            sitemap.sitemap_urls_declared = parse_robots_sitemaps(robots_txt)
            sitemap.ai_crawler_access = analyze_ai_crawler_access(robots_txt, domain)
            sitemap.status = "ok"
        if page.status != "ok" or not page.text:
            return {
                "skill": "crawl-render-audit",
                "url": target_url,
                "fetch_status": page.status,
                "fetch_reason": page.reason,
                "sitemap": dataclasses.asdict(sitemap),
                "render_diff": None,
                "schema_extraction": None,
            }
        page_html = page.text
        fetch_status = page.status

    classification = classify_page(page_html, target_url)
    render_res = audit_render_gap(target_url, client, html=page_html)
    schema_res = audit_structured_data(target_url, page_html, classification)

    return {
        "skill": "crawl-render-audit",
        "url": target_url,
        "fetch_status": fetch_status,
        "page_type": classification.page_type,
        "sitemap": dataclasses.asdict(sitemap),
        "render_diff": dataclasses.asdict(render_res),
        "schema_extraction": dataclasses.asdict(schema_res),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run standalone crawl-render-audit on a single URL.")
    parser.add_argument("url", help="Target website URL or domain")
    parser.add_argument("--html-file", default=None, help="Offline mode: saved HTML file path (or '-' for stdin)")
    parser.add_argument("--robots-file", default=None, help="Optional saved robots.txt file for AI-crawler matrix")
    parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds (default: 8)")
    parser.add_argument("--budget", type=int, default=20, help="Max HTTP requests (default: 20)")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output")
    args = parser.parse_args(argv)

    try:
        offline_html = _read_text_file(args.html_file, "HTML") if args.html_file else None
        offline_robots = _read_text_file(args.robots_file, "robots.txt") if args.robots_file else None
        result = run(
            args.url,
            timeout=args.timeout,
            budget=args.budget,
            html=offline_html,
            robots_txt=offline_robots,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1

    json.dump(result, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
