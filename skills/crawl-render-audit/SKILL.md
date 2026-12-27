---
name: crawl-render-audit
description: Audits a website's off-site discoverability by checking whether crawlers can reach, render, and extract structured facts from its pages. Detects client-side-rendering blank shells, missing or invalid schema.org structured data, and robots.txt/sitemap issues. Use when diagnosing why a brand is absent or under-cited in AI assistant answers.
license: MIT
compatibility: Python 3.10+ with packages in requirements.txt. Live URL mode requires outbound HTTP/HTTPS; offline mode (--html-file) works with no network access. Optional local Chrome/Chromium binary enables full-confidence render checks.
metadata:
  author: krnike96
  version: "1.1.0"
---

# Crawl & Render Audit

Self-contained skill (runtime helpers bundled under `scripts/_vendor/`). Run commands relative to this skill directory.

## Usage
Check dependencies first if needed (`pip install -r requirements.txt`), then run:
```bash
# Live URL
python3 scripts/run_skill.py <url> [--timeout 8] [--budget 20] [--pretty]

# Offline HTML / saved robots.txt (no network required; use - for stdin)
python3 scripts/run_skill.py <url> --html-file <path-or-dash> [--robots-file robots.txt] [--pretty]
```

## What it checks
1. `scripts/robots_sitemap.py`: fetches and parses `robots.txt` (treating 404/410 as absent), builds the **AI-crawler access matrix** (search/citation bots vs training/control tokens), checks optional `/llms.txt`, discovers sitemaps (including `.xml.gz`), filters to same-site hosts, and caps sitemap fetches while reserving crawl budget.
2. `scripts/render_diff.py`: uses a local Chrome/Chromium binary when available (`confidence: "high"`); otherwise runs a static bundle + text-sparsity heuristic (`confidence: "low"`).
3. `scripts/extract_schema.py`: extracts JSON-LD, microdata, and RDFa via `extruct`, and validates `Product` schema (`name` + `offers`/`price`) on product pages.

## Output
JSON with `sitemap`, `render_diff`, and `schema_extraction` diagnostics. Remind users that static-heuristic CSR results (`confidence: "low"`) should be verified in a real browser.
