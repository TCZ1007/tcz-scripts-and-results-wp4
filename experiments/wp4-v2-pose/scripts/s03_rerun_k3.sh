#!/bin/bash
# s03, user decision on K3 ("重跑 3 个 smoke 再判"): move T003-T005 (v2 H, v2 H rerun, v2 HE lambda*w=0) and the K2/K3
# check files aside (nothing deleted), fingerprint every other s03 result, then restart the unchanged s03 queue on bundle c:
# it reruns only the three missing rows and then the unchanged gate (K2, K3, R0).
# Usage on tool: bash s03_rerun_k3.sh   (afterwards: bash s03_rerun_k3.sh verify)
set -euo pipefail
OUT=/data/vamr/wp4v2/outputs
A=$OUT/_s03_attempt_c_T003-T005
FP=/home/ryan/ws/vamr/wp4v2/logs/env/s03_k3rerun_fingerprint
fingerprint() {   # results that must not change: cache, prep, lambda, RS, R0, K1 + eval of the other 11 smokes
  cd "$OUT" && find -H match_cache prep lambda e1 fr1/runs/fr1_clean_k0_H/eval_v2 fr1/runs/fr1_clean_k0_H/cost.json \
    smoke/fr1/runs -type f \( -name '*.json' -o -name '*.npz' \) \
    ! -path '*_H_smoke/*' ! -path '*_H_smoke_rerun/*' ! -path '*_HE_smoke_lambda0/*' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum
}
if [ "${1:-}" = verify ]; then
  fingerprint > "$FP.after.txt"
  if diff -q "$FP.before.txt" "$FP.after.txt" >/dev/null; then echo "UNCHANGED: $(wc -l < "$FP.before.txt") result files identical before/after the rerun"
  else echo "CHANGED:"; diff "$FP.before.txt" "$FP.after.txt" | head -20; fi
  exit 0
fi
tmux has-session -t wp4v2_s03 2>/dev/null && { echo "queue tmux session still running"; exit 1; }
[ -e "$A" ] && { echo "$A exists"; exit 1; }
fingerprint > "$FP.before.txt"; echo "fingerprint: $(wc -l < "$FP.before.txt") files"
mkdir -p "$A/smoke" "$A/logs" "$A/checks"
for r in fr1_pose_rot_7p34deg_k0_H_smoke fr1_pose_rot_7p34deg_k0_H_smoke_rerun fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0; do
  mv "$OUT/smoke/fr1/runs/$r" "$A/smoke/"; echo "moved smoke $r"
done
mv "$OUT"/logs/s03_T00[345]_*.log "$A/logs/"
mv "$OUT/checks/K2.json" "$OUT/checks/K3.json" "$A/checks/"
echo "$(date '+%F %T %Z') T003-T005 + K2/K3 of attempt c moved aside (user decision: rerun 3 smokes, rule unchanged)" | tee "$A/MOVED.txt"
B=wp4v2_bundle_20261214c bash /home/ryan/ws/vamr/wp4v2/scripts/s03_start.sh
