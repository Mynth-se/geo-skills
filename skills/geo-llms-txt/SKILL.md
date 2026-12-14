---
name: geo-llms-txt
description: Generate or validate a site's /llms.txt from the brand's approved facts and its real page structure, and catch outdated positioning or banned claims in an existing llms.txt. Use when someone asks for an llms.txt, or when auditing what a site tells AI crawlers about itself.
---

# llms.txt

`/llms.txt` is a markdown file at the site root (llmstxt.org): an H1 with the name, a blockquote summary, then sections of links with one-line descriptions. Be honest about its weight: no major AI engine has committed to using it. It is cheap insurance, not a fix.

The real risk is the opposite: an llms.txt written once and forgotten keeps old taglines, old figures and claims the brand no longer makes, and becomes one more source of wrong AI answers. In client work an outdated llms.txt has carried exactly the positioning the brand was trying to retire.

## Generate
1. Need `facts.json` (geo-ground-truth) and ideally `crawl.json` from geo-site-audit (for real titles, descriptions and which pages are linked most).
2. Run:
   ```bash
   python3 scripts/llms_txt.py generate --facts facts.json --crawl crawl.json --out llms.txt
   ```
   It uses the approved short and medium descriptions, the citable facts, company facts, products, and the most linked live pages grouped into sections (products, pricing, customers, guides, docs, company; legal under Optional). Pages that redirect, fail or are noindex are left out.
3. Edit by hand: keep it short (under ~40 links), make every link description say what a reader learns on that page, put the pages that answer buyer questions first.
4. Lint and check links:
   ```bash
   python3 scripts/llms_txt.py validate llms.txt --facts facts.json --check-links
   python3 scripts/lint_text.py llms.txt --facts facts.json
   ```
5. Publish at `https://domain/llms.txt` served as text (not an HTML page). Optional: `llms-full.txt` with the full text of key pages.

## Validate an existing one
```bash
python3 scripts/llms_txt.py validate https://brand.com/llms.txt --facts facts.json --check-links
```
Flags structure problems, banned claims, outdated figures, em dashes, dead and redirecting links.

## Rules
- It says exactly what facts.json says, nothing more.
- Update it whenever facts.json changes, in the same change.
- Never present llms.txt as the reason visibility will rise.
