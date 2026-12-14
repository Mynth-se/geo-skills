#!/usr/bin/env python3
"""Map the Reddit threads and subreddits AI engines cite for your prompts.

Groups every reddit.com citation by subreddit and by thread, with how often it
is cited, by which engines, for which prompts, and whether the brand or
competitors were named in those answers. Threads cited for gap prompts (a
competitor named, the brand not) come first: those are the conversations that
shape the answer today.

Usage
  python3 reddit_map.py results.jsonl --facts facts.json [--csv threads.csv] [--top 30]
"""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import entity_names, entity_pattern, load_facts, load_results, md_table, write_csv  # noqa: E402

THREAD = re.compile(r"reddit\.com/r/([^/]+)(?:/comments/([a-z0-9]+)(?:/([^/?#]+))?)?", re.I)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--csv")
    ap.add_argument("--top", type=int, default=30)
    args = ap.parse_args()
    facts = load_facts(args.facts)
    brx = entity_pattern(entity_names(facts["brand"]))
    comps = [(c["name"], entity_pattern(entity_names(c))) for c in facts.get("competitors", [])]

    threads = defaultdict(lambda: {"sub": "", "title": "", "url": "", "cited": 0, "engines": set(), "prompts": set(), "gap": 0, "brand": 0, "comps": set()})
    subs = defaultdict(lambda: {"cited": 0, "threads": set()})
    for r in load_results(args.results):
        ans = r.get("answer") or ""
        b_in = bool(brx and brx.search(ans))
        named = [n for n, rx in comps if rx and rx.search(ans)]
        for c in r.get("citations", []):
            m = THREAD.search(c.get("url") or "")
            if not m:
                continue
            sub, tid, slug = m.group(1).lower(), m.group(2), m.group(3)
            key = tid or f"r/{sub}"
            t = threads[key]
            t["sub"] = sub
            t["title"] = (slug or "").replace("_", " ") or "(subreddit page)"
            t["url"] = f"https://www.reddit.com/r/{sub}/comments/{tid}/" if tid else f"https://www.reddit.com/r/{sub}/"
            t["cited"] += 1
            t["engines"].add(r.get("engine", ""))
            t["prompts"].add(r.get("prompt", ""))
            t["brand"] += b_in
            t["gap"] += (not b_in and bool(named))
            t["comps"].update(named)
            subs[sub]["cited"] += 1
            subs[sub]["threads"].add(key)
    if not threads:
        print("No Reddit citations in these results.")
        return
    rows = sorted(threads.values(), key=lambda t: (-t["gap"], -t["cited"]))
    print("## Subreddits\n")
    print(md_table([[f"r/{s}", v["cited"], len(v["threads"])] for s, v in sorted(subs.items(), key=lambda kv: -kv[1]["cited"])], ["Subreddit", "Citations", "Threads"]))
    print("\n## Threads\n")
    print(md_table([[t["url"], t["title"][:60], t["cited"], t["gap"], t["brand"], ", ".join(sorted(t["comps"])) or "-", ", ".join(sorted(t["engines"]))] for t in rows[: args.top]],
                   ["Thread", "Title (from URL)", "Cited", "In gap answers", "Brand named", "Competitors named", "Engines"]))
    if args.csv:
        write_csv(args.csv, [{**t, "engines": sorted(t["engines"]), "prompts": sorted(t["prompts"]), "comps": sorted(t["comps"])} for t in rows])


if __name__ == "__main__":
    main()
