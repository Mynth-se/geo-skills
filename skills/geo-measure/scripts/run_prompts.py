#!/usr/bin/env python3
"""Ask AI engines your prompt set and save every answer with its cited sources.

Fallback for when the Mynth (Bob) MCP server is not connected. It calls the
engines' own APIs with web search switched on, because that is what users get
in the apps: answers built from live sources, with citations.

Engines and the key each needs (set as environment variables):
  openai      OPENAI_API_KEY      Responses API with the web_search tool
  anthropic   ANTHROPIC_API_KEY   Messages API with the web_search tool
  gemini      GEMINI_API_KEY      generateContent with Google Search grounding
  perplexity  PERPLEXITY_API_KEY  Sonar chat completions

Models can be changed with --model engine=model or OPENAI_MODEL style env vars.
API answers are close to, but not the same as, the consumer apps. Treat the
numbers as a consistent yardstick over time, not as a copy of what one user sees.

Usage
  python3 run_prompts.py prompts.csv --engines openai,gemini --out results.jsonl [--reps 1] [--workers 4]
  python3 run_prompts.py prompts.csv --engines all --mock --out test.jsonl   # no keys, tests the pipeline
Rows already in --out are skipped, so an interrupted run can be resumed.
"""
import argparse
import csv
import hashlib
import json
import os
import random
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MODELS = {  # update when providers ship new models
    "openai": os.environ.get("OPENAI_MODEL", "gpt-4.1"),
    "anthropic": os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"),
    "gemini": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
    "perplexity": os.environ.get("PERPLEXITY_MODEL", "sonar"),
}
KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY", "gemini": "GEMINI_API_KEY",
        "perplexity": "PERPLEXITY_API_KEY"}


# ------------------------------------------------------------ requests

def build_request(engine, model, prompt, country=None):
    if engine == "openai":
        tool = {"type": "web_search"}
        if country:
            tool["user_location"] = {"type": "approximate", "country": country}
        return ("https://api.openai.com/v1/responses",
                {"Authorization": f"Bearer {os.environ.get(KEYS[engine], '')}"},
                {"model": model, "input": prompt, "tools": [tool]})
    if engine == "anthropic":
        tool = {"type": "web_search_20250305", "name": "web_search", "max_uses": 5}
        if country:
            tool["user_location"] = {"type": "approximate", "country": country}
        return ("https://api.anthropic.com/v1/messages",
                {"x-api-key": os.environ.get(KEYS[engine], ""), "anthropic-version": "2023-06-01"},
                {"model": model, "max_tokens": 2000, "messages": [{"role": "user", "content": prompt}], "tools": [tool]})
    if engine == "gemini":
        return (f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                {"x-goog-api-key": os.environ.get(KEYS[engine], "")},
                {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]})
    if engine == "perplexity":
        return ("https://api.perplexity.ai/chat/completions",
                {"Authorization": f"Bearer {os.environ.get(KEYS[engine], '')}"},
                {"model": model, "messages": [{"role": "user", "content": prompt}]})
    raise ValueError(engine)


# ------------------------------------------------------------ parsers

def _dedupe(cites):
    out, seen = [], set()
    for c in cites:
        u = (c.get("url") or "").strip()
        if u and u not in seen:
            seen.add(u)
            out.append({"url": u, "title": c.get("title", "")})
    return out


def parse_openai(data):
    text, cites = [], []
    for item in data.get("output", []):
        if item.get("type") == "message":
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    text.append(part.get("text", ""))
                    for a in part.get("annotations", []):
                        if a.get("type") == "url_citation":
                            cites.append({"url": a.get("url"), "title": a.get("title", "")})
        elif item.get("type") == "web_search_call":
            for s in (item.get("action") or {}).get("sources", []) or []:
                cites.append({"url": s.get("url"), "title": s.get("title", "")})
    return "\n".join(text), _dedupe(cites)


def parse_anthropic(data):
    text, cites = [], []
    for block in data.get("content", []):
        if block.get("type") == "text":
            text.append(block.get("text", ""))
            for c in block.get("citations") or []:
                cites.append({"url": c.get("url"), "title": c.get("title", "")})
        elif block.get("type") == "web_search_tool_result":
            content = block.get("content")
            if isinstance(content, list):
                for r in content:
                    if r.get("type") == "web_search_result":
                        cites.append({"url": r.get("url"), "title": r.get("title", "")})
    return "".join(text), _dedupe(cites)


def parse_gemini(data):
    cand = (data.get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []))
    cites = []
    for ch in (cand.get("groundingMetadata") or {}).get("groundingChunks", []) or []:
        web = ch.get("web") or {}
        # Gemini returns redirect links; the title is usually the source domain.
        cites.append({"url": web.get("uri"), "title": web.get("title", "")})
    return text, _dedupe(cites)


def parse_perplexity(data):
    msg = ((data.get("choices") or [{}])[0].get("message") or {})
    cites = [{"url": r.get("url"), "title": r.get("title", "")} for r in data.get("search_results", []) or []]
    cites += [{"url": u, "title": ""} for u in data.get("citations", []) or [] if isinstance(u, str)]
    return msg.get("content", ""), _dedupe(cites)


PARSERS = {"openai": parse_openai, "anthropic": parse_anthropic, "gemini": parse_gemini, "perplexity": parse_perplexity}


# ------------------------------------------------------------ mock

def mock_response(engine, prompt):
    rnd = random.Random(hashlib.md5((engine + prompt).encode()).hexdigest())
    brands = ["Fjordly", "BokaDirekt", "Cliento", "Muntra"]
    rnd.shuffle(brands)
    named = brands[: rnd.randint(1, 3)]
    body = f"For '{prompt}', clinics often look at " + ", ".join(named) + ". Each has strengths."
    urls = rnd.sample(["https://www.g2.com/categories/medical-practice-management", "https://www.reddit.com/r/physiotherapy/comments/abc/booking_systems/",
                       "https://fjordly.com/waitlist", "https://bokadirekt.se/for-foretag", "https://www.capterra.com/appointment-scheduling-software/",
                       "https://example-news.com/best-clinic-booking-tools-2026"], 3)
    if engine == "openai":
        return {"output": [{"type": "web_search_call", "action": {"sources": [{"url": urls[2]}]}},
                           {"type": "message", "content": [{"type": "output_text", "text": body, "annotations": [
                               {"type": "url_citation", "url": urls[0], "title": "src"}, {"type": "url_citation", "url": urls[1], "title": "src"}]}]}]}
    if engine == "anthropic":
        return {"content": [{"type": "web_search_tool_result", "content": [{"type": "web_search_result", "url": urls[2], "title": "t"}]},
                            {"type": "text", "text": body, "citations": [{"type": "web_search_result_location", "url": urls[0], "title": "t"}]}]}
    if engine == "gemini":
        return {"candidates": [{"content": {"parts": [{"text": body}]},
                                "groundingMetadata": {"groundingChunks": [{"web": {"uri": u, "title": u.split('/')[2]}} for u in urls]}}]}
    return {"choices": [{"message": {"content": body}}], "search_results": [{"url": u, "title": ""} for u in urls[:2]], "citations": [urls[2]]}


# ------------------------------------------------------------ run

def call(engine, model, prompt, country=None, mock=False, retries=4, timeout=120):
    if mock:
        return PARSERS[engine](mock_response(engine, prompt)), None
    url, headers, body = build_request(engine, model, prompt, country)
    data = json.dumps(body).encode()
    headers = {**headers, "Content-Type": "application/json"}
    delay = 2.0
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return PARSERS[engine](json.loads(resp.read())), None
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            if exc.code in (429, 500, 502, 503, 504, 529) and attempt < retries:
                time.sleep(delay + random.random())
                delay *= 2
                continue
            return ("", []), f"HTTP {exc.code}: {detail}"
        except Exception as exc:
            if attempt < retries:
                time.sleep(delay)
                delay *= 2
                continue
            return ("", []), f"{type(exc).__name__}: {exc}"


def read_prompts(path):
    p = Path(path)
    if p.suffix == ".csv":
        with open(p, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    else:
        rows = [{"prompt": l.strip()} for l in p.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    for r in rows:
        r["prompt"] = (r.get("prompt") or r.get("query") or "").strip()
        r["prompt_id"] = r.get("id") or r.get("prompt_id") or hashlib.sha1(r["prompt"].encode()).hexdigest()[:10]
    return [r for r in rows if r["prompt"]]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("prompts")
    ap.add_argument("--engines", default="all", help="comma list or 'all'")
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1, help="repeat each prompt N times (answers vary run to run)")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--country", help="two-letter country for location-aware search, e.g. SE")
    ap.add_argument("--model", action="append", default=[], help="engine=model override, repeatable")
    ap.add_argument("--run-id", default=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M"))
    ap.add_argument("--mock", action="store_true", help="fake answers, no API calls")
    args = ap.parse_args()

    engines = list(PARSERS) if args.engines == "all" else [e.strip() for e in args.engines.split(",")]
    models = dict(DEFAULT_MODELS)
    for m in args.model:
        k, _, v = m.partition("=")
        models[k] = v
    if not args.mock:
        missing = [e for e in engines if not os.environ.get(KEYS[e])]
        if missing:
            print("No API key for: " + ", ".join(missing) + ". Skipping them.", file=sys.stderr)
            engines = [e for e in engines if e not in missing]
        if not engines:
            raise SystemExit("No engines to run. Set API keys or use --mock.")

    prompts = read_prompts(args.prompts)
    done = set()
    out = Path(args.out)
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if not r.get("error"):
                    done.add((r["prompt_id"], r["engine"], r.get("rep", 0), r.get("run_id")))
            except (json.JSONDecodeError, KeyError):
                pass
    jobs = [(p, e, rep) for p in prompts for e in engines for rep in range(args.reps)
            if (p["prompt_id"], e, rep, args.run_id) not in done]
    print(f"{len(prompts)} prompts x {len(engines)} engines x {args.reps} reps: {len(jobs)} calls to make", file=sys.stderr)

    lock = threading.Lock()
    errors = 0

    def work(job):
        p, e, rep = job
        (answer, cites), err = call(e, models[e], p["prompt"], args.country, args.mock)
        row = {"run_id": args.run_id, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "prompt_id": p["prompt_id"], "prompt": p["prompt"], "topic": p.get("topic", ""), "stage": p.get("stage", ""),
               "market": p.get("market", ""), "engine": e, "model": models[e], "rep": rep,
               "answer": answer, "citations": cites, "error": err}
        with lock:
            with open(out, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return err

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for i, fut in enumerate(as_completed([pool.submit(work, j) for j in jobs]), 1):
            if fut.result():
                errors += 1
            if i % 25 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} done, {errors} errors", file=sys.stderr)
    print(f"Saved to {out}. Next: python3 analyze.py {out} --facts facts.json", file=sys.stderr)


if __name__ == "__main__":
    main()
