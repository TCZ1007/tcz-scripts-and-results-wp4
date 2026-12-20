#!/usr/bin/env python
"""Formal analysis of the WP4 experiment, following the rules fixed before any va result (summary doc 9.2 / 9.3).
Round 1 on tool (实验计划.md): the same rules and numbers; only the levels next to WP2's critical points were run, so cells
without data are skipped, and two tables are added (critical point per method, cost per method).

    python analyze.py --out <report dir> [--seeds 0]  (needs the environment variables WP2, WP2_ARCHIVE, OUT, REPO, see env.sh)

Main score: local PSNR, paired per held-out view.  Writes cells.csv, winners.csv and report.md.

Winner of a (kind, level): A = best method by the mean over scenes and seeds.  A beats B if the paired advantage is
>= 0.2 dB, has the same sign in every seed and in both scenes.  All methods A does not beat are tied with it; a tie
goes to the one with the fewest parameters.  Drift: the winner's ATE must not exceed fixed's by more than 0.2 cm,
otherwise the cell is marked "map better, trajectory worse".  Side effects: on clean and on the kinds a method does
not target, its score must not be more than 0.1 dB below fixed.
--score localw: the same analysis with the held-out poses registered over ~5 training images instead of 2, which does not
charge a method without pose correction the jitter of its two neighbours.
--blur-lpips T: additionally judge blur by local LPIPS with threshold T (the threshold is still to be agreed).
Blur is also shown on the sharpest third of the held-out images alone (slowest camera, from the ground-truth poses): the
others carry real motion blur, so a sharper render scores lower PSNR on them.
--seeds: repeats k used (report v1: 0; report v2: 0,1); other repeats (WP2's clean k2-k4, stage E) are left out.
Critical point of a method (实验计划.md §5): first level of the window whose loss from the method's own clean exceeds
COLLAPSE, written as an interval of the tested levels; next to it WP2's own fixed / so3 interval, read from WP2's report
table $WP2_ARCHIVE/outputs/<scene>/report_val_frozen/levels.csv (aligned score, all 6 levels).
Cost per method: training time, peak GPU memory (cost.json of each run trained here) and Gaussians (val_record.json),
mean over the clean runs; fixed / so3 from the stage-A retrains.
"""
from __future__ import annotations

import argparse
import csv
import json
import os

import numpy as np

import formal as F

# in order of number of parameters; so3 = WP2's (pose learning rate 1e-4), so3hi = the same with 1e-3
METHODS = ["fixed", "exp_linear", "so3", "so3hi", F.MAIN, F.BLUR]
SHORT = {"fixed": "fixed", "exp_linear": "exp", "so3": "so3", "so3hi": "so3hi", F.MAIN: "so3hi+exp", F.BLUR: "so3hi+exp+blur"}
TARGET = {"exp_linear": ["exposure"], "so3": F.POSE, "so3hi": F.POSE, F.MAIN: F.POSE + ["exposure"], F.BLUR: F.POSE + ["exposure", "blur"]}
DRIFT = ("drift_scale", "drift_yaw")
MIN_ADV, SIDE, COLLAPSE, ATE_MARGIN, N_BOOT = 0.2, -0.1, 1.0, 0.2, 2000
PARAMS = {"fixed": "0", "exp_linear": "1", "so3": "6", "so3hi": "6", F.MAIN: "7", F.BLUR: "7 + 6, + 1 global"}   # per frame


def load(c, rows):
    """{(scene, kind, level, k, method): {"st": {score type: {view: {metric}}}, "ate": cm}}"""
    out = {}
    for r in sorted(rows, key=lambda x: x["action"] != "train"):        # WP2's own run wins over a WP4 control retrain
        d = F.eval_dir(c, r)
        if not F.metrics_ok(d):
            continue
        st = F.read_json(os.path.join(d, "val_metrics.json"))["score_types"]
        for x in ("local", "localw", "unaligned"):
            st.setdefault(x, st["local"] if x == "localw" else st["aligned"])                             # identity alignment: the scores coincide
        rec = F.read_json(os.path.join(d, "val_record.json"))
        out[(r["scene"], r["kind"], int(r["level"]), int(r["k"]), r["method"])] = {
            "st": st, "ate": rec["trajectory"]["after"]["ate_trans_cm"]}
    return out


def views(run, st, metric):
    s = -1.0 if metric == "lpips" else 1.0                              # larger is better
    return {v: s * x[metric] for v, x in run["st"][st].items()}


def paired(D, kind, lv, a, b, st, metric):
    """{scene: {k: per-view differences a - b}} over the runs both methods have"""
    out = {}
    for (sc, kd, l, k, m) in D:
        if (kd, l, m) == (kind, lv, a) and (sc, kd, l, k, b) in D:
            A, B = views(D[(sc, kd, l, k, a)], st, metric), views(D[(sc, kd, l, k, b)], st, metric)
            out.setdefault(sc, {})[k] = np.array([A[v] - B[v] for v in sorted(set(A) & set(B))])
    return out


def mean_of(p):
    """mean over views, then seeds, then scenes (each scene counts the same)"""
    return float(np.mean([np.mean([d.mean() for d in s.values()]) for s in p.values()])) if p else float("nan")


def boot_ci(p, rng):
    """95% interval: resample seeds within a scene, then views within a seed"""
    if not p:
        return float("nan"), float("nan")
    tot = np.zeros(N_BOOT)
    for s in p.values():
        ks = sorted(s)
        acc = np.zeros(N_BOOT)
        for _ in ks:
            pick = rng.integers(0, len(ks), N_BOOT)
            for j, k in enumerate(ks):
                w = np.where(pick == j)[0]
                if len(w):
                    d = s[k]
                    acc[w] += d[rng.integers(0, len(d), (len(w), len(d)))].mean(1)
        tot += acc / len(ks)
    return tuple(np.percentile(tot / len(p), [2.5, 97.5]))


def beats(p, thr):
    ms = [d.mean() for s in p.values() for d in s.values()]
    return bool(ms) and mean_of(p) >= thr and all(m > 0 for m in ms)


def mean_score(D, kind, lv, m, st, metric):
    by = {}
    for (sc, kd, l, k, mm), run in D.items():
        if (kd, l, mm) == (kind, lv, m):
            by.setdefault(sc, []).append(np.mean(list(views(run, st, metric).values())))
    return float(np.mean([np.mean(x) for x in by.values()])) if by else float("nan")


def slow_views(c):
    """names of the third of each scene's val images taken with the slowest camera (least real motion blur)"""
    out = {}
    for sc, long in F.SCENES.items():
        fr = sorted(F.read_json(os.path.join(c.wp2, "data", long, "split.json"))["frames"], key=lambda f: float(f["rgb_ts"]))
        T = np.array([f["c2w_cv"] for f in fr], dtype=float)
        t = np.array([float(f["rgb_ts"]) for f in fr])
        sp = {}
        for i, f in enumerate(fr):
            if f["split"] != "val":
                continue
            a, b = max(i - 1, 0), min(i + 1, len(fr) - 1)
            ang = np.arccos(np.clip((np.trace(T[a, :3, :3].T @ T[b, :3, :3]) - 1) / 2, -1, 1))
            sp[f["rgb"]] = (ang + np.linalg.norm(T[b, :3, 3] - T[a, :3, 3]) / 1.3) / (t[b] - t[a])     # 1.3 m: typical depth
        out[sc] = set(sorted(sp, key=sp.get)[: len(sp) // 3])
    return out


def ate_diff(D, kind, lv, m):
    d = [run["ate"] - D[(sc, kd, l, k, "fixed")]["ate"] for (sc, kd, l, k, mm), run in D.items()
         if (kd, l, mm) == (kind, lv, m) and (sc, kd, l, k, "fixed") in D]
    return max(d) if d else float("nan")


def judge(D, kind, lv, st, metric, thr, rng):
    have = [m for m in METHODS if any(key[1:3] == (kind, lv) and key[4] == m for key in D)]
    if "fixed" not in have or len(have) < 2:
        return None
    # compare on the common (scene, seed) set only
    sets = [{(sc, k) for (sc, kd, l, k, mm) in D if (kd, l, mm) == (kind, lv, m)} for m in have]
    common = set.intersection(*sets)
    if not common:
        return None
    sub = {key: v for key, v in D.items() if key[1:3] == (kind, lv) and (key[0], key[3]) in common}
    best = max(have, key=lambda m: mean_score(sub, kind, lv, m, st, metric))
    tied = [m for m in have if m == best or not beats(paired(sub, kind, lv, best, m, st, metric), thr)]
    win = min(tied, key=METHODS.index)
    adv = paired(sub, kind, lv, win, "fixed", st, metric)
    lo, hi = boot_ci(adv, rng)
    scenes, seeds = {x[0] for x in common}, {x[1] for x in common}
    note = []
    if len(tied) > 1:
        note.append("tie: " + ", ".join(SHORT[m] for m in tied))
    if kind in DRIFT and win != "fixed" and ate_diff(sub, kind, lv, win) > ATE_MARGIN:
        note.append("map better, trajectory worse (ATE %+.2f cm)" % ate_diff(sub, kind, lv, win))
    if len(scenes) < 2:
        note.append("one scene only")
    if len(seeds) < 2:
        note.append("one seed")
    miss = [SHORT[m] for m in METHODS if m not in have]
    if miss:
        note.append("not run: " + ", ".join(miss))
    return dict(kind=kind, level=lv, winner=win, best=best, gain_over_fixed=mean_of(adv), ci_low=lo, ci_high=hi,
                scenes=len(scenes), seeds=len(seeds), note="; ".join(note))


def loss_from_clean(D, kind, lv, m, st):
    """own clean minus this level, mean over the scenes that have both (as in the gain / loss table)"""
    per = []
    for sc in F.SCENES:
        d = {k2: v for k2, v in D.items() if k2[0] == sc}
        x = mean_score(d, "clean", 0, m, st, "psnr") - mean_score(d, kind, lv, m, st, "psnr")
        if x == x:
            per.append(x)
    return float(np.mean(per)) if per else float("nan")


def interval(losses):
    """[(level, loss)] of the tested levels, ascending -> where the loss first exceeds COLLAPSE"""
    for j, (lv, x) in enumerate(losses):
        if x > COLLAPSE:
            return "<= L%d" % lv if j == 0 else "L%d-L%d" % (losses[j - 1][0], lv)
    return "> L%d" % losses[-1][0]


def wp2_critical(c):
    """{(scene, kind, arm): interval} from WP2's own report table (aligned PSNR, all 6 levels); {} if it is missing"""
    out = {}
    for sc in F.SCENES:
        p = os.path.join(c.arch, "outputs", sc, "report_val_frozen", "levels.csv")
        if not os.path.exists(p):
            continue
        by = {}
        with open(p, newline="") as fh:
            for r in csv.DictReader(fh):
                if r["score_type"] == "aligned" and r["coarse"] in ("True", "true", "1") and r["delta_psnr"] not in ("", "nan"):
                    by.setdefault((r["kind"], r["arm"]), []).append((float(r["level"]), float(r["delta_psnr"])))
        for (kd, arm), v in by.items():
            if len(v) == 6:
                out[(sc, kd, arm)] = interval([(i + 1, x) for i, (_, x) in enumerate(sorted(v))])
    return out


def critical_table(c, D, st):
    """实验计划.md §5: per kind and method, where the loss from the method's own clean first exceeds COLLAPSE"""
    W = wp2_critical(c)
    md = ["", "## Critical point per method (first level more than %.0f dB below the method's own clean, %s PSNR)" % (COLLAPSE, st),
          "", "Interval between tested levels (window only); per-level loss in dB.  WP2 = its own interval for fixed / so3 "
          "(aligned PSNR, all 6 levels, fr1 / fr3; %s).  Blur: PSNR does not drop, judge it by the LPIPS tables." % (
              "from $WP2_ARCHIVE/outputs/<scene>/report_val_frozen/levels.csv" if W else "WP2's levels.csv not found"),
          "", "| kind | method | loss per level | critical point | WP2 fixed | WP2 so3 |", "|---|---|---|---|---|---|"]
    for kd in F.KINDS:
        w = ["%s / %s" % (W.get(("fr1", kd, arm), "–"), W.get(("fr3", kd, arm), "–")) for arm in ("fixed", "so3")]
        for m in METHODS:
            losses = [(lv, loss_from_clean(D, kd, lv, m, st)) for lv in F.WIN[kd]]
            losses = [(lv, x) for lv, x in losses if x == x]
            if losses:
                md.append("| %s | %s | %s | %s | %s | %s |" % (kd, SHORT[m], ", ".join("L%d %.2f" % x for x in losses),
                                                            interval(losses), w[0], w[1]))
    return md


def cost_table(c, rows):
    """training time, peak GPU memory, Gaussians: mean over the clean runs trained here (cost.json, val_record.json)"""
    acc = {}
    for r in rows:
        if r["action"] != "train" or r["kind"] != "clean":
            continue
        try:
            cost = F.read_json(os.path.join(F.train_dir(c, r), "cost.json"))
            rec = F.read_json(os.path.join(F.eval_dir(c, r), "val_record.json"))
        except (OSError, ValueError):
            continue
        acc.setdefault(r["method"], []).append((cost["process_time_s"] / 60, cost["peak_gpu_mem_allocated_mb"] / 1024,
                                                rec["n_gaussians"] / 1e6))
    md = ["", "## Cost per method (clean runs trained here; fixed / so3 = the stage-A retrains)", "",
          "| method | runs | training min | peak GPU memory GiB | Gaussians (M) | parameters per frame |", "|---|---|---|---|---|---|"]
    for m in METHODS:
        if m in acc:
            x = np.mean(np.array(acc[m]), axis=0)
            md.append("| %s | %d | %.1f | %.2f | %.2f | %s |" % (SHORT[m], len(acc[m]), x[0], x[1], x[2], PARAMS[m]))
    return md if acc else md + ["not available yet"]


def fmt(x, d=2, sign=True):
    return "–" if x != x else (("%+.*f" if sign else "%.*f") % (d, x))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--score", default="local", choices=["local", "localw", "aligned", "tto"], help="score type of the main analysis")
    ap.add_argument("--blur-lpips", type=float, default=0.0)
    ap.add_argument("--seeds", default="0,1", help="repeats k to use, comma list (report v1: 0, report v2: 0,1)")
    a = ap.parse_args()
    c = F.Ctx()
    seeds = {int(x) for x in a.seeds.split(",") if x != ""}
    rows = [r for r in F.load_plan(c) if int(r["k"]) in seeds]
    D = load(c, rows)
    if not D:
        raise SystemExit("no finished runs")
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(20261211)
    cells = [("clean", 0)] + [(kd, i) for kd in F.KINDS for i in range(1, 7)]
    st = a.score

    with open(os.path.join(a.out, "cells.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["scene", "kind", "level", "k", "method", "ate_cm"] + ["%s_%s" % (s, m) for s in ("aligned", "local", "localw", "tto")
                                                                         for m in ("psnr", "ssim", "lpips")])
        for key in sorted(D):
            run = D[key]
            w.writerow(list(key) + ["%.4f" % run["ate"]] + ["%.5f" % np.mean([v[m] for v in run["st"][s].values()])
                                                          for s in ("aligned", "local", "localw", "tto") for m in ("psnr", "ssim", "lpips")])
    wins = [j for j in (judge(D, kd, l, st, "psnr", MIN_ADV, rng) for kd, l in cells) if j]
    with open(os.path.join(a.out, "winners.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, ["kind", "level", "winner", "best", "gain_over_fixed", "ci_low", "ci_high", "scenes", "seeds", "note"])
        w.writeheader()
        w.writerows(wins)

    md = ["# WP4 formal results (%s PSNR)" % st, "", "%d finished runs, repeats k = %s." % (len(D), ",".join(map(str, sorted(seeds)))), "", "## Winner per degradation and level",
          "", "Cell = winner and its gain over fixed in dB; plain = the methods are tied, the simplest is shown; * = see notes.",
          "", "| kind | " + " | ".join("L%d" % i for i in range(1, 7)) + " |", "|---|" + "---|" * 6]
    W = {(x["kind"], x["level"]): x for x in wins}

    def cell(x):
        if not x:
            return "–"
        tie = "tie:" in x["note"]
        t = SHORT[x["winner"]] + ("" if x["winner"] == "fixed" else " " + fmt(x["gain_over_fixed"]))
        return (t if tie else "**%s**" % t) + ("*" if "trajectory" in x["note"] else "")
    for kd in F.KINDS:
        md.append("| %s | " % kd + " | ".join(cell(W.get((kd, i))) for i in range(1, 7)) + " |")
    md += ["", "clean: " + cell(W.get(("clean", 0))), "", "## Notes", ""]
    md += ["- %s L%d: %s" % (x["kind"], x["level"], n) for x in wins for n in x["note"].split("; ")
           if n.startswith("map better") or n == "one scene only"] or ["none"]
    md += ["", "Ties, missing methods and seed counts per cell: winners.csv."]

    md += ["", "## Gain over fixed / loss from own clean (dB)", "", "Collapse = first level whose loss from clean exceeds %.0f dB." % COLLAPSE,
           "", "| kind | method | " + " | ".join("L%d" % i for i in range(1, 7)) + " | collapse |", "|---|---|" + "---|" * 7]
    for kd in F.KINDS:
        for m in METHODS:
            row, coll = [], "–"
            for i in range(1, 7):
                g = mean_of(paired(D, kd, i, m, "fixed", st, "psnr")) if m != "fixed" else 0.0
                # loss: same scenes on both sides
                per = []
                for sc in F.SCENES:
                    d = {k2: v for k2, v in D.items() if k2[0] == sc}
                    x = mean_score(d, "clean", 0, m, st, "psnr") - mean_score(d, kd, i, m, st, "psnr")
                    if x == x:
                        per.append(x)
                loss = float(np.mean(per)) if per else float("nan")
                if coll == "–" and loss == loss and loss > COLLAPSE:
                    coll = "L%d" % i
                row.append("–" if loss != loss and g != g else "%s / %s" % (fmt(g), fmt(loss, sign=False)))
            if any(x != "–" for x in row if x != "+0.00 / –"):
                md.append("| %s | %s | %s | %s |" % (kd, SHORT[m], " | ".join(row), coll))

    md += critical_table(c, D, st) + cost_table(c, rows)
    md += ["", "## Side effects (clean and untargeted kinds; must not be below %.1f dB)" % SIDE, ""]
    flagged = []
    for m in METHODS[1:]:
        for kd, l in cells:
            if kd in TARGET[m]:
                continue
            p = paired(D, kd, l, m, "fixed", st, "psnr")
            if p and mean_of(p) < SIDE:
                lo, hi = boot_ci(p, rng)
                flagged.append("- **%s** on %s L%d: %+.2f dB [%.2f, %.2f]" % (SHORT[m], kd, l, mean_of(p), lo, hi))
    md += flagged or ["none"]

    md += ["", "## Motion-blur model: with it minus without it", "", "| kind | level | local PSNR | local LPIPS | tto PSNR |",
           "|---|---|---|---|---|"]
    for kd, l in cells:
        p = [paired(D, kd, l, F.BLUR, F.MAIN, s, x) for s, x in (("local", "psnr"), ("local", "lpips"), ("tto", "psnr"))]
        if p[0]:
            md.append("| %s | %s | %s | %s | %s |" % (kd, "L%d" % l if l else "", fmt(mean_of(p[0])), fmt(-mean_of(p[1]), 3), fmt(mean_of(p[2]))))
    md += ["", "## Pose learning rate: so3hi (1e-3) minus WP2's so3 (1e-4)", "", "| kind | level | local PSNR | 95% | ATE so3 -> so3hi (cm) |",
           "|---|---|---|---|---|"]
    for kd, l in cells:
        p = paired(D, kd, l, "so3hi", "so3", st, "psnr")
        if p:
            lo, hi = boot_ci(p, rng)
            ate = [np.mean([v["ate"] for k2, v in D.items() if k2[1:3] == (kd, l) and k2[4] == m]) for m in ("so3", "so3hi")]
            md.append("| %s | %s | %s | [%.2f, %.2f] | %.2f -> %.2f |" % (kd, "L%d" % l if l else "", fmt(mean_of(p)), lo, hi, ate[0], ate[1]))
    md += ["", "## Interaction of pose and exposure correction (dB, > 0 = more than additive)", ""]
    inter = []
    for kd, l in cells:
        p = [paired(D, kd, l, F.MAIN, "so3hi", st, "psnr"), paired(D, kd, l, "exp_linear", "fixed", st, "psnr")]
        if all(p):
            inter.append("- %s L%d: %+.2f" % (kd, l, mean_of(p[0]) - mean_of(p[1])))
    md += inter or ["not available yet"]

    md += ["", "## Blur, sharpest third of the held-out images only (difference to fixed)", "",
           "| level | method | local PSNR | local LPIPS | tto PSNR |", "|---|---|---|---|---|"]
    slow = slow_views(c)
    cut = {key: dict(run, st={x: {v: y for v, y in tb.items() if v in slow[key[0]]} for x, tb in run["st"].items()})
           for key, run in D.items() if key[1] in ("clean", "blur")}
    for kd, l in [("clean", 0)] + [("blur", i) for i in range(1, 7)]:
        for m in METHODS[1:]:
            p = [paired(cut, kd, l, m, "fixed", s, x) for s, x in (("local", "psnr"), ("local", "lpips"), ("tto", "psnr"))]
            if p[0]:
                md.append("| %s%s | %s | %s | %s | %s |" % (kd, " L%d" % l if l else "", SHORT[m], fmt(mean_of(p[0])),
                                                           fmt(-mean_of(p[1]), 3), fmt(mean_of(p[2]))))

    if a.blur_lpips > 0:
        md += ["", "## Blur judged by local LPIPS (threshold %.3f, not yet agreed)" % a.blur_lpips, ""]
        for i in range(1, 7):
            x = judge(D, "blur", i, st, "lpips", a.blur_lpips, rng)
            if x:
                md.append("- L%d: %s, LPIPS %+.3f against fixed (%s)" % (i, SHORT[x["winner"]], -x["gain_over_fixed"], x["note"]))
    with open(os.path.join(a.out, "report.md"), "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("wrote %s (%d runs, %d cells judged)" % (a.out, len(D), len(wins)))


if __name__ == "__main__":
    main()
