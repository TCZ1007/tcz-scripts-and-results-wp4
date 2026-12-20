#!/usr/bin/env bash
# WP2 v2 s04 guard snapshot (brief s04 pass criterion 7; s04, 2026-12-02). CPU only, read-only.
#   bash scripts/s04_05_guard.sh <tag>        -> logs/env/s04_guard_<tag>_<host>_<ts>.log
# Records: GPU compute processes (tool: all GPUs; va: physical GPUs 6 and 7 only, host from the workspace path), our
# python processes that loaded gsplat, sha256 of the part-A products (split/norm/levels/views + locks, check_data, undist,
# and a digest over every file of data/ except s05's selftest_xhost and non-clean production conditions), of the part-A
# scripts, and the nerfstudio repo HEAD + porcelain line count. Two snapshots show the state at two instants; they do not
# prove that no GPU process ran in between (each run_cpu.sh log records GPU apps before/after every CPU step).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; WS="$(dirname "$HERE")"; cd "$WS" || exit 2
TAG=${1:?tag}; TS=$(date +%Y%m%d_%H%M%S); H=$(hostname); mkdir -p logs/env
OUT="logs/env/s04_guard_${TAG}_${H}_${TS}.log"
{
  echo "# s04 guard $TAG host=$H ws=$WS time=$(date -Is)"
  case "$WS" in                              # host from the workspace path; va: query physical GPUs 6 and 7 only
    /mnt/public/users/va/vamr/wp2v2)
      echo "gpu_compute_apps(-i 6,7): [$(nvidia-smi -i 6,7 --query-compute-apps=gpu_bus_id,pid,process_name,used_memory --format=csv,noheader 2>&1 | tr '\n' ';')]" ;;
    *)
      echo "gpu_compute_apps(all): [$(nvidia-smi --query-compute-apps=gpu_bus_id,pid,process_name,used_memory --format=csv,noheader 2>&1 | tr '\n' ';')]" ;;
  esac
  n=0; for p in $(pgrep -u "$(id -u)" python 2>/dev/null); do
    if grep -q gsplat "/proc/$p/maps" 2>/dev/null; then echo "gsplat_process pid=$p $(tr '\0' ' ' < /proc/$p/cmdline | head -c 200)"; n=$((n+1)); fi
  done; echo "gsplat_processes=$n"
  echo "nerfstudio_head=$(git -C "$(dirname "$WS")/nerfstudio/nerfstudio" rev-parse HEAD) porcelain_lines=$(git -C "$(dirname "$WS")/nerfstudio/nerfstudio" status --porcelain | wc -l)"
  echo "# part-A products"
  for d in data/fr1_desk data/fr3_long_office_household; do
    for f in split.json SPLIT_v2.txt views.json split.lock.json norm.json levels.json levels.lock.json check_data.json undist.json; do
      [ -f "$d/$f" ] && sha256sum "$d/$f"
    done
    [ -d "$d/conditions" ] && echo "conditions_tree $d $(find "$d/conditions" -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1) n=$(find "$d/conditions" -type f | wc -l)"
  done
  echo "# part-A data tree (every file under data/ except data/<scene>/selftest_xhost/ (s05) and production conditions"
  echo "# other than <scene>_clean, which later steps add): sorted path + sha256, digest of the list"
  find data -type f -print0 | LC_ALL=C sort -z | grep -zv '/selftest_xhost/' \
    | grep -zEv '^data/[^/]+/conditions/[^/]+/' | xargs -0 -r sha256sum > "logs/env/.s04_guard_data_${TAG}_${H}_${TS}.sha256"
  find data -type f -path '*/conditions/*_clean/*' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum \
    >> "logs/env/.s04_guard_data_${TAG}_${H}_${TS}.sha256"
  echo "data_tree_files=$(wc -l < "logs/env/.s04_guard_data_${TAG}_${H}_${TS}.sha256") data_tree_digest=$(sha256sum < "logs/env/.s04_guard_data_${TAG}_${H}_${TS}.sha256" | cut -d' ' -f1)"
  echo "# part-A scripts"
  for f in scripts/v2_common.py scripts/v2_pert.py scripts/v2_cond.py scripts/tum_lib.py scripts/run_cpu.sh scripts/s03_*.py scripts/s03_*.sh scripts/tests/test_offline.py; do
    [ -f "$f" ] && sha256sum "$f"
  done
} > "$OUT" 2>&1
cat "$OUT"
echo "log: $OUT"
