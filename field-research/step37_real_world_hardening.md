# Step 37 — Real-World Hardening & True Standalone Skill Marketplace

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Goals
Make the `brand-ai-readiness-audit` skill marketplace genuinely usable,
honest about confidence and limitations, more resilient on real-world
websites (while strictly respecting `robots.txt`), and standalone-invocable
at every skill level.

## Changes Implemented

### 1. Detection accuracy fixes
- `skills/engagement-audit/scripts/orientation_signals.py`
  - Ordinary `<ul>` navigation menus inside `<nav>` no longer count as breadcrumbs.
  - Added explicit `aria-label`, `id`, `class`, `itemtype` breadcrumb marker checks.
  - Added `@graph` JSON-LD `BreadcrumbList` extraction.
  - Non-header/non-footer `<nav><ol>` lists still count as semantic breadcrumbs.
  - `_check_key_fact_visibility` strips `<script>`, `<style>`, `<noscript>`, and `<template>` before matching `PRICE_REGEX`.
- `skills/freshness-corroboration/scripts/fact_consistency.py`
  - Extracts `og:site_name` alongside structured `Organization`/`Brand` names and only falls back to a cleaned `<title>` brand segment when no explicit brand signal exists.
- `skills/audit-orchestrator/scripts/skill_invocation.py` & `skills/freshness-corroboration/scripts/legacy_url_discovery.py`
  - Extracts real same-host `<a href>` links from crawled sample pages (using `removeprefix("www.")`).
  - Normalizes URLs (fragment, trailing slash, `www.`) during orphan comparisons.
  - Added `enable_wayback: bool = True` toggle (`--no-wayback`).
- `skills/audit-orchestrator/scripts/report_builder.py`
  - Multi-page static-heuristic `F-CSR-001` now reports `confidence="low"` instead of `"high"`.
  - `F-STALE-001` reworded honestly as unlinked sitemap/legacy URLs (`confidence="low"` for `sitemap_orphan`).
  - `F-FRESH-001` without stale date metadata now uses title `"Cross-source brand/fact mismatch detected"`.
  - `F-ACCESS-001` distinguishes explicit `robots.txt` `Disallow` vs unreachable/WAF-blocked `robots.txt` and includes `fetch_reason`.

### 2. Crawl & sitemap resilience
- `shared/http_client.py`: detailed `robots.txt` unreachable reasons (WAF 403/429, HTTP status, timeout, network/TLS error, budget exhausted) and clean default User-Agent string (removed placeholder GitHub URL).
- `skills/crawl-render-audit/scripts/robots_sitemap.py`: HTTP `410` parity with `404`, gzipped sitemap decompression (`.xml.gz`), same-host filtering (`www.` equivalence), and set-based deduplication.
- `skills/audit-orchestrator/scripts/crawl_orchestration.py`: `www.` fallback on DNS/network/TLS failures only (never on WAF block or `robots.txt` disallow), `fetch_reason` captured on `CrawledPage`, and configurable `max_sample_pages`.

### 3. True standalone & agentic marketplace
- Added standalone `scripts/run_skill.py` CLI entrypoints for all 4 sub-skills (`crawl-render-audit`, `freshness-corroboration`, `engagement-audit`, `identity-clarity-audit`).
- Updated all 5 `SKILL.md` files and `references/agent_notes.md`: dependency check step, standalone usage, and guidance for interpreting confidence and caveats instead of blindly dumping raw JSON.
- Replaced example-only `references/report_schema.json` with a formal JSON Schema matching `AuditReport`; moved sample output to `references/example_report.json`.
- Added optional CLI flags to `run_audit.py`: `--max-pages`, `--timeout`, `--budget`, `--user-agent`, `--no-wayback`, `--pretty`, `--check-deps`.

### 4. Hygiene, config & tests
- Implemented `shared/confidence.py` and reused it in `report_aggregation.py`.
- Added `pyproject.toml` (`pytest` `pythonpath = ["."]`, `--import-mode=importlib`, default `-m "not live and not browser"`, `ruff`, `mypy`).
- Marked 5 live-network tests (`@pytest.mark.live`) and 1 local Chromium test (`@pytest.mark.browser`).
- Added `skills/audit-orchestrator/tests/test_real_world_hardening.py` (15 regression tests).
- Updated `.zipignore` to exclude `pyproject.toml`, `codebase.txt`, `.mypy_cache/`, `.ruff_cache/`.

## Verification
- `pytest`: **181 passed, 6 deselected** (100% offline green).
- `ruff check` on all 14 modified/new files: **All checks passed**.
- `mypy` on all modified/new source files (with `--explicit-package-bases --follow-imports=silent`): **0 errors**.
- Clean-room zip extraction + `--check-deps` + all 4 `run_skill.py --help` + `example_report.json` schema validation: verified below.
- Submission zip: rebuilt after README update; well under the 50 MB limit (~74 KB compressed).
- `Brand_AI_Readiness_Audit_SSOT.docx`: left untouched as the original hackathon spec.
