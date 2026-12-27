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
