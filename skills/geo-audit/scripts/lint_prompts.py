#!/usr/bin/env python3
"""Lint a prompt set before you measure with it.

A prompt only earns a place in a visibility set if a real buyer would type it
and the answer would name brands. This catches the prompts that waste a slot:

  * names the brand itself (that is perception, not visibility)
  * price questions ("how much does X cost") and how-to questions: they get
    generic answers that name nobody
  * bare category words ("CRM software") instead of a buyer's problem
  * too short or too long, duplicates and near duplicates
  * stage and topic balance, if the file has those columns

Input: .txt (one prompt per line) or .csv with a "prompt" column and optional
"topic", "stage" (problem, solution, comparison, decision), "market" columns.
Works for English and Swedish prompts.

Usage
  python3 lint_prompts.py prompts.csv --facts facts.json [--out clean.csv] [--perception]
  --perception  allow brand names (for a perception question set)
"""
import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import entity_names, entity_pattern, load_facts, write_csv  # noqa: E402

PRICE = re.compile(r"\b(how much (?:does|do|is|are)|what does .{1,40} cost|price of|pricing for|cost of|"
                   r"vad kostar|hur mycket kostar|pris(?:et)? på|kostnad för)\b", re.I)
HOWTO = re.compile(r"^\s*(how (?:do|can|to|should) (?:i|you|we) (?!choose|pick|find|compare|select)|how to (?!choose|pick|find|compare|select)|"
                   r"what is (?:a|an|the) |what are |define |explain |hur gör (?:man|jag)|hur (?:gör|fixar) |vad är (?:en|ett) )", re.I)
BRANDISH = re.compile(r"\b(which|what (?:is|are) the (?:best|top)|best|top|recommend|alternative|alternatives|compare|vs\.?|versus|where (?:can|should|do) i (?:buy|find|get)|"
                      r"vilken|vilket|vilka|bästa|bäst|rekommendera|alternativ|jämför|var (?:kan|ska|köper) (?:jag|man))\b", re.I)
STAGES = {"problem", "solution", "comparison", "decision"}


def tokens(s):
    return set(re.findall(r"[\wåäöæøü]+", s.lower()))


def read(path):
    p = Path(path)
    if p.suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        key = next((k for k in (rows[0].keys() if rows else []) if k.lower() in ("prompt", "query", "question", "fråga")), None)
        if not key:
            raise SystemExit("CSV needs a 'prompt' column")
        for r in rows:
            r["prompt"] = (r.pop(key) or "").strip()
        return [r for r in rows if r["prompt"]]
    return [{"prompt": line.strip()} for line in p.read_text(encoding="utf-8").splitlines() if line.strip() and not line.startswith("#")]


def lint(rows, brand_rx=None, perception=False):
    seen = []
    for r in rows:
        q = r["prompt"]
        issues = []
        n = len(re.findall(r"\w+", q))
        if brand_rx and brand_rx.search(q) and not perception:
            issues.append(("error", "names the brand: move it to the perception set"))
        if PRICE.search(q):
            issues.append(("error", "price question: answers rarely name brands"))
        if HOWTO.search(q) and not BRANDISH.search(q):
            issues.append(("error", "how-to or definition question: generic answer, no brands. Rephrase as which tool, service or company solves it"))
        if n < 4:
            issues.append(("error", "bare category or keyword: write it as a buyer's question"))
        elif n > 45:
            issues.append(("warning", "very long: keep it like something a person would type"))
        if not BRANDISH.search(q) and not HOWTO.search(q) and n >= 4:
            issues.append(("warning", "may not ask for a brand: check the answer would name companies"))
        t = tokens(q)
        for prev_q, prev_t in seen:
            if q.lower() == prev_q.lower():
                issues.append(("error", "duplicate"))
                break
            union = t | prev_t
            if union and len(t & prev_t) / len(union) >= 0.8:
                issues.append(("warning", f"near duplicate of: {prev_q}"))
                break
        seen.append((q, t))
        stage = (r.get("stage") or "").strip().lower()
        if stage and stage not in STAGES:
            issues.append(("warning", f"unknown stage '{stage}' (use {', '.join(sorted(STAGES))})"))
        r["issues"] = issues
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts")
    ap.add_argument("--facts")
    ap.add_argument("--out", help="write prompts without errors to this CSV")
    ap.add_argument("--perception", action="store_true")
    args = ap.parse_args()

    facts = load_facts(args.facts) if args.facts else {}
    brand_rx = entity_pattern(entity_names(facts["brand"])) if facts.get("brand") else None
    rows = lint(read(args.prompts), brand_rx, args.perception)

    errs = warns = 0
    for i, r in enumerate(rows, 1):
        for level, msg in r["issues"]:
            errs += level == "error"
            warns += level == "warning"
            print(f"{i:>4} [{level}] {msg}\n       {r['prompt']}")
    clean = [r for r in rows if not any(l == "error" for l, _ in r["issues"])]
    print(f"\n{len(rows)} prompts, {len(clean)} pass, {errs} error(s), {warns} warning(s)")
    for col in ("stage", "topic", "market"):
        c = Counter((r.get(col) or "").strip() or "(none)" for r in clean)
        if len(c) > 1 or "(none)" not in c:
            print(f"{col}: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    if args.out:
        fields = ["prompt"] + [k for k in (clean[0].keys() if clean else []) if k not in ("prompt", "issues")]
        write_csv(args.out, clean, fields)
        print(f"clean set written to {args.out}")
    sys.exit(1 if errs and not args.out else 0)


if __name__ == "__main__":
    main()
