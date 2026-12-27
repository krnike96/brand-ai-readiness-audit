---
name: freshness-corroboration
description: Audits whether a website's facts are current and corroborated by the wider web. Detects unlinked sitemap or legacy URLs, broken or unresolved entity links, and facts on the page that conflict with external Wikipedia/Wikidata sources. Use when diagnosing why an AI assistant repeats outdated or conflicting brand facts.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; packages from requirements.txt.
allowed-tools: http-fetch python-subprocess
---

# Freshness Corroboration

## When to use
Use either **standalone** on a single URL to check `sameAs` links,
freshness signals, cross-source brand consistency, and unlinked
sitemap/Wayback URLs, or **via `audit-orchestrator`** as part of a full
brand AI-readiness audit.

## Standalone usage
```bash
python3 scripts/run_skill.py <url> [--expected-name "Brand"] [--timeout 8] [--budget 20] [--no-wayback] [--pretty]
```
Outputs JSON with `entity_corroboration`, `fact_consistency`, and
`legacy_url_discovery`. Diagnostics go to stderr.

## Inputs
- Standalone: target URL or domain (and optional `--expected-name`).
- Orchestrated: target domain, shared `HttpClient`, reused
  `SitemapResult`, and per-page HTML plus any resolved
  Wikipedia/Wikidata `sameAs` URL.

## Procedure
1. `scripts/legacy_url_discovery.py`'s `discover_legacy_urls()` checks
   for unlinked URLs using a tiered chain — sitemap URLs absent from
   extracted homepage/sampled navigation, then internal link orphans,
   then the Wayback Machine CDX API (unless `--no-wayback`) — with URL
   normalization (fragment, trailing slash, `www.`).
2. `scripts/entity_corroborator.py`'s `audit_entity_corroboration()`
   validates `sameAs` links resolve, checks Wikipedia/Wikidata
   entity-name matches, and extracts `dateModified`/meta freshness
   signals.
3. `scripts/fact_consistency.py`'s `audit_fact_consistency()` extracts
   brand/product/price facts (preferring structured `Organization`/`Brand`
   and `og:site_name` over a cleaned `<title>` brand segment) and
   compares them with any validated external Wikipedia/Wikidata source.

## Output
Raw diagnostic results (`LegacyDiscoveryResult`,
`EntityCorroborationResult`, `FactConsistencyResult`). When run via
`audit-orchestrator`, these map to `F-STALE-`, `F-ENT-`, and `F-FRESH-`
findings. Note that `sitemap_orphan` URLs are not necessarily dead or
deprecated — advise reviewing whether they are intentional deep pages
missing internal links.
