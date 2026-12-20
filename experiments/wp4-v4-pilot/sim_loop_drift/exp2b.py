"""REAL data proxy for the yield of loop edges: acceptance rate and error of the existing gap-1/3/10 edges (SIFT + depth +
RANSAC, stored edges_solve.npz, k3) as a function of the co-visibility of the pair (same definition as exp2) and of the
relative rotation.  Then: expected number of accepted loop edges if far pairs behaved like near pairs of equal overlap / angle."""
import json
import numpy as np
from common import *
import fastpg as F

out = {}
OV = ((0, 0.3), (0.3, 0.5), (0.5, 0.7), (0.7, 1.01))
AN = ((0, 10), (10, 20), (20, 30), (30, 180))
for sc in ("fr1", "fr3"):
    G = load_scene(sc)["G"]
    cov = np.load(HERE / f"covis_G_{sc}.npy"); ov = np.minimum(cov, cov.T)
    e = np.load(ROOT / f"outputs/{sc}/traj/{sc}_clean_k3_robust/edges_solve.npz", allow_pickle=False)
    P, acc, Z = e["pairs"], e["accepted"], e["Z"]
    ii, jj = P[:, 0], P[:, 1]
    T = F.inv(G[jj]) @ G[ii]
    ang = F.rot_angle_deg(T[:, :3, :3]); o = ov[ii, jj]; gap = jj - ii
    terr = np.full(len(P), np.nan); rerr = np.full(len(P), np.nan)
    Ee = F.inv(Z[acc]) @ T[acc]
    terr[acc] = np.linalg.norm(Ee[:, :3, 3], axis=1) * 100; rerr[acc] = F.rot_angle_deg(Ee[:, :3, :3])
    rec = {"by_gap": {}, "by_overlap_angle": {}}
    for g in (1, 3, 10):
        m = gap == g
        rec["by_gap"][g] = {"candidates": int(m.sum()), "accepted": int(acc[m].sum()), "median_overlap": float(np.median(o[m])), "median_angle_deg": float(np.median(ang[m]))}
    rate = {}
    for lo, hi in OV:
        for a0, a1 in AN:
            m = (o >= lo) & (o < hi) & (ang >= a0) & (ang < a1)
            if m.sum() == 0:
                continue
            ma = m & acc
            rate[(lo, a0)] = acc[m].mean()
            rec["by_overlap_angle"]["ov %.1f-%.1f, angle %d-%d" % (lo, min(hi, 1.0), a0, a1)] = {
                "pairs": int(m.sum()), "accept_rate": float(acc[m].mean()),
                "median_err_cm": float(np.median(terr[ma])) if ma.any() else None, "median_err_deg": float(np.median(rerr[ma])) if ma.any() else None}
    # expected yield for the far candidates (gap > 10, overlap >= 0.3, angle <= 30) using these rates (bins without data: rate 0)
    iu, ju = np.triu_indices(len(G), 11)
    Tf = F.inv(G[ju]) @ G[iu]; af = F.rot_angle_deg(Tf[:, :3, :3]); of = ov[iu, ju]
    exp_n = 0.0; n_c = 0; exp_far = 0.0
    for lo, hi in OV[1:]:
        for a0, a1 in AN[:3]:
            m = (of >= lo) & (of < hi) & (af >= a0) & (af < a1)
            n_c += int(m.sum()); exp_n += m.sum() * rate.get((lo, a0), 0.0); exp_far += (m & (ju - iu > 50)).sum() * rate.get((lo, a0), 0.0)
    rec["far_candidates_ov30_angle30"] = n_c
    rec["expected_accepted_if_like_near_pairs"] = float(exp_n)
    rec["expected_accepted_gap_gt50"] = float(exp_far)
    out[sc] = rec
    print(sc, json.dumps(rec, indent=1))
json.dump(out, open(HERE / "out_exp2b.json", "w"), indent=1)
