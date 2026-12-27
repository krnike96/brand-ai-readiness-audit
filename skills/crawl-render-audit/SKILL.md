---
name: crawl-render-audit
description: Audits a website's off-site discoverability by checking whether crawlers can reach, render, and extract structured facts from its pages. Detects client-side-rendering blank shells, missing or invalid schema.org structured data, and robots.txt/sitemap issues. Use when diagnosing why a brand is absent or under-cited in AI assistant answers.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; packages from requirements.txt; optional local headless-browser binary for full-confidence render checks.
allowed-tools: http-fetch python-subprocess
---

# Crawl & Render Audit

## When to use
Use either **standalone** on a single URL to inspect crawlability,
rendering, and structured data, or **via `audit-orchestrator`** as part
of a full multi-page brand AI-readiness audit.

## Standalone usage
```bash
python3 scripts/run_skill.py <url> [--timeout 8] [--budget 20] [--pretty]
```
Outputs JSON with `sitemap`, `render_diff`, and `schema_extraction`
results. Diagnostics go to stderr.

## Inputs
- Standalone: target URL or domain.
- Orchestrated: target domain, shared `HttpClient`, and per-page URL,
  HTML, and `ClassificationResult` (from `shared/page_classifier.py`).

## Procedure
1. `scripts/robots_sitemap.py`'s `audit_robots_and_sitemap()` fetches
   and parses `robots.txt` (treating 404/410 as absent), discovers
   declared or conventional sitemaps (including `.xml.gz` gzipped
   sitemaps), filters to same-site hosts, and harvests candidate page
   URLs (capped, 1-level index recursion).
2. `scripts/render_diff.py`'s `audit_render_gap()` probes for local
   headless-render capability first; if available, compares
   static-vs-rendered visible text at `confidence: "high"`; if
   unavailable, falls back to a static-only heuristic (bundle size +
   text sparsity) at `confidence: "low"`.
3. `scripts/extract_schema.py`'s `audit_structured_data()` extracts
   JSON-LD, microdata, and RDFa via `extruct`, and — only for pages
   classified as `product` — checks `Product` schema completeness
   (`name` + `offers`/`price`).

## Output
Raw diagnostic results (`SitemapResult`, `RenderDiffResult`,
`SchemaExtractionResult`). When run via `audit-orchestrator`, these are
composed into `F-ROB-`, `F-CSR-`, and `F-SCH-` findings. Remind users
that static-heuristic CSR findings are lower-confidence and should be
verified in a real browser.
