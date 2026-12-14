#!/usr/bin/env python3
"""Lint copy before it goes out: articles, profile text, pitches, llms.txt.

Checks
  * claims the brand does not make (banned_claims in facts.json)
  * outdated facts that AI engines keep repeating (outdated_facts in facts.json)
  * em dashes and en dashes used as dashes
  * exclamation marks
  * generic superlatives and agency cliches (English and Swedish)
  * customer or partner names that are not on the approved list (if given)

Usage
  python3 lint_text.py draft.md [more files] --facts facts.json [--json] [--no-style]
Exit code 1 when an error is found, so it can gate a publish step.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import compile_claim_rules, load_facts, scan_text, snippet  # noqa: E402

STYLE = [
    ("error", "em dash", re.compile("\u2014")),
    ("error", "en dash used as a dash", re.compile(r"\s\u2013\s")),
    ("warning", "exclamation mark", re.compile(r"!(?=\s|$)")),
    ("warning", "superlative", re.compile(
        r"\b(world'?s (?:first|leading|largest|best)|industry[- ]leading|market[- ]leading|best[- ]in[- ]class|"
        r"cutting[- ]edge|revolutionary|game[- ]chang\w*|unparalleled|second to none|the only (?:platform|tool|solution)|"
        r"världsledande|marknadsledande|branschledande|bäst i klassen|unik(?:a)? på marknaden)\b", re.I)),
    ("warning", "cliche", re.compile(
        r"\b(in today'?s (?:fast[- ]paced|digital) (?:world|landscape)|unlock (?:the )?(?:power|potential)|"
        r"take (?:it|your \w+) to the next level|seamless(?:ly)?|leverag(?:e|ing) synerg\w*|holistic approach|"
        r"i dagens (?:snabbrörliga|digitala) (?:värld|landskap)|ta (?:det|er|ditt) till nästa nivå|helhetsgrepp)\b", re.I)),
]


def lint(text, rules, approved_names=None, unapproved=None, style=True):
    issues = []
    for h in scan_text(text, rules):
        issues.append({"level": "error", "type": h["kind"], "rule": h["rule"], "match": h["match"],
                       "fix": h["fix"], "context": h["context"]})
    if style:
        for level, name, rx in STYLE:
            for m in rx.finditer(text):
                issues.append({"level": level, "type": "style", "rule": name, "match": m.group(0),
                               "fix": "", "context": snippet(text, m.start(), m.end(), 50)})
    for name in unapproved or []:
        rx = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.I)
        for m in rx.finditer(text):
            issues.append({"level": "error", "type": "unapproved name", "rule": "name not cleared for use",
                           "match": m.group(0), "fix": "ask the brand owner before naming",
                           "context": snippet(text, m.start(), m.end(), 50)})
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--facts", help="facts.json from geo-ground-truth")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--no-style", action="store_true", help="only check claims, not house style")
    args = ap.parse_args()

    facts = load_facts(args.facts) if args.facts else {}
    rules = compile_claim_rules(facts)
    unapproved = facts.get("names_not_cleared", [])
    report, errors = {}, 0
    for f in args.files:
        text = Path(f).read_text(encoding="utf-8")
        issues = lint(text, rules, unapproved=unapproved, style=not args.no_style)
        report[f] = issues
        errors += sum(1 for i in issues if i["level"] == "error")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for f, issues in report.items():
            print(f"{f}: {len(issues)} issue(s)")
            for i in issues:
                fix = f"  -> {i['fix']}" if i["fix"] else ""
                print(f"  [{i['level']}] {i['rule']}: \"{i['match']}\"{fix}\n      {i['context']}")
        print(f"\n{errors} error(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
