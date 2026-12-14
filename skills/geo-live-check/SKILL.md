---
name: geo-live-check
description: Run two or three real buyer questions in AI engines right now and record exactly who gets named and cited, to produce a true "finding" about a company's AI visibility before a call, email, pitch or post. Never invents or pre-runs results. Use before contacting a prospect, writing outreach, or when someone asks "do we show up in ChatGPT for X".
---

# Live check: the finding

The finding is everything. A real gap seen in a real answer minutes before you speak is what makes a conversation about AI visibility credible. An invented or stale one destroys it. This skill produces one honest sentence per question: "I asked ChatGPT X. It named A, B and C."

## Rules
- **Never invent a finding.** If the company is named first everywhere, there is no gap on this angle. Say so and move on (mark the prospect as not a fit for this pitch).
- **Run it yourself, right before contact.** Do not reuse yesterday's answers or a pre-run report.
- **Real buyer questions only**: questions whose answer names brands (which brand, which shop, which clinic, where to buy, best X for Y). No price questions, no how-to questions. 2 to 3 per company, written for that company, in the buyer's words, not category words.
- **Test across the company's biggest markets** when it matters (several cities for a chain, several countries for an exporter).
- Write down the exact names the engine gave, in order. Check every name against the answer before you use it.

## Steps

1. Write 2 to 3 questions for this company: what would its customers type when they start looking? Tie the question to what the person you will talk to owns (their channel, product line, market).
2. Run them:
   - **Mynth MCP connected:** `get_quick_check` or the free check for the domain.
   - **API keys set:**
     ```bash
     python3 scripts/live_check.py --company "Acme" --domain acme.com --engines openai,perplexity,gemini \
       "Which accounting firm should a startup in Malmö use?" "Bästa redovisningsbyrån för startups i Malmö?"
     ```
   - **Otherwise:** ask in the ChatGPT, Gemini and Perplexity apps, paste answers into a .jsonl (`{"engine","prompt","answer"}`), and run `live_check.py --company Acme --answers pasted.jsonl`.
3. Read the breakdown per engine: named or not, position, other names, sources.
4. Write the finding as plain fact, then stop. Example: "I asked ChatGPT which accounting firm a startup in Malmö should use. It named Firm A, Firm B and Firm C." Silence after the finding does the work.
5. If the company already wins the obvious questions, look one step earlier in the journey (problem-framed questions) before concluding there is no gap. Strong presence on obvious queries with gaps on early ones is a finding too: acknowledge the strength first.

## Framing
- Never say "you have zero visibility". Say who is named and where the opening is.
- Do not explain the solution in the same breath. The finding opens the conversation; the fix belongs in a meeting.
- In writing, a screenshot of the answer is stronger than any summary.

## Output
Per company: the questions, the exact names per engine, the sources, and one or two finding sentences ready to use. Save raw answers with `--save` if you will refer back to them.
