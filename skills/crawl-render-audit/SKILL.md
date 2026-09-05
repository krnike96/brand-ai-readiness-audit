---
name: crawl-render-audit
description: Audits a website's off-site discoverability by checking whether crawlers can reach, render, and extract structured facts from its pages. Detects client-side-rendering blank shells, missing or invalid schema.org structured data, and robots.txt/sitemap issues. Use when diagnosing why a brand is absent or under-cited in AI assistant answers.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; optional local headless-browser binary for full-confidence render checks.
allowed-tools: http-fetch python-subprocess
---

# Crawl & Render Audit

## When to use
Use as part of a full brand AI-readiness audit to check whether
crawlers can reach, render, and extract structured facts from a
website's pages — the off-site discoverability half of the audit.
Not intended to be invoked standalone; it is called by
audit-orchestrator's run_audit.py as part of the full pipeline.

## Inputs
- A target domain and a shared HTTP client (for robots.txt/sitemap
  discovery).
- Per audited page: the page's URL, its already-fetched HTML, and its
  ClassificationResult (from shared/page_classifier.py).

## Procedure
1. `scripts/robots_sitemap.py`'s `audit_robots_and_sitemap()` fetches
   and parses robots.txt, discovers declared or conventional
   sitemaps, and harvests candidate page URLs (capped, bounded
   recursion into sitemap indexes).
2. `scripts/render_diff.py`'s `audit_render_gap()` probes for local
   headless-render capability first; if available, compares
   static-vs-rendered visible text to detect client-side-rendering
   content gaps at high confidence; if unavailable, falls back to a
   static-only heuristic (bundle size + text sparsity) at lower
   confidence. A finding is only ever raised when two independent
   signals agree, never from a single weak signal alone.
3. `scripts/extract_schema.py`'s `audit_structured_data()` extracts
   JSON-LD, microdata, and RDFa via extruct, and — only for pages
   already classified as `product` — checks Product schema
   completeness (name + offers/price). Missing-schema findings are
   never raised on non-product pages.

## Output
Raw diagnostic results (SitemapResult, RenderDiffResult,
SchemaExtractionResult) consumed by audit-orchestrator's
report_builder.py, which turns them into F-ROB-/F-CSR-/F-SCH- prefixed
findings in the final audit report. This skill's own scripts never
construct Finding objects or assign severity directly.
