"""External RGB-D pipeline, Open3D fallback (FROZEN_RULES_v4_pose.md 23.5, 23.13): Open3D's reconstruction system
(RGB-D odometry within fragments, fragment registration with loop closure, pose-graph optimisation), default parameters.

    python -m robust3dgs.v4p.ext_o3d seq --scene fr1 --seq <ORB-SLAM3 input sequence>/<scene> --wp2-scene-dir <WP2 scene>
        --out <o3d sequence root>
    python -m robust3dgs.v4p.ext_o3d run --scene fr1 --k 4 --seq <o3d sequence root>/<scene> --wp2-scene-dir <WP2 scene>
        --out <ext root>

seq (harness side): the same frame pairs as the ORB-SLAM3 input sequence (built by ext_slam seq: every non-evaluation raw
frame pair in the scene's window), renamed color/%06d.png, depth/%06d.png in time order, plus intrinsic.json.  Open3D has
no distortion model, so fr1's frames get WP2's fr1 undistortion (maps from undist.json's K and D, alpha 0, crop to the
roi; colour linear, depth nearest; intrinsics after undistortion); the result is compared with WP2's pool on every
training frame.  fr3 (no distortion) is copied unchanged, WP2's intrinsics.  Never reads a reference pose.
run: run_system.py of the reconstruction system shipped with an installed Open3D (--o3d-env: the conda env that holds
it; 23.14: Open3D 0.19.0, because 0.20.0's ScalableTSDFVolume extracts no surface, so no fragment cloud is written)
(--make --register --refine; the refine step writes the trajectory; --integrate only builds the mesh and is not run)
in the P-solve sandbox with the access check, under that env's own Python; config = the system's defaults
(initialize_config) plus the dataset's facts (path, intrinsics, depth scale 5000) and python_multi_threading off.  Writes result/CameraTrajectory.txt (TUM, camera-to-world, OpenCV axes, the RGB timestamps of the sequence) and
result/ext_record.json.  The ORB + 5-point initialisation inside fragments draws from numpy's unseeded generator, so a
run is one draw, like an ORB-SLAM3 run.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

import numpy as np

from robust3dgs.v3 import proto as PR

DEPTH_SCALE = 5000.0
INTR_FR3 = {"fx": 535.4, "fy": 539.2, "cx": 320.1, "cy": 247.6, "w": 640, "h": 480}   # WP2 (= ext_slam.INTR fr3)
STEPS = ("--make", "--register", "--refine")


def o3d_env_info(env: Path):
    """-> (examples dir, Open3D version) of the env, without importing open3d here: an import before the sandbox opens
    device files, and the launcher's `exec N>&-` under dash only takes a one-digit descriptor N"""
    pk = sorted(env.glob("lib/python3*/site-packages/open3d"))
    di = sorted(env.glob("lib/python3*/site-packages/open3d-*.dist-info"))
    if len(pk) != 1 or len(di) != 1:
        raise SystemExit("refused: no single open3d package in %s" % env)
    return pk[0] / "examples", di[0].name.split("-")[1]


def read_assoc(p: Path):
    rows = []
    for line in open(p):
        if line.strip() and not line.startswith("#"):
            tr, fr, td, fd = line.split()[:4]
            rows.append((tr, fr, td, fd))
    return rows


def undist_maps(u: dict):
    """WP2 s03_10 undist_params(), from undist.json's K, D (alpha 0, CV_32FC1, crop to the roi)"""
    import cv2

    K, D = np.asarray(u["K"], dtype=np.float64), np.asarray(u["D"], dtype=np.float64)
    Kn, roi = cv2.getOptimalNewCameraMatrix(K, D, (640, 480), 0)
    m1, m2 = cv2.initUndistortRectifyMap(K, D, None, Kn, (640, 480), cv2.CV_32FC1)
    return Kn, tuple(int(v) for v in roi), m1, m2


def undistort(img, m1, m2, roi, nearest: bool):
    import cv2

    out = cv2.remap(img, m1, m2, cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                    borderValue=0)
    x, y, w, h = roi
    return np.ascontiguousarray(out[y:y + h, x:x + w])


def o3d_intrinsic(i: dict) -> dict:
    """Open3D PinholeCameraIntrinsic json (column-major 3 x 3)"""
    return {"width": int(i["w"]), "height": int(i["h"]),
            "intrinsic_matrix": [i["fx"], 0.0, 0.0, 0.0, i["fy"], 0.0, i["cx"], i["cy"], 1.0]}


def cmd_seq(a) -> int:
    import cv2

    src, wp2 = Path(a.seq), Path(a.wp2_scene_dir)
    out = Path(a.out) / a.scene
    if out.exists():
        raise SystemExit("refused: %s exists" % out)
    rows = read_assoc(src / "associations.txt")
    split = PR.read_json(wp2 / "split.json")
    train = {Path(f["rgb"]).name: f for f in split["frames"] if f["split"] == "train"}
    evalnames = {Path(f["rgb"]).name for f in split["frames"] if f["split"] in ("val", "test")}
    if any(Path(fr).name in evalnames for _, fr, _, _ in rows):
        raise SystemExit("refused: the input sequence holds an evaluation frame")
    tmp = Path(str(out) + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "color").mkdir(parents=True)
    (tmp / "depth").mkdir()
    und = None
    if a.scene == "fr1":
        u = PR.read_json(wp2 / "undist.json")
        Kn, roi, m1, m2 = undist_maps(u)
        und = {"source": "WP2 undist.json (s03_10 undist_params)", "roi_xywh": list(roi),
               "Kn_equal_undist_json": bool(np.array_equal(Kn, np.asarray(u["Kn_full"]))),
               "roi_equal_undist_json": list(roi) == list(u["roi_xywh"]),
               "map1_sha256_equal": PR.sha256_bytes(m1.tobytes()) == u["map1_sha256"],
               "map2_sha256_equal": PR.sha256_bytes(m2.tobytes()) == u["map2_sha256"],
               "cv2_version": cv2.__version__, "undist_json_cv2_version": u.get("cv2_version")}
        intr = dict(u["intrinsics_out"])
    else:
        intr = dict(INTR_FR3)
    frames, files, cmp_rgb, cmp_dep, maxdiff = [], {}, 0, 0, 0
    n_px = n_px_diff = sum_abs = 0
    for i, (tr, fr, td, fd) in enumerate(rows):
        dc, dd = tmp / "color" / ("%06d.png" % i), tmp / "depth" / ("%06d.png" % i)
        if und is None:
            shutil.copyfile(src / fr, dc)
            shutil.copyfile(src / fd, dd)
        else:
            rgb = cv2.imread(str(src / fr), cv2.IMREAD_UNCHANGED)
            dep = cv2.imread(str(src / fd), cv2.IMREAD_UNCHANGED)
            if rgb is None or rgb.dtype != np.uint8 or rgb.shape != (480, 640, 3) or dep is None or \
                    dep.dtype != np.uint16 or dep.shape != (480, 640):
                raise SystemExit("unexpected raw image %s / %s" % (fr, fd))
            ur, ud = undistort(rgb, m1, m2, roi, False), undistort(dep, m1, m2, roi, True)
            if not (cv2.imwrite(str(dc), ur) and cv2.imwrite(str(dd), ud)):
                raise SystemExit("imwrite failed")
            f = train.get(Path(fr).name)
            if f is not None:                                       # compare with WP2's pool (training frames only)
                wr = cv2.imread(str(wp2 / "frames" / f["rgb"]), cv2.IMREAD_UNCHANGED)
                wd = cv2.imread(str(wp2 / "frames" / f["depth"]), cv2.IMREAD_UNCHANGED)
                cmp_rgb += int(np.array_equal(wr, ur))
                cmp_dep += int(np.array_equal(wd, ud))
                dr = np.abs(wr.astype(np.int32) - ur.astype(np.int32))
                n_px, n_px_diff, sum_abs = n_px + dr.size, n_px_diff + int((dr > 0).sum()), sum_abs + int(dr.sum())
                maxdiff = max(maxdiff, int(np.abs(wr.astype(np.int32) - ur.astype(np.int32)).max()),
                              int(np.abs(wd.astype(np.int32) - ud.astype(np.int32)).max()))
        files["color/%06d.png" % i], files["depth/%06d.png" % i] = PR.sha256_file(dc), PR.sha256_file(dd)
        frames.append("%d %s %s %s %s" % (i, tr, fr, td, fd))
    (tmp / "frames.txt").write_text("# index rgb_ts rgb depth_ts depth (ORB-SLAM3 input sequence names)\n" +
                                    "\n".join(frames) + "\n")
    PR.write_json(tmp / "intrinsic.json", o3d_intrinsic(intr))
    n_train = sum(1 for _, fr, _, _ in rows if Path(fr).name in train)
    man = {"rule": "FROZEN_RULES_v4_pose.md 23.5 / 23.13 (Open3D fallback)", "scene": a.scene, "from_sequence": str(src),
           "from_sequence_manifest_sha256": PR.sha256_file(src / "SEQ_MANIFEST.json"), "n_frames": len(rows),
           "n_train_frames_in_sequence": n_train, "intrinsics": intr, "depth_scale": DEPTH_SCALE, "undistortion": und,
           "wp2_pool_check": None if und is None else {"n_train_compared": n_train, "rgb_bitwise_equal": cmp_rgb,
                                                       "depth_bitwise_equal": cmp_dep, "max_abs_diff": maxdiff,
                                                       "rgb_fraction_of_values_differing": n_px_diff / max(n_px, 1),
                                                       "rgb_mean_abs_diff": sum_abs / max(n_px, 1),
                                                       "note": "same maps; WP2 remapped with OpenCV %s, this with %s"
                                                       % (und["undist_json_cv2_version"], und["cv2_version"])},
           "files_sha256": files, "frames_sha256": PR.sha256_file(tmp / "frames.txt"),
           "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    PR.write_json(tmp / "SEQ_MANIFEST.json", man)
    tmp.rename(out)
    os.system("chmod -R a-w '%s'" % out)
    print("open3d sequence %s: %d frame pairs, %d training frames%s" % (
        a.scene, len(rows), n_train, "" if und is None else "; WP2 pool check rgb %d / depth %d of %d bitwise, max diff %d, rgb values differing %.4f"
        % (cmp_rgb, cmp_dep, n_train, maxdiff, n_px_diff / max(n_px, 1))))
    if und is not None and not (und["Kn_equal_undist_json"] and und["roi_equal_undist_json"]):
        return 4
    return 0


def log_poses(p: Path):
    """Open3D trajectory .log -> (n, 4, 4)"""
    lines = [ln for ln in open(p) if ln.strip()]
    if len(lines) % 5:
        raise RuntimeError("malformed trajectory log %s" % p)
    return np.array([[[float(x) for x in lines[i + 1 + r].split()] for r in range(4)] for i in range(0, len(lines), 5)])


def write_tum(p: Path, ts, P) -> None:
    from robust3dgs.v4p.ext_place import R_to_quat

    with open(p, "w") as fh:
        for t, T in zip(ts, P):
            q = R_to_quat(T[:3, :3])
            fh.write("%s %.9f %.9f %.9f %.9f %.9f %.9f %.9f\n" % ((t,) + tuple(T[:3, 3]) + tuple(q)))


def graph_stats(work: Path, n_frag: int) -> dict:
    import open3d as o3d

    n_odo = n_odo_identity = n_loop = 0
    for f in range(n_frag):
        g = o3d.io.read_pose_graph(str(work / "fragments" / ("fragment_%03d.json" % f)))
        for e in g.edges:
            if e.uncertain:
                n_loop += 1
            else:
                n_odo += 1
                n_odo_identity += int(np.array_equal(np.asarray(e.transformation), np.eye(4)))
    gg = o3d.io.read_pose_graph(str(work / "scene" / "global_registration.json"))
    return {"n_fragments": n_frag, "n_odometry_edges": n_odo, "n_odometry_identity": n_odo_identity,
            "n_fragment_loop_edges": n_loop, "n_global_edges": len(gg.edges),
            "n_global_loop_edges": sum(1 for e in gg.edges if e.uncertain)}


def cmd_run(a) -> int:
    from robust3dgs.v3 import sandbox_v3 as SV

    seq = Path(a.seq).resolve()
    out = (Path(a.out) / a.scene / ("ext_open3d_k%d" % a.k)).resolve()
    if out.exists():
        raise SystemExit("refused: %s exists" % out)
    out.mkdir(parents=True)
    work = out / "work"
    work.mkdir()
    os.symlink(seq / "color", work / "color")
    os.symlink(seq / "depth", work / "depth")
    # python_multi_threading off: one process keeps the sandbox's process tree simple (multiprocessing's spawn helpers
    # outlive the main process and readlink relative paths); same algorithm, serial.  (0.20.0's multi-process branch
    # also fails: register_fragments.py uses limit_open3d_threads without importing it.)
    cfg = {"name": "wp4v4p_ext_%s_k%d" % (a.scene, a.k), "path_dataset": str(work),
           "path_intrinsic": str(seq / "intrinsic.json"), "depth_scale": DEPTH_SCALE, "python_multi_threading": False}
    PR.write_json(out / "config.json", cfg)
    o3d_env = Path(a.o3d_env).resolve()
    ex, o3d_version = o3d_env_info(o3d_env)
    rs = ex / "reconstruction_system"
    py = str(o3d_env / "bin" / "python")
    env = SV.base_env(out, False)
    env["PATH"] = "%s/bin:/usr/bin:/bin:/usr/sbin:/sbin" % o3d_env      # that env's own interpreter and libraries
    env["PYTHONHOME"] = str(o3d_env)
    env.pop("PYTHONPATH", None)                                         # run_system.py needs nothing of the bundle
    cmd = [py, str(rs / "run_system.py"), "--config", str(out / "config.json")] + list(STEPS)
    os.nice(15)                                       # CPU work beside the GPU queue: leave the training its CPU share
    fd = os.open(os.devnull, os.O_RDONLY)             # the sandbox's strace log takes the next descriptor (o3d_env_info)
    os.close(fd)
    if fd > 9:
        raise SystemExit("refused: descriptor %d would be the strace log; the launcher needs one digit" % fd)
    t0 = time.time()
    ro = [(o3d_env, "env"), (seq, "input")]                             # Open3D and its examples live in the env
    r = SV.run("P-solve", ro, [out], out, env, cmd, out / "access", Path(a.wp2_scene_dir) / "split.json",
               extra_doc={"external": "Open3D reconstruction system", "expected_exe": py},
               stdout_file=out / "open3d_stdout.txt")
    wall = time.time() - t0
    res = out / "result"
    res.mkdir()
    rows = [ln.split() for ln in open(seq / "frames.txt") if ln.strip() and not ln.startswith("#")]
    ts = [row[1] for row in rows]
    traj = work / "scene" / "trajectory.log"
    n_traj, stats = 0, None
    if r["exit"] == 0 and traj.exists():
        P = log_poses(traj)
        n_traj = len(P)
        if n_traj == len(ts):
            write_tum(res / "CameraTrajectory.txt", ts, P)    # every frame: fragment pose x pose within the fragment
        n_frag = len([p for p in (work / "fragments").iterdir() if p.suffix == ".ply"])
        stats = graph_stats(work, n_frag)
        stats["n_fragments_expected"] = -(-len(ts) // 100)               # n_frames_per_fragment = 100 (default)
    code = {p.name: PR.sha256_file(p) for p in sorted(rs.glob("*.py"))}
    code["open3d_example.py"] = PR.sha256_file(ex / "open3d_example.py")
    rec = {"engine": "open3d", "scene": a.scene, "k": a.k, "exit": r["exit"], "access_check_pass": r["check"]["pass"],
           "wall_s": round(wall, 1), "steps": list(STEPS), "n_frames": len(ts), "n_trajectory_poses": n_traj,
           "all_frames_have_a_pose": n_traj == len(ts) and bool(stats) and stats["n_fragments"] == stats["n_fragments_expected"],
           "graph": stats, "config_given": cfg,
           "open3d_version": o3d_version, "o3d_env": str(o3d_env), "examples_sha256": code,
           "seq_manifest_sha256": PR.sha256_file(seq / "SEQ_MANIFEST.json")}
    PR.write_json(res / "ext_record.json", rec)
    print("Open3D %s k%d: exit %d, access %s, %d / %d poses, %s, %.0f s" % (
        a.scene, a.k, r["exit"], "PASS" if r["check"]["pass"] else "FAIL", n_traj, len(ts), stats, wall))
    return 0 if (r["exit"] == 0 and r["check"]["pass"] and rec["all_frames_have_a_pose"]) else 7


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seq")
    s.add_argument("--scene", required=True, choices=["fr1", "fr3"])
    s.add_argument("--seq", required=True, help="the ORB-SLAM3 input sequence of the scene (ext_slam seq)")
    s.add_argument("--wp2-scene-dir", required=True)
    s.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scene", required=True, choices=["fr1", "fr3"])
    r.add_argument("--k", type=int, required=True)
    r.add_argument("--seq", required=True)
    r.add_argument("--wp2-scene-dir", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--o3d-env", required=True, help="conda env with the Open3D to run (23.14: 0.19.0)")
    a = ap.parse_args(argv)
    return cmd_seq(a) if a.cmd == "seq" else cmd_run(a)


if __name__ == "__main__":
    sys.exit(main())
