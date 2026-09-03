"""Orientation signals audit script implementing deep-page orientation checks per SSOT §6.4."""

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import extruct  # type: ignore[import-untyped]
from bs4 import BeautifulSoup

from shared.page_classifier import (  # type: ignore[import-untyped, import-not-found]
    PRICE_REGEX,
    ClassificationResult,
)

APPLICABLE_BREADCRUMB_PAGE_TYPES: tuple[str, ...] = ("product", "article", "category")
APPLICABLE_HEADING_PAGE_TYPES: tuple[str, ...] = ("product", "article")
APPLICABLE_KEY_FACTS_PAGE_TYPES: tuple[str, ...] = ("product",)

MIN_HEADING_WORD_LEN: int = 4  # length > 3 characters (4 or more)
BREADCRUMB_SEPARATORS_REGEX = re.compile(r"\b\w+[\s\xa0]*[>/»][\s\xa0]*\w+", re.IGNORECASE)


@dataclass
class OrientationSignals:
    """Structurally extracted orientation signals for a page."""

    page_url: str
    page_type: str
    has_breadcrumbs: bool
    breadcrumb_source: str | None  # "schema" | "visible_text" | None
    has_onpage_search: bool
    heading_matches_intent: bool | None  # None if not assessable
    key_facts_visible_without_interaction: bool | None  # None if not a product page
    status: str = "ok"
    reason: str | None = None


def _check_schema_breadcrumbs(extracted: dict[str, Any]) -> bool:
    """Recursively checks if any extracted structured data block contains BreadcrumbList schema."""
    if not extracted or not isinstance(extracted, dict):
        return False

    for syntax_blocks in extracted.values():
        if isinstance(syntax_blocks, list):
            for block in syntax_blocks:
                if isinstance(block, dict):
                    stype = block.get("@type") or block.get("type") or ""
                    if isinstance(stype, list):
                        stype = stype[0] if stype else ""
                    if isinstance(stype, str) and stype.lower() == "breadcrumblist":
                        return True
    return False


def _check_breadcrumbs(html: str, url: str, page_type: str) -> tuple[bool, str | None]:
    """Checks for breadcrumb markup via schema-first detection or visible-text fallback."""
    if page_type not in APPLICABLE_BREADCRUMB_PAGE_TYPES:
        return False, None

    # 1. Schema-based detection (stronger evidence)
    try:
        extracted = extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"])
        if _check_schema_breadcrumbs(extracted):
            return True, "schema"
    except Exception:  # noqa: BLE001, S110
        pass

    # 2. Visible text pattern fallback
    try:
        soup = BeautifulSoup(html, "lxml")
        elements = soup.find_all(["nav", "div", "section", "p", "ol", "ul"])
        for elem in elements:
            class_attr = str(elem.get("class") or "").lower()
            tag_name = (elem.name or "").lower()
            if tag_name == "nav" or "breadcrumb" in class_attr:
                elem_text = elem.get_text()
                if BREADCRUMB_SEPARATORS_REGEX.search(elem_text):
                    return True, "visible_text"
    except Exception:  # noqa: BLE001, S110
        pass

    return False, None


def _check_onpage_search(soup: BeautifulSoup) -> bool:
    """Checks for on-page search box presence (single-signal check)."""
    # 1. Direct <input type="search"> or form with input search
    if soup.find("input", attrs={"type": re.compile(r"^search$", re.IGNORECASE)}):
        return True

    # 2. Any input with name/id/placeholder containing 'search'
    search_attr_regex = re.compile(r"search", re.IGNORECASE)
    for inp in soup.find_all("input"):
        name_val = str(inp.get("name") or "")
        id_val = str(inp.get("id") or "")
        ph_val = str(inp.get("placeholder") or "")
        if search_attr_regex.search(name_val) or search_attr_regex.search(id_val) or search_attr_regex.search(ph_val):
            return True

    return False


GENERIC_OVERLAP_STOPWORDS: frozenset[str] = frozenset({
    "best",
    "shop",
    "shops",
    "store",
    "stores",
    "sale",
    "sales",
    "home",
    "page",
    "pages",
    "item",
    "items",
    "product",
    "products",
    "buy",
    "new",
    "top",
    "our",
    "the",
    "and",
    "for",
    "with",
})


def _check_heading_clarity(soup: BeautifulSoup, url: str, page_type: str) -> bool | None:
    """Assesses H1 heading clarity against URL final path segment for product/article pages."""
    if page_type not in APPLICABLE_HEADING_PAGE_TYPES:
        return None

    h1_elem = soup.find("h1")
    if not h1_elem or not h1_elem.text or not h1_elem.text.strip():
        return False

    parsed_url = urlparse(url)
    url_slug = (parsed_url.path or "/").rstrip("/").split("/")[-1]
    if not url_slug:
        return False

    url_words = {
        w.lower() for w in re.split(r"[^a-zA-Z0-9]+", url_slug) if len(w) >= MIN_HEADING_WORD_LEN
    }
    h1_words = {
        w.lower() for w in re.split(r"[^a-zA-Z0-9]+", h1_elem.text) if len(w) >= MIN_HEADING_WORD_LEN
    }

    if not url_words:
        return False

    overlap = url_words & h1_words
    meaningful_overlap = overlap - GENERIC_OVERLAP_STOPWORDS
    return bool(meaningful_overlap)


def _check_key_fact_visibility(html_text: str, page_type: str) -> bool | None:
    """Checks whether key facts (price pattern) are visible on product pages without interaction."""
    if page_type not in APPLICABLE_KEY_FACTS_PAGE_TYPES:
        return None

    return bool(PRICE_REGEX.search(html_text))


def audit_orientation_signals(
    url: str,
    html: str,
    classification: ClassificationResult,
) -> OrientationSignals:
    """Audits orientation signals (breadcrumbs, search box, H1 clarity, price visibility) for a page per SSOT §6.4."""
    page_type = (classification.page_type or "unknown").lower()

    if not html or not isinstance(html, str) or not html.strip():
        return OrientationSignals(
            page_url=url,
            page_type=classification.page_type,
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=False,
            heading_matches_intent=None,
            key_facts_visible_without_interaction=None,
            status="partial",
            reason="Empty or invalid HTML string provided",
        )

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception as exc:  # noqa: BLE001
        return OrientationSignals(
            page_url=url,
            page_type=classification.page_type,
            has_breadcrumbs=False,
            breadcrumb_source=None,
            has_onpage_search=False,
            heading_matches_intent=None,
            key_facts_visible_without_interaction=None,
            status="partial",
            reason=f"Failed to parse HTML: {exc}",
        )

    has_breadcrumbs, breadcrumb_source = _check_breadcrumbs(html, url, page_type)
    has_onpage_search = _check_onpage_search(soup)
    heading_matches_intent = _check_heading_clarity(soup, url, page_type)
    key_facts_visible = _check_key_fact_visibility(html, page_type)

    return OrientationSignals(
        page_url=url,
        page_type=classification.page_type,
        has_breadcrumbs=has_breadcrumbs,
        breadcrumb_source=breadcrumb_source,
        has_onpage_search=has_onpage_search,
        heading_matches_intent=heading_matches_intent,
        key_facts_visible_without_interaction=key_facts_visible,
        status="ok",
        reason=None,
    )
