#!/usr/bin/env python3
"""Test of rule 23.31: Method B and the further step of drift_steps.py on errors that real sensors make.  Trajectories only: CPU, no training, no rendering.

  python -I drift_steps_test.py <bundle> bag   <a.bag> <odom.npz>            wheel odometry, transforms and laser times out of a ROS bag (plain reader)
  python -I drift_steps_test.py <bundle> wheel <name> ...                    wheel odometry as camera poses at the training frames
  python -I drift_steps_test.py <bundle> odo   <processes> <name> ...        RGB-D odometry over the whole video (Open3D 0.19.0, as in rule 23.29)
  python -I drift_steps_test.py <bundle> loc   <processes> <near|far> <name> ...   every training image localised on its own against one other image
  python -I drift_steps_test.py <bundle> run   <processes> <jsonl> <inputs> <seeds> <name> ...
  python -I drift_steps_test.py <bundle> show  <jsonl>                       the counts of the rule
inputs: accurate, rgbd, wheel, w1 .. w4 (step errors of the robots replayed), near, far (localisation), rgbd+far (both)
Recordings: the 20 of rule 23.29 and the 11 new ones.  The archives come from the internet: Python runs with -I and reads only lists, images and numbers from them."""
import bz2
import json
import math
import os
import statistics as st
import struct
import sys
import time
from collections import defaultdict
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import real_odometry as RO  # noqa: E402
import numpy as np  # noqa: E402

T, NR = RO.T, Path.home() / "wp4v4p/realdrift"
ROBOT = {"w1": "fr2_pioneer_360", "w2": "fr2_pioneer_slam", "w3": "fr2_pioneer_slam2", "w4": "fr2_pioneer_slam3"}
NEW = {"fr2_pioneer_360": 41, "fr2_pioneer_slam": 42, "fr2_pioneer_slam2": 43, "fr2_pioneer_slam3": 44, "fr1_xyz": 45, "fr1_rpy": 46, "fr3_sitting_halfsphere": 47,
       "fr3_sitting_xyz": 48, "fr2_360_hemisphere": 49, "fr2_desk_with_person": 50, "fr2_large_with_loop": 51,
       "fr3_nostructure_texture_far": 52, "fr3_sitting_rpy": 53, "fr3_walking_xyz": 54, "fr3_walking_halfsphere": 55, "fr2_metallic_sphere": 56, "fr2_metallic_sphere2": 57,
       "fr2_flowerbouquet_brownbackground": 58, "fr2_large_no_loop": 59, "fr2_360_kidnap": 60, "fr3_walking_rpy": 61}             # numbers: random streams only
RO.REC.update({n: (n[:3], NR / "seq" / n, i) for n, i in NEW.items()})
for _n in RO.REC:
    _d = sorted((NR / "dl" / _n / "raw").glob("rgbd_dataset_*"))
    if _d:
        RO.RAW.setdefault(_n, _d[0])


# ------------------------------------------------------------------------------------------------ inputs from real sensors
def bag(src, dst):
    """public description of ROS bag files, version 2.0; nothing from the file is executed"""
    def fields(b):
        d, p = {}, 0
        while p < len(b):
            n, = struct.unpack_from("<I", b, p)
            k, v = b[p + 4:p + 4 + n].split(b"=", 1)
            d[k.decode()], p = v, p + 4 + n
        return d

    def text(b, p):
        n, = struct.unpack_from("<I", b, p)
        return bytes(b[p + 4:p + 4 + n]).decode(errors="replace"), p + 4 + n

    def head(b, p):
        _, sec, ns = struct.unpack_from("<III", b, p)
        f, p = text(b, p + 12)
        return sec + 1e-9 * ns, f, p

    con, odo, tf, scan = {}, defaultdict(list), defaultdict(list), []
    with open(src, "rb") as fh:
        assert fh.readline() == b"#ROSBAG V2.0\n"
        while len(h := fh.read(4)) == 4:
            hd = fields(fh.read(struct.unpack("<I", h)[0]))
            m, = struct.unpack("<I", fh.read(4))
            op = hd["op"][0]
            if op == 7:
                con[struct.unpack("<I", hd["conn"])[0]] = (hd["topic"].decode(), fields(fh.read(m))["type"].decode())
                continue
            if op != 5:
                fh.seek(m, 1)
                continue
            data, c = fh.read(m), hd["compression"].decode()
            assert c in ("none", "bz2"), c
            data, p = memoryview(bz2.decompress(data) if c == "bz2" else data), 0
            while p + 4 <= len(data):
                n, = struct.unpack_from("<I", data, p)
                q = fields(bytes(data[p + 4:p + 4 + n]))
                p += 4 + n
                n, = struct.unpack_from("<I", data, p)
                b, p = data[p + 4:p + 4 + n], p + 4 + n
                if q["op"][0] == 7:
                    con[struct.unpack("<I", q["conn"])[0]] = (q["topic"].decode(), fields(bytes(b))["type"].decode())
                elif q["op"][0] == 2:
                    top, typ = con[struct.unpack("<I", q["conn"])[0]]
                    if typ == "nav_msgs/Odometry":
                        t, _, x = head(b, 0)
                        odo["odom " + top].append((t, *struct.unpack_from("<7d", b, text(b, x)[1])))
                    elif typ in ("tf/tfMessage", "tf2_msgs/TFMessage"):
                        x = 4
                        for _ in range(struct.unpack_from("<I", b, 0)[0]):
                            t, f, x = head(b, x)
                            ch, x = text(b, x)
                            tf["tf " + f + ">" + ch].append((t, *struct.unpack_from("<7d", b, x)))
                            x += 56
                    elif typ == "sensor_msgs/LaserScan":
                        scan.append(head(b, 0)[0])
    np.savez(dst, scan_t=np.array(scan), **{k: np.array(v) for k, v in {**odo, **tf}.items()})


def wheel(name):
    """odometry of the robot base, moved to the colour camera by the recording's own transforms, at the times of the training frames; starts at the first reference pose"""
    from scipy.spatial.transform import Rotation as Q, Slerp
    F, _ = RO.half_turns()

    def mat(v):
        M = np.tile(np.eye(4), (len(v), 1, 1))
        M[:, :3, 3], M[:, :3, :3] = v[:, 1:4], Q.from_quat(v[:, 4:8]).as_matrix()
        return M
    z = np.load(NR / "dl" / name / "odom.npz", allow_pickle=False)
    o = z["odom /pose"]
    o = o[np.unique(o[:, 0], return_index=True)[1]]
    A = np.eye(4)
    for k in ("/base_link>/laser", "/laser>/openni_camera", "/openni_camera>/openni_rgb_frame", "/openni_rgb_frame>/openni_rgb_optical_frame"):
        A = A @ mat(z["tf " + k][:1])[0]
    d = RO.folder(None, name)
    t = np.array([f["t"] for f in json.loads((d / "selection.json").read_text())["frames"] if f["train"]])
    G, _ = RO.load(d)
    M, q = mat(o), np.clip(t, o[0, 0], o[-1, 0])
    k = np.clip(np.searchsorted(o[:, 0], q), 1, len(o) - 1)
    w = ((q - o[k - 1, 0]) / (o[k, 0] - o[k - 1, 0]))[:, None]
    P = np.tile(np.eye(4), (len(q), 1, 1))
    P[:, :3, 3], P[:, :3, :3] = (1 - w) * M[k - 1, :3, 3] + w * M[k, :3, 3], Slerp(o[:, 0], Q.from_matrix(M[:, :3, :3]))(q).as_matrix()
    P = P @ A
    np.savez(d / "wheel.npz", X=G[0] @ F.inv(P[:1])[0] @ P, t=t)


def replay(G, which):
    """the robot's step errors in their real order on another path, scaled with the motion between frames (medians)"""
    F, _ = RO.half_turns()
    d = RO.folder(None, ROBOT[which])
    X0, G0 = np.load(d / "wheel.npz")["X"], RO.load(d)[0]
    size = lambda M: (np.median(np.linalg.norm(M[:, :3, 3], axis=1)), np.median(np.radians(F.rot_angle_deg(M[:, :3, :3]))))
    g0, x0, g = F.inv(G0[:-1]) @ G0[1:], F.inv(X0[:-1]) @ X0[1:], F.inv(G[:-1]) @ G[1:]
    e, a, b = F.se3_log(F.inv(g0) @ x0), size(g), size(g0)
    E = F.se3_exp(e[np.arange(len(g)) % len(e)] * np.array([a[0] / b[0]] * 3 + [a[1] / b[1]] * 3))
    X = [G[0]]
    for m, q in zip(g, E):
        X.append(X[-1] @ m @ q)
    return np.array(X)


NEAR = {"near": 0.6, "far": 1.4}                                  # wanted distance / 25 cm + angle / 15 deg of the map image


def _pairs(a):
    return RO._pairs(a)                                           # in this module, so that the processes know the new recordings


def _localise(a):
    import cv2
    import s03_10_prepare_scene as P2
    import v2_common as V
    F, _ = RO.half_turns()
    cv2.setNumThreads(1)
    name, var, ids = a
    d, raw = RO.folder(NR.parent / "odometry", name), RO.raw_folder(None, name)
    fr, rgb, dep, gt, _ = P2.associate(str(raw))
    A = [(rgb[f["i_rgb"]][0], rgb[f["i_rgb"]][2][0], dep[f["i_dep"]][2][0], np.array(P2.pose_of(gt[f["i_gt"]]), float)) for f in fr]
    assert all(T.NAME.match(q) for f in A for q in f[1:3])
    G, names = RO.load(d)
    used, at = {f["rgb"] for f in json.loads((d / "selection.json").read_text())["frames"]}, {f[1]: i for i, f in enumerate(A)}
    W = np.array([G[i] @ np.linalg.inv(A[at[q]][3]) for i, q in enumerate(names)])
    assert np.abs(W - W[0]).max() < 1e-6                          # the package keeps the frame of the motion capture
    (fx, fy, cx, cy), dist = T.CAL[RO.REC[name][0]]
    par = None
    if dist is not None:
        V.FR1_K, V.FR1_D = T.CAL[RO.REC[name][0]]
        par = P2.undist_params()
        fx, fy, cx, cy = (par["intr"][q] for q in ("fx", "fy", "cx", "cy"))
    K, orb, bf, mem = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]]), cv2.ORB_create(1000), cv2.BFMatcher(cv2.NORM_HAMMING), {}

    def points(f, depth):
        if f[1] not in mem:
            im = cv2.imread(str(raw / f[1]), cv2.IMREAD_COLOR)
            kp, des = orb.detectAndCompute(cv2.cvtColor(im if par is None else P2.undistort(im, par, False), cv2.COLOR_BGR2GRAY), None)
            mem[f[1]] = [np.array([p.pt for p in kp]).reshape(-1, 2), des, None]
        m = mem[f[1]]
        if depth and m[2] is None:
            z = cv2.imread(str(raw / f[2]), cv2.IMREAD_UNCHANGED)
            m[2] = (z if par is None else P2.undistort(z, par, True)) / (5208.0 if RO.REC[name][0] == "fr2" else 5000.0)
        return m

    P, t, free = np.array([f[3] for f in A]), np.array([f[0] for f in A]), np.array([f[1] not in used for f in A])
    out = []
    for i in ids:
        f, res, last = A[at[names[i]]], None, []
        far = np.linalg.norm(P[:, :3, 3] - f[3][:3, 3], axis=1) / 0.25 + F.rot_angle_deg(np.swapaxes(P[:, :3, :3], 1, 2) @ f[3][:3, :3]) / 15.0
        c = np.nonzero(free & (np.abs(t - f[0]) >= 0.5))[0]
        for j in c[np.argsort(np.abs(far[c] - NEAR[var]), kind="stable")]:
            if any(abs(t[j] - t[x]) < 0.2 for x in last):          # another map image, not the neighbour of the last one
                continue
            last.append(j)
            if len(last) > 5:
                break
            a_, b_ = points(f, False), points(A[j], True)
            if a_[1] is None or b_[1] is None or len(a_[1]) < 20 or len(b_[1]) < 20:
                continue
            back = {x[0].queryIdx: x[0].trainIdx for x in bf.knnMatch(a_[1], b_[1], k=1) if len(x)}
            m = [(x[0].queryIdx, x[0].trainIdx) for x in bf.knnMatch(b_[1], a_[1], k=2) if len(x) == 2 and x[0].distance < 0.8 * x[1].distance and back.get(x[0].trainIdx) == x[0].queryIdx]
            if len(m) < 12:
                continue
            u, v = b_[0][[x[0] for x in m]], a_[0][[x[1] for x in m]]
            z = b_[2][tuple(np.clip(np.round(u[:, q]).astype(int), 0, b_[2].shape[1 - q] - 1) for q in (1, 0))]
            g = (z > 0.3) & (z < 5.0)
            if g.sum() < 12:
                continue
            p = np.stack([(u[g, 0] - cx) / fx * z[g], (u[g, 1] - cy) / fy * z[g], z[g]], 1)
            cv2.setRNGSeed(int(i) + 1)
            ok, r, s, inl = cv2.solvePnPRansac(p, v[g], K, None, iterationsCount=300, reprojectionError=4.0, flags=cv2.SOLVEPNP_AP3P)
            if not ok or inl is None or len(inl) < 12:
                continue
            r, s = cv2.solvePnPRefineLM(p[inl[:, 0]], v[g][inl[:, 0]], K, None, r, s)
            M = np.eye(4)
            M[:3, :3], M[:3, 3] = cv2.Rodrigues(r)[0], s[:, 0]
            if np.isfinite(M).all():
                res = W[0] @ P[j] @ np.linalg.inv(M)
                break
        out.append((i, res))
    return out


def loc(procs, var, *names):
    F, _ = RO.half_turns()
    (NR / "loc").mkdir(exist_ok=True)
    with get_context("spawn").Pool(int(procs)) as pool:
        for name in names:
            G = RO.load(RO.folder(NR.parent / "odometry", name))[0]
            n, got = len(G), {}
            for o in pool.imap_unordered(_localise, [(name, var, list(range(b, n, 16))) for b in range(16)]):
                got.update(dict(o))
            have, X = [i for i in range(n) if got[i] is not None], np.zeros((n, 4, 4))
            if not have:                                          # every frame of the recording was selected: no image left that could be the map
                print("%-28s %-4s no image could be localised, no file written" % (name, var), flush=True)
                continue
            for i in range(n):
                lo, hi = max((h for h in have if h <= i), default=None), min((h for h in have if h >= i), default=None)
                if lo is None or hi is None or lo == hi:
                    X[i] = got[hi if lo is None else lo]
                else:                                             # no position for this image: between its neighbours
                    X[i] = got[lo] @ F.se3_exp((i - lo) / (hi - lo) * F.se3_log(F.inv(got[lo]) @ got[hi]))
            np.savez(NR / "loc" / ("%s_%s.npz" % (name, var)), X=X, found=np.array([got[i] is not None for i in range(n)]))
            c, r = 100 * np.linalg.norm(X[:, :3, 3] - G[:, :3, 3], axis=1), F.rot_angle_deg(np.swapaxes(G[:, :3, :3], 1, 2) @ X[:, :3, :3])
            print("%-28s %-4s %d images, %d without a position | cm median %.1f, 95 %% %.1f, largest %.1f, rms %.1f | deg %.2f %.2f %.2f %.2f"
                  % (name, var, n, n - len(have), np.median(c), np.quantile(c, .95), c.max(), np.sqrt((c ** 2).mean()), np.median(r), np.quantile(r, .95), r.max(), np.sqrt((r ** 2).mean())), flush=True)


# ------------------------------------------------------------------------------------------------ the test
def _errors(Y, G):
    """centre (cm) and rotation (deg) without alignment, then after the best rigid transform"""
    F, _ = RO.half_turns()
    a, b = Y[:, :3, 3], G[:, :3, 3]
    H = (a - a.mean(0)).T @ (b - b.mean(0)) / 0.25 + np.einsum("nij,nkj->ik", Y[:, :3, :3], G[:, :3, :3])
    U, _, Vt = np.linalg.svd(H)
    A = np.eye(4)
    A[:3, :3] = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
    A[:3, 3] = b.mean(0) - A[:3, :3] @ a.mean(0)
    e, f = T.err(Y, G), T.err(A @ Y, G)
    return [e["pos"], e["rot"], f["pos"], f["rot"]]


def _one(a):
    """the method sees input poses and measurements only; the reference makes the input (start, replay) and the errors"""
    import drift_steps as DS
    F, _ = RO.half_turns()
    name, kind, k = a
    d = RO.folder(NR.parent / "odometry", name)
    G, names = RO.load(d)
    e = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    X = G
    for part in kind.split("+"):                                  # rgbd+far: the localisation error of every image on top of the drifting pose
        if part == "rgbd":
            X = np.load(NR.parent / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"]
        elif part == "wheel":
            X = np.load(d / "wheel.npz")["X"]
        elif part in ROBOT:
            X = replay(G, part)
        elif part in NEAR:
            X = X @ F.inv(G) @ np.load(NR / "loc" / ("%s_%s.npz" % (name, part)))["X"]
        else:
            assert part == "accurate", part
    t = time.time()
    dec, Y, W, r = DS.decide(X, gap, loops)
    return {"name": name, "input": kind, "k": k, "frames": len(G), "gap": len(gap), "loops": len(loops), "path_m": float(np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1).sum()), "decision": dec,
            "used": r["used"], "before": r.get("before"), "after": r.get("after"), "unchanged": bool(np.array_equal(W, X)), "e_input": _errors(X, G), "e_B": _errors(Y, G), "e_new": _errors(W, G),
            "e_graph": _errors(r["graph"], G) if "graph" in r else None, "seconds": round(time.time() - t, 1)}


def run(procs, dst, kinds, seeds, *names):
    jobs = [(n, q, int(k)) for q in kinds.split(",") for n in names for k in seeds.split(",")]
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "a") as fh:
        for r in pool.imap_unordered(_one, jobs, chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()


def show(src):
    rows = {(r["name"], r["input"], r["k"]): r for r in map(json.loads, open(src))}
    kinds, names = [], []
    for n, q, _ in rows:
        kinds += [q] if q not in kinds else []
        names += [n] if n not in names else []
    f = lambda v: "%6.1f %5.2f (%5.1f %5.2f)" % tuple(v)
    med = lambda R, key: [st.median(r[key][i] for r in R) for i in range(4)]
    for q in kinds:
        print("\n%s: centre cm, rotation deg (aligned), median of the seeds; decision of Method B and use of the further step, per seed" % q)
        S = []
        for n in names:
            R = [rows[x] for x in sorted(rows) if x[:2] == (n, q)]
            if not R:
                continue
            counts = min(r["loops"] for r in R) >= 10 and (R[0]["e_input"][0] >= 2 or R[0]["e_input"][1] >= 1)
            low = {m: all(r[m][h] < r["e_input"][h] for r in R for h in (0, 1)) for m in ("e_B", "e_new")}
            hurt = {m: any(r[m][h] > r["e_input"][h] + 0.5 for r in R for h in (0, 1)) for m in ("e_B", "e_new")}
            S.append((counts, low, hurt, R))
            print("%-38s %5d loops | %s | B %s | new %s | %s | %s%s" % (n, R[0]["loops"], f(med(R, "e_input")), f(med(R, "e_B")), f(med(R, "e_new")),
                  " ".join({"returns the input": "-", "corrects jitter": "J", "corrects drift": "D"}[r["decision"]] + ("+" if r["used"] else "") for r in R),
                  "" if counts else "not counted ", "" if q == "accurate" else "B %s%s, new %s%s" % ("better" if low["e_B"] else "", " WORSE" if hurt["e_B"] else "", "better" if low["e_new"] else "", " WORSE" if hurt["e_new"] else "")))
        if q == "accurate":
            print("returned unchanged: %d of %d inputs" % (sum(r["unchanged"] for *_, R in S for r in R), sum(len(R) for *_, R in S)))
            continue
        C = [s for s in S if s[0]]
        if C:
            A = [r for *_, R in C for r in R]
            print("counted %d | better: B %d, new %d | worse: B %d, new %d | medians: input %s, B %s, new %s" % (len(C), *(sum(s[1][m] for s in C) for m in ("e_B", "e_new")), *(sum(s[2][m] for s in C) for m in ("e_B", "e_new")),
                  f(med(A, "e_input")), f(med(A, "e_B")), f(med(A, "e_new"))))


if __name__ == "__main__":
    cmd, a = sys.argv[2], sys.argv[3:]
    if cmd == "odo":
        RO._pairs = _pairs
        RO.odo(NR.parent / "odometry", *a)
    elif cmd == "wheel":
        for x in a:
            wheel(x)
    else:
        {"bag": bag, "loc": loc, "run": run, "show": show}[cmd](*a)
