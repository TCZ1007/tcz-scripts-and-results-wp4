#!/usr/bin/env python
"""wp2-replica copy (s03, 2026-12-05; changed vs v2, EXPERIMENT_PLAN §9 "Replica scenes, no D03/densify/joint/tool cases,
every other known-answer test and negative control kept"): scenes room0/office0 instead of fr1/fr3 in every kept test,
level-dependent run ids built from the workspace's levels.json (4 kinds, V.REPLICA_KINDS); REMOVED (plan §7.2, §7.4, §8,
X10, X11, X13, D1): t08 densify cases and t09 midpoint rules (densify only), t10 joint axes + interaction (joint only),
t29 tail rule, t34 tool stage gate / tool out, t35 small push / tool re-entry, t38 tool async push / duplicates /
re-admission (tool only), and the tool / cross-host / xhost parts of t21-t25, t27 (crosshost scoring, plan_densify,
plan_joint), t30, t32, t33 (tool_loop) and t37 (tool_loop code check); CHANGED to the wp2-replica numbers and lists: t22
(s04_smoke / s04_timing / s05 run lists, 164 runs = 20 clean + 96 coarse + 48 so3, fixed 106 / so3 58, plan §10), t23
(every run va-only, assignment independent of input order), t24 (va start gate; the make-stage lock is exercised with the
condition build stubbed instead of the tool determinism refusal; the queue runner's host-lock refusal runs with the host
identity 'va' injected when the workspace is not the va workspace, e.g. the tool dev copy), t27 (one run list
runlist_s05.json; the coarse votes are checked in the report instead of plan_densify), t31/t32 (va-only campaign_sim:
164 runs, budget gate instead of the cut gate), t28 (rules.json scenes/kinds/no densify).
Original docstring:
WP2 v2 s04 offline tests (EXPERIMENT_PLAN §10 s04 row): scoring known answers on synthetic metric tables (§6.2-§6.7 incl.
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
        assert sorted(Lv["kinds"]) == sorted(V.REPLICA_KINDS), sorted(Lv["kinds"])
        for kind in V.REPLICA_KINDS:
            for lv in Lv["kinds"][kind]["levels"]:
                for arm in (R.ARMS if kind in V.SO3_KINDS else ("fixed",)):
                    rid = R.make_run_id(sc, [(kind, lv)], 1, arm)
                    sp = R.parse_run_id(rid)
                    assert sp["comps"] == [(kind, int(lv) if kind == "stride" else float(lv))] and sp["k"] == 1 and sp["arm"] == arm
                    ids.append(rid)
        for role in R.ROLES:
            if role != "main" and sc != "room0":
                continue
            rid = R.make_run_id(sc, [], 3 if role == "main" else 0, "fixed", role)
            assert R.parse_run_id(rid)["role"] == role and R.parse_run_id(rid)["is_clean"]
    assert R.make_run_id("office0", [("blur", 0.00486)], 1, "fixed") == "office0_blur_0p00486s_k1_fixed"
    assert R.make_spec("office0", [("blur", 0.00486)], 1, "fixed")["cond_name"] == "office0_blur_0p00486s"
    assert R.make_run_id("office0", [("pose_rot", 0.241)], 0, "so3") == "office0_pose_rot_0p241deg_k0_so3"
    assert R.make_run_id("room0", [], 2, "fixed") == "room0_clean_k2_fixed"
    for bad in ("office0_clean_k0", "fr3_clean_k0_fixed", "office0_pose_rot_1deg_k0_fixed__nope", "office0_clean_k0_fixed;rm",
                "room0_clean_k0_fixed__xhost", "room0_blur_0p00438s__pose_rot_0p439deg_k0_fixed",    # no tool role, no joint
                "room0_noise_1dn_k0_fixed", "room0_pose_rot_0p5deg_k0_fixed", "room0_blur_0p00486s_k0_so3",  # C5: only the
                "room0_clean_k5_fixed", "office0_clean_k0_fixed__smoke_va", "room0_clean_k1_so3__timing_va",  # frozen run set
                "room0_exposure_0p105ev_k2_fixed"):
        try:
            R.parse_run_id(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    return {"n_ids": len(ids)}


@test
def t19_argv_whitelist_and_seeds():
    spec = R.parse_run_id("office0_pose_rot_0p241deg_k1_so3")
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
    smoke = R.parse_run_id("room0_clean_k0_fixed__smoke_va")
    sa = R.train_argv(smoke, 1, 0.77)
    assert "--max-num-iterations" in sa and R.argv_violations(sa, smoke, 1, 0.77) == []
    main = R.parse_run_id("room0_clean_k0_fixed")
    assert R.argv_violations(R.train_argv(smoke, 1, 0.77), main, 1, 0.77)            # 2000 steps only for smoke runs
    fixed = R.train_argv(R.parse_run_id("office0_clean_k0_fixed"), 1, s)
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
    spec = R.parse_run_id("office0_pose_rot_0p241deg_k1_so3")
    c = R.load_config_yaml(cfg_text(spec, 1, s))
    bad, _ = R.config_violations(c, spec, 1, s)
    assert bad == [], bad
    f = R.flatten(c)
    assert f["pipeline.datamanager.dataparser.data"] == repr(spec["cond_rel"])
    bad, _ = R.config_violations(R.load_config_yaml(cfg_text(spec, 1, s, seed=42)), spec, 1, s)
    assert any("machine.seed" in b for b in bad)
    bad, _ = R.config_violations(R.load_config_yaml(cfg_text(spec, 1, s, mode="'off'")), spec, 1, s)
    assert any("camera_optimizer.mode" in b for b in bad)
    ref_spec = R.parse_run_id("room0_clean_k0_fixed__timing_va")
    ref = R.load_config_yaml(cfg_text(ref_spec, 1, 0.7716238155816608))
    bad, diff = R.config_violations(c, spec, 1, s, ref)
    assert bad == [] and "pipeline.model.camera_optimizer.mode" in diff and "machine.seed" in diff
    c2 = R.load_config_yaml(cfg_text(spec, 1, s, cull=0.2))
    bad, diff = R.config_violations(c2, spec, 1, s, ref)
    assert any("cull_alpha_thresh" in b for b in bad)
    fx = R.parse_run_id("office0_pose_rot_0p241deg_k1_fixed")
    pb, pd = R.pair_config_violations(c, R.load_config_yaml(cfg_text(fx, 1, s)))
    assert pb == [] and set(pd) == {"experiment_name", "output_dir", "pipeline.model.camera_optimizer.mode"}
    fx0 = R.parse_run_id("office0_pose_rot_0p241deg_k0_fixed")
    pb, _ = R.pair_config_violations(c, R.load_config_yaml(cfg_text(fx0, 1, s)))
    assert pb                                                       # different seeds -> not a pair
    return {"n_keys": len(f)}


@test
def t21_slots_and_sampler():
    assert R.slot_violations("va_gpu6", "va") == [] and R.slot_violations("va_gpu7", "va") == []
    assert R.slot_violations("va_gpu0", "va")
    assert sorted(R.SLOTS) == ["va_gpu6", "va_gpu7"] and R.SLOT_ORDER == ("va_gpu6", "va_gpu7")    # va only (plan §8)
    assert all(R.SLOTS[s]["phys"] in (6, 7) for s in R.SLOTS if R.SLOTS[s]["host"] == "va")
    for slot in R.SLOTS:
        assert R.sampler_violations(R.vram_sampler_argv(slot), slot) == []
    bad = R.vram_sampler_argv("va_gpu6")
    bad[bad.index("-i") + 1] = "0"
    assert R.sampler_violations(bad, "va_gpu6")
    noidx = ["nvidia-smi", "-i", "7", "--query-gpu=timestamp,memory.used", "--format=csv"]
    assert R.sampler_violations(noidx, "va_gpu7")
    assert R.host_key("/mnt/public/users/va/vamr/wp2replica") == "va"
    for other in ("/home/ryan/ws/vamr/wp2v2", "/mnt/public/users/va/vamr/wp2v2"):    # not this experiment's workspace
        try:
            R.host_key(other)
            raise AssertionError("host_key accepted %s" % other)
        except RuntimeError:
            pass
    assert R.jit_dir("va_gpu7").endswith(".torch_extensions/va_gpu7")
    return {}


# ============================================================================================ queue
def expected_campaign_lists():
    """independent of v2_queue: plan §10 lists from levels.json (read directly) -> (clean, coarse, so3) sorted run ids"""
    clean = sorted(R.make_run_id(sc, [], k, arm) for sc in R.SCENE_SHORT for k in range(5) for arm in ("fixed", "so3"))
    coarse, so3 = [], []
    for sc in R.SCENE_SHORT:
        lj = V.read_json(V.P(sc, "levels.json"))["kinds"]
        for kind in V.REPLICA_KINDS:
            for lv in lj[kind]["levels"]:
                for k in (0, 1):
                    coarse.append(R.make_run_id(sc, [(kind, lv)], k, "fixed"))
                    if kind in V.SO3_KINDS:
                        so3.append(R.make_run_id(sc, [(kind, lv)], k, "so3"))
    return clean, sorted(coarse), sorted(so3)


@test
def t22_queue_run_lists_and_s05_dry_run():
    """plan §10/§11, X23: s04 smoke + timing (room0 seed 0, va), s05 = 164 runs (20 clean, 96 coarse, 48 so3; fixed 106,
    so3 58); deterministic va-only assignment; the real dry run"""
    clean, coarse, so3 = expected_campaign_lists()
    assert (len(clean), len(coarse), len(so3)) == (20, 96, 48)
    c = Q.campaign_runs()
    assert sorted(c["clean"]) == clean and sorted(c["coarse"]) == coarse and sorted(c["so3"]) == so3
    r5 = Q.runlist("s05")
    assert len(r5) == len(set(r5)) == 164 and sorted(r5) == sorted(clean + coarse + so3)
    for sc in ("room0", "office0"):                                   # C9b: per scene 10 clean, 48 coarse, 24 so3 = 82
        n = [sum(1 for r in lst if r.startswith(sc + "_")) for lst in (clean, coarse, so3)]
        assert n == [10, 48, 24] and sum(n) == 82, (sc, n)
    arms = [R.parse_run_id(r)["arm"] for r in r5]
    assert arms.count("fixed") == 106 and arms.count("so3") == 58
    assert all(R.parse_run_id(r)["role"] == "main" for r in r5)
    assert Q.runlist("s04_smoke") == ["room0_clean_k0_fixed__smoke_va", "room0_clean_k0_so3__smoke_va"]
    assert Q.runlist("s04_timing") == ["room0_clean_k0_fixed__timing_va", "room0_clean_k0_so3__timing_va"]
    for old in ("s05_smoke", "s06", "s07", "s08", "s09", "s10"):      # v2 steps do not exist here
        try:
            Q.runlist(old)
            raise AssertionError("v2 step %s accepted" % old)
        except ValueError:
            pass
    q = Q.build_queue("s05")
    a = q["assignment"]
    assert q["n_runs"] == 164 and sorted(a) == ["va_gpu6", "va_gpu7"] and sum(len(v) for v in a.values()) == 164
    assert sorted(a["va_gpu6"] + a["va_gpu7"]) == sorted(r5)
    if q["d_source"].startswith("v2 plan §9 assumption"):          # equal run times -> alternating, 82 / 82
        assert len(a["va_gpu6"]) == len(a["va_gpu7"]) == 82, (len(a["va_gpu6"]), len(a["va_gpu7"]))
    q2 = Q.build_queue("s05")
    assert q2["assignment"] == a                                    # deterministic
    out = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "dry-run", "--step", "s05"], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
    assert out.returncode == 0 and "DRY RUN" in out.stdout and "physical GPU 6" in out.stdout and \
        "physical GPU 7" in out.stdout, out.stdout[-2000:]
    return {"va_gpu6": len(a["va_gpu6"]), "va_gpu7": len(a["va_gpu7"]), "d_source": q["d_source"]}


@test
def t23_queue_constraints_va_only():
    """plan §8: every run (clean, coarse, so3 pairs, smoke, timing) only on va GPU 6/7; assignment independent of the input
    order; pair partners (fixed pose runs k 0/1) recognised"""
    dt = {"va": {"fixed": 360, "so3": 400}}
    r5 = Q.runlist("s05")
    plan, load = Q.assign(r5, {}, dt)
    assert sorted(plan) == ["va_gpu6", "va_gpu7"] and sorted(plan["va_gpu6"] + plan["va_gpu7"]) == sorted(r5)
    for rid in r5 + Q.runlist("s04_smoke") + Q.runlist("s04_timing"):
        assert Q.allowed_slots(R.parse_run_id(rid), {sc: True for sc in R.SCENE_SHORT}) == ["va_gpu6", "va_gpu7"], rid
    p5b, _ = Q.assign(list(reversed(r5)), {}, dt)
    assert p5b == plan                                              # order of the input list does not matter
    partners = [r for r in r5 if Q.is_pair_partner(R.parse_run_id(r))]
    assert len(partners) == 48 and all(R.parse_run_id(r)["arm"] == "fixed" and R.parse_run_id(r)["kinds"][0] in V.SO3_KINDS
                                       for r in partners)
    ps, _ = Q.assign(Q.runlist("s04_smoke"), {}, dt)
    assert ps == {"va_gpu6": ["room0_clean_k0_so3__smoke_va"], "va_gpu7": ["room0_clean_k0_fixed__smoke_va"]}, ps
    return {"va6_s05": len(plan["va_gpu6"]), "va7_s05": len(plan["va_gpu7"]), "load_s": load}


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
    # the REAL queue runner refuses while its host lock is held (lock taken before reading any queue file). On a
    # workspace that is not the va workspace (e.g. the tool dev copy) host_key() refuses, so the runner is first checked
    # to refuse that workspace, then run with the host identity 'va' injected (the lock logic itself is unchanged)
    out = {}
    try:
        host = R.host_key()
        inject = False
    except RuntimeError:
        host, inject = "va", True
        r0 = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "run", "--step", "s04_smoke"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r0.returncode != 0 and "unknown workspace" in r0.stdout, r0.stdout[-1500:]
    out["host_injected"] = inject
    hl = Q.FileLock(Q.host_lock_path(host))
    assert hl.acquire()
    try:
        if inject:
            code = ("import runpy, sys; sys.path.insert(0, %r); import v2_runs as R; R.host_key = lambda ws=None: 'va'; "
                    "sys.argv = ['s04_70_queue.py', 'run', '--step', 's04_smoke']; runpy.run_path(%r, run_name='__main__')"
                    % (SCRIPTS, os.path.join(SCRIPTS, "s04_70_queue.py")))
            args = [PY, "-c", code]
        else:
            args = [PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "run", "--step", "s04_smoke"]
        r = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True,
                           stdin=subprocess.DEVNULL)
        assert r.returncode != 0 and "another queue runner holds the va queue lock" in r.stdout, r.stdout[-1500:]
    finally:
        hl.release()
    r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py"), "run", "--step", "s05"], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
    assert r.returncode != 0 and "s04_71_campaign.py" in r.stdout, r.stdout[-1500:]   # s05 only through the campaign
    for args, msg in ((["build", "--step", "s05"], "s04_71_campaign.py"), (["build", "--step", "s04_smoke", "--retry-va"],
                      "no --retry-va"), (["run", "--step", "s04_smoke", "--retry-va"], "no --retry-va")):     # C7
        r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_70_queue.py")] + args, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r.returncode != 0 and msg in r.stdout, (args, r.stdout[-1500:])
    # the REAL make stage waits on the per-condition lock; the condition build is stubbed (returns failure, writes
    # nothing) so no unplanned condition is built in data/
    spec = R.make_spec("room0", [("exposure", V.REPLICA_LEVELS["exposure"][2])], 1, "fixed")   # a condition not built in s03
    # s15b (audit V-C1, O18): that condition was built by the s05 campaign, so in the production workspace the
    # precondition below no longer held. The spec keeps scene, comps and k (same stubbed build arguments) and only points
    # at a reserved, never-planned condition name/path, so "not built", the lock wait and "nothing written" hold anywhere.
    spec = dict(spec, cond_name="t24_reserved_never_built",
                cond_rel=os.path.join(os.path.dirname(spec["cond_rel"]), "t24_reserved_never_built"))
    assert not os.path.exists(os.path.join(V.WS, spec["cond_rel"]))
    cl = Q.FileLock(Q.cond_lock_path(spec))
    assert cl.acquire()
    res, built = {}, []
    real_py = Q._py
    Q._py = lambda args, log: built.append(list(args)) or 1
    try:
        th = threading.Thread(target=lambda: res.update(r=Q.make_condition(spec, "va", os.devnull)))
        th.start()
        time.sleep(1.5)
        blocked = th.is_alive() and not built
        cl.release()
        th.join(30)
    finally:
        Q._py = real_py
    assert blocked and res["r"] == (False, "condition build failed"), (blocked, res)
    assert len(built) == 1 and built[0][:2] == ["scripts/s03_60_make_condition.py", "room0"] and \
        built[0][2:] == ["--comp", "exposure=0.105", "--k", "1"], built
    assert not os.path.exists(os.path.join(V.WS, spec["cond_rel"]))
    # plan §8 (va part of v2 §8.4): free >= n x footprint x 1.5 + 30 GB and >= 150 GB; running gate 30 GB
    ok, need = Q.start_gate("va", 10, 2.0, 149.0)
    assert need == 150.0 and not ok
    assert Q.start_gate("va", 10, 2.0, 150.0) == (True, 150.0)
    ok, need = Q.start_gate("va", 164, 2.0, 521.9)                   # 164 x 2 x 1.5 + 30 = 522 (> 150)
    assert need == 522.0 and not ok
    assert Q.start_gate("va", 164, 2.0, 522.0) == (True, 522.0)
    assert Q.run_gate(30.0) and not Q.run_gate(29.9)
    return out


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
        E0 = R.make_run_id("room0", [("exposure", 0.0093)], 0, "fixed")       # other, ok
        E1 = R.make_run_id("room0", [("exposure", 0.0312)], 0, "fixed")       # nan, nan
        OOM = R.make_run_id("room0", [("exposure", 0.105)], 0, "fixed")       # OOM on va (unpaired), ok
        B0 = R.make_run_id("room0", [("blur", 0.00139)], 0, "fixed")          # check
        B1 = R.make_run_id("room0", [("blur", 0.00259)], 0, "fixed")          # ok
        P0 = R.make_run_id("room0", [("pose_rot", 0.241)], 0, "so3")
        P1 = R.make_run_id("room0", [("pose_rot", 0.241)], 1, "so3")
        script = {E0: ["other", "ok"], E1: ["nan", "nan"], OOM: ["OOM", "ok"], B0: ["check"], B1: ["ok"]}

        def run(spec, slot, att):
            seq = script[spec["run_id"]]
            if spec["run_id"] == E1 and att == 3:
                seq = ["nan", "nan", "ok"]
            res = seq[min(att - 1, len(seq) - 1)]
            calls.append((spec["run_id"], slot, att))
            write_status(ws, spec["run_id"], att, res == "ok", None if res == "ok" else res, R.SLOTS[slot]["host"])
            return {"ok": res == "ok", "failure_category": None if res == "ok" else res}

        hooks = {"make": lambda s: (True, ""), "input_hash": lambda s: "h_" + s["run_id"],
                 "known_hashes": lambda s: {}, "free": lambda: 500.0, "run": run, "partner_ok": lambda s: True}
        r1 = Q.process_run(E0, "va_gpu6", "va", hooks, ws)
        assert r1[0] == "ok" and calls[-1] == (E0, "va_gpu6", 2)         # retried once, same slot, attempt 2
        r2 = Q.process_run(E1, "va_gpu6", "va", hooks, ws)
        assert r2 == ("failed", ["nan", "nan"])                    # second failure -> failures.csv, repeat missing
        rows = open(os.path.join(ws, "outputs", "failures_va.csv")).read()
        assert E1 in rows and '"nan"' in rows
        r3 = Q.process_run(OOM, "va_gpu6", "va", hooks, ws)           # OOM on va: retried on the same va slot
        assert r3 == ("ok", "attempt 2") and calls[-1] == (OOM, "va_gpu6", 2), r3
        r4 = Q.process_run(B0, "va_gpu7", "va", hooks, ws)
        assert r4[0] == "stop"                                      # check failure stops the host queue
        n4 = len(calls)
        r4b = Q.process_run(B0, "va_gpu7", "va", hooks, ws)         # after a restart:
        assert r4b[0] == "stop" and len(calls) == n4                # the check failure is remembered, no retry
        os.remove(os.path.join(ws, "outputs", "failures_va.csv"))   # crash between status and append -> row repaired
        assert Q.process_run(E1, "va_gpu6", "va", hooks, ws)[0] == "skip"
        assert E1 in Q.failed_runs(ws)
        n_before = len(calls)
        r5 = Q.process_run(E0, "va_gpu6", "va", hooks, ws)
        assert r5[0] == "skip" and len(calls) == n_before           # already successful
        hooks2 = dict(hooks, known_hashes=lambda s: {"h_" + s["run_id"]: "other_run"})
        assert Q.process_run(B1, "va_gpu6", "va", hooks2, ws)[0] == "skip"   # identical input
        hooks3 = dict(hooks, free=lambda: 10.0)
        assert Q.process_run(B1, "va_gpu6", "va", hooks3, ws)[0] == "stop"   # disk gate
        hooks4 = dict(hooks, partner_ok=lambda s: False)
        assert Q.process_run(P0, "va_gpu6", "va", hooks4, ws)[1].startswith("fixed partner")
        # OOM on va (a pair member): retried on the same va slot
        script[P1] = ["OOM", "ok"]
        r6 = Q.process_run(P1, "va_gpu7", "va", hooks, ws)
        assert r6[0] == "ok" and calls[-1] == (P1, "va_gpu7", 2)
        # lifetime limit: a third attempt is refused, unless the orchestrator excluded attempts (pair re-run, plan §8.5)
        assert Q.process_run(E1, "va_gpu6", "va", hooks, ws)[0] == "skip"
        V.write_json(os.path.join(ws, "outputs", "excluded_attempts.json"),
                     [{"run_id": E1, "attempt": 1}, {"run_id": E1, "attempt": 2}])
        script[E1] = ["nan", "nan", "ok"]
        r7 = Q.process_run(E1, "va_gpu6", "va", hooks, ws)
        assert r7 == ("ok", "attempt 3"), r7
        # genuine fixed/so3 pair re-run (plan §8.5): both members excluded together, same condition, va-only, rerun
        lv = V.load_levels("room0")["kinds"]["pose_trans"]["levels"][2]
        fx, so3 = R.make_run_id("room0", [("pose_trans", lv)], 0, "fixed"), R.make_run_id("room0", [("pose_trans", lv)], 0, "so3")
        write_status(ws, fx, 1, True)
        write_status(ws, so3, 1, True)
        pr = Q.pair_rerun(so3, ws, reason="test")
        assert pr == [fx, so3] and RS.final_attempt(R.parse_run_id(fx), ws) is None
        assert RS.final_attempt(R.parse_run_id(so3), ws) is None
        assert R.parse_run_id(fx)["cond_rel"] == R.parse_run_id(so3)["cond_rel"]
        pq, _ = Q.assign(pr, {}, {"va": {"fixed": 1, "so3": 1}})
        assert sorted(pq) == ["va_gpu6", "va_gpu7"] and sorted(pq["va_gpu6"] + pq["va_gpu7"]) == sorted(pr)
        script[fx], script[so3] = ["ok"], ["ok"]
        hashes = {}
        hooks_p = dict(hooks, input_hash=lambda sp: hashes.setdefault(sp["run_id"], "H:" + sp["cond_rel"]))
        assert Q.process_run(fx, "va_gpu6", "va", hooks_p, ws) == ("ok", "attempt 2")
        assert Q.process_run(so3, "va_gpu7", "va", hooks_p, ws) == ("ok", "attempt 2")
        assert hashes[fx] == hashes[so3]                            # same condition id passed to the hook
        # real input hashes of a real condition (the production pre-check function): files and seeds identical, only
        # the arm differs; another condition or other seeds are detected
        c_a = os.path.join(V.scene_dir("room0"), "conditions", "room0_clean")
        c_b = os.path.join(V.scene_dir("office0"), "conditions", "office0_clean")
        hf, rf = V.input_hash(c_a, "fixed", 0, 0)
        hs, rs_ = V.input_hash(c_a, "so3", 0, 0)
        assert hf != hs and rf["files"] == rs_["files"] and rf["seeds"] == rs_["seeds"] and len(rf["files"]) > 100
        assert R.pair_input_violations(rf, rs_, "va", "va") == []
        assert R.pair_input_violations(rf, V.input_hash(c_b, "so3", 0, 0)[1], "va", "va") == \
            ["input files differ between the pair members"]
        assert R.pair_input_violations(rf, V.input_hash(c_a, "so3", 1, 1)[1]) == ["seeds differ between the pair members"]
        try:
            Q.pair_rerun(fx, ws, reason="x")
            raise AssertionError("pair_rerun accepted a fixed run id")
        except ValueError:
            pass
        hooks5 = dict(hooks, make=lambda s: (False, "build failed"))
        assert Q.process_run(B1, "va_gpu6", "va", hooks5, ws)[0] == "stop"
        # host runner: a stop on one slot stops the other slot after its current run
        H0, H1, H2 = (R.make_run_id("room0", [("blur", x)], 1, "fixed") for x in (0.00486, 0.00913, 0.0171))
        q = {"assignment": {"va_gpu6": [H0, H1], "va_gpu7": [H2]}}
        script.update({H0: ["check"], H1: ["ok"], H2: ["ok"]})
        res, stopped = Q.run_host(q, "va", hooks, lambda m: None, ws)
        assert stopped and res["va_gpu6"][1][1] == "not_started"
    finally:
        shutil.rmtree(ws)
    return {"calls": len(calls), "input_files": len(rf["files"])}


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
        V.write_json(os.path.join(R.run_dir(R.parse_run_id("office0_clean_k3_so3"), 1, ws2), "status.json"), {"ok": False})
        r3 = subprocess.run([PY, os.path.join(SCRIPTS, "s04_50_calibrate.py"), "calibrate", "--ws", ws2],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r3.returncode != 0 and "office0_clean_k3_so3 has no successful attempt" in r3.stdout, r3.stdout
        shutil.rmtree(ws2)
        cal = RS.load_calibration(ws)
        import importlib
        rep = importlib.import_module("s04_60_report")
        for sc in R.SCENE_SHORT:
            r = cmd(os.path.join(SCRIPTS, "s04_60_report.py"), "--scene", sc, "--split", "val")
            assert r.returncode == 0, r.stdout
            sc_json = V.read_json(RS.outp(ws, sc, "report_val", "scores_val.json"))
            r = cmd(os.path.join(SCRIPTS, "s04_62_verify.py"), "scores", RS.outp(ws, sc, "report_val", "scores_val.json"))
            assert r.returncode == 0, r.stdout
            oc = [x for x in open(RS.outp(ws, sc, "report_val", "onset_collapse.csv")).read().splitlines()
                  if x.startswith("fixed,pose_rot,aligned")]
            assert oc and "onset in (" in oc[0], oc
            # coarse votes known answer (v2 checked them through plan_densify, not part of wp2-replica): levels 0-2
            # clean-like -> stable, 3-5 -> degraded; a kind without runs is insufficient
            scd = rep.score_scene(sc, "val", ws, cal, vf={})
            ocs = {(o["arm"], o["kind"], o["score_type"]): o for o in scd["onset_collapse"]}
            vt = [v[4] for v in ocs[("fixed", "pose_rot", "aligned")]["votes"]]
            assert vt == ["stable"] * 3 + ["degraded"] * 3, vt
            assert ocs[("fixed", "pose_rot", "aligned")]["onset_case"] == "interval"
            assert ocs[("fixed", "exposure", "aligned")]["onset_case"] == "insufficient"
            assert sorted({k[1] for k in ocs if k[0] == "fixed"}) == sorted(V.REPLICA_KINDS)
            assert not [k for k in ocs if k[0] == "so3"]                # no so3 runs here -> no so3 onset rows
            assert sorted({r["kind"] for r in scd["levels"] if r["arm"] == "so3"}) == sorted(V.SO3_KINDS)
            assert scd["interaction"] is None
            rec[sc] = {"pose_rot_votes": vt, "onset": ocs[("fixed", "pose_rot", "aligned")]["onset"]}
        # tamper one bit of the calibration -> detected by the verifier CLI
        cp, lp = RS.cal_paths(ws)
        b = bytearray(open(cp, "rb").read())
        b[len(b) // 2] ^= 0x01
        tp = os.path.join(ws, "cal_tampered.json")
        open(tp, "wb").write(bytes(b))
        r = subprocess.run([PY, os.path.join(SCRIPTS, "s04_62_verify.py"), "calibration", "--calibration", tp, "--lock", lp],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, stdin=subprocess.DEVNULL)
        assert r.returncode == 1, r.stdout
        # freeze -> lock -> open: refused without the planned run list (runlist_s05.json, X23), refused while a planned
        # run has neither a final ok attempt nor a failures row (the full 164-run list), then with the synthetic list
        # (the 20 clean refs planned; the pose_rot runs present as extra runs, so a later change is a run-set change)
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode != 0 and "run lists missing" in r.stdout and "s05" in r.stdout, r.stdout
        os.makedirs(RS.outp(ws, "queue"))
        V.write_json(RS.outp(ws, "queue", "runlist_s05.json"), {"step": "s05", "runs": [{"run_id": x} for x in Q.runlist("s05")]})
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode != 0 and "planned runs without a final ok attempt" in r.stdout, r.stdout
        present = sorted(RS.all_run_ids(ws))
        assert len(present) == 2 * (10 + 12), len(present)            # per scene 10 clean refs + 6 pose_rot levels x k 0/1
        V.make_writable_tree(RS.outp(ws, "queue"))
        clean_refs = Q.campaign_runs()["clean"]
        assert set(clean_refs) < set(present)
        V.write_json(RS.outp(ws, "queue", "runlist_s05.json"), {"step": "s05", "runs": [{"run_id": x} for x in clean_refs],
                                                                 "note": "partial list"})
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")             # C7: a partial list is refused
        assert r.returncode != 0 and "frozen 164-run set" in r.stdout, r.stdout
        V.write_json(RS.outp(ws, "queue", "runlist_s05.json"), {"step": "s05", "runs": [{"run_id": x} for x in Q.runlist("s05")],
                                                                 "note": "synthetic test workspace"})
        for x in Q.runlist("s05"):                                    # synthetic workspace: the 120 planned runs that
            if x not in present:                                      # were never run get failures rows (plan §8)
                Q.append_failure({"run_id": x, "attempts": 0, "categories": ["synthetic_test"], "host": "va",
                                  "slot": "none", "time": V.now_iso()}, ws)
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "freeze-val")
        assert r.returncode == 0, r.stdout
        # after the freeze: val report with q_low from val_frozen, verified (q_low binding, poor both ways, rescore)
        r = cmd(os.path.join(SCRIPTS, "s04_60_report.py"), "--scene", "office0", "--split", "val")
        assert r.returncode == 0, r.stdout
        sj = V.read_json(RS.outp(ws, "office0", "report_val", "scores_val.json"))
        assert sj["val_frozen_sha256"] == V.sha256_file(RS.outp(ws, "val_frozen.json"))
        pr = [v for v in sj["runs"].values() if v["kind"] == "pose_rot"]
        assert any(v["verdict"]["aligned"]["poor"] is True for v in pr)          # strongest levels poor with q_low = 0
        bad = copy.deepcopy(sj)
        del bad["runs"][sorted(bad["runs"])[0]]
        bp = os.path.join(ws, "scores_missing_run.json")
        V.write_json(bp, bad)
        r = cmd(os.path.join(SCRIPTS, "s04_62_verify.py"), "scores", bp)
        assert r.returncode == 1 and "scored run set differs" in r.stdout, r.stdout
        lv0 = V.load_levels("office0")["kinds"]["pose_rot"]["levels"][0]
        rs_path = os.path.join(R.run_dir(R.parse_run_id(R.make_run_id("office0", [("pose_rot", lv0)], 0, "fixed")), 1, ws),
                               "status.json")
        fcsv = Q.failures_path("va", ws)                              # run set changed after the freeze -> refused
        fsave = open(fcsv).read()                                     # (C7: the failed run gets its failures row, so
        V.write_json(rs_path, {"ok": False})                          # completion passes and the run-set check fires)
        Q.append_failure({"run_id": R.make_run_id("office0", [("pose_rot", lv0)], 0, "fixed"), "attempts": 1,
                          "categories": ["synthetic_test"], "host": "va", "slot": "none", "time": V.now_iso()}, ws)
        r = cmd(os.path.join(SCRIPTS, "lock_manifest.py"), "lock")
        assert r.returncode != 0 and "run set" in r.stdout, r.stdout
        open(fcsv, "w").write(fsave)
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
        ru = V.read_json(RS.outp(ws, "rules.json"))
        assert s1 == s2 and ru["vote_lead"] == 2
        assert ru["scenes"] == ["room0", "office0"] and ru["kinds"] == list(V.REPLICA_KINDS) and \
            ru["so3_kinds"] == list(V.SO3_KINDS) and ru["densify"].startswith("none") and \
            ru["joint_interaction"].startswith("none") and ru["repeats_per_level"] == 2
        assert sorted(ru["slots"]) == ["va_gpu6", "va_gpu7"] and "densify_max_runs_per_kind" not in ru
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return {"sha256": s1}


# ============================================================================================ campaign (plan §7, va only)
def mini_state(ws, todo, t_va=360.0):
    """a campaign state as v2_campaign.init writes it (va only: t_tool None, no cross-host verdicts), calibration fired"""
    import v2_campaign as C
    os.makedirs(C.cdir(ws), exist_ok=True)
    s = {"version": 1, "t": {"va": t_va, "tool": None, "source": "test"}, "todo": {}, "claimed": {}, "done": {},
         "claims": [], "fired": {"calibration": True, "crosshost": {sc: None for sc in R.SCENE_SHORT},
                                 "densify": {}, "so3": [], "joint": False}, "stop": None, "ended": False}
    for rid, stage in todo:
        C._add(s, rid, stage, "test")
    V.write_json(C.state_path(ws), s)
    return C


@test
def t40_timing_stage_interval():
    import s04_76_timing as TM
    ok = TM.stage_interval("r", {"start": 10.0, "end": 100.0}, {"start": 100.0, "end": 130.0})
    assert ok == 120.0, ok
    for tr, ev in (({"start": 1, "end": 100}, {"start": 100, "end": 2}),            # negative eval duration
                   ({"start": 50, "end": 10}, {"start": 60, "end": 70}),             # negative train duration
                   ({"start": 10, "end": 100}, {"start": 90, "end": 130}),           # eval before train end
                   ({"start": float("nan"), "end": 100}, {"start": 100, "end": 130}),
                   ({"start": 0, "end": 100}, {"start": 100, "end": 130}),
                   ({"start": 10}, {"start": 100, "end": 130})):
        try:
            TM.stage_interval("r", tr, ev)
            raise AssertionError((tr, ev))
        except SystemExit:
            pass
    return {"t_ok_s": ok}


@test
def t30_campaign_eligibility_priority_retry():
    """plan §7: priority clean refs > coarse > so3 pairs, (stage, run_id) order, va slots only; pair re-run inside the
    campaign; refusals (va lock held, wrong slot)"""
    lvr = V.load_levels("room0")["kinds"]["pose_rot"]["levels"][0]
    lvx = V.load_levels("office0")["kinds"]["exposure"]["levels"][0]
    todo = [(R.make_run_id("room0", [], 0, "fixed"), "clean"), (R.make_run_id("room0", [("pose_rot", lvr)], 0, "fixed"), "coarse"),
            (R.make_run_id("room0", [("pose_rot", lvr)], 0, "so3"), "so3"),
            (R.make_run_id("office0", [("exposure", lvx)], 0, "fixed"), "coarse"),
            (R.make_run_id("office0", [], 3, "so3"), "clean")]
    todo += [(R.make_run_id("room0", [("blur", lv)], k, "fixed"), "coarse")
             for lv in V.load_levels("room0")["kinds"]["blur"]["levels"] for k in (0, 1)]
    ws = fake_ws()
    try:
        C = mini_state(ws, todo)
        stage = {"clean": 0, "coarse": 1, "so3": 2}
        want = [r for _, r in sorted((stage[st], r) for r, st in todo)]
        assert C.claim("va_gpu6", ws)[0] == want[0] == "office0_clean_k3_so3"      # stage 0 first, then run_id
        assert C.claim("va_gpu7", ws)[0] == want[1] == "room0_clean_k0_fixed"
        got = []
        for i in range(len(todo)):                                   # alternate slots, completing each claim
            sl = ("va_gpu6", "va_gpu7")[i % 2]
            for r in list(V.read_json(C.state_path(ws))["claimed"]):
                c = V.read_json(C.state_path(ws))["claimed"][r]
                if c["slot"] == sl:
                    C.complete(r, sl, "ok", None, ws)
            rid, why = C.claim(sl, ws)
            if rid is None:
                break
            got.append(rid)
        assert got == want[2:], (got, want[2:])                     # then (stage, run_id): coarse before the so3 pair
        assert not V.read_json(C.state_path(ws))["todo"]
        # pair re-run inside the campaign: both attempts excluded, fixed member back in todo, so3 re-fed later
        fx = R.make_run_id("room0", [("pose_rot", lvr)], 1, "fixed")
        so3 = R.make_run_id("room0", [("pose_rot", lvr)], 1, "so3")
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
        assert C.claim("va_gpu6", ws)[0] == fx
        try:
            C.complete(fx, "va_gpu7", "ok", None, ws)                       # wrong slot -> refused
            raise AssertionError("complete by the wrong slot accepted")
        except RuntimeError:
            pass
        before = V.read_json(C.state_path(ws))
        try:
            C.claim("tool_gpu0", ws)                                        # no tool slot (plan §8): unknown slot
            raise AssertionError("tool slot accepted")
        except KeyError as e:
            assert "tool_gpu0" in str(e), e                               # C9b: the right rejection cause
        except RuntimeError as e:
            assert "tool_gpu0" in str(e) or "bad slot" in str(e), e
        assert V.read_json(C.state_path(ws)) == before
    finally:
        V.make_writable_tree(ws)
        shutil.rmtree(ws)
    return {"claims": len(got) + 2}


@test
def t31_campaign_full_dry_run():
    sys.path.insert(0, HERE)
    import campaign_sim
    r = campaign_sim.run_simulation()
    sm = r["summary"]
    assert sm["invariants_ok"], sm["invariants"]
    assert sm["ended"] and sm["stop"] is None and sm["tool_claims"] == 0
    assert sm["n_done"] == 164 and sm["n_claims"] == 164 and sm["invariants"]["every_claim_matches_independent_oracle"] is True
    for k in ("va_slots_only", "coarse_after_calibration", "so3_after_partner", "expected_counts_164", "all_runs_final",
              "runlist_s05_164", "only_runlist_s05", "audit_calibration", "audit_so3",
              "no_densify_joint_crosshost_decisions", "audit_progress_log", "first_claim_va_gpu6_min_key"):
        assert sm["invariants"].get(k) is True, (k, sm["invariants"].get(k))
    st = r["state"]
    stages = [c["stage"] for c in st["claims"]]
    assert stages.count("clean") == 20 and stages.count("coarse") == 96 and stages.count("so3") == 48, \
        {s_: stages.count(s_) for s_ in set(stages)}
    assert stages[:20] == ["clean"] * 20                       # clean refs claimed first
    return {"runs": sm["n_done"], "sim_h_at_6_min": round(sm["sim_time_units"] / 3600, 2)}


@test
def t32_campaign_stop_conditions():
    sys.path.insert(0, HERE)
    import campaign_sim
    out = {}
    r = campaign_sim.run_simulation(clean_check_fail=True)                 # clean check fails -> stop, no coarse run
    st = r["state"]
    assert st["stop"] and "clean check failed" in st["stop"]["reason"] and not st["fired"]["calibration"]
    assert sorted(c["run_id"] for c in st["claims"]) == sorted(
        R.make_run_id(sc, [], k, arm) for sc in ("room0", "office0") for k in range(5) for arm in ("fixed", "so3"))   # C9b
    assert len(st["claims"]) == 20 and all(c["stage"] == "clean" for c in st["claims"])
    out["clean_check"] = st["stop"]["reason"][:40]
    lv = V.load_levels("office0")["kinds"]["blur"]["levels"]
    bad = R.make_run_id("office0", [("blur", lv[1])], 0, "fixed")
    r = campaign_sim.run_simulation(check_fail_run=bad)                    # config/seed/input-hash check -> stop
    st = r["state"]
    assert st["stop"] and st["stop"]["reason"].startswith(bad) and not st["ended"] and not st["claimed"]
    n_after = sum(1 for c in st["claims"] if c["claim_ns"] > next(x["claim_ns"] for x in st["claims"] if x["run_id"] == bad))
    out["check_stop_claims_after"] = n_after                               # only claims of runs already running in parallel
    assert n_after <= 1
    fails = [R.make_run_id("office0", [("exposure", x)], 0, "fixed")
             for x in V.load_levels("office0")["kinds"]["exposure"]["levels"][:4]]
    r = campaign_sim.run_simulation(fail_runs=fails)                       # 4 runs failing after their retry -> stop
    st = r["state"]
    assert st["stop"] and "4 runs still failing" in st["stop"]["reason"], st["stop"]
    r = campaign_sim.run_simulation(fail_runs=fails[:3])                   # 3 is allowed (> 3 stops)
    assert r["state"]["stop"] is None and r["state"]["ended"]
    assert len(r["state"]["done"]) == 164
    lvp = V.load_levels("room0")["kinds"]["pose_trans"]["levels"]           # C7: a pose partner failing after its retry
    pf = R.make_run_id("room0", [("pose_trans", lvp[3])], 1, "fixed")       # -> its so3 repeat is recorded missing, the
    r = campaign_sim.run_simulation(fail_runs=[pf], keep=True)              # campaign still accounts for all 164 runs
    try:
        st = r["state"]
        so3 = R.make_run_id("room0", [("pose_trans", lvp[3])], 1, "so3")
        assert st["stop"] is None and st["ended"] and len(st["done"]) == 164, (st["stop"], len(st["done"]))
        assert st["done"][so3]["outcome"] == "partner_failed" and so3 not in [c["run_id"] for c in st["claims"]]
        assert so3 in Q.failed_runs(r["ws"]) and sorted(x["run_id"] for x in V.read_json(
            os.path.join(Q.qdir(r["ws"]), "runlist_s05.json"))["runs"]) == sorted(Q.runlist("s05"))
    finally:
        V.make_writable_tree(r["ws"])
        shutil.rmtree(r["ws"], ignore_errors=True)
    lvd = V.load_levels("room0")["kinds"]["blur"]["levels"]
    dk = R.make_run_id("room0", [("blur", lvd[2])], 1, "fixed")
    r = campaign_sim.run_simulation(stop_run=dk)                           # disk running gate -> stop
    assert r["state"]["stop"] and "running gate" in r["state"]["stop"]["reason"] and not r["state"]["ended"]
    ref = R.make_run_id("room0", [], 2, "so3")
    r = campaign_sim.run_simulation(fail_runs=[ref])                       # a clean ref failing after its retry -> stop
    assert r["state"]["stop"] and "clean reference" in r["state"]["stop"]["reason"]
    ws = fake_ws()                                                         # budget gate (plan §10) at init
    try:
        os.makedirs(os.path.join(ws, "docs"))
        tpath = os.path.join(ws, "docs", "timing.json")
        V.write_json(tpath, {"projection": {"budget_gate_reached": True, "P_h": 51.5},
                             "per_run_s": {"va": {"fixed": 1, "so3": 1}}})
        import v2_campaign as C
        dec = {"gate": "user_gate_3", "decided_by": "user", "choice": "scene_order", "timing_json_sha256": V.sha256_file(tpath),
               "P_h": 51.5, "date": "2026-12-05", "user_words": "test"}
        dpath = os.path.join(ws, "gate3.json")
        for bad in ({"choice": "cut_half"}, {"decided_by": "orchestrator"}, {"timing_json_sha256": "0" * 64}, {"P_h": 40.0},
                    {"user_words": ""}, {"user_words": "   "}, {"date": 20261205}):                                   # C5: a malformed decision never opens the gate
            V.write_json(dpath, dict(dec, **bad))
            try:
                C.init(ws, cut_decision=dpath, require_s05=False)
                raise AssertionError("init accepted a bad gate-3 decision %s" % bad)
            except RuntimeError as e:
                assert "invalid" in str(e), e
        try:
            C.init(ws, cut_decision=os.path.join(ws, "nope.json"), require_s05=False)
            raise AssertionError("init accepted a missing decision file")
        except RuntimeError as e:
            assert "not found" in str(e), e
        os.remove(dpath)
        V.write_json(dpath, dec)
        try:
            C.init(ws)
            raise AssertionError("init accepted a workspace without the s04 smoke/timing runs")
        except RuntimeError as e:
            assert "s05 not passed" in str(e) and "timing_va" in str(e) and "room0_clean_k0_so3__smoke_va" in str(e), e
        try:
            C.init(ws, require_s05=False)
            raise AssertionError("init accepted the budget gate")
        except RuntimeError as e:
            assert "budget gate" in str(e) and "50 h" in str(e), e
        C.init(ws, cut_decision=dpath, require_s05=False)
        st = V.read_json(C.state_path(ws))
        assert st["cut_decision"]["choice"] == "scene_order" and st["cut_decision"]["sha256"] == V.sha256_file(dpath)
        lv0 = V.REPLICA_LEVELS["pose_rot"][0]
        o_coarse, r_so3 = (R.make_run_id("office0", [("pose_rot", lv0)], 0, "fixed"),
                           R.make_run_id("room0", [("pose_rot", lv0)], 0, "so3"))
        e_c, e_s = {"stage": C.STAGE["coarse"], "stage_name": "coarse"}, {"stage": C.STAGE["so3"], "stage_name": "so3"}
        e_clean = {"stage": C.STAGE["clean"], "stage_name": "clean"}
        assert C.claim_key(st, r_so3, e_s) < C.claim_key(st, o_coarse, e_c)          # plan §10 (ii): room0 first
        assert C.claim_key(st, R.make_run_id("office0", [], 4, "so3"), e_clean) < C.claim_key(st, r_so3, e_s)
        assert C.claim_key({}, o_coarse, e_c) < C.claim_key({}, r_so3, e_s)          # default: plan §7 (stage, run_id)
        assert sorted(st["todo"]) == sorted(R.make_run_id(sc, [], k, arm) for sc in R.SCENE_SHORT for k in range(5)
                                            for arm in R.ARMS) and st["t"]["tool"] is None
        assert [x["run_id"] for x in V.read_json(os.path.join(Q.qdir(ws), "runlist_s05.json"))["runs"]] == \
            Q.campaign_runs()["clean"]
        try:
            C.init(ws, cut_decision=dpath, require_s05=False)
            raise AssertionError("second init accepted")
        except RuntimeError as e:
            assert "campaign state exists" in str(e), e                   # C9b
        # stall rule: a va claim beyond its lease stops
        now = st["created_ns"]
        assert C.stall_check(st, now) is None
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
    lv = V.load_levels("room0")["kinds"]["exposure"]["levels"][0]
    rid = R.make_run_id("room0", [("exposure", lv)], 0, "fixed")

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
                os.remove(RS.outp(ws, "excluded_attempts.json"))   # no excluded_attempts.json: the markers alone count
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
    """S05-6 (O10): the driver-side fingerprint equals the bash 'list sha256' (v2 s04_78's listing); va claims refuse
    undeployed code (stop); the drained check refuses while a campaign runs, holds claims or a lock is held"""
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
        Cw = mini_state(ws, [(R.make_run_id("room0", [], 0, "fixed"), "clean"), (R.make_run_id("room0", [], 1, "fixed"), "clean")])
        assert D.guarded_claim("va_gpu6", ws)[0] == R.make_run_id("room0", [], 0, "fixed")
        open(os.path.join(ws, "scripts", "a.py"), "w").write("x=2\n")            # code changed without a deploy
        rid, why = D.guarded_claim("va_gpu7", ws)
        st = V.read_json(Cw.state_path(ws))
        assert rid is None and st["stop"] and "S05-6" in st["stop"]["reason"], (rid, why, st["stop"])
        open(os.path.join(ws, "scripts", "bad\\name.py"), "w").write("b")        # unsafe names are never deployable
        try:
            C.code_fingerprint(ws)
            raise AssertionError("unsafe file name accepted")
        except ValueError:
            pass
        assert not C.code_deployed_ok(ws)[0]
        os.remove(os.path.join(ws, "scripts", "bad\\name.py"))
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
        rdir = os.path.join(ws, "outputs", "room0", "runs", "x", "a1")
        os.makedirs(rdir)
        local = os.path.join(loc, "x", "a1")
        sh = os.path.join(SCRIPTS, "s04_11_ns_local.sh")
        run = lambda *a: subprocess.run(["bash", sh] + list(a), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        universal_newlines=True)
        assert run("link", rdir, local).returncode == 0 and os.path.islink(os.path.join(rdir, "ns"))
        assert run("link", rdir, local).returncode != 0                       # never twice
        base = os.path.join(rdir, "ns", "x", "splatfacto", "run")                # written THROUGH the link, as ns-train does
        os.makedirs(os.path.join(base, "nerfstudio_models"))
        files = {"config.yml": b"output_dir: outputs/room0/runs/x/a1/ns\n", "events.out.tfevents.1": os.urandom(300000),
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
        rdir2 = os.path.join(ws, "outputs", "room0", "runs", "y", "a1")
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
def t33_campaign_concurrent_claims_and_va_driver():
    """real flock contention: 4 processes claim from one state until empty -> every run exactly once; the va dispatcher
    tick; driver_va's exit records"""
    ws = fake_ws()
    try:
        lv = V.load_levels("room0")["kinds"]["exposure"]["levels"]
        todo = [(R.make_run_id("room0", [("exposure", x)], k, "fixed"), "coarse") for x in lv for k in (0, 1)]
        todo += [(R.make_run_id("office0", [("blur", x)], k, "fixed"), "coarse")
                 for x in V.load_levels("office0")["kinds"]["blur"]["levels"] for k in (0, 1)]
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
