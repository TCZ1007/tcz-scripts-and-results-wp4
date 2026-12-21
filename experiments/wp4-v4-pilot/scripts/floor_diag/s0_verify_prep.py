"""Q1 evidence: re-derive WP2's fr1 preparation from the raw TUM archive and compare with the prepared frames.

* my distortion formula vs cv2.initUndistortRectifyMap (the map WP2 used);
* prepared depth PNG == cv2.remap(raw depth, INTER_NEAREST) cropped?  prepared RGB vs remap(raw RGB, INTER_LINEAR)?
* depth values: any rescaling?  (ratio of prepared to raw depth at corresponding pixels)
* timestamp offsets of the associated frames (rgb -> depth, rgb -> groundtruth row) for fr1 and fr3.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2
import numpy as np

import fd_common as C


def main():
    out = {}
    Kn, roi = C.fr1_Kn()
    m1, m2 = cv2.initUndistortRectifyMap(C.FR1_K, C.FR1_D, None, Kn, (640, 480), cv2.CV_32FC1)
    vv, uu = np.mgrid[0:479, 0:639]
    uv = np.stack([uu.ravel(), vv.ravel()], 1).astype(np.float64)
    raw = C.undist_to_raw(uv, Kn)
    d = np.abs(raw - np.stack([m1[:479, :639].ravel(), m2[:479, :639].ravel()], 1))
    out["map_formula_vs_cv2_max_px"] = float(d.max())
    # where does the undistorted grid sample the raw image? (extent and displacement)
    disp = raw - uv
    out["undist_displacement_px"] = {"median": float(np.median(np.linalg.norm(disp, axis=1))),
                                     "max": float(np.linalg.norm(disp, axis=1).max())}
    sp = json.load(open(C.WP2DATA / "fr1_desk" / "split.json"))
    frames = sp["frames"]
    n_eq_d, n_tot, rgb_maxdiff, ratios, n_px_diff = 0, 0, [], [], []
    for f in frames[::12]:
        rd = cv2.imread(str(C.RAW1 / f["depth"]), cv2.IMREAD_UNCHANGED)
        rr = cv2.imread(str(C.RAW1 / f["rgb"]), cv2.IMREAD_UNCHANGED)
        pd = cv2.imread(str(C.WP2DATA / "fr1_desk" / "frames" / f["depth"]), cv2.IMREAD_UNCHANGED)
        pr = cv2.imread(str(C.WP2DATA / "fr1_desk" / "frames" / f["rgb"]), cv2.IMREAD_UNCHANGED)
        md = cv2.remap(rd, m1, m2, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)[:479, :639]
        mr = cv2.remap(rr, m1, m2, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)[:479, :639]
        n_tot += 1
        n_eq_d += int(np.array_equal(md, pd))
        n_px_diff.append(int((md != pd).sum()))
        rgb_maxdiff.append(int(np.abs(mr.astype(int) - pr.astype(int)).max()))
        ok = (pd > 0) & (md > 0)
        ratios.append(float(np.median(pd[ok].astype(float) / md[ok].astype(float))))
        # depth value histogram check: are the raw values multiples suggesting pre-scaling?  (record raw dtype/range)
    out["prepared_depth_equals_remap_nearest_of_raw"] = "%d / %d frames identical" % (n_eq_d, n_tot)
    out["prepared_depth_pixels_differing_per_frame_max"] = int(max(n_px_diff))
    out["prepared_rgb_vs_remap_linear_max_abs_DN"] = int(max(rgb_maxdiff))
    out["prepared_over_raw_depth_median_ratio"] = [min(ratios), max(ratios)]
    # timestamps
    for scene, sd in (("fr1", "fr1_desk"), ("fr3", "fr3_long_office_household")):
        s = json.load(open(C.WP2DATA / sd / "split.json"))
        dd = np.array([f["dt_depth"] for f in s["frames"]]) * 1000
        dg = np.array([f["dt_gt"] for f in s["frames"]]) * 1000
        out["timestamps_" + scene] = {
            "n_frames": len(dd), "association": s.get("association"),
            "depth_minus_rgb_ms": {"median": float(np.median(dd)), "p5": float(np.percentile(dd, 5)),
                                   "p95": float(np.percentile(dd, 95)), "min": float(dd.min()), "max": float(dd.max())},
            "gtrow_minus_rgb_ms": {"median": float(np.median(dg)), "mean_abs": float(np.abs(dg).mean()),
                                   "min": float(dg.min()), "max": float(dg.max())},
            "intrinsics": s["intrinsics"], "pose_convention": s["pose_convention"]}
    # raw stream rates (fr1)
    for scene, raw in (("fr1", C.RAW1), ("fr3", C.RAW3)):
        rates = {}
        for nm in ("rgb", "depth", "groundtruth"):
            t = np.array([float(l.split()[0]) for l in open(raw / (nm + ".txt")) if l.strip() and not l.startswith("#")])
            rates[nm] = {"n": int(len(t)), "median_dt_ms": float(np.median(np.diff(t)) * 1000), "t0": float(t[0]), "t1": float(t[-1])}
        out["streams_" + scene] = rates
    json.dump(out, open(C.OUT / "s0_verify_prep.json", "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
