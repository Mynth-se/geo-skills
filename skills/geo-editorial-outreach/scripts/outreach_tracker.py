#!/usr/bin/env python3
"""Track editorial contacts: what was sent to whom, when to follow up, and what came of it.

One CSV per client. Counts contacts per month against a target (Mynth's standard
is 8 per month), lists follow-ups that are due, and blocks a second contact to
the same address in the same month by mistake.

Usage
  python3 outreach_tracker.py add --file outreach.csv --outlet "Example News" --contact "Jane Doe" \
      --email jane@example-news.com --type pitch --angle "Three meanings of verified" --url https://example-news.com/best-tools
  python3 outreach_tracker.py update --file outreach.csv --email jane@example-news.com --status replied --note "Wants a guest article"
  python3 outreach_tracker.py due --file outreach.csv [--days 5]
  python3 outreach_tracker.py month --file outreach.csv [--month 2026-12] [--target 8]
type: correction | add-request | pitch | guest-article | follow-up
status: sent | followed-up | replied | published | declined | no-reply
"""
import argparse
import csv
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

FIELDS = ["date", "outlet", "contact", "email", "type", "angle", "url", "status", "followup_date", "outcome_url", "note"]


def read(path):
    p = Path(path)
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def business_days_after(d, n):
    cur = d
    while n > 0:
        cur += timedelta(days=1)
        if cur.weekday() < 5:
            n -= 1
    return cur


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    for f in ("file", "outlet", "email"):
        a.add_argument(f"--{f}", required=True)
    for f in ("contact", "angle", "url", "note"):
        a.add_argument(f"--{f}", default="")
    a.add_argument("--type", default="pitch")
    a.add_argument("--date", default=date.today().isoformat())
    a.add_argument("--force", action="store_true")
    u = sub.add_parser("update")
    u.add_argument("--file", required=True)
    u.add_argument("--email", required=True)
    u.add_argument("--status", required=True)
    u.add_argument("--note", default="")
    u.add_argument("--outcome-url", default="")
    d = sub.add_parser("due")
    d.add_argument("--file", required=True)
    d.add_argument("--days", type=int, default=5)
    m = sub.add_parser("month")
    m.add_argument("--file", required=True)
    m.add_argument("--month", default=date.today().strftime("%Y-%m"))
    m.add_argument("--target", type=int, default=8)
    args = ap.parse_args()
    rows = read(args.file)

    if args.cmd == "add":
        month = args.date[:7]
        clash = [r for r in rows if r["email"].lower() == args.email.lower() and r["date"][:7] == month and r["type"] != "follow-up"]
        if clash and args.type != "follow-up" and not args.force:
            raise SystemExit(f"{args.email} was already contacted on {clash[0]['date']} ({clash[0]['type']}). Use --type follow-up or --force.")
        rows.append({"date": args.date, "outlet": args.outlet, "contact": args.contact, "email": args.email, "type": args.type,
                     "angle": args.angle, "url": args.url, "status": "sent", "note": args.note})
        write(args.file, rows)
        print(f"logged: {args.outlet} ({args.type}) {args.date}")
    elif args.cmd == "update":
        hit = [r for r in rows if r["email"].lower() == args.email.lower()]
        if not hit:
            raise SystemExit("no row with that email")
        r = hit[-1]
        r["status"] = args.status
        if args.status == "followed-up":
            r["followup_date"] = date.today().isoformat()
        if args.note:
            r["note"] = (r.get("note", "") + " / " + args.note).strip(" /")
        if args.outcome_url:
            r["outcome_url"] = args.outcome_url
        write(args.file, rows)
        print(f"updated {r['outlet']}: {args.status}")
    elif args.cmd == "due":
        today = date.today()
        due = []
        for r in rows:
            if r["status"] in ("sent",):
                when = business_days_after(datetime.strptime(r["date"], "%Y-%m-%d").date(), args.days)
                if when <= today:
                    due.append((when, r))
            elif r["status"] == "followed-up" and r.get("followup_date"):
                when = business_days_after(datetime.strptime(r["followup_date"], "%Y-%m-%d").date(), args.days)
                if when <= today:
                    due.append((when, {**r, "note": "no reply after follow-up: mark no-reply or try another contact"}))
        for when, r in sorted(due, key=lambda x: x[0]):
            print(f"{r['date']}  {r['outlet']} <{r['email']}> {r['type']}: follow-up due since {when}. {r.get('note', '')}")
        print(f"\n{len(due)} due")
    else:
        mine = [r for r in rows if r["date"][:7] == args.month and r["type"] != "follow-up"]
        from collections import Counter
        st = Counter(r["status"] for r in mine)
        print(f"{args.month}: {len(mine)} of {args.target} contacts. " + ", ".join(f"{k} {v}" for k, v in st.most_common()))
        for r in mine:
            print(f"  {r['date']}  {r['outlet']:<28} {r['type']:<14} {r['status']:<12} {r.get('outcome_url', '')}")
        if len(mine) < args.target:
            print(f"{args.target - len(mine)} more needed this month.")


if __name__ == "__main__":
    main()
