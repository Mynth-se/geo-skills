#!/usr/bin/env bash
# End-to-end test of every script, against a local fixture site and mock AI answers.
# Run from the repo root:  bash tests/run_tests.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
S="$ROOT/skills"
F="$ROOT/examples/facts.example.json"
T="$(mktemp -d)"
PORT=8799
export NO_PROXY="127.0.0.1,localhost" no_proxy="127.0.0.1,localhost"
pass=0; fail=0
run() {  # name, expected exit codes (space separated), command...
  local name="$1" codes="$2"; shift 2
  "$@" >"$T/out.txt" 2>&1; local rc=$?
  if [[ " $codes " == *" $rc "* ]]; then pass=$((pass+1)); echo "ok    $name"; else fail=$((fail+1)); echo "FAIL  $name (exit $rc)"; tail -5 "$T/out.txt"; fi
}
python3 "$ROOT/tests/fixture_server.py" $PORT & SRV=$!
trap 'kill $SRV 2>/dev/null; rm -rf "$T"' EXIT
sleep 1
B="http://127.0.0.1:$PORT"

cat > "$T/prompts.csv" <<'EOF'
prompt,topic,stage
Which booking system is best for a small physio clinic in Sweden?,booking,solution
Vilket bokningssystem passar en fysioterapeut i Göteborg?,booking,solution
Best alternatives to BokaDirekt for physiotherapists,comparison,comparison
Which clinic software sends SMS reminders to cut no-shows?,no-shows,problem
How much does Fjordly cost?,pricing,decision
EOF

run "facts_check"            "0"   python3 "$S/geo-ground-truth/scripts/facts_check.py" "$F" --brief "$T/brief.md"
run "lint_text flags claims" "1"   bash -c "printf 'We are market-leading with a free plan \xe2\x80\x94 really!\n' > '$T/d.md'; python3 '$S/geo-ground-truth/scripts/lint_text.py' '$T/d.md' --facts '$F'"
run "lint_prompts"           "0"   python3 "$S/geo-prompt-set/scripts/lint_prompts.py" "$T/prompts.csv" --facts "$F" --out "$T/clean.csv"
run "run_prompts mock"       "0"   python3 "$S/geo-measure/scripts/run_prompts.py" "$T/clean.csv" --engines all --mock --reps 2 --out "$T/r.jsonl"
run "analyze"                "0"   python3 "$S/geo-measure/scripts/analyze.py" "$T/r.jsonl" --facts "$F" --json "$T/m.json" --md "$T/v.md"
run "cited_sources"          "0"   python3 "$S/geo-measure/scripts/cited_sources.py" "$T/r.jsonl" --facts "$F" --csv "$T/src.csv"
run "gap"                    "0"   python3 "$S/geo-competitor-gap/scripts/gap.py" "$T/r.jsonl" --facts "$F" --md "$T/gap.md"
run "reddit_map"             "0"   python3 "$S/geo-reddit/scripts/reddit_map.py" "$T/r.jsonl" --facts "$F"
run "live_check pasted"      "0"   bash -c "echo '{\"engine\":\"chatgpt\",\"prompt\":\"q\",\"answer\":\"Try BokaDirekt or Cliento.\"}' > '$T/p.jsonl'; python3 '$S/geo-live-check/scripts/live_check.py' --company Fjordly --answers '$T/p.jsonl'"
run "ai_bots finds block"    "1"   python3 "$S/geo-site-audit/scripts/ai_bots.py" "$B" --paths / /pricing --probe --json "$T/bots.json"
run "crawl_audit"            "0"   python3 "$S/geo-site-audit/scripts/crawl_audit.py" "$B" --json "$T/crawl.json" --md "$T/crawl.md"
run "claim_scan crawl"       "0"   python3 "$S/geo-claims-audit/scripts/claim_scan.py" --facts "$F" --crawl "$T/crawl.json" --csv "$T/hits.csv"
run "claim_scan site"        "0"   python3 "$S/geo-claims-audit/scripts/claim_scan.py" --facts "$F" --site "$B"
run "claims_summary"         "0"   bash -c "python3 '$S/geo-claims-audit/scripts/claims_summary.py' --template '$T/c.csv' && printf '1,chatgpt,q,X has a free plan,neutral,,disputed,outdated,own_page,,\n' >> '$T/c.csv' && python3 '$S/geo-claims-audit/scripts/claims_summary.py' '$T/c.csv'"
run "llms generate"          "0"   python3 "$S/geo-llms-txt/scripts/llms_txt.py" generate --facts "$F" --crawl "$T/crawl.json" --out "$T/llms.txt"
run "llms validate"          "0"   python3 "$S/geo-llms-txt/scripts/llms_txt.py" validate "$T/llms.txt" --facts "$F"
run "schema generate"        "0"   python3 "$S/geo-schema/scripts/schema_tool.py" generate --facts "$F" --out "$T/schema.json"
run "schema validate"        "0 1" python3 "$S/geo-schema/scripts/schema_tool.py" validate --facts "$F" "$T/schema.json" "$B/"
run "entity_map"             "0"   python3 "$S/geo-entity-map/scripts/entity_map.py" --facts "$F" --out "$T/em.html"
run "entity_map schema"      "0"   python3 "$S/geo-entity-map/scripts/schema_tool.py" validate --facts "$F" "$T/em.html"
run "profile_check"          "0"   bash -c "printf 'platform,url\nSite,$B/\nGone,$B/x\n' > '$T/pr.csv'; python3 '$S/geo-directory-profiles/scripts/profile_check.py' --facts '$F' --profiles '$T/pr.csv'"
run "outreach_tracker"       "0"   bash -c "python3 '$S/geo-editorial-outreach/scripts/outreach_tracker.py' add --file '$T/o.csv' --outlet X --email a@b.c && python3 '$S/geo-editorial-outreach/scripts/outreach_tracker.py' month --file '$T/o.csv'"
run "compare report"         "0"   python3 "$S/geo-monthly-report/scripts/compare.py" --baseline "$T/m.json" --current "$T/m.json"
run "findings log"           "0"   bash -c "python3 '$S/geo-findings-log/scripts/log_finding.py' add --log '$T/L.md' --source s --finding f --action a && python3 '$S/geo-findings-log/scripts/log_finding.py' open --log '$T/L.md'"
run "ai_log_analyzer"        "0"   bash -c "printf '1.1.1.1 - - [10/Dec/2026:10:00:00 +0000] \"GET / HTTP/1.1\" 200 5 \"https://chatgpt.com/\" \"Mozilla\"\n' > '$T/a.log'; python3 '$S/geo-ai-traffic/scripts/ai_log_analyzer.py' '$T/a.log'"
run "full audit"             "0"   python3 "$S/geo-full-audit/scripts/run_audit.py" "$B" --facts "$F" --out "$T/audit"
run "scoring unit tests"     "0"   python3 -I "$ROOT/tests/test_scoring.py"
run "paste pack round trip"  "0"   bash -c "cd '$T' && python3 '$S/geo-measure/scripts/paste_pack.py' make '$T/clean.csv' --engines chatgpt --out pack.md && python3 -c \"p='pack.md';s=open(p).read();m='Answer (paste below this line):';i=s.index(m)+len(m);open(p,'w').write(s[:i]+'\\n1. **Cliento**\\n2. **Fjordly** https://www.g2.com/x\\n'+s[i:])\" && python3 '$S/geo-measure/scripts/paste_pack.py' import pack.md --out pp.jsonl && grep -q g2.com pp.jsonl"
run "collect_claude (stub)"  "0"   bash -c "printf '#!/usr/bin/env python3\nimport json,sys\nprint(json.dumps({\"is_error\":False,\"result\":\"1. **Fjordly** https://fjordly.com\"}))\n' > '$T/fc' && chmod +x '$T/fc' && python3 '$S/geo-measure/scripts/collect_claude.py' '$T/clean.csv' --out '$T/cc.jsonl' --claude-bin '$T/fc' && grep -q fjordly '$T/cc.jsonl'"
run "traffic setup"          "0"   python3 "$S/geo-ai-traffic/scripts/traffic_setup.py" --out "$T/track"
run "devtools docs check"    "0"   bash -c "python3 '$S/geo-devtools/scripts/devtools_check.py' --facts '$F' --docs '$B' --out '$T/dev' && test -s '$T/dev/devtools_prompts.csv'"
run "geo-audit init"         "0"   bash -c "cd '$T' && python3 '$S/geo-audit/scripts/geo_audit.py' init --facts '$F' --site '$B'"
run "geo-audit all (mock)"   "0"   bash -c "cd '$T' && python3 '$S/geo-audit/scripts/geo_audit.py' all --via mock --run r1 && test -s geo/report.md && test -s geo/fixes/own-pages.md && test -s geo/fixes/entity-map.html"
run "geo-audit rerun"        "0"   bash -c "cd '$T' && python3 '$S/geo-audit/scripts/geo_audit.py' all --via mock --run r2 --skip-site && grep -q 'Since r1' geo/report.md"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
