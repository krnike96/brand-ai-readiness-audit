"""Entity and category disambiguation audit script for identity-clarity-audit skill.

Evaluates brand genericness, disambiguating schema presence, and category structure.
"""

import re
from dataclasses import dataclass, field

import extruct  # type: ignore[import-untyped]
from bs4 import BeautifulSoup

from shared.page_classifier import ClassificationResult

# Named constants for genericness heuristics and schema fields
GENERIC_NAME_MAX_LENGTH: int = 5
COMMON_DICTIONARY_BRAND_NAMES: tuple[str, ...] = (
    "apple",
    "delta",
    "target",
    "shell",
    "apex",
    "crown",
    "summit",
    "matrix",
    "beacon",
    "pinnacle",
    "horizon",
    "vanguard",
    "paradigm",
    "fusion",
    "quantum",
    "eclipse",
    "vertex",
    "nexus",
    "spectrum",
    "zenith",
)
DISAMBIGUATING_SCHEMA_FIELDS: tuple[str, ...] = ("sameAs", "address", "foundingDate")
MIN_BREADCRUMB_LEVELS: int = 2

# Regular expressions for descriptive category text detection
BREADCRUMB_CLASS_OR_ID_REGEX = re.compile(
    r"breadcrumb|category|dept|department|product-cat", re.IGNORECASE
)
BREADCRUMB_DELIMITER_REGEX = re.compile(
    r"\b\w+[\w\s]{1,20}\s*[>/»→]\s*[\w\s]{1,20}\w+", re.IGNORECASE
)
CATEGORY_KEYWORD_REGEX = re.compile(
    r"\b(?:category|department|collection|filed under|posted in|perfect for|suitable for)\b",
    re.IGNORECASE,
)


@dataclass
class BrandDisambiguation:
    """Diagnostic details for brand entity disambiguation."""

    brand_name: str | None
    is_generic_name: bool
    has_disambiguating_schema: bool  # sameAs/address/foundingDate present
    disambiguating_fields_found: list[str] = field(default_factory=list)


@dataclass
class CategoryDisambiguation:
    """Diagnostic details for category structure and copy reliance."""

    has_structured_category: bool
    category_source: str | None  # "schema_category" | "breadcrumb" | None
    relies_on_descriptive_copy_only: bool


@dataclass
class EntityDisambiguationResult:
    """Overall audit result for entity disambiguation."""

    page_url: str
    page_type: str
    brand: BrandDisambiguation | None
    category: CategoryDisambiguation | None
    has_any_organization_schema: bool = False
    status: str = "ok"
    reason: str | None = None


def _is_generic_brand_name(name: str | None) -> bool:
    """Assesses brand name genericness and collision risk.

    A brand name is considered generic if it meets ANY of:
    (a) length <= GENERIC_NAME_MAX_LENGTH (5 characters or fewer after stripping spaces),
    (b) it is a common English dictionary word matching COMMON_DICTIONARY_BRAND_NAMES,
    (c) it consists of a single word with no numbers or invented/compound spelling.

    LIMITATION: This is a length and basic pattern heuristic intended to flag high-risk
    collision candidates. It does NOT perform real dictionary/NLP lookup or comprehensive
    collision detection.
    """
    if not name or not isinstance(name, str):
        return False

    clean_name = name.strip()
    if not clean_name:
        return False

    if len(clean_name) <= GENERIC_NAME_MAX_LENGTH:
        return True

    name_lower = clean_name.lower()
    if name_lower in COMMON_DICTIONARY_BRAND_NAMES:
        return True

    words = clean_name.split()
    if len(words) == 1:
        single_word = words[0]
        has_no_digits_or_punct = single_word.isalpha()
        is_simple_case = (
            single_word.islower() or single_word.isupper() or single_word.istitle()
        )
        if has_no_digits_or_punct and is_simple_case:
            return True

    return False


def _get_schema_type(item: dict) -> str | None:
    """Extracts the schema type name from a structured data item dict."""
    stype = (
        item.get("@type")
        or item.get("type")
        or item.get("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    )
    if isinstance(stype, list):
        stype = stype[0] if stype else ""
    if isinstance(stype, str):
        return stype.split("/")[-1]
    return None


def _get_property_container(block: dict) -> dict:
    """Returns the dict holding item properties for JSON-LD or Microdata."""
    properties = block.get("properties")
    if isinstance(properties, dict):
        return properties
    return block


def _find_jsonld_brand_blocks(extracted: dict) -> list[dict]:
    """Collects Organization or Brand typed JSON-LD blocks."""
    json_ld_blocks = extracted.get("json-ld") or []
    if isinstance(json_ld_blocks, dict):
        json_ld_blocks = [json_ld_blocks]

    matched = []
    target_types = {"organization", "brand"}

    for block in json_ld_blocks:
        if not isinstance(block, dict):
            continue
        items = (
            block["@graph"]
            if "@graph" in block and isinstance(block["@graph"], list)
            else [block]
        )
        for item in items:
            if not isinstance(item, dict):
                continue
            stype = _get_schema_type(item)
            if stype and stype.lower() in target_types:
                matched.append(item)
    return matched


def _extract_brand_disambiguation(extracted: dict) -> BrandDisambiguation | None:
    """Extracts BrandDisambiguation data from JSON-LD Organization or Brand blocks."""
    brand_blocks = _find_jsonld_brand_blocks(extracted)
    if not brand_blocks:
        return None

    target_block: dict | None = None
    brand_name: str | None = None

    for block in brand_blocks:
        container = _get_property_container(block)
        raw_name = container.get("name")
        if isinstance(raw_name, str) and raw_name.strip():
            target_block = block
            brand_name = raw_name.strip()
            break

    if brand_name is None or target_block is None:
        return None

    container = _get_property_container(target_block)
    disambiguating_found: list[str] = []
    for prop_name in DISAMBIGUATING_SCHEMA_FIELDS:
        val = container.get(prop_name)
        if val is not None and (
            (isinstance(val, (str, dict, list)) and bool(val))
            or isinstance(val, (int, float))
        ):
            disambiguating_found.append(prop_name)

    is_generic = _is_generic_brand_name(brand_name)
    has_disambiguating = len(disambiguating_found) > 0

    return BrandDisambiguation(
        brand_name=brand_name,
        is_generic_name=is_generic,
        has_disambiguating_schema=has_disambiguating,
        disambiguating_fields_found=disambiguating_found,
    )


def _has_product_schema_category(extracted: dict) -> bool:
    """Checks if a Product block across all syntaxes has a category property."""
    for syntax in ("json-ld", "microdata", "rdfa"):
        blocks = extracted.get(syntax) or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for block in blocks:
            if not isinstance(block, dict):
                continue
            items = (
                block["@graph"]
                if "@graph" in block and isinstance(block["@graph"], list)
                else [block]
            )
            for item in items:
                if not isinstance(item, dict):
                    continue
                stype = _get_schema_type(item)
                if stype and stype.lower() == "product":
                    container = _get_property_container(item)
                    cat_val = container.get("category")
                    if cat_val is not None:
                        if isinstance(cat_val, str) and cat_val.strip():
                            return True
                        if isinstance(cat_val, (dict, list)) and bool(cat_val):
                            return True
    return False


def _has_breadcrumb_schema(extracted: dict) -> bool:
    """Checks if a BreadcrumbList block exists with at least 2 levels."""
    for syntax in ("json-ld", "microdata", "rdfa"):
        blocks = extracted.get(syntax) or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for block in blocks:
            if not isinstance(block, dict):
                continue
            items = (
                block["@graph"]
                if "@graph" in block and isinstance(block["@graph"], list)
                else [block]
            )
            for item in items:
                if not isinstance(item, dict):
                    continue
                stype = _get_schema_type(item)
                if stype and stype.lower() == "breadcrumblist":
                    container = _get_property_container(item)
                    elements = container.get("itemListElement") or container.get(
                        "itemList"
                    )
                    if isinstance(elements, list) and len(elements) >= MIN_BREADCRUMB_LEVELS:
                        return True
                    if isinstance(elements, dict) and bool(elements):
                        return True
    return False


def _has_descriptive_category_copy(html: str) -> bool:
    """Checks if visible category-like text or breadcrumb patterns exist in HTML."""
    if not html or not isinstance(html, str):
        return False

    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:  # noqa: BLE001
        return False

    # Check DOM attributes for breadcrumb/category markers
    for el in soup.find_all(True):
        class_attr = el.get("class")
        if isinstance(class_attr, list):
            classes = " ".join(str(c) for c in class_attr)
        elif isinstance(class_attr, str):
            classes = class_attr
        else:
            classes = ""

        id_attr = el.get("id")
        el_id = id_attr if isinstance(id_attr, str) else ""

        aria_attr = el.get("aria-label")
        aria_label = aria_attr if isinstance(aria_attr, str) else ""

        combined_attr = f"{classes} {el_id} {aria_label}"
        if BREADCRUMB_CLASS_OR_ID_REGEX.search(combined_attr):
            text = el.get_text().strip()
            if text:
                return True

    # Check text content for category keywords or delimiter patterns
    body_text = soup.get_text()
    return bool(
        BREADCRUMB_DELIMITER_REGEX.search(body_text)
        or CATEGORY_KEYWORD_REGEX.search(body_text)
    )


def _extract_category_disambiguation(
    extracted: dict, html: str
) -> CategoryDisambiguation:
    """Assesses category disambiguation signals for product pages."""
    has_schema_cat = _has_product_schema_category(extracted)
    has_breadcrumb_cat = _has_breadcrumb_schema(extracted)

    if has_schema_cat or has_breadcrumb_cat:
        cat_source = "schema_category" if has_schema_cat else "breadcrumb"
        return CategoryDisambiguation(
            has_structured_category=True,
            category_source=cat_source,
            relies_on_descriptive_copy_only=False,
        )

    has_descriptive_copy = _has_descriptive_category_copy(html)
    return CategoryDisambiguation(
        has_structured_category=False,
        category_source=None,
        relies_on_descriptive_copy_only=has_descriptive_copy,
    )


def audit_entity_disambiguation(
    url: str,
    html: str,
    classification: ClassificationResult,
) -> EntityDisambiguationResult:
    """Audits entity and category disambiguation for a web page.

    Never raises unhandled exceptions. Malformed HTML or extraction errors degrade
    gracefully to status='partial'.
    """
    page_type = classification.page_type if classification else "unknown"

    if not html or not isinstance(html, str) or not html.strip():
        return EntityDisambiguationResult(
            page_url=url,
            page_type=page_type,
            brand=None,
            category=None,
            status="ok",
        )

    try:
        extracted = extruct.extract(
            html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"]
        )
        brand_res = _extract_brand_disambiguation(extracted)

        has_any_org_schema = False
        if page_type == "home":
            brand_blocks = _find_jsonld_brand_blocks(extracted)
            has_any_org_schema = bool(brand_blocks)

        category_res: CategoryDisambiguation | None = None
        if page_type == "product":
            category_res = _extract_category_disambiguation(extracted, html)

        return EntityDisambiguationResult(
            page_url=url,
            page_type=page_type,
            brand=brand_res,
            category=category_res,
            has_any_organization_schema=has_any_org_schema,
            status="ok",
        )
    except Exception as e:  # noqa: BLE001
        return EntityDisambiguationResult(
            page_url=url,
            page_type=page_type,
            brand=None,
            category=None,
            status="partial",
            reason=f"HTML or extruct parsing error: {e!s}",
        )


def main() -> None:
    """Entry point stub for entity disambiguation script."""
    print("entity_disambiguation module loaded successfully.")


if __name__ == "__main__":
    main()
