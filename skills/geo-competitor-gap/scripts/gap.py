#!/usr/bin/env python3
"""Map where competitors are named or cited and the brand is not, and what can realistically be won.

For each competitor: the prompts (and topics) where it is named and the brand is
not, per engine. For those gap answers: the sources the engines cited, sorted by
class with a reachability call:
  directory, review   reachable: claim or create the profile (geo-directory-profiles, geo-reviews)
  listicle, editorial reachable: ask to be added or corrected (geo-editorial-outreach)
  ugc                 reachable with care: answer honestly in the thread (geo-reddit)
  own                 the brand's own page is cited but the brand is not named: fix the page
  competitor          not reachable directly: answer the same question better on your own site (geo-content)
  reference, other    hard: earn it over time, or ignore

Usage
  python3 gap.py results.jsonl --facts facts.json [--md gap.md] [--csv targets.csv]
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import (classify_url, entity_names, entity_pattern, load_domains, load_facts,  # noqa: E402
                        load_results, md_table, write_csv)

REACH = {"directory": "reachable: profile", "review": "reachable: reviews", "listicle": "reachable: ask to be added",
         "editorial": "reachable: pitch or correction", "ugc": "reachable with care: honest reply",
         "own": "fix own page", "competitor": "not directly: out-answer on own site", "reference": "hard", "other": "check"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--md")
    ap.add_argument("--csv", help="target list of URLs cited in gap answers")
    args = ap.parse_args()
    facts = load_facts(args.facts)
    results = [r for r in load_results(args.results) if not r.get("error") and (r.get("answer") or "").strip()]
    brand = facts["brand"]
    brx = entity_pattern(entity_names(brand))
    comps = [(c["name"], entity_pattern(entity_names(c))) for c in facts.get("competitors", [])]
    own = [brand.get("domain", "")] + brand.get("other_domains", [])
    comp_dom = {c["domain"]: c["name"] for c in facts.get("competitors", []) if c.get("domain")}
    domains = load_domains()

    per_comp = {n: {"answers": 0, "gap": 0, "prompts": Counter(), "engines": Counter(), "topics": Counter()} for n, _ in comps}
    urls = defaultdict(lambda: {"count": 0, "competitors": set(), "prompts": set(), "engines": set()})
    gap_answers = 0
    for r in results:
        text = r["answer"]
        b_in = bool(brx and brx.search(text))
        named = [n for n, rx in comps if rx and rx.search(text)]
        for n in named:
            per_comp[n]["answers"] += 1
            if not b_in:
                per_comp[n]["gap"] += 1
                per_comp[n]["prompts"][r.get("prompt", "")] += 1
                per_comp[n]["engines"][r.get("engine", "")] += 1
                if r.get("topic"):
                    per_comp[n]["topics"][r["topic"]] += 1
        if named and not b_in:
            gap_answers += 1
            for c in r.get("citations", []):
                u = (c.get("url") or "").split("#")[0]
                if not u:
                    continue
                x = urls[u]
                x["count"] += 1
                x["competitors"].update(named)
                x["prompts"].add(r.get("prompt", ""))
                x["engines"].add(r.get("engine", ""))

    lines = [f"# Competitor gap: {brand['name']}", "",
             f"{len(results)} answers analysed, {gap_answers} name at least one competitor and not {brand['name']}.", "",
             "## Per competitor", "",
             md_table([[n, v["answers"], v["gap"], ", ".join(f"{e} {k}" for e, k in v["engines"].most_common()),
                        ", ".join(t for t, _ in v["topics"].most_common(3)) or "-"] for n, v in sorted(per_comp.items(), key=lambda kv: -kv[1]["gap"])],
                      ["Competitor", "Named in", "Without brand", "Engines (gap)", "Top topics (gap)"]), ""]
    for n, v in sorted(per_comp.items(), key=lambda kv: -kv[1]["gap"]):
        if v["prompts"]:
            lines += [f"### {n}: top gap prompts", ""] + [f"- {p} ({k})" for p, k in v["prompts"].most_common(8)] + [""]

    targets = []
    for u, x in urls.items():
        cls = classify_url(u, own, comp_dom, domains)
        targets.append({"url": u, "class": cls, "reach": REACH.get(cls, "check"), "cited": x["count"],
                        "prompts": len(x["prompts"]), "engines": ", ".join(sorted(x["engines"])), "competitors": ", ".join(sorted(x["competitors"]))})
    targets.sort(key=lambda t: (t["class"] in ("competitor", "reference", "other"), -t["cited"]))
    by_cls = Counter()
    for t in targets:
        by_cls[t["class"]] += t["cited"]
    lines += ["## Sources behind the gap answers", "",
              "Citations by class: " + ", ".join(f"{k} {v}" for k, v in by_cls.most_common()), "",
              md_table([[t["url"], t["class"], t["reach"], t["cited"], t["prompts"], t["competitors"]] for t in targets[:60]],
                       ["URL", "Class", "What to do", "Cited", "Prompts", "Competitors in those answers"]), "",
              "Realistic now: directory, review, listicle, editorial and ugc rows. Competitor-owned pages are won only by "
              "answering the same question better on the brand's own site. Reference sites are long term.", ""]
    out = "\n".join(lines)
    print(out)
    if args.md:
        Path(args.md).write_text(out, encoding="utf-8")
    if args.csv:
        write_csv(args.csv, targets)


if __name__ == "__main__":
    main()
