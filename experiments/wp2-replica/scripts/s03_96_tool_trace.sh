#!/usr/bin/env bash
# wp2-replica s03 (O8; plan §9 step 2): ON tool, re-run the tool-side data checks (R01 R02 R03 R04 R08 R09) under the plan §9
# line trace, so the reuse candidates' lines executed there are recorded too. Copied afterwards to va (same paths):
#   logs/env/s03_trace/tool_check_<scene>_<pid>.{txt,run.json}  (trace + run record with exit code and scripts digest; paths
#   are matched relative to scripts/, which is byte-identical on both hosts, S03-3)
#   logs/data/tool/check_data_tool_<scene>.json                 (copy of data/<scene>/check_data_tool.json; s03_15 on va)
# Exit 0 iff both traced checks exited 0 and both reports say ok (C6).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS" || exit 2
case "$WS" in /home/ryan/ws/vamr/wp2replica) ;; *) echo "tool only" >&2; exit 2 ;; esac
bash scripts/run_cpu.sh s03_05_scan_tool scripts/s03_05_reuse_scan.py scan > /dev/null 2>&1 || { echo "scan failed"; exit 1; }
rc=0
mkdir -p logs/data/tool
for s in room0 office0; do
  bash scripts/run_cpu.sh tool_check_$s scripts/s03_05_reuse_scan.py trace --tag tool_check_$s -- \
    scripts/s03_30_check_replica.py $s --o8-host tool > /dev/null 2>&1 || rc=1
  if [ -f "data/$s/check_data_tool.json" ]; then
    cp -f "data/$s/check_data_tool.json" "logs/data/tool/check_data_tool_$s.json"
    python3 -c "import json,sys; r=json.load(open('data/$s/check_data_tool.json')); print('$s', r['ok'], r['items']); sys.exit(0 if r['ok'] is True else 1)" || rc=1
  else
    echo "$s: no check_data_tool.json"; rc=1
  fi
done
ls logs/env/s03_trace/
exit $rc
