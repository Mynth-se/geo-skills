---
name: geo-prompt-set
description: Build and lint the prompt set used to measure AI visibility (ChatGPT, Gemini, Perplexity, Copilot, Google AI Overviews): real buyer questions that make the answer name brands, spread over the buying journey and markets. Use when setting up measurement for a brand, adding prompts, or when visibility numbers look meaningless.
---

# Prompt set: the questions buyers actually ask

A visibility number is only as good as the prompts behind it. Most bad GEO measurement comes from prompts no buyer would type, or prompts whose answers never name a company. This skill builds a set that reflects real demand and checks it mechanically.

## What a good prompt looks like
- **A real buyer question where the answer names brands**: which brand, which shop, which tool, which clinic, where to buy, best X for Y, alternatives to Z.
- **Problem-framed, in the buyer's words**, not category words. "Which booking system stops patients from skipping appointments?" beats "clinic booking software".
- **Never price questions** ("how much does X cost") and **never how-to or definition questions** ("how do I...", "what is..."). They get generic answers that name nobody.
- **Never the brand's own name** in a visibility prompt. Questions that name the brand or a competitor belong in the perception set (geo-claims-audit), not here.
- **Spread over the journey**: problem (early, where the buying starts), solution, comparison, decision. Early problem-framed prompts are where brands that already win the obvious queries still lose.
- **Spread over markets**: for a chain, ask per city; for an exporter, per country and language.

## Steps

1. Read `facts.json` (geo-ground-truth): `buyer_questions`, `category`, `competitors`, `products`, markets.
2. Gather real phrasing: the brand's own sales and support questions, People Also Ask and autocomplete for the category, Reddit and forum threads, review text on G2 or Trustpilot, the site's search log if available. If the Mynth MCP is connected, `suggest_prompts` gives a starting list from the site.
3. Write prompts in a CSV with columns `prompt,topic,stage,market`. Size: 50 to 100 for a small business, around 200 for a full engagement. Topics should map to things the brand can act on (a product line, a use case, a buyer segment).
4. Lint:
   ```bash
   python3 scripts/lint_prompts.py prompts.csv --facts facts.json --out prompts.clean.csv
   ```
   Fix or drop every error. Read every "may not ask for a brand" warning and ask yourself if the answer would name companies.
5. **Smoke test 10 prompts** in two engines (geo-live-check or geo-measure on a sample). Any prompt that returns zero brand names in both: rewrite or drop.
6. Load the clean set into the measurement tool (Mynth MCP `add_prompts`, or keep the CSV for `run_prompts.py`). Ask before importing; a new prompt set resets trends.
7. Lock it. Changing more than about 10 percent of the prompts starts a new measurement series (geo-monthly-report treats it as a method change). Add later-stage prompts in a planned revision, not ad hoc.

## Perception set (separate)
15 to 25 questions that name the brand on purpose, in five kinds: what it does (accuracy), how it compares (comparison), objections and downsides (objection), reputation and reviews (brand_quality), and alternatives. Use `--perception` when linting. These feed geo-claims-audit.

## Output
`prompts.clean.csv` ready for measurement, and a short note listing topics, stages and markets with counts.
