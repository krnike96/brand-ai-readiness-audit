# Brand AI-Readiness Audit Marketplace

An Agent Skill Marketplace that audits a website for the two Round-2
failure modes: **off-site discoverability** (why a brand is missing or
uncited by AI assistants) and **on-site engagement** (why visitors who
arrive don't stay). Given a URL, it produces a single structured
report of findings, each with evidence and a severity, plus prioritized
suggested fixes.

Recommend-only: every check in this marketplace is read-only. Nothing
here modifies a live website, submits forms, or performs any
authenticated or destructive action. robots.txt is respected on every
fetch.

## Skills

- **audit-orchestrator** (entrypoint) — given a URL, crawls the site
  once, runs the 4 detection skills below, composes their findings
  into one report, and validates it against a fixed schema.
- **crawl-render-audit** — off-site discoverability: can a crawler
  reach, render, and extract structured facts from the site's pages?
  Detects client-side-rendering content gaps, missing/incomplete
  Product schema, and robots.txt/sitemap issues.
- **freshness-corroboration** — accuracy and web-wide consensus: are
  the site's facts current, and does the wider web agree? Detects
  stale content still reachable at legacy URLs, broken entity links,
  and facts that conflict with an external corroboration source.
- **engagement-audit** — on-site orientation: can a visitor landing
  mid-journey on a deep page find what they came for? Checks only
  externally observable structural signals (breadcrumbs, on-page
  search, heading clarity, mobile viewport support) — never attempts
  to test personalization or session behavior, which can't be
  verified from outside a site.
- **identity-clarity-audit** — a proactive quality check for brand and
  category ambiguity: could this brand or product be confused with
  something else? Checks for generic/collision-prone brand names
  without disambiguating schema, and product categories that rely on
  marketing copy instead of structured data.

## How the entrypoint composes them

`audit-orchestrator/scripts/run_audit.py` crawls the site once
(homepage plus a bounded, deterministic sample of pages), runs all 4
skills' scripts against the crawled pages, then composes their raw
results into evidence-and-severity-bearing findings. A finding only
reaches high/critical severity when at least two independent signals
agree — a single weak signal is reported, if at all, at reduced
severity and explicitly marked lower-confidence. The final report is
deduplicated, given an overall confidence score reflecting how much of
the audit completed cleanly, and validated against the fixed schema
before being returned.

## Usage

Callable either as a subprocess:

```bash
python3 skills/audit-orchestrator/scripts/run_audit.py <url>
```

which prints the JSON report to stdout, or as a direct Python import:

```python
from run_audit import run_audit
report = run_audit("<url>")
```

## Output

A single JSON report: `site`, `audited_at`, a `summary` of finding
counts by severity, and a `findings` array (each with `id`, `title`,
`severity`, `evidence`, `suggested_action`, plus `confidence` and
`source_skill`), an overall `audit_confidence`, and a `skills_run`
summary. See `skills/audit-orchestrator/references/report_schema.json`
for the exact schema.

## Finding ID prefixes

Each finding's `id` is prefixed by the skill and concern that produced
it, so a reader can trace any finding back to its source without
needing `source_skill` parsed separately:

| Prefix | Meaning |
|---|---|
| `F-ROB-` | crawl-render-audit — robots.txt / sitemap issues |
| `F-CSR-` | crawl-render-audit — client-side-rendering content gaps |
| `F-SCH-` | crawl-render-audit — structured data (schema) issues |
| `F-STALE-` | freshness-corroboration — reachable legacy/orphaned URLs |
| `F-ENT-` | freshness-corroboration — broken or mismatched entity links |
| `F-FRESH-` | freshness-corroboration — stale content corroborated by a mismatched fact |
| `F-ENG-` | engagement-audit — on-site orientation signals |
| `F-MOB-` | engagement-audit — mobile viewport / page-weight proxies |
| `F-ID-` | identity-clarity-audit — brand/category ambiguity |
| `F-ACCESS-` | audit-orchestrator — the site itself could not be crawled at all |

## Notes

- Runs in a plain Python 3.10+ environment. A local headless-browser
  binary is used opportunistically by crawl-render-audit for
  higher-confidence rendering checks when available, and the
  marketplace degrades gracefully — never silently — to a
  lower-confidence static-analysis fallback when it isn't, which is
  expected in a sandboxed runtime.
- Detection thresholds were informed by testing against a diverse set
  of real, live websites across several categories (e-commerce, SaaS,
  blogs, news/media, corporate) rather than tuned to any specific
  example, per the brief's guidance to design for patterns that
  generalize rather than fit to examples.
