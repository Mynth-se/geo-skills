---
name: geo-measure
description: Measure how often a brand is mentioned and cited in AI answers (ChatGPT, Gemini, Perplexity, Claude, Copilot, Google AI Overviews), against competitors, per engine, topic and market. Uses the Mynth (Bob) MCP when connected, otherwise calls the engines' APIs with web search. Use for a baseline, a recurring measurement, or any question like "how visible are we in ChatGPT".
---

# Measure AI visibility: mentions and citations

Two numbers matter and are reported separately: **mentions** (the answer names the brand) and **citations** (the answer links to the brand's pages). A brand can be cited without being named and named without being cited; each points to different fixes.

## Choose the source
1. **Mynth MCP (Bob) connected?** Use it. It measures daily across engines and keeps history. Useful tools: `get_overview`, `get_mention_breakdown`, `get_citation_breakdown`, `get_prompt_performance`, `get_topic_performance`, `list_citations`, `get_metric_timeseries`, `compare_measurement_snapshots`. **Starting a new measurement run uses quota: ask before calling `run_measurement`.**
2. **No MCP:** run `scripts/run_prompts.py` with API keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`). It uses each engine's web search mode so answers include live sources. API answers are close to, not identical with, what an app user sees; use them as a consistent yardstick over time.
3. **No keys:** run prompts by hand in the apps and save `{"engine","prompt","answer","citations"}` lines to a .jsonl. The analysis works the same.

## Steps

1. Need `facts.json` (geo-ground-truth) with brand aliases, domains and competitors, and a clean prompt set (geo-prompt-set).
2. Run:
   ```bash
   python3 scripts/run_prompts.py prompts.clean.csv --engines openai,gemini,perplexity,anthropic --reps 2 --country SE --out results.jsonl
   python3 scripts/analyze.py results.jsonl --facts facts.json --json metrics.json --md visibility.md
   python3 scripts/cited_sources.py results.jsonl --facts facts.json --csv sources.csv
   ```
   `--reps 2` or more: answers vary run to run, single runs mislead. Test the pipeline first with `--mock`.
3. Read `visibility.md`: overall visibility, share of voice, citation share, average position, per engine, per topic and stage, competitor visibility, and the **gap prompts** (competitors named, brand never).
4. Read `sources.csv`: which domains the engines lean on, and their class (own, competitor, review, directory, ugc, editorial, listicle, reference). This decides the work: directory and review sources go to geo-directory-profiles and geo-reviews, listicles and editorial to geo-editorial-outreach, Reddit to geo-reddit, competitor pages to geo-content.
5. **Baseline:** the first full, clean measurement is the baseline. Write its date and values into the findings log (geo-findings-log) and never move it.

## Reading the numbers honestly
- Day-to-day variation is large (several percentage points). Do not call a change a result until it is outside the normal spread; geo-monthly-report computes the band.
- Engines are compared only with themselves. When an engine is added or removed, or the prompt set changes, a new series starts.
- Never tell a brand it has "zero visibility". Frame it as where competitors are present and where the opening is.
- Report mentions and citations, not a score per engine.

## Output
`results.jsonl` (raw answers, keep them), `metrics.json` (input for reports), `visibility.md`, `sources.csv`.
