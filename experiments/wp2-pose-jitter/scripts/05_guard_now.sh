#!/usr/bin/env bash
# P08 queue-level guard (EXPERIMENT_PLAN §10.2 P08): fingerprint of the envs `nerfstudio`, `nerfstudio_wp1` and the shared
# state NOW, compared with the s01 reference logs/env/01_guard_before_20261201_005840.txt (all lines except the comment line),
# plus the WP1 directory witness vs the s00 value. Exit 0 = GUARD OK, 3 = differs.
# The fingerprint() function is copied verbatim from scripts/04_guard_check.sh (s01; itself verbatim from 01_clone_env.sh).
# Why not call 04_guard_check.sh: it rewrites logs/env/04_guard_after_verify_<TS>.txt (s01 evidence) and needs the verify log.
# Usage: bash scripts/05_guard_now.sh LABEL      (writes logs/env/05_guard_<LABEL>_<timestamp>.{txt,log})
set -euo pipefail
LABEL="${1:?LABEL}"
[[ "$LABEL" =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "bad label" >&2; exit 2; }
GUARDED="nerfstudio nerfstudio_wp1"
WS=/home/ryan/ws/vamr/wp2
REF=$WS/logs/env/01_guard_before_20261201_005840.txt
WP1_WITNESS=2770f2f77282a63c0e96ad7f0438f38d76c1dba7111d2e7db717dd54a6ab7fdd
TS=$(date +%Y%m%d_%H%M%S)
NOW=$WS/logs/env/05_guard_${LABEL}_${TS}.txt
exec > >(tee "$WS/logs/env/05_guard_${LABEL}_${TS}.log") 2>&1
source "$HOME/miniforge3/etc/profile.d/conda.sh"
export GIT_OPTIONAL_LOCKS=0       # git status must not refresh the shared nerfstudio repo index (review K4 re2)
export PYTHONDONTWRITEBYTECODE=1   # conda run pip freeze must not write __pycache__ into a guarded env (review K4); output unchanged
# a failing command inside fingerprint() cannot pass silently: its line then differs from the s01 reference -> exit 3
# --- same fingerprint as 01_clone_env.sh / 04_guard_check.sh (copied verbatim) ---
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
# explicit status pre-check of every command fingerprint() uses (review K4 re1): echo $(...) masks exit codes
precheck() {
  local E
  for E in $GUARDED; do
    conda list -n $E --explicit --md5 > /dev/null || { echo "PRECHECK FAILED: conda list -n $E"; return 1; }
    conda run -n $E python -m pip freeze > /dev/null 2>&1 || { echo "PRECHECK FAILED: conda run -n $E pip freeze"; return 1; }
    [[ -d $HOME/miniforge3/envs/$E ]] || { echo "PRECHECK FAILED: env dir $E"; return 1; }
    conda env config vars list -n $E > /dev/null || { echo "PRECHECK FAILED: conda env config vars list -n $E"; return 1; }
  done
  git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio rev-parse HEAD > /dev/null || { echo "PRECHECK FAILED: git rev-parse"; return 1; }
  git -C /home/ryan/ws/vamr/nerfstudio/nerfstudio status --porcelain > /dev/null || { echo "PRECHECK FAILED: git status"; return 1; }
  [[ -d $HOME/.cache/torch_extensions/py38_cu118/gsplat_cuda && -d /home/ryan/ws/vamr/wp1/.torch_extensions ]] \
    || { echo "PRECHECK FAILED: JIT cache dirs"; return 1; }
}
precheck || { echo "=== $(date -Is) 05 done exit=3 (precheck)"; exit 3; }
fingerprint "$NOW"; cat "$NOW"
rc=0
echo "=== guard diff vs $(basename "$REF"):"
if diff <(tail -n +2 "$REF") <(tail -n +2 "$NOW"); then echo "GUARD OK ($LABEL)"; else echo "GUARD DIFFERS ($LABEL)"; rc=3; fi
W=$(cd /home/ryan/ws/vamr/wp1 && find . -printf "%p %s %T@\n" | LC_ALL=C sort | sha256sum | cut -d' ' -f1)
if [[ "$W" == "$WP1_WITNESS" ]]; then echo "WP1 WITNESS OK $W"; else echo "WP1 WITNESS DIFFERS $W != $WP1_WITNESS"; rc=3; fi
echo "=== $(date -Is) 05 done exit=$rc"
exit $rc
