#!/usr/bin/env bash
# Serial run queue (EXPERIMENT_PLAN §6; §13 item 7). One GPU job at a time; stops after the first run that fails.
#   start: 05_guard_now.sh queue_start (P08 env fingerprints of nerfstudio / nerfstudio_wp1 + WP1 witness) -> must be OK
#   per run (in RUNLIST order): 10_make_condition.py --run RUN (build, or EXISTS-OK if already built and passing its checks)
#                               -> 20_run_ns.sh RUN (own GPU locks, P-check preflight, collect post = all checks)
#                               -> stop the queue at the first non-zero exit (no skipping, plan §6)
#   end:   05_guard_now.sh queue_end (also after a stop) -> must be OK
# Status per run is appended to logs/train/queue_<TS>.tsv; the full log is logs/train/queue_<TS>.log.
# Backup: the remote host cannot run the local pull script, so after the queue (or while it runs, any time) the step session
#   runs  wp2-pose-jitter/scripts/sync_from_tool.sh  on the local machine (plan §6 "每个 run 后（或每个队列后）").
# Usage:  tmux new-session -d -s wp2q "bash /home/ryan/ws/vamr/wp2/scripts/60_queue.sh /home/ryan/ws/vamr/wp2/logs/train/RUNLIST_s05.txt"
#   RUNLIST: one run name per line (plan §6 naming); '#' comments and blank lines ignored; duplicates refused.
set -uo pipefail
LIST="${1:?usage: $0 RUNLIST}"
WS=/home/ryan/ws/vamr/wp2
cd "$WS" || exit 2
[[ -f "$LIST" ]] || { echo "no runlist $LIST" >&2; exit 2; }
TS=$(date +%Y%m%d_%H%M%S)
QLOG=$WS/logs/train/queue_${TS}.log
QTSV=$WS/logs/train/queue_${TS}.tsv
exec > >(tee "$QLOG") 2>&1
mapfile -t RUNS < <(sed -e 's/#.*//' -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' "$LIST" | grep -v '^$')   # inner blanks are kept -> name check fails
[[ ${#RUNS[@]} -gt 0 ]] || { echo "empty runlist"; exit 2; }
[[ $(printf '%s\n' "${RUNS[@]}" | sort | uniq -d | wc -l) -eq 0 ]] || { echo "duplicate run names in $LIST"; exit 2; }
echo "=== $(date -Is) queue start: ${#RUNS[@]} runs from $LIST (sha256 $(sha256sum "$LIST" | cut -d' ' -f1)): ${RUNS[*]}"
echo -e "run\tstart_iso\tend_iso\tmake_exit\trun_exit" > "$QTSV"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp2 || exit 2
export PYTHONDONTWRITEBYTECODE=1
# names are validated before anything runs
for R in "${RUNS[@]}"; do
  python -c "import sys; sys.path.insert(0,'scripts'); import wp2_noise as w; w.parse_run(sys.argv[1])" "$R" \
    || { echo "run name $R is not a planned name; queue not started"; exit 2; }
done
bash scripts/05_guard_now.sh queue_start || { echo "P08 guard failed at queue start; nothing run"; exit 3; }
qrc=0
for R in "${RUNS[@]}"; do
  t0=$(date -Is)
  echo "=== $t0 queue: $R"
  CUDA_VISIBLE_DEVICES="" python scripts/10_make_condition.py --run "$R" </dev/null; mrc=$?
  rrc=-1
  if [[ $mrc -eq 0 ]]; then
    bash scripts/20_run_ns.sh "$R" </dev/null; rrc=$?
  fi
  echo -e "$R\t$t0\t$(date -Is)\t$mrc\t$rrc" >> "$QTSV"
  echo "=== $(date -Is) queue: $R make_exit=$mrc run_exit=$rrc"
  if [[ $mrc -ne 0 || $rrc -ne 0 ]]; then
    echo "=== queue STOPPED after $R (plan §6: stop at the first failing run)"; qrc=1; break
  fi
done
bash scripts/05_guard_now.sh queue_end || { echo "P08 guard failed at queue end"; qrc=3; }
echo "=== $(date -Is) queue done exit=$qrc; now run wp2-pose-jitter/scripts/sync_from_tool.sh locally"
exit $qrc
