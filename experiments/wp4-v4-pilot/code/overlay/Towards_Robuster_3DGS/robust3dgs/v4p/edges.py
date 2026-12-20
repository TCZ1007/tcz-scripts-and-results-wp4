"""Relative-pose edges of the round-4 pilot back end (FROZEN_RULES_v4_pose.md sections 2 and 3).

* gap edges (gaps 1 / 3 / 10, round 3's match cache): RANSAC + Kabsch exactly as round 3 (stream edge_rng(scene, k, i, j)),
  then `reproj_all`: symmetric reprojection refinement (Huber 2 px) on the RANSAC inliers, inliers within 3 px both ways
  among all depth-valid matches, refined once more (>= 16 inliers).  Port of scripts/s00_diag.py part_a.
* loop edges (all pairs with gap > 10): SIFT matching of the pool frames (seed independent, cached), RANSAC, L1 rigid
  inliers, L2 non-degeneracy, `reproj_all` refinement, L3 neighbour consistency, L4 back-end rejection.  Port of
  scripts/s03_loops.py (cmd_match, cmd_edges).
No reference pose is read.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

from robust3dgs.v3 import match_v3 as MV
from robust3dgs.v3 import proto as PR
from robust3dgs.v3 import ransac as RS
from robust3dgs.v4p import fastpg as F
from robust3dgs.v4p import geom as G

GAP_REPROJ_PX = 3.0     # reproj_all inlier threshold (both directions)
MIN_REFINE = 16         # inliers needed for the second refinement
MIN_GAP = 11            # loop candidates: gap > 10 (gaps 1/3/10 are the existing edges)
MIN_VALID = 30          # = L1 threshold: fewer depth-valid matches cannot pass L1
L1_INLIERS = 30
L1_THR_M = 0.05
L2_AREA_M2 = 0.032
L3_WIN = 2
L3_ROT_DEG = 3.0
L3_TRANS_M = 0.05
L4_ROUNDS = 2
L4_Z = 3.0


def edge_order(pairs) -> List[Tuple[int, int]]:
    return sorted(pairs, key=lambda p: (p[1] - p[0], p[0]))


# ------------------------------------------------------------------------------------------------ gap edges
def gap_edges(z, K: np.ndarray, sid: int, k: int, px: float = GAP_REPROJ_PX) -> Tuple[Dict, Dict, Dict]:
    """(kabsch, reproj_all, info): {(i, j): Z_{j<-i}} from round 3's match cache arrays z (matches.npz)."""
    kabsch, reproj_all, info = {}, {}, {}
    for i, j, nm, nc, ns in z["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        cand = z["cand_" + kp]
        samp = cand[z["samp_" + kp]]
        uvi_all, uvj_all, di_all, dj_all = z["uvi_" + kp], z["uvj_" + kp], z["di_" + kp], z["dj_" + kp]
        uvi, uvj = uvi_all[samp].astype(np.float64), uvj_all[samp].astype(np.float64)
        Pi, Pj = G.backproject(uvi, di_all[samp], K), G.backproject(uvj, dj_all[samp], K)
        r = RS.ransac(Pi, Pj, RS.edge_rng(sid, k, i, j))
        info[(i, j)] = {"accepted": bool(r["accepted"]), "reason": r["reason"], "n_sampled": int(len(samp)),
                        "n_inliers": int(r["n_inliers"]), "n_matches": int(nm)}
        if not r["accepted"]:
            continue
        inl = r["inliers"]
        Z0 = r["Z"]
        kabsch[(i, j)] = Z0
        Z1 = G.refine_reproj(Z0, K, Pi[inl], Pj[inl], uvi[inl], uvj[inl])
        ua, ub = uvi_all[cand].astype(np.float64), uvj_all[cand].astype(np.float64)
        Pa, Pb = G.backproject(ua, di_all[cand], K), G.backproject(ub, dj_all[cand], K)
        f, b = G.sym_reproj(Z1, K, Pa, Pb, ua, ub)
        ok = (np.linalg.norm(f, axis=1) < px) & (np.linalg.norm(b, axis=1) < px)
        info[(i, j)]["n_all_inliers"] = int(ok.sum())
        reproj_all[(i, j)] = G.refine_reproj(Z1, K, Pa[ok], Pb[ok], ua[ok], ub[ok]) if ok.sum() >= MIN_REFINE else Z1
    return kabsch, reproj_all, info


def as_list(edges: Dict) -> List[Tuple[int, int, np.ndarray]]:
    return [(i, j, edges[(i, j)]) for (i, j) in edge_order(edges)]


# ------------------------------------------------------------------------------------------------ loop matching
def loop_match(names: List[str], pool: Path, depth_names: List[str], K: np.ndarray, w: int, h: int, sid: int,
               log=print) -> Dict[str, np.ndarray]:
    """features of every pool frame and mutual-ratio matches of all pairs with gap > 10 that keep >= 30 depth-valid
    matches; per kept pair the depth-valid matches and the grid sample (stream [ENTROPY_V3, scene, i, j])."""
    import cv2

    from robust3dgs.v2 import matches as M

    feats, depths = [], []
    for n, dn in zip(names, depth_names):
        xy, des, _ = M.features(str(Path(pool) / n))
        feats.append((xy, des))
        depths.append(cv2.imread(str(Path(pool) / dn), cv2.IMREAD_UNCHANGED))
    arrays, kept = {}, []
    nf = len(feats)
    for i in range(nf):
        for j in range(i + MIN_GAP, nf):
            m = M.mutual_ratio_matches(feats[i][1], feats[j][1], PR.RATIO)
            if len(m) < MIN_VALID:
                continue
            uvi, uvj = feats[i][0][m[:, 0]], feats[j][0][m[:, 1]]
            di, dj = MV.depth_at(depths[i], uvi), MV.depth_at(depths[j], uvj)
            cand = np.nonzero(MV.valid_depth(di) & MV.valid_depth(dj))[0]
            if len(cand) < MIN_VALID:
                continue
            rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, sid, i, j])))
            samp = MV.grid_sample(uvi[cand], w, h, rng)
            kp = "%d_%d" % (i, j)
            arrays.update({"uvi_" + kp: uvi[cand], "uvj_" + kp: uvj[cand], "di_" + kp: di[cand], "dj_" + kp: dj[cand],
                           "samp_" + kp: samp})
            kept.append([i, j, len(m), len(cand)])
        if i % 40 == 0:
            log("  loop match row %d / %d, %d pairs kept" % (i, nf, len(kept)))
    arrays["pairs"] = np.array(kept, dtype=np.int64).reshape(-1, 4)
    return arrays


# ------------------------------------------------------------------------------------------------ loop edges
def chain(gap1: Dict, a: int, b: int):
    """Z_{b<-a} from consecutive gap-1 edges (None if one is missing)."""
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
    return None if Zi is None else G.inv(Zi)


def loop_edges(zl, reproj_all: Dict, K: np.ndarray, sid: int, k: int, n: int) -> Tuple[Dict, Dict]:
    """({(i, j): Z} accepted after L1-L4, summary).  zl = loop_match arrays; reproj_all = the gap edges."""
    gap1 = {p: Z for p, Z in reproj_all.items() if p[1] - p[0] == 1}
    cand = {}
    for i, j, nm, nv in zl["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        uvi, uvj, di, dj, samp = (zl[x + kp] for x in ("uvi_", "uvj_", "di_", "dj_", "samp_"))
        Pa, Pb = G.backproject(uvi, di, K), G.backproject(uvj, dj, K)
        r = RS.ransac(Pa[samp], Pb[samp], RS.edge_rng(sid, k, i, j))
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
            Z1 = G.refine_reproj(Z0, K, Pa[si], Pb[si], uvi[si], uvj[si])
            f, b = G.sym_reproj(Z1, K, Pa, Pb, uvi, uvj)
            ok = (np.linalg.norm(f, axis=1) < GAP_REPROJ_PX) & (np.linalg.norm(b, axis=1) < GAP_REPROJ_PX)
            rec["n_reproj_inliers"] = int(ok.sum())
            rec["Z"] = G.refine_reproj(Z1, K, Pa[ok], Pb[ok], uvi[ok], uvj[ok]) if ok.sum() >= MIN_REFINE else Z1
        cand[(i, j)] = rec
    passed12 = {p: c for p, c in cand.items() if c.get("l1") and c.get("l2")}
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
                E = G.inv(c["Z"]) @ (B @ passed12[q]["Z"] @ A)
                if G.rot_deg(E[:3, :3]) <= L3_ROT_DEG and np.linalg.norm(E[:3, 3]) <= L3_TRANS_M:
                    sup += 1
        c["l3_support"] = sup
        if sup >= 1:
            passed3[(i, j)] = c
    # L4: back-end rejection on a graph without any per-camera prior (input independent, frame 0 fixed)
    edges = as_list(reproj_all)
    Y0 = np.zeros((n, 4, 4))
    Y0[0] = np.eye(4)
    for m in range(n - 1):                        # dead reckoning from gap-1 edges (gauge only; no input pose is read)
        Y0[m + 1] = Y0[m] @ G.inv(gap1.get((m, m + 1), np.eye(4)))
    keep = dict(passed3)
    l4 = []
    for rnd in range(L4_ROUNDS):
        loops = [(i, j, c["Z"]) for (i, j), c in keep.items()]
        if not loops:
            break
        Y, recs = F.solve(Y0, edges + loops, priors=(), fixed=(0,), max_iters=100)
        ii = np.array([l[0] for l in loops])
        jj = np.array([l[1] for l in loops])
        Zs = np.array([l[2] for l in loops])
        e = F.se3_log(F.inv(Zs) @ F.inv(Y[jj]) @ Y[ii]) / F.EDGE_SIGMA
        r = np.linalg.norm(e, axis=1)
        med = float(np.median(r))
        mad = float(np.median(np.abs(r - med)))
        thr = med + L4_Z * 1.4826 * mad
        drop = {(int(a), int(b)) for a, b, rr in zip(ii, jj, r) if rr > thr}
        l4.append({"round": rnd + 1, "n_in": len(loops), "median_r": med, "thr": thr, "n_dropped": len(drop),
                   "solve": recs["end_state"]})
        keep = {p: c for p, c in keep.items() if p not in drop}
    acc = sorted(keep, key=lambda p: (p[0], p[1]))
    summ = {"n_pairs": len(cand), "ransac_accepted": sum(c["ransac"] for c in cand.values()),
            "l1": sum(bool(c.get("l1")) for c in cand.values()), "l1_l2": len(passed12), "l1_l2_l3": len(passed3),
            "l4_rounds": l4, "accepted": len(acc),
            "gaps_accepted": {"min": int(min((b - a for a, b in acc), default=0)),
                              "median": float(np.median([b - a for a, b in acc])) if acc else None,
                              "max": int(max((b - a for a, b in acc), default=0))},
            "frames_with_loop": int(len({a for a, _ in acc} | {b for _, b in acc}))}
    return {p: keep[p]["Z"] for p in acc}, summ
