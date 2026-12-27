"""Standalone CLI entrypoint for the freshness-corroboration skill."""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

_SCRIPTS_DIR = Path(__file__).resolve().parent
_VENDOR_DIR = _SCRIPTS_DIR / "_vendor"
_SKILLS_DIR = _SCRIPTS_DIR.parent.parent
_CRA_SCRIPTS_DIR = _SKILLS_DIR / "crawl-render-audit" / "scripts"
_PROJECT_ROOT = _SKILLS_DIR.parent
for _p in (_SCRIPTS_DIR, _VENDOR_DIR, _CRA_SCRIPTS_DIR, _PROJECT_ROOT):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from entity_corroborator import audit_entity_corroboration  # type: ignore[import-not-found]
from fact_consistency import audit_fact_consistency  # type: ignore[import-not-found]
from legacy_url_discovery import LegacyDiscoveryResult, discover_legacy_urls  # type: ignore[import-not-found]
from robots_sitemap import audit_robots_and_sitemap  # type: ignore[import-not-found]

from shared.http_client import FetchResult, HttpClient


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


def _read_html_source(html_file: str) -> str:
    if html_file == "-":
        return sys.stdin.read()
    path = Path(html_file)
    if not path.is_file():
        raise ValueError(f"HTML file not found: '{html_file}'")
    return path.read_text(encoding="utf-8", errors="replace")


def _extract_links(html: str, base_url: str) -> list[str]:
    try:
        soup = BeautifulSoup(html, "lxml")
        return [
            urljoin(base_url, str(a["href"]).strip())
            for a in soup.find_all("a", href=True)
            if str(a["href"]).strip()
            and not str(a["href"]).strip().startswith(("#", "javascript:", "mailto:", "tel:"))
        ]
    except Exception:  # noqa: BLE001
        return []


def run(
    url: str,
    *,
    expected_entity_name: str | None = None,
    timeout: float = 8.0,
    budget: int = 20,
    enable_wayback: bool = True,
    html: str | None = None,
) -> dict[str, Any]:
    target_url = _normalize_url(url)
    domain = urlparse(target_url).netloc

    if html is not None:
        client: HttpClient = _OfflineHttpClient(timeout=timeout, request_budget=0)
        page_html = html
        fetch_status = "ok"
        corrob = audit_entity_corroboration(
            target_url, page_html, client, expected_entity_name=expected_entity_name
        )
        facts = audit_fact_consistency(target_url, page_html, client, external_source_url=None)
        legacy = LegacyDiscoveryResult(
            status="partial",
            reason="offline mode — sitemap and Wayback checks skipped",
        )
    else:
        client = HttpClient(timeout=timeout, request_budget=budget)
        page = client.fetch(target_url)
        if page.status != "ok" or not page.text:
            return {
                "skill": "freshness-corroboration",
                "url": target_url,
                "fetch_status": page.status,
                "fetch_reason": page.reason,
                "entity_corroboration": None,
                "fact_consistency": None,
                "legacy_url_discovery": None,
            }
        page_html = page.text
        fetch_status = page.status
        corrob = audit_entity_corroboration(
            target_url, page_html, client, expected_entity_name=expected_entity_name
        )
        wiki_url = next(
            (
                c.url
                for c in corrob.same_as_checks
                if c.resolves and any(d in c.url.lower() for d in ("wikipedia.org", "wikidata.org"))
            ),
            None,
        )
        facts = audit_fact_consistency(target_url, page_html, client, external_source_url=wiki_url)
        sitemap = audit_robots_and_sitemap(domain, client)
        nav_links = _extract_links(page_html, target_url)
        legacy = discover_legacy_urls(
            domain,
            client,
            sitemap,
            nav_links,
            enable_wayback=enable_wayback,
        )

    return {
        "skill": "freshness-corroboration",
        "url": target_url,
        "fetch_status": fetch_status,
        "entity_corroboration": dataclasses.asdict(corrob),
        "fact_consistency": dataclasses.asdict(facts),
        "legacy_url_discovery": dataclasses.asdict(legacy),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run standalone freshness-corroboration on a single URL.")
    parser.add_argument("url", help="Target website URL or domain")
    parser.add_argument("--html-file", default=None, help="Offline mode: saved HTML file path (or '-' for stdin)")
    parser.add_argument("--expected-name", dest="expected_entity_name", default=None, help="Expected brand name")
    parser.add_argument("--timeout", type=float, default=8.0, help="HTTP timeout in seconds (default: 8)")
    parser.add_argument("--budget", type=int, default=20, help="Max HTTP requests (default: 20)")
    parser.add_argument("--no-wayback", action="store_true", help="Skip Wayback Machine CDX lookup")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output")
    args = parser.parse_args(argv)

    try:
        offline_html = _read_html_source(args.html_file) if args.html_file else None
        result = run(
            args.url,
            expected_entity_name=args.expected_entity_name,
            timeout=args.timeout,
            budget=args.budget,
            enable_wayback=not args.no_wayback,
            html=offline_html,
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
