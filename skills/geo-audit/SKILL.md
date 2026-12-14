---
name: geo-audit
description: The complete GEO / AEO audit in one command - builds the buyer questions, collects AI answers (engine APIs, Claude Code with no key, and a paste pack for ChatGPT, Gemini, Perplexity, Google AI Mode and Copilot), scores mentions vs real recommendations and citations, finds competitors you do not track, traces every wrong claim to the page it comes from, audits the site, and writes a ranked fix list with drafts. Saves everything for reruns. Use when asked to "run a GEO audit", "AEO audit", "AI visibility audit" or "why doesn't ChatGPT recommend us".
---

# GEO audit

The flagship skill. One workspace (`geo/`), one command, one report: what buyers ask AI, who gets recommended instead of the brand and why, what AI gets wrong and where it comes from, and exactly what to fix first, with drafts. Built on Mynth's client method (see `knowledge/` in the repo).

## 0. Facts (10 minutes, do not skip)
The audit judges answers against the brand's own approved facts, not against its live site, because the live site is often where the wrong claims come from. If there is no `facts.json`, build it with the brand owner (geo-ground-truth, template in `references/`). Minimum: brand name, aliases, domain, category label, 3 to 5 competitors with domains, segments, markets, current prices (`pricing`), outdated figures still circulating (`outdated_facts`) and claims the brand never makes (`banned_claims`).

## 1. Init and questions
```bash
python3 scripts/geo_audit.py init --facts facts.json --site https://brand.com
```
Writes `geo/prompts.csv` with draft questions from templates. **Rewrite them** in buyers' own words before collecting. 20 to 40 questions, spread over:
- problem-framed questions where buying starts ("how do I stop patients skipping appointments" style, phrased so the answer names tools: "which system stops...")
- "best X for [persona]" per segment and market, "which X would you recommend for...", "alternatives to [competitor]", "[competitor] vs [competitor]"
- decision questions (easiest to start, best reviews, works with [tool they already use])
Rules from client work: no price questions and no how-to or definition questions (answers name nobody), no brand name in the scored set (branded questions belong to the perception check). Real phrasing comes from sales calls, support tickets, reviews, Reddit, "how did you hear about us" answers. The script lints the set; fix every error.

## 2. Collect, score, trace, site, report
```bash
python3 scripts/geo_audit.py all
```
- **collect** uses every route available: engine APIs if keys are set (`OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERPLEXITY_API_KEY`, `ANTHROPIC_API_KEY`, two samples per question), Claude Code with no key (fresh empty folder per question, three samples for the top five questions so the noise is visible), and `geo/paste_pack.md` for every engine it could not reach (with links that open each question in ChatGPT, Perplexity, Google AI Mode, Copilot). Fill the pack in fresh or logged-out chats with search on, then:
  ```bash
  python3 scripts/geo_audit.py collect --via paste --import geo/paste_pack.md
  python3 scripts/geo_audit.py score trace report
  ```
  With the Mynth MCP (Bob) connected, use its measurements instead: export answers to `geo/runs/<run>/results_bob.jsonl` (fields prompt, engine, answer, citations). Never start a paid run without asking.
- **score**: named, recommended (top pick or listed option), top pick, named but not recommended, negative only; share of voice; citation share; position; per engine and competitor; brands AI lists that you do not track; questions where nobody is named.
- **trace**: every outdated claim, wrong price and name confusion in answers is checked against the pages the answer cited. Origin: the brand's own page, a third party, another company with a similar name, or no source.
- **site**: AI crawler rules per bot and real responses to bot user agents, JavaScript-only pages, noindex and nosnippet, orphans, redirects, schema against facts, llms.txt, and a sweep of every crawled page for outdated and banned claims.
- **report**: `geo/report.md` with "Start here" (top three), the numbers, who gets recommended instead, what AI gets wrong and where it comes from, why competitors win (source classes in gap answers), comparison with the previous run, a ranked fix list where every fix names its evidence, and limits.

## 3. Drafts (in `geo/fixes/`)
`own-pages.md` (sentences to change on the brand's own pages), `correction-emails.md` (third-party pages with wrong facts), `add-requests.md` (lists and articles AI cites without the brand), `profile-text.md`, `content-briefs.md`, `entity-map.html`, `schema.html`, `llms.txt`, `robots-additions.txt` when search bots are blocked. Nothing is sent or published. Lint any edited text with `scripts/lint_text.py --facts facts.json`.

If the brand's site code is in the working directory and the owner says yes, apply site fixes (robots.txt, schema, entity map page, llms.txt, wording on own pages) on a new git branch, one commit per fix, and list them in the report. Never push or deploy without being asked.

## 4. Present it
Lead with the three fixes that change the most and the single clearest finding ("ChatGPT names Brand A, B and C for X; you are not mentioned"). Never say "zero visibility"; say who is present and where the opening is. Separate what was measured from what you recommend.

## 5. Rerun
After fixes ship (usually 4 to 8 weeks): `python3 scripts/geo_audit.py all --run 2027-02-01`. Same questions, same engines. The report compares with the previous run and labels changes inside normal variation as such. Set up AI referral tracking on day one (geo-ai-traffic `traffic_setup.py`) so the rerun has traffic numbers too.

## Go deeper
Each part has its own skill for ongoing work: geo-claims-audit, geo-directory-profiles, geo-reviews, geo-editorial-outreach, geo-reddit, geo-content, geo-entity-map, geo-monthly-report, geo-findings-log, geo-devtools.
