"""Tests for skills/crawl-render-audit/scripts/robots_sitemap.py."""

from pathlib import Path
import sys
from unittest.mock import MagicMock
import pytest

# Add skill scripts directory to sys.path to handle hyphenated folder names
SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from robots_sitemap import SitemapResult, audit_robots_and_sitemap
from shared.http_client import FetchResult, HttpClient


def test_site_with_declared_sitemap_and_harvested_urls():
    client = HttpClient()
    robots_txt = "User-agent: *\nSitemap: https://example-shop.test/sitemap.xml"
    sitemap_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://example-shop.test/products/widget</loc></url>
        <url><loc>https://example-shop.test/about</loc></url>
    </urlset>"""

    def mock_fetch(url):
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text=robots_txt)
        if url.endswith("/sitemap.xml"):
            return FetchResult(status="ok", url=url, status_code=200, text=sitemap_xml)
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch = MagicMock(side_effect=mock_fetch)
    res = audit_robots_and_sitemap("example-shop.test", client)

    assert res.robots_txt_present is True
    assert res.robots_txt_url == "https://example-shop.test/robots.txt"
    assert res.sitemap_urls_declared == ["https://example-shop.test/sitemap.xml"]
    assert res.discovered_page_urls == [
        "https://example-shop.test/products/widget",
        "https://example-shop.test/about",
    ]
    assert res.status == "ok"


def test_site_no_robots_txt_404_fallback():
    client = HttpClient()

    def mock_fetch(url):
        if url.endswith("/robots.txt"):
            return FetchResult(status="error", url=url, status_code=404, reason="HTTP 404")
        if url.endswith("/sitemap.xml"):
            xml = """<?xml version="1.0" encoding="UTF-8"?>
            <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
                <url><loc>https://norobots-site.org/page1</loc></url>
                <url><loc>https://norobots-site.org/page2</loc></url>
            </urlset>"""
            return FetchResult(status="ok", url=url, status_code=200, text=xml)
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch = MagicMock(side_effect=mock_fetch)
    res = audit_robots_and_sitemap("norobots-site.org", client)

    assert res.robots_txt_present is False
    assert res.robots_txt_url is None
    assert res.sitemap_urls_declared == []
    assert res.status == "ok"
    assert res.discovered_page_urls == ["https://norobots-site.org/page1", "https://norobots-site.org/page2"]


def test_sitemap_index_recursion_depth_cap():
    client = HttpClient()

    robots_txt = "User-agent: *\nSitemap: https://domain.com/index.xml"
    index_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <sitemap><loc>https://domain.com/sub1.xml</loc></sitemap>
        <sitemap><loc>https://domain.com/sub2.xml</loc></sitemap>
    </sitemapindex>"""

    sub1_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://domain.com/p1</loc></url>
        <url><loc>https://domain.com/p2</loc></url>
    </urlset>"""

    # sub2_xml is a nested index attempting depth 2 recursion
    sub2_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <sitemap><loc>https://domain.com/deep_sub.xml</loc></sitemap>
    </sitemapindex>"""

    deep_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url><loc>https://domain.com/deep_page</loc></url>
    </urlset>"""

    fetched_urls = []

    def mock_fetch(url):
        fetched_urls.append(url)
        if url == "https://domain.com/robots.txt":
            return FetchResult(status="ok", url=url, status_code=200, text=robots_txt)
        if url == "https://domain.com/index.xml":
            return FetchResult(status="ok", url=url, status_code=200, text=index_xml)
        if url == "https://domain.com/sub1.xml":
            return FetchResult(status="ok", url=url, status_code=200, text=sub1_xml)
        if url == "https://domain.com/sub2.xml":
            return FetchResult(status="ok", url=url, status_code=200, text=sub2_xml)
        if url == "https://domain.com/deep_sub.xml":
            return FetchResult(status="ok", url=url, status_code=200, text=deep_xml)
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch = MagicMock(side_effect=mock_fetch)
    res = audit_robots_and_sitemap("domain.com", client)

    assert res.robots_txt_present is True
    assert res.sitemap_urls_declared == ["https://domain.com/index.xml"]
    assert "https://domain.com/p1" in res.discovered_page_urls
    assert "https://domain.com/p2" in res.discovered_page_urls
    # Verify depth 2 sitemap was NOT fetched
    assert "https://domain.com/deep_sub.xml" not in fetched_urls
    assert "https://domain.com/deep_page" not in res.discovered_page_urls


def test_malformed_sitemap_xml_handled():
    client = HttpClient()
    robots_txt = "User-agent: *\nSitemap: https://domain.com/bad.xml"

    def mock_fetch(url):
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text=robots_txt)
        if url.endswith("/bad.xml"):
            return FetchResult(status="ok", url=url, status_code=200, text="<html><unclosed_tag>")
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch = MagicMock(side_effect=mock_fetch)
    res = audit_robots_and_sitemap("domain.com", client)

    assert res.robots_txt_present is True
    assert res.status == "ok"
    assert res.discovered_page_urls == []


def test_robots_txt_budget_exhausted_degrades_to_partial():
    client = HttpClient(request_budget=0)
    res = audit_robots_and_sitemap("domain.com", client)

    assert isinstance(res, SitemapResult)
    assert res.status == "partial"
    assert res.reason is not None and len(res.reason.strip()) > 0
    assert res.robots_txt_present is False


def test_url_cap_enforced():
    client = HttpClient()
    robots_txt = "User-agent: *\nSitemap: https://domain.com/large.xml"

    # Generate sitemap XML with 250 URLs
    loc_nodes = "\n".join([f"<url><loc>https://domain.com/item-{i}</loc></url>" for i in range(250)])
    large_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    {loc_nodes}
    </urlset>"""

    def mock_fetch(url):
        if url.endswith("/robots.txt"):
            return FetchResult(status="ok", url=url, status_code=200, text=robots_txt)
        if url.endswith("/large.xml"):
            return FetchResult(status="ok", url=url, status_code=200, text=large_xml)
        return FetchResult(status="error", url=url, status_code=404)

    client.fetch = MagicMock(side_effect=mock_fetch)
    res = audit_robots_and_sitemap("domain.com", client)

    assert res.status == "ok"
    assert len(res.discovered_page_urls) == 200
    assert res.discovered_page_urls[0] == "https://domain.com/item-0"
    assert res.discovered_page_urls[-1] == "https://domain.com/item-199"
