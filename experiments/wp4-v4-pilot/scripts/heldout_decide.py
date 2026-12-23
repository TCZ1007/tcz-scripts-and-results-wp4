#!/usr/bin/env python3
"""Rule 23.24: should an input be corrected?  Every recording decides on its own training images, instead of the fixed limits of Method B (jitter ratio 4, 0.5 deg,
1.40 cm).  A correction is accepted only if measurements that it did not use agree clearly better afterwards; otherwise the input is returned unchanged.

  loops     pairs of training images taken more than ten frames apart that show the same place, with their measured relative pose
  jitter    the correction uses neighbouring frames only (split prior of Method B), so every loop is a check.  Rotation and position are judged separately, after a
            smooth drift has been removed from both sides.  Accepted if the median disagreement of the loops falls by at least JITTER_GAIN
  drift     the fit uses the loops, so it is repeated ten times without one tenth of the recording and judged by the loops that touch the part left out (median over the
            half that the correction moves most, better one of the two drift models).  Accepted if the disagreement falls by at least DRIFT_GAIN
  < 10 loops, or no measurement between consecutive frames: nothing can be checked, the input is returned

The corrections themselves are those of Method B, unchanged (splitprior.b1s, drift_t.c1g).  decide() receives input poses and image measurements only."""
import math

import numpy as np

from robust3dgs.v4p import backend as BE, drift_t as DT, fastpg as F, splitprior as SP

JITTER_GAIN, DRIFT_GAIN, MIN_LOOPS, MAX_LOOPS, BLOCKS = 0.25, 0.15, 10, 1500, 10
P_ROT, P_POS = 1 / math.radians(10) ** 2, 1 / 0.1 ** 2                        # weak prior of the drift fit: 10 deg, 10 cm


def _gauss_newton(res, x, prior, keep, iters):
    """robust least squares (weight 1 / |e| beyond one sigma) of a few parameters, numerical derivatives"""
    m, h = len(x), 1e-5
    for _ in range(iters):
        e = res(x)
        J = np.stack([(res(x + h * np.eye(m)[a]) - res(x - h * np.eye(m)[a])) / (2 * h) for a in range(m)], 2)
        q = np.linalg.norm(e, axis=1)
        w = np.where(q > 1, 1 / np.maximum(q, 1e-12), 1.0) * keep
        step = -np.linalg.solve(np.einsum("e,eki,ekj->ij", w, J, J) + np.diag(prior), np.einsum("e,eki,ek->i", w, J, e) + prior * x)
        x = x + step
        if np.abs(step).max() < 1e-6:
            break
    return x


def gains(X, gap, loops):
    """how much better the left-out measurements agree after each correction (0.25 = 25 % smaller median disagreement)"""
    n = len(X)
    m = BE.gap1_resid(X, gap)
    sc, sr = m[0] / 2.175, math.radians(m[1]) / 2.175                          # size of the disagreement between consecutive frames
    lp, lZ = np.array([l[:2] for l in loops]), np.array([l[2] for l in loops])
    if len(lp) > MAX_LOOPS:
        q = np.random.default_rng(0).choice(len(lp), MAX_LOOPS, replace=False)
        lp, lZ = lp[q], lZ[q]
    gp, gZ = np.array([g[:2] for g in gap]), np.array([g[2] for g in gap])
    I, J = np.concatenate([gp[:, 0], lp[:, 0]]).astype(int), np.concatenate([gp[:, 1], lp[:, 1]]).astype(int)
    Zi = F.inv(np.concatenate([gZ, lZ]))
    isl, ones = np.arange(len(I)) >= len(gp), np.ones(len(I))
    li, lj, Zl = I[isl], J[isl], Zi[isl]

    def drift_model(P0, joint):
        S = BE.path_s(P0)
        prior = np.array([P_ROT] * 3 + ([P_POS] * 3 if joint else []))
        ap = lambda t: DT.apply_wv(P0, t[:3], t[3:] if joint else np.zeros(3), S)

        def res(t):
            Y = ap(t)
            return F.se3_log(Zi @ F.inv(Y[J]) @ Y[I]) / F.EDGE_SIGMA
        return ap, res, prior

    def without_drift(P0):
        ap, res, prior = drift_model(P0, True)
        return ap(_gauss_newton(res, np.zeros(6), prior, ones, 5))

    def loop_position_error(Y):
        return np.median(100 * np.linalg.norm((Zl @ F.inv(Y[lj]) @ Y[li])[:, :3, 3], axis=1))

    def loop_rotation_error(P0):                                               # after removing a heading drift fitted on the orientations alone
        S, R0, Zr = BE.path_s(P0), P0[:, :3, :3], Zi[:, :3, :3]

        def res(t):
            Q = np.array([F.so3_exp(v) for v in np.outer(S, t)]) @ R0
            return F.so3_log(Zr @ np.swapaxes(Q[J], 1, 2) @ Q[I]) / F.EDGE_SIGMA[3:]
        t = _gauss_newton(res, np.zeros(3), np.full(3, P_ROT), ones, 6)
        return np.median(np.degrees(np.linalg.norm(res(t)[isl] * F.EDGE_SIGMA[3:], axis=1)))

    Y = SP.lm(SP.SplitProblem(X, gap, 3 * sc, 3 * sr), X)[0]                   # jitter removed with neighbouring frames only
    Q = Y.copy()
    Q[:, :3, 3] = X[:, :3, 3]                                                  # orientations corrected, positions of the input
    g = {"loops": len(loops), "jitter_rot": 1 - float(loop_rotation_error(Y) / loop_rotation_error(X)),
         "jitter_pos": 1 - float(loop_position_error(without_drift(Y)) / loop_position_error(without_drift(Q)))}
    block = np.minimum((np.arange(n) * BLOCKS) // n, BLOCKS - 1)
    for tag, joint in (("drift_rot", False), ("drift_joint", True)):
        ap, res, prior = drift_model(X, joint)
        full = _gauss_newton(res, np.zeros(len(prior)), prior, ones, 8)
        x0, before, after = res(np.zeros(len(prior))), [], []
        for b in range(BLOCKS):
            touch = (block[I] == b) | (block[J] == b)
            h = touch & isl
            if h.any():
                before.append(x0[h])
                after.append(res(_gauss_newton(res, full, prior, (~touch).astype(float), 3))[h])
        x, y = np.concatenate(before), np.concatenate(after)
        nx, ny, moved = np.linalg.norm(x, axis=1), np.linalg.norm(y, axis=1), np.linalg.norm(x - y, axis=1)
        top = moved >= np.median(moved)
        g[tag] = 1 - float(np.median(ny[top]) / np.median(nx[top]))
        g[tag + "_fit"] = [float(np.degrees(np.linalg.norm(full[:3]))), float(100 * np.linalg.norm(full[3:])) if joint else 0.0]
    return g


def decide(X, gap, loops):
    """(decision, Y, numbers); X = input poses (n, 4, 4), gap / loops = lists of (i, j, Z)"""
    if len(loops) < MIN_LOOPS or not any(j - i == 1 for i, j, _ in gap):
        return "returns the input", X.copy(), {"loops": len(loops)}
    g = gains(X, gap, loops)
    r, p = g["jitter_rot"] >= JITTER_GAIN, g["jitter_pos"] >= JITTER_GAIN
    if r or p:
        jt = BE.jitter_test(X, gap)                                            # b1s reads its two flags and the size of the disagreement
        g["part"] = "r" * r + "p" * p
        return "corrects jitter", SP.b1s(X, gap, dict(jt, ratio_rot=99.0 if r else 1.0, ratio_trans=99.0 if p else 1.0))[0], g
    if max(g["drift_rot"], g["drift_joint"]) >= DRIFT_GAIN:
        Y, d = DT.c1g(X, gap + loops)
        g["part"] = d["branch"]
        return ("returns the input" if d["branch"] == "input" else "corrects drift"), Y, g
    return "returns the input", X.copy(), g
