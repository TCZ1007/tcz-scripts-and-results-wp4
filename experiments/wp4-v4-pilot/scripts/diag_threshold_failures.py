#!/usr/bin/env python3
"""Diagnosis only (post hoc, after the result of rule 23.22 was read; reads the reference poses): why does Method B change exact poses on
some of the new sequences, and is the test program itself correct?  One sequence and seed per call, Clean input (X = reference).
  scale      length of the registered motion divided by the length of the reference motion (edges longer than 3 cm): 1.00 = depth unit, depth
             factor and calibration are right
  noise      median residual of consecutive frames, reference poses against edges (X) and the edges among themselves (Ye): the jitter ratio is X / Ye
  cycles     independent closed cycles of the gap edges; without them the edges cannot disagree and Ye becomes zero
  loops      number, how many separate pairs of places they join, their error against the reference
    python -I diag_threshold_failures.py <bundle> <folder> <name> <scene id> <seed>"""
import json, math, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path(__file__).resolve().parent), sys.argv[1] + "/Towards_Robuster_3DGS", sys.argv[1]]
from robust3dgs.v4p import backend as BE, fastpg as F
d, name, k = Path(sys.argv[2]), sys.argv[3], sys.argv[5]
X = np.load(d / "pkg/X.npz")["X"].astype(float); z = np.load(d / ("edges_k%s.npz" % k)); n = len(X)
gap = [(int(i), int(j), Z) for (i, j), Z in zip(z["gap_pairs"], z["gap_Z"])]; loops = [(int(i), int(j), Z) for (i, j), Z in zip(z["loop_pairs"], z["loop_Z"])]
def against(E):
    i, j, Z = np.array([e[0] for e in E]), np.array([e[1] for e in E]), np.array([e[2] for e in E]); T = F.inv(X[j]) @ X[i]; D = F.inv(Z) @ T
    return np.linalg.norm(Z[:, :3, 3], axis=1), np.linalg.norm(T[:, :3, 3], axis=1), 100 * np.linalg.norm(D[:, :3, 3], axis=1), F.rot_angle_deg(D[:, :3, :3])
a, b, ec, er = against(gap); m = b > 0.03; r = {"name": name, "k": int(k), "frames": n, "scale": float(np.median(a[m] / b[m])) if m.any() else None, "scale_n": int(m.sum())}
p = list(range(n))
def root(x):
    while p[x] != x: p[x] = p[p[x]]; x = p[x]
    return x
for i, j, _ in gap: p[root(i)] = root(j)
parts = len({root(x) for x in range(n)}); r.update(gap_edges=len(gap), gap1=sum(j - i == 1 for i, j, _ in gap), pieces=parts, cycles=len(gap) - n + parts)
jt = BE.jitter_test(X, gap); r.update(noise_X_cm=100 * jt["median_gap1_X"][0], noise_X_deg=jt["median_gap1_X"][1], noise_Ye_cm=100 * jt["median_gap1_Ye"][0], noise_Ye_deg=jt["median_gap1_Ye"][1],
         ratio_pos=jt["ratio_trans"], ratio_rot=jt["ratio_rot"], loops=len(loops))
if loops:
    _, _, lc, lr = against(loops); P = sorted((i, j) for i, j, _ in loops); G = []
    for i, j in P:                                  # a pair of places = loops whose two ends are within 10 frames of a member
        for g in G:
            if any(abs(i - u) <= 10 and abs(j - v) <= 10 for u, v in g): g.append((i, j)); break
        else: G.append([(i, j)])
    r.update(places=len(G), loop_err_cm=[float(np.median(lc)), float(lc.max())], loop_err_deg=[float(np.median(lr)), float(lr.max())])
    if len(loops) <= 20: r["loop_list"] = [[i, j, round(float(c), 1), round(float(q), 2)] for (i, j, _), c, q in zip(loops, lc, lr)]
print(json.dumps(r))
