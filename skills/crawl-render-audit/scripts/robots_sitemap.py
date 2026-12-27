"""Robots.txt and sitemap audit script for crawl-render-audit skill."""

import gzip
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

from shared.http_client import HttpClient

AI_SEARCH_CRAWLERS: tuple[str, ...] = (
    "OAI-SearchBot",
    "ChatGPT-User",
    "Claude-SearchBot",
    "Claude-User",
    "PerplexityBot",
    "GrokBot",
    "Googlebot",
    "Applebot",
)

AI_TRAINING_TOKENS: tuple[str, ...] = (
    "GPTBot",
    "ClaudeBot",
    "Google-Extended",
    "Applebot-Extended",
    "CCBot",
    "Bytespider",
    "Meta-ExternalAgent",
    "Amazonbot",
)


@dataclass
class AiCrawlerAccess:
    """Per-crawler robots.txt allow/block summary for major AI search & training agents."""

    search_bots_allowed: List[str] = field(default_factory=list)
    search_bots_blocked: List[str] = field(default_factory=list)
    training_tokens_allowed: List[str] = field(default_factory=list)
    training_tokens_blocked: List[str] = field(default_factory=list)


@dataclass
class LlmsTxtResult:
    """Discovery result for optional /llms.txt GEO guidance file."""

    checked: bool
    present: bool
    url: Optional[str] = None
    has_markdown_links: bool = False
    byte_length: int = 0
    reason: Optional[str] = None


@dataclass
class SitemapResult:
    robots_txt_present: bool
    robots_txt_url: Optional[str]
    sitemap_urls_declared: List[str] = field(default_factory=list)
    discovered_page_urls: List[str] = field(default_factory=list)
    status: str = "ok"  # "ok" | "partial" | "failed"
    reason: Optional[str] = None
    ai_crawler_access: Optional[AiCrawlerAccess] = None
    llms_txt: Optional[LlmsTxtResult] = None


def parse_robots_sitemaps(robots_text: str) -> List[str]:
    """Extracts declared Sitemap: directive URLs from robots.txt text."""
    sitemaps: List[str] = []
    if not robots_text:
        return sitemaps
    for line in robots_text.splitlines():
        line_clean = line.strip()
        if line_clean.lower().startswith("sitemap:"):
            parts = line_clean.split(":", 1)
            if len(parts) == 2:
                sm_url = parts[1].strip()
                if sm_url and sm_url not in sitemaps:
                    sitemaps.append(sm_url)
    return sitemaps


def analyze_ai_crawler_access(robots_text: str, domain: str) -> AiCrawlerAccess:
    """Evaluates robots.txt rules for major AI search/citation bots and training tokens."""
    rp = RobotFileParser()
    rp.parse(robots_text.splitlines() if robots_text else [])
    clean_domain = domain.strip().removeprefix("https://").removeprefix("http://").rstrip("/")
    probe_url = f"https://{clean_domain}/"

    search_allowed: List[str] = []
    search_blocked: List[str] = []
    for bot in AI_SEARCH_CRAWLERS:
        if rp.can_fetch(bot, probe_url):
            search_allowed.append(bot)
        else:
            search_blocked.append(bot)

    training_allowed: List[str] = []
    training_blocked: List[str] = []
    for token in AI_TRAINING_TOKENS:
        if rp.can_fetch(token, probe_url):
            training_allowed.append(token)
        else:
            training_blocked.append(token)

    return AiCrawlerAccess(
        search_bots_allowed=search_allowed,
        search_bots_blocked=search_blocked,
        training_tokens_allowed=training_allowed,
        training_tokens_blocked=training_blocked,
    )


def _tag_name(tag: str) -> str:
    """Extract local XML tag name, stripping any XML namespace."""
    return tag.split("}")[-1] if "}" in tag else tag


def _maybe_decompress_sitemap(raw_text: str) -> str:
    """Best-effort decompression if gzipped sitemap bytes were decoded as text."""
    if not raw_text:
        return ""
    # Check gzip magic bytes decoded via latin-1 (requests default for binary without charset)
    if raw_text.startswith("\x1f\x8b"):
        try:
            return gzip.decompress(raw_text.encode("latin-1")).decode("utf-8", errors="replace")
        except Exception:
            return raw_text
    return raw_text


def _same_site_host(candidate_url: str, domain: str) -> bool:
    """Returns True if candidate_url belongs to the same domain (allowing www. equivalence)."""
    cand_host = urlparse(candidate_url).netloc.lower()
    if not cand_host:
        return False
    base = domain.lower()
    if base.startswith("www."):
        base = base[4:]
    if cand_host.startswith("www."):
        cand_host = cand_host[4:]
    return cand_host == base


def _parse_sitemap_xml(xml_content: str) -> Tuple[List[str], List[str]]:
    """Parses sitemap XML content (including gzipped payloads decoded as latin-1).

    Returns tuple of (page_urls, sub_sitemap_urls). Never raises on XML parse errors.
    """
    page_urls: List[str] = []
    sub_sitemap_urls: List[str] = []

    if not xml_content or not isinstance(xml_content, str):
        return page_urls, sub_sitemap_urls

    xml_content = _maybe_decompress_sitemap(xml_content)

    try:
        root = ET.fromstring(xml_content)
    except Exception:
        return page_urls, sub_sitemap_urls

    root_tag = _tag_name(root.tag).lower()

    if root_tag == "sitemapindex":
        # Sitemap index XML
        for child in root:
            if _tag_name(child.tag).lower() == "sitemap":
                for loc in child:
                    if _tag_name(loc.tag).lower() == "loc" and loc.text:
                        sub_sitemap_urls.append(loc.text.strip())
    else:
        # Urlset or direct url list
        for child in root:
            if _tag_name(child.tag).lower() == "url":
                for loc in child:
                    if _tag_name(loc.tag).lower() == "loc" and loc.text:
                        page_urls.append(loc.text.strip())

    # Fallback: if no <url> or <sitemap> wrapper matched, find all <loc> elements
    if not page_urls and not sub_sitemap_urls:
        for elem in root.iter():
            if _tag_name(elem.tag).lower() == "loc" and elem.text:
                url_text = elem.text.strip()
                if root_tag == "sitemapindex":
                    sub_sitemap_urls.append(url_text)
                else:
                    page_urls.append(url_text)

    return page_urls, sub_sitemap_urls


MAX_TOP_LEVEL_SITEMAPS: int = 3
MAX_SUB_SITEMAPS: int = 3


def _has_budget_above(client: HttpClient, reserve: int) -> bool:
    """Returns True if client reports enough remaining budget above reserve (or unknown in mocks)."""
    if reserve <= 0:
        return True
    try:
        rem = client.requests_remaining()
    except Exception:  # noqa: BLE001
        return True
    if not isinstance(rem, int):
        return True
    return rem > reserve


def _check_llms_txt(domain: str, client: HttpClient, reserve_requests: int) -> LlmsTxtResult:
    """Checks for optional /llms.txt without exceeding reserve budget or claiming missing on WAF errors."""
    llms_url = f"https://{domain}/llms.txt"
    if not _has_budget_above(client, reserve_requests):
        return LlmsTxtResult(
            checked=False,
            present=False,
            url=llms_url,
            reason="skipped to preserve crawl budget",
        )
    try:
        res = client.fetch(llms_url)
    except Exception as exc:  # noqa: BLE001
        return LlmsTxtResult(checked=False, present=False, url=llms_url, reason=str(exc))

    if res.status == "ok" and res.text:
        text = res.text.strip()
        if not text:
            return LlmsTxtResult(checked=True, present=False, url=llms_url, byte_length=0, reason="empty file")
        # Ignore soft-404 HTML pages returned with HTTP 200
        if text.lower().startswith(("<!doctype html", "<html")):
            return LlmsTxtResult(
                checked=True,
                present=False,
                url=llms_url,
                byte_length=len(text.encode("utf-8")),
                reason="HTML page returned instead of plain-text llms.txt",
            )
        has_links = bool(re.search(r"\[[^\]]+\]\(https?://[^)]+\)", text))
        return LlmsTxtResult(
            checked=True,
            present=True,
            url=llms_url,
            has_markdown_links=has_links,
            byte_length=len(text.encode("utf-8")),
        )
    if res.status == "error" and res.status_code in (404, 410):
        return LlmsTxtResult(checked=True, present=False, url=llms_url)
    return LlmsTxtResult(
        checked=False,
        present=False,
        url=llms_url,
        reason=res.reason or f"status={res.status}",
    )


def audit_robots_and_sitemap(
    domain: str,
    client: HttpClient,
    *,
    max_top_level_sitemaps: int = MAX_TOP_LEVEL_SITEMAPS,
    max_sub_sitemaps: int = MAX_SUB_SITEMAPS,
    reserve_requests: int = 0,
) -> SitemapResult:
    """Audits robots.txt and sitemaps for domain using shared HttpClient.

    Never raises exceptions out of the function; returns a SitemapResult with
    status='partial' if errors occur.
    """
    try:
        # Clean domain input
        domain = domain.strip()
        if domain.startswith("https://"):
            domain = domain[8:]
        elif domain.startswith("http://"):
            domain = domain[7:]
        domain = domain.rstrip("/")

        robots_url = f"https://{domain}/robots.txt"
        robots_res = client.fetch(robots_url)

        robots_txt_present = False
        robots_txt_url: Optional[str] = None
        sitemap_urls_declared: List[str] = []
        discovered_page_urls: List[str] = []
        status = "ok"
        reason: Optional[str] = None

        ai_crawler_access: Optional[AiCrawlerAccess] = None

        if robots_res.status == "ok":
            robots_txt_present = True
            robots_txt_url = robots_url

            if robots_res.text:
                sitemap_urls_declared = parse_robots_sitemaps(robots_res.text)
                ai_crawler_access = analyze_ai_crawler_access(robots_res.text, domain)

        elif robots_res.status == "error" and robots_res.status_code in (404, 410):
            robots_txt_present = False
            robots_txt_url = None
        else:
            # Blocked, budget_exhausted, skipped_robots, or non-404/410 error
            robots_txt_present = False
            robots_txt_url = robots_url
            status = "partial"
            reason = f"robots.txt check unfulfilled: status='{robots_res.status}', reason='{robots_res.reason}'"

        # Determine target sitemaps to harvest
        target_sitemaps: List[str] = []
        if sitemap_urls_declared:
            target_sitemaps = list(sitemap_urls_declared)
        elif status == "ok":
            # Fallback to conventional sitemap.xml
            target_sitemaps = [f"https://{domain}/sitemap.xml"]

        # Harvest URLs from target sitemaps (bounded top-level & depth-1 index recursion)
        max_urls = 200
        seen_pages: set[str] = set()
        sub_sitemaps_fetched = 0
        for sm_url in target_sitemaps[:max_top_level_sitemaps]:
            if len(discovered_page_urls) >= max_urls or not _has_budget_above(client, reserve_requests):
                break

            sm_res = client.fetch(sm_url)
            if sm_res.status == "ok" and sm_res.text:
                pages, sub_sitemaps = _parse_sitemap_xml(sm_res.text)

                for page in pages:
                    if len(discovered_page_urls) >= max_urls:
                        break
                    if page not in seen_pages and _same_site_host(page, domain):
                        seen_pages.add(page)
                        discovered_page_urls.append(page)

                # 1 level of index recursion (Depth 1), strictly capped
                if sub_sitemaps and len(discovered_page_urls) < max_urls:
                    for sub_url in sub_sitemaps:
                        if (
                            len(discovered_page_urls) >= max_urls
                            or sub_sitemaps_fetched >= max_sub_sitemaps
                            or not _has_budget_above(client, reserve_requests)
                        ):
                            break
                        sub_sitemaps_fetched += 1
                        sub_res = client.fetch(sub_url)
                        if sub_res.status == "ok" and sub_res.text:
                            sub_pages, _ = _parse_sitemap_xml(sub_res.text)
                            for page in sub_pages:
                                if len(discovered_page_urls) >= max_urls:
                                    break
                                if page not in seen_pages and _same_site_host(page, domain):
                                    seen_pages.add(page)
                                    discovered_page_urls.append(page)

        llms_txt_result: Optional[LlmsTxtResult] = None
        if status == "ok":
            llms_txt_result = _check_llms_txt(domain, client, reserve_requests)

        return SitemapResult(
            robots_txt_present=robots_txt_present,
            robots_txt_url=robots_txt_url,
            sitemap_urls_declared=sitemap_urls_declared,
            discovered_page_urls=discovered_page_urls[:max_urls],
            status=status,
            reason=reason,
            ai_crawler_access=ai_crawler_access,
            llms_txt=llms_txt_result,
        )

    except Exception as e:
        return SitemapResult(
            robots_txt_present=False,
            robots_txt_url=None,
            status="partial",
            reason=f"Unexpected error during audit: {str(e)}",
        )


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        c = HttpClient()
        res = audit_robots_and_sitemap(sys.argv[1], c)
        print(res)
