#!/usr/bin/env python
# Copied from /home/ryan/ws/vamr/wp2/scripts/tum_lib.py (pilot, audited; sha256 b50adf5cc8cc94817b0339aabcb38feba9e7fa40ea69e8f4201d13ccdbf56209) = WP1 tum_lib.py (sha256 07d51f846017de345281d41a0b7218b0f2bdd2197f3d457b632c0d9c6f96e634) + a line 2; only this line 2 differs from both (tests/test_offline.py checks the rest is byte-identical).
"""Pure helper functions for WP1 (TUM RGB-D -> nerfstudio, evaluation). No GPU, no nerfstudio import.
Everything here is unit-tested offline in tests/test_offline.py (EXPERIMENT_PLAN §12 item 2).

Frozen constants (EXPERIMENT_PLAN §3, frozen 2026-11-24 before any TUM data was looked at). Changing one of
them needs a plan revision (R1...) and a PROGRESS_LOG entry; do not "fix" a failing check by editing a constant.
Written for this workspace (no file was copied; helper algorithms follow the plan text).
"""
import concurrent.futures
import hashlib
import math
import os
import struct

import numpy as np

# ------------------------------------------------------------------------------ frozen constants (plan §3)
SEQ = "rgbd_dataset_freiburg3_long_office_household"                       # §3 序列
SEQ_SHORT = "fr3_long_office_household"
TGZ_URL = "https://cvg.cit.tum.de/rgbd/dataset/freiburg3/%s.tgz" % SEQ     # §3 下载
TGZ_EXPECTED_BYTES = 1483556251                                            # §3 Content-Length (2026-11-24 HEAD)
SEQ_DURATION_S, SEQ_DURATION_TOL_S = 87.09, 0.5                            # §3 / D01
FILE_FORMATS_URL = "https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats"
DEPTH_PNG_PER_METRE = 5000.0                                               # §3 深度格式 (5000 = 1 m, 0 = no data)
DEPTH_UNIT_SCALE_FACTOR = 0.0002                                           # §3 dataparser: 1/5000
INTR = {"fx": 535.4, "fy": 539.2, "cx": 320.1, "cy": 247.6, "w": 640, "h": 480}   # §3 内参 (fr3 calibration)
ROS_INTR = {"fx": 525.0, "fy": 525.0, "cx": 319.5, "cy": 239.5, "w": 640, "h": 480}  # §3 备注: D04 sensitivity only
MAX_DT_DEPTH_S = 0.02                                                      # §3 关联 RGB<->depth
MAX_DT_GT_S = 0.02                                                         # §3 关联 RGB<->groundtruth
STEP = 10                                                                  # §3 降采样步长 (D5)
N_ASSOC_MIN, N_ASSOC_MAX = 2000, 3009                                      # §3 门 (-> 200..300 selected)
N_SEL_MIN, N_SEL_MAX = 200, 300                                            # §3 "选取帧数落在 200–300"
SPLIT_A_MODULUS = 8                                                        # §3 划分 A: i % 8 == 0 -> test
SPLIT_B_LO, SPLIT_B_HI = 0.45, 0.55                                        # §3 划分 B
DEPTH_MIN_M, DEPTH_MAX_M = 0.1, 5.0                                        # §3 深度有效量程 (含端点)
ALPHA_MIN = 0.5                                                            # §3 alpha 屏蔽 (alpha < 0.5 masked)
PLY_PIXEL_STRIDE = 4                                                       # §3 初始化 PLY
PLY_VOXEL_M = 0.02
PLY_MAX_POINTS = 300000
PLY_SEED = 0
GL_FLIP = np.diag([1.0, -1.0, -1.0, 1.0])                                  # §3 位姿转换

# D04 (plan §4), frozen
D04_PAIR_DIST_M = (1.0, 3.0)
D04_PAIR_DIST_RELAXED_LO_M = 0.5
D04_PAIR_ANGLE_DEG = (20.0, 60.0)
D04_MIN_OVERLAP = 0.3
D04_N_PAIRS = 3
D04_MEDIAN_MAX_M, D04_P90_MAX_M = 0.02, 0.05
D04_NEG_N1_N2_MEDIAN_MIN_M = 0.10
D04_NEG_N3_MEDIAN_MIN_M = 0.02            # plan v0 rule (record only since R1): n3 median strictly greater
D04_NEG_ROT_DEG = 5.0
D04_PIXEL_STRIDE = 2
# Plan revision R1 (EXPERIMENT_PLAN §15, decided AFTER the first D04 run on the real data): D04 is RECORD ONLY (no gate).
# The constants below only define what is recorded:
D04_VISIBILITY_TOL_M = 0.05               # occlusion-aware measurement: point of i kept iff z_j <= depth_j(pixel) + 5 cm
D04_NEG_N3_P90_MIN_M = 0.05               # dropped draft rule "n3 detected iff p90 > 5 cm" (recorded for comparison)


# ------------------------------------------------------------------------------------------ hashing / digests
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha256_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def tree_files(root):
    """sorted relative paths of all files under root; raises on any symlink (file or directory) inside the tree"""
    out = []
    for dp, dns, fns in os.walk(root, followlinks=False):
        dns.sort()
        for dn in dns:
            if os.path.islink(os.path.join(dp, dn)):
                raise RuntimeError("symlinked directory inside raw data tree: " + os.path.relpath(os.path.join(dp, dn), root))
        for fn in fns:
            out.append(os.path.relpath(os.path.join(dp, fn), root))
    out.sort()
    return out


def tree_writable_entries(root):
    """relative paths (root = '.') of the root, directories and files that still have any write bit"""
    bad = []
    for dp, dns, fns in os.walk(root, followlinks=False):
        for p in [dp] + [os.path.join(dp, n) for n in dns + fns]:
            if os.lstat(p).st_mode & 0o222:
                bad.append(os.path.relpath(p, root))
    return sorted(set(bad))


def tree_digest(root, workers=8):
    """DATA_MANIFEST algorithm (same as the truck manifest): sha256 over lines 'relpath\\0file_sha256\\n', sorted by
    (relpath, sha). Returns (digest, {relpath: sha256}). Symlinks inside the tree are refused (the raw tree must be real)."""
    rels = tree_files(root)
    for r in rels:
        if os.path.islink(os.path.join(root, r)):
            raise RuntimeError("symlink inside raw data tree: " + r)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        shas = list(ex.map(lambda r: sha256_file(os.path.join(root, r)), rels))
    items = sorted(zip(rels, shas))
    h = hashlib.sha256()
    for rel, d in items:
        h.update(("%s\0%s\n" % (rel, d)).encode())
    return h.hexdigest(), dict(items)


# ------------------------------------------------------------------------------------------- TUM text files
def read_tum_list(path):
    """rgb.txt / depth.txt / groundtruth.txt -> list of (ts_float, ts_string, [other fields]); '#' lines skipped"""
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            p = line.split()
            rows.append((float(p[0]), p[0], p[1:]))
    return rows


def associate_one_to_one(ts_a, ts_b, max_dt):
    """Greedy one-to-one association, equivalent to the TUM tool associate.py with offset 0 (plan §3): all pairs with
    |dt| < max_dt, sorted by |dt| (ties: index a, index b), taken if neither side is used yet.
    Returns [(ia, ib, dt = ts_b - ts_a)] sorted by ia."""
    a = np.asarray(ts_a, dtype=np.float64)
    b = np.asarray(ts_b, dtype=np.float64)
    order_b = np.argsort(b, kind="stable")
    bs = b[order_b]
    pairs = []
    for ia in range(len(a)):
        lo = int(np.searchsorted(bs, a[ia] - max_dt, side="left"))
        hi = int(np.searchsorted(bs, a[ia] + max_dt, side="right"))
        for k in range(lo, hi):
            ib = int(order_b[k])
            d = b[ib] - a[ia]
            if abs(d) < max_dt:
                pairs.append((abs(d), ia, ib, d))
    pairs.sort(key=lambda t: (t[0], t[1], t[2]))
    used_a, used_b, out = set(), set(), []
    for _, ia, ib, d in pairs:
        if ia in used_a or ib in used_b:
            continue
        used_a.add(ia)
        used_b.add(ib)
        out.append((ia, ib, d))
    out.sort()
    return out


def strictly_increasing(x):
    x = np.asarray(x, dtype=np.float64)
    return bool(np.all(np.diff(x) > 0))


# ------------------------------------------------------------------------------------------------ poses
def quat_to_rot(qx, qy, qz, qw):
    """unit-normalised quaternion (x y z w) -> 3x3 rotation matrix (Hamilton convention, as in the TUM format)"""
    q = np.array([qx, qy, qz, qw], dtype=np.float64)
    n = np.linalg.norm(q)
    if not n > 0:
        raise ValueError("zero quaternion")
    x, y, z, w = q / n
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def rot_to_quat(R):
    """3x3 rotation -> (qx, qy, qz, qw), w >= 0 (used for the round-trip test only)"""
    R = np.asarray(R, dtype=np.float64)
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, 0.25 * s]
    else:
        i = int(np.argmax(np.diag(R)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(R[i, i] - R[j, j] - R[k, k] + 1.0) * 2
        qv = [0.0, 0.0, 0.0]
        qv[i] = 0.25 * s
        qv[j] = (R[j, i] + R[i, j]) / s
        qv[k] = (R[k, i] + R[i, k]) / s
        q = qv + [(R[k, j] - R[j, k]) / s]
    q = np.array(q)
    q = q / np.linalg.norm(q)
    return tuple(q if q[3] >= 0 else -q)


def pose_c2w(tx, ty, tz, qx, qy, qz, qw):
    """TUM groundtruth row -> 4x4 camera-to-world, OpenCV camera axes (x right, y down, z forward) (plan §3)"""
    M = np.eye(4)
    M[:3, :3] = quat_to_rot(qx, qy, qz, qw)
    M[:3, 3] = [tx, ty, tz]
    return M


def cv_to_gl(c2w_cv):
    """OpenCV c2w -> nerfstudio/OpenGL c2w: c2w_gl = c2w_cv @ diag(1,-1,-1,1) (plan §3)"""
    return np.asarray(c2w_cv, dtype=np.float64) @ GL_FLIP


def gl_to_cv(c2w_gl):
    return np.asarray(c2w_gl, dtype=np.float64) @ GL_FLIP          # diag(1,-1,-1,1) is its own inverse


def rotation_defect(R):
    """(max |R^T R - I|, |det R - 1|) for the quality check of D03"""
    R = np.asarray(R, dtype=np.float64)
    return float(np.abs(R.T @ R - np.eye(3)).max()), float(abs(np.linalg.det(R) - 1.0))


def rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[:3, :3] = [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return M


def rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[:3, :3] = [[c, -s, 0], [s, c, 0], [0, 0, 1]]
    return M


def apply_pose_transform(c2w, T):
    """pre-eval alignment hook (plan §6.3): c2w' = T @ c2w, c2w is [3,4] or [4,4] (scene units), T is [4,4].
    Returns the same shape as c2w."""
    c2w = np.asarray(c2w, dtype=np.float64)
    T = np.asarray(T, dtype=np.float64)
    assert T.shape == (4, 4)
    full = np.eye(4)
    full[:3, :] = c2w[:3, :]
    out = T @ full
    return out[:3, :] if c2w.shape == (3, 4) else out


# ------------------------------------------------------------------------------------- selection / split
def select_indices(n, step=STEP):
    """降采样: 0, step, 2*step ... of the associated, time-ordered sequence (plan §3)"""
    return list(range(0, n, step))


def split_A(n_sel):
    """list of 'train'/'test' for selected-frame indices i = 0..n_sel-1: test iff i % 8 == 0 (plan §3)"""
    return ["test" if i % SPLIT_A_MODULUS == 0 else "train" for i in range(n_sel)]


def split_B(n_sel):
    """contiguous test block [round(0.45 N), round(0.55 N)); round = floor(x + 0.5) (deterministic, no banker's rounding)"""
    lo = int(math.floor(SPLIT_B_LO * n_sel + 0.5))
    hi = int(math.floor(SPLIT_B_HI * n_sel + 0.5))
    return ["test" if lo <= i < hi else "train" for i in range(n_sel)]


# ------------------------------------------------------------------------------------ geometry / points
def K_matrix(intr):
    return np.array([[intr["fx"], 0, intr["cx"]], [0, intr["fy"], intr["cy"]], [0, 0, 1.0]])


def backproject(depth_m, intr, stride, dmin=DEPTH_MIN_M, dmax=DEPTH_MAX_M):
    """depth [H,W] metres -> camera-frame points (OpenCV axes) at pixels (v, u) = multiples of stride from 0.
    Valid: dmin <= z <= dmax (NaN/0 invalid). Returns (pts [M,3], v [M], u [M]). Pixel centres at integer (u, v)."""
    h, w = depth_m.shape
    vs = np.arange(0, h, stride)
    us = np.arange(0, w, stride)
    uu, vv = np.meshgrid(us, vs)
    z = depth_m[vv, uu].astype(np.float64)
    m = (z >= dmin) & (z <= dmax)
    z, uu, vv = z[m], uu[m], vv[m]
    x = (uu - intr["cx"]) / intr["fx"] * z
    y = (vv - intr["cy"]) / intr["fy"] * z
    return np.stack([x, y, z], axis=1), vv, uu


def cam_to_world(pts, c2w):
    return pts @ c2w[:3, :3].T + c2w[:3, 3]


def project(pts_world, c2w, intr, dmin=DEPTH_MIN_M, dmax=DEPTH_MAX_M):
    """world points -> (u, v, z, in_view) in the camera c2w (OpenCV axes); in_view: inside the image and dmin<=z<=dmax"""
    R, t = c2w[:3, :3], c2w[:3, 3]
    pc = (pts_world - t) @ R               # = R^T (p - t)
    z = pc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = intr["fx"] * pc[:, 0] / z + intr["cx"]
        v = intr["fy"] * pc[:, 1] / z + intr["cy"]
    inview = (z >= dmin) & (z <= dmax) & (u >= 0) & (u <= intr["w"] - 1) & (v >= 0) & (v <= intr["h"] - 1)
    return u, v, z, inview


def voxel_downsample_mean(xyz, rgb, voxel):
    """Deterministic numpy voxel filter (plan §3): key = floor(xyz / voxel); voxels in np.unique (lexicographic key)
    order; xyz = mean of the points in the voxel; colour = floor(mean + 0.5) (round half up) as uint8."""
    keys = np.floor(np.asarray(xyz, dtype=np.float64) / voxel).astype(np.int64)
    _, inv, counts = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    inv = np.asarray(inv).reshape(-1)
    n = len(counts)
    out_xyz = np.zeros((n, 3))
    out_rgb = np.zeros((n, 3))
    for c in range(3):
        out_xyz[:, c] = np.bincount(inv, weights=xyz[:, c], minlength=n) / counts
        out_rgb[:, c] = np.bincount(inv, weights=rgb[:, c].astype(np.float64), minlength=n) / counts
    return out_xyz, np.floor(out_rgb + 0.5).astype(np.uint8), counts


def cap_points(xyz, rgb, max_points, seed):
    """> max_points: numpy default_rng(seed).choice(N, max_points, replace=False), then sorted by index (plan §3)"""
    n = len(xyz)
    if n <= max_points:
        return xyz, rgb, False
    idx = np.random.default_rng(seed).choice(n, size=max_points, replace=False)
    idx.sort()
    return xyz[idx], rgb[idx], True


def build_init_points(frames):
    """frames: iterable of (rgb uint8 [H,W,3], depth_u16 [H,W], c2w_cv 4x4) of the TRAINING frames only.
    plan §3: every 4th pixel, valid range, GT poses, world (metres), voxel 0.02 m, cap 300k. Returns dict."""
    xs, cs = [], []
    n_frames = 0
    for rgb, depth_u16, c2w in frames:
        d = depth_u16.astype(np.float64) / DEPTH_PNG_PER_METRE
        pts, vv, uu = backproject(d, INTR, PLY_PIXEL_STRIDE)
        xs.append(cam_to_world(pts, c2w))
        cs.append(rgb[vv, uu, :3])
        n_frames += 1
    xyz = np.concatenate(xs) if xs else np.zeros((0, 3))
    col = np.concatenate(cs) if cs else np.zeros((0, 3), np.uint8)
    n_raw = len(xyz)
    vx, vc, _ = voxel_downsample_mean(xyz, col, PLY_VOXEL_M)
    n_vox = len(vx)
    cx_, cc_, capped = cap_points(vx, vc, PLY_MAX_POINTS, PLY_SEED)
    return {"xyz": cx_, "rgb": cc_, "n_frames": n_frames, "n_raw_points": n_raw, "n_after_voxel": n_vox,
            "cap_applied": capped, "n_final": len(cx_)}


_PLY_DTYPE = np.dtype([("x", "<f4"), ("y", "<f4"), ("z", "<f4"), ("red", "u1"), ("green", "u1"), ("blue", "u1")])


def write_ply(path, xyz, rgb):
    """binary little-endian PLY with x y z (float32) and red green blue (uint8) (plan §3)"""
    n = len(xyz)
    arr = np.empty(n, dtype=_PLY_DTYPE)
    arr["x"], arr["y"], arr["z"] = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    arr["red"], arr["green"], arr["blue"] = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    header = ("ply\nformat binary_little_endian 1.0\nelement vertex %d\nproperty float x\nproperty float y\n"
              "property float z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n" % n)
    with open(path, "wb") as f:
        f.write(header.encode("ascii"))
        f.write(arr.tobytes())


def read_ply(path):
    """reads what write_ply writes -> (xyz float32 [N,3], rgb uint8 [N,3])"""
    with open(path, "rb") as f:
        raw = f.read()
    end = raw.index(b"end_header\n") + len(b"end_header\n")
    head = raw[:end].decode("ascii").split("\n")
    n = int([l for l in head if l.startswith("element vertex")][0].split()[2])
    arr = np.frombuffer(raw, dtype=_PLY_DTYPE, count=n, offset=end)
    return np.stack([arr["x"], arr["y"], arr["z"]], 1), np.stack([arr["red"], arr["green"], arr["blue"]], 1)


# ------------------------------------------------------------------------------------ D04 machinery
def nn_distance_stats(pts_a, pts_b):
    """nearest-neighbour distance from every point of pts_a to the cloud pts_b (scipy cKDTree) -> dict"""
    from scipy.spatial import cKDTree
    if len(pts_a) == 0 or len(pts_b) == 0:
        # no correspondence at all: median/p90 undefined (None) and flagged (never Infinity/NaN in the JSON)
        return {"n": int(len(pts_a)), "median": None, "p90": None, "empty_overlap": True}
    d, _ = cKDTree(pts_b).query(pts_a, k=1)
    return {"n": int(len(d)), "median": float(np.median(d)), "p90": float(np.percentile(d, 90)), "empty_overlap": False}


def pair_consistency(depth_i, depth_j, c2w_i, c2w_j, intr=INTR, stride=D04_PIXEL_STRIDE):
    """D04 measurement for one frame pair (RECORD ONLY since plan revision R1, §15). Both frames back-projected with their
    poses at pixel stride 2 (only in-range depth, 0.1-5 m). Two measurements, both recorded:
      top-level n/median/p90/empty_overlap = occlusion-aware: nearest-neighbour distance to the cloud of j for the points of i
          that are in the view of j (inside the image, 0.1 <= z_j <= 5 m) AND not occluded in j (j has depth > 0 at the
          nearest pixel and z_j <= that depth + 5 cm);
      'v0_all_in_view' = the original plan §4 measurement (all in-view points, no occlusion test).
    The same procedure is applied to positives and to the negative controls."""
    pi, _, _ = backproject(depth_i, intr, stride)
    pj, _, _ = backproject(depth_j, intr, stride)
    Wi, Wj = cam_to_world(pi, c2w_i), cam_to_world(pj, c2w_j)
    # "in the view of j" = inside the image and 0.1 <= z_j <= 5 m: j's own cloud only has in-range depth, so a point of i that
    # j would see beyond 5 m has no counterpart by construction (on a perfect synthetic scene that alone gives p90 ~ 1.5 m)
    u, v, z, inview = project(Wi, c2w_j, intr)
    ui = np.clip(np.rint(u[inview]).astype(int), 0, intr["w"] - 1)
    vi = np.clip(np.rint(v[inview]).astype(int), 0, intr["h"] - 1)
    dj = depth_j[vi, ui]
    vis = (dj > 0) & (z[inview] <= dj + D04_VISIBILITY_TOL_M)
    res = nn_distance_stats(Wi[inview][vis], Wj)                                   # R1 measurement (gate)
    res["measurement"] = "occlusion-aware: in view of j and not occluded in j (tol %.3f m)" % D04_VISIBILITY_TOL_M
    res["n_i_points"] = int(len(Wi))
    res["n_in_view_j"] = int(inview.sum())
    res["frac_i_in_view_j"] = float(inview.mean()) if len(Wi) else float("nan")
    res["frac_in_view_not_occluded"] = float(vis.mean()) if len(vis) else float("nan")
    res["v0_all_in_view"] = nn_distance_stats(Wi[inview], Wj)                       # plan v0 measurement (record only)
    _, _, _, inview_any = project(Wi, c2w_j, intr, dmin=1e-9, dmax=float("inf"))
    res["diag_no_range_limit_in_j"] = nn_distance_stats(Wi[inview_any], Wj)      # record only (gives negatives a number)
    return res


def find_d04_pairs(c2ws, get_depth, intr=INTR, n_pairs=D04_N_PAIRS):
    """Deterministic pair selection, literally as plan §4: ORDERED pairs (i, j) with camera-centre distance in [1, 3] m,
    angle between the forward axes in [20, 60] deg, and >= 30 % of the in-range points of i (pixel stride 2, the stride of
    the D04 measurement) inside the view and range of j. The n_pairs with the largest centre distance are taken (ties:
    smaller i, then smaller j; (i, j) and (j, i) are different ordered pairs and may both be selected). If fewer than
    n_pairs are found the lower distance limit is relaxed to 0.5 m (recorded). Returns (pairs, info)."""
    c2ws = np.asarray(c2ws)
    n = len(c2ws)
    centres = c2ws[:, :3, 3]
    fwd = c2ws[:, :3, 2]
    cache = {}

    def world_pts(i):
        if i not in cache:
            p, _, _ = backproject(get_depth(i), intr, D04_PIXEL_STRIDE)
            cache[i] = cam_to_world(p, c2ws[i])
        return cache[i]

    info = {"relaxed": False, "n_candidates_by_geometry": 0, "n_candidates_with_overlap": 0}
    for lo in (D04_PAIR_DIST_M[0], D04_PAIR_DIST_RELAXED_LO_M):
        cands = []
        n_geo = 0
        for i in range(n):
            dist = np.linalg.norm(centres - centres[i], axis=1)
            cosang = np.clip(fwd @ fwd[i], -1, 1)
            ang = np.degrees(np.arccos(cosang))
            ok = (dist >= lo) & (dist <= D04_PAIR_DIST_M[1]) & (ang >= D04_PAIR_ANGLE_DEG[0]) & (ang <= D04_PAIR_ANGLE_DEG[1])
            ok[i] = False
            js = np.nonzero(ok)[0]
            n_geo += len(js)
            if len(js) == 0:
                continue
            Wi = world_pts(i)
            if len(Wi) == 0:
                continue
            for j in js:
                _, _, _, inview = project(Wi, c2ws[j], intr)
                ov = float(inview.mean())
                if ov >= D04_MIN_OVERLAP:
                    cands.append({"i": int(i), "j": int(j), "dist_m": float(dist[j]), "angle_deg": float(ang[j]), "overlap": ov})
        cands = sorted(cands, key=lambda c: (-c["dist_m"], c["i"], c["j"]))      # exact distance, then i, then j
        info.update(n_candidates_by_geometry=n_geo, n_candidates_with_overlap=len(cands), dist_lo_used_m=lo)
        if len(cands) >= n_pairs or lo == D04_PAIR_DIST_RELAXED_LO_M:
            info["relaxed"] = lo != D04_PAIR_DIST_M[0]
            return cands[:n_pairs], info
    return [], info


def d04_negative_controls(depth_i_u16, depth_j_u16, c2w_i, c2w_j, intr=INTR):
    """The three negative controls of plan §4 for one pair; returns {name: pair_consistency result}.
      n1: OpenGL matrices used as if they were OpenCV (y/z flip left in)
      n2: depth factor 1/1000 instead of 1/5000 (5x scale)
      n3: pose of j rotated by 5 deg about its own y axis (centre unchanged)"""
    di, dj = depth_i_u16 / DEPTH_PNG_PER_METRE, depth_j_u16 / DEPTH_PNG_PER_METRE
    out = {}
    out["n1_gl_as_cv"] = pair_consistency(di, dj, cv_to_gl(c2w_i), cv_to_gl(c2w_j), intr)
    out["n2_depth_unit_1000"] = pair_consistency(depth_i_u16 / 1000.0, depth_j_u16 / 1000.0, c2w_i, c2w_j, intr)
    out["n3_rot5deg"] = pair_consistency(di, dj, c2w_i, c2w_j @ rot_y(D04_NEG_ROT_DEG), intr)
    return out


def _fin(x):
    return x is not None and math.isfinite(x)


def d04_rule_occlusion_aware(pos, neg):
    """RECORD ONLY (the R1 draft rule that was dropped, plan §15): on the occlusion-aware measurement
      positive: non-empty, median <= 0.02 m and p90 <= 0.05 m;  n1, n2: empty overlap OR median >= 0.10 m;
      n3 (5 deg): non-empty and p90 > 0.05 m.
    Dropped because the occlusion test removes points that a rotation pushes behind surfaces (synthetic n3 p90 3.7/18.3/3.0
    cm), so n3 is not reliably detected."""
    pos_ok = len(pos) > 0 and all(not p["empty_overlap"] and _fin(p["median"]) and p["median"] <= D04_MEDIAN_MAX_M
                                  and p["p90"] <= D04_P90_MAX_M for p in pos)

    def big_or_empty(x):
        return x["empty_overlap"] or (_fin(x["median"]) and x["median"] >= D04_NEG_N1_N2_MEDIAN_MIN_M)
    n1 = len(neg) > 0 and all(big_or_empty(x["n1_gl_as_cv"]) for x in neg)
    n2 = len(neg) > 0 and all(big_or_empty(x["n2_depth_unit_1000"]) for x in neg)
    n3 = len(neg) > 0 and all(not x["n3_rot5deg"]["empty_overlap"] and _fin(x["n3_rot5deg"]["p90"])
                              and x["n3_rot5deg"]["p90"] > D04_NEG_N3_P90_MIN_M for x in neg)
    return {"rule": "occlusion-aware draft (record only)", "positive_ok": bool(pos_ok), "n1_detected": bool(n1), "n2_detected": bool(n2),
            "n3_detected": bool(n3),
            "n1_empty": any(x["n1_gl_as_cv"]["empty_overlap"] for x in neg), "n2_empty": any(x["n2_depth_unit_1000"]["empty_overlap"] for x in neg),
            "n3_empty": any(x["n3_rot5deg"]["empty_overlap"] for x in neg), "pass": bool(pos_ok and n1 and n2 and n3)}


def d04_verdict_plan_v0(pos, neg):
    """RECORD ONLY: the original plan §4 rule on the original measurement ('v0_all_in_view'): positive median <= 0.02 m and
    p90 <= 0.05 m; n1, n2 median >= 0.10 m (empty overlap = not detected); n3 median > 0.02 m."""
    P = [p["v0_all_in_view"] for p in pos]
    pos_ok = len(P) > 0 and all(not p["empty_overlap"] and p["median"] <= D04_MEDIAN_MAX_M and p["p90"] <= D04_P90_MAX_M for p in P)
    g = lambda k: [x[k]["v0_all_in_view"] for x in neg]
    n1 = len(neg) > 0 and all(_fin(x["median"]) and x["median"] >= D04_NEG_N1_N2_MEDIAN_MIN_M for x in g("n1_gl_as_cv"))
    n2 = len(neg) > 0 and all(_fin(x["median"]) and x["median"] >= D04_NEG_N1_N2_MEDIAN_MIN_M for x in g("n2_depth_unit_1000"))
    n3 = len(neg) > 0 and all(_fin(x["median"]) and x["median"] > D04_NEG_N3_MEDIAN_MIN_M for x in g("n3_rot5deg"))
    return {"rule": "plan v0 (record only)", "positive_ok": bool(pos_ok), "n1_detected": bool(n1), "n2_detected": bool(n2),
            "n3_detected": bool(n3), "pass": bool(pos_ok and n1 and n2 and n3)}


def d04_n3_rejected_any_pair(neg):
    """RECORD ONLY (plan §15 option 2): would the 5 deg control fail the positive gate (occlusion-aware median > 2 cm or
    p90 > 5 cm) on at least one pair? Returns (bool, per-pair list)."""
    per = []
    for x in neg:
        r = x["n3_rot5deg"]
        per.append(bool(not r["empty_overlap"] and (r["median"] > D04_MEDIAN_MAX_M or r["p90"] > D04_P90_MAX_M)))
    return bool(per) and any(per), per


def d04_record(pairs, pos, neg, n_pairs=D04_N_PAIRS):
    """Plan §15 (R1): D04 is RECORD ONLY. The only requirement is that it really ran ('executed_ok': n_pairs pairs found,
    every positive measurement non-empty and finite on both measurements); everything else is recorded, never a gate."""
    executed = (len(pairs) == n_pairs and len(pos) == n_pairs and len(neg) == n_pairs
                and all(not p["empty_overlap"] and _fin(p["median"]) and _fin(p["p90"]) and not p["v0_all_in_view"]["empty_overlap"]
                        for p in pos))
    n3_any, n3_per = d04_n3_rejected_any_pair(neg)
    return {"record_only": True, "executed_ok": bool(executed),
            "rule_plan_v0": d04_verdict_plan_v0(pos, neg) if executed else None,
            "rule_occlusion_aware_draft": d04_rule_occlusion_aware(pos, neg) if executed else None,
            "n3_rejected_by_positive_gate_any_pair": n3_any, "n3_rejected_by_positive_gate_per_pair": n3_per}


# --------------------------------------------------------------------------------------- depth metrics
def depth_valid_masks(gt_m, alpha, pred_m=None):
    """Exclusive pixel categories of plan §6.2 (fractions of all pixels; they add up to 1):
    gt_invalid (GT == 0 / non-finite) | out_of_range (GT > 0 but < 0.1 or > 5.0) | alpha_masked (in range, alpha < 0.5)
    | nonfinite_pred (in range, alpha ok, pred not finite) | valid"""
    gt = np.asarray(gt_m, dtype=np.float64)
    al = np.asarray(alpha, dtype=np.float64)
    gt_invalid = ~(np.isfinite(gt) & (gt > 0))
    inrange = ~gt_invalid & (gt >= DEPTH_MIN_M) & (gt <= DEPTH_MAX_M)
    out_of_range = ~gt_invalid & ~inrange
    alpha_ok = al >= ALPHA_MIN                                   # NaN alpha -> False -> masked
    alpha_masked = inrange & ~alpha_ok
    base = inrange & alpha_ok
    if pred_m is None:
        nonfinite = np.zeros_like(base)
    else:
        nonfinite = base & ~np.isfinite(np.asarray(pred_m, dtype=np.float64))
    valid = base & ~nonfinite
    return {"gt_invalid": gt_invalid, "out_of_range": out_of_range, "alpha_masked": alpha_masked,
            "nonfinite_pred": nonfinite, "valid": valid}


def depth_frame_metrics(pred_m, gt_m, alpha):
    """Per-frame depth metrics (plan §6.2). pred/gt in metres, alpha in [0,1]; all [H,W]. Returns a dict with the pixel
    category fractions, the valid count, the sums needed for pooling, and L1 / AbsRel / RMSE / delta<1.25 (NaN and
    'all_invalid': True when no pixel is valid; never a silent 0). delta uses max(p/g, g/p) < 1.25 with p <= 0 counted
    as a failure."""
    pred = np.asarray(pred_m, dtype=np.float64)
    gt = np.asarray(gt_m, dtype=np.float64)
    m = depth_valid_masks(gt, alpha, pred)
    tot = float(gt.size)
    res = {"n_pixels": int(gt.size)}
    for k, v in m.items():
        res["frac_" + k] = float(v.sum() / tot)
    v = m["valid"]
    n = int(v.sum())
    res["n_valid"] = n
    res["all_invalid"] = n == 0
    if n == 0:
        res.update(L1=float("nan"), AbsRel=float("nan"), RMSE=float("nan"), delta125=float("nan"),
                   sum_abs=0.0, sum_absrel=0.0, sum_sq=0.0, n_delta_ok=0, median_gt_valid_m=float("nan"),
                   median_pred_valid_m=float("nan"))
        return res
    p, g = pred[v], gt[v]
    err = p - g
    ratio = np.where(p > 0, np.maximum(p / g, g / np.where(p > 0, p, 1.0)), np.inf)
    ok = ratio < 1.25
    res.update(
        L1=float(np.abs(err).mean()), AbsRel=float((np.abs(err) / g).mean()), RMSE=float(np.sqrt((err ** 2).mean())),
        delta125=float(ok.mean()), sum_abs=float(np.abs(err).sum()), sum_absrel=float((np.abs(err) / g).sum()),
        sum_sq=float((err ** 2).sum()), n_delta_ok=int(ok.sum()),
        median_gt_valid_m=float(np.median(g)), median_pred_valid_m=float(np.median(p)))
    return res


def depth_aggregate(frames):
    """frame mean (primary; frames with no valid pixel are excluded and counted) and pixel-pooled values (plan §6.2)"""
    good = [f for f in frames if not f["all_invalid"]]
    out = {"n_frames": len(frames), "n_frames_all_invalid": len(frames) - len(good)}
    for k in ("L1", "AbsRel", "RMSE", "delta125"):
        out["frame_mean_" + k] = float(np.mean([f[k] for f in good])) if good else float("nan")
    n = sum(f["n_valid"] for f in good)
    if n:
        out["pooled_L1"] = sum(f["sum_abs"] for f in good) / n
        out["pooled_AbsRel"] = sum(f["sum_absrel"] for f in good) / n
        out["pooled_RMSE"] = math.sqrt(sum(f["sum_sq"] for f in good) / n)
        out["pooled_delta125"] = sum(f["n_delta_ok"] for f in good) / n
    else:
        out.update(pooled_L1=float("nan"), pooled_AbsRel=float("nan"), pooled_RMSE=float("nan"), pooled_delta125=float("nan"))
    vf = [f["frac_valid"] for f in frames]
    out["valid_frac_mean"] = float(np.mean(vf)) if vf else float("nan")
    out["valid_frac_min"] = float(np.min(vf)) if vf else float("nan")
    for k in ("gt_invalid", "out_of_range", "alpha_masked", "nonfinite_pred"):
        out["frac_%s_mean" % k] = float(np.mean([f["frac_" + k] for f in frames])) if frames else float("nan")
    out["median_gt_valid_m_over_frames"] = float(np.median([f["median_gt_valid_m"] for f in good])) if good else float("nan")
    out["median_pred_valid_m_over_frames"] = float(np.median([f["median_pred_valid_m"] for f in good])) if good else float("nan")
    return out


def laplacian_variance(rgb_u8):
    """image sharpness proxy (variance of the Laplacian of the grey image) — recorded only, never used to filter frames"""
    import cv2
    g = cv2.cvtColor(np.ascontiguousarray(rgb_u8), cv2.COLOR_RGB2GRAY)
    return float(cv2.Laplacian(g, cv2.CV_64F).var())


def psnr_u8(a, b):
    """PSNR (dB) between two uint8 images"""
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return float("inf") if mse == 0 else 10.0 * math.log10(255.0 ** 2 / mse)


# --------------------------------------------------------------------------------- D03 known-answer checks
def d03_known_answer_checks():
    """plan §4 D03 (offline, known input -> known output). Returns [(name, ok, info)]."""
    out = []
    # unit quaternion -> identity; identity OpenCV pose -> diag(1,-1,-1,1)
    R = quat_to_rot(0, 0, 0, 1)
    out.append(("identity quaternion -> identity matrix", bool(np.abs(R - np.eye(3)).max() < 1e-12), ""))
    gl = cv_to_gl(pose_c2w(0, 0, 0, 0, 0, 0, 1))
    out.append(("identity cv pose -> diag(1,-1,-1,1)", bool(np.abs(gl - np.diag([1.0, -1.0, -1.0, 1.0])).max() < 1e-12), ""))
    # a camera looking along +z (OpenCV) looks along -z in OpenGL (third column = -forward after conversion)
    glc = cv_to_gl(pose_c2w(1, 2, 3, 0, 0, 0, 1))
    fwd_cv = pose_c2w(1, 2, 3, 0, 0, 0, 1)[:3, 2]
    out.append(("OpenCV forward +z -> OpenGL viewing direction -z", bool(np.allclose(fwd_cv, [0, 0, 1]) and np.allclose(-glc[:3, 2], [0, 0, 1])
                                                                          and np.allclose(glc[:3, 3], [1, 2, 3])), ""))
    # 90 deg about z: q = (0, 0, sin45, cos45) -> [[0,-1,0],[1,0,0],[0,0,1]]
    s = math.sqrt(0.5)
    R90 = quat_to_rot(0, 0, s, s)
    want = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])
    out.append(("90 deg about z quaternion -> known matrix (err < 1e-9)", bool(np.abs(R90 - want).max() < 1e-9), "%.2e" % np.abs(R90 - want).max()))
    # non-unit quaternion is normalised
    out.append(("non-unit quaternion normalised", bool(np.abs(quat_to_rot(0, 0, 2 * s, 2 * s) - want).max() < 1e-9), ""))
    # round trips
    rng = np.random.default_rng(1)
    q = rng.normal(size=(50, 4))
    errs = []
    for qi in q:
        Rm = quat_to_rot(*qi)
        q2 = rot_to_quat(Rm)
        errs.append(np.abs(quat_to_rot(*q2) - Rm).max())
        M = np.eye(4)
        M[:3, :3], M[:3, 3] = Rm, rng.normal(size=3)
        errs.append(np.abs(gl_to_cv(cv_to_gl(M)) - M).max())
    out.append(("quaternion<->matrix and cv<->gl round trips", bool(max(errs) < 1e-9), "max err %.2e" % max(errs)))
    defects = [rotation_defect(quat_to_rot(*qi)) for qi in q]
    out.append(("rotation matrices orthonormal (max |RtR-I| < 1e-6, det = 1)", bool(max(d[0] for d in defects) < 1e-6 and max(d[1] for d in defects) < 1e-6), ""))
    return out
