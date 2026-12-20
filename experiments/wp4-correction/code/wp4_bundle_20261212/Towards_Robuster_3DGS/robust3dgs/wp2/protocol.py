"""WP2 v2 protocol: workspace layout, run naming and the evaluation geometry.

The geometry and metric helpers are ported line by line from WP2 v2
(``scripts/v2_common.py``: umeyama, proj_so3, align_se3, ate_rpe, rot_angles;
``scripts/v2_evlib.py``: metric/scene conversions, depth metrics, rgb shift), so
WP4 runs are scored with exactly WP2's definitions.  ``tests/test_wp2.py``
checks them against WP2's stored results.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

SCENES = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
KINDS = ("pose_rot", "pose_trans", "drift_scale", "drift_yaw", "blur", "exposure", "noise", "stride")
POSE_KINDS = ("pose_rot", "pose_trans", "drift_scale", "drift_yaw")
TUM_DEPTH_UNIT = 1.0 / 5000.0          # TUM depth PNG: 5000 = 1 m
GL_FLIP4 = np.diag([1.0, -1.0, -1.0, 1.0])
ALIGN_COLLINEAR_RATIO = 1e-3           # WP2 plan §4.7 #1
DEPTH_ACC_MIN = 0.5                    # WP2 plan §3.3


METHOD_ENV = "robust-splatfacto=robust3dgs.methods.config:robust_splatfacto"


def register_method_env(env=None) -> dict:
    """Register robust-splatfacto with Nerfstudio through NERFSTUDIO_METHOD_CONFIGS (no pip install needed;
    must happen before nerfstudio.configs.method_configs is imported).  Updates and returns env (default os.environ)."""
    import os

    env = os.environ if env is None else env
    cur = env.get("NERFSTUDIO_METHOD_CONFIGS", "")
    if "robust-splatfacto=" not in cur:
        env["NERFSTUDIO_METHOD_CONFIGS"] = (cur + "," if cur else "") + METHOD_ENV
    return env


# ------------------------------------------------------------------------------------------ workspace
def scene_dir(root: Path, scene: str) -> Path:
    return Path(root) / "data" / SCENES[scene]


def read_json(path) -> dict:
    with open(path) as fh:
        return json.load(fh)


def load_split(root: Path, scene: str) -> dict:
    return read_json(scene_dir(root, scene) / "split.json")


def load_norm(root: Path, scene: str) -> Tuple[np.ndarray, float]:
    """(T 3x4 float32, scale s) of the scene's fixed normalisation (WP2 plan §2.4)."""
    N = read_json(scene_dir(root, scene) / "norm.json")
    T = np.array(N["T"], dtype=np.float32)
    if "T_float32_hex" in N and T.tobytes().hex() != N["T_float32_hex"]:
        raise RuntimeError("norm.json T does not match its float32 hex")
    return T, float(N["scale"])


def dataparser_args(scale: float) -> List[str]:
    """Exactly WP2's nerfstudio-data options (fixed normalisation, nothing re-centred or re-scaled)."""
    return ["--orientation-method", "none", "--center-method", "none", "--auto-scale-poses", "False",
            "--scale-factor", repr(float(scale))]


def condition_dir(root: Path, scene: str, cond_base: str, k: int) -> Path:
    """WP2 condition folder: random kinds are per repeat (``<base>_k<k>``), deterministic ones are not."""
    conds = scene_dir(root, scene) / "conditions"
    for name in ("%s_k%d" % (cond_base, k), cond_base):
        if (conds / name / "transforms.json").exists():
            return conds / name
    raise FileNotFoundError("no condition %s(_k%d) under %s" % (cond_base, k, conds))


def run_id(cond_base: str, k: int, method: str) -> str:
    """WP2 naming ``<scene>_<kind>_<level>_k<k>_<arm>``; WP4 methods take the place of the arm."""
    return "%s_k%d_%s" % (cond_base, int(k), method)


def parse_wp2_run_id(rid: str, arms=("fixed", "so3")) -> Optional[dict]:
    """WP2 run id -> {scene, cond_base, k, arm, kind}; None if it is not ``..._k<k>_<arm>``."""
    for arm in arms:
        suffix = "_" + arm
        if rid.endswith(suffix):
            m = re.match(r"^(?P<base>(?P<scene>fr\d)_.+)_k(?P<k>\d+)$", rid[: -len(suffix)])
            if m:
                return {"scene": m.group("scene"), "cond_base": m.group("base"), "k": int(m.group("k")),
                        "arm": arm, "kind": kind_of(m.group("base"))}
    return None


def kind_of(cond_base: str) -> str:
    """'fr1_pose_trans_0p406cm' -> 'pose_trans'; 'fr1_clean' -> 'clean'; several kinds -> 'joint'."""
    rest = cond_base.split("_", 1)[1] if "_" in cond_base else cond_base
    if rest == "clean":
        return "clean"
    found = [k for k in KINDS if k in rest]
    if len(found) == 1 and rest.startswith(found[0]):
        return found[0]
    return "joint" if found else "unknown"


def load_methods(path) -> Dict[str, dict]:
    """configs/wp2/methods.yaml -> {name: {"flags": {...}, "targets": [...]}} (flags validated)."""
    import yaml

    from robust3dgs.methods import cli

    with open(path) as fh:
        doc = yaml.safe_load(fh)
    out = {}
    for name, spec in (doc.get("methods") or {}).items():
        if not re.match(r"^[A-Za-z0-9]+(_[A-Za-z0-9]+)*$", name):
            raise ValueError("method name %r: letters, digits and single underscores only" % name)
        flags = dict(spec.get("flags") or {})
        cli.resolve_flags(flags, name)
        out[name] = {"flags": flags, "targets": list(spec.get("targets") or ["all"])}
    return out


def method_targets_kind(targets, kind: str) -> bool:
    return "all" in targets or kind in targets


# ------------------------------------------------------------------------- geometry (ported from WP2)
def proj_so3(M):
    """nearest rotation (SVD, determinant fix)"""
    U, _, Vt = np.linalg.svd(np.asarray(M, dtype=np.float64))
    S = np.eye(3)
    S[2, 2] = np.sign(np.linalg.det(U @ Vt)) or 1.0
    return U @ S @ Vt


def make_pose(R, C):
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = C
    return M


def umeyama(src, dst, with_scale=True):
    """similarity (c, R, t) minimising sum |dst - (c R src + t)|^2 (Umeyama 1991, reflection fix)"""
    X = np.asarray(src, dtype=np.float64)
    Y = np.asarray(dst, dtype=np.float64)
    mx, my = X.mean(0), Y.mean(0)
    Xc, Yc = X - mx, Y - my
    n = len(X)
    Sxy = Yc.T @ Xc / n
    U, D, Vt = np.linalg.svd(Sxy)
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1.0
    R = U @ S @ Vt
    var_x = float((Xc ** 2).sum() / n)
    c = float(np.trace(np.diag(D) @ S) / var_x) if with_scale else 1.0
    t = my - c * (R @ mx)
    return c, R, t


def rot_angles(Rs):
    Rs = np.asarray(Rs, dtype=np.float64)
    v = 0.5 * np.stack([Rs[:, 2, 1] - Rs[:, 1, 2], Rs[:, 0, 2] - Rs[:, 2, 0], Rs[:, 1, 0] - Rs[:, 0, 1]], axis=1)
    return np.arctan2(np.linalg.norm(v, axis=1), (np.trace(Rs, axis1=1, axis2=2) - 1.0) / 2.0)


def align_se3(P, Q):
    """rigid A (4x4) with A . P_j ~ Q_j (maps the map frame onto ground truth), no scale.  P, Q: (n,4,4) c2w."""
    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    assert P.shape == Q.shape and P.ndim == 3 and P.shape[1:] == (4, 4) and len(P) >= 1
    n = len(P)
    if np.array_equal(P, Q):
        return np.eye(4), {"branch": "identity", "n": n, "residual_rms_m": 0.0}
    CP, CQ = P[:, :3, 3], Q[:, :3, 3]
    branch = "rotations"
    if n >= 3:
        sv = np.linalg.svd(CP - CP.mean(0), compute_uv=False)
        if sv[0] > 0 and sv[1] >= ALIGN_COLLINEAR_RATIO * sv[0]:
            branch = "umeyama_centres"
    if branch == "umeyama_centres":
        _, R, t = umeyama(CP, CQ, with_scale=False)
    else:
        R = proj_so3(np.einsum("nij,nkj->ik", Q[:, :3, :3], P[:, :3, :3]))     # sum_j R_Qj R_Pj^T
        t = CQ.mean(0) - R @ CP.mean(0)
    A = make_pose(R, t)
    res = CP @ R.T + t - CQ
    return A, {"branch": branch, "n": n, "residual_rms_m": float(np.sqrt((res ** 2).sum(1).mean()))}


def ate_rpe(P, Q, A=None):
    """ATE_trans (cm), ATE_rot (deg) after A = align_se3(P, Q); RPE over consecutive pairs (no alignment)"""
    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    if A is None:
        A, info = align_se3(P, Q)
    else:
        info = {"branch": "given"}
    RA, tA = A[:3, :3], A[:3, 3]
    dC = P[:, :3, 3] @ RA.T + tA - Q[:, :3, 3]
    ate_t = float(np.sqrt((dC ** 2).sum(1).mean())) * 100.0
    Rerr = np.einsum("nji,jk,nkl->nil", Q[:, :3, :3], RA, P[:, :3, :3])          # R_Qj^T R_A R_Pj
    ate_r = float(np.degrees(np.sqrt((rot_angles(Rerr) ** 2).mean())))
    if len(P) >= 2:
        Es = []
        for j in range(len(P) - 1):
            dq = np.linalg.inv(Q[j]) @ Q[j + 1]
            dp = np.linalg.inv(P[j]) @ P[j + 1]
            Es.append(np.linalg.inv(dq) @ dp)
        Es = np.array(Es)
        rpe_t = float(np.sqrt((Es[:, :3, 3] ** 2).sum(1).mean())) * 100.0
        rpe_r = float(np.degrees(np.sqrt((rot_angles(Es[:, :3, :3]) ** 2).mean())))
    else:
        rpe_t = rpe_r = float("nan")
    return {"ate_trans_cm": ate_t, "ate_rot_deg": ate_r, "rpe_trans_cm": rpe_t, "rpe_rot_deg": rpe_r,
            "align_branch": info["branch"]}


def metric_to_scene64(G_cv, T34, s):
    """(n,4,4) metric OpenCV c2w -> (n,3,4) scene c2w (GL), float64 (as WP2's aligned held-out cameras)."""
    G = np.asarray(G_cv, dtype=np.float64)
    gl = G @ GL_FLIP4
    T = np.asarray(T34, dtype=np.float64)
    S = np.einsum("ij,njk->nik", T, gl)
    S[:, :, 3] *= float(s)
    return S


def scene_to_metric(S_gl, T34, s):
    """(n,3,4) scene c2w (GL) -> (n,4,4) metric OpenCV c2w.  R_w = R_T^T R_sc, C_w = R_T^T (C_sc/s - t_T)."""
    S = np.asarray(S_gl, dtype=np.float64)
    T = np.asarray(T34, dtype=np.float64)
    RT, tT = T[:, :3], T[:, 3]
    out = np.zeros((len(S), 4, 4))
    out[:, 3, 3] = 1.0
    Rw_gl = np.einsum("ji,njk->nik", RT, S[:, :, :3])
    Cw = np.einsum("ji,nj->ni", RT, S[:, :, 3] / float(s) - tT)
    out[:, :3, :3] = Rw_gl @ np.diag([1.0, -1.0, -1.0])
    out[:, :3, 3] = Cw
    return out


def aligned_heldout(G_cv, A):
    """held-out render pose in the map frame = A^-1 . c2w_gt (metric, OpenCV)"""
    Ai = np.linalg.inv(np.asarray(A, dtype=np.float64))
    return np.einsum("ij,njk->nik", Ai, np.asarray(G_cv, dtype=np.float64))


def _log_rot(R):
    c = np.clip((np.trace(R) - 1.0) / 2.0, -1.0, 1.0)
    th = math.acos(c)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) * 0.5
    if th < 1e-9:
        return v
    return v * (th / math.sin(th)) if th < math.pi - 1e-6 else v / max(np.linalg.norm(v), 1e-12) * th


def _exp_rot(w):
    th = float(np.linalg.norm(w))
    K = np.array([[0, -w[2], w[1]], [w[2], 0, -w[0]], [-w[1], w[0], 0]])
    if th < 1e-12:
        return np.eye(3) + K
    return np.eye(3) + math.sin(th) / th * K + (1 - math.cos(th)) / th ** 2 * (K @ K)


def local_heldout(G_cv, t_heldout, P_used, Q, t_train):
    """held-out render pose in the map frame from the temporally adjacent training cameras ("local" score, WP4).

    Each training camera k gives the estimate P_k . Q_k^-1 . G (its pose in the map, moved by the ground-truth
    relative motion from k to the held-out view).  The two neighbours in time are blended by time (rotation slerp,
    camera centre linear); before the first / after the last training camera the nearest one is used.  It is the
    global alignment (A^-1 . G) made local, so it follows a drifting or per-frame-corrected trajectory, and it uses
    only training poses and the held-out ground truth -- no optimisation on the held-out image.
    With P_used == Q it returns G exactly."""
    G = np.asarray(G_cv, dtype=np.float64)
    P_ = np.asarray(P_used, dtype=np.float64)
    Q_ = np.asarray(Q, dtype=np.float64)
    tt = np.asarray(t_train, dtype=np.float64)
    order = np.argsort(tt)
    tt, P_, Q_ = tt[order], P_[order], Q_[order]
    out = np.empty_like(G)
    for i, (g, t) in enumerate(zip(G, np.asarray(t_heldout, dtype=np.float64))):
        j = int(np.searchsorted(tt, t))
        if j <= 0 or j >= len(tt):
            k = 0 if j <= 0 else len(tt) - 1
            out[i] = P_[k] @ np.linalg.inv(Q_[k]) @ g
            continue
        a, b = j - 1, j
        Ea = P_[a] @ np.linalg.inv(Q_[a]) @ g
        Eb = P_[b] @ np.linalg.inv(Q_[b]) @ g
        al = float((t - tt[a]) / max(tt[b] - tt[a], 1e-12))
        R = Ea[:3, :3] @ _exp_rot(al * _log_rot(Ea[:3, :3].T @ Eb[:3, :3]))
        out[i] = make_pose(proj_so3(R), (1 - al) * Ea[:3, 3] + al * Eb[:3, 3])
    return out


def local_window_sigma(t_train):
    """time constant (s) of local_heldout_window: twice the median spacing of the training images, at most 0.7 s"""
    t = np.sort(np.asarray(t_train, dtype=np.float64))
    return min(2.0 * float(np.median(np.diff(t))), 0.7) if len(t) > 1 else 0.7


def local_heldout_window(G_cv, t_heldout, P_used, Q, t_train):
    """like local_heldout, but the estimates P_k . Q_k^-1 . G of all training cameras are averaged with Gaussian weights in
    time (centre: weighted mean, rotation: chordal mean).  With two neighbours only, a method that keeps jittered poses
    is also charged the jitter of those two poses; averaging over ~5 images removes most of it (and of the ground
    truth's own noise)."""
    G = np.asarray(G_cv, dtype=np.float64)
    tt = np.asarray(t_train, dtype=np.float64)
    M = np.einsum("nij,njk->nik", np.asarray(P_used, dtype=np.float64), np.linalg.inv(np.asarray(Q, dtype=np.float64)))
    sigma = local_window_sigma(tt)
    out = np.empty_like(G)
    for i, (g, t) in enumerate(zip(G, np.asarray(t_heldout, dtype=np.float64))):
        d2 = ((tt - t) / sigma) ** 2
        w = np.exp(-0.5 * (d2 - d2.min()))
        w /= w.sum()
        E = M @ g
        out[i] = make_pose(proj_so3(np.einsum("n,nij->ij", w, E[:, :3, :3])), w @ E[:, :3, 3])
    return out


# ------------------------------------------------------------------------------- metrics (ported)
def depth_metrics(pred_m, gt_m, acc) -> Dict:
    """reference = GT finite and > 0; supported = reference & pred finite & acc >= 0.5 (WP2 plan §3.3)."""
    p = np.asarray(pred_m, dtype=np.float64)
    g = np.asarray(gt_m, dtype=np.float64)
    a = np.asarray(acc, dtype=np.float64)
    ref = np.isfinite(g) & (g > 0)
    sup = ref & np.isfinite(p) & np.isfinite(a) & (a >= DEPTH_ACC_MIN)
    n_ref, n_sup = int(ref.sum()), int(sup.sum())
    cov = n_sup / n_ref if n_ref else float("nan")
    if n_sup == 0:
        return {"mae": float("nan"), "rmse": float("nan"), "absrel": float("nan"), "cov": cov, "n_ref": n_ref,
                "n_sup": 0, "ratio_median": float("nan")}
    d = p[sup] - g[sup]
    return {"mae": float(np.mean(np.abs(d))), "rmse": float(np.sqrt(np.mean(d * d))),
            "absrel": float(np.mean(np.abs(d) / g[sup])), "cov": cov, "n_ref": n_ref, "n_sup": n_sup,
            "ratio_median": float(np.median(p[sup] / g[sup]))}


def luma(rgb):
    x = np.asarray(rgb, dtype=np.float64)
    if x.max() <= 1.0 + 1e-9 and x.dtype != np.uint8:
        x = x * 255.0
    return 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]


def rgb_shift_px(render_rgb, gt_rgb):
    """|cv2.phaseCorrelate(GT luma, render luma)| in px"""
    import cv2

    a = luma(gt_rgb).astype(np.float32)
    b = luma(render_rgb).astype(np.float32)
    (dx, dy), _ = cv2.phaseCorrelate(a, b)
    return float(math.hypot(dx, dy)), [float(dx), float(dy)]


def gt_depth_m(depth_u16):
    return np.asarray(depth_u16, dtype=np.float64) * TUM_DEPTH_UNIT


def name_key(path) -> str:
    """'.../rgb/<ts>.png' -> 'rgb/<ts>.png'"""
    p = str(path).replace("\\", "/").rstrip("/").split("/")
    return "/".join(p[-2:])
