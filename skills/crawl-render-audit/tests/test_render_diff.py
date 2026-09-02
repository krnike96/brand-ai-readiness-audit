"""Tests for skills/crawl-render-audit/scripts/render_diff.py."""

from pathlib import Path
import subprocess
import sys
from unittest.mock import MagicMock
import pytest

# Add skill scripts directory to sys.path to handle hyphenated folder names
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_diff import RenderDiffResult, audit_render_gap
from shared.http_client import FetchResult, HttpClient
from shared.render_capability import RenderCapability

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def read_fixture(filename: str) -> str:
    return (FIXTURES_DIR / filename).read_text(encoding="utf-8")


def test_static_heuristic_path_fixtures(monkeypatch):
    monkeypatch.setattr(
        "render_diff.probe_render_capability",
        lambda: RenderCapability(available=False, reason="No browser"),
    )
    client = HttpClient()

    # 1. sparse_with_bundle.html -> gap detected
    html1 = read_fixture("sparse_with_bundle.html")
    res1 = audit_render_gap("https://example.com/app", client, html=html1)
    assert isinstance(res1, RenderDiffResult)
    assert res1.method == "static_heuristic"
    assert res1.confidence == "low"
    assert res1.status == "ok"
    assert res1.render_gap_detected is True

    # 2. sparse_no_bundle.html -> no gap (sparsity alone is not enough)
    html2 = read_fixture("sparse_no_bundle.html")
    res2 = audit_render_gap("https://example.com/simple", client, html=html2)
    assert res2.method == "static_heuristic"
    assert res2.confidence == "low"
    assert res2.status == "ok"
    assert res2.render_gap_detected is False

    # 3. normal_page_with_scripts.html -> no gap (content-rich page with scripts)
    html3 = read_fixture("normal_page_with_scripts.html")
    res3 = audit_render_gap("https://example.com/article", client, html=html3)
    assert res3.method == "static_heuristic"
    assert res3.confidence == "low"
    assert res3.status == "ok"
    assert res3.render_gap_detected is False


def test_real_render_path_gap_detected(monkeypatch):
    monkeypatch.setattr(
        "render_diff.probe_render_capability",
        lambda: RenderCapability(available=True, binary_path="/fake/bin/chromium", binary_name="chromium"),
    )

    rendered_dom = "<html><body>" + "Full rendered product details with features and pricing info. " * 30 + "</body></html>"

    def mock_subprocess_run(cmd, **kwargs):
        proc = MagicMock()
        proc.returncode = 0
        proc.stdout = rendered_dom
        return proc

    monkeypatch.setattr("subprocess.run", mock_subprocess_run)

    client = HttpClient()
    sparse_static = "<html><body><div id='app'>Loading...</div></body></html>"

    res = audit_render_gap("https://example.com/product", client, html=sparse_static)
    assert isinstance(res, RenderDiffResult)
    assert res.method == "real_render"
    assert res.confidence == "high"
    assert res.status == "ok"
    assert res.render_gap_detected is True
    assert res.rendered_text_length is not None and res.rendered_text_length >= 3 * res.static_text_length


def test_real_render_path_no_gap(monkeypatch):
    monkeypatch.setattr(
        "render_diff.probe_render_capability",
        lambda: RenderCapability(available=True, binary_path="/fake/bin/chromium", binary_name="chromium"),
    )

    static_html = "<html><body><h1>SSR Product</h1><p>" + "Static product description text content. " * 20 + "</p></body></html>"
    rendered_dom = static_html

    def mock_subprocess_run(cmd, **kwargs):
        proc = MagicMock()
        proc.returncode = 0
        proc.stdout = rendered_dom
        return proc

    monkeypatch.setattr("subprocess.run", mock_subprocess_run)

    client = HttpClient()
    res = audit_render_gap("https://example.com/ssr-product", client, html=static_html)

    assert res.method == "real_render"
    assert res.confidence == "high"
    assert res.status == "ok"
    assert res.render_gap_detected is False


def test_real_render_invocation_failure_degrades_to_heuristic(monkeypatch):
    monkeypatch.setattr(
        "render_diff.probe_render_capability",
        lambda: RenderCapability(available=True, binary_path="/fake/bin/chromium", binary_name="chromium"),
    )

    def mock_subprocess_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=["chromium"], timeout=10)

    monkeypatch.setattr("subprocess.run", mock_subprocess_timeout)

    client = HttpClient()
    sparse_bundle_html = read_fixture("sparse_with_bundle.html")

    res = audit_render_gap("https://example.com/slow-page", client, html=sparse_bundle_html)

    assert res.method == "static_heuristic"
    assert res.confidence == "low"
    assert res.status == "ok"
    assert res.rendered_text_length is None
    assert res.render_gap_detected is True


def test_initial_page_fetch_fails_entirely():
    client = HttpClient()
    client.fetch = MagicMock(return_value=FetchResult(status="error", url="https://example.com/500", status_code=500, reason="HTTP 500 Internal Error"))

    res = audit_render_gap("https://example.com/500", client, html=None)

    assert isinstance(res, RenderDiffResult)
    assert res.status == "failed"
    assert res.method == "none"
    assert res.reason is not None and "Initial page fetch failed" in res.reason
    assert res.rendered_text_length is None
    assert res.render_gap_detected is False


def test_pre_fetched_html_honored():
    client = HttpClient()
    client.fetch = MagicMock()

    pre_fetched = "<html><body>Already fetched content</body></html>"
    res = audit_render_gap("https://example.com/pre-fetched", client, html=pre_fetched)

    assert client.fetch.called is False
    assert isinstance(res, RenderDiffResult)
