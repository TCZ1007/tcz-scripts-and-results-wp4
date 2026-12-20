#!/usr/bin/env bash
# Run one WP1 nerfstudio experiment end to end with outer instrumentation only (EXPERIMENT_PLAN §5, §6, §8, §12 item 6):
#   preflight -> nvidia-smi sampler -> ns-train -> ns-eval -> 30_render_test.py (none) -> official metrics.py
#   -> 30_render_test.py (identity) -> metrics.py -> 30_render_test.py (small transform) -> 40_depth_metrics.py -> collect_run.py post
# Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/20_run_ns.sh
# (sha256 4178e8dab860a37c18d896e60498298615a7a6a020622686bedb75584a921bc8); that file is not touched.
# Changes: WS, env nerfstudio_wp1, DP_ARGS (TUM, plan §3), three GPU locks, methods, the WP1 eval stages.
#
# Usage:  scripts/20_run_ns.sh RUN METHOD [--max-num-iterations N]
#   METHOD: splatfacto | splatfacto-depth-wp1 (the latter only after the plugin is installed, plan §7)
#   e.g.    tmux new-session -d -s m0 "cd /home/ryan/ws/vamr/wp1 && scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000"
# Always passes --vis tensorboard --output-dir outputs --experiment-name RUN --timestamp run and DP_ARGS; everything else stays
# at nerfstudio's defaults. Every nerfstudio command runs from the workspace root with stdin </dev/null.
set -uo pipefail

RUN="${1:?usage: $0 RUN METHOD [extra ns-train args...]}"; shift
METHOD="${1:?usage: $0 RUN METHOD [extra ns-train args...]}"; shift
EXTRA=("$@")
WS=/home/ryan/ws/vamr/wp1
NS_WS=/home/ryan/ws/vamr/nerfstudio
GS_WS=/home/ryan/ws/vamr/3dgs
GS_REPO="$GS_WS/gaussian-splatting"
OUT="outputs/$RUN"                    # relative to $WS (we cd there)
LOGD="logs/train/$RUN"
W="$OUT/_wrap"
SAMPLE_MS=500
# must equal collect_run.DP_ARGS (checked by tests/test_offline.py)
DP_ARGS=(nerfstudio-data --data data/tum_ns/fr3_long_office_household_s10 --depth-unit-scale-factor 0.0002 --downscale-factor 1)

die() { echo "ERROR: $*" >&2; exit 2; }
[[ "$RUN" =~ ^[A-Za-z0-9_.-]+$ ]] || die "bad run name"
[[ "$METHOD" == splatfacto || "$METHOD" == splatfacto-depth-wp1 ]] || die "METHOD must be splatfacto|splatfacto-depth-wp1"
cd "$WS" || die "cd $WS"

# one GPU job at a time on this host (plan §5): our lock + the nerfstudio-reproduce and 3dgs locks (opened read-only)
exec 9>"$WS/.gpu.lock"
flock -n 9 || die "another run holds $WS/.gpu.lock"
for L in "$NS_WS/.gpu.lock" "$GS_WS/.gpu.lock"; do
  [[ -f "$L" ]] || die "$L missing; refusing to run without the shared GPU lock"
done
exec 8<"$NS_WS/.gpu.lock"; flock -n 8 || die "a nerfstudio-reproduce run holds $NS_WS/.gpu.lock"
exec 7<"$GS_WS/.gpu.lock"; flock -n 7 || die "a 3dgs run holds $GS_WS/.gpu.lock"
[[ ! -e "$OUT" && ! -e "$LOGD" ]] || die "$OUT or $LOGD already exists; refusing to overwrite"
mkdir "$OUT" || die "mkdir $OUT"
mkdir "$LOGD" || die "mkdir $LOGD"
mkdir "$W"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) run=$RUN method=$METHOD extra=[${EXTRA[*]:-}] cwd=$(pwd)"

source "$HOME/miniforge3/etc/profile.d/conda.sh"
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
conda activate nerfstudio_wp1 || die "conda activate nerfstudio_wp1 failed"
[[ "${TORCH_EXTENSIONS_DIR:-}" == "$WS/.torch_extensions" ]] || die "TORCH_EXTENSIONS_DIR not set by the env"
export PYTHONUNBUFFERED=1 COLUMNS=200
PY=python

$PY scripts/collect_run.py pre --run "$RUN" --method "$METHOD" --out "$OUT" --logdir "$LOGD" --sample-ms "$SAMPLE_MS" \
  --extra-json "$($PY -c 'import json,sys; print(json.dumps(sys.argv[1:]))' "${EXTRA[@]}")" </dev/null \
  || die "preflight failed (see above)"

echo "timestamp,memory_used_MiB,util_gpu_pct" > "$LOGD/vram.csv"
setsid stdbuf -oL nvidia-smi -i 0 --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader,nounits \
  -lms "$SAMPLE_MS" >> "$LOGD/vram.csv" 7<&- 8<&- 9>&- </dev/null &   # sampler must not inherit the lock fds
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

TRAIN_CMD=(ns-train "$METHOD" --vis tensorboard --output-dir outputs --experiment-name "$RUN" --timestamp run
           "${EXTRA[@]}" "${DP_ARGS[@]}")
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
      if step render render_identity "$OUT/unified_identity" identity _identity; then
        step run_stage metrics_identity run_metrics "$OUT/unified_identity"
      fi
      step render render_small "$OUT/unified_small" scripts/pose_small_transform.json _small
    else echo "render export failed or an assertion failed: metrics.py NOT run (plan §6.1)"; fi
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
