#!/bin/bash
# bash run.sh <stage|smoke> <gpu> [extra arguments for formal.py run]     e.g.  bash run.sh C1 0
# Exit code: 0 = done, 1 = some runs failed, 2 = setup problem, 3 = stopped (a "FAIL:" line says why).
HERE="$(cd "$(dirname "$0")" && pwd)"; source "$HERE/env.sh"
[ $# -ge 2 ] || { echo "FAIL: usage: bash run.sh <stage|smoke> <gpu> [options]"; exit 2; }
STAGE=$1; GPU=$2; shift 2
[[ " $GPUS " == *" $GPU "* ]] || { echo "FAIL: GPU $GPU is not in the allowed list: $GPUS"; exit 2; }
export CUDA_VISIBLE_DEVICES=$GPU                       # before activating the env (guard kept from va; harmless on tool)
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate "$CONDA_ENV" || { echo "FAIL: conda environment $CONDA_ENV"; exit 2; }
[ "$CUDA_VISIBLE_DEVICES" = "$GPU" ] || { echo "FAIL: the env changed CUDA_VISIBLE_DEVICES"; exit 2; }
export TORCH_EXTENSIONS_DIR="$OUT/.torch_extensions/gpu$GPU" PYTHONDONTWRITEBYTECODE=1   # not the pilot's cache
export OMP_NUM_THREADS=$THREADS MKL_NUM_THREADS=$THREADS OPENBLAS_NUM_THREADS=$THREADS
if [ "$STAGE" = smoke ]; then                          # 200 steps of the main method, evaluated without tto
  export PYTHONPATH="$REPO"; S="$OUT/smoke"
  python -m robust3dgs.wp2.train --wp2-root "$OUT/vamr/wp2v2" --out "$S" --scene fr1 --cond fr1_clean --k 0 \
      --method so3hi_exp_linear --max-iters 200 --run-suffix _smoke --skip-existing \
      || { tail -20 "$S"/fr1/runs/*_smoke/train.log; echo "FAIL: smoke training"; exit 1; }
  python -m robust3dgs.wp2.evaluate --wp2-root "$OUT/vamr/wp2v2" --run-dir "$S/fr1/runs/fr1_clean_k0_so3hi_exp_linear_smoke" --no-tto 2>&1 | tail -1
  [ "${PIPESTATUS[0]}" -eq 0 ] || { echo "FAIL: smoke evaluation"; exit 1; }
  echo "SMOKE OK"
  exit 0
fi
exec python "$HERE/formal.py" run --stage "$STAGE" --gpu "$GPU" "$@"
