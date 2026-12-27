"""Structured-data extraction and validation script for crawl-render-audit skill."""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple
import extruct

from shared.page_classifier import ClassificationResult

REQUIRED_PRODUCT_PROPERTIES = ("name", "offers")


@dataclass
class SchemaCompleteness:
    schema_type: str  # e.g. "Product", "Organization"
    present: bool
    required_props_missing: List[str] = field(default_factory=list)


@dataclass
class SchemaExtractionResult:
    page_url: str
    page_type: str  # from the passed-in ClassificationResult
    json_ld_found: bool
    microdata_found: bool
    schemas: List[SchemaCompleteness] = field(default_factory=list)
    status: str = "ok"  # "ok" | "partial" | "failed"
    reason: Optional[str] = None


def _extract_data(html: str, url: str) -> dict:
    """Extracts structured data blocks from HTML using extruct."""
    return extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"])


def _get_schema_type(item: dict) -> Optional[str]:
    """Extracts the schema type name from a structured data item dict."""
    stype = item.get("@type") or item.get("type") or item.get("http://www.w3.org/1999/02/22-rdf-syntax-ns#type")
    if isinstance(stype, list):
        stype = stype[0] if stype else ""
    if isinstance(stype, str):
        return stype.split("/")[-1]
    return None


def _get_property_container(block: dict) -> dict:
    """Returns the dict actually holding item properties.

    Microdata items (from extruct) nest properties under a "properties"
    key; JSON-LD and RDFa items hold properties at the top level.
    """
    properties = block.get("properties")
    if isinstance(properties, dict):
        return properties
    return block


def _find_blocks_of_type(extracted: dict, target_type: str) -> List[dict]:
    """Collects all items matching target_type (case-insensitive) across all syntaxes."""
    matched = []
    target_lower = target_type.lower()

    for syntax in ("json-ld", "microdata", "rdfa"):
        blocks = extracted.get(syntax) or []
        if isinstance(blocks, dict):
            blocks = [blocks]
        for block in blocks:
            if not isinstance(block, dict):
                continue

            items = block["@graph"] if "@graph" in block and isinstance(block["@graph"], list) else [block]

            for item in items:
                if not isinstance(item, dict):
                    continue
                stype = _get_schema_type(item)
                if stype and stype.lower() == target_lower:
                    matched.append(item)
    return matched


def _validate_product_block(block: dict) -> List[str]:
    """Validates a Product schema block for required properties.

    Returns list of missing required property names.
    """
    missing = []
    container = _get_property_container(block)

    # Check name
    name = container.get("name")
    if not name or (isinstance(name, str) and not name.strip()):
        missing.append("name")

    # Check offers / price
    offers = container.get("offers")
    has_offers = False
    if offers:
        if isinstance(offers, (dict, list)):
            has_offers = True
        elif isinstance(offers, str) and offers.strip():
            has_offers = True

    has_direct_price = "price" in container or "priceCurrency" in container
    if not has_offers and not has_direct_price:
        missing.append("offers")

    return missing


def audit_structured_data(
    url: str,
    html: str,
    classification: ClassificationResult,
) -> SchemaExtractionResult:
    """Audits structured data completeness gated on page classification.

    Never raises unhandled exceptions.
    """
    page_type = classification.page_type if classification else "unknown"

    if not html or not isinstance(html, str) or not html.strip():
        return SchemaExtractionResult(
            page_url=url,
            page_type=page_type,
            json_ld_found=False,
            microdata_found=False,
            status="ok",
            schemas=[],
        )

    try:
        extracted = _extract_data(html, url)
    except Exception as e:
        return SchemaExtractionResult(
            page_url=url,
            page_type=page_type,
            json_ld_found=False,
            microdata_found=False,
            status="partial",
            reason=f"Extruct extraction error: {str(e)}",
        )

    json_ld_blocks = extracted.get("json-ld") or []
    microdata_blocks = extracted.get("microdata") or []

    json_ld_found = bool(json_ld_blocks)
    microdata_found = bool(microdata_blocks)

    schemas_result: List[SchemaCompleteness] = []

    # Gated Product-schema validation: only check Product schema completeness on product pages
    if page_type == "product":
        product_blocks = _find_blocks_of_type(extracted, "Product")
        if not product_blocks:
            schemas_result.append(
                SchemaCompleteness(
                    schema_type="Product",
                    present=False,
                    required_props_missing=list(REQUIRED_PRODUCT_PROPERTIES),
                )
            )
        else:
            missing_props = _validate_product_block(product_blocks[0])
            schemas_result.append(
                SchemaCompleteness(
                    schema_type="Product",
                    present=True,
                    required_props_missing=missing_props,
                )
            )
    else:
        # Non-product page: report present schemas, but NEVER report Product as present=False
        found_types = set()
        for syntax in ("json-ld", "microdata", "rdfa"):
            blocks = extracted.get(syntax) or []
            if isinstance(blocks, dict):
                blocks = [blocks]
            for block in blocks:
                if isinstance(block, dict):
                    items = block["@graph"] if "@graph" in block and isinstance(block["@graph"], list) else [block]
                    for item in items:
                        if isinstance(item, dict):
                            stype = _get_schema_type(item)
                            if stype:
                                found_types.add(stype)

        for stype in sorted(found_types):
            schemas_result.append(
                SchemaCompleteness(schema_type=stype, present=True, required_props_missing=[])
            )

    return SchemaExtractionResult(
        page_url=url,
        page_type=page_type,
        json_ld_found=json_ld_found,
        microdata_found=microdata_found,
        schemas=schemas_result,
        status="ok",
    )
