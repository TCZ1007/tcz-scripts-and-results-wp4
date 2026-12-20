#!/usr/bin/env bash
# Adapted 2026-12-01 from /home/ryan/ws/vamr/wp1/scripts/01_clone_env.sh (WP1 original unchanged).
# Changes: DST=nerfstudio_wp2, WS=wp2, the guard fingerprints BOTH `nerfstudio` (clone source) and
# `nerfstudio_wp1` (must also stay untouched), and a check that the WP1 depth plugin is absent in the clone.
# WP2 env (DECISIONS O2): clone the plugin-free `nerfstudio` env (the software state WP1 B0 ran in).
# The clone gets its own gsplat JIT cache (TORCH_EXTENSIONS_DIR as a conda env var).
# Usage: bash scripts/01_clone_env.sh            (refuses if the target env exists; FORCE=1 removes and re-clones it)
set -euo pipefail
SRC=nerfstudio
DST=nerfstudio_wp2
GUARDED="nerfstudio nerfstudio_wp1"
WS=/home/ryan/ws/vamr/wp2
EXT_DIR=$WS/.torch_extensions
TS=$(date +%Y%m%d_%H%M%S)
LOG=$WS/logs/env/01_clone_env_$TS.log
exec > >(tee "$LOG") 2>&1
echo "=== $(date -Is) 01_clone_env.sh SRC=$SRC DST=$DST FORCE=${FORCE:-0}"
source "$HOME/miniforge3/etc/profile.d/conda.sh"

fingerprint() {  # $1 = output file
  {
    echo "# fingerprint of envs $GUARDED and shared state, $(date -Is)"
    for E in $GUARDED; do
      echo "$E conda_explicit_md5 $(conda list -n $E --explicit --md5 | md5sum | cut -d' ' -f1)"
      echo "$E pip_freeze_md5 $(conda run -n $E python -m pip freeze 2>/dev/null | md5sum | cut -d' ' -f1)"
      echo "$E env_file_count $(find $HOME/miniforge3/envs/$E -type f | wc -l)"
      echo "$E env_tree_md5 $(find $HOME/miniforge3/envs/$E -type f -not -path '*/__pycache__/*' -printf '%P %s %T@\n' | sort | md5sum | cut -d' ' -f1)"
      echo "$E env_vars $(conda env config vars list -n $E | tr '\n' ' ')"
    done
    echo "ns_repo_head $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD)"
    echo "ns_repo_porcelain_lines $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
    echo "shared_jit_cache_md5 $(find $HOME/.cache/torch_extensions/py38_cu118/gsplat_cuda -type f -printf '%P %s %T@\n' 2>/dev/null | sort | md5sum | cut -d' ' -f1)"
    echo "wp1_jit_cache_md5 $(find /home/ryan/ws/vamr/wp1/.torch_extensions -type f -printf '%P %s %T@\n' 2>/dev/null | sort | md5sum | cut -d' ' -f1)"
  } > "$1"
}

fingerprint "$WS/logs/env/01_guard_before_$TS.txt"; cat "$WS/logs/env/01_guard_before_$TS.txt"

if conda env list | awk '{print $1}' | grep -qx "$DST"; then
  if [[ "${FORCE:-0}" == 1 ]]; then conda env remove -y -n "$DST"; else echo "env $DST exists; FORCE=1 to re-clone"; exit 1; fi
fi

echo "=== $(date -Is) conda create --clone"
t0=$(date +%s)
conda create -y --clone "$SRC" -n "$DST"
echo "clone took $(( $(date +%s) - t0 )) s"
conda env config vars set -n "$DST" TORCH_EXTENSIONS_DIR="$EXT_DIR"
mkdir -p "$EXT_DIR"

echo "=== $(date -Is) checks inside $DST"
conda activate "$DST"
echo "CONDA_PREFIX=$CONDA_PREFIX TORCH_EXTENSIONS_DIR=${TORCH_EXTENSIONS_DIR:-<unset>}"
[[ "${TORCH_EXTENSIONS_DIR:-}" == "$EXT_DIR" ]] || { echo "FAIL: TORCH_EXTENSIONS_DIR not set by activate"; exit 2; }
for exe in ns-train ns-eval ns-render; do
  p=$(command -v $exe); echo "$exe -> $p | shebang: $(head -1 "$p")"
  head -1 "$p" | grep -q "envs/$DST/" || { echo "FAIL: $exe shebang does not point at $DST"; exit 2; }
done
python - <<'PY'
import importlib.metadata as md, importlib.util as u, nerfstudio, gsplat, sys
print("python", sys.executable)
print("nerfstudio", md.version("nerfstudio"), "at", nerfstudio.__file__)
print("gsplat", gsplat.__version__, "at", gsplat.__file__)
assert sys.executable.endswith("envs/nerfstudio_wp2/bin/python"), "wrong interpreter"
spec = u.find_spec("ns_wp1_plugin")
print("PLUGIN CHECK find_spec('ns_wp1_plugin') =", spec)
assert spec is None, "WP1 plugin importable in nerfstudio_wp2"
try:
    md.distribution("ns-wp1-plugin"); raise SystemExit("FAIL: ns-wp1-plugin distribution installed")
except md.PackageNotFoundError:
    print("PLUGIN CHECK distribution ns-wp1-plugin: not installed")
eps = [e.name for e in md.entry_points().get("nerfstudio.method_configs", [])]
print("PLUGIN CHECK nerfstudio.method_configs entry points:", eps)
assert not any("wp1" in e for e in eps), "WP1 method entry point present"
PY
conda list --explicit --md5 > "$WS/logs/env/lock_${DST}_conda_explicit.txt"
conda list > "$WS/logs/env/lock_${DST}_conda_list.txt"
python -m pip freeze > "$WS/logs/env/lock_${DST}_pip_freeze.txt"
echo "PLUGIN CHECK pip freeze lines matching wp1: $(grep -ci wp1 "$WS/logs/env/lock_${DST}_pip_freeze.txt" || true)"
ns-train --help > "$WS/logs/env/ns-train_help_${DST}.txt" 2>&1
echo "PLUGIN CHECK ns-train --help lines matching splatfacto-depth-wp1: $(grep -c 'splatfacto-depth-wp1' "$WS/logs/env/ns-train_help_${DST}.txt" || true)"
if grep -q 'splatfacto-depth-wp1' "$WS/logs/env/ns-train_help_${DST}.txt"; then echo "FAIL: plugin method listed"; exit 2; fi
echo "pip freeze diff vs $SRC lock (empty = identical):"
diff /home/ryan/ws/vamr/nerfstudio/logs/env/lock_nerfstudio_pip_freeze.txt "$WS/logs/env/lock_${DST}_pip_freeze.txt" && echo "  <identical>" || true
echo "pip freeze diff vs nerfstudio_wp1 pre-plugin freeze (16_pip_freeze_before.txt):"
diff /home/ryan/ws/vamr/wp1/logs/env/16_pip_freeze_before.txt "$WS/logs/env/lock_${DST}_pip_freeze.txt" && echo "  <identical>" || true
conda deactivate

fingerprint "$WS/logs/env/01_guard_after_$TS.txt"
echo "=== guard diff (before vs after; only the comment line may differ):"
diff <(tail -n +2 "$WS/logs/env/01_guard_before_$TS.txt") <(tail -n +2 "$WS/logs/env/01_guard_after_$TS.txt") && echo "GUARD OK: $GUARDED envs and shared state unchanged"
echo "=== $(date -Is) done"
