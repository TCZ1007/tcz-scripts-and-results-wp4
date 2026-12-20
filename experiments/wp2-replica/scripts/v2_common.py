#!/usr/bin/env python
"""wp2-replica copy of the WP2 v2 shared helpers (s03, 2026-12-05; EXPERIMENT_PLAN §9). Changed vs the v2 copy: the scene
table (room0/office0, ids 10/11), raw_dir -> data/<scene>/raw_tum, new src_dir/src_meta_files, removal of the fr1/fr3/WP1/
attempt-1 constants, and added Replica constants (REPLICA_* paths/sha256/counts/scale/fps/timestamp format, replica_ts(),
DEPTH_REENC_TOL_M, REPLICA_KINDS, SO3_KINDS, FR3_LEVELS_SRC/FR3_LEVELS_SHA256). No reviewed function below changed.
s13 (2026-12-07, plan revision V2, refine-logs/EXPERIMENT_PLAN_V2.md §8): added REPLICA_LEVELS_V2 (the 15 fine levels of
V2 §3.3), the V2 control-run constants (CTL_V2_*), the V2 file names (LEVELS_V2_*, *_V2 outputs), load_levels_v2() and
write_json_new() (exclusive read-only creation);
REPLICA_LEVELS and every other constant/function above are unchanged.
Original docstring:
WP2 v2 (wp2-v2-degradations) shared helpers: frozen constants, workspace paths, hashing/locks, random streams, rounding,
rotations, sRGB, alignment (align_se3 / Umeyama), ATE/RPE, input hash, scene loading. CPU only; no nerfstudio/gsplat import.

Written for this workspace in s03 (2026-12-02) from refine-logs/EXPERIMENT_PLAN.md (frozen); no function of the unreviewed
old attempt (wp2v2_attempt1_20261202) was copied. tum_lib.py is the audited pilot/WP1 helper (copied, see its line 2).
Paths are derived from this file's location (WS = parent of scripts/), so the same bytes run on tool and va (S02-19).
Every frozen number below cites its plan section; changing one is a plan revision (plan §15), never a quick fix.
"""
import hashlib
import json
import math
import os
import socket
import stat
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)                       # .../wp2replica
VAMR = os.path.dirname(WS)                       # .../vamr (tool: /home/ryan/ws/vamr, va: /mnt/public/users/va/vamr)
DATA = os.path.join(WS, "data")
LOGS_DATA = os.path.join(WS, "logs", "data")

# ------------------------------------------------------------------------------------------- frozen constants
ENTROPY = 20261202                                                     # plan §4.1 random streams
KIND_ID = {"pose_rot": 1, "pose_trans": 2, "drift_scale": 3, "drift_yaw": 4, "blur": 5, "exposure": 6, "noise": 7,
           "stride": 8}                                                # plan §4.1
KINDS = tuple(sorted(KIND_ID, key=KIND_ID.get))
GEOM_KINDS = ("pose_rot", "pose_trans", "drift_scale", "drift_yaw")
IMAGE_KINDS = ("blur", "exposure", "noise")
RANDOM_KINDS = ("pose_rot", "pose_trans", "exposure", "noise")         # kinds whose input depends on k through a stream
DETERMINISTIC_KINDS = ("drift_scale", "drift_yaw", "blur")             # plan §4.1 (S02-15): no random numbers
UNIT = {"pose_rot": "deg", "pose_trans": "cm", "drift_scale": "pct", "drift_yaw": "degpm", "blur": "s", "exposure": "ev",
        "noise": "dn", "stride": ""}                                   # plan §4.2 units (name tokens)
UNIT_LONG = {"pose_rot": "deg (RMS rotation angle)", "pose_trans": "cm (RMS translation)", "drift_scale": "% (scale error)",
             "drift_yaw": "deg/m (yaw per metre)", "blur": "s (exposure time)", "exposure": "EV (log2 gain std)",
             "noise": "DN (8-bit noise std)", "stride": "keep every s-th training frame"}
STACK_ORDER = ("stride", "blur", "exposure", "noise", "pose_rot", "pose_trans", "drift_scale", "drift_yaw")   # plan §7.4 (RB)
JOINT_PAIRS = (("pose_rot", "blur"), ("pose_trans", "blur"), ("exposure", "noise"))                          # plan §7.4
NATIVE_CEIL = {"pose_rot": 30.0, "pose_trans": 100.0, "drift_scale": 50.0, "drift_yaw": 90.0, "exposure": 4.0,
               "noise": 127.5}                                         # plan §4.5; blur = median raw RGB interval (per scene)
STRIDE_LEVELS = (2, 4, 8, 16, 32, 64)                                  # plan §4.5/§4.6
STRIDE_MAX_K = 3                                                       # plan §4.5: every used k (<= 3) keeps >= 2 frames
N_LEVELS = 6                                                           # plan §4.6
N_PROBE = 8                                                            # plan §4.4
LADDER_OCTAVES_BELOW = 20                                              # plan §4.4: m_lo = m_hi - 80
IMAGE_RMS_THRESHOLD_DN = 0.5                                           # plan §4.4
GEOM_THRESHOLD_NUM = 0.5                                               # plan §4.4: d_bar >= 0.5 / g_bar px
DBAR_GRID_PX = 8                                                       # plan §4.4
DBAR_MIN_PROJ_DEPTH_M = 0.1                                            # plan §4.4: projected depth <= 0.1 m dropped
DEPTH_MIN_M, DEPTH_MAX_M = 0.1, 5.0                                    # plan §2.5/§4.3/§4.4
DEPTH_PNG_PER_METRE = 5000.0                                           # TUM depth format (plan §2.2: not rescaled)
BLUR_M_MIN, BLUR_M_MAX = 16, 256                                       # plan §4.3
D08_MIN_VALID_DEPTH = 0.5                                              # plan §2.2 D08
NORM_TOL = 1e-6                                                        # plan §2.4 N1
LEVEL_SIG = 3                                                          # plan §4.1/§4.6: 3 significant digits
GL_FLIP4 = np.diag([1.0, -1.0, -1.0, 1.0])

# wp2-replica (EXPERIMENT_PLAN §2.3, §4.1, S02-15): Replica scenes; ids 10/11 (fr1 = 1, fr3 = 3 not reused)
SCENES = {
    "room0": {"id": 10, "dir": "room0", "seq": "Replica/room0", "val_mod": 4, "test_mod": 0},
    "office0": {"id": 11, "dir": "office0", "seq": "Replica/office0", "val_mod": 4, "test_mod": 0},
}
SPLIT_MOD = 8
REPLICA_RAW = os.path.join(DATA, "raw", "Replica")                    # s01_extract.sh output (read-only), plan §2.1
REPLICA_ZIP_SHA256 = "dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548"   # plan §2.1
REPLICA_N_RAW = 2000                                                   # frames per scene (s01 facts)
REPLICA_STEP = 10                                                      # plan §2.3: every 10th raw frame -> 200
REPLICA_DEPTH_SCALE = 6553.5                                           # cam_params.json "scale" (units per metre)
REPLICA_FPS = 30                                                       # plan §4.3 nominal frame rate (assumption, O6)
REPLICA_TS_FMT = "%.6f"                                                # plan §2.2 (P1-2): tau_n = "%.6f" % (n / 30)
DEPTH_REENC_TOL_M = 1.0e-4 + 1e-9                                      # plan §2.2 / R04


REPLICA_KINDS = ("pose_rot", "pose_trans", "blur", "exposure")       # D1 (scope B)
SO3_KINDS = ("pose_rot", "pose_trans")                                 # D1: SO3xR3 pairs for the pose kinds
FR3_LEVELS_SRC = os.path.join(VAMR, "wp2v2", "data", "fr3_long_office_household", "levels.json")   # plan §4.2 (read-only)
FR3_LEVELS_SHA256 = "9d5cf4acdf6266e99fc86afae207fbc5183eb52dfdc9469869319e9c8c62ffb4"           # plan §4.2
# = kinds.<kind>.levels of FR3_LEVELS_SRC (plan §4.2); used only to bound executable run specs (v2_runs.make_spec, C5);
# s03_50_levels.py gates that the copied levels equal BOTH the source file and this table
REPLICA_LEVELS = {"pose_rot": (0.0132, 0.0563, 0.241, 1.04, 4.44, 19.0),
                  "pose_trans": (0.0372, 0.159, 0.683, 2.93, 12.6, 53.8),
                  "blur": (0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321),
                  "exposure": (0.0093, 0.0312, 0.105, 0.354, 1.19, 4.0)}
REPLICA_K_PERT = (0, 1)                                                # D1: 2 repeats per level
REPLICA_K_CLEAN = (0, 1, 2, 3, 4)                                      # D1: 5 clean references per arm

# plan revision V2 (refine-logs/EXPERIMENT_PLAN_V2.md, O16/O17): fine levels on small strengths, fixed arm only, k 0/1.
# = V2 §3.3 table; bounds the executable V2 run specs (v2_runs.planned_or_raise, C5). data/<scene>/levels_v2.json (+ lock)
# is written by s13_10_levels_v2.py, which gates that the V2 §3.2 rule recomputed from levels.json and the frozen val (b)
# results gives exactly this table. Disjoint from REPLICA_LEVELS (checked by s13_10, v2_queue.v2_fine_runs, tests/test_v2.py).
REPLICA_LEVELS_V2 = {"pose_rot": (0.00308, 0.00638, 0.0273),
                     "pose_trans": (0.00868, 0.018, 0.0769),
                     "blur": (0.000741, 0.00101, 0.0019, 0.00355, 0.00666),
                     "exposure": (0.00276, 0.00507, 0.017, 0.0572)}
V2_ARM = "fixed"                                                       # V2 §2: fixed arm only
LEVELS_V2_JSON, LEVELS_V2_LOCK = "levels_v2.json", "levels_v2.lock.json"
CTL_V2_ROLE = "ctl_v2"                                                 # V2 §4.3: clean k0 fixed control, not in results
CTL_V2_PSNR_TOL_MIN_DB = 0.10                                          # V2 §4.3: max(0.10 dB, range of the 5 refs)
CTL_V2_SSIM_TOL_MIN = 0.0005                                           # V2 §4.3: max(0.0005, range of the 5 refs)
CTL_CHECK_V2 = "ctl_check_v2.json"                                     # outputs/ (s14 gate record, V2 §4.3)
VAL_FROZEN_V2 = "val_frozen_v2.json"                                   # outputs/ (V2 §6 step 2)
MANIFEST_V2_LOCK = "manifest_v2.lock.json"                             # outputs/ (V2 §6 step 3)
TEST_OPENED_V2 = "test_opened_v2.json"                                 # outputs/ (V2 §6 step 4)
TEST_OPENED_V2_DIR = "test_opened_v2"                                  # outputs/ (V2 §6 step 4, opened copies)
REPORT_V2_SUBDIR = "report_%s_v2"                                      # outputs/<scene>/ (V2 §5), % split


def replica_ts(n):
    """plan §2.2 (P1-2): the one timestamp string of raw frame n"""
    return REPLICA_TS_FMT % (n / float(REPLICA_FPS))


def scene_dir(scene):
    return os.path.join(DATA, SCENES[scene]["dir"])


def raw_dir(scene):
    """TUM-format sequence metadata written by s03_10_prepare_replica.py (plan §2.2): data/<scene>/raw_tum/
    (rgb.txt, depth.txt, groundtruth.txt; used by the blur trajectory and recorded in every condition manifest)"""
    return os.path.join(scene_dir(scene), "raw_tum")


def src_dir(scene):
    """extracted Replica scene (read-only): data/raw/Replica/<scene>/ (results/, traj.txt)"""
    return os.path.join(REPLICA_RAW, scene)


def src_meta_files(scene):
    """plan §4.1: source files recorded in sequence_metadata_sha256 next to raw_tum/{groundtruth,rgb}.txt"""
    return {"traj.txt": os.path.join(src_dir(scene), "traj.txt"), "cam_params.json": os.path.join(REPLICA_RAW, "cam_params.json")}


def P(scene, name):
    """path of a scene-level file in data/<scene_dir>/"""
    return os.path.join(scene_dir(scene), name)


# ------------------------------------------------------------------------------------------------ io / hashing
def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def canon_json(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return _jsonable(o.tolist())
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not math.isfinite(o):
        return None if math.isnan(o) else ("inf" if o > 0 else "-inf")      # never write NaN/Infinity tokens
    return o


def write_json(path, obj, readonly=False):
    """atomic JSON write (tmp + rename); NaN -> null, inf -> "inf" (strict JSON)"""
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    tmp = path + ".tmp_%d" % os.getpid()
    with open(tmp, "w") as f:
        json.dump(_jsonable(obj), f, indent=1, allow_nan=False)
        f.write("\n")
    os.replace(tmp, path)
    if readonly:
        os.chmod(path, 0o444)
    return sha256_file(path)


def write_json_new(path, obj):
    """plan revision V2 (s13): read-only JSON created exclusively (tmp file + hard link: fails if path exists, so two
    concurrent writers cannot both succeed) -> sha256"""
    tmp = path + ".tmp_new_%d" % os.getpid()
    write_json(tmp, obj, readonly=True)
    try:
        os.link(tmp, path)
    finally:
        os.remove(tmp)
    return sha256_file(path)


def read_json(path):
    with open(path) as f:
        return json.load(f)


def make_readonly_tree(root):
    for dp, dns, fns in os.walk(root):
        for fn in fns:
            p = os.path.join(dp, fn)
            if not os.path.islink(p):
                os.chmod(p, 0o444)
    for dp, dns, fns in os.walk(root, topdown=False):
        os.chmod(dp, 0o555)


def make_writable_tree(root):
    for dp, dns, fns in os.walk(root):
        os.chmod(dp, 0o755)
        for fn in fns:
            p = os.path.join(dp, fn)
            if not os.path.islink(p):
                os.chmod(p, 0o644)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def host():
    return socket.gethostname()


def script_hashes(names=None):
    """sha256 of every .py/.sh in scripts/ (and scripts/tests/) — recorded with every product (pilot audit A5)"""
    out = {}
    for root in (HERE, os.path.join(HERE, "tests")):
        if not os.path.isdir(root):
            continue
        for fn in sorted(os.listdir(root)):
            if fn.endswith((".py", ".sh")):
                rel = os.path.relpath(os.path.join(root, fn), HERE)
                if names is None or rel in names:
                    out[rel] = sha256_file(os.path.join(root, fn))
    return out


def lib_versions():
    import cv2
    import PIL
    v = {"numpy": np.__version__, "opencv": cv2.__version__, "Pillow": PIL.__version__}
    try:
        import torch
        v["torch"] = torch.__version__
    except Exception:            # pragma: no cover
        v["torch"] = None
    return v


# ------------------------------------------------------------------------------------------- random streams
def stream(scene, kind, k, j=None):
    """plan §4.1: Generator(PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j]))))"""
    key = (SCENES[scene]["id"], KIND_ID[kind], int(k)) + (() if j is None else (int(j),))
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(entropy=ENTROPY, spawn_key=key)))


def draw_pose_z(scene, kind, k, n):
    """plan §4.1: z = standard_normal((n, 3)) float64 of stream (scene, kind, k); row j = training position j"""
    assert kind in ("pose_rot", "pose_trans")
    return stream(scene, kind, k).standard_normal((n, 3))


def draw_exposure_z(scene, k, j):
    """plan §4.1: z_j = standard_normal() of stream (scene, 6, k, j)"""
    return float(stream(scene, "exposure", k, j).standard_normal())


def draw_noise_z(scene, k, j, h, w):
    """plan §4.1: z = standard_normal((H, W, 3)) of stream (scene, 7, k, j) (C order, channels R, G, B)"""
    return stream(scene, "noise", k, j).standard_normal((h, w, 3))


# ------------------------------------------------------------------------------------------------- rounding
def round3(x):
    """plan §4.1: float(format(x, ".3g"))"""
    return float(format(float(x), ".3g"))


def _round_sig_dir(x, up):
    from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
    x = float(x)
    if not (math.isfinite(x) and x > 0):
        raise ValueError("level must be finite and > 0: %r" % x)
    d = Decimal(repr(x))
    exp = d.adjusted() - (LEVEL_SIG - 1)               # quantum 10^exp keeps LEVEL_SIG significant digits
    q = d.scaleb(-exp).to_integral_value(rounding=ROUND_CEILING if up else ROUND_FLOOR).scaleb(exp)
    return float(q)


def ceil3(x):
    """plan §4.6: round UP on the 3rd significant digit (decimal arithmetic on repr(x))"""
    return _round_sig_dir(x, True)


def floor3(x):
    """plan §4.6: round DOWN on the 3rd significant digit"""
    return _round_sig_dir(x, False)


def level_token(level):
    """name token: positional decimal, '.' -> 'p' (plan §4.2 naming, e.g. 0.0141 -> 0p0141)"""
    s = np.format_float_positional(float(level), trim="-")
    return s.replace(".", "p")


def cond_name(scene, comps, k=None):
    """condition directory name. comps = [(kind, level)]; k only for kinds whose inputs depend on k (S03 choice):
    <scene>_<kind>_<level><unit>[__<kind>_<level><unit>]_k<k>; clean = <scene>_clean"""
    if not comps:
        return "%s_clean" % scene
    parts = []
    for kind, level in sorted(comps, key=lambda c: STACK_ORDER.index(c[0])):
        lv = str(int(level)) if kind == "stride" else level_token(level)
        parts.append("%s_%s%s" % (kind, lv, UNIT[kind]))
    name = scene + "_" + "__".join(parts)
    if any(kind in RANDOM_KINDS or kind == "stride" for kind, _ in comps):
        name += "_k%d" % int(k)
    return name


# ------------------------------------------------------------------------------------------------ rotations
def skew(v):
    x, y, z = v
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])


def exp_so3(v):
    """Rodrigues, float64. exp_so3(0) is exactly I."""
    v = np.asarray(v, dtype=np.float64)
    th2 = float(v @ v)
    K = skew(v)
    if th2 == 0.0:
        return np.eye(3)
    th = math.sqrt(th2)
    if th < 1e-6:
        A = 1.0 - th2 / 6.0
        B = 0.5 - th2 / 24.0
    else:
        A = math.sin(th) / th
        B = (1.0 - math.cos(th)) / th2
    return np.eye(3) + A * K + B * (K @ K)


def vee_asym(W):
    """v = 1/2 (W32 - W23, W13 - W31, W21 - W12)"""
    W = np.asarray(W, dtype=np.float64)
    return 0.5 * np.array([W[2, 1] - W[1, 2], W[0, 2] - W[2, 0], W[1, 0] - W[0, 1]])


def rot_angle(R):
    """rotation angle in rad, atan2(|v|, (tr R - 1)/2) (accurate for small and large angles)"""
    R = np.asarray(R, dtype=np.float64)
    return math.atan2(float(np.linalg.norm(vee_asym(R))), (float(np.trace(R)) - 1.0) / 2.0)


def rot_angles(Rs):
    Rs = np.asarray(Rs, dtype=np.float64)
    v = 0.5 * np.stack([Rs[:, 2, 1] - Rs[:, 1, 2], Rs[:, 0, 2] - Rs[:, 2, 0], Rs[:, 1, 0] - Rs[:, 0, 1]], axis=1)
    return np.arctan2(np.linalg.norm(v, axis=1), (np.trace(Rs, axis1=1, axis2=2) - 1.0) / 2.0)


def sang(W, u):
    """plan §4.2 drift_yaw: signed angle of W about the unit axis u, atan2(v.u, (tr W - 1)/2) (rad)"""
    return math.atan2(float(vee_asym(W) @ u), (float(np.trace(W)) - 1.0) / 2.0)


def proj_so3(M):
    """nearest rotation (SVD, determinant fix)"""
    U, _, Vt = np.linalg.svd(np.asarray(M, dtype=np.float64))
    S = np.eye(3)
    S[2, 2] = np.sign(np.linalg.det(U @ Vt)) or 1.0
    return U @ S @ Vt


def rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0, 0], [0, c, -s], [0, s, c]])


def rot_y3(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1.0, 0], [-s, 0, c]])


def make_pose(R, C):
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = C
    return M


# ---------------------------------------------------------------------------------------------- sRGB (IEC 61966-2-1)
def srgb_decode_u8(img):
    """uint8 sRGB -> linear light float64 in [0, 1]"""
    c = np.asarray(img, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb_encode_u8(lin):
    """linear light in [0, 1] -> uint8 sRGB, np.rint (round half to even) (plan §4.1)"""
    L = np.clip(np.asarray(lin, dtype=np.float64), 0.0, 1.0)
    c = np.where(L <= 0.0031308, 12.92 * L, 1.055 * np.power(L, 1.0 / 2.4) - 0.055)
    return np.clip(np.rint(c * 255.0), 0, 255).astype(np.uint8)


# ------------------------------------------------------------------------------- alignment (plan §4.7 #1, §5.2)
ALIGN_COLLINEAR_RATIO = 1e-3          # plan §4.7 #1: second singular value >= 1e-3 * first -> not collinear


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


def align_se3(P, Q):
    """plan §4.7 #1 / §5.2: rigid A (4x4) with A . P_j ~ Q_j (maps the map frame onto ground truth), no scale.
    P, Q: (n, 4, 4) c2w. Returns (A, info)."""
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
    """plan §5.3: ATE_trans (cm), ATE_rot (deg) after A = align_se3(P, Q); RPE over consecutive pairs (no alignment)"""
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


# ----------------------------------------------------------------------------------------------- input hash
def input_hash(cond_dir, arm, seed_machine, seed_sampling):
    """plan §7.1: sha256(canonical JSON of [(relative path, file sha256)] for transforms.json, sparse_pc.ply and every
    TRAINING image/depth file (paths as written in transforms.json, resolved against the condition dir), arm, both seeds).
    Canonical JSON = sort_keys, separators (',', ':'); file list sorted by path. Returns (hex, record)."""
    tf = read_json(os.path.join(cond_dir, "transforms.json"))
    train = set(tf["train_filenames"])
    files = {"transforms.json": sha256_file(os.path.join(cond_dir, "transforms.json")),
             tf["ply_file_path"]: sha256_file(os.path.join(cond_dir, tf["ply_file_path"]))}
    for fr in tf["frames"]:
        if fr["file_path"] in train:
            for key in ("file_path", "depth_file_path"):
                files[fr[key]] = sha256_file(os.path.join(cond_dir, fr[key]))
    rec = {"files": sorted([p, s] for p, s in files.items()), "arm": arm, "seeds": [int(seed_machine), int(seed_sampling)]}
    return sha256_bytes(canon_json(rec).encode()), rec


# ------------------------------------------------------------------------------------------- locks / scene load
def write_lock(lock_path, files, extra=None):
    """lock = sha256 of the given files + scripts + host/time; written read-only"""
    rec = {"files": {os.path.basename(f): sha256_file(f) for f in files}, "scripts_sha256": script_hashes(),
           "host": host(), "created": now_iso()}
    rec.update(extra or {})
    if os.path.exists(lock_path):
        raise FileExistsError(lock_path)
    return write_json(lock_path, rec, readonly=True)


def verify_lock(lock_path, files):
    lk = read_json(lock_path)
    bad = []
    for f in files:
        b = os.path.basename(f)
        if lk["files"].get(b) != sha256_file(f):
            bad.append(b)
    if bad:
        raise RuntimeError("LOCK MISMATCH %s: %s" % (lock_path, bad))
    return lk


SPLIT_FILES = ("split.json", "SPLIT_v2.txt", "views.json")


def load_scene(scene):
    """split.json after verifying split.lock.json (plan §2.3: every reader re-checks the lock). Adds numpy arrays."""
    files = [P(scene, f) for f in SPLIT_FILES]
    verify_lock(P(scene, "split.lock.json"), files)
    S = read_json(P(scene, "split.json"))
    fr = S["frames"]
    S["by_split"] = {s: [f for f in fr if f["split"] == s] for s in ("train", "val", "test")}
    S["c2w_all"] = np.array([f["c2w_cv"] for f in fr], dtype=np.float64)
    S["train_idx"] = [f["i"] for f in S["by_split"]["train"]]
    S["c2w_train"] = S["c2w_all"][S["train_idx"]]
    S["split_lock_sha256"] = sha256_file(P(scene, "split.lock.json"))
    return S


def load_norm(scene, S=None):
    """norm.json, checked against the current split.lock sha256 and its own recorded hex of T"""
    N = read_json(P(scene, "norm.json"))
    S = S or load_scene(scene)
    if N["split_lock_sha256"] != S["split_lock_sha256"]:
        raise RuntimeError("norm.json was computed for another split lock")
    names = [f["rgb"] for f in S["by_split"]["train"]]
    if N["train_rgb"] != names or N["train_list_sha256"] != sha256_bytes(canon_json(names).encode()):
        raise RuntimeError("norm.json training list differs from split.json")
    T = np.array(N["T"], dtype=np.float32)
    if T.tobytes().hex() != N["T_float32_hex"]:
        raise RuntimeError("norm.json T does not match its float32 hex")
    N["T_f32"] = T
    if float(N["scale_repr"]) != N["scale"]:
        raise RuntimeError("norm.json scale repr mismatch")
    return N


def load_levels(scene):
    L = read_json(P(scene, "levels.json"))
    lk = read_json(P(scene, "levels.lock.json"))
    if lk["files"].get("levels.json") != sha256_file(P(scene, "levels.json")):
        raise RuntimeError("levels.json does not match levels.lock.json")
    return L


def load_levels_v2(scene):
    """plan revision V2: data/<scene>/levels_v2.json verified against levels_v2.lock.json and against REPLICA_LEVELS_V2"""
    L = read_json(P(scene, LEVELS_V2_JSON))
    lk = read_json(P(scene, LEVELS_V2_LOCK))
    if lk["files"].get(LEVELS_V2_JSON) != sha256_file(P(scene, LEVELS_V2_JSON)):
        raise RuntimeError("levels_v2.json does not match levels_v2.lock.json")
    if sorted(L.get("kinds", {})) != sorted(REPLICA_KINDS):
        raise RuntimeError("levels_v2.json kinds %s != %s" % (sorted(L.get("kinds", {})), sorted(REPLICA_KINDS)))
    for kind in REPLICA_KINDS:
        if [float(x) for x in L["kinds"][kind]["levels"]] != [float(x) for x in REPLICA_LEVELS_V2[kind]]:
            raise RuntimeError("levels_v2.json %s levels differ from REPLICA_LEVELS_V2" % kind)
    return L


def frame_path(scene, rel):
    """absolute path of a clean frame file ('rgb/x.png' or 'depth/x.png') in data/<scene>/frames/"""
    return os.path.join(scene_dir(scene), "frames", rel)


def read_rgb(path):
    """uint8 RGB [H, W, 3] via cv2 (BGR -> RGB)"""
    import cv2
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im is None or im.ndim != 3 or im.shape[2] != 3 or im.dtype != np.uint8:
        raise RuntimeError("bad RGB image %s" % path)
    return np.ascontiguousarray(im[:, :, ::-1])


def read_depth_u16(path):
    import cv2
    d = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if d is None or d.ndim != 2 or d.dtype != np.uint16:
        raise RuntimeError("bad depth image %s" % path)
    return d


def write_rgb_png(path, rgb):
    import cv2
    if not cv2.imwrite(path, np.ascontiguousarray(np.asarray(rgb, dtype=np.uint8)[:, :, ::-1])):
        raise RuntimeError("cv2.imwrite failed: %s" % path)


def intr_K(intr):
    return np.array([[intr["fx"], 0.0, intr["cx"]], [0.0, intr["fy"], intr["cy"]], [0.0, 0.0, 1.0]])


def mode_str(path):
    return stat.filemode(os.lstat(path).st_mode)
