#!/usr/bin/env python
"""wp2-replica s03 (EXPERIMENT_PLAN §2.2-§2.3, §2.7; new file): Replica scene -> TUM-format scene folder that the reused v2
code reads unchanged (S02-12, O6).
  python scripts/s03_10_prepare_replica.py room0|office0      (va; refuses if split.lock.json or frames/ exists)
Inputs (read-only, s01_extract.sh): data/raw/Replica/<scene>/{results/frame%06d.jpg, results/depth%06d.png, traj.txt},
data/raw/Replica/cam_params.json.
Writes data/<scene>/:
  frames/rgb/frame%06d.png     selected raw frames n = 0, 10, ..., 1990: PIL decode of the JPEG (convert("RGB")), written
                               losslessly as PNG; check: PNG decoded by cv2 and by PIL == the PIL JPEG decode (bitwise)
  frames/depth/depth%06d.png   d16 = rint(raw_u16 / 6553.5 * 5000) (uint16, 0 stays 0, 5000 = 1 m); check per frame:
                               max |d16/5000 - raw/6553.5| <= 1.0e-4 m + 1e-9 over non-zero pixels, same non-zero set,
                               raw read by cv2 == raw read by PIL
  raw_tum/{rgb,depth,groundtruth}.txt   all 2000 raw frames; one timestamp string tau_n = "%.6f" % (n/30) per raw frame
                               (plan §2.2 P1-2); rgb/depth rows name the source files under results/ (record only);
                               groundtruth row = tau_n tx ty tz qx qy qz qw from traj.txt row n (tum_lib.rot_to_quat, repr);
                               check: tum_lib.pose_c2w of every row vs traj.txt row n, max abs diff <= 1e-12
  split.json, SPLIT_v2.txt, views.json, split.lock.json (v2 §2.3 schema, all 0444; lock before any norm/PLY/perturbation;
                               rgb_ts/depth_ts/gt_ts = float(tau_n))
  Everything is built in data/.<scene>.staging_<pid>/ and published by one rename after every check (C1); a failure
  removes the staging folder. Refuses if data/<scene> exists.
  prepare.json                 cam_params (text + sha256), re-encoding and JPEG->PNG check results, timestamp facts,
                               nominal 30 Hz statement, per-view > 5 m excluded fractions (0444)
Split (plan §2.3, F3): i = n/10; test i % 8 == 0, val i % 8 == 4, train = rest -> 150/25/25 (gate).
Poses: c2w_cv = traj.txt row n as a 4x4 (OpenCV, Replica world, metres; no flip; plan §2.4).
CPU only; no torch, no gsplat.
"""
import argparse
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402

EXPECT_CAM = {"w": 1200, "h": 680, "fx": 600.0, "fy": 600.0, "cx": 599.5, "cy": 339.5, "scale": 6553.5}   # s01 facts
POSE_RT_TOL = 1e-12                                                    # plan §2.2 groundtruth round trip


def read_cam_params():
    p = os.path.join(V.REPLICA_RAW, "cam_params.json")
    text = open(p).read()
    cam = json.loads(text)["camera"]
    if {k: cam.get(k) for k in EXPECT_CAM} != EXPECT_CAM:
        sys.exit("cam_params.json differs from the s01 facts: %s" % cam)
    intr = {k: cam[k] for k in ("fx", "fy", "cx", "cy")}
    intr.update(w=int(cam["w"]), h=int(cam["h"]))
    return p, text, cam, intr


def read_traj(scene):
    """traj.txt -> (n, 4, 4) float64, row-major; every line 16 floats, n == 2000"""
    p = os.path.join(V.src_dir(scene), "traj.txt")
    rows = []
    with open(p) as f:
        for ln, line in enumerate(f, 1):
            if not line.strip():
                continue
            v = [float(x) for x in line.split()]
            if len(v) != 16 or not all(np.isfinite(v)):
                sys.exit("traj.txt line %d: %d values or a non-finite value" % (ln, len(v)))
            rows.append(np.array(v, dtype=np.float64).reshape(4, 4))
    if len(rows) != V.REPLICA_N_RAW:
        sys.exit("traj.txt has %d poses, expected %d" % (len(rows), V.REPLICA_N_RAW))
    return p, np.stack(rows)


def pil_rgb(path):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB"), dtype=np.uint8).copy()


def pil_any(path):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im).copy()


def reencode_depth(raw):
    """plan §2.2: d16 = rint(raw / 6553.5 * 5000), uint16; 0 stays 0"""
    d = np.rint(raw.astype(np.float64) / V.REPLICA_DEPTH_SCALE * V.DEPTH_PNG_PER_METRE)
    if d.max() > 65535:
        raise RuntimeError("re-encoded depth exceeds uint16")
    return d.astype(np.uint16)


def write_raw_tum(rdir, traj):
    """raw_tum/{rgb,depth,groundtruth}.txt for all raw frames (plan §2.2); returns facts"""
    os.makedirs(rdir)
    ts = [V.replica_ts(n) for n in range(len(traj))]
    hdr = "# wp2-replica raw_tum (plan §2.2): nominal %d Hz, timestamp = \"%s\" %% (n / %d); NOT a recorded time\n" % (
        V.REPLICA_FPS, V.REPLICA_TS_FMT, V.REPLICA_FPS)
    with open(os.path.join(rdir, "rgb.txt"), "w") as f:
        f.write(hdr + "# timestamp filename\n")
        for n, t in enumerate(ts):
            f.write("%s results/frame%06d.jpg\n" % (t, n))
    with open(os.path.join(rdir, "depth.txt"), "w") as f:
        f.write(hdr + "# timestamp filename\n")
        for n, t in enumerate(ts):
            f.write("%s results/depth%06d.png\n" % (t, n))
    with open(os.path.join(rdir, "groundtruth.txt"), "w") as f:
        f.write(hdr + "# timestamp tx ty tz qx qy qz qw (traj.txt row n, OpenCV c2w, Replica world, metres)\n")
        for n, t in enumerate(ts):
            q = tl.rot_to_quat(traj[n, :3, :3])
            tr = traj[n, :3, 3]
            f.write("%s %s\n" % (t, " ".join(repr(float(x)) for x in list(tr) + list(q))))
    # checks through the reused readers
    gt = tl.read_tum_list(os.path.join(rdir, "groundtruth.txt"))
    rgbl = tl.read_tum_list(os.path.join(rdir, "rgb.txt"))
    depl = tl.read_tum_list(os.path.join(rdir, "depth.txt"))
    if len(gt) != len(traj) or len(rgbl) != len(traj) or len(depl) != len(traj):
        raise RuntimeError("raw_tum row count")
    if any(depl[n][1] != ts[n] or depl[n][2] != ["results/depth%06d.png" % n] or rgbl[n][2] != ["results/frame%06d.jpg" % n]
           for n in range(len(ts))):
        raise RuntimeError("rgb.txt/depth.txt rows differ from the rule")
    err = 0.0
    for n, r in enumerate(gt):
        M = tl.pose_c2w(*[float(x) for x in r[2][:7]])
        err = max(err, float(np.abs(M - traj[n]).max()))
        if r[1] != ts[n] or rgbl[n][1] != ts[n]:
            raise RuntimeError("timestamp string mismatch at n=%d" % n)
    if not err <= POSE_RT_TOL:
        raise RuntimeError("groundtruth round trip %.3g > %.0e" % (err, POSE_RT_TOL))
    tf = np.array([float(t) for t in ts])
    d = np.diff(tf)
    if not np.all(d > 0):
        raise RuntimeError("timestamps not strictly increasing")
    return {"n_rows": len(ts), "timestamp_rule": "\"%s\" %% (n / %d)" % (V.REPLICA_TS_FMT, V.REPLICA_FPS),
            "median_interval_s": float(np.median(d)), "min_interval_s": float(d.min()), "max_interval_s": float(d.max()),
            "distinct_intervals": sorted({repr(float(x)) for x in np.round(d, 7)}),
            "groundtruth_round_trip_max_abs": err, "groundtruth_round_trip_tol": POSE_RT_TOL,
            "files_sha256": {fn: V.sha256_file(os.path.join(rdir, fn)) for fn in ("rgb.txt", "depth.txt", "groundtruth.txt")}}


def median_valid_depth_and_excl(path):
    """plan §2.7: median of the valid GT depth (0.1-5.0 m) + fraction of non-zero pixels > 5.0 m (record, S02-9)"""
    d = V.read_depth_u16(path).astype(np.float64) / V.DEPTH_PNG_PER_METRE
    v = d[(d >= V.DEPTH_MIN_M) & (d <= V.DEPTH_MAX_M)]
    nz = int((d > 0).sum())
    return (float(np.median(v)) if len(v) else float("nan")), (float((d > V.DEPTH_MAX_M).sum()) / nz if nz else float("nan"))


def choose_views(frames, fdir):
    """identical rule to v2 s03_10_prepare_scene.choose_views (plan §2.7): per held-out split V-near = smallest median valid
    GT depth, V-far = largest, V-mid = closest to the median of the split's medians; ties -> smaller index; V-mid moves to
    the next closest if it coincides with near/far. Adds the per-view fraction of non-zero pixels > 5 m (record only)."""
    out = {}
    for split in ("val", "test"):
        F = [f for f in frames if f["split"] == split]
        med, excl = [], {}
        for f in F:
            m, e = median_valid_depth_and_excl(os.path.join(fdir, f["depth"]))
            med.append((f["i"], m))
            excl[f["i"]] = e
        if any(not np.isfinite(m) for _, m in med):
            raise RuntimeError("a %s view has no valid depth" % split)
        near = min(med, key=lambda t: (t[1], t[0]))[0]
        far = min(med, key=lambda t: (-t[1], t[0]))[0]
        mm = float(np.median([m for _, m in med]))
        order = sorted(med, key=lambda t: (abs(t[1] - mm), t[0]))
        mid = next(i for i, _ in order if i not in (near, far))
        if len({near, far, mid}) != 3:
            raise RuntimeError("views not distinct")
        byi = {f["i"]: f for f in F}
        out[split] = {"V-near": {"i": near, "rgb": byi[near]["rgb"], "frac_nonzero_gt_5m": excl[near]},
                      "V-mid": {"i": mid, "rgb": byi[mid]["rgb"], "frac_nonzero_gt_5m": excl[mid]},
                      "V-far": {"i": far, "rgb": byi[far]["rgb"], "frac_nonzero_gt_5m": excl[far]},
                      "median_of_medians_m": mm, "medians_m": {str(i): m for i, m in med}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=list(V.SCENES))
    a = ap.parse_args()
    import cv2
    import PIL
    scene = a.scene
    sd = V.scene_dir(scene)
    if os.path.lexists(sd):
        sys.exit("REFUSED: %s exists (a scene is prepared once; the folder is published atomically, C1)" % sd)
    src = V.src_dir(scene)
    cam_path, cam_text, cam, intr = read_cam_params()
    traj_path, traj = read_traj(scene)
    # everything is built in one staging folder and published by a single rename after every check (C1 fix 2)
    os.makedirs(V.DATA, exist_ok=True)
    stage = os.path.join(V.DATA, ".%s.staging_%d" % (scene, os.getpid()))
    os.makedirs(stage)
    try:
        prep = build(scene, stage, src, cam_path, cam_text, cam, intr, traj_path, traj, cv2, PIL)
        os.rename(stage, sd)
    except BaseException:
        if os.path.exists(stage):
            V.make_writable_tree(stage)
            shutil.rmtree(stage)
        raise
    print("%s: %d frames %s, intrinsics %s; depth re-encoding max err %.3g m (max d16 %d); non-zero > 5 m %.4f; "
          "timestamps median interval %r s; gt round trip %.3g -> %s" % (
              scene, prep["n_frames"], prep["counts"], intr, prep["depth_reencoding"]["max_abs_err_m"],
              prep["depth_reencoding"]["max_d16"], prep["depth_reencoding"]["frac_nonzero_gt_5m"],
              prep["raw_tum"]["median_interval_s"], prep["raw_tum"]["groundtruth_round_trip_max_abs"], sd))


def build(scene, stage, src, cam_path, cam_text, cam, intr, traj_path, traj, cv2, PIL):
    """writes the complete scene into stage/ (frames/, raw_tum/, split.json, SPLIT_v2.txt, views.json, split.lock.json,
    prepare.json); raises on any failed check"""
    SP = lambda name: os.path.join(stage, name)
    # ---- raw_tum (all 2000 raw frames) ----
    rdir = SP("raw_tum")
    ts_facts = write_raw_tum(rdir, traj)
    # ---- selection and split (plan §2.3) ----
    ns = list(range(0, V.REPLICA_N_RAW, V.REPLICA_STEP))
    vm, tm = V.SCENES[scene]["val_mod"], V.SCENES[scene]["test_mod"]
    frames = []
    for i, n in enumerate(ns):
        split = "val" if i % V.SPLIT_MOD == vm else ("test" if i % V.SPLIT_MOD == tm else "train")
        t = float(V.replica_ts(n))                     # plan §2.2: float(tau_n) (C1 fix 1); raw_tum keeps the string
        frames.append({"i": i, "n": n, "split": split, "rgb": "rgb/frame%06d.png" % n, "depth": "depth/depth%06d.png" % n,
                       "rgb_ts": t, "depth_ts": t, "gt_ts": t, "dt_depth": 0.0, "dt_gt": 0.0,
                       "c2w_cv": [[float(x) for x in row] for row in traj[n]],
                       "src_rgb": "results/frame%06d.jpg" % n, "src_depth": "results/depth%06d.png" % n})
    nsplit = {s_: sum(1 for f in frames if f["split"] == s_) for s_ in ("train", "val", "test")}
    if len(frames) != 200 or nsplit != {"train": 150, "val": 25, "test": 25}:
        raise RuntimeError("GATE FAILED (plan §2.3): %d frames, counts %s" % (len(frames), nsplit))
    # ---- clean frames ----
    fdir = SP("frames")
    os.makedirs(os.path.join(fdir, "rgb"))
    os.makedirs(os.path.join(fdir, "depth"))
    per = []
    max_err_all, n_nonzero_all, n_gt5_all, max_d16 = 0.0, 0, 0, 0
    for f in frames:
        sj = os.path.join(src, f["src_rgb"])
        sdp = os.path.join(src, f["src_depth"])
        f["src_rgb_sha256"] = V.sha256_file(sj)
        f["src_depth_sha256"] = V.sha256_file(sdp)
        rgb = pil_rgb(sj)
        if rgb.shape != (intr["h"], intr["w"], 3):
            raise RuntimeError("unexpected RGB shape %s in %s" % (rgb.shape, sj))
        dst = os.path.join(fdir, f["rgb"])
        V.write_rgb_png(dst, rgb)
        if not (np.array_equal(V.read_rgb(dst), rgb) and np.array_equal(pil_rgb(dst), rgb)):
            raise RuntimeError("JPEG->PNG pixels differ for %s" % f["rgb"])
        raw = V.read_depth_u16(sdp)
        raw_pil = pil_any(sdp)
        if raw.shape != (intr["h"], intr["w"]) or raw_pil.shape != raw.shape or not np.array_equal(
                raw_pil.astype(np.int64), raw.astype(np.int64)):
            raise RuntimeError("depth read mismatch (shape or PIL vs cv2) for %s" % sdp)
        d16 = reencode_depth(raw)
        nz_raw = raw > 0
        if not np.array_equal(nz_raw, d16 > 0):
            raise RuntimeError("non-zero set changed by the re-encoding in %s" % sdp)
        err = float(np.abs(d16.astype(np.float64)[nz_raw] / V.DEPTH_PNG_PER_METRE
                           - raw.astype(np.float64)[nz_raw] / V.REPLICA_DEPTH_SCALE).max()) if nz_raw.any() else 0.0
        if not err <= V.DEPTH_REENC_TOL_M:
            raise RuntimeError("re-encoding error %.3g m > %.3g m in %s" % (err, V.DEPTH_REENC_TOL_M, sdp))
        ddst = os.path.join(fdir, f["depth"])
        if not cv2.imwrite(ddst, d16):
            raise RuntimeError("imwrite failed %s" % ddst)
        if not np.array_equal(V.read_depth_u16(ddst), d16):
            raise RuntimeError("depth PNG read-back differs %s" % ddst)
        f["rgb_sha256"] = V.sha256_file(dst)
        f["depth_sha256"] = V.sha256_file(ddst)
        nzc = int(nz_raw.sum())
        gt5 = int((raw.astype(np.float64) / V.REPLICA_DEPTH_SCALE > V.DEPTH_MAX_M).sum())
        per.append({"i": f["i"], "n": f["n"], "reenc_max_abs_err_m": err, "n_nonzero": nzc, "n_gt_5m": gt5,
                    "max_d16": int(d16.max())})
        max_err_all = max(max_err_all, err)
        n_nonzero_all += nzc
        n_gt5_all += gt5
        max_d16 = max(max_d16, int(d16.max()))
    split = {"scene": scene, "sequence": V.SCENES[scene]["seq"], "n_frames": len(frames), "counts": nsplit,
             "rule": "i = n / 10 (raw frame n = 0, 10, ..., 1990); val: i %% 8 == %d, test: i %% 8 == %d, train: rest" % (vm, tm),
             "selection": "every 10th raw Replica frame (plan §2.3, F3)", "association": None, "intrinsics": intr,
             "pose_convention": "OpenCV c2w (x right, y down, z forward), Replica world, metres; traj.txt row n, no flip "
                                "(plan §2.4)",
             "timestamps": "rgb_ts = depth_ts = gt_ts = float(tau_n), tau_n = \"%s\" %% (n / %d) (nominal, plan §2.2); "
                           "raw_tum/*.txt hold the strings" % (V.REPLICA_TS_FMT, V.REPLICA_FPS),
             "frames_dir": "frames/",
             "provenance": {"source": "NICE-SLAM Replica.zip (sha256 %s), extracted by s01_extract.sh" % V.REPLICA_ZIP_SHA256,
                            "src_dir": os.path.relpath(src, V.WS), "traj_txt_sha256": V.sha256_file(traj_path),
                            "cam_params_sha256": V.sha256_file(cam_path),
                            "rgb": "PIL decode of the JPEG, lossless PNG", "depth": "re-encoded 6553.5/m -> 5000/m"},
             "undist_json_sha256": None, "raw_dir": os.path.relpath(V.raw_dir(scene), V.WS),
             "generator_sha256": V.script_hashes(["s03_10_prepare_replica.py", "v2_common.py", "tum_lib.py"]),
             "host": V.host(), "created": V.now_iso(), "frames": frames}
    V.write_json(SP("split.json"), split, readonly=True)
    with open(SP("SPLIT_v2.txt"), "w") as f:
        f.write("# scene %s (%s); %s\n# frames %d: train %d, val %d, test %d\n# columns: split<TAB>i<TAB>rgb_timestamp<TAB>rgb file\n" % (
            scene, V.SCENES[scene]["seq"], split["rule"], len(frames), nsplit["train"], nsplit["val"], nsplit["test"]))
        for fr in frames:
            f.write("%s\t%d\t%s\t%s\n" % (fr["split"], fr["i"], V.replica_ts(fr["n"]), fr["rgb"]))
    os.chmod(SP("SPLIT_v2.txt"), 0o444)
    views = {"scene": scene, "rule": "plan §2.7 (v2 S02-12), clean GT depth 0.1-5.0 m only; frac_nonzero_gt_5m record only "
             "(S02-9)", "views": choose_views(frames, fdir), "created": V.now_iso()}
    V.write_json(SP("views.json"), views, readonly=True)
    V.write_lock(SP("split.lock.json"), [SP(x) for x in V.SPLIT_FILES], {"scene": scene})
    prep = {"scene": scene, "n_frames": len(frames), "counts": nsplit,
            "cam_params": {"path": os.path.relpath(cam_path, V.WS), "sha256": V.sha256_file(cam_path),
                           "text": cam_text, "used_intrinsics": intr, "depth_scale": cam["scale"]},
            "nominal_frame_rate_hz": V.REPLICA_FPS,
            "nominal_frame_rate_note": "Replica has no timestamps; 30 Hz is an assumption (plan §4.3, O6) and must be "
                                       "stated next to every blur number",
            "raw_tum": ts_facts,
            "depth_reencoding": {"rule": "d16 = rint(raw / 6553.5 * 5000), uint16, 0 stays 0", "tol_m": V.DEPTH_REENC_TOL_M,
                                 "max_abs_err_m": max_err_all, "max_d16": max_d16, "nonzero_set_unchanged": True,
                                 "n_nonzero": n_nonzero_all, "n_gt_5m": n_gt5_all,
                                 "frac_nonzero_gt_5m": n_gt5_all / float(n_nonzero_all) if n_nonzero_all else None,
                                 "per_frame": per},
            "jpeg_to_png": {"rule": "PIL Image.open(jpg).convert('RGB') -> cv2.imwrite PNG; PNG read by cv2 and by PIL == "
                                    "the PIL JPEG decode", "n_frames": len(frames), "all_equal": True,
                            "pillow": PIL.__version__, "opencv": cv2.__version__},
            "split_lock_sha256": V.sha256_file(SP("split.lock.json")),
            "published": "built in data/.<scene>.staging_<pid>/ and renamed to data/<scene>/ after every check (C1)",
            "generator_sha256": split["generator_sha256"], "host": V.host(), "created": V.now_iso()}
    V.write_json(SP("prepare.json"), prep, readonly=True)
    V.make_readonly_tree(fdir)
    V.make_readonly_tree(rdir)
    return prep


if __name__ == "__main__":
    main()
