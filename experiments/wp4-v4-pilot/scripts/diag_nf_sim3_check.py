"""GT-free SE(3) vs Sim(3) re-anchoring of NF's final training cameras (Clean, round 3).

Fits are between NF's final cameras and the noisy input X (on Clean, X equals the reference),
so the fit itself never reads the reference. Reports centre RMSE before/after each fit, the
fitted scale, and the mean camera-frame offset left after each fit.
Usage: python nf_sim3_check.py <data/tool root>
"""
import sys, os
import numpy as np

root = sys.argv[1]


def umeyama(src, dst, with_scale):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    cov = xd.T @ xs / len(src)
    U, S, Vt = np.linalg.svd(cov)
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    if with_scale:
        var_s = (xs ** 2).sum() / len(src)
        s = np.trace(np.diag(S) @ D) / var_s
    else:
        s = 1.0
    t = mu_d - s * R @ mu_s
    return s, R, t


def rmse(a, b):
    return float(np.sqrt(((a - b) ** 2).sum(1).mean()))


for scene in ("fr1", "fr3"):
    X = np.load(os.path.join(root, f"data/pkg/{scene}/{scene}_clean/train/X.npz"), allow_pickle=True)
    Xc = X["X"][:, :3, 3]
    XR = X["X"][:, :3, :3]
    for k in (3, 4, 5):
        p = os.path.join(root, f"outputs/{scene}/runs/{scene}_clean_k{k}_nf/delivery/cameras_final.npz")
        d = np.load(p, allow_pickle=True)
        base = lambda n: os.path.basename(str(n))
        assert [base(n) for n in d["names"]] == [base(n) for n in X["names"]], "frame order differs"
        Y = d["c2w_metric_cv"]
        Yc = Y[:, :3, 3]
        raw = rmse(Yc, Xc)
        out = [f"{scene} k{k}: raw {raw*100:.2f} cm"]
        for name, ws in (("SE3", False), ("Sim3", True)):
            s, R, t = umeyama(Yc, Xc, ws)
            Ya = (s * (R @ Yc.T)).T + t
            # residual offset expressed in each input camera's frame (x right, y down, z forward)
            res_cam = np.einsum("nji,nj->ni", XR, Ya - Xc)
            out.append(f"{name}: s={s:.4f} rmse {rmse(Ya, Xc)*100:.2f} cm, mean cam-frame residual "
                       f"[{', '.join(f'{v*100:.2f}' for v in res_cam.mean(0))}] cm")
        # raw camera-frame offset of NF relative to X
        raw_cam = np.einsum("nji,nj->ni", XR, Yc - Xc)
        out.append(f"raw mean cam-frame offset [{', '.join(f'{v*100:.2f}' for v in raw_cam.mean(0))}] cm")
        print(" | ".join(out))
