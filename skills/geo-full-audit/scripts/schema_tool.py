#!/usr/bin/env python3
"""Generate and validate schema.org JSON-LD that tells engines who the brand is.

generate  builds an @graph from facts.json: Organization (with sameAs to every
          profile, so engines can join the brand's entity across sources),
          WebSite, one node per product (SoftwareApplication, Product or Service),
          Person nodes for named people, and optional FAQPage from a Q&A file.
validate  reads JSON-LD from URLs, local HTML files or a crawl.json and checks
          syntax, recommended properties per type, and that name, url and sameAs
          match facts.json (the same entity everywhere).

Usage
  python3 schema_tool.py generate --facts facts.json [--faq faq.md] [--out schema.json] [--html]
  python3 schema_tool.py validate --facts facts.json https://example.com https://example.com/pricing
  python3 schema_tool.py validate --facts facts.json --crawl crawl.json
faq.md format: lines starting with "Q:" and "A:".
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import fetch, host_of, load_facts, load_json, parse_html, parse_jsonld, schema_types  # noqa: E402

RECOMMENDED = {
    "Organization": ["name", "url", "logo", "sameAs", "description"],
    "LocalBusiness": ["name", "url", "address", "telephone", "openingHoursSpecification", "geo", "sameAs"],
    "SoftwareApplication": ["name", "applicationCategory", "operatingSystem", "offers", "description"],
    "Product": ["name", "description", "brand", "offers", "image"],
    "Service": ["name", "description", "provider", "areaServed"],
    "Article": ["headline", "author", "datePublished", "dateModified", "publisher"],
    "BlogPosting": ["headline", "author", "datePublished", "dateModified", "publisher"],
    "FAQPage": ["mainEntity"],
    "WebSite": ["name", "url"],
    "Person": ["name", "jobTitle", "worksFor", "sameAs"],
    "BreadcrumbList": ["itemListElement"],
    "Review": ["author", "reviewRating", "itemReviewed"],
}


def generate(facts, faq_path=None):
    b, c, d = facts["brand"], facts.get("company", {}), facts.get("descriptions", {})
    site = f"https://{b['domain']}/"
    org_id = site + "#organization"
    org = {"@type": "Organization", "@id": org_id, "name": b["name"], "url": site,
           "description": d.get("medium") or d.get("short", ""), "sameAs": facts.get("same_as", [])}
    if b.get("aliases"):
        org["alternateName"] = b["aliases"]
    if c.get("legal_name"):
        org["legalName"] = c["legal_name"]
    if c.get("founded"):
        org["foundingDate"] = str(c["founded"])
    if c.get("org_number"):
        org["identifier"] = {"@type": "PropertyValue", "propertyID": "orgNumber", "value": c["org_number"]}
    if c.get("hq"):
        parts = [p.strip() for p in c["hq"].split(",")]
        org["address"] = {"@type": "PostalAddress", "addressLocality": parts[0], **({"addressCountry": parts[-1]} if len(parts) > 1 else {})}
    if c.get("employees"):
        org["numberOfEmployees"] = {"@type": "QuantitativeValue", "value": c["employees"]}
    if b.get("logo"):
        org["logo"] = b["logo"]
    if facts.get("topics"):
        org["knowsAbout"] = [t["name"] for t in facts["topics"]]
    graph = [org, {"@type": "WebSite", "@id": site + "#website", "url": site, "name": b["name"], "publisher": {"@id": org_id},
                   **({"inLanguage": b["language"]} if b.get("language") else {})}]
    for p in facts.get("products", []):
        t = p.get("type", "Product")
        node = {"@type": t, "name": p["name"], "description": p.get("description", ""), "url": p.get("url", site)}
        if t == "SoftwareApplication":
            node["applicationCategory"] = p.get("category", "BusinessApplication")
            node["operatingSystem"] = p.get("os", "Web")
            node["publisher"] = {"@id": org_id}
        elif t == "Service":
            node["provider"] = {"@id": org_id}
        else:
            node["brand"] = {"@id": org_id}
        if p.get("offers"):
            node["offers"] = p["offers"]
        graph.append(node)
    for person in facts.get("people", []):
        graph.append({"@type": "Person", "name": person["name"], "jobTitle": person.get("role", ""),
                      "worksFor": {"@id": org_id}, **({"url": person["url"]} if person.get("url") else {}),
                      **({"sameAs": person["same_as"]} if person.get("same_as") else {})})
    if faq_path:
        qa, q = [], None
        for line in Path(faq_path).read_text(encoding="utf-8").splitlines():
            if line.startswith("Q:"):
                q = line[2:].strip()
            elif line.startswith("A:") and q:
                qa.append({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": line[2:].strip()}})
                q = None
        if qa:
            graph.append({"@type": "FAQPage", "mainEntity": qa})
    return {"@context": "https://schema.org", "@graph": graph}


def check_objects(objs, facts, where):
    issues = []
    b = facts.get("brand", {})
    same = {s.rstrip("/").lower() for s in facts.get("same_as", [])}
    for o in objs:
        types = schema_types(o)
        for t in types:
            base = "LocalBusiness" if t.endswith("Business") or t in ("Restaurant", "Store", "Dentist", "MedicalClinic") else t
            for prop in RECOMMENDED.get(base, []):
                if prop not in o:
                    issues.append(("info" if prop in ("logo", "image", "geo") else "warning", f"{where}: {t} without {prop}"))
        if any(t in ("Organization", "Corporation") or t.endswith("Business") for t in types) and b:
            if b.get("name") and o.get("name") and o["name"].strip().lower() != b["name"].lower():
                issues.append(("warning", f"{where}: Organization name '{o['name']}' differs from '{b['name']}'"))
            if o.get("url") and b.get("domain") and host_of(o["url"]) != b["domain"].lower():
                issues.append(("warning", f"{where}: Organization url {o['url']} is not on {b['domain']}"))
            have = {s.rstrip("/").lower() for s in (o.get("sameAs") or [])} if isinstance(o.get("sameAs"), list) else {str(o.get("sameAs", "")).rstrip("/").lower()}
            missing = same - have
            if missing:
                issues.append(("warning", f"{where}: sameAs missing {len(missing)} profile(s) from facts.json: " + ", ".join(sorted(missing)[:5])))
        for k in ("datePublished", "dateModified"):
            v = o.get(k)
            if v and not re.match(r"^\d{4}-\d{2}-\d{2}", str(v)):
                issues.append(("warning", f"{where}: {k} '{v}' is not ISO 8601"))
    return issues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--facts", required=True)
    g.add_argument("--faq")
    g.add_argument("--out")
    g.add_argument("--html", action="store_true", help="wrap in a <script> tag ready to paste")
    v = sub.add_parser("validate")
    v.add_argument("sources", nargs="*", help="URLs or local .html/.json files")
    v.add_argument("--facts")
    v.add_argument("--crawl")
    args = ap.parse_args()

    if args.cmd == "generate":
        data = generate(load_facts(args.facts), args.faq)
        out = json.dumps(data, ensure_ascii=False, indent=2)
        if args.html:
            out = f'<script type="application/ld+json">\n{out}\n</script>'
        if args.out:
            Path(args.out).write_text(out + "\n", encoding="utf-8")
        print(out)
        return

    facts = load_facts(args.facts) if args.facts else {}
    items = []
    for s in args.sources:
        if s.startswith("http"):
            r = fetch(s)
            if not r.ok:
                print(f"[error] {s}: {r.status or r.error}")
                continue
            items.append((s, parse_html(r.text).jsonld))
        elif s.endswith(".json"):
            items.append((s, [Path(s).read_text(encoding="utf-8")]))
        else:
            items.append((s, parse_html(Path(s).read_text(encoding="utf-8")).jsonld))
    if args.crawl:
        print("note: crawl.json stores schema types only, so this checks which pages have which types.")
        c = load_json(args.crawl)
        for url, p in c.get("pages", {}).items():
            if p.get("status") == 200 and "schema_types" in p:
                print(f"{url}: {', '.join(p['schema_types']) or 'no JSON-LD'}")
    total = 0
    for where, blocks in items:
        objs, errs = parse_jsonld(blocks)
        print(f"\n{where}: {len(blocks)} JSON-LD block(s), types: {', '.join(sorted({t for o in objs for t in schema_types(o)})) or 'none'}")
        issues = [("error", f"{where}: {e}") for e in errs] + check_objects(objs, facts, where)
        if not blocks:
            issues.append(("warning", f"{where}: no JSON-LD on the page"))
        for lvl, msg in issues:
            print(f"  [{lvl}] {msg}")
        total += sum(1 for l, _ in issues if l == "error")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
