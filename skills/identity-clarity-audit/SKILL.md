---
name: identity-clarity-audit
description: Audits a website for brand and product entity disambiguation — missing Organization/sameAs markup where name collision is plausible, and product category signals that rely on marketing copy instead of structured data. Use when diagnosing category or entity misclassification by AI assistants.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+.
allowed-tools: http-fetch python-subprocess
---

# Identity & Clarity Audit

## When to use
Use as part of a full brand AI-readiness audit to check for brand and
product entity/category ambiguity — a proactive-quality check
distinct from the other three skills' hard-defect detection. Called
by audit-orchestrator's run_audit.py; not intended for standalone use.

## Inputs
Per audited page: URL, already-fetched HTML, and its
ClassificationResult.

## Procedure
`scripts/entity_disambiguation.py`'s
`audit_entity_disambiguation()`:
1. Extracts a brand name from Organization/Brand-typed structured
   data and assesses whether it's short/generic enough that name
   collision with an unrelated entity is plausible (a documented,
   deliberately coarse length/pattern heuristic, not real NLP).
2. Checks for disambiguating schema (sameAs, address, foundingDate)
   alongside that brand name.
3. For product-classified pages, checks whether category assignment
   uses real structured data (a schema.org category property or
   genuine BreadcrumbList markup) versus relying solely on
   descriptive marketing copy with no structured backing.

## Output
Raw diagnostic results (EntityDisambiguationResult) consumed by
audit-orchestrator's report_builder.py, built into F-ID- prefixed
findings capped at medium severity by default — this is a proactive/
quality signal, not a hard defect, per design.
