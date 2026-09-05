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
2. Run it with the target URL as its sole argument:
   - **If you have a code-execution or subprocess tool available**,
     prefer subprocess execution — it runs the audit in an isolated
     process, which is the more robust default:
     `python3 scripts/run_audit.py <url>`. Capture standard output
     only — it contains ONLY the final JSON report, no other text. A
     non-zero exit code means the audit failed; read the error message
     from standard error, not standard output.
   - **If subprocess/shell execution is unavailable but you can import
     and call Python functions directly**, use:
     `from run_audit import run_audit; report = run_audit("<url>")`,
     which returns the report as a Python dict.
   - If you are unsure which your environment supports, attempt
     subprocess execution first; if that tool is unavailable to you,
     fall back to the direct import.
3. `run_audit.py` internally sequences the discoverability, freshness,
   engagement, and identity-clarity checks in a fixed, deterministic
   order. Do not attempt to modify, re-run partially, or reorder any
   part of this — call the script or function once, with only the
   target URL, and use its complete output.
4. Return the resulting report to the requester as-is. Do not
   summarize, truncate, or reformat it unless explicitly asked.

## Output
A JSON object matching the schema in
`references/report_schema.json`: `site`, `audited_at`, `summary`
(counts by severity), and `findings` (each with `id`, `title`,
`severity`, `evidence`, `suggested_action`). Schema validation happens
automatically inside `run_audit.py` before it returns — you do not
need to validate the output yourself. See
`references/agent_notes.md` for a few environment-specific behaviors
worth knowing before interpreting the report (e.g. what a low-
confidence rendering-related finding means in a sandboxed
environment).
