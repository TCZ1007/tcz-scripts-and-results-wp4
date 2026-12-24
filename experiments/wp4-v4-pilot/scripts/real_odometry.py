#!/usr/bin/env python3
"""Rule 23.29 (post hoc, report only): Method B when the input poses come from a real RGB-D odometry instead of simulated errors.
Trajectories only: CPU, no training, no rendering.  Twenty recordings: desk, office and the 18 of rules 23.22 and 23.24.  Training frames and image
measurements (neighbouring frames, loops, seeds k4 to k6) are the stored ones, decision and corrections those of code bundle s.  The bundle refuses relative
rotations within 1e-4 rad of half a turn, which a real odometry can reach; half_turns() adds these cases (addition to the rule) and changes nothing else.

  python -I real_odometry.py <bundle> odo    <root> <processes> [<name> ...]   Open3D 0.19.0, frame to frame, every RGB-D pair except the evaluation frames
  python -I real_odometry.py <bundle> prep   <root> <name>             images and corrected depth of the fr2 recordings of 23.22 (OpenCV 5.1.0, see 23.22)
  python -I real_odometry.py <bundle> edges  <root> <name> <processes> their measurements (another process: OpenCV of the environment, as in 23.24)
  python -I real_odometry.py <bundle> selftest <root> <processes>      half_turns(): correct near half a turn, the same bits everywhere else
  python -I real_odometry.py <bundle> decide <root> <processes>        Method B and the standard pose graph for odometry, accurate poses as the check
  python -I real_odometry.py <bundle> show   <root> [<jsonl>]          the two checks, one line per recording, counts by the written criteria
The archives come from the internet: Python runs with -I and reads only lists and images from them."""
import json
import math
import os
import re
import statistics as st
import sys
import time
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import threshold_heldout_test as H  # noqa: E402
import threshold_new_scenes as T  # noqa: E402
import numpy as np  # noqa: E402

W = Path.home() / "wp4v4p"
SEEDS = (4, 5, 6)
NEW, HELD = W / "thr_new", W / "thr_heldout"
REC = {"desk": ("fr1", NEW / "ctl_fr1", 1), "office": ("fr3", NEW / "ctl_fr3", 3)}
REC.update({n: (n[:3], NEW / "seq" / n, i) for n, i in (("fr1_plant", 12), ("fr1_room", 11), ("fr1_teddy", 13), ("fr3_cabinet", 32), ("fr3_structure_texture_near", 33), ("fr3_teddy", 31))})
REC.update({n: ("fr2", None, i) for n, i in (("fr2_desk", 21), ("fr2_xyz", 22), ("fr2_dishes", 23))})                 # None: measured again, see edges
REC.update({n: (n[:3], HELD / "seq" / n, i) for n, i in (("fr2_rpy", 26), ("fr2_coke", 24), ("fr3_nostructure_texture_near_withloop", 35), ("fr1_360", 14), ("fr1_desk2", 15),
                                                       ("fr2_flowerbouquet", 25), ("fr3_structure_texture_far", 36), ("fr3_large_cabinet", 34), ("fr1_floor", 16))})
RAW = {"desk": Path.home() / "ext/raw/rgbd_dataset_freiburg1_desk", "office": Path.home() / "ext/raw/rgbd_dataset_freiburg3_long_office_household"}
SAME_FRAMES = {"desk": 501, "office": 2418}                    # ORB-SLAM3 received these numbers of pairs
CHUNK = 60                                                     # pairs per job of the odometry
SIG = np.array([0.01] * 3 + [math.radians(0.5)] * 3)           # odometry links of the standard pose graph (setting B6 of section 3)


def folder(root, name):
    return REC[name][1] or Path(root) / "meas" / name


def raw_folder(root, name):
    return RAW.get(name) or next((Path(root) / "raw" / name).glob("rgbd_dataset_*"))


def load(d):
    P = np.load(str(d / "pkg/X.npz"), allow_pickle=False)
    return P["X"].astype(np.float64), [str(x) for x in P["names"]]


def frame_list(root, name):
    """RGB-D pairs of the recording in time order, first to last training frame, without the evaluation frames"""
    import s03_10_prepare_scene as P2  # noqa: F401  (loads the generator's folder)
    import tum_lib as tl
    d, raw = folder(root, name), raw_folder(root, name)
    G, names = load(d)
    held = {f["rgb"] for f in json.loads((d / "selection.json").read_text())["frames"] if not f["train"]}
    rgb, dep = tl.read_tum_list(str(raw / "rgb.txt")), tl.read_tum_list(str(raw / "depth.txt"))
    F = sorted((rgb[i][0], rgb[i][2][0], dep[j][2][0]) for i, j, _ in tl.associate_one_to_one([r[0] for r in rgb], [x[0] for x in dep], tl.MAX_DT_DEPTH_S))
    assert all(T.NAME.match(q) for f in F for q in f[1:])
    if name in SAME_FRAMES:                                    # the pairs ORB-SLAM3 received, from its own list
        L = [l.split() for l in open(W / "data/ext_seq" / REC[name][0] / "associations.txt")]
        F = [f for f in F if f[1] in {l[1] for l in L}]
        assert len(F) == SAME_FRAMES[name] and [f[1] for f in F] == [l[1] for l in L]
    at = {f[1]: i for i, f in enumerate(F)}
    F = [f for f in F[at[names[0]]:at[names[-1]] + 1] if f[1] not in held]
    assert set(names) <= {f[1] for f in F} and F[0][1] == names[0] and F[-1][1] == names[-1]
    return F, G, names


def _pairs(a):
    """relative motion of the pairs lo .. hi - 1; every pair is independent of the others (start value: no motion)"""
    root, name, F, lo, hi = a
    import cv2
    import open3d as o3d
    import s03_10_prepare_scene as P2
    import v2_common as V
    assert o3d.__version__ == "0.19.0"
    cv2.setNumThreads(1)
    raw, fam = raw_folder(root, name), REC[name][0]
    (fx, fy, cx, cy), D = T.CAL[fam]
    par, I = None, {"fx": fx, "fy": fy, "cx": cx, "cy": cy, "w": 640, "h": 480}
    if D is not None:
        V.FR1_K, V.FR1_D = T.CAL[fam]                         # undist_params() reads these two constants
        par = P2.undist_params()
        I = par["intr"]
    K = o3d.camera.PinholeCameraIntrinsic(I["w"], I["h"], I["fx"], I["fy"], I["cx"], I["cy"])
    opt, jac = o3d.pipelines.odometry.OdometryOption(), o3d.pipelines.odometry.RGBDOdometryJacobianFromHybridTerm()

    def frame(f):
        a, b = cv2.imread(str(raw / f[1]), cv2.IMREAD_COLOR), cv2.imread(str(raw / f[2]), cv2.IMREAD_UNCHANGED)
        assert a.shape == (480, 640, 3) and b.shape == (480, 640) and b.dtype == np.uint16
        if par is not None:
            a, b = P2.undistort(a, par, False), P2.undistort(b, par, True)
        if fam == "fr2":
            b = np.round(b * (5000.0 / 5208.0)).astype(np.uint16)
        a = np.ascontiguousarray(a[:, :, ::-1])
        return o3d.geometry.RGBDImage.create_from_tum_format(o3d.geometry.Image(a), o3d.geometry.Image(np.ascontiguousarray(b)), convert_rgb_to_intensity=True)

    prev, out = frame(F[0]), []
    for f in F[1:]:
        cur = frame(f)
        ok, Z, _ = o3d.pipelines.odometry.compute_rgbd_odometry(cur, prev, K, np.eye(4), jac, opt)                # points of this frame -> frame before
        Z = np.asarray(Z, dtype=np.float64)
        out.append(Z.copy() if ok and np.isfinite(Z).all() else np.full((4, 4), np.nan))
        prev = cur
    return name, lo, np.array(out)


def odo(root, procs, *only):
    root, t0 = Path(root), time.time()
    (root / "odo").mkdir(exist_ok=True)
    todo = {n: frame_list(root, n) for n in (only or REC) if not (root / "odo" / (n + ".npz")).exists()}
    jobs = [(str(root), n, F[lo:lo + CHUNK + 1], lo, min(lo + CHUNK, len(F) - 1)) for n, (F, _, _) in todo.items() for lo in range(0, len(F) - 1, CHUNK)]
    got = {n: {} for n in todo}
    with get_context("spawn").Pool(int(procs)) as pool:
        for n, lo, Z in pool.imap_unordered(_pairs, jobs, chunksize=1):
            got[n][lo] = Z
            F, G, names = todo[n]
            if sum(map(len, got[n].values())) < len(F) - 1:
                continue
            P, M, X, failed = G[0].copy(), np.eye(4), {F[0][1]: G[0].copy()}, 0            # starts at the first training pose
            for f, Z in zip(F[1:], np.concatenate([got[n][q] for q in sorted(got[n])])):
                if np.isfinite(Z).all():
                    M = Z
                else:
                    failed += 1                                # keeps the last motion
                P = P @ M
                X[f[1]] = P.copy()
            Y = np.array([X[q] for q in names])
            np.savez(str(root / "odo" / (n + ".part.npz")), X=Y, names=np.array(names), frames=len(F), failed=failed)
            (root / "odo" / (n + ".part.npz")).rename(root / "odo" / (n + ".npz"))
            e = T.err(Y, G)
            print("%s: %d frames, %d pairs failed, input error %.1f cm %.2f deg, %.0f s after the start" % (n, len(F), failed, e["pos"], e["rot"], time.time() - t0), flush=True)


def prep(root, name):
    import shutil
    d = Path(root) / "meas" / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    shutil.copyfile(NEW / "seq" / name / "selection.json", d / "selection.json")
    H.cmd_prep(raw_folder(root, name), d, "fr2")


def edges(root, name, procs):
    """as in rule 23.24: neighbour matches, loop matches, relative poses for the three seeds"""
    import cv2
    from robust3dgs.v3 import match_v3 as MV
    assert cv2.__version__.startswith("4.10")
    procs, d = int(procs), Path(root) / "meas" / name
    cv2.setNumThreads(procs)
    X0, names, dnames, intr, K, sid = T.package(d, name, REC[name][2])
    assert np.array_equal(X0, load(NEW / "seq" / name)[0])
    (d / "gap").mkdir()
    MV.build(d / "pkg", d / "pool", name, d / "gap")
    with get_context("spawn").Pool(procs) as pool:
        np.savez(str(d / "loop_matches.npz"), **H.loop_match(pool, d, name, sid, procs))
        E = H.edges(pool, d, K, sid, len(X0), procs)
    print("%s: %d frames, %s neighbour measurements, %s loops" % (name, len(X0), "/".join(str(len(E[k][0])) for k in SEEDS), "/".join(str(len(E[k][1])) for k in SEEDS)), flush=True)


def aligned(Y, G):
    """centre RMSE in cm after the best rigid fit (extra number, no criterion uses it)"""
    a, b = Y[:, :3, 3] - Y[:, :3, 3].mean(0), G[:, :3, 3] - G[:, :3, 3].mean(0)
    U, _, Vt = np.linalg.svd(a.T @ b)
    R = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    return float(100 * np.sqrt((np.linalg.norm(a @ R.T - b, axis=1) ** 2).mean()))


USED = {"log": 0, "step": 0}                                    # how often half_turns() was needed


def half_turns():
    """the bundle's functions, and a value where they raise; where they do not, the bundle's own function is called with the same input"""
    from robust3dgs.v4p import fastpg as F, heldout_decide as HD
    if getattr(F.so3_log, "half_turns", False):
        return F, HD
    fast = F.so3_log

    def so3_log(R):
        R = np.asarray(R, dtype=np.float64)
        v = 0.5 * np.stack([R[..., 2, 1] - R[..., 1, 2], R[..., 0, 2] - R[..., 2, 0], R[..., 1, 0] - R[..., 0, 1]], -1)
        c = np.clip((np.trace(R, axis1=-2, axis2=-1) - 1.0) / 2.0, -1.0, 1.0)
        th = np.arctan2(np.linalg.norm(v, axis=-1), c)
        near = th > math.pi - 1e-4                              # the bundle's own limit
        if not np.any(near):
            return fast(R)
        USED["log"] += int(np.sum(near))
        out = np.empty(R.shape[:-1])
        out[~near] = fast(R[~near])
        q, c, v = R[near], c[near], v[near]
        A = (0.5 * (q + np.swapaxes(q, 1, 2)) - c[:, None, None] * np.eye(3)) / (1 - c)[:, None, None]                  # axis times axis
        i, n = np.argmax(np.einsum("nii->ni", A), axis=1), np.arange(len(A))
        x = A[n, :, i]
        x = x / np.linalg.norm(x, axis=1, keepdims=True)
        out[near] = x * (np.where((x * v).sum(1) < 0, -1.0, 1.0) * th[near])[:, None]
        return out

    def gauss_newton(res, x, prior, keep, iters):
        m, h = len(x), 1e-5                                     # line by line HD._gauss_newton, except for the marked line
        for _ in range(iters):
            e = res(x)
            J = np.stack([(res(x + h * np.eye(m)[a]) - res(x - h * np.eye(m)[a])) / (2 * h) for a in range(m)], 2)
            jump = 2 * h * np.abs(J[:, -3:]).max(axis=(1, 2)) * F.EDGE_SIGMA[3] > 1                                      # > 1 rad within the step: other side of half a turn
            if jump.any():
                USED["step"] += int(jump.sum())
                J[jump] = 0
            q = np.linalg.norm(e, axis=1)
            w = np.where(q > 1, 1 / np.maximum(q, 1e-12), 1.0) * keep
            step = -np.linalg.solve(np.einsum("e,eki,ekj->ij", w, J, J) + np.diag(prior), np.einsum("e,eki,ek->i", w, J, e) + prior * x)
            x = x + step
            if np.abs(step).max() < 1e-6:
                break
        return x

    so3_log.half_turns = True
    F.so3_log, HD._gauss_newton = so3_log, gauss_newton
    return F, HD


def _used():
    n = dict(USED)
    USED.update(log=0, step=0)
    return n


def _decide(a):
    """one recording, one seed: Method B and the graph see input poses and measurements only, the reference is used for the errors afterwards"""
    root, name, k = a
    F, HD = half_turns()
    d = folder(root, name)
    G, names = load(d)
    z = np.load(str(Path(root) / "odo" / (name + ".npz")), allow_pickle=False)
    assert [str(x) for x in z["names"]] == names and np.array_equal(z["X"][0], G[0])
    e = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    R = []
    for cid, X in (("clean", G), ("odometry", z["X"])):
        _used()
        dec, Y, g = HD.decide(X.copy(), gap, loops)
        r = {"half_turns": _used(), "name": name, "k": k, "input": cid, "frames": len(X), "loops": len(loops), "path_m": float(np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1).sum()), "decision": dec,
             "part": g.get("part"), "unchanged": bool(np.array_equal(Y, X)), **{q: g.get(q) for q in ("jitter_rot", "jitter_pos", "drift_rot", "drift_joint")},
             "before": T.err(X, G), "after": T.err(Y, G), "aligned": [aligned(X, G), aligned(Y, G)]}
        if cid == "odometry":
            links = [(i, i + 1, F.inv(X[i + 1]) @ X[i], SIG) for i in range(len(X) - 1)]
            S = F.solve(X, gap + loops + links, priors=(), fixed=(0,), max_iters=60)[0]
            r.update(graph=T.err(S, G), graph_aligned=aligned(S, G), graph_half_turns=_used()["log"], video_frames=int(z["frames"]), failed=int(z["failed"]))
            A, B = F.inv(G[1:]) @ G[:-1], F.inv(X[1:]) @ X[:-1]                    # motion between consecutive training frames: reference, odometry
            r["step"] = {"motion": [float(np.median(100 * np.linalg.norm(A[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(A[:, :3, :3])))],
                         "error": [float(np.median(100 * np.linalg.norm(A[:, :3, 3] - B[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(np.swapaxes(A[:, :3, :3], 1, 2) @ B[:, :3, :3])))]}
            np.savez(str(Path(root) / "out" / ("%s_k%d.npz" % (name, k))), Y=Y, graph=S)
        R.append(r)
    return R


def _same(a):
    """one stored input of the main experiment: the decision with and without half_turns()"""
    name, k, sig = a
    from robust3dgs.v4p import fastpg as F, heldout_decide as HD
    d = folder(None, name)
    G, _ = load(d)
    e = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    r = np.random.default_rng(k)
    X = G @ F.se3_exp(np.concatenate([r.normal(0, sig[0], (len(G), 3)), r.normal(0, math.radians(sig[1]), (len(G), 3))], 1))
    X = np.array([X[i] @ F.se3_exp(np.array([0, 0, 0, 0, math.radians(sig[2]) * i / len(G), 0])) for i in range(len(G))])
    one = HD.decide(X.copy(), gap, loops)
    half_turns()
    _used()
    two = HD.decide(X.copy(), gap, loops)
    return name, k, one[0], bool(one[0] == two[0] and np.array_equal(one[1], two[1]) and one[2] == two[2]), _used()


def selftest(root, procs):
    from robust3dgs.v4p import fastpg as F
    from scipy.spatial.transform import Rotation
    r = np.random.default_rng(0)
    axis = r.normal(size=(4000, 3))
    axis /= np.linalg.norm(axis, axis=1, keepdims=True)
    ang = np.concatenate([r.uniform(0, math.pi, 2000), math.pi - 10.0 ** r.uniform(-9, -4, 1999), [math.pi]])
    M = F.so3_exp(axis * ang[:, None])
    F, _ = half_turns()
    L = F.so3_log(M)
    back = np.degrees(np.linalg.norm(Rotation.from_matrix(np.swapaxes(M, 1, 2) @ Rotation.from_rotvec(L).as_matrix()).as_rotvec(), axis=1))
    print("logarithm: %d rotations, %d of them near half a turn; largest difference after the way back %.1e deg, largest difference of the angle %.1e rad" % (len(M), USED["log"], back.max(), np.abs(np.linalg.norm(L, axis=1) - ang).max()))
    jobs = [(n, k, sig) for n in ("desk", "office", "fr1_room") for k in (4, 5) for sig in ((0, 0, 0), (0.07, 7.0, 0), (0, 0, 40.0))]
    with get_context("spawn").Pool(int(procs), maxtasksperchild=1) as pool:
        for n, k, dec, same, used in pool.imap_unordered(_same, jobs, chunksize=1):
            print("%-9s k%d %-18s same bits %s, half turns used %s" % (n, k, dec, same, used), flush=True)


def decide(root, procs):
    root = Path(root)
    (root / "out").mkdir(exist_ok=True)
    jobs = [(str(root), n, k) for n in REC for k in SEEDS]
    with get_context("spawn").Pool(int(procs)) as pool:
        with open(root / "decide.part", "w") as fh:
            for R in pool.imap_unordered(_decide, jobs, chunksize=1):
                fh.write("".join(json.dumps(r) + "\n" for r in R))
                fh.flush()
                print("%s k%d decided" % (R[0]["name"], R[0]["k"]), flush=True)
    (root / "decide.part").rename(root / "decide.jsonl")


def show(root, dst=None):
    A = sorted((json.loads(l) for l in open(Path(root) / "decide.jsonl")), key=lambda r: (list(REC).index(r["name"]), r["k"]))
    if dst:
        Path(dst).write_text("".join(json.dumps(r) + "\n" for r in A))
    C, R = [r for r in A if r["input"] == "clean"], [r for r in A if r["input"] == "odometry"]
    kept = [n for n in REC if sum(r["unchanged"] for r in C if r["name"] == n) == 3]
    conv = [n for n in REC if all(r["step"]["error"][h] < r["step"]["motion"][h] for r in R if r["name"] == n for h in (0, 1))]
    print("check 1, accurate poses returned unchanged: %d of %d recordings %s" % (len(kept), len(REC), [n for n in REC if n not in kept]))
    print("check 2, odometry closer to the reference motion than standing still: %d of %d recordings %s" % (len(conv), len(REC), [n for n in REC if n not in conv]))
    med = lambda q, f: st.median(f(r) for r in q)
    pc = lambda x: "  -" if x is None else "%3.0f" % (100 * x)
    print("\n%-38s %6s %5s %6s | step error cm deg (of the motion) | input cm deg | Method B cm deg: decisions, eta [%%] jitter rot pos, drift | standard graph cm deg | aligned cm: input, B, graph" % ("recording", "frames", "path", "loops"))
    S = {}
    for n in REC:
        q = [r for r in R if r["name"] == n]
        far = lambda v: all(v(r)[h] <= r["before"][h] + 0.5 for r in q for h in ("pos", "rot"))
        low = lambda v: all(v(r)[h] < r["before"][h] for r in q for h in ("pos", "rot"))
        b, g = (lambda r: r["after"]), (lambda r: r["graph"])
        S[n] = {"counts": q[0]["loops"] >= 10 and min(r["loops"] for r in q) >= 10 and (q[0]["before"]["pos"] >= 2 or q[0]["before"]["rot"] >= 1), "B": (far(b), low(b)), "graph": (far(g), low(g)),
                "med": {t: [med(q, lambda r: v(r)[h]) for h in ("pos", "rot")] for t, v in (("input", lambda r: r["before"]), ("B", b), ("graph", g))}}
        m = S[n]["med"]
        print("%-38s %6d %4.1fm %6s | %4.2f %4.2f (%4.1f %4.1f) | %6.1f %5.2f | %6.1f %5.2f  %s  %s %s %s  %s | %6.1f %5.2f %s | %5.1f %5.1f %5.1f%s" % (
            n, q[0]["video_frames"], q[0]["path_m"], "/".join(str(r["loops"]) for r in q), *q[0]["step"]["error"], *q[0]["step"]["motion"], *m["input"], *m["B"],
            "".join({"corrects jitter": "J", "corrects drift": "D", "returns the input": "-"}[r["decision"]] for r in q), pc(q[0]["jitter_rot"]), pc(q[0]["jitter_pos"]),
            pc(None if q[0]["drift_rot"] is None else max(q[0]["drift_rot"], q[0]["drift_joint"])), "better" if S[n]["B"][1] else ("same" if all(r["unchanged"] for r in q) else ("mixed" if S[n]["B"][0] else "WORSE")),
            *m["graph"], "better" if S[n]["graph"][1] else ("mixed" if S[n]["graph"][0] else "WORSE"), q[0]["aligned"][0], med(q, lambda r: r["aligned"][1]), med(q, lambda r: r["graph_aligned"]),
            "  (%d failed)" % q[0]["failed"] if q[0]["failed"] else ""))
    N = [n for n in REC if S[n]["counts"]]
    print("\ncounted recordings (10 loops or more, input error of 2 cm or 1 deg or more): %d of %d; left out %s" % (len(N), len(REC), [n for n in REC if n not in N]))
    for t in ("B", "graph"):
        harm, good = [n for n in N if not S[n][t][0]], [n for n in N if S[n][t][1]]
        c = [not harm, 3 * len(good) >= 2 * len(N)]
        print("%-6s better in both errors and all seeds %d of %d, made worse by more than 0.5 cm or 0.5 deg %d %s -> %s" % (t, len(good), len(N), len(harm), harm, {2: "useful", 1: "partly useful", 0: "not suited"}[sum(c)]))
        print("       medians over the recordings: input %.1f cm %.2f deg -> %.1f cm %.2f deg" % (*[st.median(S[n]["med"]["input"][h] for n in N) for h in (0, 1)], *[st.median(S[n]["med"][t][h] for n in N) for h in (0, 1)]))
    none = {t: [n for n in REC if any(f(r) for r in R if r["name"] == n)] for t, f in (("B", lambda r: r["half_turns"]["log"]), ("graph", lambda r: r["graph_half_turns"]))}
    print("the bundle alone stops at half a turn and gives no output: Method B on %d %s, graph on %d %s" % (len(none["B"]), none["B"], len(none["graph"]), none["graph"]))
    harm, good = [n for n in N if n not in none["B"] and not S[n]["B"][0]], [n for n in N if n not in none["B"] and S[n]["B"][1]]
    print("       B with these counted as not better: better %d of %d, made worse %d -> %s" % (len(good), len(N), len(harm), {2: "useful", 1: "partly useful", 0: "not suited"}[(not harm) + (3 * len(good) >= 2 * len(N))]))
    for h, u in ((0, "centre"), (1, "rotation")):
        print("%s error: Method B below the graph in %d of %d recordings" % (u, sum(S[n]["med"]["B"][h] < S[n]["med"]["graph"][h] for n in N), len(N)))


if __name__ == "__main__":
    c, a = sys.argv[2], sys.argv[3:]
    if c in ("prep", "edges") and a[1] not in REC:
        raise SystemExit("unknown recording %s" % a[1])
    {"odo": odo, "prep": prep, "edges": edges, "decide": decide, "selftest": selftest, "show": show}[c](*a)
