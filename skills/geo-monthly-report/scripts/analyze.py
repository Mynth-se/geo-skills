#!/usr/bin/env python3
"""Turn saved AI answers into the numbers Mynth reports: mentions and citations.

Metrics (overall, per engine, per topic and per stage)
  visibility      share of answers that name the brand
  share of voice  brand mentions / mentions of all tracked brands (one per answer per brand)
  citation share  citations pointing to the brand's domains / all citations
  cited in        share of answers that cite the brand's domains at least once
  position        average rank of the brand among tracked brands, by first mention (1 = named first)
Plus the same visibility for each competitor, and the gap list: prompts where a
competitor is named and the brand never is.

Input: results.jsonl from run_prompts.py, or an export from Bob or another tool
with prompt, engine, answer and citations fields.

Usage
  python3 analyze.py results.jsonl --facts facts.json [--run RUN_ID] [--json metrics.json] [--md report.md]
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import entity_names, entity_pattern, first_position, host_of, load_facts, load_results, md_table  # noqa: E402
from scoring import accuracy_checks, score_answer, untracked_names  # noqa: E402


def pct(a, b):
    return round(100.0 * a / b, 1) if b else 0.0


class Bucket:
    def __init__(self):
        self.answers = 0
        self.brand = 0
        self.mentions = defaultdict(int)
        self.cites = 0
        self.brand_cites = 0
        self.cited_in = 0
        self.positions = []
        self.tiers = defaultdict(lambda: defaultdict(int))

    def add(self, named, brand_name, n_cites, n_brand_cites, position, tiers=None):
        self.answers += 1
        for name, tier in (tiers or {}).items():
            self.tiers[name][tier] += 1
        for n in named:
            self.mentions[n] += 1
        if brand_name in named:
            self.brand += 1
        self.cites += n_cites
        self.brand_cites += n_brand_cites
        self.cited_in += 1 if n_brand_cites else 0
        if position:
            self.positions.append(position)

    def out(self, brand_name):
        total_m = sum(self.mentions.values())
        bt = self.tiers.get(brand_name, {})
        rec = bt.get("top_pick", 0) + bt.get("listed", 0)
        return {
            "recommended": pct(rec, self.answers),
            "top_pick": pct(bt.get("top_pick", 0), self.answers),
            "mentioned_only": pct(bt.get("mentioned", 0), self.answers),
            "negative": pct(bt.get("negative", 0), self.answers),
            "competitor_recommended": {k: pct(v.get("top_pick", 0) + v.get("listed", 0), self.answers)
                                       for k, v in sorted(self.tiers.items(), key=lambda kv: -(kv[1].get("top_pick", 0) + kv[1].get("listed", 0))) if k != brand_name},
            "answers": self.answers,
            "visibility": pct(self.brand, self.answers),
            "share_of_voice": pct(self.mentions.get(brand_name, 0), total_m),
            "citation_share": pct(self.brand_cites, self.cites),
            "cited_in": pct(self.cited_in, self.answers),
            "avg_position": round(sum(self.positions) / len(self.positions), 2) if self.positions else None,
            "citations": self.cites,
            "brand_citations": self.brand_cites,
            "competitors": {k: pct(v, self.answers) for k, v in sorted(self.mentions.items(), key=lambda kv: -kv[1]) if k != brand_name},
        }


def analyze(results, facts, run_id=None):
    brand = facts["brand"]
    bname = brand["name"]
    own = {d.lower() for d in [brand.get("domain", "")] + brand.get("other_domains", []) if d}
    patterns = [(bname, entity_pattern(entity_names(brand)))]
    patterns += [(c["name"], entity_pattern(entity_names(c))) for c in facts.get("competitors", [])]

    def is_own(url):
        h = host_of(url)
        return any(h == d or h.endswith("." + d) for d in own)

    overall = Bucket()
    groups = {"engine": defaultdict(Bucket), "topic": defaultdict(Bucket), "stage": defaultdict(Bucket), "market": defaultdict(Bucket)}
    per_prompt = defaultdict(lambda: {"prompt": "", "brand": 0, "answers": 0, "comps": defaultdict(int), "engines": set()})
    skipped = 0
    for r in results:
        if run_id and r.get("run_id") != run_id:
            continue
        answer = r.get("answer") or ""
        if r.get("error") or not answer.strip():
            skipped += 1
            continue
        found = [(first_position(rx, answer), name) for name, rx in patterns]
        found = sorted((p, n) for p, n in found if p is not None)
        named = [n for _, n in found]
        position = named.index(bname) + 1 if bname in named else None
        urls = [c.get("url", "") for c in r.get("citations", []) if c.get("url")]
        n_brand = sum(1 for u in urls if is_own(u))
        tiers = {n: t for n, (t, _) in score_answer(answer, patterns).items()}
        args = (named, bname, len(urls), n_brand, position, tiers)
        overall.add(*args)
        for g in groups:
            key = (r.get(g) or "").strip()
            if key:
                groups[g][key].add(*args)
        pp = per_prompt[r.get("prompt_id") or r.get("prompt")]
        pp["prompt"] = r.get("prompt", "")
        pp["answers"] += 1
        pp["engines"].add(r.get("engine", ""))
        pp["brand"] += bname in named
        for n in named:
            if n != bname:
                pp["comps"][n] += 1

    nobody = [v["prompt"] for v in per_prompt.values() if not v["comps"] and not v["brand"]]
    valid = [r for r in results if not r.get("error") and (r.get("answer") or "").strip() and (not run_id or r.get("run_id") == run_id)]
    untracked = [{"name": n, "answers": c, "example_prompt": p} for n, c, p in untracked_names(valid, patterns)][:25]
    accuracy = accuracy_checks(valid, facts)
    gaps = [{"prompt": v["prompt"], "answers": v["answers"], "competitors": dict(v["comps"])}
            for v in per_prompt.values() if v["brand"] == 0 and v["comps"]]
    gaps.sort(key=lambda g: -sum(g["competitors"].values()))
    strong = [v["prompt"] for v in per_prompt.values() if v["answers"] and v["brand"] == v["answers"]]
    return {
        "brand": bname,
        "run_id": run_id,
        "engines": sorted(groups["engine"]),
        "prompts": len(per_prompt),
        "skipped_answers": skipped,
        "overall": overall.out(bname),
        **{f"by_{g}": {k: b.out(bname) for k, b in sorted(groups[g].items())} for g in groups},
        "gap_prompts": gaps,
        "prompts_always_named": strong,
        "prompts_nobody_named": nobody,
        "untracked_competitors": untracked,
        "accuracy_issues": accuracy,
    }


def to_markdown(m):
    o = m["overall"]
    lines = [f"# AI visibility: {m['brand']}", "",
             f"{o['answers']} answers, {m['prompts']} prompts, engines: {', '.join(m['engines'])}."
             + (f" {m['skipped_answers']} answers skipped (errors or empty)." if m["skipped_answers"] else ""), "",
             md_table([["Visibility (named at all)", f"{o['visibility']} %"],
                       ["Recommended (top pick or listed option)", f"{o['recommended']} %"],
                       ["Top pick", f"{o['top_pick']} %"],
                       ["Mentioned only, not recommended", f"{o['mentioned_only']} %"],
                       ["Named only negatively", f"{o['negative']} %"], ["Share of voice", f"{o['share_of_voice']} %"],
                       ["Citation share", f"{o['citation_share']} % ({o['brand_citations']} of {o['citations']})"],
                       ["Cited in", f"{o['cited_in']} % of answers"],
                       ["Average position when named", o["avg_position"] or "not named"]], ["Metric", "Value"]), ""]
    if m["by_engine"]:
        lines += ["## Per engine", "", md_table([[k, v["answers"], f"{v['visibility']} %", f"{v['recommended']} %", f"{v['share_of_voice']} %",
                                                   f"{v['citation_share']} %", v["avg_position"] or "-"] for k, v in m["by_engine"].items()],
                                                 ["Engine", "Answers", "Visibility", "Recommended", "Share of voice", "Citation share", "Position"]), ""]
    if o["competitors"]:
        cr = o.get("competitor_recommended", {})
        lines += ["## Competitors", "", md_table([[m["brand"], f"{o['visibility']} %", f"{o['recommended']} %"]] +
                                                 [[k, f"{v} %", f"{cr.get(k, 0.0)} %"] for k, v in o["competitors"].items()], ["Brand", "Named", "Recommended"]), ""]
    if m.get("untracked_competitors"):
        lines += ["## Names AI recommends that you do not track", ""] + [f"- {u['name']} (listed in {u['answers']} answers, e.g. \"{u['example_prompt']}\")" for u in m["untracked_competitors"][:15]]
        lines += ["", "Check each one: a real competitor goes into facts.json, noise is ignored.", ""]
    if m.get("accuracy_issues"):
        lines += ["## What AI gets wrong", ""] + [f"- [{a['type']}] {a['engine']}: {a['detail']}. {a['fix']}" for a in m["accuracy_issues"][:20]] + [""]
    if m.get("prompts_nobody_named"):
        lines += ["## Questions where no brand is named (open field)", ""] + [f"- {p}" for p in m["prompts_nobody_named"][:15]] + [""]
    for g in ("topic", "stage", "market"):
        if m[f"by_{g}"]:
            lines += [f"## Per {g}", "", md_table([[k, v["answers"], f"{v['visibility']} %", f"{v['citation_share']} %"]
                                                   for k, v in sorted(m[f'by_{g}'].items(), key=lambda kv: kv[1]['visibility'])],
                                                  [g.title(), "Answers", "Visibility", "Citation share"]), ""]
    if m["gap_prompts"]:
        lines += ["## Gap prompts (competitors named, brand never)", ""]
        lines += [f"- {g['prompt']}  ({', '.join(f'{k} {v}' for k, v in g['competitors'].items())})" for g in m["gap_prompts"][:40]]
        lines += [""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results")
    ap.add_argument("--facts", required=True)
    ap.add_argument("--run", help="only this run_id")
    ap.add_argument("--json", help="write metrics JSON (input for geo-monthly-report)")
    ap.add_argument("--md", help="write markdown summary")
    args = ap.parse_args()
    m = analyze(load_results(args.results), load_facts(args.facts), args.run)
    md = to_markdown(m)
    if args.json:
        Path(args.json).write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
