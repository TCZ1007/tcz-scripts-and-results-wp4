#!/usr/bin/env python3
"""Rule 23.31 (post hoc): one more step after Method B, for drift that no smooth curve describes.

Method B's drift model is one constant rate for the whole recording.  Real odometry makes a separate error in every step.  Here every camera may move on its own:
  graph   all measured relative poses (neighbouring frames and at most 1500 loops) and the steps of the poses themselves (frame i to i + 1) as further relative
          measurements, with the same uncertainty (5 cm, 3 deg, Huber) and the solver of Method B; the first camera is fixed.  Nothing about the shape of the drift.
  check   used only if the loops still disagree by more than one sigma of a measurement, and if loops that the graph has not used agree better afterwards by at least
          DRIFT_GAIN (15 %, the drift check of Method B): ten times without the loops that touch one tenth of the frames, median over the half that moves most
Otherwise, and with fewer than ten loops, the result of Method B is returned as it is.  Only input poses and image measurements are read."""
import numpy as np

from robust3dgs.v4p import fastpg as F, heldout_decide as HD

LIMIT, MAX_ITERS, MORE_ITERS = 1.0, 60, 6


def steps(Y):
    return [(i, i + 1, F.inv(Y[i + 1]) @ Y[i]) for i in range(len(Y) - 1)]


def some_loops(loops):
    """the loops Method B's own check uses"""
    if len(loops) <= HD.MAX_LOOPS:
        return loops
    return [loops[i] for i in sorted(np.random.default_rng(0).choice(len(loops), HD.MAX_LOOPS, replace=False))]


def graph(Y, terms, start=None, iters=MAX_ITERS):
    return F.solve(Y if start is None else start, terms + steps(Y), priors=(), fixed=(0,), max_iters=iters)[0]


def check(Y, gap, loops, W):
    """median disagreement (in sigma) of left-out loops before and after the graph, over the half that the graph moves most"""
    n, B = len(Y), HD.BLOCKS
    block = np.minimum((np.arange(n) * B) // n, B - 1)
    I, J, Zi = np.array([l[0] for l in loops]), np.array([l[1] for l in loops]), F.inv(np.array([l[2] for l in loops]))
    x, y = [], []
    for b in range(B):
        out = (block[I] == b) | (block[J] == b)
        if out.any():
            V = graph(Y, gap + [l for l, o in zip(loops, out) if not o], start=W, iters=MORE_ITERS)
            for P, e in ((Y, x), (V, y)):
                e.append(F.se3_log(Zi[out] @ F.inv(P[J[out]]) @ P[I[out]]) / F.EDGE_SIGMA)
    x, y = np.concatenate(x), np.concatenate(y)
    moved = np.linalg.norm(x - y, axis=1)
    top = moved >= np.median(moved)
    return float(np.median(np.linalg.norm(x, axis=1)[top])), float(np.median(np.linalg.norm(y, axis=1)[top]))


def decide(X, gap, loops):
    """(decision of Method B, its poses, the poses after the further step, numbers)"""
    dec, Y, g = HD.decide(X.copy(), gap, loops)
    if len(loops) < HD.MIN_LOOPS or not any(j - i == 1 for i, j, _ in gap):
        return dec, Y, Y, {"used": False}
    L = some_loops(loops)
    W = graph(Y, gap + L)
    before, after = check(Y, gap, L, W)
    used = before > LIMIT and 1 - after / before >= HD.DRIFT_GAIN
    return dec, Y, W if used else Y, {"used": bool(used), "before": before, "after": after, "graph": W}
