#!/usr/bin/env python3
"""Test of rule 23.32: Method B and its three additions (real_errors.py) on recordings of another dataset, ETH3D SLAM (Schops et al., CVPR 2019; other camera, other
rooms).  Trajectories only: CPU, no training, no rendering.  Frames, images, measurements and inputs by the code of rules 23.22, 23.24, 23.29 and 23.31; the images are
undistorted already, their size and calibration come from the recording.

  python -I real_errors_test.py <bundle> unpack <name> ...                         images, depth and lists out of the archives (<recording>_mono.zip, _rgbd.zip)
  python -I real_errors_test.py <bundle> prep   <name> ...                         training frames, images, reference poses
  python -I real_errors_test.py <bundle> edges  <processes> <name> ...             measurements between images, seeds k4 to k6
  python -I real_errors_test.py <bundle> odo    <processes> <name> ...             RGB-D odometry over the whole video (Open3D 0.19.0)
  python -I real_errors_test.py <bundle> loc    <processes> <near|far> <name> ...  every training image localised on its own
  python -I real_errors_test.py <bundle> run    <processes> <jsonl> <inputs> <seeds> <name> ...
  python -I real_errors_test.py <bundle> show   <jsonl>                            the counts of the rule
Rule 23.34 (second version, real_errors_v2.py, second batch of recordings, measurements with seed k4 only: RE_SEEDS=4):
  python -I real_errors_test.py <bundle> bridge <processes> <seed> <name> ...      steps without a measurement, measured over the video frames in between
  python -I real_errors_test.py <bundle> run2   <processes> <jsonl> <inputs> <seeds> <name> ...
Rule 23.35 (third version, real_errors_v3.py: the same corrections, another scope):
  python -I real_errors_test.py <bundle> scope  <processes> <jsonl> <seed> <name> ...
  python -I real_errors_test.py <bundle> run3   <processes> <jsonl> <inputs> <seeds> <name> ...
  python -I real_errors_test.py <bundle> icl    <processes> <name> ...             Augmented ICL-NUIM (Choi et al., CVPR 2015) out of its archives, in the same format
Rule 23.36 (fourth version: the third with one more condition; "scope" prints both):
  python -I real_errors_test.py <bundle> run4   <processes> <jsonl> <inputs> <seeds> <name> ...
  python -I real_errors_test.py <bundle> rep    <processes> <name> ...             Replica as rendered for NICE-SLAM (Straub et al., 2019; Zhu et al., CVPR 2022)
  python -I real_errors_test.py <bundle> nui    <processes> <name> ...             ICL-NUIM with sensor noise (Handa et al., ICRA 2014)
Names: eth_<recording>, icl_, rep_, nui_, or any recording of drift_steps_test.py; inputs as there."""
import json
import math
import os
import re
import shutil
import statistics as st
import sys
import time
import zipfile
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import drift_steps_test as DT  # noqa: E402
import numpy as np  # noqa: E402

RO, T, H, NR = DT.RO, DT.T, DT.RO.H, DT.NR
SEEDS = tuple(int(q) for q in os.environ.get("RE_SEEDS", "4,5,6").split(","))      # the seed of the measurements hardly matters; the second batch uses k4 only
LONG = 300                                                        # a step with more video frames in between (10 s) stays open
MEMBER = re.compile(r"^[a-z0-9_]+/((rgb|depth)/\d+\.\d+\.png|(rgb|depth|associated|groundtruth|calibration)\.txt)$")
OTHER = ("eth_", "icl_", "rep_", "nui_")
SIZE = {}
for _z in sorted(q for o in OTHER for q in (NR / "dl").glob(o + "*")):
    _n = _z.name
    RO.REC[_n] = (_n, NR / "seq" / _n, 100 + sum(map(ord, _n)))                    # the number seeds the random streams only
    _c = _z / "raw" / _n[4:] / "calibration.txt"
    if _c.exists():
        RO.RAW[_n] = _c.parent
        T.CAL[_n] = (tuple(float(q) for q in _c.read_text().split()[:4]), None)


def unpack(*names):
    for n in names:
        d = NR / "dl" / n
        shutil.rmtree(d / "raw", ignore_errors=True)
        for a in ("mono.zip", "rgbd.zip"):                        # colour images, calibration, reference poses / depth images, list of pairs
            with zipfile.ZipFile(d / a) as z:
                ok = [q for q in z.namelist() if MEMBER.match(q) and q.split("/")[0] == n[4:]]
                for q in ok:
                    p = d / "raw" / q
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(z.read(q))
                print("%s %s: %d of %d entries unpacked" % (n, a, len(ok), len(z.namelist())), flush=True)


def _icl(a):
    import cv2
    zc, zd, out, part, parts = a
    C, D, bad = zipfile.ZipFile(zc), zipfile.ZipFile(zd), 0
    c, d = ({int(re.search(r"(\d+)\.(jpg|png)$", q).group(1)): q for q in z.namelist() if re.search(r"(^|/)\d+\.(jpg|png)$", q)} for z in (C, D))
    for i in sorted(set(c) & set(d))[part::parts]:
        im, z = cv2.imdecode(np.frombuffer(C.read(c[i]), np.uint8), cv2.IMREAD_COLOR), cv2.imdecode(np.frombuffer(D.read(d[i]), np.uint8), cv2.IMREAD_UNCHANGED)
        assert im.shape == (480, 640, 3) and z.shape == (480, 640) and z.dtype == np.uint16
        bad += int((z > 13000).sum())
        z = np.where(z > 13000, 0, z).astype(np.uint16) * 5       # mm -> 1/5000 m
        for q, v in (("rgb", im), ("depth", z)):
            cv2.imwrite("%s/%s/%.6f.png" % (out, q, 1e9 + i / 30), v, [cv2.IMWRITE_PNG_COMPRESSION, 1])
    return sorted(set(c) & set(d)), bad


def icl(procs, *names):
    """30 images per second, noisy depth in 1/5000 m, reference = the path the images were rendered from (blocks of five lines: numbers, camera-to-world matrix)"""
    from scipy.spatial.transform import Rotation
    for n in names:
        d, r = NR / "dl" / n, n[4:]
        raw = d / "raw" / r
        shutil.rmtree(d / "raw", ignore_errors=True)
        for q in ("rgb", "depth"):
            (raw / q).mkdir(parents=True)
        with get_context("spawn").Pool(int(procs)) as pool:
            got = pool.map(_icl, [(str(d / "color.zip"), str(d / "depth-simulated.zip"), str(raw), p, int(procs)) for p in range(int(procs))])
        ids = got[0][0]
        L = (d / "traj.txt").read_text().split("\n")
        X = np.array([[[float(v) for v in L[5 * i + 1 + h].split()] for h in range(4)] for i in range(len(L) // 5)])
        assert X.shape[1:] == (4, 4) and np.abs(X[:, :3, :3] @ X[:, :3, :3].transpose(0, 2, 1) - np.eye(3)).max() < 1e-4 and abs(len(X) - len(ids)) <= 1, (X.shape, len(ids))
        ids = [i for i in ids if i - ids[0] < len(X)]
        t = {i: "%.6f" % (1e9 + i / 30) for i in ids}
        for q in ("rgb", "depth"):
            (raw / (q + ".txt")).write_text("".join("%s %s/%s.png\n" % (t[i], q, t[i]) for i in ids))
        (raw / "groundtruth.txt").write_text("".join("%s %s\n" % (t[i], " ".join("%.9f" % v for v in (*X[i - ids[0], :3, 3], *Rotation.from_matrix(X[i - ids[0], :3, :3]).as_quat()))) for i in ids))
        (raw / "calibration.txt").write_text("525.0 525.0 319.5 239.5\n")
        print("%s: %d images, %d poses, first image %d, path %.1f m, %d depth values beyond 13 m dropped" % (n, len(ids), len(X), ids[0], np.linalg.norm(np.diff(X[:, :3, 3], axis=0), axis=1).sum(), sum(g[1] for g in got)), flush=True)


def _rep(a):
    import cv2
    src, r, out, ids = a
    with zipfile.ZipFile(src) as z:
        for i in ids:
            im, d = (cv2.imdecode(np.frombuffer(z.read("Replica/%s/results/%s%06d.%s" % (r, q, i, e)), np.uint8), cv2.IMREAD_UNCHANGED) for q, e in (("frame", "jpg"), ("depth", "png")))
            assert im.shape == (680, 1200, 3) and im.dtype == np.uint8 and d.shape == (680, 1200) and d.dtype == np.uint16, (r, i, im.shape, d.shape)
            d = np.rint(d[::2, ::2] / 6553.5 * 5000)
            im = cv2.resize(im, (600, 340), interpolation=cv2.INTER_AREA)
            assert d.max() <= 65535, (r, i, d.max())
            for q, v in (("rgb", im), ("depth", d.astype(np.uint16))):
                cv2.imwrite("%s/%s/%.6f.png" % (out, q, 1e9 + i / 30), v, [cv2.IMWRITE_PNG_COMPRESSION, 1])


def _write(n, raw, X, ids, cal):
    """the lists of the TUM format for images i (30 per second) with camera-to-world poses X"""
    from scipy.spatial.transform import Rotation
    t = ["%.6f" % (1e9 + i / 30) for i in ids]
    for q in ("rgb", "depth"):
        (raw / (q + ".txt")).write_text("".join("%s %s/%s.png\n" % (v, q, v) for v in t))
    (raw / "groundtruth.txt").write_text("".join("%s %s\n" % (v, " ".join("%.9f" % c for c in (*x[:3, 3], *Rotation.from_matrix(x[:3, :3]).as_quat()))) for v, x in zip(t, X)))
    (raw / "calibration.txt").write_text(cal + "\n")
    print("%s: %d images, path %.1f m" % (n, len(ids), np.linalg.norm(np.diff(X[:, :3, 3], axis=0), axis=1).sum()), flush=True)


def _fresh(n):
    d, raw = NR / "dl" / n, NR / "dl" / n / "raw" / n[4:]
    shutil.rmtree(d / "raw", ignore_errors=True)
    for q in ("rgb", "depth"):
        (raw / q).mkdir(parents=True)
    return raw


def rep(procs, *names):
    """camera-to-world matrices, depth in 1/6553.5 m, no noise, no missing depth; images at half their size (600 x 340), the matching takes far too long on 1200 x 680"""
    src = NR / "dl4/Replica.zip"
    with zipfile.ZipFile(src) as z:
        cam = json.loads(z.read("Replica/cam_params.json"))["camera"]
        assert (cam["w"], cam["h"], cam["fx"], cam["fy"], cam["cx"], cam["cy"], cam["scale"]) == (1200, 680, 600.0, 600.0, 599.5, 339.5, 6553.5), cam
        for n in names:
            raw = _fresh(n)
            X = np.array([[float(v) for v in q.split()] for q in z.read("Replica/%s/traj.txt" % n[4:]).decode().splitlines() if q.strip()]).reshape(-1, 4, 4)
            assert np.abs(X[:, :3, :3] @ X[:, :3, :3].transpose(0, 2, 1) - np.eye(3)).max() < 1e-4 and len(X) == 2000, X.shape
            with get_context("spawn").Pool(int(procs)) as pool:
                pool.map(_rep, [(str(src), n[4:], str(raw), list(range(len(X)))[p::int(procs)]) for p in range(int(procs))])
            _write(n, raw, X, range(len(X)), "300.0 300.0 299.5 169.5")


TURN = np.diag([1.0, -1.0, 1.0, 1.0])
NUI = {**{"lr%d" % i: ("living_room_traj%dn" % i, "livingRoom%dn.gt.freiburg" % i) for i in range(4)}, **{"of%d" % i: ("traj%dn" % i, "traj%dn.gt.freiburg" % i) for i in range(4)}}


def nui(procs, *names):
    """images i.png, depth in 1/5000 m with the noise of a sensor; the reference lists i, position, quaternion (x y z w).  The renderer's y axis points up in the camera and in
    the world (calibration with fy = -480): both are turned, so that the images are read as usual"""
    import tarfile

    from scipy.spatial.transform import Rotation
    for n in names:
        raw, (a, g) = _fresh(n), NUI[n[4:]]
        G, have = None, {"rgb": set(), "depth": set()}
        with tarfile.open(NR / "dl4" / (a + ".tar.gz"), "r:gz") as z:
            for m in z:
                v = re.fullmatch(r"(?:\./)?(rgb|depth)/(\d+)\.png", m.name)
                if v and m.isfile():
                    (raw / v[1] / ("%.6f.png" % (1e9 + int(v[2]) / 30))).write_bytes(z.extractfile(m).read())
                    have[v[1]].add(int(v[2]))
                elif m.isfile() and m.name.split("/")[-1] == g:
                    G = np.array([[float(c) for c in q.split()] for q in z.extractfile(m).read().decode().splitlines() if q.strip()])
        ids = sorted(have["rgb"] & have["depth"] & {int(v) for v in G[:, 0]})
        at = {int(q[0]): q for q in G}
        X = np.tile(np.eye(4), (len(ids), 1, 1))
        X[:, :3, 3], X[:, :3, :3] = [at[i][1:4] for i in ids], Rotation.from_quat([at[i][4:8] for i in ids]).as_matrix()
        _write(n, raw, TURN @ X @ TURN, ids, "481.20 480.00 319.50 239.50")


def prep(*names):
    """as threshold_new_scenes.prep, for undistorted images of any size"""
    import cv2
    from robust3dgs.v3 import proto as PR
    for n in names:
        raw, out = RO.RAW[n], NR / "seq" / n
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        try:
            T.cmd_list(raw, out)
        except SystemExit as e:
            print("%s: %s" % (n, e), flush=True)
            shutil.rmtree(out)
            continue
        S = json.loads((out / "selection.json").read_text())
        tr = [f for f in S["frames"] if f["train"]]
        pool, pkg, rows, shape = out / "pool", out / "pkg", [], None
        for d in (pool / "rgb", pool / "depth", pkg):
            d.mkdir(parents=True)
        for f in tr:
            a, b = (cv2.imread(str(raw / f[q]), cv2.IMREAD_UNCHANGED) for q in ("rgb", "depth"))
            shape = shape or a.shape
            assert a.dtype == np.uint8 and a.shape == shape and len(shape) == 3 and b.dtype == np.uint16 and b.shape == shape[:2], f
            for q in ("rgb", "depth"):
                shutil.copyfile(raw / f[q], pool / f[q])
            rows.append({"rgb": f["rgb"], "depth": f["depth"], "rgb_sha256": PR.sha256_file(pool / f["rgb"]), "depth_sha256": PR.sha256_file(pool / f["depth"])})
        (pool / "POOL_MANIFEST.json").write_text(json.dumps({"n": len(rows), "frames": rows}))
        np.savez(str(pkg / "X.npz"), X=np.array([f["c2w"] for f in tr], dtype=np.float64), names=np.array([f["rgb"] for f in tr]))
        (fx, fy, cx, cy), _ = T.CAL[n]
        (pkg / "transforms.json").write_text(json.dumps({"fl_x": fx, "fl_y": fy, "cx": cx, "cy": cy, "w": shape[1], "h": shape[0]}))


def edges(procs, *names):
    import cv2
    from robust3dgs.v3 import match_v3 as MV
    assert cv2.__version__.startswith("4.10")
    procs = int(procs)
    cv2.setNumThreads(procs)
    for n in names:
        d = NR / "seq" / n
        if not (d / "pkg/X.npz").exists():
            continue
        X0, _, _, _, K, sid = T.package(d, n, RO.REC[n][2])
        shutil.rmtree(d / "gap", ignore_errors=True)
        (d / "gap").mkdir()
        MV.build(d / "pkg", d / "pool", n, d / "gap")
        with get_context("spawn").Pool(procs) as pool:
            np.savez(str(d / "loop_matches.npz"), **H.loop_match(pool, d, n, sid, procs))
            H.SEEDS = SEEDS
            E = H.edges(pool, d, K, sid, len(X0), procs)
        print("%s: %d frames, %.1f m, %s neighbour measurements, %s loops" % (n, len(X0), np.linalg.norm(np.diff(X0[:, :3, 3], axis=0), axis=1).sum(),
              "/".join(str(len(E[k][0])) for k in SEEDS), "/".join(str(len(E[k][1])) for k in SEEDS)), flush=True)


def _pairs(a):
    """real_odometry._pairs for undistorted images of any size"""
    root, name, F, lo, hi = a
    if not name.startswith(OTHER):
        return RO._pairs(a)
    import cv2
    import open3d as o3d
    assert o3d.__version__ == "0.19.0"
    cv2.setNumThreads(1)
    raw, (fx, fy, cx, cy) = RO.RAW[name], T.CAL[name][0]
    opt, jac = o3d.pipelines.odometry.OdometryOption(), o3d.pipelines.odometry.RGBDOdometryJacobianFromHybridTerm()

    def frame(f):
        a, b = cv2.imread(str(raw / f[1]), cv2.IMREAD_COLOR), cv2.imread(str(raw / f[2]), cv2.IMREAD_UNCHANGED)
        a = np.ascontiguousarray(a[:, :, ::-1])
        return b.shape, o3d.geometry.RGBDImage.create_from_tum_format(o3d.geometry.Image(a), o3d.geometry.Image(np.ascontiguousarray(b)), convert_rgb_to_intensity=True)
    (h, w), prev = frame(F[0])
    K, out = o3d.camera.PinholeCameraIntrinsic(w, h, fx, fy, cx, cy), []
    for f in F[1:]:
        cur = frame(f)[1]
        ok, Z, _ = o3d.pipelines.odometry.compute_rgbd_odometry(cur, prev, K, np.eye(4), jac, opt)
        Z = np.asarray(Z, dtype=np.float64)
        out.append(Z.copy() if ok and np.isfinite(Z).all() else np.full((4, 4), np.nan))
        prev = cur
    return name, lo, np.array(out)


def _localise(a):
    return DT._localise(a)                                        # in this module, so that the processes know the recordings


def _bridge(a):
    """one step i -> i + 1 between training images: video frames 1, 2, 4 and 8 apart (and the two images themselves) measured like neighbouring training images, then the chain with the fewest links"""
    import cv2
    import real_errors_v2 as R2
    from robust3dgs.v2 import matches as M
    from robust3dgs.v3 import match_v3 as MV, proto as PR
    from robust3dgs.v4p import edges as ED
    name, i, fr, k = a
    cv2.setNumThreads(1)
    raw, fam, sid = RO.raw_folder(NR.parent / "odometry", name), RO.REC[name][0], RO.REC[name][2]
    fr = [f for f in fr if (raw / f[1]).exists() and (raw / f[2]).exists()]
    (fx, fy, cx, cy), dist = T.CAL[fam]
    par = None
    if dist is not None:
        import s03_10_prepare_scene as P2
        import v2_common as V
        V.FR1_K, V.FR1_D = T.CAL[fam]
        par = P2.undist_params()
        fx, fy, cx, cy = (par["intr"][q] for q in ("fx", "fy", "cx", "cy"))
    K, feats, depth, z, pairs, m = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]]), [], [], {}, [], len(fr)
    if m < 2:
        return name, i, None, 0, 0
    for q, f in enumerate(fr):
        im, d = cv2.imread(str(raw / f[1]), cv2.IMREAD_COLOR), cv2.imread(str(raw / f[2]), cv2.IMREAD_UNCHANGED)
        if par is not None:
            im, d = P2.undistort(im, par, False), P2.undistort(d, par, True)
        if fam == "fr2":
            d = np.round(d * (5000.0 / 5208.0)).astype(np.uint16)
        p = NR / "bridge/tmp" / ("%s_%d_%d_%d.png" % (name, i, q, os.getpid()))       # the feature code reads a file
        cv2.imwrite(str(p), im, [cv2.IMWRITE_PNG_COMPRESSION, 1])
        feats.append(M.features(str(p))[:2])
        p.unlink()
        depth.append(d)
    h, w = depth[0].shape
    for s in sorted({q for q in (1, 2, 4, 8, m - 1) if q < m}):
        for p in range(m - s):
            q = p + s
            (xa, da), (xb, db) = feats[p], feats[q]
            if da is None or db is None or len(xa) < 2 or len(xb) < 2:
                continue
            t = M.mutual_ratio_matches(da, db, PR.RATIO)
            ui, uj = xa[t[:, 0]], xb[t[:, 1]]
            if len(t) < PR.MIN_CAND:                              # too few for a measurement
                continue
            di, dj = MV.depth_at(depth[p], ui), MV.depth_at(depth[q], uj)
            c = np.nonzero(MV.valid_depth(di) & MV.valid_depth(dj))[0]
            if len(c) < PR.MIN_CAND:
                continue
            u = "%d_%d" % (p, q)
            z.update({"uvi_" + u: ui, "uvj_" + u: uj, "di_" + u: di, "dj_" + u: dj, "cand_" + u: c, "samp_" + u: MV.grid_sample(ui[c], w, h, np.random.default_rng([sid, i, p, q]))})
            pairs.append([p, q, len(t), len(c), len(z["samp_" + u])])
    z["pairs"] = np.array(pairs, dtype=np.int64).reshape(-1, 5)
    Z, links = R2.bridge(m, ED.gap_edges(z, K, sid, k)[1])
    return name, i, Z, links, m - 2


def measured(name, k, bridged=False):
    d = RO.folder(NR.parent / "odometry", name)
    e = np.load(str(d / ("edges_k%d.npz" % k)), allow_pickle=False)
    gap, loops = ([(int(i), int(j), Z) for (i, j), Z in zip(e[q + "_pairs"], e[q + "_Z"])] for q in ("gap", "loop"))
    if bridged:
        z = np.load(NR / "bridge" / ("%s_k%d.npz" % (name, k)), allow_pickle=False)
        gap = gap + [(int(i), int(i) + 1, Z) for i, Z in zip(z["i"], z["Z"])]
    return gap, loops


def bridge(procs, k, *names):
    """steps that no measurement holds -> realdrift/bridge/<name>_k<seed>.npz; the reference is read for the printed errors only"""
    import real_errors_v2 as R2
    F, _ = RO.half_turns()
    (NR / "bridge/tmp").mkdir(parents=True, exist_ok=True)
    k, jobs, G, got = int(k), [], {}, {}

    def finish(n):
        R = sorted(got[n], key=lambda r: r[0])
        ok = [r for r in R if r[1] is not None]
        np.savez(NR / "bridge" / ("%s_k%d.npz" % (n, k)), i=np.array([r[0] for r in ok], int), Z=np.array([r[1] for r in ok]).reshape(-1, 4, 4), links=np.array([r[2] for r in ok], int))
        E = np.array([F.inv(F.inv(G[n][r[0] + 1]) @ G[n][r[0]]) @ r[1] for r in ok]).reshape(-1, 4, 4)
        c, d, steps = 100 * np.linalg.norm(E[:, :3, 3], axis=1), F.rot_angle_deg(E[:, :3, :3]) if ok else [], len(G[n]) - 1
        print("%-30s %3d of %3d steps held by measurements, %3d of the other %3d bridged -> %3.0f %%%s%s" % (
            n, steps - len(R), steps, len(ok), len(R), 100 * (1 - (len(R) - len(ok)) / steps), " | video frames between two images: median %d" % np.median([r[3] for r in R]) if R else "",
            " | error of the bridges: median %.1f cm %.2f deg, largest %.1f cm %.1f deg" % (np.median(c), np.median(d), c.max(), d.max()) if ok else ""), flush=True)
    for n in names:
        G[n], tr = RO.load(RO.folder(NR.parent / "odometry", n))
        gap, loops = measured(n, k)
        todo, got[n] = R2.open_steps(len(tr), gap + loops), []
        if not todo:
            finish(n)
            continue
        fr = RO.frame_list(NR.parent / "odometry", n)[0]
        at = {f[1]: q for q, f in enumerate(fr)}
        J = [(n, i, fr[at[tr[i]]:at[tr[i + 1]] + 1], k) for i in todo]
        got[n] = [(j[1], None, 0, len(j[2]) - 2) for j in J if len(j[2]) > LONG]
        jobs += [j for j in J if len(j[2]) <= LONG]
        if len(got[n]) == len(J):
            finish(n)
    left = {n: sum(j[0] == n for j in jobs) for n in names}
    with get_context("spawn").Pool(int(procs)) as pool:
        for r in pool.imap_unordered(_bridge, jobs, chunksize=1):
            got[r[0]].append(r[1:])
            left[r[0]] -= 1
            if not left[r[0]]:
                finish(r[0])


# ------------------------------------------------------------------------------------------------ the test
def shares(name, k, loops):
    """real_errors.explained for every loop, from the stored matches"""
    import real_errors as RE
    if not loops:
        return []
    d = RO.folder(NR.parent / "odometry", name)
    z, tr = np.load(str(d / "loop_matches.npz"), allow_pickle=False), json.loads((d / "pkg/transforms.json").read_text())
    K = [tr[q] for q in ("fl_x", "fl_y", "cx", "cy")]
    return [RE.explained(i, j, Z, *(z["%s_%d_%d" % (q, i, j)] for q in ("uvi", "uvj", "di", "dj")), K) for i, j, Z in loops]


def _scope(a):
    import real_errors as RE
    import real_errors_v3 as R3
    name, k = a
    n, (gap, loops) = len(RO.load(RO.folder(NR.parent / "odometry", name))[1]), measured(name, k, True)
    ok, g = R3.scope(n, gap, [q for q, s in zip(loops, shares(name, k, loops)) if s > RE.MAJORITY])
    return {"name": name, "k": k, "images": n, "neighbours": len(gap), "loops": len(loops), "scope": bool(ok), "scope4": bool(ok and g["torn"] <= R3.TORN), **g}


def scope(procs, dst, k, *names):
    """may the third ("scope") and the fourth version ("scope4") be used on these recordings?  Images only"""
    with get_context("spawn").Pool(int(procs)) as pool, open(dst, "a") as fh:
        for r in pool.imap_unordered(_scope, [(n, int(k)) for n in names], chunksize=1):
            fh.write(json.dumps(r) + "\n")
            fh.flush()
            print("%-36s %4d images, %5d loops with a majority, largest piece %5.1f %%, conflict %s -> %s" % (r["name"], r["images"], r["majority"], 100 * r["piece"], "%4.1f %%, worst step %4.1f sigma" % (100 * r["conflict"], r["torn"]) if r["conflict"] is not None else "   -", "in scope" if r["scope4"] else "only third version" if r["scope"] else "returned"), flush=True)


def _one(a):
    """the method sees input poses and measurements only; the reference makes the input (start, replay) and the errors"""
    import real_errors as RE
    from robust3dgs.v4p import heldout_decide as HD
    F, _ = RO.half_turns()
    name, kind, k, *version = a
    d = RO.folder(NR.parent / "odometry", name)
    G, _ = RO.load(d)
    gap, loops = measured(name, k)
    X = G
    for part in kind.split("+"):
        if part == "rgbd":
            X = np.load(NR.parent / "odometry/odo" / (name + ".npz"), allow_pickle=False)["X"]
        elif part == "wheel":
            X = np.load(d / "wheel.npz")["X"]
        elif part in DT.ROBOT:
            X = DT.replay(G, part)
        elif part in DT.NEAR:
            X = X @ F.inv(G) @ np.load(NR / "loc" / ("%s_%s.npz" % (name, part)))["X"]
        else:
            assert part == "accurate", part
    dec, Y, _ = HD.decide(X.copy(), gap, loops)
    t = time.time()
    if version:                                                   # rules 23.34 (2), 23.35 (3), 23.36 (4) and 23.37 (5)
        import real_errors_v2 as R2
        import real_errors_v3 as R3
        import real_errors_v5 as R5
        gap, _ = measured(name, k, True)
        new, V, W, r = {2: R2, 3: R3, 4: R3, 5: R5}[version[0]].decide(X, gap, loops, shares(name, k, loops), *([R3.TORN] if version[0] == 4 else []))
    else:
        new, V, W, r = RE.decide(X, gap, loops, shares(name, k, loops))
    return {"name": name, "input": kind, "k": k, "frames": len(G), "gap": len(gap), "loops": len(loops), "path_m": float(np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1).sum()), "decision_B": dec, "decision": new, **r,
            "unchanged_B": bool(np.array_equal(Y, X)), "unchanged": bool(np.array_equal(W, X)), "e_input": DT._errors(X, G), "e_B": DT._errors(Y, G), "e_before_step": DT._errors(V, G), "e_new": DT._errors(W, G), "seconds": round(time.time() - t, 1)}


def run2(procs, dst, kinds, seeds, *names):
    run(procs, dst, kinds, seeds, *names, version=(2,))


def run3(procs, dst, kinds, seeds, *names):
    run(procs, dst, kinds, seeds, *names, version=(3,))


def run4(procs, dst, kinds, seeds, *names):
    run(procs, dst, kinds, seeds, *names, version=(4,))


def run5(procs, dst, kinds, seeds, *names):
    run(procs, dst, kinds, seeds, *names, version=(5,))


def run(procs, dst, kinds, seeds, *names, version=()):
    jobs = [(n, q, int(k), *version) for q in kinds.split(",") for n in names for k in seeds.split(",")]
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
    sign = {"returns the input": "-", "corrects jitter": "J", "corrects drift": "D"}
    for q in sorted(kinds, key=("accurate rgbd wheel w1 w2 w3 w4 near far rgbd+near rgbd+far").split().index):
        print("\n%s: centre cm, rotation deg (aligned), median of the seeds; decision of Method B / decision with the additions (G = gross errors replaced first, + = own steps used), per seed" % q)
        S = []
        for n in sorted(names):
            R = [rows[x] for x in sorted(rows) if x[:2] == (n, q)]
            if not R:
                continue
            counts = min(r["loops"] for r in R) >= 10 and (R[0]["e_input"][0] >= 2 or R[0]["e_input"][1] >= 1)
            low = {m: all(r[m][h] < r["e_input"][h] for r in R for h in (0, 1)) for m in ("e_B", "e_new")}
            hurt = {m: any(r[m][h] > r["e_input"][h] + 0.5 for r in R for h in (0, 1)) for m in ("e_B", "e_new")}
            S.append((counts, low, hurt, R))
            print("%-30s %5d loops | %s | B %s | new %s | %s / %s | %s%s" % (n[:30], R[0]["loops"], f(med(R, "e_input")), f(med(R, "e_B")), f(med(R, "e_new")), "".join(sign[r["decision_B"]] for r in R),
                  " ".join(("G" if r["gross_used"] else "") + sign[r["decision"]] + ("+" if r["used"] else "") for r in R), "" if counts or q == "accurate" else "not counted ",
                  ("" if all(r["unchanged"] for r in R) else "CHANGED") if q == "accurate" else "B %s%s, new %s%s" % ("better" if low["e_B"] else "-", " WORSE" if hurt["e_B"] else "", "better" if low["e_new"] else "-", " WORSE" if hurt["e_new"] else "")))
        if q == "accurate":
            print("returned unchanged: B %d, new %d of %d inputs; largest disagreement %.2f sigma" % (*(sum(r[m] for *_, R in S for r in R) for m in ("unchanged_B", "unchanged")), sum(len(R) for *_, R in S), max(r.get("before") or 0 for *_, R in S for r in R)))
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
    elif cmd == "loc":
        DT._localise = _localise
        DT.loc(*a)
    else:
        {"unpack": unpack, "icl": icl, "rep": rep, "nui": nui, "prep": prep, "edges": edges, "bridge": bridge, "run": run, "run2": run2, "run3": run3, "run4": run4, "run5": run5, "scope": scope, "show": show}[cmd](*a)
