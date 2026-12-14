#!/usr/bin/env python3
"""Build an entity map page: one crawlable page that states who the brand is, in plain facts.

An entity map gives AI engines a single, current, quotable source for the
brand: what it is, what it offers, who runs it, the terms it uses, where the
brand can be verified, and corrections to outdated figures that still circulate.
In Mynth's own tests, publishing one raised citations of the brand's domain.

It is generated from facts.json, so it never says more than the approved facts.
Output is static HTML (no JavaScript needed to read it) with a matching JSON-LD
@graph, plus a JSON copy for other tools.

Usage
  python3 entity_map.py --facts facts.json --out entity-map.html [--json entity-map.json] [--updated 2026-12-14]
Publish at /entity-map (or /about/facts), link it from the footer and the About
page, and add it to the sitemap and llms.txt.
"""
import argparse
import html
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import load_facts  # noqa: E402

CSS = """
:root{--ink:#0A0A0A;--muted:#5b5b5b;--line:#e6e6e6;--bg:#FAFAFA;--accent:#0ABEA6}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 "Helvetica Neue",Inter,Arial,sans-serif}
main{max-width:860px;margin:0 auto;padding:56px 24px 80px}h1{font-size:40px;line-height:1.1;letter-spacing:-.02em;margin:0 0 12px}
h2{font-size:22px;margin:48px 0 12px;padding-top:24px;border-top:1px solid var(--line)}p.lead{font-size:19px;color:#222}
.meta{color:var(--muted);font-size:14px}dl{display:grid;grid-template-columns:200px 1fr;gap:8px 20px;margin:0}dt{color:var(--muted)}dd{margin:0}
ul{padding-left:20px}li{margin:6px 0}a{color:var(--ink);text-decoration-color:var(--accent);text-underline-offset:3px}
table{width:100%;border-collapse:collapse;font-size:15px}td,th{border-bottom:1px solid var(--line);padding:8px 6px;text-align:left;vertical-align:top}
th{color:var(--muted);font-weight:500}
"""


def e(s):
    return html.escape(str(s or ""), quote=True)


def build(facts, updated):
    b, c, d = facts["brand"], facts.get("company", {}), facts.get("descriptions", {})
    name, site = b["name"], f"https://{b['domain']}/"
    org_id = site + "#organization"
    page_url = site + "entity-map"
    cat = facts.get("category", {})

    body = [f"<h1>{e(name)}: entity map</h1>",
            f'<p class="meta">Facts about {e(name)}, kept current by {e(c.get("legal_name") or name)}. Last updated {e(updated)}.</p>',
            f'<p class="lead">{e(d.get("medium") or d.get("short"))}</p>']
    body += ["<h2>In one sentence</h2>", f"<p>{e(d.get('one_line') or d.get('short'))}</p>"]
    if cat.get("label"):
        body.append(f"<p>Category: {e(cat['label'])}.</p>")

    rows = [("Name", name), ("Also known as", ", ".join(b.get("aliases", []))), ("Legal name", c.get("legal_name")),
            ("Organisation number", c.get("org_number")), ("Founded", c.get("founded")), ("Headquarters", c.get("hq")),
            ("Employees", c.get("employees")), ("Founders", ", ".join(c.get("founders", []))), ("Funding", c.get("funding")),
            ("Website", site), ("Markets", b.get("market"))]
    body += ["<h2>Company facts</h2>", "<dl>"] + [f"<dt>{e(k)}</dt><dd>{e(v)}</dd>" for k, v in rows if v] + ["</dl>"]

    if facts.get("facts"):
        body += ["<h2>Key facts</h2>", "<ul>"]
        for f in facts["facts"]:
            src = f' (<a href="{e(f["source"])}">source</a>)' if f.get("source") else ""
            body.append(f"<li>{e(f['text'])}{src}</li>")
        body.append("</ul>")

    if facts.get("products"):
        body += ["<h2>Products and services</h2>", "<table><tr><th>Name</th><th>What it does</th></tr>"]
        for p in facts["products"]:
            link = f'<a href="{e(p["url"])}">{e(p["name"])}</a>' if p.get("url") else e(p["name"])
            body.append(f"<tr><td>{link}</td><td>{e(p.get('description'))}</td></tr>")
        body.append("</table>")

    if facts.get("people"):
        body += ["<h2>People</h2>", "<ul>"]
        for p in facts["people"]:
            link = f'<a href="{e(p["url"])}">{e(p["name"])}</a>' if p.get("url") else e(p["name"])
            body.append(f"<li>{link}, {e(p.get('role'))}</li>")
        body.append("</ul>")

    names = facts.get("approved_names", {})
    if names.get("customers") or names.get("partners"):
        body += ["<h2>Customers and partners</h2>", "<ul>"]
        if names.get("customers"):
            body.append(f"<li>Customers named with permission: {e(', '.join(names['customers']))}</li>")
        if names.get("partners"):
            body.append(f"<li>Partners: {e(', '.join(names['partners']))}</li>")
        body.append("</ul>")

    if facts.get("topics"):
        body += ["<h2>Terms we use</h2>", "<dl>"] + [f"<dt>{e(t['name'])}</dt><dd>{e(t.get('definition'))}</dd>" for t in facts["topics"]] + ["</dl>"]

    if facts.get("outdated_facts"):
        body += ["<h2>Corrections</h2>", f"<p>Older pages and third-party sites sometimes carry figures that are no longer true. The current facts:</p>", "<ul>"]
        for o in facts["outdated_facts"]:
            if o.get("correct"):
                wrong = o.get("wrong") or ""
                body.append(f"<li>{e(o['correct'][0].upper() + o['correct'][1:])}" + (f" (not {e(wrong)})" if wrong else "") + "</li>")
        body.append("</ul>")

    if facts.get("same_as"):
        body += ["<h2>Where to verify</h2>", "<ul>"] + [f'<li><a href="{e(u)}" rel="me">{e(u)}</a></li>' for u in facts["same_as"]] + ["</ul>"]

    graph = [{"@type": "Organization", "@id": org_id, "name": name, "url": site, "description": d.get("medium") or d.get("short", ""),
              "sameAs": facts.get("same_as", []), **({"legalName": c["legal_name"]} if c.get("legal_name") else {}),
              **({"foundingDate": str(c["founded"])} if c.get("founded") else {}),
              **({"alternateName": b["aliases"]} if b.get("aliases") else {}),
              **({"knowsAbout": [t["name"] for t in facts.get("topics", [])]} if facts.get("topics") else {})},
             {"@type": "AboutPage", "@id": page_url, "url": page_url, "name": f"{name}: entity map", "about": {"@id": org_id},
              "dateModified": updated, "publisher": {"@id": org_id}}]
    for p in facts.get("products", []):
        graph.append({"@type": p.get("type", "Product"), "name": p["name"], "description": p.get("description", ""),
                      **({"url": p["url"]} if p.get("url") else {}),
                      ("publisher" if p.get("type") == "SoftwareApplication" else "brand"): {"@id": org_id},
                      **({"applicationCategory": p.get("category", "BusinessApplication"), "operatingSystem": p.get("os", "Web")}
                         if p.get("type") == "SoftwareApplication" else {})})
    for p in facts.get("people", []):
        graph.append({"@type": "Person", "name": p["name"], "jobTitle": p.get("role", ""), "worksFor": {"@id": org_id},
                      **({"sameAs": p["same_as"]} if p.get("same_as") else {})})
    if facts.get("topics"):
        graph.append({"@type": "DefinedTermSet", "name": f"Terms used by {name}", "hasDefinedTerm": [
            {"@type": "DefinedTerm", "name": t["name"], "description": t.get("definition", "")} for t in facts["topics"]]})
    ld = {"@context": "https://schema.org", "@graph": graph}

    lang = (b.get("language") or "en")[:2]
    page = (f'<!DOCTYPE html>\n<html lang="{e(lang)}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{e(name)}: entity map and company facts</title>"
            f'<meta name="description" content="{e(d.get("short") or d.get("one_line"))}">'
            f'<link rel="canonical" href="{e(page_url)}"><style>{CSS}</style>'
            f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script></head>'
            f"<body><main>{''.join(body)}</main></body></html>\n")
    return page, ld


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--facts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    ap.add_argument("--updated", default=date.today().isoformat())
    args = ap.parse_args()
    page, ld = build(load_facts(args.facts), args.updated)
    if "\u2014" in page:
        page = page.replace("\u2014", ",")
    Path(args.out).write_text(page, encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps(ld, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"entity map written to {args.out} ({len(page)} bytes, {len(ld['@graph'])} JSON-LD nodes)")


if __name__ == "__main__":
    main()
