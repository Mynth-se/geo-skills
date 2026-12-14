#!/usr/bin/env python3
"""Unit tests for recommendation tiers, untracked names and accuracy checks.
python3 -I tests/test_scoring.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "shared"))
from geo_common import entity_pattern  # noqa: E402
from scoring import accuracy_checks, score_answer, tier_table, untracked_names  # noqa: E402

P = [(n, entity_pattern([n])) for n in ("Fjordly", "BokaDirekt", "Cliento", "Muntra", "Zoezi")]

LISTED = """Here are good booking systems for a small physio clinic:

1. **BokaDirekt** - large marketplace, patients find you there.
2. **Cliento** - simple online booking with SMS reminders.
3. **Fjordly** - built for physiotherapy, waitlist fills cancellations.
4. **Physiotec Pro** - exercise programs plus booking.

If you want one: I'd recommend Cliento for a solo clinic. Avoid Muntra unless you are a dental practice."""

PROSE = "Many clinics use tools like Fjordly or Zoezi, and some build their own forms."
NEG = "Some users report complaints about Fjordly support, so avoid it if you need phone help."


def test_tiers():
    s = score_answer(LISTED, P)
    assert s["BokaDirekt"][0] == "top_pick", s["BokaDirekt"]      # first in ranked list
    assert s["Cliento"][0] == "top_pick", s["Cliento"]            # explicit recommendation
    assert s["Fjordly"][0] == "listed", s["Fjordly"]
    assert s["Muntra"][0] == "negative", s["Muntra"]
    s = score_answer(PROSE, P)
    assert s["Fjordly"][0] == "mentioned" and s["Zoezi"][0] == "mentioned"
    assert score_answer(NEG, P)["Fjordly"][0] == "negative"


def test_untracked_and_nobody():
    res = [{"prompt": "q1", "answer": LISTED}, {"prompt": "q2", "answer": LISTED.replace("Cliento", "Cliento AB")},
           {"prompt": "q3", "answer": "It depends on your needs; ask colleagues and test a few systems."}]
    names = [n for n, c, p in untracked_names(res, P)]
    assert "Physiotec Pro" in names, names
    overall, per_engine, nobody = tier_table(res, P)
    assert nobody == ["q3"], nobody
    assert overall["Fjordly"]["listed"] == 2


def test_accuracy():
    facts = {"brand": {"name": "Fjordly", "domain": "fjordly.com"},
             "pricing": [{"plan": "Starter", "price": "490", "currency": "SEK", "period": "month"}],
             "outdated_facts": [{"pattern": r"\bfree plan\b", "wrong": "free plan", "correct": "14-day trial"}]}
    res = [{"engine": "chatgpt", "prompt": "q", "answer": "Fjordly costs 299 kr per month and has a free plan.",
            "citations": [{"url": "https://fjordly.co.uk/about"}, {"url": "https://fjordly.com/pricing"}]}]
    kinds = sorted(i["type"] for i in accuracy_checks(res, facts))
    assert kinds == ["confusion", "outdated", "price"], kinds
    res[0]["answer"] = "Fjordly costs 490 kr per month."
    res[0]["citations"] = []
    assert accuracy_checks(res, facts) == []


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok    {name}")
    print("scoring tests passed")
