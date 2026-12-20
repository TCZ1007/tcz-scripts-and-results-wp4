#!/usr/bin/env bash
# Negative controls for 81_summarize_scan.py (s05 brief item 4). Each tampered summary copy must be REFUSED (exit 1).
# Usage: bash scripts/82_negctl_summarize.sh RUN   (RUN = a finished perturbed run). Writes only logs/train/scan_negctl/.
set -uo pipefail
RUN="${1:?usage: $0 RUN}"
WS=/home/ryan/ws/vamr/wp2
cd "$WS" || exit 2
D=logs/train/scan_negctl
mkdir -p "$D"
S=logs/train/$RUN/summary.json
fail=0
mk() {  # name python-expression-on-d
  python3 - "$S" "$D/$1.json" "$2" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1])); exec(sys.argv[3]); json.dump(d, open(sys.argv[2], "w"), indent=1)
EOF
}
mk psnr_plus_0p1 'd["unified_PSNR"] += 0.1'
mk depthL1_plus_0p01 'd["depth"]["frame_mean_L1"] += 0.01'
mk dpx_times_1p01 'd["noise_measured"]["d_px"]["d_px_mean"] *= 1.01'
mk checks_false 'd["all_checks_pass"] = False'
mk level_wrong 'd["condition"]["level"] *= 2'
for n in psnr_plus_0p1 depthL1_plus_0p01 dpx_times_1p01 checks_false level_wrong; do
  python3 scripts/81_summarize_scan.py --runs "E0,$RUN" --summary-override "$RUN=$D/$n.json" \
      --out-prefix "$D/should_not_exist_$n" > "$D/$n.out" 2>&1; rc=$?
  if [[ $rc -eq 1 && ! -e "$D/should_not_exist_$n.json" ]]; then echo "NEGCTL $n: detected (exit 1): $(grep -m1 -v REFUSED "$D/$n.out")"
  else echo "NEGCTL $n: NOT DETECTED (exit $rc)"; fail=1; fi
done
python3 scripts/81_summarize_scan.py --runs "E0,$RUN" --out-prefix "$D/untampered" > "$D/untampered.out" 2>&1; rc=$?
[[ $rc -eq 0 ]] && echo "POSCTL untampered: exit 0" || { echo "POSCTL untampered: exit $rc"; fail=1; }
echo "negctl done fail=$fail"
exit $fail
