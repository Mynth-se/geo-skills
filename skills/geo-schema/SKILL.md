---
name: geo-schema
description: Generate and validate schema.org JSON-LD (Organization with sameAs, WebSite, products, people, FAQ) from the brand's facts so AI engines connect the brand's entity across its site and profiles. Validates existing markup for syntax errors, missing properties and mismatched names, URLs or profiles. Use when adding or reviewing structured data for GEO or SEO.
---

# Schema: one entity, everywhere

Structured data does not make a page rank or get cited by itself. What it does well is remove doubt about **which entity** the page is about: the brand's name, legal name, site, products, people, and the profiles that are the same company (`sameAs`). Engines that join facts across sources need that join to be unambiguous, especially for brands with common or shared names.

## Generate
```bash
python3 scripts/schema_tool.py generate --facts facts.json --faq faq.md --html --out schema.html
```
- Organization: name, alternateName, legalName, url, description (approved medium text), foundingDate, address, identifier (organisation number), numberOfEmployees, knowsAbout (topics), and **sameAs to every profile in facts.json** (LinkedIn, Crunchbase, Wikidata, G2, Trustpilot...).
- WebSite with publisher, one node per product (SoftwareApplication, Product or Service), Person nodes for named people with their own sameAs.
- FAQPage from `faq.md` (lines `Q:` and `A:`), only for questions and answers that are visible on the page.
Put Organization and WebSite on the home page (or site-wide), product nodes on product pages, FAQ on the page that shows the FAQ, Article or BlogPosting with real `datePublished` and `dateModified` on articles.

## Validate
```bash
python3 scripts/schema_tool.py validate --facts facts.json https://brand.com https://brand.com/pricing
python3 scripts/schema_tool.py validate --facts facts.json page.html
```
Reports invalid JSON-LD (a broken block is ignored entirely by parsers), recommended properties missing per type, an Organization name or URL that differs from facts.json, sameAs profiles missing, and non-ISO dates.

## Rules
- Markup must match what is visible on the page. No hidden FAQs, no ratings you do not show, no review markup for your own reviews of yourself.
- One Organization `@id` (e.g. `https://brand.com/#organization`) referenced everywhere instead of repeating different Organization blocks.
- Every sameAs URL must be a profile the brand controls or that clearly is the brand. Fix the profile first (geo-directory-profiles), then link it.
- Re-validate after every CMS or theme change; templates often break JSON-LD silently.
