#!/usr/bin/env python
"""M-data steps 2-5 (EXPERIMENT_PLAN §4, §12 item 3): associate, down-sample, split, convert TUM RGB-D to a nerfstudio
dataset, build the initial point cloud (twice, sha256 must match). Written for this workspace (no file copied).

  python scripts/10_tum_to_ns.py --split A      # writes data/tum_ns/fr3_long_office_household_s10/ + outputs/SPLIT_..._A.txt
  python scripts/10_tum_to_ns.py --split B      # optional (plan B0-B): adds transforms_B.json, init_points_B.ply, ... next to A

Reads only data/tum/<seq>/ (read-only, digest-checked against DATA_MANIFEST.json). Writes only the derived directory and the
split file; refuses to overwrite anything. Gates (plan §3): associated N in [2000, 3009] and selected frames in [200, 300];
if a gate fails nothing is written and the exit code is 3 (stop and ask; do not change the step).
Run: conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1; python scripts/10_tum_to_ns.py --split A </dev/null
"""
import argparse
import csv
import json
import math
import os
import stat
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tum_lib as t  # noqa: E402

WS = "/home/ryan/ws/vamr/wp1"
RAW = "%s/data/tum/%s" % (WS, t.SEQ)
MANIFEST = "%s/data/tum/DATA_MANIFEST.json" % WS
NS_DIR = "%s/data/tum_ns/%s_s%d" % (WS, t.SEQ_SHORT, t.STEP)
SPLIT_FILE = "%s/outputs/SPLIT_%s_%%s.txt" % (WS, t.SEQ_SHORT)


def load_png_rgb(path):
    from PIL import Image
    a = np.array(Image.open(path))
    return a


def load_png_depth(path):
    import cv2
    return cv2.imread(path, cv2.IMREAD_ANYDEPTH)


def speed_stats(gt_rows):
    """translational (m/s) and angular (rad/s) speed of the whole groundtruth stream (finite differences)"""
    ts = np.array([r[0] for r in gt_rows])
    P = np.array([[float(x) for x in r[2][:3]] for r in gt_rows])
    Q = [t.quat_to_rot(*[float(x) for x in r[2][3:7]]) for r in gt_rows]
    dt = np.diff(ts)
    ok = dt > 0
    v = np.linalg.norm(np.diff(P, axis=0), axis=1)[ok] / dt[ok]
    w = []
    for k in np.nonzero(ok)[0]:
        R = Q[k].T @ Q[k + 1]
        c = np.clip((np.trace(R) - 1) / 2, -1, 1)
        w.append(math.acos(c) / dt[k])
    w = np.array(w)
    s = lambda x: {"median": float(np.median(x)), "p95": float(np.percentile(x, 95)), "max": float(x.max())}
    return {"transl_m_per_s": s(v), "angular_rad_per_s": s(w)}


def ro(path):
    os.chmod(path, 0o444)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["A", "B"], default="A")
    ap.add_argument("--dry-run", action="store_true", help="association + gates only; writes nothing")
    a = ap.parse_args()
    sfx = "A" if a.split == "A" else "B"
    t0 = time.time()
    man = json.load(open(MANIFEST))
    digest, _ = t.tree_digest(RAW)
    if digest != man["files_digest_sha256"]:
        sys.exit("raw data digest %s != manifest %s" % (digest, man["files_digest_sha256"]))
    print("raw digest == manifest: %s" % digest[:16])

    # ---- association (plan §3, §4 step 2) -------------------------------------------------------
    rgb = t.read_tum_list(RAW + "/rgb.txt")
    dep = t.read_tum_list(RAW + "/depth.txt")
    gt = t.read_tum_list(RAW + "/groundtruth.txt")
    a1 = t.associate_one_to_one([r[0] for r in rgb], [d[0] for d in dep], t.MAX_DT_DEPTH_S)       # rgb -> depth
    rgb_with_depth = [i for i, _, _ in a1]
    a2 = t.associate_one_to_one([rgb[i][0] for i in rgb_with_depth], [g[0] for g in gt], t.MAX_DT_GT_S)   # rgb -> gt
    d_of = {i: (j, dt) for i, j, dt in a1}
    frames = []
    for k, ig, dtg in a2:
        i_rgb = rgb_with_depth[k]
        j_dep, dtd = d_of[i_rgb]
        frames.append({"i_rgb": i_rgb, "i_dep": j_dep, "i_gt": ig, "dt_depth": dtd, "dt_gt": dtg})
    frames.sort(key=lambda f: rgb[f["i_rgb"]][0])
    N = len(frames)
    n_dropped_no_depth = len(rgb) - len(a1)
    n_dropped_no_gt = len(a1) - len(a2)
    sel = t.select_indices(N, t.STEP)
    n_sel = len(sel)
    print("rgb=%d depth=%d gt=%d | associated N=%d (dropped: no depth %d, no gt %d) | selected %d" % (
        len(rgb), len(dep), len(gt), N, n_dropped_no_depth, n_dropped_no_gt, n_sel))
    if not (t.N_ASSOC_MIN <= N <= t.N_ASSOC_MAX and t.N_SEL_MIN <= n_sel <= t.N_SEL_MAX):
        print("GATE FAILED: N=%d must be in [%d, %d] and selected %d in [%d, %d] (plan §3). Nothing written. Stop and ask." % (
            N, t.N_ASSOC_MIN, t.N_ASSOC_MAX, n_sel, t.N_SEL_MIN, t.N_SEL_MAX))
        sys.exit(3)

    if a.dry_run:
        print("dry run: gates passed, nothing written")
        sys.exit(0)
    labels = t.split_A(n_sel) if a.split == "A" else t.split_B(n_sel)
    S = []
    for k, fi in enumerate(sel):
        f = frames[fi]
        gtrow = gt[f["i_gt"]][2]
        c2w_cv = t.pose_c2w(*[float(x) for x in gtrow[:7]])
        S.append({"k": k, "assoc_index": fi, "split": labels[k], "rgb_ts": rgb[f["i_rgb"]][1], "rgb_path": rgb[f["i_rgb"]][2][0],
                  "depth_ts": dep[f["i_dep"]][1], "depth_path": dep[f["i_dep"]][2][0], "gt_ts": gt[f["i_gt"]][1],
                  "dt_depth": f["dt_depth"], "dt_gt": f["dt_gt"], "c2w_cv": c2w_cv, "c2w_gl": t.cv_to_gl(c2w_cv)})
    for s in S:
        for p in (s["rgb_path"], s["depth_path"]):
            if not os.path.isfile(os.path.join(RAW, p)):
                sys.exit("missing source file " + p)
    # nerfstudio sorts frames by file path; its test list order must equal time order (fixed-width timestamps)
    paths = [s["rgb_path"] for s in S]
    sort_equals_time = sorted(paths) == paths

    # ---- outputs: refuse to overwrite ------------------------------------------------------------
    os.makedirs(os.path.dirname(NS_DIR), exist_ok=True)
    tf_name = "transforms.json" if a.split == "A" else "transforms_B.json"
    ply_name = "init_points_%s.ply" % sfx
    idx_name = "frames_index.csv" if a.split == "A" else "frames_index_B.csv"
    cm_name = "CONVERT_MANIFEST.json" if a.split == "A" else "CONVERT_MANIFEST_B.json"
    if a.split == "A":
        if os.path.exists(NS_DIR):
            sys.exit(NS_DIR + " exists; refusing to overwrite")
        os.mkdir(NS_DIR)
        os.symlink(RAW + "/rgb", NS_DIR + "/rgb")
        os.symlink(RAW + "/depth", NS_DIR + "/depth")
    else:
        if not os.path.isdir(NS_DIR) or not os.path.exists(NS_DIR + "/transforms.json"):
            sys.exit("split B needs the split-A directory first")
        os.chmod(NS_DIR, 0o755)
    for fn in (tf_name, ply_name, idx_name, cm_name):
        if os.path.exists(os.path.join(NS_DIR, fn)):
            sys.exit(fn + " exists; refusing to overwrite")
    split_path = SPLIT_FILE % sfx
    if os.path.exists(split_path):
        sys.exit(split_path + " exists; refusing to overwrite")

    # ---- split file (plan §4 step 3) -------------------------------------------------------------
    rule = ("selected index i (0-based, every %dth associated frame) %% %d == 0 -> test" % (t.STEP, t.SPLIT_A_MODULUS)) if a.split == "A" \
        else "selected index in [round(%.2f N), round(%.2f N)) -> test (round = floor(x+0.5))" % (t.SPLIT_B_LO, t.SPLIT_B_HI)
    with open(split_path, "w") as f:
        f.write("# sequence: %s\n# step: %d (30 Hz -> ~3 Hz, from associated frame 0)\n# max dt rgb-depth %.3f s, rgb-groundtruth %.3f s (greedy one-to-one)\n"
                "# rule: %s\n# frames: %d selected, %d train, %d test (associated N=%d)\n# columns: split<TAB>rgb_timestamp<TAB>file_path\n" % (
                    t.SEQ, t.STEP, t.MAX_DT_DEPTH_S, t.MAX_DT_GT_S, rule, n_sel, labels.count("train"), labels.count("test"), N))
        for s in S:
            f.write("%s\t%s\t%s\n" % (s["split"], s["rgb_ts"], s["rgb_path"]))
    ro(split_path)

    # ---- frames_index.csv (record only; Laplacian variance is NOT used to filter, plan §4 step 4) --
    rows = []
    for s in S:
        rgb_img = load_png_rgb(os.path.join(RAW, s["rgb_path"]))
        dep_img = load_png_depth(os.path.join(RAW, s["depth_path"]))
        d = dep_img.astype(np.float64) / t.DEPTH_PNG_PER_METRE
        inr = (d >= t.DEPTH_MIN_M) & (d <= t.DEPTH_MAX_M)
        rows.append({"k": s["k"], "split": s["split"], "rgb_ts": s["rgb_ts"], "depth_ts": s["depth_ts"], "gt_ts": s["gt_ts"],
                     "dt_depth_s": "%.6f" % s["dt_depth"], "dt_gt_s": "%.6f" % s["dt_gt"],
                     "laplacian_var": "%.3f" % t.laplacian_variance(rgb_img),
                     "valid_frac": "%.5f" % inr.mean(), "out_of_range_frac": "%.5f" % ((d > 0) & ~inr).mean(),
                     "gt_zero_frac": "%.5f" % (d == 0).mean(), "frac_over_4m": "%.5f" % (d > 4.0).mean()})
    with open(os.path.join(NS_DIR, idx_name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # ---- PLY: training frames only, built twice (plan §4 step 5, D07) --------------------------------
    train = [s for s in S if s["split"] == "train"]

    def build(path):
        gen = ((load_png_rgb(os.path.join(RAW, s["rgb_path"])), load_png_depth(os.path.join(RAW, s["depth_path"])), s["c2w_cv"]) for s in train)
        r = t.build_init_points(gen)
        t.write_ply(path, r["xyz"].astype(np.float32), r["rgb"])
        return r

    ply1 = os.path.join(NS_DIR, ply_name)
    r1 = build(ply1)
    tmp2 = ply1 + ".rebuild.tmp"
    build(tmp2)
    sha1, sha2 = t.sha256_file(ply1), t.sha256_file(tmp2)
    os.remove(tmp2)
    print("PLY: frames=%d raw=%d voxel=%d final=%d cap=%s sha256 %s / rebuild %s" % (
        r1["n_frames"], r1["n_raw_points"], r1["n_after_voxel"], r1["n_final"], r1["cap_applied"], sha1[:16], sha2[:16]))
    ro(ply1)

    # ---- transforms.json (plan §4 step 4) ----------------------------------------------------------
    tf = {"camera_model": "PINHOLE", "fl_x": t.INTR["fx"], "fl_y": t.INTR["fy"], "cx": t.INTR["cx"], "cy": t.INTR["cy"],
          "w": t.INTR["w"], "h": t.INTR["h"], "ply_file_path": ply_name,
          "train_filenames": [s["rgb_path"] for s in S if s["split"] == "train"],
          "val_filenames": [s["rgb_path"] for s in S if s["split"] == "test"],
          "test_filenames": [s["rgb_path"] for s in S if s["split"] == "test"],
          "frames": [{"file_path": s["rgb_path"], "depth_file_path": s["depth_path"],
                      "transform_matrix": [[float(x) for x in row] for row in s["c2w_gl"]]} for s in S]}
    tfp = os.path.join(NS_DIR, tf_name)
    with open(tfp, "w") as f:
        json.dump(tf, f, indent=1)
    ro(tfp)
    ro(os.path.join(NS_DIR, idx_name))

    # ---- CONVERT_MANIFEST (plan §4 step 4) ------------------------------------------------------------
    dtd = np.abs([s["dt_depth"] for s in S])
    dtg = np.abs([s["dt_gt"] for s in S])
    all_dtd = np.abs([f["dt_depth"] for f in frames])
    all_dtg = np.abs([f["dt_gt"] for f in frames])
    spd = speed_stats(gt)
    st = lambda x: {"median": float(np.median(x)), "max": float(x.max()), "frac_over_0.01s": float((x > 0.01).mean())}
    cm = {
        "script": "scripts/10_tum_to_ns.py", "split": a.split, "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "raw_files_digest_sha256": digest, "raw_digest_equals_manifest": digest == man["files_digest_sha256"],
        "constants": {k: getattr(t, k) for k in (
            "SEQ", "TGZ_URL", "DEPTH_PNG_PER_METRE", "DEPTH_UNIT_SCALE_FACTOR", "MAX_DT_DEPTH_S", "MAX_DT_GT_S", "STEP",
            "N_ASSOC_MIN", "N_ASSOC_MAX", "SPLIT_A_MODULUS", "SPLIT_B_LO", "SPLIT_B_HI", "DEPTH_MIN_M", "DEPTH_MAX_M", "ALPHA_MIN",
            "PLY_PIXEL_STRIDE", "PLY_VOXEL_M", "PLY_MAX_POINTS", "PLY_SEED")},
        "intrinsics": {"values": t.INTR, "source": man["intrinsics"]["source"], "docs_evidence": man["intrinsics"]["docs_evidence"]},
        "gl_flip": "c2w_gl = c2w_cv @ diag(1,-1,-1,1)",
        "counts": {"rgb": len(rgb), "depth": len(dep), "groundtruth": len(gt), "associated_N": N, "dropped_rgb_no_depth": n_dropped_no_depth,
                   "dropped_rgb_no_groundtruth": n_dropped_no_gt, "selected": n_sel, "train": labels.count("train"),
                   "test": labels.count("test"), "associated_over_rgb": N / len(rgb)},
        "dt_all_associated": {"depth": st(all_dtd), "groundtruth": st(all_dtg)},
        "dt_selected": {"depth": st(dtd), "groundtruth": st(dtg)},
        "groundtruth_speed": spd,
        "pose_time_error_bound": {"transl_m": float(all_dtg.max() * spd["transl_m_per_s"]["max"]),
                                  "angular_rad": float(all_dtg.max() * spd["angular_rad_per_s"]["max"]),
                                  "note": "max |dt_gt| (all associated frames) x max groundtruth speed; nearest-neighbour pose, no interpolation"},
        "rgb_path_sort_equals_time_order": sort_equals_time,
        "sha256": {"transforms_json": t.sha256_file(tfp), "ply": sha1, "ply_rebuild": sha2, "split_file": t.sha256_file(split_path),
                   "frames_index": t.sha256_file(os.path.join(NS_DIR, idx_name))},
        "ply": {"file": ply_name, "n_source_frames": r1["n_frames"], "n_raw_points": r1["n_raw_points"], "n_after_voxel": r1["n_after_voxel"],
                "cap_applied": r1["cap_applied"], "n_final": r1["n_final"], "source_frame_timestamps": [s["rgb_ts"] for s in train]},
        "symlinks": {"rgb": os.readlink(NS_DIR + "/rgb"), "depth": os.readlink(NS_DIR + "/depth")},
        "selected_frames": [{"k": s["k"], "split": s["split"], "rgb_path": s["rgb_path"], "depth_path": s["depth_path"],
                             "rgb_sha256": man["file_sha256"][s["rgb_path"]], "depth_sha256": man["file_sha256"][s["depth_path"]],
                             "rgb_ts": s["rgb_ts"], "depth_ts": s["depth_ts"], "gt_ts": s["gt_ts"]} for s in S],
        "wall_s": time.time() - t0,
    }
    cmp_ = os.path.join(NS_DIR, cm_name)
    with open(cmp_, "w") as f:
        json.dump(cm, f, indent=1)
    ro(cmp_)
    os.chmod(NS_DIR, 0o555)
    print("wrote %s: %d frames (%d train / %d test), transforms %s, split file %s" % (
        NS_DIR, n_sel, labels.count("train"), labels.count("test"), cm["sha256"]["transforms_json"][:16], cm["sha256"]["split_file"][:16]))


if __name__ == "__main__":
    main()
