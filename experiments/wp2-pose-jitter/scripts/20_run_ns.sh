#!/usr/bin/env bash
# Run one WP2 nerfstudio experiment end to end with outer instrumentation only (EXPERIMENT_PLAN §3.1, §6, §9, §10; §13 item 5):
#   P-check preflight (11_check_condition.py; 12_check_dataparser_wp2.py full for E0 / p06 otherwise, CPU) -> collect_run.py pre
#   -> nvidia-smi sampler -> ns-train -> ns-eval -> 30_render_test.py (none) -> official metrics.py -> 40_depth_metrics.py
#   -> [E0 only: 30_render_test.py identity -> metrics.py -> 30_render_test.py small transform (C17)] -> 50_fixed_views.py
#   -> collect_run.py post
# Adapted (copied, then changed) from /home/ryan/ws/vamr/wp1/scripts/20_run_ns.sh
# (sha256 be71e36a42797285145d95f196e3d1c878c73dfc9d6b28ec456d7cef68cacaa2); that file is not touched.
# Changes: WS wp2, env nerfstudio_wp2, method fixed to splatfacto and no extra ns-train args (plan §3.1 / P10), the ns-train
# argv comes from collect_run.py train-cmd (single source, also checked by P10), four GPU locks (plan §6: + wp1/.gpu.lock),
# P-check preflight stage, identity/small stages only for E0 (plan §6), fixed-view stage (plan §9). The condition directory
# data/conditions/RUN must exist (10_make_condition.py).
#
# Usage:  scripts/20_run_ns.sh RUN          RUN = E0 | [init_]{rot|trn}_<level><deg|cm>_d<draw>   (plan §6 naming)
#   e.g.  tmux new-session -d -s wp2e0 "cd /home/ryan/ws/vamr/wp2 && scripts/20_run_ns.sh E0"
# Every nerfstudio command runs from the workspace root with stdin </dev/null.
set -uo pipefail

RUN="${1:?usage: $0 RUN}"
[[ $# -eq 1 ]] || { echo "ERROR: exactly one argument (RUN); WP2 allows no extra ns-train options" >&2; exit 2; }
METHOD=splatfacto
WS=/home/ryan/ws/vamr/wp2
WP1_WS=/home/ryan/ws/vamr/wp1
NS_WS=/home/ryan/ws/vamr/nerfstudio
GS_WS=/home/ryan/ws/vamr/3dgs
GS_REPO="$GS_WS/gaussian-splatting"
OUT="outputs/$RUN"                    # relative to $WS (we cd there)
LOGD="logs/train/$RUN"
W="$OUT/_wrap"
SAMPLE_MS=500

die() { echo "ERROR: $*" >&2; exit 2; }
[[ "$RUN" =~ ^[A-Za-z0-9_.-]+$ ]] || die "bad run name"
cd "$WS" || die "cd $WS"
[[ -d "data/conditions/$RUN" ]] || die "data/conditions/$RUN missing (run scripts/10_make_condition.py --run $RUN first)"

# one GPU job at a time on this host (plan §6): our lock + the WP1, nerfstudio-reproduce and 3dgs locks (opened read-only)
exec 9>"$WS/.gpu.lock"
flock -n 9 || die "another run holds $WS/.gpu.lock"
for L in "$WP1_WS/.gpu.lock" "$NS_WS/.gpu.lock" "$GS_WS/.gpu.lock"; do
  [[ -f "$L" ]] || die "$L missing; refusing to run without the shared GPU lock"
done
exec 6<"$WP1_WS/.gpu.lock"; flock -n 6 || die "a WP1 run holds $WP1_WS/.gpu.lock"
exec 8<"$NS_WS/.gpu.lock"; flock -n 8 || die "a nerfstudio-reproduce run holds $NS_WS/.gpu.lock"
exec 7<"$GS_WS/.gpu.lock"; flock -n 7 || die "a 3dgs run holds $GS_WS/.gpu.lock"
[[ ! -e "$OUT" && ! -e "$LOGD" ]] || die "$OUT or $LOGD already exists; refusing to overwrite"
mkdir "$OUT" || die "mkdir $OUT"
mkdir "$LOGD" || die "mkdir $LOGD"
mkdir "$W"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) run=$RUN method=$METHOD cwd=$(pwd)"

source "$HOME/miniforge3/etc/profile.d/conda.sh"
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
conda activate nerfstudio_wp2 || die "conda activate nerfstudio_wp2 failed"
[[ "${TORCH_EXTENSIONS_DIR:-}" == "$WS/.torch_extensions" ]] || die "TORCH_EXTENSIONS_DIR not set by the env"
export PYTHONUNBUFFERED=1 COLUMNS=200
PY=python

# ---- P-check preflight (CPU only: CUDA hidden) -------------------------------------------------------------------
MODE=p06; [[ "$RUN" == E0 ]] && MODE=full
CUDA_VISIBLE_DEVICES="" $PY scripts/11_check_condition.py --run "$RUN" --out "$LOGD/check_condition_pre.json" </dev/null \
  > "$LOGD/check_condition_pre.log" 2>&1 || { cat "$LOGD/check_condition_pre.log"; die "P01-P05/P07/P09/P10 preflight failed"; }
CUDA_VISIBLE_DEVICES="" $PY scripts/12_check_dataparser_wp2.py --run "$RUN" --mode "$MODE" --out "$LOGD/check_dataparser_pre.json" \
  </dev/null > "$LOGD/check_dataparser_pre.log" 2>&1 || { cat "$LOGD/check_dataparser_pre.log"; die "P06 ($MODE) preflight failed"; }
echo "=== $(date -Is) P-check preflight OK (condition + dataparser $MODE)"

$PY scripts/collect_run.py pre --run "$RUN" --method "$METHOD" --out "$OUT" --logdir "$LOGD" --sample-ms "$SAMPLE_MS" \
  --extra-json "[]" </dev/null || die "preflight failed (see above)"

mapfile -d '' TRAIN_CMD < <($PY scripts/collect_run.py train-cmd --run "$RUN" </dev/null)
[[ ${#TRAIN_CMD[@]} -gt 10 && "${TRAIN_CMD[0]}" == ns-train ]] || die "could not get the planned ns-train command"
echo "=== planned ns-train argv: ${TRAIN_CMD[*]}"

echo "timestamp,memory_used_MiB,util_gpu_pct" > "$LOGD/vram.csv"
setsid stdbuf -oL nvidia-smi -i 0 --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader,nounits \
  -lms "$SAMPLE_MS" >> "$LOGD/vram.csv" 6<&- 7<&- 8<&- 9>&- </dev/null &   # sampler must not inherit the lock fds
SAMPLER_PGID=$!
stop_sampler() {
  [[ -n "${SAMPLER_PGID:-}" ]] || return 0
  kill -TERM -- "-$SAMPLER_PGID" 2>/dev/null; wait "$SAMPLER_PGID" 2>/dev/null
  SAMPLER_PGID=""
}
trap stop_sampler EXIT

echo -e "stage\tstart_epoch\tend_epoch\texit_code\ttee_exit" > "$LOGD/stages.tsv"
run_stage() {   # run_stage NAME cmd args...   (stdin always /dev/null)
  local name=$1; shift
  local t0 t1 rc tc ps
  t0=$(date +%s.%N)
  echo "=== $(date -Is) stage $name: $*"
  "$@" </dev/null 2>&1 | tee "$LOGD/$name.log"
  ps=("${PIPESTATUS[@]}"); rc=${ps[0]}; tc=${ps[1]}
  t1=$(date +%s.%N)
  echo -e "$name\t$t0\t$t1\t$rc\t$tc" >> "$LOGD/stages.tsv"
  echo "=== $(date -Is) stage $name exit=$rc tee=$tc wall=$($PY -c "print(round($t1-$t0,1))")s"
  [[ $rc -eq 0 && $tc -eq 0 ]] && return 0 || return $(( rc != 0 ? rc : 1 ))
}
run_metrics() {   # official 3DGS metrics.py, unchanged, in its own env; called only, never edited
  ( conda activate gaussian_splatting && cd "$GS_REPO" && python -B metrics.py -m "$WS/$1" )
}
render() {   # render NAME OUTDIR TRANSFORM
  run_stage "$1" $PY scripts/30_render_test.py --config "$CFG" --out "$2" --pose-transform "$3" \
    --report "$LOGD/render_export${4:-}.json" ${5:+--names-out "$5"}
}

CFG="$OUT/$METHOD/run/config.yml"

sleep 3   # idle samples before training
overall=0
step() { "$@" || { rc=$?; [[ $overall -ne 0 ]] || overall=$rc; return 1; }; }
if step run_stage train $PY scripts/ns_runpy.py --stats "$W/train_torch_mem.json" -- "${TRAIN_CMD[@]}"; then
  if [[ ! -f "$CFG" ]]; then
    echo "config.yml not found at $CFG"; overall=3
  elif step run_stage ns_eval $PY scripts/ns_runpy.py --stats "$W/ns_eval_torch_mem.json" -- \
         ns-eval --load-config "$CFG" --output-path "$LOGD/ns_eval.json"; then
    if step render render "$OUT/unified" none "" "$LOGD/names.txt"; then
      step run_stage metrics run_metrics "$OUT/unified"
      step run_stage depth_metrics $PY scripts/40_depth_metrics.py --export "$OUT/unified" \
           --render-report "$LOGD/render_export.json" --out "$LOGD/depth_metrics.json"
      if [[ "$RUN" == E0 ]]; then   # C17 interface check, E0 only (plan §6, §10.1)
        if step render render_identity "$OUT/unified_identity" identity _identity; then
          step run_stage metrics_identity run_metrics "$OUT/unified_identity"
        fi
        step render render_small "$OUT/unified_small" scripts/pose_small_transform.json _small
      fi
      step run_stage fixed_views $PY scripts/50_fixed_views.py --export "$OUT/unified" --render-report "$LOGD/render_export.json" \
           --depth-report "$LOGD/depth_metrics.json" --out "$OUT/fixed_views" --report "$LOGD/fixed_views.json"
    else echo "render export failed or an assertion failed: metrics.py NOT run"; fi
  fi
else
  echo "train failed (exit $overall); skipping eval/render/metrics (collector still records the failure)"
fi
sleep 3
stop_sampler

$PY scripts/collect_run.py post --run "$RUN" --method "$METHOD" --out "$OUT" --logdir "$LOGD" --pipeline-exit "$overall" </dev/null
crc=$?
echo "=== $(date -Is) DONE run=$RUN pipeline_exit=$overall collect_exit=$crc"
[[ $overall -eq 0 && $crc -eq 0 ]] && exit 0 || exit 1
