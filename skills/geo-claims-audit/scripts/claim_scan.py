#!/usr/bin/env python3
"""Find the brand's own pages (and third-party pages) that still say what AI keeps repeating wrongly.

Mynth's most repeated finding: most wrong claims about a brand in AI answers
come from the brand's own older pages that are still live (old blog posts,
knowledge base articles, legacy product pages, llms.txt, PDFs that are text).
This script sweeps pages for the banned claims and outdated facts in facts.json
and lists every hit with its context, so each one can be fixed at the source.

Sources (combine freely)
  --crawl crawl.json      text already collected by crawl_audit.py (no refetch)
  --urls urls.txt         fetch these URLs (e.g. third-party pages AI cites)
  --site https://x.com    crawl the site first (uses crawl_audit.py next to this file)
  --files a.md b.html     local files

Usage
  python3 claim_scan.py --facts facts.json --crawl crawl.json [--csv hits.csv] [--md hits.md]
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import compile_claim_rules, fetch, load_facts, load_json, md_table, parse_html, scan_text, write_csv  # noqa: E402


def texts_from_crawl(path):
    c = load_json(path)
    for url, p in c.get("pages", {}).items():
        if p.get("text"):
            yield p.get("final_url") or url, p["text"]


def texts_from_urls(urls):
    for u in urls:
        r = fetch(u)
        if not r.ok:
            yield u, None
            continue
        body = r.text
        yield r.final_url, parse_html(body).text if "html" in r.headers.get("content-type", "html") else body


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--crawl")
    ap.add_argument("--urls")
    ap.add_argument("--site")
    ap.add_argument("--max-pages", type=int, default=300)
    ap.add_argument("--files", nargs="*", default=[])
    ap.add_argument("--csv")
    ap.add_argument("--md")
    args = ap.parse_args()

    facts = load_facts(args.facts)
    rules = compile_claim_rules(facts)
    if not rules:
        raise SystemExit("facts.json has no banned_claims or outdated_facts patterns to scan for")

    sources = []
    if args.site:
        from crawl_audit import crawl  # same folder
        c = crawl(args.site, args.max_pages)
        sources += [(p.get("final_url") or u, p.get("text")) for u, p in c["pages"].items() if p.get("text")]
    if args.crawl:
        sources += list(texts_from_crawl(args.crawl))
    if args.urls:
        urls = [l.strip() for l in Path(args.urls).read_text(encoding="utf-8").splitlines() if l.strip()]
        sources += list(texts_from_urls(urls))
    for f in args.files:
        raw = Path(f).read_text(encoding="utf-8", errors="replace")
        sources.append((f, parse_html(raw).text if f.endswith((".html", ".htm")) else raw))
    if not sources:
        ap.error("give --crawl, --urls, --site or --files")

    hits, unreadable = [], []
    for where, text in sources:
        if text is None:
            unreadable.append(where)
            continue
        for h in scan_text(text, rules):
            hits.append({"source": where, **h})

    by_rule = defaultdict(set)
    for h in hits:
        by_rule[(h["kind"], h["rule"], h["fix"])].add(h["source"])
    print(f"Scanned {len(sources) - len(unreadable)} page(s) or file(s). {len(hits)} hit(s) on {len({h['source'] for h in hits})} source(s).\n")
    if by_rule:
        print(md_table([[k, r, len(s), f or "-"] for (k, r, f), s in sorted(by_rule.items(), key=lambda kv: -len(kv[1]))],
                       ["Kind", "Rule", "Pages", "Correct wording"]))
        print()
        print(md_table([[h["source"], h["rule"], h["match"], h["context"]] for h in hits[:300]], ["Page", "Rule", "Match", "Context"]))
    if unreadable:
        print("\nCould not read (check by hand, often bot protection): " + ", ".join(unreadable))
    if args.csv:
        write_csv(args.csv, hits, ["source", "kind", "id", "rule", "match", "fix", "context"])
    if args.md:
        lines = ["# Claim sweep", "", f"{len(hits)} hit(s).", "",
                 md_table([[h["source"], h["rule"], h["match"], h["fix"], h["context"]] for h in hits], ["Page", "Rule", "Match", "Correct", "Context"])]
        Path(args.md).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
