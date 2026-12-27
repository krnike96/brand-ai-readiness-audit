---
name: identity-clarity-audit
description: Audits a website for brand and product entity disambiguation — missing Organization/sameAs markup where name collision is plausible, and product category signals that rely on marketing copy instead of structured data. Use when diagnosing category or entity misclassification by AI assistants.
license: MIT
compatibility: Requires network access (outbound HTTP/HTTPS); Python 3.10+; packages from requirements.txt.
allowed-tools: http-fetch python-subprocess
---

# Identity & Clarity Audit

## When to use
Use either **standalone** on a single URL to inspect brand and product
category disambiguation signals, or **via `audit-orchestrator`** as part
of a full brand AI-readiness audit.

## Standalone usage
```bash
python3 scripts/run_skill.py <url> [--timeout 8] [--pretty]
```
Outputs JSON with `entity_disambiguation` results. Diagnostics go to
stderr.

## Inputs
- Standalone: target URL or domain.
- Orchestrated: per-page URL, already-fetched HTML, and its
  `ClassificationResult`.

## Procedure
`scripts/entity_disambiguation.py`'s `audit_entity_disambiguation()`:
1. Extracts a brand name from `Organization`/`Brand`-typed JSON-LD
   (including `@graph` blocks) and flags whether it is short/generic
   enough for plausible name collision (coarse length/pattern heuristic,
   not full NLP).
2. Checks for disambiguating schema (`sameAs`, `address`,
   `foundingDate`) alongside that brand name.
3. On product-classified pages, checks whether category assignment uses
   structured data (`Product.category` or `BreadcrumbList` with 2+
   levels) rather than relying solely on unstructured marketing copy.

## Output
Raw diagnostic results (`EntityDisambiguationResult`). When run via
`audit-orchestrator`, these become `F-ID-` findings capped at `medium`
severity as proactive entity-quality recommendations rather than hard
defects.
