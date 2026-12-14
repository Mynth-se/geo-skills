#!/usr/bin/env python3
"""Paste pack: collect answers from ChatGPT, Gemini, Perplexity, Google AI Mode and Copilot by hand, then import them.

make    writes paste_pack.md: for every engine and question, a block with the question,
        a link that opens it in that engine where the engine supports it, and an empty
        answer area. Ask each question in a fresh chat (logged out or temporary chat),
        with web search on, and paste the full answer including its source links.
import  reads the filled pack back into results.jsonl, ready for analyze.py. Empty
        blocks are skipped, so you can fill part of it and import again later.

Usage
  python3 paste_pack.py make prompts.csv --engines chatgpt,gemini,perplexity,google-ai-mode,copilot --out paste_pack.md
  python3 paste_pack.py import paste_pack.md --out results.jsonl
"""
import argparse
import csv
import hashlib
import json
import re
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

OPEN = {
    "chatgpt": "https://chatgpt.com/?q={q}&hints=search",
    "perplexity": "https://www.perplexity.ai/search?q={q}",
    "google-ai-mode": "https://www.google.com/search?udm=50&q={q}",
    "copilot": "https://copilot.microsoft.com/?q={q}",
    "gemini": "https://gemini.google.com/app",
    "claude": "https://claude.ai/new?q={q}",
}
URL = re.compile(r"https?://[^\s)\]>\"'`]+")
HEAD = re.compile(r"^### (P\d+) \| ([\w\-]+)\s*$", re.M)
MARK = "Answer (paste below this line):"


def read_prompts(path):
    p = Path(path)
    if p.suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as fh:
            rows = [r for r in csv.DictReader(fh) if (r.get("prompt") or "").strip()]
    else:
        rows = [{"prompt": l.strip()} for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    return rows


def make(prompts, engines, out):
    lines = ["# Paste pack", "",
             "For each block: open the engine in a fresh chat (logged out, incognito or a temporary chat, so earlier chats do not colour the answer),",
             "make sure web search is on, ask the question exactly as written, and paste the whole answer under the marker, including the source links.",
             "Leave blocks empty if you skip them. Then run: python3 paste_pack.py import paste_pack.md --out results.jsonl", "",
             "Keep the headers (### P01 | chatgpt) unchanged.", ""]
    for e in engines:
        lines += [f"## {e}", ""]
        for i, r in enumerate(prompts, 1):
            q = r["prompt"].strip()
            link = OPEN.get(e, "").format(q=urllib.parse.quote(q))
            meta = " ".join(f"{k}={r[k]}" for k in ("topic", "stage", "market") if r.get(k))
            lines += [f"### P{i:02d} | {e}", f"Question: {q}"]
            if meta:
                lines.append(f"Tags: {meta}")
            if link:
                lines.append(f"Open: {link}")
            lines += [MARK, "", ""]
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    print(f"paste pack with {len(prompts) * len(engines)} blocks written to {out}")


def parse(path):
    text = Path(path).read_text(encoding="utf-8")
    heads = list(HEAD.finditer(text))
    rows = []
    for i, h in enumerate(heads):
        block = text[h.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        block = re.split(r"^## ", block, flags=re.M)[0]
        q = re.search(r"^Question: (.+)$", block, re.M)
        tags = dict(t.split("=", 1) for t in (re.search(r"^Tags: (.+)$", block, re.M).group(1).split() if re.search(r"^Tags: (.+)$", block, re.M) else []))
        ans = block.split(MARK, 1)[1].strip() if MARK in block else ""
        if not q or not ans:
            continue
        prompt = q.group(1).strip()
        cites = []
        for u in URL.findall(ans):
            u = u.rstrip(".,;:")
            if u not in [c["url"] for c in cites]:
                cites.append({"url": u, "title": ""})
        rows.append({"run_id": datetime.now(timezone.utc).strftime("%Y%m%d") + "-paste", "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     "prompt_id": hashlib.sha1(prompt.encode()).hexdigest()[:10], "prompt": prompt, "topic": tags.get("topic", ""),
                     "stage": tags.get("stage", ""), "market": tags.get("market", ""), "engine": h.group(2), "model": "app (pasted)",
                     "rep": 0, "answer": ans, "citations": cites, "error": None})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("prompts")
    m.add_argument("--engines", default="chatgpt,gemini,perplexity,google-ai-mode,copilot")
    m.add_argument("--out", default="paste_pack.md")
    i = sub.add_parser("import")
    i.add_argument("pack")
    i.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "make":
        make(read_prompts(args.prompts), [e.strip() for e in args.engines.split(",")], args.out)
    else:
        rows = parse(args.pack)
        with open(args.out, "a", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
        engines = sorted({r["engine"] for r in rows})
        print(f"imported {len(rows)} answers ({', '.join(engines) or 'none'}) into {args.out}")


if __name__ == "__main__":
    main()
