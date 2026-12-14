---
name: geo-ai-traffic
description: Analyse server or CDN access logs to see which AI crawlers visit (OpenAI, Anthropic, Perplexity, Google, Microsoft, Apple, Meta...), which pages they fetch, whether they hit errors, and how many visitors arrive from ChatGPT, Perplexity, Gemini, Copilot and Claude, and where they land. Use when someone asks whether AI bots crawl the site, whether AI sends traffic, or to verify a robots.txt or firewall change.
---

# AI traffic from logs

Measurement shows what AI says. Logs show what AI does on the site: which pages its crawlers actually fetch, whether they get errors, and which pages humans land on after clicking a source link in an answer. Together they tell you which pages matter most.

## Get the data
- Nginx or Apache access logs (combined format, `.log` or `.gz`), from the host or the server.
- CDN logs as JSON lines (e.g. Cloudflare Logpush, Vercel or Netlify log drains) with user agent, URL, status, referrer and time fields.
- At least two weeks for a fair picture of crawl frequency.
- If the Mynth MCP is connected with traffic set up, `get_ai_bot_traffic`, `get_ai_referrals` and `get_ai_traffic_overview` give the same picture without log files. Analytics tools (GA4 and similar) only see human visits, never crawlers.

## Steps
1. Run:
   ```bash
   python3 scripts/ai_log_analyzer.py access.log access.log.1.gz --md ai_traffic.md --json ai_traffic.json
   ```
2. Read the crawler table. Kinds: **search** (builds an AI search index), **user** (fetches a page live because a user asked), **training**. Search and user bots getting errors (403, 404, 5xx) are problems to fix now. A 403 pattern usually means a firewall or CDN bot rule; check with geo-site-audit `ai_bots.py --probe`.
3. Search bots never seen over a long period: check robots.txt and firewall rules.
4. Pages AI search and user bots fetch most: these are the pages AI answers draw on. Make sure they are current and correct (geo-claims-audit) and readable without JavaScript (geo-site-audit). Pages fetched often but cited rarely deserve a look: they may be vague.
5. Visits from AI assistants: by source and landing page. Many apps strip the referrer, so this is a floor. ChatGPT links often carry `utm_source=chatgpt.com`, which the script counts.
6. Log the baseline and repeat monthly, or after any robots.txt, firewall or site change.

## Set up tracking (do this on day one, so the rerun has numbers)
```bash
python3 scripts/traffic_setup.py --out tracking/ --signup-event sign_up --form-field ai_source
```
- `ga4.md`: an "AI assistants" channel in GA4 with the exact source regex, placed above Referral.
- `ai-source.js`: detects AI referrers and `utm_source=chatgpt.com`, sends an `ai_referral` event to GA4 and/or PostHog, keeps the first AI touch for 90 days, fills hidden `ai_source` form fields, and `window.aiTrackSignup()` attributes signups.
- `posthog.sql`: visits and signups from AI assistants per source and landing page.
- `hdyhau.md`: "How did you hear about us?" with AI options (English and Swedish) and the follow-up "What did you ask?". Those answers are real buyer prompts: add them to the prompt set.
Install the snippet only with the site owner's go-ahead, and update the privacy notice if it needs to mention it.

## Rules
- User agents can be faked. For a strict count, verify bot IPs against each vendor's published ranges. Say so when reporting.
- Treat AI referral numbers as a minimum, never as the full effect of AI visibility.
- Do not share raw logs outside the team; they contain IP addresses (personal data under GDPR). Report aggregates.
