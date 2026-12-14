#!/usr/bin/env python3
"""Set up AI referral tracking: GA4 channel group, PostHog query, a first-touch snippet and a
"how did you hear about us" question that includes AI assistants.

Writes ready-to-paste files into --out:
  ga4.md              custom channel group "AI assistants" with the exact regex, and where to put it
  ai-source.js        snippet: detects AI referrers and utm_source, sends an event to GA4 and/or
                      PostHog, keeps first touch for 90 days and fills hidden form fields at signup
  posthog.sql         HogQL insight: visits and signups from AI assistants per source and page
  hdyhau.md           "How did you hear about us?" options (English and Swedish) with a follow-up
                      that asks what they asked the AI, which is the best prompt research there is

Usage
  python3 traffic_setup.py --out tracking/ [--signup-event sign_up] [--form-field ai_source]
"""
import argparse
from pathlib import Path

SOURCES = [
    ("chatgpt.com", "ChatGPT"), ("chat.openai.com", "ChatGPT"), ("perplexity.ai", "Perplexity"), ("gemini.google.com", "Gemini"),
    ("copilot.microsoft.com", "Copilot"), ("edgeservices.bing.com", "Copilot"), ("claude.ai", "Claude"), ("chat.mistral.ai", "Mistral"),
    ("meta.ai", "Meta AI"), ("you.com", "You.com"), ("phind.com", "Phind"), ("chat.deepseek.com", "DeepSeek"), ("grok.com", "Grok"),
]


def regex():
    doms = sorted({d for d, _ in SOURCES})
    return "(" + "|".join(d.replace(".", r"\.") for d in doms) + ")"


def js(signup_event, field):
    pairs = ",\n    ".join(f'["{d}", "{n}"]' for d, n in SOURCES)
    return f"""<!-- AI referral tracking (Mynth GEO skills). Place after GA4 and/or PostHog load. -->
<script>
(function () {{
  var MAP = [
    {pairs}
  ];
  var KEY = "ai_first_touch", DAYS = 90;
  function match(host) {{
    host = (host || "").toLowerCase();
    for (var i = 0; i < MAP.length; i++) {{
      var d = MAP[i][0];
      if (host === d || host.slice(-(d.length + 1)) === "." + d) return MAP[i][1];
    }}
    return null;
  }}
  var params = new URLSearchParams(location.search);
  var utm = (params.get("utm_source") || "").toLowerCase();
  var ref = "";
  try {{ ref = document.referrer ? new URL(document.referrer).hostname : ""; }} catch (e) {{}}
  var source = match(ref) || (utm ? match(utm.replace(/^https?:\\/\\//, "").split("/")[0]) : null);
  if (source) {{
    var touch = {{ source: source, landing: location.pathname, ts: Date.now() }};
    try {{
      var old = JSON.parse(localStorage.getItem(KEY) || "null");
      if (!old || Date.now() - old.ts > DAYS * 864e5) localStorage.setItem(KEY, JSON.stringify(touch));
    }} catch (e) {{}}
    if (window.gtag) gtag("event", "ai_referral", {{ ai_source: source, landing_page: location.pathname }});
    if (window.posthog) {{ posthog.register_once({{ ai_first_source: source }}); posthog.capture("ai_referral", {{ ai_source: source }}); }}
  }}
  // Fill hidden fields named "{field}" in any form, so signups and leads carry the first AI touch.
  document.addEventListener("DOMContentLoaded", function () {{
    var t = null;
    try {{ t = JSON.parse(localStorage.getItem(KEY) || "null"); }} catch (e) {{}}
    if (!t) return;
    var fields = document.querySelectorAll('input[name="{field}"]');
    for (var i = 0; i < fields.length; i++) fields[i].value = t.source + " " + t.landing;
  }});
  // Call window.aiTrackSignup() after a successful signup to attribute it.
  window.aiTrackSignup = function () {{
    var t = null;
    try {{ t = JSON.parse(localStorage.getItem(KEY) || "null"); }} catch (e) {{}}
    if (!t) return;
    if (window.gtag) gtag("event", "{signup_event}", {{ ai_source: t.source }});
    if (window.posthog) posthog.capture("{signup_event}", {{ ai_source: t.source }});
  }};
}})();
</script>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="tracking")
    ap.add_argument("--signup-event", default="sign_up")
    ap.add_argument("--form-field", default="ai_source")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rx = regex()
    (out / "ga4.md").write_text(f"""# GA4: AI assistants as their own channel

1. Admin > Data display > Channel groups > Create new channel group (copy the default group).
2. Add new channel, name it **AI assistants**.
3. Condition: **Source** matches regex:

```
{rx}
```

4. Reorder so **AI assistants sits above Referral** (GA4 uses the first match), then save.
5. Reports > Acquisition > Traffic acquisition, switch the primary dimension to your new channel group.
6. For signups: mark your signup event as a key event and compare it by the AI assistants channel.
7. Many AI apps send no referrer, so this is a floor. Add the ai-source.js snippet and the
   "how did you hear about us" question to see the rest.
""", encoding="utf-8")
    (out / "ai-source.js").write_text(js(args.signup_event, args.form_field), encoding="utf-8")
    doms = ", ".join(f"'{d}'" for d, _ in SOURCES)
    (out / "posthog.sql").write_text(f"""-- PostHog > SQL insight. Visits from AI assistants per source and landing page, last 90 days.
SELECT
    properties.$referring_domain AS source,
    properties.$pathname AS landing_page,
    count() AS visits,
    count(DISTINCT person_id) AS people
FROM events
WHERE event = '$pageview'
  AND timestamp > now() - INTERVAL 90 DAY
  AND (replaceRegexpAll(properties.$referring_domain, '^www\\\\.', '') IN ({doms})
       OR properties.utm_source ILIKE '%chatgpt%' OR properties.utm_source ILIKE '%perplexity%')
GROUP BY source, landing_page
ORDER BY visits DESC
LIMIT 100;

-- Signups attributed to a first AI touch (needs ai-source.js and aiTrackSignup()):
SELECT properties.ai_source AS source, count() AS signups
FROM events
WHERE event = '{args.signup_event}' AND properties.ai_source IS NOT NULL AND timestamp > now() - INTERVAL 90 DAY
GROUP BY source ORDER BY signups DESC;
""", encoding="utf-8")
    (out / "hdyhau.md").write_text("""# "How did you hear about us?"

Put it on the signup or contact form, single choice, with an optional free-text follow-up.

## English
- Google search
- **ChatGPT**
- **Perplexity**
- **Google AI answer (AI Overview or AI Mode)**
- **Claude**
- **Gemini or Copilot**
- **Another AI assistant**
- Social media
- A friend or colleague
- Other

Follow-up if an AI option is picked: **"What did you ask?"** (free text). These answers are the most accurate buyer prompts you will ever get. Add them to the prompt set.

## Svenska
- Googlesökning
- **ChatGPT**
- **Perplexity**
- **Googles AI-svar (AI-översikt eller AI-läge)**
- **Claude**
- **Gemini eller Copilot**
- **En annan AI-assistent**
- Sociala medier
- Tips från vän eller kollega
- Annat

Följdfråga vid AI-svar: **"Vad frågade du?"** (fritext).
""", encoding="utf-8")
    print(f"Tracking files written to {out}/: ga4.md, ai-source.js, posthog.sql, hdyhau.md")


if __name__ == "__main__":
    main()
