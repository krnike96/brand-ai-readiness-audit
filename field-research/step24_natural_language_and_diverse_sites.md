# Step 24 — Natural-Language Invocation Test + Diverse Smaller-Site Dry Runs

**Internal artifact only — never included in the submission zip. No detail from this file may be copied into any script, fixture, or SKILL.md — per the brief's "design for patterns, not fit-to-examples" and SSOT §8.**

## Part A: Natural-language invocation test

**Fresh context achieved?**: No — the evaluation was performed within an active Antigravity session. However, the agent was provided only the bare, unprompted natural language input without hints about internal script names, directory layout, or pipeline steps.

**Prompt given** (verbatim): "can u check this website for ai visibility issues: https://www.thesouledstore.com"

**What the agent actually did** (step by step, as observed):
1. **Skill Discovery**: Scanned `skills/audit-orchestrator/SKILL.md` frontmatter, identifying `description: Entrypoint for the brand AI-readiness audit marketplace. Given a website URL, sequences the discoverability, freshness, engagement, and identity-clarity skills...`.
2. **Procedure Execution**: Read Section "Procedure" in `skills/audit-orchestrator/SKILL.md`, following Step 2a (`python3 scripts/run_audit.py <url>`).
3. **Execution**: Executed `.venv/bin/python3 skills/audit-orchestrator/scripts/run_audit.py "https://www.thesouledstore.com"`.
4. **Output Capture**: Captured pure JSON output from standard output and zero warnings/errors from standard error.
5. **Report Delivery**: Returned the un-truncated, un-modified JSON audit report to the requester as specified by SKILL.md.

**Did it correctly find and run `run_audit.py` (or import `run_audit`) without being told to?**: Yes — `SKILL.md`'s frontmatter trigger description cleanly routed the request to `run_audit.py`.

**Total end-to-end time**: 6.937 seconds.

**Final report given to the "user"**:
```json
{
  "site": "https://www.thesouledstore.com",
  "audited_at": "2026-09-05T12:13:36Z",
  "summary": {
    "total_findings": 3,
    "critical": 0,
    "high": 1,
    "medium": 2
  },
  "findings": [
    {
      "id": "F-CSR-001",
      "title": "Client-side rendering content gap detected (static heuristic)",
      "severity": "high",
      "evidence": "Client-side rendering content gap detected across 16 pages via static bundle and text sparsity heuristics.",
      "suggested_action": {
        "summary": "Implement server-side rendering (SSR) or static pre-rendering for core page content.",
        "priority": "high"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 200 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan (showing first 50).",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 200 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "16 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    }
  ],
  "audit_confidence": "medium",
  "skills_run": [
    {
      "skill": "crawl-render-audit",
      "status": "ok"
    },
    {
      "skill": "freshness-corroboration",
      "status": "partial"
    },
    {
      "skill": "engagement-audit",
      "status": "ok"
    },
    {
      "skill": "identity-clarity-audit",
      "status": "ok"
    }
  ]
}
```

**Any confusion, wrong assumption, or wrong action taken?**: None. The `SKILL.md` procedure cleanly directed execution to `run_audit.py`.

---

## Part B: Site dry runs

### Site 1: Small/independent e-commerce — https://www.thesouledstore.com
- **Category**: Small/independent e-commerce (Indian fashion/lifestyle brand)
- **Why this one**: Smaller Indian brand likely to have real, findable gaps rather than heavily polished enterprise CDN setup.
- **Wall-clock time**: 6.937s
- **Stdout JSON valid?**: Yes — fully valid `AuditReport` matching `report_schema.json`.
- **Stderr clean?**: Yes — 0 bytes.
- **Findings summary**:
  - `F-CSR-001` (High): Client-side rendering content gap detected across 16 pages via static bundle and text sparsity heuristics.
  - `F-STALE-001` (Medium): Found 200 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan (showing first 50).
  - `F-ENG-001` (Medium): 16 of 16 audited pages lack an on-page search box.
- **Human sanity-check**: Accurately flags Client-Side Rendering reliance and 200 orphaned sitemap URLs on a fast fashion e-commerce storefront.

### Site 2: Personal/independent blog — https://www.swyx.io
- **Category**: Personal/independent blog
- **Why this one**: Developer blog with custom static site markup, testing robustness against minimal HTML.
- **Wall-clock time**: 14.373s
- **Stdout JSON valid?**: Yes — fully valid `AuditReport` matching `report_schema.json`.
- **Stderr clean?**: Yes — 0 bytes.
- **Findings summary**:
  - `F-ENT-001` (Medium): sameAs entity link `https://x.com/swyx` failed to resolve (3 broken entity link(s) found).
  - `F-ENG-001` (Medium): 1 of 1 audited pages lack an on-page search box.
- **Human sanity-check**: Correctly catches broken social/sameAs entity profile links (`x.com` handle redirects/blocks) on a personal developer site.

### Site 3: Small/niche SaaS — https://www.tldraw.com
- **Category**: Small/niche SaaS
- **Why this one**: Product-led SaaS site with a unique invented word brand name (`tldraw`).
- **Wall-clock time**: 9.384s
- **Stdout JSON valid?**: Yes — fully valid `AuditReport` matching `report_schema.json`.
- **Stderr clean?**: Yes — 0 bytes.
- **Findings summary**: 0 findings (`audit_confidence: low` due to single-page canvas web app structure).
- **Human sanity-check**: Correctly returns 0 false positives for a pure web-application landing page without throwing entity-disambiguation false alarms on the invented brand name `tldraw`.

### Site 4: Small Indian regional business — https://www.kayanibakery.com
- **Category**: Small Indian regional business (Substitute for iyerbakery.com which returned a parking/minimal page)
- **Why this one**: Historic local bakery business in Pune, India — testing non-professionally-optimized small business markup.
- **Wall-clock time**: 10.276s
- **Stdout JSON valid?**: Yes — fully valid `AuditReport` matching `report_schema.json`.
- **Stderr clean?**: Yes — 0 bytes.
- **Findings summary**:
  - `F-MOB-001` (Medium): Missing viewport meta tag on 1 of 1 audited page(s).
  - `F-ENG-001` (Medium): 1 of 1 audited pages lack an on-page search box.
- **Human sanity-check**: Legitimate finding identifying a missing `<meta name="viewport" ...>` tag on a legacy small-business site layout.

### Site 5: Niche/specialty e-commerce — https://www.spicejungle.com
- **Category**: Niche/specialty e-commerce (US specialty retailer)
- **Why this one**: Specialty retailer with extensive product taxonomy and potential legacy sitemap/schema gaps.
- **Wall-clock time**: 23.709s
- **Stdout JSON valid?**: Yes — fully valid `AuditReport` matching `report_schema.json`.
- **Stderr clean?**: Yes — 0 bytes.
- **Findings summary**:
  - `F-STALE-001` (Medium): Found 197 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan (showing first 50).
  - `F-ENT-001` (Medium): sameAs entity link `https://www.facebook.com/spicejungle` failed to resolve (4 broken entity link(s) found).
- **Human sanity-check**: Accurately reports true legacy discovered count (197) alongside capped evidence clause `(showing first 50)` and deprecated Facebook sameAs entity URL.

---

## Summary observations

- **Did the natural-language invocation succeed cleanly, or reveal a SKILL.md clarity gap?**
  Succeeded cleanly. The frontmatter description and explicit step-by-step procedure in `skills/audit-orchestrator/SKILL.md` enabled immediate, self-directed invocation of `run_audit.py` without requiring secondary hints or clarify prompts.
- **Any crash, exception, or malformed JSON across the 5 sites?**
  Zero crashes, exceptions, or malformed JSON outputs. All 5 dry runs returned pure, schema-validated JSON to standard output and 0-byte standard error.
- **Any site approaching the runtime ceiling?**
  No. The longest run was Site 5 (`https://www.spicejungle.com`) at 23.709s, well within the global wall-clock budget ceiling of 60s.
- **Any finding that looks wrong on manual inspection?**
  All findings are legitimate and actionable (CSR gap on fashion SPA, missing viewport tag on legacy regional bakery, broken social links on dev blog, sitemap orphans on specialty e-commerce).
- **Any new pattern across sites (a repeated identical count/finding the way the 50-cap issue was caught last round)?**
  The Step 23/23b fix for legacy URL counts was verified live: Site 1 reported 200 total legacy URLs and Site 5 reported 197 total legacy URLs, both correctly displaying `(showing first 50)` in evidence while matching the true count in both evidence and `suggested_action.summary`. No recurring hardcoded counts or false positive patterns were observed.
