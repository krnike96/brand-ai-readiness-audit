# Step 41 — General Top-Level JSON-LD Page Classification Fix

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Root Cause (found via 14-site isolated benchmark)
In `shared/page_classifier.py`, `product:json_ld_schema` used raw substring matching (`'"@type"' in stext and '"Product"' in stext`). Any publisher or news site implementing Google's standard Subscribe with Google / Reader Revenue Manager markup nests `isPartOf: {"@type": ["CreativeWork", "Product"]}` inside a `NewsArticle` JSON-LD block. Combined with a subscription/article currency mention matching `PRICE_REGEX`, news articles were misclassified as `product` pages and emitted false `high`/`high` `F-SCH-001` findings.

## Fix (general, standards-based — zero site-specific logic)
- Added `_extract_top_level_jsonld_types()` in `shared/page_classifier.py` to parse JSON-LD and collect **only top-level (and direct `@graph`) entity `@type` values**, ignoring nested sub-objects.
- Added `article:json_ld_schema` (matching `Article`, `NewsArticle`, `BlogPosting`, `TechArticle`, `ScholarlyArticle`, `OpinionNewsArticle`, `ReportageNewsArticle`, `Report`) and `article:og_type` (`og:type="article"`).
- Added 2 regression tests in `shared/tests/test_page_classifier.py`.
- Re-synced all 5 standalone `_vendor/` bundles via `scripts/sync_bundles.py`.
- Rebuilt `dist/audit-orchestrator.zip` and `../brand-ai-readiness-audit-submission.zip`.
