#!/usr/bin/env python3
"""Synthetic round-3-style tree for testing s00_diag.py (two planes, known poses, noisy depth and pixels, outliers).

    python s00_selftest_make.py --bundle <...>/wp4v3_bundle_20261216d --out <dir> [--ref-noise-deg 0.3]

Writes <dir>/data/pkg/fr1/..., <dir>/outputs/... in the layout s00_diag.py reads.  --ref-noise-deg adds an independent
rotation error to every reference pose (the map and the matches use the true poses), to test the loop-consistency part.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

W, H = 640, 480
K = np.array([[546.8, 0, 318.9], [0, 546.5, 239.7], [0, 0, 1.0]])
WALL_Z, FLOOR_Y = 2.2, 0.7


def rot(axis, a):
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def ray_depth(T, uv):
    """camera-z depth of the first plane hit by the pixel rays (ray = K^-1 [u, v, 1], so the ray parameter is the depth)."""
    d = (np.concatenate([uv, np.ones((len(uv), 1))], 1) @ np.linalg.inv(K).T) @ T[:3, :3].T
    c = T[:3, 3]
    with np.errstate(divide="ignore", invalid="ignore"):
        t1 = np.where(d[:, 2] > 1e-9, (WALL_Z - c[2]) / d[:, 2], np.inf)
        t2 = np.where(d[:, 1] > 1e-9, (FLOOR_Y - c[1]) / d[:, 1], np.inf)
    return np.minimum(t1, t2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--k", type=int, default=3)
    ap.add_argument("--ref-noise-deg", type=float, default=0.0)
    a = ap.parse_args()
    sys.path.insert(0, str(a.bundle / "Towards_Robuster_3DGS"))
    import cv2

    from robust3dgs.v3 import match_v3 as MV
    from robust3dgs.v3 import pose_graph as PG
    from robust3dgs.v3 import proto as PR
    from robust3dgs.v3 import ransac as RS

    rng = np.random.default_rng(7)
    n, sid = a.n, PR.SCENE_ID["fr1"]
    T = []
    for i in range(n):
        M = np.eye(4)
        M[:3, :3] = rot("y", 0.012 * (i - n / 2)) @ rot("x", 0.10 + 0.02 * np.sin(0.4 * i)) @ rot("z", 0.02 * np.cos(0.3 * i))
        M[:3, 3] = [0.03 * i - 0.6, 0.02 * np.sin(0.3 * i), 0.01 * np.cos(0.2 * i)]
        T.append(M)
    T = np.array(T)
    G = T.copy()
    for i in range(n):
        w = rng.normal(size=3)
        w *= np.radians(a.ref_noise_deg) * abs(rng.normal()) / np.linalg.norm(w)
        G[i, :3, :3] = T[i, :3, :3] @ PR.so3_exp(w)

    pkg = a.out / "data/pkg/fr1"
    pool = pkg / "frames_train"
    (pool / "depth").mkdir(parents=True, exist_ok=True)
    vv, uu = np.mgrid[0:H, 0:W]
    grid = np.stack([uu.ravel(), vv.ravel()], 1).astype(np.float64)
    names, depths, frames = [], [], []
    for i in range(n):
        d = ray_depth(T[i], grid).reshape(H, W)
        d = d + rng.normal(size=d.shape) * 0.0015 * d ** 2
        d16 = np.where((d > 0.1) & (d < 5.0), np.round(d * 5000.0), 0).astype(np.uint16)
        cv2.imwrite(str(pool / "depth" / ("%04d.png" % i)), d16)
        depths.append(d16)
        names.append("rgb/%04d.png" % i)
        frames.append({"rgb": names[-1], "depth": "depth/%04d.png" % i})
    json.dump({"scene": "fr1", "n": n, "frames": frames}, open(pool / "POOL_MANIFEST.json", "w"))

    (pkg / "fr1_clean/train").mkdir(parents=True, exist_ok=True)
    (pkg / "fr1_clean/score").mkdir(parents=True, exist_ok=True)
    np.savez(str(pkg / "fr1_clean/train/X.npz"), X=G, names=np.array(names), timestamps=np.arange(n, dtype=np.float64))
    np.savez(str(pkg / "fr1_clean/score/heldout.npz"), G_train=G, names_train=np.array(names))

    arrays, pairs, loaded = {}, [], {}
    for i, j in MV.candidates(n):
        uvi = np.stack([rng.uniform(5, W - 5, 400), rng.uniform(5, H - 5, 400)], 1)
        z = ray_depth(T[i], uvi)
        pw = MV.backproject(uvi, z, K) @ T[i][:3, :3].T + T[i][:3, 3]
        pc = (pw - T[j][:3, 3]) @ T[j][:3, :3]
        uvj = np.stack([K[0, 0] * pc[:, 0] / pc[:, 2] + K[0, 2], K[1, 1] * pc[:, 1] / pc[:, 2] + K[1, 2]], 1)
        ok = np.isfinite(z) & (pc[:, 2] > 0.1) & (uvj[:, 0] > 2) & (uvj[:, 0] < W - 3) & (uvj[:, 1] > 2) & (uvj[:, 1] < H - 3)
        uvi, uvj = uvi[ok], uvj[ok]
        out = rng.random(len(uvi)) < 0.15
        uvj[out] = np.stack([rng.uniform(5, W - 5, out.sum()), rng.uniform(5, H - 5, out.sum())], 1)
        uvi = (uvi + rng.normal(size=uvi.shape) * 0.4).astype(np.float32)
        uvj = (uvj + rng.normal(size=uvj.shape) * 0.4).astype(np.float32)
        di, dj = MV.depth_at(depths[i], uvi), MV.depth_at(depths[j], uvj)
        cand = np.nonzero(MV.valid_depth(di) & MV.valid_depth(dj))[0]
        r = np.random.Generator(np.random.PCG64(np.random.SeedSequence([PR.ENTROPY_V3, sid, i, j])))
        samp = MV.grid_sample(uvi[cand], W, H, r)
        kp = "%d_%d" % (i, j)
        arrays.update({"m_" + kp: np.stack([np.arange(len(uvi))] * 2, 1), "uvi_" + kp: uvi, "uvj_" + kp: uvj, "di_" + kp: di,
                       "dj_" + kp: dj, "ratio_" + kp: np.full(len(uvi), 0.5), "cand_" + kp: cand, "samp_" + kp: samp})
        pairs.append([i, j, len(uvi), len(cand), len(samp)])
        s = cand[samp]
        loaded[(i, j)] = (MV.backproject(uvi[s], di[s], K), MV.backproject(uvj[s], dj[s], K))
    arrays["pairs"] = np.array(pairs, dtype=np.int64)
    cache = a.out / "outputs/match_cache_v3/selftestkey"
    cache.mkdir(parents=True, exist_ok=True)
    np.savez(str(cache / "matches.npz"), **arrays)
    json.dump({"key": "selftestkey", "inputs": {"intrinsics": {"fx": K[0, 0], "fy": K[1, 1], "cx": K[0, 2], "cy": K[1, 2], "w": W, "h": H}}},
              open(cache / "meta.json", "w"))

    est = []
    for (i, j) in sorted(loaded, key=lambda p: (p[1] - p[0], p[0])):
        r = RS.ransac(loaded[(i, j)][0], loaded[(i, j)][1], RS.edge_rng(sid, a.k, i, j))
        r.update(i=i, j=j)
        est.append(r)
    acc = [(e["i"], e["j"], e["Z"]) for e in est if e["accepted"]]
    Y, rec = PG.solve(G, acc)
    tdir = a.out / ("outputs/fr1/traj/fr1_clean_k%d_robust" % a.k)
    tdir.mkdir(parents=True, exist_ok=True)
    np.savez(str(tdir / "Y.npz"), Y=Y, names=np.array(names))
    np.savez(str(tdir / "edges_solve.npz"), pairs=np.array([[e["i"], e["j"]] for e in est], dtype=np.int64),
             accepted=np.array([e["accepted"] for e in est]),
             Z=np.array([e["Z"] if e["accepted"] else np.full((4, 4), np.nan) for e in est]).reshape(-1, 4, 4))
    json.dump({"cache": str(cache), "package": "fr1_clean"}, open(tdir / "psolve_meta.json", "w"))
    np.savez(str(a.out / "true_poses.npz"), T=T)
    print("synthetic tree: %d frames, %d/%d edges accepted, pose graph %s" % (n, len(acc), len(est), rec["end_state"]))


if __name__ == "__main__":
    main()
