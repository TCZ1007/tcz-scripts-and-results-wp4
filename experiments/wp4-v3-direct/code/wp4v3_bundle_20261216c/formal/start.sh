#!/bin/bash
# WP4 round 1 on tool (one GPU) with one command.  Run it inside tmux:
#     UNTIL=controls bash start.sh   1. checks  2. 200-step trial run  3. stage A + clean part of B0, controls -> stop
#     UNTIL=v1 bash start.sh         ... then 4. rest of B0, C1, C2  5. report v1 (k0) -> stop
#     bash start.sh  (= UNTIL=v2)    ... then 6. B1, D  7. report v2 (k0 + k1)
# Interrupted?  Run the same command again: finished runs are skipped.  Everything it prints is also in $OUT/start.log.
# Last line: "=== <time> DONE: ..." (exit 0) or "=== <time> STOPPED: FAIL: ..." (exit 1; 2 = wrong UNTIL / arguments).
# Every problem prints a line with FAIL (only a missing env.sh / unwritable OUT fails before the log exists: exit 2,
# on the terminal); if writing the log fails, the run stops and the terminal shows STOPPED: FAIL (exit non-zero).
# Stages that stop at their first problem: checks, trial run, controls.  Later stages: a stage with failed runs prints
# "FAIL: stage X ...", the queue goes on with the next stage, and start.sh ends STOPPED (exit 1) at the UNTIL point.
HERE="$(cd "$(dirname "$0")" && pwd)"; cd "$HERE" || { echo "FAIL: cd $HERE"; exit 2; }
source env.sh || { echo "FAIL: env.sh"; exit 2; }
mkdir -p "$OUT" && touch "$OUT/start.log" || { echo "FAIL: cannot write $OUT/start.log"; exit 2; }
if [ "$WP4_START_LOGGED" != "$PPID" ]; then              # run itself through tee (marker = this shell's pid), check both exits
  WP4_START_LOGGED=$$ bash "$0" "$@" 2>&1 | tee -a "$OUT/start.log"
  rc=("${PIPESTATUS[@]}")
  if (( rc[1] != 0 )); then                              # the log broke: the run behind it was killed by SIGPIPE
    echo "=== $(date '+%m-%d %H:%M') STOPPED: FAIL: writing $OUT/start.log failed (tee exit ${rc[1]}, start.sh exit ${rc[0]})"
    (( rc[0] != 0 )) && exit "${rc[0]}"; exit 1
  fi
  exit "${rc[0]}"
fi
say()  { echo; echo "=== $(date '+%m-%d %H:%M') $*"; }
stop() { say "STOPPED: FAIL: $1"; exit "${2:-1}"; }       # stop <why> [exit code, default 1]
check() { [ -n "$TEST_ITERS" ] && echo "(test mode, going on: $*)" || stop "$*"; }   # TEST_ITERS=300 bash start.sh = quick test of the scripts
UNTIL=${UNTIL:-v2}
[[ "$UNTIL" =~ ^(controls|v1|v2)$ ]] || stop "UNTIL must be controls, v1 or v2, not: $UNTIL" 2
[ $# -eq 0 ] || stop "start.sh takes no arguments (stage E: fill E_CELLS in formal.py, then bash run.sh E 0)" 2
BAD=()
stage() {                                                # stage <name> [options]: run it, note a failure, go on; 2/3 = stop
  bash run.sh "$1" "$GPU" "${@:2}"; local rc=$?
  (( rc == 0 )) && return 0
  (( rc >= 2 )) && stop "stage $1 stopped (exit $rc), see the FAIL line above"
  echo "FAIL: stage $1: some runs failed or are not finished, see $OUT/formal_log.tsv (run start.sh again to retry them)"
  BAD+=("$1")
}
status() { python formal.py status || { echo "FAIL: formal.py status"; BAD+=("status"); }; }
report() {                                               # report <name> <seeds>
  python analyze.py --out "$OUT/report_$1" --seeds "$2" && echo "report: $OUT/report_$1/report.md" || { echo "FAIL: report $1"; BAD+=("report_$1"); }
  python analyze.py --out "$OUT/report_$1_localw" --score localw --seeds "$2" || { echo "FAIL: report $1 localw"; BAD+=("report_$1_localw"); }
}
finish() {                                               # finish <what was reached>
  status
  [ ${#BAD[@]} -eq 0 ] || stop "reached $1 (UNTIL=$UNTIL), but these had failures: ${BAD[*]}"
  say "DONE: $1 (UNTIL=$UNTIL)"; exit 0
}
say "start.sh UNTIL=$UNTIL, OUT=$OUT"
GPU=${GPUS%% *}
m=$(nvidia-smi -i "$GPU" --query-gpu=memory.used --format=csv,noheader,nounits | tr -d ' ')
[ "${m:-99999}" -lt 1500 ] || stop "GPU $GPU is in use (${m:-?} MB)"
export CUDA_VISIBLE_DEVICES=$GPU
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || stop "conda environment $CONDA_ENV"
[ "$CUDA_VISIBLE_DEVICES" = "$GPU" ] || stop "the env changed CUDA_VISIBLE_DEVICES"

say "1. checks (GPU $GPU; the WP2 run check reads 7.8 GB: about a minute)"
python formal.py preflight --gpu "$GPU" || check "preflight failed, see the FAIL lines above"
python formal.py plan || stop "the plan could not be written"
python formal.py prepare --stages A,B0,C1,C2,B1,D || stop "conditions could not be prepared"
say "2. trial run (the first time gsplat is compiled first: about 10 minutes without any output)"
bash run.sh smoke "$GPU" || stop "the trial run failed"
say "3. controls: stage A + the clean part of B0"
bash run.sh A,B0 "$GPU" --kind clean || stop "a control run failed, see $OUT/logs/"
python formal.py controls || check "the controls do not reproduce WP2 (or are not complete)"
[ "$UNTIL" = controls ] && finish "the controls"
for s in B0 C1 C2; do
  say "4. stage $s"
  stage "$s"
  status
done
say "5. report v1 (k0)"
report v1 0
[ "$UNTIL" = v1 ] && finish "report v1"
for s in B1 D; do
  say "6. stage $s"
  stage "$s"
  status
done
say "7. report v2 (k0 + k1)"
report v2 0,1
finish "report v2"
