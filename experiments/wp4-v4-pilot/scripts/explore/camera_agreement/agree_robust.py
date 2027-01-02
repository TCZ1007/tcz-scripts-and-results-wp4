"""Robustness of agree_px.py on Clean and at L5 jitter: the same verified pairs of revisits, but (a) ALL matches of the pair, none removed, (b) the distance to the epipolar
line instead of the reprojection with depth (no depth value used at all), median of each pair, then median over the pairs."""
import numpy as np, json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
s = sys.argv[1]; K, M = Q.matches(s); fx, fy, cx, cy = K; Ki = np.linalg.inv(np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.]]))
e0 = np.load(Q.C + s + "/edges_k4.npz"); P0 = {(int(i), int(j)) for i, j in e0["loop_pairs"]}; z = np.load(Q.C + s + "/loop_matches.npz"); rng = np.random.default_rng(0); I, J, G, U, V, D = [], [], [], [], [], []
for n, k in enumerate(sorted(q[4:] for q in z.files if q.startswith("uvi_"))):
    i, j = map(int, k.split("_"))
    if (i, j) not in P0 or n % 2: continue
    u, v, d = z["uvi_" + k], z["uvj_" + k], z["di_" + k]; ok = np.flatnonzero(np.isfinite(d) & (d > .1) & (d < 8)); ok = rng.choice(ok, 60, replace=False) if len(ok) > 60 else ok
    if len(ok) < 20: continue
    I.append(np.full(len(ok), i)); J.append(np.full(len(ok), j)); G.append(np.full(len(ok), n)); U.append(u[ok]); V.append(v[ok]); D.append(d[ok])
A = [np.concatenate(a) for a in (I, J, G, U, V, D)]
def epi(P, M):
    I, J, G, U, V, _ = M; h = lambda x: np.concatenate([x, np.ones((len(x), 1))], 1) @ Ki.T; a, b = h(U), h(V); R = np.einsum("nji,njk->nik", P[J][:, :, :3], P[I][:, :, :3]); t = np.einsum("nji,nj->ni", P[J][:, :, :3], P[I][:, :, 3] - P[J][:, :, 3])
    l = np.cross(t, np.einsum("nij,nj->ni", R, a)); lp = l @ Ki; num = np.abs((np.concatenate([V, np.ones((len(V), 1))], 1) * lp).sum(1)) / np.maximum(np.hypot(lp[:, 0], lp[:, 1]), 1e-12)
    o = np.lexsort((num, G)); g, st, n = np.unique(G[o], return_index=True, return_counts=True); return num[o][st + n // 2]
for c, ms in (("clean", ("frozen", "nf", "nfL_depth_e", "ext")), ("rot5", ("frozen", "nfL_depth_e", "e1s")), ("trans5", ("frozen", "nfL_depth_e", "e1s")), ("mix5", ("frozen", "nfL_depth_e", "e1s"))):
    for m in ms:
        r = [(np.median(Q.err(K, M["revisits"], E[0])[1]), np.median(Q.err(K, A, E[0])[1]), np.median(epi(E[0], M["revisits"]))) for k in (4, 5, 6) for E in [Q.load(s, f"{s}_{Q.L[s][c]}_k{k}_{m}")] if E]
        if r: print("%-7s %-7s %-12s n=%d  used in the text %6.2f px | all matches, none removed %6.2f px | epipolar distance, no depth %6.2f px" % ({"fr1": "desk", "fr3": "office"}[s], c, {"frozen": "input", "nf": "A H, photometric", "nfL_depth_e": "A L+D+E", "ext": "ORB-SLAM3", "e1s": "B"}[m], len(r), *np.median(r, 0)), flush=True)
