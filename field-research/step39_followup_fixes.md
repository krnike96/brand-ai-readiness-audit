# Step 39 — Tier 2 Orphan Noise, Sitemap Budget Reserve & Wikidata JSON

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Fixes
1. **Tier 2 `internal_link_orphan` noise** (`legacy_url_discovery.py`, `skill_invocation.py`, `report_builder.py`)
   - Kept full extracted same-host links from sample pages for **Tier 1 (`sitemap_orphan`)** only via `tier1_known_links`.
   - Kept **Tier 2 (`internal_link_orphan`)** scoped to actual crawled sample page URLs (`crawled_internal_links`) and capped its finding confidence at `"low"`.
2. **Sitemap index budget starvation** (`robots_sitemap.py`, `crawl_orchestration.py`)
   - Added `MAX_TOP_LEVEL_SITEMAPS = 3`, `MAX_SUB_SITEMAPS = 3`, and `reserve_requests`.
   - `crawl_orchestration.py` reserves budget for sample page crawling so giant sitemap indexes (like Apple's) cannot exhaust the run before fetching pages.
3. **Wikidata JSON entity matching** (`entity_corroborator.py`, `fact_consistency.py`)
   - Live re-test of `apple.com` revealed `http://www.wikidata.org/entity/Q312` redirects to `Special:EntityData/Q312.json` on generic `Accept` headers, causing HTML `<title>`/`<h1>` matching to return `False` and emit a false `high` severity `F-ENT-001`.
   - Added JSON label/alias extraction for Wikidata EntityData payloads in both `entity_corroborator.py` and `fact_consistency.py`.

## Live Re-Test Results
- **`apple.com`** (`--max-pages 6 --budget 20`, **13s**): Crawled **7 full pages**, matched Wikidata `Q312` cleanly, **zero false `F-ENT-001`**. Only finding: `F-STALE-001` (`confidence: "low"`, 194 sitemap URLs across 7 crawled pages).
- **`python.org`** (`--max-pages 8 --budget 25`, **13s**): Bogus 84 `internal_link_orphan` URLs **gone**. Only 3 real findings remain (`F-ROB-001`, `F-ENG-001`, `F-ID-001`).
- **`books.toscrape.com`** (`--max-pages 6 --budget 20`, **22s**): Bogus 71 `internal_link_orphan` URLs **gone**. Only 4 findings remain (`F-ROB-001`, `F-SCH-001`, `F-ENG-001`, `F-ID-001`).

## Verification
- `pytest`: **190 passed, 6 deselected** (offline suite green).
- `ruff` & `mypy`: verified clean on all changed Step 39 files.
- Rebuilt `brand-ai-readiness-audit-submission.zip` (**77 KB** — well under 50 MB).
