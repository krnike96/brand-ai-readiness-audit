# Implementation status (internal tracking, not agent-facing)

This document tracks what `run_audit.py` currently does versus what
remains, for the development team's own reference — an invoking agent
does not need to read this file to use the skill correctly.

## Done (Step 17)
- Entrypoint contract: subprocess + direct-import calling conventions,
  stdout discipline (JSON only), clear exit codes and error messages.
- URL validation (scheme, netloc, bare-domain normalization).

## Remaining (tracked for Steps 18-20)
- Step 18: crawl orchestration — fetch homepage + a bounded sample of
  pages, classify each via `page_classifier.py`.
- Step 19: per-skill invocation — call all 4 skills' scripts against
  each crawled page with correctly-wired arguments.
- Step 20: finding aggregation, deduplication, `audit_confidence`
  computation, final Pydantic schema validation, global wall-clock
  budget enforcement. Remove the `_placeholder_notice` field from
  `run_audit.py`'s output once this lands.

## Known environment constraints (from Adobe team briefing)
- Grading environment is a sandboxed Python runtime; Playwright is
  unlikely to be available, and a headless browser binary
  (`render_capability.py`'s probe) should be expected to report
  unavailable by default, not as an edge case.
- Invocation mechanism (subprocess vs. direct import) was not
  specified by Adobe; `run_audit.py` supports both.
- Audit runtime target is < 5 minutes end-to-end (agent response
  time, not narrowly target-site latency).
