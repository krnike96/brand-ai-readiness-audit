"""Tests for skills/audit-orchestrator/scripts/run_audit.py."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

# Add skill scripts directory to sys.path to handle hyphenated folder names
AO_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(AO_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(AO_SCRIPTS_DIR))

from run_audit import run_audit, validate_url

RUN_AUDIT_SCRIPT = str(AO_SCRIPTS_DIR / "run_audit.py")


def test_valid_url_returns_schema_valid_report():
    """Valid URL via run_audit() (import path) returns a dict with all required schema fields."""
    report = run_audit("https://example.com")

    assert isinstance(report, dict)
    assert report["site"] == "https://example.com"
    assert isinstance(report["audited_at"], str)
    assert len(report["audited_at"]) > 0
    assert isinstance(report["summary"], dict)
    assert report["summary"]["total_findings"] == 0
    assert report["summary"]["critical"] == 0
    assert report["summary"]["high"] == 0
    assert report["summary"]["medium"] == 0
    assert isinstance(report["findings"], list)
    assert len(report["findings"]) == 0
    assert isinstance(report["audit_confidence"], str)
    assert isinstance(report["skills_run"], list)


def test_validate_url_no_scheme_raises_valueerror():
    """Invalid URL (no scheme but looks like a path) raises ValueError with clear message."""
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
        timeout=10,
    )

    assert result.returncode == 0
    assert result.stderr.strip() == ""

    # stdout must be valid JSON and nothing else
    report = json.loads(result.stdout)
    assert isinstance(report, dict)
    assert report["site"] == "https://example.com"
    assert "summary" in report
    assert "findings" in report


def test_cli_failure_invalid_url_subprocess():
    """CLI failure path: invalid URL returns exit 1, empty stdout, error on stderr."""
    result = subprocess.run(
        [sys.executable, RUN_AUDIT_SCRIPT, "not-a-valid-url://xyz"],
        capture_output=True,
        text=True,
        timeout=10,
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
    )

    assert result.returncode == 1
    assert result.stdout.strip() == ""
    assert len(result.stderr.strip()) > 0
    assert "url" in result.stderr.lower() or "usage" in result.stderr.lower()
