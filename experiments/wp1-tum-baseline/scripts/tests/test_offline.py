#!/usr/bin/env python
"""Offline (CPU, read-only) tests for WP1 (EXPERIMENT_PLAN §12 item 12): D03, the §6.2 depth metrics, the §6.3 alignment hook,
association/split/PLY helpers, the D04 machinery INCLUDING its negative controls on a synthetic scene, the plugin tests T1-T7
(T8 needs the installed plugin and is run after B0/B0b; reported as PENDING, never as PASS), and wrapper consistency.
Adapted (copied, then changed) from /home/ryan/ws/vamr/nerfstudio/scripts/tests/test_offline.py
(sha256 b0ade6ef7aa7b09545504f5d5878a9fd72b98d3e89c130a06edcc21179c0ea2f); that file is not touched.
Run: conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1; PYTHONDONTWRITEBYTECODE=1 python scripts/tests/test_offline.py </dev/null
No GPU (CUDA_VISIBLE_DEVICES is cleared below), nothing written outside a temporary directory.
"""
import math
import os
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

os.environ["CUDA_VISIBLE_DEVICES"] = ""            # CPU only
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, os.path.join(SCRIPTS, "ns_wp1_plugin"))
import numpy as np  # noqa: E402

import collect_run as cr  # noqa: E402
import tum_lib as t  # noqa: E402

fails, pending = [], []
TMP = tempfile.mkdtemp(prefix="wp1_offline_")


def ok(name, cond, info=""):
    cond = bool(cond)
    print(("PASS " if cond else "FAIL ") + name + ((" | " + str(info)) if info != "" else ""))
    if not cond:
        fails.append(name)


def raises(fn, exc=Exception):
    try:
        fn()
    except exc as e:
        return True, repr(e)[:160]
    except Exception as e:      # wrong exception type
        return False, "wrong exception " + repr(e)[:160]
    return False, "no exception"


# ============================================================================ 1. wrapper whitelist / profiles / DP args
ok("extra empty", cr.parse_extra([]) == {})
ok("extra M0", cr.parse_extra(["--max-num-iterations", "1000"]) == {"max-num-iterations": 1000})
for bad in (["--pipeline.model.depth-lambda", "0.5"], ["--max-num-iterations"], ["--max-num-iterations", "10", "--max-num-iterations", "20"],
            ["--max-num-iterations", "-5"], ["--pipeline.model.camera-optimizer.mode", "SO3xR3"], ["nerfstudio-data"]):
    r, info = raises(lambda: cr.parse_extra(bad), ValueError)
    ok("extra rejects %s" % bad, r, info)
for run, (m, ex) in cr.PROFILES.items():
    flat = [x for k, v in ex.items() for x in ("--" + k, str(v))]
    ok("profile %s parses, method known" % run, cr.parse_extra(flat) == ex and m in cr.METHODS)
sh_txt = open(os.path.join(SCRIPTS, "20_run_ns.sh")).read()
m = re.search(r"^DP_ARGS=\((.*)\)$", sh_txt, re.M)
ok("20_run_ns.sh DP_ARGS == collect_run.DP_ARGS", m is not None and m.group(1).split() == cr.DP_ARGS, m.group(1) if m else None)
ok("DP_ARGS frozen values (plan §3)", cr.DP_ARGS == ["nerfstudio-data", "--data", "data/tum_ns/fr3_long_office_household_s10",
                                                    "--depth-unit-scale-factor", "0.0002", "--downscale-factor", "1"])
ok("12_check uses collect_run.DP_ARGS", "DP_ARGS = cr.DP_ARGS" in open(os.path.join(SCRIPTS, "12_check_ns_dataparser.py")).read())

# ============================================================================ 2. D03 known answers (plan §4)
for name, good, info in t.d03_known_answer_checks():
    ok("D03 " + name, good, info)
ok("D03 frozen GL flip", np.array_equal(t.GL_FLIP, np.diag([1.0, -1.0, -1.0, 1.0])))

# ============================================================================ 3. association (associate.py semantics)
def associate_ref(a, b, max_dt):
    """literal re-implementation of TUM associate.py (offset 0) for comparison"""
    pm = [(abs(x - y), i, j) for i, x in enumerate(a) for j, y in enumerate(b) if abs(x - y) < max_dt]
    pm.sort()
    ua, ub, out = set(), set(), []
    for _, i, j in pm:
        if i in ua or j in ub:
            continue
        ua.add(i); ub.add(j); out.append((i, j))
    return sorted(out)


rng = np.random.default_rng(3)
for trial in range(5):
    a = np.sort(rng.uniform(0, 10, 300)).tolist()
    b = np.sort(rng.uniform(0, 10, 330)).tolist()
    got = [(i, j) for i, j, _ in t.associate_one_to_one(a, b, 0.02)]
    ok("association == associate.py reference (trial %d, %d pairs)" % (trial, len(got)), got == associate_ref(a, b, 0.02))
got = t.associate_one_to_one([1.0, 1.01], [1.005], 0.02)
ok("association one-to-one: conflicting pair resolved by |dt| then index", [(i, j) for i, j, _ in got] == [(0, 0)], got)
ok("association strict < max_dt", t.associate_one_to_one([1.0], [1.02], 0.02) == [] and len(t.associate_one_to_one([1.0], [1.0199], 0.02)) == 1)
ok("association dt sign = b - a", abs(t.associate_one_to_one([1.0], [1.01], 0.02)[0][2] - 0.01) < 1e-12)

# ============================================================================ 4. selection / split (plan §3)
ok("select step 10", t.select_indices(2486) == list(range(0, 2486, 10)) and len(t.select_indices(2486)) == 249)
sA = t.split_A(249)
ok("split A: test = i % 8 == 0, count ceil(249/8)=32", sA.count("test") == 32 and all((x == "test") == (i % 8 == 0) for i, x in enumerate(sA)))
sB = t.split_B(249)
lo, hi = math.floor(0.45 * 249 + 0.5), math.floor(0.55 * 249 + 0.5)
ok("split B contiguous [round(.45N), round(.55N))", [i for i, x in enumerate(sB) if x == "test"] == list(range(lo, hi)), (lo, hi))

# ============================================================================ 5. voxel / cap / PLY
xyz = np.array([[0.001, 0.001, 0.001], [0.019, 0.001, 0.001], [0.021, 0, 0], [-0.001, 0, 0]])
rgb = np.array([[0, 0, 0], [1, 1, 1], [10, 20, 30], [255, 255, 255]], np.uint8)
vx, vc, cnt = t.voxel_downsample_mean(xyz, rgb, 0.02)
ok("voxel: keys floor(x/0.02), np.unique order, mean xyz, round-half-up colour",
   cnt.tolist() == [1, 2, 1] and np.allclose(vx[1], [0.01, 0.001, 0.001]) and vc[1].tolist() == [1, 1, 1] and vc[0].tolist() == [255, 255, 255]
   and vc[2].tolist() == [10, 20, 30], (cnt.tolist(), vc.tolist()))
_, half, _ = t.voxel_downsample_mean(np.zeros((2, 3)), np.array([[0, 0, 0], [1, 3, 5]], np.uint8), 0.02)
ok("voxel colour 0.5 rounds up", half[0].tolist() == [1, 2, 3], half.tolist())
big = np.arange(30).reshape(10, 3).astype(float)
c1 = t.cap_points(big, big.astype(np.uint8), 4, 0)
c2 = t.cap_points(big, big.astype(np.uint8), 4, 0)
ok("cap: rng(0) without replacement, index-sorted, reproducible", c1[2] and np.array_equal(c1[0], c2[0]) and len(c1[0]) == 4
   and (np.diff(c1[0][:, 0]) > 0).all())
ok("cap not applied when small", t.cap_points(big, big, 100, 0)[2] is False)
pts = np.random.default_rng(0).normal(size=(500, 3)).astype(np.float32)
cols = np.random.default_rng(1).integers(0, 256, size=(500, 3)).astype(np.uint8)
p1, p2 = os.path.join(TMP, "a.ply"), os.path.join(TMP, "b.ply")
t.write_ply(p1, pts, cols)
t.write_ply(p2, pts, cols)
rx, rc = t.read_ply(p1)
ok("PLY write/read round trip, byte-identical rewrite", np.array_equal(rx, pts) and np.array_equal(rc, cols) and t.sha256_file(p1) == t.sha256_file(p2))
try:
    import open3d as o3d
    pc = o3d.io.read_point_cloud(p1)
    o3c = (np.asarray(pc.colors) * 255).astype(np.uint8)
    ok("open3d reads our PLY (as nerfstudio does): points equal, colours within 1 level",
       np.allclose(np.asarray(pc.points), pts, atol=1e-6) and np.abs(o3c.astype(int) - cols.astype(int)).max() <= 1,
       "max colour diff %d" % np.abs(o3c.astype(int) - cols.astype(int)).max())
except ImportError as e:
    ok("open3d import", False, e)


# ============================================================================ 6. synthetic RGB-D scene for D04
def render_box_scene(c2w, intr=t.INTR):
    """depth (uint16, 5000/m) of a room [-3,3]x[-3,3]x[0,3] with a cube [-0.4,0.4]x[1.0,1.8]x[0,0.8], OpenCV camera"""
    h, w = intr["h"], intr["w"]
    uu, vv = np.meshgrid(np.arange(w), np.arange(h))
    dcam = np.stack([(uu - intr["cx"]) / intr["fx"], (vv - intr["cy"]) / intr["fy"], np.ones_like(uu, float)], -1).reshape(-1, 3)
    R, o = c2w[:3, :3], c2w[:3, 3]
    d = dcam @ R.T                                   # world direction with camera-z component 1 -> t == z depth
    tbest = np.full(len(d), np.inf)
    lo_r, hi_r = np.array([-3, -3, 0.0]), np.array([3, 3, 3.0])
    with np.errstate(divide="ignore", invalid="ignore"):
        for ax in range(3):                          # room walls (inside)
            for bound in (lo_r[ax], hi_r[ax]):
                tt = (bound - o[ax]) / d[:, ax]
                tt[~(tt > 0)] = np.inf
                tbest = np.minimum(tbest, tt)
        lo_c, hi_c = np.array([-0.4, 1.0, 0.0]), np.array([0.4, 1.8, 0.8])
        t1, t2 = (lo_c - o) / d, (hi_c - o) / d
        tn, tf_ = np.nanmax(np.minimum(t1, t2), 1), np.nanmin(np.maximum(t1, t2), 1)
        hit = (tn <= tf_) & (tn > 0)
        tbest[hit] = np.minimum(tbest[hit], tn[hit])
    z = tbest.reshape(h, w)
    z[~np.isfinite(z)] = 0
    return np.clip(np.rint(z * t.DEPTH_PNG_PER_METRE), 0, 65535).astype(np.uint16)


def look_at(eye, target):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    zc = target - eye; zc /= np.linalg.norm(zc)
    up = np.array([0, 0, 1.0])
    xc = np.cross(zc, -up); xc /= np.linalg.norm(xc)          # OpenCV: x right, y down, z forward
    yc = np.cross(zc, xc)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = xc, yc, zc, eye
    return M


poses = [look_at([2.2 * math.cos(a), 2.2 * math.sin(a) - 0.5, 1.4], [0, 1.4, 0.5]) for a in np.radians([200, 230, 255, 280, 305, 330])]
deps = [render_box_scene(P) for P in poses]
ok("synthetic look_at poses are rotations", all(t.rotation_defect(P[:3, :3])[0] < 1e-9 for P in poses))
pairs, pinfo = t.find_d04_pairs(np.array(poses), lambda k: deps[k] / t.DEPTH_PNG_PER_METRE)
ok("D04 pair search finds 3 ordered pairs on the synthetic scene", len(pairs) == 3 and len({(p["i"], p["j"]) for p in pairs}) == 3,
   [(p["i"], p["j"], round(p["dist_m"], 2), round(p["angle_deg"], 1), round(p["overlap"], 2)) for p in pairs])
ok("D04 ties broken by smaller i then j (ordered pairs, plan §4)", all((-a_["dist_m"], a_["i"], a_["j"]) <= (-b_["dist_m"], b_["i"], b_["j"])
                                                                     for a_, b_ in zip(pairs, pairs[1:])))
ok("D04 pairs sorted by distance, all within geometric limits",
   all(1.0 <= p["dist_m"] <= 3.0 and 20 <= p["angle_deg"] <= 60 and p["overlap"] >= 0.3 for p in pairs)
   and [p["dist_m"] for p in pairs] == sorted([p["dist_m"] for p in pairs], reverse=True))
posr = [t.pair_consistency(deps[p["i"]] / 5000.0, deps[p["j"]] / 5000.0, poses[p["i"]], poses[p["j"]]) for p in pairs]
negr = [t.d04_negative_controls(deps[p["i"]], deps[p["j"]], poses[p["i"]], poses[p["j"]]) for p in pairs]
rec = t.d04_record(pairs, posr, negr)
fmt = lambda r: (r["n"], None if r["median"] is None else round(r["median"], 4), None if r["p90"] is None else round(r["p90"], 4))
ok("D04 record: executed_ok on the synthetic scene (3 pairs, non-empty positives)", rec["record_only"] and rec["executed_ok"])
ok("D04 occlusion-aware measurement is the not-occluded subset of the in-view points",
   all(r["n"] <= r["n_in_view_j"] and r["v0_all_in_view"]["n"] == r["n_in_view_j"] for r in posr))
ok("D04 correct pipeline within 2 cm / 5 cm on the occlusion-aware measurement (synthetic)",
   rec["rule_occlusion_aware_draft"]["positive_ok"], [fmt(r) for r in posr])
ok("D04 room pairs: n1/n2 have no correspondence (empty), reported as such",
   all(x["n1_gl_as_cv"]["empty_overlap"] and x["n2_depth_unit_1000"]["empty_overlap"] for x in negr))
# why R1 dropped the occlusion-aware gate: the 5 deg control is not reliably caught (points pushed behind surfaces are removed)
ok("D04 (documents R1) occlusion-aware draft rule does NOT detect n3 on all pairs", rec["rule_occlusion_aware_draft"]["n3_detected"] is False,
   [fmt(x["n3_rot5deg"]) for x in negr])
ok("D04 (documents R1) plan-v0 rule fails on correct synthetic data (empty n1/n2 not detected)", rec["rule_plan_v0"]["pass"] is False)
ok("D04 option-2 record: 5 deg control would fail the positive gate on >= 1 pair", rec["n3_rejected_by_positive_gate_any_pair"],
   rec["n3_rejected_by_positive_gate_per_pair"])
ok("D04 option-2 record is False when the 'control' is the correct pipeline",
   t.d04_n3_rejected_any_pair([{"n3_rot5deg": r} for r in posr])[0] is False)
# parallel near-wall pair (angle 0 deg, OUTSIDE the plan's 20-60 deg pair limits): n1/n2 are NOT detectable at all
P1 = look_at([2.3, -0.15, 1.4], [3.0, -0.15, 1.4]); P2 = look_at([2.3, 0.15, 1.4], [3.0, 0.15, 1.4])
D1, D2 = render_box_scene(P1), render_box_scene(P2)
nn = t.d04_negative_controls(D1, D2, P1, P2)
ok("D04 parallel pair (outside plan limits): n1/n2 not detectable (small finite median)",
   nn["n1_gl_as_cv"]["median"] is not None and nn["n1_gl_as_cv"]["median"] < 0.02 and nn["n2_depth_unit_1000"]["median"] < 0.02,
   {k: fmt(nn[k]) for k in nn})
e_ = t.nn_distance_stats(np.zeros((0, 3)), np.ones((3, 3)))
ok("D04 empty overlap -> median None + flag (no Infinity/NaN)", e_["median"] is None and e_["empty_overlap"] is True)
ok("D04 executed_ok is False with an empty positive", t.d04_record(pairs, [dict(e_, v0_all_in_view=e_)] * 3, negr)["executed_ok"] is False)
ok("D04 executed_ok is False with fewer than 3 pairs", t.d04_record(pairs[:2], posr[:2], negr[:2])["executed_ok"] is False)
ok("D04 n3 with empty overlap does not count as rejected", t.d04_n3_rejected_any_pair([{"n3_rot5deg": dict(e_, v0_all_in_view=e_)}])[0] is False)

# init point cloud on the synthetic scene: every point lies on a scene surface, build is deterministic
rgbs = [np.full((480, 640, 3), 100 + k, np.uint8) for k in range(len(poses))]
b1 = t.build_init_points(zip(rgbs, deps, poses))
b2 = t.build_init_points(zip(rgbs, deps, poses))
ok("build_init_points deterministic", np.array_equal(b1["xyz"], b2["xyz"]) and np.array_equal(b1["rgb"], b2["rgb"]), (b1["n_raw_points"], b1["n_final"]))
X = b1["xyz"]
dist_room = np.minimum.reduce([np.abs(X[:, 0] + 3), np.abs(X[:, 0] - 3), np.abs(X[:, 1] + 3), np.abs(X[:, 1] - 3), np.abs(X[:, 2]), np.abs(X[:, 2] - 3)])
inside_cube_shell = (np.abs(X[:, 0]) <= 0.41) & (X[:, 1] >= 0.99) & (X[:, 1] <= 1.81) & (X[:, 2] <= 0.81)
ok("init points lie on scene surfaces (voxel mean within 2 cm)", ((dist_room < 0.02) | inside_cube_shell).mean() > 0.99)

# ============================================================================ 7. depth metrics known answers (plan §6.2)
g = np.full((4, 5), 2.0)
al = np.ones_like(g)
m1 = t.depth_frame_metrics(1.1 * g, g, al)
ok("p = 1.1 g -> AbsRel 0.1, delta 1.0", abs(m1["AbsRel"] - 0.1) < 1e-12 and m1["delta125"] == 1.0, m1["AbsRel"])
m2 = t.depth_frame_metrics(g + 0.5, g, al)
ok("p = g + 0.5 -> L1 = RMSE = 0.5", abs(m2["L1"] - 0.5) < 1e-12 and abs(m2["RMSE"] - 0.5) < 1e-12)
m3 = t.depth_frame_metrics(2 * g, g, al)
ok("p = 2 g -> AbsRel 1.0, delta 0", abs(m3["AbsRel"] - 1.0) < 1e-12 and m3["delta125"] == 0.0)
gm = np.array([[0.0, 0.05, 5.01, 0.1, 5.0], [1, 1, 1, 1, 1.0]])
am = np.array([[1, 1, 1, 1, 1], [0.49, 0.5, 1, 1, np.nan]])
pm = gm.copy(); pm[1, 2] = np.nan
mm = t.depth_frame_metrics(pm, gm, am)
ok("masks: GT 0 / 0.05,5.01 out of range / alpha 0.49 + NaN masked, 0.5 kept / non-finite pred, exact fractions",
   mm["frac_gt_invalid"] == 0.1 and mm["frac_out_of_range"] == 0.2 and mm["frac_alpha_masked"] == 0.2
   and mm["frac_nonfinite_pred"] == 0.1 and mm["frac_valid"] == 0.4 and mm["n_valid"] == 4
   and abs(sum(mm["frac_" + k] for k in ("gt_invalid", "out_of_range", "alpha_masked", "nonfinite_pred", "valid")) - 1) < 1e-12, mm)
m0 = t.depth_frame_metrics(g, np.zeros_like(g), al)
ok("all-invalid frame -> NaN + flagged, not 0", m0["all_invalid"] and all(math.isnan(m0[k]) for k in ("L1", "AbsRel", "RMSE", "delta125")))
mneg = t.depth_frame_metrics(-g, g, al)
ok("negative prediction counts as delta failure", mneg["delta125"] == 0.0)
fa = t.depth_frame_metrics(np.array([[1.5]]), np.array([[1.0]]), np.array([[1.0]]))          # 1 px, L1 0.5
fb = t.depth_frame_metrics(np.array([[2.0, 2.0, 2.0]]), np.array([[2.0, 2.0, 2.0]]), np.ones((1, 3)))   # 3 px, L1 0
agg = t.depth_aggregate([fa, fb, m0])
ok("aggregate: frame mean (0.25) vs pooled (0.125), all-invalid frame excluded and counted",
   abs(agg["frame_mean_L1"] - 0.25) < 1e-12 and abs(agg["pooled_L1"] - 0.125) < 1e-12 and agg["n_frames_all_invalid"] == 1
   and abs(agg["pooled_RMSE"] - math.sqrt(0.25 / 4)) < 1e-12 and abs(agg["frame_mean_RMSE"] - 0.25) < 1e-12, agg)
ok("medians recorded next to depth numbers", fa["median_gt_valid_m"] == 1.0 and fa["median_pred_valid_m"] == 1.5)

# ============================================================================ 8. alignment hook (plan §6.3)
c2w = np.eye(4); c2w[:3, :3] = t.quat_to_rot(0.1, 0.2, 0.3, 0.9); c2w[:3, 3] = [1, 2, 3]
T = t.rot_z(2.0); T[:3, 3] = [0.02, 0, 0]
ok("c2w' = T @ c2w (4x4, err < 1e-6)", np.abs(t.apply_pose_transform(c2w, T) - T @ c2w).max() < 1e-6)
ok("c2w' = T @ c2w (3x4 input)", np.abs(t.apply_pose_transform(c2w[:3], T) - (T @ c2w)[:3]).max() < 1e-6)
ok("identity transform leaves float32 pose bit-identical",
   np.array_equal(t.apply_pose_transform(c2w[:3].astype(np.float32).astype(np.float64), np.eye(4)).astype(np.float32), c2w[:3].astype(np.float32)))
import json  # noqa: E402
st = json.load(open(os.path.join(SCRIPTS, "pose_small_transform.json")))
ok("pose_small_transform.json = Rz(2 deg) + 0.02 x", np.abs(np.array(st["matrix"]) - T).max() < 1e-12)

# ============================================================================ 9. digests
root = os.path.join(TMP, "tree"); os.makedirs(root + "/sub")
open(root + "/a.txt", "w").write("a"); open(root + "/sub/b.txt", "w").write("b")
d1, f1 = t.tree_digest(root)
open(root + "/sub/b.txt", "w").write("c")
d2, _ = t.tree_digest(root)
ok("tree digest changes with content, lists all files", d1 != d2 and sorted(f1) == ["a.txt", "sub/b.txt"])
ok("writable entries listed (root, dirs, files)", set(t.tree_writable_entries(root)) == {".", "sub", "a.txt", "sub/b.txt"})
os.chmod(root + "/sub/b.txt", 0o444); os.chmod(root + "/a.txt", 0o444); os.chmod(root + "/sub", 0o555); os.chmod(root, 0o555)
ok("read-only tree has no writable entries", t.tree_writable_entries(root) == [])
os.chmod(root, 0o755); os.chmod(root + "/sub", 0o755)
os.symlink(root + "/sub", root + "/dlnk")
ok("tree digest refuses symlinked directories", raises(lambda: t.tree_digest(root), RuntimeError)[0])
os.remove(root + "/dlnk")
os.symlink(root + "/a.txt", root + "/lnk")
ok("tree digest refuses symlinks in the raw tree", raises(lambda: t.tree_digest(root), RuntimeError)[0])

# ============================================================================ 10. truck-derived tests: step-time recovery, tyro, presets
from nerfstudio.configs import base_config  # noqa: E402,F401  (import order: avoids writer<->base_config cycle)
from nerfstudio.utils import writer as W  # noqa: E402
W.GLOBAL_BUFFER.clear()
W.GLOBAL_BUFFER.update({"max_iter": 3000, "max_buffer_size": 20, "steps_per_log": 10, "events": {}})
W.EVENT_STORAGE.clear()
random.seed(0)
true_d = [random.uniform(0.01, 0.08) * (5 if k % 1000 == 0 else 1) for k in range(3000)]
logged = []
for k, d in enumerate(true_d):
    W.put_time(name=W.EventName.ITER_TRAIN_TIME, duration=d, step=k, avg_over_steps=True, update_eta=True)
    for ev in W.EVENT_STORAGE:
        if ev["name"] == W.EventName.ITER_TRAIN_TIME.value:
            logged.append(struct.unpack("f", struct.pack("f", ev["event"]))[0])
    W.EVENT_STORAGE.clear()
rec = cr.recover_step_times(logged, 20)
err = max(abs(a_ - b_) for a_, b_ in zip(rec, true_d))
ok("iter time recovery (3000 steps, float32)", len(rec) == 3000 and err < 1e-4 and abs(sum(rec) - sum(true_d)) < 1e-3, "max|err|=%.2e" % err)

import tyro  # noqa: E402
from nerfstudio.configs.method_configs import AnnotatedBaseConfigUnion, method_configs  # noqa: E402
for extra, iters in ((["--max-num-iterations", "1000"], 1000), ([], 30000)):
    c = tyro.cli(AnnotatedBaseConfigUnion, args=["splatfacto", "--vis", "tensorboard", "--output-dir", "outputs", "--experiment-name", "T",
                                                  "--timestamp", "run"] + extra + cr.DP_ARGS)
    dp = c.pipeline.datamanager.dataparser
    ok("tyro splatfacto %s + DP_ARGS" % extra, type(dp).__name__ == "NerfstudioDataParserConfig" and str(dp.data) == "data/tum_ns/fr3_long_office_household_s10"
       and dp.depth_unit_scale_factor == 0.0002 and dp.downscale_factor == 1 and dp.load_3D_points is True and dp.auto_scale_poses is True
       and dp.orientation_method == "up" and dp.center_method == "poses" and c.max_num_iterations == iters and c.method_name == "splatfacto"
       and str(c.get_base_dir()) == "outputs/T/splatfacto/run" and c.mixed_precision is False and c.machine.seed == 42
       and c.pipeline.datamanager.cache_images == "gpu" and c.pipeline.datamanager.cache_images_type == "uint8"
       and c.pipeline.model.camera_optimizer.mode == "off" and c.pipeline.model.output_depth_during_training is False)
r = method_configs["splatfacto"]
ok("splatfacto preset literals (plan §3 训练参数)", (r.max_num_iterations, r.steps_per_eval_all_images, r.steps_per_save, r.mixed_precision,
                                                 r.pipeline.model.num_downscales, r.pipeline.model.resolution_schedule, r.pipeline.model.background_color)
   == (30000, 1000, 2000, False, 2, 3000, "random"))
import inspect  # noqa: E402
from nerfstudio.models.splatfacto import SplatfactoModel, SplatfactoModelConfig  # noqa: E402
src = inspect.getsource(SplatfactoModel.populate_modules)
ok("eval background literal in splatfacto source", "0.1490" in src and "0.1647" in src and "0.2157" in src)

# ============================================================================ 11. plugin T1-T7 (T8 after install)
import torch  # noqa: E402
import ns_wp1_plugin.config as pc  # noqa: E402  (method_configs already imported above)
from ns_wp1_plugin.depth_dataset import DepthDatasetWP1, check_depth_metadata, mask_depth_range  # noqa: E402
from ns_wp1_plugin.depth_model import SplatfactoDepthModel, SplatfactoDepthModelConfig, masked_depth_l1, resize_depth_nearest  # noqa: E402

b1cfg = pc.build_config()
diff = set(cr.config_diff_keys(method_configs["splatfacto"], b1cfg))
ok("T1 config neutrality: diff keys == whitelist exactly", diff == cr.B1_T1_ALLOWED_DIFF, sorted(diff ^ cr.B1_T1_ALLOWED_DIFF) or sorted(diff))
ok("T1 depth_lambda 0.2, depth output on, method name", b1cfg.pipeline.model.depth_lambda == 0.2 and b1cfg.pipeline.model.output_depth_during_training is True
   and b1cfg.method_name == "splatfacto-depth-wp1" and pc.splatfacto_depth_wp1_spec.config.method_name == "splatfacto-depth-wp1")
ok("T1 preset not mutated", method_configs["splatfacto"].method_name == "splatfacto" and not hasattr(method_configs["splatfacto"].pipeline.model, "depth_lambda"))
ok("T1 optimizers / iterations identical", cr.flatten_config(method_configs["splatfacto"].optimizers) == cr.flatten_config(b1cfg.optimizers)
   and b1cfg.max_num_iterations == 30000)

from nerfstudio.data.scene_box import SceneBox  # noqa: E402


def make_model(cfg_cls, **kw):
    torch.manual_seed(0)
    cfg = cfg_cls(num_random=200, **kw)
    sb = SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]]))
    mdl = cfg.setup(scene_box=sb, num_train_data=4)
    mdl.train()
    return mdl


def synth(h, w, d):
    g = torch.Generator().manual_seed(1)
    outputs = {"rgb": torch.rand(h // d, w // d, 3, generator=g), "depth": torch.rand(h // d, w // d, 1, generator=g) + 0.5,
               "accumulation": torch.ones(h // d, w // d, 1), "background": torch.zeros(3)}
    batch = {"image": (torch.rand(h, w, 3, generator=g) * 255).to(torch.uint8), "image_idx": 0,
             "depth_image": torch.rand(h, w, 1, generator=g) + 0.5}
    batch["depth_image"][:3] = 0.0               # some invalid GT
    return outputs, batch


m0 = make_model(SplatfactoModelConfig)
m1 = make_model(SplatfactoDepthModelConfig, depth_lambda=0.2)
o, b = synth(48, 64, 4)                          # step 0 -> downscale 4 (resolution schedule)
L0 = m0.get_loss_dict(o, b)
L1 = m1.get_loss_dict(o, b)
ok("T2 loss keys: B1 = B0 + depth_loss", set(L1) == set(L0) | {"depth_loss"}, (sorted(L0), sorted(L1)))
ok("T2 shared loss values torch.equal", all(torch.equal(L0[k], L1[k]) for k in L0))
s0 = sum(L0.values()); s1 = sum(L1.values())
ok("T2 total = B0 total + depth_loss", torch.allclose(s1, s0 + L1["depth_loss"], rtol=0, atol=1e-7) and float(L1["depth_loss"]) > 0)
gt_small = resize_depth_nearest(b["depth_image"], (12, 16))
manual = 0.2 * (torch.abs(o["depth"] - gt_small) * (gt_small > 0)).sum() / (gt_small > 0).sum()
ok("T2 depth_loss value = 0.2 * masked L1 at render size", torch.allclose(L1["depth_loss"], manual, rtol=1e-6, atol=0))
m1z = make_model(SplatfactoDepthModelConfig, depth_lambda=0.0)
Lz = m1z.get_loss_dict(o, b)
ok("T3 lambda=0: depth_loss exactly 0, total == B0 total", float(Lz["depth_loss"]) == 0.0 and torch.equal(sum(Lz.values()), sum(L0.values())))
m1.eval()                                        # eval: downscale factor 1 -> full-size synthetic outputs
oe, be = synth(48, 64, 1)
ok("T2 eval mode: no depth_loss term (logging unchanged)", "depth_loss" not in m1.get_loss_dict(oe, be))
m1.train()

# synthetic dataset on disk for T4-T6
from PIL import Image  # noqa: E402
import cv2  # noqa: E402
from nerfstudio.cameras.cameras import Cameras, CameraType  # noqa: E402
from nerfstudio.data.dataparsers.base_dataparser import DataparserOutputs  # noqa: E402


def make_dpo(depth_values, scale, with_depth=True, n_depth=None, missing=False):
    d = tempfile.mkdtemp(dir=TMP)
    vals = np.array(depth_values, dtype=np.uint16)
    vals = vals.reshape(1, -1) if vals.ndim == 1 else vals
    h, w = vals.shape
    imgs, deps_ = [], []
    for k in range(2):
        ip = os.path.join(d, "rgb%d.png" % k)
        Image.fromarray(np.full((h, w, 3), 50 * k, np.uint8)).save(ip)
        dp_ = os.path.join(d, "depth%d.png" % k)
        if not (missing and k == 1):
            cv2.imwrite(dp_, vals)
        imgs.append(ip); deps_.append(dp_)
    from pathlib import Path
    cams = Cameras(camera_to_worlds=torch.eye(4)[None, :3].repeat(2, 1, 1), fx=1.0, fy=1.0, cx=w / 2, cy=h / 2, width=w, height=h,
                   camera_type=CameraType.PERSPECTIVE)
    md = {"depth_unit_scale_factor": t.DEPTH_UNIT_SCALE_FACTOR}
    md["depth_filenames"] = ([Path(p) for p in deps_][: (n_depth if n_depth is not None else 2)]) if with_depth else None
    return DataparserOutputs(image_filenames=[Path(p) for p in imgs], cameras=cams,
                             scene_box=SceneBox(aabb=torch.tensor([[-1.0, -1, -1], [1, 1, 1]])), dataparser_scale=scale, metadata=md)


s_ = 0.137
row = np.array([0, 250, 500, 5000, 25000, 25050])
grid = np.tile(row, (12, 2))                      # 12 x 12 (SSIM in the parent loss needs >= 11 px)
dpo = make_dpo(grid, s_)
ds = DepthDatasetWP1(dpo)
dimg = ds.get_metadata({"image_idx": 0})["depth_image"][..., 0]
want_valid = torch.tensor([False, False, True, True, True, False] * 2)
ok("T4 mask: valid = {0.1, 1, 5} m of {0, 0.05, 0.1, 1, 5, 5.01}", all(torch.equal(dimg[r] > 0, want_valid) for r in range(12)), dimg[0].tolist())
m1.step = 100000                                  # downscale factor 1
o4 = {"rgb": torch.zeros(12, 12, 3), "depth": (torch.tensor(grid, dtype=torch.float32) * 2e-4 * s_ + 0.1)[..., None],
      "accumulation": torch.ones(12, 12, 1), "background": torch.zeros(3)}
b4 = {"image": torch.zeros(12, 12, 3, dtype=torch.uint8), "image_idx": 0, "depth_image": ds.get_metadata({"image_idx": 0})["depth_image"]}
L4 = m1.get_loss_dict(o4, b4)
ok("T4 pred = gt + 0.1 -> depth_loss = 0.2 * 0.1 (rel err < 1e-6)", abs(float(L4["depth_loss"]) - 0.02) / 0.02 < 1e-6, float(L4["depth_loss"]))
m1.step = 0

hub_calls = []
real_hub = torch.hub.load
torch.hub.load = lambda *a, **k: hub_calls.append(a) or (_ for _ in ()).throw(AssertionError("torch.hub.load called"))
try:
    for nm, kw in (("depth_filenames None", dict(with_depth=False)), ("count mismatch", dict(n_depth=1)), ("file missing", dict(missing=True))):
        r_, info = raises(lambda: DepthDatasetWP1(make_dpo([5000], 1.0, **kw)), RuntimeError)
        ok("T5 fail fast: %s -> RuntimeError" % nm, r_, info)
    ok("T5 torch.hub.load (ZoeDepth) never called", hub_calls == [])
finally:
    torch.hub.load = real_hub

for sc in (1.0, 0.0731, 3.3):
    dsu = DepthDatasetWP1(make_dpo([5000, 25000, 25005, 499, 500], sc))
    dd = dsu.get_metadata({"image_idx": 0})["depth_image"][0, :, 0]
    ok("T6 units: PNG 5000 -> 1.0*s, 25000 valid, 25005/499 -> 0, 500 valid (s=%g)" % sc,
       abs(float(dd[0]) - sc) / sc < 1e-6 and abs(float(dd[1]) - 5 * sc) / (5 * sc) < 1e-6 and float(dd[2]) == 0 and float(dd[3]) == 0
       and abs(float(dd[4]) - 0.1 * sc) / (0.1 * sc) < 1e-6, dd.tolist())
ok("T6 mask_depth_range at the ends", torch.equal(mask_depth_range(torch.tensor([0.1, 5.0, 0.0999, 5.0003]) * 2, 2.0) > 0, torch.tensor([True, True, False, False])))

src_d = torch.tensor(np.random.default_rng(5).choice([0.0, 0.7, 1.3, 2.9], size=(48, 64, 1)), dtype=torch.float32)
rs = resize_depth_nearest(src_d, (12, 16))
ok("T7 nearest resize: size, values subset, no new values", tuple(rs.shape) == (12, 16, 1) and set(rs.unique().tolist()) <= set(src_d.unique().tolist()))
zero_src = torch.zeros(48, 64, 1); zero_src[0, 0] = 1.0
ok("T7 zeros stay zero (no interpolation leak)", float(resize_depth_nearest(zero_src, (12, 16)).sum()) in (0.0, 1.0))
ok("T7 masked_depth_l1 with no valid pixel -> 0, not NaN", float(masked_depth_l1(torch.ones(4, 4, 1), torch.zeros(4, 4, 1))) == 0.0)
pnan = torch.ones(4, 4, 1); pnan[0, 0] = float("nan"); gnan = torch.full((4, 4, 1), 1.5); gnan[0, 0] = 0
ok("T4 NaN prediction at an invalid-GT pixel does not poison the loss", abs(float(masked_depth_l1(pnan, gnan)) - 0.5) < 1e-7)

pending.append("T8 registration/isolation (ns-train --help lists splatfacto-depth-wp1; splatfacto --help unchanged): runs after the plugin "
               "is installed, i.e. after B0/B0b (plan §7)")

# ============================================================================ 12. stdin / cwd guards
os.chdir(cr.WS)
code = "import sys; sys.path.insert(0,'scripts'); import collect_run as c; c.require_root_and_devnull(); print('ran')"
r1 = subprocess.run([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, input="y\n")
r2 = subprocess.run([sys.executable, "-c", code], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
ok("guard refuses piped stdin", r1.returncode != 0 and "REFUSED" in r1.stdout and "ran" not in r1.stdout, r1.stdout.strip())
ok("guard accepts /dev/null", r2.returncode == 0 and "ran" in r2.stdout, r2.stdout.strip())
r3 = subprocess.run([sys.executable, "scripts/ns_runpy.py", "--stats", "/dev/null", "--", "ns-train", "--help"],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, input="y\n")
ok("ns_runpy refuses piped stdin", r3.returncode != 0 and "REFUSED" in r3.stdout, r3.stdout.strip()[-200:])
r4 = subprocess.run([sys.executable, "-c", code], cwd="/tmp", stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    universal_newlines=True, env=dict(os.environ, PYTHONPATH=SCRIPTS))
ok("guard refuses wrong cwd", r4.returncode != 0 and "REFUSED" in r4.stdout, r4.stdout.strip()[-120:])
print("INFO plugin installed:", cr.plugin_installed(), "(plan §7: installed only after B0/B0b; preflight enforces it per method)")
if cr.plugin_installed():
    ps = cr.plugin_state()
    ok("installed plugin identity: version, editable source, single entry point", ps.get("ok") is True, ps)
    e_ = cr.env_state(cr.DEPTH_METHOD)
    ok("env_state for B1: pip = lock + exactly the two plugin lines", e_["pip_ok_for_method"] and set(e_["pip_extra_lines_vs_lock"]) == cr.PLUGIN_FREEZE_LINES,
       e_["pip_extra_lines_vs_lock"])
    ok("env_state for B0 refuses once the plugin is installed", cr.env_state("splatfacto")["pip_ok_for_method"] is False)
# C19 window-mean trend check (plan §15 R2)
pts = [(s, 1.0 - s / 2000.0) for s in range(0, 1000, 10)]
w = cr.depth_loss_window_check(pts, 1000)
ok("C19 R2: decreasing loss -> ok; 10 points per window; window means exact",
   w["ok"] and w["n_early"] == 10 and w["n_late"] == 10 and abs(w["early_mean"] - (1 - 45 / 2000.0)) < 1e-12
   and abs(w["late_mean"] - (1 - 945 / 2000.0)) < 1e-12, w)
ok("C19 R2: flat loss -> not ok", not cr.depth_loss_window_check([(s, 0.5) for s in range(0, 1000, 10)], 1000)["ok"])
ok("C19 R2: increasing loss -> not ok", not cr.depth_loss_window_check([(s, s / 1000.0) for s in range(0, 1000, 10)], 1000)["ok"])
ok("C19 R2: too few points -> not ok", not cr.depth_loss_window_check([(0, 1.0), (990, 0.1)], 1000)["ok"])
ok("C19 R2: NaN in a window -> not ok", not cr.depth_loss_window_check([(s, float("nan") if s == 950 else 1 - s / 2000.0) for s in range(0, 1000, 10)], 1000)["ok"])
ok("C19 R2: one noisy early point does not decide alone",
   cr.depth_loss_window_check([(s, (0.01 if s == 0 else 1.0 - s / 2000.0)) for s in range(0, 1000, 10)], 1000)["ok"])

shutil.rmtree(TMP, ignore_errors=True)
for p in pending:
    print("PENDING " + p)
print("\n%d FAILED: %s" % (len(fails), fails) if fails else "\nALL PASS (%d pending, see above)" % len(pending))
sys.exit(1 if fails else 0)
