#!/usr/bin/env bash
# wp2-replica copy (s03, 2026-12-05; changed vs v2 only: va workspace, slots va_gpu6/7 only; EXPERIMENT_PLAN §8, §9).
# WP2 v2 per-slot gsplat JIT cache (EXPERIMENT_PLAN §3.5, S02-9; s04, 2026-12-02; run in s05, once per slot).
#   bash scripts/s04_15_jit_warm.sh <slot>          slot = va_gpu6 | va_gpu7 (wp2-replica; v2 also had tool_gpu0)
# Cold-compiles gsplat into <ws>/.torch_extensions/<slot> (TORCH_EXTENSIONS_DIR set for this process only, after
# `conda activate`, the env is not changed), then imports it a second time and requires a cache hit (no compile message,
# same .so sha256 and mtime). Writes logs/env/jit_<slot>.json (read by every run's pre/post check) and
# logs/env/jit_<slot>_<ts>.log. Refuses if the slot cache already exists (cold compile once; compile time reported apart).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS" || exit 2
SLOT="${1:?slot}"
case "$SLOT" in va_gpu6) PHYS=6; SH=va ;; va_gpu7) PHYS=7; SH=va ;; *) echo "unknown slot" >&2; exit 2 ;; esac
case "$WS" in /mnt/public/users/va/vamr/wp2replica) HOST=va ;; *) echo "unknown workspace" >&2; exit 2 ;; esac
[[ "$SH" == "$HOST" ]] || { echo "slot $SLOT belongs to $SH, this host is $HOST" >&2; exit 2; }
TS=$(date +%Y%m%d_%H%M%S); mkdir -p logs/env; LOG="logs/env/jit_${SLOT}_${TS}.log"
REC="logs/env/jit_${SLOT}.json"
[[ ! -e "$REC" ]] || { echo "$REC exists (slot already compiled)" >&2; exit 2; }
DIR="$WS/.torch_extensions/$SLOT"
[[ ! -e "$DIR" ]] || { echo "$DIR exists; remove it only on purpose (cold compile once)" >&2; exit 2; }
exec 9>"$WS/.slot_${SLOT}.lock"; flock -n 9 || { echo "slot busy" >&2; exit 2; }
(
  export CUDA_VISIBLE_DEVICES=$PHYS
  source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2 || exit 2
  [[ "${CUDA_VISIBLE_DEVICES:-}" == "$PHYS" ]] || { echo "CVD changed by guard"; exit 2; }
  export TORCH_EXTENSIONS_DIR="$DIR" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
  mkdir -p "$DIR"
  echo "=== $(date -Is) host=$(hostname) slot=$SLOT CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES TORCH_EXTENSIONS_DIR=$TORCH_EXTENSIONS_DIR nvcc=$(command -v nvcc)"
  nvcc --version | tail -2
  t0=$(date +%s.%N)
  python -c "import gsplat, gsplat.cuda._backend as b; assert b._C is not None, 'gsplat _C missing'; print('gsplat', gsplat.__version__)" </dev/null 2>&1 | tee "$LOG.cold"
  ps=("${PIPESTATUS[@]}"); rc1=${ps[0]}; tc1=${ps[1]}; t1=$(date +%s.%N)
  [[ $tc1 -eq 0 ]] || { echo "tee failed"; exit 3; }
  SO="$DIR/gsplat_cuda/gsplat_cuda.so"
  [[ $rc1 -eq 0 && -f "$SO" ]] || { echo "cold compile failed rc=$rc1"; exit 3; }
  SHA1=$(sha256sum "$SO" | cut -d' ' -f1); MT1=$(python -c "import os;print(os.stat('$SO').st_mtime_ns)")
  python -c "import gsplat.cuda._backend as b; assert b._C is not None; print('second import ok')" </dev/null 2>&1 | tee "$LOG.warm"
  ps=("${PIPESTATUS[@]}"); rc2=${ps[0]}; tc2=${ps[1]}
  [[ $tc2 -eq 0 ]] || { echo "tee failed"; exit 3; }
  SHA2=$(sha256sum "$SO" | cut -d' ' -f1); MT2=$(python -c "import os;print(os.stat('$SO').st_mtime_ns)")
  HIT=false
  if [[ $rc2 -eq 0 && "$SHA1" == "$SHA2" && "$MT1" == "$MT2" ]] && ! grep -q "gsplat: Setting up CUDA" "$LOG.warm"; then HIT=true; fi
  python - "$REC" "$SLOT" "$PHYS" "$SHA1" "$MT1" "$t0" "$t1" "$HIT" "$(hostname)" <<'EOF'
import json, sys, time
rec, slot, phys, sha, mt, t0, t1, hit, hn = sys.argv[1:]
d = {"slot": slot, "physical_gpu": int(phys), "so_sha256": sha, "so_mtime_ns": int(mt), "cold_compile_wall_s": round(float(t1) - float(t0), 1),
     "second_import_cache_hit": hit == "true", "ok": hit == "true", "hostname": hn, "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
     "note": "compile time is reported apart from run times (plan §3.5)"}
import os
json.dump(d, open(rec + ".tmp", "w"), indent=1)
os.replace(rec + ".tmp", rec)
print(json.dumps(d, indent=1))
EOF
  [[ "$HIT" == true ]] || exit 4
) 2>&1 | tee "$LOG"
ps=("${PIPESTATUS[@]}")
[[ ${ps[1]} -eq 0 ]] || { echo "log tee failed" >&2; exit 3; }
exit "${ps[0]}"
