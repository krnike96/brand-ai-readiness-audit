"""Multi-signal page-type classifier module."""

from dataclasses import dataclass, field
import json
import re
from typing import Any, List, Literal
from urllib.parse import urlparse
from bs4 import BeautifulSoup

PageType = Literal["product", "article", "category", "home", "contact_policy", "unknown"]


@dataclass
class ClassificationResult:
    page_type: PageType
    confidence: Literal["high", "low"]
    signals_matched: List[str] = field(default_factory=list)


PRICE_REGEX = re.compile(
    r'(?:[$€£¥₹]|USD|EUR|GBP|CAD|AUD|INR)\s*\d+(?:\.\d{2})?|\d+(?:\.\d{2})?\s*(?:[$€£¥₹]|USD|EUR|GBP|CAD|AUD|INR)',
    re.IGNORECASE,
)

BUY_BUTTON_KEYWORDS = [
    "add to cart",
    "buy now",
    "add to bag",
    "add to basket",
    "order now",
]

LEGAL_KEYWORDS = ["hereby", "shall", "liability", "privacy policy", "terms of service"]

ARTICLE_SCHEMA_TYPES: frozenset[str] = frozenset({
    "article",
    "newsarticle",
    "blogposting",
    "techarticle",
    "scholarlyarticle",
    "opinionnewsarticle",
    "reportagenewsarticle",
    "report",
})


def _collect_entity_types(node: Any) -> set[str]:
    """Extracts normalized @type strings from a single top-level JSON-LD item."""
    if not isinstance(node, dict):
        return set()
    raw_type = node.get("@type")
    if isinstance(raw_type, str):
        return {raw_type.rsplit("/", 1)[-1].strip().lower()}
    if isinstance(raw_type, list):
        return {
            t.rsplit("/", 1)[-1].strip().lower()
            for t in raw_type
            if isinstance(t, str) and t.strip()
        }
    return set()


def _extract_top_level_jsonld_types(soup: BeautifulSoup) -> set[str]:
    """Parses JSON-LD scripts and returns only top-level (and @graph) @type names.

    Deliberately ignores nested sub-objects (such as NewsArticle.isPartOf carrying
    a subscription Product marker per Google's Reader Revenue Manager schema).
    """
    types: set[str] = set()
    for script in soup.find_all("script", attrs={"type": re.compile(r"ld\+json", re.I)}):
        stext = script.string or script.get_text() or ""
        if not stext.strip():
            continue
        try:
            data = json.loads(stext)
        except (ValueError, TypeError):
            continue

        blocks = data if isinstance(data, list) else [data]
        for block in blocks:
            if not isinstance(block, dict):
                continue
            graph = block.get("@graph")
            if isinstance(graph, list):
                for item in graph:
                    types.update(_collect_entity_types(item))
            else:
                types.update(_collect_entity_types(block))
    return types


def classify_page(html: str, url: str) -> ClassificationResult:
    """Classifies HTML content into a PageType using multi-signal scoring.

    Never raises on malformed HTML; returns ('unknown', 'low', []) on parse errors.
    """
    if not html or not isinstance(html, str) or not html.strip():
        return ClassificationResult(page_type="unknown", confidence="low", signals_matched=[])

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        return ClassificationResult(page_type="unknown", confidence="low", signals_matched=[])

    parsed_url = urlparse(url)
    url_path = (parsed_url.path or "/").lower()

    scores = {}
    signals_map = {}

    # --- 1. PRODUCT SIGNALS ---
    prod_signals = []
    text_content = soup.get_text()

    if PRICE_REGEX.search(text_content):
        prod_signals.append("product:price_pattern")

    text_lower = text_content.lower()
    for kw in BUY_BUTTON_KEYWORDS:
        if kw in text_lower:
            prod_signals.append("product:buy_button_text")
            break

    og_type = soup.find("meta", attrs={"property": re.compile(r"^og:type$", re.I)}) or soup.find("meta", attrs={"name": re.compile(r"^og:type$", re.I)})
    if og_type and og_type.get("content", "").lower() == "product":
        prod_signals.append("product:og_type")

    ld_types = _extract_top_level_jsonld_types(soup)
    if "product" in ld_types:
        prod_signals.append("product:json_ld_schema")

    if re.search(r'/(?:products?|p|item)/', url_path):
        prod_signals.append("product:url_path")

    scores["product"] = len(prod_signals)
    signals_map["product"] = prod_signals

    # --- 2. ARTICLE SIGNALS ---
    art_signals = []
    if soup.find("article"):
        art_signals.append("article:tag")

    if ld_types & ARTICLE_SCHEMA_TYPES:
        art_signals.append("article:json_ld_schema")

    if og_type and str(og_type.get("content") or "").lower() == "article":
        art_signals.append("article:og_type")

    has_time = bool(soup.find("time"))
    has_date_meta = bool(soup.find("meta", attrs={"name": re.compile(r"date|published|pubdate", re.I)})) or bool(soup.find("meta", attrs={"property": re.compile(r"article:published_time", re.I)}))
    if has_time or has_date_meta:
        art_signals.append("article:time_meta")

    has_byline_text = bool(re.search(r'\bby\s+[A-Z][a-z]+', text_content))
    has_author_rel = bool(soup.find("a", attrs={"rel": re.compile(r"author", re.I)}))
    if has_byline_text or has_author_rel:
        art_signals.append("article:byline")

    if re.search(r'/(?:blog|news|article|posts?)/\d{0,4}/?', url_path) or re.search(r'/\d{4}/\d{2}/', url_path):
        art_signals.append("article:url_path")

    scores["article"] = len(art_signals)
    signals_map["article"] = art_signals

    # --- 3. CATEGORY SIGNALS ---
    cat_signals = []
    # Repeated product cards check: 3+ elements with same class each containing a price
    class_elements = {}
    for el in soup.find_all(True, class_=True):
        classes = " ".join(el.get("class", []))
        if classes:
            class_elements.setdefault(classes, []).append(el)

    for cls, elements in class_elements.items():
        if len(elements) >= 3:
            priced_count = sum(1 for e in elements if PRICE_REGEX.search(e.get_text()))
            if priced_count >= 3:
                cat_signals.append("category:product_cards")
                break

    has_next_link = bool(soup.find("a", attrs={"rel": re.compile(r"next", re.I)})) or "next page" in text_lower or "?page=" in url.lower() or "&page=" in url.lower()
    if has_next_link:
        cat_signals.append("category:pagination")

    breadcrumb = soup.find(attrs={"class": re.compile(r"breadcrumb", re.I)}) or soup.find(attrs={"id": re.compile(r"breadcrumb", re.I)}) or soup.find(attrs={"aria-label": re.compile(r"breadcrumb", re.I)})
    if breadcrumb:
        cat_signals.append("category:breadcrumb")

    scores["category"] = len(cat_signals)
    signals_map["category"] = cat_signals

    # --- 4. HOME SIGNALS ---
    home_signals = []
    if url_path in ("/", "", "/index.html", "/index.php"):
        home_signals.append("home:url_path")

    navs = soup.find_all("nav")
    for nav in navs:
        links = nav.find_all("a")
        if len(links) >= 5:
            home_signals.append("home:multi_nav")
            break

    h1_tags = soup.find_all("h1")
    if len(h1_tags) == 0 or len(h1_tags) > 1 or (len(h1_tags) == 1 and not re.search(r'\b(?:buy|product|article)\b', h1_tags[0].get_text(), re.I)):
        home_signals.append("home:no_dominant_h1")

    scores["home"] = len(home_signals)
    signals_map["home"] = home_signals

    # --- 5. CONTACT / POLICY SIGNALS ---
    cp_signals = []
    if re.search(r'/(?:contact|privacy|terms|about|faq|legal|policy)', url_path):
        cp_signals.append("contact_policy:url_path")

    has_contact_form = False
    forms = soup.find_all("form")
    for form in forms:
        action = form.get("action", "").lower()
        inputs = form.find_all("input")
        if "mailto:" in action or len(inputs) <= 3:
            has_contact_form = True
            break

    has_legal_text = any(kw in text_lower for kw in LEGAL_KEYWORDS)
    if has_contact_form or has_legal_text:
        cp_signals.append("contact_policy:form_or_legal")

    scores["contact_policy"] = len(cp_signals)
    signals_map["contact_policy"] = cp_signals

    # --- TIE BREAKING & CONFIDENCE SELECTION ---
    # Storefront homepages (root path) often display many product cards with prices
    # and "Add to basket/cart" buttons. Unless explicit single-product signals are
    # present, do not misclassify the homepage as an individual product page.
    is_root_path = url_path in ("/", "", "/index.html", "/index.php")
    has_explicit_single_product = any(
        sig in prod_signals for sig in ("product:json_ld_schema", "product:og_type")
    )
    if is_root_path and not has_explicit_single_product and scores.get("home", 0) >= 1:
        scores["product"] = 0

    max_score = max(scores.values())
    if max_score == 0:
        return ClassificationResult(page_type="unknown", confidence="low", signals_matched=[])

    # Priority order for tie-breaking
    priority_order: List[PageType] = ["product", "category", "article", "contact_policy", "home"]

    best_type: PageType = "unknown"
    for pt in priority_order:
        if scores.get(pt, 0) == max_score:
            best_type = pt
            break

    confidence: Literal["high", "low"] = "high" if max_score >= 2 else "low"
    return ClassificationResult(
        page_type=best_type,
        confidence=confidence,
        signals_matched=signals_map[best_type],
    )
