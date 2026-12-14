#!/usr/bin/env python3
"""Compare measurements honestly and draft the numbers part of a monthly report.

Rules built in (learned the hard way in client reporting):
  * the baseline is locked: every period is compared with it, not only with last month
  * a change inside the normal day-to-day spread is reported as no change, never as a win
  * if engines or the prompt set changed, the runs are a new series and are not compared
  * a trend needs at least four comparable runs
  * engines are only compared with themselves (five engines are not compared with four)

Inputs are metrics JSON files written by geo-measure/analyze.py (or exported in
the same shape). An optional daily CSV (date,visibility) sets the noise band.

Usage
  python3 compare.py --baseline m_sep.json --current m_dec.json [--previous m_nov.json]
                     [--series runs/*.json] [--daily daily.csv] [--actions actions.csv] [--md report_numbers.md]
actions.csv columns: date,action,where,before,after,status
"""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import md_table  # noqa: E402

METRICS = [("visibility", "Visibility"), ("share_of_voice", "Share of voice"), ("citation_share", "Citation share"), ("cited_in", "Cited in")]


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8")) if p else None


def comparable(a, b):
    reasons = []
    if a and b:
        if sorted(a.get("engines", [])) != sorted(b.get("engines", [])):
            reasons.append(f"engines changed ({', '.join(a.get('engines', []))} -> {', '.join(b.get('engines', []))})")
        if a.get("prompts") and b.get("prompts") and abs(a["prompts"] - b["prompts"]) / max(a["prompts"], 1) > 0.1:
            reasons.append(f"prompt set changed ({a['prompts']} -> {b['prompts']} prompts)")
    return reasons


def noise_band(daily_path, default=3.0):
    if not daily_path:
        return default, "default band of 3 percentage points (no daily series given)"
    with open(daily_path, encoding="utf-8-sig", newline="") as fh:
        vals = [float(r["visibility"]) for r in csv.DictReader(fh) if r.get("visibility")]
    if len(vals) < 5:
        return default, f"default band, only {len(vals)} daily values"
    sd = statistics.pstdev(vals)
    return round(2 * sd, 1), f"2 x standard deviation of {len(vals)} daily values (range {min(vals)} to {max(vals)})"


def verdict(delta, band):
    if delta is None:
        return "-"
    if abs(delta) <= band:
        return "within normal variation"
    return "up" if delta > 0 else "down"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--previous")
    ap.add_argument("--series", nargs="*", default=[])
    ap.add_argument("--daily")
    ap.add_argument("--actions")
    ap.add_argument("--md")
    args = ap.parse_args()
    base, cur, prev = load(args.baseline), load(args.current), load(args.previous)
    band, band_note = noise_band(args.daily)

    lines = [f"# {cur.get('brand', 'Brand')}: AI visibility, numbers for the report", ""]
    breaks = comparable(base, cur)
    if breaks:
        lines += [f"**Method change: {'; '.join(breaks)}.** The current run starts a new series. Show the baseline and the current value side by side, "
                  "but do not present the difference as progress or decline.", ""]
    rows = []
    for key, label in METRICS:
        b, c = base["overall"].get(key), cur["overall"].get(key)
        p = prev["overall"].get(key) if prev else None
        d = round(c - b, 1) if (b is not None and c is not None) else None
        rows.append([label, f"{b} %", f"{p} %" if p is not None else "-", f"{c} %", f"{d:+} pp" if d is not None else "-",
                     "not comparable" if breaks else verdict(d, band if key == "visibility" else band * 1.5)])
    bp, cp = base["overall"].get("avg_position"), cur["overall"].get("avg_position")
    rows.append(["Average position when named", bp or "-", (prev or {}).get("overall", {}).get("avg_position") or "-", cp or "-", "-", "lower is better"])
    lines += ["## Overall", "", md_table(rows, ["Metric", "Baseline", "Previous", "Current", "Change vs baseline", "Reading"]), "",
              f"Noise band: {band} pp, {band_note}. Changes inside it are reported as unchanged.", ""]

    shared = sorted(set(base.get("by_engine", {})) & set(cur.get("by_engine", {})))
    if shared:
        er = []
        for e in shared:
            b, c = base["by_engine"][e]["visibility"], cur["by_engine"][e]["visibility"]
            er.append([e, f"{b} %", f"{c} %", f"{c - b:+.1f} pp", verdict(c - b, band * 1.5)])
        lines += ["## Per engine (only engines measured in both runs)", "", md_table(er, ["Engine", "Baseline", "Current", "Change", "Reading"]), ""]
        new = sorted(set(cur.get("by_engine", {})) - set(base.get("by_engine", {})))
        if new:
            lines += [f"New engines this period, shown without comparison: {', '.join(new)}.", ""]

    comps = cur["overall"].get("competitors", {})
    if comps:
        bc = base["overall"].get("competitors", {})
        lines += ["## Competitors", "", md_table([[cur["brand"], f"{base['overall']['visibility']} %", f"{cur['overall']['visibility']} %"]] +
                                                 [[k, f"{bc.get(k, '-')} %", f"{v} %"] for k, v in comps.items()], ["Brand", "Baseline", "Current"]), ""]

    series = [load(s) for s in args.series]
    if series:
        comp_runs = [s for s in series if not comparable(series[-1], s)]
        if len(comp_runs) >= 4:
            vals = [s["overall"]["visibility"] for s in comp_runs]
            lines += [f"## Trend", "", f"{len(comp_runs)} comparable runs: " + ", ".join(f"{v} %" for v in vals) + ".", ""]
        else:
            lines += ["## Trend", "", f"Only {len(comp_runs)} comparable run(s) in the current series. A trend needs four. Report single values only.", ""]

    if args.actions:
        with open(args.actions, encoding="utf-8-sig", newline="") as fh:
            acts = list(csv.DictReader(fh))
        lines += ["## What was done", "", md_table([[a.get("date", ""), a.get("action", ""), a.get("where", ""), a.get("before", ""), a.get("after", ""), a.get("status", "")] for a in acts],
                                                  ["Date", "Action", "Where", "Before", "After", "Status"]), ""]
    gaps = cur.get("gap_prompts", [])[:10]
    if gaps:
        lines += ["## Biggest open gaps", ""] + [f"- {g['prompt']}" for g in gaps] + [""]
    lines += ["## Reading guide for the writer", "",
              "- Lead with what changed in the sources (pages fixed, profiles corrected, articles live), then the numbers.",
              "- Do not credit the work for changes inside the noise band.",
              "- Name no internal tool in the client document. Say mentions and citations, not scores per engine.", ""]
    out = "\n".join(lines)
    print(out)
    if args.md:
        Path(args.md).write_text(out, encoding="utf-8")


if __name__ == "__main__":
    main()
