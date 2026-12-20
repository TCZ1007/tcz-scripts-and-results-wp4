#!/usr/bin/env bash
# wp2-replica s03 final pipeline ON va (rewritten for wp2-replica, s03 2026-12-05; EXPERIMENT_PLAN §9, §11 s03 row;
# DECISIONS O8, O9): tool prepared and checked the scenes (s03_10, s03_12, R01-R04/R08/R09 traced by s03_96_tool_trace.sh);
# the selected SOURCE files + tool's s01 extraction manifest were relayed (O9); tool's prepared manifest, trace files + run
# records and check reports (logs/data/tool/) were copied after tool's final run with these scripts (S03-6). Here: the sources are verified (s03_13), both scenes are prepared again with the same bytes and must equal tool's
# products (s03_14), then every remaining s03 product is built with the reviewed code, in order, stopping at the first
# failure; every Python step runs under the plan §9 line trace (s03_05_reuse_scan.py trace). Run in tmux:
#   bash scripts/s03_95_final_pipeline.sh                      (refuses if data/<scene> exists)
#   bash scripts/s03_95_final_pipeline.sh --resume-from <tag>  after a fixed failure: earlier steps skipped (products kept)
# Writes logs/data/s03_final_pipeline_<ts>.status (one line per step with its exit code) and logs/data/.s03_final_done.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WS="$(dirname "$HERE")"
cd "$WS" || exit 2
case "$WS" in /mnt/public/users/va/vamr/wp2replica) ;; *) echo "va only" >&2; exit 2 ;; esac
TS=$(date +%Y%m%d_%H%M%S)
ST="logs/data/s03_final_pipeline_${TS}.status"
mkdir -p logs/data
rm -f logs/data/.s03_final_done
# every tag in pipeline order (C6: a resume tag must be one of them; anything else is refused)
ALL_TAGS=(s03_05_scan s03_13_sources s03_15_tool_reports s03_10_prepare_room0 s03_10_prepare_office0 s03_14_manifest_va
  s03_14_compare s03_20_norm_room0 s03_20_norm_office0 s03_60_clean_room0 s03_60_clean_office0
  s03_30_check_va_room0 s03_30_check_va_office0 s03_50_levels_room0 s03_50_levels_office0 s03_91_selftest_checks_room0
  s03_91_selftest_checks_office0 s03_90_negctl_room0 s03_90_negctl_office0 s03_00_offline_tests s03_00_offline_tests_b
  s03_00_negctl_b s03_00_campaign_sim s03_05_conclude)
RESUME=""
case $# in
  0) ;;
  2) [ "$1" = "--resume-from" ] || { echo "usage: $0 [--resume-from <tag>]" >&2; exit 2; }
     RESUME=$2
     printf '%s\n' "${ALL_TAGS[@]}" | grep -qxF -- "$RESUME" || { echo "unknown tag $RESUME" >&2; exit 2; } ;;
  *) echo "usage: $0 [--resume-from <tag>]" >&2; exit 2 ;;
esac
if [ -z "$RESUME" ]; then
  for s in room0 office0; do
    [ -e "data/$s" ] && { echo "data/$s exists (use --resume-from)"; exit 2; }
    [ -f "data/raw/Replica/$s/traj.txt" ] || { echo "sources of $s not relayed"; exit 2; }
  done
fi
echo "# s03 final pipeline $TS on $(hostname)${RESUME:+; RESUME from $RESUME}" > "$ST"
TAGS=()
step() {   # step <tag> <script> [args]   (traced)
  local tag=$1; shift
  TAGS+=("$tag")
  if [ -n "$RESUME" ]; then
    if [ "$tag" = "$RESUME" ]; then RESUME=""; else echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag skipped (resume)" >> "$ST"; return 0; fi
  fi
  bash scripts/run_cpu.sh "$tag" scripts/s03_05_reuse_scan.py trace --tag "$tag" -- "$@" > /dev/null 2>&1
  local rc=$?
  echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag exit=$rc" >> "$ST"
  if [ $rc -ne 0 ]; then echo "FAILED $tag" > logs/data/.s03_final_done; exit 1; fi
}
plain() {  # plain <tag> <script> [args]  (not traced: the scanner itself)
  local tag=$1; shift
  if [ -n "$RESUME" ] && [ "$tag" != "$RESUME" ]; then echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag skipped (resume)" >> "$ST"; return 0; fi
  [ "$tag" = "$RESUME" ] && RESUME=""
  bash scripts/run_cpu.sh "$tag" "$@" > /dev/null 2>&1
  local rc=$?
  echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag exit=$rc" >> "$ST"
  if [ $rc -ne 0 ]; then echo "FAILED $tag" > logs/data/.s03_final_done; exit 1; fi
}
plain s03_05_scan scripts/s03_05_reuse_scan.py scan
step s03_13_sources scripts/s03_13_verify_sources.py
step s03_15_tool_reports scripts/s03_15_tool_reports.py
for s in room0 office0; do step s03_10_prepare_$s scripts/s03_10_prepare_replica.py $s; done
plain s03_14_manifest_va scripts/s03_14_prepared_manifest.py write
plain s03_14_compare scripts/s03_14_prepared_manifest.py compare logs/data/s03_prepared_manifest_forge.json \
  "logs/data/s03_prepared_manifest_$(hostname).json"
for s in room0 office0; do step s03_20_norm_$s scripts/s03_20_norm.py $s; done
for s in room0 office0; do step s03_60_clean_$s scripts/s03_60_make_condition.py $s --clean; done
for s in room0 office0; do step s03_30_check_va_$s scripts/s03_30_check_replica.py $s --o8-host va; done
for s in room0 office0; do step s03_50_levels_$s scripts/s03_50_levels.py $s; done
for s in room0 office0; do step s03_91_selftest_checks_$s scripts/s03_91_selftest_checks.py $s; done
for s in room0 office0; do step s03_90_negctl_$s scripts/s03_90_negctl.py $s; done
step s03_00_offline_tests scripts/tests/test_offline.py          # after levels: t26 builds the frozen run list (C9a)
step s03_00_offline_tests_b scripts/tests/test_offline_b.py
step s03_00_negctl_b scripts/tests/negctl_b.py
step s03_00_campaign_sim scripts/s04_71_campaign.py simulate
REQ=$(IFS=,; echo "${TAGS[*]},tool_check_room0,tool_check_office0")
plain s03_05_conclude scripts/s03_05_reuse_scan.py conclude --require-tags "$REQ"
[ -z "$RESUME" ] || { echo "resume tag $RESUME never reached" >&2; echo "FAILED resume" > logs/data/.s03_final_done; exit 1; }
[ "$(IFS=,; echo "${TAGS[*]}")" = "$(IFS=,; echo "${ALL_TAGS[*]}" | sed 's/^s03_05_scan,//; s/,s03_14_manifest_va,s03_14_compare//; s/,s03_05_conclude$//')" ] \
  || { echo "traced tags differ from ALL_TAGS" >&2; echo "FAILED tags" > logs/data/.s03_final_done; exit 1; }
echo OK > logs/data/.s03_final_done
echo "$(date '+%Y-%m-%dT%H:%M:%S%z') ALL OK" >> "$ST"
