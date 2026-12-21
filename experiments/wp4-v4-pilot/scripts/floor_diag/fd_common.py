"""Shared helpers for the fr1 'image != mocap' floor diagnostic (post-hoc, reads the reference, CPU only).

Reads project data read-only; writes only into this scratchpad folder.
Conventions as in the project: c2w poses, metric OpenCV; edge Z_{j<-i} maps p_j ~ R p_i + t (= G_j^-1 G_i).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = Path("/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot")
ROOT = PILOT / "data" / "tool"
BUNDLE = PILOT.parent / "wp4-v3-direct" / "code" / "wp4v3_bundle_20261216d"
WP2DATA = Path("/mnt/f/ETH/Vision Algorithm/WP2/vamr_scripts/wp2v2_for_wp4/data")
RAW1 = HERE / "raw" / "rgbd_dataset_freiburg1_desk"
RAW3 = Path("/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp1-tum-baseline/data/tum/"
            "rgbd_dataset_freiburg3_long_office_household")
OUT = HERE / "out"
CACHE = {"fr1": "c2692fe9aeec9c24ead207a474dad963a8fc678105611262d0ad8cbebd2ff5f3",
         "fr3": "ed8506754cbaf13152364f0993f09092a25f7feba33aab3d90e86c6a54c69a97"}
SCENE_ID = {"fr1": 1, "fr3": 3}

for p in (BUNDLE / "Towards_Robuster_3DGS", PILOT / "scripts", PILOT / "sim_loop_drift", BUNDLE / "wp2gen"):
    sys.path.insert(0, str(p))

# ---- camera models
FR1_K = np.array([[517.3, 0, 318.6], [0, 516.5, 255.3], [0, 0, 1.0]])          # TUM fr1 RGB calibration
FR1_D = np.array([0.2624, -0.9531, -0.0054, 0.0026, 1.1633])                    # OpenCV (k1, k2, p1, p2, k3)
ROS_K = np.array([[525.0, 0, 319.5], [0, 525.0, 239.5], [0, 0, 1.0]])           # TUM-recommended ROS default
FR3_K = np.array([[535.4, 0, 320.1], [0, 539.2, 247.6], [0, 0, 1.0]])           # TUM fr3 RGB (images pre-undistorted)
TUM_DS = {"fr1": 1.035, "fr2": 1.031, "fr3": 1.000}                             # TUM depth correction factors


def Kmat(fx, fy, cx, cy):
    return np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])


def fr1_Kn():
    u = json.load(open(WP2DATA / "fr1_desk" / "undist.json"))
    return np.array(u["Kn_full"], dtype=np.float64), tuple(u["roi_xywh"])


def distort_norm(x, y, D=FR1_D):
    k1, k2, p1, p2, k3 = D
    r2 = x * x + y * y
    rad = 1 + k1 * r2 + k2 * r2 * r2 + k3 * r2 * r2 * r2
    xd = x * rad + 2 * p1 * x * y + p2 * (r2 + 2 * x * x)
    yd = y * rad + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y
    return xd, yd


def norm_of(uv, K):
    return (uv[:, 0] - K[0, 2]) / K[0, 0], (uv[:, 1] - K[1, 2]) / K[1, 1]


def pix_of(x, y, K):
    return np.stack([K[0, 0] * x + K[0, 2], K[1, 1] * y + K[1, 2]], 1)


def undist_to_raw(uv, Kn, roi=(0, 0)):
    """pixel of the prepared (undistorted, cropped) fr1 image -> pixel of the raw TUM image (what cv2.remap samples)."""
    u = uv.copy()
    u[:, 0] += roi[0]
    u[:, 1] += roi[1]
    x, y = norm_of(u, Kn)
    xd, yd = distort_norm(x, y)
    return pix_of(xd, yd, FR1_K)


def depth_nearest(depth_u16, uv):
    """metres at the nearest pixel floor(x + 0.5) (nan outside) -- same rule as robust3dgs.v3.match_v3.depth_at."""
    h, w = depth_u16.shape
    col = np.floor(uv[:, 0] + 0.5).astype(np.int64)
    row = np.floor(uv[:, 1] + 0.5).astype(np.int64)
    inside = (col >= 0) & (col < w) & (row >= 0) & (row < h)
    out = np.full(len(uv), np.nan)
    out[inside] = depth_u16[row[inside], col[inside]].astype(np.float64) / 5000.0
    return out


def valid(d):
    return np.isfinite(d) & (d >= 0.1) & (d <= 5.0)


# ---- scene data
def scene_info(scene):
    import cv2

    pkg = ROOT / "data/pkg" / scene
    nx = np.load(str(pkg / ("%s_clean" % scene) / "train/X.npz"), allow_pickle=False)
    names = [str(x) for x in nx["names"]]
    ts = np.asarray(nx["timestamps"], dtype=np.float64)
    G = np.asarray(np.load(str(pkg / ("%s_clean" % scene) / "score/heldout.npz"), allow_pickle=False)["G_train"], dtype=np.float64)
    man = json.load(open(pkg / "frames_train" / "POOL_MANIFEST.json"))
    d_of = {f["rgb"]: f["depth"] for f in man["frames"]}
    meta = json.load(open(ROOT / "outputs/match_cache_v3" / CACHE[scene] / "meta.json"))
    it = meta["inputs"]["intrinsics"]
    K = Kmat(it["fx"], it["fy"], it["cx"], it["cy"])
    S = {"scene": scene, "names": names, "ts": ts, "G": G, "K": K, "w": int(it["w"]), "h": int(it["h"]),
         "depth_names": [d_of[n] for n in names], "sid": SCENE_ID[scene], "pool": pkg / "frames_train"}
    return S


def load_depths(S, raw=False):
    import cv2

    out = []
    for dn in S["depth_names"]:
        p = (RAW1 / dn) if raw else (S["pool"] / dn)
        d = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if d is None or d.dtype != np.uint16:
            raise RuntimeError("bad depth %s" % p)
        out.append(d)
    return out


def load_gt_txt(scene):
    raw = RAW1 if scene == "fr1" else RAW3
    rows = []
    for line in open(raw / "groundtruth.txt"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        rows.append([float(x) for x in line.split()[:8]])
    return np.array(rows)


def quat_to_R(q):
    """(qx, qy, qz, qw) arrays -> rotation matrices (Hamilton, as TUM / tum_lib.quat_to_rot)."""
    q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    x, y, z, w = q[..., 0], q[..., 1], q[..., 2], q[..., 3]
    R = np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                  2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                  2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)
    return R.reshape(q.shape[:-1] + (3, 3))


def gt_interp(gt, t):
    """c2w at times t from the groundtruth rows (linear centre, slerp rotation)."""
    from scipy.spatial.transform import Rotation, Slerp

    T = gt[:, 0]
    keep = np.concatenate([[True], np.diff(T) > 0])
    T, gt = T[keep], gt[keep]
    sl = Slerp(T, Rotation.from_quat(gt[:, 4:8]))
    t = np.clip(np.asarray(t, dtype=np.float64), T[0], T[-1])
    out = np.tile(np.eye(4), (len(t), 1, 1))
    out[:, :3, :3] = sl(t).as_matrix()
    for a in range(3):
        out[:, a, 3] = np.interp(t, T, gt[:, 1 + a])
    return out


def inv(M):
    M = np.asarray(M)
    out = np.zeros_like(M)
    R = np.swapaxes(M[..., :3, :3], -1, -2)
    out[..., :3, :3] = R
    out[..., :3, 3] = -np.einsum("...ij,...j->...i", R, M[..., :3, 3])
    out[..., 3, 3] = 1.0
    return out


def rot_deg(R):
    R = np.asarray(R)
    c = np.clip((np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0, -1.0, 1.0)
    return np.degrees(np.arccos(c))


# ---- metrics (s05_scale_check.slopes, plus a few extras)
def slopes(E, G, min_norm=0.05):
    ii = np.array([e[0] for e in E]); jj = np.array([e[1] for e in E]); Z = np.array([e[2] for e in E])
    te = Z[:, :3, 3]
    Tg = inv(G[jj]) @ G[ii]
    tg = Tg[:, :3, 3]
    out = {}
    for a, nm in enumerate("xyz"):
        x, y = tg[:, a], te[:, a]
        out[nm] = float((x * y).sum() / (x * x).sum())
    ng, ne = np.linalg.norm(tg, axis=1), np.linalg.norm(te, axis=1)
    m = ng > min_norm
    out["norm_ratio_median"] = float(np.median(ne[m] / ng[m]))
    out["n"] = int(len(E))
    out["n_ratio"] = int(m.sum())
    out["vec_ls_scale"] = float((te * tg).sum() / (tg * tg).sum())
    Err = inv(Z) @ Tg
    out["trans_err_median_cm"] = float(np.median(np.linalg.norm(Err[:, :3, 3], axis=1)) * 100)
    out["rot_err_median_deg"] = float(np.median(rot_deg(Err[:, :3, :3])))
    # block bootstrap of the median ratio (blocks of 20 frames by the edge's first frame)
    rng = np.random.default_rng(0)
    blk = ii[m] // 20
    ub = np.unique(blk)
    r = ne[m] / ng[m]
    meds = []
    for _ in range(400):
        pick = rng.choice(ub, len(ub), replace=True)
        sel = np.concatenate([np.nonzero(blk == b)[0] for b in pick])
        meds.append(np.median(r[sel]))
    out["norm_ratio_median_ci95"] = [float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))]
    return out


def so3_log(R):
    from scipy.spatial.transform import Rotation

    return Rotation.from_matrix(R).as_rotvec()


def rot_slopes(E, G, min_deg=3.0):
    """rotation-vector components of the image edges against the reference (camera frame of frame i), LS slope per
    axis, and the median angle ratio |theta_e| / |theta_g| over edges with |theta_g| > min_deg.  A focal-length error
    scales the pan / tilt angles (x, y); a depth-scale error does not touch rotations."""
    ii = np.array([e[0] for e in E]); jj = np.array([e[1] for e in E]); Z = np.array([e[2] for e in E])
    Tg = inv(G[jj]) @ G[ii]
    we, wg = so3_log(Z[:, :3, :3]), so3_log(Tg[:, :3, :3])
    out = {}
    for a, nm in enumerate("xyz"):
        out["rot_" + nm] = float((wg[:, a] * we[:, a]).sum() / (wg[:, a] ** 2).sum())
    ag, ae = np.linalg.norm(wg, axis=1), np.linalg.norm(we, axis=1)
    m = np.degrees(ag) > min_deg
    out["angle_ratio_median"] = float(np.median(ae[m] / ag[m])) if m.any() else None
    out["n_angle"] = int(m.sum())
    out["vec_ls_rot_scale"] = float((we * wg).sum() / (wg * wg).sum())
    return out


def scale_lever_fit(E, G):
    """t_e = s * (t_g - (R_g - I) e): uniform scale s and a constant offset e between the mocap-defined camera centre and
    the optical centre (camera frame).  Linear in (s, q = s e); Huber IRLS on the 3 components of every edge."""
    ii = np.array([x[0] for x in E]); jj = np.array([x[1] for x in E]); Z = np.array([x[2] for x in E])
    Tg = inv(G[jj]) @ G[ii]
    tg, Rg, te = Tg[:, :3, 3], Tg[:, :3, :3], Z[:, :3, 3]
    n = len(E)
    A = np.zeros((3 * n, 4)); y = te.reshape(-1)
    A[:, 0] = tg.reshape(-1)
    A[:, 1:] = -(Rg - np.eye(3)).reshape(3 * n, 3)
    out = {}
    for nm, cols in (("scale only", [0]), ("scale + lever arm", [0, 1, 2, 3])):
        Ai = A[:, cols]
        w = np.ones(len(y))
        for _ in range(30):
            sw = np.sqrt(w)
            th, *_ = np.linalg.lstsq(Ai * sw[:, None], y * sw, rcond=None)
            r = y - Ai @ th
            sc = 1.4826 * np.median(np.abs(r))
            w = np.where(np.abs(r) <= 1.5 * sc, 1.0, 1.5 * sc / np.maximum(np.abs(r), 1e-12))
        Aw = Ai * np.sqrt(w)[:, None]
        cov = float((w * r * r).sum() / max(len(y) - len(cols), 1)) * np.linalg.inv(Aw.T @ Aw)
        rec = {"s": float(th[0]), "se_s": float(np.sqrt(cov[0, 0])), "robust_sigma_mm": float(sc * 1000)}
        if len(cols) == 4:
            rec["lever_arm_cm"] = (th[1:] / th[0] * 100).round(3).tolist()
            rec["se_lever_arm_cm"] = (np.sqrt(np.diag(cov)[1:]) / th[0] * 100).round(3).tolist()
        out[nm] = rec
    return out


def ratio_by_speed(E, G, ts, min_norm=0.05):
    """median translation-length ratio in tertiles of the reference angular speed and of the linear speed of the edge."""
    ii = np.array([e[0] for e in E]); jj = np.array([e[1] for e in E]); Z = np.array([e[2] for e in E])
    Tg = inv(G[jj]) @ G[ii]
    tg, te = Tg[:, :3, 3], Z[:, :3, 3]
    ng, ne = np.linalg.norm(tg, axis=1), np.linalg.norm(te, axis=1)
    dt = ts[jj] - ts[ii]
    w = rot_deg(Tg[:, :3, :3]) / dt
    v = ng / dt
    m = ng > min_norm
    out = {}
    for nm, s in (("angular_deg_s", w), ("linear_m_s", v)):
        q = np.percentile(s[m], [33.3, 66.7])
        bins = [s[m] <= q[0], (s[m] > q[0]) & (s[m] <= q[1]), s[m] > q[1]]
        r = ne[m] / ng[m]
        out[nm] = [{"speed_median": float(np.median(s[m][b])), "n": int(b.sum()), "ratio_median": float(np.median(r[b]))} for b in bins]
    return out
