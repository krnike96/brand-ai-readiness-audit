"""Tests for skills/audit-orchestrator/scripts/run_audit.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# Add skill scripts directory and project root to sys.path
AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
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

from crawl_orchestration import CrawlResult
from run_audit import run_audit, validate_url
from skill_invocation import SiteSkillResults

RUN_AUDIT_SCRIPT = str(AO_SCRIPTS_DIR / "run_audit.py")


def test_valid_url_returns_schema_valid_report():
    """Valid URL via run_audit() returns a schema-valid report matching AuditReport."""
    mock_crawl = CrawlResult(homepage=None, sample_pages=[], sitemap_result=None, status="ok")
    mock_site_res = SiteSkillResults(per_page=[], legacy_url_discovery=None)

    with (
        patch("run_audit.crawl_site", return_value=mock_crawl) as p_crawl,
        patch("run_audit.run_all_skills", return_value=mock_site_res) as p_skills,
    ):
        report = run_audit("https://example.com")

        p_crawl.assert_called_once()
        p_skills.assert_called_once()

    assert isinstance(report, dict)
    assert report["site"] == "https://example.com"
    assert isinstance(report["audited_at"], str)
    assert len(report["audited_at"]) > 0
    assert isinstance(report["summary"], dict)
    assert "total_findings" in report["summary"]
    assert "critical" in report["summary"]
    assert "high" in report["summary"]
    assert "medium" in report["summary"]
    assert isinstance(report["findings"], list)
    assert isinstance(report["audit_confidence"], str)
    assert isinstance(report["skills_run"], list)
    assert "_placeholder_notice" not in report


def test_crawl_phase_budget_exceeded_skips_skills():
    """When crawl duration exceeds CRAWL_PHASE_BUDGET_SECONDS, skip run_all_skills."""
    mock_crawl = CrawlResult(homepage=None, sample_pages=[], sitemap_result=None, status="ok")

    with (
        patch("run_audit.crawl_site", return_value=mock_crawl),
        patch("run_audit.time.monotonic", side_effect=[0.0, 100.0]),
        patch("run_audit.run_all_skills") as mock_run_all_skills,
    ):
        report = run_audit("https://example.com")

        mock_run_all_skills.assert_not_called()

    assert report["audit_confidence"] == "low"
    assert report["findings"] == []
    assert report["skills_run"] == []


def test_validate_url_no_scheme_raises_valueerror():
    """Invalid URL scheme raises ValueError with clear message."""
    with pytest.raises(ValueError, match="scheme"):
        validate_url("ftp://example.com")


def test_validate_url_empty_string_raises_valueerror():
    """Empty string URL raises ValueError."""
    with pytest.raises(ValueError, match="non-empty"):
        validate_url("")


def test_cli_success_path_subprocess():
    """CLI success path: subprocess invocation returns valid JSON on stdout, exit 0."""
    result = subprocess.run(
        [sys.executable, RUN_AUDIT_SCRIPT, "https://example.com"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0
    assert result.stderr.strip() == ""

    report = json.loads(result.stdout)
    assert isinstance(report, dict)
    assert report["site"] == "https://example.com"
    assert "summary" in report
    assert "findings" in report
    assert "_placeholder_notice" not in report


def test_cli_failure_invalid_url_subprocess():
    """CLI failure path: invalid URL returns exit 1, empty stdout, error on stderr."""
    result = subprocess.run(
        [sys.executable, RUN_AUDIT_SCRIPT, "not-a-valid-url://xyz"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 1
    assert result.stdout.strip() == ""
    assert len(result.stderr.strip()) > 0
    assert "error" in result.stderr.lower()


def test_cli_no_argument_graceful_failure():
    """CLI with no argument: exit 1 with clear stderr message, no raw traceback."""
    result = subprocess.run(
        [sys.executable, RUN_AUDIT_SCRIPT],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )

    assert result.returncode == 1
    assert result.stdout.strip() == ""
    assert len(result.stderr.strip()) > 0
    assert "url" in result.stderr.lower() or "usage" in result.stderr.lower()


def test_homepage_inaccessible_emits_f_access_001_and_skips_skills():
    """End-to-end: homepage skipped_robots emits F-ACCESS-001 finding, severity='critical', and skips run_all_skills."""
    from crawl_orchestration import CrawledPage

    homepage = CrawledPage(
        url="https://example.com/",
        html="",
        classification=None,  # type: ignore[arg-type]
        fetch_status="skipped_robots",
    )
    mock_crawl = CrawlResult(homepage=homepage, status="partial")

    with patch("run_audit.crawl_site", return_value=mock_crawl) as mock_crawl_site:
        with patch("run_audit.run_all_skills") as mock_run_all_skills:
            report = run_audit("https://example.com")

            mock_crawl_site.assert_called_once()
            mock_run_all_skills.assert_not_called()

            assert report["site"] == "https://example.com"
            assert report["summary"]["total_findings"] == 1
            assert report["summary"]["critical"] == 1
            findings = report["findings"]
            assert len(findings) == 1
            assert findings[0]["id"] == "F-ACCESS-001"
            assert findings[0]["severity"] == "critical"
            assert "robots.txt was unreachable" in findings[0]["evidence"]

