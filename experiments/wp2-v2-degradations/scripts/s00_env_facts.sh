#!/usr/bin/env bash
# s00 (wp2-v2-degradations, 2026-12-02): read-only environment facts for wp2v2 on one host. CPU only, no GPU job,
# no env change, no repo change. Writes only into <vamr_root>/wp2v2/logs/env/.
# Usage: bash <vamr_root>/wp2v2/scripts/s00_env_facts.sh <host_label> <vamr_root> <tool_lock_dir>
#   tool: bash /home/ryan/ws/vamr/wp2v2/scripts/s00_env_facts.sh tool /home/ryan/ws/vamr /home/ryan/ws/vamr/wp2/logs/env
#   va:   bash /mnt/public/users/va/vamr/wp2v2/scripts/s00_env_facts.sh va /mnt/public/users/va/vamr /mnt/public/users/va/vamr/_host/tool_locks/wp2
# <tool_lock_dir> holds tool's pilot locks lock_nerfstudio_wp2_{conda_explicit,pip_freeze}.txt (written 2026-12-01 by
# wp2/scripts/01_clone_env.sh with `conda list --explicit --md5` and `python -m pip freeze`); the same commands are re-run here.
set -o pipefail
HL=${1:?host label}; V=${2:?vamr root}; REF=${3:?tool lock dir}
ENV=nerfstudio_wp2; WS=$V/wp2v2; TS=$(date +%Y%m%d_%H%M%S)
OUT=$WS/logs/env; LOG=$OUT/s00_env_facts_${HL}_${TS}.log
mkdir -p "$OUT"
exec > >(tee "$LOG") 2>&1
export CUDA_VISIBLE_DEVICES=""          # CPU only; the va guard keeps "" unchanged
VERDICT=OK; fail() { echo "CHECK FAIL: $*"; VERDICT=FAIL; }
echo "=== $(date -Is) s00_env_facts host_label=$HL hostname=$(hostname) user=$(id -un) env=$ENV"
uname -srm

gpu_procs() {
  echo "--- GPU compute processes ($1), owner per pid (only ours matter; va is shared)"
  nvidia-smi --query-compute-apps=pid,gpu_bus_id,used_memory --format=csv,noheader 2>&1 | while IFS=, read -r pid bus mem; do
    [[ -z "$pid" ]] && continue
    echo "pid=$pid bus=$bus mem=$mem owner=$(ps -o user= -p "$pid" 2>/dev/null || echo '?')"
  done
  echo "processes of $(id -un) on a GPU: $(nvidia-smi --query-compute-apps=pid --format=csv,noheader 2>/dev/null | while read -r p; do [[ "$(ps -o user= -p "$p" 2>/dev/null)" == "$(id -un)" ]] && echo -n "$p "; done; echo)"
}
gpu_procs before

echo "--- conda envs"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda env list
conda env list | awk '{print $1}' | grep -qx "$ENV" && echo "ENV PRESENT $ENV" || fail "env $ENV missing"
echo "conda env config vars ($ENV):"; conda env config vars list -n "$ENV"

echo "--- activate (CUDA_VISIBLE_DEVICES='' before activate)"
conda activate "$ENV" || fail "activate"
echo "CONDA_PREFIX=$CONDA_PREFIX"
echo "CUDA_VISIBLE_DEVICES='${CUDA_VISIBLE_DEVICES-<unset>}' CUDA_DEVICE_ORDER=${CUDA_DEVICE_ORDER:-<unset>}"
echo "TORCH_EXTENSIONS_DIR=${TORCH_EXTENSIONS_DIR:-<unset>}"
if [[ -n "${TORCH_EXTENSIONS_DIR:-}" ]]; then
  ls -la --time-style=+%FT%T "$TORCH_EXTENSIONS_DIR" "$TORCH_EXTENSIONS_DIR"/gsplat_cuda 2>&1 | grep -v '\.o$'
  [[ -f "$TORCH_EXTENSIONS_DIR/gsplat_cuda/gsplat_cuda.so" ]] && echo "gsplat_cuda.so sha256 $(sha256sum "$TORCH_EXTENSIONS_DIR/gsplat_cuda/gsplat_cuda.so" | cut -d' ' -f1)"
fi
echo "ns-train shebang: $(head -1 "$(command -v ns-train)")"

echo "--- versions (no gsplat import: importing gsplat would touch the JIT cache)"
python - <<'EOF'
import importlib.metadata as m, os, torch, nerfstudio
print("python torch", torch.__version__, "cuda", torch.version.cuda, "cuda_available", torch.cuda.is_available())
for p in ["nerfstudio", "gsplat", "torchmetrics", "pytorch-msssim", "lpips", "open3d", "numpy"]:
    try: print("pkg", p, m.version(p))
    except Exception as e: print("pkg", p, "<not installed>")
print("nerfstudio.__file__", os.path.realpath(nerfstudio.__file__))
EOF

echo "--- locks (same commands as the pilot) and comparison with tool's pilot lock $REF"
EXP=$OUT/s00_lock_${ENV}_conda_explicit_${HL}.txt; PIP=$OUT/s00_lock_${ENV}_pip_freeze_${HL}.txt
conda list --explicit --md5 > "$EXP"; conda list > "$OUT/s00_lock_${ENV}_conda_list_${HL}.txt"; python -m pip freeze > "$PIP"
norm() { sed -e 's#/home/ryan/ws/vamr#<WS>#g' -e 's#/mnt/public/users/va/vamr#<WS>#g' -e 's#/home/ryan/miniforge3#<CONDA>#g' -e 's#/mnt/public/users/va/miniforge3#<CONDA>#g' "$1"; }
pkgs() { grep -v '^[#@]' "$1" | sed 's#.*/##' | sort; }   # package file name + #md5, channel URL removed
echo "ref sha256: $(sha256sum "$REF/lock_${ENV}_conda_explicit.txt") | $(sha256sum "$REF/lock_${ENV}_pip_freeze.txt")"
echo "pip freeze lines: ref $(wc -l < "$REF/lock_${ENV}_pip_freeze.txt") now $(wc -l < "$PIP")"
if diff <(norm "$REF/lock_${ENV}_pip_freeze.txt") <(norm "$PIP"); then echo "PIP FREEZE vs tool lock (paths normalised): IDENTICAL"; else fail "pip freeze differs"; fi
echo "conda packages: ref $(pkgs "$REF/lock_${ENV}_conda_explicit.txt" | wc -l) now $(pkgs "$EXP" | wc -l)"
if diff <(pkgs "$REF/lock_${ENV}_conda_explicit.txt") <(pkgs "$EXP"); then echo "CONDA PACKAGES (file name + md5) vs tool lock: IDENTICAL"; else fail "conda packages differ"; fi
echo "channel URL prefixes now: $(grep -v '^[#@]' "$EXP" | sed -E 's#/[^/]+/[^/]+$##' | sort | uniq -c | tr '\n' ';')"

echo "--- nerfstudio repo"
REPO=$V/nerfstudio/nerfstudio
echo "repo=$REPO HEAD=$(git -C "$REPO" rev-parse HEAD) describe=$(git -C "$REPO" describe --tags --exact-match 2>&1)"
NP=$(git -C "$REPO" status --porcelain | wc -l); echo "git status --porcelain lines: $NP"; git -C "$REPO" status --porcelain | head -20
[[ "$(git -C "$REPO" rev-parse --short=7 HEAD)" == 6b60855 ]] || fail "HEAD != 6b60855"
[[ "$NP" == 0 ]] || fail "repo not clean"

echo "--- sha256 of the source files cited in the s00 source facts"
(cd "$REPO" && sha256sum nerfstudio/cameras/camera_optimizers.py nerfstudio/cameras/camera_utils.py nerfstudio/cameras/lie_groups.py \
  nerfstudio/models/splatfacto.py nerfstudio/data/dataparsers/nerfstudio_dataparser.py nerfstudio/data/dataparsers/base_dataparser.py \
  nerfstudio/data/datamanagers/full_images_datamanager.py nerfstudio/configs/base_config.py nerfstudio/configs/method_configs.py \
  nerfstudio/scripts/train.py nerfstudio/scripts/exporter.py nerfstudio/exporter/exporter_utils.py nerfstudio/engine/trainer.py \
  nerfstudio/pipelines/base_pipeline.py nerfstudio/utils/eval_utils.py)
SP=$(python -c 'import sysconfig; print(sysconfig.get_paths()["purelib"])')
(cd "$SP" && sha256sum gsplat/cuda/_backend.py gsplat/rendering.py gsplat/strategy/default.py torchmetrics/image/lpip.py \
  torchmetrics/functional/image/lpips.py pytorch_msssim/ssim.py)

gpu_procs after
echo "=== $(date -Is) ENV FACTS $VERDICT host_label=$HL log=$LOG"
[[ $VERDICT == OK ]]
