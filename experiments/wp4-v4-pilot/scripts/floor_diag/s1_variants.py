"""Re-estimate the project's image+depth edges (gap 1/3/10 and the accepted loop pairs) under different camera / depth
models, with the SAME feature matches (the round-3 match cache and the round-4 loop match file), the same RANSAC streams
and the same reprojection refinement as s00_diag.part_a / s03_loops.cmd_edges.  CPU only.

    python s1_variants.py --scene fr1 --variants prep,ros_raw --parts gap,loops --k 3 --jobs 6

Variants (fr1; feature pixels of the prepared undistorted images are mapped back to raw pixels with WP2's own map):
  prep            current data: undistorted RGB + undistorted depth (nearest), K' = 546.75 / 543.09 / 320.08 / 251.85
  prep_rawdepth   K' rays, depth read from the RAW depth PNG at the raw pixel of the feature (= prep up to resampling)
  ros_raw         TUM recommendation: raw pixels, ROS default K 525 / 525 / 319.5 / 239.5, no undistortion of anything
  calib_nodist    raw pixels, TUM fr1 K 517.3 / 516.5 / 318.6 / 255.3, distortion ignored
  mixedA          colour rays from TUM's calibrated model (as prep); depth assumed registered to a ROS-default pinhole grid
  mixedKB         colour rays as prep; depth assumed registered to an undistorted pinhole grid with TUM's fr1 K
  <v>_dsdiv / <v>_dsmul   depth divided / multiplied by TUM's fr1 factor 1.035 (undo / apply it once more)
fr3: prep (535.4 / 539.2 / 320.1 / 247.6, raw = prepared bytes), ros (ROS default K), prep_dsdiv / prep_dsmul (x 1.035).
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402

_G = {}


def setup(scene):
    if _G.get("scene") == scene:
        return _G
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v3 import ransac as RS
    import s00_diag as D

    S = C.scene_info(scene)
    _G.clear()
    _G.update(scene=scene, S=S, PR=PR, RS=RS, D=D)
    if scene == "fr1":
        _G["Kn"], _ = C.fr1_Kn()
        _G["raw"] = C.load_depths(S, raw=True)
    _G["prepd"] = C.load_depths(S, raw=False)
    _G["M"] = {}
    return _G


def time_models(scene, src):
    """per training frame: M_i = T(t_c)^-1 T(t_c + delta_i) (depth-time camera -> colour-time camera).
    delta_i = a * (t_depth - t_rgb) + c from s3 (fr1: free fit; fr3: a = 0 fit); motion from the reference ('gt') or from
    the image-only trajectory Ye of the prep edges ('odo', interpolated between training frames)."""
    g = _G
    if src in g["M"]:
        return g["M"][src]
    S = g["S"]
    sd = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}[scene]
    dt = {f["rgb"]: float(f["dt_depth"]) for f in json.load(open(C.WP2DATA / sd / "split.json"))["frames"]}
    fit = json.load(open(C.OUT / ("s3_regtime_%s.json" % scene)))["summary"]["fits"]["free" if scene == "fr1" else "a=0"]
    a = fit.get("a", 0.0)
    c = fit["c_ms"] / 1000.0
    tc = S["ts"]
    delta = np.array([a * dt[n] + c for n in S["names"]])
    if src == "gtneg":                      # negative control: the opposite timing
        delta = -delta
    if src in ("gt", "gtneg"):
        gt = C.load_gt_txt(scene)
        Tc, Td = C.gt_interp(gt, tc), C.gt_interp(gt, tc + delta)
    else:
        from scipy.spatial.transform import Rotation, Slerp

        Y = np.load(str(C.OUT / ("Ye_%s_prep_k3.npz" % scene)))["Y"]
        sl = Slerp(tc, Rotation.from_matrix(Y[:, :3, :3]))

        def at(t):
            t = np.clip(t, tc[0], tc[-1])
            out = np.tile(np.eye(4), (len(t), 1, 1))
            out[:, :3, :3] = sl(t).as_matrix()
            for k in range(3):
                out[:, k, 3] = np.interp(t, tc, Y[:, k, 3])
            return out
        Tc, Td = at(tc), at(tc + delta)
    M = C.inv(Tc) @ Td
    g["M"][src] = (M, delta)
    return g["M"][src]


def time_corrected_depth(scene, src, f, uv, d, K):
    """depth of the colour feature's scene point at the COLOUR time: follow the point into the depth image taken at
    t_c + delta, sample there, move the sampled 3D point back to the colour-time camera, keep the colour ray."""
    M, _ = time_models(scene, src)
    Mi = C.inv(M[f])
    dep = _G["prepd"][f]
    x, y = C.norm_of(uv, K)
    z = d.copy()
    for _ in range(2):
        Pc = np.stack([x * z, y * z, z], 1)
        Pd = Pc @ Mi[:3, :3].T + Mi[:3, 3]
        ud = C.pix_of(Pd[:, 0] / Pd[:, 2], Pd[:, 1] / Pd[:, 2], K)
        zd = C.depth_nearest(dep, ud)
        xd, yd = C.norm_of(ud, K)
        Pd2 = np.stack([xd * zd, yd * zd, zd], 1)
        z = (Pd2 @ M[f][:3, :3].T + M[f][:3, 3])[:, 2]
    return z


def base_variant(v):
    for suf in ("_dsdiv", "_dsmul"):
        if v.endswith(suf):
            return v[: -len(suf)], (1 / C.TUM_DS["fr1"] if suf == "_dsdiv" else C.TUM_DS["fr1"])
    return v, 1.0


def arrays(v, i, j, uvi, uvj, di, dj):
    g = _G
    S = g["S"]
    b, fac = base_variant(v)
    if b in ("tcgt", "tcodo", "tcgtneg"):
        src = {"tcgt": "gt", "tcodo": "odo", "tcgtneg": "gtneg"}[b]
        K = S["K"]
        return (uvi, uvj, time_corrected_depth(g["scene"], src, i, uvi, di, K) * fac,
                time_corrected_depth(g["scene"], src, j, uvj, dj, K) * fac, K)
    if g["scene"] == "fr3":
        if b.startswith("prepf"):
            K = S["K"].copy()
            K[0, 0] *= float(b[5:])
            K[1, 1] *= float(b[5:])
        else:
            K = {"prep": S["K"], "ros": C.ROS_K}[b]
        return uvi, uvj, di * fac, dj * fac, K
    Kp = S["K"]
    if b == "prep":
        return uvi, uvj, di * fac, dj * fac, Kp
    if b.startswith("prepf"):                 # focal length of the prepared camera scaled by a factor (centre kept)
        Kf = Kp.copy()
        Kf[0, 0] *= float(b[5:])
        Kf[1, 1] *= float(b[5:])
        return uvi, uvj, di * fac, dj * fac, Kf
    raw = g["raw"]
    ri, rj = C.undist_to_raw(uvi, g["Kn"]), C.undist_to_raw(uvj, g["Kn"])
    if b == "prep_rawdepth":
        return uvi, uvj, C.depth_nearest(raw[i], ri) * fac, C.depth_nearest(raw[j], rj) * fac, Kp
    if b in ("ros_raw", "calib_nodist"):
        K = C.ROS_K if b == "ros_raw" else C.FR1_K
        return ri, rj, C.depth_nearest(raw[i], ri) * fac, C.depth_nearest(raw[j], rj) * fac, K
    if b in ("mixedA", "mixedKB"):
        Kd = C.ROS_K if b == "mixedA" else C.FR1_K
        xi, yi = C.norm_of(uvi, Kp)
        xj, yj = C.norm_of(uvj, Kp)
        ai, aj = C.pix_of(xi, yi, Kd), C.pix_of(xj, yj, Kd)
        return uvi, uvj, C.depth_nearest(raw[i], ai) * fac, C.depth_nearest(raw[j], aj) * fac, Kp
    raise ValueError(v)


def quality(D, Z, K, Pa, Pb, ua, ub):
    """GT-free self-consistency of an edge on its final inliers: median symmetric reprojection (px) and 3D residual (m)."""
    f, b = D.sym_reproj(Z, K, Pa, Pb, ua, ub)
    r2 = np.concatenate([np.linalg.norm(f, axis=1), np.linalg.norm(b, axis=1)])
    r3 = np.linalg.norm(Pa @ Z[:3, :3].T + Z[:3, 3] - Pb, axis=1)
    return float(np.median(r2)), float(np.median(r3))


def gap_job(args):
    scene, v, k = args
    g = setup(scene)
    S, PR, RS, D = g["S"], g["PR"], g["RS"], g["D"]
    z = np.load(str(C.ROOT / "outputs/match_cache_v3" / C.CACHE[scene] / "matches.npz"), allow_pickle=False)
    pairs, KZ, RZ, rec = [], [], [], []
    t0 = time.time()
    for i, j, nm, nc, ns in z["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        cand0 = z["cand_" + kp]
        samp0 = cand0[z["samp_" + kp]]
        uvi_all, uvj_all, di_all, dj_all, K = arrays(v, i, j, z["uvi_" + kp].astype(np.float64), z["uvj_" + kp].astype(np.float64),
                                                     z["di_" + kp], z["dj_" + kp])
        ok_d = C.valid(di_all) & C.valid(dj_all)
        cand = cand0[ok_d[cand0]]
        samp = samp0[ok_d[samp0]]
        uvi, uvj = uvi_all[samp], uvj_all[samp]
        Pi, Pj = D.backproject(uvi, di_all[samp], K), D.backproject(uvj, dj_all[samp], K)
        r = RS.ransac(Pi, Pj, RS.edge_rng(S["sid"], k, i, j))
        if not r["accepted"]:
            continue
        inl = r["inliers"]
        Z0 = r["Z"]
        Z1 = D.refine_reproj(PR, Z0, K, Pi[inl], Pj[inl], uvi[inl], uvj[inl])
        ua, ub = uvi_all[cand], uvj_all[cand]
        Pa, Pb = D.backproject(ua, di_all[cand], K), D.backproject(ub, dj_all[cand], K)
        f, b = D.sym_reproj(Z1, K, Pa, Pb, ua, ub)
        ok = (np.linalg.norm(f, axis=1) < 3.0) & (np.linalg.norm(b, axis=1) < 3.0)
        Z2 = D.refine_reproj(PR, Z1, K, Pa[ok], Pb[ok], ua[ok], ub[ok]) if ok.sum() >= 16 else Z1
        q2, q3 = quality(D, Z2, K, Pa[ok], Pb[ok], ua[ok], ub[ok]) if ok.sum() >= 3 else (np.nan, np.nan)
        pairs.append((i, j)); KZ.append(Z0); RZ.append(Z2)
        rec.append([len(cand0), len(cand), len(samp0), len(samp), r["n_inliers"], int(ok.sum()), q2, q3])
    np.savez(str(C.OUT / ("gap_%s_%s_k%d.npz" % (scene, v, k))), pairs=np.array(pairs), kabsch_Z=np.array(KZ),
             reproj_all_Z=np.array(RZ), rec=np.array(rec, dtype=np.float64),
             rec_cols=np.array(["n_cand0", "n_cand", "n_samp0", "n_samp", "ransac_inliers", "n_all_inliers", "med_reproj_px", "med_3d_m"]))
    return "gap %s %s k%d: %d edges, %.0f s" % (scene, v, k, len(pairs), time.time() - t0)


def loop_job(args):
    scene, v, k = args
    g = setup(scene)
    S, PR, RS, D = g["S"], g["PR"], g["RS"], g["D"]
    z = np.load(str(C.PILOT / "outputs/loops" / ("match_%s.npz" % scene)), allow_pickle=False)
    acc = np.load(str(C.PILOT / "outputs/loops" / ("loops_%s_k%d.npz" % (scene, k))), allow_pickle=False)
    pairs, RZ, rec = [], [], []
    t0 = time.time()
    for i, j in acc["pairs"]:
        i, j = int(i), int(j)
        kp = "%d_%d" % (i, j)
        uvi0, uvj0, di0, dj0, samp0 = (z[x + kp] for x in ("uvi_", "uvj_", "di_", "dj_", "samp_"))
        uvi, uvj, di, dj, K = arrays(v, i, j, uvi0.astype(np.float64), uvj0.astype(np.float64), di0, dj0)
        keep = C.valid(di) & C.valid(dj)
        newidx = np.cumsum(keep) - 1
        samp = newidx[samp0[keep[samp0]]]
        uvi, uvj, di, dj = uvi[keep], uvj[keep], di[keep], dj[keep]
        Pa, Pb = D.backproject(uvi, di, K), D.backproject(uvj, dj, K)
        r = RS.ransac(Pa[samp], Pb[samp], RS.edge_rng(S["sid"], k, i, j))
        if not r["accepted"]:
            continue
        Z0 = r["Z"]
        si = samp[r["inliers"]]
        Z1 = D.refine_reproj(PR, Z0, K, Pa[si], Pb[si], uvi[si], uvj[si])
        f, b = D.sym_reproj(Z1, K, Pa, Pb, uvi, uvj)
        ok = (np.linalg.norm(f, axis=1) < 3.0) & (np.linalg.norm(b, axis=1) < 3.0)
        Z = D.refine_reproj(PR, Z1, K, Pa[ok], Pb[ok], uvi[ok], uvj[ok]) if ok.sum() >= 16 else Z1
        q2, q3 = quality(D, Z, K, Pa[ok], Pb[ok], uvi[ok], uvj[ok]) if ok.sum() >= 3 else (np.nan, np.nan)
        pairs.append((i, j)); RZ.append(Z)
        rec.append([len(keep), int(keep.sum()), len(samp0), len(samp), r["n_inliers"], int(ok.sum()), q2, q3])
    np.savez(str(C.OUT / ("loops_%s_%s_k%d.npz" % (scene, v, k))), pairs=np.array(pairs), reproj_all_Z=np.array(RZ),
             rec=np.array(rec, dtype=np.float64),
             rec_cols=np.array(["n_cand0", "n_cand", "n_samp0", "n_samp", "ransac_inliers", "n_all_inliers", "med_reproj_px", "med_3d_m"]))
    return "loops %s %s k%d: %d edges, %.0f s" % (scene, v, k, len(pairs), time.time() - t0)


def _run(job):
    part, args = job
    return gap_job(args) if part == "gap" else loop_job(args)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--variants", required=True)
    ap.add_argument("--parts", default="gap,loops")
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    C.OUT.mkdir(exist_ok=True)
    jobs = [(p, (a.scene, v, a.k)) for p in a.parts.split(",") for v in a.variants.split(",")]
    jobs.sort(key=lambda t: t[0] != "loops")          # long jobs first
    if a.jobs <= 1:
        for jb in jobs:
            print(_run(jb), flush=True)
        return
    import multiprocessing as mp

    with mp.get_context("fork").Pool(min(a.jobs, len(jobs))) as p:
        for msg in p.imap_unordered(_run, jobs):
            print(msg, flush=True)


if __name__ == "__main__":
    main()
