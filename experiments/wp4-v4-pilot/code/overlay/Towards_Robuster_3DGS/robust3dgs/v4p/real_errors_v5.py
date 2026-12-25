#!/usr/bin/env python3
"""Rule 23.37 (post hoc, fifth version): the fourth version (real_errors_v3.py with torn = TORN) with two checks changed.  The scope and the corrections are the same.

  small drift    Method B fits its constant drift rate whenever left-out loops come 15 % closer, however close they were before.  If they disagree by less than FLOOR (half a sigma
                 of a measurement, 2.5 cm or 1.5 deg; median over the half that the fit moves most), the poses are returned without the fit: there is little to gain, and the fit
                 follows the small systematic errors of the depth camera
  jumps          The own steps are used if the half of the loops that they move most disagrees by more than one sigma.  A single wrong step, for example where the tracking was
                 lost, is crossed by few loops and does not show in that median.  They are now also used if they move at least ten left-out loops by more than TORN (three)
                 sigma and these come 15 % closer
Only input poses and image measurements are read."""
import numpy as np

from robust3dgs.v4p import drift_steps as DS
from robust3dgs.v4p import real_errors as RE
from robust3dgs.v4p import real_errors_v2 as R2
from robust3dgs.v4p import real_errors_v3 as R3
from robust3dgs.v4p import fastpg as F, heldout_decide as HD

FLOOR = 0.5


def off(P, loops):
    """disagreement of the loops with the poses, 6-vectors in sigma"""
    I, J, Z = np.array([q[0] for q in loops]), np.array([q[1] for q in loops]), np.array([q[2] for q in loops])
    return F.se3_log(F.inv(Z) @ F.inv(P[J]) @ P[I]) / F.EDGE_SIGMA


def method_b(X, gap, loops):
    """(decision of Method B, poses, disagreement before a drift fit in sigma)"""
    dec, Y, _ = HD.decide(X.copy(), gap, loops)
    if dec != "corrects drift":
        return dec, Y, None
    L = DS.some_loops(loops)
    x, y = off(X, L), off(Y, L)
    moved = np.linalg.norm(x - y, axis=1)
    before = float(np.median(np.linalg.norm(x, axis=1)[moved >= np.median(moved)]))
    return ("returns the input", X.copy(), before) if before < FLOOR else (dec, Y, before)


def own_steps(Y, gap, loops):
    """(poses, used, numbers)"""
    if len(loops) < HD.MIN_LOOPS:
        return Y, False, {}
    L, B = DS.some_loops(loops), HD.BLOCKS
    W = R2.graph(Y, gap, L, DS.graph(Y, gap + L))
    block = np.minimum((np.arange(len(Y)) * B) // len(Y), B - 1)
    which, x, y = [], [], []                                      # a loop between two of the ten parts is judged twice
    for b in range(B):
        out = [i for i, q in enumerate(L) if b in (block[q[0]], block[q[1]])]
        if out:
            V = R2.graph(Y, gap, [q for q in L if b not in (block[q[0]], block[q[1]])], W, R2.FOLD_ITERS)
            which += out
            x.append(off(Y, [L[i] for i in out]))
            y.append(off(V, [L[i] for i in out]))
    which, x, y = np.array(which), np.concatenate(x), np.concatenate(y)
    a, b, moved = np.linalg.norm(x, axis=1), np.linalg.norm(y, axis=1), np.linalg.norm(x - y, axis=1)
    half, far = moved >= np.median(moved), moved > R3.TORN
    closer = lambda q: 1 - np.median(b[q]) / np.median(a[q]) >= HD.DRIFT_GAIN
    drift = bool(np.median(a[half]) > DS.LIMIT and closer(half))
    m = len(np.unique(which[far]))
    jump = bool(m >= HD.MIN_LOOPS and closer(far))
    n = {"before": float(np.median(a[half])), "after": float(np.median(b[half])), "far": m, "jump": jump and not drift}
    if far.any():
        n.update(far_before=float(np.median(a[far])), far_after=float(np.median(b[far])))
    return (W if drift or jump else Y), drift or jump, n


def decide(X, gap, loops, share):
    """(decision of Method B, poses before the own steps, final poses, numbers); share = real_errors.explained() of every loop; gap with the bridges"""
    good = [q for q, s in zip(loops, share) if s > RE.MAJORITY]
    ok, g = R3.scope(len(X), gap, good, R3.TORN)
    if not ok:
        return "returns the input", X.copy(), X.copy(), {"scope": False, **g, "gross": 0, "gross_used": False, "used": False}
    P, r = R2.replace_gross(X, gap, loops)
    dec, Y, small = method_b(P, gap, loops)
    W, used, n = own_steps(Y, gap, good)
    if used and r["gross_used"]:                                  # the errors add up along the path, they are not errors of single poses
        r["gross_used"] = False
        dec, Y, small = method_b(X, gap, loops)
        W, used, n = own_steps(Y, gap, good)
    return dec, Y, W, {"scope": True, **g, **r, "used": used, "drift_before": small, **n}
