#!/usr/bin/env python3
"""Method B from rule 23.42 on (mode b6; the sixth version of rule 23.40, scripts/real_errors_v6.py; the only change is that the numbers of the jitter decision are returned too).
It knows nothing about the form of the drift.  Scope, gross errors of single poses and the correction of jitter are those of
the fifth version (real_errors_v5.py).  The constant drift rate of Method B is gone, and so are the own steps with their limit of one sigma.  In their place one drift step:

  law       how the error of the input grows along the path is read from the recording (drift_law.py); no growth, no change
  graph     measured relative poses and the input (its steps, or its poses if they had jitter) in one pose graph, each with the error found for it
  again     an input that is worse than the images themselves is measured again as a whole, with the graph of the fifth version
  check     as for every correction of Method B: loops that the graph has not used must agree at least DRIFT_GAIN (15 %) better with it, ten times without the loops that touch one
            tenth of the images, median over the half that is moved most.  As in the fifth version it is also enough if at least ten left-out loops move by more than three sigma
            and come that much closer (a single wrong step is crossed by few loops)
The error of the image measurements comes from other recordings of the same camera (law, drift_law_calibrate.py).  Only input poses and image measurements are read."""
import numpy as np

from robust3dgs.v4p import drift_law as DL
from robust3dgs.v4p import drift_steps as DS
from robust3dgs.v4p import real_errors as RE
from robust3dgs.v4p import real_errors_v2 as R2
from robust3dgs.v4p import real_errors_v3 as R3
from robust3dgs.v4p import real_errors_v5 as R5
from robust3dgs.v4p import heldout_decide as HD

FOLD_ITERS = 6


def jitter_only(X, gap, loops):
    """Method B without its drift model"""
    dec, Y, h = HD.decide(X.copy(), gap, loops)
    return (dec, Y, h) if dec == "corrects jitter" else ("returns the input", X.copy(), h)


def drift_step(X, Y, gap, loops, points, law):
    """(poses, used, numbers); X = input, Y = the same after the correction of its jitter"""
    if len(loops) < HD.MIN_LOOPS:
        return Y, False, {}
    L, B = DS.some_loops(loops), HD.BLOCKS
    single = not np.array_equal(X, Y)
    W, z = DL.correct(Y, gap, L, points, law, R2.graph(Y, gap, L, DS.graph(Y, gap + L)), X if single else None)
    if np.array_equal(W, Y):
        return Y, False, z
    block = np.minimum((np.arange(len(Y)) * B) // len(Y), B - 1)
    which, x, y = [], [], []                                      # a loop between two of the ten parts is judged twice
    for b in range(B):
        out = np.array([b in (block[q[0]], block[q[1]]) for q in L])
        if out.any():
            keep = [q for q, o in zip(L, out) if not o]
            V = R2.graph(Y, gap, keep, W, R2.FOLD_ITERS) if z["again"] else DL.again(Y, z, keep, W, FOLD_ITERS)
            which += list(np.nonzero(out)[0])
            x.append(R5.off(Y, [q for q, o in zip(L, out) if o]))
            y.append(R5.off(V, [q for q, o in zip(L, out) if o]))
    which, x, y = np.array(which), np.concatenate(x), np.concatenate(y)
    a, b, moved = np.linalg.norm(x, axis=1), np.linalg.norm(y, axis=1), np.linalg.norm(x - y, axis=1)
    half, far = moved >= np.median(moved), moved > R3.TORN
    closer = lambda q: bool(1 - np.median(b[q]) / np.median(a[q]) >= HD.DRIFT_GAIN)
    drift, jump = closer(half), len(np.unique(which[far])) >= HD.MIN_LOOPS and closer(far)
    return W if drift or jump else Y, drift or jump, {**z, "before": float(np.median(a[half])), "after": float(np.median(b[half])), "jump": jump and not drift}


def decide(X, gap, loops, share, points, law):
    """(decision of Method B on jitter, poses before the drift step, final poses, numbers); share = real_errors.explained() of every loop; gap with the bridges; points = the middles of the
    matched points (drift_law.middles) of neighbours and loops"""
    good = [q for q, s in zip(loops, share) if s > RE.MAJORITY]
    ok, g = R3.scope(len(X), gap, good, R3.TORN)
    if not ok:
        return "returns the input", X.copy(), X.copy(), {"scope": False, **g, "gross": 0, "gross_used": False, "used": False}
    P, r = R2.replace_gross(X, gap, loops)
    dec, Y, h = jitter_only(P, gap, loops)
    W, used, n = drift_step(P, Y, gap, good, points, law)
    if used and r["gross_used"]:                                  # the errors add up along the path, they are not errors of single poses
        r["gross_used"] = False
        dec, Y, h = jitter_only(X, gap, loops)
        W, used, n = drift_step(X, Y, gap, good, points, law)
    return dec, Y, W, {"scope": True, **g, **r, "used": used, **n, "heldout": h}
