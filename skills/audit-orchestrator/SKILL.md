---
name: audit-orchestrator
description: Entrypoint for the brand AI-readiness audit marketplace. Given a website URL, sequences the discoverability, freshness, engagement, and identity-clarity skills, aggregates their findings into one structured report, and validates it against the fixed output schema. Use this skill to run a full audit of a site.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; optional local headless-browser binary for full-confidence render checks.
allowed-tools: http-fetch python-subprocess
---

# Brand AI-Readiness Audit — Entrypoint

## When to use
Use this skill when asked to audit a website's AI discoverability
(why a brand is missing, uncited, or misrepresented by AI assistants)
and on-site engagement (why visitors who arrive don't stay). Given a
single URL or domain, this skill produces one structured audit report.

## Inputs
- `url` (required): a single website URL or domain, e.g.
  `https://example.com` or `example.com` (a bare domain is
  automatically normalized to `https://`).

## Procedure
1. Locate this skill's `scripts/run_audit.py`.
2. Run it with the target URL as its sole argument, using whichever
   of the following your environment supports:
   - **Subprocess execution**: run
     `python3 scripts/run_audit.py <url>` and capture its standard
     output. Standard output contains ONLY the final JSON report — no
     other text. A non-zero exit code means the audit failed; read the
     error message from standard error.
   - **Direct Python import**: `from run_audit import run_audit`, then
     call `run_audit("<url>")`, which returns the report as a Python
     dict directly.
3. Do not modify, re-run partially, or reorder any step described in
   `references/procedure_notes.md` — the script's internal ordering is
   fixed and deterministic by design.
4. Return the resulting report to the requester as-is. Do not
   summarize, truncate, or reformat it unless explicitly asked.

## Output
A JSON object matching the schema in
`references/report_schema.json`: `site`, `audited_at`, `summary`
(counts by severity), and `findings` (each with `id`, `title`,
`severity`, `evidence`, `suggested_action`). See
`references/procedure_notes.md` for the current implementation status.
