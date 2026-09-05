---
name: engagement-audit
description: Audits a website's on-site orientation for visitors landing mid-journey, using only externally observable structural signals — breadcrumbs, on-page search, heading clarity, mobile viewport support. Use when diagnosing why visitors who arrive from an AI assistant's answer bounce without engaging.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+.
allowed-tools: http-fetch python-subprocess
---

# Engagement Audit

## When to use
Use as part of a full brand AI-readiness audit to check whether a
visitor landing mid-journey on a deep page can orient quickly — the
on-site engagement half of the audit. Called by audit-orchestrator's
run_audit.py; not intended for standalone use.

## Inputs
Per audited page: URL, already-fetched HTML, and its
ClassificationResult.

## Procedure
1. `scripts/orientation_signals.py`'s `audit_orientation_signals()`
   checks externally observable structural signals only: breadcrumb
   presence (schema-first, visible-text fallback), on-page search
   input presence, heading-to-URL word-overlap (with fallback
   handling for ID-suffixed URL patterns), and price visibility on
   product pages without interaction.
2. `scripts/mobile_perf_check.py`'s `audit_mobile_perf()` checks
   viewport meta tag presence and raw HTML page weight against a
   deliberately generous threshold.

This skill does NOT attempt to test personalization, referral-context
retention, or session-based behavior — these are unfalsifiable from a
black-box external audit and are explicitly out of scope by design.

## Output
Raw diagnostic results (OrientationSignals, MobilePerfResult)
consumed by audit-orchestrator's report_builder.py, aggregated across
all audited pages into F-ENG-/F-MOB- prefixed findings, each capped at
a severity appropriate to how directly observable and how corroborated
across pages the underlying signal is.
