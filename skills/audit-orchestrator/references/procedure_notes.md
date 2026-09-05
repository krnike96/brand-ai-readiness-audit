# Implementation status (internal tracking, not agent-facing)

This document tracks what `run_audit.py` currently does versus what
remains, for the development team's own reference — an invoking agent
does not need to read this file to use the skill correctly.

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
  crawl-phase check. The `_placeholder_notice` field has been removed.

## Architectural Notes & Scope Limitations
- Wall-clock budget enforcement checks elapsed time after crawling (`CRAWL_PHASE_BUDGET_SECONDS = 90`). If exceeded, skill invocation is skipped to avoid breaching the overall ceiling (`GLOBAL_AUDIT_BUDGET_SECONDS = 270`). Mid-skill-invocation cancellation is not implemented within `skill_invocation.py` internals.

## Known environment constraints (from Adobe team briefing)
- Grading environment is a sandboxed Python runtime; Playwright is
  unlikely to be available, and a headless browser binary
  (`render_capability.py`'s probe) should be expected to report
  unavailable by default, not as an edge case.
- Invocation mechanism (subprocess vs. direct import) was not
  specified by Adobe; `run_audit.py` supports both.
- Audit runtime target is < 5 minutes end-to-end (agent response
  time, not narrowly target-site latency).
