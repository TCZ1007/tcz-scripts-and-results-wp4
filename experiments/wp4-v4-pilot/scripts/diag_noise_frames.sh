#!/bin/bash
# Rule 23.28 runner (WSL, CPU only, lowest priority, the last eight cores).  The rule must be committed before this is started.
#   bash diag_noise_frames.sh <file that sets the environment> [processes]
source "${1:?usage: diag_noise_frames.sh <env file> [processes]}" wp4v4p_bundle_20261223s
set -uo pipefail
export CUDA_VISIBLE_DEVICES="" OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
N=${2:-8}; ROOT=~/wp4v4p/noise_frames; HERE=$(cd "$(dirname "$0")"; pwd); mkdir -p "$ROOT"
T=(nice -n 19 taskset -c 16-23 "$PY" -I "$HERE/diag_noise_frames.py" "$HOME/wp4v4p/code/wp4v4p_bundle_20261223s")
"${T[@]}" noisecheck || { echo "STOP: the noise differs from work package 2"; exit 1; }
for s in fr1 fr3; do "${T[@]}" run "$ROOT" $s none 4 "$N" || exit 1; done
"${T[@]}" control "$ROOT" | tee "$ROOT/control.txt"
grep -q "control: 12 of 12 equal" "$ROOT/control.txt" || { echo "STOP: the control differs from the final experiment"; exit 1; }
for v in noise5 every4; do for k in 4 5 6; do for s in fr1 fr3; do
  "${T[@]}" run "$ROOT" $s $v $k "$N" || { echo "STOP: $s $v k$k failed"; exit 1; }
done; done; done
echo "$(date +%T) diag_noise_frames finished"
