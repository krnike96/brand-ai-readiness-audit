# Notes for the invoking agent

This report includes a `confidence` field on each finding and an
overall `audit_confidence` field. Keep these environment behaviors in
mind when interpreting the output:

- **Headless browser availability:** In sandboxed Python environments a
  local Chromium/Chrome binary is often unavailable. Rendering-gap
  findings (`F-CSR-`) are still emitted via a static bundle + text
  sparsity heuristic, but marked `confidence: "low"`. Recommend manual
  verification in a real browser before prioritizing large SSR changes.
- **WAF and `robots.txt` fail-safe:** This audit strictly respects
  `robots.txt` and never bypasses anti-bot challenges. If `robots.txt`
  cannot be fetched (e.g. HTTP 403/WAF, 5xx, timeout), the site fails
  closed with `F-ACCESS-001` and `audit_confidence: "low"`. That means
  the site was **not audited**, not that it passed.
- **Unlinked sitemap URLs (`F-STALE-001`):** `sitemap_orphan` results
  mean a sitemap URL was absent from homepage and sampled-page links.
  On large sites that can include valid deep pages outside the crawl
  sample — present these as candidates for review, not confirmed dead
  pages.
- **Time budget:** The audit enforces internal crawl/global wall-clock
  budgets (90s crawl / 270s total) and returns partial results honestly
  rather than hanging.
- **Schema validation:** `run_audit.py` validates output against the
  Pydantic `AuditReport` model matching `report_schema.json` before
  returning.
