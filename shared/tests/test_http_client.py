"""Tests for shared/http_client.py."""

import time
from unittest.mock import MagicMock, patch

import pytest
import requests

from shared.http_client import HttpClient, is_waf_blocked


@pytest.mark.live
def test_basic_fetch_succeeds():
    client = HttpClient(timeout=8.0)
    result = client.fetch("https://example.com/")
    assert result.status == "ok"
    assert result.status_code == 200
    assert result.text is not None and len(result.text) > 0


@pytest.mark.live
def test_robots_txt_disallow_honored():
    client = HttpClient()
    budget_before = client.requests_remaining()
    
    t0 = time.time()
    result = client.fetch("https://www.google.com/search")
    duration = time.time() - t0

    assert result.status == "skipped_robots"
    assert result.reason is not None and "robots.txt" in result.reason
    # 1 budget slot consumed for robots.txt fetch, 0 for skipped page fetch
    assert client.requests_remaining() == budget_before - 1
    assert duration < 5.0


def test_timeout_behavior():
    client = HttpClient(timeout=1.0)

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            mock_resp = MagicMock()
            mock_resp.status_code = 404
            return mock_resp
        raise requests.exceptions.ConnectTimeout("connection timed out")

    with patch("requests.get", side_effect=mock_get):
        t0 = time.time()
        result = client.fetch("http://10.255.255.1/")
        elapsed = time.time() - t0

    assert result.status == "error"
    assert elapsed < 3.0


@pytest.mark.live
def test_rate_limiting_enforced():
    min_delay = 0.4
    client = HttpClient(min_delay_seconds=min_delay)

    t0 = time.time()
    res1 = client.fetch("https://example.com/")
    res2 = client.fetch("https://example.com/")
    elapsed = time.time() - t0

    assert res1.status == "ok"
    assert res2.status == "ok"
    assert elapsed >= min_delay


@pytest.mark.live
def test_request_budget_enforced():
    # Construct client with request_budget=2 (1 for robots.txt, 1 for page fetch)
    client = HttpClient(request_budget=2)
    assert client.requests_remaining() == 2

    res1 = client.fetch("https://example.com/")
    assert res1.status == "ok"
    assert client.requests_remaining() == 0

    res2 = client.fetch("https://example.com/")
    assert res2.status == "budget_exhausted"
    assert res2.reason == "Request budget exhausted"
    assert client.requests_remaining() == 0


def test_waf_detection_classifier():
    # 403 and 429 statuses
    assert is_waf_blocked(status_code=403) is True
    assert is_waf_blocked(status_code=429) is True

    # Header indicators
    assert is_waf_blocked(status_code=403, headers={"CF-RAY": "8a7b6c5d"}) is True
    assert is_waf_blocked(headers={"x-datadome": "protected"}) is True

    # Challenge markers in body for non-200 / 403
    assert is_waf_blocked(status_code=403, text="Attention Required!") is True

    # Genuine 200 OK challenge page (2+ markers concentrated near top of body)
    assert is_waf_blocked(status_code=200, text="Attention Required! Please wait while checking your browser...") is True
    assert is_waf_blocked(status_code=200, text="Just a moment... Complete the captcha below to proceed") is True

    # Legitimate 200 OK article mentioning "captcha" once deep in prose (Wikipedia regression test)
    legitimate_article = "<html><body>" + ("<p>Some text</p>" * 200) + "<p>Security software often uses a captcha to block spam.</p></body></html>"
    assert is_waf_blocked(status_code=200, text=legitimate_article) is False

    # Normal 200 response
    assert is_waf_blocked(status_code=200, text="<html><body><h1>Welcome</h1></body></html>") is False


@pytest.mark.live
def test_robots_txt_fetch_counts_against_budget():
    client = HttpClient(request_budget=1)
    assert client.requests_remaining() == 1

    # First fetch on never-before-seen domain consumes the 1 budget slot for robots.txt fetch
    res = client.fetch("https://example.com/")

    # Page fetch cannot proceed because budget was exhausted on robots.txt fetch
    assert res.status == "budget_exhausted"
    assert res.reason == "Request budget exhausted"
    assert client.requests_remaining() == 0


def test_robots_txt_unreachable_fails_closed():
    client = HttpClient()
    orig_get = requests.get

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            raise requests.exceptions.Timeout("robots.txt timeout")
        return orig_get(url, **kwargs)

    with patch("requests.get", side_effect=mock_get):
        res = client.fetch("https://example.com/somepage")

    assert res.status == "skipped_robots"
    assert "robots.txt unreachable" in res.reason
    assert "fail-safe" in res.reason


def test_robots_txt_genuine_404_is_permissive():
    client = HttpClient()

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            mock_resp = MagicMock()
            mock_resp.status_code = 404
            mock_resp.text = "Not Found"
            mock_resp.headers = {}
            return mock_resp
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "<html><body>Clean Page</body></html>"
        mock_resp.headers = {}
        return mock_resp

    with patch("requests.get", side_effect=mock_get):
        res = client.fetch("https://some-site-without-robots.org/page")

    assert res.status == "ok"
    assert res.status_code == 200
    assert res.text == "<html><body>Clean Page</body></html>"


def test_robots_txt_403_fails_closed():
    client = HttpClient()

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            mock_resp = MagicMock()
            mock_resp.status_code = 403
            mock_resp.text = "Forbidden"
            mock_resp.headers = {}
            return mock_resp
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "<html><body>Page</body></html>"
        mock_resp.headers = {}
        return mock_resp

    with patch("requests.get", side_effect=mock_get):
        res = client.fetch("https://forbidden-robots-site.org/page")

    assert res.status == "skipped_robots"
    assert "robots.txt unreachable" in res.reason
    assert "fail-safe" in res.reason


def test_robots_txt_429_fails_closed():
    client = HttpClient()

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            mock_resp = MagicMock()
            mock_resp.status_code = 429
            mock_resp.text = "Too Many Requests"
            mock_resp.headers = {}
            return mock_resp
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "<html><body>Page</body></html>"
        mock_resp.headers = {}
        return mock_resp

    with patch("requests.get", side_effect=mock_get):
        res = client.fetch("https://ratelimited-robots-site.org/page")

    assert res.status == "skipped_robots"
    assert "robots.txt unreachable" in res.reason
    assert "fail-safe" in res.reason


def test_robots_txt_410_is_permissive():
    client = HttpClient()

    def mock_get(url, **kwargs):
        if url.endswith("/robots.txt"):
            mock_resp = MagicMock()
            mock_resp.status_code = 410
            mock_resp.text = "Gone"
            mock_resp.headers = {}
            return mock_resp
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = "<html><body>Permissive Page</body></html>"
        mock_resp.headers = {}
        return mock_resp

    with patch("requests.get", side_effect=mock_get):
        res = client.fetch("https://gone-robots-site.org/page")

    assert res.status == "ok"
    assert res.status_code == 200
    assert res.text == "<html><body>Permissive Page</body></html>"


def test_waf_detection_200_ok_legitimate_article_with_captcha_outside_head():
    padding = "<html><body><article>" + ("<p>This is standard prose content in a long article.</p>\n" * 60)
    assert len(padding) > 2000
    legitimate_body = padding + "<p>Security tools often utilize a captcha mechanism to limit automated spam.</p></article></body></html>"
    assert is_waf_blocked(status_code=200, text=legitimate_body) is False


def test_waf_detection_200_ok_genuine_challenge_page_with_multiple_markers():
    challenge_body = (
        "<html><head><title>Just a moment...</title></head>"
        "<body><h1>Checking your browser before accessing the site.</h1>"
        "<p>Please wait while we verify you are a human.</p></body></html>"
    )
    assert len(challenge_body) < 500
    assert is_waf_blocked(status_code=200, text=challenge_body) is True

