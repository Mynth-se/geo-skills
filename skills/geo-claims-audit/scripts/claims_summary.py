#!/usr/bin/env python3
"""Summarise a reviewed claims sheet: how many claims are wrong, why, and where they come from.

Input CSV columns (header names are case-insensitive, extra columns are kept):
  claim, engine, prompt, cited_urls, verdict, reason, origin, note, run
  verdict: confirmed | disputed | unreviewed
  reason (for disputed): outdated | unsupported | wrong
  origin (for disputed): own_page | engine_inference | third_party | unknown
  sentiment (optional): positive | neutral | negative

Output: counts by verdict, reason, origin, engine and run, the claims that
repeat across runs (the ones worth fixing first), and a ready paragraph for the
report, e.g. "51 of 98 disputed claims trace back to the brand's own older pages".

Usage
  python3 claims_summary.py claims.csv [--md summary.md]
  python3 claims_summary.py --template claims.csv   # write an empty sheet with the right columns
"""
import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

COLS = ["run", "engine", "prompt", "claim", "sentiment", "cited_urls", "verdict", "reason", "origin", "source_url", "note"]
ORIGIN_LABEL = {"own_page": "the brand's own pages", "engine_inference": "no source (the engine's own conclusion)",
                "third_party": "third-party pages", "unknown": "unknown origin"}


def key(text):
    return re.sub(r"[^\w]+", " ", (text or "").lower()).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--md")
    ap.add_argument("--template", action="store_true")
    args = ap.parse_args()

    if args.template:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(COLS)
        print(f"empty claims sheet written to {args.csv}")
        return

    with open(args.csv, encoding="utf-8-sig", newline="") as fh:
        rows = [{(k or "").strip().lower(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(fh)]
    if not rows:
        raise SystemExit("no rows")
    verdict = Counter(r.get("verdict", "unreviewed").lower() or "unreviewed" for r in rows)
    disputed = [r for r in rows if r.get("verdict", "").lower() == "disputed"]
    reason = Counter(r.get("reason", "").lower() or "unspecified" for r in disputed)
    origin = Counter(r.get("origin", "").lower() or "unknown" for r in disputed)
    tone = Counter(r.get("sentiment", "").lower() or "unspecified" for r in disputed)
    engine = Counter(r.get("engine", "") or "unknown" for r in disputed)
    repeats = defaultdict(set)
    for r in disputed:
        repeats[key(r.get("claim"))].add(r.get("run") or "?")
    recurring = sorted(((len(v), k) for k, v in repeats.items() if len(v) > 1), reverse=True)

    reviewed = verdict.get("confirmed", 0) + verdict.get("disputed", 0)
    lines = ["# Claims review summary", "",
             f"{len(rows)} claims. Reviewed {reviewed}: {verdict.get('confirmed', 0)} confirmed, {len(disputed)} disputed"
             + (f" ({100 * len(disputed) / reviewed:.1f} percent of reviewed)" if reviewed else "")
             + f". Unreviewed {len(rows) - reviewed}.", ""]
    for title, counter in (("Disputed by reason", reason), ("Disputed by origin", origin), ("Disputed by tone", tone), ("Disputed by engine", engine)):
        lines += [f"## {title}", ""] + [f"- {k}: {v}" for k, v in counter.most_common()] + [""]
    if recurring:
        lines += ["## Wrong claims that come back run after run", ""]
        lines += [f"- {n} runs: {k}" for n, k in recurring[:20]] + [""]
    if disputed:
        top, n = origin.most_common(1)[0]
        lines += ["## For the report", "",
                  f"Of {len(disputed)} disputed claims, {origin.get('own_page', 0)} trace back to {ORIGIN_LABEL['own_page']}, "
                  f"{origin.get('engine_inference', 0)} have no source behind them, and {origin.get('third_party', 0)} come from third-party pages. "
                  + ("The fastest fix is on the brand's own site, which is fully in its control." if top == "own_page" else
                     "Most need new content or third-party corrections rather than site edits."), ""]
    out = "\n".join(lines)
    print(out)
    if args.md:
        Path(args.md).write_text(out + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
