#!/usr/bin/env python3
"""Rule 23.34 (post hoc): the additions of rule 23.32 (real_errors.py) after their test on ETH3D.  Method B itself is unchanged; only input poses and image measurements are
read.  What the test showed to be missing:

  chain          The measurements can only correct what they hold together.  A step between two neighbouring training images is held if measurements lead from one image to the
                 other, directly or through other images.  A step that is not held is measured over the video frames between its two images (bridge; evaluation frames are
                 never used).  If fewer than SPAN (90 %) of the steps are held after that, the input is returned, as with fewer than ten loops
  gross errors   Found as before (real_errors.robust).  The median over all loops hardly sees a few very wrong poses.  They are now accepted by the neighbour measurements that
                 touch the poses in question, each judged by a solution that has not used it (FOLDS parts): 25 % closer, neither rotation nor position worse, and the
                 loops not worse
  own steps      As before (drift_steps.py), but input steps, neighbour measurements and loops weigh as much as their own consistency shows: noise per axis from closed
                 triangles of measurements and from the difference between input steps and measurements, medians, no reference
Unchanged: loops on moving things do not count (majority), the own steps are used only if left-out loops disagree by more than one sigma before and by 15 % less afterwards."""
import math

import numpy as np

from robust3dgs.v4p import drift_steps as DS
from robust3dgs.v4p import real_errors as RE
from robust3dgs.v4p import fastpg as F, heldout_decide as HD

SPAN, FOLDS, C_HUBER, MIN_TRIANGLES, FOLD_ITERS = 0.90, 5, 3.5, 10, 8
MEDIAN3 = 1.538                                                   # median of the length of three standard normal numbers
FEW = (0.01, math.radians(0.6))                                   # noise of a neighbour measurement (m, rad per axis) if there are too few triangles


# ------------------------------------------------------------------------------------------------ chain
def open_steps(n, terms):
    """steps i -> i + 1 that no chain of measurements holds"""
    p = list(range(n))

    def root(i):
        while p[i] != i:
            p[i] = p[p[i]]
            i = p[i]
        return i
    for i, j, _ in terms:
        p[root(i)] = root(j)
    return [i for i in range(n - 1) if root(i) != root(i + 1)]


def bridge(m, measured):
    """motion from the first to the last of m video frames, over the fewest measured pairs {(p, q): Z_q<-p}; (Z, links) or (None, 0)"""
    link = {}
    for (p, q), Z in measured.items():
        link.setdefault(p, []).append((q, Z))
        link.setdefault(q, []).append((p, F.inv(Z)))
    seen, todo = {0: (np.eye(4), 0)}, [0]
    while todo:
        p = todo.pop(0)
        for q, Z in link.get(p, []):
            if q not in seen:
                seen[q] = Z @ seen[p][0], seen[p][1] + 1
                todo.append(q)
    return seen.get(m - 1, (None, 0))


# ------------------------------------------------------------------------------------------------ gross errors
def flagged(X, R, gap):
    """poses that real_errors.robust calls gross errors"""
    sc, sr = RE.noise(X, gap)
    c, r = RE.deviation(X, R)
    return (c > max(RE.GROSS * sc, F.EDGE_SIGMA[0])) | (r > max(RE.GROSS * sr, F.EDGE_SIGMA[3]))


def left_out(X, bad, gap):
    """medians (cm, deg) by which the neighbour measurements that touch a pose in question disagree with the input and with a solution that has not used them; None if fewer than ten"""
    T = [i for i, q in enumerate(gap) if bad[q[0]] or bad[q[1]]]
    if len(T) < HD.MIN_LOOPS:
        return None
    fold, A, B = np.random.default_rng(0).permutation(len(T)) % FOLDS, [], []

    def off(P, L):
        E = F.inv(np.array([q[2] for q in L])) @ F.inv(P[[q[1] for q in L]]) @ P[[q[0] for q in L]]
        return np.stack([100 * np.linalg.norm(E[:, :3, 3], axis=1), np.degrees(np.linalg.norm(F.so3_log(E[:, :3, :3]), axis=1))], 1)
    for f in range(FOLDS):
        out = {T[i] for i in np.nonzero(fold == f)[0]}
        L = [gap[i] for i in sorted(out)]
        R, _ = RE.robust(X, [q for i, q in enumerate(gap) if i not in out])
        A.append(off(X, L))
        B.append(off(R, L))
    return np.median(np.concatenate(A), 0), np.median(np.concatenate(B), 0)


def replace_gross(X, gap, loops):
    """(poses to start from, numbers)"""
    R, n = RE.robust(X, gap)
    g = {"gross": n, "gross_used": False}
    if n:
        d = left_out(X, flagged(X, R, gap), gap)
        g["loops_gain"] = [float(q) for q in RE.jitter_gains(X, R, gap, loops)]
        if d is not None:
            g["left_out"] = [float(q) for e in d for q in e]
            gain = 1 - d[1] / d[0]
            g["gross_used"] = bool(gain.max() >= HD.JITTER_GAIN and gain.min() >= 0 and min(g["loops_gain"]) >= 0)
    return (R if g["gross_used"] else X), g


# ------------------------------------------------------------------------------------------------ own steps
def spread(E):
    """noise per axis (m, rad) of 6-vectors"""
    return np.median(np.linalg.norm(E[:, :3], axis=1)) / MEDIAN3, np.median(np.linalg.norm(E[:, 3:], axis=1)) / MEDIAN3


def measured_noise(n, gap, L):
    """noise per axis (m, rad) of a neighbour measurement and of a loop"""
    Z, ZL = {(i, j): z for i, j, z in gap}, {(i, j): z for i, j, z in L}
    c = [i for i in range(n - 3) if all(q in Z for q in ((i, i + 1), (i + 1, i + 2), (i + 2, i + 3), (i, i + 3)))]
    near = FEW                                                    # 0-1-2-3 against 0-3: four measurements
    if len(c) >= MIN_TRIANGLES:
        near = tuple(q / 2 for q in spread(F.se3_log(np.array([F.inv(Z[i, i + 3]) @ Z[i + 2, i + 3] @ Z[i + 1, i + 2] @ Z[i, i + 1] for i in c]))))
    t = [(i, j) for i, j in ZL if (i + 1, j) in ZL and (i, i + 1) in Z]
    loop = tuple(2 * b for b in near)                             # two loops of neighbouring images and the measurement between these
    if len(t) >= MIN_TRIANGLES:
        loop = tuple(max(math.sqrt(max(a * a - b * b, 0) / 2), b) for a, b in zip(spread(F.se3_log(np.array([F.inv(ZL[i, j]) @ ZL[i + 1, j] @ Z[i, i + 1] for i, j in t]))), near))
    return near, loop


def noises(Y, gap, L):
    """noise per axis (m, rad) of the input's steps, of a neighbour measurement and of a loop"""
    near, loop = measured_noise(len(Y), gap, L)
    Z = {(i, j): z for i, j, z in gap}
    d = spread(F.se3_log(np.array([F.inv(Z[i, i + 1]) @ F.inv(Y[i + 1]) @ Y[i] for i in range(len(Y) - 1) if (i, i + 1) in Z])))
    step = tuple(max(math.sqrt(max(a * a - b * b, 0)), 0.1 * b) for a, b in zip(d, near))
    return step, near, loop


def graph(Y, gap, L, start, iters=DS.MAX_ITERS):
    """drift_steps.graph with measured noise; Huber limit of the solver (1 unit) at C_HUBER times the noise"""
    v = [np.array([C_HUBER * q[0]] * 3 + [C_HUBER * q[1]] * 3) for q in noises(Y, gap, L)]
    T = [(i, j, z, v[1]) for i, j, z in gap] + [(i, j, z, v[2]) for i, j, z in L] + [(i, j, z, v[0]) for i, j, z in DS.steps(Y)]
    return F.solve(start, T, priors=(), fixed=(0,), max_iters=iters)[0]


def check(Y, gap, loops, W):
    """drift_steps.check with that graph"""
    n, B = len(Y), HD.BLOCKS
    block = np.minimum((np.arange(n) * B) // n, B - 1)
    I, J, Zi = np.array([q[0] for q in loops]), np.array([q[1] for q in loops]), F.inv(np.array([q[2] for q in loops]))
    x, y = [], []
    for b in range(B):
        out = (block[I] == b) | (block[J] == b)
        if out.any():
            V = graph(Y, gap, [q for q, o in zip(loops, out) if not o], W, FOLD_ITERS)
            for P, e in ((Y, x), (V, y)):
                e.append(F.se3_log(Zi[out] @ F.inv(P[J[out]]) @ P[I[out]]) / F.EDGE_SIGMA)
    x, y = np.concatenate(x), np.concatenate(y)
    moved = np.linalg.norm(x - y, axis=1)
    top = moved >= np.median(moved)
    return float(np.median(np.linalg.norm(x, axis=1)[top])), float(np.median(np.linalg.norm(y, axis=1)[top]))


def own_steps(Y, gap, loops):
    """(poses, used, median disagreement of the left-out loops before and after)"""
    if len(loops) < HD.MIN_LOOPS:
        return Y, False, None, None
    L = DS.some_loops(loops)
    W = graph(Y, gap, L, DS.graph(Y, gap + L))
    b, a = check(Y, gap, L, W)
    used = bool(b > DS.LIMIT and 1 - a / b >= HD.DRIFT_GAIN)
    return W if used else Y, used, b, a


# ------------------------------------------------------------------------------------------------ all together
def decide(X, gap, loops, share):
    """(decision of Method B, poses before the own steps, final poses, numbers); share = real_errors.explained() of every loop; gap with the bridges"""
    held = 1 - len(open_steps(len(X), gap + loops)) / (len(X) - 1)
    if len(loops) < HD.MIN_LOOPS or held < SPAN or not any(j - i == 1 for i, j, _ in gap):
        return "returns the input", X.copy(), X.copy(), {"held": held, "gross": 0, "gross_used": False, "used": False}
    dec, Y, W, g = correct(X, gap, loops, share)
    return dec, Y, W, {"held": held, **g}


def correct(X, gap, loops, share):
    """the same for a recording in scope"""
    P, g = replace_gross(X, gap, loops)
    good = [q for q, s in zip(loops, share) if s > RE.MAJORITY]
    dec, Y, _ = HD.decide(P.copy(), gap, loops)
    W, used, b, a = own_steps(Y, gap, good)
    if used and g["gross_used"]:                                  # the loops still disagree: the errors add up along the path, they are not errors of single poses
        g["gross_used"] = False
        dec, Y, _ = HD.decide(X.copy(), gap, loops)
        W, used, b, a = own_steps(Y, gap, good)
    g.update(used=used, before=b, after=a, majority=len(good))
    return dec, Y, W, g
