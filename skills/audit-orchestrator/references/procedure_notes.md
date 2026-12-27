# Implementation status (internal development tracking only)

This document is purely for the development team's own history and
is never read by an invoking agent — nothing here is referenced from
SKILL.md. See `agent_notes.md` for the details actually relevant to
using this skill.

## Done (Steps 17-20)
- Entrypoint contract: subprocess + direct-import calling conventions,
  stdout discipline (JSON only), clear exit codes and error messages.
- URL validation (scheme, netloc, bare-domain normalization).
- Step 18: crawl orchestration — fetch homepage + a bounded sample of
  pages, classify each via `page_classifier.py`.
- Step 19: per-skill invocation — call all 4 skills' scripts against
  each crawled page with defensively-handled per-skill execution.
- Step 20: finding aggregation, deduplication (exact title + source_skill),
  worst-status-wins `audit_confidence` computation, final Pydantic schema
  validation (`AuditReport`), global wall-clock budget enforcement with
  crawl-phase check.

## Done (Step 37 — Real-World Hardening)
- Fixed `orientation_signals.py` breadcrumb detection (ordinary `<ul>`
  navbars no longer falsely count as breadcrumbs; added `aria-label`/`id`/
  `itemtype` markers and `@graph` JSON-LD `BreadcrumbList` support).
- Fixed `orientation_signals.py` price visibility check to inspect
  visible text only (excluding `<script>`, `<style>`, `<noscript>`,
  `<template>`).
- Fixed `fact_consistency.py` brand extraction to prefer `Organization`/
  `Brand` schema and `og:site_name`, falling back to a cleaned `<title>`
  brand segment instead of raw marketing taglines.
- Fixed `skill_invocation.py` + `legacy_url_discovery.py` to extract
  real same-host `<a href>` links from crawled sample pages (using
  `removeprefix("www.")`, not `lstrip("www.")`), normalize URLs
  (fragment/trailing slash/`www.`), support `enable_wayback=False`, and
  reword `F-STALE-001` honestly as unlinked sitemap/legacy URLs.
- Fixed `report_builder.py`: multi-page static-heuristic `F-CSR-001`
  now emits `confidence="low"`; `F-FRESH-001` without stale metadata
  uses accurate title `"Cross-source brand/fact mismatch detected"`;
  `F-ACCESS-001` distinguishes explicit `Disallow` vs unreachable/WAF
  `robots.txt`.
- Improved `shared/http_client.py` (detailed `robots.txt` failure
  reasons, clean default User-Agent), `robots_sitemap.py` (HTTP 410
  parity, gzipped `.xml.gz` support, same-site filtering), and
  `crawl_orchestration.py` (`www.` fallback on DNS/network/TLS error
  only — never on WAF block or `robots.txt` disallow).
- Replaced dead `shared/confidence.py` stub with a real helper reused
  by `report_aggregation.py`.
- Added standalone `scripts/run_skill.py` CLI entrypoints for all 4
  sub-skills and updated all 5 `SKILL.md` files for genuine standalone
  + agentic usability.
- Replaced example-only `references/report_schema.json` with a formal
  JSON Schema matching `AuditReport` and added
  `references/example_report.json`.
- Added safe optional CLI flags on `run_audit.py` (`--max-pages`,
  `--timeout`, `--budget`, `--user-agent`, `--no-wayback`, `--pretty`,
  `--check-deps`).
- Added `pyproject.toml` (`pytest` offline defaults with `live`/`browser`
  markers, `ruff`, `mypy`) and regression tests in
  `skills/audit-orchestrator/tests/test_real_world_hardening.py`.
- Rebuilt and verified submission zip (`brand-ai-readiness-audit-submission.zip`).

## Done (Step 38 — Live 5-Site Audit Bug Fixes)
- Fixed `F-ENT-001` false positives (`skipped_robots`, `budget_exhausted`, `blocked` mapped to `unverifiable_*` instead of `broken`), deduplicated `sameAs` findings by URL, and added per-run `same_as_cache` (sped up `adobe.com` 27s -> 12s).
- Added homepage internal-link crawl fallback when no sitemap exists.
- Fixed storefront homepage misclassification in `shared/page_classifier.py`.
- Separated DNS/network errors from WAF blocks in `F-ACCESS-001`.
- Excluded benign "not applicable" freshness reasons from penalizing `audit_confidence` and `skills_run` (`adobe.com`, `python.org`, `books.toscrape.com` now reach `audit_confidence: "high"`).
- Added crawled page count + `(partial sample)` note to `sitemap_orphan` `F-STALE-001` evidence.
- Re-tested live on all 5 sites and logged unbiased before/after results (including the remaining Tier 2 `internal_link_orphan` noise and Apple sitemap budget starvation) in `field-research/step38_live_test_fixes.md`.

## Done (Step 39 — Tier 2 Orphan Noise, Sitemap Budget Reserve & Wikidata JSON)
- Separated Tier 1 `tier1_known_links` (full extracted same-host links from sample pages) from Tier 2 `crawled_internal_links` (actual crawled sample page URLs only) in `legacy_url_discovery.py` and `skill_invocation.py`, and capped `internal_link_orphan` confidence at `"low"` in `report_builder.py`.
  - Live result: `python.org` dropped bogus 84 `internal_link_orphan` URLs (now 3 clean findings); `books.toscrape.com` dropped bogus 71 `internal_link_orphan` URLs (now 4 clean findings).
- Added `MAX_TOP_LEVEL_SITEMAPS=3`, `MAX_SUB_SITEMAPS=3`, and `reserve_requests` in `robots_sitemap.py`, wired from `crawl_orchestration.py` so huge sitemap indexes cannot starve page crawling.
  - Live result: `apple.com` on `--budget 20` crawled **7 full pages** in 13s instead of exhausting the budget inside the sitemap loop.
- Added Wikidata `Special:EntityData/Q....json` parsing in `entity_corroborator.py` and `fact_consistency.py` after `apple.com`'s live run exposed content-negotiated JSON redirects causing a false `F-ENT-001` ("Mismatched entity sameAs link") on `Q312`.
  - Live result: `apple.com` false `F-ENT-001` completely gone (only low-confidence `F-STALE-001` remaining).
- Added 3 regression tests (`190 passed, 6 deselected` offline).

## Done (Step 40 — Portability, Standalone Bundles & Plugin Manifests)
- Added `scripts/sync_bundles.py` to vendor `shared/` and detection scripts into each skill's `scripts/_vendor/` folder + slim runtime `requirements.txt` in all 5 skills.
- Added offline `--html-file` / stdin (`-`) mode to `run_audit.py` and all 4 `run_skill.py` entrypoints (capping offline `audit_confidence` at `"medium"`).
- Added native `plugin.json` (Antigravity), `.claude-plugin/plugin.json`, and `.claude-plugin/marketplace.json` (Claude Code).
- Cleaned up all 5 `SKILL.md` frontmatters/paths (removed non-standard `allowed-tools`, unified relative paths).
- Rewrote `README.md` with free install instructions for `skills.sh`, Claude Code, Antigravity, Codex, OpenCode, Hermes Agent, Claude Web zip, and plain Python.
- Verified all 5 skills run cleanly when isolated in `/tmp/` and built `dist/audit-orchestrator.zip` (single top-level folder).

## Done (Step 41 — Top-Level JSON-LD Page Classification Fix)
- Replaced raw substring matching for `product:json_ld_schema` in `shared/page_classifier.py` with `_extract_top_level_jsonld_types()` so nested `Product` markers (e.g. `NewsArticle.isPartOf` subscription paywall schema) do not misclassify articles as products.
- Added `article:json_ld_schema` and `article:og_type` signals.
- Re-synced `_vendor/` bundles across all 5 skills, added 2 general regression tests, rebuilt release zips, and verified live on `thehindu.com` and `adobe.com`.

## Done (Step 42 — GEO AI-Crawler Audit, /llms.txt & Verified-Bot WAF Guidance)
- Executed in 6 small local commits (`bc9820e` -> `ae3311d` + docs commit).
- Added AI-crawler `robots.txt` access matrix (`F-GEO-001` search/citation bots, `F-GEO-002` training/control tokens), budget-aware `/llms.txt` check (`F-GEO-003`), smarter WAF `F-ACCESS-001` verified-bot guidance, and `--robots-file` offline support.
- Verified live across 8 sites (exact match against raw `bbc.com`/`thehindu.com` `robots.txt`, `stripe.com` 69 KB `/llms.txt`, `adobe.com` 403 `/llms.txt`, `nytimes.com` WAF guidance) and `201 passed, 6 deselected` offline.
