#!/usr/bin/env python3
"""Rule 23.35 (post hoc): the second version (real_errors_v2.py) with another scope.  The corrections are the same; what changed is when the method may be used at all.  This is
now decided by the image measurements alone, before the input poses are looked at, so it is a property of the recording and not of the input:

  loops          at least ten loops that a majority of their matched points supports (as before)
  one piece      the measurements (neighbours, bridges, these loops) connect at least SPAN (90 %) of the images with one another.  Rule 23.34 asked for 90 % of the steps; a
                 recording in two halves passed
  no conflict    a trajectory is solved from the measurements alone, without any input pose.  At most CONFLICT (10 %) of the neighbour measurements may be further from it than one
                 sigma of a measurement (5 cm, 3 deg).  Measurements on things that move, or wrong ones, cannot be satisfied by one trajectory
Otherwise the input is returned.

Rule 23.36 (post hoc, fourth version) asks for one thing more:
  no torn step   every step between two images is covered by at least one neighbour measurement that agrees with that trajectory within TORN sigma.  Loops between places that only
                 look alike agree with one another, so nothing else reveals them; but they can only be satisfied by tearing the chain of neighbours somewhere.  Three sigma is the
                 limit of RTAB-Map, which drops a loop when a link is further off than that after the optimisation (RGBD/OptimizeMaxError)"""
import heapq

import numpy as np

from robust3dgs.v4p import drift_steps as DS
from robust3dgs.v4p import real_errors as RE
from robust3dgs.v4p import real_errors_v2 as R2
from robust3dgs.v4p import fastpg as F, heldout_decide as HD

CONFLICT, TORN = 0.10, 3.0
FAR, ITERS = 50, 80                                               # FAR: links a loop counts for when the start values are chained


def largest_piece(n, terms):
    """images of the largest connected piece"""
    p = list(range(n))

    def root(i):
        while p[i] != i:
            p[i] = p[p[i]]
            i = p[i]
        return i
    for i, j, _ in terms:
        p[root(i)] = root(j)
    r = np.array([root(i) for i in range(n)])
    v, c = np.unique(r, return_counts=True)
    return np.nonzero(r == v[c.argmax()])[0]


def chain(n, gap, loops):
    """(start poses of n connected images from the measurements, seen from the middle image; loops used for that)"""
    link = [[] for _ in range(n)]
    for w, T in ((1, gap), (FAR, loops)):
        for q, (i, j, Z) in enumerate(T):                         # Z = X_j^-1 X_i
            link[i].append((j, F.inv(Z), w, q))
            link[j].append((i, Z, w, q))
    P, todo, c, used = [None] * n, [(0, 0, n // 2, np.eye(4), -1)], 0, []
    while todo:
        d, _, i, X, q = heapq.heappop(todo)
        if P[i] is None:
            P[i] = X
            if q >= 0:
                used.append(loops[q])
            for j, Z, w, q in link[i]:
                if P[j] is None:
                    c += 1
                    heapq.heappush(todo, (d + w, c, j, X @ Z, q if w == FAR else -1))
    return np.array(P), used


def alone(n, gap, loops):
    """(images of the largest piece, their trajectory from the measurements alone, neighbour measurements in the numbering of the piece)"""
    I = largest_piece(n, gap + loops)
    at = {int(q): i for i, q in enumerate(I)}
    gap, loops = ([(at[i], at[j], Z) for i, j, Z in T if i in at and j in at] for T in (gap, loops))
    X, used = chain(len(I), gap, loops)
    loops = DS.some_loops(loops)
    if len(largest_piece(len(I), gap + loops)) < len(I):          # the choice has dropped a loop that holds the piece together
        have = {q[:2] for q in loops}
        loops = loops + [q for q in used if q[:2] not in have]
    v = [np.array([R2.C_HUBER * q[0]] * 3 + [R2.C_HUBER * q[1]] * 3) for q in R2.measured_noise(len(I), gap, loops)]
    T = [(i, j, Z, v[0]) for i, j, Z in gap] + [(i, j, Z, v[1]) for i, j, Z in loops]
    return I, F.solve(X, T, priors=(), fixed=(len(I) // 2,), max_iters=ITERS)[0], gap


def scope(n, gap, loops, torn=np.inf):
    """(may the method be used, numbers); loops = those with a majority; torn = TORN for the fourth version"""
    g = {"majority": len(loops), "piece": len(largest_piece(n, gap + loops)) / n, "conflict": None, "torn": None}
    if len(loops) < HD.MIN_LOOPS or g["piece"] < R2.SPAN or not any(j - i == 1 for i, j, _ in gap):
        return False, g
    _, W, near = alone(n, gap, loops)
    e = F.se3_log(F.inv(np.array([q[2] for q in near])) @ F.inv(W[[q[1] for q in near]]) @ W[[q[0] for q in near]]) / F.EDGE_SIGMA
    e, best = np.linalg.norm(e, axis=1), {}
    for (i, j, _), v in zip(near, e):
        for q in range(i, j):
            best[q] = min(best.get(q, np.inf), float(v))
    g["conflict"], g["torn"] = float((e > 1).mean()), max(best.values())
    return g["conflict"] <= CONFLICT and g["torn"] <= torn, g


def decide(X, gap, loops, share, torn=np.inf):
    """(decision of Method B, poses before the own steps, final poses, numbers); share = real_errors.explained() of every loop; gap with the bridges"""
    ok, g = scope(len(X), gap, [q for q, s in zip(loops, share) if s > RE.MAJORITY], torn)
    if not ok:
        return "returns the input", X.copy(), X.copy(), {"scope": False, **g, "gross": 0, "gross_used": False, "used": False}
    dec, Y, W, r = R2.correct(X, gap, loops, share)
    return dec, Y, W, {"scope": True, **g, **r}
