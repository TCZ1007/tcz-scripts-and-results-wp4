#!/bin/bash
# s03, debug only (outputs counted nowhere): with bundle 20261214c, exercise the s03 steps that had not run when attempt b
# stopped at T016 -- lambda calibration on attempt b's 300-step run, K2/K3 checks on attempt b's smokes, RS re-score --
# so that a further code bug shows up before the full rerun.  All outputs go to $OUT/_debug_c/.  One GPU job at a time.
# Usage on tool (inside tmux): bash s03_debug_c.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
B=$W/code/wp4v2_bundle_20261214c
OUT=/data/vamr/wp4v2/outputs
D=$OUT/_debug_c
mkdir -p "$D"
LOG=$D/debug.log
exec > >(tee -a "$LOG") 2>&1
echo "=== $(date '+%F %T %Z') s03 debug with $B"
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES=0 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS PYTHONUNBUFFERED=1
export TORCH_EXTENSIONS_DIR=$OUT/.torch_extensions/gpu0 OMP_NUM_THREADS=8
cd "$B/formal_v2" || exit 2
WS=$OUT/vamr/wp2v2
SM=$OUT/smoke/fr1/runs
rc_all=0
step() { echo; echo "--- $(date '+%T') $1"; shift; "$@"; rc=$?; echo "exit $rc"; [ $rc -eq 0 ] || rc_all=1; }
step "lambda calibrate (attempt-b 300-step run)" python -m robust3dgs.v2.calib_lambda calibrate --wp2-root "$WS" \
  --run-dir "$OUT/lambda/fr1/runs/fr1_pose_rot_7p34deg_k0_H_lambda300" --cache-dir "$OUT/match_cache" --out "$D/lambda_calib.json"
step "K2 check" python -m robust3dgs.v2.checks k2 --a "$SM/fr1_pose_rot_7p34deg_k0_H_smoke" \
  --b "$SM/fr1_pose_rot_7p34deg_k0_so3hi_exp_linear_smoke_r1ref" --rerun "$SM/fr1_pose_rot_7p34deg_k0_H_smoke_rerun" --json "$D/K2.json"
step "K3 check" python -m robust3dgs.v2.checks k3 --a "$SM/fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0" \
  --b "$SM/fr1_pose_rot_7p34deg_k0_H_smoke" --rerun "$SM/fr1_pose_rot_7p34deg_k0_H_smoke_rerun" --json "$D/K3.json"
R1=/home/ryan/ws/vamr/wp4/outputs/fr1/runs/fr1_clean_k0_so3hi_exp_linear
step "RS re-score (round-1 fr1_clean_k0_so3hi_exp_linear, read only)" python -m robust3dgs.v2.score --wp2-root "$WS" \
  --run-dir "$R1" --out-dir "$D/rs_eval_v2" --ref-metrics "$R1/eval/val_metrics.json"
echo "=== $(date '+%F %T %Z') debug done, any failure: $rc_all"
echo "DEBUG_EXIT=$rc_all"
