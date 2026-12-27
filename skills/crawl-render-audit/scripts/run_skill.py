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
_PROJECT_ROOT = _SCRIPTS_DIR.parent.parent.parent
for _p in (_SCRIPTS_DIR, _PROJECT_ROOT):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from extract_schema import audit_structured_data  # type: ignore[import-not-found]
from render_diff import audit_render_gap  # type: ignore[import-not-found]
from robots_sitemap import audit_robots_and_sitemap  # type: ignore[import-not-found]

from shared.http_client import HttpClient
from shared.page_classifier import classify_page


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


def run(url: str, *, timeout: float = 8.0, budget: int = 20) -> dict[str, Any]:
    target_url = _normalize_url(url)
    domain = urlparse(target_url).netloc
    client = HttpClient(timeout=timeout, request_budget=budget)

    page = client.fetch(target_url)
    sitemap = audit_robots_and_sitemap(domain, client)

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

    classification = classify_page(page.text, target_url)
    render_res = audit_render_gap(target_url, client, html=page.text)
    schema_res = audit_structured_data(target_url, page.text, classification)

    return {
        "skill": "crawl-render-audit",
        "url": target_url,
        "fetch_status": page.status,
        "page_type": classification.page_type,
        "sitemap": dataclasses.asdict(sitemap),
        "render_diff": dataclasses.asdict(render_res),
        "schema_extraction": dataclasses.asdict(schema_res),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run standalone crawl-render-audit on a single URL.")
    parser.add_argument("url", help="Target website URL or domain")
    parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds (default: 8)")
    parser.add_argument("--budget", type=int, default=20, help="Max HTTP requests (default: 20)")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output")
    args = parser.parse_args(argv)

    try:
        result = run(args.url, timeout=args.timeout, budget=args.budget)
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
