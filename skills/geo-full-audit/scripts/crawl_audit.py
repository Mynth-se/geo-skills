#!/usr/bin/env python3
"""Crawl a site the way an AI crawler sees it (no JavaScript) and list what blocks citation.

Per page: status and redirect chain, noindex and nosnippet, canonical, title,
meta description, H1, words of text in the raw HTML (pages that only render with
JavaScript show up as near empty), JSON-LD validity and types, dateModified,
lang, response time.

Site level: pages only reachable through the sitemap (no internal link points
to them), internal links that go through redirects, broken internal links,
redirect chains with more than one hop, sitemap URLs that are not 200 or are
noindex, duplicate titles, and whether /llms.txt exists.

The JSON output keeps each page's text, so geo-claims-audit can scan it for
outdated or banned claims without crawling again.

Usage
  python3 crawl_audit.py https://example.com [--max-pages 200] [--workers 4] [--json crawl.json] [--md crawl.md]
  python3 crawl_audit.py https://example.com --urls urls.txt   # audit a fixed list (e.g. pages AI cites)
"""
import argparse
import gzip
import json
import re
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from geo_common import fetch, md_table, parse_html, parse_jsonld, schema_types  # noqa: E402

SKIP_EXT = re.compile(r"\.(?:jpe?g|png|gif|webp|svg|ico|pdf|zip|mp4|mp3|webm|css|js|json|xml|txt|woff2?|ttf|eot|avif)(?:$|\?)", re.I)
APP_SHELL = re.compile(r'<div[^>]+id=["\'](?:root|app|__next|__nuxt|svelte)["\'][^>]*>\s*</div>', re.I)


def norm_url(url, base=None):
    if base:
        url = urllib.parse.urljoin(base, url)
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        return None
    path = parts.path or "/"
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc.lower(), path, parts.query, ""))


def same_site(url, host):
    h = urllib.parse.urlsplit(url).netloc.lower()
    return h == host or h == "www." + host or "www." + h == host


def sitemap_urls(base, robots_sitemaps, limit=5000):
    queue = list(robots_sitemaps) or [urllib.parse.urljoin(base, "/sitemap.xml")]
    seen, urls = set(), []
    while queue and len(urls) < limit:
        sm = queue.pop(0)
        if sm in seen:
            continue
        seen.add(sm)
        r = fetch(sm)
        if not r.ok:
            continue
        body = r.body
        if sm.endswith(".gz") or body[:2] == b"\x1f\x8b":
            try:
                body = gzip.decompress(body)
            except OSError:
                continue
        try:
            root = ET.fromstring(body)
        except ET.ParseError:
            continue
        ns = ""
        if root.tag.startswith("{"):
            ns = root.tag.split("}")[0] + "}"
        if root.tag.endswith("sitemapindex"):
            queue += [e.text.strip() for e in root.iter(ns + "loc") if e.text]
        else:
            urls += [e.text.strip() for e in root.iter(ns + "loc") if e.text]
    return urls[:limit], sorted(seen)


def audit_page(url):
    r = fetch(url)
    page = {"url": url, "final_url": r.final_url, "status": r.status, "error": r.error,
            "redirects": [[s, a, b] for s, a, b in r.chain], "time_s": round(r.elapsed, 2), "issues": [], "links": []}
    if r.error or r.status is None:
        page["issues"].append(("error", f"fetch failed: {r.error}"))
        return page
    if r.status >= 400:
        page["issues"].append(("error", f"HTTP {r.status}"))
        return page
    if len(r.chain) > 1:
        page["issues"].append(("warning", f"{len(r.chain)} redirect hops before the page"))
    ctype = r.headers.get("content-type", "")
    if "html" not in ctype:
        page["content_type"] = ctype
        return page
    html_text = r.text
    p = parse_html(html_text)
    xrt = r.headers.get("x-robots-tag", "").lower()
    mrob = p.meta.get("robots", "").lower()
    page.update({
        "title": p.title, "description": p.meta.get("description", ""), "canonical": p.canonical, "lang": p.lang,
        "h1": [h for t, h in p.headings if t == "h1"], "headings": [f"{t}: {h}" for t, h in p.headings][:40],
        "words": len(p.text.split()), "scripts": p.script_count, "text": p.text[:200000],
        "noindex": "noindex" in xrt or "noindex" in mrob or "none" in mrob.split(","),
        "nosnippet": "nosnippet" in xrt or "nosnippet" in mrob or "max-snippet:0" in mrob.replace(" ", ""),
    })
    objs, errs = parse_jsonld(p.jsonld)
    page["schema_types"] = sorted({t for o in objs for t in schema_types(o)})
    mods = [o.get("dateModified") or o.get("datePublished") for o in objs if o.get("dateModified") or o.get("datePublished")]
    page["date_modified"] = max(mods) if mods else (p.meta.get("article:modified_time") or p.meta.get("article:published_time") or "")
    for e in errs:
        page["issues"].append(("error", e))
    if page["noindex"]:
        page["issues"].append(("error", "noindex: search and AI indexes will drop this page"))
    if page["nosnippet"]:
        page["issues"].append(("error", "nosnippet or max-snippet:0: Google cannot quote this page in AI Overviews"))
    if not p.title:
        page["issues"].append(("warning", "missing <title>"))
    elif len(p.title) > 70:
        page["issues"].append(("info", f"title is {len(p.title)} characters"))
    if not page["description"]:
        page["issues"].append(("info", "missing meta description"))
    if len(page["h1"]) == 0:
        page["issues"].append(("warning", "no H1"))
    elif len(page["h1"]) > 1:
        page["issues"].append(("info", f"{len(page['h1'])} H1 headings"))
    if not p.lang:
        page["issues"].append(("info", "no lang attribute on <html>"))
    if page["words"] < 150 and (p.script_count >= 5 or APP_SHELL.search(html_text)):
        page["issues"].append(("error", f"only {page['words']} words in raw HTML: content likely needs JavaScript, AI crawlers mostly do not run it"))
    elif page["words"] < 120:
        page["issues"].append(("warning", f"thin page: {page['words']} words"))
    if p.canonical:
        canon = norm_url(p.canonical, r.final_url)
        if canon and canon.rstrip("/") != norm_url(r.final_url).rstrip("/"):
            page["issues"].append(("warning", f"canonical points elsewhere: {canon}"))
    else:
        page["issues"].append(("info", "no canonical link"))
    if r.elapsed > 3:
        page["issues"].append(("warning", f"slow response: {r.elapsed:.1f} s"))
    page["links"] = [h for h, _ in p.links]
    return page


def crawl(start, max_pages=200, workers=4, fixed=None, delay=0.0):
    start = norm_url(start if "//" in start else "https://" + start)
    host = urllib.parse.urlsplit(start).netloc.lower().removeprefix("www.")
    robots = fetch(urllib.parse.urljoin(start, "/robots.txt"))
    robots_sitemaps = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots.text) if robots.ok else []
    sm_urls, sm_files = sitemap_urls(start, robots_sitemaps)
    sm_urls = [u for u in (norm_url(x) for x in sm_urls) if u]
    llms = fetch(urllib.parse.urljoin(start, "/llms.txt"))

    pages, inlinks, link_targets = {}, defaultdict(set), set()
    lock = threading.Lock()
    queue = deque(fixed) if fixed else deque([start])
    enqueued = set(queue)
    sm_pending = deque(u for u in sm_urls if same_site(u, host)) if not fixed else deque()

    def worker(url):
        res = audit_page(url)
        if delay:
            time.sleep(delay)
        return url, res

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = set()
        while (queue or futures or sm_pending) and len(pages) < max_pages:
            if not queue and not futures:
                # internal links exhausted: now fetch sitemap URLs nobody links to
                while sm_pending and not queue:
                    u = sm_pending.popleft()
                    if u not in enqueued:
                        enqueued.add(u)
                        queue.append(u)
                if not queue:
                    break
            while queue and len(futures) < workers * 2 and len(pages) + len(futures) < max_pages:
                futures.add(pool.submit(worker, queue.popleft()))
            done = {f for f in futures if f.done()}
            if not done:
                time.sleep(0.05)
                continue
            for f in done:
                futures.discard(f)
                url, res = f.result()
                with lock:
                    pages[url] = res
                    for href in res.get("links", []):
                        tgt = norm_url(href, res.get("final_url") or url)
                        if not tgt or not same_site(tgt, host) or SKIP_EXT.search(tgt):
                            continue
                        inlinks[tgt].add(url)
                        link_targets.add(tgt)
                        if not fixed and tgt not in enqueued:
                            enqueued.add(tgt)
                            queue.append(tgt)
    truncated = len(pages) >= max_pages and bool(queue or sm_pending)
    return {"start": start, "host": host, "truncated": truncated, "max_pages": max_pages, "robots_status": robots.status, "robots_sitemaps": robots_sitemaps,
            "sitemap_files": sm_files, "sitemap_urls": sm_urls, "llms_txt": llms.status if llms.ok else None,
            "pages": pages, "inlinks": {k: sorted(v) for k, v in inlinks.items()}}


def site_findings(c):
    pages, inlinks = c["pages"], c["inlinks"]
    f = []
    final_of = {u: p.get("final_url") for u, p in pages.items()}
    redirecting = {u for u, p in pages.items() if p.get("redirects")}
    broken = {u for u, p in pages.items() if (p.get("status") or 0) >= 400 or p.get("error")}
    linked_redirects = sorted(u for u in redirecting if u in inlinks)
    if linked_redirects:
        f.append(("warning", f"{len(linked_redirects)} internal link target(s) redirect. Link to the final URL. e.g. "
                  + ", ".join(f"{u} -> {final_of[u]}" for u in linked_redirects[:5])))
    linked_broken = sorted(u for u in broken if u in inlinks)
    if linked_broken:
        f.append(("error", f"{len(linked_broken)} broken internal link target(s): " + ", ".join(
            f"{u} (from {inlinks[u][0]})" for u in linked_broken[:8])))
    finals_linked = {final_of.get(u) or u for u in inlinks}
    orphans = sorted(u for u in c["sitemap_urls"] if u in pages and u not in inlinks and u not in finals_linked
                     and u.rstrip("/") != c["start"].rstrip("/"))
    if c.get("truncated"):
        f.append(("info", f"crawl stopped at {c.get('max_pages')} pages before covering the whole site: orphan and link checks are incomplete, raise --max-pages"))
    elif orphans:
        f.append(("warning", f"{len(orphans)} page(s) only reachable through the sitemap (no internal links): "
                  + ", ".join(orphans[:10])))
    bad_sm = [u for u in c["sitemap_urls"] if u in pages and (pages[u].get("redirects") or (pages[u].get("status") or 0) != 200 or pages[u].get("noindex"))]
    if bad_sm:
        f.append(("warning", f"{len(bad_sm)} sitemap URL(s) redirect, fail or are noindex: " + ", ".join(bad_sm[:8])))
    if not c["sitemap_urls"]:
        f.append(("warning", "no sitemap found (robots.txt Sitemap line or /sitemap.xml)"))
    titles = defaultdict(list)
    for u, p in pages.items():
        if p.get("title"):
            titles[p["title"]].append(u)
    dups = {t: us for t, us in titles.items() if len(us) > 1}
    if dups:
        f.append(("info", f"{len(dups)} duplicate title(s), e.g. \"{next(iter(dups))}\""))
    js = [u for u, p in pages.items() if any("JavaScript" in m for _, m in p.get("issues", []))]
    if js:
        f.append(("error", f"{len(js)} page(s) look empty without JavaScript: " + ", ".join(js[:8])))
    if c.get("llms_txt") is None:
        f.append(("info", "no /llms.txt (optional, see geo-llms-txt)"))
    home = pages.get(c["start"]) or next(iter(pages.values()), {})
    if home and not any(t in ("Organization", "Corporation", "LocalBusiness", "OnlineStore", "ProfessionalService")
                        or t.endswith("Business") for t in home.get("schema_types", [])):
        f.append(("warning", "no Organization (or LocalBusiness) schema on the home page: see geo-schema"))
    return f


def to_md(c, findings):
    pages = c["pages"]
    ok = sum(1 for p in pages.values() if p.get("status") == 200)
    lines = [f"# Crawl audit: {c['host']}", "", f"{len(pages)} pages fetched, {ok} returned 200. "
             f"Sitemap URLs: {len(c['sitemap_urls'])}. robots.txt: HTTP {c['robots_status']}. llms.txt: {'yes' if c['llms_txt'] else 'no'}.", "",
             "## Site-level findings", ""]
    lines += [f"- [{lvl}] {msg}" for lvl, msg in findings] or ["- none"]
    rows = []
    order = {"error": 0, "warning": 1, "info": 2}
    for u, p in pages.items():
        for lvl, msg in p.get("issues", []):
            rows.append((order.get(lvl, 3), u, lvl, msg))
    rows.sort()
    lines += ["", "## Page issues", "", md_table([[u, lvl, msg] for _, u, lvl, msg in rows[:400]], ["URL", "Level", "Issue"])]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("site")
    ap.add_argument("--max-pages", type=int, default=200)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--delay", type=float, default=0.0, help="seconds to wait after each request per worker")
    ap.add_argument("--urls", help="file with URLs to audit instead of crawling")
    ap.add_argument("--json")
    ap.add_argument("--md")
    args = ap.parse_args()
    fixed = None
    if args.urls:
        fixed = [norm_url(l.strip()) for l in Path(args.urls).read_text(encoding="utf-8").splitlines() if l.strip()]
        fixed = [u for u in fixed if u]
    c = crawl(args.site, args.max_pages, args.workers, fixed, args.delay)
    findings = site_findings(c)
    c["site_findings"] = findings
    c["crawled_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    md = to_md(c, findings)
    if args.json:
        Path(args.json).write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(md, encoding="utf-8")
    print(md if len(md) < 20000 else md[:20000] + "\n... (truncated, see --md file)")


if __name__ == "__main__":
    main()
