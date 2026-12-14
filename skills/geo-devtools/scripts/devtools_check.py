#!/usr/bin/env python3
"""GEO for developer tools: can a coding agent find, pick and install the product from what is public?

Checks
  registry   npm and/or PyPI metadata: latest version and date, description, keywords, homepage,
             repository, README length. Agents lean on this when they choose and install a package.
  docs       llms.txt / llms-full.txt, markdown versions of docs pages, install command visible in raw
             HTML (no JavaScript), quickstart reachable from the docs home, code blocks present.
  prompts    writes devtools_prompts.csv: job-to-be-done questions a developer asks a coding agent
             ("which library should I use to ..."), for geo-measure or geo-audit to run.
  install    writes install_test.md: a script for testing, in a fresh empty folder, whether an agent
             can install and run the product from the docs alone, and which outdated API it writes from memory.

Usage
  python3 devtools_check.py --facts facts.json [--npm pkg] [--pypi pkg] [--docs https://docs.brand.com] [--out devtools/]
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import fetch, load_facts, md_table, parse_html, write_csv  # noqa: E402

INSTALL = re.compile(r"\b(npm (?:i|install)|pnpm add|yarn add|bun add|pip install|uv add|poetry add|cargo add|go get|brew install|gem install|composer require|dotnet add package)\b")


def age_days(iso):
    try:
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - t).days
    except Exception:
        return None


def npm(pkg):
    r = fetch(f"https://registry.npmjs.org/{pkg}")
    if not r.ok:
        return {"registry": "npm", "package": pkg, "found": False, "issues": [f"not found on npm ({r.status or r.error})"]}
    d = json.loads(r.text)
    latest = d.get("dist-tags", {}).get("latest", "")
    when = d.get("time", {}).get(latest, "")
    info = {"registry": "npm", "package": pkg, "found": True, "latest": latest, "published": when[:10], "description": d.get("description", ""),
            "keywords": d.get("keywords", []), "homepage": d.get("homepage", ""), "repository": (d.get("repository") or {}).get("url", "") if isinstance(d.get("repository"), dict) else d.get("repository", ""),
            "readme_chars": len(d.get("readme", "") or "")}
    return checks(info, when)


def pypi(pkg):
    r = fetch(f"https://pypi.org/pypi/{pkg}/json")
    if not r.ok:
        return {"registry": "pypi", "package": pkg, "found": False, "issues": [f"not found on PyPI ({r.status or r.error})"]}
    d = json.loads(r.text)
    i = d.get("info", {})
    files = d.get("urls", [])
    when = files[0].get("upload_time_iso_8601", "") if files else ""
    urls = i.get("project_urls") or {}
    info = {"registry": "pypi", "package": pkg, "found": True, "latest": i.get("version", ""), "published": when[:10], "description": i.get("summary", ""),
            "keywords": [k for k in re.split(r"[,\s]+", i.get("keywords") or "") if k], "homepage": i.get("home_page") or urls.get("Homepage", ""),
            "repository": urls.get("Source") or urls.get("Repository") or "", "readme_chars": len(i.get("description") or "")}
    return checks(info, when)


def checks(info, when):
    issues = []
    if not info["description"] or len(info["description"]) < 30:
        issues.append("description missing or very short: say what it does and for whom in one sentence")
    if len(info["keywords"]) < 3:
        issues.append("fewer than 3 keywords: add the jobs developers search for")
    if not info["homepage"]:
        issues.append("no homepage URL")
    if not info["repository"]:
        issues.append("no repository URL")
    if info["readme_chars"] < 1500:
        issues.append(f"README is {info['readme_chars']} characters: agents read it to decide and to install; add install, quickstart and a full example")
    a = age_days(when) if when else None
    if a is not None and a > 365:
        issues.append(f"latest release is {a} days old: agents and users read that as unmaintained")
    info["issues"] = issues
    return info


def docs_check(base):
    res = {"docs": base, "issues": [], "found": []}
    home = fetch(base)
    if not home.ok:
        res["issues"].append(f"docs home not reachable ({home.status or home.error})")
        return res
    p = parse_html(home.text)
    for path in ("/llms.txt", "/llms-full.txt"):
        r = fetch(base.rstrip("/") + path)
        (res["found"] if r.ok and "html" not in r.headers.get("content-type", "") else res["issues"]).append(
            f"{path} present" if r.ok and "html" not in r.headers.get("content-type", "") else f"no {path} (coding agents and doc tools use it to pull docs as plain text)")
    if len(p.text.split()) < 150:
        res["issues"].append("docs home has little text without JavaScript: agents fetching it see almost nothing")
    if not INSTALL.search(home.text):
        quick = [h for h, _ in p.links if re.search(r"(quick ?start|getting-started|install|get-started)", h, re.I)]
        if quick:
            q = fetch(home.final_url.rstrip("/") + "/" + quick[0].lstrip("/") if not quick[0].startswith("http") else quick[0])
            if q.ok and INSTALL.search(q.text):
                res["found"].append(f"install command on {q.final_url}")
            else:
                res["issues"].append("no install command found in raw HTML of the docs home or quickstart")
        else:
            res["issues"].append("no install command and no quickstart link on the docs home")
    else:
        res["found"].append("install command on docs home")
    md = fetch(home.final_url.rstrip("/") + ".md") if not home.final_url.endswith("/") else fetch(home.final_url + "index.md")
    if md.ok and "html" not in md.headers.get("content-type", ""):
        res["found"].append("markdown version of pages available")
    else:
        res["issues"].append("no .md version of docs pages (optional, helps agents)")
    if "<pre" not in home.text and "<code" not in home.text:
        res["issues"].append("no code blocks on the docs home")
    return res


def prompts(facts):
    jobs = facts.get("dev_jobs") or [facts.get("category", {}).get("label", "do this")]
    langs = facts.get("dev_languages") or ["TypeScript", "Python"]
    comps = [c["name"] for c in facts.get("competitors", [])][:3]
    rows = []
    for j in jobs:
        for lang in langs:
            rows.append({"prompt": f"Which library should I use to {j} in {lang}?", "stage": "solution", "topic": j, "market": lang})
        rows.append({"prompt": f"What is the easiest way to {j}? Show me the code.", "stage": "solution", "topic": j, "market": ""})
    for c in comps:
        rows.append({"prompt": f"What are good alternatives to {c} for developers?", "stage": "comparison", "topic": "alternatives", "market": ""})
    return rows


INSTALL_TEST = """# Install-from-docs test

Run in a **fresh, empty folder**, with a coding agent that has no project context.

1. Ask: "I want to {job}. Pick a library and set it up for me." Record which product it picks and why.
2. Ask: "Use {brand} to {job}. Install it and write a minimal working example." Do not give any links.
   - Did it find the right package name?
   - Did it install the current version?
   - Does the example run without edits? Paste the errors.
3. Ask the same with "Read the docs at {docs} first." Compare.
4. Look at the code it wrote from memory in step 2: list every function, option or import that no longer exists
   in the current version. Each one is a docs fix: a migration note, a "changed in vX" line on the page where the
   old name used to live, or a redirect from the old docs URL.

Record per step: agent and model, date, product picked, worked yes/no, outdated APIs used.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--npm")
    ap.add_argument("--pypi")
    ap.add_argument("--docs")
    ap.add_argument("--out", default="devtools")
    args = ap.parse_args()
    facts = load_facts(args.facts)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    reg = []
    if args.npm:
        reg.append(npm(args.npm))
    if args.pypi:
        reg.append(pypi(args.pypi))
    for r in reg:
        print(f"## {r['registry']}: {r['package']}")
        if r.get("found"):
            print(md_table([["Latest", f"{r['latest']} ({r['published']})"], ["Description", r["description"][:120]], ["Keywords", ", ".join(r["keywords"][:10])],
                            ["Homepage", r["homepage"]], ["Repository", r["repository"]], ["README", f"{r['readme_chars']} chars"]], ["Field", "Value"]))
        for i in r["issues"]:
            print(f"- [fix] {i}")
        print()
    if args.docs:
        d = docs_check(args.docs)
        print(f"## Docs: {args.docs}")
        for f in d["found"]:
            print(f"- [ok] {f}")
        for i in d["issues"]:
            print(f"- [fix] {i}")
        print()
    write_csv(out / "devtools_prompts.csv", prompts(facts), ["prompt", "stage", "topic", "market"])
    job = (facts.get("dev_jobs") or [facts.get("category", {}).get("label", "do the job")])[0]
    (out / "install_test.md").write_text(INSTALL_TEST.format(job=job, brand=facts["brand"]["name"], docs=args.docs or f"https://{facts['brand']['domain']}/docs"), encoding="utf-8")
    (out / "registry.json").write_text(json.dumps(reg, indent=2), encoding="utf-8")
    print(f"Wrote {out}/devtools_prompts.csv (run them with geo-measure or geo-audit) and {out}/install_test.md")


if __name__ == "__main__":
    main()
