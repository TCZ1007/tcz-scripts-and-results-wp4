"""Image-vs-mocap time offset and how much of the image-based trajectories' residual it explains.  (reads the reference)

(a) Edge level: the project's own gap edges (reproj_all, k3) and loop edges (k3) against reference relative poses taken
    from groundtruth.txt INTERPOLATED at (t_i + tau, t_j + tau), t = colour timestamps of the training frames.
(b) Trajectory level: image-based trajectories (edges+loops without prior; B1 on Clean; round-3 Robust; NF final
    cameras) against the interpolated reference at t + tau: unaligned centre RMSE, SE(3)- and Sim(3)-aligned ATE.
(c) Size of a pure timing error: RMS of |v| tau and |omega| tau over the training frames.

    python s4_time_offset.py fr1|fr3
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402

TAUS_MS = np.arange(-40, 41, 2)


def ate(P, G, mode):
    a, b = P[:, :3, 3], G[:, :3, 3]
    if mode == "none":
        return float(np.sqrt(((a - b) ** 2).sum(1).mean()) * 100)
    ca, cb = a.mean(0), b.mean(0)
    A, Bc = a - ca, b - cb
    U, S, Vt = np.linalg.svd(A.T @ Bc)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = (S * np.diag(D)).sum() / (A ** 2).sum() if mode == "sim3" else 1.0
    return float(np.sqrt(((s * A @ R.T + cb - b) ** 2).sum(1).mean()) * 100)


def rot_rms(P, G):
    E = C.inv(G) @ P
    return float(np.sqrt((C.rot_deg(E[:, :3, :3]) ** 2).mean()))


def main():
    import fastpg as F

    scene = sys.argv[1]
    S = C.scene_info(scene)
    G = S["G"]
    t = np.array([float(n.split("/")[-1][:-4]) for n in S["names"]])
    assert np.allclose(t, S["ts"], atol=1e-5), "X.npz timestamps are not the colour timestamps"
    gt = C.load_gt_txt(scene)
    out = {"scene": scene}
    G0 = C.gt_interp(gt, t)
    dG = C.inv(G) @ G0
    out["nearest_row_vs_interpolated_at_rgb_time"] = {"centre_rms_mm": float(np.sqrt((np.linalg.norm(dG[:, :3, 3], axis=1) ** 2).mean()) * 1000),
                                                      "rot_rms_deg": float(np.sqrt((C.rot_deg(dG[:, :3, :3]) ** 2).mean()))}
    # (c) speeds
    Gp, Gm = C.gt_interp(gt, t + 0.005), C.gt_interp(gt, t - 0.005)
    D = C.inv(Gm) @ Gp
    v = np.linalg.norm(Gp[:, :3, 3] - Gm[:, :3, 3], axis=1) / 0.01
    w = C.rot_deg(D[:, :3, :3]) / 0.01
    out["speeds"] = {"v_m_s_median": float(np.median(v)), "v_m_s_rms": float(np.sqrt((v ** 2).mean())),
                     "w_deg_s_median": float(np.median(w)), "w_deg_s_rms": float(np.sqrt((w ** 2).mean()))}
    for tau in (5, 10, 20):
        out["speeds"]["pure timing error at %d ms: centre rms mm / rot rms deg" % tau] = [
            float(np.sqrt((v ** 2).mean()) * tau), float(np.sqrt((w ** 2).mean()) * tau / 1000)]
    # (a) edges
    g = np.load(str(C.PILOT / "outputs/loops" / ("gap_%s_k3.npz" % scene)))
    lz = np.load(str(C.PILOT / "outputs/loops" / ("loops_%s_k3.npz" % scene)))
    sets = {"gap1": None, "gap3": None, "gap10": None, "loops": None}
    gp, gZ = g["reproj_all_pairs"], g["reproj_all_Z"]
    for gg in (1, 3, 10):
        m = (gp[:, 1] - gp[:, 0]) == gg
        sets["gap%d" % gg] = (gp[m], gZ[m])
    sets["loops"] = (lz["pairs"], lz["Z"])
    edge_tab = {}
    for nm, (pairs, Z) in sets.items():
        rows = []
        for tau in TAUS_MS:
            Gt = C.gt_interp(gt, t + tau / 1000.0)
            Tg = C.inv(Gt[pairs[:, 1]]) @ Gt[pairs[:, 0]]
            E = C.inv(Z) @ Tg
            te = np.linalg.norm(E[:, :3, 3], axis=1) * 100
            re = C.rot_deg(E[:, :3, :3])
            xi = F.se3_log(E) / F.EDGE_SIGMA
            r = np.linalg.norm(xi, axis=1)
            hub = np.where(r <= 1, 0.5 * r * r, r - 0.5).sum()
            rows.append([float(tau), float(np.median(re)), float(np.median(te)), float(hub), float(np.sqrt((re ** 2).mean()))])
        rows = np.array(rows)
        best = {k: float(rows[np.argmin(rows[:, c]), 0]) for k, c in (("rot_median", 1), ("trans_median", 2), ("huber", 3), ("rot_rms", 4))}
        i0 = int(np.nonzero(rows[:, 0] == 0)[0][0])
        ib = int(np.argmin(rows[:, 3]))
        edge_tab[nm] = {"n": int(len(pairs)), "best_tau_ms": best,
                        "at_0ms": {"rot_med_deg": rows[i0, 1], "trans_med_cm": rows[i0, 2]},
                        "at_best_huber": {"tau_ms": rows[ib, 0], "rot_med_deg": rows[ib, 1], "trans_med_cm": rows[ib, 2]},
                        "curve_tau_rotmed_transmed": rows[:, :3].round(4).tolist()}
    out["edges_vs_interpolated_reference"] = edge_tab
    # (b) trajectories
    traj = {}
    cand = {"edges+loops no prior (prep, s2)": C.OUT / ("Ye_%s_prep_k3.npz" % scene),
            "B1 on Clean (prep, s2)": C.OUT / ("Y1_%s_prep_k3.npz" % scene),
            "edges+loops no prior (tcgt, s2)": C.OUT / ("Ye_%s_tcgt_k3.npz" % scene),
            "B1 on Clean (tcgt, s2)": C.OUT / ("Y1_%s_tcgt_k3.npz" % scene),
            "round-3 Robust k3": C.ROOT / "outputs" / scene / "traj" / ("%s_clean_k3_robust" % scene) / "Y.npz",
            "NF final k3": C.ROOT / "outputs" / scene / "runs" / ("%s_clean_k3_nf" % scene) / "delivery/cameras_final.npz",
            "NF final k4": C.ROOT / "outputs" / scene / "runs" / ("%s_clean_k4_nf" % scene) / "delivery/cameras_final.npz"}
    for nm, p in cand.items():
        if not p.exists():
            continue
        zz = np.load(str(p), allow_pickle=False)
        P = np.asarray(zz["Y"] if "Y" in zz.files else zz["c2w_metric_cv"], dtype=np.float64)
        rows = []
        for tau in TAUS_MS:
            Gt = C.gt_interp(gt, t + tau / 1000.0)
            rows.append([float(tau), ate(P, Gt, "none"), ate(P, Gt, "se3"), ate(P, Gt, "sim3"), rot_rms(P, Gt)])
        rows = np.array(rows)
        i0 = int(np.nonzero(rows[:, 0] == 0)[0][0])
        rec = {"vs_project_G_nearest_row": {"centre_cm": ate(P, G, "none"), "se3_cm": ate(P, G, "se3"), "sim3_cm": ate(P, G, "sim3"),
                                            "rot_rms_deg": rot_rms(P, G)},
               "interp_tau0": {"centre_cm": rows[i0, 1], "se3_cm": rows[i0, 2], "sim3_cm": rows[i0, 3], "rot_rms_deg": rows[i0, 4]}}
        for c, k in ((1, "centre_cm"), (2, "se3_cm"), (3, "sim3_cm"), (4, "rot_rms_deg")):
            ib = int(np.argmin(rows[:, c]))
            rec["best_" + k] = {"tau_ms": rows[ib, 0], "value": rows[ib, c]}
        traj[nm] = rec
    out["trajectories_vs_interpolated_reference"] = traj
    json.dump(out, open(C.OUT / ("s4_time_%s.json" % scene), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "edges_vs_interpolated_reference"}, indent=1))
    for nm, r in edge_tab.items():
        print(nm, r["n"], r["best_tau_ms"], r["at_0ms"], r["at_best_huber"])


if __name__ == "__main__":
    main()
