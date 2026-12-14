#!/usr/bin/env python3
"""Can AI engines read the site? Checks robots.txt rules and real server responses per AI crawler.

robots.txt is parsed the way Google and the AI vendors document it: the group
for the most specific matching user agent applies, the longest matching rule
wins, and Allow wins a tie. Wildcards * and $ are supported. A robots.txt that
answers 5xx is treated as "disallow everything", 4xx as "allow everything".

--probe also requests the pages with each bot's user agent and compares the
status with a normal browser. That catches firewalls and CDN bot rules (for
example a "block AI bots" toggle) that robots.txt never shows.

Usage
  python3 ai_bots.py https://example.com [--paths / /pricing /blog/] [--probe] [--json out.json]
  python3 ai_bots.py --robots-file robots.txt --paths / /blog/      # offline check
"""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import fetch, md_table  # noqa: E402

# token, owner, purpose, matters_for_visibility
BOTS = [
    ("OAI-SearchBot", "OpenAI", "ChatGPT search index", True),
    ("ChatGPT-User", "OpenAI", "fetches pages when a ChatGPT user asks", True),
    ("GPTBot", "OpenAI", "model training", False),
    ("Claude-SearchBot", "Anthropic", "Claude search index", True),
    ("Claude-User", "Anthropic", "fetches pages when a Claude user asks", True),
    ("ClaudeBot", "Anthropic", "model training", False),
    ("PerplexityBot", "Perplexity", "Perplexity search index", True),
    ("Perplexity-User", "Perplexity", "fetches pages when a user asks", True),
    ("Googlebot", "Google", "Google Search and AI Overviews / AI Mode", True),
    ("Google-Extended", "Google", "Gemini training and grounding opt-out token", False),
    ("Bingbot", "Microsoft", "Bing index, used by Copilot and many AI tools", True),
    ("Applebot", "Apple", "Siri and Spotlight search", True),
    ("Applebot-Extended", "Apple", "Apple model training", False),
    ("DuckAssistBot", "DuckDuckGo", "DuckDuckGo AI answers", True),
    ("meta-externalagent", "Meta", "model training", False),
    ("meta-externalfetcher", "Meta", "fetches pages when a user asks", True),
    ("MistralAI-User", "Mistral", "fetches pages when a Le Chat user asks", True),
    ("Amazonbot", "Amazon", "Alexa and Amazon AI", False),
    ("CCBot", "Common Crawl", "open crawl used to train many models", False),
    ("Bytespider", "ByteDance", "model training", False),
]

PROBE_UA = {
    "Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Bingbot": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot",
    "ChatGPT-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot",
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.1; +https://openai.com/gptbot",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "Claude-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
    "Perplexity-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)",
}
CRITICAL = {b[0]: b[3] for b in BOTS}
BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"


def parse_robots(text):
    """Return (groups, sitemaps). groups: list of (agents, rules[(allow, pattern)])."""
    groups, sitemaps = [], []
    agents, rules, last = [], [], None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, val = (x.strip() for x in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if last == "rule":
                groups.append((agents, rules))
                agents, rules = [], []
            agents.append(val.lower())
            last = "agent"
        elif key in ("allow", "disallow"):
            if not agents:
                continue
            rules.append((key == "allow", val))
            last = "rule"
        elif key == "sitemap":
            sitemaps.append(val)
    if agents:
        groups.append((agents, rules))
    return groups, sitemaps


def _rule_regex(pattern):
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    rx = "".join(".*" if ch == "*" else re.escape(ch) for ch in body)
    return re.compile("^" + rx + ("$" if anchored else ""))


def rules_for(groups, token):
    token = token.lower()
    exact = [r for agents, r in groups if token in agents]
    if exact:
        return [x for r in exact for x in r], token
    # Some parsers also match on prefix (e.g. "googlebot" group for "googlebot-image"); keep it simple and safe.
    star = [r for agents, r in groups if "*" in agents]
    return [x for r in star for x in r], "*" if star else None


def allowed(rules, path):
    best_len, verdict = -1, True
    for allow, pat in rules:
        if pat == "":
            if not allow:
                continue  # "Disallow:" with no value allows everything
            pat = ""
        if _rule_regex(pat).match(path):
            length = len(pat)
            if length > best_len or (length == best_len and allow):
                best_len, verdict = length, allow
    return verdict


def check(robots_text, paths, status=200):
    groups, sitemaps = parse_robots(robots_text or "")
    out = []
    for token, owner, purpose, key in BOTS:
        if status and status >= 500:
            res = {p: False for p in paths}
            group = "robots.txt 5xx"
        elif status and status >= 400:
            res = {p: True for p in paths}
            group = "no robots.txt"
        else:
            rules, group = rules_for(groups, token)
            res = {p: allowed(rules, p) for p in paths}
        out.append({"bot": token, "owner": owner, "purpose": purpose, "visibility_critical": key,
                    "group": group or "none", "allowed": res})
    return out, sitemaps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site", nargs="?", help="https://example.com")
    ap.add_argument("--paths", nargs="+", default=["/"])
    ap.add_argument("--robots-file")
    ap.add_argument("--probe", action="store_true", help="request pages with bot user agents")
    ap.add_argument("--json")
    args = ap.parse_args()

    status, text = 200, ""
    if args.robots_file:
        text = Path(args.robots_file).read_text(encoding="utf-8")
    elif args.site:
        base = args.site if "//" in args.site else "https://" + args.site
        r = fetch(urllib.parse.urljoin(base, "/robots.txt"))
        status, text = (r.status or 0), (r.text if r.ok else "")
        print(f"robots.txt: HTTP {r.status or r.error}" + (f" via {len(r.chain)} redirect(s)" if r.chain else ""))
    else:
        ap.error("give a site or --robots-file")

    results, sitemaps = check(text, args.paths, status)
    rows, problems = [], []
    for r in results:
        blocked = [p for p, ok in r["allowed"].items() if not ok]
        state = "blocked " + " ".join(blocked) if blocked else "allowed"
        rows.append([r["bot"], r["owner"], r["purpose"], r["group"], state])
        if blocked and r["visibility_critical"]:
            problems.append(f"{r['bot']} ({r['purpose']}) is blocked on {', '.join(blocked)}")
    print(md_table(rows, ["Bot", "Owner", "Purpose", "Rule group", "Paths"]))
    print("\nSitemaps in robots.txt: " + (", ".join(sitemaps) if sitemaps else "none (add a Sitemap: line)"))

    probe, notes = [], []
    if args.probe and args.site:
        base = args.site if "//" in args.site else "https://" + args.site
        for path in args.paths:
            url = urllib.parse.urljoin(base, path)
            ref = fetch(url, user_agent=BROWSER_UA)
            for bot, ua in PROBE_UA.items():
                b = fetch(url, user_agent=ua)
                differs = (b.status or 0) != (ref.status or 0)
                probe.append({"path": path, "bot": bot, "status": b.status or b.error, "browser_status": ref.status or ref.error})
                if differs and (b.status or 0) >= 400:
                    msg = f"{bot} gets HTTP {b.status} on {path} while a browser gets {ref.status}: firewall or CDN bot rule"
                    if CRITICAL.get(bot):
                        problems.append(msg)
                    else:
                        notes.append(msg + " (training bot, a choice rather than a visibility problem)")
        print("\n" + md_table([[p["path"], p["bot"], p["status"], p["browser_status"]] for p in probe],
                              ["Path", "Bot user agent", "Status", "Browser status"]))
        print("Note: some CDNs verify bots by IP, so a block seen here can differ from what the real crawler gets. Confirm in server logs (geo-ai-traffic).")

    for n in notes:
        print("note: " + n)
    print("\n" + ("PROBLEMS:\n- " + "\n- ".join(problems) if problems else "No visibility-critical AI crawler is blocked."))
    if args.json:
        Path(args.json).write_text(json.dumps({"robots_status": status, "bots": results, "sitemaps": sitemaps,
                                               "probe": probe, "problems": problems}, indent=2), encoding="utf-8")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
