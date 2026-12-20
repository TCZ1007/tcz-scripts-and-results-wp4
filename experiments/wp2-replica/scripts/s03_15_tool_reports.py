#!/usr/bin/env python
"""wp2-replica s03 (DECISIONS O8 check 5, O9; C6): ON va, validate the tool-side data check reports that were copied from
tool (logs/data/tool/check_data_tool_<scene>.json, written by s03_96_tool_trace.sh on tool). Each must be the report of
s03_30_check_replica.py <scene> --o8-host tool run on host forge: ok, items exactly R01 R02 R03 R04 R08 R09 all true, no
errors, no missing items, and its scripts_sha256 equal to this workspace's v2_common.script_hashes() (byte-identical
scripts/ on both hosts, O8 check 2).
  python scripts/s03_15_tool_reports.py          -> logs/data/s03_tool_reports_check.json; exit 0 iff both scenes pass
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import v2_common as V  # noqa: E402

TOOL_ITEMS = ("R01", "R02", "R03", "R04", "R08", "R09")       # DECISIONS S03-2 (tool part of R01-R09)
TOOL_HOST = "forge"


def check(scene, here_hashes):
    p = os.path.join(V.LOGS_DATA, "tool", "check_data_tool_%s.json" % scene)
    if not os.path.isfile(p):
        return {"path": os.path.relpath(p, V.WS), "ok": False, "failures": ["missing"]}
    r = V.read_json(p)
    items = r.get("items") or {}
    fails = [name for name, ok in (
        ("scene", r.get("scene") == scene), ("o8_host", r.get("o8_host") == "tool"), ("host", r.get("host") == TOOL_HOST),
        ("ok", r.get("ok") is True), ("items", sorted(items) == sorted(TOOL_ITEMS) and all(v is True for v in items.values())),
        ("errors", r.get("errors") == []), ("missing_items", r.get("missing_items") == []),
        ("scripts_sha256", r.get("scripts_sha256") == here_hashes)) if not ok]
    return {"path": os.path.relpath(p, V.WS), "sha256": V.sha256_file(p), "items": items, "host": r.get("host"),
            "start": r.get("start"), "ok": not fails, "failures": fails}


def main():
    hh = V.script_hashes()
    res = {s: check(s, hh) for s in V.SCENES}
    ok = all(r["ok"] for r in res.values())
    V.write_json(os.path.join(V.LOGS_DATA, "s03_tool_reports_check.json"),
                 {"rule": "O8 check 5 / O9 (tool part R01-R04, R08, R09)", "scenes": res, "ok": ok, "host": V.host(),
                  "created": V.now_iso()})
    print("tool reports: %s" % {s: (r["ok"], r["failures"]) for s, r in res.items()})
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
