#!/usr/bin/env python3
"""s11 figure asserts (WP4 v3): every element drawn in the 9 figures and every number in their captions is checked
against the step files, independently of make_figures.py (which is imported only for the re-render check R).

    <venv with matplotlib>/bin/python scripts/figure_asserts.py [--negative] [--pre-sync]

Checks, per figure (category letter in every failure):
  E  every data element (gid) drawn is expected here and every expected element is drawn, with its values recomputed
     from the step files (refine-logs/s03_fig_data/*.json, s03_tables.json, s06_tables.json, s07_tables.json,
     s07b_tables.json, remote-mirror/outputs/{exp1/g1.json, s05/r0_report.json, <scene>/traj/*_robust/eval_v3/edges.json,
     <scene>/runs/*/eval_v3/val_metrics.json, s07b/fr1/*/eval/val_metrics.json}, remote-mirror/docs/figures/renders/);
     x positions, axes, open/filled marker; seed counts (k3, k4, k5 per new-run cell; k1, k2 per historical cell; 48
     experiment-1 models) are part of the expected elements; paired differences are recomputed from the per-run values
     and compared with the step tables' pairs; cross-source consistency (fig data vs s03 models, s06 runs vs trajectory
     table, s07 pairs vs s07 runs, Robust edges equal in every condition of a scene and seed)
  V  every verdict label drawn: the §5.3 rule (DECISIONS S3) is re-applied here to the paired differences (per scene: all
     pairs of one sign, |median| >= 0.3 -> holds, else within noise; mixed signs -> unstable; both scenes holds with the
     same sign -> holds; same sign, a scene within noise -> within noise; else unstable) and must equal the step table's
     verdict and the drawn word; the direction word follows the metric (PSNR + / centre RMSE - = first better)
  M  structure: axes count; title, x label, y label and visibility of every axes (fixed table AXMETA); categorical tick
     labels in order at their positions; every numeric tick label equals its tick position; every data point and data
     line inside its axes limits; equal y limits for panels that show the same quantity (SAME_Y); legend labels; every
     visible text of the figure (alltext) is an expected text, a legend label, a title or an axis label; fixed header
     texts (O12 and test figures say "report only"); split of every figure (only fig_val_test is test)
  T  no test value in a val figure: (provenance) during the re-render every file opened (sys.addaudithook "open") while
     the val data are loaded and the val figures are drawn is recorded and none may be an s09 / test / sealed file, and
     the recorded set must equal the declared inputs_val_figures; (values) no drawn y value and no number in a text of a
     val figure equals a test number of the s09 tables (exact, or at the text's decimals) unless it is also a val number
     (a heuristic: a rounded test number that coincides with a val number passes it; E and the provenance check do not
     depend on it)
  X  an expected-element builder raised (a malformed source); counted as a failure, never as coverage of a negative
  C  captions (EN, ZH): the values are recomputed here and must equal captions.json; text = template.format(values);
     the claims of each caption are tested against every row they speak about (e.g. O12 Clean advantage is within noise
     on test, R - P00 negative on all biased cells, R0 outlier in v3's favour and inside the v2 range)
  D  docs: each figure block once, in its section, with the caption of captions.json (EN mirror + EN build, ZH), via
     results_check.check_figures
  F  PNG files: sha256 = figure_numbers.json, 300 dpi; mirror copy remote-mirror/docs/figures/NAME.png identical
  R  re-render: make_figures.render() of every figure gives the same elements and the same PNG bytes
Outputs refine-logs/FIGURE_ASSERTS.json (or FIGURE_ASSERTS_negative.json with --negative) with the sha256 of every
file read.
"""
import argparse
import copy
import hashlib
import json
import math
import re
import statistics as stt
import struct
import sys

if not __debug__:
    sys.exit("refusing to run under python -O: the checks in this script are assert statements")
import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import results_check as rc  # noqa: E402  (constants, doc paths, check_figures)

RL = ROOT / "refine-logs"
O = ROOT / "remote-mirror" / "outputs"
FIGDIR = ROOT / "figures"
FN_PATH = FIGDIR / "data" / "figure_numbers.json"
CAP_PATH = FIGDIR / "data" / "captions.json"
MIRROR_FIG = ROOT / "remote-mirror" / "docs" / "figures"
REND = MIRROR_FIG / "renders"
FIGS = ["fig_exp1_offsets", "fig_exp1_branches", "fig_main_psnr", "fig_main_traj", "fig_o12", "fig_exp2", "fig_r0",
        "fig_val_test", "fig_renders"]
TEST_FIGS = {"fig_val_test"}
SC = ("fr1", "fr3")
COND4 = ["clean", "rot", "trans", "mixed"]
CLS = {"clean": "Clean", "rot": "Rot L5", "trans": "Trans L5", "mixed": "Mixed"}
CLONG = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed"}
E1C = ["Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4", "Exposure L5"]
E1S = ["Clean", "Rot L5", "Trans L5", "Scale L4", "Yaw L4", "Exp L5"]
MINUS = "−"
THR = 0.3                    # §5.3 magnitude, dB and cm (DECISIONS S3)
TOL = 1e-9
WORD = {"成立": "holds", "方向一致但在噪声内": "within noise", "不稳定": "unstable"}
STRUCT = re.compile(r"^(axes|xticks|yticks|legend)\|\d+$|^alltext$")
READ = {}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def J(p):
    p = Path(p)
    READ[str(p.resolve().relative_to(ROOT))] = sha(p)
    return json.loads(p.read_text())


def fx(v, d, sign=False):
    s = (("%+." if sign else "%.") + str(d) + "f") % v
    if s.startswith("-"):
        s = MINUS + s[1:]
    if sign and float(s.replace(MINUS, "-")) == 0:
        s = "±" + s[1:]
    return s


def med(x):
    return stt.median(x)


def norm(v):
    return math.sqrt(sum(float(c) ** 2 for c in v))


def close(a, b, tol=TOL):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# ====================================================================================== sources
class Src:
    def __init__(self):
        self.f1 = J(RL / "s03_fig_data" / "fig1_displacements.json")
        self.f2 = J(RL / "s03_fig_data" / "fig2_branch_diffs.json")
        self.s03 = J(RL / "s03_tables.json")
        self.s06 = J(RL / "s06_tables.json")
        self.s07 = J(RL / "s07_tables.json")
        self.s07b = J(RL / "s07b_tables.json")
        self.g1 = J(O / "exp1" / "g1.json")
        self.r0 = J(O / "s05" / "r0_report.json")
        self.edges = {}
        for r in self.s06["runs"]:
            if r["method"] == "robust" and r["cond"] in COND4:
                run = r["run_id"]
                self.edges[run] = J(O / r["scene"] / "traj" / run / "eval_v3" / "edges.json")
        # renders (fig 9): stored per-view val metrics of the drawn models + renders.json
        self.rend = J(REND / "renders.json")
        self.vm = {}
        for c in COND4:
            for meth in ("frozen", "nf", "robust"):
                run = self.rend["conditions"][c][meth]["run_dir"].rsplit("/", 1)[1]
                self.vm[(c, meth)] = (run, J(O / "fr1" / "runs" / run / "eval_v3" / "val_metrics.json")["branches"]["U"])
            run = self.rend["conditions"][c]["nf_R"]["run_dir"].rsplit("/", 1)[1]
            self.vm[(c, "nf_R")] = (run, J(O / "s07b" / "fr1" / run / "eval" / "val_metrics.json")["branches"]["R"])
        # test tables: only for fig_val_test and for test-claim checks of captions (never drawn in a val figure)
        self.t = J(RL / "s09_test_tables.json")
        self.t06 = J(RL / "s09_s06_tables.json")
        self.t07 = J(RL / "s09_s07_tables.json")
        self.t07b = J(RL / "s09_s07b_tables.json")
        self.t03 = J(RL / "s09_exp1_tables.json")


# ====================================================================================== §5.3 rule (re-applied)
def rule(pairs):
    ps = {}
    for s in SC:
        v = pairs[s]
        sg = {(x > 0) - (x < 0) for x in v}
        if len(sg) != 1 or 0 in sg:
            ps[s] = ("不稳定", None)
        else:
            g = sg.pop()
            ps[s] = ("成立" if abs(med(v)) >= THR else "方向一致但在噪声内", g)
    if any(p[0] == "不稳定" for p in ps.values()) or ps["fr1"][1] != ps["fr3"][1]:
        return "不稳定", None
    return ("成立" if all(p[0] == "成立" for p in ps.values()) else "方向一致但在噪声内"), ps["fr1"][1]


def label(block, metric, errs, where):
    """expected drawn label of a step-table metric block; V failures if the table disagrees with the rule"""
    v, sg = rule(block["pairs"])
    for s in SC:
        if not close(med(block["pairs"][s]), block["medians"][s]):
            errs.append("V %s: table median %s differs from the median of its pairs" % (where, s))
    if v != block["verdict"] or sg != block.get("sign"):
        errs.append("V %s: table verdict %s (sign %s) but the §5.3 rule gives %s (sign %s)"
                    % (where, block["verdict"], block.get("sign"), v, sg))
    if v == "不稳定":
        return "unstable"
    better = (sg > 0) if metric == "psnr" else (sg < 0)
    if block.get("direction") and block["direction"] != ("minuend better" if better else "minuend worse"):
        errs.append("V %s: table direction %s does not follow the metric polarity" % (where, block["direction"]))
    return "%s, %s" % (WORD[v], "1st better" if better else "1st worse")


# ====================================================================================== expected elements
class Exp:
    def __init__(self):
        self.e = {}

    def put(self, g, spec):
        assert g not in self.e, "duplicate expected gid %s" % g
        self.e[g] = spec

    def P(self, g, ax, xs, ys, open_=None):
        self.put(g, {"type": "points", "ax": ax, "xy": [[float(x), float(y)] for x, y in zip(xs, ys)], "open": open_})

    def L(self, g, ax, xs, ys):
        self.put(g, {"type": "line", "ax": ax, "x": [float(v) for v in xs], "y": [float(v) for v in ys]})

    def dash(self, g, ax, x, y, w):
        self.L(g, ax, [x - w / 2, x + w / 2], [y, y])

    def H(self, g, ax, y):
        self.L(g, ax, [0, 1], [y, y])

    def T(self, g, ax, text):
        self.put(g, {"type": "text", "ax": ax, "text": text})

    def R(self, g, ax, x, y, w, h):
        self.put(g, {"type": "rect", "ax": ax, "x": x, "y": y, "w": w, "h": h})

    def I(self, g, ax, s):
        self.put(g, {"type": "image", "ax": ax, "src_sha256": s})

    def tags(self, letters_axes):
        for t, ax in letters_axes:
            self.T("tag|%s" % t, ax, t)


POS1 = [("H", 1), ("H", 2), ("HE", 1), ("HE", 2)]


def exp_offsets(S, errs):
    X = Exp()
    models = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in S.f1["models"]}
    if len(models) != 48 or len(S.f1["models"]) != 48:
        errs.append("E fig_exp1_offsets: %d models (want 48 = 2 scenes x 6 conditions x H/HE x k1,k2)" % len(S.f1["models"]))
    for i, s in enumerate(SC):
        for j, c in enumerate(E1C):
            ax = i * 6 + j
            for p, (meth, k) in enumerate(POS1):
                m = models.get((s, c, meth, k))
                if m is None:
                    errs.append("E fig_exp1_offsets: model %s %s %s k%d missing" % (s, c, meth, k))
                    continue
                nd = [norm(v) for v in m["d_cm"]]
                n = len(nd)
                if n != len(m["names"]):
                    errs.append("E fig_exp1_offsets: %s %s %s k%d: %d displacements for %d frames" % (s, c, meth, k, n, len(m["names"])))
                X.P("d|%s|%s|%s|k%d" % (s, c, meth, k), ax, [p - 0.34 + 0.68 * q / (n - 1) for q in range(n)], nd, False)
                for key, vec in (("AT", m["t_hat_T_cm"]), ("AR", m["A_R_t_cm"]), ("AS", m["A_S_t_cm"])):
                    X.P("%s|%s|%s|%s|k%d" % (key, s, c, meth, k), ax, [p], [norm(vec)], False)
    return X.e


OFF_K = {"H": -0.05, "HE": 0.05}


def exp_branches(S, errs):
    X = Exp()
    f2 = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in S.f2["models"]}
    s3 = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in S.s03["models"]}
    rows = [("dpsnr", "TRS"), ("rp00", "R"), ("centre", "UTRS"), ("dmae", "TRS"), ("dcov", "TRS")]
    for key, m in f2.items():       # cross-source: the fig data against the s03 step table
        q = s3[key]
        for b in "TRS":
            if not close(m["%s-U" % b], q["%s-U" % b]):
                errs.append("E fig_exp1_branches: %s %s-U fig data %r vs s03 table %r" % (key, b, m["%s-U" % b], q["%s-U" % b]))
        for b in "UTRS":
            if not close(m["centre_rmse_cm"][b], q[b]["trajectory"]["centre_rmse_cm"]):
                errs.append("E fig_exp1_branches: %s centre %s fig data vs s03 table" % (key, b))
            if not close(m["depth_cov"][b], q[b]["depth_cov"]):
                errs.append("E fig_exp1_branches: %s depth coverage %s fig data vs s03 table" % (key, b))
    for i, (row, brs) in enumerate(rows):
        for j, s in enumerate(SC):
            ax = 2 * i + j
            X.H("zero|%s|%s" % (row, s), ax, 0)
            if row == "dpsnr":
                X.H("g1|%s" % s, ax, THR)
                X.T("g1lab|%s" % s, ax, "G1: 0.3 dB")
            if row == "rp00":
                X.R("biased|%s" % s, ax, 1.5, 0.0, 3.0, 1.0)     # Translation L5, Scale L4, Yaw L4 = categories 2..4
                X.T("biasedlab|%s" % s, ax, "input biased:\nR can only return\nto the input frame")
            nb = len(brs)
            for bi, b in enumerate(brs):
                bo = (bi - (nb - 1) / 2) * 0.22
                for meth in ("H", "HE"):
                    xs, ys = [], []
                    for ci, c in enumerate(E1C):
                        for k in (1, 2):
                            m, q = f2[(s, c, meth, k)], s3[(s, c, meth, k)]
                            if row == "dpsnr":
                                v = q[b]["psnr"] - q["U"]["psnr"]
                                if not close(v, m["%s-U" % b], 1e-7):
                                    errs.append("E fig_exp1_branches: %s %s %s k%d %s-U not branch PSNR difference" % (s, c, meth, k, b))
                                v = m["%s-U" % b]
                            elif row == "rp00":
                                v = q["R-P00"]
                                if not close(q["R"]["psnr"] - q["P00_old_psnr"], v, 1e-7):
                                    errs.append("E fig_exp1_branches: %s %s %s k%d R-P00 not R psnr - P00" % (s, c, meth, k))
                            elif row == "centre":
                                v = q[b]["trajectory"]["centre_rmse_cm"]
                            elif row == "dmae":
                                v = m["cs_dmae_mm"][b]
                            else:
                                v = 100 * (q[b]["depth_cov"] - q["U"]["depth_cov"])
                            xs.append(ci + bo + OFF_K[meth])
                            ys.append(v)
                    X.P("%s|%s|%s|%s" % (row, s, b, meth), ax, xs, ys, meth == "HE")
                if row == "dpsnr":
                    for ci, c in enumerate(E1C):
                        X.dash("medH|%s|%s|%s" % (s, c, b), ax, ci + bo, med([s3[(s, c, "H", k)]["%s-U" % b] for k in (1, 2)]), 0.2)
            X.tags([("abcdefghij"[2 * i + j], ax)])
    return X.e


OFF3 = {"frozen": -0.25, "nf": 0.0, "robust": 0.25}
OFF4 = {"frozen": -0.3, "nf": -0.1, "robust": 0.1, "uniform": 0.3}
CMP6 = [("robust-nf", "Robust − NF"), ("robust-frozen", "Robust − Frozen"), ("nf-frozen", "NF − Frozen")]


def method_vals(S, s, c, meth, field, errs, where):
    if meth == "uniform":
        rr = [t for t in S.s06["trajectory_only"] if t["scene"] == s and t["cond"] == c]
        vals = {t["k"]: t["uniform"][field] for t in rr}
    else:
        rr = [r for r in S.s06["runs"] if r["scene"] == s and r["cond"] == c and r["method"] == meth]
        vals = {r["k"]: r[field] for r in rr}
    if sorted(vals) != [3, 4, 5] or len(rr) != 3:
        errs.append("E %s: %s %s %s has seeds %s (want k3, k4, k5 once each)" % (where, s, c, meth, sorted(r["k"] for r in rr)))
    return [vals[k] for k in sorted(vals)]


def s06_pairs_check(S, errs):
    runs = {r["run_id"]: r for r in S.s06["runs"]}
    for key, c in S.s06["comparisons"].items():
        if not isinstance(c["pairs"], list):
            continue
        got = {"psnr": {s: [] for s in SC}, "centre_rmse_cm": {s: [] for s in SC}}
        for p in sorted(c["pairs"], key=lambda p: (p["scene"], p["k"])):
            a, b = runs.get(p["minuend"]), runs.get(p["subtrahend"])
            if a is None or b is None:
                errs.append("E s06 %s: pair run %s or %s missing from the run table" % (key, p["minuend"], p["subtrahend"]))
                continue
            got["psnr"][p["scene"]].append(a["U_psnr"] - b["U_psnr"])
            got["centre_rmse_cm"][p["scene"]].append(a["centre_rmse_cm"] - b["centre_rmse_cm"])
        for m in got:
            for s in SC:
                tab = c[m]["pairs"][s]
                if len(tab) != 3 or len(got[m][s]) != 3 or any(not close(x, y, 1e-7) for x, y in zip(tab, got[m][s])):
                    errs.append("E s06 %s %s %s: table pairs differ from run differences" % (key, m, s))
    for t in S.s06["trajectory_only"]:     # trajectory table (solved Y, float64) vs runs (exported cameras, float32)
        r = [r for r in S.s06["runs"] if r["scene"] == t["scene"] and r["cond"] == t["cond"] and r["method"] == "robust"
             and r["k"] == t["k"]]
        if t["cond"] in COND4 and (not r or abs(r[0]["centre_rmse_cm"] - t["robust"]["centre_rmse_cm"]) > 1e-4):   # 1 um
            errs.append("E s06 trajectory_only %s %s k%d: Robust centre differs from the run table" % (t["scene"], t["cond"], t["k"]))


def method_panel(X, S, ax, s, field, off, gidp, errs, where):
    for meth, o in off.items():
        xs, ys = [], []
        for ci, c in enumerate(COND4):
            v = method_vals(S, s, c, meth, field, errs, where)
            xs += [ci + o] * len(v)
            ys += v
            X.dash("%smed|%s|%s|%s" % (gidp, s, c, meth), ax, ci + o, med(v), 0.18)
        X.P("%s|%s|%s" % (gidp, s, meth), ax, xs, ys, meth == "uniform")


def verdict_strip(X, S, ax, metric, gidp, errs):
    for ri, (key, name) in enumerate(CMP6):
        X.T("%srow|%s" % (gidp, key), ax, name)
        for c in COND4:
            m = S.s06["comparisons"]["%s|%s" % (key, c)][metric]
            lab = label(m, "psnr" if metric == "psnr" else "cm", errs, "s06 %s|%s %s" % (key, c, metric))
            X.T("%s|%s|%s" % (gidp, key, c), ax, "%s\nfr1 %s / fr3 %s" % (lab, fx(m["medians"]["fr1"], 3, True),
                                                                          fx(m["medians"]["fr3"], 3, True)))
    for c in COND4:
        X.T("%scol|%s" % (gidp, c), ax, CLS[c])


def exp_main_psnr(S, errs):
    X = Exp()
    s06_pairs_check(S, errs)
    for ax, s in ((0, "fr1"), (1, "fr3")):
        method_panel(X, S, ax, s, "U_psnr", OFF3, "psnr", errs, "fig_main_psnr")
    verdict_strip(X, S, 2, "psnr", "vpsnr", errs)
    X.tags([("a", 0), ("b", 1), ("c", 2)])
    return X.e


def exp_main_traj(S, errs):
    X = Exp()
    for j, s in enumerate(SC):
        method_panel(X, S, j, s, "centre_rmse_cm", OFF4, "centre", errs, "fig_main_traj")
        method_panel(X, S, 2 + j, s, "rot_err_mean_deg", OFF4, "rot", errs, "fig_main_traj")
    verdict_strip(X, S, 4, "centre_rmse_cm", "vcentre", errs)
    X.tags([("a", 0), ("b", 1), ("c", 2), ("d", 3), ("e", 4), ("f", 5), ("g", 6)])
    keyf = ("n_candidate_edges", "n_accepted", "trans_err_cm", "rot_err_deg")
    for si, s in enumerate(SC):
        for ki, k in enumerate((3, 4, 5)):
            runs = [r["run_id"] for r in S.s06["runs"] if r["scene"] == s and r["k"] == k and r["method"] == "robust"
                    and r["cond"] in COND4]
            if len(runs) != 4:
                errs.append("E fig_main_traj: %s k%d has %d core Robust runs (want 4)" % (s, k, len(runs)))
            e0 = S.edges["%s_clean_k%d_robust" % (s, k)]
            for r in runs:     # claim of the caption: the edges are the same in every condition of a scene and seed
                if any(S.edges[r][f] != e0[f] for f in keyf):
                    errs.append("C fig_main_traj: Robust edges of %s differ from Clean (caption says condition-independent)" % r)
            x = si * 4 + ki
            X.P("emed|%s|k%d" % (s, k), 5, [x], [e0["trans_err_cm"]["median"]], False)
            X.P("ep90|%s|k%d" % (s, k), 5, [x], [e0["trans_err_cm"]["p90"]], True)
            X.P("rmed|%s|k%d" % (s, k), 6, [x], [e0["rot_err_deg"]["median"]], False)
            X.P("rp90|%s|k%d" % (s, k), 6, [x], [e0["rot_err_deg"]["p90"]], True)
            X.T("acc|%s|k%d" % (s, k), 5, "%d/%d\n%s %%" % (e0["n_accepted"], e0["n_candidate_edges"],
                                                         fx(100 * e0["n_accepted"] / e0["n_candidate_edges"], 1)))
    return X.e


VAR5 = [("nf", "U", "NF"), ("nf", "T", "NF∘T"), ("nf", "R", "NF∘R"), ("robust", "U", "Robust"), ("robust", "R", "Robust∘R")]
OFFV = [-0.32, -0.16, 0.0, 0.16, 0.32]
O12_HEADER = "Added analysis O12 — report only (val); not a frozen verdict, the verdicts of §3 stay as they are"


def exp_o12(S, errs):
    X = Exp()
    mods = {}
    for m in S.s07b["models"]:
        key = (m["scene"], m["cond"], m["method"], m["k"])
        if key in mods:
            errs.append("E fig_o12: model %s twice" % (key,))
        mods[key] = m
    for ax, s in ((0, "fr1"), (1, "fr3")):
        for (meth, b, name), o in zip(VAR5, OFFV):
            xs, ys = [], []
            for ci, c in enumerate(COND4):
                ks = sorted(k for (s_, c_, m_, k) in mods if (s_, c_, m_) == (s, c, meth))
                if ks != [3, 4, 5]:
                    errs.append("E fig_o12: %s %s %s seeds %s" % (s, c, meth, ks))
                v = [mods[(s, c, meth, k)]["branches"][b]["psnr"] for k in ks]
                xs += [ci + o] * len(v)
                ys += v
                X.dash("o12med|%s|%s|%s" % (s, c, name), ax, ci + o, med(v), 0.13)
            X.P("o12|%s|%s" % (s, name), ax, xs, ys, False)
    X.R("band", 2, 0.0, -THR, 1.0, 2 * THR)
    X.H("zero", 2, 0)
    comp = {c["cond"]: c for c in S.s07b["comparisons"] if c["comparison"] == "NF∘R − Robust"}
    for ci, c in enumerate(COND4):
        m = comp[CLONG[c]]["psnr"]
        for s, o in (("fr1", -0.13), ("fr3", 0.13)):
            rec = [mods[(s, c, "nf", k)]["branches"]["R"]["psnr"] - mods[(s, c, "robust", k)]["branches"]["U"]["psnr"]
                   for k in (3, 4, 5)]
            if len(m["pairs"][s]) != 3 or any(not close(a, b, 1e-7) for a, b in zip(rec, m["pairs"][s])):
                errs.append("E fig_o12: NF∘R − Robust %s %s table pairs differ from the model branches" % (s, c))
            X.P("d|%s|%s" % (s, c), 2, [ci + o] * len(rec), rec, s == "fr3")
            X.dash("dmed|%s|%s" % (s, c), 2, ci + o, med(rec), 0.18)
        X.T("v|%s" % c, 2, label(m, "psnr", errs, "s07b NF∘R − Robust %s psnr" % c))
    X.T("header", None, O12_HEADER)
    X.tags([("a", 0), ("b", 1), ("c", 2)])
    return X.e


XNAME = {"cl-cf": "CL − CF", "cl-(cf∘S)": "CL −\n(CF∘S)", "cf-nf": "CF − NF", "robust_ks-robust": "Robust\nknown start\n− Robust"}
KEYS7 = ["cl-cf|clean", "cl-cf|rot", "cl-cf|trans", "cl-cf|mixed", "cl-(cf∘S)|clean", "cl-(cf∘S)|rot", "cl-(cf∘S)|trans",
         "cl-(cf∘S)|mixed", "cf-nf|rot", "cf-nf|trans", "cf-nf|mixed", "robust_ks-robust|mixed"]


def shift_rows(S, errs):
    rows = {}
    for key in ("cl-cf", "cf-nf"):
        for cname, comp in S.s07["comparisons"].items():
            if cname.startswith(key + "|"):
                for p in comp["pairs"]:
                    for side in ("minuend", "subtrahend"):
                        if p[side].endswith("[U]"):
                            v = p[side + "_values"]["common_shift_cm"]
                            if p[side] in rows and rows[p[side]] != v:
                                errs.append("E fig_exp2: %s common shift differs between comparisons" % p[side])
                            rows[p[side]] = v
    for r, v in rows.items():
        run = S.s07["runs"].get(r[:-3])
        if run is not None and run["common_shift_cm"] != v:
            errs.append("E fig_exp2: %s common shift of the pair differs from the run table" % r)
    return rows


def exp_exp2(S, errs):
    X = Exp()
    keys = list(S.s07["comparisons"])
    if keys != KEYS7:
        errs.append("M fig_exp2: comparison keys %s" % keys)
    for ax, metric in ((0, "psnr"), (1, "centre_1on_cm")):
        X.R("band|%s" % metric, ax, 0.0, -THR, 1.0, 2 * THR)
        X.H("zero|%s" % metric, ax, 0)
        for xi, key in enumerate(keys):
            c = S.s07["comparisons"][key]
            m = c[metric]
            for s, o in (("fr1", -0.14), ("fr3", 0.14)):
                ps = sorted([p for p in c["pairs"] if p["scene"] == s], key=lambda p: p["k"])
                if [p["k"] for p in ps] != [3, 4, 5]:
                    errs.append("E fig_exp2: %s %s seeds %s" % (key, s, [p["k"] for p in ps]))
                rec = [p["minuend_values"][metric.replace("psnr", "psnr")] - p["subtrahend_values"][metric] for p in ps]
                if any(not close(a, b, 1e-7) for a, b in zip(rec, m["pairs"][s])) or len(rec) != len(m["pairs"][s]):
                    errs.append("E fig_exp2: %s %s %s table pairs differ from the run values" % (key, metric, s))
                X.P("%s|%s|%s" % (metric, s, key), ax, [xi + o] * len(rec), rec, s == "fr3")
                X.dash("%smed|%s|%s" % (metric, s, key), ax, xi + o, med(rec), 0.2)
            X.T("v%s|%s" % (metric, key), ax, label(m, "psnr" if metric == "psnr" else "cm", errs,
                                                    "s07 %s %s" % (key, metric)).replace(", ", "\n"))
    for ax, s in ((2, "fr1"), (3, "fr3")):
        X.H("zero|seg|%s" % s, ax, 0)
        for c in COND4:
            v = S.s07["comparisons"]["cl-cf|%s" % c]["seg_centre_diff_median_cm"][s]
            pp = sorted([p for p in S.s07["comparisons"]["cl-cf|%s" % c]["pairs"] if p["scene"] == s], key=lambda p: p["k"])
            rec = [med([p["minuend_values"]["seg_centre_cm"][q] - p["subtrahend_values"]["seg_centre_cm"][q] for p in pp])
                   for q in range(4)]
            if len(v) != 4 or any(not close(a, b, 1e-7) for a, b in zip(rec, v)):
                errs.append("E fig_exp2: N15 segments %s %s differ from the per-run segment errors" % (s, c))
            X.L("seg|%s|%s" % (s, c), ax, [1, 2, 3, 4], rec)
    rows = shift_rows(S, errs)
    X.H("zero|shift", 4, 0)
    for meth in ("cl", "cf", "nf"):
        for s in SC:
            sel = sorted(r for r in rows if r.startswith(s) and r[:-3].endswith("_" + meth))
            o = {"cl": -0.22, "cf": 0.0, "nf": 0.22}[meth] + (-0.05 if s == "fr1" else 0.05)
            X.P("shift|%s|%s" % (meth, s), 4, [a + o for r in sel for a in range(3)], [rows[r][a] for r in sel for a in range(3)],
                s == "fr3")
    X.tags([("a", 0), ("b", 1), ("c", 2), ("d", 3), ("e", 4)])
    return X.e


def exp_r0(S, errs):
    X = Exp()
    s3 = {m["run_id"]: m for m in S.s03["models"]}
    rows = S.r0["rows"]
    if len(rows) != 4:
        errs.append("E fig_r0: %d R0 rows (want 4)" % len(rows))
    for xi, r in enumerate(rows):
        cell = r["cell"]
        base = r["hist_run"][:-len("_k1_H")]
        for ax, key, tkey in ((0, "P00_psnr", "P00_psnr_db"), (1, "aligned_ate_cm", "aligned_ate_cm")):
            v2, v3, tol = r["v2"][key], r["v3"][key], r["tolerance"][tkey]
            if not close(v3 - v2, r["delta"][tkey], 1e-7):
                errs.append("E fig_r0: %s %s delta is not v3 - v2" % (cell, key))
            if (abs(v3 - v2) <= tol) != r["within"][tkey]:
                errs.append("E fig_r0: %s %s within flag disagrees with |delta| <= tolerance" % (cell, key))
            X.R("tol|%s|%s" % (key, cell), ax, xi - 0.3, v2 - tol, 0.6, 2 * tol)
            X.P("v2|%s|%s" % (key, cell), ax, [xi - 0.08], [v2], True)
            X.P("v3|%s|%s" % (key, cell), ax, [xi + 0.08], [v3], False)
            if key == "P00_psnr":
                if not close(s3[r["hist_run"]]["P00_old_psnr"], v2, 1e-6):
                    errs.append("E fig_r0: %s v2 P00 differs from the s03 table's P00 of %s" % (cell, r["hist_run"]))
                rng = [s3["%s_k%d_%s" % (base, k, mt)]["P00_old_psnr"] for k in (1, 2) for mt in ("H", "HE")]
                X.L("v2range|%s" % cell, ax, [xi - 0.22, xi - 0.22], [min(rng), max(rng)])
            if not (abs(v3 - v2) <= tol):
                X.T("out|%s|%s" % (key, cell), ax, "outside N9")
    X.tags([("a", 0), ("b", 1)])
    return X.e


VT_GROUPS = {"s06": "s06", "s07": "s07", "s07b": "s07b"}
VAL_TAB = {"s06": "s06", "s07": "s07", "s07b": "s07b"}


def val_block(S, r):
    """the val step-table block of a val_vs_test row (to check that the x values of fig_val_test are val numbers)"""
    if r["experiment"] == "s06":
        c = S.s06["comparisons"]["%s|%s" % (r["comparison"], {v: k for k, v in CLONG.items()}[r["condition"]])]
        return c[r["metric"]]
    if r["experiment"] == "s07":
        return S.s07["comparisons"]["%s|%s" % (r["comparison"], {v: k for k, v in CLONG.items()}[r["condition"]])][r["metric"]]
    c = [c for c in S.s07b["comparisons"] if c["comparison"] == r["comparison"] and c["cond"] == r["condition"]]
    return c[0][r["metric"]]


def test_block(S, r):
    if r["experiment"] == "s06":
        return S.t06["comparisons"]["%s|%s" % (r["comparison"], {v: k for k, v in CLONG.items()}[r["condition"]])][r["metric"]]
    if r["experiment"] == "s07":
        return S.t07["comparisons"]["%s|%s" % (r["comparison"], {v: k for k, v in CLONG.items()}[r["condition"]])][r["metric"]]
    c = [c for c in S.t07b["comparisons"] if c["comparison"] == r["comparison"] and c["cond"] == r["condition"]]
    return c[0][r["metric"]]


def weaker(r):
    return r["val_verdict"].split(" ")[0] != r["test_verdict"].split(" ")[0]


def exp_val_test(S, errs):
    X = Exp()
    rows = S.t["val_vs_test"]
    for r in rows:
        vb, tb = val_block(S, r), test_block(S, r)
        for s in SC:
            if not close(vb["medians"][s], r["val_medians"][s]):
                errs.append("E fig_val_test: %s %s %s %s val median is not the val step table's" % (r["experiment"], r["comparison"], r["condition"], s))
            if not close(tb["medians"][s], r["test_medians"][s]):
                errs.append("E fig_val_test: %s %s %s %s test median is not the s09 table's" % (r["experiment"], r["comparison"], r["condition"], s))
        if vb["verdict"] != "成立":
            errs.append("E fig_val_test: %s %s %s is not a val-holds comparison" % (r["experiment"], r["comparison"], r["condition"]))
        if rule(tb["pairs"])[0] != r["test_verdict"].split(" ")[0]:
            errs.append("V fig_val_test: %s %s %s test verdict disagrees with the §5.3 rule on the test pairs" % (r["experiment"], r["comparison"], r["condition"]))
    for ax, grp in ((0, "image"), (1, "centre")):
        sel = [r for r in rows if (r["metric"] == "psnr") == (grp == "image")]
        allv = [r[k][s] for r in sel for k in ("val_medians", "test_medians") for s in SC]
        lo, hi = min(allv + [0]) - 0.3, max(allv + [0]) + 0.3
        X.L("diag|%s" % grp, ax, [lo, hi], [lo, hi])
        X.H("zero|%s" % grp, ax, 0)
        X.L("vzero|%s" % grp, ax, [0, 0], [0, 1])
        for ex in ("s06", "s07", "s07b"):
            for s in SC:
                for wk in (False, True):
                    rs = [r for r in sel if r["experiment"] == ex and weaker(r) == wk]
                    if rs:
                        X.P("vt|%s|%s|%s|%s" % (grp, ex, s, "weaker" if wk else "same"), ax,
                            [r["val_medians"][s] for r in rs], [r["test_medians"][s] for r in rs], wk)
    for i, r in enumerate([r for r in rows if r["metric"] == "psnr" and weaker(r)]):
        ex = "O12" if r["experiment"] == "s07b" else r["experiment"]
        name = r["comparison"].replace("cl-cf", "CL − CF").replace("-", " − ") if r["experiment"] != "s07b" else r["comparison"]
        X.T("weaklab|%d" % i, 0, "open: %s %s, %s" % (ex, name, r["condition"]))
    X.T("header", None, "Test — scored once, report only (decisions were taken on val)")
    X.tags([("a", 0), ("b", 1)])
    return X.e


RCOLS = ["gt", "frozen", "nf", "nf_R", "robust"]


def exp_renders(S, errs):
    X = Exp()
    rec = S.rend
    if not (rec["all_pass"] is True and rec["split"] == "val" and rec["scene"] == "fr1" and rec["k"] == 3):
        errs.append("E fig_renders: renders.json is not an all-pass val fr1 k3 record")
    views = set()
    for ri, c in enumerate(COND4):
        cr = rec["conditions"][c]
        views.add(cr["view"])
        for ci, m in enumerate(RCOLS):
            f = REND / ("%s_%s.png" % (c, m))
            s = sha(f)
            READ[str(f.relative_to(ROOT))] = s
            want = cr["gt_png_sha256"] if m == "gt" else cr[m]["png_sha256"]
            if s != want:
                errs.append("E fig_renders: %s sha256 differs from renders.json" % f.name)
            X.I("img|%s|%s" % (c, m), ri * 5 + ci, s)
            if m == "gt":
                continue
            run, vm = S.vm[(c, m)]
            if not run.startswith("fr1_") or not run.endswith("_k3_%s" % ("nf" if m == "nf_R" else m)):
                errs.append("E fig_renders: %s %s drawn from run %s" % (c, m, run))
            v = vm[cr["view"]]["psnr"]
            if abs(v - cr[m]["psnr_render"]) > 0.01 or cr[m]["pass"] is not True or cr[m]["branch"] != ("R" if m == "nf_R" else "U"):
                errs.append("E fig_renders: %s %s render does not reproduce the stored val PSNR" % (c, m))
            X.T("psnr|%s|%s" % (c, m), ri * 5 + ci, "%.2f dB" % v)
    if len(views) != 1:
        errs.append("E fig_renders: rows show different views %s" % views)
    return X.e


EXPECT = {"fig_exp1_offsets": exp_offsets, "fig_exp1_branches": exp_branches, "fig_main_psnr": exp_main_psnr,
          "fig_main_traj": exp_main_traj, "fig_o12": exp_o12, "fig_exp2": exp_exp2, "fig_r0": exp_r0,
          "fig_val_test": exp_val_test, "fig_renders": exp_renders}
N_AXES = {"fig_exp1_offsets": 12, "fig_exp1_branches": 10, "fig_main_psnr": 3, "fig_main_traj": 7, "fig_o12": 3,
          "fig_exp2": 5, "fig_r0": 2, "fig_val_test": 2, "fig_renders": 20}
XT4 = ["Clean", "Rot L5", "Trans L5", "Mixed"]
XTICKS = {"fig_exp1_offsets": {i: ["H k1", "H k2", "HE k1", "HE k2"] for i in range(12)},
          "fig_exp1_branches": {8: E1S, 9: E1S},
          "fig_main_psnr": {0: XT4, 1: XT4}, "fig_main_traj": {0: XT4, 1: XT4, 2: XT4, 3: XT4,
                                                               5: ["%s k%d" % (s, k) for s in SC for k in (3, 4, 5)],
                                                               6: ["%s k%d" % (s, k) for s in SC for k in (3, 4, 5)]},
          "fig_o12": {0: XT4, 1: XT4, 2: XT4}, "fig_r0": {0: ["fr1\nClean", "fr1\nTrans L5", "fr3\nClean", "fr3\nTrans L5"],
                                                         1: ["fr1\nClean", "fr1\nTrans L5", "fr3\nClean", "fr3\nTrans L5"]},
          "fig_exp2": {2: ["1", "2", "3", "4"], 3: ["1", "2", "3", "4"], 4: ["x", "y", "z"]}}
LEGENDS = {
    "fig_exp1_offsets": [["per-frame ‖d_i‖ (frames in order)", "‖t̂‖ of A_T", "‖t_R‖ of A_R", "‖t_S‖ of A_S (first frame)"]],
    "fig_exp1_branches": [["branch U", "branch T", "branch R", "branch S", "H model (filled)", "HE model (open)",
                           "H median (G1 input)"]],
    "fig_main_psnr": [["Frozen", "NF", "Robust", "median over k3–k5 (dash)"]],
    "fig_main_traj": [["Frozen", "NF", "Robust", "Uniform (trajectory only)"], ["median", "90th percentile"]],
    "fig_o12": [["NF", "NF∘T", "NF∘R", "Robust", "Robust∘R"], ["fr1 pair", "fr3 pair", "±0.3 dB (§5.3 magnitude)"]],
    "fig_exp2": [["fr1 pair", "fr3 pair", "±0.3 (§5.3 magnitude)"], XT4, ["CL", "CF", "NF", "fr1", "fr3"]],
    "fig_r0": [["v2 H k1 (reference)", "v3 NF k1", "N9 tolerance around v2", "v2 H / HE, k1 / k2 range"]],
    "fig_val_test": [["s06 main 3a", "s07 experiment 2", "O12 (report only)", "fr1", "fr3", "verdict weaker on test"]],
    "fig_renders": []}


def exp_xticks_exp2(S):
    out = []
    for key in KEYS7:
        c = S.s07["comparisons"][key]
        out.append("%s\n%s" % (XNAME[c["comparison"]], CLS[c["cond"]]))
    return out


# ====================================================================================== element comparison
def cmp_el(fig, g, spec, el, errs):
    if el["type"] != spec["type"]:
        errs.append("E %s %s: type %s, want %s" % (fig, g, el["type"], spec["type"]))
        return
    if spec.get("ax", "skip") != "skip" and el.get("ax") != spec["ax"]:
        errs.append("E %s %s: drawn in axes %s, want %s" % (fig, g, el.get("ax"), spec["ax"]))
    t = spec["type"]
    if t == "points":
        if len(el["xy"]) != len(spec["xy"]):
            errs.append("E %s %s: %d points drawn, want %d" % (fig, g, len(el["xy"]), len(spec["xy"])))
            return
        bad = [i for i, (a, b) in enumerate(zip(el["xy"], spec["xy"])) if not (close(a[0], b[0]) and close(a[1], b[1]))]
        if bad:
            i = bad[0]
            errs.append("E %s %s: point %d drawn %s, want %s (%d points differ)" % (fig, g, i, el["xy"][i], spec["xy"][i], len(bad)))
        if spec["open"] is not None and (el["face"] == "#ffffff") != spec["open"]:
            errs.append("E %s %s: marker %s, want %s" % (fig, g, "open" if el["face"] == "#ffffff" else "filled",
                                                      "open" if spec["open"] else "filled"))
    elif t == "line":
        if len(el["x"]) != len(spec["x"]) or any(not close(a, b) for a, b in zip(el["x"] + el["y"], spec["x"] + spec["y"])):
            errs.append("E %s %s: line drawn x=%s y=%s, want x=%s y=%s" % (fig, g, el["x"], el["y"], spec["x"], spec["y"]))
    elif t == "rect":
        if any(not close(el[k], spec[k]) for k in ("x", "y", "w", "h")):
            errs.append("E %s %s: rect %s, want %s" % (fig, g, [el[k] for k in "xywh"], [spec[k] for k in "xywh"]))
    elif t == "text":
        if el["text"] != spec["text"]:
            errs.append("E %s %s: text %r, want %r" % (fig, g, el["text"], spec["text"]))
    elif t == "image":
        if el["src_sha256"] != spec["src_sha256"]:
            errs.append("E %s %s: image from another file" % (fig, g))


AXMETA = {   # (title, xlabel, ylabel, axison) per axes, in creation order
    "fig_exp1_offsets": [(t, "", "fr1: displacement (cm)" if i == 0 else "", True) for i, t in enumerate(E1S)]
                        + [("", "", "fr3: displacement (cm)" if i == 0 else "", True) for i in range(6)],
    "fig_exp1_branches": [(("fr1", "fr3")[j] if i == 0 else "", "", ylab if j == 0 else "", True)
                          for i, ylab in enumerate(["branch − U\nPSNR (dB)", "R − old P00\nPSNR (dB)",
                                                    "unaligned centre\nRMSE (cm)", "common-support\nΔMAE vs U (mm)",
                                                    "depth coverage\nchange vs U (pp)"]) for j in (0, 1)],
    "fig_main_psnr": [("fr1", "", "val PSNR at the given pose, U (dB)", True), ("fr3", "", "", True), ("", "", "", False)],
    "fig_main_traj": [("fr1", "", "unaligned centre RMSE (cm)", True), ("fr3", "", "", True),
                      ("", "", "rotation error (°)", True), ("", "", "", True), ("", "", "", False),
                      ("", "", "Robust edge error,\ntranslation (cm)", True), ("", "", "Robust edge error,\nrotation (°)", True)],
    "fig_o12": [("fr1", "", "val PSNR (dB)", True), ("fr3", "", "", True), ("", "", "NF∘R − Robust, PSNR (dB)", True)],
    "fig_exp2": [("", "", "paired difference, PSNR (dB)", True),
                 ("", "", "paired difference,\ncentre RMSE frames ≥ 1 (cm)", True),
                 ("fr1: CL − CF", "quarter of the path (N15)", "Δ mean centre error (cm)", True),
                 ("fr3: CL − CF", "quarter of the path (N15)", "", True), ("", "", "common shift of frames ≥ 1 (cm)", True)],
    "fig_r0": [("", "", "val P00, GT-aligned (dB)", True), ("", "", "aligned ATE (cm)", True)],
    "fig_val_test": [("image comparisons (PSNR)", "val PSNR median (dB)", "test PSNR median (dB)", True),
                     ("trajectory comparisons (centre RMSE)", "val centre RMSE median (cm)", "test centre RMSE median (cm)", True)],
    "fig_renders": [(["ground truth", "Frozen", "NF", "NF∘R\n(O12, report only)", "Robust"][ci] if ri == 0 else "", "",
                     CLONG[COND4[ri]] if ci == 0 else "", True) for ri in range(4) for ci in range(5)]}
SAME_Y = {"fig_exp1_offsets": [list(range(12))], "fig_exp1_branches": [[0, 1], [2, 3], [4, 5], [6, 7], [8, 9]],
          "fig_main_psnr": [[0, 1]], "fig_main_traj": [[0, 1], [2, 3]], "fig_o12": [[0, 1]], "fig_exp2": [[2, 3]],
          "fig_r0": [], "fig_val_test": [], "fig_renders": []}
TICKPOS = {("fig_main_traj", 5): [0, 1, 2, 4, 5, 6], ("fig_main_traj", 6): [0, 1, 2, 4, 5, 6],
           ("fig_exp2", 2): [1, 2, 3, 4], ("fig_exp2", 3): [1, 2, 3, 4]}


def tick_value(lab):
    try:
        return float(lab.replace(MINUS, "-"))
    except ValueError:
        return None


def check_structure(fig, els, E, xt, errs):
    axm = AXMETA[fig]
    for i, (title, xl, yl, on) in enumerate(axm):
        a = els.get("axes|%d" % i)
        if a is None:
            continue
        if (a["title"], a["xlabel"], a["ylabel"], a["axison"]) != (title, xl, yl, on):
            errs.append("M %s axes %d: title/labels %r, want %r" % (fig, i, (a["title"], a["xlabel"], a["ylabel"], a["axison"]),
                                                                    (title, xl, yl, on)))
        for axis in ("x", "y"):
            t = els.get("%sticks|%d" % (axis, i), {"pos": [], "labels": []})
            if axis == "x" and i in xt:
                want_pos = TICKPOS.get((fig, i), list(range(len(xt[i]))))
                if [float(v) for v in want_pos] != t["pos"]:
                    errs.append("M %s axes %d: categorical ticks at %s, want %s" % (fig, i, t["pos"], want_pos))
                continue
            if len(t["pos"]) != len(t["labels"]):
                errs.append("M %s axes %d: %d %s tick positions but %d labels" % (fig, i, len(t["pos"]), axis, len(t["labels"])))
            for pos, lab in zip(t["pos"], t["labels"]):
                if lab == "" and not on:
                    continue
                v = tick_value(lab)
                if v is None or not close(v, pos, 1e-6):
                    errs.append("M %s axes %d: %s tick label %r at position %r" % (fig, i, axis, lab, pos))
        if not on:
            continue
        x0, x1 = sorted(a["xlim"])
        y0, y1 = sorted(a["ylim"])
        for g, el in els.items():
            if el.get("ax") != i:
                continue
            if el["type"] == "points":
                xy = el["xy"]
            elif el["type"] == "line" and el.get("tr") == "data":
                xy = list(zip(el["x"], el["y"]))
            elif el["type"] == "line" and el.get("tr") == "yaxis":
                xy = [((x0 + x1) / 2, y) for y in el["y"]]
            else:
                continue
            out = [p for p in xy if not (x0 - 1e-9 <= p[0] <= x1 + 1e-9 and y0 - 1e-9 <= p[1] <= y1 + 1e-9)]
            if out:
                errs.append("M %s %s: %d of %d positions outside the axes limits (first %s)" % (fig, g, len(out), len(xy), out[0]))
    for grp in SAME_Y[fig]:
        lims = {tuple(els["axes|%d" % i]["ylim"]) for i in grp}
        if len(lims) != 1:
            errs.append("M %s: axes %s show the same quantity but have y limits %s" % (fig, grp, sorted(lims)))
    if fig == "fig_val_test":
        for i in (0, 1):
            a = els["axes|%d" % i]
            if a["xlim"] != a["ylim"]:
                errs.append("M fig_val_test axes %d: x and y limits differ (val vs test must share one scale)" % i)
    # every visible text object, with multiplicity: expected texts + legend labels + titles / axis labels, nothing else
    from collections import Counter
    want = Counter(e["text"] for e in E.values() if e["type"] == "text")
    want += Counter(lab for g, el in els.items() if g.startswith("legend|") for lab in el["labels"])
    want += Counter(x for t in axm for x in t[:3] if x)
    got = Counter(els.get("alltext", {}).get("texts", []))
    if got != want:
        errs.append("M %s: visible texts differ from the expected texts (extra %s, missing %s)"
                    % (fig, dict(got - want), dict(want - got)))


def check_figure(fig, F, S, errs):
    els = F["elements"]
    try:
        E = EXPECT[fig](S, errs)
    except Exception as ex:          # a malformed source: a failure of its own category, never coverage of a negative
        errs.append("X %s: expected elements cannot be built: %s: %s" % (fig, type(ex).__name__, ex))
        return
    drawn = {g for g in els if not STRUCT.match(g)}
    for g in sorted(drawn - set(E)):
        errs.append("E %s: element %s drawn but not expected" % (fig, g))
    for g in sorted(set(E) - drawn):
        errs.append("E %s: expected element %s not drawn" % (fig, g))
    for g in sorted(drawn & set(E)):
        cmp_el(fig, g, E[g], els[g], errs)
    # M: structure
    nax = len([g for g in els if g.startswith("axes|")])
    if nax != N_AXES[fig]:
        errs.append("M %s: %d axes, want %d" % (fig, nax, N_AXES[fig]))
    xt = dict(XTICKS.get(fig, {}))
    if fig == "fig_exp2":
        xt[1] = exp_xticks_exp2(S)
    for i, labs in xt.items():
        got = els.get("xticks|%d" % i, {}).get("labels")
        if got != labs:
            errs.append("M %s: x tick labels of axes %d are %s, want %s" % (fig, i, got, labs))
    check_structure(fig, els, E, xt, errs)
    legs = [els[g]["labels"] for g in sorted((g for g in els if g.startswith("legend|")), key=lambda g: int(g.split("|")[1]))]
    if legs != LEGENDS[fig]:
        errs.append("M %s: legends %s, want %s" % (fig, legs, LEGENDS[fig]))
    want_split = "test" if fig in TEST_FIGS else "val"
    if F["split"] != want_split:
        errs.append("M %s: split %s, want %s" % (fig, F["split"], want_split))


# ====================================================================================== T: no test value in a val figure
def leaves(x, out):
    if isinstance(x, bool):
        return out
    if isinstance(x, (int, float)):
        out.append(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            leaves(v, out)
    elif isinstance(x, list):
        for v in x:
            leaves(v, out)
    return out


def key(v):
    return float("%.12g" % v)


def check_test_free(FN, S, errs):
    for p in FN["inputs_val_figures"]:
        if re.search(r"s09|test|sealed", p):
            errs.append("T val figures read %s" % p)
    test = {key(v) for t in (S.t, S.t06, S.t07, S.t07b, S.t03) for v in leaves(t, []) if abs(v) > 1e-6}
    val = {key(v) for t in (S.f1, S.f2, S.s03, S.s06, S.s07, S.s07b, S.g1, S.r0, S.rend) for v in leaves(t, [])}
    val |= {key(v) for e in S.edges.values() for v in leaves(e, [])}
    val |= {key(v) for _, vm in S.vm.values() for v in leaves(vm, [])}
    tleaves = [v for t in (S.t, S.t06, S.t07, S.t07b, S.t03) for v in leaves(t, []) if abs(v) > 1e-6]
    vleaves = [v for t in (S.f1, S.f2, S.s03, S.s06, S.s07, S.s07b, S.g1, S.r0, S.rend) for v in leaves(t, [])]
    vleaves += [v for e in S.edges.values() for v in leaves(e, [])] + [v for _, vm in S.vm.values() for v in leaves(vm, [])]
    # texts of val figures carry comparison medians (verdict labels), edge counts / rates and render PSNRs: the val set
    # for the text scan is these sources only (a broad corpus would hide a rounded test number by coincidence)
    blocks = [c[m] for c in list(S.s06["comparisons"].values()) + list(S.s07["comparisons"].values()) + S.s07b["comparisons"]
              for m in ("psnr", "centre_rmse_cm", "centre_1on_cm") if m in c]
    vtext = [v for b in blocks for v in b["medians"].values()] + leaves(S.r0, []) + leaves(S.rend, [])
    vtext += [v for e in S.edges.values() for v in leaves(e, [])] + [v for _, vm in S.vm.values() for v in leaves(vm, [])]
    vtext += [100 * e["n_accepted"] / e["n_candidate_edges"] for e in S.edges.values()]
    tfmt = {d: {"%.*f" % (d, abs(v)) for v in tleaves} for d in (1, 2, 3)}
    vfmt = {d: {"%.*f" % (d, abs(v)) for v in vtext} for d in (1, 2, 3)}
    for fig, F in FN["figures"].items():
        if fig in TEST_FIGS:
            continue
        for g, el in F["elements"].items():
            if el["type"] == "text" and not g.startswith("tag|"):
                for m in re.finditer(r"\d+\.(\d+)", el["text"]):
                    d = len(m.group(1))
                    if d in tfmt and m.group(0) in tfmt[d] and m.group(0) not in vfmt[d]:
                        errs.append("T %s %s: number %s in a text is a test number" % (fig, g, m.group(0)))
                continue
            if STRUCT.match(g) or el["type"] not in ("points", "line"):
                continue
            # y values only (x positions are layout); medians of val values are drawn as dash lines (y)
            vals = [p[1] for p in el.get("xy", [])] + el.get("y", [])
            for v in vals:
                if abs(v) > 1e-6 and key(v) in test and key(v) not in val:
                    errs.append("T %s %s: drawn value %r is a test number" % (fig, g, v))
                    break


# ====================================================================================== C: captions
def cap_values(fig, S, errs):
    if fig == "fig_exp1_offsets":
        models = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in S.f1["models"]}
        cells = {}
        for m in S.f1["models"]:
            cells.setdefault((m["method"], m["scene"], m["condition"]), []).append(norm(m["t_hat_T_cm"]))
        if any(len(v) != 2 for v in cells.values()):
            errs.append("C fig_exp1_offsets: a cell does not have k1 and k2")
        cm = [med(v) for v in cells.values()]
        n1 = {len(m["d_cm"]) for m in S.f1["models"] if m["scene"] == "fr1"}
        n3 = {len(m["d_cm"]) for m in S.f1["models"] if m["scene"] == "fr3"}
        if len(n1) != 1 or len(n3) != 1:
            errs.append("C fig_exp1_offsets: camera counts differ inside a scene (%s, %s)" % (n1, n3))
        tr = {m["U"]["trajectory"]["n"] for m in S.s03["models"] if m["scene"] == "fr1"}
        if tr != n1:
            errs.append("C fig_exp1_offsets: fr1 camera count %s vs s03 trajectory n %s" % (n1, tr))
        return {"n1": min(n1), "n3": min(n3), "nm": len(models), "tmin": fx(min(cm), 2), "tmax": fx(max(cm), 2)}
    if fig == "fig_exp1_branches":
        s3 = {(m["scene"], m["condition"], m["method"], m["k"]): m for m in S.s03["models"]}
        cells = [med([s3[(s, c, "H", k)]["R-P00"] for k in (1, 2)]) for s in SC for c in ("Translation L5", "Scale L4", "Yaw L4")]
        if max(cells) >= 0:
            errs.append("C fig_exp1_branches: caption says R − P00 H medians all negative on the biased conditions")
        g1c = []
        for c in ("Clean", "Rotation L5", "Translation L5"):
            ok = all(max(med([s3[(s, c, "H", k)]["T-U"] for k in (1, 2)]), med([s3[(s, c, "H", k)]["R-U"] for k in (1, 2)])) >= THR
                     for s in SC)
            if ok != S.g1["conditions"][c]["both_scenes"]:
                errs.append("C fig_exp1_branches: G1 %s recomputed %s, g1.json %s" % (c, ok, S.g1["conditions"][c]["both_scenes"]))
            g1c += [c] if ok else []
        if (len(g1c) == 3) != S.g1["G1"]:
            errs.append("C fig_exp1_branches: G1 recomputed vs g1.json")
        return {"rpmin": fx(min(cells), 2, True), "g1n": len(g1c)}
    if fig == "fig_main_psnr":
        c = S.s06["comparisons"]
        nh = [k for k in COND4 if rule(c["robust-nf|%s" % k]["psnr"]["pairs"]) == ("成立", 1)]
        md = [med(c["robust-nf|%s" % k]["psnr"]["pairs"][s]) for k in COND4 for s in SC]
        rf = {s: med(c["robust-frozen|clean"]["psnr"]["pairs"][s]) for s in SC}
        if not all(v < 0 for v in rf.values()):
            errs.append("C fig_main_psnr: caption says Robust is worse than Frozen on Clean")
        return {"nh": len(nh), "lo": fx(min(md), 3, True), "hi": fx(max(md), 3, True), "rf1": fx(rf["fr1"], 3, True),
                "rf3": fx(rf["fr3"], 3, True)}
    if fig == "fig_main_traj":
        rob = [med(method_vals(S, s, c, "robust", "centre_rmse_cm", errs, "caption")) for s in SC for c in COND4]
        uni = [med(method_vals(S, s, c, "uniform", "centre_rmse_cm", errs, "caption")) for s in SC for c in COND4]
        return {"rmin": fx(min(rob), 2), "rmax": fx(max(rob), 2), "umin": fx(min(uni), 2), "umax": fx(max(uni), 2)}
    if fig == "fig_o12":
        comp = {c["cond"]: c["psnr"] for c in S.s07b["comparisons"] if c["comparison"] == "NF∘R − Robust"}
        hb = [CLONG[k] for k in COND4 if rule(comp[CLONG[k]]["pairs"]) == ("成立", 1)]
        hw = [CLONG[k] for k in COND4 if rule(comp[CLONG[k]]["pairs"]) == ("成立", -1)]
        un = [CLONG[k] for k in COND4 if rule(comp[CLONG[k]]["pairs"])[0] == "不稳定"]
        if len(hb) != 1 or len(hw) != 1 or len(hb + hw + un) != 4:
            errs.append("C fig_o12: caption names one condition each for NF∘R better / Robust better, the rest unstable")
        # claim: on test the Clean advantage shrinks to within noise
        tc = [c["psnr"] for c in S.t07b["comparisons"] if c["comparison"] == "NF∘R − Robust" and c["cond"] == "Clean"][0]
        if rule(tc["pairs"])[0] != "方向一致但在噪声内" or rule(tc["pairs"])[1] != 1:
            errs.append("C fig_o12: caption says the Clean advantage of NF∘R is within noise on test")
        md = lambda c, s: fx(med(comp[c]["pairs"][s]), 3, True)  # noqa: E731
        return {"hb": hb[0] if hb else None, "hw": hw[0] if hw else None, "un": " and ".join(un), "un_zh": " 和 ".join(un),
                "c1": md("Clean", "fr1"), "c3": md("Clean", "fr3"), "r1": md("Rotation L5", "fr1"), "r3": md("Rotation L5", "fr3")}
    if fig == "fig_exp2":
        rows = shift_rows(S, errs)
        hp = [CLONG[k.split("|")[1]] for k in KEYS7 if k.startswith("cl-cf|") and rule(S.s07["comparisons"][k]["psnr"]["pairs"])[0] == "成立"]
        z = [v[2] for v in rows.values()]
        meths = {r[:-3].rsplit("_", 1)[1] for r in rows}
        if meths != {"cl", "cf", "nf"}:
            errs.append("C fig_exp2: shift rows are %s (caption: CL, CF and NF runs)" % meths)
        return {"hp": " and ".join(hp), "hp_zh": " 和 ".join(hp), "n": len(rows), "zmin": fx(min(z), 2), "zmax": fx(max(z), 2)}
    if fig == "fig_r0":
        rows = S.r0["rows"]
        win = [r for r in rows if all(abs(r["v3"][k] - r["v2"][k]) <= r["tolerance"][t]
                                      for k, t in (("P00_psnr", "P00_psnr_db"), ("aligned_ate_cm", "aligned_ate_cm")))]
        out = [r for r in rows if r not in win]
        if len(out) != 1 or out[0]["scene"] != "fr3" or "trans" not in out[0]["cell"]:
            errs.append("C fig_r0: caption says fr3 Translation L5 is the one cell outside")
            return {}
        r = out[0]
        dp, da = r["v3"]["P00_psnr"] - r["v2"]["P00_psnr"], r["v3"]["aligned_ate_cm"] - r["v2"]["aligned_ate_cm"]
        if not (dp > 0 and da < 0):
            errs.append("C fig_r0: caption says both differences are in v3's favour")
        s3 = {m["run_id"]: m for m in S.s03["models"]}
        base = r["hist_run"][:-len("_k1_H")]
        rng = [s3["%s_k%d_%s" % (base, k, mt)]["P00_old_psnr"] for k in (1, 2) for mt in ("H", "HE")]
        if not (min(rng) <= r["v3"]["P00_psnr"] <= max(rng)):
            errs.append("C fig_r0: caption says the v3 P00 lies inside the v2 range of its cell")
        return {"nin": len(win), "dp": fx(dp, 3, True), "da": fx(da, 3, True)}
    if fig == "fig_val_test":
        rows = S.t["val_vs_test"]
        same = [r for r in rows if all((r["val_medians"][s] > 0) == (r["test_medians"][s] > 0) for s in SC)]
        ni = len([r for r in rows if r["metric"] == "psnr"])
        sm = S.t["val_vs_test_summary"]
        if (sm["n"], sm["n_consistent"], sm["n_image_metric"]) != (len(rows), len(same), ni):
            errs.append("C fig_val_test: s09 summary disagrees with the rows")
        wk = [r for r in rows if weaker(r)]
        if any(r["metric"] != "psnr" for r in wk):
            errs.append("C fig_val_test: caption says the weaker verdicts are image verdicts")
        return {"ni": ni, "nt": len(rows) - ni, "nc": len(same), "n": len(rows), "nw": len(wk)}
    if fig == "fig_renders":
        return {}
    raise KeyError(fig)


CAP_PHRASES = {   # fixed phrases a caption must contain (EN, ZH)
    "fig_o12": [("Added analysis O12 (report only, val; the frozen verdicts of §3 are not changed)",
                 "补充分析 O12（只报告，val；§3 的冻结判定不变）"),
                ("On test the Clean advantage of NF∘R shrinks to within noise (§7), so it is weak.",
                 "在 test 上，NF∘R 在 Clean 上的优势缩到噪声内（§7），所以这一点只能弱表述。")],
    "fig_val_test": [("Test (scored once, report only)", "Test（只评分一次，只报告）")],
    "fig_renders": [("NF∘R is the added analysis O12 (report only, §4), not a frozen method.",
                     "NF∘R 是补充分析 O12（只报告，§4），不是冻结方法。"),
                    ("an illustration, not evidence", "只作示意，不是证据")],
    "fig_exp1_offsets": [("GT not used to estimate U/T/R/S", "GT 不用于估计 U/T/R/S")],
    "fig_exp1_branches": [("GT not used to estimate U/T/R/S", "GT 不用于估计 U/T/R/S")],
    "fig_main_psnr": [("Frozen §5.3 verdicts", "冻结 §5.3 判定")],
    "fig_main_traj": [("Frozen §5.3 verdicts", "冻结 §5.3 判定")],
    "fig_exp2": [("§5.3 verdicts from the step table", "取自步骤表的 §5.3 判定")],
    "fig_r0": [("(report-only)", "（只报告）")]}


def check_captions(CAPS, S, errs):
    if sorted(CAPS) != sorted(FIGS):
        errs.append("C captions.json holds %s" % sorted(CAPS))
    for fig in FIGS:
        cap = CAPS.get(fig)
        if cap is None:
            continue
        want = cap_values(fig, S, errs)
        if cap["values"] != want:
            errs.append("C %s: caption values %s, recomputed %s" % (fig, cap["values"], want))
        for lang in ("en", "zh"):
            try:
                filled = cap[lang].format(**cap["values"])
            except (KeyError, IndexError) as ex:
                errs.append("C %s %s: template does not fill: %s" % (fig, lang, ex))
                continue
            if filled != cap["text"][lang]:
                errs.append("C %s %s: caption text is not the filled template" % (fig, lang))
            if re.search(r"\{[a-z][a-z0-9_]*\}", cap["text"][lang]):
                errs.append("C %s %s: unfilled placeholder" % (fig, lang))
        for en, zh in CAP_PHRASES.get(fig, []):
            if en not in cap["text"]["en"]:
                errs.append("C %s en: required phrase missing: %r" % (fig, en))
            if zh not in cap["text"]["zh"]:
                errs.append("C %s zh: required phrase missing: %r" % (fig, zh))
        if fig != "fig_o12" and fig != "fig_renders" and re.search(r"NF∘R", cap["text"]["en"]):
            errs.append("C %s: NF∘R named outside the O12 captions" % fig)


# ====================================================================================== D, F, R
def check_docs(texts, errs):
    old = rc.FIG_CAPS
    for name, t in texts.items():
        lang = "en" if name.startswith("en") else "zh"
        for f in rc.check_figures(lang, t):
            errs.append("D %s: %s" % (name, f))
    rc.FIG_CAPS = old


def png_dpi(b):
    i = b.find(b"pHYs")
    if i < 0:
        return None
    x, y, u = struct.unpack(">IIB", b[i + 4:i + 13])
    return round(x * 0.0254), round(y * 0.0254), u


def check_png(FN, errs, pre_sync):
    for fig in FIGS:
        F = FN["figures"].get(fig)
        if F is None:
            errs.append("F %s: not in figure_numbers.json" % fig)
            continue
        p = FIGDIR / (fig + ".png")
        b = p.read_bytes()
        if hashlib.sha256(b).hexdigest() != F["sha256"]:
            errs.append("F %s: PNG sha256 differs from figure_numbers.json" % fig)
        if png_dpi(b) != (300, 300, 1):
            errs.append("F %s: PNG is not 300 dpi (%s)" % (fig, png_dpi(b)))
        if not pre_sync:
            m = MIRROR_FIG / (fig + ".png")
            if not m.exists() or sha(m) != F["sha256"]:
                errs.append("F %s: mirror copy (= tool docs/figures) missing or different" % fig)


OPENED = {"on": False, "files": set()}
TESTISH = re.compile(r"(^|/)(s09_[^/]*|[^/]*test[^/]*|sealed[^/]*)(/|$)")


def _audit(event, args):
    if OPENED["on"] and event == "open" and args and isinstance(args[0], (str, bytes, Path)):
        p = Path(args[0] if not isinstance(args[0], bytes) else args[0].decode()).resolve()
        if str(p).startswith(str(ROOT) + "/"):
            OPENED["files"].add(str(p.relative_to(ROOT)))


sys.addaudithook(_audit)


def load_mf():
    import importlib.util
    spec = importlib.util.spec_from_file_location("make_figures", HERE / "make_figures.py")
    mf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mf)
    return mf


def check_provenance(FN, errs, mf, patch=None):
    """T (provenance): every repo file opened while the val data are loaded and the val figures are drawn"""
    if patch:
        patch(mf)
    OPENED["files"] = set()
    OPENED["on"] = True
    try:
        Dv = mf.Data(test=False)
        figs = {}
        for fig in FIGS:
            if fig not in TEST_FIGS:
                figs[fig] = mf.render(fig, Dv)
    finally:
        OPENED["on"] = False
    opened = {f for f in OPENED["files"] if not f.startswith("scripts/")}
    for f in sorted(opened):
        if TESTISH.search(f) and "figures/renders/" not in f:
            errs.append("T val data / val figures opened %s" % f)
    declared = set(FN["inputs_val_figures"])
    if opened != declared:
        errs.append("T files opened for the val figures %s differ from the declared inputs %s"
                    % (sorted(opened - declared)[:3], sorted(declared - opened)[:3]))
    return Dv, figs


def check_rerender(FN, errs):
    mf = load_mf()
    Dv, figs = check_provenance(FN, errs, mf)
    Dt = mf.Data(test=True)
    for fig in FIGS:
        d, png, _ = figs[fig] if fig in figs else mf.render(fig, Dt)
        d = json.loads(json.dumps(d, ensure_ascii=False))
        if d != FN["figures"][fig]["elements"]:
            errs.append("R %s: re-rendered elements differ from figure_numbers.json" % fig)
        if hashlib.sha256(png).hexdigest() != FN["figures"][fig]["sha256"]:
            errs.append("R %s: re-rendered PNG differs from the file" % fig)


# ====================================================================================== runner
def load_texts():
    return {"en_mirror": rc.DOCS["en"].read_text() if rc.DOCS["en"].exists() else "",
            "en_build": rc.BUILD_EN.read_text(), "zh": rc.DOCS["zh"].read_text()}


def check_all(FN, CAPS, S, texts, pre_sync=False, rerender=False):
    errs = []
    if sorted(FN["figures"]) != sorted(FIGS):
        errs.append("M figure_numbers.json holds %s" % sorted(FN["figures"]))
    for fig in FIGS:
        if fig in FN["figures"]:
            check_figure(fig, FN["figures"][fig], S, errs)
    check_test_free(FN, S, errs)
    check_captions(CAPS, S, errs)
    check_docs({k: v for k, v in texts.items() if not (pre_sync and k == "en_mirror")}, errs)
    check_png(FN, errs, pre_sync)
    if rerender:
        check_rerender(FN, errs)
    return errs


def negatives(FN, CAPS, S, texts):
    out = []

    def run(what, kind, fn=None, cn=None, sn=None, tn=None):
        F2, C2, S2, T2 = copy.deepcopy(FN), copy.deepcopy(CAPS), copy.deepcopy(S), dict(texts)
        if fn:
            fn(F2)
        if cn:
            cn(C2)
        if sn:
            sn(S2)
        if tn:
            tn(T2)
        e = check_all(F2, C2, S2, T2)
        cats = sorted({x.split(" ")[0] for x in e})
        out.append({"what": what, "expected": kind, "caught": bool(e), "in_expected_category": kind in cats,
                    "categories": cats, "first_fails": e[:3]})
        print("%-6s %-3s %s  %s" % ("CAUGHT" if e else "MISSED", kind, what, (e[:1] or [""])[0][:130]))

    el = lambda F, f, g: F["figures"][f]["elements"][g]  # noqa: E731

    def n1(F):
        el(F, "fig_main_psnr", "psnr|fr1|robust")["xy"][0][1] += 0.05
    run("change a drawn point (fig_main_psnr Robust fr1 Clean k3 + 0.05 dB)", "E", fn=n1)

    def n2(F):
        el(F, "fig_o12", "o12|fr3|NF∘R")["xy"].pop()
    run("delete a run (one seed of fig_o12 NF∘R fr3)", "E", fn=n2)

    def n2b(S2):
        S2.s06["runs"] = [r for r in S2.s06["runs"] if r["run_id"] != "fr3_clean_k5_nf"]
    run("a run missing from the source (s06 fr3_clean_k5_nf)", "E", sn=n2b)

    def n3(F):
        del F["figures"]["fig_exp2"]["elements"]["seg|fr1|clean"]
    run("delete an element (fig_exp2 N15 fr1 Clean)", "E", fn=n3)

    def n4(F):
        F["figures"]["fig_main_traj"]["elements"]["centre|fr1|extra"] = copy.deepcopy(el(F, "fig_main_traj", "centre|fr1|nf"))
    run("an element that is not expected", "E", fn=n4)

    def n5(C):
        v = C["fig_main_psnr"]["values"]
        C["fig_main_psnr"]["text"]["en"] = C["fig_main_psnr"]["text"]["en"].replace(v["hi"], "+3.582")
        C["fig_main_psnr"]["text"]["zh"] = C["fig_main_psnr"]["text"]["zh"].replace(v["hi"], "+3.582")
        v["hi"] = "+3.582"
    run("change a caption number in captions.json (fig_main_psnr upper end)", "C", cn=n5)

    def n6(T):
        old = CAPS["fig_r0"]["text"]["en"]
        T["en_mirror"] = T["en_mirror"].replace(old, old.replace(CAPS["fig_r0"]["values"]["dp"], "+0.711"))
    run("change a caption number in the EN doc only (fig_r0 P00 difference)", "D", tn=n6)

    def n6z(T):
        old = CAPS["fig_exp2"]["text"]["zh"]
        T["zh"] = T["zh"].replace(old, old.replace(CAPS["fig_exp2"]["values"]["zmax"], "3.71"))
    run("change a caption number in the ZH doc only (fig_exp2 zmax)", "D", tn=n6z)

    def n7(F):
        e = el(F, "fig_main_psnr", "vpsnr|nf-frozen|rot")
        e["text"] = e["text"].replace("unstable", "holds, 1st better")
    run("draw an unstable verdict as holds (fig_main_psnr NF − Frozen Rot L5)", "E", fn=n7)

    def n8s(S2):
        S2.s06["comparisons"]["nf-frozen|rot"]["psnr"]["verdict"] = "成立"
        S2.s06["comparisons"]["nf-frozen|rot"]["psnr"]["sign"] = 1

    def n8f(F):
        e = el(F, "fig_main_psnr", "vpsnr|nf-frozen|rot")
        e["text"] = e["text"].replace("unstable", "holds, 1st better")
    run("unstable written as holds in the step table and in the figure", "V", fn=n8f, sn=n8s)

    tv = [c for c in S.t07b["comparisons"] if c["comparison"] == "NF∘R − Robust" and c["cond"] == "Clean"][0]["psnr"]["pairs"]["fr1"][0]

    def n9(F):
        el(F, "fig_o12", "d|fr1|clean")["xy"][0][1] = tv
    run("put a test value into a val figure (fig_o12 NF∘R − Robust Clean fr1 k3)", "T", fn=n9)

    def n10(F):
        F["inputs_val_figures"].append("refine-logs/s09_s07b_tables.json")
    run("a val figure reads a test table", "T", fn=n10)

    def n11(F):
        el(F, "fig_o12", "header")["text"] = "Added analysis O12 — frozen verdict (val)"
    run("label O12 as a frozen verdict (figure header)", "E", fn=n11)

    def n12(C):
        for lang, a, b in (("en", "Added analysis O12 (report only, val; the frozen verdicts of §3 are not changed)",
                            "O12 (frozen verdict, val)"), ("zh", "补充分析 O12（只报告，val；§3 的冻结判定不变）", "O12（冻结判定，val）")):
            C["fig_o12"][lang] = C["fig_o12"][lang].replace(a, b)
            C["fig_o12"]["text"][lang] = C["fig_o12"]["text"][lang].replace(a, b)
    run("label O12 as a frozen verdict (caption, template and text)", "C", cn=n12)

    def n13(C):
        s = " On test the Clean advantage of NF∘R shrinks to within noise (§7), so it is weak."
        C["fig_o12"]["en"] = C["fig_o12"]["en"].replace(s, "")
        C["fig_o12"]["text"]["en"] = C["fig_o12"]["text"]["en"].replace(s, "")
    run("drop the weak-on-test sentence of the O12 caption", "C", cn=n13)

    def n14(F):
        e = el(F, "fig_renders", "psnr|clean|robust")
        e["text"] = "15.42 dB"
    run("change a PSNR label of a render", "E", fn=n14)

    def n15(F):
        el(F, "fig_renders", "img|clean|nf")["src_sha256"] = el(F, "fig_renders", "img|clean|robust")["src_sha256"]
    run("swap a render image (NF shows the Robust render)", "E", fn=n15)

    def n16(F):
        els = F["figures"]["fig_val_test"]["elements"]
        g = [g for g in els if g.startswith("vt|image|") and g.endswith("|weaker")][0]
        e = els.pop(g)
        els[g.replace("|weaker", "|same")]["xy"] += e["xy"]
    run("draw a weaker test verdict as same (fig_val_test)", "E", fn=n16)

    def n17(F):
        F["figures"]["fig_r0"]["sha256"] = "0" * 64
    run("PNG sha256 in figure_numbers.json changed", "F", fn=n17)

    def n18(F):
        e = el(F, "fig_main_traj", "vcentre|robust-frozen|trans")
        e["text"] = e["text"].replace("1st better", "1st worse")
    run("swap a direction word (fig_main_traj Robust − Frozen Trans L5)", "E", fn=n18)

    def n19(S2):
        S2.edges["fr1_pose_rot_7p34deg_k4_robust"] = dict(S2.edges["fr1_pose_rot_7p34deg_k4_robust"], n_accepted=560)
    run("Robust edges differ between conditions (caption claim)", "C", sn=n19)

    def n20(S2):
        r = S2.r0["rows"][3]
        r["v3"] = dict(r["v3"], P00_psnr=r["v2"]["P00_psnr"] - 0.611)
    run("R0 outlier no longer in v3's favour (source)", "C", sn=n20)

    def n21(T):
        T["zh"] = T["zh"].replace(CAPS["fig_val_test"]["text"]["zh"], CAPS["fig_val_test"]["text"]["zh"] + "（val）")
    run("ZH doc caption differs from captions.json", "D", tn=n21)

    def n22(F):
        F["figures"]["fig_o12"]["split"] = "test"
    run("a val figure marked as test", "M", fn=n22)

    # a rounded number can coincide with a val number (fr1 test median 0.842 here = an s07 val value 0.8423 at three
    # decimals): such a case is caught only by E; the text scan is shown on the fr3 test median, which does not collide
    tm = S.t06["comparisons"]["robust-nf|clean"]["psnr"]["medians"]["fr3"]

    def n23(F):
        e = el(F, "fig_main_psnr", "vpsnr|robust-nf|clean")
        e["text"] = re.sub(r"fr3 [^ ]+$", "fr3 " + fx(tm, 3, True), e["text"])
    run("a rounded test median in a val verdict label (fig_main_psnr Robust − NF Clean fr3)", "T", fn=n23)

    def n24(F):
        el(F, "fig_exp1_branches", "axes|4")["ylabel"] = "aligned centre\nRMSE (cm)"
    run("change an axis label (fig_exp1_branches: aligned instead of unaligned)", "M", fn=n24)

    def n25(F):
        t = el(F, "fig_r0", "yticks|0")
        t["labels"] = t["labels"][:1] + [l + "5" for l in t["labels"][1:]]
    run("tick labels that do not match their positions (fig_r0)", "M", fn=n25)

    def n26(F):
        el(F, "fig_o12", "axes|1")["ylim"] = [v + 1 for v in el(F, "fig_o12", "axes|1")["ylim"]]
    run("panels of the same quantity on different y scales (fig_o12 a/b)", "M", fn=n26)

    def n27(F):
        el(F, "fig_exp2", "alltext")["texts"].append("CL better in every run")
    run("an untagged free text in a figure", "M", fn=n27)

    def n28(F):
        el(F, "fig_main_traj", "alltext")["texts"].append("holds, 1st better")
    run("an untagged duplicate of an allowed text", "M", fn=n28)

    def n29(F):
        t = el(F, "fig_main_psnr", "yticks|0")
        t["labels"] = t["labels"][:-1]
    run("a numeric tick label missing", "M", fn=n29)

    # provenance: the generator reads a test table while loading the val data
    errs = []
    mf = load_mf()
    orig = mf.Data.__init__

    def patched(self, test=False):
        orig(self, test=test)
        if not test:
            self.extra = mf.J(RL / "s09_s07b_tables.json")

    check_provenance(FN, errs, mf, patch=lambda m: setattr(m.Data, "__init__", patched))
    cats = sorted({x.split(" ")[0] for x in errs})
    out.append({"what": "the generator opens a test table while drawing the val figures (re-render with a patched Data)",
                "expected": "T", "caught": bool(errs), "in_expected_category": "T" in cats, "categories": cats,
                "first_fails": errs[:3]})
    print("%-6s %-3s %s  %s" % ("CAUGHT" if errs else "MISSED", "T", out[-1]["what"], (errs[:1] or [""])[0][:130]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--negative", action="store_true")
    ap.add_argument("--pre-sync", action="store_true", help="skip the mirror copies (before the figures are on tool)")
    a = ap.parse_args()
    FN, CAPS = J(FN_PATH), J(CAP_PATH)
    S = Src()
    texts = load_texts()
    for p in (rc.DOCS["en"], rc.BUILD_EN, rc.DOCS["zh"], HERE / "make_figures.py", HERE / "results_check.py",
              Path(__file__).resolve()):
        if p.exists():
            READ[str(p.resolve().relative_to(ROOT))] = sha(p)
    for fig in FIGS:
        READ["figures/%s.png" % fig] = sha(FIGDIR / (fig + ".png"))
    stamp = {"written_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if not a.negative:
        errs = check_all(FN, CAPS, S, texts, pre_sync=a.pre_sync, rerender=True)
        counts = {f: {"n_elements": FN["figures"][f]["n_elements"], "split": FN["figures"][f]["split"],
                      "sha256": FN["figures"][f]["sha256"]} for f in FIGS if f in FN["figures"]}
        out = {"result": "PASS" if not errs else "FAIL", "stamp": stamp, "pre_sync": a.pre_sync, "n_fails": len(errs),
               "fails": errs, "figures": counts, "categories": "E M V T C D F R", "files_read_sha256": READ}
        (RL / "FIGURE_ASSERTS.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        for e in errs[:80]:
            print(e)
        print(out["result"], len(errs), "fails;", sum(c["n_elements"] for c in counts.values()), "elements in", len(counts), "figures")
        return 0 if not errs else 1
    base = check_all(FN, CAPS, S, texts)
    if base:
        print("base does not pass; fix it before the negatives:", base[:5])
        return 1
    res = negatives(FN, CAPS, S, texts)
    ok = all(r["caught"] and r["in_expected_category"] for r in res)
    (RL / "FIGURE_ASSERTS_negative.json").write_text(json.dumps(
        {"result": "PASS" if ok else "FAIL", "stamp": stamp, "n": len(res), "n_caught": sum(r["caught"] for r in res),
         "n_in_expected_category": sum(r["in_expected_category"] for r in res), "mutations": res,
         "files_read_sha256": READ}, indent=1, ensure_ascii=False) + "\n")
    print("negatives", sum(r["caught"] for r in res), "/", len(res), "caught;",
          sum(r["in_expected_category"] for r in res), "in the expected category")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
