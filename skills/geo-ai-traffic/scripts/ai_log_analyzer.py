#!/usr/bin/env python3
"""Read server or CDN access logs and show how AI crawlers and AI referrals hit the site.

Answers three questions with real data instead of guesses:
  1. Which AI crawlers visit, how often, which pages, and do they get errors?
  2. Which pages do AI search and user-triggered bots fetch (the pages AI answers draw on)?
  3. How many human visits arrive from AI assistants (ChatGPT, Perplexity, Gemini, Copilot,
     Claude...) and where do they land?

Formats: Apache/Nginx combined log (.log, .gz) or JSON lines with fields such as
user_agent / ua, referer / referrer, path / url / request_uri, status, time / timestamp.
User agents can be faked. For a strict count, verify bot IPs against the vendors'
published ranges; this script reports what the logs claim.

Usage
  python3 ai_log_analyzer.py access.log [more.log.gz] [--md ai_traffic.md] [--json ai_traffic.json]
"""
import argparse
import gzip
import json
import re
import sys
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

BOTS = [  # token, owner, kind
    ("OAI-SearchBot", "OpenAI", "search"), ("ChatGPT-User", "OpenAI", "user"), ("GPTBot", "OpenAI", "training"),
    ("Claude-SearchBot", "Anthropic", "search"), ("Claude-User", "Anthropic", "user"), ("ClaudeBot", "Anthropic", "training"),
    ("anthropic-ai", "Anthropic", "training"), ("PerplexityBot", "Perplexity", "search"), ("Perplexity-User", "Perplexity", "user"),
    ("Google-Extended", "Google", "training"), ("Googlebot", "Google", "search"), ("bingbot", "Microsoft", "search"),
    ("Applebot-Extended", "Apple", "training"), ("Applebot", "Apple", "search"), ("DuckAssistBot", "DuckDuckGo", "search"),
    ("meta-externalagent", "Meta", "training"), ("meta-externalfetcher", "Meta", "user"), ("MistralAI-User", "Mistral", "user"),
    ("Amazonbot", "Amazon", "training"), ("CCBot", "Common Crawl", "training"), ("Bytespider", "ByteDance", "training"),
    ("YouBot", "You.com", "search"), ("cohere-ai", "Cohere", "training"), ("Diffbot", "Diffbot", "training"),
]
REFERRERS = [
    ("chatgpt.com", "ChatGPT"), ("chat.openai.com", "ChatGPT"), ("perplexity.ai", "Perplexity"), ("gemini.google.com", "Gemini"),
    ("bard.google.com", "Gemini"), ("copilot.microsoft.com", "Copilot"), ("edgeservices.bing.com", "Copilot"), ("claude.ai", "Claude"),
    ("chat.mistral.ai", "Mistral"), ("meta.ai", "Meta AI"), ("you.com", "You.com"), ("phind.com", "Phind"),
    ("chat.deepseek.com", "DeepSeek"), ("grok.com", "Grok"), ("x.ai", "Grok"), ("kagi.com", "Kagi"),
]
COMBINED = re.compile(r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>\S+) (?P<path>\S+)[^"]*" (?P<status>\d{3}) \S+ "(?P<ref>[^"]*)" "(?P<ua>[^"]*)"')
STATIC = re.compile(r"\.(?:css|js|png|jpe?g|gif|svg|webp|ico|woff2?|ttf|map|avif)(?:\?|$)", re.I)


def open_any(path):
    return gzip.open(path, "rt", encoding="utf-8", errors="replace") if str(path).endswith(".gz") else open(path, encoding="utf-8", errors="replace")


def parse_line(line):
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            return None
        g = lambda *ks: next((str(d[k]) for k in ks if k in d and d[k] is not None), "")
        path = g("path", "url", "request_uri", "ClientRequestURI", "requestPath")
        if path.startswith("http"):
            path = urllib.parse.urlsplit(path).path + (("?" + urllib.parse.urlsplit(path).query) if urllib.parse.urlsplit(path).query else "")
        return {"ip": g("ip", "client_ip", "ClientIP", "remote_addr"), "time": g("time", "timestamp", "EdgeStartTimestamp", "date"),
                "path": path or "/", "status": int(g("status", "EdgeResponseStatus", "statusCode") or 0),
                "ref": g("referer", "referrer", "ClientRequestReferer"), "ua": g("user_agent", "ua", "ClientRequestUserAgent", "userAgent")}
    m = COMBINED.match(line)
    if not m:
        return None
    d = m.groupdict()
    d["status"] = int(d["status"])
    return d


def classify_bot(ua):
    low = ua.lower()
    for token, owner, kind in BOTS:
        if token.lower() in low:
            return token, owner, kind
    return None


def classify_ref(ref, path):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
    src = (q.get("utm_source") or [""])[0].lower()
    for dom, name in REFERRERS:
        if src and dom.split(".")[0] in src:
            return name
    host = (urllib.parse.urlsplit(ref).hostname or "").lower() if ref and ref != "-" else ""
    for dom, name in REFERRERS:
        if host == dom or host.endswith("." + dom):
            return name
    return None


def day_of(t):
    m = re.match(r"(\d{2})/(\w{3})/(\d{4})", t or "")
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return (t or "")[:10]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("logs", nargs="+")
    ap.add_argument("--md")
    ap.add_argument("--json")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()

    bots = defaultdict(lambda: {"owner": "", "kind": "", "hits": 0, "paths": Counter(), "status": Counter(), "days": Counter()})
    refs = defaultdict(lambda: {"visits": 0, "landing": Counter(), "days": Counter()})
    total = unparsed = 0
    for lp in args.logs:
        with open_any(lp) as fh:
            for line in fh:
                total += 1
                d = parse_line(line)
                if not d:
                    unparsed += 1
                    continue
                b = classify_bot(d["ua"])
                if b:
                    s = bots[b[0]]
                    s["owner"], s["kind"] = b[1], b[2]
                    s["hits"] += 1
                    s["status"][d["status"]] += 1
                    s["days"][day_of(d["time"])] += 1
                    if not STATIC.search(d["path"]):
                        s["paths"][d["path"].split("?")[0]] += 1
                    continue
                src = classify_ref(d["ref"], d["path"])
                if src and not STATIC.search(d["path"]):
                    r = refs[src]
                    r["visits"] += 1
                    r["landing"][d["path"].split("?")[0]] += 1
                    r["days"][day_of(d["time"])] += 1

    lines = ["# AI crawlers and AI referrals", "", f"{total} log lines read, {unparsed} not recognised.", "", "## AI crawlers", ""]
    order = {"search": 0, "user": 1, "training": 2}
    brows = []
    for name, s in sorted(bots.items(), key=lambda kv: (order[kv[1]["kind"]], -kv[1]["hits"])):
        err = sum(v for k, v in s["status"].items() if k >= 400)
        brows.append([name, s["owner"], s["kind"], s["hits"], len(s["paths"]), f"{100 * err / s['hits']:.0f} %" if s["hits"] else "-",
                      ", ".join(f"{k}:{v}" for k, v in s["status"].most_common(4))])
    lines.append("| Bot | Owner | Kind | Hits | Pages | Errors | Status codes |\n|---|---|---|---|---|---|---|\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in brows) if brows else "No AI crawler hits found.")
    problems = []
    for name, s in bots.items():
        if s["kind"] in ("search", "user"):
            err = sum(v for k, v in s["status"].items() if k >= 400)
            if s["hits"] and err / s["hits"] > 0.1:
                problems.append(f"{name} gets errors on {100 * err / s['hits']:.0f} % of requests ({', '.join(f'{k}:{v}' for k, v in s['status'].items() if k >= 400)})")
    missing = [t for t, _, k in BOTS if k == "search" and t not in bots and t not in ("YouBot", "DuckAssistBot", "Applebot")]
    lines += [""]
    if problems:
        lines += ["**Problems:**", ""] + [f"- {p}" for p in problems] + [""]
    if missing:
        lines += [f"Search bots never seen in these logs: {', '.join(missing)}. Check robots.txt and firewall rules (geo-site-audit) if the period is long enough.", ""]
    search_paths = Counter()
    for s in bots.values():
        if s["kind"] in ("search", "user"):
            search_paths.update(s["paths"])
    if search_paths:
        lines += ["## Pages AI search and user bots fetch most", ""] + [f"- {p} ({n})" for p, n in search_paths.most_common(args.top)] + [""]
    lines += ["## Visits from AI assistants", ""]
    if refs:
        tot = sum(r["visits"] for r in refs.values())
        lines += [f"{tot} visits.", ""] + [f"- {k}: {v['visits']}" for k, v in sorted(refs.items(), key=lambda kv: -kv[1]["visits"])] + [""]
        land = Counter()
        for r in refs.values():
            land.update(r["landing"])
        lines += ["Top landing pages:", ""] + [f"- {p} ({n})" for p, n in land.most_common(args.top)] + [""]
        lines += ["Many AI apps send no referrer, so this undercounts. Treat it as a floor.", ""]
    else:
        lines += ["No referral visits from AI assistants found (many apps strip the referrer).", ""]
    out = "\n".join(lines)
    print(out)
    if args.md:
        Path(args.md).write_text(out, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps({"bots": {k: {**v, "paths": dict(v["paths"].most_common(200)), "status": dict(v["status"]), "days": dict(v["days"])} for k, v in bots.items()},
                                               "referrals": {k: {"visits": v["visits"], "landing": dict(v["landing"].most_common(200)), "days": dict(v["days"])} for k, v in refs.items()},
                                               "problems": problems}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
