"""Shared helpers for the Mynth GEO skills. Standard library only (Python 3.9+).

Every script in a skill imports this file from its own folder, so each skill
works on its own when it is installed alone.
"""
from __future__ import annotations

import csv
import gzip
import html
import json
import os
import re
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zlib
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
USER_AGENT = "Mozilla/5.0 (compatible; MynthGEOAudit/1.0; +https://mynth.se)"

# ---------------------------------------------------------------- files


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_facts(path):
    """Load a facts.json (see geo-ground-truth). Returns a dict with defaults filled."""
    if not path:
        return {}
    data = load_json(path)
    data.setdefault("brand", {})
    data.setdefault("competitors", [])
    data.setdefault("banned_claims", [])
    data.setdefault("outdated_facts", [])
    return data


def load_results(path):
    """Read answers from .jsonl (one answer per line), .json (list) or .csv."""
    p = Path(path)
    rows = []
    if p.suffix == ".jsonl":
        with open(p, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    print(f"warning: {p}:{n} skipped ({exc})", file=sys.stderr)
    elif p.suffix == ".json":
        data = load_json(p)
        rows = data if isinstance(data, list) else data.get("results", [])
    elif p.suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                cites = r.get("citations") or ""
                r["citations"] = [{"url": u.strip()} for u in re.split(r"[\s|;,]+", cites) if u.strip()]
                rows.append(r)
    else:
        raise SystemExit(f"Unsupported results format: {p.suffix} (use .jsonl, .json or .csv)")
    for r in rows:
        r.setdefault("answer", "")
        r["answer"] = r["answer"] or ""
        cites = r.get("citations") or []
        cites = [dict(c) if isinstance(c, dict) else {"url": str(c)} for c in cites]
        for c in cites:
            # Gemini grounding returns redirect links; the title carries the real domain.
            url, title = c.get("url") or "", (c.get("title") or "").strip().lower()
            if "vertexaisearch.cloud.google.com" in url and re.fullmatch(r"[a-z0-9.\-]+\.[a-z]{2,}", title):
                c["redirect"] = url
                c["url"] = "https://" + title + "/"
        r["citations"] = cites
        r.setdefault("engine", "unknown")
    return rows


def write_csv(path, rows, fields=None):
    rows = list(rows)
    if fields is None:
        fields = []
        for r in rows:
            for k in r:
                if k not in fields:
                    fields.append(k)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("; ".join(map(str, v)) if isinstance(v, (list, tuple)) else v) for k, v in r.items()})


# ---------------------------------------------------------------- text


def norm(text):
    text = unicodedata.normalize("NFKC", text or "")
    return re.sub(r"\s+", " ", text).strip()


def fold(text):
    """Lowercase and strip accents for loose comparisons (keeps å, ä, ö distinct enough)."""
    return norm(text).casefold()


def entity_pattern(names):
    """Regex that matches any of the names as whole words, case-insensitive."""
    alts = sorted({n.strip() for n in names if n and n.strip()}, key=len, reverse=True)
    if not alts:
        return None
    body = "|".join(re.escape(a).replace(r"\ ", r"[\s\-]?") for a in alts)
    return re.compile(rf"(?<![\w])(?:{body})(?![\w])", re.IGNORECASE)


def entity_names(entity):
    names = [entity.get("name", "")] + list(entity.get("aliases", []))
    dom = entity.get("domain")
    if dom:
        names.append(dom)
    return [n for n in names if n]


def first_position(pattern, text):
    if pattern is None:
        return None
    m = pattern.search(text or "")
    return m.start() if m else None


def snippet(text, start, end, width=90):
    a = max(0, start - width)
    b = min(len(text), end + width)
    return ("..." if a else "") + norm(text[a:b]) + ("..." if b < len(text) else "")


# ---------------------------------------------------------------- domains

_TWO_LEVEL = {
    "co.uk", "org.uk", "ac.uk", "gov.uk", "com.au", "net.au", "org.au", "co.nz", "co.jp",
    "com.br", "com.mx", "co.za", "com.sg", "com.tr", "co.in", "co.kr", "com.cn", "com.hk",
}


def host_of(url):
    try:
        host = urllib.parse.urlsplit(url if "//" in url else "//" + url).hostname or ""
    except ValueError:
        return ""
    return host.lower().lstrip(".").removeprefix("www.")


def registrable(url_or_host):
    host = host_of(url_or_host) if ("/" in url_or_host or ":" in url_or_host) else url_or_host.lower().removeprefix("www.")
    parts = host.split(".")
    if len(parts) >= 3 and ".".join(parts[-2:]) in _TWO_LEVEL:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def load_domains():
    path = HERE / "domains.json"
    if path.exists():
        return load_json(path)
    return {}


def classify_url(url, own_domains=(), competitor_domains=None, domains=None):
    """Return one of: own, competitor, review, directory, ugc, reference, editorial, listicle, other."""
    domains = domains if domains is not None else load_domains()
    competitor_domains = competitor_domains or {}
    host = host_of(url)
    reg = registrable(host)
    full = (host + urllib.parse.urlsplit(url).path).lower() if "//" in url else host

    def hit(d):
        return host == d or host.endswith("." + d) or reg == d or (("/" in d) and full.startswith(d))

    if any(hit(d.lower()) for d in own_domains if d):
        return "own"
    for d in competitor_domains:
        if hit(d.lower()):
            return "competitor"
    for cls in ("review", "directory", "ugc", "reference"):
        if any(hit(d) for d in domains.get(cls, [])):
            return cls
    path = urllib.parse.urlsplit(url).path.lower() if "//" in url else ""
    if any(h in path for h in domains.get("listicle_hints", [])):
        return "listicle"
    if any(h in host for h in domains.get("editorial_hints", [])):
        return "editorial"
    return "other"


# ---------------------------------------------------------------- fetching


class FetchResult:
    def __init__(self, url, final_url, status, headers, body, chain, error=None, elapsed=0.0):
        self.url = url
        self.final_url = final_url
        self.status = status
        self.headers = headers or {}
        self.body = body or b""
        self.chain = chain or []
        self.error = error
        self.elapsed = elapsed

    @property
    def text(self):
        ctype = self.headers.get("content-type", "")
        m = re.search(r"charset=([\w\-]+)", ctype, re.I)
        enc = m.group(1) if m else "utf-8"
        try:
            return self.body.decode(enc, errors="replace")
        except LookupError:
            return self.body.decode("utf-8", errors="replace")

    @property
    def ok(self):
        return self.error is None and self.status is not None and 200 <= self.status < 300


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _ssl_context():
    ctx = ssl.create_default_context()
    bundle = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    if bundle and os.path.exists(bundle):
        ctx.load_verify_locations(bundle)
    return ctx


def fetch(url, timeout=20, max_redirects=8, user_agent=USER_AGENT, method="GET", max_bytes=5_000_000):
    """Fetch a URL and follow redirects by hand so the full chain is recorded."""
    opener = urllib.request.build_opener(_NoRedirect(), urllib.request.HTTPSHandler(context=_ssl_context()))
    chain = []
    current = url
    start = time.time()
    for _ in range(max_redirects + 1):
        req = urllib.request.Request(current, method=method, headers={
            "User-Agent": user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en,sv;q=0.8",
        })
        try:
            resp = opener.open(req, timeout=timeout)
            status, headers, raw = resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read(max_bytes)
        except urllib.error.HTTPError as exc:
            status, headers = exc.code, {k.lower(): v for k, v in (exc.headers or {}).items()}
            try:
                raw = exc.read(max_bytes)
            except Exception:
                raw = b""
        except Exception as exc:  # DNS, TLS, timeout, refused
            return FetchResult(url, current, None, {}, b"", chain, error=f"{type(exc).__name__}: {exc}", elapsed=time.time() - start)
        enc = headers.get("content-encoding", "")
        try:
            if "gzip" in enc:
                raw = gzip.decompress(raw)
            elif "deflate" in enc:
                raw = zlib.decompress(raw)
        except Exception:
            pass
        if status in (301, 302, 303, 307, 308) and headers.get("location"):
            nxt = urllib.parse.urljoin(current, headers["location"])
            chain.append((status, current, nxt))
            current = nxt
            if method == "HEAD" and status == 303:
                method = "GET"
            continue
        return FetchResult(url, current, status, headers, raw, chain, elapsed=time.time() - start)
    return FetchResult(url, current, None, {}, b"", chain, error="too many redirects", elapsed=time.time() - start)


# ---------------------------------------------------------------- HTML


class PageParser(HTMLParser):
    """Collects what an AI crawler sees without running JavaScript."""

    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta = {}
        self.links = []
        self.canonical = None
        self.hreflang = []
        self.lang = None
        self.headings = []
        self.jsonld = []
        self.text_parts = []
        self.script_count = 0
        self._stack = []
        self._in_title = False
        self._in_jsonld = False
        self._jsonld_buf = []
        self._heading = None
        self._heading_buf = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html" and a.get("lang"):
            self.lang = a["lang"]
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            if key:
                self.meta[key] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower()
            if "canonical" in rel.split():
                self.canonical = a.get("href")
            if "alternate" in rel.split() and a.get("hreflang"):
                self.hreflang.append((a.get("hreflang"), a.get("href")))
        elif tag == "a" and a.get("href"):
            self.links.append((a["href"], a.get("rel", "")))
        elif tag == "script":
            self.script_count += 1
            if "ld+json" in a.get("type", "").lower():
                self._in_jsonld = True
                self._jsonld_buf = []
        elif tag in ("h1", "h2", "h3"):
            self._heading = tag
            self._heading_buf = []
        if tag in self.SKIP:
            self._stack.append(tag)

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_jsonld:
            self._in_jsonld = False
            self.jsonld.append("".join(self._jsonld_buf))
        if tag == self._heading:
            self.headings.append((tag, norm("".join(self._heading_buf))))
            self._heading = None
        if self._stack and self._stack[-1] == tag:
            self._stack.pop()

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_jsonld:
            self._jsonld_buf.append(data)
            return
        if self._heading:
            self._heading_buf.append(data)
        if not self._stack:
            self.text_parts.append(data)

    @property
    def text(self):
        return norm(" ".join(self.text_parts))


def parse_html(body):
    p = PageParser()
    try:
        p.feed(body if isinstance(body, str) else body.decode("utf-8", errors="replace"))
        p.close()
    except Exception:
        pass
    p.title = norm(html.unescape(p.title))
    return p


def parse_jsonld(blocks):
    """Return (objects, errors). Flattens @graph and lists."""
    objs, errors = [], []
    for raw in blocks:
        raw = raw.strip()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            errors.append(f"invalid JSON-LD: {exc.msg} at line {exc.lineno}")
            continue
        stack = data if isinstance(data, list) else [data]
        for item in stack:
            if isinstance(item, dict) and "@graph" in item:
                objs.extend(x for x in item["@graph"] if isinstance(x, dict))
            elif isinstance(item, dict):
                objs.append(item)
    return objs, errors


def schema_types(obj):
    t = obj.get("@type", [])
    return [t] if isinstance(t, str) else list(t)


# ---------------------------------------------------------------- claims


def compile_claim_rules(facts):
    """Turn banned_claims and outdated_facts from facts.json into regex rules."""
    rules = []
    for c in facts.get("banned_claims", []):
        for pat in c.get("patterns", []):
            try:
                rules.append({"kind": "banned", "id": c.get("id", ""), "rule": c.get("rule", ""),
                              "fix": c.get("instead", ""), "regex": re.compile(pat, re.IGNORECASE)})
            except re.error as exc:
                print(f"warning: bad pattern {pat!r}: {exc}", file=sys.stderr)
    for o in facts.get("outdated_facts", []):
        pat = o.get("pattern")
        if not pat:
            continue
        try:
            rules.append({"kind": "outdated", "id": o.get("id", ""), "rule": f"Outdated: {o.get('wrong', pat)}",
                          "fix": o.get("correct", ""), "regex": re.compile(pat, re.IGNORECASE)})
        except re.error as exc:
            print(f"warning: bad pattern {pat!r}: {exc}", file=sys.stderr)
    return rules


def scan_text(text, rules):
    hits = []
    for r in rules:
        for m in r["regex"].finditer(text):
            hits.append({"kind": r["kind"], "id": r["id"], "rule": r["rule"], "fix": r["fix"],
                         "match": m.group(0), "context": snippet(text, m.start(), m.end())})
    return hits


def md_table(rows, headers):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "/").replace("\n", " ") for x in r) + " |")
    return "\n".join(out)
