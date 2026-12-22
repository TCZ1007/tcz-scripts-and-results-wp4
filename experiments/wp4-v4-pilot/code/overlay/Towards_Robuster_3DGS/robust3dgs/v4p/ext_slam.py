"""External RGB-D pipeline (FROZEN_RULES_v4_pose.md 23.5): the input sequence for ORB-SLAM3 and its sandboxed run.

    python -m robust3dgs.v4p.ext_slam seq --scene fr1 --raw <raw TUM sequence dir> --wp2-scene-dir <WP2 scene dir>
        --out <seq root>
    python -m robust3dgs.v4p.ext_slam run --scene fr1 --k 4 --seq <seq root>/<scene> --orb <ORB_SLAM3 dir>
        --pangolin <Pangolin install> --wp2-scene-dir <WP2 scene dir> --out <ext root>

seq (harness side, like the packages): every raw RGB frame between the scene's first and last selected frame, paired
with its depth frame by TUM's associate rule (greedy one-to-one on |t_rgb - t_depth| < 0.02 s), minus the validation and
test frames (their RGB and their depth); files copied (no links), the ORB-SLAM3 settings written with WP2's intrinsics
and distortion, depth factor 5000.  Reads rgb.txt / depth.txt and the split; never the ground truth.
run: ORB-SLAM3 RGB-D (rgbd_tum, headless, real-time pacing) inside the N1 sandbox with the access check (binds: the
ORB-SLAM3 tree and Pangolin as code, the sequence as input, the output folder); writes result/CameraTrajectory.txt,
result/KeyFrameTrajectory.txt and result/ext_record.json (maps created, frames tracked).  ORB-SLAM3 has no seed; the
run per (scene, k) is one run of a multi-threaded program.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from robust3dgs.v3 import proto as PR

MAX_DT = 0.02
INTR = {"fr1": {"fx": 517.3, "fy": 516.5, "cx": 318.6, "cy": 255.3, "k1": 0.2624, "k2": -0.9531, "p1": -0.0054,
                "p2": 0.0026, "k3": 1.1633},
        "fr3": {"fx": 535.4, "fy": 539.2, "cx": 320.1, "cy": 247.6, "k1": 0.0, "k2": 0.0, "p1": 0.0, "p2": 0.0, "k3": 0.0}}
SETTINGS = """%%YAML:1.0
File.version: "1.0"
Camera.type: "PinHole"
Camera1.fx: %(fx)r
Camera1.fy: %(fy)r
Camera1.cx: %(cx)r
Camera1.cy: %(cy)r
Camera1.k1: %(k1)r
Camera1.k2: %(k2)r
Camera1.p1: %(p1)r
Camera1.p2: %(p2)r
Camera1.k3: %(k3)r
Camera.width: 640
Camera.height: 480
Camera.fps: 30
Camera.RGB: 1
Stereo.ThDepth: 40.0
Stereo.b: 0.07732
RGBD.DepthMapFactor: 5000.0
ORBextractor.nFeatures: 1000
ORBextractor.scaleFactor: 1.2
ORBextractor.nLevels: 8
ORBextractor.iniThFAST: 20
ORBextractor.minThFAST: 7
Viewer.KeyFrameSize: 0.05
Viewer.KeyFrameLineWidth: 1.0
Viewer.GraphLineWidth: 0.9
Viewer.PointSize: 2.0
Viewer.CameraSize: 0.08
Viewer.CameraLineWidth: 3.0
Viewer.ViewpointX: 0.0
Viewer.ViewpointY: -0.7
Viewer.ViewpointZ: -1.8
Viewer.ViewpointF: 500.0
"""


def read_list(p: Path):
    out = []
    for line in open(p):
        if line.startswith("#") or not line.strip():
            continue
        t, f = line.split()[:2]
        out.append((t, f))
    return out


def associate(rgb, depth, max_dt: float = MAX_DT):
    """TUM associate.py: all pairs within max_dt, greedy by |dt| ascending, each stamp used once; sorted by rgb time"""
    cand = sorted((abs(float(a) - float(b)), i, j) for i, (a, _) in enumerate(rgb) for j, (b, _) in enumerate(depth)
                  if abs(float(a) - float(b)) < max_dt)
    ur, ud, pairs = set(), set(), []
    for _, i, j in cand:
        if i in ur or j in ud:
            continue
        ur.add(i)
        ud.add(j)
        pairs.append((i, j))
    return sorted(pairs)


def cmd_seq(a) -> int:
    raw, out = Path(a.raw), Path(a.out) / a.scene
    if out.exists():
        raise SystemExit("refused: %s exists" % out)
    split = PR.read_json(Path(a.wp2_scene_dir) / "split.json")
    sel = split["frames"]
    t0, t1 = min(float(f["rgb_ts"]) for f in sel), max(float(f["rgb_ts"]) for f in sel)
    eval_rgb = {Path(f["rgb"]).name for f in sel if f["split"] in ("val", "test")}
    rgb, depth = read_list(raw / "rgb.txt"), read_list(raw / "depth.txt")
    pairs = associate(rgb, depth)
    tmp = Path(str(out) + ".tmp")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "rgb").mkdir(parents=True)
    (tmp / "depth").mkdir()
    rows, files, n_eval, n_out = [], {}, 0, 0
    for i, j in pairs:
        tr, fr = rgb[i]
        td, fd = depth[j]
        if not (t0 <= float(tr) <= t1):
            n_out += 1
            continue
        if Path(fr).name in eval_rgb:
            n_eval += 1
            continue
        for src, rel in ((raw / fr, "rgb/" + Path(fr).name), (raw / fd, "depth/" + Path(fd).name)):
            shutil.copyfile(src, tmp / rel)
            files[rel] = PR.sha256_file(tmp / rel)
        rows.append("%s %s %s %s" % (tr, "rgb/" + Path(fr).name, td, "depth/" + Path(fd).name))
    (tmp / "associations.txt").write_text("\n".join(rows) + "\n")
    (tmp / "orbslam3_settings.yaml").write_text(SETTINGS % INTR[a.scene])
    train_in = sum(1 for f in sel if f["split"] == "train" and any(r.split()[1] == "rgb/" + Path(f["rgb"]).name for r in rows))
    man = {"rule": "FROZEN_RULES_v4_pose.md 23.5", "scene": a.scene, "raw": str(raw), "window_rgb_ts": [t0, t1],
           "max_dt_s": MAX_DT, "n_raw_pairs": len(pairs), "n_pairs_used": len(rows), "n_eval_pairs_removed": n_eval,
           "n_outside_window": n_out, "n_eval_frames_in_split": len(eval_rgb),
           "n_train_frames_in_split": sum(1 for f in sel if f["split"] == "train"), "n_train_frames_in_sequence": train_in,
           "intrinsics": INTR[a.scene], "files_sha256": files,
           "associations_sha256": PR.sha256_file(tmp / "associations.txt"),
           "settings_sha256": PR.sha256_file(tmp / "orbslam3_settings.yaml"), "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    PR.write_json(tmp / "SEQ_MANIFEST.json", man)
    tmp.rename(out)
    os.system("chmod -R a-w '%s'" % out)
    print("sequence %s: %d frame pairs (%d evaluation pairs removed, %d outside the window); %d / %d training frames present"
          % (a.scene, len(rows), n_eval, n_out, train_in, man["n_train_frames_in_split"]))
    return 0 if train_in == man["n_train_frames_in_split"] else 3


def count_maps(text: str) -> int:
    return len(re.findall(r"New Map created", text))


def cmd_run(a) -> int:
    from robust3dgs.v3 import sandbox_v3 as SV

    seq, orb, pang = Path(a.seq).resolve(), Path(a.orb).resolve(), Path(a.pangolin).resolve()
    out = (Path(a.out) / a.scene / ("ext_orbslam3_k%d" % a.k)).resolve()
    if out.exists():
        raise SystemExit("refused: %s exists" % out)
    out.mkdir(parents=True)
    exe = orb / "Examples" / "RGB-D" / "rgbd_tum"
    env = SV.base_env(out, False)
    env["LD_LIBRARY_PATH"] = ":".join(str(p) for p in (orb / "lib", orb / "Thirdparty" / "DBoW2" / "lib",
                                                         orb / "Thirdparty" / "g2o" / "lib", pang / "lib"))
    cmd = [str(exe), str(orb / "Vocabulary" / "ORBvoc.txt"), str(seq / "orbslam3_settings.yaml"), str(seq),
           str(seq / "associations.txt")]
    t0 = time.time()
    r = SV.run("P-solve", [(orb, "code"), (pang, "code"), (seq, "input")], [out], out, env, cmd, out / "access",
               Path(a.wp2_scene_dir) / "split.json", extra_doc={"expected_exe": str(exe), "external": "ORB-SLAM3 RGB-D"},
               stdout_file=out / "orbslam3_stdout.txt")
    wall = time.time() - t0
    res = out / "result"
    res.mkdir()
    for f in ("CameraTrajectory.txt", "KeyFrameTrajectory.txt"):
        if (out / f).exists():
            shutil.move(str(out / f), str(res / f))
    text = (out / "orbslam3_stdout.txt").read_text(errors="replace")
    n_traj = sum(1 for _ in open(res / "CameraTrajectory.txt")) if (res / "CameraTrajectory.txt").exists() else 0
    rec = {"scene": a.scene, "k": a.k, "exit": r["exit"], "access_check_pass": r["check"]["pass"], "wall_s": round(wall, 1),
           "n_maps_created": count_maps(text), "n_trajectory_poses": n_traj,
           "seq_manifest_sha256": PR.sha256_file(seq / "SEQ_MANIFEST.json"),
           "orbslam3_versions": (orb.parent / "VERSIONS.txt").read_text() if (orb.parent / "VERSIONS.txt").exists() else None,
           "exe_sha256": PR.sha256_file(exe)}
    PR.write_json(res / "ext_record.json", rec)
    print("ORB-SLAM3 %s k%d: exit %d, access %s, %d maps, %d poses, %.0f s" % (
        a.scene, a.k, r["exit"], "PASS" if r["check"]["pass"] else "FAIL", rec["n_maps_created"], n_traj, wall))
    return 0 if (r["exit"] == 0 and r["check"]["pass"] and n_traj > 0) else 7


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seq")
    s.add_argument("--scene", required=True, choices=sorted(INTR))
    s.add_argument("--raw", required=True)
    s.add_argument("--wp2-scene-dir", required=True)
    s.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("--scene", required=True, choices=sorted(INTR))
    r.add_argument("--k", type=int, required=True)
    r.add_argument("--seq", required=True)
    r.add_argument("--orb", required=True)
    r.add_argument("--pangolin", required=True)
    r.add_argument("--wp2-scene-dir", required=True)
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return cmd_seq(a) if a.cmd == "seq" else cmd_run(a)


if __name__ == "__main__":
    sys.exit(main())
