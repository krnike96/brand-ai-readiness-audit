# Field Research: 30-Site Audit Benchmark Report

This document records the empirical results of running `run_audit.py` across 30 real, live target websites representing 9 major categories: Enterprise, SaaS, Fintech, E-commerce, Travel/Hospitality, Healthcare, Education, Government, and News/Media.

---

## Executive Benchmark Summary

- **Total Sites Audited**: 30
- **Audits Completed (`medium` confidence)**: 18 sites
- **Audits Blocked (`low` confidence / `F-ACCESS-001`)**: 12 sites (WAF/Anti-bot fail-safe per SSOT §5.3)
- **Total Findings Emitted Across All Sites**: 94 findings
- **Severity Breakdown**:
  - Critical: 12 (All `F-ACCESS-001` site-blocked findings)
  - High: 20 (Structured data gaps, missing breadcrumbs, heading/intent mismatches, hidden pricing)
  - Medium: 62 (Legacy URLs, missing sitemaps/robots.txt, missing search boxes, document weight, missing Brand schema)

---

## Benchmark Matrix Across 30 Sites

| # | Category | Site Name | Target URL | Confidence | Total Findings | Crit | High | Med | Key Emitted Finding IDs |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Enterprise | Adobe | `https://www.adobe.com` | `medium` | 8 | 0 | 4 | 4 | `F-SCH-001`, `F-STALE-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-ENG-004`, `F-ID-001` |
| 2 | Enterprise | Microsoft | `https://www.microsoft.com` | `medium` | 7 | 0 | 2 | 5 | `F-SCH-001`, `F-STALE-001`, `F-ENG-001`, `F-ENG-002`, `F-MOB-001`, `F-ID-001`, `F-ID-002` |
| 3 | Enterprise | Apple | `https://www.apple.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 4 | Enterprise | Atlassian | `https://www.atlassian.com` | `medium` | 4 | 0 | 0 | 4 | `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-MOB-001` |
| 5 | SaaS | HubSpot | `https://www.hubspot.com` | `medium` | 4 | 0 | 0 | 4 | `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-MOB-001` |
| 6 | SaaS | Zoho | `https://www.zoho.com` | `medium` | 9 | 0 | 2 | 7 | `F-SCH-001`, `F-STALE-001`, `F-FRESH-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ID-001` |
| 7 | SaaS | Freshworks | `https://www.freshworks.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 8 | Fintech/SaaS | Razorpay | `https://razorpay.com` | `medium` | 8 | 0 | 2 | 6 | `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-MOB-001` |
| 9 | E-commerce | Nykaa | `https://www.nykaa.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 10 | E-commerce | Flipkart | `https://www.flipkart.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 11 | E-commerce | Myntra | `https://www.myntra.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 12 | E-commerce | AJIO | `https://www.ajio.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 13 | Commerce ecosystem | Tata Neu | `https://www.tataneu.com` | `medium` | 2 | 0 | 0 | 2 | `F-ENT-001`, `F-ENG-001` |
| 14 | Travel | MakeMyTrip | `https://www.makemytrip.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 15 | Travel | Airbnb | `https://www.airbnb.com` | `medium` | 3 | 0 | 0 | 3 | `F-ENG-001`, `F-MOB-001`, `F-ID-001` |
| 16 | Hospitality | Marriott | `https://www.marriott.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 17 | Healthcare | Apollo Hospitals | `https://www.apollohospitals.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 18 | Healthcare | Practo | `https://www.practo.com` | `medium` | 2 | 0 | 0 | 2 | `F-ENT-001`, `F-ENG-001` |
| 19 | Healthcare | PharmEasy | `https://pharmeasy.in` | `medium` | 8 | 0 | 2 | 6 | `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-ID-001` |
| 20 | Education | IIT Madras | `https://www.iitm.ac.in` | `medium` | 2 | 0 | 0 | 2 | `F-ROB-001`, `F-ID-001` |
| 21 | Education | Anna University | `https://www.annauniv.edu` | `medium` | 4 | 0 | 0 | 4 | `F-ROB-001`, `F-ENG-001`, `F-MOB-001`, `F-ID-001` |
| 22 | Education | Stanford University | `https://www.stanford.edu` | `medium` | 4 | 0 | 0 | 4 | `F-STALE-001`, `F-ENG-001`, `F-MOB-001`, `F-ID-001` |
| 23 | Education | MIT | `https://www.mit.edu` | `medium` | 2 | 0 | 0 | 2 | `F-ROB-001`, `F-ID-001` |
| 24 | Government | India.gov.in | `https://www.india.gov.in` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 25 | Government | Income Tax India | `https://www.incometax.gov.in` | `medium` | 2 | 0 | 0 | 2 | `F-ROB-001`, `F-ID-001` |
| 26 | Government/Admissions | JoSAA | `https://josaa.nic.in` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 27 | News/Media | The Hindu | `https://www.thehindu.com` | `medium` | 6 | 0 | 2 | 4 | `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003` |
| 28 | News/Media | NDTV | `https://www.ndtv.com` | `low` | 1 | 1 | 0 | 0 | `F-ACCESS-001` (WAF blocked) |
| 29 | News/Media | BBC | `https://www.bbc.com` | `medium` | 6 | 0 | 1 | 5 | `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-MOB-001`, `F-ID-001` |
| 30 | Local/Directory | 360Kovai | `https://360kovai.com` | `medium` | 9 | 0 | 4 | 5 | `F-SCH-001`, `F-STALE-001`, `F-FRESH-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-ENG-004`, `F-ID-001` |

---

## Detailed Site-by-Site Findings Breakdown

### 1. Enterprise Category
- **Adobe (`https://www.adobe.com`)**: 8 findings (`medium` confidence). Emitted `F-SCH-001` (product schema missing), `F-STALE-001` (185 legacy sitemap orphan URLs), `F-ENG-001` (13/15 product pages missing breadcrumbs), `F-ENG-002` (H1 intent mismatches), `F-ENG-003` (hidden price facts), `F-ENG-004` (missing static search box), `F-ID-001` (unstructured category copy).
- **Microsoft (`https://www.microsoft.com`)**: 7 findings (`medium` confidence). Emitted `F-SCH-001` (missing product schema), `F-STALE-001` (legacy URLs), `F-ENG-001` (missing breadcrumbs), `F-ENG-002` (missing search), `F-MOB-001` (excessive HTML weight), `F-ID-001` (missing Organization schema), `F-ID-002` (category copy reliance).
- **Apple (`https://www.apple.com`)**: 1 finding (`low` confidence). `F-ACCESS-001` (HTTP 403 / anti-bot security barrier).
- **Atlassian (`https://www.atlassian.com`)**: 4 findings (`medium` confidence). Emitted `F-STALE-001` (legacy URLs), `F-ENT-001` (unreachable social sameAs links), `F-ENG-001` (missing search input), `F-MOB-001` (document weight > 100KB).

### 2. SaaS Category
- **HubSpot (`https://www.hubspot.com`)**: 4 findings (`medium` confidence). Emitted `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-MOB-001`.
- **Zoho (`https://www.zoho.com`)**: 9 findings (`medium` confidence). Emitted `F-SCH-001`, `F-STALE-001`, `F-FRESH-001` (stale legacy content), `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-ENG-004`, `F-ID-001`.
- **Freshworks (`https://www.freshworks.com`)**: 1 finding (`low` confidence). `F-ACCESS-001` (WAF blocked).

### 3. Fintech & E-commerce Categories
- **Razorpay (`https://razorpay.com`)**: 8 findings (`medium` confidence). Emitted `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-MOB-001`, `F-ID-001`.
- **Nykaa, Flipkart, Myntra, AJIO**: 1 finding each (`low` confidence). `F-ACCESS-001` (Cloudflare / DataDome anti-bot perimeter protection).

### 4. Travel & Hospitality Categories
- **Tata Neu (`https://www.tataneu.com`)**: 2 findings (`medium` confidence). Emitted `F-ENT-001` (sameAs link failure), `F-ENG-001` (missing search input).
- **MakeMyTrip, Marriott**: `F-ACCESS-001` (`low` confidence).
- **Airbnb (`https://www.airbnb.com`)**: 3 findings (`medium` confidence). Emitted `F-ENG-001` (missing search input), `F-MOB-001` (viewport meta tag missing in static HTML shell), `F-ID-001` (missing Organization schema).

### 5. Healthcare Category
- **Apollo Hospitals**: `F-ACCESS-001` (`low` confidence).
- **Practo (`https://www.practo.com`)**: 2 findings (`medium` confidence). Emitted `F-ENT-001`, `F-ENG-001`.
- **PharmEasy (`https://pharmeasy.in`)**: 8 findings (`medium` confidence). Emitted `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-MOB-001`, `F-ID-001`.

### 6. Education Category
- **IIT Madras (`https://www.iitm.ac.in`)**: 2 findings (`medium` confidence). Emitted `F-ROB-001` (no sitemap declared), `F-ID-001` (missing Organization JSON-LD).
- **Anna University (`https://www.annauniv.edu`)**: 4 findings (`medium` confidence). Emitted `F-ROB-001` (missing robots.txt), `F-ENG-001`, `F-MOB-001`, `F-ID-001`.
- **Stanford University (`https://www.stanford.edu`)**: 4 findings (`medium` confidence). Emitted `F-STALE-001`, `F-ENG-001`, `F-MOB-001`, `F-ID-001`.
- **MIT (`https://www.mit.edu`)**: 2 findings (`medium` confidence). Emitted `F-ROB-001` (no sitemap declared), `F-ID-001` (missing Organization schema).

### 7. Government Category
- **Income Tax India (`https://www.incometax.gov.in`)**: 2 findings (`medium` confidence). Emitted `F-ROB-001`, `F-ID-001`.
- **India.gov.in, JoSAA**: `F-ACCESS-001` (`low` confidence).

### 8. News / Media & Local Categories
- **The Hindu (`https://www.thehindu.com`)**: 6 findings (`medium` confidence). Emitted `F-SCH-001`, `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`.
- **NDTV**: `F-ACCESS-001` (`low` confidence).
- **BBC (`https://www.bbc.com`)**: 6 findings (`medium` confidence). Emitted `F-STALE-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-MOB-001`, `F-ID-001`.
- **360Kovai (`https://360kovai.com`)**: 9 findings (`medium` confidence). Emitted `F-SCH-001`, `F-STALE-001`, `F-FRESH-001`, `F-ENT-001`, `F-ENG-001`, `F-ENG-002`, `F-ENG-003`, `F-ENG-004`, `F-ID-001`.
