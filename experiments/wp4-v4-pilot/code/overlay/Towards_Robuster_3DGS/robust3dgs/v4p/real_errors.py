#!/usr/bin/env python3
"""Rule 23.32 (post hoc): Method B for errors as real sensors make them.  Method B itself is unchanged; three additions, all from input poses and image measurements only:

  gross errors   before Method B.  Its jitter correction assumes Gaussian errors: a pose that is wrong by half a metre keeps its full weight.  Here the neighbouring frames are
                 solved with input poses whose weight falls when the measurements disagree (Cauchy).  If a pose is further from that solution than GROSS noise units and than
                 one measurement can be wrong (5 cm or 3 deg), the errors are not Gaussian and Method B starts from this solution, provided that the unused loops accept it by
                 the jitter check of Method B (25 %).  No such pose: Method B as it is, bit for bit.  If the next step finds that the loops still disagree, the errors
                 add up along the path (drift) and nothing is replaced
  own steps      after Method B every camera may move on its own (rule 23.31, drift_steps.py)
  majority       that step uses only loops whose measured motion explains more than half of their matched points: in a scene where something moved there is none"""
import math

import numpy as np

from robust3dgs.v4p import drift_steps as DS
from robust3dgs.v4p import backend as BE, drift_t as DT, fastpg as F, heldout_decide as HD, splitprior as SP

GROSS, PRIOR, NU, ROUNDS, INNER, PIXELS, MAJORITY = 6.0, 3.0, 6.0, 20, 3, 3.0, 0.5


# ------------------------------------------------------------------------------------------------ gross errors
def noise(X, gap):
    """size of the input's jitter per axis (m, rad), as Method B estimates it"""
    m = BE.gap1_resid(X, gap)
    return m[0] / SP.MED_TO_SIGMA, math.radians(m[1]) / SP.MED_TO_SIGMA


def deviation(X, Y):
    return np.linalg.norm(Y[:, :3, 3] - X[:, :3, 3], axis=1), np.linalg.norm(F.so3_log(np.swapaxes(X[:, :3, :3], 1, 2) @ Y[:, :3, :3]), axis=1)


def robust(X, gap):
    """(poses, number of gross errors): the pose graph of Method B's jitter check (prior PRIOR noise units), every input pose weighted by 1 / (1 + chi2 / NU), chi2 = its
    squared deviation in noise units over the NU = 6 axes"""
    sc, sr = noise(X, gap)
    P = SP.SplitProblem(X, gap, PRIOR * sc, PRIOR * sr)
    Y = SP.lm(P, X, INNER)[0]
    for _ in range(ROUNDS):
        c, r = deviation(X, Y)
        w = np.sqrt(1 / (1 + ((c / sc) ** 2 + (r / sr) ** 2) / NU))
        P.sc, P.sr = PRIOR * sc / w, PRIOR * sr / w
        Z = SP.lm(P, Y, INNER)[0]
        moved, Y = np.abs(Z[:, :3, 3] - Y[:, :3, 3]).max(), Z
        if moved < 1e-5:
            break
    c, r = deviation(X, Y)
    return Y, int(((c > max(GROSS * sc, F.EDGE_SIGMA[0])) | (r > max(GROSS * sr, F.EDGE_SIGMA[3]))).sum())


def jitter_gains(X, Y, gap, loops):
    """how much better the loops agree with Y than with X, rotation and position: the jitter check of heldout_decide.gains, same formulas and loops"""
    lp, lZ = np.array([q[:2] for q in loops]), np.array([q[2] for q in loops])
    if len(lp) > HD.MAX_LOOPS:
        q = np.random.default_rng(0).choice(len(lp), HD.MAX_LOOPS, replace=False)
        lp, lZ = lp[q], lZ[q]
    gp, gZ = np.array([g[:2] for g in gap]), np.array([g[2] for g in gap])
    I, J = np.concatenate([gp[:, 0], lp[:, 0]]).astype(int), np.concatenate([gp[:, 1], lp[:, 1]]).astype(int)
    Zi, isl, ones = F.inv(np.concatenate([gZ, lZ])), np.arange(len(gp) + len(lp)) >= len(gp), np.ones(len(gp) + len(lp))

    def position(P0):                                             # median disagreement of the loops (cm) after a smooth drift has been fitted
        S = BE.path_s(P0)

        def res(t):
            V = DT.apply_wv(P0, t[:3], t[3:], S)
            return F.se3_log(Zi @ F.inv(V[J]) @ V[I]) / F.EDGE_SIGMA
        t = HD._gauss_newton(res, np.zeros(6), np.array([HD.P_ROT] * 3 + [HD.P_POS] * 3), ones, 5)
        V = DT.apply_wv(P0, t[:3], t[3:], S)
        return np.median(100 * np.linalg.norm((Zi[isl] @ F.inv(V[J[isl]]) @ V[I[isl]])[:, :3, 3], axis=1))

    def rotation(P0):
        S, R0, Zr = BE.path_s(P0), P0[:, :3, :3], Zi[:, :3, :3]

        def res(t):
            Q = np.array([F.so3_exp(v) for v in np.outer(S, t)]) @ R0
            return F.so3_log(Zr @ np.swapaxes(Q[J], 1, 2) @ Q[I]) / F.EDGE_SIGMA[3:]
        t = HD._gauss_newton(res, np.zeros(3), np.full(3, HD.P_ROT), ones, 6)
        return np.median(np.degrees(np.linalg.norm(res(t)[isl] * F.EDGE_SIGMA[3:], axis=1)))
    Q = Y.copy()
    Q[:, :3, 3] = X[:, :3, 3]                                     # orientations of Y, positions of the input
    return 1 - float(rotation(Y) / rotation(X)), 1 - float(position(Y) / position(Q))


# ------------------------------------------------------------------------------------------------ majority
def explained(i, j, Z, ui, uj, di, dj, K):
    """share of the matched points of images i and j that the measured motion brings within PIXELS of each other, in both images; K = fx, fy, cx, cy"""
    fx, fy, cx, cy = K
    back = lambda u, d: np.stack([(u[:, 0] - cx) / fx * d, (u[:, 1] - cy) / fy * d, d], 1)
    front = lambda P: np.stack([fx * P[:, 0] / np.maximum(P[:, 2], 1e-6) + cx, fy * P[:, 1] / np.maximum(P[:, 2], 1e-6) + cy], 1)
    ui, uj, di, dj = (np.asarray(q, float) for q in (ui, uj, di, dj))
    a = np.linalg.norm(front(back(ui, di) @ Z[:3, :3].T + Z[:3, 3]) - uj, axis=1)
    b = np.linalg.norm(front((back(uj, dj) - Z[:3, 3]) @ Z[:3, :3]) - ui, axis=1)
    return float(((a < PIXELS) & (b < PIXELS)).mean())


# ------------------------------------------------------------------------------------------------ all together
def own_steps(Y, gap, loops):
    """(poses, used, median disagreement of the left-out loops before and after): the further step of rule 23.31 and its check"""
    if len(loops) < HD.MIN_LOOPS:
        return Y, False, None, None
    L = DS.some_loops(loops)
    W = DS.graph(Y, gap + L)
    b, a = DS.check(Y, gap, L, W)
    used = bool(b > DS.LIMIT and 1 - a / b >= HD.DRIFT_GAIN)
    return W if used else Y, used, b, a


def decide(X, gap, loops, share):
    """(decision of Method B, poses before the further step, final poses, numbers); share = explained() of every loop"""
    if len(loops) < HD.MIN_LOOPS or not any(j - i == 1 for i, j, _ in gap):
        return "returns the input", X.copy(), X.copy(), {"gross": 0, "gross_used": False, "used": False}
    R, n = robust(X, gap)
    g, P, good = {"gross": n, "gross_used": False}, X, [q for q, s in zip(loops, share) if s > MAJORITY]
    if n:
        g["gain_rot"], g["gain_pos"] = jitter_gains(X, R, gap, loops)
        if max(g["gain_rot"], g["gain_pos"]) >= HD.JITTER_GAIN and min(g["gain_rot"], g["gain_pos"]) >= 0:
            P, g["gross_used"] = R, True
    dec, Y, _ = HD.decide(P.copy(), gap, loops)
    W, used, b, a = own_steps(Y, gap, good)
    if used and g["gross_used"]:                                  # the loops still disagree: the errors add up along the path, they are not errors of single poses
        g["gross_used"] = False
        dec, Y, _ = HD.decide(X.copy(), gap, loops)
        W, used, b, a = own_steps(Y, gap, good)
    g.update(used=used, before=b, after=a, majority=len(good))
    return dec, Y, W, g
