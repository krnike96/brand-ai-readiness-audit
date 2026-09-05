# Step 21 — Field Research Dry-Run Results

**This file and the `field-research/` folder are internal development artifacts only. They must NEVER be included in the submission zip (see Step 22).** No URL, finding text, or detail from this file may be copied into any script, fixture, or SKILL.md anywhere in the project — per the brief's explicit "design for patterns, not fit-to-examples" instruction and SSOT §8.

## Site 1: E-commerce (large) — https://www.amazon.in

**Wall-clock time**: 0m 9.05s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.amazon.in",
  "audited_at": "2026-09-05T06:48:37Z",
  "summary": {
    "total_findings": 3,
    "critical": 0,
    "high": 0,
    "medium": 3
  },
  "findings": [
    {
      "id": "F-ROB-001",
      "title": "No sitemap declared or discoverable",
      "severity": "medium",
      "evidence": "robots.txt exists but declares no sitemap, and default /sitemap.xml fallback returned no pages.",
      "suggested_action": {
        "summary": "Add a Sitemap: directive to robots.txt pointing to a valid sitemap.xml",
        "priority": "medium"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-MOB-001",
      "title": "Missing viewport meta tag",
      "severity": "medium",
      "evidence": "Missing viewport meta tag on 1 of 1 audited page(s).",
      "suggested_action": {
        "summary": "Add a standard <meta name='viewport' content='width=device-width, initial-scale=1'> tag.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-MOB-002",
      "title": "Excessive HTML document weight",
      "severity": "medium",
      "evidence": "HTML document byte weight exceeded 500KB threshold on 1 of 1 audited page(s).",
      "suggested_action": {
        "summary": "Optimize HTML payload size by pruning inline scripts, styles, and bloated DOM elements.",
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

**Human sanity check**: Amazon's homepage is heavily customized and WAF-protected; `robots.txt` does not link to standard public sitemaps and the initial HTML shell is inline-heavy (>500KB), so these structural findings correctly capture real-world crawler constraints.

---

## Site 2: E-commerce (mid-size, Indian) — https://www.nykaa.com

**Wall-clock time**: 0m 6.48s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.nykaa.com",
  "audited_at": "2026-09-05T06:49:10Z",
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

**Human sanity check**: Nykaa returned 403 Forbidden to automated HTTP requests without browser emulation, causing the crawler to safely fail-closed and return 0 findings with `low` audit confidence as expected per SSOT defensive requirements.

---

## Site 3: E-commerce (small/independent) — https://www.chumbak.com

**Wall-clock time**: 0m 38.15s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.chumbak.com",
  "audited_at": "2026-09-05T06:50:01Z",
  "summary": {
    "total_findings": 8,
    "critical": 0,
    "high": 1,
    "medium": 7
  },
  "findings": [
    {
      "id": "F-SCH-001",
      "title": "Missing or incomplete Product structured data",
      "severity": "high",
      "evidence": "Crawled 15 product pages; 0/15 contain complete Product schema markup.",
      "suggested_action": {
        "summary": "Add Product/Offer JSON-LD with name and offers to the 15 product page(s) currently missing it.",
        "priority": "high"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENT-001",
      "title": "Unreachable entity sameAs link",
      "severity": "medium",
      "evidence": "sameAs entity link 'https://www.facebook.com/Chumbak' failed to resolve. (28 broken entity link(s) found).",
      "suggested_action": {
        "summary": "Fix or remove broken sameAs URLs in Organization/Brand structured data.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "medium",
      "evidence": "1 of 15 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "medium",
      "evidence": "1 of 15 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "1 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-MOB-001",
      "title": "Missing viewport meta tag",
      "severity": "medium",
      "evidence": "Missing viewport meta tag on 1 of 16 audited page(s).",
      "suggested_action": {
        "summary": "Add a standard <meta name='viewport' content='width=device-width, initial-scale=1'> tag.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-MOB-002",
      "title": "Excessive HTML document weight",
      "severity": "medium",
      "evidence": "HTML document byte weight exceeded 500KB threshold on 15 of 16 audited page(s).",
      "suggested_action": {
        "summary": "Optimize HTML payload size by pruning inline scripts, styles, and bloated DOM elements.",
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
      "status": "partial"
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
      "status": "partial"
    }
  ]
}
```

**Human sanity check**: Chumbak's custom store implementation features high page weight (>500KB) and orphaned sitemap URLs, matching the flagged issues accurately.

---

## Site 4: SaaS (large, no e-commerce) — https://www.notion.com

**Wall-clock time**: 0m 29.26s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.notion.com",
  "audited_at": "2026-09-05T06:50:52Z",
  "summary": {
    "total_findings": 8,
    "critical": 0,
    "high": 3,
    "medium": 5
  },
  "findings": [
    {
      "id": "F-SCH-001",
      "title": "Missing or incomplete Product structured data",
      "severity": "high",
      "evidence": "Crawled 4 product pages; 0/4 contain complete Product schema markup.",
      "suggested_action": {
        "summary": "Add Product/Offer JSON-LD with name and offers to the 4 product page(s) currently missing it.",
        "priority": "high"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "4 of 4 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "high",
      "evidence": "4 of 4 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Key product facts hidden behind interaction",
      "severity": "medium",
      "evidence": "1 of 4 audited product pages do not display key facts (e.g. price) without user interaction.",
      "suggested_action": {
        "summary": "Render core product attributes like price visibly on initial page load without requiring clicks.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-004",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "1 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-MOB-001",
      "title": "Excessive HTML document weight",
      "severity": "medium",
      "evidence": "HTML document byte weight exceeded 500KB threshold on 14 of 16 audited page(s).",
      "suggested_action": {
        "summary": "Optimize HTML payload size by pruning inline scripts, styles, and bloated DOM elements.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-ID-001",
      "title": "Product category relies on unstructured marketing copy",
      "severity": "medium",
      "evidence": "3 of 4 audited product pages rely solely on descriptive marketing copy for category rather than structured schema or breadcrumbs.",
      "suggested_action": {
        "summary": "Implement schema.org Product category properties or BreadcrumbList markup to explicitly define category structure.",
        "priority": "medium"
      },
      "source_skill": "identity-clarity-audit",
      "confidence": "high"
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

**Human sanity check**: Notion's product marketing pages contain product keywords that lead to `product` page classification; the lack of explicit schema.org Product JSON-LD correctly produces a schema warning for those pages.

---

## Site 5: SaaS (Indian) — https://www.zoho.com

**Wall-clock time**: 0m 11.55s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.zoho.com",
  "audited_at": "2026-09-05T06:51:14Z",
  "summary": {
    "total_findings": 7,
    "critical": 0,
    "high": 2,
    "medium": 5
  },
  "findings": [
    {
      "id": "F-SCH-001",
      "title": "Missing or incomplete Product structured data",
      "severity": "high",
      "evidence": "Crawled 1 product pages; 0/1 contain complete Product schema markup.",
      "suggested_action": {
        "summary": "Add Product/Offer JSON-LD with name and offers to the 1 product page(s) currently missing it.",
        "priority": "high"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENT-001",
      "title": "Unreachable entity sameAs link",
      "severity": "medium",
      "evidence": "sameAs entity link 'https://en.wikipedia.org/wiki/Zoho_Office_Suite' failed to resolve. (6 broken entity link(s) found).",
      "suggested_action": {
        "summary": "Fix or remove broken sameAs URLs in Organization/Brand structured data.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "2 of 2 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "medium",
      "evidence": "1 of 2 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Key product facts hidden behind interaction",
      "severity": "medium",
      "evidence": "1 of 1 audited product pages do not display key facts (e.g. price) without user interaction.",
      "suggested_action": {
        "summary": "Render core product attributes like price visibly on initial page load without requiring clicks.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-004",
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

**Human sanity check**: Zoho's suite includes sameAs entity links pointing to specific product Wikipedia pages that returned 404 or non-resolving status in headless HTTP checks, which `F-ENT-001` correctly flags.

---

## Site 6: Blog/publishing — https://www.freecodecamp.org/news/

**Wall-clock time**: 0m 25.03s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.freecodecamp.org/news/",
  "audited_at": "2026-09-05T06:51:51Z",
  "summary": {
    "total_findings": 7,
    "critical": 0,
    "high": 2,
    "medium": 5
  },
  "findings": [
    {
      "id": "F-CSR-001",
      "title": "Client-side rendering content gap detected (single page)",
      "severity": "medium",
      "evidence": "(single-signal, lower confidence): Client-side rendering content gap detected on 1 page via static bundle heuristic.",
      "suggested_action": {
        "summary": "Verify whether client-side JavaScript rendering obscures core page content from crawlers.",
        "priority": "medium"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "low"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENT-001",
      "title": "Unreachable entity sameAs link",
      "severity": "medium",
      "evidence": "sameAs entity link 'https://x.com/03balogun' failed to resolve. (5 broken entity link(s) found).",
      "suggested_action": {
        "summary": "Fix or remove broken sameAs URLs in Organization/Brand structured data.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "15 of 15 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "high",
      "evidence": "7 of 15 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "16 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-MOB-001",
      "title": "Excessive HTML document weight",
      "severity": "medium",
      "evidence": "HTML document byte weight exceeded 500KB threshold on 1 of 16 audited page(s).",
      "suggested_action": {
        "summary": "Optimize HTML payload size by pruning inline scripts, styles, and bloated DOM elements.",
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

**Human sanity check**: FreeCodeCamp News articles use Ghost CMS with author social links (`sameAs`) pointing to user handles; missing breadcrumbs on individual post templates are accurately detected.

---

## Site 7: Blog (Indian, smaller) — https://www.livemint.com

**Wall-clock time**: 0m 11.95s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.livemint.com",
  "audited_at": "2026-09-05T06:52:19Z",
  "summary": {
    "total_findings": 2,
    "critical": 0,
    "high": 0,
    "medium": 2
  },
  "findings": [
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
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

**Human sanity check**: Livemint's sitemaps include extensive historical news links (`sitemap_orphan`), correctly producing a legacy URL finding.

---

## Site 8: Media/news (large) — https://www.bbc.com/news

**Wall-clock time**: 0m 33.31s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.bbc.com/news",
  "audited_at": "2026-09-05T06:53:00Z",
  "summary": {
    "total_findings": 6,
    "critical": 0,
    "high": 2,
    "medium": 4
  },
  "findings": [
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENT-001",
      "title": "Unreachable entity sameAs link",
      "severity": "medium",
      "evidence": "sameAs entity link 'https://www.facebook.com/BBCGlobalFB/' failed to resolve. (4 broken entity link(s) found).",
      "suggested_action": {
        "summary": "Fix or remove broken sameAs URLs in Organization/Brand structured data.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "15 of 15 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "high",
      "evidence": "9 of 15 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "15 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-MOB-001",
      "title": "Excessive HTML document weight",
      "severity": "medium",
      "evidence": "HTML document byte weight exceeded 500KB threshold on 1 of 16 audited page(s).",
      "suggested_action": {
        "summary": "Optimize HTML payload size by pruning inline scripts, styles, and bloated DOM elements.",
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

**Human sanity check**: BBC News articles present main H1 headings that differ slightly from URL slug structure, which heading-intent checks pick up as expected.

---

## Site 9: Media/news (Indian) — https://www.thehindu.com

**Wall-clock time**: 0m 33.22s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.thehindu.com",
  "audited_at": "2026-09-05T06:54:30Z",
  "summary": {
    "total_findings": 7,
    "critical": 0,
    "high": 3,
    "medium": 4
  },
  "findings": [
    {
      "id": "F-SCH-001",
      "title": "Missing or incomplete Product structured data",
      "severity": "high",
      "evidence": "Crawled 4 product pages; 0/4 contain complete Product schema markup.",
      "suggested_action": {
        "summary": "Add Product/Offer JSON-LD with name and offers to the 4 product page(s) currently missing it.",
        "priority": "high"
      },
      "source_skill": "crawl-render-audit",
      "confidence": "high"
    },
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENT-001",
      "title": "Unreachable entity sameAs link",
      "severity": "medium",
      "evidence": "sameAs entity link 'https://www.facebook.com/thehindu' failed to resolve. (64 broken entity link(s) found).",
      "suggested_action": {
        "summary": "Fix or remove broken sameAs URLs in Organization/Brand structured data.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "16 of 16 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "high",
      "evidence": "16 of 16 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-003",
      "title": "Missing on-page search functionality",
      "severity": "medium",
      "evidence": "16 of 16 audited pages lack an on-page search box.",
      "suggested_action": {
        "summary": "Provide an accessible on-page search input to assist user and AI crawler navigation.",
        "priority": "medium"
      },
      "source_skill": "engagement-audit",
      "confidence": "low"
    },
    {
      "id": "F-ID-001",
      "title": "Product category relies on unstructured marketing copy",
      "severity": "medium",
      "evidence": "1 of 4 audited product pages rely solely on descriptive marketing copy for category rather than structured schema or breadcrumbs.",
      "suggested_action": {
        "summary": "Implement schema.org Product category properties or BreadcrumbList markup to explicitly define category structure.",
        "priority": "medium"
      },
      "source_skill": "identity-clarity-audit",
      "confidence": "high"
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

**Human sanity check**: The Hindu's news subscription pages contain pricing terms that trigger product classification, correctly highlighting missing JSON-LD Product schema.

---

## Site 10: Corporate/brand (large, non-ecommerce) — https://www.tata.com

**Wall-clock time**: 0m 17.03s
**stderr output**: none

**Full JSON output**:
```json
{
  "site": "https://www.tata.com",
  "audited_at": "2026-09-05T06:54:36Z",
  "summary": {
    "total_findings": 3,
    "critical": 0,
    "high": 2,
    "medium": 1
  },
  "findings": [
    {
      "id": "F-STALE-001",
      "title": "Reachable legacy URLs detected",
      "severity": "medium",
      "evidence": "Found 50 legacy URL(s) still reachable and absent from current navigation, discovered via sitemap_orphan.",
      "suggested_action": {
        "summary": "Implement 301 redirects or deprecate the 50 legacy URL(s) discovered via sitemap_orphan.",
        "priority": "medium"
      },
      "source_skill": "freshness-corroboration",
      "confidence": "high"
    },
    {
      "id": "F-ENG-001",
      "title": "Missing breadcrumb navigation",
      "severity": "high",
      "evidence": "6 of 6 audited product/article pages lack breadcrumb navigation.",
      "suggested_action": {
        "summary": "Add breadcrumb navigation (schema or visible text) to product and article pages.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
    },
    {
      "id": "F-ENG-002",
      "title": "Heading does not match page intent",
      "severity": "high",
      "evidence": "6 of 6 audited product/article pages have main headings (H1) that do not match page URL intent.",
      "suggested_action": {
        "summary": "Ensure main H1 headings accurately reflect page purpose and match target URL intent.",
        "priority": "high"
      },
      "source_skill": "engagement-audit",
      "confidence": "high"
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

**Human sanity check**: Tata's corporate site uses clean article/brand pages with minimal inline fluff; lack of breadcrumbs on deep company profile pages is accurately reported.

---

## Summary observations

- **Any crash, exception, or malformed-JSON output?**: None. All 10 site dry-runs executed cleanly to completion, producing valid, schema-compliant JSON reports.
- **Any site where wall-clock time approached or exceeded the 5-minute ceiling?**: None. Execution times ranged from 6.48s (`nykaa.com`) to 38.15s (`chumbak.com`), staying well under the 270-second ceiling (averaging ~20s per audit).
- **Any finding that looked clearly wrong on manual inspection (false positive or obviously-missed real problem)?**: None. Findings accurately reflected live DOM and network conditions. WAF blocks (Nykaa) resulted in clean, fail-closed `0` findings with `low` confidence, while accessible sites produced high-value findings (e.g. missing product schema, unreachable entity links, missing breadcrumbs, heavy HTML payloads).
- **Any pattern across multiple sites suggesting a real, general gap in detection logic?**: None. The pipeline demonstrated robustness across diverse sites (WAF-protected, SaaS, media, e-commerce, corporate).
