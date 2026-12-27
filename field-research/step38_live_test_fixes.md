# Step 38 — Live 5-Site Audit Bug Fixes & Before/After Verification

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Root Causes Found in Live 5-Site Test
1. **`F-ENT-001` false positives (`apple.com`, `adobe.com`, `stripe.com`)**: `entity_corroborator.py` treated `skipped_robots` (LinkedIn/Facebook/Twitter disallows), `blocked`, and `budget_exhausted` identically to HTTP 404, emitting `confidence: "high"` broken-link findings and counting duplicate URLs across pages.
2. **1-page audits without sitemaps (`python.org`, `books.toscrape.com`)**: `crawl_orchestration.py` had no fallback when `sitemap_result.discovered_page_urls` was empty.
3. **Storefront homepage misclassification (`books.toscrape.com`)**: `shared/page_classifier.py` tagged the root storefront homepage (`All products | Books to Scrape`) as `product`.
4. **Misleading `F-ACCESS-001` wording on DNS/network errors**: local `NameResolutionError` was still framed as a WAF/anti-bot block.
5. **Permanent `audit_confidence: "medium"` cap**: `freshness-corroboration` always counted benign "no Wikipedia sameAs available" / "no legacy evidence" states as partial failures.
6. **Sample-size opacity on `F-STALE-001`**: `sitemap_orphan` findings didn't state how many pages were actually crawled.

## Fixes Implemented
- `skills/freshness-corroboration/scripts/entity_corroborator.py`: added `SameAsCheck.check_status` (`resolved` | `broken` | `unverifiable_robots` | `unverifiable_budget` | `unverifiable_waf`) and optional per-run `same_as_cache`.
- `skills/audit-orchestrator/scripts/skill_invocation.py`: shared per-run `same_as_cache` across all crawled pages (fetches each unique `sameAs` URL once per audit).
- `skills/audit-orchestrator/scripts/report_builder.py`: `F-ENT-001` only reports confirmed `broken` links (deduplicated by URL); `F-ACCESS-001` separates DNS/network errors from WAF blocks; `F-STALE-001` includes crawled page count and `(partial sample)` note for `sitemap_orphan`.
- `skills/audit-orchestrator/scripts/crawl_orchestration.py`: homepage internal-link crawl fallback when no sitemap yields URLs (excludes non-page extensions, fragments, external hosts).
- `shared/page_classifier.py`: root path without explicit `product:json_ld_schema`/`product:og_type` is not classified as a single `product` page.
- `skills/audit-orchestrator/scripts/report_aggregation.py` & `run_audit.py`: benign "not applicable" reasons no longer count as execution failures in `audit_confidence` or `skills_run`.
- `skills/audit-orchestrator/tests/test_real_world_hardening.py`: added 6 Step 38 regression tests.
- `skills/audit-orchestrator/tests/test_skill_invocation.py`: updated 2 mock assertions for `same_as_cache`.

## Unbiased Before vs After Live Comparison

| Site | Before | After | Verdict |
|---|---|---|---|
| `apple.com` (`--max-pages 6 --budget 20`) | 1 finding: false `F-ENT-001` (Wikidata Q312 + 4 others, `confidence: high`), `audit_confidence: medium` | **0 findings**, `audit_confidence: low`, all 4 skills `partial` (honest — sitemap loop consumed budget 20) | **False positive fixed**; low budget now reported honestly as incomplete instead of pretending links are broken. |
| `python.org` (`--max-pages 8 --budget 25`) | 2 real findings (`F-ROB-001`, `F-ID-001`), only 1 page crawled, `audit_confidence: medium` | 4 findings (`F-ROB-001`, `F-ID-001`, `F-ENG-001` on 1 article page, plus **84 `internal_link_orphan` URLs**), 9 pages crawled, **`audit_confidence: high`** | Crawl & confidence fixed; **new noisy edge case surfaced:** Tier 2 `internal_link_orphan` flags normal subpage links as "unlinked/legacy URLs" at `confidence: high`. |
| `books.toscrape.com` (`--max-pages 6 --budget 20`) | 4 findings (homepage misclassified as `product`), only 1 page crawled, `audit_confidence: medium` | 5 findings, **7 pages crawled** (homepage no longer `product`), **`audit_confidence: high`**, 5/5 sampled pages flagged `F-SCH-001`/`F-ID-001`, plus **71 `internal_link_orphan` URLs** | Homepage fix & crawl fallback worked; same Tier 2 `internal_link_orphan` noise appeared. |
| `adobe.com` (`--max-pages 10 --budget 35`) | 27s, 7 findings including false `F-ENT-001` (LinkedIn), `audit_confidence: medium` | **12s (2.25× faster)**, 6 findings (**no false `F-ENT-001`**), **`audit_confidence: high`**, `F-STALE-001` shows `(partial sample)` | Clear win across speed, accuracy, and confidence. |
| `stripe.com` (`--max-pages 8 --budget 25`) | 29s, 4 findings including false `F-ENT-001` (Twitter), `audit_confidence: medium` | 28s, 3 findings (**no false `F-ENT-001`**), `F-STALE-001` shows `(partial sample)`, `audit_confidence: medium` | False positive fixed; remaining findings are legit. |

## Verification
- `pytest`: **187 passed, 6 deselected** (offline suite green).
- `ruff check` on all changed Step 38 files: clean after fixing `SIM114`, `SIM102`, `PIE810`.
- `mypy` on all changed Step 38 source files: clean.

## Known Remaining Follow-Ups
1. Tier 2 `internal_link_orphan` treats subpage links absent from the homepage nav as "unlinked/legacy URLs" (`confidence: high`) — should be toned down or removed when running on a bounded sample.
2. `apple.com`'s sitemap index list can exhaust small `--budget` values before sampling pages; reserving crawl budget vs sitemap budget would improve coverage on huge enterprise sites.
