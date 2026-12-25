#!/usr/bin/env python3
"""post hoc exploration, not adopted (rule 23.40): all matched points of all image pairs decide about all poses together.

Until now every pair of images was measured on its own and a pose graph averaged the results as if all six directions were known equally well.  Here the trajectory itself is moved until
the matched points of all pairs coincide, as in the global alignment of BundleFusion (Dai et al. 2017).  A point is known sideways as well as a pixel and in depth as well as the sensor
measures (Khoshelham and Elberink 2012: 1.425 mm at 1 m, growing with the square of the distance), so every match counts in every direction as much as it is worth.
Same pairs and same matches as before; only image measurements are read."""
import math

import numpy as np
import scipy.linalg as sl

from robust3dgs.v4p import fastpg as F

PIXEL, DEPTH, HUBER, PIXELS = 1.0, 1.425e-3, 3.5, 3.0             # px; m at 1 m; limit in sigma; a match belongs to a pair if its measured motion brings it this close in both images
MOST = 300                                                        # matches per pair, evenly taken


def gather(pairs, sources, K):
    """pairs = [(i, j, Z)]; sources = open match files (neighbours, loops) -> arrays over all matches: pair number, points in both images"""
    fx, fy, cx, cy = K
    back = lambda u, d: np.stack([(u[:, 0] - cx) / fx * d, (u[:, 1] - cy) / fy * d, d], 1)
    front = lambda P: np.stack([fx * P[:, 0] / np.maximum(P[:, 2], 1e-6) + cx, fy * P[:, 1] / np.maximum(P[:, 2], 1e-6) + cy], 1)
    num, A, B, none = [], [], [], []
    for q, (i, j, Z) in enumerate(pairs):
        z = next((s for s in sources if "uvi_%d_%d" % (i, j) in s), None)
        if z is None:
            none.append(q)
            continue
        ui, uj, di, dj = (np.asarray(z["%s_%d_%d" % (v, i, j)], float) for v in ("uvi", "uvj", "di", "dj"))
        ok = np.isfinite(di) & np.isfinite(dj) & (di > 0.1) & (dj > 0.1)
        ui, uj, di, dj = ui[ok], uj[ok], di[ok], dj[ok]
        P, Q = back(ui, di), back(uj, dj)
        near = (np.linalg.norm(front(P @ Z[:3, :3].T + Z[:3, 3]) - uj, axis=1) < PIXELS) & (np.linalg.norm(front((Q - Z[:3, 3]) @ Z[:3, :3]) - ui, axis=1) < PIXELS)
        k = np.nonzero(near)[0]
        if len(k) < 8:
            none.append(q)
            continue
        k = k[np.linspace(0, len(k) - 1, min(MOST, len(k))).astype(int)]
        num.append(np.full(len(k), q))
        A.append(P[k])
        B.append(Q[k])
    return np.concatenate(num), np.concatenate(A), np.concatenate(B), none


def spread(P, f, depth=DEPTH):
    """3 x 3 covariance of points in their own camera"""
    ray = P / P[:, 2:]
    s, d = (PIXEL * P[:, 2] / f) ** 2, (depth * P[:, 2] ** 2) ** 2
    C = d[:, None, None] * ray[:, :, None] * ray[:, None, :]
    C[:, 0, 0] += s
    C[:, 1, 1] += s
    return C


def cross(p):
    return F.skew(p)


def align(S, pairs, matches, f, fixed=0, extra=None, iters=25, tol=1e-5, scale=1.0, depth=DEPTH):
    """poses S moved until the matches coincide.  matches = gather(...); extra = pose terms (i, j, Z, sigma) for pairs without matches.  -> (S, normal matrix, numbers)"""
    num, A, B, _ = matches
    pi, pj, n = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs]), len(S)
    i, j = pi[num], pj[num]
    CA, CB = spread(A, f, depth), spread(B, f, depth)
    start = np.concatenate([[0], np.nonzero(np.diff(num))[0] + 1])
    a, b = i[start], j[start]
    at = 6 * np.arange(n)[:, None] + np.arange(6)
    S = S.copy()

    def look(S):
        M = F.inv(S[j]) @ S[i]
        R, q = M[:, :3, :3], np.einsum("nij,nj->ni", M[:, :3, :3], A) + M[:, :3, 3]
        W = np.linalg.inv(R @ CA @ np.swapaxes(R, 1, 2) + CB) / scale ** 2
        e = q - B
        We = np.einsum("nij,nj->ni", W, e)
        r = np.sqrt((e * We).sum(1))
        return R, q, W, We, r, np.where(r > HUBER, 2 * HUBER * r - HUBER ** 2, r ** 2).sum()
    R, q, W, We, r, cost = look(S)
    lam = 1e-6
    for k in range(iters):
        w = np.where(r > HUBER, HUBER / np.maximum(r, 1e-12), 1.0)
        Ji = np.concatenate([R, -R @ cross(A)], 2)
        Jj = -np.concatenate([np.tile(np.eye(3), (len(q), 1, 1)), -cross(q)], 2)
        WJi, WJj = w[:, None, None] * (W @ Ji), w[:, None, None] * (W @ Jj)
        H, g = np.zeros((6 * n, 6 * n)), np.zeros(6 * n)
        T = lambda X, Y: np.add.reduceat(np.einsum("nki,nkj->nij", X, Y), start)
        hij = T(Ji, WJj)
        for x, y, h in ((a, a, T(Ji, WJi)), (a, b, hij), (b, a, np.swapaxes(hij, 1, 2)), (b, b, T(Jj, WJj))):
            np.add.at(H, (at[x][:, :, None], at[y][:, None, :]), h)
        np.add.at(g, at[a], np.add.reduceat(w[:, None] * np.einsum("nki,nk->ni", Ji, We), start))
        np.add.at(g, at[b], np.add.reduceat(w[:, None] * np.einsum("nki,nk->ni", Jj, We), start))
        if extra:
            I, J, Zi, sg = np.array([t[0] for t in extra]), np.array([t[1] for t in extra]), F.inv(np.array([t[2] for t in extra])), np.array([t[3] for t in extra])
            f6 = lambda P, Q: F.se3_log(Zi @ F.inv(Q) @ P) / sg
            h = 1e-6
            up, dn = F.se3_exp(np.eye(6) * h), F.se3_exp(-np.eye(6) * h)
            Ea, Eb = np.stack([(f6(S[I] @ up[c], S[J]) - f6(S[I] @ dn[c], S[J])) / (2 * h) for c in range(6)], 2), np.stack([(f6(S[I], S[J] @ up[c]) - f6(S[I], S[J] @ dn[c])) / (2 * h) for c in range(6)], 2)
            e = f6(S[I], S[J])
            for x, X, y, Y in ((I, Ea, I, Ea), (I, Ea, J, Eb), (J, Eb, I, Ea), (J, Eb, J, Eb)):
                np.add.at(H, (at[x][:, :, None], at[y][:, None, :]), np.einsum("nki,nkj->nij", X, Y))
            np.add.at(g, at[I], np.einsum("nki,nk->ni", Ea, e))
            np.add.at(g, at[J], np.einsum("nki,nk->ni", Eb, e))
        keep = np.setdiff1d(np.arange(6 * n), at[fixed])
        while True:
            M = H[np.ix_(keep, keep)].copy()
            M[np.diag_indices(len(M))] = M[np.diag_indices(len(M))] * (1 + lam) + 1e-9
            d = np.zeros(6 * n)
            d[keep] = -sl.cho_solve(sl.cho_factor(M, lower=True, check_finite=False), g[keep], check_finite=False)
            new = S @ F.se3_exp(d.reshape(-1, 6))
            out = look(new)
            if out[5] <= cost * (1 + 1e-9) or lam > 1e4:
                break
            lam *= 10
        gain = cost - out[5]
        S, (R, q, W, We, r, cost) = new, out
        lam = max(lam / 10, 1e-9)
        if np.abs(d).max() < tol or gain < 1e-7 * cost:
            break
    return S, H, {"iterations": k + 1, "matches": len(num), "median": float(np.median(r))}
