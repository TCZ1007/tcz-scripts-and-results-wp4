#!/usr/bin/env python3
"""WP4 post-round-3 diagnostic: relative-pose estimators, loop consistency, re-solved pose graph, per-pixel placement.

DIAGNOSTIC ONLY.  It reads the reference poses of the training frames (score/heldout.npz), so it is scorer-side: never
part of a method, never run inside the N1 sandbox, and its numbers must not be used to tune a method that is later
judged with the frozen protocol.  CPU only, no training.  Reads only; writes only into --out.

    python s00_diag.py --root /data/vamr/wp4v3 --bundle <...>/wp4v3_bundle_20261216d --scene fr1 --k 3 --out <dir>

Inputs under --root (round-3 layout):
    data/pkg/<scene>/<cell>/train/X.npz            input poses X, names
    data/pkg/<scene>/<root-cell>/score/heldout.npz G_train (reference poses of the training frames)
    data/pkg/<scene>/frames_train/                 POOL_MANIFEST.json, depth PNGs
    outputs/<scene>/traj/<cell>[_k<k>]_robust/     Y.npz, edges_solve.npz, psolve_meta.json (-> match cache)
    outputs/match_cache_v3/<key>/                  matches.npz, meta.json
Conventions as in the bundle: c2w poses, metric OpenCV; edge Z_{j<-i} maps p_j ~ R p_i + t (= Y_j^-1 Y_i).

Parts: A edge estimators vs reference; B loop consistency (no reference); C pose graph re-solved per estimator;
D mean camera-frame offset and pivot fit; E per-pixel placement error by depth; F GT-free pixel selection rules.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

GAPS = (1, 3, 10)
DEPTH_BINS = (0.1, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)


# ------------------------------------------------------------------------------------------------ small helpers
def inv(M):
    out = np.eye(4)
    out[:3, :3] = M[:3, :3].T
    out[:3, 3] = -M[:3, :3].T @ M[:3, 3]
    return out


def rot_deg(R) -> float:
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return math.degrees(math.atan2(float(np.linalg.norm(v)), (np.trace(R) - 1.0) / 2.0))


def proj(K, P):
    z = np.maximum(P[:, 2], 1e-9)
    return np.stack([K[0, 0] * P[:, 0] / z + K[0, 2], K[1, 1] * P[:, 1] / z + K[1, 2]], 1)


def backproject(uv, d, K):
    return np.stack([(uv[:, 0] - K[0, 2]) / K[0, 0] * d, (uv[:, 1] - K[1, 2]) / K[1, 1] * d, d], 1)


def q(a, p):
    return float(np.percentile(a, p)) if len(a) else None


def stats(a):
    a = np.asarray(a, dtype=np.float64)
    return {"n": int(len(a)), "median": q(a, 50), "p90": q(a, 90), "rms": float(np.sqrt((a ** 2).mean())) if len(a) else None}


def sym_reproj(Z, K, Pi, Pj, uvi, uvj):
    """per match: forward (i -> j) and backward (j -> i) pixel residual vectors."""
    R, t = Z[:3, :3], Z[:3, 3]
    return proj(K, Pi @ R.T + t) - uvj, proj(K, (Pj - t) @ R) - uvi


def refine_reproj(PR, Z0, K, Pi, Pj, uvi, uvj, f_scale=2.0):
    """minimise the symmetric reprojection error (Huber, px) over SE(3), starting at Z0."""
    from scipy.optimize import least_squares

    def res(xi):
        f, b = sym_reproj(PR.se3_exp(xi) @ Z0, K, Pi, Pj, uvi, uvj)
        return np.concatenate([f.ravel(), b.ravel()])

    sol = least_squares(res, np.zeros(6), loss="huber", f_scale=f_scale, x_scale=0.01)
    return PR.se3_exp(sol.x) @ Z0


def essential_R(K, uvi, uvj):
    """rotation of the essential matrix (5-point RANSAC, 1 px), x_j ~ R x_i + t; None if it fails.  With a short
    baseline the decomposition is often degenerate (few points pass the cheirality test); those edges are dropped."""
    try:
        import cv2
    except ImportError:
        return None
    if len(uvi) < 16:
        return None
    a, b = np.ascontiguousarray(uvi, dtype=np.float64), np.ascontiguousarray(uvj, dtype=np.float64)
    E, mask = cv2.findEssentialMat(a, b, K, method=cv2.RANSAC, prob=0.999, threshold=1.0)
    if E is None or E.shape != (3, 3) or mask is None or int(mask.sum()) < 16:
        return None
    n_in = int(mask.sum())
    n_front, R, _, _ = cv2.recoverPose(E, a, b, K, mask=mask.copy())
    return R if n_front >= 0.5 * n_in else None


def edge_err(Z, Gi, Gj):
    """R9 of round 3: E = Z^-1 (G_j^-1 G_i) -> (translation cm, rotation deg)."""
    E = inv(Z) @ inv(Gj) @ Gi
    return float(np.linalg.norm(E[:3, 3]) * 100.0), rot_deg(E[:3, :3])


# ------------------------------------------------------------------------------------------------ part A
def part_a(a, mods, z, K, G, sid):
    PR, RS = mods["PR"], mods["RS"]
    variants = {"kabsch": {}, "reproj": {}, "reproj_all": {}, "essential": {}}
    info, feat_depth = {}, {}
    for i, j, nm, nc, ns in z["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        cand = z["cand_" + kp]
        samp = cand[z["samp_" + kp]]
        uvi_all, uvj_all, di_all, dj_all = z["uvi_" + kp], z["uvj_" + kp], z["di_" + kp], z["dj_" + kp]
        uvi, uvj = uvi_all[samp].astype(np.float64), uvj_all[samp].astype(np.float64)
        Pi, Pj = backproject(uvi, di_all[samp], K), backproject(uvj, dj_all[samp], K)
        r = RS.ransac(Pi, Pj, RS.edge_rng(sid, a.k, i, j))
        Re = essential_R(K, uvi_all.astype(np.float64), uvj_all.astype(np.float64))
        if Re is not None:
            Ze = np.eye(4)
            Ze[:3, :3] = Re
            variants["essential"][(i, j)] = Ze
        info[(i, j)] = {"accepted": bool(r["accepted"]), "n_sampled": int(len(samp)), "n_inliers": int(r["n_inliers"]),
                        "n_matches": int(nm)}
        if not r["accepted"]:
            continue
        inl = r["inliers"]
        Z0 = r["Z"]
        variants["kabsch"][(i, j)] = Z0
        for f, dd in ((i, di_all[samp][inl]), (j, dj_all[samp][inl])):
            feat_depth.setdefault(f, []).append(np.asarray(dd, dtype=np.float64))
        Z1 = refine_reproj(PR, Z0, K, Pi[inl], Pj[inl], uvi[inl], uvj[inl])
        variants["reproj"][(i, j)] = Z1
        # all candidates with valid depth at both ends (not only the <= 128 sampled), inliers by reprojection under Z1
        ua, ub = uvi_all[cand].astype(np.float64), uvj_all[cand].astype(np.float64)
        Pa, Pb = backproject(ua, di_all[cand], K), backproject(ub, dj_all[cand], K)
        f, b = sym_reproj(Z1, K, Pa, Pb, ua, ub)
        ok = (np.linalg.norm(f, axis=1) < a.px) & (np.linalg.norm(b, axis=1) < a.px)
        info[(i, j)]["n_all_inliers"] = int(ok.sum())
        variants["reproj_all"][(i, j)] = refine_reproj(PR, Z1, K, Pa[ok], Pb[ok], ua[ok], ub[ok]) if ok.sum() >= 16 else Z1
    rows, summ = [], {}
    for (i, j), inf in sorted(info.items(), key=lambda t: (t[0][1] - t[0][0], t[0][0])):
        row = {"i": i, "j": j, "gap": j - i, **inf}
        for v, d in variants.items():
            if (i, j) in d:
                t, r_ = edge_err(d[(i, j)], G[i], G[j])
                row[v + "_rot_deg"] = r_
                if v != "essential":
                    row[v + "_trans_cm"] = t
        rows.append(row)
    for v in variants:
        summ[v] = {}
        for g in GAPS + ("all",):
            sel = [r for r in rows if (g == "all" or r["gap"] == g) and v + "_rot_deg" in r]
            summ[v][str(g)] = {"rot_deg": stats([r[v + "_rot_deg"] for r in sel]),
                               "trans_cm": stats([r[v + "_trans_cm"] for r in sel]) if v != "essential" else None}
    zfeat = {f: float(np.median(np.concatenate(v))) for f, v in feat_depth.items()}
    return variants, rows, summ, zfeat


def check_stored_edges(variants, tdir):
    p = tdir / "edges_solve.npz"
    if not p.exists():
        return {"present": False}
    e = np.load(str(p), allow_pickle=False)
    stored = {(int(i), int(j)): Z for (i, j), acc, Z in zip(e["pairs"], e["accepted"], e["Z"]) if acc}
    mine = variants["kabsch"]
    common = sorted(set(stored) & set(mine))
    dmax = max((float(np.abs(stored[k] - mine[k]).max()) for k in common), default=None)
    return {"present": True, "n_stored_accepted": len(stored), "n_recomputed_accepted": len(mine), "n_common": len(common),
            "max_abs_Z_difference": dmax, "reproduces": bool(set(stored) == set(mine) and dmax is not None and dmax < 1e-9)}


# ------------------------------------------------------------------------------------------------ part B
def part_b(variants, G):
    """chain of gap-1 edges i -> i+g against the direct edge (i, i+g).  C = direct^-1 chain needs no reference.
    ratio = mean(cycle^2) / mean(direct_err^2 + chain_err^2): ~1 if the estimator errors are independent of each other,
    ~0 if the errors against the reference are common to both (reference noise, or a bias both share)."""
    out = {}
    for v, d in variants.items():
        out[v] = {}
        for g in (3, 10):
            cr, ct, er_d, er_c, et_d, et_c = [], [], [], [], [], []
            for (i, j), Zd in d.items():
                if j - i != g or any((m, m + 1) not in d for m in range(i, j)):
                    continue
                chain = np.eye(4)
                for m in range(i, j):
                    chain = d[(m, m + 1)] @ chain
                C = inv(Zd) @ chain
                cr.append(rot_deg(C[:3, :3]))
                ct.append(float(np.linalg.norm(C[:3, 3]) * 100.0))
                t1, r1 = edge_err(Zd, G[i], G[j])
                t2, r2 = edge_err(chain, G[i], G[j])
                er_d.append(r1), er_c.append(r2), et_d.append(t1), et_c.append(t2)
            cr, ct = np.array(cr), np.array(ct)
            den_r = float((np.array(er_d) ** 2 + np.array(er_c) ** 2).mean()) if len(cr) else None
            den_t = float((np.array(et_d) ** 2 + np.array(et_c) ** 2).mean()) if len(cr) else None
            rec = {"n_cycles": int(len(cr)), "cycle_rot_deg": stats(cr), "direct_vs_ref_rot_deg": stats(er_d),
                   "chain_vs_ref_rot_deg": stats(er_c), "ratio_rot": float((cr ** 2).mean() / den_r) if den_r else None}
            if v != "essential":
                rec.update({"cycle_trans_cm": stats(ct), "direct_vs_ref_trans_cm": stats(et_d), "chain_vs_ref_trans_cm": stats(et_c),
                            "ratio_trans": float((ct ** 2).mean() / den_t) if den_t else None})
            out[v][str(g)] = rec
    return out


# ------------------------------------------------------------------------------------------------ parts C, D
def offset_and_pivot(PR, P, G):
    """E_i = G_i^-1 P_i (camera frame of the reference).  Mean rotation vector / translation with standard errors, and
    the pivot fit t_x = -z0 w_y, t_y = z0 w_x (a rotation about a point at depth z0 on the optical axis)."""
    E = np.array([inv(g) @ p for g, p in zip(G, P)])
    w = np.array([PR.so3_log(e[:3, :3]) for e in E])
    t = E[:, :3, 3]
    n = len(E)
    den = float((w[:, 0] ** 2 + w[:, 1] ** 2).sum())
    z0 = float((-t[:, 0] * w[:, 1] + t[:, 1] * w[:, 0]).sum() / den) if den > 0 else None
    expl = None
    if z0 is not None and float((t[:, :2] ** 2).sum()) > 0:
        pred = np.stack([-z0 * w[:, 1], z0 * w[:, 0]], 1)
        expl = 1.0 - float(((t[:, :2] - pred) ** 2).sum() / (t[:, :2] ** 2).sum())
    se = lambda x: (x.std(0, ddof=1) / math.sqrt(n)).tolist() if n > 1 else None
    return {"mean_rot_vec_deg": np.degrees(w.mean(0)).tolist(), "se_rot_vec_deg": [math.degrees(v) for v in se(w)] if n > 1 else None,
            "mean_rot_vec_norm_deg": float(np.degrees(np.linalg.norm(w.mean(0)))),
            "rms_rot_deg": float(np.degrees(np.sqrt((w ** 2).sum(1).mean()))),
            "mean_trans_cam_cm": (t.mean(0) * 100).tolist(), "se_trans_cam_cm": [v * 100 for v in se(t)] if n > 1 else None,
            "rms_trans_cam_cm": float(np.sqrt((t ** 2).sum(1).mean()) * 100),
            "pivot_depth_m": z0, "pivot_explained_fraction_of_lateral_translation": expl}


def part_c(a, mods, variants, X, G, Y_stored):
    PR, PG, M = mods["PR"], mods["PG"], mods["M"]
    poses, out = {}, {}
    if Y_stored is not None:
        poses["Y_stored"] = Y_stored
    if not a.skip_solve:
        for v in ("kabsch", "reproj", "reproj_all"):
            edges = [(i, j, variants[v][(i, j)]) for (i, j) in sorted(variants[v], key=lambda p: (p[1] - p[0], p[0]))]
            t0 = time.time()
            Y, rec = PG.solve(X, edges)
            poses["Y_" + v] = Y
            out["Y_" + v] = {"end_state": rec["end_state"], "iterations": rec["iterations"], "wall_s": round(time.time() - t0, 1)}
            print("  pose graph %-10s %s, %d iterations, %.0f s" % (v, rec["end_state"], rec["iterations"], time.time() - t0), flush=True)
        if Y_stored is not None:
            out["Y_kabsch"]["difference_to_Y_stored"] = PR.pose_diff(poses["Y_kabsch"], Y_stored)
    if a.nf_cameras:
        zc = np.load(a.nf_cameras, allow_pickle=False)
        poses["NF_final"] = np.asarray(zc["c2w_metric_cv"], dtype=np.float64)
    for name, P in poses.items():
        out.setdefault(name, {})
        out[name]["vs_reference"] = M.unaligned_metrics(P, G)
        out[name]["camera_frame_offset"] = offset_and_pivot(PR, P, G)
    return poses, out


# ------------------------------------------------------------------------------------------------ parts E, F
def load_depths(pool: Path, names):
    import cv2

    man = json.load(open(pool / "POOL_MANIFEST.json"))
    d_of = {f["rgb"]: f["depth"] for f in man["frames"]}
    out = []
    for n in names:
        d = cv2.imread(str(pool / d_of[n]), cv2.IMREAD_UNCHANGED)
        if d is None or d.dtype != np.uint16:
            raise RuntimeError("bad depth for %s" % n)
        out.append(d)
    return out


def part_ef(a, poses, G, depths, K, zfeat):
    h, w = depths[0].shape
    vv, uu = np.mgrid[0:h:a.stride, 0:w:a.stride]
    uv = np.stack([uu.ravel(), vv.ravel()], 1).astype(np.float64)
    n = len(G)
    dm = [d[::a.stride, ::a.stride].ravel().astype(np.float64) / 5000.0 for d in depths]
    valid = [(d >= 0.1) & (d <= 5.0) for d in dm]
    no_depth = 1.0 - float(np.mean([v.mean() for v in valid]))
    out = {"fraction_of_pixels_without_valid_depth": no_depth, "px_threshold": a.px, "pose_sets": {}}
    for name, P in poses.items():
        Z, D, Dr, Dt, FR, VOX, CONS, VOTE = [], [], [], [], [], [], [], []
        for i in range(n):
            m = valid[i]
            p = backproject(uv[m], dm[i][m], K)
            E = inv(G[i]) @ P[i]
            R, t = E[:3, :3], E[:3, 3]
            D.append(np.linalg.norm(proj(K, p @ R.T + t) - uv[m], axis=1))
            Dr.append(np.linalg.norm(proj(K, p @ R.T) - uv[m], axis=1))
            Dt.append(np.linalg.norm(proj(K, p + t) - uv[m], axis=1))
            Z.append(p[:, 2])
            FR.append(np.full(len(p), i))
            pw = p @ P[i][:3, :3].T + P[i][:3, 3]                       # where the method's own pose puts the point
            ix = np.floor(pw / a.voxel).astype(np.int64) + 100000
            VOX.append(ix[:, 0] * 10 ** 12 + ix[:, 1] * 10 ** 6 + ix[:, 2])
            cons, vote = np.zeros(len(p)), np.zeros(len(p))
            for off in (-3, -1, 1, 3):                                  # depth agreement with neighbours, method poses only
                j = i + off
                if not 0 <= j < n:
                    continue
                Pj_inv = inv(P[j])
                qj = pw @ Pj_inv[:3, :3].T + Pj_inv[:3, 3]
                pj = proj(K, qj)
                c, r_ = np.floor(pj[:, 0] + 0.5).astype(np.int64), np.floor(pj[:, 1] + 0.5).astype(np.int64)
                ins = (qj[:, 2] > 0.05) & (c >= 0) & (c < w) & (r_ >= 0) & (r_ < h)
                dj = np.zeros(len(p))
                dj[ins] = depths[j][r_[ins], c[ins]].astype(np.float64) / 5000.0
                ok = ins & (dj >= 0.1) & (dj <= 5.0)
                vote += ok
                cons += ok & (np.abs(qj[:, 2] - dj) <= a.depth_tol)
            CONS.append(cons), VOTE.append(vote)
        Z, D, Dr, Dt, FR, VOX = (np.concatenate(x) for x in (Z, D, Dr, Dt, FR, VOX))
        CONS, VOTE = np.concatenate(CONS), np.concatenate(VOTE)
        good = D < a.px
        bins = []
        for lo, hi in zip(DEPTH_BINS[:-1], DEPTH_BINS[1:]):
            m = (Z >= lo) & (Z < hi)
            if m.sum() == 0:
                bins.append({"depth_m": [lo, hi], "share": 0.0})
                continue
            bins.append({"depth_m": [lo, hi], "share": float(m.mean()), "median_px": q(D[m], 50), "p25_px": q(D[m], 25),
                         "p75_px": q(D[m], 75), "fraction_below_px": float(good[m].mean()),
                         "median_rot_only_px": q(Dr[m], 50), "median_trans_only_px": q(Dt[m], 50)})
        rec = {"n_pixels": int(len(Z)), "median_px": q(D, 50), "fraction_below_px": float(good.mean()),
               "median_rot_only_px": q(Dr, 50), "median_trans_only_px": q(Dt, 50), "by_depth": bins}
        zf = np.array([zfeat.get(int(f), np.nan) for f in range(n)])[FR]
        rules = {"far_1.5m": Z >= 1.5, "far_2m": Z >= 2.0, "far_3m": Z >= 3.0,
                 "near_feature_depth_30pct": np.abs(Z - zf) <= 0.3 * zf,
                 "depth_consistent_half_votes": (VOTE == 0) | (CONS >= 0.5 * VOTE)}
        n_vox = len(np.unique(VOX))
        sel = {}
        for rn, keep in rules.items():
            keep = np.asarray(keep, dtype=bool)
            sel[rn] = {"kept_fraction": float(keep.mean()),
                       "precision_fraction_below_px_among_kept": float(good[keep].mean()) if keep.any() else None,
                       "fraction_below_px_among_dropped": float(good[~keep].mean()) if (~keep).any() else None,
                       "recall_of_good_pixels": float(keep[good].mean()) if good.any() else None,
                       "median_px_kept": q(D[keep], 50), "median_px_dropped": q(D[~keep], 50),
                       "surface_voxels_never_kept_fraction": 1.0 - len(np.unique(VOX[keep])) / float(n_vox)}
        sel["depth_consistent_half_votes"]["pixels_without_any_vote_fraction"] = float((VOTE == 0).mean())
        rec["selection_rules"] = sel
        rec["base_rate_fraction_below_px"] = float(good.mean())
        out["pose_sets"][name] = rec
        print("  placement %-13s median %.1f px, %.0f %% below %.0f px" % (name, rec["median_px"], 100 * good.mean(), a.px), flush=True)
    return out


# ------------------------------------------------------------------------------------------------ report
def fmt(x, nd=2):
    return "-" if x is None else ("%." + str(nd) + "f") % x


def report(doc) -> str:
    L = ["# diag %s %s k%d" % (doc["scene"], doc["cell"], doc["k"]), "",
         "Kabsch edges reproduce the stored edges_solve.npz: %s" % doc["stored_edges_check"].get("reproduces"), "",
         "## A. edge error against the reference, median (p90)", "",
         "| estimator | gap | n | rotation (deg) | translation (cm) |", "|---|---|---|---|---|"]
    for v, d in doc["A_edges"].items():
        for g in ("1", "3", "10"):
            r, t = d[g]["rot_deg"], d[g]["trans_cm"]
            L.append("| %s | %s | %d | %s (%s) | %s |" % (v, g, r["n"], fmt(r["median"], 3), fmt(r["p90"], 3),
                                                       "-" if t is None else "%s (%s)" % (fmt(t["median"]), fmt(t["p90"]))))
    L += ["", "## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)", "",
          "| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |", "|---|---|---|---|---|---|---|"]
    for v, d in doc["B_cycles"].items():
        for g in ("3", "10"):
            r = d[g]
            L.append("| %s | %s | %d | %s | %s | %s | %s |" % (v, g, r["n_cycles"], fmt(r["cycle_rot_deg"]["rms"], 3),
                     fmt(r["direct_vs_ref_rot_deg"]["rms"], 3), fmt(r["chain_vs_ref_rot_deg"]["rms"], 3), fmt(r["ratio_rot"])))
    L += ["", "ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.",
          "", "## C/D. trajectories against the reference", "",
          "| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |",
          "|---|---|---|---|---|---|---|"]
    for name, d in doc["C_trajectories"].items():
        m, o = d["vs_reference"], d["camera_frame_offset"]
        L.append("| %s | %s | %s | %s / %s | %s | %s | %s |" % (name, fmt(m["centre_rmse_cm"]), fmt(m["rot_err_rms_deg"]),
                 fmt(m["rpe1"]["trans_rms_cm"]), fmt(m["rpe1"]["rot_rms_deg"]), fmt(o["mean_rot_vec_norm_deg"], 3),
                 fmt(o["pivot_depth_m"]), fmt(o["pivot_explained_fraction_of_lateral_translation"])))
    if doc.get("E_placement"):
        for name, d in doc["E_placement"]["pose_sets"].items():
            L += ["", "## E. placement error by depth: %s (median %.1f px)" % (name, d["median_px"]), "",
                  "| depth (m) | share | median px | below threshold | rot only px | trans only px |", "|---|---|---|---|---|---|"]
            for b in d["by_depth"]:
                if b["share"] > 0:
                    L.append("| %.2f-%.2f | %.1f %% | %s | %.0f %% | %s | %s |" % (b["depth_m"][0], b["depth_m"][1], 100 * b["share"],
                             fmt(b["median_px"], 1), 100 * b["fraction_below_px"], fmt(b["median_rot_only_px"], 1), fmt(b["median_trans_only_px"], 1)))
            L += ["", "### F. selection rules: %s (base rate %.0f %% below threshold)" % (name, 100 * d["base_rate_fraction_below_px"]), "",
                  "| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |", "|---|---|---|---|---|---|"]
            for rn, s in d["selection_rules"].items():
                pc = lambda x: "-" if x is None else "%.0f %%" % (100 * x)
                L.append("| %s | %s | %s | %s | %s / %s | %s |" % (rn, pc(s["kept_fraction"]), pc(s["precision_fraction_below_px_among_kept"]),
                         pc(s["fraction_below_px_among_dropped"]), fmt(s["median_px_kept"], 1), fmt(s["median_px_dropped"], 1),
                         pc(s["surface_voxels_never_kept_fraction"])))
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------------------------------------ main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", required=True, type=Path, help="round-3 workspace (contains data/pkg and outputs)")
    ap.add_argument("--bundle", required=True, type=Path, help="wp4v3_bundle_20261216d")
    ap.add_argument("--scene", required=True, choices=["fr1", "fr3"])
    ap.add_argument("--k", required=True, type=int)
    ap.add_argument("--cell", default=None, help="training package (default <scene>_clean)")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--cache", default=None, type=Path, help="match cache folder (default: from psolve_meta.json)")
    ap.add_argument("--nf-cameras", default=None, help="optional delivery/cameras_final.npz of an NF run of the same cell")
    ap.add_argument("--skip-solve", action="store_true")
    ap.add_argument("--skip-pixels", action="store_true")
    ap.add_argument("--px", type=float, default=3.0, help="placement threshold in pixels")
    ap.add_argument("--stride", type=int, default=4)
    ap.add_argument("--voxel", type=float, default=0.05)
    ap.add_argument("--depth-tol", type=float, default=0.05)
    a = ap.parse_args(argv)

    sys.path.insert(0, str(a.bundle / "Towards_Robuster_3DGS"))
    from robust3dgs.v3 import exp1_math as M
    from robust3dgs.v3 import pose_graph as PG
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v3 import ransac as RS

    mods = {"PR": PR, "RS": RS, "PG": PG, "M": M}
    cell = a.cell or "%s_clean" % a.scene
    root_cell = cell if (a.root / "data/pkg" / a.scene / cell / "score").exists() else "%s_clean" % a.scene
    pkg = a.root / "data/pkg" / a.scene
    tname = cell + ("" if cell.endswith("_k%d" % a.k) else "_k%d" % a.k) + "_robust"
    tdir = a.root / "outputs" / a.scene / "traj" / tname
    a.out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    nx = np.load(str(pkg / cell / "train" / "X.npz"), allow_pickle=False)
    X, names = np.asarray(nx["X"], dtype=np.float64), [str(x) for x in nx["names"]]
    zh = np.load(str(pkg / root_cell / "score" / "heldout.npz"), allow_pickle=False)
    G = np.asarray(zh["G_train"], dtype=np.float64)
    if len(G) != len(X):
        raise SystemExit("G_train and X have different lengths")
    Y_stored = np.asarray(np.load(str(tdir / "Y.npz"), allow_pickle=False)["Y"], dtype=np.float64) if (tdir / "Y.npz").exists() else None
    cache = a.cache
    if cache is None:
        cache = Path(json.load(open(tdir / "psolve_meta.json"))["cache"])
        if not cache.exists():                                         # copied tree: same folder name under --root
            cache = a.root / "outputs" / "match_cache_v3" / cache.name
    meta = json.load(open(cache / "meta.json"))
    intr = meta["inputs"]["intrinsics"]
    K = np.array([[intr["fx"], 0, intr["cx"]], [0, intr["fy"], intr["cy"]], [0, 0, 1.0]])
    z = np.load(str(cache / "matches.npz"), allow_pickle=False)

    print("A: %d candidate edges" % len(z["pairs"]), flush=True)
    variants, rows, summ, zfeat = part_a(a, mods, z, K, G, PR.SCENE_ID[a.scene])
    doc = {"scene": a.scene, "cell": cell, "k": a.k, "traj": tname, "cache": cache.name, "n_frames": len(X),
           "note": "diagnostic only: uses the reference poses of the training frames",
           "stored_edges_check": check_stored_edges(variants, tdir), "A_edges": summ}
    print("  stored edges reproduced: %s" % doc["stored_edges_check"].get("reproduces"), flush=True)
    for v in summ:
        print("  %-10s gap 1/3/10 rot median %s / %s / %s deg" % (v, *[fmt(summ[v][g]["rot_deg"]["median"], 3) for g in ("1", "3", "10")]), flush=True)
    doc["B_cycles"] = part_b(variants, G)
    print("C/D: pose graphs", flush=True)
    poses, doc["C_trajectories"] = part_c(a, mods, variants, X, G, Y_stored)
    doc["E_placement"] = None
    if not a.skip_pixels:
        print("E/F: per-pixel placement", flush=True)
        doc["E_placement"] = part_ef(a, poses, G, load_depths(pkg / "frames_train", names), K, zfeat)
    doc["wall_s"] = round(time.time() - t0, 1)

    tag = "%s_k%d" % (cell, a.k) if not cell.endswith("_k%d" % a.k) else cell
    with open(a.out / ("diag_%s.json" % tag), "w") as fh:
        json.dump(doc, fh, indent=1)
    with open(a.out / ("diag_%s.md" % tag), "w") as fh:
        fh.write(report(doc))
    keys = sorted({k for r in rows for k in r}, key=lambda s: (s not in ("i", "j", "gap"), s))
    with open(a.out / ("edges_%s.csv" % tag), "w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=keys)
        wr.writeheader()
        wr.writerows(rows)
    for name, P in poses.items():
        if name.startswith("Y_") and name != "Y_stored":
            np.savez(str(a.out / ("%s_%s.npz" % (name, tag))), Y=P, names=np.array(names))
    print("done in %.0f s -> %s" % (doc["wall_s"], a.out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
