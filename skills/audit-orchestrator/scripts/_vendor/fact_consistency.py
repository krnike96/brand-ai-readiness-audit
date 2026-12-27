"""Fact consistency audit script implementing cross-source fact corroboration per SSOT §6.3."""

import json
import re
from dataclasses import dataclass, field
from typing import Any

import extruct  # type: ignore[import-untyped]
from bs4 import BeautifulSoup

from shared.http_client import FetchResult, HttpClient

CORPORATE_SUFFIXES: tuple[str, ...] = (
    "inc.",
    "inc",
    "llc",
    "ltd.",
    "ltd",
    "corp.",
    "corp",
    "corporation",
    "co.",
    "co",
    "gmbh",
)

WIKIPEDIA_TITLE_SUFFIXES: tuple[str, ...] = (
    " - wikipedia",
    " — wikipedia",
    " | wikipedia",
    " - wikidata",
    " — wikidata",
)

NO_EXTERNAL_SOURCE_REASON: str = "no external corroboration source URL available"


@dataclass
class ExtractedFact:
    """Structurally extracted fact from a page."""

    fact_type: str  # "brand_name" | "product_name" | "price"
    value: str
    source: str  # "target_page" | "external_source"


@dataclass
class FactComparison:
    """Comparison result for a target page fact against external source."""

    fact_type: str
    target_value: str
    external_value: str | None  # None if this fact type wasn't found externally
    matches: bool | None  # None if external_value is None (nothing to compare)


@dataclass
class FactConsistencyResult:
    """Overall result of fact consistency audit."""

    page_url: str
    external_source_url: str | None
    target_facts: list[ExtractedFact] = field(default_factory=list)
    comparisons: list[FactComparison] = field(default_factory=list)
    status: str = "ok"  # "ok" | "partial"
    reason: str | None = None


def _normalize_brand_name(name: str) -> str:
    """Normalizes brand name by lowercasing, stripping whitespace, and removing corporate suffixes."""
    if not name or not isinstance(name, str):
        return ""
    clean = name.strip().lower()
    changed = True
    while changed:
        changed = False
        for suffix in CORPORATE_SUFFIXES:
            if clean.endswith((" " + suffix, "," + suffix, "." + suffix)):
                clean = clean[: -len(suffix)].rstrip(" ,.").strip()
                changed = True
            elif clean == suffix:
                clean = ""
                changed = True
    return clean.strip(" ,.")


def _compare_brand_names(target_val: str, external_val: str) -> bool:
    """Compares target and external brand names using normalized substring/word matching."""
    norm_t = _normalize_brand_name(target_val)
    norm_e = _normalize_brand_name(external_val)

    if not norm_t or not norm_e:
        return False

    if norm_t == norm_e:
        return True

    pattern_t = r"\b" + re.escape(norm_t) + r"\b"
    pattern_e = r"\b" + re.escape(norm_e) + r"\b"

    return bool(re.search(pattern_t, norm_e) or re.search(pattern_e, norm_t))


def _get_schema_type(block: dict[str, Any]) -> str:
    """Extracts schema type name from a structured data block dict."""
    stype = block.get("@type") or block.get("type") or block.get("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    if isinstance(stype, list):
        stype = stype[0] if stype else ""
    if isinstance(stype, str):
        return stype.split("/")[-1].lower()
    return ""


def _extract_schema_facts(
    block: dict[str, Any],
    brand_names: list[str],
    product_names: list[str],
    prices: list[str],
) -> None:
    """Recursively processes a schema block to collect brand, product name, and price facts."""
    stype = _get_schema_type(block)

    # Brand name extraction
    brand_prop = block.get("brand") or block.get("publisher") or block.get("organization")
    if isinstance(brand_prop, dict) and isinstance(brand_prop.get("name"), str):
        bname = brand_prop["name"].strip()
        if bname and bname not in brand_names:
            brand_names.append(bname)
    elif isinstance(brand_prop, str) and brand_prop.strip() and brand_prop.strip() not in brand_names:
        brand_names.append(brand_prop.strip())

    if stype in ("organization", "brand") and isinstance(block.get("name"), str):
        org_name = block["name"].strip()
        if org_name and org_name not in brand_names:
            brand_names.append(org_name)

    # Product name extraction
    if stype == "product" and isinstance(block.get("name"), str):
        pname = block["name"].strip()
        if pname and pname not in product_names:
            product_names.append(pname)

    # Price extraction from Product offers
    if stype == "product":
        offers = block.get("offers")
        if isinstance(offers, dict):
            p = offers.get("price")
            if p is not None and str(p).strip():
                price_str = str(p).strip()
                if price_str not in prices:
                    prices.append(price_str)
        elif isinstance(offers, list):
            for offer in offers:
                if isinstance(offer, dict):
                    p = offer.get("price")
                    if p is not None and str(p).strip():
                        price_str = str(p).strip()
                        if price_str not in prices:
                            prices.append(price_str)

    # Process nested dicts/lists
    for val in block.values():
        if isinstance(val, dict):
            _extract_schema_facts(val, brand_names, product_names, prices)
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, dict):
                    _extract_schema_facts(item, brand_names, product_names, prices)


def _extract_brand_from_title(title_text: str) -> str | None:
    """Extracts the likely brand segment from a page <title>, ignoring marketing taglines.

    Splits common title separators (|, —, –, :, ' - ') and returns the shortest
    non-empty edge segment when a separator is present, or None if the title is
    empty or looks like a long sentence rather than a brand name.
    """
    cleaned = title_text.strip()
    if not cleaned:
        return None

    parts = [p.strip() for p in re.split(r"\s*(?:\||—|–|:|\s-\s)\s*", cleaned) if p.strip()]
    if len(parts) >= 2:
        # Real sites put the brand either first ("Acme: Cloud Tools") or last ("Pricing | Acme").
        candidates = [parts[0], parts[-1]]
        shortest = min(candidates, key=len)
        return shortest if len(shortest.split()) <= 5 else None

    return cleaned if len(cleaned.split()) <= 5 else None


def _extract_target_facts(html: str, url: str) -> list[ExtractedFact]:
    """Extracts target page facts (brand_name, product_name, price)."""
    facts: list[ExtractedFact] = []
    if not html or not isinstance(html, str):
        return facts

    brand_names: list[str] = []
    product_names: list[str] = []
    prices: list[str] = []

    # 1. Structured data extraction
    try:
        extracted = extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"])
        for blocks in extracted.values():
            if isinstance(blocks, list):
                for block in blocks:
                    if isinstance(block, dict):
                        _extract_schema_facts(block, brand_names, product_names, prices)
    except Exception:  # noqa: BLE001, S110
        pass

    # 2. og:site_name and fallback <title> brand extraction
    og_site_name: str | None = None
    title_brand: str | None = None
    try:
        soup = BeautifulSoup(html, "lxml")
        og_tag = soup.find("meta", attrs={"property": re.compile(r"^og:site_name$", re.IGNORECASE)}) or soup.find(
            "meta", attrs={"name": re.compile(r"^og:site_name$", re.IGNORECASE)}
        )
        if og_tag:
            og_raw = og_tag.get("content")
            if isinstance(og_raw, str) and og_raw.strip():
                og_site_name = og_raw.strip()

        title_elem = soup.find("title")
        if title_elem and title_elem.text and title_elem.text.strip():
            title_brand = _extract_brand_from_title(title_elem.text)
    except Exception:  # noqa: BLE001, S110
        pass

    # Prefer structured Organization/Brand names, then og:site_name, and only fall
    # back to a cleaned <title> brand segment when no explicit brand signal exists.
    seen_brands: set[str] = set()
    for b in brand_names:
        if b not in seen_brands:
            seen_brands.add(b)
            facts.append(ExtractedFact(fact_type="brand_name", value=b, source="target_page"))

    if og_site_name and og_site_name not in seen_brands:
        seen_brands.add(og_site_name)
        facts.append(ExtractedFact(fact_type="brand_name", value=og_site_name, source="target_page"))

    if not seen_brands and title_brand:
        facts.append(ExtractedFact(fact_type="brand_name", value=title_brand, source="target_page"))

    # Build product_name facts
    for p in product_names:
        facts.append(ExtractedFact(fact_type="product_name", value=p, source="target_page"))

    # Build price facts
    for pr in prices:
        facts.append(ExtractedFact(fact_type="price", value=pr, source="target_page"))

    return facts


def _clean_external_title(title: str) -> str:
    """Strips Wikipedia/Wikidata title suffixes from external page title."""
    clean = title.strip()
    clean_lower = clean.lower()
    for suffix in WIKIPEDIA_TITLE_SUFFIXES:
        if clean_lower.endswith(suffix):
            clean = clean[: -len(suffix)].strip()
            break
    return clean


def _extract_external_facts(
    external_source_url: str,
    client: HttpClient,
) -> tuple[list[ExtractedFact], str | None]:
    """Fetches external source page and extracts brand_name fact from title."""
    try:
        fetch_res: FetchResult = client.fetch(external_source_url)
    except Exception as exc:  # noqa: BLE001
        return [], f"External source fetch exception: {exc}"

    if fetch_res.status != "ok" or fetch_res.status_code is None or not (200 <= fetch_res.status_code <= 299):
        reason = fetch_res.reason or f"Status: {fetch_res.status}"
        return [], f"External source fetch failed or blocked: {reason}"

    if not fetch_res.text:
        return [], "External source page returned empty body"

    # Handle Wikidata Special:EntityData/Q....json redirects directly
    stripped = fetch_res.text.lstrip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            entities = data.get("entities")
            if isinstance(entities, dict):
                for entity in entities.values():
                    labels = entity.get("labels") if isinstance(entity, dict) else None
                    en_label = labels.get("en") if isinstance(labels, dict) else None
                    if isinstance(en_label, dict) and isinstance(en_label.get("value"), str):
                        val = en_label["value"].strip()
                        if val:
                            return [ExtractedFact(fact_type="brand_name", value=val, source="external_source")], None
        except Exception:  # noqa: BLE001, S110
            pass

    try:
        soup = BeautifulSoup(fetch_res.text, "lxml")
        title_elem = soup.find("title")
        if title_elem and title_elem.text and title_elem.text.strip():
            raw_title = title_elem.text.strip()
            cleaned = _clean_external_title(raw_title)
            if cleaned:
                return [ExtractedFact(fact_type="brand_name", value=cleaned, source="external_source")], None
    except Exception as exc:  # noqa: BLE001
        return [], f"Failed to parse external source HTML: {exc}"

    return [], "No title found on external page"


def _compare_facts(
    target_facts: list[ExtractedFact],
    external_facts: list[ExtractedFact],
) -> list[FactComparison]:
    """Compares target page facts against extracted external facts."""
    ext_brand_fact = next((f for f in external_facts if f.fact_type == "brand_name"), None)
    ext_brand_val = ext_brand_fact.value if ext_brand_fact else None

    comparisons: list[FactComparison] = []

    for tf in target_facts:
        if tf.fact_type == "brand_name" and ext_brand_val is not None:
            matches = _compare_brand_names(tf.value, ext_brand_val)
            comparisons.append(
                FactComparison(
                    fact_type=tf.fact_type,
                    target_value=tf.value,
                    external_value=ext_brand_val,
                    matches=matches,
                )
            )
        else:
            comparisons.append(
                FactComparison(
                    fact_type=tf.fact_type,
                    target_value=tf.value,
                    external_value=None,
                    matches=None,
                )
            )

    return comparisons


def audit_fact_consistency(
    url: str,
    html: str,
    client: HttpClient,
    external_source_url: str | None = None,
) -> FactConsistencyResult:
    """Audits fact consistency between a target page and an external corroboration source per SSOT §6.3."""
    try:
        target_facts = _extract_target_facts(html, url)

        # Case 1: No external source URL provided
        if not external_source_url:
            return FactConsistencyResult(
                page_url=url,
                external_source_url=None,
                target_facts=target_facts,
                comparisons=[],
                status="partial",
                reason=NO_EXTERNAL_SOURCE_REASON,
            )

        # Case 2: External source URL provided — fetch external page
        external_facts, err_reason = _extract_external_facts(external_source_url, client)
        if err_reason:
            return FactConsistencyResult(
                page_url=url,
                external_source_url=external_source_url,
                target_facts=target_facts,
                comparisons=[],
                status="partial",
                reason=err_reason,
            )

        # Case 3: External page fetched successfully — compare facts
        comparisons = _compare_facts(target_facts, external_facts)

        return FactConsistencyResult(
            page_url=url,
            external_source_url=external_source_url,
            target_facts=target_facts,
            comparisons=comparisons,
            status="ok",
            reason=None,
        )
    except Exception as exc:  # noqa: BLE001
        return FactConsistencyResult(
            page_url=url,
            external_source_url=external_source_url,
            target_facts=[],
            comparisons=[],
            status="partial",
            reason=f"Error during fact consistency audit: {exc}",
        )
