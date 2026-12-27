---
name: audit-orchestrator
description: Audits a website's AI discoverability (why a brand is missing, uncited, or misrepresented by AI assistants) and on-site engagement. Runs crawl/render, freshness/corroboration, engagement, and identity-clarity checks against a live URL or saved HTML file, producing a schema-validated JSON report with prioritized fixes. Use when asked to audit a site's SEO, schema.org, or AI-readiness.
license: MIT
compatibility: Python 3.10+ with packages in requirements.txt. Live URL mode requires outbound HTTP/HTTPS; offline mode (--html-file) works with no network access. Optional local Chrome/Chromium binary enables full-confidence render-gap checks.
metadata:
  author: krnike96
  version: "1.1.0"
---

# Brand AI-Readiness Audit

Run this skill from its own directory (all paths below are relative to this skill folder). Every runtime dependency module is bundled under `scripts/_vendor/`, so this skill works completely standalone.

## When to use
Use when asked to audit a website's AI discoverability (why a brand is missing, uncited, or misrepresented by AI assistants) and on-site engagement (why visitors who arrive bounce without engaging).

## Inputs
- `url` (required): website URL or domain, e.g. `https://example.com` or `example.com`.
- Optional flags:
  - `--html-file PATH`: **offline mode** (use `-` to read HTML from stdin). Skips all outbound network requests — ideal for sandboxed/web environments or local HTML snapshots.
  - `--robots-file PATH`: optional saved `robots.txt` to evaluate the full AI-crawler access matrix (`OAI-SearchBot`, `GPTBot`, `Claude-SearchBot`, `ClaudeBot`, `PerplexityBot`, `GrokBot`, `Googlebot`, `Google-Extended`, etc.) offline or when WAF-blocked.
  - `--max-pages N` (default `15`): cap sample pages crawled beyond homepage.
  - `--timeout SEC` (default `8`): per-request HTTP timeout.
  - `--budget N` (default `40`): total HTTP request budget (strictly respects `robots.txt`).
  - `--user-agent STR`: custom User-Agent string.
  - `--no-wayback`: skip Wayback Machine CDX lookup.
  - `--pretty`: pretty-print JSON output.
  - `--check-deps`: verify required Python packages are installed and exit.

## Procedure
1. **Check dependencies** (first run in a new environment):
   ```bash
   python3 scripts/run_audit.py --check-deps
   ```
   If it exits non-zero, install the minimal runtime packages:
   ```bash
   pip install -r requirements.txt
   ```
   (If outbound internet / PyPI is unavailable, tell the user which packages are missing rather than looping.)
2. **Run the audit**:
   - **Live URL mode (preferred when network is available):**
     ```bash
     python3 scripts/run_audit.py <url>
     ```
   - **Offline HTML mode (no network needed):**
     ```bash
     python3 scripts/run_audit.py <url> --html-file <path-or-dash> [--robots-file robots.txt]
     ```
   - Stdout contains **ONLY** the JSON report (diagnostics go to stderr). Exit code `0` = success; non-zero = read the error from stderr.
   - If shell execution is unavailable but Python imports work, use:
     `from run_audit import run_audit; report = run_audit("<url>")` (or pass `html="<html>..."`).
3. **Interpret and present**:
   - If the caller explicitly asked for raw JSON, return stdout verbatim.
   - If advising a human user, summarize `audit_confidence`, clearly call out any limitations (`F-ACCESS-001` WAF/DNS/`robots.txt` blocks, `confidence: "low"` static-heuristic CSR findings without a headless browser, or `sitemap_orphan` partial-sample caveats), and turn the top findings into concrete, prioritized next steps. Never claim a blocked or offline-skipped check passed.

## Output
JSON matching `references/report_schema.json` (see `references/example_report.json`). Schema validation runs automatically before returning. See `references/agent_notes.md` for environment-specific caveats.
