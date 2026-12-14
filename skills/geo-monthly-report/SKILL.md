---
name: geo-monthly-report
description: Write an honest monthly AI visibility report for a brand or client - mentions and citations against a locked baseline, per engine and competitor, what was done with before and after, what changed in the sources, and next month's plan, without crediting noise or comparing broken series. Use for monthly, quarterly or final GEO reports and client updates.
---

# Monthly report

A GEO report earns trust by being strict about what the numbers can and cannot show. Day-to-day variation in AI answers is large, engines and models change underneath, and most work takes weeks to show. The report leads with what changed in the sources the engines read, and only then with the numbers.

## Inputs
- Metrics for the baseline, the previous period and the current period (`metrics.json` from geo-measure, or Mynth MCP `get_overview`, `list_measurement_snapshots`, `compare_measurement_snapshots`, `get_metric_timeseries`; `generate_monthly_report` drafts one if the MCP is connected).
- Daily visibility values for the period (for the noise band).
- The findings log (geo-findings-log) and the actions done, with before and after evidence.
- Perception summary (geo-claims-audit), profile status (geo-directory-profiles), outreach status (geo-editorial-outreach).

## Steps
1. Numbers:
   ```bash
   python3 scripts/compare.py --baseline metrics_baseline.json --previous metrics_prev.json --current metrics_now.json \
     --daily daily.csv --actions actions.csv --series runs/*.json --md numbers.md
   ```
   It flags method changes (engines or prompt set changed), computes the noise band from the daily spread, labels changes inside it as unchanged, compares engines only with themselves, and refuses to call a trend before four comparable runs.
2. Write the report in this order:
   1. **Summary** in three to five sentences: what was done, what changed in the sources, what the numbers show, what is next.
   2. **What was done**: table with date, action, where, before, after, status. Profiles corrected (counted only when the public page shows it), articles delivered and whether they are published, outreach sent and outcomes, site fixes verified live.
   3. **What AI says now**: perception highlights, disputed claims by origin, recurring wrong claims and where they come from.
   4. **Visibility and citations**: baseline, previous, current, change, and the reading (up, down, within normal variation, not comparable).
   5. **Competitors**: visibility side by side.
   6. **Open items on the brand's side**: pages to change, drafts to publish, approvals pending. State them plainly, with dates sent.
   7. **Next month**: the plan with dates.
3. Lint the text: `python3 scripts/lint_text.py report.md --facts facts.json`.

## Rules
- The baseline never moves. If the method changed, show the old series' last value and the new series' first value side by side, and explain why they are not compared.
- Never credit the work for changes inside the noise band. A marginal rise is "marginal and within normal variation", not a result.
- Mentions and citations, not scores per engine. No internal tool names in client documents.
- Do not include proposals for extensions or new sales in the report itself; present those in the meeting.
- Every number in the report traces to a file or a log line.

## Output
`numbers.md` and the report in the client's format (document or slides).
