"""Is the length deficit a true scale, or an artefact of the mocap-to-camera (hand-eye) calibration?

If the true camera pose is G dX (dX = [dR | dt], a residual error of TUM's mocap-to-optical-frame calibration), the image
edge should equal  dX^-1 (G_j^-1 G_i) dX,  i.e.
    rotation:     w_e = s_r dR^T w_g                     (w = rotation vectors; s_r = rotation-magnitude scale)
    translation:  dR t_e = s (t_g + (R_g - I) dt)         (s = translation scale, dt = lever arm in camera frame)
Fitted robustly (Huber IRLS) on the reproj_all gap edges + loops of a variant.  Also reports the per-axis slopes after
removing dR, so axis-coupling artefacts of the per-axis numbers become visible.

    python s2b_handeye.py fr1 prep,ros_raw
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402


def huber_lstsq(A, y, iters=30, k=1.5):
    w = np.ones(len(y))
    for _ in range(iters):
        sw = np.sqrt(w)
        th, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
        r = y - A @ th
        sc = 1.4826 * np.median(np.abs(r))
        w = np.where(np.abs(r) <= k * sc, 1.0, k * sc / np.maximum(np.abs(r), 1e-12))
    Aw = A * np.sqrt(w)[:, None]
    cov = float((w * r * r).sum() / max(len(y) - A.shape[1], 1)) * np.linalg.inv(Aw.T @ Aw)
    return th, np.sqrt(np.diag(cov)), sc


def procrustes_scaled(X, Y, w=None):
    """Y ~ s R X (rows are vectors); returns s, R."""
    w = np.ones(len(X)) if w is None else w
    H = (X * w[:, None]).T @ Y
    U, S, Vt = np.linalg.svd(H)
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    s = float((S * np.diag(D)).sum() / (w[:, None] * X * X).sum())
    return s, R


def fit(E, G):
    ii = np.array([x[0] for x in E]); jj = np.array([x[1] for x in E]); Z = np.array([x[2] for x in E])
    Tg = C.inv(G[jj]) @ G[ii]
    wg, we = C.so3_log(Tg[:, :3, :3]), C.so3_log(Z[:, :3, :3])
    # robust scaled Procrustes on rotation vectors (IRLS on residual norm)
    w = np.ones(len(wg))
    for _ in range(20):
        s_r, Rm = procrustes_scaled(wg, we, w)          # we ~ s_r Rm wg ; Rm = dR^T
        r = np.linalg.norm(we - s_r * wg @ Rm.T, axis=1)
        sc = 1.4826 * np.median(r)
        w = np.where(r <= 1.5 * sc, 1.0, 1.5 * sc / np.maximum(r, 1e-12))
    dR = Rm.T
    ang = float(C.rot_deg(dR))
    out = {"rotation": {"s_r": s_r, "handeye_rotation_deg": ang, "handeye_rotvec_deg": np.degrees(C.so3_log(dR[None])[0]).round(3).tolist()}}
    we_c = we @ dR.T                                     # rotate image rotation vectors into the mocap camera axes
    out["rotation"]["per_axis_slopes_after_dR"] = [float((wg[:, a] * we_c[:, a]).sum() / (wg[:, a] ** 2).sum()) for a in range(3)]
    out["rotation"]["per_axis_slopes_raw"] = [float((wg[:, a] * we[:, a]).sum() / (wg[:, a] ** 2).sum()) for a in range(3)]
    # translations
    te_c = Z[:, :3, 3] @ dR.T                            # dR t_e
    tg, Rg = Tg[:, :3, 3], Tg[:, :3, :3]
    n = len(E)
    y = te_c.reshape(-1)
    A = np.zeros((3 * n, 4))
    A[:, 0] = tg.reshape(-1)
    A[:, 1:] = (Rg - np.eye(3)).reshape(3 * n, 3)
    th, se, sc = huber_lstsq(A[:, :1], y)
    out["translation, scale only (after dR)"] = {"s": float(th[0]), "se_s": float(se[0]), "robust_sigma_mm": float(sc * 1000)}
    th, se, sc = huber_lstsq(A, y)
    out["translation, scale + lever arm (after dR)"] = {"s": float(th[0]), "se_s": float(se[0]),
                                                        "lever_arm_cm": (th[1:] / th[0] * 100).round(3).tolist(),
                                                        "se_lever_arm_cm": (se[1:] / th[0] * 100).round(3).tolist(),
                                                        "robust_sigma_mm": float(sc * 1000)}
    s_ = th[0]
    resid_axes = te_c - s_ * (tg + np.einsum("nij,j->ni", Rg - np.eye(3), th[1:] / s_))
    out["per_axis_translation_slopes_after_dR"] = [float((tg[:, a] * te_c[:, a]).sum() / (tg[:, a] ** 2).sum()) for a in range(3)]
    ng = np.linalg.norm(tg, axis=1)
    m = ng > 0.05
    out["norm_ratio_median"] = float(np.median(np.linalg.norm(te_c, axis=1)[m] / ng[m]))
    return out


def main():
    scene = sys.argv[1]
    S = C.scene_info(scene)
    G = S["G"]
    res = {}
    for v in sys.argv[2].split(","):
        g = np.load(str(C.OUT / ("gap_%s_%s_k3.npz" % (scene, v))))
        E = [(int(i), int(j), Z) for (i, j), Z in zip(g["pairs"], g["reproj_all_Z"])]
        lz = np.load(str(C.OUT / ("loops_%s_%s_k3.npz" % (scene, v))))
        L = [(int(i), int(j), Z) for (i, j), Z in zip(lz["pairs"], lz["reproj_all_Z"])]
        res[v] = {"gap+loops": fit(E + L, G), "gap only": fit(E, G), "loops only": fit(L, G)}
        print("== %s %s" % (scene, v))
        for k, r in res[v].items():
            print("  %-10s %s" % (k, json.dumps(r)))
    json.dump(res, open(C.OUT / ("s2b_handeye_%s_%s.json" % (scene, sys.argv[2].split(",")[0])), "w"), indent=1)


if __name__ == "__main__":
    main()
