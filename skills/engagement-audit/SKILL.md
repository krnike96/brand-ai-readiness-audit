---
name: engagement-audit
description: Audits a website's on-site orientation for visitors landing mid-journey, using only externally observable structural signals — breadcrumbs, on-page search, heading clarity, visible pricing, and mobile viewport/HTML weight. Use when diagnosing why visitors arriving from AI answers bounce without engaging.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; packages from requirements.txt.
allowed-tools: http-fetch python-subprocess
---

# Engagement Audit

## When to use
Use either **standalone** on a single URL to inspect deep-page
orientation and mobile HTML proxies, or **via `audit-orchestrator`** as
part of a full brand AI-readiness audit.

## Standalone usage
```bash
python3 scripts/run_skill.py <url> [--timeout 8] [--pretty]
```
Outputs JSON with `orientation` and `mobile_perf` results. Diagnostics
go to stderr.

## Inputs
- Standalone: target URL or domain.
- Orchestrated: per-page URL, already-fetched HTML, and its
  `ClassificationResult`.

## Procedure
1. `scripts/orientation_signals.py`'s `audit_orientation_signals()`
   checks externally observable structural signals:
   - Breadcrumbs via schema (`BreadcrumbList`, including `@graph`) or
     explicit breadcrumb markers / non-header `<nav><ol>` lists (ordinary
     `<ul>` nav menus are not counted as breadcrumbs).
   - On-page search input presence in static HTML.
   - Heading-to-URL word overlap (handling ID-suffixed URLs).
   - Price visibility in **visible** text (excluding `<script>`,
     `<style>`, `<noscript>`, and `<template>` tags).
2. `scripts/mobile_perf_check.py`'s `audit_mobile_perf()` checks
   viewport meta tag presence and raw HTML byte weight against a 500 KB
   threshold.

This skill does NOT test personalization, referral-context retention,
or client-side session behavior, which cannot be verified externally.

## Output
Raw diagnostic results (`OrientationSignals`, `MobilePerfResult`). When
run via `audit-orchestrator`, these are aggregated into `F-ENG-` and
`F-MOB-` findings. Note when interpreting results that JS-rendered
search overlays or dynamic pricing won't appear in static HTML.
