"""Experiment 2: co-visibility between all training-frame pairs (ANALYSIS with G + depth), and the same candidate
selection with the input poses X of each condition / the Robust output Y instead of G."""
import json, sys, time
import numpy as np
import cv2
from common import *
import fastpg as F

STRIDE = 8
TOL_ABS, TOL_REL = 0.05, 0.05        # depth consistent: |z - d_j| <= 0.05 m + 5 % of z
GAP_BINS = ((11, 20), (21, 50), (51, 100), (101, 150), (151, 10 ** 6))


def load_depths(sc, names):
    pool = ROOT / f"data/pkg/{sc}/frames_train"
    man = json.load(open(pool / "POOL_MANIFEST.json"))
    d_of = {f["rgb"]: f["depth"] for f in man["frames"]}
    return np.stack([cv2.imread(str(pool / d_of[n]), cv2.IMREAD_UNCHANGED) for n in names]).astype(np.float32) / 5000.0


def covis(P, depths, K, check_depth=True):
    """cov[i, j] = fraction of frame i's valid-depth pixels (stride 8) that fall inside image j in front of the camera
    [and agree with j's depth map].  Uses pose set P for both ends."""
    n, h, w = depths.shape
    vv, uu = np.mgrid[STRIDE // 2:h:STRIDE, STRIDE // 2:w:STRIDE]
    uu, vv = uu.ravel(), vv.ravel()
    Pinv = F.inv(P)
    cov = np.zeros((n, n))
    for i in range(n):
        d = depths[i][vv, uu].astype(np.float64)
        m = (d >= 0.1) & (d <= 5.0)
        if m.sum() == 0:
            continue
        p = np.stack([(uu[m] - K[0, 2]) / K[0, 0] * d[m], (vv[m] - K[1, 2]) / K[1, 1] * d[m], d[m]], 1)
        pw = p @ P[i][:3, :3].T + P[i][:3, 3]
        q = np.einsum("jab,pb->jpa", Pinv[:, :3, :3], pw) + Pinv[:, None, :3, 3]          # (n, npts, 3)
        z = q[..., 2]
        zz = np.maximum(z, 1e-6)
        c = np.floor(K[0, 0] * q[..., 0] / zz + K[0, 2] + 0.5).astype(np.int64)
        r = np.floor(K[1, 1] * q[..., 1] / zz + K[1, 2] + 0.5).astype(np.int64)
        ins = (z > 0.05) & (c >= 0) & (c < w) & (r >= 0) & (r < h)
        if check_depth:
            jj = np.broadcast_to(np.arange(n)[:, None], c.shape)
            dj = np.zeros(c.shape)
            dj[ins] = depths[jj[ins], r[ins], c[ins]]
            ins = ins & (dj >= 0.1) & (dj <= 5.0) & (np.abs(z - dj) <= TOL_ABS + TOL_REL * z)
        cov[i] = ins.mean(1)
    return cov


def pair_tables(cov):
    n = len(cov)
    ov = np.minimum(cov, cov.T)                         # pair overlap = the smaller of the two directions
    iu, ju = np.triu_indices(n, 11)
    return ov, iu, ju


def rel_geom(P, iu, ju):
    T = F.inv(P[ju]) @ P[iu]
    return F.rot_angle_deg(T[:, :3, :3]), np.linalg.norm(P[ju][:, :3, 3] - P[iu][:, :3, 3], axis=1)


if __name__ == "__main__":
    out = {}
    for sc in ("fr1", "fr3"):
        S = load_scene(sc); G = S["G"]; K = S["K"]; ts = S["ts"]
        depths = load_depths(sc, S["names"])
        t0 = time.time()
        covG = covis(G, depths, K)
        np.save(HERE / f"covis_G_{sc}.npy", covG)
        ov, iu, ju = pair_tables(covG)
        o = ov[iu, ju]
        ang, dist = rel_geom(G, iu, ju)
        gap = ju - iu
        rec = {"n_frames": len(G), "n_pairs_gap_gt10": int(len(iu)), "valid_depth_fraction": float(((depths >= 0.1) & (depths <= 5.0)).mean()),
               "ge30": int((o >= 0.3).sum()), "ge50": int((o >= 0.5).sum()), "by_gap": {}, "time_s": round(time.time() - t0, 1)}
        for lo, hi in GAP_BINS:
            m = (gap >= lo) & (gap <= hi)
            rec["by_gap"]["%d-%s" % (lo, hi if hi < 10 ** 6 else "end")] = {
                "pairs": int(m.sum()), "ge30": int((m & (o >= 0.3)).sum()), "ge50": int((m & (o >= 0.5)).sum()),
                "ge30_and_angle_le30": int((m & (o >= 0.3) & (ang <= 30)).sum()),
                "median_dt_s": float(np.median((ts[ju] - ts[iu])[m])) if m.any() else None}
        c30 = o >= 0.3
        rec["cand30_rel_angle_deg"] = {"median": float(np.median(ang[c30])), "p90": float(np.percentile(ang[c30], 90))}
        rec["cand30_centre_dist_m"] = {"median": float(np.median(dist[c30])), "p90": float(np.percentile(dist[c30], 90))}
        # revisits: for each frame, the largest frame gap to an earlier / later frame with overlap >= 30 % / 50 %
        full = np.minimum(covG, covG.T)
        idx = np.arange(len(G))
        far = np.abs(idx[:, None] - idx[None, :])
        for thr in (0.3, 0.5):
            mg = np.where(full >= thr, far, 0).max(1)
            rec["frames_with_partner_gap_gt50_ov%d" % int(thr * 100)] = int((mg > 50).sum())
            rec["frames_with_partner_gap_gt100_ov%d" % int(thr * 100)] = int((mg > 100).sum())
            rec["max_gap_ov%d" % int(thr * 100)] = int(np.where(full >= thr, far, 0).max())
        rec["first_last_overlap"] = float(full[0, -1])
        rec["overlap_first10_last10_max"] = float(full[:10, -10:].max())
        out[sc] = {"G": rec}
        print(sc, json.dumps(rec), flush=True)
        # ---- the same selection from pose sets a method could have
        inputs = make_inputs(sc, G, 3)
        sets = {k: v for k, v in inputs.items() if k != "Clean"}
        sets["RobustY(Clean,k3)"] = stored_Y(sc, f"{sc}_clean_k3_robust")
        sets["RobustY(TransL5,k3)"] = stored_Y(sc, TRANS_CELL[sc] + "_k3_robust")
        truth = {t: set(zip(iu[o >= t].tolist(), ju[o >= t].tolist())) for t in (0.3, 0.5)}
        truth_far = {t: {p for p in truth[t] if p[1] - p[0] > 50} for t in (0.3, 0.5)}
        for nm, P in sets.items():
            row = {}
            for mode, chk in (("depth", True), ("frustum", False)):
                cv_ = covis(P, depths, K, check_depth=chk)
                o2 = np.minimum(cv_, cv_.T)[iu, ju]
                for t in (0.3, 0.5):
                    sel = set(zip(iu[o2 >= t].tolist(), ju[o2 >= t].tolist()))
                    tp = len(sel & truth[t])
                    # a selected pair is 'usable' if its true overlap is at least 20 %
                    usable = int(sum(1 for p in sel if o[np.searchsorted(iu * 10000 + ju, p[0] * 10000 + p[1])] >= 0.2)) if sel else 0
                    self_far = {p for p in sel if p[1] - p[0] > 50}
                    row["%s_ge%d" % (mode, int(t * 100))] = {"selected": len(sel), "recall_of_G_set": tp / max(len(truth[t]), 1),
                                                             "precision_vs_G_set": tp / max(len(sel), 1), "true_overlap_ge20_fraction": usable / max(len(sel), 1),
                                                             "far_selected": len(self_far), "far_recall": len(self_far & truth_far[t]) / max(len(truth_far[t]), 1)}
            out[sc][nm] = row
            print(sc, nm, json.dumps(row), flush=True)
    json.dump(out, open(HERE / "out_exp2.json", "w"), indent=1)
