#!/bin/bash
# s03, after the K3 rerun stopped at K2: read-only numbers for the report (no retry, nothing rerun or changed).
# K3 with the unchanged rule, written to checks/K3_after_K2_fail.json (the queue stops at K2 before K3);
# pairwise d over the H-config smokes of attempts b, c and c2 (the rerun); fingerprint of the other results.
set -u
OUT=/data/vamr/wp4v2/outputs
B=/home/ryan/ws/vamr/wp4v2/code/wp4v2_bundle_20261214c
source "$HOME/miniforge3/etc/profile.d/conda.sh" && conda activate nerfstudio_wp2
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$B/Towards_Robuster_3DGS
S=$OUT/smoke/fr1/runs
python - <<'PY'
import json
d = json.load(open("/data/vamr/wp4v2/outputs/checks/K2.json"))
print("K2", "d_ab", d["d_ab"], "d_a_rerun", d["d_a_rerun"], "tol", d["tolerance"], "lr steps", d["lr_trace_steps"],
      "max_rel", d["lr_trace_max_rel"], "complete", d["lr_trace_complete"], "adam_equal", d["adam_pose_equal"], "pass", d["pass"])
PY
python -m robust3dgs.v2.checks k3 --a "$S/fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0" --b "$S/fr1_pose_rot_7p34deg_k0_H_smoke" \
  --rerun "$S/fr1_pose_rot_7p34deg_k0_H_smoke_rerun" --json "$OUT/checks/K3_after_K2_fail.json" | python -c "
import json,sys; t=sys.stdin.read(); j=json.loads(t[:t.rindex('}')+1]); print('K3', 'd_ab', j['d_ab'], 'd_a_rerun', j['d_a_rerun'], 'tol', j['tolerance'], 'lr', j['lr_trace_steps'], j['lr_trace_max_rel'], j['lr_trace_complete'], 'adam_equal', j['adam_pose_equal'], 'pass', j['pass'])"
python - <<'PY'
import itertools, json, os
from robust3dgs.v2 import checks as C
OUT = "/data/vamr/wp4v2/outputs"
roots = {"b": OUT + "/_s03_attempt_b/smoke/fr1/runs", "c": OUT + "/_s03_attempt_c_T003-T005/smoke", "c2": OUT + "/smoke/fr1/runs"}
names = {"H": "fr1_pose_rot_7p34deg_k0_H_smoke", "Hre": "fr1_pose_rot_7p34deg_k0_H_smoke_rerun",
         "HE0": "fr1_pose_rot_7p34deg_k0_HE_smoke_lambda0", "r1H": "fr1_pose_rot_7p34deg_k0_so3hi_exp_linear_smoke_r1ref"}
runs = {}
for att, root in roots.items():
    for lab, n in names.items():
        p = os.path.join(root, n)
        if lab == "r1H" and att != "b":
            p = os.path.join(OUT + "/smoke/fr1/runs", n)       # attempt c's round-1 smoke (T002) is not rerun
            if att == "c2":
                continue
        runs["%s_%s" % (lab, att)] = p
st = {k: C.full_ckpt(v) for k, v in runs.items()}
tb = {k: C.tb_scalars(v) for k, v in runs.items()}
rows = []
for a, b in itertools.combinations(sorted(runs), 2):
    d = C.distance(st[a], st[b], tb[a], tb[b]); rows.append({"a": a, "b": b, **d})
json.dump({"runs": runs, "pairs": rows}, open(OUT + "/checks/K23_pairwise_diag_c2.json", "w"), indent=1)
same = [r["d"] for r in rows if r["a"].split("_")[0] in ("H", "Hre") and r["b"].split("_")[0] in ("H", "Hre")]
he = [r["d"] for r in rows if "HE0" in (r["a"].split("_")[0], r["b"].split("_")[0]) and {r["a"].split("_")[0], r["b"].split("_")[0]} & {"H", "Hre"}]
r1 = [r["d"] for r in rows if "r1H" in (r["a"].split("_")[0], r["b"].split("_")[0]) and {r["a"].split("_")[0], r["b"].split("_")[0]} & {"H", "Hre"}]
for lab, v in (("v2 H vs v2 H (same config)", same), ("HE0 vs v2 H", he), ("round-1 H vs v2 H", r1)):
    print("%-28s n %2d  min %.2e  median %.2e  max %.2e" % (lab, len(v), min(v), sorted(v)[len(v) // 2], max(v)))
for r in rows:
    if r["a"].endswith("_c2") or r["b"].endswith("_c2"):
        print("  %-8s %-8s d %.3e (pose %.3e, loss %.1e)" % (r["a"], r["b"], r["d"], r["pose_max_abs"], r["loss_abs"]))
PY
bash /home/ryan/ws/vamr/wp4v2/scripts/s03_rerun_k3.sh verify
for r in H_smoke H_smoke_rerun HE_smoke_lambda0; do python -c "
import json,sys; d=json.load(open(sys.argv[1])); print(d['run'], 'K1 pass', d['pass'])" "$S/fr1_pose_rot_7p34deg_k0_$r/k1.json"; done
nvidia-smi --query-compute-apps=pid --format=csv,noheader | wc -l
