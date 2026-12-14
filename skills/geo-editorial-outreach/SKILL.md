---
name: geo-editorial-outreach
description: Win third-party mentions that AI engines cite - corrections to articles and comparison pages that get the brand wrong, requests to be added to "best X" lists and listicles where competitors appear and the brand does not, and editorial pitches that give the editor real value. Includes target finding from AI citations, email templates, approval rules and a tracker with follow-ups. Use for off-page GEO, digital PR or citation building.
---

# Editorial outreach: corrections, additions, pitches

Listicles, comparison pages and trade articles are among the most cited sources in AI answers to "best X" and "X vs Y". If competitors are on those pages and the brand is not, the engines repeat the list. Three kinds of contact, in order of how often they work:

1. **Correction**: a page that names the brand with outdated or wrong facts. Highest success rate. Point to the exact sentence and give the correct wording with a source.
2. **Add request**: a "best X" or comparison page that lists competitors but not the brand. Ask to be considered, give the editor everything needed in one email.
3. **Pitch**: an angle for an article, expert comment or guest piece. Must give the editor something they cannot get elsewhere (data, a clear explanation of a confusing topic, a buyer checklist), not a product description.

## Steps

1. **Find targets from AI citations.**
   ```bash
   python3 scripts/cited_sources.py results.jsonl --facts facts.json --class listicle,editorial,other --csv targets.csv
   ```
   Prioritise pages cited in gap answers (competitors named, brand not), then pages cited across several engines and prompts. Mynth MCP: `get_offpage_opportunities`, `get_competitor_signals`. Read every page before contacting: when was it updated, who writes it, does it accept suggestions, is it pay-to-play.
2. **Skip** direct competitors' own pages and comparison pages by competing vendors that rank themselves first; they will not add you. Note pages that rotate non-paying vendors down; that is advertising, not editorial.
3. **Find the right person**: the author of the page, then the editor for that section. Use the site's contact or tips form if no named person.
4. **Write the email** (templates in `references/templates.md`):
   - Subject says exactly what it is ("Correction on your 2026 booking software list", "Suggestion for your comparison: a clinic-specific option").
   - First line: the page and the specific sentence or list.
   - The fix or the addition, using the approved short description and facts from facts.json, with a source link.
   - Everything the editor needs to verify: company facts, link, one or two citable facts.
   - Signed with your own name; if for a client, "your agency, on behalf of Brand". Never pose as the brand's employee.
5. **Approvals.** Corrections and add requests that use only approved text and facts can go out. A new angle for a pitch goes to the brand owner first; so does any wording an editor proposes, any guest article draft, and any named spokesperson. Run every email through `python3 scripts/lint_text.py email.txt --facts facts.json`.
6. **Track and follow up.**
   ```bash
   python3 scripts/outreach_tracker.py add --file outreach.csv --outlet "Example News" --email ed@example.com --type correction --url https://...
   python3 scripts/outreach_tracker.py due --file outreach.csv        # follow-ups after 5 business days
   python3 scripts/outreach_tracker.py month --file outreach.csv --target 8
   ```
   One follow-up, in the same thread, 5 to 7 business days later. Then mark no-reply and move on, or try a second contact at the outlet.
7. **Verify outcomes** on the live page before reporting them, and log them (geo-findings-log). Search for new articles before each report, since search indexes lag.

## Rules
- Value for the editor first. A pitch that is a product description gets deleted.
- No paid placements, link buying or sponsored posts without the brand's explicit decision, and always disclosed.
- Never invent data. A pitch can offer a study only if it exists or will exist before the editor needs it.
- One contact per address per month, follow-ups aside.

## Output
`targets.csv`, sent emails, `outreach.csv` with status per contact, and published URLs.
