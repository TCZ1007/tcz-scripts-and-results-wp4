#!/usr/bin/env python
"""WP2 v2 s04 offline tests (EXPERIMENT_PLAN §10 s04 row): scoring known answers on synthetic metric tables (§6.2-§6.7 incl.
every §6.3 table cell and every §6.4 case), densify §7.2 (A1/A2/A3/B0/B1/C1/C2/D, midpoint + stride rounding, dedupe,
stop reasons), joint axes §7.4 (three cases) and interaction, depth metrics §3.3, PSNR/SSIM (splatfacto's metric classes
on CPU), SE(3) alignment applied to held-out views §5.1, metric<->scene conversion and export join by file name §5.4,
ATE/RPE known answers §5.3, run ids / argv whitelist / config.yml checks / seeds, slots and the VRAM sampler, queue
(deterministic assignment, s06 dry run, locks, disk gates, retry rule), sealed scan, calibration lock, end-to-end
synthetic workspace (check-clean -> calibrate -> report -> verify -> densify/joint plans -> freeze -> lock -> open).
CPU only (CUDA hidden), no gsplat, no nerfstudio model import.
  python scripts/tests/test_offline_b.py [--out FILE]      exit 0 iff every test passes
"""
import argparse
import copy
import glob
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback

os.environ["CUDA_VISIBLE_DEVICES"] = ""
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
sys.path.insert(0, SCRIPTS)
import numpy as np  # noqa: E402

import v2_common as V  # noqa: E402
import v2_evlib as E  # noqa: E402
import v2_queue as Q  # noqa: E402
import v2_results as RS  # noqa: E402
import v2_runs as R  # noqa: E402
import v2_score as SC  # noqa: E402

TESTS = []
FIX = os.path.join(HERE, "fixtures")
PY = sys.executable


def test(fn):
    TESTS.append(fn)
    return fn


def close(a, b, tol=1e-12):
    return abs(float(a) - float(b)) <= tol


def tab(ssim, psnr=None, lpips=None, mae=None, cov=None, names=None):
    names = names or ["v%d" % i for i in range(len(ssim))]
    out = {}
    for i, n in enumerate(names):
        out[n] = {"ssim": ssim[i], "psnr": 25.0 if psnr is None else psnr[i], "lpips": 0.2 if lpips is None else lpips[i],
                  "mae": 0.1 if mae is None else mae[i], "cov": 0.9 if cov is None else cov[i], "rmse": 0.1, "absrel": 0.05}
    return out


CLEAN4 = [[0.80, 0.80, 0.80, 0.80], [0.81, 0.79, 0.80, 0.80], [0.79, 0.81, 0.80, 0.81], [0.80, 0.80, 0.79, 0.80],
          [0.82, 0.80, 0.80, 0.79]]
VIEWS4 = ["v0", "v1", "v2", "v3"]


def cal4():
    return SC.calibrate([tab(s) for s in CLEAN4], VIEWS4)


# ============================================================================================ (a) §6.2
@test
def t01_calibration_known_answer():
    c = cal4()
    assert c["q_loo"] == [1.0, 0.75, 0.75, 0.75, 0.75], c["q_loo"]
    assert c["q_min"] == 0.75 and c["q_range"] == 0.25 and c["w"] == 0.25
    assert close(c["m_min"], 0.7975) and close(c["m_range"], 0.005) and close(c["c_poor"], 0.7925)
    assert close(c["m_bar"], 0.8005) and close(c["delta_poor"], -0.008)
    # w = 1/|V| when the LOO range is smaller
    same = [tab([0.8] * 4)] * 5
    c2 = SC.calibrate(same, VIEWS4)
    assert c2["q_range"] == 0.0 and c2["w"] == 0.25
    return {"q_loo": c["q_loo"], "c_poor": c["c_poor"]}


@test
def t02_run_verdicts_known_answer():
    c = cal4()
    clean = [tab(s) for s in CLEAN4]
    v = SC.run_verdict(tab([0.795] * 4), clean, VIEWS4, c)
    assert v["q_c"] == [1.0, 0.75, 0.75, 0.75, 0.75] and close(v["q"], 0.8) and v["class"] == "stable" and v["poor"] is False
    y = SC.run_verdict(tab([0.785] * 4), clean, VIEWS4, c, q_low=0.0)
    assert y["q"] == 0.0 and y["class"] == "degraded" and y["poor"] is True
    y2 = SC.run_verdict(tab([0.785] * 4), clean, VIEWS4, c)                    # no q_low -> poor not decidable
    assert y2["poor"] is None
    y3 = SC.run_verdict(tab([0.785] * 4), clean, VIEWS4, c, q_low=-1.0)         # q > q_low + w -> not poor
    assert y3["poor"] is False
    z = SC.run_verdict(tab([0.796, 0.796, 0.78, 0.80]), clean, VIEWS4, c, q_low=0.5)   # q = 0.65, m = 0.793 > c_poor
    assert close(z["q"], 0.65) and z["class"] == "degraded" and z["poor"] is False
    # non-finite: SSIM NaN fails the view and counts -1 in m; PSNR -> 0, LPIPS -> 1
    t = tab([float("nan"), 0.795, 0.795, 0.795], psnr=[float("inf"), 20, 20, 20], lpips=[float("nan"), 0.1, 0.1, 0.1])
    w = SC.run_verdict(t, clean, VIEWS4, c)
    assert close(w["m_ssim"], (-1 + 3 * 0.795) / 4) and close(w["psnr"], 15.0) and close(w["lpips"], (1 + 0.3) / 4)
    assert w["nonfinite"] == {"ssim": 1, "psnr": 1, "lpips": 1}
    assert w["q_c"][0] == 0.75
    lv = SC.clean_loo_verdict(clean[1], clean, 1, VIEWS4, c)        # = q_LOO(1) of the calibration
    assert lv["q"] == c["q_loo"][1] == 0.75 and lv["loo"] is True
    for bad in ((clean[1], clean[:4], 1), (clean[1], clean, 5), (tab([float("nan"), .8, .8, .8]), clean, 1)):
        try:
            SC.clean_loo_verdict(bad[0], bad[1], bad[2], VIEWS4, c)
            raise AssertionError("clean LOO accepted %r" % (bad[2],))
        except SC.ScoringError:
            pass
    try:                                                    # missing view = run check failure
        SC.run_verdict({k: v for k, v in tab([0.8] * 4).items() if k != "v3"}, clean, VIEWS4, c)
        raise AssertionError("missing view accepted")
    except SC.ScoringError:
        pass
    try:                                                    # non-finite clean metric -> calibration refuses
        SC.calibrate([tab([float("nan"), .8, .8, .8])] + clean[1:], VIEWS4)
        raise AssertionError("non-finite clean accepted")
    except SC.ScoringError:
        pass
    return {"q_stable": v["q"], "m_nan": w["m_ssim"]}


# ============================================================================================ §6.3 votes
@test
def t03_vote_table_every_cell():
    cells = 0
    exp = {0: {(0, 0): "missing"}, 1: {(1, 0): "mixed", (0, 1): "mixed"},
           2: {(2, 0): "stable", (0, 2): "degraded", (1, 1): "mixed"},
           3: {(3, 0): "stable", (0, 3): "degraded", (2, 1): "mixed", (1, 2): "mixed"},
           4: {(4, 0): "stable", (3, 1): "stable", (0, 4): "degraded", (1, 3): "degraded", (2, 2): "mixed"}}
    for n, d in exp.items():
        for (nS, nD), want in d.items():
            got = SC.vote(["stable"] * nS + ["degraded"] * nD)
            assert got["verdict"] == want and got["n"] == n, (n, nS, nD, got)
            cells += 1
    # poor column: n=2 both poor; n=3 all three; n=4 >= 3; n=1 never; n=0 never
    def poor(n, nP):
        return SC.vote(["degraded"] * n, [True] * nP + [False] * (n - nP))["poor"]
    assert poor(2, 2) and not poor(2, 1)
    assert poor(3, 3) and not poor(3, 2)
    assert poor(4, 3) and poor(4, 4) and not poor(4, 2)
    assert not poor(1, 1) and not SC.vote([], [])["poor"]
    assert SC.vote(["degraded", "degraded"], [True, None])["poor_decidable"] is False
    return {"cells": cells}


# ============================================================================================ §6.4
def L(level, verdict, poor=False, real=None, dec=True):
    return {"level": level, "realized": real if real is not None else [level * 1.01, level * 0.99], "verdict": verdict,
            "poor": poor, "poor_decidable": dec}


@test
def t04_onset_collapse_every_case():
    r = SC.onset_collapse([L(1, "missing"), L(2, "missing")])
    assert r["onset_case"] == "insufficient" and r["collapse_case"] == "insufficient"
    r = SC.onset_collapse([L(1, "stable"), L(2, "mixed"), L(4, "stable")], ceiling=4)
    assert r["onset_case"] == "not_observed" and "configured ceiling reached" in r["onset"] and r["strongest_evaluable"] == 4
    r = SC.onset_collapse([L(1, "stable"), L(2, "stable"), L(4, "missing")], ceiling=4)
    assert r["onset_case"] == "not_observed" and "stronger levels insufficient" in r["onset"] and r["strongest_evaluable"] == 2
    r = SC.onset_collapse([L(1, "mixed"), L(2, "degraded"), L(4, "degraded")])
    assert r["onset_case"] == "at_or_below_smallest" and r["l_D"] == 2 and r["mixed_in_interval"] == [1]
    r = SC.onset_collapse([L(1, "stable"), L(2, "mixed"), L(3, "missing"), L(4, "degraded"), L(8, "stable")])
    assert r["onset_case"] == "interval" and (r["l_S"], r["l_D"]) == (1, 4) and r["mixed_in_interval"] == [2]
    assert r["recovered_after_onset"] == [8] and r["missing_levels"] == [3]
    assert r["realized_D"] == [4 * 0.99, 4 * 1.01]
    # collapse: two adjacent reproducibly poor (missing levels skipped)
    r = SC.onset_collapse([L(1, "stable"), L(2, "degraded", True), L(4, "missing"), L(8, "degraded", True), L(16, "degraded")])
    assert r["collapse_case"] == "collapse" and r["l_P"] == 2 and r["recovered_after_collapse"] == [16]
    r = SC.onset_collapse([L(1, "stable"), L(2, "degraded"), L(4, "degraded", True)])
    assert r["collapse_case"] == "strongest_poor_only" and "input bound" in r["collapse"]
    r = SC.onset_collapse([L(1, "stable"), L(2, "degraded", True), L(4, "degraded")])
    assert r["collapse_case"] == "not_observed"
    r = SC.onset_collapse([L(1, "degraded", True), L(2, "degraded"), L(4, "degraded", True)])     # non-adjacent poor
    assert r["collapse_case"] == "not_observed" and "not adjacent" in r["collapse"]
    r = SC.onset_collapse([L(1, "stable"), L(2, "degraded", True), L(4, "missing")])             # missing above
    assert r["collapse_case"] == "strongest_evaluable_poor_missing_above"
    try:
        SC.run_means({}, [])
        raise AssertionError("|V| = 0 accepted")
    except SC.ScoringError:
        pass
    r = SC.onset_collapse([L(1, "stable"), L(2, "degraded", dec=False)])
    assert r["collapse_case"] == "pending"
    return {}


# ============================================================================================ (b) §6.6
@test
def t05_psnr_threshold_cases():
    mk = lambda lv, d: {"level": lv, "realized": [lv], "psnr": [25.0 - d]}         # clean mean 25 -> delta = d
    assert SC.psnr_threshold([{"level": 1, "realized": [], "psnr": []}], 25.0)["case"] == "insufficient"
    assert SC.psnr_threshold([mk(1, 1.5), mk(2, 3)], 25.0)["case"] == "first_exceeds"
    r = SC.psnr_threshold([mk(1, 0.2), mk(2, 0.9)], 25.0)
    assert r["case"] == "no_crossing" and r["l_tol"] == 2
    r = SC.psnr_threshold([mk(1, 0.5), mk(4, 1.5), mk(8, 0.1)], 25.0)              # prefix rule: l_tol = 1
    assert r["case"] == "interpolated" and r["l_tol"] == 1 and close(r["crossing"], 2.0, 1e-12)   # log midpoint of 1..4
    r = SC.psnr_threshold([mk(1, 0.5), {"level": 2, "realized": [], "psnr": []}, mk(4, 1.5)], 25.0)
    assert r["skipped_missing"] == [2.0] and close(r["crossing"], 2.0)
    r = SC.psnr_threshold([{"level": 1, "realized": [3.0], "psnr": [24.5]}, {"level": 2, "realized": [3.0], "psnr": [23]}], 25.0)
    assert r["case"] == "degenerate"
    r = SC.psnr_threshold([{"level": 1, "realized": [1.0], "psnr": [24.5]}, {"level": 2, "realized": [1.0, 3.0],
                                                                             "psnr": [24.0, float("nan")]}], 25.0)
    assert close(r["rows"][1]["delta_psnr"], 25 - 12.0)                            # non-finite PSNR counts 0 dB
    return {"crossing": 2.0}


# ============================================================================================ (c) §6.7
@test
def t06_depth_criterion():
    clean = [tab([.8] * 4, mae=[0.10 + 0.01 * c, 0.1, float("nan") if c == 2 else 0.1, 0.1],
                 cov=[0.9 - 0.01 * c, 0.9, 0.9, float("nan") if c == 4 else 0.9]) for c in range(5)]
    assert SC.depth_excluded_views(clean, VIEWS4) == ["v2", "v3"]
    x = tab([.8] * 4, mae=[0.12, 0.1, 0.0, 0.0], cov=[0.87, 0.9, 1, 1])
    qd, qs = SC.qd_run(x, clean, VIEWS4)
    # v0: MAE 0.12 <= max ref MAE (0.14 for c != 4, 0.13 for c = 4) and cov 0.87 >= min ref cov (0.86, 0.87 c=4) -> pass;
    # v1 equal to refs -> pass
    assert qs == [1.0] * 5 and qd == 1.0
    x2 = tab([.8] * 4, mae=[0.12, float("nan"), 0, 0], cov=[0.85, 0.9, 1, 1])
    qd2, _ = SC.qd_run(x2, clean, VIEWS4)
    assert qd2 == 0.0                                       # cov below every min, MAE NaN -> both views fail
    qm, _ = SC.qd_run(x2, clean, VIEWS4, mae_only=True)
    assert qm == 0.5                                        # MAE-only: v0 passes, v1 NaN fails
    allnan = [tab([.8] * 4, mae=[float("nan")] * 4) for _ in range(5)]
    assert math.isnan(SC.qd_run(x, allnan, VIEWS4)[0])
    c = SC.calibrate(clean, VIEWS4)
    assert c["depth_excluded_views"] == ["v2", "v3"] and isinstance(c["qd_min"], float)
    return {"qd": qd, "qd2": qd2, "qd_mae_only": qm}


# ============================================================================================ §4.7 #4 fixtures
def fix47():
    V10 = ["w%d" % i for i in range(10)]
    val = [tab([0.9] * 6 + [0.85] * 4, names=V10)] + [tab([0.9] * 10, names=V10) for _ in range(4)]
    test_ = [tab([0.85] * 6 + [0.9] * 4, names=V10)] + [tab([0.9] * 10, names=V10) for _ in range(4)]
    x_test = tab([0.9] * 5 + [0.8] * 5, names=V10)
    return V10, val, test_, x_test


@test
def t07_rb4_i_ii_known_answers():
    V10, val, test_, x = fix47()
    cv = SC.calibrate(val, V10)
    ct = SC.calibrate(test_, V10)
    assert cv["q_min"] == 0.6 and ct["q_min"] == 0.4
    right = SC.run_verdict(x, test_, V10, cv)                  # test refs per view, val global thresholds
    wrong = SC.run_verdict(x, test_, V10, ct)                  # the forbidden recompute-on-test variant
    assert close(right["q"], 0.5) and right["class"] == "degraded" and wrong["class"] == "stable"
    # (ii) known bad input: per-view SSIM = clean min - 0.05 on val and test -> degraded and poor
    for refs in (val, test_):
        mins = {v: min(t[v]["ssim"] for t in refs) - 0.05 for v in V10}
        bad = tab([mins[v] for v in V10], names=V10)
        b = SC.run_verdict(bad, refs, V10, cv, q_low=0.0)
        assert b["q"] == 0.0 and b["class"] == "degraded" and b["poor"] is True, b
    return {"q_test": right["q"], "q_min_val": cv["q_min"], "q_min_test_recomputed": ct["q_min"]}


# ============================================================================================ §7.2 densify
LV = [1.0, 2.0, 4.0, 8.0, 16.0, 32.0]


def real(lvs):
    return [[x * 0.98, x * 1.02] for x in lvs]


@test
def t08_densify_cases():
    S, D, M, X = "stable", "degraded", "mixed", "missing"
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], real(LV), 0.1)
    assert r["stop"] == "A1: onset bracketed; midpoint + third repeats" and r["mid"] == 2.83
    assert r["runs"] == [(2.83, 0), (2.83, 1), (2.83, 2), (2.0, 2), (4.0, 2)] and len(r["runs"]) == 5
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], real(LV), 1.0)         # gap 4*0.98-2*1.02=1.88 < 2 l0 = 2
    assert r["stop"] == "A2: onset bracketed; no midpoint (resolution)" and r["mid"] is None
    assert r["runs"] == [(2.0, 2), (4.0, 2)]
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], [[1], [2, 3.95], [3.9, 4], [8], [16], [32]], 0.001)
    assert r["stop"].startswith("A2") and "overlap" in r["mid_reason"]                 # realized ranges overlap
    r = SC.densify_kind("pose_rot", LV, [S, M, X, M, D, D], real(LV), 0.1)
    assert r["stop"] == "A3: onset bracketed with non-reproducible levels between; repeats added" and r["runs"] == [(1.0, 2), (16.0, 2), (2.0, 2), (2.0, 3), (8.0, 2), (8.0, 3)], r
    r = SC.densify_kind("pose_rot", LV, [D, D, D, D, D, D], real(LV), 0.1)
    assert r["stop"] == "B0: onset at or below the smallest tested level" and r["runs"] == [(1.0, 2)]
    r = SC.densify_kind("pose_rot", LV, [M, M, M, D, D, D], real(LV), 0.1)
    assert r["stop"] == "B1: onset at or below l[jD]; no reproducibly stable level below" and r["runs"] == [(8.0, 2), (1.0, 2), (1.0, 3), (2.0, 2), (2.0, 3)]
    r = SC.densify_kind("pose_rot", LV, [S, M, S, M, M, M], real(LV), 0.1)
    assert r["stop"] == "C1: onset not observed up to l[5] = configured ceiling; repeats added to mixed levels"
    assert r["runs"] == [(32.0, 2), (32.0, 3), (16.0, 2), (16.0, 3), (8.0, 2), (8.0, 3)], r
    r = SC.densify_kind("pose_rot", LV, [S, S, S, S, X, X], real(LV), 0.1)
    assert r["stop"] == ("C2: onset not observed up to l[3]; levels above l[3] missing (insufficient evidence); "
                         "no densify runs") and r["runs"] == []
    r = SC.densify_kind("pose_rot", LV, [X] * 6, real(LV), 0.1)
    assert r["stop"] == "D: insufficient evidence (no successful coarse runs); no densify runs" and r["runs"] == []
    # dedupe: (level, k) already ran, identical input hash
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], real(LV), 0.1, done={(2.0, 2)})
    assert (2.0, 2) not in r["runs"] and r["dropped"][0]["reason"].startswith("already")
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], real(LV), 0.1,
                        input_hash=lambda lv, k: "H" if lv == 2.83 else "h%s_%s" % (lv, k))
    assert [d["reason"] for d in r["dropped"]] == ["identical input", "identical input"] and len(r["runs"]) == 3
    # collision with an EXISTING run's hash (existing (2.0, 0) is not a candidate)
    r = SC.densify_kind("pose_rot", LV, [S, S, D, D, D, D], real(LV), 0.1, done={(2.0, 0)},
                        input_hash=lambda lv, k: "E" if (lv, k) in ((2.0, 0), (2.83, 1)) else "h%s_%s" % (lv, k))
    assert r["dropped"] == [{"level": 2.83, "k": 1, "reason": "identical input"}] and (2.83, 1) not in r["runs"]
    return {}


@test
def t09_midpoint_rules():
    assert SC.midpoint("stride", 8, 16, [8], [16], 2)[0] == 11            # sqrt(128) = 11.31 -> 11
    assert SC.midpoint("stride", 2, 4, [2], [4], 2)[0] == 3               # sqrt 8 = 2.83 -> 3
    assert SC.midpoint("stride", 32, 64, [32], [64], 2)[0] == 45          # 45.25 -> 45
    assert SC.midpoint("stride", 2, 3, [2], [3], 2)[0] is None            # no integer strictly between
    # tie rule (nearest integer, ties -> smaller): for integer a, b, sqrt(ab) is never exactly x.5 ((x+.5)^2 is not an
    # integer), so the tie branch is unreachable with stride levels; the key (|i - g|, i) is checked for the closest pair
    assert SC.midpoint("stride", 4, 9, [4], [9], 2)[0] == 6                # sqrt 36 = 6 exactly
    assert SC.midpoint("stride", 5, 7, [5], [7], 2)[0] == 6
    m, why = SC.midpoint("noise", 0.5, 1.51, [0.57], [1.55], 0.5)        # gap 0.98 < 1.0
    assert m is None and "resolution" in why
    m, why = SC.midpoint("noise", 4.59, 13.9, [4.6], [13.8], 0.5)
    assert m == SC.round3(math.sqrt(4.59 * 13.9)) == 7.99
    r = SC.densify_kind("stride", [2, 4, 8, 16, 32, 64], ["stable", "stable", "stable", "degraded", "degraded", "degraded"],
                        [[2], [4], [8], [16], [32], [64]], 2)
    assert r["mid"] == 11 and r["runs"][:3] == [(11, 0), (11, 1), (11, 2)]
    return {}


# ============================================================================================ §7.4
@test
def t10_joint_axes_and_interaction():
    S, D, M = "stable", "degraded", "mixed"
    assert SC.joint_axis(LV, [S, S, M, D, D, D]) == (2.0, 8.0, "last tolerated / first degraded")
    assert SC.joint_axis(LV, [M, M, D, D, D, D]) == (2.0, 4.0, "no tolerated level")
    assert SC.joint_axis(LV, [D] * 6) == (1.0, 2.0, "no tolerated level (jD = 0 -> l[0], l[1])")
    assert SC.joint_axis(LV, [S, S, S, M, S, S]) == (16.0, 32.0, "no degraded level")
    cells = {"c": {0: {"clean": (0, 0.80), "A": 0.78, "B": 0.77, "AB": 0.70},       # I = 0.10 - 0.05 = 0.05
                   1: {"clean": (1, 0.81), "A": 0.79, "B": 0.78, "AB": 0.71}},
             "neg": {0: {"clean": (0, 0.80), "A": 0.70, "B": 0.70, "AB": 0.72},     # I = 0.08 - 0.2 = -0.12
                     1: {"clean": (1, 0.80), "A": 0.70, "B": 0.70, "AB": 0.72}},
             "mixed_sign": {0: {"clean": (0, 0.80), "A": 0.78, "B": 0.77, "AB": 0.70},
                            1: {"clean": (1, 0.80), "A": 0.70, "B": 0.70, "AB": 0.72}},
             "small": {0: {"clean": (0, 0.80), "A": 0.78, "B": 0.77, "AB": 0.749},
                       1: {"clean": (1, 0.80), "A": 0.78, "B": 0.77, "AB": 0.749}},
             "incomplete": {0: {"clean": (0, 0.80), "A": None, "B": 0.77, "AB": 0.70},
                            1: {"clean": (1, 0.80), "A": 0.78, "B": 0.77, "AB": 0.70}}}
    r = SC.interaction(cells, m_range=0.01)
    assert r["c"]["interaction"] and r["c"]["sign"] == "+" and close(r["c"]["I"][0], 0.05, 1e-12)
    assert r["neg"]["interaction"] and r["neg"]["sign"] == "-" and close(r["neg"]["I"][1], -0.12, 1e-12)
    assert not r["mixed_sign"]["interaction"] and not r["small"]["interaction"]      # |I| = 0.001 < m_range
    assert not r["incomplete"]["interaction"] and r["incomplete"]["complete"] == {0: False, 1: True}
    try:                                                    # (iii) clean run seed != k -> rejected
        SC.interaction({"x": {0: {"clean": (1, 0.8), "A": 0.7, "B": 0.7, "AB": 0.6}}}, 0.01)
        raise AssertionError("seed mismatch accepted")
    except SC.ScoringError:
        pass
    return {}


# ============================================================================================ §3.3 metrics
@test
def t11_depth_metrics_known_answers():
    g = np.full((4, 5), 2.0)
    acc = np.ones_like(g)
    m = E.depth_metrics(1.1 * g, g, acc)
    assert close(m["absrel"], 0.1, 1e-12) and m["cov"] == 1.0 and close(m["ratio_median"], 1.1, 1e-12)
    m = E.depth_metrics(g + 0.5, g, acc)
    assert close(m["mae"], 0.5) and close(m["rmse"], 0.5) and close(m["absrel"], 0.25)
    g2 = g.copy()
    g2[0, 0], g2[0, 1], g2[0, 2] = 0.0, np.nan, np.inf             # 0 and NaN are not reference pixels; inf is not finite
    a2 = acc.copy()
    a2[1, 0], a2[1, 1] = 0.49, 0.5                                  # 0.49 unsupported, 0.5 supported
    p2 = g2 + 0.5
    m = E.depth_metrics(p2, g2, a2)
    assert m["n_ref"] == 17 and m["n_sup"] == 16 and close(m["cov"], 16 / 17) and close(m["mae"], 0.5)
    p3 = g + 0.5
    p3[2, 2] = np.nan                                               # non-finite prediction -> not supported
    assert E.depth_metrics(p3, g, acc)["n_sup"] == 19
    m = E.depth_metrics(g, g, np.zeros_like(g))                    # nothing supported -> NaN, coverage 0
    assert math.isnan(m["mae"]) and math.isnan(m["rmse"]) and math.isnan(m["absrel"]) and m["cov"] == 0.0
    m = E.depth_metrics(g, np.zeros_like(g), acc)                  # no reference pixel -> coverage undefined
    assert math.isnan(m["cov"])
    assert close(E.gt_depth_m(np.array([[5000, 0]], np.uint16))[0, 0], 1.0)
    return {}


@test
def t12_psnr_ssim_splatfacto_classes():
    import torch
    from pytorch_msssim import SSIM
    from torchmetrics.image import PeakSignalNoiseRatio
    psnr = PeakSignalNoiseRatio(data_range=1.0)                    # splatfacto.py:292-296
    ssim = SSIM(data_range=1.0, size_average=True, channel=3)
    g = torch.Generator().manual_seed(0)
    a = torch.rand((1, 3, 64, 80), generator=g)
    assert math.isinf(float(psnr(a, a))) and close(float(ssim(a, a)), 1.0, 1e-6)
    b = (a * 0.5 + 0.25)
    c = b + 0.1
    assert close(float(psnr(c, b)), 20.0, 1e-4)                    # MSE = 0.01 -> 20 dB
    assert float(ssim(b, c)) < 1.0
    return {"psnr_offset_0p1": float(psnr(c, b))}


@test
def t13_rgb_shift_phase_correlation():
    rng = np.random.default_rng(1)
    img = (rng.random((96, 128, 3)) * 255).astype(np.uint8)
    import cv2
    img = cv2.GaussianBlur(img, (0, 0), 2)
    sh = np.roll(img, (3, -4), axis=(0, 1))
    s, dxy = E.rgb_shift_px(sh.astype(np.float64) / 255.0, img)
    assert abs(s - 5.0) < 0.2, (s, dxy)
    s0, _ = E.rgb_shift_px(img.astype(np.float64) / 255.0, img)
    assert s0 < 1e-6
    cc = E.clean_check({"rgb_shift_median_px": 1.0, "depth_ratio_median_pooled": 1.06, "psnr_mean": 20.0, "cov_mean": 0.7,
                        "nonfinite": {"ssim": 0, "psnr": 0, "lpips": 0}})
    assert not cc["ok"] and cc["items"]["depth_ratio_median_in_range"] is False and cc["items"]["mean_psnr_ge_15"]
    return {"shift": s}


# ============================================================================================ §5 alignment / export
def rand_pose(rng, scale=1.0):
    return V.make_pose(V.exp_so3(rng.normal(size=3)), rng.normal(size=3) * scale)


@test
def t14_alignment_applied_to_heldout():
    rng = np.random.default_rng(5)
    Q = np.stack([rand_pose(rng, 2) for _ in range(50)])
    B = rand_pose(rng, 3)                                          # map frame = B . world
    P = np.einsum("ij,njk->nik", B, Q)
    A, info = V.align_se3(P, Q)
    assert info["branch"] == "umeyama_centres" and np.abs(A - np.linalg.inv(B)).max() < 1e-9
    G = np.stack([rand_pose(rng, 2) for _ in range(7)])            # held-out clean poses
    Gm = E.aligned_heldout(G, A)
    assert np.abs(Gm - np.einsum("ij,njk->nik", B, G)).max() < 1e-9
    d0 = np.linalg.norm(G[:, None, :3, 3] - G[None, :, :3, 3], axis=2)
    d1 = np.linalg.norm(Gm[:, None, :3, 3] - Gm[None, :, :3, 3], axis=2)
    assert np.abs(d0 - d1).max() < 1e-9                            # scale preserved (rigid)
    R0 = A[:3, :3]
    assert abs(np.linalg.det(R0) - 1) < 1e-12 and np.abs(R0.T @ R0 - np.eye(3)).max() < 1e-12
    I, inf2 = V.align_se3(Q, Q.copy())
    assert inf2["branch"] == "identity" and np.array_equal(I, np.eye(4))
    return {"err": float(np.abs(A - np.linalg.inv(B)).max())}


@test
def t15_metric_scene_roundtrip_and_transforms():
    out = {}
    for sc in R.SCENE_SHORT:
        S = V.load_scene(sc)
        N = V.load_norm(sc, S)
        T, s = N["T_f32"], N["scale"]
        tf = V.read_json(os.path.join(V.scene_dir(sc), "conditions", "%s_clean" % sc, "transforms.json"))
        ent = {f["file_path"]: f for f in tf["frames"]}
        for split in ("val", "test"):
            fr = S["by_split"][split]
            G = np.array([f["c2w_cv"] for f in fr])
            want = np.array([ent["../../frames/" + f["rgb"]]["transform_matrix"] for f in fr], np.float32)[:, :3, :4]
            want[:, :, 3] *= np.float32(s)
            d = np.abs(E.metric_to_scene(G, T, s) - want.astype(np.float64)).max()
            d64 = np.abs(E.metric_to_scene64(G, T, s) - want.astype(np.float64)).max()
            assert d <= E.CAMERA_TOL_SCENE and d64 <= E.CAMERA_TOL_SCENE, (sc, split, d, d64)
            back = E.scene_to_metric(E.metric_to_scene64(G, T, s), T, s)
            rt = np.abs(back - G)[:, :3, :].max()
            assert rt <= E.ROUNDTRIP_TOL_M, rt
            back32 = E.scene_to_metric(want.astype(np.float64), T, s)        # from the stored float32 scene poses
            rt32 = np.abs(back32[:, :3, 3] - G[:, :3, 3]).max()
            assert rt32 <= E.ROUNDTRIP_TOL_M * 5, rt32
            out["%s_%s" % (sc, split)] = [float(d), float(rt), float(rt32)]
    return out


@test
def t16_export_join_by_name_and_so3xr3():
    rng = np.random.default_rng(3)
    frames = [{"rgb": "rgb/%d.png" % i} for i in range(6)]
    S = np.stack([rand_pose(rng)[:3] for _ in range(6)])
    exported = [("/x/y/cond/../../frames/rgb/%d.png" % i, S[i]) for i in range(6)]
    random.Random(0).shuffle(exported)
    J = E.match_by_name(exported, frames)
    assert np.array_equal(J, S)                                    # order from the clean list, not the export order
    try:
        E.match_by_name(exported[:-1], frames)
        raise AssertionError("missing name accepted")
    except ValueError:
        pass
    assert np.array_equal(E.so3xr3_apply(S, np.zeros((6, 6))), S)
    pa = np.zeros((6, 6))
    pa[:, 0:3] = [0.1, -0.2, 0.3]
    pa[:, 3:6] = [0.0, 0.0, math.pi / 2]
    out = E.so3xr3_apply(S, pa)
    Rz = V.exp_so3([0, 0, math.pi / 2])
    assert np.abs(out[:, :, 3] - (S[:, :, 3] + [0.1, -0.2, 0.3])).max() < 1e-15
    assert np.abs(out[:, :, :3] - np.einsum("ij,njk->nik", Rz, S[:, :, :3])).max() < 1e-12
    return {}


@test
def t17_ate_rpe_known_answers():
    n, d = 10, 0.02
    Q = np.stack([V.make_pose(np.eye(3), [j, 0, 0]) for j in range(n)])
    t = [0.0 if j % 2 == 0 else d for j in range(n)]
    P = np.stack([Q[j] @ V.make_pose(np.eye(3), [t[j], 0, 0]) for j in range(n)])
    r = V.ate_rpe(P, Q)
    assert r["align_branch"] == "rotations" and close(r["ate_trans_cm"], d / 2 * 100, 1e-9)
    assert close(r["rpe_trans_cm"], d * 100, 1e-9) and r["ate_rot_deg"] < 1e-9 and r["rpe_rot_deg"] < 1e-9
    rng = np.random.default_rng(9)
    B = rand_pose(rng, 2)
    r2 = V.ate_rpe(np.einsum("ij,njk->nik", B, P), Q)              # global rigid transform: same ATE/RPE
    assert close(r2["ate_trans_cm"], r["ate_trans_cm"], 1e-9) and close(r2["rpe_trans_cm"], r["rpe_trans_cm"], 1e-9)
    th = math.radians(4.0)                                         # rotational known answer: half the frames rotated
    Pr = np.stack([Q[j] @ V.make_pose(V.exp_so3([0, 0, th if j % 2 else 0.0]), [0, 0, 0]) for j in range(n)])
    rr = V.ate_rpe(Pr, Q)
    assert rr["align_branch"] == "rotations" and close(rr["ate_rot_deg"], 2.0, 1e-9) and close(rr["rpe_rot_deg"], 4.0, 1e-9)
    r0 = V.ate_rpe(Q, Q.copy())
    assert r0["ate_trans_cm"] == 0.0 and r0["rpe_trans_cm"] == 0.0 and r0["align_branch"] == "identity"
    return {"ate_cm": r["ate_trans_cm"], "rpe_cm": r["rpe_trans_cm"]}


# ============================================================================================ runs / argv / config
@test
def t18_run_ids_roundtrip():
    ids = []
    for sc in R.SCENE_SHORT:
        Lv = V.load_levels(sc)
        for kind in V.KINDS:
            for lv in Lv["kinds"][kind]["levels"]:
                for arm in R.ARMS:
                    rid = R.make_run_id(sc, [(kind, lv)], 1, arm)
                    sp = R.parse_run_id(rid)
                    assert sp["comps"] == [(kind, int(lv) if kind == "stride" else float(lv))] and sp["k"] == 1 and sp["arm"] == arm
                    ids.append(rid)
        for role in R.ROLES:
            rid = R.make_run_id(sc, [], 3, "fixed", role)
            assert R.parse_run_id(rid)["role"] == role and R.parse_run_id(rid)["is_clean"]
    j = R.make_run_id("fr1", [("blur", 0.00438), ("pose_rot", 0.439)], 0, "fixed")
    assert j == "fr1_blur_0p00438s__pose_rot_0p439deg_k0_fixed" and R.parse_run_id(j)["kinds"] == ["blur", "pose_rot"]
    assert R.make_run_id("fr3", [("blur", 0.00486)], 1, "fixed") == "fr3_blur_0p00486s_k1_fixed"
    assert R.make_spec("fr3", [("blur", 0.00486)], 1, "fixed")["cond_name"] == "fr3_blur_0p00486s"
    assert R.make_run_id("fr3", [("pose_rot", 0.241)], 0, "so3") == "fr3_pose_rot_0p241deg_k0_so3"
    assert R.make_run_id("fr1", [], 2, "fixed") == "fr1_clean_k2_fixed"
    for bad in ("fr3_clean_k0", "fr2_clean_k0_fixed", "fr3_pose_rot_1deg_k0_fixed__nope", "fr3_clean_k0_fixed;rm"):
        try:
            R.parse_run_id(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    return {"n_ids": len(ids), "joint": j}


@test
def t19_argv_whitelist_and_seeds():
    spec = R.parse_run_id("fr3_pose_rot_0p241deg_k1_so3")
    s = 0.37338231640317704
    argv = R.train_argv(spec, 1, s)
    assert R.argv_violations(argv, spec, 1, s) == []
    assert argv[argv.index("--machine.seed") + 1] == "1"
    assert argv[argv.index("--pipeline.datamanager.train-cameras-sampling-seed") + 1] == "1"
    assert argv[argv.index("--pipeline.model.camera-optimizer.mode") + 1] == "SO3xR3"
    assert argv[argv.index("nerfstudio-data") + 1:] == ["--data", spec["cond_rel"], "--orientation-method", "none",
                                                         "--center-method", "none", "--auto-scale-poses", "False",
                                                         "--scale-factor", repr(s)]
    extra = argv[:argv.index("nerfstudio-data")] + ["--pipeline.model.cull-alpha-thresh", "0.1"] + argv[argv.index("nerfstudio-data"):]
    assert any("cull-alpha-thresh" in x for x in R.argv_violations(extra, spec, 1, s))
    seed = list(argv)
    seed[seed.index("--machine.seed") + 1] = "0"
    v = R.argv_violations(seed, spec, 1, s)
    assert any("seed" in x for x in v)
    smoke = R.parse_run_id("fr1_clean_k0_fixed__smoke_tool")
    sa = R.train_argv(smoke, 1, 0.77)
    assert "--max-num-iterations" in sa and R.argv_violations(sa, smoke, 1, 0.77) == []
    main = R.parse_run_id("fr1_clean_k0_fixed")
    assert R.argv_violations(R.train_argv(smoke, 1, 0.77), main, 1, 0.77)            # 2000 steps only for smoke runs
    fixed = R.train_argv(R.parse_run_id("fr3_clean_k0_fixed"), 1, s)
    assert fixed[fixed.index("--pipeline.model.camera-optimizer.mode") + 1] == "off"
    dp = list(argv) + ["--depth-unit-scale-factor", "0.0002"]
    assert R.argv_violations(dp, spec, 1, s)
    return {"n_argv": len(argv)}


def cfg_text(spec, att, scale, seed=None, mode=None, cull=None):
    t = open(os.path.join(FIX, "pilot_E0_config.yml")).read()
    t = t.replace("experiment_name: E0\n", "experiment_name: %s\n" % spec["run_id"])
    t = t.replace("\n  seed: 42\n", "\n  seed: %d\n" % (spec["k"] if seed is None else seed))
    t = t.replace("train_cameras_sampling_seed: 42", "train_cameras_sampling_seed: %d" % spec["k"])
    t = t.replace("      mode: 'off'", "      mode: %s" % (repr(R.ARMS[spec["arm"]]) if mode is None else mode))
    t = t.replace("max_num_iterations: 30000", "max_num_iterations: %d" % spec["max_iters"])
    t = t.replace("      scale_factor: 0.3719864320820986", "      scale_factor: %r" % scale)
    comps = spec["cond_rel"].split("/")
    t = t.replace("      data: !!python/object/apply:pathlib.PosixPath\n      - data\n      - conditions\n      - E0\n",
                  "      data: !!python/object/apply:pathlib.PosixPath\n" + "".join("      - %s\n" % c for c in comps))
    oc = R.ns_output_rel(spec, att).split("/")
    t = t.replace("output_dir: !!python/object/apply:pathlib.PosixPath\n- outputs\n",
                  "output_dir: !!python/object/apply:pathlib.PosixPath\n" + "".join("- %s\n" % c for c in oc))
    if cull is not None:
        assert "    cull_alpha_thresh: 0.1\n" in t
        t = t.replace("    cull_alpha_thresh: 0.1\n", "    cull_alpha_thresh: %r\n" % cull)
    return t


@test
def t20_config_yaml_checks():
    s = 0.37338231640317704
    spec = R.parse_run_id("fr3_pose_rot_0p241deg_k1_so3")
    c = R.load_config_yaml(cfg_text(spec, 1, s))
    bad, _ = R.config_violations(c, spec, 1, s)
    assert bad == [], bad
    f = R.flatten(c)
    assert f["pipeline.datamanager.dataparser.data"] == repr(spec["cond_rel"])
    bad, _ = R.config_violations(R.load_config_yaml(cfg_text(spec, 1, s, seed=42)), spec, 1, s)
    assert any("machine.seed" in b for b in bad)
    bad, _ = R.config_violations(R.load_config_yaml(cfg_text(spec, 1, s, mode="'off'")), spec, 1, s)
    assert any("camera_optimizer.mode" in b for b in bad)
    ref_spec = R.parse_run_id("fr1_clean_k0_fixed__timing_va")
    ref = R.load_config_yaml(cfg_text(ref_spec, 1, 0.7716238155816608))
    bad, diff = R.config_violations(c, spec, 1, s, ref)
    assert bad == [] and "pipeline.model.camera_optimizer.mode" in diff and "machine.seed" in diff
    c2 = R.load_config_yaml(cfg_text(spec, 1, s, cull=0.2))
    bad, diff = R.config_violations(c2, spec, 1, s, ref)
    assert any("cull_alpha_thresh" in b for b in bad)
    fx = R.parse_run_id("fr3_pose_rot_0p241deg_k1_fixed")
    pb, pd = R.pair_config_violations(c, R.load_config_yaml(cfg_text(fx, 1, s)))
    assert pb == [] and set(pd) == {"experiment_name", "output_dir", "pipeline.model.camera_optimizer.mode"}
    fx0 = R.parse_run_id("fr3_pose_rot_0p241deg_k0_fixed")
    pb, _ = R.pair_config_violations(c, R.load_config_yaml(cfg_text(fx0, 1, s)))
    assert pb                                                       # different seeds -> not a pair
    return {"n_keys": len(f)}


@test
def t21_slots_and_sampler():
    assert R.slot_violations("va_gpu6", "va") == [] and R.slot_violations("tool_gpu0", "tool") == []
    assert R.slot_violations("va_gpu6", "tool") and R.slot_violations("va_gpu0", "va")
    assert all(R.SLOTS[s]["phys"] in (6, 7) for s in R.SLOTS if R.SLOTS[s]["host"] == "va")
    for slot in R.SLOTS:
        assert R.sampler_violations(R.vram_sampler_argv(slot), slot) == []
    bad = R.vram_sampler_argv("va_gpu6")
    bad[bad.index("-i") + 1] = "0"
    assert R.sampler_violations(bad, "va_gpu6")
    noidx = ["nvidia-smi", "-i", "7", "--query-gpu=timestamp,memory.used", "--format=csv"]
    assert R.sampler_violations(noidx, "va_gpu7")
    assert R.host_key("/home/ryan/ws/vamr/wp2v2") == "tool" and R.host_key("/mnt/public/users/va/vamr/wp2v2") == "va"
    assert R.jit_dir("va_gpu7").endswith(".torch_extensions/va_gpu7")
    return {}


# ============================================================================================ queue
@test
def t22_queue_assignment_s06_dry_run():
    q = Q.build_queue("s06")
    a = q["assignment"]
    assert q["n_runs"] == 30 and sum(len(v) for v in a.values()) == 30
    assert sorted(a["tool_gpu0"]) == sorted(R.make_run_id(sc, [], k, "fixed", "xhost") for sc in R.SCENE_SHORT
                                            for k in range(5))
    va = a["va_gpu6"] + a["va_gpu7"]
    assert all(R.parse_run_id(r)["role"] == "main" for r in va) and len(va) == 20 and len(a["va_gpu6"]) == 10
    q2 = Q.build_queue("s06")
    assert q2["assignment"] == a                                    # deterministic
    out = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "dry-run", "--step", "s06"], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
    assert out.returncode == 0 and "DRY RUN" in out.stdout and "physical GPU 6" in out.stdout
    return {"va_gpu6": len(a["va_gpu6"]), "va_gpu7": len(a["va_gpu7"]), "tool": len(a["tool_gpu0"])}


@test
def t23_queue_constraints_s07_s09():
    xp = {"fr1": True, "fr3": False}
    dt = {"va": {"fixed": 360, "so3": 400}, "tool": {"fixed": 600, "so3": 600}}
    r7 = Q.runlist("s07")
    plan, load = Q.assign(r7, xp, dt)
    assert len(r7) == 192
    for slot, lst in plan.items():
        for rid in lst:
            sp = R.parse_run_id(rid)
            if slot == "tool_gpu0":
                assert sp["scene"] == "fr1" and not Q.is_pair_partner(sp), rid      # fr3 failed cross-host; partners on va
    assert any(R.parse_run_id(r)["kinds"][0] in V.IMAGE_KINDS for r in plan["tool_gpu0"])
    r9 = Q.runlist("s09")
    p9, _ = Q.assign(r9, xp, dt)
    assert len(r9) == 96 and not p9["tool_gpu0"]
    p7b, _ = Q.assign(list(reversed(r7)), xp, dt)
    assert p7b == plan                                              # order of the input list does not matter
    sm = Q.runlist("s05_smoke")
    ps, _ = Q.assign(sm, xp, dt)
    assert sorted(ps["tool_gpu0"]) == sorted(r for r in sm if r.endswith("smoke_tool"))
    return {"tool_s07": len(plan["tool_gpu0"]), "va6_s07": len(plan["va_gpu6"]), "va7_s07": len(plan["va_gpu7"])}


@test
def t24_queue_locks_and_disk_gates():
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, ".slot_va_gpu6.lock")
        a, b = Q.FileLock(p), Q.FileLock(p)
        assert a.acquire() and not b.acquire()
        r = subprocess.run(["flock", "-n", p, "true"])             # the bash wrapper's flock sees the same lock
        assert r.returncode != 0
        a.release()
        assert b.acquire()
        b.release()
        assert subprocess.run(["flock", "-n", p, "true"]).returncode == 0
    # the REAL queue runner refuses while its host lock is held (lock taken before reading any queue file)
    host = R.host_key()
    hl = Q.FileLock(Q.host_lock_path(host))
    assert hl.acquire()
    try:
        r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "run", "--step", "s05_smoke"],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                           stdin=subprocess.DEVNULL)
        assert r.returncode != 0 and "another queue runner holds" in r.stdout, r.stdout
    finally:
        hl.release()
    # the REAL make stage waits on the per-condition lock (tool path: returns the determinism refusal once it gets the lock)
    spec = R.make_spec("fr1", [("noise", 0.5)], 9, "fixed")            # a condition that does not exist
    cl = Q.FileLock(Q.cond_lock_path(spec))
    assert cl.acquire()
    res = {}
    real_det = Q.determinism_identical                  # S05-1b: independent of the real s05 verdict (with IDENTICAL the
    Q.determinism_identical = lambda ws=None: False     # make stage would build this unplanned condition in data/)
    try:
        th = threading.Thread(target=lambda: res.update(r=Q.make_condition(spec, "tool", os.devnull)))
        th.start()
        time.sleep(1.5)
        blocked = th.is_alive()
        cl.release()
        th.join(30)
    finally:
        Q.determinism_identical = real_det
    assert blocked and res["r"][0] is False and "determinism" in res["r"][1], (blocked, res)
    ok, need = Q.start_gate("tool", 10, 2.0, 60.0)
    assert need == 60.0 and ok
    ok, need = Q.start_gate("tool", 10, 2.0, 59.9)
    assert not ok
    ok, need = Q.start_gate("va", 10, 2.0, 149.0)
    assert need == 150.0 and not ok
    assert Q.run_gate(30.0) and not Q.run_gate(29.9)
    return {}


def fake_ws():
    td = tempfile.mkdtemp(prefix="v2b_")
    os.makedirs(os.path.join(td, "outputs"))
    return td


def write_status(ws, rid, att, ok, cat=None, host="va"):
    sp = R.parse_run_id(rid)
    d = R.run_dir(sp, att, ws)
    os.makedirs(d, exist_ok=True)
    V.write_json(os.path.join(d, "status.json"), {"ok": ok, "failure_category": cat})
    V.write_json(os.path.join(d, "run_meta.json"), {"input_hash": "h_" + rid, "host_key": host})


@test
def t25_queue_retry_rule():
    ws = fake_ws()
    try:
        calls = []
        script = {"fr1_noise_0p5dn_k0_fixed": ["other", "ok"], "fr1_noise_1p51dn_k0_fixed": ["nan", "nan"],
                  "fr1_exposure_0p0132ev_k0_fixed": ["OOM"], "fr1_exposure_0p0412ev_k0_fixed": ["check"],
                  "fr1_exposure_0p129ev_k0_fixed": ["ok"]}

        def run(spec, slot, att):
            seq = script[spec["run_id"]]
            if spec["run_id"] == "fr1_noise_1p51dn_k0_fixed" and att == 3:
                seq = ["nan", "nan", "ok"]
            res = seq[min(att - 1, len(seq) - 1)]
            calls.append((spec["run_id"], slot, att))
            write_status(ws, spec["run_id"], att, res == "ok", None if res == "ok" else res, R.SLOTS[slot]["host"])
            return {"ok": res == "ok", "failure_category": None if res == "ok" else res}

        hooks = {"make": lambda s: (True, ""), "input_hash": lambda s: "h_" + s["run_id"],
                 "known_hashes": lambda s: {}, "free": lambda: 500.0, "run": run, "partner_ok": lambda s: True}
        r1 = Q.process_run("fr1_noise_0p5dn_k0_fixed", "va_gpu6", "va", hooks, ws)
        assert r1[0] == "ok" and calls[-1][2] == 2                  # retried once, same slot, attempt 2
        r2 = Q.process_run("fr1_noise_1p51dn_k0_fixed", "va_gpu6", "va", hooks, ws)
        assert r2 == ("failed", ["nan", "nan"])                    # second failure -> failures.csv, repeat missing
        rows = open(os.path.join(ws, "outputs", "failures_va.csv")).read()
        assert "fr1_noise_1p51dn_k0_fixed" in rows and '"nan"' in rows
        r3 = Q.process_run("fr1_exposure_0p0132ev_k0_fixed", "tool_gpu0", "tool", hooks, ws)
        assert r3[0] == "retry_va" and r3[1]["attempt"] == 2         # OOM on tool -> retry on va
        r4 = Q.process_run("fr1_exposure_0p0412ev_k0_fixed", "va_gpu7", "va", hooks, ws)
        assert r4[0] == "stop"                                      # check failure stops the host queue
        n4 = len(calls)
        r4b = Q.process_run("fr1_exposure_0p0412ev_k0_fixed", "va_gpu7", "va", hooks, ws)   # after a restart:
        assert r4b[0] == "stop" and len(calls) == n4                # the check failure is remembered, no retry
        os.remove(os.path.join(ws, "outputs", "failures_va.csv"))   # crash between status and append -> row repaired
        assert Q.process_run("fr1_noise_1p51dn_k0_fixed", "va_gpu6", "va", hooks, ws)[0] == "skip"
        assert "fr1_noise_1p51dn_k0_fixed" in Q.failed_runs(ws)
        script["fr1_clean_k0_fixed__xhost"] = ["OOM", "ok"]          # tool OOM of a non-study run: retried on tool
        r4c = Q.process_run("fr1_clean_k0_fixed__xhost", "tool_gpu0", "tool", hooks, ws)
        assert r4c[0] == "ok" and calls[-1] == ("fr1_clean_k0_fixed__xhost", "tool_gpu0", 2)
        n4 = len(calls)                                                  # earlier tool OOM (driver crashed before
        r4d = Q.process_run("fr1_exposure_0p0132ev_k0_fixed", "tool_gpu0", "tool", hooks, ws)   # reporting): no new
        assert r4d[0] == "retry_va" and len(calls) == n4                 # tool attempt, straight to va
        n_before = len(calls)
        r5 = Q.process_run("fr1_noise_0p5dn_k0_fixed", "va_gpu6", "va", hooks, ws)
        assert r5[0] == "skip" and len(calls) == n_before           # already successful
        hooks2 = dict(hooks, known_hashes=lambda s: {"h_" + s["run_id"]: "other_run"})
        assert Q.process_run("fr1_exposure_0p129ev_k0_fixed", "va_gpu6", "va", hooks2, ws)[0] == "skip"   # identical input
        hooks3 = dict(hooks, free=lambda: 10.0)
        assert Q.process_run("fr1_exposure_0p129ev_k0_fixed", "va_gpu6", "va", hooks3, ws)[0] == "stop"   # disk gate
        hooks4 = dict(hooks, partner_ok=lambda s: False)
        assert Q.process_run("fr1_pose_rot_0p439deg_k0_so3", "va_gpu6", "va", hooks4, ws)[1].startswith("fixed partner")
        # OOM on va (a pair member): retried on the same va slot, never sent to tool
        script["fr1_pose_rot_0p439deg_k1_so3"] = ["OOM", "ok"]
        r6 = Q.process_run("fr1_pose_rot_0p439deg_k1_so3", "va_gpu7", "va", hooks, ws)
        assert r6[0] == "ok" and calls[-1] == ("fr1_pose_rot_0p439deg_k1_so3", "va_gpu7", 2)
        # lifetime limit: a third attempt is refused, unless the orchestrator excluded attempts (pair re-run, plan §8.5)
        assert Q.process_run("fr1_noise_1p51dn_k0_fixed", "va_gpu6", "va", hooks, ws)[0] == "skip"
        V.write_json(os.path.join(ws, "outputs", "excluded_attempts.json"),
                     [{"run_id": "fr1_noise_1p51dn_k0_fixed", "attempt": 1}, {"run_id": "fr1_noise_1p51dn_k0_fixed", "attempt": 2}])
        script["fr1_noise_1p51dn_k0_fixed"] = ["nan", "nan", "ok"]
        r7 = Q.process_run("fr1_noise_1p51dn_k0_fixed", "va_gpu6", "va", hooks, ws)
        assert r7 == ("ok", "attempt 3"), r7
        # genuine fixed/so3 pair re-run (plan §8.5): both members excluded together, same condition, va-only, rerun
        lv = V.load_levels("fr1")["kinds"]["pose_trans"]["levels"][2]
        fx, so3 = R.make_run_id("fr1", [("pose_trans", lv)], 0, "fixed"), R.make_run_id("fr1", [("pose_trans", lv)], 0, "so3")
        write_status(ws, fx, 1, True)
        write_status(ws, so3, 1, True)
        pr = Q.pair_rerun(so3, ws, reason="test")
        assert pr == [fx, so3] and RS.final_attempt(R.parse_run_id(fx), ws) is None
        assert RS.final_attempt(R.parse_run_id(so3), ws) is None
        assert R.parse_run_id(fx)["cond_rel"] == R.parse_run_id(so3)["cond_rel"]
        pq, _ = Q.assign(pr, {"fr1": True, "fr3": True}, {"va": {"fixed": 1, "so3": 1}, "tool": {"fixed": 1, "so3": 1}})
        assert not pq["tool_gpu0"] and sorted(pq["va_gpu6"] + pq["va_gpu7"]) == sorted(pr)
        script[fx], script[so3] = ["ok"], ["ok"]
        hashes = {}
        hooks_p = dict(hooks, input_hash=lambda sp: hashes.setdefault(sp["run_id"], "H:" + sp["cond_rel"]))
        assert Q.process_run(fx, "va_gpu6", "va", hooks_p, ws) == ("ok", "attempt 2")
        assert Q.process_run(so3, "va_gpu7", "va", hooks_p, ws) == ("ok", "attempt 2")
        assert hashes[fx] == hashes[so3]                            # same condition id passed to the hook
        # real input hashes of a real condition (the production pre-check function): files and seeds identical, only
        # the arm differs; another condition or other seeds are detected
        cfr1 = os.path.join(V.scene_dir("fr1"), "conditions", "fr1_clean")
        cfr3 = os.path.join(V.scene_dir("fr3"), "conditions", "fr3_clean")
        hf, rf = V.input_hash(cfr1, "fixed", 0, 0)
        hs, rs_ = V.input_hash(cfr1, "so3", 0, 0)
        assert hf != hs and rf["files"] == rs_["files"] and rf["seeds"] == rs_["seeds"] and len(rf["files"]) > 100
        assert R.pair_input_violations(rf, rs_, "va", "va") == []
        assert R.pair_input_violations(rf, V.input_hash(cfr3, "so3", 0, 0)[1], "va", "va") == \
            ["input files differ between the pair members"]
        assert R.pair_input_violations(rf, V.input_hash(cfr1, "so3", 1, 1)[1]) == ["seeds differ between the pair members"]
        assert R.pair_input_violations(rf, rs_, "va", "tool")
        try:
            Q.pair_rerun(fx, ws, reason="x")
            raise AssertionError("pair_rerun accepted a fixed run id")
        except ValueError:
            pass
        hooks5 = dict(hooks, make=lambda s: (False, "build failed"))
        assert Q.process_run("fr1_exposure_0p129ev_k0_fixed", "va_gpu6", "va", hooks5, ws)[0] == "stop"
        # host runner: a stop on one slot stops the other slot after its current run
        q = {"assignment": {"va_gpu6": ["fr1_exposure_0p0412ev_k1_fixed", "fr1_exposure_0p129ev_k1_fixed"],
                            "va_gpu7": ["fr1_exposure_0p406ev_k1_fixed"], "tool_gpu0": []}}
        script.update({"fr1_exposure_0p0412ev_k1_fixed": ["check"], "fr1_exposure_0p129ev_k1_fixed": ["ok"],
                       "fr1_exposure_0p406ev_k1_fixed": ["ok"]})
        res, stopped = Q.run_host(q, "va", hooks, lambda m: None, ws)
        assert stopped and res["va_gpu6"][1][1] == "not_started"
        try:
            Q.run_host(q, "tool", hooks, lambda m: None, ws)          # tool runs only its own slot (empty)
        except Exception as e:
            raise AssertionError(e)
    finally:
        shutil.rmtree(ws)
    return {"calls": len(calls)}


# ============================================================================================ sealed scan
@test
def t26_sealed_scan():
    r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_80_scan_sealed.py")], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True, stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stdout
    with tempfile.TemporaryDirectory() as td:
        sd = os.path.join(td, "scripts")
        shutil.copytree(SCRIPTS, sd, ignore=shutil.ignore_patterns("__pycache__", "fixtures"))
        with open(os.path.join(sd, "peek_test.py"), "w") as f:
            f.write("import json, os\nd = json.load(open(os.path.join('outputs', 'x', 'sealed', 'test_metrics.json')))\n")
        r2 = subprocess.run([PY, os.path.join(SCRIPTS, "s04_80_scan_sealed.py"), "--scripts", sd], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r2.returncode == 1 and "peek_test.py" in r2.stdout
    try:
        R.read_sealed_bytes("/nonexistent", "test_metrics.json", ws=tempfile.gettempdir())
        raise AssertionError("sealed read allowed before test_opened")
    except PermissionError:
        pass
    return {}


# ============================================================================================ end to end (synthetic ws)
def views_of(sc, split="val"):
    return [f["rgb"] for f in V.load_scene(sc)["by_split"][split]]


def synth_tables(sc, ssim_fn, split="val"):
    vs = views_of(sc, split)
    t = {}
    for i, v in enumerate(vs):
        s = ssim_fn(i)
        t[v] = {"ssim": s, "psnr": 10 + 20 * s, "lpips": 1 - s, "mae": 0.1 + (0.9 - s), "rmse": 0.15, "absrel": 0.05,
                "cov": 0.9, "n_ref": 100, "n_sup": 90}
    return t


def fake_run(ws, rid, tables, realized=None, host="va", test_tables=None):
    sp = R.parse_run_id(rid)
    d = R.run_dir(sp, 1, ws)
    os.makedirs(os.path.join(d, "eval"), exist_ok=True)
    vs = list(tables)
    summ = {"psnr_mean": float(np.mean([tables[v]["psnr"] for v in vs])), "cov_mean": 0.9, "rgb_shift_median_px": 0.5,
            "depth_ratio_median_pooled": 1.01, "nonfinite": {"ssim": 0, "psnr": 0, "lpips": 0}}
    V.write_json(os.path.join(d, "eval", "val_metrics.json"),
                 {"views": vs, "score_types": {"aligned": tables, "unaligned": "same as aligned (A = I exactly)"},
                  "aligned_is_unaligned": True, "summary": {"aligned": summ}})
    V.write_json(os.path.join(d, "eval", "eval_record.json"), {"ok": True, "sealed_sha256": {"sealed/test_metrics.json": "x"}})
    V.write_json(os.path.join(d, "checkpoints.json"), {"slim": {"sha256": "s", "path": "p"}})
    V.write_json(os.path.join(d, "status.json"), {"ok": True})
    real = {k: {"request": lv, "l_hat": (realized if realized is not None else lv)} for k, lv in sp["comps"]}
    V.write_json(os.path.join(d, "run_meta.json"), {"seeds": sp["seeds"], "host_key": host, "levels_realized": real,
                                                    "input_hash": "h_" + rid})


@test
def t27_end_to_end_synthetic():
    ws = fake_ws()
    rec = {}
    try:
        for sc in R.SCENE_SHORT:
            for k in range(5):
                for arm in R.ARMS:
                    fake_run(ws, R.make_run_id(sc, [], k, arm), synth_tables(sc, lambda i, k=k: 0.85 + 0.002 * ((i + k) % 3)))
                fake_run(ws, R.make_run_id(sc, [], k, "fixed", "xhost"),
                         synth_tables(sc, lambda i, k=k: 0.85 + 0.002 * ((i + 2 * k) % 3)), host="tool")
            lv = V.load_levels(sc)["kinds"]["pose_rot"]["levels"]
            for j, l in enumerate(lv):                              # j < 3 clean-like, j >= 3 degraded, j = 5 poor
                for k in (0, 1):
                    f = (lambda i, k=k: 0.85 + 0.002 * ((i + k) % 3)) if j < 3 else (lambda i, j=j: 0.84 - 0.02 * j)
                    fake_run(ws, R.make_run_id(sc, [("pose_rot", l)], k, "fixed"), synth_tables(sc, f), realized=l * 1.05)
        cmd = lambda *a: subprocess.run([PY] + list(a) + ["--ws", ws], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        universal_newlines=True, stdin=subprocess.DEVNULL)
        r = cmd(os.path.join(SCRIPTS, "s04_50_calibrate.py"), "check-clean")
        assert r.returncode == 0, r.stdout
        r = cmd(os.path.join(SCRIPTS, "s04_50_calibrate.py"), "calibrate")
        assert r.returncode == 0, r.stdout
        r2 = cmd(os.path.join(SCRIPTS, "s04_50_calibrate.py"), "calibrate")
        assert r2.returncode != 0                                     # read-only after s06
        # a missing clean ref blocks calibration (plan §8.5: clean refs must be completed); checked on a copy
        ws2 = fake_ws()
        shutil.rmtree(os.path.join(ws2, "outputs"))
        shutil.copytree(os.path.join(ws, "outputs"), os.path.join(ws2, "outputs"), ignore=shutil.ignore_patterns("calibration"))
        V.make_writable_tree(os.path.join(ws2, "outputs"))
        V.write_json(os.path.join(R.run_dir(R.parse_run_id("fr3_clean_k3_so3"), 1, ws2), "status.json"), {"ok": False})
        r3 = subprocess.run([PY, os.path.join(SCRIPTS, "s04_50_calibrate.py"), "calibrate", "--ws", ws2],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r3.returncode != 0 and "fr3_clean_k3_so3 has no successful attempt" in r3.stdout, r3.stdout
        shutil.rmtree(ws2)
        cal = RS.load_calibration(ws)
        for sc in R.SCENE_SHORT:
            r = cmd(os.path.join(SCRIPTS, "s04_50_calibrate.py"), "crosshost", "--scene", sc)
            assert r.returncode == 0 and V.read_json(RS.outp(ws, "crosshost_%s.json" % sc))["pass"] in (True, False), r.stdout
            r = cmd(os.path.join(SCRIPTS, "s04_60_report.py"), "--scene", sc, "--split", "val")
            assert r.returncode == 0, r.stdout
            sc_json = V.read_json(RS.outp(ws, sc, "report_val", "scores_val.json"))
            r = cmd(os.path.join(SCRIPTS, "s04_62_verify.py"), "scores", RS.outp(ws, sc, "report_val", "scores_val.json"))
            assert r.returncode == 0, r.stdout
            oc = [x for x in open(RS.outp(ws, sc, "report_val", "onset_collapse.csv")).read().splitlines()
                  if x.startswith("fixed,pose_rot,aligned")]
            assert oc and "onset in (" in oc[0], oc
            import plan_densify
            dp = plan_densify.plan_scene(sc, ws, cal)
            d = dp["kinds"]["pose_rot"]
            assert d["V"] == ["stable"] * 3 + ["degraded"] * 3 and d["stop"].startswith(("A1", "A2")), d
            assert dp["kinds"]["noise"]["stop"].startswith("D")
            rec[sc] = {"pose_rot_stop": d["stop"], "runs": d["runs"]}
        import plan_joint
        pj = plan_joint.plan(ws, cal)
        assert len(pj["runs"]) == 24 and pj["axes"]["pose_rot"]["flag"] == "last tolerated / first degraded"
        # tamper one bit of the calibration -> detected by the verifier CLI
        cp, lp = RS.cal_paths(ws)
        b = bytearray(open(cp, "rb").read())
        b[len(b) // 2] ^= 0x01
        tp = os.path.join(ws, "cal_tampered.json")
        open(tp, "wb").write(bytes(b))
        r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_62_verify.py"), "calibration", "--calibration", tp, "--lock", lp],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r.returncode == 1, r.stdout
        # freeze -> lock -> open: refused without planned run lists, then with one
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode != 0 and "run lists missing" in r.stdout   # no planned run lists yet
        os.makedirs(RS.outp(ws, "queue"))
        V.write_json(RS.outp(ws, "queue", "runlist_s06.json"), {"runs": [{"run_id": x} for x in Q.runlist("s06")]})
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode != 0                                      # s07-s10 lists still missing
        for st in ("s07", "s08", "s09", "s10"):
            V.write_json(RS.outp(ws, "queue", "runlist_%s.json" % st), {"runs": [], "cut": "synthetic test workspace"})
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode == 0, r.stdout
        # after the freeze: val report with q_low from val_frozen, verified (q_low binding, poor both ways, rescore)
        r = cmd(os.path.join(SCRIPTS, "s04_60_report.py"), "--scene", "fr3", "--split", "val")
        assert r.returncode == 0, r.stdout
        sj = V.read_json(RS.outp(ws, "fr3", "report_val", "scores_val.json"))
        assert sj["val_frozen_sha256"] == V.sha256_file(RS.outp(ws, "val_frozen.json"))
        pr = [v for v in sj["runs"].values() if v["kind"] == "pose_rot"]
        assert any(v["verdict"]["aligned"]["poor"] is True for v in pr)          # strongest levels poor with q_low = 0
        bad = copy.deepcopy(sj)
        del bad["runs"][sorted(bad["runs"])[0]]
        bp = os.path.join(ws, "scores_missing_run.json")
        V.write_json(bp, bad)
        r = cmd(os.path.join(SCRIPTS, "s04_62_verify.py"), "scores", bp)
        assert r.returncode == 1 and "scored run set differs" in r.stdout, r.stdout
        lv0 = V.load_levels("fr3")["kinds"]["pose_rot"]["levels"][0]
        rs_path = os.path.join(R.run_dir(R.parse_run_id(R.make_run_id("fr3", [("pose_rot", lv0)], 0, "fixed")), 1, ws),
                               "status.json")
        V.write_json(rs_path, {"ok": False})                          # run set changed after the freeze -> refused
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "lock")
        assert r.returncode != 0 and "run set" in r.stdout, r.stdout
        V.write_json(rs_path, {"ok": True})
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "lock")
        assert r.returncode == 0, r.stdout
        assert not R.test_is_open(ws)
        r = cmd(os.path.join(SCRIPTS, "open_test.py"), "open")
        assert r.returncode == 0 and R.test_is_open(ws), r.stdout
        to = V.read_json(RS.outp(ws, "test_opened.json"))
        assert to["manifest_lock_sha256"] == V.sha256_file(RS.outp(ws, "manifest.lock.json"))
        assert V.read_json(RS.outp(ws, "manifest.lock.json"))["created_ns"] < to["time_ns"]
        r = cmd(os.path.join(SCRIPTS, "open_test.py"), "open")
        assert r.returncode != 0                                      # opened exactly once
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return rec


@test
def t28_rules_json():
    ws = fake_ws()
    try:
        s1 = RS.write_rules(ws)
        s2 = RS.write_rules(ws)
        assert s1 == s2 and V.read_json(RS.outp(ws, "rules.json"))["vote_lead"] == 2
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return {"sha256": s1}


# ============================================================================================ campaign (plan revision V1)
def _tok(Cmod, ws, rid):
    """test helper (S05-8): the token of the run's current tool claim (None when not claimed by tool)"""
    c = V.read_json(Cmod.state_path(ws))["claimed"].get(rid) or {}
    return c.get("token") if c.get("host") == "tool" else None


def mini_state(ws, todo, t_va=360.0, t_tool=600.0, xpass=None):
    import v2_campaign as C
    os.makedirs(C.cdir(ws), exist_ok=True)
    s = {"version": 1, "t": {"va": t_va, "tool": t_tool, "source": "test"}, "todo": {}, "claimed": {}, "done": {},
         "claims": [], "fired": {"calibration": True, "crosshost": dict(xpass or {"fr1": True, "fr3": True}),
                                 "densify": {}, "so3": [], "joint": False}, "stop": None, "ended": False}
    for rid, stage in todo:
        C._add(s, rid, stage, "test")
    V.write_json(C.state_path(ws), s)
    return C


@test
def t29_campaign_tail_rule_boundary():
    """V1 item 2: tool claims a va-eligible run only if (va-eligible todo left after the claim) x t_va / 2 >= t_tool"""
    lvs = V.load_levels("fr1")["kinds"]["noise"]["levels"]
    runs = [R.make_run_id("fr1", [("noise", lv)], k, "fixed") for lv in lvs for k in (0, 1)]       # unpaired, tool-ok
    out = {}
    for n_after, t_va, want in ((4, 300.0, True), (3, 400.0, True), (3, 399.0, False), (1, 1200.0, True), (0, 1e9, False)):
        ws = fake_ws()
        try:                                     # n_after + 1 runs in todo; boundary n_after * t_va / 2 == 600 allowed
            C = mini_state(ws, [(r, "coarse") for r in runs[:n_after + 1]], t_va=t_va, t_tool=600.0)
            rid, why = C.claim("tool_gpu0", ws)
            assert (rid is not None) == want, (n_after, t_va, rid, why)
            out["%d_%g" % (n_after, t_va)] = rid is not None
            if rid:
                c = V.read_json(C.state_path(ws))["claimed"][rid]
                assert c["tail_rule"]["n_va_after"] == n_after
        finally:
            shutil.rmtree(ws)
    ws = fake_ws()                                # tool-only runs (__xhost) are not subject to the tail rule
    try:
        C = mini_state(ws, [(R.make_run_id("fr3", [], 0, "fixed", "xhost"), "clean")])
        assert C.claim("tool_gpu0", ws)[0] == "fr3_clean_k0_fixed__xhost"
        assert C.claim("va_gpu6", ws)[0] is None   # va never takes a cross-host ref
    finally:
        shutil.rmtree(ws)
    return out


@test
def t30_campaign_eligibility_priority_retry():
    lvr = V.load_levels("fr1")["kinds"]["pose_rot"]["levels"][0]
    lvn = V.load_levels("fr3")["kinds"]["noise"]["levels"][0]
    todo = [(R.make_run_id("fr1", [], 0, "fixed"), "clean"), (R.make_run_id("fr1", [("pose_rot", lvr)], 0, "fixed"), "coarse"),
            (R.make_run_id("fr1", [("pose_rot", lvr)], 0, "so3"), "so3"), (R.make_run_id("fr3", [("noise", lvn)], 0, "fixed"),
                                                                           "coarse")]
    todo += [(R.make_run_id("fr1", [("noise", lv)], k, "fixed"), "coarse")
             for lv in V.load_levels("fr1")["kinds"]["noise"]["levels"] for k in (0, 1)]
    ws = fake_ws()
    try:
        C = mini_state(ws, todo, xpass={"fr1": True, "fr3": False})
        rid, _ = C.claim("tool_gpu0", ws)          # not the clean ref, not the pair partner, not so3, not fr3 (FAIL)
        assert rid.startswith("fr1_noise_") and rid.endswith("_fixed"), rid
        assert C.claim("va_gpu6", ws)[0] == "fr1_clean_k0_fixed"           # stage 0 first
        r2 = C.claim("va_gpu7", ws)[0]
        assert r2 == sorted(r for r, st in todo if st == "coarse" and r != rid)[0], r2   # then (stage, run_id)
        C.complete(rid, "tool_gpu0", "retry_va", {"reason": "OOM"}, ws, token=_tok(C, ws, rid))    # OOM on tool -> back, va only
        st = V.read_json(C.state_path(ws))
        assert st["todo"][rid]["va_only"] is True and st["todo"][rid]["stage"] == 1
        nxt = C.claim("tool_gpu0", ws)[0]
        assert nxt != rid
        # pair re-run inside the campaign: both attempts excluded, fixed member back in todo, so3 re-fed later
        fx = R.make_run_id("fr1", [("pose_rot", lvr)], 1, "fixed")
        so3 = R.make_run_id("fr1", [("pose_rot", lvr)], 1, "so3")
        write_status(ws, fx, 1, True)
        write_status(ws, so3, 1, True)
        with C.State(ws) as st_:
            st_["done"][fx] = {"outcome": "ok"}
            st_["done"][so3] = {"outcome": "ok"}
            st_["fired"]["so3"].append(so3)
        assert C.pair_rerun(so3, "test", ws) == (fx, so3)
        st = V.read_json(C.state_path(ws))
        assert fx in st["todo"] and so3 not in st["done"] and so3 not in st["fired"]["so3"]
        assert RS.final_attempt(R.parse_run_id(fx), ws) is None
        hl = Q.FileLock(Q.host_lock_path("va", ws))                         # refused while a va driver holds the lock
        assert hl.acquire()
        try:
            try:
                C.pair_rerun(so3, "again", ws)
                raise AssertionError("pair re-run accepted while the va lock is held")
            except RuntimeError:
                pass
        finally:
            hl.release()
        try:
            C.complete("fr1_clean_k0_fixed", "va_gpu7", "ok", None, ws)    # wrong slot -> refused
            raise AssertionError("complete by the wrong slot accepted")
        except RuntimeError:
            pass
    finally:
        shutil.rmtree(ws)
    return {}


@test
def t31_campaign_full_dry_run():
    sys.path.insert(0, HERE)
    import campaign_sim
    r = campaign_sim.run_simulation()
    sm = r["summary"]
    assert sm["invariants_ok"], sm["invariants"]
    assert sm["ended"] and sm["stop"] is None and sm["tool_claims"] > 10
    assert sm["n_done"] == 422 and sm["invariants"]["every_claim_matches_independent_oracle"] is True
    assert sm["invariants"]["coarse_before_crosshost"] is True and sm["invariants"]["expected_counts_422_80"] is True
    r2 = campaign_sim.run_simulation(tool_crosshost_pass=False)          # FAIL -> tool runs only its 10 cross-host refs
    assert r2["summary"]["invariants_ok"], r2["summary"]["invariants"]
    assert r2["summary"]["tool_claims"] == 10 and r2["summary"]["ended"]
    assert r2["summary"]["invariants"]["coarse_before_crosshost"] is True
    return {"runs": sm["n_done"], "tool_claims": sm["tool_claims"], "sim_h_at_6_10_min": round(sm["sim_time_units"] / 3600, 2),
            "va_only_runs": r2["summary"]["n_done"], "va_only_sim_h": round(r2["summary"]["sim_time_units"] / 3600, 2)}


@test
def t32_campaign_stop_conditions():
    sys.path.insert(0, HERE)
    import campaign_sim
    out = {}
    r = campaign_sim.run_simulation(clean_check_fail=True)                 # clean check fails -> stop, no coarse run
    st = r["state"]
    assert st["stop"] and "clean check failed" in st["stop"]["reason"] and not st["fired"]["calibration"]
    assert all(c["stage"] == "clean" for c in st["claims"])
    out["clean_check"] = st["stop"]["reason"][:40]
    lv = V.load_levels("fr3")["kinds"]["blur"]["levels"]
    bad = R.make_run_id("fr3", [("blur", lv[1])], 0, "fixed")
    r = campaign_sim.run_simulation(check_fail_run=bad)                    # config/seed/input-hash check -> stop
    st = r["state"]
    assert st["stop"] and st["stop"]["reason"].startswith(bad) and not st["ended"] and not st["claimed"]
    n_after = sum(1 for c in st["claims"] if c["claim_ns"] > next(x["claim_ns"] for x in st["claims"] if x["run_id"] == bad))
    out["check_stop_claims_after"] = n_after                               # only claims of runs already running in parallel
    assert n_after <= 2
    fails = [R.make_run_id("fr3", [("exposure", x)], 0, "fixed") for x in V.load_levels("fr3")["kinds"]["exposure"]["levels"][:4]]
    r = campaign_sim.run_simulation(fail_runs=fails)                       # 4 runs failing after their retry -> stop
    st = r["state"]
    assert st["stop"] and "4 runs still failing" in st["stop"]["reason"], st["stop"]
    r = campaign_sim.run_simulation(fail_runs=fails[:3])                   # 3 is allowed (> 3 stops)
    assert r["state"]["stop"] is None and r["state"]["ended"]
    lvd = V.load_levels("fr1")["kinds"]["stride"]["levels"]
    dk = R.make_run_id("fr1", [("stride", lvd[2])], 1, "fixed")
    r = campaign_sim.run_simulation(stop_run=dk)                           # disk running gate -> stop
    assert r["state"]["stop"] and "running gate" in r["state"]["stop"]["reason"] and not r["state"]["ended"]
    ref = R.make_run_id("fr1", [], 2, "so3")
    r = campaign_sim.run_simulation(fail_runs=[ref])                       # a clean ref failing after its retry -> stop
    assert r["state"]["stop"] and "clean reference" in r["state"]["stop"]["reason"]
    ws = fake_ws()                                                         # cut gate at init
    try:
        os.makedirs(os.path.join(ws, "docs"))
        V.write_json(os.path.join(ws, "docs", "timing.json"), {"projection": {"cut_gate_reached": True},
                                                               "per_run_s": {"va": {"fixed": 1, "so3": 1},
                                                                             "tool": {"fixed": 1, "so3": 1}}})
        import v2_campaign as C
        try:
            C.init(ws)
            raise AssertionError("init accepted a workspace without s05")
        except RuntimeError as e:
            assert "s05 not passed" in str(e) and "timing_va" in str(e), e
        try:
            C.init(ws, require_s05=False)
            raise AssertionError("init accepted the cut gate")
        except RuntimeError as e:
            assert "cut gate" in str(e), e
        C.init(ws, cut_decision="DECISIONS O-n", require_s05=False)
        # stall rule: a claim beyond its lease, tool silent with tool-only work pending
        st = V.read_json(C.state_path(ws))
        now = st["created_ns"]
        assert C.stall_check(st, now) is None
        assert C.stall_check(st, now + int((C.TOOL_SILENT_S + 1) * 1e9)) is None          # S05-1b: never a stop
        assert "tool unreachable" in C.tool_stall(st, now + int((C.TOOL_UNREACHABLE_S + 1) * 1e9))   # S05-8 (O13)
        rid, _ = C.claim("va_gpu6", ws)
        st = V.read_json(C.state_path(ws))
        cns = st["claimed"][rid]["claim_ns"]
        assert C.stall_check(st, cns + int(3500 * 1e9)) is None
        st["todo"] = {}
        assert "older than its lease" in C.stall_check(st, cns + int(3601 * 1e9))
        # crashed driver: its claims go back to the todo list; completion is idempotent
        assert C.recover("va", ws) == [rid]
        rid2, _ = C.claim("va_gpu6", ws)
        assert rid2 == rid
        C.complete(rid, "va_gpu6", "ok", None, ws)
        C.complete(rid, "va_gpu6", "ok", None, ws)                       # repeated report (lost rpc answer): no error
        with C.State(ws) as st_:                                         # tool OOM -> retry_va, replay idempotent
            st_["fired"]["crosshost"] = {"fr1": True, "fr3": True}
            st_["todo"] = {r: e for r, e in st_["todo"].items() if not r.endswith("__xhost")}   # tool-only refs out
            lvn = V.load_levels("fr1")["kinds"]["noise"]["levels"]
            for lv in lvn:
                C._add(st_, R.make_run_id("fr1", [("noise", lv)], 0, "fixed"), "coarse", "t")
        trid, _ = C.claim("tool_gpu0", ws)
        assert trid and trid.startswith("fr1_noise_")
        C.complete(trid, "tool_gpu0", "retry_va", {"r": "OOM"}, ws, token=_tok(C, ws, trid))
        C.complete(trid, "tool_gpu0", "retry_va", {"r": "OOM"}, ws, token=_tok(C, ws, trid))
        assert V.read_json(C.state_path(ws))["todo"][trid]["va_only"] is True
        with C.State(ws) as st_:                                         # va takes the retry before tool's replay
            st_["todo"] = {trid: st_["todo"][trid]}
        assert C.claim("tool_gpu0", ws)[0] is None                       # va-only now
        assert C.claim("va_gpu7", ws)[0] == trid
        C.complete(trid, "tool_gpu0", "retry_va", {"r": "OOM"}, ws, token=_tok(C, ws, trid))       # replay while va holds it: accepted, no change
        assert V.read_json(C.state_path(ws))["claimed"][trid]["slot"] == "va_gpu7"
        C.complete(trid, "va_gpu7", "ok", None, ws)
        C.complete(trid, "tool_gpu0", "retry_va", {"r": "OOM"}, ws, token=_tok(C, ws, trid))       # replay after va finished: accepted
        assert V.read_json(C.state_path(ws))["done"][trid]["slot"] == "va_gpu7"
        try:
            C.complete(rid, "va_gpu7", "ok", None, ws)
            raise AssertionError("completion by another slot accepted")
        except RuntimeError:
            pass
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return out


@test
def t34_campaign_tool_stage_gate_and_tool_out():
    """S05-1b / O7: tool's plan §8.4 start gate per stage (n = tool-eligible todo runs of the stage) inside claim; tool
    unavailability (gate, running gate / STOP_tool before an attempt, silence, dead tool-only claim) marks tool out and
    drops tool-only runs (scene va-only) but never stops va; a stall of va-eligible work still stops the campaign"""
    import v2_campaign as C
    sys.path.insert(0, os.path.dirname(HERE))
    import s04_71_campaign as D
    out = {}
    xr = [R.make_run_id(sc, [], k, "fixed", "xhost") for sc in ("fr1", "fr3") for k in range(5)]
    refs = [R.make_run_id(sc, [], k, "fixed") for sc in ("fr1", "fr3") for k in range(5)]
    lvn = V.load_levels("fr1")["kinds"]["noise"]["levels"]
    noise = [R.make_run_id("fr1", [("noise", lv)], k, "fixed") for lv in lvn for k in (0, 1)]       # 12 tool-ok
    fp = 0.5                                                                # need(n) = n * 0.75 + 30
    # (1) stage-0 gate boundary: 10 xhost refs -> need 37.5 GB
    for free, want in ((37.5, True), (37.49, False)):
        ws = fake_ws()
        try:
            C0 = mini_state(ws, [(r, "clean") for r in xr + refs] + [(r, "coarse") for r in noise])
            rid, why = C0.claim("tool_gpu0", ws, gate={"free": free, "footprint": fp})
            st = V.read_json(C0.state_path(ws))
            assert st["tool_gate"]["0"]["n"] == 10 and abs(st["tool_gate"]["0"]["need_gb"] - 37.5) < 1e-9, st["tool_gate"]
            assert (rid is not None) == want, (free, rid, why)
            if want:
                assert rid in xr and not st.get("tool_out_stages")
                rid2, _ = C0.claim("tool_gpu0", ws, gate={"free": 0.0, "footprint": fp})   # stage 0 checked once
                assert rid2 in xr
            else:                                       # S05-8 (O13): refused now, nothing dropped, re-checked later
                assert why.startswith("start gate stage 0 refused") and "0" in st["tool_gate_refused"], why
                assert all(r in st["todo"] for r in xr) and not st.get("tool_out") and not st["stop"]
                assert C0.claim("va_gpu6", ws)[0] == refs[0]                        # va continues
                rid3, why3 = C0.claim("tool_gpu0", ws, gate={"free": 37.5, "footprint": fp})   # disk freed
                st = V.read_json(C0.state_path(ws))
                assert rid3 in xr and st["tool_gate"]["0"]["ok"], (rid3, why3)
            out["free_%g" % free] = rid is not None
        finally:
            V.make_writable_tree(ws)
            shutil.rmtree(ws)
    # (2) running gate / STOP_tool before an attempt -> tool_out outcome: run back to va, tool out, no stop
    ws = fake_ws()
    try:
        C0 = mini_state(ws, [(r, "clean") for r in xr[:2]] + [(r, "coarse") for r in noise])
        x0, _ = C0.claim("tool_gpu0", ws)
        C0.complete(x0, "tool_gpu0", "ok", None, ws, token=_tok(C0, ws, x0))
        rid, _ = C0.claim("tool_gpu0", ws)
        assert rid == xr[1]
        C0.complete(rid, "tool_gpu0", "tool_out", "free disk < 30 GB (plan §8.4 running gate)", ws, token=_tok(C0, ws, rid))
        st = V.read_json(C0.state_path(ws))
        # S05-8 (O13): the tool-only run waits in the todo list; tool out of kind 'disk' (automatic re-admission)
        assert st["tool_out"]["kind"] == "disk" and not st["stop"] and rid in st["todo"]
        C0.complete(rid, "tool_gpu0", "tool_out", "replay", ws, token=_tok(C0, ws, rid))                     # idempotent replay
        assert C0.claim("tool_gpu0", ws)[1].startswith("tool_out")
        ws_ok = C0.claim("va_gpu6", ws)[0]
        assert ws_ok in noise
        try:
            C0.complete(ws_ok, "va_gpu6", "tool_out", "x", ws)
            raise AssertionError("tool_out accepted from va")
        except RuntimeError:
            pass
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    ws = fake_ws()                                       # a va-eligible run returned by tool goes back va-only
    try:
        C0 = mini_state(ws, [(r, "coarse") for r in noise])
        rid, _ = C0.claim("tool_gpu0", ws)
        C0.complete(rid, "tool_gpu0", "tool_out", "STOP requested before attempt", ws, token=_tok(C0, ws, rid))
        st = V.read_json(C0.state_path(ws))
        assert st["todo"][rid]["va_only"] is True and not st["stop"] and st["tool_out"]
        try:                                             # a va slot can never report tool_out, claimed or not
            C0.complete(noise[1], "va_gpu6", "tool_out", "x", ws)
            raise AssertionError("tool_out accepted from a va slot for an unclaimed run")
        except RuntimeError:
            pass
        C0.complete(rid, "tool_gpu0", "tool_out", "replay", ws, token=_tok(C0, ws, rid))      # replay while the run waits in todo
        assert C0.claim("va_gpu6", ws)[0] == rid
        C0.complete(rid, "tool_gpu0", "tool_out", "replay", ws, token=_tok(C0, ws, rid))      # replay while va holds it: no change
        assert V.read_json(C0.state_path(ws))["claimed"][rid]["slot"] == "va_gpu6"
        C0.complete(rid, "va_gpu6", "ok", None, ws)
        C0.complete(rid, "tool_gpu0", "tool_out", "replay", ws, token=_tok(C0, ws, rid))      # replay after va finished: no change
        st = V.read_json(C0.state_path(ws))
        assert st["done"][rid]["slot"] == "va_gpu6" and st["done"][rid]["outcome"] == "ok" and not st["stop"]
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    # (3) tool_loop maps the running gate / STOP before an attempt to tool_out and ends; claims carry the gate args
    calls = []

    def rpc(args):
        calls.append(args)
        if args[0] == "claim":
            return {"run_id": noise[0], "why": "claimed"}
        return {"ok": True, "stop": None}
    why = D.tool_loop(rpc, lambda rid: ("stop", "free disk < 30 GB (plan §8.4 running gate)"), lambda r: (True, ""),
                      lambda: False, lambda m: None, lambda t: None, gate_args=lambda: ["--free-gb", "1", "--footprint-gb", "0.5"], attempt_fn=lambda r: None)
    assert why.startswith("tool_out") and calls[0][-4:] == ["--free-gb", "1", "--footprint-gb", "0.5"]
    assert calls[1][0] == "complete" and calls[1][calls[1].index("--outcome") + 1] == "tool_out"
    calls.clear()
    why = D.tool_loop(rpc, lambda rid: ("stop", "check failure in attempt 1 (plan §8.5: stop and report)"),
                      lambda r: (True, ""), lambda: len(calls) > 2, lambda m: None, lambda t: None, attempt_fn=lambda r: None)
    assert calls[1][calls[1].index("--outcome") + 1] == "stop"                     # check failures still stop
    calls.clear()                                       # a failed push does not turn a pre-attempt tool_out into a stop
    why = D.tool_loop(rpc, lambda rid: ("stop", "STOP requested before attempt"), lambda r: (False, "push failed"),
                      lambda: False, lambda m: None, lambda t: None, attempt_fn=lambda r: None)
    assert why.startswith("tool_out") and calls[1][calls[1].index("--outcome") + 1] == "tool_out"
    seq = [{"run_id": None, "why": "tool_out stage 0: start gate"}, {"run_id": noise[0], "why": "claimed"}]
    calls.clear()                                       # stage-local tool_out: the loop keeps polling and runs the next

    def rpc2(args):
        calls.append(args)
        if args[0] == "claim":
            return seq.pop(0) if seq else {"run_id": None, "why": "ended"}
        return {"ok": True, "stop": None}
    why = D.tool_loop(rpc2, lambda rid: ("ok", "attempt 1"), lambda r: (True, ""), lambda: False, lambda m: None,
                      lambda t: None, attempt_fn=lambda r: None)
    assert why == "ended" and [c[0] for c in calls] == ["claim", "claim", "complete", "claim"], calls
    ws = fake_ws()                                       # lost completion report of a pre-attempt tool_out -> fallback
    try:
        C0 = mini_state(ws, [(r, "coarse") for r in noise])
        unrep, calls = {}, []
        rid, _ = C0.claim("tool_gpu0", ws)

        def rpc_fail_complete(args):
            calls.append(args[0])
            if args[0] == "claim":
                return {"run_id": rid, "why": "claimed", "token": _tok(C0, ws, rid)}
            raise RuntimeError("va unreachable")
        why = D.tool_loop(rpc_fail_complete, lambda r: ("stop", "free disk < 30 GB (plan §8.4 running gate)"),
                          lambda r: (True, ""), lambda: False, lambda m: None, lambda t: None, unreported=unrep, attempt_fn=lambda r: None)
        assert why.startswith("va unreachable while reporting") and calls.count("complete") == D.RPC_FAILS_STOP
        assert unrep["run"] == rid and unrep["outcome"] == "tool_out"
        sent = []

        def rpc_ok(args):                                # the real va-side entry points of 'complete' and 'tool-out'
            sent.append(args[0])
            a = dict(zip(args[1::2], args[2::2]))
            if args[0] == "complete":
                return {"ok": True, "stop": C0.complete(a["--run"], a["--slot"], a["--outcome"], json.loads(a["--detail"]),
                                                       ws, token=a.get("--token"))}
            return {"marked": C0.mark_tool_out(a["--reason"], ws)}
        D.tool_out_exit(rpc_ok, why, unrep, lambda m: None, lambda t: None)
        assert sent == ["complete", "tool-out"], sent
        st = V.read_json(C0.state_path(ws))
        assert rid not in st["claimed"] and st["todo"][rid]["va_only"] is True and st["tool_out"] and not st["stop"]
        assert st["tool_out_receipts"][rid] == "tool_gpu0"
        D.tool_out_exit(rpc_ok, why, unrep, lambda m: None, lambda t: None)     # replay: idempotent
        assert C0.claim("va_gpu6", ws)[0] == rid
        D.tool_out_exit(rpc_ok, why, unrep, lambda m: None, lambda t: None)     # replay while va holds it
        assert V.read_json(C0.state_path(ws))["claimed"][rid]["slot"] == "va_gpu6"
        assert D.tool_out_exit(rpc_ok, "ended", {}, lambda m: None, lambda t: None) is None
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    ws = fake_ws()                                       # lost report of an xhost CHECK failure: fallback keeps the stop
    try:
        C0 = mini_state(ws, [(xr[0], "clean"), (refs[0], "clean")])
        rid, _ = C0.claim("tool_gpu0", ws)
        unrep, sent = {}, []

        def rpc_fc(args):
            sent.append(args[0])
            if args[0] == "claim":
                return {"run_id": rid, "why": "claimed", "token": _tok(C0, ws, rid)}
            raise RuntimeError("va unreachable")
        why = D.tool_loop(rpc_fc, lambda r: ("stop", "check failure in attempt 1 (plan §8.5: stop and report)"),
                          lambda r: (True, ""), lambda: False, lambda m: None, lambda t: None, unreported=unrep, attempt_fn=lambda r: None)
        assert unrep["outcome"] == "stop"

        def rpc_ok2(args):
            a = dict(zip(args[1::2], args[2::2]))
            if args[0] == "complete":
                return {"stop": C0.complete(a["--run"], a["--slot"], a["--outcome"], json.loads(a["--detail"]), ws,
                                            token=a.get("--token"))}
            return {"marked": C0.mark_tool_out(a["--reason"], ws)}
        D.tool_out_exit(rpc_ok2, why, unrep, lambda m: None, lambda t: None)
        st = V.read_json(C0.state_path(ws))
        assert st["stop"] and st["stop"]["reason"].startswith(rid) and st["done"][rid]["outcome"] == "stop"
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    ws = fake_ws()                                       # fallback 'complete' lost too: tool-out carries the payload
    try:
        C0 = mini_state(ws, [(r, "coarse") for r in noise])
        rid, _ = C0.claim("tool_gpu0", ws)
        unrep = {"run": rid, "outcome": "tool_out", "detail": "free disk < 30 GB (plan §8.4 running gate)",
                 "token": _tok(C0, ws, rid)}
        sent = []

        def rpc_tool_out_only(args):
            sent.append(args[0])
            if args[0] == "complete":
                raise RuntimeError("va unreachable")
            ns = D.argparse.Namespace(reason=None, run=None, slot=None, outcome=None, detail=None, pending_push=False,
                                      attempt=None, kind="unreachable", token=None)
            a = dict(zip(args[1::2], args[2::2]))
            ns.reason, ns.run, ns.slot = a["--reason"], a.get("--run"), a.get("--slot")
            ns.outcome, ns.detail, ns.token = a.get("--outcome"), a.get("--detail"), a.get("--token")
            real_ws, D.C.V.WS = D.C.V.WS, ws                # cmd_tool_out on the fake workspace
            real_host, D.R.host_key = D.R.host_key, lambda: "va"
            try:
                D.cmd_tool_out(ns)
            finally:
                D.C.V.WS, D.R.host_key = real_ws, real_host
            return {}
        D.tool_out_exit(rpc_tool_out_only, "va unreachable while reporting", unrep, lambda m: None, lambda t: None)
        assert sent == ["complete"] * D.RPC_FAILS_STOP + ["tool-out"], sent
        st = V.read_json(C0.state_path(ws))
        assert rid not in st["claimed"] and st["todo"][rid]["va_only"] is True and st["tool_out"] and not st["stop"]
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    for missing_status in (False, True):
        ws = fake_ws()                                   # pushed record without status.json = check failure as well
        try:
            C0 = mini_state(ws, [(xr[0], "clean"), (refs[0], "clean")])
            rid, _ = C0.claim("tool_gpu0", ws)
            write_status(ws, rid, 1, False, cat="check", host="tool")
            if missing_status:
                os.remove(os.path.join(R.run_dir(R.parse_run_id(rid), 1, ws), "status.json"))
            st = V.read_json(C0.state_path(ws))
            late = st["claimed"][rid]["claim_ns"] + int((C0.TOOL_ONLY_LEASE_FRACTION * 3600 + 1) * 1e9)
            C0.handle_tool_stall(ws, late)
            st = V.read_json(C0.state_path(ws))
            assert st["stop"] and "check failure" in st["stop"]["reason"] and st["done"][rid]["outcome"] == "stop"
        finally:
            V.make_writable_tree(ws)
            shutil.rmtree(ws)
    ws = fake_ws()                                       # ... and if even the fallback is lost: tool-watch finds the
    try:                                                 # pushed check failure and stops instead of skipping
        C0 = mini_state(ws, [(xr[0], "clean"), (refs[0], "clean")])
        rid, _ = C0.claim("tool_gpu0", ws)
        write_status(ws, rid, 1, False, cat="check", host="tool")
        st = V.read_json(C0.state_path(ws))
        late = st["claimed"][rid]["claim_ns"] + int((C0.TOOL_ONLY_LEASE_FRACTION * 3600 + 1) * 1e9)
        C0.handle_tool_stall(ws, late)
        st = V.read_json(C0.state_path(ws))
        assert st["stop"] and "check failure" in st["stop"]["reason"] and st["done"][rid]["outcome"] == "stop"
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    ws = fake_ws()                                       # explicit tool-out (driver exit between claims)
    try:
        C0 = mini_state(ws, [(r, "clean") for r in xr + refs])
        assert C0.mark_tool_out("tool driver ended: STOP_tool file", ws) is True
        assert C0.mark_tool_out("again", ws) is False
        st = V.read_json(C0.state_path(ws))
        # S05-8 (O13): tool-only refs wait for tool; a driver exit is 'unreachable' (automatic re-admission)
        assert st["tool_out"]["reason"].startswith("tool driver ended") and all(r in st["todo"] for r in xr)
        assert st["tool_out"]["kind"] == "unreachable"
        assert C0.claim("va_gpu6", ws)[0] == refs[0] and not st["stop"]
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    # (4) S05-8 (O13): silence > 2 h -> tool out 'unreachable' (refs wait, automatic re-admission); a dead tool claim
    # only returns its run (an xhost ref waits for tool, no global out); a va claim beyond its lease still stops
    ws = fake_ws()
    try:
        C0 = mini_state(ws, [(r, "clean") for r in xr + refs])
        with C0.State(ws) as s_:
            s_["created_ns"] = 1
        now = 1 + int((C0.TOOL_UNREACHABLE_S + 1) * 1e9)
        assert C0.stall_check(V.read_json(C0.state_path(ws)), now) is None
        assert C0.handle_tool_stall(ws, 1 + int((C0.TOOL_UNREACHABLE_S - 1) * 1e9)) is None
        why = C0.handle_tool_stall(ws, now)
        st = V.read_json(C0.state_path(ws))
        assert "tool unreachable" in why and st["tool_out"]["kind"] == "unreachable" and not st["stop"]
        assert all(r in st["todo"] for r in xr) and refs[0] in st["todo"]
        assert C0.handle_tool_stall(ws, now) is None                               # once
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    ws = fake_ws()
    try:
        C0 = mini_state(ws, [(xr[0], "clean"), (refs[0], "clean")])
        x, _ = C0.claim("tool_gpu0", ws)
        v, _ = C0.claim("va_gpu6", ws)
        st = V.read_json(C0.state_path(ws))
        late = max(st["claimed"][x]["claim_ns"], st["claimed"][v]["claim_ns"]) + int(3601 * 1e9)
        assert "older than its lease" in C0.stall_check(st, late) and v in C0.stall_check(st, late)   # va work: stop
        assert x not in C0.stall_check(st, late)
        early = st["claimed"][x]["claim_ns"] + int((C0.TOOL_ONLY_LEASE_FRACTION * 3600 + 1) * 1e9)
        assert C0.stall_check(st, early) is None and "tool-only" in C0.tool_stall(st, early)
        assert C0.tool_stall(st, st["claimed"][x]["claim_ns"] + int((C0.TOOL_ONLY_LEASE_FRACTION * 3600 - 1) * 1e9)) is None
        with C0.State(ws) as s_:                         # va's claim is fresh at 'early'
            s_["claimed"][v]["claim_ns"] = early
        assert "tool-only" in C0.handle_tool_stall(ws, early)
        st = V.read_json(C0.state_path(ws))
        assert x not in st["claimed"] and x in st["todo"] and not st.get("tool_out") and not st["stop"]
        try:
            C0.complete(x, "tool_gpu0", "ok", None, ws, token=_tok(C0, ws, x))                       # a late report of the dropped claim
            raise AssertionError("late completion of a dropped tool claim accepted")
        except RuntimeError:
            pass
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return out


def _tool_big_files(ws, rid):
    """add the files a real tool run has besides the records (all must stay on tool in a small push)"""
    sp = R.parse_run_id(rid)
    d, ld = R.run_dir(sp, 1, ws), R.log_dir(sp, 1, ws)
    for rel, b in (("slim.ckpt", b"S" * 1000), ("eval/views/val_V-near_rgb.png", b"P" * 500), ("eval/poses.npz", b"N" * 300),
                   ("eval/trajectory.csv", b"t,x\n"), ("sealed/test_metrics.json", b'{"secret": 1}'),
                   ("ns/" + rid + "/splatfacto/run/config.yml", b"c: 1\n")):
        os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
        open(os.path.join(d, rel), "wb").write(b)
    os.makedirs(ld, exist_ok=True)
    for fn, b in (("train.log", b"T" * 2000), ("wrapper.log", b"W" * 2000), ("vram.csv", b"v\n"), ("stages.tsv", b"stage\n"),
                  ("pre.log", b"p\n")):
        open(os.path.join(ld, fn), "wb").write(b)


@test
def t35_campaign_small_push_and_tool_reentry():
    """S05-4 (O8): tool pushes only the records va reads; va places them atomically only while tool holds the claim; a
    tool run scored from small-push files = scored from the full run dir; tool re-entry through plan §8.2; any stalled
    tool claim marks tool out and returns a main run to va (never a stop)"""
    import v2_campaign as C
    sys.path.insert(0, os.path.dirname(HERE))
    import s04_71_campaign as D
    out = {}
    xr = [R.make_run_id(sc, [], k, "fixed", "xhost") for sc in ("fr1", "fr3") for k in range(5)]
    refs = [R.make_run_id(sc, [], k, arm) for sc in ("fr1", "fr3") for k in range(5) for arm in R.ARMS]
    # (1) selection on a tool-like run: records small, big files big, sealed/ns never listed
    wt = fake_ws()
    try:
        rid = xr[0]
        fake_run(wt, rid, synth_tables("fr1", lambda i: 0.85), host="tool")
        _tool_big_files(wt, rid)
        sp = R.parse_run_id(rid)
        os.makedirs(os.path.join(wt, "logs", "data", "cond_checks", "tool"), exist_ok=True)
        os.makedirs(os.path.join(wt, "logs", "data", "checks"), exist_ok=True)
        rep1 = "logs/data/checks/%s_20261203_010000.json" % sp["cond_name"]
        V.write_json(os.path.join(wt, rep1), {"ok": True})
        V.write_json(os.path.join(wt, "logs", "data", "cond_checks", "tool", sp["cond_name"] + ".json"),
                     {"ok": True, "report": rep1})
        sel = C.small_push_selection(rid, wt)
        base = os.path.relpath(R.run_dir(sp, 1, wt), wt)
        lbase = os.path.relpath(R.log_dir(sp, 1, wt), wt)
        want_small = sorted([os.path.join(base, f) for f in ("status.json", "run_meta.json", "checkpoints.json",
                                                            "eval/val_metrics.json", "eval/eval_record.json",
                                                            "eval/trajectory.csv")] +
                            [os.path.join(lbase, f) for f in ("stages.tsv", "pre.log")] +
                            ["logs/data/cond_checks/tool/%s.json" % sp["cond_name"], rep1])
        want_big = sorted([os.path.join(base, f) for f in ("slim.ckpt", "eval/views/val_V-near_rgb.png", "eval/poses.npz")] +
                          [os.path.join(lbase, f) for f in ("train.log", "wrapper.log", "vram.csv")])
        assert sel["small"] == want_small, (sel["small"], want_small)
        assert sel["big"] == want_big, (sel["big"], want_big)
        assert not any("sealed" in x or "/ns/" in x for x in sel["small"] + sel["big"])
        # (2) push_small -> accept_push end to end (fake transport), atomic placement, claim check
        wv = fake_ws()
        try:
            Cv = mini_state(wv, [(rid, "clean"), (refs[0], "clean")])
            assert Cv.claim("tool_gpu0", wv)[0] == rid

            def ssh_fn(stage, data):
                import io
                import tarfile
                os.makedirs(os.path.join(wv, stage))
                with tarfile.open(fileobj=io.BytesIO(data)) as tf:
                    tf.extractall(os.path.join(wv, stage))
            rec = D.push_small(rid, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv), ssh_fn=ssh_fn, ws=wt)
            assert rec["verdict"] == "IDENTICAL %d files" % len(want_small) and rec["n_big_kept_on_tool"] == len(want_big)
            for rel in want_small:
                assert V.sha256_file(os.path.join(wv, rel)) == V.sha256_file(os.path.join(wt, rel)), rel
            for rel in want_big:
                assert not os.path.exists(os.path.join(wv, rel)), rel
            assert not os.path.exists(os.path.join(R.run_dir(sp, 1, wv), "sealed"))
            assert not os.listdir(os.path.join(wv, ".incoming"))                          # stage removed
            os.makedirs(os.path.join(wt, "outputs", "queue"), exist_ok=True)
            D.enqueue_push(rid, 1, wt)                   # S05-8: the pusher writes the big-file list (not training)
            D.write_bigfile_list(rid, wt)
            big = open(os.path.join(wt, "logs", "env", "bigfiles", rid + ".sha256")).read().splitlines()
            assert len(big) == len(want_big)
            out["push_bytes"] = rec["bytes_tar"]
            # push again (lost answer / retry): everything kept, still IDENTICAL
            rec2 = D.push_small(rid, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv), ssh_fn=ssh_fn, ws=wt)
            assert rec2["va"]["kept"] == len(want_small) and rec2["va"]["placed"] == 0
            # the run goes back to va (tool out): a later push is refused and places nothing
            Cv.complete(rid, "tool_gpu0", "tool_out", "x", wv, token=_tok(Cv, wv, rid))
            rep2 = "logs/data/checks/%s_20261203_020000.json" % sp["cond_name"]
            V.write_json(os.path.join(wt, rep2), {"late": 1})
            V.write_json(os.path.join(wt, "logs", "data", "cond_checks", "tool", sp["cond_name"] + ".json"),
                         {"ok": True, "report": rep2})
            try:
                D.push_small(rid, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv), ssh_fn=ssh_fn, ws=wt)
                raise AssertionError("push accepted for a run tool no longer holds")
            except RuntimeError as e:
                assert "not claimed by tool" in str(e), e
            assert not os.path.exists(os.path.join(wv, rep2))
            # an immutable file that differs on va is refused (claimed again for the check)
            with Cv.State(wv) as s_:
                s_["todo"].pop(rid, None)
                s_["done"].pop(rid, None)
                s_["claimed"][rid] = {"slot": "tool_gpu0", "host": "tool", "claim_ns": time.time_ns(), "stage": "clean",
                                      "stage_num": 0}
            os.chmod(os.path.join(R.run_dir(sp, 1, wv)), 0o755)
            pth = os.path.join(R.run_dir(sp, 1, wv), "checkpoints.json")
            os.chmod(pth, 0o644)
            V.write_json(pth, {"tampered": True})
            try:
                D.push_small(rid, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv), ssh_fn=ssh_fn, ws=wt)
                raise AssertionError("differing immutable file accepted")
            except RuntimeError as e:
                assert "differ" in str(e) and "nothing placed" in str(e), e
            assert not os.path.exists(os.path.join(wv, rep2))                       # atomic: the new report not placed
            assert V.read_json(pth) == {"tampered": True}
            # path safety: traversal, sealed, another run, unlisted file, symlink, stage outside .incoming
            other = R.make_run_id("fr1", [], 1, "fixed", "xhost")
            bad_paths = ["../evil.json", "/etc/x", os.path.join(base, "sealed", "test_metrics.json"),
                         os.path.join(base, "ns", "x.yml"), os.path.join(os.path.relpath(R.run_dir(R.parse_run_id(other), 1, wv),
                                                                                         wv), "status.json"),
                         "outputs/calibration/calibration.json", os.path.join(base, "status.json") + "/../../x"]
            for i, bp in enumerate(bad_paths):
                stg = os.path.join(".incoming", "bad_%d" % i)
                os.makedirs(os.path.join(wv, stg))
                open(os.path.join(wv, stg, "_push_sha256.txt"), "w").write("%s  %s\n" % ("0" * 64, bp))
                try:
                    Cv.accept_push(rid, stg, wv)
                    raise AssertionError("bad path accepted: %s" % bp)
                except RuntimeError as e:
                    assert "not allowed" in str(e), (bp, e)
            stg = os.path.join(".incoming", "extra")
            os.makedirs(os.path.join(wv, stg))
            open(os.path.join(wv, stg, "_push_sha256.txt"), "w").write("")
            open(os.path.join(wv, stg, "unlisted.json"), "w").write("{}")
            try:
                Cv.accept_push(rid, stg, wv)
                raise AssertionError("unlisted staged file accepted")
            except RuntimeError as e:
                assert "unlisted" in str(e), e
            stg = os.path.join(".incoming", "linkman")         # a symlinked manifest is never opened
            os.makedirs(os.path.join(wv, stg))
            os.symlink("/etc/hostname", os.path.join(wv, stg, "_push_sha256.txt"))
            try:
                Cv.accept_push(rid, stg, wv)
                raise AssertionError("symlinked manifest accepted")
            except RuntimeError as e:
                assert "symlink" in str(e), e
            stg = os.path.join(".incoming", "link")
            os.makedirs(os.path.join(wv, stg))
            open(os.path.join(wv, stg, "_push_sha256.txt"), "w").write("")
            os.symlink("/etc", os.path.join(wv, stg, "lnk"))
            try:
                Cv.accept_push(rid, stg, wv)
                raise AssertionError("symlink accepted")
            except RuntimeError as e:
                assert "symlink" in str(e), e
            for stg in ("outputs", ".incoming", os.path.join(".incoming", "..", "outputs")):
                try:
                    Cv.accept_push(rid, stg, wv)
                    raise AssertionError("stage outside .incoming accepted: %s" % stg)
                except RuntimeError as e:
                    assert "direct child of .incoming" in str(e), (stg, e)
            # S05-7: transient ssh failures are retried within the deadline; a refusal by va is final
            Cv.complete(rid, "tool_gpu0", "ok", None, wv, token=_tok(Cv, wv, rid)) if rid in V.read_json(Cv.state_path(wv))["claimed"] else None
            with Cv.State(wv) as s_:
                s_["done"].pop(rid, None)
                s_["claimed"][rid] = {"slot": "tool_gpu0", "host": "tool", "claim_ns": time.time_ns(), "stage": "clean",
                                      "stage_num": 0}
            V.write_json(pth, V.read_json(os.path.join(wt, os.path.relpath(pth, wv))))   # undo the tamper
            V.write_json(os.path.join(wt, "logs", "data", "cond_checks", "tool", sp["cond_name"] + ".json"),
                         {"ok": True, "report": rep1})
            fails, sleeps = [2], []

            def flaky(stage_, data_):
                if fails[0] > 0:
                    fails[0] -= 1
                    raise RuntimeError("staging on va failed rc=255: kex_exchange_identification: Connection closed")
                ssh_fn(stage_, data_)
            rec3 = D.push_small(rid, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv), ssh_fn=flaky, ws=wt,
                                sleep_fn=sleeps.append)
            assert rec3["verdict"].startswith("IDENTICAL") and len(rec3["transient_retries"]) == 2 and len(sleeps) == 2
            try:
                D.push_small(rid, rpc_fn=lambda a: (_ for _ in ()).throw(RuntimeError("rpc accept-push failed rc=1: x is not "
                                                                                      "claimed by tool")),
                             ssh_fn=ssh_fn, ws=wt, sleep_fn=sleeps.append)
                raise AssertionError("final refusal retried")
            except RuntimeError as e:
                assert "rc=1" in str(e) and len(sleeps) == 2, (e, sleeps)
            # one deadline for the whole push
            try:
                D.push_small(rid, timeout=0.5, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv),
                             ssh_fn=lambda st_, d_: time.sleep(0.6), ws=wt)
                raise AssertionError("deadline not enforced")
            except RuntimeError as e:
                assert "deadline" in str(e), e
            try:                                         # always transient -> retried until the deadline, then fails
                D.push_small(rid, timeout=0.3, rpc_fn=lambda a: Cv.accept_push(a[2], a[4], wv),
                             ssh_fn=lambda st_, d_: (_ for _ in ()).throw(RuntimeError("staging on va failed rc=255: x")),
                             ws=wt, sleep_fn=lambda t: time.sleep(min(t, 0.05)))
                raise AssertionError("deadline not enforced")
            except RuntimeError as e:
                assert "deadline" in str(e), e
        finally:
            V.make_writable_tree(wv)
            shutil.rmtree(wv)
    finally:
        V.make_writable_tree(wt)
        shutil.rmtree(wt)
    # (3) a tool run scored from small-push files == scored from the full run dir (check-clean + calibrate + crosshost)
    wf, wsml = fake_ws(), fake_ws()
    try:
        for w in (wf, wsml):
            for sc in R.SCENE_SHORT:
                for k in range(5):
                    for arm in R.ARMS:
                        fake_run(w, R.make_run_id(sc, [], k, arm), synth_tables(sc, lambda i, k=k: 0.85 + 0.002 * ((i + k) % 3)))
                    fake_run(w, R.make_run_id(sc, [], k, "fixed", "xhost"),
                             synth_tables(sc, lambda i, k=k: 0.85 + 0.002 * ((i + 2 * k) % 3)), host="tool")
        for r in xr:                                     # full: records + big files; small: only the selected files
            _tool_big_files(wf, r)
            _tool_big_files(wsml, r)
            keep = set(C.small_push_selection(r, wsml)["small"])
            for root in (R.run_dir(R.parse_run_id(r), 1, wsml), R.log_dir(R.parse_run_id(r), 1, wsml)):
                for dp, dns, fns in os.walk(root):
                    for fn in fns:
                        if os.path.relpath(os.path.join(dp, fn), wsml) not in keep:
                            os.remove(os.path.join(dp, fn))
        res = {}
        for w in (wf, wsml):
            cmd = lambda *a: subprocess.run([PY] + list(a) + ["--ws", w], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                            universal_newlines=True, stdin=subprocess.DEVNULL)
            for a in (("check-clean",), ("calibrate",), ("crosshost", "--scene", "fr1"), ("crosshost", "--scene", "fr3")):
                r = cmd(os.path.join(SCRIPTS, "s04_50_calibrate.py"), *a)
                assert r.returncode == 0, r.stdout
            # calibration_sha256 differs only through calibration.json's own creation time: compared by content instead
            strip = lambda d: {k: v for k, v in d.items() if k not in ("created", "checked", "time", "host", "scripts_sha256",
                                                                       "calibration_sha256")}
            res[w] = {f: strip(V.read_json(os.path.join(w, "outputs", f))) for f in ("crosshost_fr1.json", "crosshost_fr3.json")}
            res[w]["calibration"] = strip(V.read_json(RS.cal_paths(w)[0]))
            res[w].update({os.path.basename(f): strip(V.read_json(f)) for f in
                           sorted(glob.glob(os.path.join(w, "outputs", "check_clean", "*__xhost.json")))})
        diff = {f: [k for k in set(res[wf][f]) | set(res[wsml][f]) if res[wf][f].get(k) != res[wsml][f].get(k)]
                for f in res[wf] if res[wf][f] != res[wsml].get(f)}
        assert res[wf] == res[wsml] and len(res[wf]) == 13, (len(res[wf]), diff,
                                                              {f: {k: (str(res[wf][f].get(k))[:150], str(res[wsml][f].get(k))[:150])
                                                                   for k in ks} for f, ks in list(diff.items())[:2]})
        out["scored_equal_files"] = len(res[wf])
    finally:
        for w in (wf, wsml):
            V.make_writable_tree(w)
            shutil.rmtree(w)
    # (4) any stalled tool claim -> tool out; main run back to va (or done ok if its success was pushed); never a stop
    lvn = V.load_levels("fr1")["kinds"]["noise"]["levels"]
    noise = [R.make_run_id("fr1", [("noise", lv)], k, "fixed") for lv in lvn for k in (0, 1)]
    for pushed_ok in (False, True):
        w = fake_ws()
        try:
            Cw = mini_state(w, [(r, "coarse") for r in noise])
            rid, _ = Cw.claim("tool_gpu0", w)
            if pushed_ok:
                fake_run(w, rid, synth_tables("fr1", lambda i: 0.85), host="tool")
            st = V.read_json(Cw.state_path(w))
            late = st["claimed"][rid]["claim_ns"] + int((Cw.TOOL_ONLY_LEASE_FRACTION * 3600 + 1) * 1e9)
            assert Cw.stall_check(st, late + int(3600e9)) is None                     # never the stop rule
            assert "tool-only stall" in Cw.handle_tool_stall(w, late)
            st = V.read_json(Cw.state_path(w))
            assert not st["stop"] and not st.get("tool_out") and rid not in st["claimed"]   # S05-8: per run only
            if pushed_ok:
                assert st["done"][rid]["outcome"] == "ok"
            else:
                assert st["todo"][rid]["va_only"] is True and Cw.claim("va_gpu6", w)[0] == rid
        finally:
            V.make_writable_tree(w)
            shutil.rmtree(w)
    # (5) re-entry: refs back (a ref with a successful attempt on va reused), cross-host reset, heartbeat, gate re-check
    w = fake_ws()
    try:
        Cw = mini_state(w, [(r, "clean") for r in xr] + [(r, "coarse") for r in noise], xpass={"fr1": True, "fr3": True})
        fake_run(w, xr[0], synth_tables("fr1", lambda i: 0.85), host="tool")
        Cw.mark_tool_out("test out", w)
        with Cw.State(w) as s_:                          # the pre-O13 state: tool-only refs dropped as 'skip'
            for r in xr:
                s_["todo"].pop(r, None)
                s_["done"][r] = {"outcome": "skip", "slot": "tool_gpu0", "time": "t", "detail": "tool unavailable"}
            s_["fired"]["crosshost"] = {"fr1": False, "fr3": False}
            s_["tool_seen_ns"] = 1
        m = Cw.tool_reenter("O8 test", w)
        st = V.read_json(Cw.state_path(w))
        assert m["refs_reused"] == [xr[0]] and sorted(m["refs_back"]) == sorted(xr[1:])
        assert st["done"][xr[0]]["outcome"] == "ok" and all(r in st["todo"] for r in xr[1:])
        assert st["fired"]["crosshost"] == {"fr1": None, "fr3": None} and not st["tool_out"] and st["tool_seen_ns"] > 1
        rid, why = Cw.claim("tool_gpu0", w, gate={"free": 100.0, "footprint": 0.5})
        st = V.read_json(Cw.state_path(w))
        assert rid in xr[1:] and st["tool_gate"]["0"]["n"] == 9, (rid, why, st.get("tool_gate"))
        assert Cw.claim("va_gpu6", w)[0] in noise                                    # va unaffected
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (6) tool_loop (S05-8, O13): a finished run is never held back by its push; a check-failure stop stays a stop
    calls, queued = [], []

    def rpc(args):
        calls.append(args)
        return {"run_id": noise[0], "why": "claimed"} if args[0] == "claim" else {"ok": True, "stop": None}
    D.tool_loop(rpc, lambda r: ("stop", "check failure in attempt 1 (plan §8.5: stop and report)"),
                lambda r, a, **k: queued.append(r), lambda: len(calls) >= 2, lambda m: None, lambda t: None,
                attempt_fn=lambda r: 1)
    assert calls[1][calls[1].index("--outcome") + 1] == "stop" and "--pending-push" in calls[1] and queued == [noise[0]]
    return out


@test
def t36_record_only_auto_retry_and_resume():
    """S05-5 (O9): a check failure of record-completeness items only (TB 'Train Total' / camera-opt stats missing at the
    final step, pipeline exit 0, all other checks passed) is retried once automatically with the attempt excluded; a
    second one, or any other check failure, stops; resume lifts a stop after an orchestrator decision"""
    import v2_campaign as C
    out = {}
    good = {"ok": False, "failure_category": "check", "pipeline_exit": 0, "failed_checks": ["tb_train_total_present"]}
    assert Q.record_only_failure(good)
    assert Q.record_only_failure(dict(good, failed_checks=["tb_train_total_present", "tb_camera_opt_stats_present"]))
    for bad in (dict(good, pipeline_exit=1), dict(good, failed_checks=["tb_train_total_present", "input_hash_unchanged"]),
                dict(good, failed_checks=[]), dict(good, failure_category="other"), dict(good, ok=True),
                dict(good, failed_checks=["tb_present_and_loss_finite"]), dict(good, failed_checks=["eval_ok"])):
        assert not Q.record_only_failure(bad), bad
    lv = V.load_levels("fr1")["kinds"]["noise"]["levels"][0]
    rid = R.make_run_id("fr1", [("noise", lv)], 0, "fixed")

    def run_seq(ws, seq):
        calls = []

        def run(spec, slot, att):
            st = dict(seq[len(calls)], run_id=rid, attempt=att)
            calls.append(att)
            d = R.run_dir(spec, att, ws)
            os.makedirs(d, exist_ok=True)
            V.write_json(os.path.join(d, "status.json"), st)
            return st
        hooks = {"make": lambda sp: (True, ""), "input_hash": lambda sp: None, "known_hashes": lambda sp: {},
                 "free": lambda: 100.0, "run": run, "partner_ok": lambda sp: True}
        return Q.process_run(rid, "va_gpu6", "va", hooks, ws), calls
    okst = {"ok": True, "failure_category": None, "pipeline_exit": 0, "failed_checks": []}
    other = dict(good, failed_checks=["input_hash_unchanged"])
    for name, seq, want, n_excl in (("retry_ok", [good, okst], ("ok", "attempt 2"), 1),
                                    ("retry_same", [good, good], ("stop", "check failure in attempt 2"), 1),
                                    ("other_check", [other], ("stop", "check failure in attempt 1"), 0),
                                    ("retry_then_other", [good, other], ("stop", "check failure in attempt 2"), 1)):
        ws = fake_ws()
        try:
            (res, det), calls = run_seq(ws, seq)
            assert res == want[0] and str(det).startswith(want[1]), (name, res, det)
            ex = Q.excluded_attempts(ws)
            assert len(ex) == n_excl and all(x["attempt"] == 1 and x["reason"].startswith(Q.AUTO_RETRY_REASON) for x in ex)
            if n_excl:                                     # S05-5: the marker travels with the attempt dir
                assert os.path.exists(os.path.join(R.run_dir(R.parse_run_id(rid), 1, ws), RS.EXCLUDED_MARKER))
            if res == "ok":
                assert RS.final_attempt(R.parse_run_id(rid), ws) == 2
                os.remove(RS.outp(ws, "excluded_attempts.json"))   # tool-like workspace on va: markers only
                assert RS.excluded_set(R.parse_run_id(rid), ws) == {1} and Q.counted_attempts(R.parse_run_id(rid), ws) == [2]
                assert Q.auto_retried(rid, ws) and RS.final_attempt(R.parse_run_id(rid), ws) == 2
            if name == "retry_same":                   # restart after the stop: still a stop, never a third attempt
                (res2, det2), calls2 = run_seq(ws, [okst])
                assert res2 == "stop" and not calls2, (res2, det2)
            out[name] = res
        finally:
            V.make_writable_tree(ws)
            shutil.rmtree(ws)
    # crash/restart after a record-only status but before its exclusion: the retry is taken at the next process_run
    for name, pre, seq, want in (("restart_retry", [good], [okst], ("ok", "attempt 2")),
                                 ("restart_used", [good, good], [okst], ("stop", "earlier attempt failed a check")),
                                 ("restart_other", [other], [okst], ("stop", "earlier attempt failed a check"))):
        ws = fake_ws()
        try:
            for i, stp in enumerate(pre, 1):
                d = R.run_dir(R.parse_run_id(rid), i, ws)
                os.makedirs(d, exist_ok=True)
                V.write_json(os.path.join(d, "status.json"), dict(stp, run_id=rid, attempt=i))
                if name == "restart_used" and i == 1:
                    Q.exclude_attempt(rid, 1, Q.AUTO_RETRY_REASON + ": x", ws)
            (res, det), calls = run_seq(ws, seq)
            assert res == want[0] and str(det).startswith(want[1]), (name, res, det)
            out[name] = res
        finally:
            V.make_writable_tree(ws)
            shutil.rmtree(ws)
    ws = fake_ws()                                       # exclude_attempt is idempotent
    try:
        assert Q.exclude_attempt(rid, 1, "x", ws) and not Q.exclude_attempt(rid, 1, "y", ws)
        assert len(Q.excluded_attempts(ws)) == 1
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    # resume: lifts a stop (refused while claims are held / when not stopped); re-run only for a record-only failure
    for st_kind in ("record_only", "other"):
        ws = fake_ws()
        try:
            Cw = mini_state(ws, [(rid, "coarse")])
            try:
                Cw.resume("r", "O-test", ws=ws)
                raise AssertionError("resume of a running campaign accepted")
            except RuntimeError as e:
                assert "not stopped" in str(e)
            r_, _ = Cw.claim("va_gpu7", ws)
            write_status(ws, rid, 1, False, cat="check")
            V.write_json(os.path.join(R.run_dir(R.parse_run_id(rid), 1, ws), "status.json"),
                         good if st_kind == "record_only" else other)
            Cw.complete(rid, "va_gpu7", "stop", "check failure in attempt 1 (plan §8.5: stop and report)", ws)
            st = V.read_json(Cw.state_path(ws))
            assert st["stop"]
            if st_kind == "other":
                try:
                    Cw.resume("r", "O-test", rerun=rid, ws=ws)
                    raise AssertionError("re-run of a non-record check failure accepted")
                except RuntimeError as e:
                    assert "not a record-completeness-only failure" in str(e), e
                assert V.read_json(Cw.state_path(ws))["stop"]
                continue
            rec = Cw.resume("flake", "O-test", rerun=rid, ws=ws)
            assert Q.auto_retried(rid, ws)                   # resume consumed the one record retry
            st = V.read_json(Cw.state_path(ws))
            assert not st["stop"] and rid in st["todo"] and rid not in st["done"] and st["todo"][rid]["stage"] == 1
            assert rec["rerun"]["excluded_attempt"] == 1 and st["resumes"][-1]["previous_stop"]
            assert Q.counted_attempts(R.parse_run_id(rid), ws) == [] and Q.next_attempt(R.parse_run_id(rid), ws) == 2
            assert Cw.claim("va_gpu6", ws)[0] == rid
            (res, det), calls = run_seq(ws, [good])          # the resumed attempt fails the same way -> stop, no 3rd
            assert res == "stop" and calls == [2], (res, det, calls)
            Cw.complete(rid, "va_gpu6", "stop", det, ws)
            try:
                Cw.resume("again", "O-test", rerun=rid, ws=ws)
                raise AssertionError("second record retry by resume accepted")
            except RuntimeError as e:
                assert "already used" in str(e), e
            out["resume"] = True
        finally:
            V.make_writable_tree(ws)
            shutil.rmtree(ws)
    return out


@test
def t37_code_deploy_guard():
    """S05-6 (O10): the driver-side fingerprint equals s04_78's 'list sha256'; claims refuse undeployed code (va: stop,
    tool: leaves); the drained check refuses while a campaign runs, holds claims or a lock is held"""
    import v2_campaign as C
    sys.path.insert(0, os.path.dirname(HERE))
    import s04_71_campaign as D
    out = {}
    ws_real = os.path.dirname(SCRIPTS)
    sh = subprocess.run(["bash", "-c", "cd %s && find scripts -type d -name __pycache__ -prune -o -type f \\( -name '*.py' -o "
                         "-name '*.sh' -o -name '*.yml' \\) -print | LC_ALL=C sort | xargs -d '\\n' sha256sum | sha256sum | "
                         "cut -d' ' -f1" % ws_real], stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
    fpv, n = C.code_fingerprint(ws_real)
    assert fpv == sh and n > 40, (fpv, sh, n)
    out["n_files"] = n
    ws = fake_ws()
    try:
        os.makedirs(os.path.join(ws, "scripts", "tests", "__pycache__"))
        for rel, b in (("scripts/a.py", "x=1\n"), ("scripts/b.sh", "echo\n"), ("scripts/tests/c.py", "y=2\n"),
                       ("scripts/tests/__pycache__/c.pyc", "zz"), ("scripts/readme.txt", "t")):
            open(os.path.join(ws, rel), "w").write(b)
        os.makedirs(os.path.join(ws, "scripts", "x", "__pycache__"))           # edge cases vs the bash listing
        open(os.path.join(ws, "scripts", "x", "__pycache__", "d.py"), "w").write("no")
        os.symlink(os.path.join(ws, "scripts", "a.py"), os.path.join(ws, "scripts", "link.py"))
        open(os.path.join(ws, "scripts", "Z_upper.py"), "w").write("u")
        bash_fp = lambda w_: subprocess.run(["bash", "-c", "cd %s && find scripts -type d -name __pycache__ -prune -o -type f "
                                             "\\( -name '*.py' -o -name '*.sh' -o -name '*.yml' \\) -print | LC_ALL=C sort | "
                                             "xargs -d '\\n' sha256sum | sha256sum | cut -d' ' -f1" % w_],
                                            stdout=subprocess.PIPE, universal_newlines=True).stdout.strip()
        assert C.code_fingerprint(ws)[0] == bash_fp(ws) and C.code_fingerprint(ws)[1] == 4, (C.code_fingerprint(ws), bash_fp(ws))
        ok, why = C.code_deployed_ok(ws)
        assert not ok and "no logs/env/code_deployed.json" in why
        os.makedirs(os.path.join(ws, "logs", "env"), exist_ok=True)
        V.write_json(os.path.join(ws, "logs", "env", "code_deployed.json"), {"list_sha256": C.code_fingerprint(ws)[0]})
        assert C.code_deployed_ok(ws)[0] and C.code_fingerprint(ws)[1] == 4
        Cw = mini_state(ws, [(R.make_run_id("fr1", [], 0, "fixed"), "clean"), (R.make_run_id("fr1", [], 1, "fixed"), "clean")])
        assert D.guarded_claim("va_gpu6", ws)[0] == R.make_run_id("fr1", [], 0, "fixed")
        open(os.path.join(ws, "scripts", "a.py"), "w").write("x=2\n")            # code changed without a deploy
        rid, why = D.guarded_claim("va_gpu7", ws)
        st = V.read_json(Cw.state_path(ws))
        assert rid is None and st["stop"] and "S05-6" in st["stop"]["reason"], (rid, why, st["stop"])
        calls = []
        open(os.path.join(ws, "scripts", "bad\\name.py"), "w").write("b")        # unsafe names are never deployable
        try:
            C.code_fingerprint(ws)
            raise AssertionError("unsafe file name accepted")
        except ValueError:
            pass
        assert not C.code_deployed_ok(ws)[0]
        os.remove(os.path.join(ws, "scripts", "bad\\name.py"))
        r = D.tool_loop(lambda a: calls.append(a) or {"run_id": None, "why": "idle"}, None, None, lambda: False,
                        lambda m: None, lambda t: None, code_ok_fn=lambda: C.code_deployed_ok(ws), attempt_fn=lambda r: None)
        assert r.startswith("code mismatch") and not calls, (r, calls)
        # drained check: stopped campaign without claims or locks = drained; running / claims / held lock = not drained
        chk = lambda: subprocess.run(["bash", os.path.join(SCRIPTS, "s04_79_drained_check.sh"), ws], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, universal_newlines=True)
        r1 = chk()                                       # stopped (code mismatch) but the va_gpu6 claim is still held
        assert r1.returncode == 1 and "claims held" in r1.stdout, r1.stdout
        with Cw.State(ws) as s_:
            s_["claimed"] = {}
        r2 = chk()
        assert r2.returncode == 0 and "DRAINED" in r2.stdout, r2.stdout
        with Cw.State(ws) as s_:
            stop_ = s_["stop"]
            s_["stop"] = None
        r3 = chk()
        assert r3.returncode == 1 and "neither stopped nor ended" in r3.stdout, r3.stdout
        with Cw.State(ws) as s_:
            s_["stop"] = stop_
        open(os.path.join(ws, ".slot_va_gpu6.lock"), "w").close()
        lk = Q.FileLock(os.path.join(ws, ".slot_va_gpu6.lock"))
        assert lk.acquire()
        try:
            r4 = chk()
            assert r4.returncode == 1 and "lock held: .slot_va_gpu6.lock" in r4.stdout, r4.stdout
        finally:
            lk.release()
        r5 = chk()
        assert r5.returncode == 0, r5.stdout
        out["drained_check"] = "ok"
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return out


@test
def t38_tool_async_push_duplicates_and_readmission():
    """S05-8 (O13): tool runs finish as 'records pending' (feeds wait, va never does); va duplicates after 30 min (attempts
    from 101), whichever lands first is used, the other excluded ('tool push latency'); tool out only for unreachable
    > 2 h (automatic re-admission), disk running gate (automatic when disk is OK) or 3 consecutive failures (orchestrator)"""
    import v2_campaign as C
    sys.path.insert(0, os.path.dirname(HERE))
    import s04_71_campaign as D
    out = {}
    lvn = V.load_levels("fr1")["kinds"]["noise"]["levels"]
    noise = [R.make_run_id("fr1", [("noise", lv)], k, "fixed") for lv in lvn for k in (0, 1)]
    xr = [R.make_run_id("fr3", [], k, "fixed", "xhost") for k in range(5)]

    def pend(Cw, w, rid, outcome="ok", att=1, age_s=0):
        with Cw.State(w) as s_:                          # padding so that the tail rule lets tool take rid
            for r in noise[2:]:
                Cw._add(s_, r, "joint", "padding")
        r_, _ = Cw.claim("tool_gpu0", w)
        assert r_ == rid, (r_, rid)
        with Cw.State(w) as s_:
            for r in noise[2:]:
                s_["todo"].pop(r, None)
        Cw.complete(rid, "tool_gpu0", outcome, "attempt %d" % att, w, pending=True, attempt=att, token=_tok(Cw, w, rid))
        if age_s:
            with Cw.State(w) as s_:
                s_["pushing"][rid]["since_ns"] -= int(age_s * 1e9)
    # (1) pending -> not final; accept finalizes; idempotent replay of the completion
    w = fake_ws()
    try:
        Cw = mini_state(w, [(noise[0], "coarse")])
        pend(Cw, w, noise[0])
        st = V.read_json(Cw.state_path(w))
        assert noise[0] in st["pushing"] and noise[0] not in st["done"] and not st["claimed"]
        assert not Cw._final(st, noise[0])                                   # densify / joint feeds wait
        Cw.complete(noise[0], "tool_gpu0", "ok", "attempt 1", w, pending=True, attempt=1, token=_tok(Cw, w, noise[0]))   # replay: no error
        assert Cw.enqueue_va_duplicates(w) == []                              # < 30 min: no duplicate
        fake_run(w, noise[0], synth_tables("fr1", lambda i: 0.85), host="tool")   # the records arrive …
        stg = os.path.join(".incoming", "t1")
        os.makedirs(os.path.join(w, stg))
        open(os.path.join(w, stg, "_push_sha256.txt"), "w").write("")
        stg0 = os.path.join(".incoming", "t0")
        os.makedirs(os.path.join(w, stg0))
        open(os.path.join(w, stg0, "_push_sha256.txt"), "w").write("")
        r0 = Cw.accept_push(noise[0], stg0, w)                               # a tokenless (legacy) push: records only
        assert r0["finalized"].startswith("records only") and noise[0] in V.read_json(Cw.state_path(w))["pushing"]
        res = Cw.accept_push(noise[0], stg, w, token=st["pushing"][noise[0]]["token"])   # … va accepts the push
        st = V.read_json(Cw.state_path(w))
        assert res["finalized"] == "ok" and st["done"][noise[0]]["pushed"] and not st["pushing"]
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (2) duplicate wins: pending > 30 min -> va duplicate (attempt 101) ok first; the late tool push is refused
    w = fake_ws()
    try:
        Cw = mini_state(w, [(noise[0], "coarse")])
        pend(Cw, w, noise[0], age_s=Cw.DUP_AFTER_S + 1)
        assert Cw.enqueue_va_duplicates(w) == [noise[0]] and Cw.enqueue_va_duplicates(w) == []   # once
        r_, _ = Cw.claim("va_gpu6", w)
        st = V.read_json(Cw.state_path(w))
        assert r_ == noise[0] and st["claimed"][r_]["dup_of"]["tool_attempt"] == 1
        calls = []

        def run(spec, slot, att):                                         # the real process_run with the floor
            calls.append(att)
            d = R.run_dir(spec, att, w)
            os.makedirs(d, exist_ok=True)
            st_ = {"ok": True, "failure_category": None, "pipeline_exit": 0, "failed_checks": []}
            V.write_json(os.path.join(d, "status.json"), st_)
            return st_
        hooks = {"make": lambda sp: (True, ""), "input_hash": lambda sp: None, "known_hashes": lambda sp: {},
                 "free": lambda: 100.0, "run": run, "partner_ok": lambda sp: True,
                 "attempt_floor": lambda sp: Cw.DUP_ATTEMPT_BASE}
        res = Q.process_run(noise[0], "va_gpu6", "va", hooks, w)
        assert res == ("ok", "attempt 101") and calls == [101], (res, calls)
        Cw.complete(noise[0], "va_gpu6", *res, ws=w)
        st = V.read_json(Cw.state_path(w))
        assert st["done"][noise[0]]["slot"] == "va_gpu6" and noise[0] in st["superseded"] and not st["pushing"]
        stg = os.path.join(".incoming", "t2")
        os.makedirs(os.path.join(w, stg))
        open(os.path.join(w, stg, "_push_sha256.txt"), "w").write("")
        try:
            Cw.accept_push(noise[0], stg, w)
            raise AssertionError("late tool push accepted after the duplicate won")
        except RuntimeError as e:
            assert "superseded" in str(e), e
        # the tool-side pusher: superseded -> tool attempt excluded locally, job removed
        wt = fake_ws()
        try:
            os.makedirs(os.path.join(wt, "outputs", "queue"), exist_ok=True)
            D.enqueue_push(noise[0], 1, wt)
            excl = []

            def push_ref(r, t=None, j=None):
                raise RuntimeError("rpc accept-push failed rc=1: %s superseded by a va duplicate" % r)
            n = D.pusher_pass(push_ref, lambda r, a, why: excl.append((r, a, why)), lambda m: None, ws=wt)
            assert n == 0 and excl and excl[0][:2] == (noise[0], 1) and "tool push latency" in excl[0][2]
        finally:
            V.make_writable_tree(wt)
            shutil.rmtree(wt)
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (3) tool lands first while the duplicate runs: the duplicate's attempt is excluded; a queued duplicate is dropped
    for dup_started in (True, False):
        w = fake_ws()
        try:
            Cw = mini_state(w, [(noise[0], "coarse")])
            pend(Cw, w, noise[0], age_s=Cw.DUP_AFTER_S + 1)
            Cw.enqueue_va_duplicates(w)
            if dup_started:
                assert Cw.claim("va_gpu6", w)[0] == noise[0]
            fake_run(w, noise[0], synth_tables("fr1", lambda i: 0.85), host="tool")
            stg = os.path.join(".incoming", "t3")
            os.makedirs(os.path.join(w, stg))
            open(os.path.join(w, stg, "_push_sha256.txt"), "w").write("")
            Cw.accept_push(noise[0], stg, w, token=V.read_json(Cw.state_path(w))["pushing"][noise[0]]["token"])
            st = V.read_json(Cw.state_path(w))
            assert st["done"][noise[0]]["slot"] == "tool_gpu0" and (noise[0] in st["claimed"]) == dup_started
            assert noise[0] not in st["todo"]
            if dup_started:
                d = R.run_dir(R.parse_run_id(noise[0]), 101, w)
                os.makedirs(d, exist_ok=True)
                V.write_json(os.path.join(d, "status.json"), {"ok": True})
                Cw.complete(noise[0], "va_gpu6", "ok", "attempt 101", w)
                st = V.read_json(Cw.state_path(w))
                assert st["done"][noise[0]]["slot"] == "tool_gpu0" and 101 in RS.excluded_set(R.parse_run_id(noise[0]), w)
                assert RS.final_attempt(R.parse_run_id(noise[0]), w) == 1
        finally:
            V.make_writable_tree(w)
            shutil.rmtree(w)
    # (4) a failed duplicate: excluded, tool records still pending; a check-failure duplicate stops as usual
    w = fake_ws()
    try:
        Cw = mini_state(w, [(noise[0], "coarse")])
        pend(Cw, w, noise[0], age_s=Cw.DUP_AFTER_S + 1)
        Cw.enqueue_va_duplicates(w)
        Cw.claim("va_gpu6", w)
        write_status(ws=w, rid=noise[0], att=101, ok=False, cat="other")
        Cw.complete(noise[0], "va_gpu6", "failed", ["other", "other"], w)
        st = V.read_json(Cw.state_path(w))
        assert noise[0] in st["pushing"] and noise[0] not in st["done"] and not st["stop"]
        assert 101 in RS.excluded_set(R.parse_run_id(noise[0]), w) and Cw.enqueue_va_duplicates(w) == []
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (5) tool out kinds: unreachable > 2 h (automatic re-admission on the next claim), disk, 3 consecutive failures
    w = fake_ws()
    try:
        Cw = mini_state(w, [(r, "clean") for r in xr] + [(r, "coarse") for r in noise], xpass={"fr1": True, "fr3": True})
        with Cw.State(w) as s_:
            s_["tool_seen_ns"] = 1
        assert Cw.stall_check(V.read_json(Cw.state_path(w)), 1 + int((Cw.TOOL_UNREACHABLE_S + 1) * 1e9)) is None
        Cw.handle_tool_stall(w, 1 + int((Cw.TOOL_UNREACHABLE_S + 1) * 1e9))
        st = V.read_json(Cw.state_path(w))
        assert st["tool_out"]["kind"] == "unreachable" and all(r in st["todo"] for r in xr)     # refs wait
        assert Cw.claim("va_gpu6", w)[0] in noise
        r_, why = Cw.claim("tool_gpu0", w)
        st = V.read_json(Cw.state_path(w))
        assert r_ == xr[0] and not st["tool_out"] and st["tool_readmits"], (r_, why)
        Cw.complete(r_, "tool_gpu0", "tool_out", "free disk < 30 GB (plan §8.4 running gate)", w, token=_tok(Cw, w, r_))
        assert V.read_json(Cw.state_path(w))["tool_out"]["kind"] == "disk"
        assert Cw.claim("tool_gpu0", w, gate={"free": 29.0, "footprint": 0.5})[1].startswith("tool_out")
        r_, why = Cw.claim("tool_gpu0", w, gate={"free": 100.0, "footprint": 0.5})
        assert r_ is not None and not V.read_json(Cw.state_path(w))["tool_out"], why
        Cw.complete(r_, "tool_gpu0", "failed", ["other", "other"], w, pending=True, attempt=2, token=_tok(Cw, w, r_))
        for i in range(2):
            r_, _ = Cw.claim("tool_gpu0", w)
            Cw.complete(r_, "tool_gpu0", "failed", ["other", "other"], w, pending=True, attempt=2, token=_tok(Cw, w, r_))
        st = V.read_json(Cw.state_path(w))
        assert st["tool_out"]["kind"] == "failures" and st["tool_consec_fail"] == 3
        assert Cw.claim("tool_gpu0", w, gate={"free": 100.0, "footprint": 0.5})[1].startswith("tool_out")   # manual
        Cw.tool_reenter("orchestrator clears", w)
        st = V.read_json(Cw.state_path(w))
        assert not st["tool_out"] and st["tool_consec_fail"] == 0
        out["kinds"] = ["unreachable", "disk", "failures"]
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    def stage_empty(w, name):
        stg = os.path.join(".incoming", name)
        os.makedirs(os.path.join(w, stg))
        open(os.path.join(w, stg, "_push_sha256.txt"), "w").write("")
        return stg

    def stage_run(w, wt, rid, name):                    # a staged push with the attempt dir of rid (from wt)
        sel = Cw.small_push_selection(rid, wt)
        stg = os.path.join(".incoming", name)
        lines = []
        for rel in sel["small"]:
            os.makedirs(os.path.dirname(os.path.join(w, stg, rel)), exist_ok=True)
            shutil.copy(os.path.join(wt, rel), os.path.join(w, stg, rel))
            lines.append("%s  %s\n" % (V.sha256_file(os.path.join(wt, rel)), rel))
        open(os.path.join(w, stg, "_push_sha256.txt"), "w").write("".join(lines))
        return stg
    # (7) push before report: receipt joined by the completion; completion replay after finalization
    w, wt = fake_ws(), fake_ws()
    try:
        Cw = mini_state(w, [(noise[0], "coarse")] + [(r, "joint") for r in noise[2:]])
        assert Cw.claim("tool_gpu0", w)[0] == noise[0]
        fake_run(wt, noise[0], synth_tables("fr1", lambda i: 0.85), host="tool")
        tok = V.read_json(Cw.state_path(w))["claimed"][noise[0]]["token"]
        res = Cw.accept_push(noise[0], stage_run(w, wt, noise[0], "r1"), w, outcome="ok", detail="attempt 1", attempt=1,
                             token=tok)
        st = V.read_json(Cw.state_path(w))
        assert res["finalized"] == "receipt" and st["push_receipts"][noise[0]]["attempt"] == 1 and noise[0] in st["claimed"]
        Cw.complete(noise[0], "tool_gpu0", "ok", "attempt 1", w, pending=True, attempt=1, token=tok)
        st = V.read_json(Cw.state_path(w))
        assert st["done"][noise[0]]["pushed"] and not st.get("pushing") and not st["push_receipts"]
        Cw.complete(noise[0], "tool_gpu0", "ok", "attempt 1", w, pending=True, attempt=1, token=tok)   # replay ok
        # generations: a receipt for another attempt than the newest pushed one is not recorded; a new tool claim of
        # the run drops an old receipt; one push job per (run, attempt)
        with Cw.State(w) as s_:
            s_["done"].pop(noise[0])
            Cw._add(s_, noise[0], "coarse", "again")
        assert Cw.claim("tool_gpu0", w)[0] == noise[0]
        tok2 = V.read_json(Cw.state_path(w))["claimed"][noise[0]]["token"]
        r2 = Cw.accept_push(noise[0], stage_run(w, wt, noise[0], "r2"), w, outcome="ok", detail="x", attempt=2, token=tok2)
        assert r2["finalized"].startswith("records only") and not V.read_json(Cw.state_path(w)).get("push_receipts")
        r3 = Cw.accept_push(noise[0], stage_run(w, wt, noise[0], "r3"), w, outcome="ok", detail="x", attempt=1, token=tok)
        assert r3["finalized"].startswith("records only")                     # an older generation's job: no receipt
        for args in (dict(pending=True, attempt=1), dict()):                 # an older generation's completion is refused
            try:
                Cw.complete(noise[0], "tool_gpu0", "ok", "x", w, token=tok, **args)
                raise AssertionError("stale completion accepted")
            except RuntimeError as e:
                assert "another claim generation" in str(e), e
        assert noise[0] in V.read_json(Cw.state_path(w))["claimed"]
        with Cw.State(w) as s_:
            s_["push_receipts"] = {noise[0]: {"attempt": 1, "outcome": "ok", "token": tok}}
        assert Cw.recover("tool", w) == [noise[0]]          # receipt of another generation: requeued, not finalized
        os.makedirs(os.path.join(wt, "outputs", "queue"), exist_ok=True)
        D.enqueue_push(noise[0], 1, wt)
        D.enqueue_push(noise[0], 2, wt)
        assert D.push_jobs(wt) == [noise[0] + "__a1__notoken.json", noise[0] + "__a2__notoken.json"]
        D.enqueue_push(noise[0], 2, wt, token="tool_gpu0-9")   # same attempt, new generation: own job
        assert len(D.push_jobs(wt)) == 3
    finally:
        for x in (w, wt):
            V.make_writable_tree(x)
            shutil.rmtree(x)
    # (8) failed tool candidate vs duplicate: duplicate ok -> used, tool attempt excluded on va; duplicate failed ->
    # tool's failure final. Tool ok while the duplicate runs -> duplicate attempts excluded in advance (feeds never
    # read them, even before it ends); recover drops a duplicate whose tool result is final. Duplicate stop -> stop.
    for case in ("dup_ok", "dup_failed", "tool_ok_first", "dup_stop"):
        w, wt = fake_ws(), fake_ws()
        try:
            Cw = mini_state(w, [(noise[0], "coarse")])
            pend(Cw, w, noise[0], outcome="ok" if case == "tool_ok_first" else "failed", age_s=Cw.DUP_AFTER_S + 1)
            Cw.enqueue_va_duplicates(w)
            assert Cw.claim("va_gpu6", w)[0] == noise[0]
            fake_run(wt, noise[0], synth_tables("fr1", lambda i: 0.85), host="tool")
            if case != "tool_ok_first":
                V.write_json(os.path.join(R.run_dir(R.parse_run_id(noise[0]), 1, wt), "status.json"),
                             {"ok": False, "failure_category": "other"})
            res = Cw.accept_push(noise[0], stage_run(w, wt, noise[0], "c"), w,
                                 token=V.read_json(Cw.state_path(w))["pushing"][noise[0]]["token"])
            st = V.read_json(Cw.state_path(w))
            sp0 = R.parse_run_id(noise[0])
            d101 = R.run_dir(sp0, 101, w)
            os.makedirs(d101, exist_ok=True)
            if case == "tool_ok_first":
                assert res["finalized"] == "ok" and st["done"][noise[0]]["slot"] == "tool_gpu0"
                V.write_json(os.path.join(d101, "status.json"), {"ok": True})
                assert RS.final_attempt(sp0, w) == 1 and 101 in RS.excluded_set(sp0, w)    # already excluded
                with Cw.State(w) as s_:                    # the va driver crashes here; recover drops the duplicate
                    pass
                assert Cw.recover("va", w) == [noise[0]] and noise[0] not in V.read_json(Cw.state_path(w))["todo"]
                continue
            assert res["finalized"] == "candidate" and st["pushing"][noise[0]]["records_placed"]
            if case == "dup_ok":
                V.write_json(os.path.join(d101, "status.json"), {"ok": True})
                Cw.complete(noise[0], "va_gpu6", "ok", "attempt 101", w)
                st = V.read_json(Cw.state_path(w))
                assert st["done"][noise[0]]["slot"] == "va_gpu6" and 1 in RS.excluded_set(sp0, w)
                assert RS.final_attempt(sp0, w) == 101 and not st["pushing"]
            elif case == "dup_failed":
                V.write_json(os.path.join(d101, "status.json"), {"ok": False, "failure_category": "other"})
                Cw.complete(noise[0], "va_gpu6", "failed", ["other"], w)
                st = V.read_json(Cw.state_path(w))
                assert st["done"][noise[0]]["slot"] == "tool_gpu0" and st["done"][noise[0]]["outcome"] == "failed"
                assert 101 in RS.excluded_set(sp0, w) and not st["pushing"]
            else:
                V.write_json(os.path.join(d101, "status.json"), {"ok": False, "failure_category": "check"})
                Cw.complete(noise[0], "va_gpu6", "stop", "check failure in attempt 101", w)
                st = V.read_json(Cw.state_path(w))
                assert st["stop"] and st["done"][noise[0]]["outcome"] == "stop" and not st["pushing"]
                assert noise[0] in st["superseded"]
                try:
                    Cw.accept_push(noise[0], stage_empty(w, "late"), w)
                    raise AssertionError("late push accepted after a duplicate stop")
                except RuntimeError as e:
                    assert "superseded" in str(e), e
        finally:
            for x in (w, wt):
                V.make_writable_tree(x)
                shutil.rmtree(x)
    # (9) campaign end with only tool-only runs while tool cannot take them: skipped, queued pushes superseded
    w = fake_ws()
    try:
        Cw = mini_state(w, [(xr[0], "clean")])
        with Cw.State(w) as s_:
            s_["fired"]["densify"] = {"%s/%s" % (sc, k): [] for sc in R.SCENE_SHORT for k in V.KINDS}
            s_["fired"]["joint"] = True
            s_["pushing"] = {xr[1]: {"slot": "tool_gpu0", "outcome": "ok", "detail": "", "attempt": 1, "since": "t",
                                     "since_ns": 1, "stage_num": 0, "stage": "clean"}}
            s_["tool_out"] = {"reason": "test", "kind": "failures", "time": "t"}
        Cw.feed(w, hooks={"check_clean": lambda: True, "calibrate": None, "crosshost": lambda sc: False,
                          "plan_densify": None, "plan_joint": None})
        st = V.read_json(Cw.state_path(w))
        assert st["ended"] and st["done"][xr[0]]["outcome"] == "skip" and xr[1] in st["superseded"], st.get("ended")
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (10) a lost completion report after the push landed (crash): recovery / tool-watch finalize from the receipt
    for via in ("recover", "stall"):
        w, wt = fake_ws(), fake_ws()
        try:
            Cw = mini_state(w, [(noise[0], "coarse")] + [(r, "joint") for r in noise[2:]])
            with Cw.State(w) as s_:                      # three final failures already exist
                for r in ("a", "b", "c"):
                    s_["done"]["fr1_clean_k%d_fixed" % "abc".index(r)] = {"outcome": "failed", "slot": "va_gpu6"}
            assert Cw.claim("tool_gpu0", w)[0] == noise[0]
            fake_run(wt, noise[0], synth_tables("fr1", lambda i: 0.85), host="tool")
            V.write_json(os.path.join(R.run_dir(R.parse_run_id(noise[0]), 1, wt), "status.json"),
                         {"ok": False, "failure_category": "other"})
            Cw.accept_push(noise[0], stage_run(w, wt, noise[0], "rc"), w, outcome="failed", detail=["other", "other"],
                           attempt=1, token=V.read_json(Cw.state_path(w))["claimed"][noise[0]]["token"])
            if via == "recover":
                assert Cw.recover("tool", w) == []
            else:
                st = V.read_json(Cw.state_path(w))
                Cw.handle_tool_stall(w, st["claimed"][noise[0]]["claim_ns"] + int((Cw.TOOL_ONLY_LEASE_FRACTION * 3600 + 1)
                                                                                   * 1e9))
            st = V.read_json(Cw.state_path(w))
            assert st["done"][noise[0]]["outcome"] == "failed" and st["done"][noise[0]]["slot"] == "tool_gpu0", st["done"]
            assert noise[0] not in st["todo"] and not st["claimed"] and st["tool_consec_fail"] == 1
            assert "still failing" in st["stop"]["reason"], st["stop"]          # the 4th final failure stops
        finally:
            for x in (w, wt):
                V.make_writable_tree(x)
                shutil.rmtree(x)
    # (11) a duplicate never runs more than its own two attempts (101, 102), even when they are pre-excluded
    w = fake_ws()
    try:
        for a in (101, 102):
            Q.exclude_attempt(noise[0], a, "tool push latency: pre-excluded", w)
        calls = []

        def run_fail(spec, slot, att):
            calls.append(att)
            d = R.run_dir(spec, att, w)
            os.makedirs(d, exist_ok=True)
            st_ = {"ok": False, "failure_category": "other", "pipeline_exit": 1, "failed_checks": []}
            V.write_json(os.path.join(d, "status.json"), st_)
            return st_
        hooks = {"make": lambda sp: (True, ""), "input_hash": lambda sp: None, "known_hashes": lambda sp: {},
                 "free": lambda: 100.0, "run": run_fail, "partner_ok": lambda sp: True,
                 "attempt_floor": lambda sp: Cw.DUP_ATTEMPT_BASE,
                 "attempt_cap": lambda sp: Cw.DUP_ATTEMPT_BASE + Q.MAX_ATTEMPTS - 1}
        Q.process_run(noise[0], "va_gpu6", "va", hooks, w)
        assert calls == [101, 102], calls
    finally:
        V.make_writable_tree(w)
        shutil.rmtree(w)
    # (6) pusher: failures back off and stay queued; success removes the job; the route is logged
    wt = fake_ws()
    try:
        os.makedirs(os.path.join(wt, "outputs", "queue"), exist_ok=True)
        D.enqueue_push(noise[1], 1, wt)
        t = [1000.0]
        logs = []

        def flaky(r, t=None, j=None):
            raise RuntimeError("push deadline (600 s) exhausted")
        assert D.pusher_pass(flaky, None, logs.append, now_fn=lambda: t[0], ws=wt) == 1
        job = V.read_json(os.path.join(D.push_dir(wt), noise[1] + "__a1__notoken.json"))
        assert job["tries"] == 1 and job["next_try"] == 1060.0
        assert D.pusher_pass(lambda r, t, j: {"verdict": "x"}, None, logs.append, now_fn=lambda: t[0], ws=wt) == 1  # not due
        t[0] = 2000.0
        assert D.pusher_pass(lambda r, t, j: {"verdict": "IDENTICAL 15 files"}, None, logs.append, now_fn=lambda: t[0], ws=wt) == 0
        assert D.PUSH_ROUTE in logs[-1]
        D.enqueue_push(noise[2], 1, wt)                  # driver exit: no attempt after the deadline
        called = []
        assert D.pusher_pass(lambda r, t, j: called.append(t), None, logs.append, now_fn=lambda: 5000.0, ws=wt,
                             deadline=4000.0) == 1 and not called
        D.pusher_pass(lambda r, t, j: called.append(t) or {"verdict": "x"}, None, logs.append, now_fn=lambda: 5000.0, ws=wt,
                      deadline=5100.0)
        assert called == [100.0]                         # bounded by the remaining time
        D.enqueue_push(noise[3], 1, wt)                  # draining begins during a pass: the live deadline is used
        D.enqueue_push(noise[4], 1, wt)
        state, seen = {"dl": None}, []

        def push_then_drain(r, t, j):
            seen.append(r)
            state["dl"] = 4000.0                         # stop requested while this push runs
            return {"verdict": "x"}
        D.pusher_pass(push_then_drain, None, logs.append, now_fn=lambda: 5000.0, ws=wt, deadline=lambda: state["dl"])
        assert len(seen) == 1, seen
        for f_ in D.push_jobs(wt):                       # clear the queue for the next case
            os.remove(os.path.join(D.push_dir(wt), f_))
        D.enqueue_push(noise[5], 1, wt)                  # pushed while draining: kept until its big-file list exists
        D.pusher_pass(lambda r, t, j: {"verdict": "x"}, None, logs.append, now_fn=lambda: 5000.0, ws=wt, deadline=9000.0)
        job = V.read_json(os.path.join(D.push_dir(wt), noise[5] + "__a1__notoken.json"))
        assert job["pushed"] and not job["bigfiles"]
        n_calls = []
        assert D.pusher_pass(lambda r, t, j: n_calls.append(r), None, logs.append, now_fn=lambda: 5000.0, ws=wt) == 0
        assert not n_calls and os.path.exists(os.path.join(wt, "logs", "env", "bigfiles", noise[5] + ".sha256"))
        fake_run(wt, noise[6], synth_tables("fr1", lambda i: 0.85), host="tool")   # draining begins while hashing
        _tool_big_files(wt, noise[6])
        try:
            D.write_bigfile_list(noise[6], wt, stop_fn=lambda: True)
            raise AssertionError("big-file hashing not interruptible")
        except InterruptedError:
            pass
        assert not os.path.exists(os.path.join(wt, "logs", "env", "bigfiles", noise[6] + ".sha256"))
    finally:
        V.make_writable_tree(wt)
        shutil.rmtree(wt)
    return out


@test
def t39_run_env_and_local_ns():
    """S05-9 (O14, environment/paths only): per-slot run env policy (thread limit, node-local nerfstudio output) and the
    link/restore helper: the tree written through the symlink ends up as a real <run dir>/ns, byte-identical to what was
    written, with the local copy removed"""
    sys.path.insert(0, os.path.dirname(HERE))
    import s04_71_campaign as D
    import v2_campaign as C
    out = {}
    ws = fake_ws()
    try:
        os.makedirs(C.cdir(ws), exist_ok=True)
        env, cfg = D.run_env("va_gpu6", ws)
        assert "V2_THREAD_LIMIT" not in env and "V2_LOCAL_NS_DIR" not in env and cfg == {"thread_limit": None, "local_ns_dir": None}
        loc = tempfile.mkdtemp(prefix="v2ns_")
        V.write_json(os.path.join(C.cdir(ws), "run_env_va.json"), {"va_gpu6": {"thread_limit": 8, "local_ns_dir": loc},
                                                                    "va_gpu7": {"thread_limit": None, "local_ns_dir": loc}})
        env6, _ = D.run_env("va_gpu6", ws)
        env7, _ = D.run_env("va_gpu7", ws)
        assert env6["V2_THREAD_LIMIT"] == "8" and env6["V2_LOCAL_NS_DIR"] == loc and "V2_THREAD_LIMIT" not in env7
        for bad in ({"va_gpu6": {"thread_limit": 0}}, {"va_gpu6": {"thread_limit": "8"}}, {"va_gpu6": {"thread_limit": True}},
                    {"va_gpu6": {"local_ns_dir": "relative/dir"}}, {"va_gpu6": {"local_ns_dir": "/nonexistent/x"}},
                    {"va_gpu6": {"local_ns_dir": False}}, {"va_gpu6": {"local_ns_dir": ""}}, {"va_gpu6": {"local_ns_dir": 0}},
                    {"va_gpu6": False}, {"va_gpu6": {"thread_limt": 8}}, ["not an object"]):
            V.write_json(os.path.join(C.cdir(ws), "run_env_va.json"), bad)
            try:
                D.run_env("va_gpu6", ws)
                raise AssertionError("bad run env accepted: %s" % bad)
            except ValueError:
                pass
        # link / restore on temp dirs
        rdir = os.path.join(ws, "outputs", "fr1", "runs", "x", "a1")
        os.makedirs(rdir)
        local = os.path.join(loc, "x", "a1")
        sh = os.path.join(SCRIPTS, "s04_11_ns_local.sh")
        run = lambda *a: subprocess.run(["bash", sh] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        universal_newlines=True)
        assert run("link", rdir, local).returncode == 0 and os.path.islink(os.path.join(rdir, "ns"))
        assert run("link", rdir, local).returncode != 0                       # never twice
        base = os.path.join(rdir, "ns", "x", "splatfacto", "run")                # written THROUGH the link, as ns-train does
        os.makedirs(os.path.join(base, "nerfstudio_models"))
        files = {"config.yml": b"output_dir: outputs/fr1/runs/x/a1/ns\n", "events.out.tfevents.1": os.urandom(300000),
                 "nerfstudio_models/step-000029999.ckpt": os.urandom(500000), "dataparser_transforms.json": b"{}"}
        for rel, b in files.items():
            open(os.path.join(base, rel), "wb").write(b)
        before = {os.path.relpath(os.path.join(dp, f), local): V.sha256_file(os.path.join(dp, f))
                  for dp, _, fns in os.walk(local) for f in fns}
        log = os.path.join(ws, "ns_local.log")
        r = run("restore", rdir, local, log)
        assert r.returncode == 0, (r.stdout, open(log).read() if os.path.exists(log) else "")
        ns = os.path.join(rdir, "ns")
        after = {os.path.relpath(os.path.join(dp, f), ns): V.sha256_file(os.path.join(dp, f))
                 for dp, _, fns in os.walk(ns) for f in fns}
        assert not os.path.islink(ns) and os.path.isdir(ns) and after == before and len(after) == 4
        assert not os.path.exists(local) and "restored into" in open(log).read()
        assert not os.path.exists(os.path.join(rdir, ".ns_restore_tmp"))
        assert run("restore", rdir, local, log).returncode != 0                 # no link -> refused
        # a failing copy keeps the symlink and the complete local tree (retry possible), no partial ns, no temp dir
        rdir2 = os.path.join(ws, "outputs", "fr1", "runs", "y", "a1")
        os.makedirs(rdir2)
        local2 = os.path.join(loc, "y", "a1")
        assert run("link", rdir2, local2).returncode == 0
        open(os.path.join(local2, "f.bin"), "wb").write(b"x" * 100)
        os.chmod(local2, 0o300)                                                 # unreadable -> cp -a fails
        try:
            r2 = run("restore", rdir2, local2, log)
        finally:
            os.chmod(local2, 0o700)
        assert r2.returncode == 4 and os.path.islink(os.path.join(rdir2, "ns")) and os.path.isfile(os.path.join(local2, "f.bin"))
        assert not os.path.exists(os.path.join(rdir2, ".ns_restore_tmp"))
        assert run("restore", rdir2, local2, log).returncode == 0 and os.path.isdir(os.path.join(rdir2, "ns"))   # retry
        # post after a failed restore: status 'other' / ns_restore, nothing under ns/ read
        src = open(os.path.join(SCRIPTS, "s04_20_collect.py")).read()
        i = src.index("def cmd_post(a):")
        assert src.index('rs = stages.get("ns_restore")', i) < src.index("config", src.index('rs = stages.get("ns_restore")', i))
        import importlib
        col = importlib.import_module("s04_20_collect")                         # train failed + restore failed -> OOM kept
        st_ = {"pre": {"exit": 0}, "train": {"exit": 1}, "ns_restore": {"exit": 4}}
        assert col.classify(st_, {"is_oom": True}, None, []) == "OOM"
        assert col.classify({"pre": {"exit": 0}, "train": {"exit": 0}, "ns_restore": {"exit": 4}}, None, None, []) == "other"
        out["files"] = len(after)
        shutil.rmtree(loc, ignore_errors=True)
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return out


@test
def t33_campaign_concurrent_claims_and_tool_loop():
    """real flock contention: 4 processes claim from one state until empty -> every run exactly once; the tool loop's
    va-unreachable, push-failure and report-failure exits"""
    ws = fake_ws()
    try:
        lv = V.load_levels("fr1")["kinds"]["noise"]["levels"]
        todo = [(R.make_run_id("fr1", [("noise", x)], k, "fixed"), "coarse") for x in lv for k in (0, 1)]
        todo += [(R.make_run_id("fr3", [("exposure", x)], k, "fixed"), "coarse")
                 for x in V.load_levels("fr3")["kinds"]["exposure"]["levels"] for k in (0, 1)]
        mini_state(ws, todo)
        code = ("import sys; sys.path.insert(0, %r); import v2_campaign as C\nout=[]\nwhile True:\n"
                "    r, w = C.claim(sys.argv[1], %r)\n    if r is None: break\n    out.append(r)\nprint(' '.join(out))") % (
            SCRIPTS, ws)
        ps = [subprocess.Popen([PY, "-c", code, sl], stdout=subprocess.PIPE, universal_newlines=True,
                               stdin=subprocess.DEVNULL) for sl in ("va_gpu6", "va_gpu7", "va_gpu6", "va_gpu7")]
        got = []
        for p_ in ps:
            got += p_.communicate(timeout=120)[0].split()
        assert sorted(got) == sorted(r for r, _ in todo) and len(got) == len(set(got)) == 24, (len(got), len(set(got)))
        st = V.read_json(os.path.join(ws, "outputs", "campaign", "state.json"))
        assert len(st["claims"]) == 24 and not st["todo"]
    finally:
        shutil.rmtree(ws)
    import importlib
    D = importlib.import_module("s04_71_campaign")
    logs = []

    def rpc_down(args):
        raise RuntimeError("ssh: connect to host va port 22: Connection timed out")
    r = D.tool_loop(rpc_down, None, None, lambda: False, logs.append, lambda s_: None, attempt_fn=lambda r: None)
    assert r.startswith("va unreachable (3"), r
    seq = [{"run_id": "fr1_noise_0p5dn_k0_fixed", "why": "claimed"}]
    reported = []

    def rpc_one(args):
        if args[0] == "claim":
            return seq.pop(0) if seq else {"run_id": None, "why": "ended"}
        reported.append(args)
        return {"ok": True}
    queued = []
    r = D.tool_loop(rpc_one, lambda rid: ("ok", "attempt 1"), lambda rid, att, **k: queued.append((rid, att)), lambda: False,
                    logs.append, lambda s_: None, attempt_fn=lambda rid: 1)
    # S05-8 (O13): the finished run is reported 'records pending' and queued for the background pusher; tool goes on
    assert r == "ended" and queued == [("fr1_noise_0p5dn_k0_fixed", 1)], (r, queued)
    assert reported[0][reported[0].index("--outcome") + 1] == "ok" and "--pending-push" in reported[0], reported
    seq.append({"run_id": "fr1_noise_0p5dn_k0_fixed", "why": "claimed"})

    def rpc_report_down(args):
        if args[0] == "claim":
            return seq.pop(0)
        raise RuntimeError("timeout")
    r = D.tool_loop(rpc_report_down, lambda rid: ("ok", "attempt 1"), lambda r: (True, ""), lambda: False, logs.append,
                    lambda s_: None, attempt_fn=lambda r: None)
    assert r.startswith("va unreachable while reporting"), r
    # the real va dispatcher tick: idle slots offered va_gpu6 then va_gpu7; a busy slot is skipped
    order = []
    got2 = D.dispatch_once(lambda sl: (order.append(sl) or ("r_" + sl, "claimed")), lambda sl: False, lambda sl, r: None)
    assert order == ["va_gpu6", "va_gpu7"] and got2 == [("va_gpu6", "r_va_gpu6"), ("va_gpu7", "r_va_gpu7")]
    order.clear()
    D.dispatch_once(lambda sl: (order.append(sl) or (None, "idle")), lambda sl: sl == "va_gpu6", lambda sl, r: None)
    assert order == ["va_gpu7"]
    # driver_va always leaves its exit record: refusal at start, and a crash (which also stops the campaign)
    import argparse as _ap
    ws = fake_ws()
    try:
        mini_state(ws, [])
        try:
            D.driver_va(_ap.Namespace(footprint_gb=None), ws=ws,
                        inner=lambda a: (_ for _ in ()).throw(SystemExit("REFUSED: start gate")))
            raise AssertionError("refusal not raised")
        except SystemExit:
            pass
        ex = V.read_json(os.path.join(ws, "outputs", "campaign", "DRIVER_EXIT_va.json"))
        assert "REFUSED" in ex["error"] and V.read_json(os.path.join(ws, "outputs", "campaign", "state.json"))["stop"] is None
        try:
            D.driver_va(_ap.Namespace(footprint_gb=None), ws=ws, inner=lambda a: 1 / 0)
            raise AssertionError("crash not raised")
        except ZeroDivisionError:
            pass
        ex = V.read_json(os.path.join(ws, "outputs", "campaign", "DRIVER_EXIT_va.json"))
        st = V.read_json(os.path.join(ws, "outputs", "campaign", "state.json"))
        assert "crashed" in ex["error"] and st["stop"] and "crashed" in st["stop"]["reason"]
        exp = os.path.join(ws, "outputs", "campaign", "DRIVER_EXIT_va.json")   # a contender refused by the host lock
        os.remove(exp)                                                         # never writes the canonical record
        hl = Q.FileLock(Q.host_lock_path("va", ws))
        assert hl.acquire()
        try:
            try:
                D.driver_va(_ap.Namespace(footprint_gb=None), ws=ws, inner=lambda a: None)
                raise AssertionError("contender not refused")
            except SystemExit:
                pass
        finally:
            hl.release()
        assert not os.path.exists(exp)
        assert any(f.startswith("DRIVER_REFUSED_va_") for f in os.listdir(os.path.join(ws, "outputs", "campaign")))
    finally:
        shutil.rmtree(ws)
    return {"claims": len(got)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    a = ap.parse_args()
    res, n_fail = {}, 0
    t0 = time.time()
    for fn in TESTS:
        t = time.time()
        try:
            rec = fn() or {}
            res[fn.__name__] = {"pass": True, "record": rec, "s": round(time.time() - t, 2)}
            print("PASS %s %s" % (fn.__name__, json.dumps(V._jsonable(rec))[:200]), flush=True)
        except Exception:
            n_fail += 1
            res[fn.__name__] = {"pass": False, "error": traceback.format_exc()[-2500:]}
            print("FAIL %s\n%s" % (fn.__name__, traceback.format_exc()[-2500:]), flush=True)
    import torch
    out = {"n_tests": len(TESTS), "n_pass": len(TESTS) - n_fail, "n_fail": n_fail, "tests": res,
           "wall_s": round(time.time() - t0, 1), "host": V.host(), "created": V.now_iso(), "scripts_sha256": V.script_hashes(),
           "gsplat_imported": any(m.startswith("gsplat") for m in sys.modules), "cuda_initialized": torch.cuda.is_initialized()}
    path = a.out or os.path.join(V.LOGS_DATA, "tests", "test_offline_b_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    V.write_json(path, out)
    print("offline tests B: %d/%d pass -> %s (gsplat imported: %s, CUDA initialised: %s)" % (
        out["n_pass"], out["n_tests"], os.path.relpath(path, V.WS), out["gsplat_imported"], out["cuda_initialized"]))
    sys.exit(0 if n_fail == 0 and not out["gsplat_imported"] else 1)


if __name__ == "__main__":
    main()
