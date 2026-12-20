#!/usr/bin/env bash
# E0 row of the GT-decoder sensitivity table (plan revision R1). Metrics only: E0's existing renders scored
# against E0's GT (libjpeg 9) and against the libjpeg-turbo decode, with the official 3DGS metrics.py
# (unchanged, gaussian_splatting env). Reads /home/ryan/ws/vamr/3dgs, never writes there.
# Usage: scripts/40_gt_sensitivity_e0.sh      (GPU for LPIPS, ~1-2 min; takes both GPU locks)
set -uo pipefail
WS=/home/ryan/ws/vamr/nerfstudio
GS_WS=/home/ryan/ws/vamr/3dgs
GS_REPO="$GS_WS/gaussian-splatting"
OUT=outputs/E0_gt_sensitivity
LOGD=logs/train/E0_gt_sensitivity
die() { echo "ERROR: $*" >&2; exit 2; }
cd "$WS" || die "cd $WS"
exec 9>"$WS/.gpu.lock"
flock -n 9 || die "another run holds $WS/.gpu.lock"
[[ -f "$GS_WS/.gpu.lock" ]] || die "$GS_WS/.gpu.lock missing"
exec 8<"$GS_WS/.gpu.lock"
flock -n 8 || die "a 3dgs run holds $GS_WS/.gpu.lock"
[[ ! -e "$OUT" ]] || die "$OUT already exists; refusing to overwrite"
[[ ! -e "$LOGD" ]] || die "$LOGD already exists; refusing to overwrite"
mkdir -p "$OUT" "$LOGD"
exec > >(tee "$LOGD/wrapper.log") 2>&1
echo "=== $(date -Is) E0_gt_sensitivity"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
# never write into the 3dgs workspace: no bytecode caches, no optional git index refresh
export PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0
apps=$(nvidia-smi --query-compute-apps=pid,used_memory --format=csv,noheader)
[[ -z "$apps" ]] || die "GPU busy: $apps"
# v2 (2026-11-19, after the experiment audit): exact official commit + untracked files (submodule build artifacts ignored)
GS_EXP_HEAD=54c035f7834b564019656c3e3fcc3646292f727d
[[ "$(git -C "$GS_REPO" rev-parse HEAD)" == "$GS_EXP_HEAD" ]] || die "3dgs HEAD != $GS_EXP_HEAD"
gs_status() { git -C "$GS_REPO" status --porcelain --untracked-files=all --ignore-submodules=untracked; }
gs_before=$(gs_status)

conda activate nerfstudio || die "conda activate nerfstudio failed"
python scripts/40_gt_sensitivity_e0.py build </dev/null || die "build failed (see $LOGD/build.json)"
rc=0
for k in e0_gt turbo_gt; do
  echo "=== $(date -Is) metrics.py on $OUT/$k"
  ( conda activate gaussian_splatting && cd "$GS_REPO" && python -B metrics.py -m "$WS/$OUT/$k" ) </dev/null 2>&1 \
    | tee "$LOGD/metrics_$k.log"
  ps=("${PIPESTATUS[@]}"); [[ ${ps[0]} -eq 0 && ${ps[1]} -eq 0 ]] || rc=1
done
conda activate nerfstudio
python scripts/40_gt_sensitivity_e0.py collect </dev/null || rc=1
gs_after=$(gs_status)
[[ -z "$gs_before" && -z "$gs_after" ]] || { echo "3dgs repo not clean before/after"; rc=1; }
echo "=== $(date -Is) DONE rc=$rc"
exit $rc
