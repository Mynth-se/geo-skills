#!/usr/bin/env python3
"""Run two or three real buyer questions right now and write down exactly who gets named.

This is "the finding": a real gap seen in a real answer minutes before you talk
to a company or write to them. Nothing is pre-run or invented. The script asks
each engine (API with web search, see geo-measure/run_prompts.py for keys), then
prints per engine whether the company is named, in which position, which other
names appear, and which sources were cited, plus a draft finding sentence.

If you have no API keys, run the questions in the apps yourself and paste the
answers into a file; then use --answers to get the same breakdown.

Usage
  python3 live_check.py --company "Fjordly" --domain fjordly.com \
      "Which booking system is best for a small physio clinic in Gothenburg?" \
      "Vilket bokningssystem passar en fysioterapeut i Göteborg?" --engines openai,perplexity
  python3 live_check.py --company "Fjordly" --answers pasted.jsonl   # {"engine","prompt","answer"} per line
"""
import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import entity_pattern, host_of  # noqa: E402
from run_prompts import DEFAULT_MODELS, KEYS, call  # noqa: E402
import os  # noqa: E402

STOP = set("""The A An And Or But For With Without In On At To From Of By As Is Are Be It Its This That These Those
Here There What Which Who When Where Why How Best Top Pros Cons Price Pricing Features Overall Summary Note Option Options
Also Some Many Most More Less Each Both Either Other Others If Then Than Your You We They I Yes No Sweden Swedish
Gothenburg Stockholm Malmö Göteborg Europe EU USA UK Google ChatGPT Gemini Copilot Perplexity Claude Reddit Key Why
Det Den De En Ett Och Eller Men För Med Utan I På Till Från Av Som Är Vara Här Där Vad Vilken Vilka Bästa Fördelar
Nackdelar Pris Sammanfattning Om Så Även Good Great Popular Consider Recommended Strong Simple Easy Cheap Affordable
Free Paid Small Large Local Online Ideal Solid Excellent Alternatives Alternative Choose Choosing Look Use Using Try Check
Bra Populära Populär Enkel Billig Gratis Tips Välj Tänk Kolla Alternativen Många Några Vanligaste Vanliga""".split())


def names_in(text):
    """Heuristic list of brand-like names (capitalised tokens and pairs) in an answer."""
    cands = re.findall(r"\b([A-ZÅÄÖ][\w&.\-]*(?:\s+[A-ZÅÄÖ][\w&.\-]*){0,2})", text)
    cnt = Counter()
    for c in cands:
        c = c.strip(".-")
        first = c.split()[0]
        if first in STOP or len(c) < 3:
            continue
        cnt[c] += 1
    return [n for n, _ in cnt.most_common(12)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts", nargs="*")
    ap.add_argument("--company", required=True)
    ap.add_argument("--aliases", nargs="*", default=[])
    ap.add_argument("--domain", default="")
    ap.add_argument("--engines", default="openai,perplexity,gemini")
    ap.add_argument("--country")
    ap.add_argument("--answers", help="jsonl with pasted answers instead of API calls")
    ap.add_argument("--save", help="append raw answers to this jsonl")
    args = ap.parse_args()

    rx = entity_pattern([args.company, *args.aliases] + ([args.domain] if args.domain else []))
    rows = []
    if args.answers:
        for line in Path(args.answers).read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    else:
        if not args.prompts:
            ap.error("give 2 or 3 prompts, or --answers")
        engines = [e for e in args.engines.split(",") if os.environ.get(KEYS.get(e, ""), "")]
        if not engines:
            raise SystemExit("No API keys set for those engines. Run the questions in the apps and use --answers.")
        for p in args.prompts:
            for e in engines:
                (answer, cites), err = call(e, DEFAULT_MODELS[e], p, args.country)
                rows.append({"engine": e, "prompt": p, "answer": answer, "citations": cites, "error": err,
                             "ts": datetime.now().isoformat(timespec="minutes")})
    if args.save:
        with open(args.save, "a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    findings = []
    for r in rows:
        ans = r.get("answer") or ""
        print(f"\n## {r.get('engine')}: {r.get('prompt')}")
        if r.get("error"):
            print(f"error: {r['error']}")
            continue
        m = rx.search(ans) if rx else None
        others = [n for n in names_in(ans) if not (rx and rx.search(n))]
        pos = None
        if m:
            earlier = [n for n in others if ans.find(n) != -1 and ans.find(n) < m.start()]
            pos = len(earlier) + 1
        print(f"{args.company}: " + (f"named (about position {pos})" if m else "NOT named"))
        print("Other names: " + (", ".join(others[:8]) or "none found"))
        cites = r.get("citations") or []
        if cites:
            print("Sources: " + ", ".join(sorted({host_of(c.get('url', '')) for c in cites if c.get('url')}))[:500])
        if not m and others:
            findings.append(f"I asked {r.get('engine')} \"{r.get('prompt')}\". It named {', '.join(others[:3])}. {args.company} was not mentioned.")
        elif m and pos and pos > 1:
            findings.append(f"I asked {r.get('engine')} \"{r.get('prompt')}\". {args.company} came up, but after {', '.join(others[:pos - 1][:3])}.")
    print("\n## Draft finding (check every name against the answer before you use it)\n")
    print("\n".join(findings) if findings else f"No gap: {args.company} is named first everywhere. Do not invent one; mark the prospect as not a fit for this angle.")


if __name__ == "__main__":
    main()
