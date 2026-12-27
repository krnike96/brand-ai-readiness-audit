---
name: engagement-audit
description: Audits a website's on-site orientation for visitors landing mid-journey, using externally observable structural signals — breadcrumbs, on-page search, heading clarity, visible pricing, and mobile viewport/HTML weight. Use when diagnosing why visitors arriving from AI answers bounce without engaging.
license: MIT
compatibility: Python 3.10+ with packages in requirements.txt. Live URL mode requires outbound HTTP/HTTPS; offline mode (--html-file) works with no network access.
metadata:
  author: krnike96
  version: "1.1.0"
---

# Engagement Audit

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
1. `scripts/orientation_signals.py`:
   - Breadcrumbs via `BreadcrumbList` schema (including `@graph`), explicit breadcrumb markers (`aria-label`, `id`, `class`, `itemtype`), or non-header `<nav><ol>` lists.
   - Static on-page search `<input>` presence.
   - H1-to-URL word overlap (handling ID-suffixed URLs).
   - Price visibility in visible text only (excluding `<script>`, `<style>`, `<noscript>`, `<template>`).
2. `scripts/mobile_perf_check.py`: viewport meta tag presence and raw HTML byte weight against a 500 KB threshold.

Does not test personalization, referral-context retention, or client-side session behavior.

## Output
JSON with `orientation` and `mobile_perf`. Note when advising users that JS-rendered search overlays or dynamic pricing won't appear in static HTML.
