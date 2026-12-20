#!/bin/bash
# s03, after the queue stopped at K3: run the read-only checks the queue did not reach (R0) and collect K1 / RS / timing
# facts into $OUT/checks/ (CPU only, nothing retrained).  Usage on tool: bash s03_postchecks.sh
set -u
OUT=/data/vamr/wp4v2/outputs
B=/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214c
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
mkdir -p "$OUT/checks"
echo "--- R0 check (v2 H fr1_clean k0 30000 vs v2 re-score of round-1 H), same call as the queue gate"
python -m robust3dgs.v2.checks r0 --new "$OUT/fr1/runs/fr1_clean_k0_H/eval_v2" --ref "$OUT/e1/fr1/fr1_clean_k0_so3hi_exp_linear/eval_v2" \
  --json "$OUT/checks/R0.json" | tail -12
echo "--- K3 diagnostic on the attempt-b smokes (same training code; bundle b = c except calib_lambda.py)"
A=$OUT/_s03_attempt_b/smoke/fr1/runs
python -m robust3dgs.v2.checks k3 --a "$A/fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0" --b "$A/fr1_pose_rot_7p34deg_k0_H_smoke" \
  --rerun "$A/fr1_pose_rot_7p34deg_k0_H_smoke_rerun" --json "$OUT/checks/K3_diag_attempt_b.json" | tail -1
python -m robust3dgs.v2.checks k2 --a "$A/fr1_pose_rot_7p34deg_k0_H_smoke" --b "$A/fr1_pose_rot_7p34deg_k0_so3hi_exp_linear_smoke_r1ref" \
  --rerun "$A/fr1_pose_rot_7p34deg_k0_H_smoke_rerun" --json "$OUT/checks/K2_diag_attempt_b.json" | tail -1
echo "--- pairwise d over the six H-config smokes (attempt b and c: v2 H, v2 H rerun, v2 HE lambda0, round-1 H)"
python - <<'PY'
import itertools, json, os
from robust3dgs.v2 import checks as C
OUT = "/data/vamr/wp4v2/outputs"
runs = {}
for att, root in (("c", OUT + "/smoke/fr1/runs"), ("b", OUT + "/_s03_attempt_b/smoke/fr1/runs")):
    for lab, name in (("H", "fr1_pose_rot_7p34deg_k0_H_smoke"), ("Hre", "fr1_pose_rot_7p34deg_k0_H_smoke_rerun"),
                      ("HE0", "fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0"), ("r1H", "fr1_pose_rot_7p34deg_k0_so3hi_exp_linear_smoke_r1ref")):
        runs["%s_%s" % (lab, att)] = os.path.join(root, name)
st = {k: C.full_ckpt(v) for k, v in runs.items()}
tb = {k: C.tb_scalars(v) for k, v in runs.items()}
rows = []
for a, b in itertools.combinations(sorted(runs), 2):
    d = C.distance(st[a], st[b], tb[a], tb[b])
    rows.append({"a": a, "b": b, **d})
    print("%-8s %-8s pose_max_abs %.3e  loss_abs %.3e  d %.3e" % (a, b, d["pose_max_abs"], d["loss_abs"], d["d"]))
json.dump({"runs": runs, "pairs": rows}, open(OUT + "/checks/K23_pairwise_diag.json", "w"), indent=1)
PY
echo "--- K1 of the 14 smokes"
for f in "$OUT"/smoke/fr1/runs/*/k1.json; do python -c "
import json,sys; d=json.load(open(sys.argv[1])); e=d.get('epipolar'); print('%-55s pass %s exit_ok %s loss %s lr %s (worst %.1e) cam %s dof %s epi %s exports %d snaps %s' % (d['run'], d['pass'], d['exit_ok'], d['losses']['pass'], d['lr']['pass'], d['lr'].get('worst_rel') or 0, d['train_camera_check'], d.get('dof'), e, len(d['exports']), len(d.get('snapshots') or [])))" "$f"; done
ls "$OUT"/smoke/fr1/runs/
echo "--- lambda"
python -c "
import json; l=json.load(open('$OUT/lambda/lambda_calib.json')); print({k: l[k] for k in ('lambda','median_g_base','median_g_E','draws','diagnostic_ij','time','slim_sha256','cache_sha256')})"
echo "--- RS summary"
python -c "
import json; s=json.load(open('$OUT/e1/fr1/fr1_clean_k0_so3hi_exp_linear/eval_v2/val_summary.json')); print(json.dumps(s, indent=1)[:2500])"
