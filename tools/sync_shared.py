#!/usr/bin/env python3
"""Copy shared helpers into each skill's scripts/ folder so every skill runs on its own.

Edit files in shared/ (or the owning skill), then run:  python3 tools/sync_shared.py
Entries are either a file in shared/ or "skill-name/scripts/file.py" from another skill.
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ["geo_common.py"]
SOURCES = ["geo_common.py", "cited_sources.py", "domains.json"]
MEASURE = SOURCES + ["scoring.py"]

MAP = {
    "geo-ground-truth": CORE + ["lint_text.py"],
    "geo-prompt-set": CORE,
    "geo-measure": MEASURE,
    "geo-live-check": CORE + ["scoring.py", "geo-measure/scripts/run_prompts.py", "geo-measure/scripts/analyze.py"],
    "geo-competitor-gap": SOURCES,
    "geo-claims-audit": CORE + ["geo-site-audit/scripts/crawl_audit.py"],
    "geo-site-audit": CORE,
    "geo-llms-txt": CORE + ["lint_text.py"],
    "geo-schema": CORE,
    "geo-entity-map": CORE + ["geo-schema/scripts/schema_tool.py"],
    "geo-directory-profiles": SOURCES,
    "geo-reviews": SOURCES,
    "geo-playbook": [],
    "geo-editorial-outreach": SOURCES + ["lint_text.py"],
    "geo-reddit": SOURCES + ["lint_text.py"],
    "geo-content": SOURCES + ["lint_text.py"],
    "geo-monthly-report": MEASURE + ["geo-measure/scripts/analyze.py", "lint_text.py"],
    "geo-findings-log": [],
    "geo-devtools": CORE,
    "geo-ai-traffic": CORE,
    "geo-audit": MEASURE + ["lint_text.py",
        "geo-prompt-set/scripts/lint_prompts.py",
        "geo-measure/scripts/run_prompts.py", "geo-measure/scripts/analyze.py",
        "geo-measure/scripts/collect_claude.py", "geo-measure/scripts/paste_pack.py",
        "geo-full-audit/scripts/run_audit.py", "geo-site-audit/scripts/ai_bots.py", "geo-site-audit/scripts/crawl_audit.py",
        "geo-claims-audit/scripts/claim_scan.py", "geo-schema/scripts/schema_tool.py", "geo-llms-txt/scripts/llms_txt.py",
        "geo-entity-map/scripts/entity_map.py", "geo-monthly-report/scripts/compare.py"],
    "geo-full-audit": CORE + [
        "geo-site-audit/scripts/ai_bots.py",
        "geo-site-audit/scripts/crawl_audit.py",
        "geo-claims-audit/scripts/claim_scan.py",
        "geo-schema/scripts/schema_tool.py",
        "geo-llms-txt/scripts/llms_txt.py",
        "lint_text.py",
    ],
}


def main():
    missing = 0
    for skill, files in MAP.items():
        dest = ROOT / "skills" / skill / "scripts"
        if not (ROOT / "skills" / skill).exists():
            print(f"skip {skill}: folder missing")
            continue
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            src = ROOT / "skills" / f if "/" in f else ROOT / "shared" / f
            if not src.exists():
                print(f"MISSING {src}")
                missing += 1
                continue
            shutil.copy2(src, dest / src.name)
    print("synced" if not missing else f"{missing} missing")
    sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
