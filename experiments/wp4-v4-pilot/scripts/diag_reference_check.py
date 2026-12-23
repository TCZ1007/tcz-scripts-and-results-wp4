#!/usr/bin/env python3
"""Diagnosis only (post hoc, rule 23.22; reads the reference poses): why do the exact poses differ from the relative poses that are estimated from
the images, by 0.2 to 0.6 degrees between consecutive frames?  Two causes are checked with the raw motion capture file.
  noise    every reference pose against the pose halfway between its two neighbours, 3 to 10 ms before and after.  What is left is noise of the motion
           capture, and for independent noise the error between two frames is sqrt(2 / 1.5) times this residual.
  offset   the reference is read dt milliseconds after the time stamp of every image, and the rotation of consecutive frames is compared with the
           relative poses.  A minimum away from 0 means that images and motion capture are not synchronised.
The last value repeats the ratio of the jitter test with the reference read at the best dt (limit 4; the precision of the edges does not change).
    python -I diag_reference_check.py <name> <folder of the sequence> <groundtruth.txt> <threshold_failures.jsonl>"""
import json, sys
from pathlib import Path
import numpy as np


def mat(q):                                                        # x y z w -> rotation matrices
    q = q / np.linalg.norm(q, axis=1, keepdims=True); x, y, z, w = q.T
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], 1).reshape(-1, 3, 3)


def ang(D):
    s = np.linalg.norm(np.stack([D[:, 2, 1] - D[:, 1, 2], D[:, 0, 2] - D[:, 2, 0], D[:, 1, 0] - D[:, 0, 1]], 1), axis=1) / 2
    return np.degrees(np.arctan2(s, (np.trace(D, axis1=1, axis2=2) - 1) / 2))


def between(a, b, w):                                              # rows t x y z qx qy qz qw, weight w of b
    w = np.asarray(w, float).reshape(-1, 1); qa, qb = a[:, 4:8], b[:, 4:8]; qb = np.where((qa * qb).sum(1, keepdims=True) < 0, -qb, qb)
    T = np.tile(np.eye(4), (len(a), 1, 1)); T[:, :3, :3] = mat((1 - w) * qa + w * qb); T[:, :3, 3] = (1 - w) * a[:, 1:4] + w * b[:, 1:4]
    return T


def at(g, t):
    k = np.clip(np.searchsorted(g[:, 0], t), 1, len(g) - 1)
    return between(g[k - 1], g[k], np.clip((t - g[k - 1, 0]) / np.maximum(g[k, 0] - g[k - 1, 0], 1e-9), 0, 1))


name, d, inv = sys.argv[1], Path(sys.argv[2]), np.linalg.inv
g = np.loadtxt(sys.argv[3]); g = g[np.argsort(g[:, 0], kind="stable")]; step = float(np.median(np.diff(g[:, 0])))
ok = g[2:, 0] - g[:-2, 0] < 2.6 * step; mid = between(g[:-2][ok], g[2:][ok], np.full(ok.sum(), 0.5)); own = between(g[1:-1][ok], g[1:-1][ok], np.zeros(ok.sum()))
white = float(np.median(ang(np.swapaxes(mid[:, :3, :3], 1, 2) @ own[:, :3, :3]))) * (2 / 1.5) ** 0.5
z = np.load(d / "pkg/X.npz", allow_pickle=False); X = z["X"].astype(float); T = {f["rgb"]: f["t"] for f in json.load(open(d / "selection.json"))["frames"]}
t = np.array([T[n] for n in z["names"].tolist()]); same = float(np.median(ang(np.swapaxes(at(g, t)[:, :3, :3], 1, 2) @ X[:, :3, :3]))); assert same < 0.1, same
e = np.load(d / "edges_k4.npz"); m = np.array([j - i == 1 for i, j in e["gap_pairs"]]); (i, j), Z = e["gap_pairs"][m].T, e["gap_Z"][m]


def diff(P):
    return ang((inv(Z) @ inv(P[j]) @ P[i])[:, :3, :3])


G = list(range(-60, 61, 2)); R = np.array([diff(at(g, t + x / 1000)) for x in G]); first = np.arange(len(i)) < len(i) // 2
best = int(np.median(R, 1).argmin()); old = next(r for r in map(json.loads, open(sys.argv[4])) if r["name"] == name) if name not in ("desk", "office") else None
out = {"name": name, "pairs": int(m.sum()), "motion_capture_noise_between_frames_deg": white, "exact_poses_against_edges_deg": float(np.median(diff(X))),
       "same_interpolated_deg": float(np.median(R[G.index(0)])), "best_offset_ms": G[best], "best_offset_halves_ms": [G[int(np.median(R[:, h], 1).argmin())] for h in (first, ~first)],
       "at_best_offset_deg": float(np.median(R[best]))}
if old: out.update(edges_among_themselves_deg=old["noise_Ye_deg"], ratio=old["ratio_rot"], ratio_at_best_offset=out["at_best_offset_deg"] / old["noise_Ye_deg"] if old["noise_Ye_deg"] > 1e-6 else None)
print(json.dumps(out), flush=True)
