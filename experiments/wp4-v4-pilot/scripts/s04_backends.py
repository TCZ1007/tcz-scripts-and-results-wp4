#!/usr/bin/env python3
"""Back-end settings B0-B7 of FROZEN_RULES_v4_pose.md on all inputs, scored against the reference, with the frozen
selection rule.  Methods read only X, the gap edges and the loop edges; the reference G is read only by the scorer.

    python s04_backends.py            # all scenes / seeds (parallel), then tables + decision
    python s04_backends.py --tables   # only rebuild the tables from outputs/backends/cells_*.json
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent
ROOT = PILOT / "data" / "tool"
BUNDLE = PILOT.parent / "wp4-v3-direct" / "code" / "wp4v3_bundle_20261216d"
LOOPS = PILOT / "outputs" / "loops"
OUT = PILOT / "outputs" / "backends"
sys.path.insert(0, str(BUNDLE / "Towards_Robuster_3DGS"))
sys.path.insert(0, str(BUNDLE / "wp2gen"))
sys.path.insert(0, str(PILOT / "sim_loop_drift"))

import fastpg as F  # noqa: E402

SCENES = ("fr1", "fr3")
SEEDS = (3, 4, 5)
INPUTS = ("Clean", "RotL5", "TransL5", "Mixed", "ScaleL4", "YawL4", "Mixed+ScaleL4", "Mixed+YawL4")
JITTERED = {"RotL5", "TransL5", "Mixed", "Mixed+ScaleL4", "Mixed+YawL4"}
DRIFTED = {"ScaleL4", "YawL4", "Mixed+ScaleL4", "Mixed+YawL4"}
VARIANTS = ("B0", "B1", "B2", "B3", "B4", "B5", "B6", "B7")
SIMPLICITY = ("B3", "B1", "B4", "B2", "B6", "B7", "B5", "B0")      # tie order of section 5 (B0 last: it is the reference)
LOOP_VARIANTS = {"B2", "B4", "B5", "B6", "B7"}
CELLS = {"fr1": {"RotL5": "fr1_pose_rot_7p34deg", "TransL5": "fr1_pose_trans_7p46cm", "Mixed": "fr1_pose_rot_2deg__pose_trans_3cm"},
         "fr3": {"RotL5": "fr3_pose_rot_4p44deg", "TransL5": "fr3_pose_trans_12p6cm", "Mixed": "fr3_pose_rot_2deg__pose_trans_3cm"}}
SCALE_L4 = {"fr1": 1.62, "fr3": 1.15}
YAW_L4 = {"fr1": 0.165, "fr3": 0.0981}
JIT_THR = 4.0
MIN_LOOPS = 10
BETWEEN_SIGMA = np.array([0.01] * 3 + [math.radians(0.5)] * 3)
SHRINK = np.array([0.05] + [math.radians(10.0)] * 3)               # kappa, omega (3)


# ------------------------------------------------------------------------------------------------ inputs
def load_X(scene, cell):
    return np.asarray(np.load(str(ROOT / "data/pkg" / scene / cell / "train/X.npz"), allow_pickle=False)["X"], dtype=np.float64)


def make_inputs(scene, k, G):
    import v2_pert as VP

    X = {"Clean": G.copy()}
    for nm, cell in CELLS[scene].items():
        X[nm] = load_X(scene, "%s_k%d" % (cell, k))
    X["ScaleL4"] = VP.perturb_poses("drift_scale", SCALE_L4[scene], G)[0]
    X["YawL4"] = VP.perturb_poses("drift_yaw", YAW_L4[scene], G)[0]
    J = F.inv(G) @ X["Mixed"]                                     # per-frame Mixed perturbation in the camera frame
    for d in ("ScaleL4", "YawL4"):
        X["Mixed+" + d] = X[d] @ J
    return X


# ------------------------------------------------------------------------------------------------ edges
def load_edges(scene, k):
    g = np.load(str(LOOPS / ("gap_%s_k%d.npz" % (scene, k))))
    E = {v: [(int(i), int(j), Z) for (i, j), Z in zip(g[v + "_pairs"], g[v + "_Z"])] for v in ("kabsch", "reproj_all")}
    lz = np.load(str(LOOPS / ("loops_%s_k%d.npz" % (scene, k))))
    L = [(int(i), int(j), Z) for (i, j), Z in zip(lz["pairs"], lz["Z"])]
    return E, L


def gap1_resid(P, E):
    Es = [(i, j, Z) for i, j, Z in E if j - i == 1]
    ii = np.array([e[0] for e in Es]); jj = np.array([e[1] for e in Es]); Z = np.array([e[2] for e in Es])
    D = F.inv(Z) @ F.inv(P[jj]) @ P[ii]
    return float(np.median(np.linalg.norm(D[:, :3, 3], axis=1))), float(np.median(F.rot_angle_deg(D[:, :3, :3])))


def jitter_test(X, E):
    Ye, _ = F.solve(X, E, priors=(), fixed=(0,), max_iters=100)
    rx, ry = gap1_resid(X, E), gap1_resid(Ye, E)
    ratio = (rx[0] / ry[0], rx[1] / ry[1])
    return bool(ratio[0] > JIT_THR or ratio[1] > JIT_THR), ratio


# ------------------------------------------------------------------------------------------------ drift model
def path_s(X):
    d = np.linalg.norm(np.diff(X[:, :3, 3], axis=0), axis=1)
    L = np.concatenate([[0.0], np.cumsum(d)])
    return L / max(L[-1], 1e-9)


def apply_drift(X, theta, s):
    kappa, w = theta[0], np.asarray(theta[1:4])
    Rs = F.so3_exp(s[:, None] * w[None, :])
    C = X[:, :3, 3]
    dC = np.einsum("nij,nj->ni", Rs[:-1], np.diff(C, axis=0)) * (1.0 + kappa)
    out = X.copy()
    out[:, :3, :3] = Rs @ X[:, :3, :3]
    out[:, :3, 3] = C[0] + np.concatenate([np.zeros((1, 3)), np.cumsum(dC, axis=0)])
    return out


def _irls_fit(resid_terms, theta0, iters=6):
    """minimise sum rho_H(|e_t(theta)|) + |theta / SHRINK|^2 / 2 by IRLS around scipy least_squares."""
    from scipy.optimize import least_squares

    th = np.asarray(theta0, dtype=np.float64)
    for _ in range(iters):
        r = np.linalg.norm(resid_terms(th), axis=1)
        w = np.where(r > 1.0, 1.0 / np.maximum(r, 1e-12), 1.0)
        sw = np.sqrt(w)[:, None]
        sol = least_squares(lambda t: np.concatenate([(resid_terms(t) * sw).ravel(), t / SHRINK]), th, method="lm", x_scale=SHRINK)
        if np.abs(sol.x - th).max() < 1e-9:
            th = sol.x
            break
        th = sol.x
    return th


def fit_drift_to_edges(X, terms):
    """theta such that D_theta(X) agrees with the relative measurements (gap edges + loops)."""
    s = path_s(X)
    ii = np.array([t[0] for t in terms]); jj = np.array([t[1] for t in terms])
    Zinv = F.inv(np.array([t[2] for t in terms]))

    def res(th):
        Xp = apply_drift(X, th, s)
        return F.se3_log(Zinv @ F.inv(Xp[jj]) @ Xp[ii]) / F.EDGE_SIGMA
    th = _irls_fit(res, np.zeros(4))
    return th, apply_drift(X, th, s)


def fit_drift_to_poses(X, Y, theta0):
    s = path_s(X)

    def res(th):
        return F.se3_log(F.inv(apply_drift(X, th, s)) @ Y) / F.PRIOR_SIGMA
    return _irls_fit(res, theta0)


def priors_to(T):
    return [(i, T[i], F.PRIOR_SIGMA) for i in range(len(T))]


def two_component(X, terms, Y_init=None, rounds=8):
    """B5: pose graph with per-camera priors toward D_theta(X), theta and Y by block-coordinate descent."""
    s = path_s(X)
    th = np.zeros(4)
    Y = Y_init
    for _ in range(rounds):
        Xd = apply_drift(X, th, s)
        Y, rec = F.solve(Xd if Y is None else Y, terms, priors=priors_to(Xd))
        th_new = fit_drift_to_poses(X, Y, th)
        if np.abs(th_new - th).max() < 1e-7:
            th = th_new
            break
        th = th_new
    Xd = apply_drift(X, th, s)
    Y, rec = F.solve(Y, terms, priors=priors_to(Xd))
    return Y, th


# ------------------------------------------------------------------------------------------------ scoring
def aligned_ate_cm(P, G):
    a, b = P[:, :3, 3], G[:, :3, 3]
    ca, cb = a.mean(0), b.mean(0)
    U, S, Vt = np.linalg.svd((a - ca).T @ (b - cb))
    D = np.eye(3); D[2, 2] = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ D @ U.T
    return float(np.sqrt((((a - ca) @ R.T + cb - b) ** 2).sum(1).mean()) * 100.0)


def score(P, G):
    c, r = F.metrics(P, G)
    return {"centre_cm": c, "rot_deg": r, "ate_cm": aligned_ate_cm(P, G)}


# ------------------------------------------------------------------------------------------------ one (scene, seed)
def run_job(args):
    scene, k = args
    t0 = time.time()
    G = np.asarray(np.load(str(ROOT / "data/pkg" / scene / ("%s_clean" % scene) / "score/heldout.npz"), allow_pickle=False)["G_train"], dtype=np.float64)
    Xs = make_inputs(scene, k, G)
    E, L = load_edges(scene, k)
    Ek, Er = E["kabsch"], E["reproj_all"]
    n_loops = len(L)
    use_loops = n_loops >= MIN_LOOPS
    cells = {}
    for name in INPUTS:
        X = Xs[name]
        out = {"X": score(X, G)}
        Y0, _ = F.solve(X, Ek, priors=priors_to(X))
        out["B0"] = score(Y0, G)
        if name == "Clean":
            ys = np.load(str(ROOT / "outputs" / scene / "traj" / ("%s_clean_k%d_robust" % (scene, k)) / "Y.npz"))["Y"]
            out["B0_vs_stored_max_m"] = float(np.abs(Y0[:, :3, 3] - ys[:, :3, 3]).max())
        Y1, _ = F.solve(X, Er, priors=priors_to(X))
        out["B1"] = score(Y1, G)
        Y2, _ = F.solve(X, Er + L, priors=priors_to(X))
        out["B2"] = score(Y2, G)
        jit, ratio = jitter_test(X, Er)
        out["jitter_test"] = {"jitter": jit, "ratio_trans": ratio[0], "ratio_rot": ratio[1], "truth": name in JITTERED}
        out["B3"] = out["B1"] if jit else out["X"]
        if use_loops:
            th_d, Xd = fit_drift_to_edges(X, Er + L)
            out["drift_fit_theta"] = [float(th_d[0]), *np.degrees(th_d[1:]).tolist()]
            drift_only = score(Xd, G)
        else:
            drift_only = out["X"]
        out["B4"] = out["B2"] if jit else drift_only
        Y5, th5 = two_component(X, Er + L, Y_init=Y2)
        out["B5"] = score(Y5, G)
        out["B5_theta"] = [float(th5[0]), *np.degrees(th5[1:]).tolist()]
        between = [(i, i + 1, F.inv(X[i + 1]) @ X[i], BETWEEN_SIGMA) for i in range(len(X) - 1)]
        Y6, _ = F.solve(X, Er + L + between, priors=(), fixed=(0,), max_iters=100)
        out["B6"] = score(Y6, G)
        out["B7"] = out["B5"] if jit else drift_only
        cells[name] = out
        print("%s k%d %-14s X %.2f | B0 %.2f B1 %.2f B2 %.2f B3 %.2f B4 %.2f B5 %.2f B6 %.2f B7 %.2f | jitter %s (%.1f/%.1f)" % (
            scene, k, name, out["X"]["centre_cm"], *[out[v]["centre_cm"] for v in VARIANTS[:]],
            jit, ratio[0], ratio[1]), flush=True)
    doc = {"scene": scene, "k": k, "n_loops": n_loops, "use_loops": use_loops, "cells": cells, "wall_s": round(time.time() - t0, 1)}
    json.dump(doc, open(OUT / ("cells_%s_k%d.json" % (scene, k)), "w"), indent=1)
    return scene, k


# ------------------------------------------------------------------------------------------------ tables + decision
def tables():
    docs = {(d["scene"], d["k"]): d for d in (json.load(open(p)) for p in sorted(OUT.glob("cells_*.json")))}
    gate = {}
    for s in SCENES:
        gs = [json.load(open(LOOPS / ("gate1_%s_k%d.json" % (s, k)))) for k in SEEDS]
        gate[s] = {"pass_all_seeds": all(g["pass"] for g in gs), "per_seed": gs}
    med = {}
    for s in SCENES:
        for nm in INPUTS:
            for v in ("X",) + VARIANTS:
                vals = [docs[(s, k)]["cells"][nm][v] for k in SEEDS if (s, k) in docs]
                med[(s, nm, v)] = {m: float(np.median([x[m] for x in vals])) for m in ("centre_cm", "rot_deg", "ate_cm")}
    L = ["# 第四轮位姿部分：后端设置比较（不对齐中心 RMSE，cm；k3–k5 中位数）", ""]
    L.append("闸门 1（回环边质量，评分侧）：" + "；".join("%s %s" % (s, "通过" if gate[s]["pass_all_seeds"] else "未通过") for s in SCENES))
    for s in SCENES:
        for g in gate[s]["per_seed"]:
            L.append("- %s k%d：回环 %d 条，中位误差 %s，间隔 10 边 %s，粗差 %s" % (
                s, g["k"], g.get("n_loops", 0), g.get("loop_median_cm_deg"), g.get("gap10_median_cm_deg"), g.get("gross_fraction")))
    for s in SCENES:
        L += ["", "## %s" % s, "", "| 输入 | X | " + " | ".join(VARIANTS) + " |", "|---" * (len(VARIANTS) + 2) + "|"]
        for nm in INPUTS:
            L.append("| %s | %.2f | " % (nm, med[(s, nm, "X")]["centre_cm"]) + " | ".join("%.2f" % med[(s, nm, v)]["centre_cm"] for v in VARIANTS) + " |")
        L += ["", "旋转 RMS（°）：", "", "| 输入 | X | " + " | ".join(VARIANTS) + " |", "|---" * (len(VARIANTS) + 2) + "|"]
        for nm in INPUTS:
            L.append("| %s | %.2f | " % (nm, med[(s, nm, "X")]["rot_deg"]) + " | ".join("%.2f" % med[(s, nm, v)]["rot_deg"] for v in VARIANTS) + " |")
        L += ["", "对齐后 ATE（cm）：", "", "| 输入 | X | " + " | ".join(VARIANTS) + " |", "|---" * (len(VARIANTS) + 2) + "|"]
        for nm in INPUTS:
            L.append("| %s | %.2f | " % (nm, med[(s, nm, "X")]["ate_cm"]) + " | ".join("%.2f" % med[(s, nm, v)]["ate_cm"] for v in VARIANTS) + " |")
    # admissibility and selection (section 5)
    adm, fails, mean = {}, {}, {}
    for v in VARIANTS:
        bad = []
        for s in SCENES:
            for nm in INPUTS:
                ref_c = min(med[(s, nm, "X")]["centre_cm"], med[(s, nm, "B0")]["centre_cm"])
                ref_r = min(med[(s, nm, "X")]["rot_deg"], med[(s, nm, "B0")]["rot_deg"])
                m = med[(s, nm, v)]
                if m["centre_cm"] > ref_c + 0.3 or m["rot_deg"] > ref_r + 0.3:
                    bad.append("%s %s (%.2f cm / %.2f° vs %.2f / %.2f)" % (s, nm, m["centre_cm"], m["rot_deg"], ref_c, ref_r))
        selectable = not (v in LOOP_VARIANTS and not all(gate[s]["pass_all_seeds"] for s in SCENES))
        adm[v] = (not bad) and selectable
        fails[v] = bad + ([] if selectable else ["闸门 1 未通过：含回环，不参与选择"])
        mean[v] = float(np.mean([med[(s, nm, v)]["centre_cm"] for s in SCENES for nm in INPUTS]))
    L += ["", "## 判定（第 5 节）", "", "| 设置 | 16 格平均 M（cm） | 可接受 | 不满足的格子 |", "|---|---|---|---|"]
    for v in VARIANTS:
        L.append("| %s | %.2f | %s | %s |" % (v, mean[v], "是" if adm[v] else "否", "；".join(fails[v][:6]) + (" …" if len(fails[v]) > 6 else "")))
    ok = [v for v in VARIANTS if adm[v]]
    if ok:
        best = min(mean[v] for v in ok)
        tied = [v for v in ok if mean[v] <= best + 0.1]
        chosen = min(tied, key=SIMPLICITY.index)
        L += ["", "**选中：%s**（可接受的设置中平均 M 最小或在 0.1 cm 内最简单）" % chosen]
    else:
        chosen = None
        L += ["", "**没有可接受的设置。**"]
    # drift claims
    L += ["", "## 关于修正 drift 的说法（两个场景都要 M ≤ M_X − 0.3 cm）", ""]
    for v in VARIANTS:
        claims = [nm for nm in INPUTS if nm in DRIFTED and all(med[(s, nm, v)]["centre_cm"] <= med[(s, nm, "X")]["centre_cm"] - 0.3 for s in SCENES)]
        L.append("- %s：%s" % (v, "、".join(claims) if claims else "无"))
    # jitter test check
    L += ["", "## 抖动判断（阈值 4，开发数据 = k3/k4 的单一退化输入）", ""]
    wrong_dev, wrong_new, n_dev, n_new = [], [], 0, 0
    for (s, k), d in sorted(docs.items()):
        for nm in INPUTS:
            jt = d["cells"][nm]["jitter_test"]
            new = (k == 5) or nm.startswith("Mixed+")
            ok_ = jt["jitter"] == jt["truth"]
            if new:
                n_new += 1
                if not ok_: wrong_new.append("%s k%d %s (比值 %.1f / %.1f)" % (s, k, nm, jt["ratio_trans"], jt["ratio_rot"]))
            else:
                n_dev += 1
                if not ok_: wrong_dev.append("%s k%d %s (比值 %.1f / %.1f)" % (s, k, nm, jt["ratio_trans"], jt["ratio_rot"]))
    L.append("- 开发数据：%d 个中错 %d 个%s" % (n_dev, len(wrong_dev), "：" + "；".join(wrong_dev) if wrong_dev else ""))
    L.append("- 新数据（k5 和组合输入）：%d 个中错 %d 个%s" % (n_new, len(wrong_new), "：" + "；".join(wrong_new) if wrong_new else ""))
    rr = sorted((d["cells"][nm]["jitter_test"]["truth"], max(d["cells"][nm]["jitter_test"]["ratio_trans"], d["cells"][nm]["jitter_test"]["ratio_rot"]))
                for d in docs.values() for nm in INPUTS)
    L.append("- 比值范围：无抖动 %.1f–%.1f；有抖动 %.1f–%.1f" % (
        min(x for t, x in rr if not t), max(x for t, x in rr if not t), min(x for t, x in rr if t), max(x for t, x in rr if t)))
    L += ["", "## B0 复现第三轮存档（Clean）", ""]
    for (s, k), d in sorted(docs.items()):
        L.append("- %s k%d：与存档 Y.npz 的最大中心差 %.2e m；回环 %d 条" % (s, k, d["cells"]["Clean"]["B0_vs_stored_max_m"], d["n_loops"]))
    (OUT / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    json.dump({"chosen": chosen, "admissible": adm, "mean_M": mean,
               "median": {"|".join(k): v for k, v in med.items()}}, open(OUT / "decision.json", "w"), indent=1)
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tables", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if not a.tables:
        import multiprocessing as mp

        jobs = [(s, k) for s in SCENES for k in SEEDS]
        with mp.Pool(6) as p:
            for s, k in p.imap_unordered(run_job, jobs):
                print("done", s, k, flush=True)
    tables()


if __name__ == "__main__":
    main()
