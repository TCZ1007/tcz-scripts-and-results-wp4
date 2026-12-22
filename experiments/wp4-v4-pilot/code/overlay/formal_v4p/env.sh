# Round-4 pilot environment (source inside WSL, after `conda activate r3dgs-sfw`: host-side scoring needs nvcc / CUDA_HOME
# for gsplat).  The bundle is the folder this file lies in.
export WP4V4P="$HOME/wp4v4p"
export BUNDLE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PY="$HOME/miniforge3/envs/r3dgs-sfw/bin/python"
export PYTHONPATH="$BUNDLE/Towards_Robuster_3DGS"
export PYTHONDONTWRITEBYTECODE=1
export PKG="$WP4V4P/data/pkg"
export OUT="$WP4V4P/outputs"
export WP4V3_OUT_ROOTS="$OUT:$WP4V4P/probes"
export WP4V4P_NERFSTUDIO_TREE="$HOME/miniforge3/envs/r3dgs-sfw/lib/python3.11/site-packages/nerfstudio"
export WP4V4P_TORCH_EXT="$WP4V4P/.torch_extensions"
export WP4V4P_TORCH_HUB="$WP4V4P/.torch_hub"
# host-side scoring loads gsplat from the same verified read-only build copy (round 3: host-side TORCH_EXTENSIONS_DIR)
export TORCH_EXTENSIONS_DIR="$WP4V4P_TORCH_EXT"
# r3dgs-sfw's only editable install outside the env (nerfstudio plugin splatfacto-w; code only, bound read-only)
export WP4V4P_EXTRA_CODE="$HOME/Towards_Robuster_3DGS/third_party/splatfacto-w"
# build-time paths compiled into third-party binaries; failed (ENOENT) probes of them are waived by check_access, listed
export WP4V4P_PROBE_ONLY_PREFIXES="/opt/open3d-cuda:/home/conda/feedstock_root:/var/lib/crypto-config"   # last: gnutls policy probe of ORB-SLAM3 (23.5), absent on this host
export WP2_DATA="$HOME/wp2_local/data"
