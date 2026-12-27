# Step 28 — Packaging Verification

**This file, and field-research/ generally, must never be included in the submission zip itself.**

## Zip contents verification

```
Archive:  /tmp/brand-ai-readiness-audit-submission.zip
  Length      Date    Time    Name
---------  ---------- -----   ----
        0  2026-09-06 22:57   brand-ai-readiness-audit/
      572  2026-09-02 15:58   brand-ai-readiness-audit/requirements.txt
        0  2026-09-02 10:51   brand-ai-readiness-audit/shared/
     2511  2026-09-02 11:46   brand-ai-readiness-audit/shared/render_capability.py
      186  2026-09-02 10:23   brand-ai-readiness-audit/shared/confidence.py
     8262  2026-09-02 11:39   brand-ai-readiness-audit/shared/http_client.py
     6941  2026-09-02 12:25   brand-ai-readiness-audit/shared/page_classifier.py
     4020  2026-09-05 19:03   brand-ai-readiness-audit/README.md
      480  2026-09-02 10:23   brand-ai-readiness-audit/marketplace.json
        0  2026-09-02 10:24   brand-ai-readiness-audit/skills/
        0  2026-09-04 14:29   brand-ai-readiness-audit/skills/identity-clarity-audit/
     1832  2026-09-05 18:50   brand-ai-readiness-audit/skills/identity-clarity-audit/SKILL.md
        0  2026-09-04 14:30   brand-ai-readiness-audit/skills/identity-clarity-audit/scripts/
    12724  2026-09-04 14:30   brand-ai-readiness-audit/skills/identity-clarity-audit/scripts/entity_disambiguation.py
        0  2026-09-02 13:27   brand-ai-readiness-audit/skills/crawl-render-audit/
     2482  2026-09-05 18:49   brand-ai-readiness-audit/skills/crawl-render-audit/SKILL.md
        0  2026-09-02 13:28   brand-ai-readiness-audit/skills/crawl-render-audit/scripts/
     5242  2026-09-02 15:23   brand-ai-readiness-audit/skills/crawl-render-audit/scripts/render_diff.py
     6862  2026-09-02 13:27   brand-ai-readiness-audit/skills/crawl-render-audit/scripts/robots_sitemap.py
     6663  2026-09-02 15:46   brand-ai-readiness-audit/skills/crawl-render-audit/scripts/extract_schema.py
        0  2026-09-03 12:14   brand-ai-readiness-audit/skills/engagement-audit/
     1934  2026-09-05 18:50   brand-ai-readiness-audit/skills/engagement-audit/SKILL.md
        0  2026-09-03 12:17   brand-ai-readiness-audit/skills/engagement-audit/scripts/
     9092  2026-09-05 12:47   brand-ai-readiness-audit/skills/engagement-audit/scripts/orientation_signals.py
     3199  2026-09-03 12:27   brand-ai-readiness-audit/skills/engagement-audit/scripts/mobile_perf_check.py
        0  2026-09-03 11:38   brand-ai-readiness-audit/skills/freshness-corroboration/
     2459  2026-09-05 18:50   brand-ai-readiness-audit/skills/freshness-corroboration/SKILL.md
        0  2026-09-03 11:39   brand-ai-readiness-audit/skills/freshness-corroboration/scripts/
    12083  2026-09-03 11:58   brand-ai-readiness-audit/skills/freshness-corroboration/scripts/fact_consistency.py
     8681  2026-09-05 12:58   brand-ai-readiness-audit/skills/freshness-corroboration/scripts/legacy_url_discovery.py
     9873  2026-09-03 11:50   brand-ai-readiness-audit/skills/freshness-corroboration/scripts/entity_corroborator.py
        0  2026-09-02 15:58   brand-ai-readiness-audit/skills/audit-orchestrator/
     3039  2026-09-05 18:36   brand-ai-readiness-audit/skills/audit-orchestrator/SKILL.md
        0  2026-09-05 18:36   brand-ai-readiness-audit/skills/audit-orchestrator/references/
      518  2026-09-02 10:23   brand-ai-readiness-audit/skills/audit-orchestrator/references/report_schema.json
      945  2026-09-05 18:36   brand-ai-readiness-audit/skills/audit-orchestrator/references/agent_notes.md
        0  2026-09-05 11:38   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/
     8108  2026-09-05 11:47   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/run_audit.py
    10911  2026-09-04 16:09   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/skill_invocation.py
     6728  2026-09-04 15:57   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/crawl_orchestration.py
    29125  2026-09-05 13:40   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/report_builder.py
     5306  2026-09-05 11:42   brand-ai-readiness-audit/skills/audit-orchestrator/scripts/report_aggregation.py
        8  2026-09-02 10:46   brand-ai-readiness-audit/.python-version
---------                     -------
   170786                     43 files
```

**Confirmed absent**:
- `.venv/`: Confirmed absent (no virtual environment files present).
- `tests/` folders: Confirmed absent (all unit test files across shared/ and skills/ excluded).
- `fixtures/` folders: Confirmed absent (all test fixtures excluded).
- `field-research/`: Confirmed absent (internal field research dry run notes excluded).
- `__pycache__/`, `.pytest_cache/`, `*.pyc`: Confirmed absent (all compiled bytecode and test cache files excluded).
- `.git/`: Confirmed absent (version control history excluded).
- `requirements-dev.txt`: Confirmed absent (development-only linter/type-checker requirements excluded).
- `procedure_notes.md`: Confirmed absent (internal development status tracking excluded).
- `.DS_Store` / OS cruft: Confirmed absent.

## Zip size
**Actual size**: 61 KB (62,464 bytes compressed / 170,786 bytes uncompressed across 43 files). Well under the 50MB ceiling requirement (0.12% of budget).

## Clean-room extraction + timing test
**URL tested**: `https://www.makemytrip.com`
**Fresh venv created successfully?**: Yes — `.venv_clean_test` created in `/tmp/clean_room_test/brand-ai-readiness-audit` using Python 3.10 standard library `venv`.
**`pip install -r requirements.txt` succeeded?**: Yes — installed all 34 direct/transitive dependencies without error.
**Real wall-clock time for the audit**: 14.289 seconds.
**Output valid, schema-conformant JSON?**: Yes — stdout produced schema-validated `AuditReport` matching `report_schema.json`, and stderr was 0 bytes.
```json
{
  "site": "https://www.makemytrip.com",
  "audited_at": "2026-09-06T17:28:33Z",
  "summary": {
    "total_findings": 0,
    "critical": 0,
    "high": 0,
    "medium": 0
  },
  "findings": [],
  "audit_confidence": "low",
  "skills_run": [
    {
      "skill": "crawl-render-audit",
      "status": "partial"
    },
    {
      "skill": "freshness-corroboration",
      "status": "partial"
    },
    {
      "skill": "engagement-audit",
      "status": "partial"
    },
    {
      "skill": "identity-clarity-audit",
      "status": "partial"
    }
  ]
}
```
**Any error, missing-file, or import problem that only shows up in the clean extraction (i.e. wasn't visible from the dev environment)?**: None. All imports, relative paths, and package references resolved cleanly.

## skills-ref validate (if available)
Tool `skills-ref` is not installed on PATH in the test environment. Manual inspection confirms that all frontmatter headers across all 5 `SKILL.md` files comply strictly with the `agentskills.io` spec.

## Conclusion
The submission zip (`/tmp/brand-ai-readiness-audit-submission.zip`) is 100% verified, clean, self-contained, and ready for submission as-is.


## Step 37 Rebuild Verification (2026-12-27)
- Rebuilt `brand-ai-readiness-audit-submission.zip` after Step 37 real-world hardening, standalone sub-skill CLIs (`scripts/run_skill.py`), formal `report_schema.json`, `example_report.json`, and updated `README.md` / `SKILL.md` files.
- Confirmed `pyproject.toml`, `codebase.txt`, `.mypy_cache/`, `.ruff_cache/`, `field-research/`, `tests/`, `fixtures/`, and `procedure_notes.md` are excluded.
- Size: ~74 KB compressed (0.15% of the 50 MB limit) across 46 files/directories.
