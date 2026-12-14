#!/usr/bin/env python3
"""One-command GEO audit of a domain: crawler access, crawlability, claims, schema, llms.txt.

Runs the checks from geo-site-audit, geo-claims-audit, geo-schema and geo-llms-txt
(copies live next to this file) and writes one prioritised action list. Pair it
with a measurement (geo-measure or the Mynth MCP) to know which pages matter most.

Usage
  python3 run_audit.py https://example.com --facts facts.json --out audit/ [--max-pages 150]
  python3 run_audit.py https://example.com --out audit/           # without facts: no claim checks
Writes audit/audit.md, audit/crawl.json, audit/bots.json, audit/claims.csv.
"""
import argparse
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ai_bots  # noqa: E402
import crawl_audit  # noqa: E402
import llms_txt  # noqa: E402
import schema_tool  # noqa: E402
from geo_common import compile_claim_rules, fetch, load_facts, parse_html, parse_jsonld, scan_text, write_csv  # noqa: E402

PRIORITY = {"error": 1, "warning": 2, "info": 3}


def audit_site(site, facts, out, max_pages=150, workers=4):
    """Run all site checks. Returns dict with actions [(priority, area, text)], crawl, hits, bots, markdown."""
    site = site if "//" in site else "https://" + site
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    actions = []  # (priority, area, text)

    print("1/5 robots.txt and AI crawlers", file=sys.stderr)
    r = fetch(urllib.parse.urljoin(site, "/robots.txt"))
    bots, sitemaps = ai_bots.check(r.text if r.ok else "", ["/"], r.status or 0)
    for b in bots:
        if b["visibility_critical"] and not all(b["allowed"].values()):
            actions.append((1, "Crawler access", f"{b['bot']} ({b['purpose']}) is blocked by robots.txt. Allow it unless that is a deliberate choice."))
    probe = []
    for bot in ("OAI-SearchBot", "ChatGPT-User", "PerplexityBot", "Claude-User", "Googlebot", "Bingbot"):
        res = fetch(site, user_agent=ai_bots.PROBE_UA[bot])
        probe.append({"bot": bot, "status": res.status or res.error})
        if (res.status or 0) >= 400:
            actions.append((1, "Crawler access", f"{bot} user agent gets HTTP {res.status} on the home page: check firewall or CDN bot settings."))
    (out / "bots.json").write_text(json.dumps({"robots_status": r.status, "bots": bots, "probe": probe, "sitemaps": sitemaps}, indent=2), encoding="utf-8")

    print("2/5 crawling", file=sys.stderr)
    c = crawl_audit.crawl(site, max_pages, workers)
    findings = crawl_audit.site_findings(c)
    c["site_findings"] = findings
    (out / "crawl.json").write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    for lvl, msg in findings:
        actions.append((PRIORITY[lvl], "Crawlability", msg))
    page_issue_count = {}
    for u, p in c["pages"].items():
        for lvl, msg in p.get("issues", []):
            if lvl == "error":
                key = msg.split(":")[0]
                page_issue_count.setdefault(key, []).append(u)
    for key, urls in page_issue_count.items():
        covered = key.startswith(("only ", "HTTP", "fetch failed"))  # already in the site-level findings
        if not covered and not any(key in a[2] for a in actions):
            actions.append((1, "Pages", f"{key} on {len(urls)} page(s): {', '.join(urls[:5])}"))

    print("3/5 claims on own pages", file=sys.stderr)
    hits = []
    if facts:
        rules = compile_claim_rules(facts)
        for u, p in c["pages"].items():
            for h in scan_text(p.get("text", ""), rules):
                hits.append({"source": p.get("final_url") or u, **h})
        write_csv(out / "claims.csv", hits, ["source", "kind", "rule", "match", "fix", "context"])
        by_rule = {}
        for h in hits:
            by_rule.setdefault(h["rule"], set()).add(h["source"])
        for rule, srcs in sorted(by_rule.items(), key=lambda kv: -len(kv[1])):
            fix = next((h["fix"] for h in hits if h["rule"] == rule and h["fix"]), "")
            actions.append((1, "Claims on own site", f"{rule} on {len(srcs)} page(s)" + (f" (correct: {fix})" if fix else "") + f": {', '.join(sorted(srcs)[:5])}"))

    print("4/5 schema", file=sys.stderr)
    home = fetch(site)
    if home.ok:
        objs, errs = parse_jsonld(parse_html(home.text).jsonld)
        for e in errs:
            actions.append((1, "Schema", f"home page: {e}"))
        for lvl, msg in schema_tool.check_objects(objs, facts, "home page"):
            actions.append((PRIORITY[lvl], "Schema", msg))
        if not objs:
            actions.append((2, "Schema", "home page has no JSON-LD: add Organization with sameAs (geo-schema generate)"))

    print("5/5 llms.txt", file=sys.stderr)
    lt = fetch(urllib.parse.urljoin(site, "/llms.txt"))
    if lt.ok and "html" not in lt.headers.get("content-type", ""):
        for lvl, msg in llms_txt.validate(lt.text, facts)[0]:
            actions.append((PRIORITY[lvl], "llms.txt", msg))
    else:
        actions.append((3, "llms.txt", "no /llms.txt. Optional: generate one from facts (geo-llms-txt)."))

    actions = sorted(set(actions), key=lambda a: (a[0], a[1]))
    ok_pages = sum(1 for p in c["pages"].values() if p.get("status") == 200)
    md = [f"# GEO audit: {c['host']}", "",
          f"{len(c['pages'])} pages crawled ({ok_pages} OK), {len(c['sitemap_urls'])} in sitemap. "
          f"robots.txt HTTP {r.status}. {len(hits)} claim hit(s) on own pages." if facts else
          f"{len(c['pages'])} pages crawled ({ok_pages} OK). No facts.json given, so claims were not checked.", ""]
    labels = {1: "Fix now", 2: "Fix this month", 3: "Nice to have"}
    for prio in (1, 2, 3):
        group = [a for a in actions if a[0] == prio]
        if group:
            md += [f"## {labels[prio]}", ""] + [f"- **{a[1]}**: {a[2]}" for a in group] + [""]
    md += ["## Next", "",
           "- Measure visibility and citations (geo-measure or the Mynth MCP) to see which pages AI actually cites, then fix those pages first.",
           "- Trace wrong claims in AI answers to their source (geo-claims-audit).", ""]
    (out / "audit.md").write_text("\n".join(md), encoding="utf-8")
    return {"actions": actions, "crawl": c, "hits": hits, "bots": bots, "probe": probe, "markdown": "\n".join(md)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site")
    ap.add_argument("--facts")
    ap.add_argument("--out", default="audit")
    ap.add_argument("--max-pages", type=int, default=150)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    facts = load_facts(args.facts) if args.facts else {}
    res = audit_site(args.site, facts, args.out, args.max_pages, args.workers)
    print(res["markdown"])
    print(f"\nFiles in {args.out}/: audit.md, crawl.json, bots.json" + (", claims.csv" if facts else ""), file=sys.stderr)


if __name__ == "__main__":
    main()
