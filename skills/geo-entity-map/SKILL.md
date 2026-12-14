---
name: geo-entity-map
description: Build and publish an entity map, one static, crawlable page that states who the brand is in plain verifiable facts (company facts, products, people, terms, approved customers, corrections to outdated figures, where to verify) with matching JSON-LD, generated from facts.json. Use when a brand is confused with others, AI repeats outdated facts, or as a standard GEO deliverable.
---

# Entity map

An entity map is one page that gives AI engines a single, current, quotable source for the brand. In Mynth's own tests, publishing one increased citations of the brand's domain in AI answers. It works because it answers the questions engines otherwise piece together from scattered, sometimes outdated pages: what is this company, what does it offer, who runs it, what do its terms mean, which numbers are current.

## What goes on it (all from facts.json)
- In one sentence, and the approved medium description.
- Company facts: legal name, organisation number, founded, HQ, employees, founders, funding, markets.
- Key facts with public sources.
- Products and services with one line each.
- People with roles.
- Customers and partners that are cleared for naming, nothing else.
- Terms the brand uses, with one-line definitions (helps engines answer "what is X" with the brand's definition).
- **Corrections**: outdated figures that still circulate, each with the current value ("More than 400 clinics, not 200"). This is the section that pushes back on old pages and third-party copies.
- Where to verify: links to the profiles (`rel="me"`).
- JSON-LD @graph: Organization, AboutPage, products, people, DefinedTermSet.

## Steps
1. Make sure facts.json is current and approved (geo-ground-truth). The page never says more than the file.
2. Generate:
   ```bash
   python3 scripts/entity_map.py --facts facts.json --out entity-map.html --json entity-map.json
   ```
3. Adapt the styling to the site, keep the content and the static HTML (no JavaScript needed to read it).
4. Publish at `/entity-map` (or `/about/facts`). Link it from the footer and the About page, add it to the sitemap and llms.txt, and point the Organization schema's `mainEntityOfPage` or a footer link to it.
5. Validate: `python3 scripts/schema_tool.py validate --facts facts.json https://brand.com/entity-map`.
6. Measure: note the publish date in the findings log and compare citations of the domain before and after (geo-measure). Give it several weekly runs before judging.
7. Update it the same day facts.json changes. Show the "last updated" date.

## Rules
- No superlatives, no comparisons with named competitors, no unapproved names.
- Plain language a buyer would understand; it is a fact sheet, not a landing page.
- One entity map per brand. For a group with several brands, one per brand and a group page linking them.
