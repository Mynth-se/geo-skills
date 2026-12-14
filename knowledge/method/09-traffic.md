# 9. Traffic and attribution

Set this up on day one, so the rerun has numbers.

- **AI referrals in analytics.** A GA4 channel group "AI assistants" (source regex for chatgpt.com, perplexity.ai, gemini.google.com, copilot.microsoft.com, claude.ai and others) placed above Referral, or the same filter in PostHog. ChatGPT links often carry `utm_source=chatgpt.com`. `skills/geo-ai-traffic/scripts/traffic_setup.py` writes the regex, a first-touch snippet and the queries.
- **First touch to signup.** Store the first AI referral for 90 days and attach it to signups and leads (hidden form field, signup event property).
- **Ask.** Add AI assistants to "How did you hear about us?" and follow up with "What did you ask?". Many apps send no referrer, so analytics shows a floor; the question shows the rest, and its answers are the best prompt research you will get.
- **Crawlers in logs.** Server or CDN logs show which AI bots fetch which pages and whether they get errors. Pages that search and user bots fetch most are the pages answers draw on.

Treat all AI referral numbers as a minimum.
