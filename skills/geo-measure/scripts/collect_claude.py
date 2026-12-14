#!/usr/bin/env python3
"""Collect answers from Claude without any API key, using the Claude Code CLI you already have.

Each question runs as a fresh, headless Claude Code session in an empty temporary
folder (no project files, no history), with web search allowed, so the answer is
what Claude says from scratch. Source links are pulled from the answer text.
Note: a global ~/.claude/CLAUDE.md is still loaded by Claude Code; keep it free of
anything about the brand, or results are biased.

Usage
  python3 collect_claude.py prompts.csv --out results.jsonl [--samples 3 --top 5] [--model sonnet] [--workers 2]
  --samples N --top K   ask the first K questions N times each, to see how much answers vary
"""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

URL = re.compile(r"https?://[^\s)\]>\"'`]+")


def read_prompts(path):
    p = Path(path)
    if p.suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    else:
        rows = [{"prompt": l.strip()} for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for r in rows:
        r["prompt"] = (r.get("prompt") or "").strip()
        r["prompt_id"] = r.get("id") or r.get("prompt_id") or hashlib.sha1(r["prompt"].encode()).hexdigest()[:10]
    return [r for r in rows if r["prompt"]]


def ask(bin_path, prompt, model=None, search=True, timeout=300):
    with tempfile.TemporaryDirectory(prefix="geo-clean-") as clean:
        cmd = [bin_path, "-p", prompt, "--output-format", "json"]
        if search:
            cmd += ["--allowedTools", "WebSearch", "WebFetch"]
        if model:
            cmd += ["--model", model]
        try:
            proc = subprocess.run(cmd, cwd=clean, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "", [], "timeout"
        except FileNotFoundError:
            return "", [], f"{bin_path} not found"
    out = proc.stdout.strip()
    try:
        data = json.loads(out.splitlines()[-1] if out else "{}")
    except json.JSONDecodeError:
        return "", [], f"unreadable output: {out[:200] or proc.stderr[:200]}"
    text = data.get("result", "") or ""
    if data.get("is_error"):
        return "", [], f"claude error: {text[:200]}"
    cites = []
    for u in URL.findall(text):
        u = u.rstrip(".,;:")
        if u not in [c["url"] for c in cites]:
            cites.append({"url": u, "title": ""})
    return text, cites, None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts")
    ap.add_argument("--out", required=True)
    ap.add_argument("--samples", type=int, default=1)
    ap.add_argument("--top", type=int, default=0, help="how many of the first questions get --samples (0 = all)")
    ap.add_argument("--model")
    ap.add_argument("--no-search", action="store_true")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--claude-bin", default=shutil.which("claude") or "claude")
    ap.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M"))
    args = ap.parse_args()

    prompts = read_prompts(args.prompts)
    jobs = []
    for i, p in enumerate(prompts):
        n = args.samples if (args.top == 0 or i < args.top) else 1
        jobs += [(p, rep) for rep in range(n)]
    print(f"{len(jobs)} Claude sessions to run", file=sys.stderr)
    lock, errors = threading.Lock(), [0]

    def work(job):
        p, rep = job
        text, cites, err = ask(args.claude_bin, p["prompt"], args.model, not args.no_search)
        row = {"run_id": args.run_id, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "prompt_id": p["prompt_id"],
               "prompt": p["prompt"], "topic": p.get("topic", ""), "stage": p.get("stage", ""), "market": p.get("market", ""),
               "engine": "claude", "model": args.model or "claude-code-default", "rep": rep, "answer": text, "citations": cites, "error": err}
        with lock:
            with open(args.out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            if err:
                errors[0] += 1
                if errors[0] == 1:
                    print(f"first error: {err}", file=sys.stderr)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        list(pool.map(work, jobs))
    print(f"done, {errors[0]} error(s). Saved to {args.out}", file=sys.stderr)
    sys.exit(1 if errors[0] == len(jobs) else 0)


if __name__ == "__main__":
    main()
