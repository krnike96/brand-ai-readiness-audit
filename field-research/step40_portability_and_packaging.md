# Step 40 — Full Portability, Self-Contained Bundles & Harness Packaging

**Internal progress log (excluded from submission zip via `.zipignore`).**

## Changes Made
1. **Self-contained standalone skill bundles** (`scripts/sync_bundles.py`)
   - Vendored `shared/` (plus `__init__.py`) into `skills/<name>/scripts/_vendor/shared/` for all 5 skills.
   - Vendored `robots_sitemap.py` into `freshness-corroboration/scripts/_vendor/`.
   - Vendored all 9 detection modules into `audit-orchestrator/scripts/_vendor/`.
   - Added slim runtime-only `requirements.txt` (5 packages) inside every skill directory.
   - Updated `sys.path` wiring in `audit-orchestrator` scripts, `legacy_url_discovery.py`, and all 4 `run_skill.py` entrypoints to resolve `_vendor/` automatically when copied standalone.
   - Verified all 5 skills execute cleanly when copied in total isolation to `/tmp/isolated_skill_test/` with zero repo root or sibling folders.
2. **Offline `--html-file <path>` / stdin (`-`) mode**
   - Added offline mode to `run_audit.py` and all 4 `run_skill.py` CLIs using a no-network `_OfflineHttpClient` stub so sandboxed/web environments can analyze saved or pasted HTML without outbound HTTP.
   - Capped `audit_confidence` at `"medium"` in offline mode so single-file audits never masquerade as full live crawls.
3. **Native plugin & marketplace manifests**
   - Added `plugin.json` (Antigravity native plugin manifest).
   - Added `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` (Claude Code plugin marketplace).
   - Verified standard `skills/<name>/SKILL.md` layout for `skills.sh` (`npx skills add krnike96/brand-ai-readiness-audit --skill ...`), Codex, OpenCode, Cursor, Gemini CLI, and Hermes Agent.
4. **`SKILL.md` & `README.md` cleanup**
   - Removed non-standard `allowed-tools: http-fetch python-subprocess` across all 5 `SKILL.md` files.
   - Fixed mixed `cwd` paths in `audit-orchestrator/SKILL.md` so every command is relative to its own skill directory.
   - Added `metadata:` (`author`, `version`) and honest live/offline `compatibility:` strings.
   - Rewrote `README.md` with copy-paste install commands for `skills.sh` / `npx skills add`, Claude Code `/plugin`, Antigravity, Claude Web zip, and plain Python CLI.
5. **Release zip**
   - Built `dist/audit-orchestrator.zip` (single top-level `audit-orchestrator/SKILL.md` folder for Claude Web / GitHub Releases; `dist/` added to `.gitignore`).
   - Rebuilt `../brand-ai-readiness-audit-submission.zip` (includes plugin manifests and `_vendor/` bundles; well under 50 MB).

## Verification
- `python3 scripts/sync_bundles.py --check`: in sync.
- Isolated `/tmp/` standalone execution test: all 5 skills passed.
- `pytest`: **193 passed, 6 deselected**.
- `ruff` & `mypy`: verified clean on modified/new files.
