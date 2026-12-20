#!/usr/bin/env python3
"""s07: fill the checked tables into the two results-doc templates (local, stdlib only, read-only on run files).

    python3 scripts/s07_build_docs.py

Templates: refine-logs/orchestration/s07_results_{en,zh}.md.tmpl; every {{table:NAME}} becomes
"<!-- check:NAME -->" + the table that scripts/results_check.py computes from remote-mirror/outputs.
Writes refine-logs/orchestration/s07_results_en.md (copied to tool wp4v2/docs/results.md) and
refine-logs/EXPERIMENT_RESULTS.md (ZH). Prose is written by hand in the templates and checked by results_check.py.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import results_check as rc  # noqa: E402

ORCH = rc.RL / "orchestration"
OUT = {"en": (ORCH / "s07_results_en.md.tmpl", ORCH / "s07_results_en.md"),
       "zh": (ORCH / "s07_results_zh.md.tmpl", rc.RL / "EXPERIMENT_RESULTS.md")}


def main():
    TB = rc.Tables(rc.Truth())
    for lang, (src, dst) in OUT.items():
        t = src.read_text()
        used = re.findall(r"\{\{table:(\w+)\}\}", t)
        missing = sorted(set(TB.t) - set(used))
        dup = sorted({u for u in used if used.count(u) > 1})
        unknown = sorted(set(used) - set(TB.t))
        if missing or dup or unknown:
            print("%s: missing %s, duplicate %s, unknown %s" % (lang, missing, dup, unknown))
            return 1
        t = re.sub(r"\{\{table:(\w+)\}\}", lambda m: "<!-- check:%s -->\n%s" % (m.group(1), rc.md_table(TB.t[m.group(1)], lang)), t)
        if "{{" in t:
            print("%s: unreplaced placeholder" % lang)
            return 1
        res = rc.check_doc(TB, lang, t)                     # check before writing; RESULTS_CHECK.json comes from a separate run
        if res["failures"]:
            for x in res["failures"]:
                print("   ", x)
            print("%s: %d check failures, not written" % (lang, len(res["failures"])))
            return 1
        dst.write_text(t)
        print("wrote %s (%d tables)" % (dst, len(used)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
