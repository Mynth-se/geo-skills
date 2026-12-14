---
name: geo-reddit
description: Map the Reddit threads and subreddits that AI engines cite for a brand's buyer questions, decide where an honest, disclosed contribution would help, and draft replies that answer the question rather than advertise. Use when AI answers lean on Reddit, or when someone asks about Reddit for GEO or AI visibility.
---

# Reddit: the threads AI quotes

Reddit is one of the most cited sources in AI answers, especially for "best X", "is X worth it" and "X vs Y". Engines treat it as real user experience. That is exactly why astroturfing backfires: moderators and users spot it, threads get locked, accounts get banned, and the screenshots outlive the campaign.

## Steps

1. **Map what is cited.**
   ```bash
   python3 scripts/reddit_map.py results.jsonl --facts facts.json --csv threads.csv
   ```
   Threads cited in gap answers (competitors named, brand not) come first. Also search Reddit for the buyer questions in facts.json and the brand name, and note threads that rank in Google for those questions.
2. **Read each thread fully.** Note: is the brand mentioned, and how; which competitors are recommended and why; is the thread still open (archived threads cannot be replied to); the subreddit's rules on self-promotion and vendor accounts.
3. **Decide per thread:**
   - Brand mentioned wrongly: a factual, disclosed reply from the brand correcting it, with a source.
   - Open question the brand can genuinely answer: a helpful reply that answers the question first. Mention the brand only where it is a fair answer, and disclose the relationship.
   - Thread where the brand is not relevant, or rules forbid vendors: leave it.
   - Recurring question with no good thread: consider an AMA or a genuinely useful post from a disclosed brand account, if the subreddit allows it.
4. **Draft replies** (the brand posts them from its own disclosed account, or a named employee with the affiliation stated):
   - Start with the answer to the question, as a knowledgeable person would.
   - Include the trade-offs, including when a competitor fits better.
   - Disclose: "I work at [Brand]" or "Disclosure: [Brand] team".
   - No links unless they answer the question, never tracking links, never several links.
   - Check against facts.json and lint: `python3 scripts/lint_text.py reply.txt --facts facts.json`.
5. **Get approval** from the brand owner for every reply before it is posted.
6. **Track** in the findings log: thread, date posted, reply URL, reactions, and whether the thread's citation pattern changes in later measurements.

## Rules
- Never post as a fake customer, never use bought or aged accounts, never coordinate upvotes. No exceptions.
- Never post on the brand's behalf from your own account without disclosure.
- Respect each subreddit's rules; when in doubt, message the moderators first.
- Expect slow, small effects. Reddit is a long game; the main value is correcting wrong information where engines read it.

## Output
`threads.csv`, a short decision per thread, and approved draft replies.
