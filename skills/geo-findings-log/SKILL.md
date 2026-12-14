---
name: geo-findings-log
description: Keep a running findings log for GEO work - one standalone line per finding in the format date | source | finding | what the facts say | action, written the moment it is found, rolled into numbered parts as it grows, searchable and ready to feed monthly reports. Use during any GEO, AI visibility or client work, after every new finding, check or decision.
---

# Findings log

Everything you find while working on a brand goes into the log immediately, as one line that someone else can understand months later without the conversation it came from. The log is the memory of the engagement and the raw material for every report. If it is not in the log, it did not happen.

## Format
```
date | source | finding | what the facts say | action and use
```
- **date**: when you saw it (with time if several things happen the same day).
- **source**: exactly where: engine and prompt, URL, platform, run id, email thread, person.
- **finding**: what you saw, with the number or the quote. Specific enough to verify.
- **what the facts say**: the relevant entry in facts.json (by ID) or "no statement in the facts".
- **action and use**: what happens next, who does it, and where it will be used (report section, email to the brand). Mark "done" when finished.

Good: `2026-12-03 09:40 | Gemini, prompt "best booking app for physio clinics", run 2026-12-03 | Says Fjordly "offers a free plan", cites fjordly.com/pricing-2023 | O2: free plan removed 2025, 14-day trial | Ask client to redirect /pricing-2023 to /pricing. Report: claims section`

Bad: `Gemini wrong about pricing, fix`

## Use
```bash
python3 scripts/log_finding.py add --log "Brand - Findings log.md" --source "..." --finding "..." --facts "O2" --action "..."
python3 scripts/log_finding.py search --log "Brand - Findings log.md" pricing
python3 scripts/log_finding.py open --log "Brand - Findings log.md"
```
The log rolls into "part 2", "part 3" when a file passes `--max-kb` (default 60 KB), so no file gets too large to edit safely.

## Rules
- Write the line right after the finding, before moving on.
- One finding per line. Several facts from one source are several lines if they need different actions.
- Correct mistakes with a new line that references the old one; do not silently edit history.
- Record decisions too ("Owner decided to leave Capterra categories as the platform set them"), with who decided.
- Never put passwords or personal data of customers in the log.
