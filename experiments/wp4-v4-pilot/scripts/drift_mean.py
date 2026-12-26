#!/usr/bin/env python3
"""Drift step of rule 23.43 (seventh version).  drift_law.py reads from the recording how probable every explanation of the growing error is (nothing grows; random; the same error every metre, with
a direction that is fixed in the room or in the camera; both) and how large the error is then.  The sixth version averages these sizes and solves one graph.  That is the best answer only among
those that are linear in the measurements: where two explanations are about as probable, it is a compromise that fits neither.  Here every explanation gets its own graph, and the solutions are
averaged, weighted with the same probabilities.  This is the answer with the smallest expected square of the error (Magill 1965, IEEE Trans. Automatic Control 10(4), estimation with several
possible models; Hoeting et al. 1999, Statistical Science 14(4), Bayesian model averaging).  Whether anything grows, the probabilities, the sizes, the graph and the check by left-out loops are
those of the sixth version; no number is added, except that the least probable explanations are left out as long as they have 1 % together (saves time)."""
import copy
import itertools

import numpy as np

import drift_law as DL
from robust3dgs.v4p import fastpg as F

REST = 0.01                                                       # probability that is not computed
STILL = [{**DL.NONE, "p": 1.0}]                                   # a quantity in which nothing grows


def explanations(z):
    """[(probability, [position, rotation])], most probable first; z = the reading of drift_law.read()"""
    both = [(a["p"] * b["p"], [a, b]) for a, b in itertools.product(*(q["each"] if q["evidence"] > 0 else STILL for q in z))]
    both.sort(key=lambda q: -q[0])
    return both[:int(np.searchsorted(np.cumsum([p for p, _ in both]), 1 - REST)) + 1]


def mean(P, p):
    """average of several trajectories P with weights p, positions and rotations"""
    P, p = np.asarray(P), np.asarray(p) / np.sum(p)
    M = P[int(np.argmax(p))].copy()
    M[:, :3, 3] = np.einsum("k,kni->ni", p, P[:, :, :3, 3])
    for _ in range(4):                                            # the rotation from which the others are off by zero on average
        w = np.einsum("k,kni->ni", p, np.array([F.so3_log(M[:, :3, :3].transpose(0, 2, 1) @ Q[:, :3, :3]) for Q in P]))
        M[:, :3, :3] = M[:, :3, :3] @ F.se3_exp(np.concatenate([np.zeros_like(w), w], 1))[:, :3, :3]
    return M


def solutions(X, im, n, starts, iters=60):
    """one graph for every explanation; with neither drift nor jitter the input is the solution"""
    nothing = lambda law: n["raw"] is None and not any(q["walk"] or q["rate"] for q in law)
    return [X.copy() if nothing(law) else DL.solve(X, im, law, n["kappa"], Y, n["raw"], n["still"], iters)[0] for (_, law), Y in zip(n["each"], starts)]


def correct(X, gap, loops, points, camera, start, raw=None):
    """as drift_law.correct()"""
    V, n = DL.correct(X, gap, loops, points, camera, start, raw, graph=False)
    if "law" not in n:                                            # nothing grows, or everything is measured again
        return V, n
    n["each"] = explanations(n["read"])
    n["solutions"] = solutions(X, n["im"], n, [start] * len(n["each"]))
    return mean(n["solutions"], [p for p, _ in n["each"]]), n


def again(X, n, loops, start, iters):
    """the same graphs with other loops, a few steps from their solutions"""
    im = copy.copy(n["im"])
    im.loops = loops
    return mean(solutions(X, im, n, n["solutions"], iters), [p for p, _ in n["each"]])
