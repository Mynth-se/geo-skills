---
name: geo-content
description: Plan and write content that AI engines cite - pick topics from measured gaps, write a brief with outline, then a full article that answers real buyer questions with the brand's approved facts, structured so each section can be quoted on its own. Lints every draft against banned claims and outdated facts. Use for GEO content, AI-citable articles, content briefs, or rewriting pages AI misreads.
---

# Content that gets cited

Engines cite pages that answer a specific question clearly, early and with evidence. They skip pages that circle a topic, and they misquote pages that are vague. Content in this pack is chosen from data and written as real articles with a line of reasoning, not keyword lists.

## 1. Pick the topic from data
- Gap prompts and topics from geo-measure (`visibility.md`) and geo-competitor-gap.
- Content gaps where competitors or other domains are cited and the brand is not (`python3 scripts/cited_sources.py results.jsonl --facts facts.json`; Mynth MCP `get_content_gaps`, `get_competitor_content_research`).
- Wrong claims that come from the engines' own inference (geo-claims-audit): these need a page that states the mechanism.
- Buyer questions in facts.json that no page on the site answers directly.
Prioritise topics the brand can win honestly and that sit close to buying. Use the latest measurement as the reason in the brief.

## 2. Write the brief (send this before drafting)
- Working title, phrased as the buyer's question or close to it.
- Why now: the prompts and engines where the gap shows, in one or two sentences (from the latest measurement; no tool names in client documents).
- Reader: who asks this and what they decide next.
- The answer in two sentences. If you cannot write it, the topic is not ready.
- Outline: H2s that are themselves questions or claims, each with the point it makes and the fact or source that backs it.
- Facts to use (IDs from facts.json) and claims to avoid (banned claims that tempt in this topic).
- Internal links to and from existing pages; external sources that support the facts (standards, research, the brand's own docs).
- Approval needed? Yes if it uses anything outside facts.json, names customers not cleared, or compares with named competitors.

## 3. Write the article
- Lead with the answer: the first 2 to 3 sentences answer the title question completely.
- One idea per section; each section starts with its conclusion and can be quoted alone without losing meaning (name the brand and the subject instead of "it" and "we" at section starts).
- Explain mechanisms (how and why), not adjectives. This is also how you correct misconceptions: describe what actually happens.
- Concrete specifics: numbers with sources, named standards, real constraints, honest trade-offs including when the brand is not the right choice.
- Tables for comparisons of options or criteria (never claims about named competitors unless approved).
- A short FAQ only if the questions are real and the page shows the answers.
- Author with real credentials, visible publish and updated dates, Article schema with `dateModified` (geo-schema).
- No em dashes, no exclamation marks, no superlatives, no filler intros.

## 4. Check and ship
```bash
python3 scripts/lint_text.py article.md --facts facts.json
```
Zero errors before it goes to the brand. Deliver as brief plus outline, or as a full draft, in the format the brand edits in. The brand edits, owns and publishes.

## 5. Follow up
Log the publish date (geo-findings-log). Check after a few weekly measurements whether the target prompts start citing the page. If the brand has not published delivered drafts, say so in the report; unpublished content cannot move anything.

## Mynth MCP
With the Mynth MCP connected, `write_prompt_article` and `create_bob_article` can draft against a specific prompt; still apply the brief, the facts and the lint above before anything goes live.
