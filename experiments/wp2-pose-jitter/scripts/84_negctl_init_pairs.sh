#!/usr/bin/env bash
# Negative controls for 83_init_pairs.py (s07 brief item 6; DECISIONS S07-2). CPU only, read-only on all real inputs.
# Tampered copies go to logs/train/init_negctl/; every 83 call here writes (if it wrongly accepted) only to
# logs/train/init_negctl/out_* — never to the real init_pairs.* / init_pairing_check.json.
# Each control must make 83 refuse (exit 1, no output file); the untampered call must exit 0.
# Usage: bash scripts/84_negctl_init_pairs.sh [SCAN_JSON (default logs/train/scan_summary.json)]
set -uo pipefail
WS=/home/ryan/ws/vamr/wp2
cd "$WS" || exit 2
SCAN="${1:-logs/train/scan_summary.json}"
D=logs/train/init_negctl
mkdir -p "$D"
source "$HOME/miniforge3/etc/profile.d/conda.sh"
conda activate nerfstudio_wp2 || exit 2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1
I=init_rot_1deg_d0; C=rot_1deg_d0
# tampered copies: (a) one element of c2w_cv_pert moved by 1 ulp, (b) clean summary with PSNR + 1e-4
python - "$WS" "$D" "$I" "$C" <<'EOF'
import json, os, sys, numpy as np
ws, d, i, c = sys.argv[1:]
z = dict(np.load(os.path.join(ws, "data/conditions", i, "noise.npz")))
z["c2w_cv_pert"] = z["c2w_cv_pert"].copy(); z["c2w_cv_pert"][100, 0, 3] = np.nextafter(z["c2w_cv_pert"][100, 0, 3], np.inf)
np.savez(os.path.join(d, "tampered_%s_noise.npz" % i), **z)
s = json.load(open(os.path.join(ws, "logs/train", c, "summary.json")))
s["unified_PSNR"] = s["unified_PSNR"] + 1e-4
json.dump(s, open(os.path.join(d, "tampered_%s_summary.json" % c), "w"))
EOF
fail=0
run() {  # name, expected exit, extra args...
  local name=$1 want=$2; shift 2
  rm -f "$D/out_${name}".* "$D/out_${name}_check.json"
  python scripts/83_init_pairs.py --scan "$SCAN" --out-prefix "$D/out_${name}" --check-out "$D/out_${name}_check.json" "$@" \
    > "$D/negctl_${name}.txt" 2>&1; local rc=$?
  local wrote=no; [[ -e "$D/out_${name}.json" || -e "$D/out_${name}_check.json" ]] && wrote=yes
  local ok=FAIL; [[ $rc -eq $want ]] && { [[ $want -eq 0 && $wrote == yes ]] || [[ $want -ne 0 && $wrote == no ]]; } && ok=OK
  [[ $ok == OK ]] || fail=1
  printf "%-28s exit=%d want=%d wrote=%s %s\n" "$name" "$rc" "$want" "$wrote" "$ok" | tee -a "$D/negctl_summary.txt"
}
: > "$D/negctl_summary.txt"
run untampered            0
run pose_1ulp             1 --npz-override "$I=$D/tampered_${I}_noise.npz"
run pose_other_draw       1 --npz-override "$I=data/conditions/rot_1deg_d1/noise.npz"
run pair_wrong_draw       1 --pair-override "$I=rot_1deg_d1"
run pair_wrong_level      1 --pair-override "$I=rot_0p5deg_d0"
run pair_self_clean_init  1 --pair-override "$I=init_trn_4cm_d0"
run summary_psnr_1e-4     1 --summary-override "$C=$D/tampered_${C}_summary.json"
echo "negctl result: $([[ $fail -eq 0 ]] && echo ALL OK || echo FAILURES)" | tee -a "$D/negctl_summary.txt"
exit $fail
