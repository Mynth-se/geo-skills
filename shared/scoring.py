"""Answer scoring for the Mynth GEO skills: recommendation tiers, untracked competitors,
answers where nobody wins, and accuracy checks (outdated claims, prices, name confusion).

Recommendation tiers per brand per answer (best tier wins):
  top_pick  named first in a ranked list, or with explicit recommending language
            ("best", "I'd recommend", "top pick", "go with", "bäst", "rekommenderar")
  listed    one of the options in a list or under its own heading
  mentioned named in running text only
  negative  only named in a warning or downside context ("avoid", "not recommended")
A mention is not a recommendation. Reporting the tiers separately is what shows
whether AI actually sends buyers to the brand.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict

from geo_common import compile_claim_rules, entity_names, entity_pattern, host_of, snippet

LIST_LINE = re.compile(r"^\s*(?:\d{1,2}[.)]|[-*•]|#{1,4}|\|)\s*(?:\*\*|__)?", re.M)
REC_CUE = re.compile(
    r"\b(best (?:overall|choice|option|fit|for)|top (?:pick|choice|recommendation)|(?:i|we)(?: would|'d)? recommend|"
    r"recommended|go with|my pick|first choice|ideal (?:for|choice)|stands? out|the winner|editor'?s choice|"
    r"bäst(?:a)? (?:val|för|alternativ)|rekommenderar|rekommenderas|toppval|passar bäst|förstahandsval)\b", re.I)
NEG_CUE = re.compile(
    r"\b(avoid|not recommended|wouldn'?t recommend|don'?t recommend|steer clear|complaints?|scam|outdated|"
    r"discontinued|shut down|undvik|rekommenderas inte|klagomål|bluff)\b", re.I)
TIER_ORDER = {"top_pick": 3, "listed": 2, "mentioned": 1, "negative": 0}

STOP = set("""The A An And Or But For With Without In On At To From Of By As Is Are Be It Its This That These Those
Here There What Which Who When Where Why How Best Top Pros Cons Price Pricing Features Overall Summary Note Option Options
Also Some Many Most More Less Each Both Either Other Others If Then Than Your You We They I Yes No Key Why Bottom Line
Sweden Swedish Gothenburg Stockholm Malmö Göteborg Uppsala Norway Denmark Finland Europe EU USA US UK Germany London
Google ChatGPT Gemini Copilot Perplexity Claude OpenAI Anthropic Microsoft Reddit YouTube LinkedIn Wikipedia AI SEO
Good Great Popular Consider Recommended Strong Simple Easy Cheap Affordable Free Paid Small Large Local Online Ideal Solid
Excellent Alternatives Alternative Choose Choosing Look Use Using Try Check Final Verdict Conclusion Quick Comparison Table
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September
October November December Q1 Q2 Q3 Q4 FAQ CEO CTO CMO API SaaS B2B B2C GDPR ISO
Det Den De En Ett Och Eller Men För Med Utan I På Till Från Av Som Är Vara Här Där Vad Vilken Vilka Bästa Fördelar
Nackdelar Pris Sammanfattning Om Så Även Bra Populära Populär Enkel Billig Gratis Tips Välj Tänk Kolla Alternativen
Många Några Vanligaste Vanliga Slutsats Jämförelse Sverige Svenska""".split())


def _line_at(text, pos):
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return text[start: end if end != -1 else len(text)], pos - start


def _sentence_at(text, pos):
    start = max(text.rfind(". ", 0, pos), text.rfind("\n", 0, pos)) + 1
    m = re.search(r"[.!?](?:\s|$)|\n", text[pos:])
    end = pos + (m.end() if m else len(text) - pos)
    return text[start:end]


def classify(text, pattern, list_rank=None):
    """Return (tier, evidence) for one brand in one answer, or (None, '') if not named."""
    if pattern is None:
        return None, ""
    matches = list(pattern.finditer(text))
    if not matches:
        return None, ""
    best, ev = "mentioned", ""
    neg_only = True
    for m in matches:
        line, col = _line_at(text, m.start())
        sent = _sentence_at(text, m.start())
        is_list = bool(LIST_LINE.match(line)) and col <= 60
        rec = bool(REC_CUE.search(sent))
        neg = bool(NEG_CUE.search(sent))
        if not neg:
            neg_only = False
        if rec and not neg:
            tier = "top_pick"
        elif is_list:
            tier = "listed"
        else:
            tier = "mentioned"
        if TIER_ORDER[tier] > TIER_ORDER[best] or not ev:
            best, ev = tier, snippet(text, m.start(), m.end(), 70)
    if list_rank == 1 and best == "listed":
        best = "top_pick"
    if neg_only:
        return "negative", snippet(text, matches[0].start(), matches[0].end(), 70)
    return best, ev


def list_order(text, patterns):
    """Rank of each brand among list items, in order of first appearance as a list item."""
    ranks, n = {}, 0
    for line in text.splitlines():
        if not LIST_LINE.match(line):
            continue
        head = line[:80]
        hit = [(m.start(), name) for name, rx in patterns if rx and (m := rx.search(head))]
        if hit:
            n += 1
            for _, name in sorted(hit)[:1]:
                ranks.setdefault(name, n)
    return ranks


def score_answer(text, patterns):
    """patterns: list of (name, regex). Returns {name: (tier, evidence)} for named brands."""
    ranks = list_order(text, patterns)
    out = {}
    for name, rx in patterns:
        tier, ev = classify(text, rx, ranks.get(name))
        if tier:
            out[name] = (tier, ev)
    return out


def candidate_names(text):
    cands = re.findall(r"(?<![\w@/.])([A-ZÅÄÖ][\w&+\-]*(?:\.(?:io|ai|com|se|co|app))?(?:\s+[A-ZÅÄÖ][\w&+\-]*){0,2})", text)
    out = set()
    for c in cands:
        c = c.strip(".-+&")
        if len(c) < 3 or c.split()[0] in STOP or c.isupper() and len(c) <= 4:
            continue
        out.add(c)
    return out


def untracked_names(results, tracked_patterns, min_answers=2):
    """Brand-like names that appear in list items of several answers but are not tracked."""
    counts, examples = Counter(), {}
    for r in results:
        text = r.get("answer") or ""
        seen = set()
        for line in text.splitlines():
            if not LIST_LINE.match(line):
                continue
            for c in candidate_names(line[:90]):
                if any(rx and rx.search(c) for _, rx in tracked_patterns):
                    continue
                key = c.lower()
                if key not in seen:
                    seen.add(key)
                    counts[key] += 1
                    examples.setdefault(key, (c, r.get("prompt", "")))
    return [(examples[k][0], n, examples[k][1]) for k, n in counts.most_common() if n >= min_answers]


def accuracy_checks(results, facts):
    """Wrong or risky statements in answers that name the brand: outdated or banned claims,
    prices that are not in facts.json, and citations that point to a different company with a similar name."""
    brand = facts.get("brand", {})
    brx = entity_pattern(entity_names(brand))
    rules = compile_claim_rules(facts)
    own = {d.lower() for d in [brand.get("domain", "")] + brand.get("other_domains", []) if d}
    token = re.sub(r"[^a-z0-9]", "", brand.get("name", "").lower())
    prices = {re.sub(r"[^\d]", "", str(p.get("price", ""))) for p in facts.get("pricing", []) if p.get("price") not in (None, "")}
    price_rx = re.compile(r"(?:(?:\$|€|£|USD|EUR|SEK|kr)\s?(\d[\d\s,.]*)|(\d[\d\s,.]*)\s?(?:kr|kronor|SEK|USD|EUR|€|\$|dollars?|euros?)(?:\b|\s|/))", re.I)
    issues = []
    for r in results:
        text = r.get("answer") or ""
        if not text or not brx or not brx.search(text):
            continue
        cites = [c.get("url", "") for c in r.get("citations", []) if c.get("url")]
        base = {"engine": r.get("engine", ""), "prompt": r.get("prompt", ""), "cited": cites[:8]}
        spans = [(mm.start(), mm.end()) for mm in brx.finditer(text)]
        for rule in rules:
            for m in rule["regex"].finditer(text):
                if m.group(0).lower() in (r.get("prompt") or "").lower():
                    continue  # the answer is echoing the question
                if rule["kind"] == "banned":
                    sent = _sentence_at(text, m.start())
                    if not brx.search(sent):
                        continue  # a general statement, not a claim about the brand
                elif not any(a - 300 <= m.start() <= b + 300 for a, b in spans):
                    continue
                issues.append({**base, "type": rule["kind"], "detail": f"{rule['rule']}: \"{m.group(0)}\"", "fix": rule["fix"],
                               "context": snippet(text, m.start(), m.end(), 80)})
        if prices:
            for m in brx.finditer(text):
                sent = _sentence_at(text, m.start())
                for pm in price_rx.finditer(sent):
                    num = re.sub(r"[^\d]", "", pm.group(1) or pm.group(2) or "")
                    if num and num not in prices and len(num) <= 7:
                        issues.append({**base, "type": "price", "detail": f"price \"{pm.group(0).strip()}\" is not a price in facts.json",
                                       "fix": "current prices: " + ", ".join(f"{p.get('plan', '')} {p.get('price')} {p.get('currency', '')}/{p.get('period', '')}" for p in facts.get("pricing", [])),
                                       "context": norm_space(sent)})
        if token and len(token) >= 4:
            for u in cites:
                h = host_of(u)
                if token in re.sub(r"[^a-z0-9]", "", h) and not any(h == d or h.endswith("." + d) for d in own):
                    issues.append({**base, "type": "confusion", "detail": f"cites {h}, which is not one of the brand's domains", "fix":
                                   "check whether this is another company with a similar name; if so, make the difference explicit (entity map, schema sameAs)",
                                   "context": u})
    return issues


def norm_space(s):
    return re.sub(r"\s+", " ", s or "").strip()


def tier_table(results, patterns):
    """Counts of tiers per brand, overall and per engine."""
    overall = defaultdict(Counter)
    per_engine = defaultdict(lambda: defaultdict(Counter))
    nobody = []
    for r in results:
        text = r.get("answer") or ""
        if r.get("error") or not text.strip():
            continue
        sc = score_answer(text, patterns)
        for name, (tier, _) in sc.items():
            overall[name][tier] += 1
            per_engine[r.get("engine", "")][name][tier] += 1
        if not sc and not any(LIST_LINE.match(l) and candidate_names(l[:90]) for l in text.splitlines()):
            nobody.append(r.get("prompt", ""))
    return overall, per_engine, nobody
