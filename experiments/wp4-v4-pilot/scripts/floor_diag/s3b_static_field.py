"""Static colour-depth registration field over the whole image, from ALL frames, after removing the fitted timing term.

Per frame and per region (3 x 3): best shift s*_r and the region's mean predicted image velocity F_r; static offset
estimate b_r = median_frames (s*_r + F_r * delta_f), delta_f = a * dt_ts + c from s3 (free fit of that scene).
Compared with the predictions of the three registration hypotheses (fr1).

    python s3b_static_field.py fr1|fr3
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402
import s3_registration_timing as S3  # noqa: E402


def main():
    scene = sys.argv[1]
    sd = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}[scene]
    fit = json.load(open(C.OUT / ("s3_regtime_%s.json" % scene)))["summary"]["fits"]["free"]
    a, c = fit["a"], fit["c_ms"] / 1000.0
    frames = json.load(open(C.WP2DATA / sd / "split.json"))["frames"]
    gt = C.load_gt_txt(scene)
    cam = S3.Cam(scene)
    rng = np.random.default_rng(0)
    rows = []
    for f in frames:
        img_dir = C.RAW1 if scene == "fr1" else (C.WP2DATA / sd / "frames")
        rgb = cv2.imread(str(img_dir / f["rgb"]), cv2.IMREAD_COLOR)
        Z = cv2.imread(str(img_dir / f["depth"]), cv2.IMREAD_UNCHANGED).astype(np.float64) / 5000.0
        E = S3.depth_edges(Z)
        rr, cc = np.nonzero(E)
        if len(rr) < 200:
            continue
        Gm = S3.grad_mag(rgb)
        tc = float(f["rgb_ts"])
        T = C.gt_interp(gt, [tc - S3.H_S, tc, tc + S3.H_S])
        delta = a * float(f["dt_depth"]) + c
        for gy in range(3):
            for gx in range(3):
                m = (cc * 3 // Gm.shape[1] == gx) & (rr * 3 // Gm.shape[0] == gy)
                if m.sum() < 150:
                    continue
                r_, c_ = rr[m], cc[m]
                if len(r_) > 2000:
                    p = rng.choice(len(r_), 2000, replace=False)
                    r_, c_ = r_[p], c_[p]
                sx, sy, border, pr = S3.best_shift(Gm, r_, c_)
                if border or pr < 1.15:
                    continue
                uv = np.stack([c_, r_], 1).astype(np.float64)
                x, y = cam.unproject(uv)
                z = Z[r_, c_]
                P = np.stack([x * z, y * z, z], 1)
                W = P @ T[1][:3, :3].T + T[1][:3, 3]
                pp = [cam.project(W @ C.inv(Tk)[:3, :3].T + C.inv(Tk)[:3, 3]) for Tk in (T[0], T[2])]
                Fm = ((pp[1] - pp[0]) / (2 * S3.H_S)).mean(0)
                rows.append([gx, gy, sx + Fm[0] * delta, sy + Fm[1] * delta, sx, sy, float(np.mean(c_)), float(np.mean(r_)),
                             float(np.linalg.norm(Fm))])
    A = np.array(rows)
    out = {"scene": scene, "timing_model": {"a": a, "c_ms": c * 1000}, "regions": {}}
    hyps = ("raw colour grid (WP2 assumption)", "ROS-default pinhole grid", "undistorted pinhole grid with TUM fr1 K")
    for gy in range(3):
        for gx in range(3):
            m = (A[:, 0] == gx) & (A[:, 1] == gy)
            if m.sum() < 10:
                continue
            ctr = np.array([[A[m, 6].mean(), A[m, 7].mean()]])
            rec = {"n_frames": int(m.sum()), "centre_px": ctr[0].round(1).tolist(),
                   "static_shift_px_median": [float(np.median(A[m, 2])), float(np.median(A[m, 3]))],
                   "static_shift_px_iqr": [float(np.subtract(*np.percentile(A[m, 2], [75, 25]))),
                                           float(np.subtract(*np.percentile(A[m, 3], [75, 25])))],
                   "raw_shift_px_median": [float(np.median(A[m, 4])), float(np.median(A[m, 5]))]}
            if scene == "fr1":
                for h in hyps:
                    rec["predicted: " + h] = S3.predicted_shift_field(h, ctr)[0].round(2).tolist()
            out["regions"]["%d,%d" % (gx, gy)] = rec
    if scene == "fr1":
        # which hypothesis fits the 9 regional medians best (rms of measured - predicted, px)
        meas = np.array([r["static_shift_px_median"] for r in out["regions"].values()])
        for h in hyps:
            pred = np.array([r["predicted: " + h] for r in out["regions"].values()])
            out["rms_misfit_px: " + h] = float(np.sqrt(((meas - pred) ** 2).sum(1).mean()))
    json.dump(out, open(C.OUT / ("s3b_static_%s.json" % scene), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
