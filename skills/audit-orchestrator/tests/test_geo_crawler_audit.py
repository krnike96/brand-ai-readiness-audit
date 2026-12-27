"""Unit & CLI tests for GEO AI-crawler robots.txt audit, /llms.txt, and F-GEO findings."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

AO_SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SKILLS_DIR = AO_SCRIPTS.parent.parent
PROJECT_ROOT = SKILLS_DIR.parent

for _p in (
    AO_SCRIPTS,
    SKILLS_DIR / "crawl-render-audit" / "scripts",
    PROJECT_ROOT,
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from crawl_orchestration import CrawledPage, CrawlResult
from report_builder import _build_crawl_access_findings, build_crawl_render_findings
from robots_sitemap import (
    LlmsTxtResult,
    SitemapResult,
    analyze_ai_crawler_access,
    audit_robots_and_sitemap,
)

from shared.http_client import FetchResult, HttpClient
from shared.page_classifier import ClassificationResult


def test_ai_crawler_access_blocks_search_while_allowing_googlebot() -> None:
    robots = (
        "User-agent: OAI-SearchBot\n"
        "Disallow: /\n"
        "User-agent: PerplexityBot\n"
        "Disallow: /\n"
        "User-agent: Googlebot\n"
        "Allow: /\n"
    )
    access = analyze_ai_crawler_access(robots, "example.com")
    assert "OAI-SearchBot" in access.search_bots_blocked
    assert "PerplexityBot" in access.search_bots_blocked
    assert "Googlebot" in access.search_bots_allowed
    assert access.training_tokens_blocked == []


def test_ai_crawler_access_blocks_training_only() -> None:
    robots = (
        "User-agent: GPTBot\n"
        "Disallow: /\n"
        "User-agent: ClaudeBot\n"
        "Disallow: /\n"
        "User-agent: Google-Extended\n"
        "Disallow: /\n"
    )
    access = analyze_ai_crawler_access(robots, "example.com")
    assert access.search_bots_blocked == []
    assert "GPTBot" in access.training_tokens_blocked
    assert "ClaudeBot" in access.training_tokens_blocked
    assert "Google-Extended" in access.training_tokens_blocked


def test_llms_txt_valid_and_soft_404_and_blocked() -> None:
    # Case 1: Valid plain-text /llms.txt with markdown link
    client = MagicMock(spec=HttpClient)
    client.requests_remaining.return_value = 10

    def fake_ok(url: str) -> FetchResult:
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text="User-agent: *\nAllow: /\n")
        if url.endswith("/llms.txt"):
            return FetchResult(
                status="ok",
                url=url,
                status_code=200,
                text="# Acme\n- [Docs](https://example.com/docs)\n",
            )
        return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")

    client.fetch.side_effect = fake_ok
    res = audit_robots_and_sitemap("example.com", client)
    assert res.llms_txt is not None
    assert res.llms_txt.checked is True
    assert res.llms_txt.present is True
    assert res.llms_txt.has_markdown_links is True

    # Case 2: Soft-404 HTML returned at /llms.txt -> present=False
    def fake_soft404(url: str) -> FetchResult:
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text="User-agent: *\nAllow: /\n")
        if url.endswith("/llms.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text="<!DOCTYPE html><html><body>404</body></html>")
        return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")

    client.fetch.side_effect = fake_soft404
    res2 = audit_robots_and_sitemap("example.com", client)
    assert res2.llms_txt is not None
    assert res2.llms_txt.checked is True
    assert res2.llms_txt.present is False


def test_geo_findings_emitted_with_correct_severity_and_confidence() -> None:
    robots = (
        "User-agent: OAI-SearchBot\nDisallow: /\n"
        "User-agent: GPTBot\nDisallow: /\n"
    )
    sm = SitemapResult(
        robots_txt_present=True,
        robots_txt_url="https://example.com/robots.txt",
        discovered_page_urls=["https://example.com/a"],
        status="ok",
        ai_crawler_access=analyze_ai_crawler_access(robots, "example.com"),
        llms_txt=LlmsTxtResult(checked=True, present=False, url="https://example.com/llms.txt"),
    )
    findings = build_crawl_render_findings("https://example.com", sm, [], [])
    by_id = {f.id: f for f in findings}
    assert by_id["F-GEO-001"].severity == "high"
    assert by_id["F-GEO-001"].confidence == "high"
    assert "OAI-SearchBot" in by_id["F-GEO-001"].evidence
    assert by_id["F-GEO-002"].severity == "medium"
    assert "GPTBot" in by_id["F-GEO-002"].evidence
    assert by_id["F-GEO-003"].severity == "medium"
    assert by_id["F-GEO-003"].confidence == "low"


def test_waf_block_guidance_mentions_verified_ai_bots_and_offline_flags() -> None:
    crawl_res = CrawlResult(
        homepage=CrawledPage(
            url="https://example.com/",
            html="",
            classification=ClassificationResult(page_type="unknown", confidence="low"),
            fetch_status="blocked",
            fetch_reason="WAF or anti-bot challenge detected",
        ),
        status="partial",
    )
    findings = _build_crawl_access_findings(crawl_res)
    assert len(findings) == 1
    assert "OAI-SearchBot" in findings[0].evidence
    assert "--html-file" in findings[0].suggested_action.summary


def test_offline_cli_with_html_and_robots_file(tmp_path: Path) -> None:
    html_path = tmp_path / "page.html"
    robots_path = tmp_path / "robots.txt"
    html_path.write_text("<html><head><title>Brand</title></head><body><h1>Brand</h1></body></html>", encoding="utf-8")
    robots_path.write_text(
        "User-agent: OAI-SearchBot\nDisallow: /\n"
        "User-agent: GPTBot\nDisallow: /\n"
        "User-agent: Googlebot\nAllow: /\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(AO_SCRIPTS / "run_audit.py"),
            "https://example.com",
            "--html-file",
            str(html_path),
            "--robots-file",
            str(robots_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    ids = {f["id"] for f in report["findings"]}
    assert "F-GEO-001" in ids
    assert "F-GEO-002" in ids
    assert report["audit_confidence"] == "medium"
