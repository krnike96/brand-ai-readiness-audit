# Step 42 — GEO AI-Crawler `robots.txt` Matrix, `/llms.txt` & Honest WAF Guidance

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Motivation
The core intent of this skill is helping **legacy brands** understand why AI search engines and assistants (ChatGPT, Claude, Perplexity, Grok, Gemini, Apple) may fail to crawl or cite them — without confusing an unverified `requests` WAF block with an actual AI-bot block.

## Commits in Step 42
1. `bc9820e` — `feat(geo): parse robots.txt rules for AI search bots and training tokens`
2. `f59db89` — `feat(geo): add budget-aware /llms.txt discovery check`
3. `443a495` — `feat(geo): emit F-GEO-001/002/003 findings and clarify verified-bot WAF guidance`
4. `2b5083a` — `feat(geo): add --robots-file offline AI-crawler audit mode and update SKILL.md docs`
5. `ae3311d` — `test(geo): add AI-crawler, llms.txt, WAF, and offline robots-file tests and sync bundles`
6. Step 42 docs commit (this log + README + `procedure_notes.md`)

## Live 8-Site Verification (isolated `/tmp/geo_live_ao` copy)
- **`bbc.com`** (`conf=high`): Caught exact blocked search bots (`OAI-SearchBot`, `ChatGPT-User`, `Claude-SearchBot`, `PerplexityBot`) as `F-GEO-001` (`high/high`), training tokens as `F-GEO-002` (`medium/high`), and missing `/llms.txt` as `F-GEO-003` (`medium/low`). Verified against raw `robots.txt` (200 OK).
- **`thehindu.com`** (`conf=high`): Caught exact blocked search bots (`OAI-SearchBot`, `ChatGPT-User`, `PerplexityBot`) while correctly keeping `Claude-SearchBot`, `GrokBot`, `Googlebot`, `Applebot` allowed. Verified against raw `robots.txt` (200 OK).
- **`stripe.com`** (`conf=medium`): Live `/llms.txt` returns HTTP 200 (69,770 bytes) — correctly emitted **no** `F-GEO-003`.
- **`adobe.com`** (`conf=high`): `/llms.txt` returns HTTP 403 — correctly emitted **no** false `F-GEO-003` (`checked=False`).
- **`apple.com`** (`conf=medium`) & **`python.org`** (`conf=medium`): Missing `/llms.txt` — emitted `F-GEO-003` (`medium/low`).
- **`nytimes.com`** (`conf=low`) & **`360kovai.com`** (`conf=low`): WAF-blocked — `F-ACCESS-001` clearly explained verified-bot IP/rDNS reality and `--html-file` / `--robots-file` offline fallback.

## Verification
- `python3 scripts/sync_bundles.py --check`: all 5 `_vendor/` bundles in sync.
- `pytest`: **201 passed, 6 deselected** (offline suite green).
- `ruff` & `mypy`: clean.
- Rebuilt `dist/audit-orchestrator.zip` (**65 KB**) and `../brand-ai-readiness-audit-submission.zip` (**156 KB**).
