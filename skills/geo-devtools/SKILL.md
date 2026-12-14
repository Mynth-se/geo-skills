---
name: geo-devtools
description: GEO for developer tools, APIs and SDKs - check whether coding agents (Claude Code, Cursor, Codex, Copilot) recommend the product, can install it from public docs alone, and which outdated API they write from memory. Checks npm and PyPI metadata, llms.txt and docs readability, and drafts the developer prompt set. Use for devtools, API products, SDKs and open-source libraries.
---

# GEO for developer tools

For a devtool, the buyer is often a coding agent. It picks a library from its training data and a quick search, reads the package registry and the README, and writes code from memory. If the registry entry is thin, the docs need JavaScript, or the old API is what the model remembers, the agent picks a competitor or writes broken code with your name on it.

## Steps
1. Add to facts.json: `dev_jobs` (what developers want done, in their words: "send transactional email", "parse PDFs") and `dev_languages`.
2. Run:
   ```bash
   python3 scripts/devtools_check.py --facts facts.json --npm your-package --pypi your-package --docs https://docs.brand.com --out devtools/
   ```
   Fix every `[fix]` line: one-sentence description of what it does and for whom, keywords that match the jobs, homepage and repository links, a README with install, quickstart and a full example, regular releases, docs that read without JavaScript, `llms.txt` and `llms-full.txt` on the docs domain, install command in plain HTML.
3. Measure with the generated `devtools/devtools_prompts.csv` (geo-measure or geo-audit): who gets recommended for each job and language.
4. Run the install test in `devtools/install_test.md` with two or three coding agents in a fresh, empty folder. Record: product picked, install worked, example ran, outdated APIs used.
5. Every outdated API the agent writes is a docs fix: a migration note and a "renamed in vX" line on the page where the old name lived, redirects from old docs URLs, and the current example first on the page.
6. Rerun after releases. Models learn slowly; search-grounded agents pick changes up within weeks.

## Rules
- Test in a clean folder, without project files or memory that mention the product.
- Record the agent, model and date for every result; behaviour changes between versions.
- Do not stuff keywords; describe the jobs developers actually name.
