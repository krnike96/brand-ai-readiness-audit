"""Mobile performance check script implementing structural proxies per SSOT §6.5."""

import re
from dataclasses import dataclass

from bs4 import BeautifulSoup

HTML_WEIGHT_FLAG_THRESHOLD_BYTES: int = 500_000  # 500KB HTML document weight threshold


@dataclass
class MobilePerfResult:
    """Diagnostic result for mobile performance structural proxies.

    Note: page_weight_bytes measures the raw HTML document's own UTF-8 byte length as a lightweight proxy,
    explicitly not a full Lighthouse-style page weight audit including external images, CSS, or JavaScript assets.
    """

    page_url: str
    has_viewport_meta: bool
    viewport_content: str | None
    page_weight_bytes: int
    page_weight_flagged: bool  # True only if HTML byte length exceeds 500KB threshold
    status: str = "ok"
    reason: str | None = None


def _check_viewport_meta(soup: BeautifulSoup) -> tuple[bool, str | None]:
    """Checks for viewport meta tag presence and captures its content attribute value."""
    meta_tag = soup.find("meta", attrs={"name": re.compile(r"^viewport$", re.IGNORECASE)})
    if meta_tag:
        content_val = meta_tag.get("content")
        return True, str(content_val) if content_val is not None else None

    return False, None


def _check_page_weight(html: str) -> tuple[int, bool]:
    """Computes UTF-8 byte length of raw HTML document string and flags if exceeding threshold."""
    if not html:
        return 0, False

    weight_bytes = len(html.encode("utf-8"))
    flagged = weight_bytes > HTML_WEIGHT_FLAG_THRESHOLD_BYTES
    return weight_bytes, flagged


def audit_mobile_perf(url: str, html: str) -> MobilePerfResult:
    """Audits mobile performance structural proxies (viewport meta tag presence and HTML document weight) per SSOT §6.5.

    Note: page_weight_bytes measures the raw HTML document's own UTF-8 byte length as a lightweight proxy,
    explicitly not a full Lighthouse-style page weight audit including external images, CSS, or JavaScript assets.
    """
    if not isinstance(html, str):
        return MobilePerfResult(
            page_url=url,
            has_viewport_meta=False,
            viewport_content=None,
            page_weight_bytes=0,
            page_weight_flagged=False,
            status="partial",
            reason="Invalid HTML input type (string required)",
        )

    page_weight_bytes, page_weight_flagged = _check_page_weight(html)

    try:
        soup = BeautifulSoup(html, "lxml")
        has_viewport_meta, viewport_content = _check_viewport_meta(soup)
    except Exception as exc:  # noqa: BLE001
        return MobilePerfResult(
            page_url=url,
            has_viewport_meta=False,
            viewport_content=None,
            page_weight_bytes=page_weight_bytes,
            page_weight_flagged=page_weight_flagged,
            status="partial",
            reason=f"Failed to parse HTML: {exc}",
        )

    return MobilePerfResult(
        page_url=url,
        has_viewport_meta=has_viewport_meta,
        viewport_content=viewport_content,
        page_weight_bytes=page_weight_bytes,
        page_weight_flagged=page_weight_flagged,
        status="ok",
        reason=None,
    )
