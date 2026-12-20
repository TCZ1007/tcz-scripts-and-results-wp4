#!/usr/bin/env python3
"""Real loop-closure edges for the training frames (FROZEN_RULES_v4_pose.md, section 2).  The method part reads no reference
pose.  The reference is read only at the very end, by the scorer-side gate 1 (section 5), and written to a separate file.

    python s03_loops.py match  --scene fr1          # features + all-pairs matching (seed independent), cached
    python s03_loops.py edges  --scene fr1 --k 3    # RANSAC, refinement, L1-L4 for one RANSAC seed
    python s03_loops.py gate1  --scene fr1 --k 3    # scorer side: loop-edge errors against the reference
    python s03_loops.py all                         # everything, 6 seed jobs in parallel

Outputs: outputs/loops/  (match_<scene>.npz, gap_<scene>_k<k>.npz, loops_<scene>_k<k>.npz/.json, gate1_<scene>_k<k>.json)
"""
import argparse
import hashlib
import json
import math
import sys
import time
import types
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent
ROOT = PILOT / "data" / "tool"
BUNDLE = PILOT.parent / "wp4-v3-direct" / "code" / "wp4v3_bundle_20261216d"
RGB_ROOT = Path(r"F:\ETH\Vision Algorithm\WP2\vamr_scripts\wp2v2_for_wp4\data")
OUT = PILOT / "outputs" / "loops"
sys.path.insert(0, str(BUNDLE / "Towards_Robuster_3DGS"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(PILOT / "sim_loop_drift"))

SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
MIN_GAP = 11            # gaps 1/3/10 are the existing edges
MIN_VALID = 30          # = L1 threshold: fewer depth-valid matches cannot pass L1
L1_INLIERS = 30
L1_THR_M = 0.05
L2_AREA_M2 = 0.032
L3_WIN = 2
L3_ROT_DEG = 3.0
L3_TRANS_M = 0.05
L4_ROUNDS = 2
L4_Z = 3.0


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def scene_info(scene):
    from robust3dgs.v3 import proto as PR

    pkg = ROOT / "data/pkg" / scene
    nx = np.load(str(pkg / ("%s_clean" % scene) / "train/X.npz"), allow_pickle=False)
    names = [str(x) for x in nx["names"]]
    man = json.load(open(pkg / "frames_train" / "POOL_MANIFEST.json"))
    rows = {f["rgb"]: f for f in man["frames"]}
    cache = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
             "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}[scene]
    meta = json.load(open(ROOT / "outputs/match_cache_v3" / cache / "meta.json"))
    it = meta["inputs"]["intrinsics"]
    K = np.array([[it["fx"], 0, it["cx"]], [0, it["fy"], it["cy"]], [0, 0, 1.0]])
    return {"names": names, "rows": [rows[n] for n in names], "pool": pkg / "frames_train", "K": K, "w": int(it["w"]),
            "h": int(it["h"]), "sid": PR.SCENE_ID[scene], "cache": ROOT / "outputs/match_cache_v3" / cache}


# ------------------------------------------------------------------------------------------------ stage 1: matching
def cmd_match(scene):
    import cv2

    from robust3dgs.v2 import matches as M
    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v3 import proto as PR

    S = scene_info(scene)
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    feats, depths = [], []
    for r in S["rows"]:
        p = RGB_ROOT / SCENE_DIR[scene] / "frames" / r["rgb"]
        if sha256_file(p) != r["rgb_sha256"]:
            raise SystemExit("RGB %s differs from POOL_MANIFEST (sha256): stop" % p)
        if sha256_file(S["pool"] / r["depth"]) != r["depth_sha256"]:
            raise SystemExit("depth %s differs from POOL_MANIFEST: stop" % r["depth"])
        xy, des, _ = M.features(str(p))
        feats.append((xy, des))
        depths.append(cv2.imread(str(S["pool"] / r["depth"]), cv2.IMREAD_UNCHANGED))
    print("%s: %d frames, features %.0f s (median %d keypoints), cv2 %s" % (
        scene, len(feats), time.time() - t0, int(np.median([len(f[0]) for f in feats])), cv2.__version__), flush=True)
    # same features as the round-3 cache?  compare the match counts of the first 20 gap-1 pairs
    zc = np.load(str(S["cache"] / "matches.npz"), allow_pickle=False)
    same = [int(len(M.mutual_ratio_matches(feats[i][1], feats[i + 1][1], PR.RATIO)) == len(zc["m_%d_%d" % (i, i + 1)]))
            for i in range(20)]
    print("  gap-1 match counts equal to the round-3 cache: %d / 20" % sum(same), flush=True)
    n = len(feats)
    arrays, kept, t1 = {}, [], time.time()
    for i in range(n):
        for j in range(i + MIN_GAP, n):
            m = M.mutual_ratio_matches(feats[i][1], feats[j][1], PR.RATIO)
            if len(m) < MIN_VALID:
                continue
            uvi, uvj = feats[i][0][m[:, 0]], feats[j][0][m[:, 1]]
            di, dj = MV.depth_at(depths[i], uvi), MV.depth_at(depths[j], uvj)
            cand = np.nonzero(MV.valid_depth(di) & MV.valid_depth(dj))[0]
            if len(cand) < MIN_VALID:
                continue
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, S["sid"], i, j])))
            samp = MV.grid_sample(uvi[cand], S["w"], S["h"], rng)
            kp = "%d_%d" % (i, j)
            arrays.update({"uvi_" + kp: uvi[cand], "uvj_" + kp: uvj[cand], "di_" + kp: di[cand], "dj_" + kp: dj[cand],
                           "samp_" + kp: samp})
            kept.append([i, j, len(m), len(cand)])
        if i % 40 == 0:
            print("  row %d / %d, %d pairs kept, %.0f s" % (i, n, len(kept), time.time() - t1), flush=True)
    arrays["pairs"] = np.array(kept, dtype=np.int64).reshape(-1, 4)
    np.savez(str(OUT / ("match_%s.npz" % scene)), **arrays)
    json.dump({"scene": scene, "n_frames": n, "n_pairs_considered": int(n * (n - 1) / 2 - sum(min(MIN_GAP - 1, n - 1 - i) for i in range(n))),
               "n_pairs_kept": len(kept), "gap1_counts_equal_cache": sum(same), "cv2": cv2.__version__,
               "wall_s": round(time.time() - t0, 1)}, open(OUT / ("match_%s.json" % scene), "w"), indent=1)
    print("%s: %d pairs with >= %d depth-valid matches, %.0f s" % (scene, len(kept), MIN_VALID, time.time() - t0), flush=True)


# ------------------------------------------------------------------------------------------------ stage 2: edges
def chain(gap1, a, b):
    """Z_{b<-a} from consecutive gap-1 edges (None if one is missing)."""
    from fastpg import inv

    Z = np.eye(4)
    if a == b:
        return Z
    if b > a:
        for m in range(a, b):
            if (m, m + 1) not in gap1:
                return None
            Z = gap1[(m, m + 1)] @ Z
        return Z
    Zi = chain(gap1, b, a)
    return None if Zi is None else inv(Zi)


def rot_deg(R):
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return math.degrees(math.atan2(float(np.linalg.norm(v)), (np.trace(R) - 1.0) / 2.0))


def cmd_edges(scene, k):
    import s00_diag as D
    import fastpg as F
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v3 import ransac as RS

    S = scene_info(scene)
    K = S["K"]
    t0 = time.time()
    # existing gap-1/3/10 edges (same functions as the diagnostic), reused for L3 and L4 and by s04
    zc = np.load(str(S["cache"] / "matches.npz"), allow_pickle=False)
    variants, _, _, _ = D.part_a(types.SimpleNamespace(k=k, px=3.0), {"PR": PR, "RS": RS}, zc, K,
                                 np.tile(np.eye(4), (len(S["names"]), 1, 1)), S["sid"])          # identity "reference": errors unused
    gap = {}
    for v in ("kabsch", "reproj_all"):
        keys = sorted(variants[v], key=lambda p: (p[1] - p[0], p[0]))
        gap[v + "_pairs"] = np.array(keys, dtype=np.int64)
        gap[v + "_Z"] = np.array([variants[v][p] for p in keys])
    np.savez(str(OUT / ("gap_%s_k%d.npz" % (scene, k))), **gap)
    gap1 = {p: Z for p, Z in variants["reproj_all"].items() if p[1] - p[0] == 1}
    print("%s k%d: gap edges %.0f s" % (scene, k, time.time() - t0), flush=True)

    z = np.load(str(OUT / ("match_%s.npz" % scene)), allow_pickle=False)
    cand = {}
    for i, j, nm, nv in z["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        uvi, uvj, di, dj, samp = (z[x + kp] for x in ("uvi_", "uvj_", "di_", "dj_", "samp_"))
        Pa, Pb = D.backproject(uvi, di, K), D.backproject(uvj, dj, K)
        r = RS.ransac(Pa[samp], Pb[samp], RS.edge_rng(S["sid"], k, i, j))
        rec = {"n_valid": int(nv), "ransac": bool(r["accepted"]), "reason": r["reason"]}
        if not r["accepted"]:
            cand[(i, j)] = rec
            continue
        Z0 = r["Z"]
        res = np.linalg.norm(Pa @ Z0[:3, :3].T + Z0[:3, 3] - Pb, axis=1)
        inl = res <= L1_THR_M
        rec["l1_inliers"] = int(inl.sum())
        P = Pa[inl] - Pa[inl].mean(0)
        s = np.linalg.svd(P, compute_uv=False) / math.sqrt(max(len(P), 1))
        rec["area_m2"] = float(4.0 * s[0] * s[1]) if len(s) > 1 else 0.0
        rec["l1"] = rec["l1_inliers"] >= L1_INLIERS
        rec["l2"] = rec["area_m2"] >= L2_AREA_M2
        if rec["l1"] and rec["l2"]:
            si = samp[r["inliers"]]
            Z1 = D.refine_reproj(PR, Z0, K, Pa[si], Pb[si], uvi[si], uvj[si])
            f, b = D.sym_reproj(Z1, K, Pa, Pb, uvi, uvj)
            ok = (np.linalg.norm(f, axis=1) < 3.0) & (np.linalg.norm(b, axis=1) < 3.0)
            rec["n_reproj_inliers"] = int(ok.sum())
            rec["Z"] = D.refine_reproj(PR, Z1, K, Pa[ok], Pb[ok], uvi[ok], uvj[ok]) if ok.sum() >= 16 else Z1
        cand[(i, j)] = rec
    passed12 = {p: c for p, c in cand.items() if c.get("l1") and c.get("l2")}
    print("%s k%d: %d pairs, RANSAC accepted %d, L1 %d, L1+L2 %d, %.0f s" % (
        scene, k, len(cand), sum(c["ransac"] for c in cand.values()), sum(bool(c.get("l1")) for c in cand.values()),
        len(passed12), time.time() - t0), flush=True)
    # L3 neighbour consistency
    passed3 = {}
    for (i, j), c in passed12.items():
        sup = 0
        for di_ in range(-L3_WIN, L3_WIN + 1):
            for dj_ in range(-L3_WIN, L3_WIN + 1):
                q = (i + di_, j + dj_)
                if q == (i, j) or q not in passed12:
                    continue
                A, B = chain(gap1, i, q[0]), chain(gap1, q[1], j)           # Z_{i'<-i}, Z_{j<-j'}
                if A is None or B is None:
                    continue
                Zp = B @ passed12[q]["Z"] @ A
                E = F.inv(c["Z"]) @ Zp
                if rot_deg(E[:3, :3]) <= L3_ROT_DEG and np.linalg.norm(E[:3, 3]) <= L3_TRANS_M:
                    sup += 1
        c["l3_support"] = sup
        if sup >= 1:
            passed3[(i, j)] = c
    # L4: back-end rejection on a graph without any per-camera prior (input independent)
    n = len(S["names"])
    edges = [(int(a), int(b), Z) for (a, b), Z in zip(gap["reproj_all_pairs"], gap["reproj_all_Z"])]
    Y0 = np.zeros((n, 4, 4))
    Y0[0] = np.eye(4)
    for m in range(n - 1):                        # dead reckoning from gap-1 edges (gauge only; no input pose is read)
        Zm = gap1.get((m, m + 1), np.eye(4))
        Y0[m + 1] = Y0[m] @ F.inv(Zm)
    keep = dict(passed3)
    l4 = []
    for rnd in range(L4_ROUNDS):
        loops = [(i, j, c["Z"]) for (i, j), c in keep.items()]
        Y, recs = F.solve(Y0, edges + loops, priors=(), fixed=(0,), max_iters=100)
        if not loops:
            break
        ii = np.array([l[0] for l in loops]); jj = np.array([l[1] for l in loops])
        Zs = np.array([l[2] for l in loops])
        e = F.se3_log(F.inv(Zs) @ F.inv(Y[jj]) @ Y[ii]) / F.EDGE_SIGMA
        r = np.linalg.norm(e, axis=1)
        med = float(np.median(r)); mad = float(np.median(np.abs(r - med)))
        thr = med + L4_Z * 1.4826 * mad
        drop = {(int(a), int(b)) for a, b, rr in zip(ii, jj, r) if rr > thr}
        l4.append({"round": rnd + 1, "n_in": len(loops), "median_r": med, "thr": thr, "n_dropped": len(drop),
                   "solve": recs["end_state"]})
        keep = {p: c for p, c in keep.items() if p not in drop}
    acc = sorted(keep, key=lambda p: (p[0], p[1]))
    np.savez(str(OUT / ("loops_%s_k%d.npz" % (scene, k))), pairs=np.array(acc, dtype=np.int64).reshape(-1, 2),
             Z=np.array([keep[p]["Z"] for p in acc]).reshape(-1, 4, 4))
    summ = {"scene": scene, "k": k, "n_pairs": len(cand), "ransac_accepted": sum(c["ransac"] for c in cand.values()),
            "l1": sum(bool(c.get("l1")) for c in cand.values()), "l1_l2": len(passed12), "l1_l2_l3": len(passed3),
            "l4_rounds": l4, "accepted": len(acc), "gaps_accepted": {"min": int(min((b - a for a, b in acc), default=0)),
            "median": float(np.median([b - a for a, b in acc])) if acc else None, "max": int(max((b - a for a, b in acc), default=0))},
            "frames_with_loop": int(len({a for a, _ in acc} | {b for _, b in acc})), "wall_s": round(time.time() - t0, 1)}
    json.dump(summ, open(OUT / ("loops_%s_k%d.json" % (scene, k)), "w"), indent=1)
    print("%s k%d: L3 %d, accepted after L4 %d (frames with a loop: %d), %.0f s" % (
        scene, k, len(passed3), len(acc), summ["frames_with_loop"], time.time() - t0), flush=True)


# ------------------------------------------------------------------------------------------------ gate 1 (scorer side)
def cmd_gate1(scene, k):
    import fastpg as F

    G = np.asarray(np.load(str(ROOT / "data/pkg" / scene / ("%s_clean" % scene) / "score/heldout.npz"), allow_pickle=False)["G_train"], dtype=np.float64)

    def errs(pairs, Zs):
        E = F.inv(Zs) @ F.inv(G[pairs[:, 1]]) @ G[pairs[:, 0]]
        return np.linalg.norm(E[:, :3, 3], axis=1) * 100.0, F.rot_angle_deg(E[:, :3, :3])

    g = np.load(str(OUT / ("gap_%s_k%d.npz" % (scene, k))))
    sel = (g["reproj_all_pairs"][:, 1] - g["reproj_all_pairs"][:, 0]) == 10
    t10, r10 = errs(g["reproj_all_pairs"][sel], g["reproj_all_Z"][sel])
    lz = np.load(str(OUT / ("loops_%s_k%d.npz" % (scene, k))))
    out = {"scene": scene, "k": k, "note": "scorer side: reads the reference poses", "gap10_median_cm_deg": [float(np.median(t10)), float(np.median(r10))]}
    if len(lz["pairs"]):
        tl, rl = errs(lz["pairs"], lz["Z"])
        gross = (tl > 10.0) | (rl > 5.0)
        out.update({"n_loops": int(len(tl)), "loop_median_cm_deg": [float(np.median(tl)), float(np.median(rl))],
                    "loop_p90_cm_deg": [float(np.percentile(tl, 90)), float(np.percentile(rl, 90))],
                    "gross_fraction": float(gross.mean()), "n_gross": int(gross.sum())})
        out["pass"] = bool(out["n_loops"] >= 10 and out["loop_median_cm_deg"][0] <= 1.5 * out["gap10_median_cm_deg"][0]
                           and out["loop_median_cm_deg"][1] <= 1.5 * out["gap10_median_cm_deg"][1] and out["gross_fraction"] <= 0.05)
    else:
        out.update({"n_loops": 0, "pass": False})
    json.dump(out, open(OUT / ("gate1_%s_k%d.json" % (scene, k)), "w"), indent=1)
    print("gate1 %s k%d: %s" % (scene, k, json.dumps(out)), flush=True)


def _job(args):
    scene, k = args
    cmd_edges(scene, k)
    return scene, k


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["match", "edges", "gate1", "all"])
    ap.add_argument("--scene", choices=["fr1", "fr3"])
    ap.add_argument("--k", type=int)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if a.cmd == "match":
        cmd_match(a.scene)
    elif a.cmd == "edges":
        cmd_edges(a.scene, a.k)
    elif a.cmd == "gate1":
        cmd_gate1(a.scene, a.k)
    else:
        import multiprocessing as mp

        with mp.Pool(2) as p:
            p.map(cmd_match, ["fr1", "fr3"])
        jobs = [(s, k) for s in ("fr1", "fr3") for k in (3, 4, 5)]
        with mp.Pool(6) as p:
            for s, k in p.imap_unordered(_job, jobs):
                print("done", s, k, flush=True)
        for s, k in jobs:
            cmd_gate1(s, k)


if __name__ == "__main__":
    main()
