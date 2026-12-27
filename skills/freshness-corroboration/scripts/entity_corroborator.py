"""Entity corroboration script implementing sameAs validation and freshness metadata analysis per SSOT §6.3."""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlparse

import extruct  # type: ignore[import-untyped]
from bs4 import BeautifulSoup

from shared.http_client import FetchResult, HttpClient

STALE_AGE_DAYS_THRESHOLD: int = 365
WIKIPEDIA_WIKIDATA_DOMAINS: tuple[str, ...] = ("wikipedia.org", "wikidata.org")


@dataclass
class SameAsCheck:
    """Validation result for a sameAs entity URL."""

    url: str
    resolves: bool
    entity_name_match: bool | None  # None if match couldn't be assessed
    reason: str | None = None
    # "resolved" | "broken" | "unverifiable_robots" | "unverifiable_budget" | "unverifiable_waf"
    check_status: str | None = None


@dataclass
class FreshnessSignal:
    """Extracted page freshness signal and calculated age."""

    source: str  # "dateModified" | "last_modified_header" | "meta_last_modified"
    raw_value: str
    age_days: int | None  # None if unparseable


@dataclass
class EntityCorroborationResult:
    """Overall result of entity corroboration and freshness signal audit."""

    page_url: str
    expected_entity_name: str | None
    same_as_checks: list[SameAsCheck] = field(default_factory=list)
    freshness_signals: list[FreshnessSignal] = field(default_factory=list)
    status: str = "ok"  # "ok" | "partial"
    reason: str | None = None


def _find_values_by_key(data: Any, target_keys: set[str]) -> list[str]:
    """Recursively collects string values associated with any target_keys in nested dicts/lists."""
    results: list[str] = []
    if isinstance(data, dict):
        for key, val in data.items():
            if key.lower() in target_keys:
                if isinstance(val, str) and val.strip():
                    results.append(val.strip())
                elif isinstance(val, list):
                    for elem in val:
                        if isinstance(elem, str) and elem.strip():
                            results.append(elem.strip())
                        elif isinstance(elem, dict):
                            for subk in ("@id", "url", "@value"):
                                sub_val = elem.get(subk)
                                if isinstance(sub_val, str) and sub_val.strip():
                                    results.append(sub_val.strip())
            else:
                results.extend(_find_values_by_key(val, target_keys))
    elif isinstance(data, list):
        for item in data:
            results.extend(_find_values_by_key(item, target_keys))
    return results


def _extract_same_as_urls(html: str, url: str) -> list[str]:
    """Extracts sameAs URLs from structured data blocks using extruct."""
    if not html or not isinstance(html, str):
        return []

    try:
        extracted = extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"])
    except Exception:  # noqa: BLE001
        return []

    raw_urls = _find_values_by_key(extracted, {"sameas"})
    deduped: list[str] = []
    seen: set[str] = set()

    for u in raw_urls:
        if u not in seen:
            seen.add(u)
            deduped.append(u)

    return deduped


def _is_wiki_domain(same_as_url: str) -> bool:
    """Checks if sameAs URL belongs to Wikipedia or Wikidata domains."""
    try:
        parsed = urlparse(same_as_url)
        netloc = (parsed.netloc or "").lower()
        for domain in WIKIPEDIA_WIKIDATA_DOMAINS:
            if netloc == domain or netloc.endswith("." + domain):
                return True
        return False
    except Exception:  # noqa: BLE001
        return False


def _extract_wikidata_json_names(raw_text: str) -> list[str]:
    """Extracts entity labels and aliases if raw_text is Wikidata Special:EntityData JSON."""
    stripped = raw_text.lstrip()
    if not stripped.startswith("{"):
        return []
    try:
        data = json.loads(stripped)
    except Exception:  # noqa: BLE001
        return []
    entities = data.get("entities")
    if not isinstance(entities, dict):
        return []

    names: list[str] = []
    for entity in entities.values():
        if not isinstance(entity, dict):
            continue
        labels = entity.get("labels")
        if isinstance(labels, dict):
            for lang_entry in labels.values():
                if isinstance(lang_entry, dict) and isinstance(lang_entry.get("value"), str):
                    names.append(lang_entry["value"])
        aliases = entity.get("aliases")
        if isinstance(aliases, dict):
            for lang_list in aliases.values():
                if isinstance(lang_list, list):
                    for alias_entry in lang_list:
                        if isinstance(alias_entry, dict) and isinstance(alias_entry.get("value"), str):
                            names.append(alias_entry["value"])
    return names


def _check_wiki_entity_match(html_text: str, expected_entity_name: str) -> bool:
    """Checks if expected_entity_name matches Wikipedia/Wikidata HTML title/H1 or EntityData JSON."""
    if not html_text or not expected_entity_name:
        return False

    target = expected_entity_name.strip().lower()
    if not target:
        return False

    # Wikidata /entity/Q... redirects to Special:EntityData/Q....json on generic Accept headers
    wiki_json_names = _extract_wikidata_json_names(html_text)
    if wiki_json_names:
        return any(target in name.lower() for name in wiki_json_names)

    try:
        soup = BeautifulSoup(html_text, "lxml")
    except Exception:  # noqa: BLE001
        return False

    title_elem = soup.find("title")
    if title_elem and title_elem.text and target in title_elem.text.lower():
        return True

    h1_elem = soup.find("h1")
    return bool(h1_elem and h1_elem.text and target in h1_elem.text.lower())


def _check_same_as_link(
    same_as_url: str,
    client: HttpClient,
    expected_entity_name: str | None,
) -> SameAsCheck:
    """Validates resolution of a sameAs URL and performs Wikipedia/Wikidata entity matching."""
    try:
        fetch_res: FetchResult = client.fetch(same_as_url)
    except Exception as exc:  # noqa: BLE001
        return SameAsCheck(
            url=same_as_url,
            resolves=False,
            entity_name_match=None,
            reason=f"HTTP fetch exception: {exc}",
            check_status="broken",
        )

    resolves = fetch_res.status == "ok" and fetch_res.status_code is not None and (200 <= fetch_res.status_code <= 299)

    if not resolves:
        reason = fetch_res.reason or f"Status: {fetch_res.status}"
        if fetch_res.status == "skipped_robots":
            check_status = "unverifiable_robots"
        elif fetch_res.status == "budget_exhausted":
            check_status = "unverifiable_budget"
        elif fetch_res.status == "blocked":
            check_status = "unverifiable_waf"
        else:
            check_status = "broken"
        return SameAsCheck(
            url=same_as_url,
            resolves=False,
            entity_name_match=None,
            reason=reason,
            check_status=check_status,
        )

    entity_name_match: bool | None = None

    if expected_entity_name and _is_wiki_domain(same_as_url):
        if fetch_res.text:
            entity_name_match = _check_wiki_entity_match(fetch_res.text, expected_entity_name)
        else:
            entity_name_match = False

    return SameAsCheck(
        url=same_as_url,
        resolves=True,
        entity_name_match=entity_name_match,
        reason=None,
        check_status="resolved",
    )


def _parse_date_to_utc(date_str: str) -> datetime | None:
    """Parses ISO 8601, RFC 2822, or YYYY-MM-DD date strings into a UTC datetime object."""
    if not date_str or not isinstance(date_str, str):
        return None

    clean_str = date_str.strip()
    if not clean_str:
        return None

    iso_str = clean_str.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        pass

    try:
        dt = parsedate_to_datetime(clean_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (ValueError, TypeError):
        pass

    try:
        return datetime.strptime(clean_str[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        pass

    return None


def _compute_age_days(parsed_dt: datetime | None, now_utc: datetime | None = None) -> int | None:
    """Calculates age in days between parsed_dt and now_utc (defaults to UTC now)."""
    if parsed_dt is None:
        return None
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    return (now_utc - parsed_dt).days


def _extract_freshness_signals(html: str, url: str) -> list[FreshnessSignal]:
    """Extracts dateModified from JSON-LD/structured data and meta last-modified from HTML."""
    signals: list[FreshnessSignal] = []
    if not html or not isinstance(html, str):
        return signals

    # 1. dateModified from structured data
    try:
        extracted = extruct.extract(html, base_url=url, syntaxes=["json-ld", "microdata", "rdfa"])
        raw_modified_vals = _find_values_by_key(extracted, {"datemodified"})
        for raw_val in raw_modified_vals:
            dt = _parse_date_to_utc(raw_val)
            age = _compute_age_days(dt)
            signals.append(FreshnessSignal(source="dateModified", raw_value=raw_val, age_days=age))
    except Exception:  # noqa: BLE001, S110
        pass

    # 2. <meta name="last-modified"> from HTML
    try:
        soup = BeautifulSoup(html, "lxml")
        meta_tags = soup.find_all("meta")
        for meta in meta_tags:
            raw_name = meta.get("name") or meta.get("http-equiv") or ""
            name_str = raw_name[0] if isinstance(raw_name, list) else raw_name
            name_attr = str(name_str).lower()
            if name_attr in ("last-modified", "last_modified"):
                content = meta.get("content")
                if content and isinstance(content, str) and content.strip():
                    raw_val = content.strip()
                    dt = _parse_date_to_utc(raw_val)
                    age = _compute_age_days(dt)
                    signals.append(FreshnessSignal(source="meta_last_modified", raw_value=raw_val, age_days=age))
    except Exception:  # noqa: BLE001, S110
        pass

    return signals


def audit_entity_corroboration(
    url: str,
    html: str,
    client: HttpClient,
    expected_entity_name: str | None = None,
    same_as_cache: dict[str, SameAsCheck] | None = None,
) -> EntityCorroborationResult:
    """Audits entity sameAs links and freshness metadata for a page per SSOT §6.3."""
    try:
        same_as_urls = _extract_same_as_urls(html, url)
        same_as_checks: list[SameAsCheck] = []
        for same_as_url in same_as_urls:
            if same_as_cache is not None and same_as_url in same_as_cache:
                check = same_as_cache[same_as_url]
            else:
                check = _check_same_as_link(same_as_url, client, expected_entity_name)
                if same_as_cache is not None:
                    same_as_cache[same_as_url] = check
            same_as_checks.append(check)

        freshness_signals = _extract_freshness_signals(html, url)

        return EntityCorroborationResult(
            page_url=url,
            expected_entity_name=expected_entity_name,
            same_as_checks=same_as_checks,
            freshness_signals=freshness_signals,
            status="ok",
            reason=None,
        )
    except Exception as exc:  # noqa: BLE001
        return EntityCorroborationResult(
            page_url=url,
            expected_entity_name=expected_entity_name,
            same_as_checks=[],
            freshness_signals=[],
            status="partial",
            reason=f"Error during entity corroboration audit: {exc}",
        )
