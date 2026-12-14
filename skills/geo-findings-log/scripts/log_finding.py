#!/usr/bin/env python3
"""Keep a findings log: one standalone line per finding, written the moment it is found.

Format (one line, pipe separated, readable months later without context):
  date | source | finding | what the facts say | action and use

The log feeds the monthly report directly, so every line must stand alone:
name the page, the engine, the run or the person, give the number, and say
what happens next. When a log file grows past --max-kb it rolls over to a new
part (".. part 2.md", ".. part 3.md"), each opening with the format line, so
no file gets too big to edit safely.

Usage
  python3 log_finding.py add --log "Client - Findings log.md" --source "ChatGPT, prompt 14" \
      --finding "Says the free plan still exists" --facts "Free plan removed 2025 (O2)" --action "Fix /pricing-old, recheck next run"
  python3 log_finding.py search --log "Client - Findings log.md" free plan
  python3 log_finding.py open --log "Client - Findings log.md"     # lines whose action is not marked done
"""
import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

HEADER = "Format: date | source | finding | what the facts say | action and use\n\n## Log\n"


def parts(base):
    base = Path(base)
    stem = re.sub(r" part \d+$", "", base.stem)
    found = sorted(base.parent.glob(f"{stem}*.md"), key=lambda p: int(re.search(r"part (\d+)$", p.stem).group(1)) if re.search(r"part (\d+)$", p.stem) else 1)
    return stem, found


def current_file(base, max_kb):
    stem, found = parts(base)
    folder = Path(base).parent
    if not found:
        f = Path(base)
        f.write_text(f"# {stem}\n\n{HEADER}", encoding="utf-8")
        return f
    last = found[-1]
    if last.stat().st_size > max_kb * 1024:
        m = re.search(r"part (\d+)$", last.stem)
        n = int(m.group(1)) + 1 if m else 2
        new = folder / f"{stem} part {n}.md"
        new.write_text(f"# {stem}, part {n}\n\nContinues from {last.name}.\n\n{HEADER}", encoding="utf-8")
        return new
    return last


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("|", "/").replace("\u2014", ",")).strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--log", required=True)
    a.add_argument("--source", required=True)
    a.add_argument("--finding", required=True)
    a.add_argument("--facts", default="No statement in the facts")
    a.add_argument("--action", required=True)
    a.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d %H:%M"))
    a.add_argument("--max-kb", type=int, default=60)
    s = sub.add_parser("search")
    s.add_argument("--log", required=True)
    s.add_argument("terms", nargs="+")
    o = sub.add_parser("open")
    o.add_argument("--log", required=True)
    args = ap.parse_args()

    if args.cmd == "add":
        f = current_file(args.log, args.max_kb)
        line = " | ".join(clean(x) for x in (args.date, args.source, args.finding, args.facts, args.action))
        with open(f, "a", encoding="utf-8") as fh:
            fh.write("\n" + line + "\n")
        print(f"added to {f.name}:\n{line}")
        return
    _, found = parts(args.log)
    lines = []
    for f in found:
        for ln in f.read_text(encoding="utf-8").splitlines():
            if ln.count(" | ") >= 4 and not ln.startswith("Format:"):
                lines.append((f.name, ln))
    if args.cmd == "search":
        terms = [t.lower() for t in args.terms]
        hits = [(n, l) for n, l in lines if all(t in l.lower() for t in terms)]
    else:
        hits = [(n, l) for n, l in lines if not re.search(r"\b(done|klart|fixed|closed|genomfört|ingen åtgärd|no action)\b", l.split(" | ")[-1], re.I)]
    for n, l in hits:
        print(f"[{n}] {l}")
    print(f"\n{len(hits)} line(s)")


if __name__ == "__main__":
    main()
