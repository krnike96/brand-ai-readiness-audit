"""Unit tests for mobile_perf_check.py script."""

import sys
from pathlib import Path
from unittest.mock import patch

# Add scripts directory to sys.path
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from mobile_perf_check import MobilePerfResult, audit_mobile_perf

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture(filename: str) -> str:
    """Helper to load static HTML text from fixtures directory."""
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_viewport_meta_present() -> None:
    """Viewport meta tag is detected and content string is accurately captured."""
    html = _load_fixture("page_with_viewport_meta.html")
    res = audit_mobile_perf("https://example.com/page1", html)

    assert res.status == "ok"
    assert res.has_viewport_meta is True
    assert res.viewport_content == "width=device-width, initial-scale=1"


def test_viewport_meta_absent() -> None:
    """Missing viewport meta tag results in has_viewport_meta=False and viewport_content=None."""
    html = _load_fixture("page_without_viewport_meta.html")
    res = audit_mobile_perf("https://example.com/page2", html)

    assert res.status == "ok"
    assert res.has_viewport_meta is False
    assert res.viewport_content is None


def test_page_weight_under_threshold() -> None:
    """Small HTML document under 500KB threshold has page_weight_flagged=False."""
    html = _load_fixture("page_with_viewport_meta.html")
    res = audit_mobile_perf("https://example.com/page1", html)

    assert res.status == "ok"
    assert res.page_weight_flagged is False
    assert 0 < res.page_weight_bytes < 500_000


def test_page_weight_over_threshold() -> None:
    """Large HTML document exceeding 500KB threshold has page_weight_flagged=True and exact byte count."""
    html_content = "<html><body>" + ("x" * 600_000) + "</body></html>"
    expected_bytes = len(html_content.encode("utf-8"))

    res = audit_mobile_perf("https://example.com/large", html_content)

    assert res.status == "ok"
    assert res.page_weight_flagged is True
    assert res.page_weight_bytes == expected_bytes


def test_empty_html_string() -> None:
    """Empty HTML string produces 0 byte length, has_viewport_meta=False, and status='ok'."""
    res = audit_mobile_perf("https://example.com/empty", "")

    assert res.status == "ok"
    assert res.page_weight_bytes == 0
    assert res.has_viewport_meta is False
    assert res.viewport_content is None
    assert res.page_weight_flagged is False


def test_malformed_html_parse_exception() -> None:
    """Parse failure degrades to status='partial' while still computing exact raw byte length."""
    html_content = "<html><body>test page</body></html>"
    expected_bytes = len(html_content.encode("utf-8"))

    with patch("mobile_perf_check.BeautifulSoup", side_effect=Exception("Unparseable HTML error")):
        res = audit_mobile_perf("https://example.com/error", html_content)

    assert isinstance(res, MobilePerfResult)
    assert res.status == "partial"
    assert "Unparseable HTML error" in (res.reason or "")
    assert res.page_weight_bytes == expected_bytes
