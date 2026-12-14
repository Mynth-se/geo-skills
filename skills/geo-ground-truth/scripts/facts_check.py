#!/usr/bin/env python3
"""Validate a facts.json and render it as a readable brand brief (brief.md).

facts.json is the single source of truth every other skill reads: approved
descriptions, facts that may be cited, claims the brand never makes, outdated
figures AI keeps repeating, competitors, profiles and approval rules.

Usage
  python3 facts_check.py facts.json                 # validate only
  python3 facts_check.py facts.json --brief brief.md # validate and render
Exit code 1 if there are errors.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import load_json  # noqa: E402

TARGET_WORDS = {"one_line": (8, 30), "short": (20, 50), "medium": (40, 80), "long": (90, 160)}


def words(s):
    return len(re.findall(r"\w+", s or ""))


def validate(f):
    errors, warnings = [], []
    b = f.get("brand", {})
    if not b.get("name"):
        errors.append("brand.name is missing")
    if not b.get("domain"):
        errors.append("brand.domain is missing")
    elif "/" in b["domain"] or b["domain"].startswith("www."):
        warnings.append("brand.domain should be a bare domain like example.com")
    d = f.get("descriptions", {})
    for key, (lo, hi) in TARGET_WORDS.items():
        text = d.get(key, "")
        if not text:
            warnings.append(f"descriptions.{key} is missing (directories need several lengths)")
            continue
        n = words(text)
        if not lo <= n <= hi:
            warnings.append(f"descriptions.{key} is {n} words, aim for {lo} to {hi}")
        if "\u2014" in text:
            errors.append(f"descriptions.{key} contains an em dash")
    name = b.get("name", "")
    if name and d.get("short") and not d["short"].lower().startswith(name.lower()):
        warnings.append("descriptions.short should open with the brand name, so a copied snippet still names it")
    if not f.get("facts"):
        warnings.append("facts is empty: without citable facts every figure needs approval")
    for i, fact in enumerate(f.get("facts", [])):
        if not fact.get("source"):
            warnings.append(f"facts[{i}] ({fact.get('id', '?')}) has no public source URL")
    for group in ("banned_claims", "outdated_facts"):
        for item in f.get(group, []):
            pats = item.get("patterns", []) if group == "banned_claims" else [item.get("pattern", "")]
            for p in pats:
                try:
                    re.compile(p)
                except re.error as exc:
                    errors.append(f"{group} {item.get('id', '?')}: bad regex {p!r} ({exc})")
            if group == "outdated_facts" and not item.get("correct"):
                warnings.append(f"outdated_facts {item.get('id', '?')}: add the correct figure")
    if not f.get("competitors"):
        warnings.append("competitors is empty: share of voice and gap analysis need them")
    for c in f.get("competitors", []):
        if not c.get("domain"):
            warnings.append(f"competitor {c.get('name')}: add domain so their pages are recognised as competitor sources")
    if len(f.get("same_as", [])) < 3:
        warnings.append("same_as has fewer than 3 profile URLs (LinkedIn, Crunchbase, Wikidata, G2...)")
    if not f.get("approvals", {}).get("owner"):
        warnings.append("approvals.owner is missing: who signs off new figures and names?")
    return errors, warnings


def render(f):
    b, d, c = f.get("brand", {}), f.get("descriptions", {}), f.get("company", {})
    cat = f.get("category", {})
    out = [f"# {b.get('name', 'Brand')}: what it is, and how to say it", "",
           "Single source for how the brand is described by anyone working on its behalf. "
           "Use the descriptions word for word, cite only the listed facts, never make the listed claims. "
           "If a field needs something this brief does not answer, ask before inventing it.", ""]
    if cat:
        out += ["## Category and promise", "", f"Category: {cat.get('label', '')}",
                f"Promise: {cat.get('promise', '')}", ""]
        if cat.get("platform_categories"):
            out += ["Directory categories to pick: " + ", ".join(cat["platform_categories"]), ""]
    out += ["## Descriptions, ready to use", ""]
    for key, label in (("one_line", "One line"), ("short", "Short, about 35 words"),
                       ("medium", "Medium, about 60 words"), ("long", "Long, about 120 words")):
        if d.get(key):
            out += [f"**{label}**", "", d[key], ""]
    if f.get("facts"):
        out += ["## Facts you may cite (exhaustive)", "",
                "A figure that is not here is not cleared, including figures on the brand's own older pages.", ""]
        out += [f"{x.get('id', '')}. {x.get('text', '')} Source: {x.get('source', 'none')}" for x in f["facts"]] + [""]
    names = f.get("approved_names", {})
    if names:
        out += ["## Names cleared for use", ""]
        out += [f"- {k}: {', '.join(v)}" for k, v in names.items()]
        out += ["", "Any other customer or partner name needs approval, even if it is public elsewhere.", ""]
    if f.get("banned_claims"):
        out += ["## Claims we do not make", ""]
        out += [f"{x.get('id', '')}. {x.get('rule', '')}. {x.get('instead', '')}" for x in f["banned_claims"]] + [""]
    if f.get("outdated_facts"):
        out += ["## Outdated figures still in circulation", ""]
        out += [f"- {x.get('wrong', x.get('pattern'))} -> {x.get('correct', '')}" for x in f["outdated_facts"]] + [""]
    if f.get("buyer_questions"):
        out += ["## Questions buyers actually ask", ""] + [f"- {q}" for q in f["buyer_questions"]] + [""]
    if f.get("competitors"):
        out += ["## Compared with", ""] + [f"- {x['name']} ({x.get('domain', '')})" for x in f["competitors"]]
        out += ["", "No comparative claims about named competitors in profiles or articles.", ""]
    if f.get("platform_notes"):
        out += ["## Notes per platform", ""] + [f"- {n}" for n in f["platform_notes"]] + [""]
    if c:
        out += ["## Company facts for record fields", ""] + [f"- {k.replace('_', ' ')}: {', '.join(v) if isinstance(v, list) else v}" for k, v in c.items()] + [""]
    a = f.get("approvals", {})
    if a:
        out += ["## Approvals", "", f"Owner: {a.get('owner', '')}", "",
                f"No approval needed: {a.get('no_approval_needed', '')}", "",
                "Needs written approval: " + ", ".join(a.get("needs_approval", [])), ""]
    return "\n".join(out).rstrip() + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("facts")
    ap.add_argument("--brief", help="write the rendered brief to this path")
    args = ap.parse_args()
    f = load_json(args.facts)
    errors, warnings = validate(f)
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"warning {w}")
    print(f"\n{len(errors)} error(s), {len(warnings)} warning(s)")
    if args.brief:
        Path(args.brief).write_text(render(f), encoding="utf-8")
        print(f"brief written to {args.brief}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
