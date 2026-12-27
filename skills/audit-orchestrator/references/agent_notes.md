# Notes for the invoking agent

This report includes a `confidence` field on each finding and an
overall `audit_confidence` field. Keep these environment behaviors in
mind when interpreting the output:

- **GEO / AI crawler findings (`F-GEO-`):**
  - `F-GEO-001` (`high`): AI **search/citation** bots (`OAI-SearchBot`,
    `ChatGPT-User`, `Claude-SearchBot`, `Claude-User`, `PerplexityBot`,
    `GrokBot`, `Googlebot`, `Applebot`) are blocked in `robots.txt`. This
    directly hurts live citations and AI referral traffic.
  - `F-GEO-002` (`medium`): AI **training/control** tokens (`GPTBot`,
    `ClaudeBot`, `Google-Extended`, `Applebot-Extended`, `CCBot`,
    `Bytespider`, `Meta-ExternalAgent`, `Amazonbot`) are blocked. Treat
    this as a deliberate policy trade-off, not automatically a bug.
  - `F-GEO-003` (`medium`, `confidence: "low"`): optional `/llms.txt`
    file is absent (an emerging convention, not required).
- **WAF and verified AI bots (`F-ACCESS-001`):** This audit uses an
  unverified HTTP client and strictly respects `robots.txt`. A WAF
  block does **not** prove ChatGPT, Gemini, Perplexity, or Grok are
  blocked (they use verified IP/rDNS allowlists or pre-crawled search
  indexes). When blocked, advise the user to check WAF verified-bot
  allowlists or pass `--html-file` / `--robots-file` for offline
  analysis.
- **Headless browser availability:** Without local Chrome/Chromium,
  `F-CSR-` findings use a static heuristic marked `confidence: "low"`.
- **Unlinked sitemap URLs (`F-STALE-001`):** `sitemap_orphan` results
  reflect a bounded crawl sample — present them for review, not as
  confirmed dead pages.
- **Offline mode:** When run with `--html-file` (and optionally
  `--robots-file`), outbound network requests are skipped and
  `audit_confidence` is capped at `"medium"`.
- **Schema validation:** `run_audit.py` validates output against the
  Pydantic `AuditReport` model matching `references/report_schema.json`
  before returning.
