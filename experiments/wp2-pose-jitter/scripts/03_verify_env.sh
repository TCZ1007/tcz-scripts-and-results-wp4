#!/usr/bin/env bash
# Copied 2026-12-01 from /home/ryan/ws/vamr/wp1/scripts/03_verify_env.sh (sha256 f27aa211...); only WS and the default ENV_NAME changed.
# Copied 2026-11-24 from /home/ryan/ws/vamr/nerfstudio/scripts/03_verify_env.sh (sha256 2ebe7e56...); only WS, REPO and the default ENV_NAME changed.
# Tier-1 + tier-2 validation of a nerfstudio env (compute-env-contract §4). Read-only w.r.t. the
# nerfstudio clone; writes only logs, the LPIPS weight cache (torch hub) and the gsplat JIT cache.
# Usage: bash scripts/03_verify_env.sh [ENV_NAME]     (default nerfstudio_wp2)
#   Respects TORCH_EXTENSIONS_DIR / TORCH_HOME if set (default ~/.cache/torch_extensions, ~/.cache/torch).
set -euo pipefail
ENV_NAME="${1:-nerfstudio_wp2}"
WS=/home/ryan/ws/vamr/wp2
REPO=/home/ryan/ws/vamr/nerfstudio/nerfstudio
LOG="$WS/logs/env/03_verify_${ENV_NAME}_$(date +%Y%m%d_%H%M%S).log"
exec > >(tee "$LOG") 2>&1
echo "=== $(date -Is) 03_verify_env.sh ENV_NAME=$ENV_NAME"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"
echo "TORCH_EXTENSIONS_DIR=${TORCH_EXTENSIONS_DIR:-<unset>} TORCH_HOME=${TORCH_HOME:-<unset>} CUDA_HOME=${CUDA_HOME:-<unset>} TORCH_CUDA_ARCH_LIST=${TORCH_CUDA_ARCH_LIST:-<unset>}"

echo "=== $(date -Is) tier 1a: imports + versions"
python - <<'PY'
import importlib.metadata as md, platform, torch, torchvision, nerfstudio, gsplat, torchmetrics, cv2, numpy
from nerfstudio.models.splatfacto import SplatfactoModel  # noqa: F401  (same import path as ns-train)
print(f"IMPORT OK python {platform.python_version()} torch {torch.__version__} (cuda {torch.version.cuda}, "
      f"cudnn {torch.backends.cudnn.version()}) torchvision {torchvision.__version__} "
      f"nerfstudio {md.version('nerfstudio')} gsplat {gsplat.__version__} torchmetrics {torchmetrics.__version__} "
      f"numpy {numpy.__version__} cv2 {cv2.__version__} cuda_available {torch.cuda.is_available()}")
import importlib.util as u
print("gsplat prebuilt csrc present:", u.find_spec("gsplat.csrc") is not None)
from torch.utils.cpp_extension import CUDA_HOME, _get_build_directory
print("torch cpp_extension CUDA_HOME:", CUDA_HOME)
print("gsplat JIT build dir:", _get_build_directory("gsplat_cuda", verbose=False))
PY
echo "nvcc: $(which nvcc) | $(nvcc --version | grep -o 'release [0-9.]*, V[0-9.]*')   gcc: $(gcc -dumpfullversion)"

echo "=== $(date -Is) tier 1b: ns-train splatfacto --help"
t0=$(date +%s.%N)
ns-train splatfacto --help > "$WS/logs/env/ns-train_splatfacto_help_${ENV_NAME}.txt"
echo "ns-train splatfacto --help OK ($(wc -l < "$WS/logs/env/ns-train_splatfacto_help_${ENV_NAME}.txt") lines, $(python -c "print(round($(date +%s.%N)-$t0,1))") s)"
ns-train splatfacto colmap --help > /dev/null && echo "ns-train splatfacto colmap --help OK"

echo "=== $(date -Is) tier 1c: LPIPS as splatfacto instantiates it (torchmetrics own loader)"
python - <<'PY'
import os, glob, torch, torchmetrics
from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity
hub = torch.hub.get_dir()
lp = LearnedPerceptualImagePatchSimilarity(normalize=True).cuda()   # = nerfstudio/models/splatfacto.py:296
torch.manual_seed(0)
a = torch.rand(1, 3, 64, 64, device="cuda"); b = (a + 0.1 * torch.randn_like(a)).clamp(0, 1)
v = lp(a, b).item(); same = lp(a, a).item()
print(f"LPIPS OK net={lp.net.pnet_type} normalize={lp.normalize} lpips(a,b)={v:.6f} lpips(a,a)={same:.6f}")
assert 0 < v < 1 and abs(same) < 1e-6
print("torch hub dir:", hub)
for f in sorted(glob.glob(os.path.join(hub, "checkpoints", "*"))):
    print(f"  hub file {f} {os.path.getsize(f)} B")
pkg = os.path.join(os.path.dirname(torchmetrics.__file__), "functional", "image", "lpips_models")
for f in sorted(glob.glob(os.path.join(pkg, "*.pth"))):
    print(f"  bundled lin-layer weights {f} {os.path.getsize(f)} B")
PY
du -sh "${TORCH_HOME:-$HOME/.cache/torch}/hub/checkpoints/alexnet-owt-7be5be79.pth" "${TORCH_HOME:-$HOME/.cache/torch}/hub/checkpoints" || true

echo "=== $(date -Is) tier 2: kernel witness (first gsplat call JIT-compiles if the cache is cold)"
python "$WS/scripts/02_kernel_witness.py" | tee /dev/stderr | grep -q "^WITNESS ALL OK$"
echo "=== $(date -Is) nerfstudio clone: $(git -C "$REPO" describe --tags) $(git -C "$REPO" rev-parse --short HEAD) status=[$(git -C "$REPO" status --porcelain)]"
[[ -z "$(git -C "$REPO" status --porcelain)" ]] || { echo "ERROR: nerfstudio clone not clean"; exit 1; }
echo "=== $(date -Is) VERIFY OK env=$ENV_NAME log=$LOG"
