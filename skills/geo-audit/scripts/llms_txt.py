#!/usr/bin/env python3
"""Generate or validate /llms.txt (the llmstxt.org format) from the brand's facts.

llms.txt is a short markdown file at the site root: an H1 with the name, a
blockquote summary, then sections of links with one-line descriptions. No AI
engine has committed to reading it, so treat it as cheap insurance, never as the
fix. What matters is that it says exactly what facts.json says, because an old
llms.txt with outdated positioning is one more source of wrong claims.

Usage
  python3 llms_txt.py generate --facts facts.json --crawl crawl.json [--out llms.txt] [--max-links 40]
  python3 llms_txt.py validate https://example.com/llms.txt --facts facts.json [--check-links]
  python3 llms_txt.py validate llms.txt --facts facts.json
"""
import argparse
import re
import sys
import urllib.parse
from collections import OrderedDict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import compile_claim_rules, fetch, load_facts, load_json  # noqa: E402

SECTION_RULES = [
    ("Products", re.compile(r"/(product|products|features?|platform|solutions?|tjanster|tjänster|produkter|services?)(/|$)", re.I)),
    ("Pricing and plans", re.compile(r"/(pricing|plans|priser|pris)(/|$)", re.I)),
    ("Customers and case studies", re.compile(r"/(customers?|case-stud(y|ies)|kunder|references?)(/|$)", re.I)),
    ("Guides and articles", re.compile(r"/(blog|guides?|resources?|learn|academy|artiklar|insights|news)(/|$)", re.I)),
    ("Docs and help", re.compile(r"/(docs?|help|support|faq|kb|knowledge|hjalp|hjälp)(/|$)", re.I)),
    ("Company", re.compile(r"/(about|company|team|careers|contact|om-oss|kontakt|press)(/|$)", re.I)),
    ("Legal", re.compile(r"/(terms|privacy|legal|security|villkor|integritet|gdpr|dpa)(/|$)", re.I)),
]


def clean_title(title, brand):
    t = re.split(r"\s+[|\-\u2013\u2014:]\s+", title or "")[0].strip()
    return t if t and t.lower() != brand.lower() else (title or "").strip()


def generate(facts, crawl, max_links=40):
    b = facts["brand"]
    name = b["name"]
    d = facts.get("descriptions", {})
    summary = d.get("short") or d.get("one_line") or ""
    sections = OrderedDict((s, []) for s, _ in SECTION_RULES)
    sections["Other key pages"] = []
    pages = crawl.get("pages", {}) if crawl else {}
    cands = []
    for url, p in pages.items():
        if p.get("status") != 200 or p.get("noindex") or p.get("redirects") or "title" not in p:
            continue
        path = urllib.parse.urlsplit(url).path
        if path in ("", "/"):
            continue
        inl = len(crawl.get("inlinks", {}).get(url, []))
        cands.append((inl, url, p))
    cands.sort(key=lambda x: (-x[0], x[1]))
    used = 0
    for _, url, p in cands:
        if used >= max_links:
            break
        path = urllib.parse.urlsplit(url).path
        sec = next((s for s, rx in SECTION_RULES if rx.search(path)), "Other key pages")
        if sec == "Guides and articles" and len(sections[sec]) >= 12:
            continue
        desc = (p.get("description") or "").strip().rstrip(".")
        line = f"- [{clean_title(p.get('title', ''), name)}]({url})" + (f": {desc}" if desc else "")
        sections[sec].append(line.replace("\u2014", ",").replace(" \u2013 ", ", "))
        used += 1
    for prod in facts.get("products", []):
        if prod.get("url") and not any(prod["url"] in l for l in sections["Products"]):
            sections["Products"].insert(0, f"- [{prod['name']}]({prod['url']}): {prod.get('description', '').rstrip('.')}")
    out = [f"# {name}", "", f"> {summary}", ""]
    if d.get("medium") and d.get("medium") != summary:
        out += [d["medium"], ""]
    facts_list = [f["text"] for f in facts.get("facts", [])]
    c = facts.get("company", {})
    co = [x for x in [c.get("legal_name"), f"founded {c['founded']}" if c.get("founded") else "", c.get("hq")] if x]
    if facts_list or co:
        out += ["## Key facts", ""] + [f"- {t}" for t in facts_list]
        if co:
            out += [f"- Company: {', '.join(co)}"]
        out += [""]
    for sec, lines in sections.items():
        if lines:
            out += [f"## {sec}" if sec != "Legal" else "## Optional", ""] + lines + [""]
    return "\n".join(out).rstrip() + "\n"


def validate(text, facts, check_links=False):
    issues = []
    lines = text.splitlines()
    first = next((l for l in lines if l.strip()), "")
    if not first.startswith("# "):
        issues.append(("error", "first line must be an H1 with the site or brand name"))
    if not any(l.startswith("> ") for l in lines[:8]):
        issues.append(("warning", "no blockquote summary near the top"))
    brand = facts.get("brand", {}).get("name")
    if brand and brand.lower() not in first.lower():
        issues.append(("warning", f"H1 does not contain the brand name '{brand}'"))
    links = re.findall(r"\[([^\]]+)\]\(([^)\s]+)\)", text)
    if not links:
        issues.append(("warning", "no links: llms.txt should point to the key pages"))
    if not re.search(r"^## ", text, re.M):
        issues.append(("warning", "no ## sections"))
    if "\u2014" in text:
        issues.append(("warning", "contains em dashes"))
    for r in compile_claim_rules(facts):
        for m in r["regex"].finditer(text):
            issues.append(("error", f"{r['rule']}: \"{m.group(0)}\"" + (f" -> {r['fix']}" if r["fix"] else "")))
    if len(text) > 50000:
        issues.append(("info", f"{len(text)} characters: keep llms.txt short, put depth in llms-full.txt"))
    if check_links:
        for title, url in links:
            r = fetch(url, method="HEAD")
            if r.status in (405, 403, None):
                r = fetch(url)
            if not r.ok:
                issues.append(("error", f"link fails: {url} ({r.status or r.error})"))
            elif r.chain:
                issues.append(("warning", f"link redirects: {url} -> {r.final_url}"))
    return issues, len(links)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--facts", required=True)
    g.add_argument("--crawl", help="crawl.json from geo-site-audit/crawl_audit.py")
    g.add_argument("--out")
    g.add_argument("--max-links", type=int, default=40)
    v = sub.add_parser("validate")
    v.add_argument("source", help="URL or file")
    v.add_argument("--facts")
    v.add_argument("--check-links", action="store_true")
    args = ap.parse_args()

    if args.cmd == "generate":
        txt = generate(load_facts(args.facts), load_json(args.crawl) if args.crawl else {}, args.max_links)
        if args.out:
            Path(args.out).write_text(txt, encoding="utf-8")
            print(f"written to {args.out}\n")
        print(txt)
        return
    src = args.source
    if src.startswith("http"):
        r = fetch(src)
        if not r.ok:
            raise SystemExit(f"could not fetch {src}: {r.status or r.error}")
        if "html" in r.headers.get("content-type", ""):
            print("warning: served as HTML, should be text/plain or text/markdown")
        text = r.text
    else:
        text = Path(src).read_text(encoding="utf-8")
    issues, n = validate(text, load_facts(args.facts) if args.facts else {}, args.check_links)
    print(f"{n} links checked for structure.")
    for lvl, msg in issues:
        print(f"[{lvl}] {msg}")
    print(f"\n{sum(1 for l, _ in issues if l == 'error')} error(s)")
    sys.exit(1 if any(l == "error" for l, _ in issues) else 0)


if __name__ == "__main__":
    main()
