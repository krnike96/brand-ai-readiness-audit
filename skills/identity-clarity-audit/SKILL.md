---
name: identity-clarity-audit
description: Audits a website for brand and product entity disambiguation — missing Organization/sameAs markup where name collision is plausible, and product category signals that rely on marketing copy instead of structured data. Use when diagnosing category or entity misclassification by AI assistants.
license: MIT
compatibility: Python 3.10+ with packages in requirements.txt. Live URL mode requires outbound HTTP/HTTPS; offline mode (--html-file) works with no network access.
metadata:
  author: krnike96
  version: "1.1.0"
---

# Identity & Clarity Audit

Self-contained skill (runtime helpers bundled under `scripts/_vendor/`). Run commands relative to this skill directory.

## Usage
Check dependencies first if needed (`pip install -r requirements.txt`), then run:
```bash
# Live URL
python3 scripts/run_skill.py <url> [--timeout 8] [--pretty]

# Offline HTML (no network required; use - for stdin)
python3 scripts/run_skill.py <url> --html-file <path-or-dash> [--pretty]
```

## What it checks
`scripts/entity_disambiguation.py`:
1. Extracts brand name from `Organization`/`Brand` JSON-LD (including `@graph`) and flags short/generic names where collision is plausible (coarse heuristic, not full NLP).
2. Checks for disambiguating schema (`sameAs`, `address`, `foundingDate`).
3. On product-classified pages, checks for structured category data (`Product.category` or `BreadcrumbList` with 2+ levels) vs descriptive copy only.

## Output
JSON with `entity_disambiguation`. Treat findings as proactive entity-quality recommendations rather than hard defects.
