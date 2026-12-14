---
name: geo-site-audit
description: Technical GEO audit of a website - can AI crawlers (OAI-SearchBot, ChatGPT-User, PerplexityBot, Claude, Googlebot, Bingbot) reach it, and can they read and cite it without JavaScript. Checks robots.txt per AI bot, firewall or CDN blocks, sitemap, orphan pages, redirect chains, broken links, noindex and nosnippet, canonicals, JSON-LD and thin or JS-only pages. Use for a technical GEO or citability review of any site.
---

# Site audit: can AI engines reach, read and quote the site?

If a crawler cannot fetch a page, or the page is empty without JavaScript, nothing else in GEO matters for that page. Most AI crawlers do not run JavaScript. Googlebot does, slowly; the AI search bots mostly read raw HTML.

## Steps

1. **Crawler access.**
   ```bash
   python3 scripts/ai_bots.py https://brand.com --paths / /pricing /blog/ --probe --json bots.json
   ```
   - Search and user-triggered bots (OAI-SearchBot, ChatGPT-User, Claude-SearchBot, Claude-User, PerplexityBot, Perplexity-User, Googlebot, Bingbot, Applebot, DuckAssistBot) must be allowed on pages that should appear in answers. Bingbot matters for Copilot and many tools that use Bing's index.
   - Training bots (GPTBot, ClaudeBot, Google-Extended, CCBot...) are a business choice. Blocking them does not remove the brand from AI search, but say what it costs: models trained without the brand's pages know less about it.
   - `--probe` compares bot user agents with a browser. A 403 only for bots means a firewall or CDN rule (e.g. a "block AI bots" setting), which robots.txt never shows. Confirm with real logs (geo-ai-traffic), because some CDNs verify bots by IP.
2. **Crawl as an AI crawler sees it.**
   ```bash
   python3 scripts/crawl_audit.py https://brand.com --max-pages 300 --json crawl.json --md crawl.md
   # or audit exactly the pages AI cites: --urls cited_urls.txt
   ```
3. **Read `crawl.md` and prioritise:**
   - Fix now: blocked search bots, pages that are near empty without JavaScript, noindex or nosnippet on pages that should be cited (nosnippet stops Google quoting the page in AI Overviews), broken internal links, invalid JSON-LD, cited URLs that 404.
   - Fix this month: pages only reachable through the sitemap (engines and crawlers find them late or never; important legal and pricing pages are often here), internal links that go through redirects (link to the final URL), redirect chains with several hops (e.g. http to www to https), sitemap URLs that redirect or are noindex, missing Organization schema.
   - Nice to have: llms.txt, meta descriptions, duplicate titles.
4. **Cross-check with citations.** The pages AI cites most (from geo-measure `sources.csv` or Mynth MCP `list_citations`) get fixed first. Also check those URLs: ChatGPT sometimes cites truncated URLs that 404; redirect them to the right page.
5. **Old pages still live.** Pass `crawl.json` to geo-claims-audit (`claim_scan.py --crawl crawl.json`) to find outdated claims on pages nobody maintains.
6. If the Mynth MCP is connected, `get_technical_audit` and `list_audit_findings` give the same checks with history. Running a new audit uses quota: ask first.

## Rules
- Report what you measured, with the URL. "4 pages are only in the sitemap: /terms, /security, ..." beats "internal linking could be improved".
- Do not recommend blocking or unblocking training bots without stating it is a choice.
- Rerun the same audit after fixes and compare; do not claim a fix you have not seen live.

## Output
`bots.json`, `crawl.json` (reused by other skills), `crawl.md` with page and site findings.
