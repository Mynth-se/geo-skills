---
name: geo-reviews
description: Plan review building for AI visibility - find which review platforms AI engines cite for the brand and its competitors, prioritise them, and prepare the request templates and the process for the brand's own customer team to send. Never contacts customers directly and never writes fake reviews. Use when a brand has few or outdated reviews, or AI answers cite competitors' review profiles.
---

# Reviews: the platforms AI reads

AI answers to "is X any good", "X vs Y" and "best X for Y" often cite review platforms. A brand with no reviews on the platform the engines cite gets described by its competitors' reviews, by old complaints, or by "no reviews found", which engines then repeat as a downside.

## Steps

1. **Find which platforms matter, from data.**
   ```bash
   python3 scripts/cited_sources.py results.jsonl --facts facts.json --class review --csv review_sources.csv
   ```
   Use the perception answers too (geo-claims-audit): note which review sites are cited on objection, reputation and comparison questions, and how often per engine. Mynth MCP: `list_citations`, `get_offpage_opportunities`.
2. **Check the current state per platform**: profile claimed or not, number of reviews, average, date of the newest review, whether competitors have more and newer reviews. A handful of fresh reviews often matters more than a high count from three years ago.
3. **Prioritise.** Order by: cited by AI for this brand's questions, then cited for competitors, then platform weight in the category (B2B software: G2, Gartner Peer Insights, Capterra; consumer and e-commerce: Trustpilot, Google; local: Google Business Profile). Two or three platforms at most at a time.
4. **Prepare the material, not the asks.** The brand's own customer success or account managers choose the customers and send the requests. You deliver:
   - the prioritised platform list with reasons,
   - the direct review links or invitation links from each platform's vendor portal,
   - a short request template per platform (subject and body, under 120 words, personal, no incentive that breaks the platform's rules, mentions what kind of feedback helps: what they use it for, what changed, what could be better),
   - a reminder template for a week later,
   - a simple tracker: customer, platform, sent date, reminded, posted.
5. **Profile first.** Claim and complete the profile with the approved description and correct categories before asking anyone to review (geo-directory-profiles).
6. **Follow up monthly**: new reviews per platform, and whether the platform starts appearing (or the "no reviews" claim disappears) in AI answers.

## Rules
- Never write, buy, or seed reviews, and never post reviews in customers' or employees' names. It breaks platform rules and consumer law, and gets profiles flagged.
- No gating (asking only happy customers to review on public platforms while sending unhappy ones elsewhere) where the platform forbids it.
- Incentives only where the platform allows them, and disclosed.
- Answer negative reviews factually and politely from the brand's account; an answered complaint reads better to buyers and engines than a silent one.

## Output
Platform priority list, templates, tracker, and a monthly line in the findings log.
