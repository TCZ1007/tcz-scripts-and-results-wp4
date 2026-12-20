#!/bin/bash
# s06 reproduction report (plan §3.5 / §4.5 item 4, DECISIONS B2/B3): new v2 `fixed` / `H` k1 runs of the confirmation vs
# the v2 re-scores (s05, E1) of WP2 `fixed` k1 and round-1 H (`so3hi_exp_linear`) k1, same cell and seed.
# Same check as R0/R0b (robust3dgs.v2.checks r0): |dP11| <= 0.20 dB (fr1) / 0.35 dB (fr3), |dATE| <= 0.2 cm, |dcov| <= 1 pp.
# Report only, no consequence.  CPU only.  Usage on tool:  bash /home/ryan/ws/vamr/wp4v2/scripts/s06_repro.sh
set -u
W=/home/ryan/ws/vamr/wp4v2
O=$W/outputs
B=$W/code/wp4v2_bundle_20261214d
export PYTHONDONTWRITEBYTECODE=1 CUDA_VISIBLE_DEVICES=""
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio_wp2 || exit 2
export PYTHONPATH=$B/Towards_Robuster_3DGS
D=$O/checks/s06_repro
mkdir -p "$D"
declare -A CONDS=(
  [fr1]="fr1_clean fr1_pose_rot_7p34deg fr1_pose_trans_7p46cm fr1_drift_scale_1p62pct fr1_drift_yaw_0p165degpm fr1_exposure_1p27ev"
  [fr3]="fr3_clean fr3_pose_rot_4p44deg fr3_pose_trans_12p6cm fr3_drift_scale_1p15pct fr3_drift_yaw_0p0981degpm fr3_exposure_1p19ev")
declare -A TOL=([fr1]=0.20 [fr3]=0.35)
bad=0
for sc in fr1 fr3; do
  for c in ${CONDS[$sc]}; do
    for pair in "fixed:fixed" "H:so3hi_exp_linear"; do
      new=${pair%%:*}; ref=${pair##*:}
      nd=$O/$sc/runs/${c}_k1_$new/eval_v2
      rd=$O/e1/$sc/${c}_k1_$ref/eval_v2
      j=$D/${c}_k1_$new.json
      python -m robust3dgs.v2.checks r0 --new "$nd" --ref "$rd" --tol-db "${TOL[$sc]}" --json "$j.raw" > "$j.log" 2>&1 || true
      python - "$j.raw" "$j" "$nd" "$rd" "$sc" "$c" "$new" <<'EOF' || bad=$((bad+1))
import json, sys
raw, out, nd, rd, sc, c, new = sys.argv[1:]
res = json.load(open(raw))
res.update({"scene": sc, "cond": c, "k": 1, "method": new, "new_eval": nd, "ref_eval": rd})
json.dump(res, open(out, "w"), indent=1)
print("%s %-28s %-5s dP11 %+.3f dB  dATE %+.3f cm  dcov %+.2f pp  %s" % (sc, c, new, res["diff"]["P11_db"], res["diff"]["ATE_cm"],
      res["diff"]["coverage_pp"], "PASS" if res["pass"] else "OUTSIDE"))
EOF
    done
  done
done
python - "$D" <<'EOF'
import glob, json, os, sys
d = sys.argv[1]
rows = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(d, "*_k1_*.json")))]
json.dump({"note": "reproduction report, report only (plan §3.5, DECISIONS B2)", "n": len(rows),
           "n_pass": sum(r["pass"] for r in rows), "rows": rows}, open(os.path.join(os.path.dirname(d), "s06_repro.json"), "w"), indent=1)
print("s06_repro.json: %d comparisons, %d within tolerance" % (len(rows), sum(r["pass"] for r in rows)))
EOF
echo "missing/failed comparisons: $bad"
