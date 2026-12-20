"""WP4 v3 new protocol (s04, bundle c): frozen constants and small shared helpers (pure numpy / stdlib).

Frozen values (wp4-v3-direct/refine-logs/DECISIONS.md) used by more than one module are defined here once:
  N2   allowed package files; N11 export fractions 0/1/5/10/30/100 %; N12 lock tolerances; R1-R7 matching / RANSAC /
  pose-graph parameters; entropy 20261216 for new random streams (generator streams keep WP2's 20261202).
Conventions: X input c2w, Y solved c2w, G reference c2w; all metric OpenCV (x right, y down, z forward), TUM world, m.
"""
from __future__ import annotations

import hashlib
import importlib
import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, List

import numpy as np

ENTROPY_V3 = 20261216
SCENE_ID = {"fr1": 1, "fr3": 3}
SCENE_DIR = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}
N_SPLIT = {"fr1": (215, 36, 36), "fr3": (186, 31, 32)}

# ---- N2 packages
TRAIN_PKG_FILES = ("transforms.json", "X.npz", "norm_cell.json", "sparse_pc.ply", "PKG_MANIFEST.json")
Y_PKG_EXTRA = ("Y.npz",)
POOL_DIR = "frames_train"
# ---- N11 exports (fraction of the run length); N12 lock tolerances
EXPORT_FRACTIONS_V3 = (0.0, 0.01, 0.05, 0.1, 0.3, 1.0)
LOCK_SCENE_TOL = 1e-7
LOCK_CENTRE_TOL_M = 1e-6
LOCK_ROT_TOL_RAD = 1e-6
# ---- R1 / K8 matching
GAPS = (1, 3, 10)
RATIO = 0.8
DEPTH_MIN_M, DEPTH_MAX_M = 0.1, 5.0
DEPTH_PER_M = 5000.0
GRID = 4
MAX_SAMPLE = 128
# ---- R3 RANSAC
RANSAC_ITERS = 512
RANSAC_INLIER_M = 0.05
MIN_CAND = 16
MIN_INLIERS = 16
NONCOLLINEAR_RATIO = 1e-2
SVD_RATIO = 1e-12
# ---- R4 / R5 / R6 pose graph
EDGE_SIGMA_T_M, EDGE_SIGMA_R_DEG = 0.05, 3.0
PRIOR_SIGMA_T_M, PRIOR_SIGMA_R_DEG = 0.20, 10.0
HUBER_DELTA = 1.0
JAC_STEP = 1e-6
LM_LAMBDA0_REL = 1e-4
LM_MAX_RETRIES = 10
MAX_ITERS = 30
CONV_STEP = 1e-10
CONV_REL_COST = 1e-12


# ------------------------------------------------------------------------------------------------ hashing / io
def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def arr_sha(a) -> str:
    """sha256 of a float64 little-endian C-contiguous copy (S5 query hash, X hash)."""
    return hashlib.sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def names_sha(names: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def write_json(path, doc) -> None:
    """atomic write (tmp + rename), strict JSON (NaN refused)."""
    path = Path(path)
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1, allow_nan=False)
    os.replace(str(tmp), str(path))


def read_json(path):
    with open(path) as fh:
        return json.load(fh)


def bundle_root() -> Path:
    """<bundle>/ (parent of Towards_Robuster_3DGS)."""
    return Path(__file__).resolve().parents[3]


def wp2gen():
    """(v2_common, v2_cond, tum_lib) of the bundle's copy of the WP2 v2 generator (<bundle>/wp2gen, DECISIONS K5/N8).
    Only pure functions are used from here (no scene file access)."""
    d = str(bundle_root() / "wp2gen")
    if d not in sys.path:
        sys.path.insert(0, d)
    V = importlib.import_module("v2_common")
    VC = importlib.import_module("v2_cond")
    tl = importlib.import_module("tum_lib")
    for m in (V, VC, tl):
        if not os.path.abspath(m.__file__).startswith(d + os.sep):
            raise RuntimeError("wp2gen module %s imported from %s, not from the bundle copy" % (m.__name__, m.__file__))
    return V, VC, tl


def export_points_v3(max_iters: int) -> List[int]:
    """N11: completed iterations round(f * run length) for f in 0/1/5/10/30/100 % (sorted, unique)."""
    return sorted({int(round(f * max_iters)) for f in EXPORT_FRACTIONS_V3})


# ------------------------------------------------------------------------------------------------ SE(3), float64
def skew(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    return np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]])


def so3_exp(w) -> np.ndarray:
    w = np.asarray(w, dtype=np.float64)
    th = math.sqrt(float(w @ w))
    K = skew(w)
    if th < 1e-8:
        return np.eye(3) + K + 0.5 * K @ K
    return np.eye(3) + math.sin(th) / th * K + 2.0 * math.sin(0.5 * th) ** 2 / (th * th) * (K @ K)


def so3_log(R) -> np.ndarray:
    """rotation vector of R (angle in [0, pi]); accurate near 0 and near pi."""
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    s = math.sqrt(float(v @ v))
    c = max(-1.0, min(1.0, (np.trace(R) - 1.0) / 2.0))
    th = math.atan2(s, c)
    if th < 1e-8:
        return v * (1.0 + th * th / 6.0)
    if th < math.pi - 1e-4:
        return v * (th / s)
    # near pi: axis from the symmetric part, (R + R^T)/2 - c I = (1 - c) a a^T; its largest column normalised to unit length
    A = (R + R.T) / 2.0 - c * np.eye(3)
    i = int(np.argmax(np.diag(A)))
    a = A[:, i] / max(float(np.linalg.norm(A[:, i])), 1e-300)
    if float(a @ v) < 0:
        a = -a
    return a * th


def _V_mat(w) -> np.ndarray:
    th = math.sqrt(float(w @ w))
    K = skew(w)
    if th < 1e-5:
        return np.eye(3) + 0.5 * K + (1.0 / 6.0) * K @ K
    return np.eye(3) + 2.0 * math.sin(0.5 * th) ** 2 / (th * th) * K + (th - math.sin(th)) / (th ** 3) * (K @ K)


def se3_exp(xi) -> np.ndarray:
    """xi = (rho, phi) -> 4x4, full SE(3) exponential."""
    xi = np.asarray(xi, dtype=np.float64)
    rho, phi = xi[:3], xi[3:]
    M = np.eye(4)
    M[:3, :3] = so3_exp(phi)
    M[:3, 3] = _V_mat(phi) @ rho
    return M


def se3_log(M) -> np.ndarray:
    """4x4 -> (rho, phi), full SE(3) logarithm (inverse of se3_exp)."""
    M = np.asarray(M, dtype=np.float64)
    phi = so3_log(M[:3, :3])
    rho = np.linalg.solve(_V_mat(phi), M[:3, 3])
    return np.concatenate([rho, phi])


def se3_inv(M) -> np.ndarray:
    M = np.asarray(M, dtype=np.float64)
    out = np.eye(4)
    out[:3, :3] = M[:3, :3].T
    out[:3, 3] = -M[:3, :3].T @ M[:3, 3]
    return out


def rot_angle(R) -> float:
    R = np.asarray(R, dtype=np.float64)
    v = 0.5 * np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    return math.atan2(math.sqrt(float(v @ v)), (np.trace(R) - 1.0) / 2.0)


def pose_diff(A, B) -> Dict[str, float]:
    """max over frames of |centre difference| (m) and rotation angle (rad) between two (n,4,4) arrays."""
    A = np.asarray(A, dtype=np.float64)
    B = np.asarray(B, dtype=np.float64)
    dc = float(np.linalg.norm(A[:, :3, 3] - B[:, :3, 3], axis=1).max()) if len(A) else 0.0
    da = max((rot_angle(a[:3, :3].T @ b[:3, :3]) for a, b in zip(A, B)), default=0.0)
    return {"centre_max_m": dc, "rot_max_rad": float(da)}
