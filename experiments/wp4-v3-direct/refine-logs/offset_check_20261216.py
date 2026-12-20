"""Read-only check for WP4_v3_Plan.md §0 (run on tool, 2026-12-16):

    ssh tool 'source ~/miniforge3/etc/profile.d/conda.sh; conda activate nerfstudio_wp2; python -' < offset_check_20261216.py

For the 48 H / HE confirmation models of WP4 v2 (fr1 / fr3, k1 / k2, six conditions) it reads the SE(3) alignment A
(optimised training cameras -> clean training cameras) stored by the v2 scorer and prints, per condition:
  * displacement of the trajectory centroid removed by A (cm): |c - A^-1 c|, c = mean clean training centre
  * rotation angle of A (deg)
  * ATE of the input and of the optimised cameras after that alignment (cm), mean camera-centre movement (cm)
It also prints the input error of the first training frame of the pose conditions and the condition folders that
already use the seeds k3, k4, k5.  Nothing is written.
"""
import collections
import glob
import json
import os

import numpy as np

VA = "/data/vamr-va/vamr/wp2v2/data/"
SCENE = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
ANY_POSE_COND = {"fr1": "fr1_pose_rot_7p34deg_k1", "fr3": "fr3_pose_rot_4p44deg_k1"}   # only for c2w_clean
FIRST_FRAME = ("7p34deg_k1", "7p46cm_k1", "4p44deg_k1", "12p6cm_k1", "1p62pct", "0p165degpm", "1p15pct", "0p0981degpm")


def angle_deg(R):
    return float(np.degrees(np.arccos(np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0))))


centroid = {}
for s, d in SCENE.items():
    z = np.load(VA + d + "/conditions/" + ANY_POSE_COND[s] + "/pert.npz")
    centroid[s] = z["c2w_clean"][:, :3, 3].mean(0)

os.chdir("/home/ryan/ws/vamr/wp4v2")
rows = collections.defaultdict(list)
for f in sorted(glob.glob("outputs/fr*/runs/fr*_k[12]_*/eval_v2/val_record.json")):
    run = f.split("/")[3]
    parts = run.split("_")
    if parts[-1] not in ("H", "HE"):
        continue
    scene = parts[0]
    kind = parts[1] + ("_" + parts[2] if parts[1] in ("pose", "drift") else "")
    rec = json.load(open(f))
    A = np.array(rec["alignment"]["A"])
    Ai = np.linalg.inv(A)
    c = centroid[scene]
    shift = float(np.linalg.norm(c - (Ai[:3, :3] @ c + Ai[:3, 3]))) * 100.0
    tr = rec["trajectory"]
    rows[kind].append((scene, shift, angle_deg(A[:3, :3]), tr["before"]["ate_cm"], tr["after"]["ate_cm"],
                       tr["after"]["move_cm"]["mean"]))

for kind, v in rows.items():
    a = np.array([x[1:] for x in v], dtype=float)
    print("%-12s n=%d  centroid shift %.2f-%.2f cm | rotation %.2f-%.2f deg | ATE input %.2f-%.2f cm | "
          "ATE optimised %.2f-%.2f cm | centre movement %.2f-%.2f cm"
          % (kind, len(v), a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max(), a[:, 2].min(), a[:, 2].max(),
             a[:, 3].min(), a[:, 3].max(), a[:, 4].min(), a[:, 4].max()))

for s, d in SCENE.items():
    for cd in sorted(glob.glob(VA + d + "/conditions/*")):
        b = os.path.basename(cd)
        if not any(t in b for t in FIRST_FRAME):
            continue
        z = np.load(cd + "/pert.npz")
        X, Q = z["c2w_input"][0], z["c2w_clean"][0]
        print("first training frame  %-32s centre %.3f cm  rotation %.3f deg"
              % (b, float(np.linalg.norm(X[:3, 3] - Q[:3, 3])) * 100.0, angle_deg(Q[:3, :3].T @ X[:3, :3])))

used = collections.Counter()
for root in (VA, "/data/vamr/wp2v2/data/", "/data/vamr/wp4v2/outputs/vamr/wp2v2/data/"):
    for cd in glob.glob(root + "*/*/*_k[345]"):
        used[os.path.basename(cd)] += 1
print("condition folders with k3-k5:", dict(used))
