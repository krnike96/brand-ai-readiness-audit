# Step 32: Freshness-Corroboration "Partial" Status Root Cause Investigation

## Executive Summary

A diagnostic investigation was conducted across 5 diverse live sites to determine why the `freshness-corroboration` skill frequently reports `status: "partial"`.

**Conclusion**: The `status: "partial"` outcome across tested sites is **expected, correct, and honest fail-closed behavior** per SSOT §6.3. It occurs when a site does not provide a resolved Wikipedia or Wikidata `sameAs` entity link in its structured data, preventing `fact_consistency` from fetching an external authoritative source to cross-corroborate facts against. No internal code bugs were found; no source code changes are required.

---

## Empirical Diagnostic Data

Audit runs were executed with stderr diagnostic logging across 5 diverse sites.

### 1. `https://seo-audit-buggy.vercel.app`
- **Legacy URL Discovery**: `status='ok'`, `tier_used='internal_link_orphan'`, `reason=None`
- **Entity Corroboration (all 6 pages)**: `status='ok'`, `reason=None`
- **Fact Consistency (all 6 pages)**: `status='partial'`, `reason='no external corroboration source URL available'`

### 2. `https://seo-audit-fixed.vercel.app`
- **Legacy URL Discovery**: `status='ok'`, `tier_used='internal_link_orphan'`, `reason=None`
- **Entity Corroboration (all 6 pages)**: `status='ok'`, `reason=None`
- **Fact Consistency (all 6 pages)**: `status='partial'`, `reason='no external corroboration source URL available'`

### 3. `https://www.tata.com`
- **Legacy URL Discovery**: `status='ok'`, `tier_used='sitemap_orphan'`, `reason=None`
- **Entity Corroboration (all 16 pages)**: `status='ok'`, `reason=None`
- **Fact Consistency (all 16 pages)**: `status='partial'`, `reason='no external corroboration source URL available'`

### 4. `https://www.livemint.com`
- **Legacy URL Discovery**: `status='ok'`, `tier_used='sitemap_orphan'`, `reason=None`
- **Entity Corroboration (all 16 pages)**: `status='ok'`, `reason=None`
- **Fact Consistency (all 16 pages)**: `status='partial'`, `reason='no external corroboration source URL available'`

### 5. `https://www.freecodecamp.org/news/`
- **Legacy URL Discovery**: `status='ok'`, `tier_used='sitemap_orphan'`, `reason=None`
- **Entity Corroboration (all 16 pages)**: `status='ok'`, `reason=None`
- **Fact Consistency (all 16 pages)**: `status='partial'`, `reason='no external corroboration source URL available'`

---

## Technical Analysis & Evaluation

1. **`legacy_url_discovery`**: Returned `status='ok'` on all 5 sites via Tier 1 (sitemap orphans) or Tier 2 (internal link orphans).
2. **`entity_corroboration`**: Returned `status='ok'` on all 5 sites across all pages.
3. **`fact_consistency`**: Returned `status='partial'` on all 5 sites due to `reason='no external corroboration source URL available'`.

### Root Cause Mechanism

Per SSOT §6.3:
- Fact consistency audit requires an external authoritative source (specifically a Wikipedia or Wikidata URL declared in `sameAs` JSON-LD schema) to cross-corroborate page claims (such as brand name, product name, or pricing).
- When a page lacks a resolved `wikipedia.org` or `wikidata.org` `sameAs` link, `_extract_wikipedia_sameas()` returns `None`.
- `audit_fact_consistency()` detects `external_source_url is None` and gracefully degrades to `status='partial'` with `reason='no external corroboration source URL available'`.

This behavior is completely intentional: our auditor does not guess external brand facts out of thin air. When no external source link is declared by the brand, fact consistency cannot be verified, and the skill honestly reports `status: "partial"`.

---

## Final Decision & Action Taken

- **Decision Branch**: **Branch A** (External cause / expected fail-closed contract).
- **Code Action**: No source code modifications needed. Diagnostic logging in `skill_invocation.py` reverted completely.
- **Repo State**: Working tree clean outside `field-research/`.
