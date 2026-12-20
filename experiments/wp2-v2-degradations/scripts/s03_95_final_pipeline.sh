#!/usr/bin/env bash
# s03 final pipeline (DECISIONS S03-7): regenerate every s03 product from scratch with the reviewed code, in order,
# stopping at the first failure. Run on tool only (clean scene data are generated once on tool, S02-17), in tmux.
#   bash scripts/s03_95_final_pipeline.sh
#   bash scripts/s03_95_final_pipeline.sh --resume-from <step tag>   after a fixed failure: no move-aside, steps before
#        <step tag> are skipped (their products are kept); each resume writes its own .status file
# Development products from before the code review are moved (rename, nothing deleted) to
# wp2v2/dev_pre_review_20261202/ (not synced, not used). Each step logs through run_cpu.sh into logs/data/.
# Writes logs/data/s03_final_pipeline_<ts>.status (one line per step with its exit code) and finally
# logs/data/.s03_final_done (content: OK or FAILED <step>).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WS="$(dirname "$HERE")"
cd "$WS" || exit 2
TS=$(date +%Y%m%d_%H%M%S)
ST="logs/data/s03_final_pipeline_${TS}.status"
rm -f logs/data/.s03_final_done
RESUME=""
if [ "${1:-}" = "--resume-from" ]; then RESUME=${2:?step tag}; fi
DEV="dev_pre_review_20261202"
if [ -n "$RESUME" ]; then
  echo "# s03 final pipeline $TS on $(hostname); RESUME from $RESUME (earlier steps skipped, products kept)" > "$ST"
else
mkdir -p "$DEV/data" "$DEV/logs_data"
for d in data/fr1_desk data/fr3_long_office_household; do
  if [ -e "$d" ]; then
    chmod u+w "$d" 2>/dev/null; find "$d" -maxdepth 2 -type d -exec chmod u+w {} + 2>/dev/null
    mv "$d" "$DEV/data/" || { echo "FAILED move $d" > logs/data/.s03_final_done; exit 2; }
  fi
done
# development logs (dry runs, trials, earlier checks) are kept but separated from the final logs
for f in logs/data/*; do
  case "$(basename "$f")" in s03_95_*|s03_final_pipeline_*) ;; *) mv "$f" "$DEV/logs_data/" ;; esac
done
echo "# s03 final pipeline $TS on $(hostname); dev products moved to $DEV" > "$ST"
fi

step() {   # step <tag> <script> [args]
  local tag=$1; shift
  if [ -n "$RESUME" ]; then
    if [ "$tag" = "$RESUME" ]; then RESUME=""; else echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag skipped (resume)" >> "$ST"; return 0; fi
  fi
  bash scripts/run_cpu.sh "$tag" "$@" > /dev/null 2>&1
  local rc=$?
  echo "$(date '+%Y-%m-%dT%H:%M:%S%z') $tag exit=$rc" >> "$ST"
  if [ $rc -ne 0 ]; then echo "FAILED $tag" > logs/data/.s03_final_done; exit 1; fi
}
step s03_00_offline_tests     scripts/tests/test_offline.py
step s03_01_tum_calib         scripts/s03_01_tum_calib.py
step s03_02_fr1_archive       scripts/s03_02_fr1_archive.py --copy-from-attempt1
for s in fr3 fr1; do step s03_10_prepare_$s scripts/s03_10_prepare_scene.py $s; done
for s in fr3 fr1; do step s03_20_norm_$s scripts/s03_20_norm.py $s; done
for s in fr3 fr1; do step s03_60_clean_$s scripts/s03_60_make_condition.py $s --clean; done
for s in fr3 fr1; do step s03_30_check_data_$s scripts/s03_30_check_data.py $s; done
for s in fr3 fr1; do step s03_50_levels_$s scripts/s03_50_levels.py $s; done
for s in fr3 fr1; do step s03_91_selftest_checks_$s scripts/s03_91_selftest_checks.py $s; done
for s in fr3 fr1; do step s03_90_negctl_$s scripts/s03_90_negctl.py $s; done
echo OK > logs/data/.s03_final_done
echo "$(date '+%Y-%m-%dT%H:%M:%S%z') ALL OK" >> "$ST"
