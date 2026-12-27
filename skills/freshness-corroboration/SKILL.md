---
name: freshness-corroboration
description: Audits whether a website's facts are current and corroborated by the wider web. Detects unlinked sitemap or legacy URLs, broken or unresolved entity sameAs links (including Wikidata JSON), and facts conflicting with Wikipedia/Wikidata sources. Use when diagnosing why an AI assistant repeats outdated or conflicting brand facts.
license: MIT
compatibility: Python 3.10+ with packages in requirements.txt. Live URL mode requires outbound HTTP/HTTPS; offline mode (--html-file) works with no network access for on-page extraction.
metadata:
  author: krnike96
  version: "1.1.0"
---

# Freshness Corroboration

Self-contained skill (runtime helpers bundled under `scripts/_vendor/`). Run commands relative to this skill directory.

## Usage
Check dependencies first if needed (`pip install -r requirements.txt`), then run:
```bash
# Live URL
python3 scripts/run_skill.py <url> [--expected-name "Brand"] [--timeout 8] [--budget 20] [--no-wayback] [--pretty]

# Offline HTML (no network required; use - for stdin)
python3 scripts/run_skill.py <url> --html-file <path-or-dash> [--expected-name "Brand"] [--pretty]
```

## What it checks
1. `scripts/legacy_url_discovery.py`: tiered discovery for unlinked URLs (sitemap URLs absent from navigation, crawled-page orphans, Wayback CDX API unless `--no-wayback`) with URL normalization.
2. `scripts/entity_corroborator.py`: validates `sameAs` links, distinguishes confirmed `broken` links from `unverifiable_robots`/`unverifiable_budget`/`unverifiable_waf`, handles Wikidata `Special:EntityData` JSON, and extracts `dateModified`/meta freshness signals.
3. `scripts/fact_consistency.py`: extracts brand/product/price facts (preferring `Organization`/`Brand` schema and `og:site_name` over a cleaned `<title>` brand segment) and compares against resolved Wikipedia/Wikidata sources.

## Output
JSON with `entity_corroboration`, `fact_consistency`, and `legacy_url_discovery`. Present `sitemap_orphan` URLs as candidates to review (not confirmed dead pages) and never report `unverifiable_*` `sameAs` links as broken.
