"""Where do depth discontinuities sit relative to colour edges, and does the offset follow the image motion?

Per frame: the 2D shift s* that moves the depth-discontinuity pixels (foreground side) onto the strongest colour edges
(maximum of the mean colour-gradient magnitude sampled at p + s, integer search +-R px, quadratic sub-pixel peak).
Model:  s* = b - F * delta,  F = mean predicted image velocity (px/s) of those pixels from the reference motion,
        delta = capture time of depth minus capture time of colour = a * (t_depth - t_rgb from the timestamps) + c.
b is the static registration offset; a, c tell whether the timestamps carry the real colour-depth timing.
Also: static offset per image region on slow frames, compared with what the registration hypotheses predict
(depth on the raw colour grid -> 0; on a ROS-default pinhole grid; on an undistorted pinhole grid with TUM's fr1 K).
Raw images only (fr1 from the TUM archive, fr3 prepared = raw byte copies).  Reads the reference (velocities only).

    python s3_registration_timing.py fr1|fr3
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2  # noqa: E402
import numpy as np  # noqa: E402

import fd_common as C  # noqa: E402

R = 20
MAX_PTS = 4000
H_S = 0.005


def depth_edges(Z):
    """foreground-side pixels of depth jumps between two valid neighbours (> max(0.1 m, 8 %))."""
    h, w = Z.shape
    E = np.zeros((h, w), bool)
    for ax in (0, 1):
        a = Z[:-1, :] if ax == 0 else Z[:, :-1]
        b = Z[1:, :] if ax == 0 else Z[:, 1:]
        ok = (a > 0) & (b > 0)
        jump = ok & (np.abs(a - b) > np.maximum(0.1, 0.08 * np.minimum(a, b)))
        fa = jump & (a < b)
        fb = jump & (b < a)
        if ax == 0:
            E[:-1, :] |= fa
            E[1:, :] |= fb
        else:
            E[:, :-1] |= fa
            E[:, 1:] |= fb
    m = R + 2
    E[:m, :] = False; E[-m:, :] = False; E[:, :m] = False; E[:, -m:] = False
    return E


def grad_mag(rgb):
    g = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 1.0)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    m = np.sqrt(gx * gx + gy * gy)
    return m / max(float(np.percentile(m, 99)), 1e-6)


def best_shift(Gm, rows, cols):
    sc = np.zeros((2 * R + 1, 2 * R + 1))
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            sc[dy + R, dx + R] = Gm[rows + dy, cols + dx].mean()
    iy, ix = np.unravel_index(np.argmax(sc), sc.shape)
    sx, sy = float(ix - R), float(iy - R)
    if 0 < ix < 2 * R and 0 < iy < 2 * R:
        dxx = sc[iy, ix + 1] - 2 * sc[iy, ix] + sc[iy, ix - 1]
        dyy = sc[iy + 1, ix] - 2 * sc[iy, ix] + sc[iy - 1, ix]
        if dxx < 0:
            sx += 0.5 * (sc[iy, ix - 1] - sc[iy, ix + 1]) / dxx
        if dyy < 0:
            sy += 0.5 * (sc[iy - 1, ix] - sc[iy + 1, ix]) / dyy
    edge = not (0 < ix < 2 * R and 0 < iy < 2 * R)
    peak_ratio = float(sc.max() / max(np.median(sc), 1e-9))
    return sx, sy, edge, peak_ratio


class Cam:
    """colour camera model on the RAW pixel grid (fr1: TUM calibration with distortion; fr3: TUM fr3 pinhole)."""

    def __init__(self, scene):
        self.scene = scene
        self.K = C.FR1_K if scene == "fr1" else C.FR3_K

    def unproject(self, uv):
        if self.scene == "fr3":
            return C.norm_of(uv, self.K)
        pts = cv2.undistortPointsIter(uv.reshape(-1, 1, 2).astype(np.float64), self.K, C.FR1_D, None, None,
                                      (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 50, 1e-10)).reshape(-1, 2)
        return pts[:, 0], pts[:, 1]

    def project(self, P):
        x, y = P[:, 0] / P[:, 2], P[:, 1] / P[:, 2]
        if self.scene == "fr1":
            x, y = C.distort_norm(x, y)
        return C.pix_of(x, y, self.K)


def predicted_shift_field(hyp, uv):
    """static shift s(p) = colour pixel of the ray that the depth pixel p holds, minus p, under a registration hypothesis."""
    if hyp == "raw colour grid (WP2 assumption)":
        return np.zeros_like(uv)
    Kd = C.ROS_K if hyp.startswith("ROS") else C.FR1_K
    x, y = C.norm_of(uv, Kd)
    xd, yd = C.distort_norm(x, y)
    return C.pix_of(xd, yd, C.FR1_K) - uv


def main():
    scene = sys.argv[1]
    sd = {"fr1": "fr1_desk", "fr3": "fr3_long_office_household"}[scene]
    sp = json.load(open(C.WP2DATA / sd / "split.json"))
    frames = sp["frames"]
    gt = C.load_gt_txt(scene)
    cam = Cam(scene)
    rng = np.random.default_rng(0)
    rows_out = []
    region_pts = []
    for f in frames:
        img_dir = C.RAW1 if scene == "fr1" else (C.WP2DATA / sd / "frames")
        rgb = cv2.imread(str(img_dir / f["rgb"]), cv2.IMREAD_COLOR)
        dep = cv2.imread(str(img_dir / f["depth"]), cv2.IMREAD_UNCHANGED)
        Z = dep.astype(np.float64) / 5000.0
        E = depth_edges(Z)
        rr, cc = np.nonzero(E)
        if len(rr) < 200:
            continue
        if len(rr) > MAX_PTS:
            pick = rng.choice(len(rr), MAX_PTS, replace=False)
            rr, cc = rr[pick], cc[pick]
        Gm = grad_mag(rgb)
        sx, sy, at_border, pr = best_shift(Gm, rr, cc)
        # predicted image velocity of these pixels from the reference motion around the colour timestamp
        tc = float(f["rgb_ts"])
        T = C.gt_interp(gt, [tc - H_S, tc, tc + H_S])
        uv = np.stack([cc, rr], 1).astype(np.float64)
        x, y = cam.unproject(uv)
        z = Z[rr, cc]
        P = np.stack([x * z, y * z, z], 1)
        W = P @ T[1][:3, :3].T + T[1][:3, 3]
        pp = []
        for Tk in (T[0], T[2]):
            Ti = C.inv(Tk)
            pp.append(cam.project(W @ Ti[:3, :3].T + Ti[:3, 3]))
        flow = (pp[1] - pp[0]) / (2 * H_S)
        Fm = flow.mean(0)
        rows_out.append({"rgb": f["rgb"], "t_rgb": tc, "dt_ts_ms": float(f["dt_depth"]) * 1000, "shift_px": [sx, sy],
                         "flow_px_s": Fm.tolist(), "n_edge_px": int(len(rr)), "peak_ratio": pr, "at_border": at_border})
        # per-region data for the static analysis (3 x 3 regions), slow frames only
        if np.linalg.norm(Fm) < 60.0:
            for gy in range(3):
                for gx in range(3):
                    m = (cc * 3 // Gm.shape[1] == gx) & (rr * 3 // Gm.shape[0] == gy)
                    if m.sum() >= 150:
                        rsx, rsy, rb, rpr = best_shift(Gm, rr[m], cc[m])
                        if not rb:
                            region_pts.append([gx, gy, rsx, rsy, float(np.mean(cc[m])), float(np.mean(rr[m])), int(m.sum())])
    # ---- fit s* = b - F (a dt_ts + c)  (x and y stacked; robust: Huber IRLS)
    ok = [r for r in rows_out if not r["at_border"] and r["peak_ratio"] > 1.15]
    S = np.array([r["shift_px"] for r in ok]); Fv = np.array([r["flow_px_s"] for r in ok]); dts = np.array([r["dt_ts_ms"] for r in ok]) / 1000
    nobs = len(ok)
    A = np.zeros((2 * nobs, 4)); y = np.zeros(2 * nobs)
    for k in range(2):
        A[k::2, k] = 1.0                      # b_x, b_y
        A[k::2, 2] = -Fv[:, k] * dts          # a
        A[k::2, 3] = -Fv[:, k]                # c (s)
        y[k::2] = S[:, k]
    w = np.ones(len(y))
    for _ in range(20):
        sw = np.sqrt(w)
        th, *_ = np.linalg.lstsq(A * sw[:, None], y * sw, rcond=None)
        r = y - A @ th
        sc = 1.4826 * np.median(np.abs(r))
        w = np.where(np.abs(r) <= 1.5 * sc, 1.0, 1.5 * sc / np.maximum(np.abs(r), 1e-12))
    # covariance (approximate, from weighted residuals)
    sw = np.sqrt(w)
    Aw = A * sw[:, None]
    s2 = float((w * r * r).sum() / max(len(y) - 4, 1))
    cov = s2 * np.linalg.inv(Aw.T @ Aw)
    se = np.sqrt(np.diag(cov))
    # fit with a fixed to 1 (timestamps trusted) -> c only; and with a = 0 (one constant offset)
    fits = {"free": {"b_px": th[:2].tolist(), "a": float(th[2]), "c_ms": float(th[3] * 1000), "se_b_px": se[:2].tolist(),
                     "se_a": float(se[2]), "se_c_ms": float(se[3] * 1000), "robust_sigma_px": float(sc)}}
    for nm, fix_a in (("a=1", 1.0), ("a=0", 0.0)):
        A2 = A[:, [0, 1, 3]]
        y2 = y - A[:, 2] * fix_a
        w2 = np.ones(len(y2))
        for _ in range(20):
            sw2 = np.sqrt(w2)
            t2, *_ = np.linalg.lstsq(A2 * sw2[:, None], y2 * sw2, rcond=None)
            r2 = y2 - A2 @ t2
            sc2 = 1.4826 * np.median(np.abs(r2))
            w2 = np.where(np.abs(r2) <= 1.5 * sc2, 1.0, 1.5 * sc2 / np.maximum(np.abs(r2), 1e-12))
        cov2 = float((w2 * r2 * r2).sum() / max(len(y2) - 3, 1)) * np.linalg.inv((A2 * np.sqrt(w2)[:, None]).T @ (A2 * np.sqrt(w2)[:, None]))
        fits[nm] = {"b_px": t2[:2].tolist(), "c_ms": float(t2[2] * 1000), "se_c_ms": float(np.sqrt(cov2[2, 2]) * 1000),
                    "robust_sigma_px": float(sc2), "sum_huber_w_resid2": float((w2 * r2 * r2).sum())}
    # ---- static per-region offsets (slow frames) vs hypotheses
    reg = {}
    RP = np.array(region_pts) if region_pts else np.zeros((0, 7))
    hyps = ("raw colour grid (WP2 assumption)", "ROS-default pinhole grid", "undistorted pinhole grid with TUM fr1 K")
    for gy in range(3):
        for gx in range(3):
            m = (RP[:, 0] == gx) & (RP[:, 1] == gy) if len(RP) else np.zeros(0, bool)
            if m.sum() < 5:
                continue
            ctr = np.array([[RP[m, 4].mean(), RP[m, 5].mean()]])
            rec = {"n_frames": int(m.sum()), "centre_px": ctr[0].round(1).tolist(),
                   "median_shift_px": [float(np.median(RP[m, 2])), float(np.median(RP[m, 3]))]}
            if scene == "fr1":
                for hname in hyps:
                    rec["predicted: " + hname] = predicted_shift_field(hname, ctr)[0].round(2).tolist()
            reg["%d,%d" % (gx, gy)] = rec
    sp_all = np.array([r["shift_px"] for r in ok])
    fl_all = np.array([r["flow_px_s"] for r in ok])
    slow = np.linalg.norm(fl_all, axis=1) < 60
    out = {"scene": scene, "n_frames": len(rows_out), "n_used": nobs,
           "flow_speed_px_s_median": float(np.median(np.linalg.norm(fl_all, axis=1))),
           "dt_ts_ms_range": [float(dts.min() * 1000), float(dts.max() * 1000)],
           "slow_frames_median_shift_px": np.median(sp_all[slow], 0).tolist() if slow.any() else None,
           "n_slow": int(slow.sum()), "fits": fits, "regions_slow_frames": reg}
    json.dump({"summary": out, "frames": rows_out}, open(C.OUT / ("s3_regtime_%s.json" % scene), "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
