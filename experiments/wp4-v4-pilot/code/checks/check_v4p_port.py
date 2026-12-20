#!/usr/bin/env python3
"""Regression check of the pilot back-end port (bundle robust3dgs.v4p) against the pilot's CPU reference outputs.

OFFLINE CHECK, scorer side: it reads the reference training poses only to compare centre errors with the stored ones;
it is never part of a method and never runs in the sandbox.  Inputs (all already on disk, nothing recomputed upstream):
  data/tool/outputs/match_cache_v3/<key>/      round-3 gap match cache            -> gap edges
  outputs/loops/match_<scene>.npz              pilot all-pairs loop matches       -> loop edges (L1-L4)
  outputs/loops/{gap,loops}_<scene>_k<k>.npz    reference edges (s03_loops.py)
  outputs/backends/cells_<scene>_k<k>.json      reference jitter ratios and B1 errors (s04_backends.py)
  outputs/backends/explore_rotonly_<scene>_k<k>.json   reference rotation-only drift fit (s06, kappa pinned by a 1e-7 prior)

    PYTHONPATH=<bundle>/Towards_Robuster_3DGS python check_v4p_port.py --pilot <experiments/wp4-v4-pilot> --scene fr1 --k 3
Exit 0 if every comparison is within its tolerance.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

# Tolerances.  Kabsch edges are closed-form: 1e-9.  Refined edges (reproj_all, loops) come out of scipy least_squares, which
# stops at xtol = 1e-8; the reference was computed with another scipy / BLAS (Windows venv), so differences of ~1e-8 are
# expected (first run: 2.4e-8 / 3.7e-8 with identical accepted sets): 1e-6.  Set when the check was first run, before any
# pilot data existed.
TOL_KABSCH = 1e-9
TOL_REFINED = 1e-6
CACHE = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
         "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}
MIXED = {"fr1": "fr1_pose_rot_2deg__pose_trans_3cm", "fr3": "fr3_pose_rot_2deg__pose_trans_3cm"}
YAW_L4 = {"fr1": 0.165, "fr3": 0.0981}


def max_dz(a: dict, b_pairs, b_Z):
    ref = {(int(i), int(j)): Z for (i, j), Z in zip(b_pairs, b_Z)}
    same = set(a) == set(ref)
    d = max((float(np.abs(a[p] - ref[p]).max()) for p in set(a) & set(ref)), default=0.0)
    return same, d, len(a), len(ref)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pilot", type=Path, required=True)
    ap.add_argument("--scene", choices=["fr1", "fr3"], required=True)
    ap.add_argument("--k", type=int, default=3)
    a = ap.parse_args()
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v4p import backend as BE
    from robust3dgs.v4p import edges as ED
    from robust3dgs.v4p import fastpg as F

    sys.path.insert(0, str(PR.bundle_root() / "wp2gen"))
    import v2_pert as VP

    P, T, s, k = a.pilot, a.pilot / "data" / "tool", a.scene, a.k
    res, ok = {}, True

    def check(name, cond, detail):
        nonlocal ok
        ok &= bool(cond)
        res[name] = {"pass": bool(cond), **detail}
        print("%-34s %s  %s" % (name, "PASS" if cond else "FAIL", detail), flush=True)

    cdir = T / "outputs" / "match_cache_v3" / CACHE[s]
    it = json.load(open(cdir / "meta.json"))["inputs"]["intrinsics"]
    K = np.array([[it["fx"], 0, it["cx"]], [0, it["fy"], it["cy"]], [0, 0, 1.0]])
    sid = PR.SCENE_ID[s]
    kab, rep, _ = ED.gap_edges(np.load(str(cdir / "matches.npz"), allow_pickle=False), K, sid, k)
    g = np.load(str(P / "outputs" / "loops" / ("gap_%s_k%d.npz" % (s, k))))
    for v, d in (("kabsch", kab), ("reproj_all", rep)):
        same, dz, n1, n2 = max_dz(d, g[v + "_pairs"], g[v + "_Z"])
        check("gap edges %s" % v, same and dz <= (TOL_KABSCH if v == "kabsch" else TOL_REFINED),
              {"n": n1, "n_ref": n2, "max_abs_dZ": dz})
    nx = np.load(str(T / "data" / "pkg" / s / ("%s_clean" % s) / "train" / "X.npz"), allow_pickle=False)
    n = len(nx["names"])
    zl = np.load(str(P / "outputs" / "loops" / ("match_%s.npz" % s)), allow_pickle=False)
    loops, summ = ED.loop_edges(zl, rep, K, sid, k, n)
    lz = np.load(str(P / "outputs" / "loops" / ("loops_%s_k%d.npz" % (s, k))))
    same, dz, n1, n2 = max_dz(loops, lz["pairs"], lz["Z"])
    check("loop edges (L1-L4)", same and dz <= TOL_REFINED, {"n": n1, "n_ref": n2, "max_abs_dZ": dz})
    # back end on three inputs (reference read here only to compare the stored centre errors)
    G = np.asarray(np.load(str(T / "data" / "pkg" / s / ("%s_clean" % s) / "score" / "heldout.npz"))["G_train"], dtype=np.float64)
    Xs = {"Clean": G.copy(),
          "Mixed": np.asarray(np.load(str(T / "data" / "pkg" / s / ("%s_k%d" % (MIXED[s], k)) / "train" / "X.npz"))["X"], dtype=np.float64),
          "YawL4": VP.perturb_poses("drift_yaw", YAW_L4[s], G)[0]}
    cells = json.load(open(P / "outputs" / "backends" / ("cells_%s_k%d.json" % (s, k))))["cells"]
    rot = json.load(open(P / "outputs" / "backends" / ("explore_rotonly_%s_k%d.json" % (s, k))))["cells"]
    Er, L = ED.as_list(rep), ED.as_list(loops)
    for name, X in Xs.items():
        jt = BE.jitter_test(X, Er)
        rj = cells[name]["jitter_test"]
        dr = max(abs(jt["ratio_trans"] - rj["ratio_trans"]), abs(jt["ratio_rot"] - rj["ratio_rot"]))
        check("%s jitter test" % name, jt["jitter"] == rj["jitter"] and dr <= 1e-6 * max(1.0, rj["ratio_trans"]),
              {"jitter": jt["jitter"], "ratios": [round(jt["ratio_trans"], 3), round(jt["ratio_rot"], 3)], "max_abs_d": dr})
        Y1, _ = BE.b1(X, Er)
        c1 = F.metrics(Y1, G)[0]
        check("%s B1 centre" % name, abs(c1 - cells[name]["B1"]["centre_cm"]) <= 1e-6,
              {"cm": round(c1, 6), "ref": round(cells[name]["B1"]["centre_cm"], 6)})
        w, Xd = BE.fit_rot_drift(X, Er + L)
        dw = float(np.abs(np.degrees(w) - np.array(rot[name]["omega_deg"])).max())
        cd = F.metrics(Xd, G)[0]
        check("%s rot-only drift" % name, dw <= 1e-5 and abs(cd - rot[name]["rot_drift_only"]["centre_cm"]) <= 1e-4,
              {"omega_deg": [round(x, 5) for x in np.degrees(w)], "max_abs_d_omega_deg": dw, "centre_cm": round(cd, 5),
               "ref_centre_cm": round(rot[name]["rot_drift_only"]["centre_cm"], 5)})
    print("ALL PASS" if ok else "SOME CHECK FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
