#!/usr/bin/env bash
# s01 end-of-step check (WP2): (1) the guarded envs `nerfstudio`, `nerfstudio_wp1` and shared state are unchanged since
# before the clone (same fingerprint as 01_clone_env.sh, compared with its 01_guard_before_<TS>.txt);
# (2) the nerfstudio_wp2 kernel-witness numbers equal the `nerfstudio` env reference witness and the WP1 one.
# Usage: bash scripts/04_guard_check.sh <TS of 01_clone_env run> <03_verify log>
set -euo pipefail
TS="${1:?TS}"; VLOG="${2:?verify log}"
GUARDED="nerfstudio nerfstudio_wp1"
WS=/home/ryan/ws/vamr/wp2
OUT=$WS/logs/env/04_guard_check_$(date +%Y%m%d_%H%M%S).log
exec > >(tee "$OUT") 2>&1
source "$HOME/miniforge3/etc/profile.d/conda.sh"
# --- same fingerprint as 01_clone_env.sh (copied verbatim) ---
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
NOW=$WS/logs/env/04_guard_after_verify_$TS.txt
fingerprint "$NOW"; cat "$NOW"
echo "=== guard diff vs 01_guard_before_$TS.txt:"
if diff <(tail -n +2 "$WS/logs/env/01_guard_before_$TS.txt") <(tail -n +2 "$NOW"); then echo "GUARD OK after verify"; else echo "GUARD MISMATCH after verify"; exit 3; fi   # s10 (audit A8): explicit non-zero exit on mismatch
echo "=== git status --porcelain of the shared nerfstudio repo (line count): $(git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain | wc -l)"
echo "=== witness comparison (WITNESS gsplat.rasterization lines)"
REF_NS=/home/ryan/ws/vamr/nerfstudio/logs/env/03_verify_nerfstudio_20261118_110319.log
REF_WP1=/home/ryan/ws/vamr/wp1/logs/env/03_verify_nerfstudio_wp1_20261124_103850.log
for R in "$REF_NS" "$REF_WP1"; do
  if diff <(grep '^WITNESS gsplat.rasterization' "$R") <(grep '^WITNESS gsplat.rasterization' "$VLOG"); then
    echo "WITNESS IDENTICAL to $R ($(grep -c '^WITNESS gsplat.rasterization' "$R") lines)"
  else echo "WITNESS DIFFERS from $R"; exit 3; fi
done
echo "=== $(date -Is) 04 done"
