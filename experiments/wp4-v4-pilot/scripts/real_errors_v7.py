#!/usr/bin/env python3
"""Seventh version (rule 23.43): the sixth (real_errors_v6.py), but the drift step averages the solutions of all explanations instead of their sizes (drift_mean.py).  Everything else is the same."""
import drift_mean as DM
import real_errors_v6 as R6


def decide(X, gap, loops, share, points, law):
    return R6.decide(X, gap, loops, share, points, law, DM)
