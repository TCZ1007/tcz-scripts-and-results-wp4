"""Pixel disagreement between two passes over the same place, every seed, and how the number depends on the choice of the matches.
Uses agree_px.py (same folder) unchanged.  Only reads stored poses, no training, no reference pose.
    revisit_px.py <out.csv>
pairs: loop closures that Method B verified (edges_k4.npz, loop_pairs).  Columns:
  kept_px     number in the report: matches within 4 px of the relative pose measured from the images, at most 60 per pair, pairs with at least 20
  all_px      the same pairs, all matches with a depth of 0.1 to 8 m, at most 60 per pair, pairs with at least 20
  kept_pool / all_pool   median over all matches at once instead of the median of every pair first"""
import sys, os, csv, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import agree_px as Q
def allm(s):
    e = np.load(Q.C + s + "/edges_k4.npz"); z = np.load(Q.C + s + "/loop_matches.npz"); rng = np.random.default_rng(0); A = [[] for _ in range(6)]
    for n, (i, j) in enumerate(e["loop_pairs"]):
        k = "%d_%d" % (i, j)
        if "uvi_" + k not in z.files: continue
        u, v, d = z["uvi_" + k], z["uvj_" + k], z["di_" + k]; ok = np.flatnonzero(np.isfinite(d) & (d > .1) & (d < 8)); ok = rng.choice(ok, 60, replace=False) if len(ok) > 60 else ok
        if len(ok) < 20: continue
        for a, b in zip(A, (np.full(len(ok), i), np.full(len(ok), j), np.full(len(ok), n), u[ok], v[ok], d[ok])): a.append(b)
    return [np.concatenate(a) for a in A]
def pool(K, M, P):
    M = list(M); M[2] = np.arange(len(M[0])); return float(np.median(Q.err(K, M, P)[1]))
W = csv.writer(open(sys.argv[1], "w", newline="")); W.writerow("scene condition method seed run kept_px all_px kept_pool all_pool pairs_kept pairs_all".split())
for s, sc in (("fr1", "desk"), ("fr3", "office")):
    K, M = Q.matches(s); M = M["revisits"]; A = allm(s); print(sc, "pairs", len(np.unique(M[2])), len(np.unique(A[2])), flush=True)
    for c in ("clean", "rot5", "trans5", "mix5", "yaw5", "dtr5"):
        for m, suff in (("Exposure Only", ("frozen",)), ("Method B", ("b6", "e1h", "e1s")), ("ORB-SLAM3", ("ext",))):
            if m == "ORB-SLAM3" and c != "clean" or m == "Method B" and c == "clean": continue
            r = []
            for k in (4, 5, 6):
                E = None
                for q in suff:
                    if E is None: E = Q.load(s, "%s_%s_k%d_%s" % (s, Q.L[s][c], k, q)); run = "%s_%s_k%d_%s" % (s, Q.L[s][c], k, q)
                    else: break
                if E is None: print("missing", s, c, m, k); continue
                x = [float(np.median(Q.err(K, M, E[0])[1])), float(np.median(Q.err(K, A, E[0])[1])), pool(K, M, E[0]), pool(K, A, E[0])]
                r.append(x); W.writerow([sc, c, m, k, run] + ["%.3f" % v for v in x] + [len(np.unique(M[2])), len(np.unique(A[2]))])
            print("%-7s %-7s %-14s median over seeds: kept %.2f  all %.2f  kept pooled %.2f  all pooled %.2f" % ((sc, c, m) + tuple(np.median(r, 0))), flush=True)
