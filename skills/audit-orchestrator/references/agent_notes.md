# Notes for the invoking agent

This report includes a `confidence` field on each finding and an
overall `audit_confidence` field. A few things worth knowing when
interpreting them:

- This skill runs in a sandboxed Python environment where a headless
  browser binary is often unavailable. When that's the case, rendering-
  related findings are still produced, but at `confidence: "low"` via
  a static-content heuristic rather than a real rendered-DOM
  comparison — this is expected behavior, not a sign of a broken
  audit.
- The audit enforces its own internal time budget and will return a
  report reflecting whatever was completed if a site is unusually slow
  to crawl, rather than exceeding your overall response time. A lower
  `audit_confidence` value can reflect this, among other partial-
  completion causes.
- Schema validation happens automatically before this script returns
  — you do not need to re-validate the output.
