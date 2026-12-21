"""Metrics of the re-estimated edges per variant (as s05_scale_check.py), GT-free edge quality, and the effect on the
trajectory-level fits of s05 (drift fit kappa on Clean, B1 on Clean, edges+loops without prior).

    python s2_report_variants.py fr1 prep,ros_raw,...
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402


def sim3_rmse_cm(P, G, with_scale=True):
    a, b = P[:, :3, 3], G[:, :3, 3]
    ca, cb = a.mean(0), b.mean(0)
    A, Bc = a - ca, b - cb
    U, S, Vt = np.linalg.svd(A.T @ Bc)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A ** 2).sum() if with_scale else 1.0
    return float(np.sqrt(((s * A @ R.T + cb - b) ** 2).sum(1).mean()) * 100.0), float(s)


def load_edges(scene, v, k=3):
    g = np.load(str(C.OUT / ("gap_%s_%s_k%d.npz" % (scene, v, k))))
    E = {nm: [(int(i), int(j), Z) for (i, j), Z in zip(g["pairs"], g[nm + "_Z"])] for nm in ("kabsch", "reproj_all")}
    rec = {"gap": (g["rec"], [str(x) for x in g["rec_cols"]])}
    lp = C.OUT / ("loops_%s_%s_k%d.npz" % (scene, v, k))
    L = None
    if lp.exists():
        lz = np.load(str(lp))
        L = [(int(i), int(j), Z) for (i, j), Z in zip(lz["pairs"], lz["reproj_all_Z"])]
        rec["loops"] = (lz["rec"], [str(x) for x in lz["rec_cols"]])
    return E, L, rec


def quality_summary(rec):
    arr, cols = rec
    c = {n: arr[:, i] for i, n in enumerate(cols)}
    return {"n_edges": int(len(arr)), "kept_cand_fraction": float(np.median(c["n_cand"] / np.maximum(c["n_cand0"], 1))),
            "ransac_inlier_fraction_median": float(np.median(c["ransac_inliers"] / np.maximum(c["n_samp"], 1))),
            "reproj_inlier_fraction_median": float(np.median(c["n_all_inliers"] / np.maximum(c["n_cand"], 1))),
            "median_reproj_px_median": float(np.nanmedian(c["med_reproj_px"])),
            "median_3d_residual_mm_median": float(np.nanmedian(c["med_3d_m"]) * 1000)}


def main():
    import s04_backends as B
    import fastpg as F

    scene = sys.argv[1]
    variants = sys.argv[2].split(",")
    S = C.scene_info(scene)
    G = S["G"]
    res = {}
    for v in variants:
        E, L, rec = load_edges(scene, v)
        r = {"quality_gap (GT-free)": quality_summary(rec["gap"])}
        if L is not None:
            r["quality_loops (GT-free)"] = quality_summary(rec["loops"])
        sets = [("kabsch gap", E["kabsch"]), ("reproj_all gap", E["reproj_all"]),
                ("reproj_all gap1", [e for e in E["reproj_all"] if e[1] - e[0] == 1]),
                ("reproj_all gap3", [e for e in E["reproj_all"] if e[1] - e[0] == 3]),
                ("reproj_all gap10", [e for e in E["reproj_all"] if e[1] - e[0] == 10])]
        if L is not None:
            sets.append(("loops", L))
        for nm, es in sets:
            r["slopes " + nm] = C.slopes(es, G)
            if nm in ("reproj_all gap", "reproj_all gap10", "loops", "kabsch gap"):
                r["rotation " + nm] = C.rot_slopes(es, G)
        r["ratio by speed, reproj_all gap"] = C.ratio_by_speed(E["reproj_all"], G, S["ts"])
        r["scale+lever fit, reproj_all gap"] = C.scale_lever_fit(E["reproj_all"], G)
        if L is not None:
            r["scale+lever fit, loops"] = C.scale_lever_fit(L, G)
            r["scale+lever fit, gap+loops"] = C.scale_lever_fit(E["reproj_all"] + L, G)
        if L is not None:
            th, Xd = B.fit_drift_to_edges(G.copy(), E["reproj_all"] + L)
            r["driftfit on Clean, reproj_all+loops"] = {"kappa_pct": float(th[0] * 100), "omega_deg": np.degrees(th[1:]).round(3).tolist(),
                                                        "centre_cm": F.metrics(Xd, G)[0], "se3_aligned_cm": sim3_rmse_cm(Xd, G, False)[0]}
            Ye, rec_e = F.solve(G.copy(), E["reproj_all"] + L, priors=(), fixed=(0,), max_iters=100)
            se3, _ = sim3_rmse_cm(Ye, G, False)
            s3, sc = sim3_rmse_cm(Ye, G, True)
            allE = E["reproj_all"] + L
            ii = np.array([e[0] for e in allE]); jj = np.array([e[1] for e in allE]); Zs = np.array([e[2] for e in allE])
            rn = np.linalg.norm(F.se3_log(F.inv(Zs) @ F.inv(Ye[jj]) @ Ye[ii]) / F.EDGE_SIGMA, axis=1)
            r["edges+loops, no prior, frame 0 fixed"] = {"centre_cm": F.metrics(Ye, G)[0], "rot_deg": F.metrics(Ye, G)[1],
                                                         "se3_aligned_cm": se3, "sim3_aligned_cm": s3, "sim3_scale": sc,
                                                         "GT-free final_cost": float(rec_e["final_cost"]),
                                                         "GT-free median_normalised_edge_residual": float(np.median(rn)),
                                                         "end_state": rec_e["end_state"]}
            np.savez(str(C.OUT / ("Ye_%s_%s_k3.npz" % (scene, v))), Y=Ye)
        Y1, _ = F.solve(G.copy(), E["reproj_all"], priors=B.priors_to(G))
        se3, _ = sim3_rmse_cm(Y1, G, False)
        s3, sc = sim3_rmse_cm(Y1, G, True)
        r["B1 on Clean"] = {"centre_cm": F.metrics(Y1, G)[0], "rot_deg": F.metrics(Y1, G)[1], "se3_aligned_cm": se3,
                            "sim3_aligned_cm": s3, "sim3_scale": sc}
        np.savez(str(C.OUT / ("Y1_%s_%s_k3.npz" % (scene, v))), Y=Y1)
        res[v] = r
        json.dump(r, open(C.OUT / ("s2_%s_%s.json" % (scene, v)), "w"), indent=1)
        print("== %s %s" % (scene, v))
        for a, b in r.items():
            print("  %-42s %s" % (a, json.dumps(b)))
        sys.stdout.flush()
    json.dump(res, open(C.OUT / ("s2_variants_%s_%s.json" % (scene, variants[0])), "w"), indent=1)


if __name__ == "__main__":
    main()
