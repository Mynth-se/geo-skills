# Mynth GEO skills

Free, open-source GEO (generative engine optimization, also called AEO): get your brand **named, recommended and described correctly** when buyers ask ChatGPT, Gemini, Perplexity, Claude, Copilot and Google AI what to use.

Give it to your coding agent and ask: **"run a GEO audit for yourbrand.com"**. It will:

> find the questions your buyers actually ask AI
> show who gets recommended instead of you, and from which sources
> catch what AI gets wrong about you, and trace each error to the page it comes from
> check whether AI crawlers can read your site at all
> hand you a ranked fix list, every fix with its evidence, plus drafts of the fixes

Built from Mynth's client work. MIT licensed. Python standard library only. No paid tools, no dashboard, no API key required.

## Why this one
- **Your own old pages are the biggest source of wrong AI answers.** In a three-month client engagement, about half of all disputed claims traced back to the client's own older pages, still live ([case study](knowledge/case-studies/b2b-software-wrong-claims.md)). So the audit checks AI answers against your *approved facts*, not your live site, and sweeps every page for outdated wording before AI ever cites it.
- **Mentioned is not recommended.** Every answer is scored as top pick, listed option, mentioned or negative, plus citations, position and share of voice per competitor. It also finds competitors you are not tracking and questions where nobody is named yet.
- **Every wrong claim gets a source**: your page, a third party, a similarly named company, or no source at all. Each origin has its own fix.
- **Five ways to collect answers**: engine APIs with web search, Claude Code with no key, a paste pack with one-click links for ChatGPT, Perplexity, Google AI Mode, Copilot and Gemini, the Mynth MCP, or any export.
- **Honest numbers.** A locked baseline, the noise from repeated samples, broken series flagged when engines or questions change. No made-up scores.
- **It does not stop at the audit.** 21 more skills for the ongoing work: directory profiles with before and after, reviews, list and press outreach with a follow-up tracker, Reddit done honestly, content briefs, entity map, schema, llms.txt, AI crawler logs, GA4 and PostHog tracking, coding agents for devtools, monthly reports, a findings log.

## Install

Claude Code:
```
/plugin marketplace add wearemynth/geo-skills
/plugin install mynth-geo-skills@mynth
```
Then ask: `run a GEO audit for yourbrand.com`

Other agents (Cursor, Codex and others that read Agent Skills): `npx skills add wearemynth/geo-skills`, or copy folders from `skills/` into your agent's skills folder. Every skill folder is self-contained.

Requires Python 3.9+. Nothing to pip install.

## The audit in four commands
```bash
python3 skills/geo-audit/scripts/geo_audit.py init --facts facts.json --site https://yourbrand.com   # draft questions
python3 skills/geo-audit/scripts/geo_audit.py all                                                     # collect, score, trace, site, report
python3 skills/geo-audit/scripts/geo_audit.py collect --via paste --import geo/paste_pack.md           # add pasted answers
python3 skills/geo-audit/scripts/geo_audit.py score trace report                                      # update the report
```
Open `geo/report.md` for the ranked fixes and `geo/fixes/` for the drafts: own-page changes, correction emails, add requests for lists, profile text, content briefs, entity map, schema, llms.txt, robots.txt additions. Rerun after you ship with `all --run <date>`; the report compares with the last run.

Start from `skills/geo-audit/references/facts.template.json`, or see the fictional `examples/facts.example.json`.

## All skills

| Skill | What it does |
|---|---|
| `geo-audit` | The full audit in one workspace: questions, answers, scoring, tracing, site, ranked fixes and drafts, reruns |
| `geo-playbook` | The whole workflow, which skill when, a three-month engagement plan |
| `geo-ground-truth` | `facts.json` and a brand brief; lints any copy against it |
| `geo-prompt-set` | Buyer questions that make answers name brands; lints out the ones that waste a slot |
| `geo-measure` | Mentions, recommendations, citations, share of voice per engine, topic and market; five collection routes |
| `geo-live-check` | Two or three real questions right now, exactly who gets named |
| `geo-claims-audit` | What AI says about the brand, claim by claim, traced to source; site sweep for outdated wording |
| `geo-site-audit` | robots.txt per AI bot, CDN blocks, JavaScript-only pages, orphans, redirects, noindex, schema |
| `geo-full-audit` | Site-only audit with a prioritised list |
| `geo-competitor-gap` | Where competitors win, from which sources, and what can realistically be won |
| `geo-directory-profiles` | Profiles AI cites, fixed with approved text, before and after, monthly recheck |
| `geo-reviews` | The review platforms AI cites, priorities and templates for the brand's own team |
| `geo-editorial-outreach` | Corrections, add requests, pitches, with a follow-up tracker |
| `geo-reddit` | The threads AI cites, and honest, disclosed replies |
| `geo-content` | Topics from data, briefs and articles built to be quoted |
| `geo-schema` | Organization, products, people and FAQ JSON-LD from facts, validated |
| `geo-entity-map` | One crawlable page with every brand fact and the corrections |
| `geo-llms-txt` | llms.txt generated from facts and real pages, or validated |
| `geo-ai-traffic` | AI crawler hits and errors from logs; GA4, PostHog and "how did you hear about us" setup |
| `geo-devtools` | Do coding agents pick and install your package, and what outdated API do they write |
| `geo-findings-log` | One standalone line per finding, ready for reports |
| `geo-monthly-report` | Baseline, noise band, method changes, before and after |

## Knowledge base
[`knowledge/`](knowledge/README.md) works without the skills: the method step by step, playbooks (start with the [common findings checklist](knowledge/playbooks/common-findings-checklist.md)), a case study and templates. Use it for your own clients.

## Mynth MCP and Bob
With the Mynth MCP connected, the skills use it for daily measurement, perception, citations, content gaps and technical audits. Anything that starts a paid run asks first. Want the whole thing running every day across every engine, with the fixes made for you? That is [Bob](https://app.mynth.se/bob).

## Development
```bash
python3 tools/sync_shared.py      # copy shared helpers into each skill after editing
bash tests/run_tests.sh           # end-to-end tests against a local fixture site and mock answers
python3 -I tests/test_scoring.py  # scoring unit tests
```
Issues and pull requests welcome: new checks, playbooks, and corrections when an engine changes behaviour. Keep examples anonymised unless the company agreed to be named.

## License
MIT
