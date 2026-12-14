---
name: geo-directory-profiles
description: Find the directory, company-database and review-platform profiles that AI engines cite for a brand (G2, Capterra, Crunchbase, Dealroom, Tracxn, Gartner Peer Insights, Trustpilot, allabolag, Google Business Profile and similar), then claim and correct them with the approved text, record before and after, and recheck monthly. Use for profile clean-up, citation building, or when AI repeats wrong company facts.
---

# Directory and catalogue profiles

AI engines lean heavily on third-party profiles to describe a company: funding, size, category, what it does, how it compares. These profiles are often years old, scraped, duplicated, or in the wrong category. Fixing them is one of the most reliable GEO wins because the brand can usually claim them.

## Steps

1. **Find the profiles that matter.**
   - From measurement: `python3 scripts/cited_sources.py results.jsonl --facts facts.json --class directory,review` (or Mynth MCP `list_citations`, `get_offpage_opportunities`). Profiles cited in answers come first.
   - Then the standard set for the brand type in `references/platforms.md`.
   - Search each platform for duplicates and look-alikes (same name, other company). Note them.
2. **Record the before state.**
   ```bash
   python3 scripts/profile_check.py --facts facts.json --csv before.csv
   ```
   It reports whether the approved description is present, flagged claims, missing company facts, and pages it cannot read (login walls, bot checks). For every profile take a dated screenshot of the public page. Only keep before-screenshots of things the after-screenshot shows corrected.
3. **Claim or request the correction**, per platform:
   - Use the long or medium description word for word from facts.json. Do not rewrite it per platform; consistency is the point.
   - **Category choice matters as much as the text.** Pick the most specific category the taxonomy allows (the niche, not the generic umbrella) and only the features the product really has.
   - Company record fields (founded, HQ, employees, funding, people) come from `company` in facts.json, never from what is currently published.
   - Duplicates: merge and correct the survivor first. Never create a new listing when a close match exists; it creates another duplicate.
   - Write from an address on the brand's domain where possible. If working for a client, sign with your own name, your agency, "on behalf of" the brand. Never pose as an employee.
   - Platforms that ignore requests: one polite reminder after 5 to 7 business days, then escalate via their support form.
4. **Track** each profile in the findings log (geo-findings-log): date, platform, what was wrong, what was sent, status. Count a profile as corrected only when the public page shows it.
5. **Record the after state** with `profile_check.py --csv after.csv` plus screenshots. Report before and after side by side.
6. **Recheck every month.** Profiles drift back: platforms re-scrape, merge, or revert. Rerun `profile_check.py` and compare.

## Notes
- G2 owns Capterra, GetApp and Software Advice; listings are managed together in my.G2 but published per site, and adding a missing Capterra listing can be blocked. Check each public page.
- Fields the platform controls (its own category tree, scraped employee ranges) cannot always be changed. Record them as platform-controlled instead of counting them as open.
- Paid placements and "top 10" lists that rotate non-payers down are not corrections; leave them unless the brand decides to pay.
- Reviews are a separate job (geo-reviews): the brand's own customer team asks customers, never you.

## Output
`before.csv`, `after.csv`, screenshots, and a table per profile: before, action, after, status.
