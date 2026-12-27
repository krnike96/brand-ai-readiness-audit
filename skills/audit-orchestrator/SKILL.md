---
name: audit-orchestrator
description: Entrypoint for the brand AI-readiness audit marketplace. Given a website URL, sequences the discoverability, freshness, engagement, and identity-clarity skills, aggregates their findings into one schema-validated JSON report, and guides interpretation and remediation. Use this skill to run a full AI-readiness audit of a site.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; packages from requirements.txt; optional local headless-browser binary for full-confidence render checks.
allowed-tools: http-fetch python-subprocess
---

# Brand AI-Readiness Audit — Entrypoint

## When to use
Use this skill when asked to audit a website's AI discoverability
(why a brand is missing, uncited, or misrepresented by AI assistants)
and on-site engagement (why visitors who arrive don't stay). Given a
single URL or domain, this skill produces a structured audit report
and helps translate findings into prioritized, site-specific fixes.

## Inputs
- `url` (required): a single website URL or domain, e.g.
  `https://example.com` or `example.com` (bare domains are normalized
  to `https://`).
- Optional CLI flags:
  - `--max-pages N` (default `15`): cap sample pages crawled beyond homepage.
  - `--timeout SEC` (default `8`): per-request HTTP timeout.
  - `--budget N` (default `40`): total HTTP request budget (respects `robots.txt`).
  - `--user-agent STR`: custom User-Agent string.
  - `--no-wayback`: skip Wayback Machine CDX lookup.
  - `--pretty`: pretty-print JSON output.
  - `--check-deps`: verify required Python packages are installed and exit.

## Procedure
1. **Check dependencies** (first run in a new environment):
   Run `python3 skills/audit-orchestrator/scripts/run_audit.py --check-deps`.
   If it exits non-zero, install dependencies from the repo root
   `requirements.txt` (`pip install -r requirements.txt`) before
   running the audit.
2. **Run the audit**:
   - **Preferred (subprocess):**
     `python3 scripts/run_audit.py <url>`
     Stdout contains **ONLY** the JSON report (diagnostics go to
     stderr). Exit code `0` = success; non-zero = read error from stderr.
   - **Direct Python import fallback:**
     `from run_audit import run_audit; report = run_audit("<url>")`
     Returns the report as a JSON-serializable Python `dict`.
3. **Interpret and present**:
   - **If the caller requested raw JSON / programmatic output:** return
     the JSON output verbatim without reformatting.
   - **If advising a human user:** summarize `audit_confidence`, explain
     any caveats (`F-ACCESS-001` WAF/robots blocks, `confidence: "low"`
     static-heuristic CSR checks when no headless browser is installed,
     or unlinked sitemap URLs that may simply be deep pages), and convert
     the highest-severity findings into concrete, prioritized next steps
     tailored to the site. Never invent findings not present in the
     report or imply that a blocked site passed checks.

## Output
A JSON object conforming to `references/report_schema.json` (see
`references/example_report.json` for a sample). Schema validation runs
automatically inside `run_audit.py` before returning. See
`references/agent_notes.md` for environment-specific caveats (headless
browser availability, time budgets, and `robots.txt` fail-safe policy).
