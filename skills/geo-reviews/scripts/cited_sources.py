#!/usr/bin/env python3
"""Rank the sources AI engines cite, and sort them into classes you can act on.

Classes: own, competitor, review, directory, ugc (Reddit, YouTube, forums),
reference, editorial, listicle, other. Each class maps to a skill:
  directory -> geo-directory-profiles   review -> geo-reviews
  ugc       -> geo-reddit               editorial/listicle -> geo-editorial-outreach

For each source it reports how often it is cited, in how many prompts, by which
engines, and whether the brand was named in those answers. A source that is
cited a lot in answers where competitors are named and the brand is not is a
target.

Usage
  python3 cited_sources.py results.jsonl --facts facts.json [--class review] [--csv out.csv] [--top 40]
"""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import (classify_url, entity_names, entity_pattern, host_of, load_domains,  # noqa: E402
                        load_facts, load_results, md_table, write_csv)


def build(results, facts):
    brand = facts.get("brand", {})
    own = [brand.get("domain", "")] + brand.get("other_domains", [])
    brand_rx = entity_pattern(entity_names(brand))
    comps = facts.get("competitors", [])
    comp_rx = [(c["name"], entity_pattern(entity_names(c))) for c in comps]
    comp_domains = {c["domain"]: c["name"] for c in comps if c.get("domain")}
    domains = load_domains()

    stats = defaultdict(lambda: {"citations": 0, "prompts": set(), "engines": set(), "urls": defaultdict(int),
                                 "brand_named": 0, "brand_absent_comp_named": 0, "answers": 0})
    for r in results:
        answer = r.get("answer", "")
        brand_in = bool(brand_rx and brand_rx.search(answer))
        comp_in = [n for n, rx in comp_rx if rx and rx.search(answer)]
        seen_hosts = set()
        for c in r.get("citations", []):
            url = c.get("url", "")
            if not url:
                continue
            host = host_of(url)
            s = stats[host]
            s["citations"] += 1
            s["urls"][url.split("#")[0]] += 1
            s["engines"].add(r.get("engine", "unknown"))
            s["prompts"].add(r.get("prompt_id") or r.get("prompt", ""))
            if host not in seen_hosts:
                seen_hosts.add(host)
                s["answers"] += 1
                if brand_in:
                    s["brand_named"] += 1
                elif comp_in:
                    s["brand_absent_comp_named"] += 1
            s.setdefault("cls", classify_url(url, own, comp_domains, domains))
    rows = []
    for host, s in stats.items():
        top_url = max(s["urls"].items(), key=lambda kv: kv[1])[0]
        rows.append({
            "host": host, "class": s["cls"], "citations": s["citations"], "answers": s["answers"],
            "prompts": len(s["prompts"]), "engines": ", ".join(sorted(s["engines"])),
            "brand_named_in": s["brand_named"], "gap_answers": s["brand_absent_comp_named"],
            "top_url": top_url, "distinct_urls": len(s["urls"]),
        })
    rows.sort(key=lambda r: (-r["gap_answers"], -r["citations"]))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--class", dest="cls", help="only this class (comma separated allowed)")
    ap.add_argument("--csv", help="write all rows to CSV")
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args()

    rows = build(load_results(args.results), load_facts(args.facts))
    if args.cls:
        keep = {c.strip() for c in args.cls.split(",")}
        rows = [r for r in rows if r["class"] in keep]
    if args.csv:
        write_csv(args.csv, rows)
    print(md_table([[r["host"], r["class"], r["citations"], r["prompts"], r["gap_answers"], r["brand_named_in"],
                     r["engines"], r["top_url"]] for r in rows[: args.top]],
                   ["source", "class", "citations", "prompts", "gap answers", "brand named", "engines", "most cited URL"]))
    by_cls = defaultdict(int)
    for r in rows:
        by_cls[r["class"]] += r["citations"]
    print("\nCitations by class: " + ", ".join(f"{k} {v}" for k, v in sorted(by_cls.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
