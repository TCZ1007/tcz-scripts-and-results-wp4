#!/usr/bin/env python3
"""EXPLORATORY, POST HOC (written after seeing outputs/backends/summary.md and scale_check.json): drift model with the
scale parameter fixed to 0 (rotation drift only), because image+depth geometry and the motion-capture reference disagree
in scale by about 1.5 % in fr1.  Not a selection under FROZEN_RULES_v4_pose.md; it only informs the next frozen step.

E1: jitter -> B1 ; no jitter -> rotation-only drift fit (if >= 10 loops)
E2: jitter -> two-component with kappa = 0 ; no jitter -> rotation-only drift fit
"""
import json, sys, time
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import s04_backends as B
F = B.F
B.SHRINK[0] = 1e-7          # kappa pinned at 0


def job(args):
    scene, k = args
    G = np.asarray(np.load(str(B.ROOT / "data/pkg" / scene / ("%s_clean" % scene) / "score/heldout.npz"))["G_train"], dtype=np.float64)
    Xs = B.make_inputs(scene, k, G)
    E, L = B.load_edges(scene, k)
    Er = E["reproj_all"]
    cells = {}
    for name in B.INPUTS:
        X = Xs[name]
        jit, _ = B.jitter_test(X, Er)
        Y1, _ = F.solve(X, Er, priors=B.priors_to(X))
        th, Xd = B.fit_drift_to_edges(X, Er + L)
        Y2, _ = F.solve(X, Er + L, priors=B.priors_to(X))
        Y5, th5 = B.two_component(X, Er + L, Y_init=Y2)
        drift_only = B.score(Xd, G)
        cells[name] = {"X": B.score(X, G), "rot_drift_only": drift_only, "two_comp_k0": B.score(Y5, G),
                       "E1": B.score(Y1, G) if jit else drift_only, "E2": B.score(Y5, G) if jit else drift_only,
                       "omega_deg": np.degrees(th[1:]).tolist(), "kappa": float(th[0])}
    json.dump({"scene": scene, "k": k, "cells": cells}, open(B.OUT / ("explore_rotonly_%s_k%d.json" % (scene, k)), "w"), indent=1)
    return scene, k


if __name__ == "__main__":
    import multiprocessing as mp
    with mp.Pool(6) as p:
        list(p.imap_unordered(job, [(s, k) for s in B.SCENES for k in B.SEEDS]))
    dec = json.load(open(B.OUT / "decision.json"))
    med = dec["median"]
    rows = ["| 场景 | 输入 | X | B0 | B3 | 仅修旋转漂移 | 两组变量(κ=0) | E1 | E2 |", "|---|---|---|---|---|---|---|---|---|"]
    for s in B.SCENES:
        docs = [json.load(open(B.OUT / ("explore_rotonly_%s_k%d.json" % (s, k)))) for k in B.SEEDS]
        for nm in B.INPUTS:
            m = lambda v: float(np.median([d["cells"][nm][v]["centre_cm"] for d in docs]))
            rows.append("| %s | %s | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f | %.2f |" % (
                s, nm, med["%s|%s|X" % (s, nm)]["centre_cm"], med["%s|%s|B0" % (s, nm)]["centre_cm"], med["%s|%s|B3" % (s, nm)]["centre_cm"],
                m("rot_drift_only"), m("two_comp_k0"), m("E1"), m("E2")))
    txt = "# 事后探索：κ 固定为 0（只修旋转漂移）。不按冻结规则选择，只供下一步参考\n\n不对齐中心 RMSE（cm），k3–k5 中位数。\n\n" + "\n".join(rows) + "\n"
    (B.OUT / "explore_rotonly.md").write_text(txt, encoding="utf-8")
    print(txt)
