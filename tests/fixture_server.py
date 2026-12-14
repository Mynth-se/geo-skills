#!/usr/bin/env python3
"""Tiny local website with known problems, used to test the crawler, bot and claim scripts.

python3 tests/fixture_server.py 8765
"""
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
BASE = f"http://127.0.0.1:{PORT}"

ORG = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization",'
       '"name":"Fjordly","url":"%s/","sameAs":["https://www.linkedin.com/company/example-fjordly"]}</script>' % BASE)
LONG = " ".join(["Fjordly is booking software built for physiotherapy clinics."] * 30)

PAGES = {
    "/": ("200", f'<html lang="en"><head><title>Fjordly booking</title><link rel="canonical" href="{BASE}/">{ORG}'
                 f'<meta name="description" content="Booking for clinics"></head><body><h1>Fjordly</h1><p>{LONG}</p>'
                 '<a href="/pricing">Pricing</a> <a href="/old-blog">Blog</a> <a href="/missing">Gone</a> <a href="/app">App</a></body></html>'),
    "/pricing": ("200", f'<html lang="en"><head><title>Pricing</title></head><body><h1>Pricing</h1><p>{LONG} '
                        'We are the market-leading booking tool, trusted by 200 clinics. Try our free plan.</p></body></html>'),
    "/blog": ("200", '<html><head><title>Blog</title><meta name="robots" content="noindex"></head><body><h1>Blog</h1>'
                     f'<p>{LONG}</p><script type="application/ld+json">{{"@type": "Article", broken</script></body></html>'),
    "/app": ("200", '<html><head><title>App</title></head><body><div id="root"></div>' + "<script src='/a.js'></script>" * 6 + '</body></html>'),
    "/orphan": ("200", f'<html lang="en"><head><title>Orphan</title></head><body><h1>Only in sitemap</h1><p>{LONG} Clinically proven results.</p></body></html>'),
}
REDIRECTS = {"/old-blog": "/blog-tmp", "/blog-tmp": "/blog"}
ROBOTS = f"""User-agent: *
Allow: /

User-agent: GPTBot
Disallow: /

User-agent: PerplexityBot
Disallow: /pricing

Sitemap: {BASE}/sitemap.xml
"""
SITEMAP = ('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in ["/", "/pricing", "/orphan", "/old-blog"]) + "</urlset>")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        ua = self.headers.get("User-Agent", "")
        if "ClaudeBot" in ua and path == "/":
            return self._send(403, "Forbidden")
        if path == "/robots.txt":
            return self._send(200, ROBOTS, "text/plain")
        if path == "/sitemap.xml":
            return self._send(200, SITEMAP, "application/xml")
        if path in REDIRECTS:
            self.send_response(301)
            self.send_header("Location", REDIRECTS[path])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path in PAGES:
            return self._send(200, PAGES[path][1])
        return self._send(404, "<html><body>Not found</body></html>")

    do_HEAD = do_GET


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
