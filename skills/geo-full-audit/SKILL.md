---
name: geo-full-audit
description: Run a complete GEO audit of a domain in one go - AI crawler access, crawlability without JavaScript, outdated or banned claims on the brand's own pages, schema and llms.txt - and turn it into one prioritised action list, then connect it to measurement and the other geo- skills. Use when someone asks for a GEO audit, AI visibility audit, AEO audit or "roast" of a site.
---

# Full GEO audit

The entry point. One command checks everything that can be checked on the site itself; measurement then tells you which of those pages AI actually uses. The result is one list ordered by what to fix now, this month, and later.

## Steps

1. **Facts first.** If there is no `facts.json`, build at least a minimal one (geo-ground-truth): brand name, domain, competitors, banned claims and outdated facts. Without it the claim checks are skipped, and those are usually the most valuable part.
2. **Run the site audit:**
   ```bash
   python3 scripts/run_audit.py https://brand.com --facts facts.json --out audit/ --max-pages 200
   ```
   It checks robots.txt for every AI crawler and probes the home page with real bot user agents, crawls the site without JavaScript (noindex, nosnippet, JS-only pages, orphans, redirects, broken links, sitemap), sweeps every crawled page for banned claims and outdated figures, validates the home page JSON-LD against facts.json, and validates llms.txt if there is one. Output: `audit/audit.md`, `crawl.json`, `bots.json`, `claims.csv`.
3. **Measure** (geo-measure or the Mynth MCP; ask before starting a paid run): visibility, citations and the sources the engines use. Without measurement, the audit says what is broken but not what matters most.
4. **Join the two.** Move fixes on pages that AI cites (or that answer gap prompts) to the top. Add:
   - wrong claims in AI answers, traced to source (geo-claims-audit),
   - third-party profiles and listicles to fix (geo-directory-profiles, geo-editorial-outreach),
   - topics to write about (geo-content).
5. **Deliver** one action list: each item with the URL or platform, the exact problem, the exact fix (wording from facts.json where relevant), who does it, and priority. Lead with the three things that would change the most.
6. **Log** the baseline and every finding (geo-findings-log), and plan the recheck date.

## Rules
- Every item names a URL, platform or prompt. No generic advice.
- Separate facts (measured) from judgement (your recommendation).
- Never say a brand has zero visibility; say where competitors are present and where the opening is.
- No internal tool names in documents that go to a client.

## Output
`audit/audit.md` plus the prioritised action list.
