---
name: freshness-corroboration
description: Audits whether a website's facts are current and corroborated by the wider web. Detects stale/superseded content still reachable at legacy URLs, broken or unresolved entity links, and facts on the page that conflict with external sources. Use when diagnosing why an AI assistant repeats outdated brand facts.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+.
allowed-tools: http-fetch python-subprocess
---

# Freshness Corroboration

## When to use
Use as part of a full brand AI-readiness audit to check whether a
site's facts are current and corroborated by the wider web — the
staleness/consensus half of discoverability. Called by
audit-orchestrator's run_audit.py; not intended for standalone use.

## Inputs
- A target domain, a shared HTTP client, and the SitemapResult already
  discovered by crawl-render-audit's robots_sitemap.py (reused, not
  re-fetched).
- Per audited page: URL, already-fetched HTML, and — where available
  — a resolved external corroboration source URL (a validated
  Wikipedia/Wikidata sameAs link).

## Procedure
1. `scripts/legacy_url_discovery.py`'s `discover_legacy_urls()` finds
   real, still-reachable legacy URLs via a tiered chain — sitemap
   orphans, then crawled-internal-link orphans, then the Wayback
   Machine's CDX API — stopping at the first tier that yields
   candidates. Never guesses at URL patterns.
2. `scripts/entity_corroborator.py`'s
   `audit_entity_corroboration()` validates sameAs links resolve,
   checks Wikipedia/Wikidata-scoped entity-name matches, and extracts
   dateModified/meta freshness signals — reported as raw signals only,
   never as a standalone staleness verdict.
3. `scripts/fact_consistency.py`'s `audit_fact_consistency()`
   extracts key facts (brand name, product name, price) from the
   target page and, where a validated external source is available,
   compares them via normalized, corporate-suffix-aware matching.

## Output
Raw diagnostic results (LegacyDiscoveryResult,
EntityCorroborationResult, FactConsistencyResult) consumed by
audit-orchestrator's report_builder.py. A staleness finding
(F-FRESH-) is only ever constructed when a stale freshness signal AND
an actual mismatched fact both exist together — a stale signal alone
never produces a finding. Legacy-URL findings (F-STALE-) and broken/
mismatched entity-link findings (F-ENT-) are built separately.
