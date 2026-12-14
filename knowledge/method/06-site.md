# 6. The site

If a crawler cannot fetch a page, or the page is empty without JavaScript, nothing else matters for that page.

**Crawler access.** Check robots.txt per bot, not just for `*`. The search and user-triggered bots must be allowed on pages that should appear in answers: OAI-SearchBot and ChatGPT-User (OpenAI), Claude-SearchBot and Claude-User (Anthropic), PerplexityBot and Perplexity-User, Googlebot (Google Search and AI Overviews), Bingbot (Copilot and many tools built on Bing), Applebot. Training bots (GPTBot, ClaudeBot, Google-Extended, CCBot) are a business decision; blocking them does not remove the brand from AI search, but models then know less about it.

**The block robots.txt does not show.** CDNs and firewalls often have a "block AI bots" setting. Request a page with a bot's user agent and compare with a browser; a 403 only for bots is the tell. Confirm in server logs, since some CDNs verify bots by IP.

**JavaScript.** Most AI crawlers read raw HTML. A page that renders its text client-side is close to empty for them. Check the word count of the raw HTML on the pages that matter: pricing, product, comparison, FAQ.

**The rest, in order of damage:** noindex or nosnippet on pages that should be quoted (nosnippet stops Google quoting the page in AI Overviews); broken links and cited URLs that 404 (ChatGPT sometimes cites truncated URLs; redirect them); pages reachable only through the sitemap (legal, security and pricing pages are often orphaned, yet engines cite them); internal links through redirects and multi-hop redirect chains; prices shown only as images; invalid JSON-LD (a broken block is ignored whole); missing Organization schema with sameAs; an llms.txt that repeats retired positioning.

**Old pages.** Run the claim sweep over every crawled page. Pages nobody maintains are where outdated figures live.
