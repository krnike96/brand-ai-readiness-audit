# Brand AI-Readiness Audit

Portable, read-only **AI Agent Skills** that audit a website for **off-site discoverability** (why a brand is missing, uncited, or misrepresented by AI assistants) and **on-site engagement** (why visitors who arrive bounce without engaging).

Every skill in this repository is **100% self-contained** (runtime helpers bundled under `scripts/_vendor/`), supports both **live URL mode** and **offline HTML mode** (`--html-file`), strictly respects `robots.txt`, and outputs validated JSON.

---

## Install (100% Free)

### `skills.sh` — Claude Code, Codex, OpenCode, Cursor, Gemini CLI, Hermes Agent
```bash
# Install the full audit orchestrator (recommended)
npx skills add krnike96/brand-ai-readiness-audit --skill audit-orchestrator

# Or install globally across all projects (-g)
npx skills add krnike96/brand-ai-readiness-audit --skill audit-orchestrator -g

# Or install individual sub-skills
npx skills add krnike96/brand-ai-readiness-audit --skill crawl-render-audit
npx skills add krnike96/brand-ai-readiness-audit --skill freshness-corroboration
npx skills add krnike96/brand-ai-readiness-audit --skill engagement-audit
npx skills add krnike96/brand-ai-readiness-audit --skill identity-clarity-audit
```

### Claude Code Plugin Marketplace
```text
/plugin marketplace add krnike96/brand-ai-readiness-audit
/plugin install brand-ai-readiness-audit@brand-ai-readiness-audit
```

### Antigravity
Includes a root `plugin.json` manifest and `skills/*/SKILL.md` layout. Clone or copy this repository into `.agents/plugins/brand-ai-readiness-audit` (or `~/.gemini/config/plugins/brand-ai-readiness-audit`), or copy any individual `skills/<name>/` folder directly into `.agents/skills/`.

### Claude Web (`claude.ai`) / Manual ZIP Upload
Download `audit-orchestrator.zip` from the latest **GitHub Release** (or build it locally — see below) and upload it directly as a skill. Because Claude Web sandboxes block outbound internet and runtime `pip install`, use **offline mode** (`--html-file`) with saved/pasted HTML if `extruct`/`pydantic`/`beautifulsoup4` are available in the container.

### Plain Python CLI
```bash
git clone https://github.com/krnike96/brand-ai-readiness-audit.git
cd brand-ai-readiness-audit/skills/audit-orchestrator
pip install -r requirements.txt

# Live URL audit
python3 scripts/run_audit.py https://example.com

# Offline HTML + saved robots.txt audit (no network required; use - for stdin)
python3 scripts/run_audit.py https://example.com --html-file page.html --robots-file robots.txt
```

---

## Skills Included

| Skill | Purpose | Standalone CLI |
|---|---|---|
| **`audit-orchestrator`** *(entrypoint)* | Crawls a site once, runs all 4 checks, deduplicates findings, validates against `references/report_schema.json`, and guides remediation. | `python3 scripts/run_audit.py <url> [--html-file FILE]` |
| **`crawl-render-audit`** | Checks `robots.txt`/sitemaps (incl. `.xml.gz`), CSR rendering gaps (real Chrome if available, static heuristic otherwise), and `Product` schema completeness. | `python3 scripts/run_skill.py <url> [--html-file FILE]` |
| **`freshness-corroboration`** | Checks unlinked sitemap/legacy URLs, `sameAs` links (incl. Wikidata `Special:EntityData` JSON, distinguishing `broken` vs `unverifiable_*`), freshness signals, and cross-source fact consistency. | `python3 scripts/run_skill.py <url> [--html-file FILE]` |
| **`engagement-audit`** | Checks breadcrumbs (`BreadcrumbList` / `@graph` / ARIA / semantic `<nav><ol>`), static search input, H1-to-URL overlap, visible pricing, viewport meta, and HTML weight. | `python3 scripts/run_skill.py <url> [--html-file FILE]` |
| **`identity-clarity-audit`** | Checks `Organization`/`Brand` disambiguating schema (`sameAs`, `address`, `foundingDate`) and structured product category markup vs unstructured copy. | `python3 scripts/run_skill.py <url> [--html-file FILE]` |

---

## Output & Finding IDs

`audit-orchestrator` prints **only** validated JSON to stdout (`references/report_schema.json`, sample in `references/example_report.json`): `site`, `audited_at`, `summary`, `findings`, `audit_confidence`, and `skills_run`.

| Prefix | Source & meaning |
|---|---|
| `F-ROB-` | `crawl-render-audit` — `robots.txt` / sitemap issues |
| `F-GEO-` | `crawl-render-audit` — AI search/citation bot blocks (`F-GEO-001`), training token opt-outs (`F-GEO-002`), optional `/llms.txt` (`F-GEO-003`) |
| `F-CSR-` | `crawl-render-audit` — client-side-rendering content gaps |
| `F-SCH-` | `crawl-render-audit` — structured data (schema) issues |
| `F-STALE-` | `freshness-corroboration` — unlinked sitemap / legacy URLs |
| `F-ENT-` | `freshness-corroboration` — confirmed broken or mismatched `sameAs` links |
| `F-FRESH-` | `freshness-corroboration` — cross-source brand/fact mismatches |
| `F-ENG-` | `engagement-audit` — on-site orientation signals |
| `F-MOB-` | `engagement-audit` — mobile viewport / HTML weight proxies |
| `F-ID-` | `identity-clarity-audit` — brand/category ambiguity |
| `F-ACCESS-` | `crawl-render-audit` — site unreachable, DNS failure, WAF block, or `robots.txt` disallow |

---

## Development & Building Zips

```bash
# Sync canonical shared/ and detection scripts into each skill's _vendor/ folder
python3 scripts/sync_bundles.py
python3 scripts/sync_bundles.py --check

# Run offline test suite (live/browser tests excluded by default)
pytest
pytest -m "live or browser"
```

Build a Claude Web / release zip with a proper single top-level skill directory:
```bash
cd skills && zip -r ../dist/audit-orchestrator.zip audit-orchestrator -x '*/tests/*' '*/__pycache__/*' '*.pyc'
```

## Notes & Limitations
- **Recommend-only & `robots.txt`-compliant:** Never modifies a site, submits forms, or bypasses anti-bot challenges.
- **WAF blocks ≠ AI bot blocks:** Major WAFs allowlist verified AI crawlers (`OAI-SearchBot`, `Claude-SearchBot`, `PerplexityBot`, `Googlebot`) via IP/rDNS verification while blocking unknown HTTP clients. A `F-ACCESS-001` WAF block means this unverified client was blocked — check your WAF verified-bot allowlists or run offline with `--html-file` + `--robots-file`.
- **No bundled browser:** Without Chrome/Chromium on `PATH`, CSR checks fall back to static heuristics marked `confidence: "low"`.
- **Tracking AI referrals:** Once AI search bots can crawl and cite your pages, platforms like ChatGPT append tracking parameters such as `utm_source=chatgpt.com` to outbound links so you can measure referral traffic in your analytics tool.
- **Static HTML scope:** JS-rendered search overlays or dynamic pricing may not appear in static HTML.
- **License:** MIT.
