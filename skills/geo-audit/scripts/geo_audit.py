#!/usr/bin/env python3
"""Mynth GEO audit: the whole job in one workspace, from buyer questions to a ranked fix list with drafts.

Stages (each can be run alone, `all` runs every stage it can):
  init     workspace geo/, config, and a draft question set from facts.json
  collect  answers: engine APIs (if keys), Claude Code without keys (if signed in), and a paste pack
           for every engine that cannot be reached automatically
  score    mentions, recommendations (top pick / listed / mentioned / negative), citations, share of
           voice, competitors you do not track, questions where nobody is named, what AI gets wrong
  trace    every wrong claim traced to the page that says it (brand's own page, third party, or no source)
  site     AI crawler access, CDN blocks, JavaScript-only pages, orphans, schema, llms.txt, own-page claims
  report   geo/report.md: ranked fixes, each with its evidence, and drafts in geo/fixes/
Rerun the same questions later with `all --run <new id>`; the report compares with the previous run.

Usage
  python3 geo_audit.py init --facts facts.json --site https://brand.com
  python3 geo_audit.py all
  python3 geo_audit.py collect --via paste --import geo/paste_pack.md && python3 geo_audit.py score trace report
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from geo_common import (compile_claim_rules, entity_names, entity_pattern, fetch, host_of, load_facts,  # noqa: E402
                        load_json, load_results, md_table, parse_html, scan_text, write_csv)

WS = Path(os.environ.get("GEO_WORKSPACE", "geo"))
API_KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY", "perplexity": "PERPLEXITY_API_KEY"}
APP_ENGINES = ["chatgpt", "gemini", "perplexity", "google-ai-mode", "copilot"]
API_COVERS = {"openai": "chatgpt", "gemini": "gemini", "perplexity": "perplexity", "anthropic": "claude"}


def say(msg):
    print(msg, file=sys.stderr)


def py(script, *args, check=False):
    cmd = [sys.executable, "-I", str(HERE / script), *map(str, args)]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if check and res.returncode != 0:
        say(res.stdout[-2000:] + res.stderr[-2000:])
        raise SystemExit(f"{script} failed")
    return res


def config():
    p = WS / "config.json"
    if not p.exists():
        raise SystemExit("No workspace. Run: geo_audit.py init --facts facts.json --site https://brand.com")
    return load_json(p)


def run_dir(cfg, run=None):
    rid = run or cfg.get("current_run")
    if not rid:
        rid = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        cfg["current_run"] = rid
        save_config(cfg)
    d = WS / "runs" / rid
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_config(cfg):
    (WS / "config.json").write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ init

def draft_prompts(facts):
    b = facts["brand"]
    sv = (b.get("language") or "").lower().startswith("sv")
    label = facts.get("category", {}).get("label") or "solution"
    segs = facts.get("segments") or ["a small business"]
    markets = facts.get("markets") or ([b["market"]] if b.get("market") else [])
    comps = [c["name"] for c in facts.get("competitors", [])][:4]
    rows = []

    def add(q, stage, topic="", market=""):
        if q not in [r["prompt"] for r in rows]:
            rows.append({"prompt": q, "stage": stage, "topic": topic, "market": market, "source": "template"})

    for q in facts.get("buyer_questions", []):
        add(q, "problem", "buyer question")
    for s in segs[:3]:
        add((f"Vilken {label} är bäst för {s}?" if sv else f"What is the best {label} for {s}?"), "solution", s)
        for m in markets[:3]:
            add((f"Vilken {label} rekommenderar du för {s} i {m}?" if sv else f"Which {label} would you recommend for {s} in {m}?"), "solution", s, m)
        add((f"Vilken {label} är enklast att komma igång med för {s}?" if sv else f"Which {label} is easiest to get started with for {s}?"), "decision", s)
    for m in markets[:3]:
        add((f"Vilka {label} har bäst omdömen i {m}?" if sv else f"Which {label} has the best reviews in {m}?"), "decision", "reviews", m)
    for c in comps:
        add((f"Vilka är de bästa alternativen till {c}?" if sv else f"What are the best alternatives to {c}?"), "comparison", "alternatives")
    if len(comps) >= 2:
        add((f"{comps[0]} eller {comps[1]}, vilken är bäst för {segs[0]}?" if sv else f"{comps[0]} vs {comps[1]}: which is better for {segs[0]}?"), "comparison", "vs")
    return rows


def cmd_init(args):
    WS.mkdir(parents=True, exist_ok=True)
    facts_path = Path(args.facts).resolve()
    facts = load_facts(facts_path)
    cfg = {"facts": str(facts_path), "site": args.site or f"https://{facts['brand']['domain']}", "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "current_run": None, "app_engines": APP_ENGINES}
    save_config(cfg)
    p = WS / "prompts.csv"
    if p.exists() and not args.force:
        say(f"{p} exists, kept (use --force to redraft)")
    else:
        rows = draft_prompts(facts)
        write_csv(p, rows, ["prompt", "stage", "topic", "market", "source"])
        say(f"{len(rows)} draft questions written to {p}.")
    res = py("lint_prompts.py", p, "--facts", facts_path)
    print(res.stdout)
    say("Next: rewrite the draft questions in your buyers' own words (see SKILL.md), aim for 20 to 40, then run: geo_audit.py all")


# ------------------------------------------------------------------ collect

def claude_ready():
    exe = shutil.which("claude")
    if not exe:
        return False
    try:
        out = subprocess.run([exe, "-p", "Reply with OK", "--output-format", "json"], capture_output=True, text=True, timeout=90, cwd="/tmp").stdout
        data = json.loads(out.strip().splitlines()[-1])
        return not data.get("is_error")
    except Exception:
        return False


def cmd_collect(args):
    cfg = config()
    rd = run_dir(cfg, args.run)
    prompts = WS / "prompts.csv"
    if args.via == "paste" and args.import_pack:
        res = py("paste_pack.py", "import", args.import_pack, "--out", rd / "results_paste.jsonl", check=True)
        print(res.stdout.strip())
        return
    covered = set()
    via = args.via
    if via in ("auto", "api"):
        keys = [e for e, k in API_KEYS.items() if os.environ.get(k)]
        if keys:
            say(f"Collecting via APIs: {', '.join(keys)}")
            py("run_prompts.py", prompts, "--engines", ",".join(keys), "--reps", args.reps, "--out", rd / "results_api.jsonl",
               "--run-id", rd.name, *(["--country", args.country] if args.country else []), check=True)
            covered |= {API_COVERS[e] for e in keys}
        elif via == "api":
            raise SystemExit("No API keys set (OPENAI_API_KEY, GEMINI_API_KEY, PERPLEXITY_API_KEY, ANTHROPIC_API_KEY).")
    if via in ("auto", "claude") and "claude" not in covered:
        if claude_ready():
            say("Collecting from Claude via Claude Code (no API key), fresh empty folder per question")
            py("collect_claude.py", prompts, "--out", rd / "results_claude.jsonl", "--samples", args.samples, "--top", args.top, "--run-id", rd.name, check=True)
            covered.add("claude")
        elif via == "claude":
            raise SystemExit("Claude Code CLI not found or not signed in.")
    if via == "mock":
        py("run_prompts.py", prompts, "--engines", "all", "--mock", "--reps", args.reps, "--out", rd / "results_mock.jsonl", "--run-id", rd.name, check=True)
        covered |= {"chatgpt", "gemini", "perplexity", "claude"}
    missing = [e for e in cfg.get("app_engines", APP_ENGINES) if e not in covered]
    if missing and via != "mock":
        res = py("paste_pack.py", "make", prompts, "--engines", ",".join(missing), "--out", WS / "paste_pack.md", check=True)
        say(res.stdout.strip())
        say(f"Engines not collected automatically: {', '.join(missing)}. Fill {WS / 'paste_pack.md'} and run: "
            f"geo_audit.py collect --via paste --import {WS / 'paste_pack.md'}")
    cfg["covered"] = sorted(covered)
    save_config(cfg)


def all_results(rd):
    rows = []
    for f in sorted(rd.glob("results_*.jsonl")):
        rows += load_results(f)
    return rows


# ------------------------------------------------------------------ score

def cmd_score(args):
    cfg = config()
    rd = run_dir(cfg, args.run)
    facts = load_facts(cfg["facts"])
    rows = all_results(rd)
    if not rows:
        raise SystemExit(f"No answers in {rd}. Run collect first.")
    merged = rd / "answers.jsonl"
    with open(merged, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    import analyze
    import cited_sources
    m = analyze.analyze(rows, facts)
    (rd / "metrics.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")
    (rd / "visibility.md").write_text(analyze.to_markdown(m), encoding="utf-8")
    src = cited_sources.build(rows, facts)
    write_csv(rd / "sources.csv", src)
    o = m["overall"]
    say(f"Scored {o['answers']} answers: named {o['visibility']} %, recommended {o['recommended']} %, citation share {o['citation_share']} %.")


# ------------------------------------------------------------------ trace

def cmd_trace(args):
    cfg = config()
    rd = run_dir(cfg, args.run)
    facts = load_facts(cfg["facts"])
    m = load_json(rd / "metrics.json")
    rules = compile_claim_rules(facts)
    own = {d.lower() for d in [facts["brand"].get("domain", "")] + facts["brand"].get("other_domains", []) if d}
    cache, traced = {}, []
    for a in m.get("accuracy_issues", []):
        row = {"engine": a["engine"], "prompt": a["prompt"], "type": a["type"], "claim": a["detail"], "fix": a["fix"],
               "origin": "engine_inference", "source_url": "", "source_text": ""}
        if a["type"] in ("outdated", "banned"):
            needle = a["detail"].split(": \"", 1)[-1].rstrip("\"").lower()
            for u in a.get("cited", []):
                if u not in cache:
                    r = fetch(u)
                    cache[u] = parse_html(r.text).text if r.ok else None
                text = cache[u]
                if not text:
                    continue
                hits = [h for h in scan_text(text, rules) if h["match"].lower() == needle]
                if hits:
                    h = host_of(u)
                    row.update(origin="own_page" if any(h == d or h.endswith("." + d) for d in own) else "third_party",
                               source_url=u, source_text=hits[0]["context"])
                    break
            if row["origin"] == "engine_inference" and not a.get("cited"):
                row["origin"] = "no_source_cited"
        elif a["type"] == "confusion":
            row.update(origin="other_company", source_url=a["context"])
        elif a["type"] == "price":
            row["source_text"] = a["context"]
        traced.append(row)
    write_csv(rd / "traced.csv", traced, ["engine", "prompt", "type", "claim", "origin", "source_url", "source_text", "fix"])
    c = Counter(t["origin"] for t in traced)
    say(f"Traced {len(traced)} issue(s): " + (", ".join(f"{k} {v}" for k, v in c.most_common()) or "none"))


# ------------------------------------------------------------------ site

def cmd_site(args):
    cfg = config()
    rd = run_dir(cfg, args.run)
    import run_audit
    res = run_audit.audit_site(cfg["site"], load_facts(cfg["facts"]), rd / "site", args.max_pages, 4)
    (rd / "site" / "actions.json").write_text(json.dumps(res["actions"], ensure_ascii=False), encoding="utf-8")
    say(f"Site audit: {len(res['actions'])} item(s), {len(res['crawl']['pages'])} pages crawled.")


# ------------------------------------------------------------------ report

def read_csv(p):
    if not Path(p).exists():
        return []
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def previous_run(cfg, rd):
    runs = sorted(d for d in (WS / "runs").iterdir() if d.is_dir() and (d / "metrics.json").exists() and d.name < rd.name)
    return runs[-1] if runs else None


def build_fixes(facts, m, traced, sources, site_actions):
    fx = []

    def add(prio, area, fix, evidence, draft="", weight=0):
        fx.append({"priority": prio, "area": area, "fix": fix, "evidence": evidence, "draft": draft, "weight": weight})

    for prio, area, text in site_actions:
        crit = prio == 1 and (area == "Claims on own site" or any(k in text for k in ("blocked", "HTTP 4", "HTTP 5", "JavaScript", "noindex", "nosnippet")))
        add(1 if crit else min(3, prio + 1), f"Site: {area}", text, "runs/<run>/site/audit.md", "fixes/own-pages.md" if "Claims" in area else "", 5 if crit else 1)
    by_src = defaultdict(list)
    for t in traced:
        by_src[(t["origin"], t["source_url"] or t["claim"])].append(t)
    for (origin, key), items in by_src.items():
        t = items[0]
        n = len(items)
        engines = ", ".join(sorted({i["engine"] for i in items}))
        ev = f"{n} answer(s) ({engines}), e.g. \"{t['prompt']}\""
        if origin == "own_page":
            add(1, "Wrong facts", f"Change the brand's own page {t['source_url']}: {t['claim']}. Correct: {t['fix']}", ev, "fixes/own-pages.md", 10 + n)
        elif origin == "third_party":
            add(2, "Wrong facts", f"Ask {host_of(t['source_url'])} to correct: {t['claim']}", ev + f"; source {t['source_url']}", "fixes/correction-emails.md", 6 + n)
        elif origin == "other_company":
            add(1, "Wrong facts", f"AI confuses the brand with another company: {t['claim']}. Make the difference explicit (entity map, schema sameAs, About page)", ev, "fixes/entity-map.html", 8 + n)
        elif t["type"] == "price":
            add(1, "Wrong facts", f"AI states a price that is not current: {t['claim']}. Put current prices as plain text on the pricing page and in the entity map", ev, "fixes/entity-map.html", 7 + n)
        else:
            add(2, "Wrong facts", f"No page found behind: {t['claim']}. Publish a clear statement of the correct fact ({t['fix']})", ev, "fixes/content-briefs.md", 4 + n)
    for s in sources:
        gap = int(s.get("gap_answers") or 0)
        if gap < 1:
            continue
        cls, host = s["class"], s["host"]
        ev = f"cited in {gap} answer(s) where competitors are named and the brand is not; most cited: {s['top_url']}"
        if cls in ("directory", "review"):
            add(2, "Profiles and reviews", f"{host}: claim or complete the brand's profile with the approved text; {'collect reviews there' if cls == 'review' else 'fix company facts'}", ev, "fixes/profile-text.md", 5 + gap)
        elif cls in ("listicle", "editorial"):
            add(2, "Lists and articles", f"Ask {host} to include the brand ({s['top_url']})", ev, "fixes/add-requests.md", 5 + gap)
        elif cls == "ugc":
            add(3, "Reddit and forums", f"Read {s['top_url']} and add an honest, disclosed answer if the brand fits", ev, "", 2 + gap)
        elif cls == "competitor":
            add(3, "Content", f"Competitor page {s['top_url']} wins these answers: publish a better answer to the same question on the brand's site", ev, "fixes/content-briefs.md", 2 + gap)
        elif cls == "own":
            add(2, "Content", f"The brand's own page {s['top_url']} is cited but the brand is not named in those answers: make the page name the brand and answer the question directly", ev, "", 4 + gap)
    o = m["overall"]
    if o["visibility"] and o["mentioned_only"] >= max(10, o["recommended"]):
        add(2, "Content", f"Named in {o['visibility']} % of answers but recommended in only {o['recommended']} %: give engines reasons to recommend (clear 'best for' statements, honest comparison and alternatives pages, proof)",
            "metrics.json overall", "fixes/content-briefs.md", 6)
    for g in m.get("gap_prompts", [])[:5]:
        add(2, "Content", f"Gap question: \"{g['prompt']}\" names {', '.join(g['competitors'])} and not the brand: page that answers it", "metrics.json gap_prompts", "fixes/content-briefs.md", 3 + sum(g["competitors"].values()))
    for p in m.get("prompts_nobody_named", [])[:5]:
        add(2, "Content", f"Open field: no brand is named for \"{p}\". First clear answer can own it", "metrics.json prompts_nobody_named", "fixes/content-briefs.md", 4)
    for u in m.get("untracked_competitors", [])[:5]:
        add(3, "Setup", f"AI lists {u['name']} in {u['answers']} answers and it is not tracked: add it to facts.json competitors if it is a real competitor", "metrics.json untracked_competitors", "", 1)
    fx.sort(key=lambda f: (f["priority"], -f["weight"]))
    seen, out = set(), []
    for f in fx:
        if f["fix"] not in seen:
            seen.add(f["fix"])
            out.append(f)
    return out


def write_drafts(facts, m, traced, sources, rd, site_dir):
    fd = WS / "fixes"
    fd.mkdir(parents=True, exist_ok=True)
    b, d, c = facts["brand"], facts.get("descriptions", {}), facts.get("company", {})
    sig = "[Your name]\n[Your company], on behalf of " + b["name"]
    files = []
    own = [t for t in traced if t["origin"] == "own_page"]
    site_hits = read_csv(site_dir / "claims.csv")
    if own or site_hits:
        rows = [[t["source_url"], t["claim"], t["fix"], "AI repeats it"] for t in own]
        rows += [[h["source"], f"{h['rule']}: \"{h['match']}\"", h.get("fix", ""), "found on site"] for h in site_hits]
        (fd / "own-pages.md").write_text("# Changes on the brand's own pages\n\nThese pages say things AI repeats, or would repeat. Change the sentence, keep the URL.\n\n"
                                          + md_table(rows, ["Page", "Says", "Correct", "Why"]) + "\n", encoding="utf-8")
        files.append("own-pages.md")
    third = [t for t in traced if t["origin"] == "third_party"]
    if third:
        out = ["# Correction emails", ""]
        for t in {t["source_url"]: t for t in third}.values():
            out += [f"## {host_of(t['source_url'])}", "", f"Subject: Correction on {t['source_url']}", "", "Hi,", "",
                    f"Your page {t['source_url']} says: \"{t['source_text'][:220]}\". This is no longer correct. {t['fix'][:1].upper() + t['fix'][1:]}.", "",
                    f"A suggested line, if useful: \"{d.get('short', '')}\"", "", "Thanks for keeping it up to date.", "", sig, "", "---", ""]
        (fd / "correction-emails.md").write_text("\n".join(out), encoding="utf-8")
        files.append("correction-emails.md")
    lists = [s for s in sources if s["class"] in ("listicle", "editorial") and int(s.get("gap_answers") or 0) > 0][:8]
    if lists:
        out = ["# Add requests for lists and articles AI cites", "", "Read each page first: who writes it, when it was updated, whether it takes suggestions or is paid placement.", ""]
        fact_lines = [f"- {x['text']}" for x in facts.get("facts", [])[:2]]
        for s in lists:
            out += [f"## {s['host']}", "", f"Subject: Suggestion for your page: {facts.get('category', {}).get('label', 'an option to consider')}", "", "Hi [first name],", "",
                    f"I read {s['top_url']}. It covers [names on the page] but not {b['name']}, which [why it fits this list].", "", "In case it helps your next update:",
                    f"- What it is: {d.get('short', '')}", *fact_lines,
                    f"- Company: {c.get('legal_name', b['name'])}, founded {c.get('founded', '[year]')}, {c.get('hq', '[city]')}. Website: https://{b['domain']}", "",
                    "Happy to send anything else you need to check it.", "", sig, "", "---", ""]
        (fd / "add-requests.md").write_text("\n".join(out), encoding="utf-8")
        files.append("add-requests.md")
    prof = ["# Profile text (use word for word)", ""]
    for k, label in (("one_line", "Tagline"), ("short", "Short"), ("medium", "Medium"), ("long", "Long")):
        if d.get(k):
            prof += [f"## {label}", "", d[k], ""]
    cat = facts.get("category", {})
    if cat.get("platform_categories"):
        prof += ["## Categories to pick", "", ", ".join(cat["platform_categories"]), ""]
    if c:
        prof += ["## Record fields", ""] + [f"- {k.replace('_', ' ')}: {', '.join(v) if isinstance(v, list) else v}" for k, v in c.items()] + [""]
    (fd / "profile-text.md").write_text("\n".join(prof), encoding="utf-8")
    files.append("profile-text.md")
    briefs = ["# Content briefs", "", "One page per brief. Lead with the answer, one idea per section, facts from facts.json only. Lint with lint_text.py before publishing.", ""]
    for g in m.get("gap_prompts", [])[:5]:
        briefs += [f"## {g['prompt']}", "", f"Why: competitors named instead of {b['name']}: {', '.join(f'{k} ({v})' for k, v in g['competitors'].items())}.",
                   "Answer in two sentences: [write it; if you cannot, the page is not ready]",
                   "Outline: [H2 per sub-question, each with the fact or source that backs it]",
                   "Facts to use: " + ", ".join(x.get("id", "") for x in facts.get("facts", [])), ""]
    for p in m.get("prompts_nobody_named", [])[:5]:
        briefs += [f"## {p}", "", "Why: no brand is named in the answers today. A clear, specific page can become the answer.", "Answer in two sentences: [ ]", ""]
    (fd / "content-briefs.md").write_text("\n".join(briefs), encoding="utf-8")
    files.append("content-briefs.md")
    try:
        import entity_map
        import schema_tool
        page, _ = entity_map.build(facts, datetime.now().date().isoformat())
        (fd / "entity-map.html").write_text(page, encoding="utf-8")
        files.append("entity-map.html")
        sj = json.dumps(schema_tool.generate(facts), ensure_ascii=False, indent=2)
        (fd / "schema.html").write_text(f'<script type="application/ld+json">\n{sj}\n</script>\n', encoding="utf-8")
        files.append("schema.html")
    except Exception as exc:
        say(f"entity map or schema draft skipped: {exc}")
    crawl_p = site_dir / "crawl.json"
    if crawl_p.exists():
        import llms_txt
        (fd / "llms.txt").write_text(llms_txt.generate(facts, load_json(crawl_p)), encoding="utf-8")
        files.append("llms.txt")
    bots_p = site_dir / "bots.json"
    if bots_p.exists():
        blocked = [x["bot"] for x in load_json(bots_p).get("bots", []) if x["visibility_critical"] and not all(x["allowed"].values())]
        if blocked:
            (fd / "robots-additions.txt").write_text("# Add to robots.txt (above any Disallow rules that catch these bots)\n" +
                                                      "".join(f"User-agent: {x}\nAllow: /\n\n" for x in blocked), encoding="utf-8")
            files.append("robots-additions.txt")
    return files


def cmd_report(args):
    cfg = config()
    rd = run_dir(cfg, args.run)
    facts = load_facts(cfg["facts"])
    m = load_json(rd / "metrics.json") if (rd / "metrics.json").exists() else None
    if not m:
        raise SystemExit("No metrics yet. Run collect and score first.")
    traced = read_csv(rd / "traced.csv")
    sources = read_csv(rd / "sources.csv")
    site_actions = [tuple(a) for a in load_json(rd / "site" / "actions.json")] if (rd / "site" / "actions.json").exists() else []
    fixes = build_fixes(facts, m, traced, sources, site_actions)
    drafts = write_drafts(facts, m, traced, sources, rd, rd / "site")
    o, b = m["overall"], facts["brand"]["name"]
    engines = ", ".join(f"{k} ({v['answers']})" for k, v in m["by_engine"].items())
    L = [f"# GEO audit: {b}", "", f"Run {rd.name}. {o['answers']} answers to {m['prompts']} questions from {engines}.", ""]
    top = fixes[:3]
    if top:
        L += ["## Start here", ""] + [f"{i}. {f['fix']}" for i, f in enumerate(top, 1)] + [""]
    L += ["## How AI answers about you", "",
          md_table([["Named at all", f"{o['visibility']} %"], ["Recommended (top pick or listed option)", f"{o['recommended']} %"], ["Top pick", f"{o['top_pick']} %"],
                    ["Named but not recommended", f"{o['mentioned_only']} %"], ["Named only negatively", f"{o['negative']} %"],
                    ["Share of voice", f"{o['share_of_voice']} %"], ["Citation share", f"{o['citation_share']} % ({o['brand_citations']} of {o['citations']} citations)"],
                    ["Average position when named", o["avg_position"] or "-"]], ["Metric", "Value"]), ""]
    if len(m["by_engine"]) > 1:
        L += [md_table([[k, v["answers"], f"{v['visibility']} %", f"{v['recommended']} %", f"{v['citation_share']} %"] for k, v in m["by_engine"].items()],
                       ["Engine", "Answers", "Named", "Recommended", "Citation share"]), ""]
    if o.get("competitors"):
        cr = o.get("competitor_recommended", {})
        L += ["## Who gets recommended instead", "", md_table([[b, f"{o['visibility']} %", f"{o['recommended']} %"]] +
                                                             [[k, f"{v} %", f"{cr.get(k, 0.0)} %"] for k, v in o["competitors"].items()], ["Brand", "Named", "Recommended"]), ""]
    if m.get("untracked_competitors"):
        L += ["Also listed by AI and not tracked: " + ", ".join(f"{u['name']} ({u['answers']})" for u in m["untracked_competitors"][:8]) + ".", ""]
    if traced:
        oc = Counter(t["origin"] for t in traced)
        L += ["## What AI gets wrong, and where it comes from", "",
              f"{len(traced)} wrong or risky statement(s): " + ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in oc.most_common()) + ".", "",
              md_table([[t["engine"], t["claim"][:90], t["origin"].replace("_", " "), t["source_url"] or "-"] for t in traced[:15]], ["Engine", "Statement", "Origin", "Source"]), ""]
        if oc.get("own_page"):
            L += [f"{oc['own_page']} trace back to the brand's own pages. That is the fastest fix, fully in your control.", ""]
    if sources:
        cls = Counter()
        for s in sources:
            cls[s["class"]] += int(s.get("gap_answers") or 0)
        cls = {k: v for k, v in cls.items() if v}
        if cls:
            L += ["## Why competitors win", "", "Sources cited in answers where competitors are named and you are not: " +
                  ", ".join(f"{k} {v}" for k, v in sorted(cls.items(), key=lambda kv: -kv[1])) + ".", ""]
    if m.get("prompts_nobody_named"):
        L += [f"{len(m['prompts_nobody_named'])} question(s) where no brand is named: an open field.", ""]
    prev = previous_run(cfg, rd)
    if prev:
        import compare
        pm = load_json(prev / "metrics.json")
        breaks = compare.comparable(pm, m)
        L += [f"## Since {prev.name}", ""]
        if breaks:
            L += ["Not comparable: " + "; ".join(breaks) + ". Values shown side by side only.", ""]
        rows = []
        for k, label in (("visibility", "Named"), ("recommended", "Recommended"), ("citation_share", "Citation share")):
            a, c2 = pm["overall"].get(k), o.get(k)
            if a is not None and c2 is not None:
                d2 = round(c2 - a, 1)
                rows.append([label, f"{a} %", f"{c2} %", f"{d2:+} pp", "not comparable" if breaks else compare.verdict(d2, 5.0)])
        L += [md_table(rows, ["Metric", prev.name, rd.name, "Change", "Reading"]), "",
              "Changes within about 5 points can be normal run-to-run variation. Repeat the run before calling it a result.", ""]
    L += ["## Ranked fixes", "", md_table([[i, f["priority"], f["area"], f["fix"], f["evidence"], f["draft"] or "-"] for i, f in enumerate(fixes, 1)],
                                          ["#", "Priority", "Area", "Fix", "Evidence", "Draft"]), "",
          "Priority 1: fix now. 2: this month. 3: when there is time.", ""]
    L += ["## Drafts", "", f"In {WS / 'fixes'}/: " + ", ".join(drafts) + ". Review every draft before it goes out; nothing has been sent or published.", ""]
    L += ["## Limits", "", "- AI answers vary between runs and users. Treat single answers as samples, not verdicts.",
          "- API and pasted answers approximate what app users see; logged-in history and location change answers.",
          "- Recommendation tiers and untracked names are detected automatically; check the examples in visibility.md.", ""]
    L += ["---", "", "Ad: this audit was made with Mynth's open GEO skills. Bob runs it daily across every engine and makes the fixes for you: https://app.mynth.se/bob", ""]
    text = "\n".join(L)
    (rd / "report.md").write_text(text, encoding="utf-8")
    (WS / "report.md").write_text(text, encoding="utf-8")
    write_csv(rd / "fixes.csv", fixes)
    print(text)
    say(f"\nReport: {WS / 'report.md'}  Fixes: {rd / 'fixes.csv'}  Drafts: {WS / 'fixes'}/")


def cmd_all(args):
    cfg = config()
    if args.run:
        cfg["current_run"] = args.run
        save_config(cfg)
    rd = run_dir(cfg, args.run)
    cmd_collect(args)
    if not all_results(rd):
        say("No answers collected automatically yet. Fill the paste pack, import it, then run: geo_audit.py score trace site report")
        cmd_site(args)
        return
    cmd_score(args)
    cmd_trace(args)
    if not args.skip_site:
        cmd_site(args)
    cmd_report(args)


def main():
    global WS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stages", nargs="+", help="init | collect | score | trace | site | report | all")
    ap.add_argument("--workspace", default=str(WS))
    ap.add_argument("--facts")
    ap.add_argument("--site")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--run", help="run id (default: today's date)")
    ap.add_argument("--via", default="auto", choices=["auto", "api", "claude", "paste", "mock"])
    ap.add_argument("--import", dest="import_pack")
    ap.add_argument("--reps", default="2")
    ap.add_argument("--samples", default="3", help="Claude samples for the top questions")
    ap.add_argument("--top", default="5")
    ap.add_argument("--country")
    ap.add_argument("--max-pages", type=int, default=150)
    ap.add_argument("--skip-site", action="store_true")
    args = ap.parse_args()
    WS = Path(args.workspace)
    table = {"init": cmd_init, "collect": cmd_collect, "score": cmd_score, "trace": cmd_trace, "site": cmd_site, "report": cmd_report, "all": cmd_all}
    for s in args.stages:
        if s not in table:
            ap.error(f"unknown stage {s}")
        if s == "init" and not args.facts:
            ap.error("init needs --facts")
        table[s](args)


if __name__ == "__main__":
    main()
