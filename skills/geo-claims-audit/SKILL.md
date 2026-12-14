---
name: geo-claims-audit
description: Audit what AI engines say about a brand (perception), claim by claim. Verify each claim against facts.json, mark it confirmed or disputed (outdated, unsupported, wrong), trace every disputed claim to its source (own pages, third-party pages, or the engine's own inference) and decide the fix. Includes a sweep of the brand's own site for outdated or banned claims. Use when AI gets facts about a brand wrong, for perception or reputation work, or before a monthly report.
---

# Claims audit: what AI says about the brand, and where it comes from

The most repeated finding in Mynth's client work: **most wrong claims about a brand in AI answers come from the brand's own older pages that are still live.** Old blog posts, knowledge base articles, legacy product pages, an old llms.txt. The engines read the new homepage and the old pages, and repeat both. That is good news: the fastest fix is fully in the brand's control.

## Inputs
- `facts.json` (geo-ground-truth). The facts decide what is true; a published page does not.
- A perception question set (15 to 25 questions that name the brand: what it does, comparisons, objections, reputation, alternatives). See geo-prompt-set.
- Answers to those questions from several engines: Mynth MCP (`run_perception`, `get_perception_overview`, `list_claims`, `list_claim_occurrences`, `review_claim`; ask before starting a run), or `run_prompts.py` from geo-measure, or pasted answers.

## Steps

1. **Extract claims.** Split each answer into single factual statements about the brand ("X has a free plan", "X is only for food companies", "X is hard to set up"). Record engine, prompt, claim, tone and the URLs the answer cited. Start the sheet with `python3 scripts/claims_summary.py --template claims.csv`.
2. **Verify each claim against facts.json**, not against the brand's website:
   - `confirmed`: matches the facts (negative but true claims are confirmed too, they are a content task, not an error).
   - `disputed` with a reason: `outdated` (was true once), `unsupported` (no source says it), `wrong`.
   - Leave descriptive or unverifiable claims `unreviewed` rather than guessing.
3. **Trace every disputed claim.** Open the URLs the answer cited and read them. A citation does not prove the claim came from that page. Write down only what the page actually says. Set `origin`:
   - `own_page`: the brand's own site, blog, knowledge base, docs or llms.txt says it. Record the exact URL and wording.
   - `third_party`: a directory, review site, listicle or competitor comparison says it.
   - `engine_inference`: no cited page says it; the engine concluded it. Common when a page is vague.
4. **Sweep the brand's own site** for the same wording, so you catch pages the engines have not cited yet:
   ```bash
   python3 scripts/claim_scan.py --facts facts.json --site https://brand.com --csv own_hits.csv
   # or reuse a crawl: --crawl crawl.json   or third-party pages: --urls cited_urls.txt
   ```
   Every disputed claim's old wording should be in `outdated_facts` or `banned_claims` first.
5. **Decide the fix per origin:**
   - own_page: list the page, the sentence, and the replacement wording from facts.json. Send as one list to the brand. Recheck it is live before the next report.
   - third_party: correction request (geo-directory-profiles for profiles, geo-editorial-outreach for articles and listicles).
   - engine_inference: new or clearer content that states the mechanism (geo-content). Then add a perception question that tests exactly that claim.
6. **Summarise:**
   ```bash
   python3 scripts/claims_summary.py claims.csv --md claims_summary.md
   ```
   It counts disputed claims by reason, origin, tone and engine, lists claims that come back run after run, and writes the report paragraph.
7. Log each finding as one standalone line (geo-findings-log).

## Rules
- Correct with the mechanism, never with denial. "The first figures come from category data and are replaced by supplier data as it arrives" beats "that is false".
- The same wrong claim counts once per run it appears in. Repetition across runs is what makes it a priority.
- Do not compare perception scores across runs if the questions or engines changed. Start a new series and say so.
- Competitor-naming questions are measured here, not in the visibility prompt set.

## Output
`claims.csv` (reviewed), `own_hits.csv` (pages to change), `claims_summary.md`, and a fix list split by origin.
