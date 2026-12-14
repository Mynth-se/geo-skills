---
name: geo-ground-truth
description: Build the brand's single source of truth (facts.json plus a readable brief) before any GEO work: approved descriptions in four lengths, facts that may be cited, claims never to make, outdated figures still circulating, competitors, profiles and approval rules. Use when starting GEO or AI visibility work for a brand, or when any other geo- skill asks for facts.json.
---

# Ground truth: what the brand is, and how to say it

Every other skill in this pack reads `facts.json`. AI engines repeat whatever the web says about a brand, so before you measure, fix or write anything you need one agreed answer to "what is true about this brand, in which words". Without it, profiles drift apart, articles invent figures, and you end up correcting your own work in public.

## When to use
- First step for any new brand or client.
- When a profile, article or pitch needs a fact that is not written down yet.
- When the brand changes positioning, pricing or headline numbers.

## Steps

1. **Collect raw material.** Ask the brand owner for: how they describe themselves in their own words, who they sell to, their closest competitors and what concretely differs, the questions buyers actually ask in deals, how they describe their method or data, and what they do not want to be associated with. Read the current site, About page and the top 3 directory profiles. Rough notes are fine.
2. **Copy `references/facts.template.json`** (or `examples/facts.example.json` in the repo) and fill it in:
   - `descriptions`: one line (promise plus category), short (~35 words), medium (~60), long (~120). The short one opens with the brand name, so a copied snippet still names it. The four must say the same thing, so a reader who meets two of them sees one company. The promise and the category label always travel together.
   - `facts`: the exhaustive list of citable figures, each with a public source URL. A figure that is not here is not cleared, including figures on the brand's own older pages.
   - `approved_names`: customers and partners that may be named. Everything else needs permission, even if it is public elsewhere.
   - `banned_claims`: claims the brand never makes, each with regex `patterns` and an `instead` line. Typical: superlatives (first, only, leading, best), certification or compliance language the brand cannot back, past-tense assurance ("audited") when it is in progress, speed or effort promises, "AI-powered" as a headline when AI is not what produces the result.
   - `outdated_facts`: old numbers and old positioning that still circulate (old customer counts, removed plans, old taglines), with the correct value. These drive the claim sweeps.
   - `segments` (buyer personas), `markets`, `pricing` (current plans and prices, used to catch wrong prices in AI answers), `competitors` with domains, `profiles`, `same_as`, `company` record fields, `products`, `people`, `topics` (terms with one-line definitions), `buyer_questions`, `platform_notes`, `approvals`.
3. **Validate and render:**
   ```bash
   python3 scripts/facts_check.py facts.json --brief brief.md
   ```
   Fix every error. Treat warnings as questions for the owner.
4. **Get sign-off** on `brief.md` from the person named in `approvals.owner`. Agree the rule: text taken word for word from the descriptions, using only listed facts and avoiding banned claims, needs no further approval. Anything else does: new figures, new names, comparisons, article drafts, wording an editor changed.
5. **Lint everything before it ships**, using the same file:
   ```bash
   python3 scripts/lint_text.py draft.md --facts facts.json
   ```

## Rules
- Never fill a gap by guessing. If a field needs a fact that is not in the file, ask. One email is cheaper than a public retraction.
- Use the descriptions as written. Consistency across profiles is the point; paraphrasing them on each platform defeats it.
- Correct with the mechanism, never with denial. If AI says "the figures are just averages", the fix is a sentence that explains how the figures are produced, not "that is false".
- House style for anything you write: no em dashes, no exclamation marks, no superlatives.
- Keep `facts.json` versioned. When a fact changes, add the old wording to `outdated_facts` the same day.

## Output
`facts.json` (machine readable, used by every geo- script) and `brief.md` (for people). Store both where the whole team finds them.
