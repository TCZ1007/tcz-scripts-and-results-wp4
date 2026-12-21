"""Split a trajectory's centre error (vs the reference) into gauge, smooth and per-frame parts.

Scoring-side diagnostic (reads the reference). Only pilot / CPU-stage trajectories (k3, and the
CPU-stage Clean B1 solves k3-k5) are used, so no formal (k4/k5) output is scored here.
Usage: python b3_error_split.py <data/tool root> <wsl traj root> <cpu outputs dir>
"""
import sys, os
import numpy as np

tool, wsl, cpu = sys.argv[1:4]


def umeyama(src, dst, with_scale):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    U, S, Vt = np.linalg.svd(xd.T @ xs / len(src))
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / ((xs ** 2).sum() / len(src)) if with_scale else 1.0
    return s, R, mu_d - s * R @ mu_s


def rms(e):
    return float(np.sqrt((e ** 2).sum(1).mean()))


def smooth(e, sigma):
    n = len(e)
    idx = np.arange(n)
    w = np.exp(-0.5 * ((idx[:, None] - idx[None, :]) / sigma) ** 2)
    w /= w.sum(1, keepdims=True)
    return w @ e


def rot_angle_deg(Ra, Rb):
    c = (np.einsum("nij,nij->n", Ra, Rb) - 1) / 2
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def base(n):
    return os.path.basename(str(n))


for scene in ("fr1", "fr3"):
    ref = np.load(os.path.join(tool, f"data/pkg/{scene}/{scene}_clean/train/X.npz"), allow_pickle=True)
    rnames = [base(n) for n in ref["names"]]
    G = ref["X"]
    items = [(f"B1 Clean k{k}", os.path.join(cpu, f"Y_reproj_all_{scene}_clean_k{k}.npz")) for k in (3, 4, 5)]
    items += [("B3 Mixed k3", os.path.join(wsl, f"{scene}/traj/{scene}_pose_rot_2deg__pose_trans_3cm_k3_b3/Y.npz")),
              ("Robust Mixed k3", os.path.join(wsl, f"{scene}/traj/{scene}_pose_rot_2deg__pose_trans_3cm_k3_robust/Y.npz"))]
    for label, path in items:
        if not os.path.exists(path):
            print(scene, label, "missing", path)
            continue
        d = np.load(path, allow_pickle=True)
        names = [base(n) for n in d["names"]] if "names" in d.files else rnames
        assert names == rnames, (scene, label, "frame order differs")
        Y = d["Y"]
        Yc, Gc = Y[:, :3, 3], G[:, :3, 3]
        raw = rms(Yc - Gc)
        _, R, t = umeyama(Yc, Gc, False)
        e_se3 = (R @ Yc.T).T + t - Gc
        s3, R3, t3 = umeyama(Yc, Gc, True)
        e_sim3 = (s3 * (R3 @ Yc.T)).T + t3 - Gc
        out = [f"{scene} {label}: raw {raw*100:.2f}", f"SE3 {rms(e_se3)*100:.2f}",
               f"Sim3 {rms(e_sim3)*100:.2f} (s={s3:.4f})"]
        for sig in (3, 10):
            lo = smooth(e_se3, sig)
            out.append(f"sigma{sig}: smooth {rms(lo)*100:.2f} / per-frame {rms(e_se3-lo)*100:.2f}")
        ang = rot_angle_deg(Y[:, :3, :3], G[:, :3, :3])
        out.append(f"rot rms {np.sqrt((ang**2).mean()):.2f} deg")
        print(" | ".join(out))
