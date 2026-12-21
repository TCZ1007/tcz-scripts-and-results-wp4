"""GT-leak test of B3 (diagnostic, outside any method; post-hoc, requested by the user 2026-12-21).

Part A (evaluation side, reads the reference): distance of each k4/k5 package input X and B3 output Y to the reference
poses of the training frames (score/heldout.npz of the N cell), and whether X equals the reference.
Part B (counterfactual swaps, same bundle code, outside the sandbox): B3 on packages whose label and poses disagree:
  T1  label/name 'clean', poses = Mixed k4 X       -> must find jitter (ratios equal to Mixed k4's sandboxed solve)
  T2  label/name 'mixed k4', poses = Clean X       -> must find no jitter, Y = X (ratios equal to Clean k4's)
  T3  Clean poses, manifest relabelled pose_rot L5 -> identical to Clean k4's sandboxed solve
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

PKG = Path(os.environ["PKG"])
OUT = Path(os.environ["OUT"])
PY = os.environ["PY"]
WORK = Path(os.environ["WP4V4P"]) / "leaktest"

from robust3dgs.v3 import match_v3 as MV  # noqa: E402

ROLES = {"fr1": {"rot": "fr1_pose_rot_7p34deg_k{k}", "trans": "fr1_pose_trans_7p46cm_k{k}",
                 "mixed": "fr1_pose_rot_2deg__pose_trans_3cm_k{k}", "clean": "fr1_clean", "exposure": "fr1_exposure_1p27ev_k{k}",
                 "scale": "fr1_drift_scale_1p62pct", "yaw": "fr1_drift_yaw_0p165degpm", "blur": "fr1_blur_0p032s"},
         "fr3": {"rot": "fr3_pose_rot_4p44deg_k{k}", "trans": "fr3_pose_trans_12p6cm_k{k}",
                 "mixed": "fr3_pose_rot_2deg__pose_trans_3cm_k{k}", "clean": "fr3_clean", "exposure": "fr3_exposure_1p19ev_k{k}",
                 "scale": "fr3_drift_scale_1p15pct", "yaw": "fr3_drift_yaw_0p0981degpm", "blur": "fr3_blur_0p0321s"}}


def rot_deg(Ra, Rb):
    c = (np.trace(np.einsum("nji,njk->nik", Ra, Rb), axis1=1, axis2=2) - 1.0) / 2.0
    return np.degrees(np.arccos(np.clip(c, -1.0, 1.0)))


def err(P, G):
    dc = np.linalg.norm(P[:, :3, 3] - G[:, :3, 3], axis=1)
    return 100.0 * float(np.sqrt((dc ** 2).mean())), float(np.sqrt((rot_deg(P[:, :3, :3], G[:, :3, :3]) ** 2).mean()))


def load_X(s, cell):
    z = np.load(str(PKG / s / cell / "train" / "X.npz"))
    return np.asarray(z["X"], dtype=np.float64), [str(x) for x in z["names"]]


def reference(s, cell, names):
    """reference poses of the training frames from the N cell's score package (evaluation side)."""
    h = np.load(str(PKG / s / cell / "score" / "heldout.npz"), allow_pickle=False)
    keys = list(h.keys())
    gk = [k for k in keys if "train" in k.lower() and ("G" in k or "pose" in k.lower())]
    nk = [k for k in keys if "train" in k.lower() and "name" in k.lower()]
    G = np.asarray(h[gk[0]], dtype=np.float64)
    if nk:
        hn = [str(x) for x in h[nk[0]]]
        idx = [hn.index(n) for n in names]
        G = G[idx]
    return G, keys, gk, nk


print("=== Part A: input X and B3 output Y vs the reference poses of the training frames (cm RMS / deg RMS)")
for s in ("fr1", "fr3"):
    Xc, names_c = load_X(s, ROLES[s]["clean"])
    G, keys, gk, nk = reference(s, ROLES[s]["clean"], names_c)
    print(s, "heldout.npz keys:", keys, "-> reference from", gk, "names from", nk)
    print(s, "Clean X vs reference: %.6f cm / %.6f deg; bit-identical: %s" % (*err(Xc, G), bool(np.array_equal(Xc, G))))
    for k in (4, 5):
        for role, pat in ROLES[s].items():
            cell = pat.format(k=k)
            X, names = load_X(s, cell)
            assert names == names_c
            yd = OUT / s / "traj" / ("%s_b3" % (cell if "_k" in cell[-4:] else "%s_k%d" % (cell, k)))
            Y = np.asarray(np.load(str(yd / "Y.npz"))["Y"], dtype=np.float64)
            ex, ey = err(X, G), err(Y, G)
            print("  k%d %-8s X: %6.2f cm %5.2f deg | B3 Y: %6.2f cm %5.2f deg | Y==X %-5s | X==Clean X %s"
                  % (k, role, ex[0], ex[1], ey[0], ey[1], bool(np.array_equal(Y, X)), bool(np.array_equal(X, Xc))))

print("\n=== Part B: counterfactual swaps (B3, k=4, same code as the sandboxed solves)")
if WORK.exists():
    shutil.rmtree(WORK)
WORK.mkdir(parents=True)


def make_pkg(dst_cell_dir: Path, src_cell: str, s: str, x_from: str = None, relabel: dict = None):
    tr = dst_cell_dir / "train"
    shutil.copytree(PKG / s / src_cell / "train", tr)
    tr.chmod(0o755)
    for f in tr.iterdir():
        f.chmod(0o644)
    if x_from:
        shutil.copyfile(PKG / s / x_from / "train" / "X.npz", tr / "X.npz")
    if relabel:
        m = json.loads((tr / "PKG_MANIFEST.json").read_text())
        m.update(relabel)
        (tr / "PKG_MANIFEST.json").write_text(json.dumps(m, indent=1))
    return tr


def run_b3(s, tr: Path, tag: str):
    pool = PKG / s / "frames_train"
    key = MV.cache_key(MV.cache_inputs(tr, pool, s))
    cache = OUT / "match_cache_v3" / key
    out = WORK / ("out_" + tag)
    out.mkdir()
    r = subprocess.run([PY, "-m", "robust3dgs.v4p.solve_v4p", "solve", "--mode", "b3", "--scene", s, "--k", "4",
                        "--pkg", str(tr), "--pool", str(pool), "--cache", str(cache), "--out", str(out)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(tag, "FAILED", r.stdout[-800:], r.stderr[-1500:])
        return None
    return json.loads((out / "solve_record.json").read_text())


def sandboxed(s, cell):
    return json.loads((OUT / s / "traj" / ("%s_b3" % cell) / "solve_record.json").read_text())


for s in ("fr1", "fr3"):
    clean, mixed = ROLES[s]["clean"], ROLES[s]["mixed"].format(k=4)
    tests = [("T1_%s" % s, make_pkg(WORK / ("T1_" + s) / clean, clean, s, x_from=mixed), sandboxed(s, mixed),
              "label clean, poses Mixed k4"),
             ("T2_%s" % s, make_pkg(WORK / ("T2_" + s) / mixed, mixed, s, x_from=clean), sandboxed(s, clean + "_k4"),
              "label Mixed k4, poses Clean")]
    if s == "fr1":
        tests.append(("T3_fr1", make_pkg(WORK / "T3_fr1" / "fr1_pose_rot_7p34deg_k4", clean, s,
                                         relabel={"cell": "fr1_pose_rot_7p34deg_k4", "kinds": ["pose_rot"], "levels": [7.34],
                                                  "data_seed_k": 4}),
                      sandboxed(s, clean + "_k4"), "Clean poses, manifest says pose_rot L5 k4"))
    for tag, tr, ref, desc in tests:
        rec = run_b3(s, tr, tag)
        if rec is None:
            continue
        jt, jr = rec["jitter_test"], ref["jitter_test"]
        same = (jt["ratio_trans"] == jr["ratio_trans"] and jt["ratio_rot"] == jr["ratio_rot"] and jt["jitter"] == jr["jitter"]
                and rec["Y_sha256"] == ref["Y_sha256"])
        print("%-7s %-44s jitter=%-5s ratios %.2f / %.2f  Y==X %-5s | equals the sandboxed solve of the pose source: %s"
              % (tag, desc, jt["jitter"], jt["ratio_trans"], jt["ratio_rot"], rec["Y_equals_X"], same))
