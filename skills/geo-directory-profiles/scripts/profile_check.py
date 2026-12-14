#!/usr/bin/env python3
"""Check the brand's directory and review profiles against facts.json.

For every profile URL it fetches the public page and reports:
  * whether the approved description is there (fuzzy match on the short,
    medium or long version, so small platform edits still count)
  * banned claims and outdated figures on the profile
  * company facts that do not appear (founded year, HQ city, employees)
  * pages that cannot be read automatically (login walls, bot checks), which
    then need a manual check with a screenshot

Run it before you start (the "before" state) and again after the fixes, and
every month after that: directory data drifts back over time.

Usage
  python3 profile_check.py --facts facts.json [--profiles profiles.csv] [--csv status.csv] [--md status.md]
profiles.csv columns: platform,url  (default: the profiles list in facts.json)
"""
import argparse
import csv
import re
import sys
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import compile_claim_rules, fetch, fold, load_facts, md_table, parse_html, scan_text, write_csv  # noqa: E402

BLOCK_HINTS = re.compile(r"(captcha|are you a robot|verify you are human|access denied|cf-chl|just a moment|enable javascript|sign in to (?:view|see)|log ?in to)", re.I)


def best_match(desc, page_text):
    """Share of the description's sentences found (fuzzy) in the page text."""
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", desc or "") if len(s.strip()) > 20]
    if not sents:
        return 0.0
    page = fold(page_text)
    found = 0
    for s in sents:
        fs = fold(s)
        if fs in page:
            found += 1
            continue
        anchor = fs[:25]
        idx = page.find(anchor)
        window = page[idx: idx + len(fs) + 40] if idx >= 0 else ""
        if window and SequenceMatcher(None, fs, window[: len(fs)]).ratio() > 0.85:
            found += 1
    return found / len(sents)


def check_profile(platform, url, facts, rules):
    r = fetch(url)
    row = {"platform": platform, "url": url, "checked": date.today().isoformat(), "http": r.status or r.error,
           "readable": "no", "description": "-", "claims": "", "missing_facts": "", "action": ""}
    if not r.ok:
        row["action"] = "check by hand (page not reachable automatically), take a screenshot"
        return row
    text = parse_html(r.text).text
    if len(text.split()) < 80 or BLOCK_HINTS.search(text[:3000]):
        row["action"] = "login wall or bot check: check by hand, take a screenshot"
        return row
    row["readable"] = "yes"
    d = facts.get("descriptions", {})
    scores = {k: best_match(d.get(k, ""), text) for k in ("long", "medium", "short") if d.get(k)}
    if scores:
        k, s = max(scores.items(), key=lambda kv: kv[1])
        row["description"] = f"{k} {int(s * 100)}%" if s else "not found"
    hits = scan_text(text, rules)
    row["claims"] = "; ".join(sorted({f"{h['rule']}: {h['match']}" for h in hits}))
    c = facts.get("company", {})
    missing = []
    if c.get("founded") and str(c["founded"]) not in text:
        missing.append(f"founded {c['founded']}")
    if c.get("hq"):
        city = c["hq"].split(",")[0].strip()
        if city and fold(city) not in fold(text):
            missing.append(f"HQ {city}")
    if c.get("employees") and str(c["employees"]) not in text:
        missing.append(f"employees {c['employees']} (often shown as a range)")
    row["missing_facts"] = ", ".join(missing)
    todo = []
    if row["description"] in ("-", "not found") or (row["description"] != "-" and int(re.sub(r"\D", "", row["description"]) or 0) < 60):
        todo.append("replace description with the approved text")
    if hits:
        todo.append("remove flagged claims")
    if missing:
        todo.append("check company fields")
    row["action"] = "; ".join(todo) or "ok"
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--profiles")
    ap.add_argument("--csv")
    ap.add_argument("--md")
    args = ap.parse_args()
    facts = load_facts(args.facts)
    rules = compile_claim_rules(facts)
    if args.profiles:
        with open(args.profiles, encoding="utf-8-sig", newline="") as fh:
            profiles = [(r.get("platform", ""), r["url"]) for r in csv.DictReader(fh) if r.get("url")]
    else:
        profiles = [(p.get("platform", ""), p["url"]) for p in facts.get("profiles", []) if p.get("url")]
    if not profiles:
        raise SystemExit("no profiles: add them to facts.json or pass --profiles")
    rows = [check_profile(p, u, facts, rules) for p, u in profiles]
    table = md_table([[r["platform"], r["http"], r["readable"], r["description"], r["claims"] or "-", r["missing_facts"] or "-", r["action"]] for r in rows],
                     ["Platform", "HTTP", "Readable", "Approved text", "Flagged claims", "Missing facts", "Action"])
    print(table)
    if args.csv:
        write_csv(args.csv, rows)
    if args.md:
        Path(args.md).write_text(f"# Profile check {date.today().isoformat()}\n\n{table}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
