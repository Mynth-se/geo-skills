---
name: geo-playbook
description: The overall GEO (generative engine optimization, AEO, AI search visibility) workflow and which geo- skill to use when - from ground truth and measurement through fixes on the site, profiles, reviews, outreach, Reddit and content, to honest reporting, plus a three-month engagement plan. Use when starting GEO work for a brand, planning an engagement, or when unsure which geo- skill fits a request.
---

# GEO playbook

How Mynth runs AI visibility work, end to end. Each step has its own skill with the details and scripts.

## Principles
1. **One source of truth.** Nothing is said about a brand that is not in its facts.json (geo-ground-truth). Approved text is used word for word.
2. **Measure before and after, honestly.** Mentions and citations against a locked baseline. Changes inside the normal spread are not results (geo-measure, geo-monthly-report).
3. **Fix the sources, not the symptoms.** AI repeats what it reads. Most wrong claims trace back to the brand's own old pages, then to directories and lists. Find the page, change the sentence.
4. **Never invent.** No made-up findings, statistics, reviews, customers or quotes. A gap is only real if you saw it in a real answer.
5. **Correct with the mechanism, never with denial.** Explain how something works instead of saying "that is false".
6. **Ask before spending.** Measurement runs, audits and paid tools cost quota or money. Ask before starting them, and before creating anything in a client's accounts.
7. **Write plainly.** No em dashes, no exclamation marks, no superlatives, no agency cliches.

## Which skill when
| Situation | Skill |
|---|---|
| New brand, or any skill asks for facts | geo-ground-truth |
| "Audit our site for GEO / AI visibility" | geo-full-audit |
| Choosing what to measure | geo-prompt-set |
| "How visible are we in ChatGPT?" | geo-measure |
| Need a real finding before contacting someone | geo-live-check |
| AI says wrong things about the brand | geo-claims-audit |
| Crawlers blocked, JS-heavy site, technical check | geo-site-audit |
| Directory and company profiles | geo-directory-profiles |
| Reviews | geo-reviews |
| Listicles, articles, corrections, pitches | geo-editorial-outreach |
| Reddit threads cited by AI | geo-reddit |
| Why competitors show up and the brand does not | geo-competitor-gap |
| Articles and briefs that get cited | geo-content |
| Structured data | geo-schema |
| One page with all brand facts for AI | geo-entity-map |
| llms.txt | geo-llms-txt |
| Do AI bots crawl us, does AI send traffic | geo-ai-traffic |
| Keeping track of findings | geo-findings-log |
| Monthly or final report | geo-monthly-report |

## A three-month engagement
**Month 1: foundation.** facts.json signed off. Technical and citability audit of the site. Prompt set fixed and measurement started; baseline locked. Perception baseline across all question types. The ten most important directory profiles corrected, with before and after. First round of editorial contacts aimed at the gaps the first measurement shows. Content briefs. Report.

**Month 2: depth.** Full perception review per topic, with every negative or wrong claim traced to its source. Map of where competitors are cited and the brand is not, with an honest view of what can and cannot be won. Contacts aimed at that map. Content. Report.

**Month 3: reach further.** Adjust the prompt set towards later stages of the buying process (as a planned revision, noted as a method change). Continued contacts. Recheck every directory profile, because they drift. Content. Final report and review meeting.

**Every month:** a fixed number of deliverables, not hours (for example: articles or briefs, profile corrections, editorial contacts, daily measurement, a monthly report). Every finding goes into the findings log the moment it is found.

## Bob
Mynth's app Bob (app.mynth.se/bob) runs most of this automatically for one site: daily measurement across engines, what to fix, and the fixes themselves. These skills work with or without it; with the Mynth MCP connected, the skills use it for measurement, perception and audits.
