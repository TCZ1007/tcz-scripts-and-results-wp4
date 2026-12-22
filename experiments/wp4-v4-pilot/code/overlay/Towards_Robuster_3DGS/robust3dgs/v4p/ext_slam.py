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
ORB-SLAM3 tree and Pangolin as code, the sequence as input, the output folder).  23.13: the trajectory used is the one of
ORB-SLAM3's biggest map at the end (its own SaveTrajectoryEuRoC rule; frames of other maps get no pose), written as
result/CameraTrajectory.txt in TUM format; the example's TUM save (current map's keyframes only) is kept as
result/CameraTrajectory_tum_save.txt.  result/ext_record.json: maps created, merges, resets, maps and keyframes at the
end, poses, load average.  ORB-SLAM3 has no seed; the run per (scene, k) is one run of a multi-threaded program.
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


RESET_MESSAGES = ("Reseting current map", "Active map Reseting", "System Reseting", "Reseting active map")


def map_stats(text: str) -> dict:
    """ORB-SLAM3's own messages: maps created (Atlas), merges finished, resets, and the atlas at the end as printed by
    SaveTrajectoryEuRoC ("There are N maps in the atlas", "Map i has n KFs"; absent when the binary did not call it)"""
    n_at_end = re.findall(r"There are (\d+) maps in the atlas", text)
    kfs = {int(m): int(n) for m, n in re.findall(r"Map (\d+) has (\d+) KFs", text)}
    return {"n_maps_created": len(re.findall(r"Creation of new map with id:", text)),
            "n_new_map_initialisations": count_maps(text),
            "n_merges": text.count("Merge finished!"),
            "n_resets": sum(text.count(m) for m in RESET_MESSAGES),
            "n_fail_track_local_map": text.count("Fail to track local map!"),
            "n_maps_at_end": int(n_at_end[-1]) if n_at_end else None, "keyframes_per_map_at_end": kfs or None}


def euroc_to_tum(src: Path, dst: Path) -> int:
    """SaveTrajectoryEuRoC (timestamp in ns, then tx ty tz qx qy qz qw) -> TUM (timestamp in s, 6 decimals)"""
    n = 0
    with open(src) as fi, open(dst, "w") as fo:
        for line in fi:
            v = line.split()
            if len(v) != 8:
                continue
            fo.write("%.6f %s\n" % (float(v[0]) / 1e9, " ".join(v[1:])))
            n += 1
    return n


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
    load0 = os.getloadavg()
    t0 = time.time()
    r = SV.run("P-solve", [(orb, "code"), (pang, "code"), (seq, "input")], [out], out, env, cmd, out / "access",
               Path(a.wp2_scene_dir) / "split.json", extra_doc={"expected_exe": str(exe), "external": "ORB-SLAM3 RGB-D"},
               stdout_file=out / "orbslam3_stdout.txt")
    wall = time.time() - t0
    load1 = os.getloadavg()
    res = out / "result"
    res.mkdir()
    for f, g in (("CameraTrajectory.txt", "CameraTrajectory_tum_save.txt"), ("KeyFrameTrajectory.txt", "KeyFrameTrajectory.txt"),
                 ("CameraTrajectory_biggest_map.txt", "CameraTrajectory_biggest_map_euroc.txt")):
        if (out / f).exists():
            shutil.move(str(out / f), str(res / g))
    n_tum = sum(1 for _ in open(res / "CameraTrajectory_tum_save.txt")) if (res / "CameraTrajectory_tum_save.txt").exists() else 0
    big = res / "CameraTrajectory_biggest_map_euroc.txt"
    n_traj = euroc_to_tum(big, res / "CameraTrajectory.txt") if big.exists() else 0
    text = (out / "orbslam3_stdout.txt").read_text(errors="replace")
    rec = {"scene": a.scene, "k": a.k, "exit": r["exit"], "access_check_pass": r["check"]["pass"], "wall_s": round(wall, 1),
           "n_maps_created": count_maps(text), "map_stats": map_stats(text), "biggest_map_saved": big.exists(),
           "trajectory_source": "SaveTrajectoryEuRoC: frames of the biggest map at the end (23.13)",
           "n_trajectory_poses": n_traj, "n_poses_tum_save": n_tum,
           # lines are not frames: while tracking is lost ORB-SLAM3 repeats the last good frame's line as a placeholder
           "n_distinct_timestamps": len({ln.split()[0] for ln in open(res / "CameraTrajectory.txt") if ln.strip()})
           if (res / "CameraTrajectory.txt").exists() else 0,
           "loadavg_before": [round(x, 2) for x in load0], "loadavg_after": [round(x, 2) for x in load1],
           "seq_manifest_sha256": PR.sha256_file(seq / "SEQ_MANIFEST.json"),
           "orbslam3_versions": (orb.parent / "VERSIONS.txt").read_text() if (orb.parent / "VERSIONS.txt").exists() else None,
           "exe_sha256": PR.sha256_file(exe)}
    PR.write_json(res / "ext_record.json", rec)
    st = rec["map_stats"]
    print("ORB-SLAM3 %s k%d: exit %d, access %s, maps created %d, merges %d, resets %d, maps at end %s %s, %d poses "
          "(biggest map; TUM save %d), %.0f s, load %.1f -> %.1f" % (
              a.scene, a.k, r["exit"], "PASS" if r["check"]["pass"] else "FAIL", st["n_maps_created"], st["n_merges"],
              st["n_resets"], st["n_maps_at_end"], st["keyframes_per_map_at_end"], n_traj, n_tum, wall, load0[0], load1[0]))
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
