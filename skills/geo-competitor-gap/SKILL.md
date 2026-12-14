---
name: geo-competitor-gap
description: Map the prompts, topics and sources where competitors are named or cited in AI answers and the brand is not, and judge honestly what can realistically be won and how (profiles, reviews, listicles, Reddit, own content). Use after a measurement, when planning GEO work, or when someone asks why a competitor shows up in ChatGPT and they do not.
---

# Competitor gap

Not every gap can be closed, and pretending otherwise burns budget and trust. This skill turns measurement data into a list of gaps with a realistic route for each, and says plainly which ones are long shots.

## Steps

1. Need `results.jsonl` from geo-measure (or a Mynth MCP export) and `facts.json` with competitors and their domains. Mynth MCP: `get_competitor_signals`, `get_competitor_pages`, `get_content_gaps`, `get_offpage_opportunities` give the same picture with history.
2. Run:
   ```bash
   python3 scripts/gap.py results.jsonl --facts facts.json --md gap.md --csv targets.csv
   ```
3. Read per competitor: how often it is named, how often without the brand, on which engines and topics, and its top gap prompts.
4. Read the sources behind the gap answers and route each:
   | Source class | Route | Skill |
   |---|---|---|
   | directory | claim or create the profile | geo-directory-profiles |
   | review | reviews on that platform | geo-reviews |
   | listicle, editorial | ask to be added, correct, pitch | geo-editorial-outreach |
   | ugc (Reddit, forums, YouTube) | honest, disclosed contribution | geo-reddit |
   | own | the brand's page is cited but the brand not named: fix the page so it names the brand and answers the question | geo-content |
   | competitor | cannot be changed: answer the same question better on the brand's own site | geo-content |
   | reference (research, government, standards) | long term, only with real expertise or data | |
5. **Judge what is realistic**, and write it down per topic: which gaps can be closed within three months, which need sustained work, which are not worth it (a competitor's flagship term with dozens of dedicated pages, a category the brand does not really serve).
6. Turn the realistic part into a plan with owners and dates, and log it (geo-findings-log).

## Rules
- Compare like with like: same prompts, same engines, same period.
- Do not recommend copying competitors' pages. Answer the buyer's question better, with the brand's own facts.
- Say clearly when the brand is not a real fit for a query. Visibility on the wrong questions is worthless.

## Output
`gap.md` with per-competitor gaps and routed sources, `targets.csv`, and a short realistic/not realistic assessment per topic.
