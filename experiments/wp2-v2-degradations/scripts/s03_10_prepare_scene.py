#!/usr/bin/env python
"""s03 (plan §2.1-§2.3, §2.7): association, selection, split, clean frames, fr1 undistortion, representative views, split lock.
  python scripts/s03_10_prepare_scene.py fr3|fr1          (tool only; refuses if split.lock.json exists)
Writes data/<scene_dir>/:
  frames/rgb/*.png, frames/depth/*.png   clean frames of the selected frames only (fr3: byte copies of WP1's raw files, sha256
                                         = WP1 CONVERT_MANIFEST; fr1: undistorted + cropped, plan §2.2); read-only
  undist.json (fr1)                      K, D, K', roi, output intrinsics, TUM page row, map sha256, every output file sha256
  split.json, SPLIT_v2.txt, views.json, split.lock.json (all 0444)
  logs/data/<scene>_attempt1_split_compare.json (fr3: record only, S02-13)
Poses: the associated groundtruth row (no interpolation), OpenCV c2w (tum_lib.pose_c2w). CPU only.
"""
import argparse
import os
import shutil
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402

import tum_lib as tl  # noqa: E402
import v2_common as V  # noqa: E402


def associate(raw):
    """identical to WP1 10_tum_to_ns.py: rgb->depth then rgb(with depth)->groundtruth, |dt| < 0.02 s, greedy one-to-one,
    sorted by RGB time. Returns (frames, rgb, dep, gt, counts)."""
    rgb = tl.read_tum_list(os.path.join(raw, "rgb.txt"))
    dep = tl.read_tum_list(os.path.join(raw, "depth.txt"))
    gt = tl.read_tum_list(os.path.join(raw, "groundtruth.txt"))
    a1 = tl.associate_one_to_one([r[0] for r in rgb], [d[0] for d in dep], tl.MAX_DT_DEPTH_S)
    rgb_with_depth = [i for i, _, _ in a1]
    a2 = tl.associate_one_to_one([rgb[i][0] for i in rgb_with_depth], [g[0] for g in gt], tl.MAX_DT_GT_S)
    d_of = {i: (j, dt) for i, j, dt in a1}
    frames = []
    for kk, ig, dtg in a2:
        i_rgb = rgb_with_depth[kk]
        j_dep, dtd = d_of[i_rgb]
        frames.append({"i_rgb": i_rgb, "i_dep": j_dep, "i_gt": ig, "dt_depth": dtd, "dt_gt": dtg})
    frames.sort(key=lambda f: rgb[f["i_rgb"]][0])
    counts = {"rgb": len(rgb), "depth": len(dep), "groundtruth": len(gt), "associated": len(frames),
              "dropped_rgb_no_depth": len(rgb) - len(a1), "dropped_no_gt": len(a1) - len(a2),
              "associated_over_rgb": len(frames) / float(len(rgb))}
    return frames, rgb, dep, gt, counts


def pose_of(gtrow):
    return tl.pose_c2w(*[float(x) for x in gtrow[2][:7]])


def select_fr3(raw):
    """plan §2.1: WP1's 249 selected frames (CONVERT_MANIFEST order); association re-run and compared (D02 records it)"""
    cm = V.read_json(V.WP1_FR3_CONVERT)
    gt = tl.read_tum_list(os.path.join(raw, "groundtruth.txt"))
    by_ts = {}
    for r in gt:
        by_ts.setdefault(r[1], r)
    sel = []
    for f in cm["selected_frames"]:
        sel.append({"rgb_src": f["rgb_path"], "depth_src": f["depth_path"], "rgb_ts": f["rgb_ts"], "depth_ts": f["depth_ts"],
                    "gt_ts": f["gt_ts"], "dt_depth": float(f["depth_ts"]) - float(f["rgb_ts"]),
                    "dt_gt": float(f["gt_ts"]) - float(f["rgb_ts"]), "c2w_cv": pose_of(by_ts[f["gt_ts"]]),
                    "src_rgb_sha256": f["rgb_sha256"], "src_depth_sha256": f["depth_sha256"]})
    frames, rgb, dep, gtl, counts = associate(raw)
    re_sel = [rgb[frames[i]["i_rgb"]][2][0] for i in range(0, len(frames), tl.STEP)]
    counts["wp1_selected"] = len(sel)
    counts["reassociation_equals_wp1_selection"] = re_sel == [s["rgb_src"] for s in sel]
    return sel, counts


def select_fr1(raw):
    """plan §2.2: association as WP1, every 2nd associated frame (0, 2, 4, ...); gate 200..400 selected"""
    frames, rgb, dep, gt, counts = associate(raw)
    sel = []
    for i in range(0, len(frames), V.FR1_STEP):
        f = frames[i]
        sel.append({"rgb_src": rgb[f["i_rgb"]][2][0], "depth_src": dep[f["i_dep"]][2][0], "rgb_ts": rgb[f["i_rgb"]][1],
                    "depth_ts": dep[f["i_dep"]][1], "gt_ts": gt[f["i_gt"]][1], "dt_depth": f["dt_depth"], "dt_gt": f["dt_gt"],
                    "c2w_cv": pose_of(gt[f["i_gt"]])})
    counts["selected"] = len(sel)
    if not (V.FR1_SEL_MIN <= len(sel) <= V.FR1_SEL_MAX):
        sys.exit("GATE FAILED (plan §2.2): selected %d not in [%d, %d]; nothing written. Stop and report." % (
            len(sel), V.FR1_SEL_MIN, V.FR1_SEL_MAX))
    return sel, counts


# --------------------------------------------------------------------------------------- fr1 undistortion
def undist_params():
    """plan §2.2: K' , roi = getOptimalNewCameraMatrix(K, D, (640,480), alpha=0); maps CV_32FC1 to K'"""
    import cv2
    K = np.array([[V.FR1_K[0], 0, V.FR1_K[2]], [0, V.FR1_K[1], V.FR1_K[3]], [0, 0, 1.0]])
    D = np.array(V.FR1_D, dtype=np.float64)
    Kn, roi = cv2.getOptimalNewCameraMatrix(K, D, (640, 480), 0)
    m1, m2 = cv2.initUndistortRectifyMap(K, D, None, Kn, (640, 480), cv2.CV_32FC1)
    x, y, w, h = [int(v) for v in roi]
    if w <= 0 or h <= 0:
        raise RuntimeError("empty roi %s" % (roi,))
    intr = {"fx": float(Kn[0, 0]), "fy": float(Kn[1, 1]), "cx": float(Kn[0, 2]) - x, "cy": float(Kn[1, 2]) - y, "w": w, "h": h}
    return {"K": K, "D": D, "Kn": Kn, "roi": (x, y, w, h), "map1": m1, "map2": m2, "intr": intr}


def undistort(img, par, nearest):
    import cv2
    out = cv2.remap(img, par["map1"], par["map2"], cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    x, y, w, h = par["roi"]
    return np.ascontiguousarray(out[y:y + h, x:x + w])


# ------------------------------------------------------------------------------------------- views (§2.7)
def median_valid_depth(path):
    d = V.read_depth_u16(path).astype(np.float64) / V.DEPTH_PNG_PER_METRE
    v = d[(d >= V.DEPTH_MIN_M) & (d <= V.DEPTH_MAX_M)]
    return float(np.median(v)) if len(v) else float("nan")


def choose_views(frames, scene):
    """plan §2.7 per held-out split: V-near = smallest median valid GT depth, V-far = largest, V-mid = closest to the median
    of the split's medians; ties -> smaller index; V-mid moves to the next closest if it coincides with near/far"""
    out = {}
    for split in ("val", "test"):
        F = [f for f in frames if f["split"] == split]
        med = [(f["i"], median_valid_depth(V.frame_path(scene, f["depth"]))) for f in F]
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
        out[split] = {"V-near": {"i": near, "rgb": byi[near]["rgb"]}, "V-mid": {"i": mid, "rgb": byi[mid]["rgb"]},
                      "V-far": {"i": far, "rgb": byi[far]["rgb"]}, "median_of_medians_m": mm,
                      "medians_m": {str(i): m for i, m in med}}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["fr1", "fr3"])
    a = ap.parse_args()
    scene = a.scene
    sd = V.scene_dir(scene)
    lock = V.P(scene, "split.lock.json")
    if os.path.exists(lock) or os.path.exists(os.path.join(sd, "frames")):
        sys.exit("REFUSED: %s already prepared (split.lock.json or frames/ exists)" % scene)
    raw = V.raw_dir(scene)
    os.makedirs(sd, exist_ok=True)
    if scene == "fr1":
        rc = V.read_json(V.P("fr1", "RAW_CHECK.json"))
        if not rc.get("ok"):
            sys.exit("fr1 RAW_CHECK.json not ok")
        ev = V.read_json(os.path.join(V.LOGS_DATA, "tum_calib_evidence.json"))
        if not ev.get("equals_frozen_constants"):
            sys.exit("TUM calibration evidence does not match the frozen constants")
        sel, counts = select_fr1(raw)
    else:
        sel, counts = select_fr3(raw)
    n = len(sel)
    vm, tm = V.SCENES[scene]["val_mod"], V.SCENES[scene]["test_mod"]
    frames = []
    for i, s in enumerate(sel):
        split = "val" if i % V.SPLIT_MOD == vm else ("test" if i % V.SPLIT_MOD == tm else "train")
        frames.append({"i": i, "split": split, "rgb": s["rgb_src"], "depth": s["depth_src"], "rgb_ts": s["rgb_ts"],
                       "depth_ts": s["depth_ts"], "gt_ts": s["gt_ts"], "dt_depth": s["dt_depth"], "dt_gt": s["dt_gt"],
                       "c2w_cv": [[float(x) for x in row] for row in s["c2w_cv"]]})
    # ---- clean frames (temp dir, then rename) ----
    fdir = os.path.join(sd, "frames")
    tmp = fdir + ".tmp_%d" % os.getpid()
    os.makedirs(os.path.join(tmp, "rgb"))
    os.makedirs(os.path.join(tmp, "depth"))
    undist = None
    if scene == "fr3":
        intr = dict(V.FR3_INTR)
        for f, s in zip(frames, sel):
            for key, src_sha in (("rgb", s["src_rgb_sha256"]), ("depth", s["src_depth_sha256"])):
                dst = os.path.join(tmp, f[key])
                shutil.copyfile(os.path.join(raw, f[key]), dst)
                f[key + "_sha256"] = V.sha256_file(dst)
                if f[key + "_sha256"] != src_sha:
                    sys.exit("copy of %s does not match WP1 CONVERT_MANIFEST sha256" % f[key])
        prov = {"source": "WP1 raw TUM files (read-only), byte copies of the 249 selected frames", "wp1_convert_manifest":
                os.path.relpath(V.WP1_FR3_CONVERT, V.VAMR), "wp1_convert_manifest_sha256": V.sha256_file(V.WP1_FR3_CONVERT)}
    else:
        import cv2
        par = undist_params()
        intr = par["intr"]
        for f in frames:
            rgb = cv2.imread(os.path.join(raw, f["rgb"]), cv2.IMREAD_UNCHANGED)
            dep = cv2.imread(os.path.join(raw, f["depth"]), cv2.IMREAD_UNCHANGED)
            if rgb is None or rgb.dtype != np.uint8 or rgb.shape != (480, 640, 3) or dep is None or dep.dtype != np.uint16 \
                    or dep.shape != (480, 640):
                sys.exit("unexpected raw image %s / %s" % (f["rgb"], f["depth"]))
            for key, img, nearest in (("rgb", rgb, False), ("depth", dep, True)):
                dst = os.path.join(tmp, f[key])
                if not cv2.imwrite(dst, undistort(img, par, nearest)):
                    sys.exit("imwrite failed %s" % dst)
                f[key + "_sha256"] = V.sha256_file(dst)
        ones = undistort(np.ones((480, 640), np.float32), par, False)
        ev = V.read_json(os.path.join(V.LOGS_DATA, "tum_calib_evidence.json"))
        undist = {"K": par["K"], "D": par["D"], "D_order": "OpenCV (k1, k2, p1, p2, k3)", "Kn_full": par["Kn"],
                  "roi_xywh": list(par["roi"]), "output_size_wh": [intr["w"], intr["h"]], "intrinsics_out": intr,
                  "alpha": 0, "map_type": "CV_32FC1", "rgb_interp": "INTER_LINEAR", "depth_interp": "INTER_NEAREST",
                  "border": "BORDER_CONSTANT 0", "depth_scale": "unchanged (5000 = 1 m); assumption: TUM fr1 depth is registered to "
                  "the raw colour pixel grid, so the same map is applied (plan §2.2)",
                  "map1_sha256": V.sha256_bytes(par["map1"].tobytes()), "map2_sha256": V.sha256_bytes(par["map2"].tobytes()),
                  "ones_image_min_in_crop_linear": float(ones.min()),
                  "tum_page": {"url": ev["url"], "page_sha256": ev["page_sha256"], "fr1_rgb_row": ev["fr1_rgb_rows"][0],
                               "header_row": ev["header_row"], "notes_on_undistortion": ev["notes_on_undistortion"]},
                  "files_sha256": {f[k]: f[k + "_sha256"] for f in frames for k in ("rgb", "depth")},
                  "cv2_version": cv2.__version__, "host": V.host(), "created": V.now_iso()}
        prov = {"source": "fr1 archive (RAW_CHECK.json), undistorted + cropped (undist.json)"}
    os.rename(tmp, fdir)
    V.make_readonly_tree(fdir)
    if undist is not None:
        V.write_json(V.P(scene, "undist.json"), undist, readonly=True)
    for f in frames:
        f["src_rgb"] = f["rgb"]
        f["src_depth"] = f["depth"]
    nsplit = {s: sum(1 for f in frames if f["split"] == s) for s in ("train", "val", "test")}
    split = {"scene": scene, "sequence": V.SCENES[scene]["seq"], "n_frames": n, "counts": nsplit,
             "rule": "i = selected-frame time index; val: i %% 8 == %d, test: i %% 8 == %d, train: rest" % (vm, tm),
             "selection": "WP1 CONVERT_MANIFEST selected_frames (every 10th associated)" if scene == "fr3" else
             "every 2nd associated frame (0, 2, 4, ...)", "association": counts, "intrinsics": intr,
             "pose_convention": "OpenCV c2w (x right, y down, z forward), TUM world, metres; associated groundtruth row, "
                                "no interpolation", "frames_dir": "frames/", "provenance": prov,
             "undist_json_sha256": V.sha256_file(V.P(scene, "undist.json")) if undist is not None else None,
             "raw_dir": os.path.relpath(raw, V.VAMR),
             "generator_sha256": V.script_hashes(["s03_10_prepare_scene.py", "v2_common.py", "tum_lib.py"]),
             "host": V.host(), "created": V.now_iso(), "frames": frames}
    V.write_json(V.P(scene, "split.json"), split, readonly=True)
    with open(V.P(scene, "SPLIT_v2.txt"), "w") as f:
        f.write("# scene %s (%s); %s\n# frames %d: train %d, val %d, test %d\n# columns: split<TAB>i<TAB>rgb_timestamp<TAB>rgb file\n" % (
            scene, V.SCENES[scene]["seq"], split["rule"], n, nsplit["train"], nsplit["val"], nsplit["test"]))
        for fr in frames:
            f.write("%s\t%d\t%s\t%s\n" % (fr["split"], fr["i"], fr["rgb_ts"], fr["rgb"]))
    os.chmod(V.P(scene, "SPLIT_v2.txt"), 0o444)
    views = {"scene": scene, "rule": "plan §2.7 (S02-12), clean GT depth only", "views": choose_views(frames, scene),
             "created": V.now_iso()}
    V.write_json(V.P(scene, "views.json"), views, readonly=True)
    V.write_lock(lock, [V.P(scene, x) for x in V.SPLIT_FILES], {"scene": scene})
    # ---- record only: compare with the old attempt's split (S02-13) ----
    if scene == "fr3":
        old = os.path.join(V.ATTEMPT1, "data", "fr3_long_office_household", "SPLIT_v2.txt")
        cmp = {"old_file": os.path.relpath(old, V.VAMR), "exists": os.path.exists(old)}
        if cmp["exists"]:
            rows = [l.rstrip("\n").split("\t") for l in open(old) if l.strip() and not l.startswith("#")]
            cmp["old_sha256"] = V.sha256_file(old)
            cmp["n_old_rows"] = len(rows)
            new = {(fr["split"], fr["rgb"]) for fr in frames}
            oldset = set()
            for r in rows:
                sp = next((x for x in r if x in ("train", "val", "test")), None)
                fn = next((x for x in r if x.startswith("rgb/")), None)
                oldset.add((sp, fn))
            cmp["same_split_assignment"] = oldset == new
            cmp["n_differ"] = len(oldset ^ new)
        V.write_json(os.path.join(V.LOGS_DATA, "%s_attempt1_split_compare.json" % scene), cmp)
        print("attempt-1 split comparison (record only): %s" % {k: v for k, v in cmp.items() if k != "old_file"})
    print("%s: %d frames (train %d / val %d / test %d), intrinsics %s, counts %s" % (
        scene, n, nsplit["train"], nsplit["val"], nsplit["test"], intr, counts))


if __name__ == "__main__":
    main()
