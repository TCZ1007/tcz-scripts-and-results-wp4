#!/usr/bin/env python3
"""s08 figure asserts (WP4 v2): every number drawn in the 8 figures and every number in their captions is checked
against the run files, independently of make_figures.py.

What is checked, per figure:
  E  every data element (gid) that make_figures drew is expected here and every expected element is drawn: the expected
     values are recomputed from the run files (val_summary.json, val_record.json, snapshot summaries, run_meta.json,
     cost.json), outputs/candidate.json, verdict.json, e1_checks.json, R0b_T019.json, match_cache/index.json and, for the
     epipolar figure, the bundle (torch) computation done on tool (logs/env/s08_epi_check.json) with the pair rule and
     the 8-point grid rule (SeedSequence([20261214, 0])) re-derived here, and the depth render of training view i
     (docs/figures/renders/depth_err_train_*_final.*); the run index is built here from plan.tsv + formal_log.tsv
     (results_check.py is used for its constants and number format only); seed counts per cell are part of the
     expected elements; exact x position, width, axes and extent of every element
  M  figure structure: number of axes, axis scales, every data element inside its axes limits, exact decoration gids,
     zero lines, legend labels, categorical tick positions and labels on x and y
  P  pass/fail encoding (fill, hatch) agrees with the frozen rules and with candidate.json / verdict.json
  X  categorical tick labels are in the expected order (a point is drawn at the right condition / pair / method)
  N  every figure text with a digit is an expected text (values, labels) or one of the fixed texts listed here
  S  the drawn values agree with the s07 tables (refine-logs/orchestration/s07_tables.md, check:<name> blocks)
  T  no test value: J() refuses any sealed*/ or test_* file, make_figures read none; every numeric leaf of the drawn
     elements (positions, extents, bottoms, ranges, bands, segment ends, numbers in texts) is compared with every
     numeric leaf of the test summaries of the runs drawn (ints, trajectory and small values included; a test leaf equal
     to the val leaf at the same place of the same run carries no test information and is listed, not failed)
  C  captions (EN, ZH): each caption is equal, character for character, to a template held here whose numbers and
     claim clauses (lists of conditions, pairs, methods) are filled from the recomputed values; the claims are then
     tested against every row they speak about (no number or word can change without a failure)
  D  docs: each figure block (<!-- fig:NAME --> ... <!-- /fig -->) is in its section, once, with the image link and the
     caption of captions.json (EN: s09 draft (EN_DRAFT) and mirror docs/results.md; ZH: refine-logs/EXPERIMENT_RESULTS.md)
  F  PNG files: sha256 = figure_numbers.json, 300 dpi, mirror copy (remote-mirror/docs/figures/) identical
Outputs refine-logs/FIGURE_ASSERTS.json (or FIGURE_ASSERTS_negative.json with --negative) with the sha256 of every
file read.  --pre-docs / --pre-sync skip D / the mirror part of F (for runs before the docs are written / synced).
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

if not __debug__:   # s09 (A13): the checks are assert statements; python -O would skip them
    sys.exit("refusing to run under python -O: the checks in this script are assert statements")
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import results_check as rc  # noqa: E402

O = rc.O
FIGDIR = ROOT / "figures"
FN_PATH = FIGDIR / "data" / "figure_numbers.json"
CAP_PATH = FIGDIR / "data" / "captions.json"
MIRROR_FIG = ROOT / "remote-mirror" / "docs" / "figures"
EPI_CHECK = ROOT / "remote-mirror" / "logs" / "env" / "s08_epi_check.json"
TABLES = rc.RL / "orchestration" / "s07_tables.md"
EN_DRAFT = rc.RL / "orchestration" / "s09_results_en.md"
DOC_PATHS = {"en": [EN_DRAFT, rc.DOCS["en"]], "zh": [rc.DOCS["zh"]]}
FIGS = ["fig_e1_cells", "fig_e2_lr", "fig_e2_curves", "fig_e3_pairs", "fig_e3_epipolar", "fig_selection", "fig_confirm",
        "fig_cost"]
SECTION = {"fig_e1_cells": 2, "fig_e2_lr": 3, "fig_e2_curves": 3, "fig_e3_pairs": 4, "fig_e3_epipolar": 4,
           "fig_selection": 5, "fig_confirm": 5, "fig_cost": 8}
CONDS, CORE, SCENES = rc.CONDS, rc.CORE, rc.SCENES
SHORTC = {"clean": "Clean", "rot": "Rot L5", "trans": "Trans L5", "scale": "Scale L4", "yaw": "Yaw L4", "exp": "Exp L5"}
STEPS = rc.STEPS
PASS_C, FAIL_C, PASS_BG = "#009e73", "#d55e00", "#ccebe1"
# plan §3.5 confirmation limits (rule 3); the pass flags in verdict.json are re-derived with them (P checks)
CONF_LIMITS = {"rot": ("<=", -0.2), "trans": ("<=", 0.2), "exp": (">=", -0.2)}
TOL = 1e-9
# layout of make_figures (positions are part of what is checked: a value at the wrong x is a wrong figure)
OFF_CELL = {"P00": -0.27, "P01": -0.09, "P10": 0.09, "P11": 0.27}
OFF4 = {"H": -0.24, "L": -0.08, "S": 0.08, "D": 0.24}
OFF_COST = {"H": -0.27, "L": -0.09, "S": 0.09, "D": 0.27}
OFF_EPI = {"input": -0.25, "30 %": 0.0, "final": 0.25}
E1_TOL = 0.02              # negative-control / recompute tolerance (dB, DECISIONS E1-4)
DOF_P11_FLOOR = 10.0       # the DOF P11 bars start here (stated in the caption)
E2_P11_AXIS = 13.0         # fig_e2_lr (a): P11 axis floor (stated in the caption since s09)
CURVE_PSNR_FLOOR = 9.0     # fig_e2_curves: both PSNR columns start here (stated in the caption since s09)
EPI_CLIP = 0.5             # fig_e3_epipolar (d): colour scale clipped here (stated in the caption since s09)
E3_BAND = 0.2              # experiment-3 ATE band (cm)
COST_HIGH = 0.2            # high-cost control: (build + HE) / H - 1 > 0.2
EPI_SEED = 0               # E3-14: grid rule with seed 0
PCT = [round(100 * st / STEPS[-1]) for st in STEPS]      # snapshot steps in % of training
EPI_PCT = round(100 * 9000 / STEPS[-1])                 # the 30 % export
DOF_LIMS = {"p11": (DOF_P11_FLOOR, 26.0), "ate": (0.0, 11.5), "rot": (0.0, 8.5), "mv": (0.0, 11.5)}
# axis limits make_figures sets explicitly: (fig, axes) -> (xlim or None, ylim or None); every other limit is autoscaled and
# must stay within 10 % of the span of the data drawn in that axes (no hidden data, no inflated empty range)
AXLIM = {("fig_e1_cells", 0): (None, (11.5, 25.5)), ("fig_e1_cells", 1): (None, (11.5, 25.5)), ("fig_e1_cells", 2): (None, (0, 9.6)),
         ("fig_e1_cells", 3): (None, (-4, 13.5)), ("fig_e1_cells", 4): ((-0.6, 11.6), (1e-7 / 2, 0.2)),
         ("fig_e2_lr", 0): (None, (E2_P11_AXIS, 25)), ("fig_e2_lr", 1): (None, (0, 7)), ("fig_e2_lr", 2): (None, (0, 7)),
         ("fig_e3_epipolar", 0): ((-0.5, 638.5), (-0.5, 478.5)), ("fig_e3_epipolar", 1): ((-0.5, 638.5), (-0.5, 478.5)),
         ("fig_e3_epipolar", 2): (None, (0.1, 100)), ("fig_e3_epipolar", 3): ((-0.5, 638.5), (-0.5, 478.5)),
         ("fig_e3_epipolar", 4): ((0, 1), (0.0, 0.5)),
         ("fig_selection", 0): ((-0.05, 8.3), (-0.02, 7.02)), ("fig_selection", 1): ((4.0, 6.0), (-0.6, 1.6)),
         ("fig_selection", 2): ((2.0, 3.0), (-0.6, 1.6)), ("fig_selection", 3): ((0, 1), (0, 1)),
         ("fig_confirm", 0): ((-1.5, 3.5), (-0.75, 0.45)), ("fig_confirm", 1): (None, (-0.45, 0.3)), ("fig_confirm", 2): (None, (-0.3, 0.6)),
         ("fig_cost", 3): (None, (-20, 45)), ("fig_cost", 4): (None, (0, 13))}
for _gi in range(2):
    for _ri, _q in enumerate(("p11", "ate", "rot", "mv")):
        AXLIM[("fig_e2_lr", 3 + _gi * 4 + _ri)] = ((-0.5, 4.5), DOF_LIMS[_q])

READ = {}
READ_TEST = {}          # checker-only: test summaries read for the T scan (never used to draw)
R1_LIMITS = {"p11_clean": -0.1, "p11": -0.2, "ate_trans": 0.2, "cov": -1.0}      # plan §5.3 / DECISIONS R4 (frozen)
R2_ATE_MARGIN = 0.2                                                               # rule 2: RotL5 ATE <= H - 0.2 cm
SEED_BASE, GRID = 20261214, 4                                                     # DECISIONS E3-7 (term_rng, 4x4 grid)
DEPTH_VIEW = ROOT / "remote-mirror" / "docs" / "figures" / "renders" / "depth_err_train_%03d_final"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def note(p):
    p = Path(p)
    READ[str(p.resolve().relative_to(ROOT.parent))] = sha(p)


def J(p):
    if "sealed" in str(p) or Path(p).name.startswith("test_"):
        raise RuntimeError("figure inputs must not include a test file: %s" % p)
    note(p)
    return json.loads(Path(p).read_text())


def JT(p):
    """checker-only read of a test summary (T scan)"""
    READ_TEST[str(Path(p).resolve().relative_to(ROOT.parent))] = sha(p)
    return json.loads(Path(p).read_text())


def fx(v, d, sign=False):
    return rc.fx(v, d, sign).replace("-", "−")


def close(a, b, tol=TOL):
    return abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))


# ====================================================================================== truth
class Index:
    """run index built here from outputs/plan.tsv and formal_log.tsv (same rule as the s07 checker, own code)"""

    def __init__(self, C):
        import csv
        note(O / "plan.tsv")
        note(O / "formal_log.tsv")
        plan = list(csv.DictReader(open(O / "plan.tsv"), delimiter="\t"))
        status = {}
        for row in csv.reader(open(O / "formal_log.tsv"), delimiter="\t"):
            if len(row) >= 4:
                status.setdefault(row[2], []).append(row[3])
        self.C = C
        self.scr, self.e1, self.conf, self.ids = {}, {}, {}, {}
        e1m = {"H(r1)": "so3hi_exp_linear", "fixed(WP2)": "fixed", "exp_linear(r1)": "exp_linear", "so3hi(r1)": "so3hi"}
        for r in plan:
            if r["action"] not in ("train", "rescore") or r["exp"] in ("smoke", "lambda", "conf-pair"):
                continue
            rel = (r["run_rel"] or r["out_dir"].rsplit("/eval_v2", 1)[0]).replace("CAND-noE", "XX").replace("CAND", C)
            m = r["method"].replace("CAND", C)
            sc, k = r["scene"], int(r["k"])
            cs = [c for c in CONDS if r["cond_base"] == rc.BASE[c][SCENES.index(sc)]]
            assert len(cs) == 1, r["id"]
            c = cs[0]
            key = {"screen": "scr", "min8": "scr", "dof": "scr", "exp1": "e1", "exp1-negctl": "e1", "conf": "conf"}[r["exp"]]
            d = getattr(self, key)
            kk = (c, m) if key == "scr" else (sc, c, k, e1m[m]) if key == "e1" else (sc, c, k, m)
            assert kk not in d, "duplicate run %s" % (kk,)
            d[kk] = rel
            self.ids[rel] = r["id"]
            assert status.get(r["id"], [None])[-1] == "ok", "run %s: last formal_log status is not ok" % r["id"]
        assert (len(self.scr), len(self.e1), len(self.conf)) == (44, 56, 72), (len(self.scr), len(self.e1), len(self.conf))
        self.depth7 = J(rc.LOGS / "env" / "s07_common_depth.json")

    def dpair7(self, c, a, b):
        d = self.depth7["pairs"]["%s|%s|%s" % (c, a, b)]
        # the pair entry names the two runs: they must be the runs of this index
        assert (d["a"], d["b"]) == (self.scr[(c, a)], self.scr[(c, b)]), "s07_common_depth pair %s|%s|%s names other runs" % (c, a, b)
        return d


class Src:
    """every value is read here from the run files (J refuses test files)"""

    def __init__(self):
        note(O / "candidate.json")
        note(O / "verdict.json")
        self.cand = J(O / "candidate.json")
        self.verdict = J(O / "verdict.json")
        self.C = self.cand["result"]["candidate"]
        self.T = Index(self.C)
        self.used = set()

    def S(self, rel):
        self.used.add(rel)
        return J(O / rel / "eval_v2" / "val_summary.json")

    def R(self, rel):
        self.used.add(rel)
        return J(O / rel / "eval_v2" / "val_record.json")

    def snap(self, rel, st):
        if st == 30000:
            return self.S(rel)
        self.used.add(rel)
        return J(O / rel / "eval_v2_snap" / ("step-%06d" % st) / "val_summary.json")

    def ex(self, rel):
        return self.R(rel)["trajectory_exports"]

    def meta(self, rel):
        self.used.add(rel)
        return J(O / rel / "run_meta.json")

    def cost(self, rel):
        self.used.add(rel)
        return J(O / rel / "cost.json")


def pts(*ys, x=None):
    """points at the exact x position x (one value for all points of the gid)"""
    return {"k": "pts", "ys": [float(y) for y in ys], "x": None if x is None else float(x)}


def bar(top, bottom=0.0, x=None, w=None, fail=None):
    """bar from bottom to top, centred at x with width w"""
    return {"k": "bar", "top": float(top), "bottom": float(bottom), "x": x, "w": w, "fail": fail}


def hline(y):
    return {"k": "hline", "y": float(y)}


def vline(x):
    return {"k": "vline", "x": float(x)}


def segs_y(pairs, x0, x1):
    """horizontal segments at y, from x0 to x1"""
    return {"k": "segs_y", "ys": [[float(a), float(b)] for a, b in pairs], "x0": float(x0), "x1": float(x1)}


def text(s, x=None, y=None, coords="data"):
    """a text with its exact anchor (x, y) in data or axes coordinates"""
    return {"k": "text", "s": s, "x": x, "y": y, "coords": coords}


# ====================================================================================== expected per figure
def exp_e1(S):
    T = S.T
    E, X, info = {}, {}, {}
    agg = {}
    for sc in SCENES:
        for ci, c in enumerate(CONDS):
            hs = [S.S(T.e1[(sc, c, k, "so3hi_exp_linear")]) for k in (0, 1)]
            fx_ = [S.S(T.e1[(sc, c, k, "fixed")]) for k in (0, 1)]
            for p in ("P00", "P01", "P10", "P11"):
                ys = [h[p]["psnr"] for h in hs]
                E["seed|%s|%s|%s" % (sc, c, p)] = pts(*ys, x=ci + OFF_CELL[p])
                E["mean|%s|%s|%s" % (sc, c, p)] = pts(stt.mean(ys), x=ci + OFF_CELL[p])
            E["fixedP00|%s|%s" % (sc, c)] = segs_y([(stt.mean(x["P00"]["psnr"] for x in fx_),) * 2], ci - 0.38, ci - 0.02)
            E["fixedP11|%s|%s" % (sc, c)] = segs_y([(stt.mean(x["P11"]["psnr"] for x in fx_),) * 2], ci + 0.02, ci + 0.38)
            v = {}
            for h, f_ in zip(hs, fx_):
                d = h["psnr_differences"]
                for kk, vv in {"exp": d["P01-P00"], "reg": d["P11-P01"], "g01": h["P01"]["psnr"] - f_["P00"]["psnr"],
                               "g11": h["P11"]["psnr"] - f_["P11"]["psnr"],
                               "e16": d["P11-P01"] - f_["psnr_differences"]["P11-P01"]}.items():
                    v.setdefault(kk, []).append(vv)
            a = {kk: stt.mean(vv) for kk, vv in v.items()}
            agg[(sc, c)] = a
            xc = ci + (SCENES.index(sc) - 0.5) * 0.40
            E["exp|%s|%s" % (sc, c)] = bar(a["exp"], x=xc, w=0.36)
            E["reg|%s|%s" % (sc, c)] = bar(a["exp"] + a["reg"], a["exp"], x=xc, w=0.36)
            for g in ("g01", "g11", "e16"):
                E["%s|%s|%s" % (g, sc, c)] = pts(a[g], x=xc)
    ec = J(O / "e1_checks.json")
    pairs = {"fixed": ["P01-P00", "P10-P00", "P11-P00", "P10-P01", "P11-P01", "P11-P10"], "exp_linear": ["P10-P00", "P11-P01"],
             "so3hi": ["P01-P00", "P11-P10"]}
    ctrl = {}
    i = 0
    for m in ("fixed", "exp_linear", "so3hi"):
        for sc in SCENES:
            for k in (0, 1):
                d = S.S(T.e1[(sc, "clean", k, m)])["psnr_differences"]
                mx = max(abs(d[p]) for p in pairs[m])
                ctrl[(m, sc, k)] = mx
                E["ctrl|%s|%s|k%d" % (m, sc, k)] = pts(mx if mx > 0 else 1e-7, x=i)
                i += 1
    m11 = max(S.R(rel)["checks"]["recompute"]["max_abs_P11_db"] for rel in T.e1.values())
    m00 = max(S.R(rel)["checks"]["recompute"]["max_abs_P00_db"] for rel in T.e1.values())
    E["tol"] = hline(E1_TOL)
    E["recompute_P11"] = hline(m11)
    E["tol_label"] = text("tolerance %s dB" % fx(E1_TOL, 2), 11.4, E1_TOL * 1.4)
    E["recompute_label"] = text("recompute check, %d models: max |P11 − round-1 localw (aligned if none)| = %s dB; P00: %s"
                                % (len(T.e1), "%.1e" % m11, "0" if m00 == 0 else "%.1e" % m00), 11.4, m11 * 1.4)
    E["scene|fr1"] = text("fr1/desk", 0.02, 0.98, "axes")
    E["scene|fr3"] = text("fr3/long_office_household", 0.02, 0.98, "axes")
    E["zero_note"] = text("open triangle at the floor = exactly 0", 0.0, 1e-7 * 1.6)
    E["zero|c"], E["zero|d"] = hline(0.0), hline(0.0)
    for ax in (0, 1, 2, 3):
        X[ax] = [SHORTC[c] for c in CONDS]
    X[4] = ["%s\n%s k%d" % ({"fixed": "fixed", "exp_linear": "exp", "so3hi": "so3hi"}[m], sc, k)
            for m in ("fixed", "exp_linear", "so3hi") for sc in SCENES for k in (0, 1)]
    # e1_checks.json: the negative controls and the recompute it reports agree with the run files
    assert len(T.e1) == 56
    info.update(agg=agg, ctrl=ctrl, m11=m11, m00=m00, ec=ec, n_h=sum(1 for k in T.e1 if k[3] == "so3hi_exp_linear"),
                n_fixed=sum(1 for k in T.e1 if k[3] == "fixed"), n_ctrl=len(ctrl), n_models=len(T.e1))
    return E, X, info


def exp_e2_lr(S):
    T = S.T
    E, X, info = {}, {}, {}
    for ci, c in enumerate(CORE):
        for m in ("H", "L", "S", "D"):
            s = S.S(T.scr[(c, m)])
            E["p11|%s|%s" % (c, m)] = pts(s["P11"]["psnr"], x=ci + OFF4[m])
            E["ate|%s|%s" % (c, m)] = pts(s["trajectory"]["ate_cm"], x=ci + OFF4[m])
            E["rot|%s|%s" % (c, m)] = pts(s["trajectory"]["rot_err_mean_deg"], x=ci + OFF4[m])
    for a in (0, 1, 2):
        X[a] = [SHORTC[c] for c in CORE]
    MS = ["fixed", "H", "S", "DOFrot", "DOFtrans"]
    dof = {}
    lims = {"p11": DOF_P11_FLOOR}
    for c in ("rot", "trans"):
        fr = S.S(T.e1[("fr1", c, 0, "fixed")])
        e0 = S.ex(T.scr[(c, "H")])["0"]
        dof[(c, "input")] = {"ate": e0["ate_cm"], "rot": e0["rot_err_mean_deg"]}
        for xi, m in enumerate(MS):
            if m == "fixed":
                v = {"p11": fr["P11"]["psnr"], "ate": fr["trajectory"]["ate_cm"], "rot": fr["trajectory"]["rot_err_mean_deg"], "mv": None}
            else:
                rel = T.scr[(c, m)]
                s = S.S(rel)
                v = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot": s["trajectory"]["rot_err_mean_deg"],
                     "mv": S.ex(rel)["30000"]["move_cm"]["mean"]}
            dof[(c, m)] = v
            for q in ("p11", "ate", "rot", "mv"):
                lo, hi = DOF_LIMS[q]
                if v[q] is None:
                    E["dof_na|%s|%s|%s" % (q, c, m)] = text("n/a", xi, lo + 0.08 * (hi - lo))
                    continue
                E["dof|%s|%s|%s" % (q, c, m)] = bar(v[q], lims.get(q, 0.0), x=xi, w=0.62)
                E["dof_value|%s|%s|%s" % (q, c, m)] = text(fx(v[q], 2), xi, v[q] + 0.03 * (hi - lo))
        for q in ("ate", "rot"):
            E["dof_input|%s|%s" % (q, c)] = hline(dof[(c, "input")][q])
    # the bottom small multiples: x labels only on the last row
    info["dof"] = dof
    info["titles"] = ["%s (fr1 k0)\ninput: ATE %s cm, rot mean %s° (dotted)" % (rc.LABEL[c], fx(dof[(c, "input")]["ate"], 2),
                                                                             fx(dof[(c, "input")]["rot"], 2)) for c in ("rot", "trans")]
    for a in (3, 4, 5, 6, 7, 8, 9, 10):
        X[a] = MS if a in (6, 10) else [""] * 5
    return E, X, info


def exp_e2_curves(S):
    T = S.T
    E, X, info = {}, {}, {}
    curves = {}
    for c in ("rot", "trans"):
        for m in ("H", "L", "S", "D", "DOFrot", "DOFtrans"):
            rel = T.scr[(c, m)]
            ss = [S.snap(rel, st) for st in STEPS]
            ex = S.ex(rel)
            ys = {"P01": [s["P01"]["psnr"] for s in ss], "P11": [s["P11"]["psnr"] for s in ss],
                  "ate": [ex[str(st)]["ate_cm"] for st in STEPS], "rot": [ex[str(st)]["rot_err_mean_deg"] for st in STEPS],
                  "mv": [ex[str(st)]["move_cm"]["mean"] for st in STEPS]}
            curves[(c, m)] = ys
            for q, y in ys.items():
                E["curve|%s|%s|%s" % (c, m, q)] = {"k": "curve", "ys": [float(v) for v in y], "xs": [0.0, 1.0, 2.0, 3.0, 4.0]}
    for a in range(10):
        X[a] = ["0", "10", "30", "60", "100"] if a >= 5 else []
    info.update(curves=curves, n_runs=len(curves))
    return E, X, info


def exp_e3_pairs(S):
    T = S.T
    E, X, info = {}, {}, {}
    dd = {}
    for ci, c in enumerate(CORE):
        for x in ("H", "L", "S", "D"):
            a, b = S.S(T.scr[(c, x + "E")]), S.S(T.scr[(c, x)])
            dp = T.dpair7(c, x + "E", x)
            dd[(c, x)] = {"p11": a["P11"]["psnr"] - b["P11"]["psnr"], "ate": a["trajectory"]["ate_cm"] - b["trajectory"]["ate_cm"],
                          "rot": a["trajectory"]["rot_err_mean_deg"] - b["trajectory"]["rot_err_mean_deg"],
                          "mae": dp["mae_a"] - dp["mae_b"]}
            for q in ("p11", "ate", "rot", "mae"):
                E["pair|%s|%s|%s" % (q, c, x)] = pts(dd[(c, x)][q], x=ci + OFF4[x])
        for q in ("ate", "p11"):
            E["dd|%s|%s" % (q, c)] = bar(dd[(c, "S")][q] - dd[(c, "H")][q], x=ci, w=0.55)
    for q in ("p11", "ate", "rot", "mae"):
        E["zero|%s" % q] = hline(0.0)
    E["zero_dd|ate"], E["zero_dd|p11"] = hline(0.0), hline(0.0)
    E["band02"] = {"k": "hband", "lo": -0.2, "hi": 0.2}
    E["band_label"] = text("±%s cm" % fx(E3_BAND, 1), 4.45, E3_BAND + 0.01)
    sim = {x: S.S(T.scr[("scale", x)])["trajectory"]["sim3_scale"] for x in ("H", "HE")}
    info.update(dd=dd, sim=sim)
    info["scale_note"] = ("Scale negative control (unit test test_scale_negative_control, bundle tests 67/67): centres scaled "
                          "about frame 0 by 0.98 / 1.00 / 1.02 give identical residuals within 1e-9 px, so the term cannot see "
                          "scale. Sim(3) scale factor on Scale L4: H %s, HE %s." % (fx(sim["H"], 4), fx(sim["HE"], 4)))
    for a in range(6):
        X[a] = [SHORTC[c] for c in CORE]
    return E, X, info


def clip_line(l, w, h):
    """intersections of a x + b y + c = 0 with the borders of the drawn image [-0.5, w - 0.5] x [-0.5, h - 0.5] (pixel
    centres at integers), ordered by x then y"""
    a, b, c = (float(v) for v in l)
    x0, x1, y0, y1 = -0.5, w - 0.5, -0.5, h - 0.5
    cand = []
    if b != 0:
        cand += [(x0, -(a * x0 + c) / b), (x1, -(a * x1 + c) / b)]
    if a != 0:
        cand += [(-(b * y0 + c) / a, y0), (-(b * y1 + c) / a, y1)]
    ok = sorted({(round(x, 9), round(y, 9)) for x, y in cand if x0 - 1e-9 <= x <= x1 + 1e-9 and y0 - 1e-9 <= y <= y1 + 1e-9})
    return [ok[0], ok[-1]] if len(ok) >= 2 else None


def grid_pick(xy, w, h, n, seed):
    """the term's grid rule (E3-7), written here from the rule text: 4x4 cells (row-major); in rounds, the cells that still
    hold unchosen points are visited in a random order (generator PCG64(SeedSequence([20261214, seed]))) and one random
    unchosen point is taken from each, until n are chosen"""
    rng = np.random.Generator(np.random.PCG64(np.random.SeedSequence([SEED_BASE, int(seed)])))
    cx = np.clip(np.floor(xy[:, 0] * GRID / float(w)).astype(int), 0, GRID - 1)
    cy = np.clip(np.floor(xy[:, 1] * GRID / float(h)).astype(int), 0, GRID - 1)
    cid = cy * GRID + cx
    left = {int(c): [int(t) for t in np.flatnonzero(cid == c)] for c in np.unique(cid)}
    out = []
    while len(out) < n:
        cells = [c for c in sorted(left) if left[c]]
        for k in rng.permutation(len(cells)):
            g = left[cells[int(k)]]
            out.append(g.pop(int(rng.integers(len(g)))))
            if len(out) == n:
                break
    return out


def exp_epipolar(S):
    T = S.T
    E, X, info = {}, {}, {}
    ec = J(EPI_CHECK)
    rel = T.scr[("rot", "HE")]
    S.used.add(rel)
    idx = J(O / "match_cache" / "index.json")
    key = idx["conditions"]["fr1_pose_rot_7p34deg_k0"]["key"]
    assert ec["cache_key"] == key, "s08_epi_check cache key != index.json"
    npz = O / "match_cache" / key / "matches.npz"
    note(npz)
    assert sha(npz) == ec["matches_npz_sha256"], "matches.npz (mirror) != the file used on tool"
    a = np.load(npz)
    # the pair rule (E3-14) re-derived: gap 3, i closest to n_train/2, ties -> smaller i
    pr = a["pairs"]
    n = len(a["names"])
    g3 = [r for r in range(len(pr)) if int(pr[r, 2]) == 3]
    best = min(abs(int(pr[r, 0]) - n / 2.0) for r in g3)
    tied = [r for r in g3 if abs(int(pr[r, 0]) - n / 2.0) == best]
    row = min(tied, key=lambda r: int(pr[r, 0]))
    assert (row, int(pr[row, 0]), int(pr[row, 1]), n) == (ec["pair_row"], ec["i"], ec["j"], ec["n_train"]), "pair rule"
    assert tied == ec["tied_rows"]
    s_, e_ = int(a["inl_offsets"][row]), int(a["inl_offsets"][row + 1])
    assert e_ - s_ == ec["n_inliers"]
    assert list(ec["wh"]) == [int(a["wh"][0]), int(a["wh"][1])]
    pick = grid_pick(np.asarray(a["inl_a"][s_:e_], np.float64), int(a["wh"][0]), int(a["wh"][1]), 8, 0)
    assert pick == ec["pick"], "grid rule re-derived here %s != s08_epi_check pick %s" % (pick, ec["pick"])
    xi = np.asarray(a["inl_a"][s_:e_], np.float64)[ec["pick"]]
    xj = np.asarray(a["inl_b"][s_:e_], np.float64)[ec["pick"]]
    assert np.abs(xi - np.asarray(ec["xi"])).max() == 0 and np.abs(xj - np.asarray(ec["xj"])).max() == 0, "picked points"
    w, h = ec["wh"]
    i, j = ec["i"], ec["j"]
    for st_lab, st in ec["sets"].items():
        p = O / rel / "v2rec" / "cameras" / ("step-%06d.npz" % st["step"])
        note(p)
        assert sha(p) == st["export_sha256"], "camera export (mirror) != the file used on tool: %s" % st_lab
    import matplotlib.image as mpimg
    for fr in (i, j):
        p = MIRROR_FIG / "inputs" / ("epi_frame_%03d.png" % fr)
        note(p)
        assert sha(p) == ec["images"][str(fr)]["sha256"] == str(a["png_sha256"][fr]), "frame copy %d" % fr
        im = mpimg.imread(str(p))
        E["image|%d" % fr] = {"k": "image", "shape": list(im.shape), "masked": 0, "clim": None,
                              "extent": [-0.5, im.shape[1] - 0.5, im.shape[0] - 0.5, -0.5],
                              "sha": hashlib.sha256(np.ascontiguousarray(im).tobytes()).hexdigest()}
    E["pts|%d" % i] = {"k": "xy", "xy": xi.tolist()}
    E["pts|%d" % j] = {"k": "xy", "xy": xj.tolist()}
    for k_ in range(8):
        E["ptlabel|%d|%d" % (i, k_ + 1)] = text(str(k_ + 1), xi[k_][0] + 7, xi[k_][1] - 7)
        E["ptlabel|%d|%d" % (j, k_ + 1)] = text(str(k_ + 1), xj[k_][0] + 7, xj[k_][1] - 7)
    mr = {}
    k = 0
    for lab, st in ec["sets"].items():
        assert all(st["valid"])
        for fr, key_ in ((i, "lines_in_i"), (j, "lines_in_j")):
            E["lines|%d|%s" % (fr, lab)] = {"k": "segs", "segs": [clip_line(l, w, h) for l in st[key_]], "tol": 1e-6}
        for q, r in enumerate(st["r_px"]):
            E["r|%s#%d" % (lab, q)] = dict(bar(r, x=q + 1 + OFF_EPI[lab], w=0.24), tol=1e-6)
        mr[lab] = float(np.mean(st["r_px"]))
        k += 1
    # (d) depth error of training view i at the final camera (s08_depth_view.py on tool, bundle functions only)
    base = Path(str(DEPTH_VIEW) % i)
    dj = J(base.with_suffix(".json"))
    note(base.with_suffix(".npz"))
    assert dj["npz_sha256"] == sha(base.with_suffix(".npz")) and dj["frame_i"] == i and dj["name"] == ec["images"][str(i)]["name"]
    assert dj["run"].endswith(rel) and dj["step"] == 29999 and dj["camera"].startswith("wp2.evaluate.refined_scene_poses")
    assert dj["max_abs_vs_step30000_export"] <= 1e-5 and dj["max_abs_dataparser_vs_input_export"] <= 1e-6 and dj["acc_min"] == 0.5
    dz = np.load(base.with_suffix(".npz"))
    err, sup = dz["err_m"].astype(np.float64), dz["support"]
    # the error is recomputed here from the saved render and GT depth with the scorer's support rule
    dep, gt, acc = dz["depth_m"].astype(np.float64), dz["gt_m"].astype(np.float64), dz["acc"].astype(np.float64)
    sup2 = np.isfinite(gt) & (gt > 0) & np.isfinite(dep) & (acc >= 0.5)
    assert np.array_equal(sup, sup2) and np.array_equal(np.isfinite(err), sup)
    assert np.abs(err[sup].astype(np.float64) - np.abs(dep[sup] - gt[sup])).max() <= 1e-6
    med, frac = float(np.median(err[sup].astype(np.float64))), float(sup.mean())
    assert close(med, dj["abs_err_m"]["median"], 1e-6) and close(frac, dj["support_fraction"])
    ma = np.ma.masked_invalid(err)
    E["depth_err|%d" % i] = {"k": "image", "shape": list(err.shape), "masked": int((~sup).sum()), "clim": [0.0, 0.5],
                             "extent": [-0.5, err.shape[1] - 0.5, err.shape[0] - 0.5, -0.5],
                             "sha": hashlib.sha256(np.ascontiguousarray(np.ma.getdata(ma)).tobytes()).hexdigest()}
    info.update(ec=ec, mr=mr, i=i, j=j, n_inl=e_ - s_, n_pick=len(ec["pick"]), tied=[int(pr[r, 0]) for r in tied],
                tied_j=[int(pr[r, 1]) for r in tied], rel=rel, id=T.ids[rel], depth_med=med, depth_frac=frac,
                depth_cam_ok=dj["max_abs_vs_step30000_export"] <= 1e-5)
    X[2] = ([str(v) for v in range(1, 9)], list(range(1, 9)))
    for a in (0, 1, 3):
        X[a] = []
    info["Y"] = {0: [], 1: [], 3: []}
    info["texts"] = {"HE, fr1 Rotation L5 k0 (%s); pair (%d, %d), gap %d, %d inliers; %d points by the grid rule (term_rng(%d))"
                     % (T.ids[rel], i, j, j - i, e_ - s_, len(ec["pick"]), EPI_SEED),
                     "training frame %d (i): lines F^T x_j" % i, "training frame %d (j = i + 3): lines F x_i" % j,
                     "frame %d, final camera: |rendered − GT depth|\nmedian %s m on %s %% of pixels (grey: no support)"
                     % (i, fx(med, 3), fx(100 * frac, 1))}
    return E, X, info


def exp_selection(S):
    T = S.T
    E, X, info = {}, {}, {}
    cand = S.cand["result"]
    ms = rc.SCR[1:]
    v = {m: {c: S.S(T.scr[(c, m)]) for c in CORE} for m in rc.SCR}
    H = v["H"]
    xs = {"p11": [0, 1, 2, 3, 4], "ate_trans": 5.25, "cov": 6.25}
    sel = {}
    # rule 1 with the frozen limits held here (R1_LIMITS); every field of candidate.json must agree with this recompute
    assert sorted(cand["rule1"]) == sorted(ms) and cand["candidates"] == ms
    cand_err = []

    def agree(what, ok_, got):
        if not ok_:
            cand_err.append("%s: candidate.json %r" % (what, got))

    for yi, m in enumerate(ms):
        r1 = cand["rule1"][m]
        for ci, c in enumerate(CORE):
            d = v[m][c]["P11"]["psnr"] - H[c]["P11"]["psnr"]
            lim = R1_LIMITS["p11_clean"] if c == "clean" else R1_LIMITS["p11"]
            ok = d >= lim
            agree("%s p11_%s" % (m, c), r1["p11_" + c] == {"diff_db": r1["p11_" + c]["diff_db"], "limit": lim, "ok": ok}
                  and close(d, r1["p11_" + c]["diff_db"]), r1["p11_" + c])
            sel[(m, "p11", c)] = (d, ok)
            E["p11|%s|%s" % (m, c)] = {"k": "cell", "x": ci + 0.04, "y": yi + 0.06, "w": 0.92, "h": 0.88, "fail": not ok}
            E["p11|%s|%s|value" % (m, c)] = text(fx(d, 3, True), ci + 0.5, yi + 0.5)
            dcv = 100 * (v[m][c]["coverage_P00"] - H[c]["coverage_P00"])
            agree("%s cov_%s" % (m, c), r1["cov_" + c] == {"diff_pp": r1["cov_" + c]["diff_pp"], "limit": R1_LIMITS["cov"],
                                                          "ok": dcv >= R1_LIMITS["cov"]} and close(dcv, r1["cov_" + c]["diff_pp"]),
                  r1["cov_" + c])
        d = v[m]["trans"]["trajectory"]["ate_cm"] - H["trans"]["trajectory"]["ate_cm"]
        ok = d <= R1_LIMITS["ate_trans"]
        agree("%s ate_trans" % m, r1["ate_trans"] == {"diff_cm": r1["ate_trans"]["diff_cm"], "limit": R1_LIMITS["ate_trans"], "ok": ok}
              and close(d, r1["ate_trans"]["diff_cm"]), r1["ate_trans"])
        sel[(m, "ate_trans")] = (d, ok)
        E["ate_trans|%s" % m] = {"k": "cell", "x": 5.29, "y": yi + 0.06, "w": 0.92, "h": 0.88, "fail": not ok}
        E["ate_trans|%s|value" % m] = text(fx(d, 3, True), 5.75, yi + 0.5)
        dc = min(100 * (v[m][c]["coverage_P00"] - H[c]["coverage_P00"]) for c in CORE)
        ok = dc >= R1_LIMITS["cov"]
        sel[(m, "cov")] = (dc, ok)
        E["cov|%s" % m] = {"k": "cell", "x": 6.29, "y": yi + 0.06, "w": 0.92, "h": 0.88, "fail": not ok}
        E["cov|%s|value" % m] = text(fx(dc, 2, True), 6.75, yi + 0.5)
        allok = all(o for kk, (dv, o) in sel.items() if kk[0] == m)
        agree("%s pass" % m, r1["pass"] is allok and len(r1) == 2 * len(CORE) + 2, r1.get("pass"))
        E["rule1|%s" % m] = text("pass" if allok else "fail", 7.55, yi + 0.5)
    passing = [m for m in ms if all(o for kk, (dv, o) in sel.items() if kk[0] == m)]
    agree("rule-2 set", sorted(cand["rule2"]) == passing, sorted(cand["rule2"]))
    m = passing[0]
    aH, aC = H["rot"]["trajectory"]["ate_cm"], v[m]["rot"]["trajectory"]["ate_cm"]
    rH, rC = H["rot"]["trajectory"]["rot_err_mean_deg"], v[m]["rot"]["trajectory"]["rot_err_mean_deg"]
    r2 = cand["rule2"][m]
    r2ok = aC <= aH - R2_ATE_MARGIN and rC <= rH
    agree("rule 2 %s" % m, close(r2["ate_rot"], aC) and close(r2["ate_rot_H"], aH) and close(r2["rot_mean_rot"], rC)
          and close(r2["rot_mean_rot_H"], rH) and r2["ate_rot_ok"] is (aC <= aH - R2_ATE_MARGIN) and r2["rot_ok"] is (rC <= rH)
          and r2["pass"] is r2ok, r2)
    agree("candidate", r2ok and len(passing) == 1 and cand["set_T"] == [m] and cand["candidate"] == m == S.C
          and cand["decision"] == "candidate", cand["candidate"])
    info["cand_err"] = cand_err
    info["Y"] = {0: (list(ms), [yi + 0.5 for yi in range(len(ms))]), 1: (["H", m], [0, 1]), 2: (["H", m], [0, 1])}
    E["rule2_ate|H"], E["rule2_ate|%s" % m] = {"k": "x", "x": aH, "y": 0}, {"k": "x", "x": aC, "y": 1}
    E["rule2_rot|H"], E["rule2_rot|%s" % m] = {"k": "x", "x": rH, "y": 0}, {"k": "x", "x": rC, "y": 1}
    E["thr_rule2_ate"], E["thr_rule2_rot"] = vline(aH - R2_ATE_MARGIN), vline(rH)
    for t, vv in (("b", (aH, aC)), ("c", (rH, rC))):
        for yy, x in enumerate(vv):
            E["rule2_value|%s|%d" % (t, yy)] = text(fx(x, 3), x, yy - 0.22)
    E["cand_note"] = text("Rule 2 is applied only to the\nmethods passing rule 1: %s.\ncandidate = %s\n(outputs/candidate.json)."
                          % (", ".join(passing), m), 0.0, 0.95, "axes")
    heads = ["%s\nΔP11 (dB)\n≥ %s" % (SHORTC[c], fx(R1_LIMITS["p11_clean" if c == "clean" else "p11"], 1)) for c in CORE] + \
            ["Trans L5\nΔATE (cm)\n≤ %s" % fx(R1_LIMITS["ate_trans"], 1, True), "min Δcov.\n(pp)\n≥ %s" % fx(R1_LIMITS["cov"], 0)]
    for x, hh in zip([0, 1, 2, 3, 4, 5.25, 6.25], heads):
        E["head|%g" % x] = text(hh, x + 0.5, -0.12)
    E["head|rule1"] = text("rule 1", 7.55, -0.12)
    info.update(sel=sel, passing=passing, rule2=(aH, aC, rH, rC))
    return E, X, info


def exp_confirm(S):
    T = S.T
    E, X, info = {}, {}, {}
    V = S.verdict["result"]
    pairs = [(sc, k) for sc in SCENES for k in (1, 2)]
    r0b = J(O / "checks" / "R0b_T019.json")["diff"]["ATE_cm"]
    scr = S.S(T.scr[("rot", S.C)])["trajectory"]["ate_cm"] - S.S(T.scr[("rot", "H")])["trajectory"]["ate_cm"]
    E["r0b_band"] = {"k": "hband", "lo": -r0b, "hi": r0b}
    E["r0b_label"] = text("R0b: same-cell H rerun\n|Δ| = %s cm" % fx(r0b, 3), 3.45, r0b)
    E["screening_k0"] = pts(scr, x=-0.9)
    E["screening_label"] = text("screening\nfr1 k0\n%s" % fx(scr, 3), -0.9, scr + 0.06)
    vals = {}
    for c, q in (("rot", "ate"), ("trans", "ate"), ("exp", "p11")):
        op, lim = CONF_LIMITS[c]
        for xi, (sc, k) in enumerate(pairs):
            g = lambda m: S.S(T.conf[(sc, c, k, m)])
            x = (g(S.C)["trajectory"]["ate_cm"] - g("H")["trajectory"]["ate_cm"]) if q == "ate" else \
                (g(S.C)["P11"]["psnr"] - g("H")["P11"]["psnr"])
            ok = x <= lim if op == "<=" else x >= lim
            vk = {"rot": "ate_rot", "trans": "ate_trans", "exp": "p11_exposure"}[c]
            pv = V["pairs"]["%s_k%d" % (sc, k)]
            assert ok == pv[vk + "_ok"] and close(x, pv[vk + ("_diff_db" if c == "exp" else "_diff_cm")])
            vals[(sc, k, c)] = (x, ok)
            E["conf|%s|%s_k%d" % (c, sc, k)] = bar(x, x=xi, w=0.6, fail=not ok)
            E["conf_value|%s|%s_k%d" % (c, sc, k)] = text(fx(x, 3, True), xi, x + (0.02 if x >= 0 else -0.02))
        E["thr|%s" % c] = hline(lim)
        E["zero|%s" % c] = hline(0.0)
        E["rule_label|%s" % c] = text("rule: %s %s %s" % ("≤" if op == "<=" else "≥", fx(lim, 1, c == "trans"),
                                                           "dB" if c == "exp" else "cm"), 0.98, 0.02 if lim < 0 else 0.98, "axes")
    pp = {}
    for sc, k in pairs:
        okp = all(vals[(sc, k, c)][1] for c in ("rot", "trans", "exp"))
        assert okp == V["pairs"]["%s_k%d" % (sc, k)]["pass"]
        pp["%s_k%d" % (sc, k)] = okp
    fails = sorted(p for p, o in pp.items() if not o)
    assert fails == sorted(V["failing_pairs"]) and V["confirmed"] == (not fails)
    info.update(vals=vals, pp=pp, fails=fails, r0b=r0b, scr=scr, confirmed=V["confirmed"])
    info["verdict_note"] = ("pair verdict: " + ", ".join("%s %s" % (p.replace("_", " "), "pass" if o else "fail") for p, o in pp.items())
                            + "  →  %s (outputs/verdict.json)" % ("confirmed" if V["confirmed"] else "not confirmed"))
    for a in range(3):
        X[a] = ["%s k%d" % p for p in pairs]
    return E, X, info


def exp_cost(S):
    T = S.T
    E, X, info = {}, {}, {}
    ms = rc.SCR + rc.DOF
    st = {}
    for xi, m in enumerate(ms):
        rels = [T.scr[(c, m)] for c in CORE if (c, m) in T.scr]
        tw = [S.meta(r)["train_wall_s"] for r in rels]
        vr = [S.cost(r)["peak_gpu_mem_reserved_mb"] for r in rels]
        ng = [S.cost(r)["n_gaussians"] for r in rels]
        st[m] = {"n": len(rels), "tw": tw, "vr": vr, "ng": ng}
        E["tw|%s" % m] = bar(stt.mean(tw) / 60, x=xi, w=0.65)
        E["tw_range|%s" % m] = {"k": "vseg", "x": xi, "lo": min(tw) / 60, "hi": max(tw) / 60}
        E["vr|%s" % m] = bar(max(vr), x=xi, w=0.65)
        E["ng|%s" % m] = bar(stt.mean(ng) * 1e-3, x=xi, w=0.65)
        E["ng_range|%s" % m] = {"k": "vseg", "x": xi, "lo": min(ng) * 1e-3, "hi": max(ng) * 1e-3}
    for a in range(3):
        X[a] = ["%s (%d)" % (m, st[m]["n"]) for m in ms]
    allr = []
    ratio = {}
    for xx in ("H", "L", "S", "D"):
        for ci, c in enumerate(CORE):
            a, b = S.meta(T.scr[(c, xx + "E")])["train_wall_s"], S.meta(T.scr[(c, xx)])["train_wall_s"]
            r = 100 * (a / b - 1)
            ratio[(xx, c)] = r
            allr.append(r)
            E["epair|%s|%s" % (xx, c)] = bar(r, x=ci + OFF_COST[xx], w=0.17)
    med = stt.median(allr)
    E["median"] = hline(med)
    E["zero_epair"] = hline(0.0)
    E["median_label"] = text("median %s %%" % fx(med, 1, True), 4.55, med + 1)
    X[3] = [SHORTC[c] for c in CORE]
    V = S.verdict["result"]["cost"]
    idx = J(O / "match_cache" / "index.json")
    cc = {}
    nconf = {}
    for si, sc in enumerate(SCENES):
        build = idx["conditions"]["%s_k1" % rc.BASE["rot"][si]]["first_build_time_s"]
        he_l = [S.meta(T.conf[(sc, c, k, S.C)])["train_wall_s"] for c in CONDS for k in (1, 2)]
        h_l = [S.meta(T.conf[(sc, c, k, "H")])["train_wall_s"] for c in CONDS for k in (1, 2)]
        he, h = stt.mean(he_l), stt.mean(h_l)
        nconf[sc] = (len(he_l), len(h_l))
        r = (build + he) / h - 1
        assert close(r, V[sc]["relative_extra"]) and close(build, V[sc]["cache_first_build_s"]) and V[sc]["high"] == (r > 0.2)
        cc[sc] = r
        x0 = si * 2.6
        E["conf_H|%s" % sc] = bar(h / 60, x=x0, w=0.8)
        E["conf_HE|%s" % sc] = bar(he / 60, x=x0 + 0.9, w=0.8)
        E["conf_cache|%s" % sc] = bar((he + build) / 60, he / 60, x=x0 + 0.9, w=0.8)
        E["conf_limit|%s" % sc] = segs_y([(1.2 * h / 60,) * 2], x0 - 0.45, x0 + 1.35)
        E["conf_ratio|%s" % sc] = text(fx(100 * r, 1, True) + " %", x0 + 0.9, (he + build) / 60 + 0.25)
    E["conf_limit_label"] = text("dashed: H × %s (high-cost limit)" % fx(1 + COST_HIGH, 1), 0.0, 12.6)
    X[4] = (["fr1 H", "fr1 HE", "fr3 H", "fr3 HE"], [0, 0.9, 2.6, 3.5])
    info.update(st=st, med=med, cc=cc, ratio=ratio, nconf=nconf, high=S.verdict["result"]["high_cost_control"])
    return E, X, info


EXPECT = {"fig_e1_cells": exp_e1, "fig_e2_lr": exp_e2_lr, "fig_e2_curves": exp_e2_curves, "fig_e3_pairs": exp_e3_pairs,
          "fig_e3_epipolar": exp_epipolar, "fig_selection": exp_selection, "fig_confirm": exp_confirm, "fig_cost": exp_cost}

# gids that are drawn but carry no data (checked only for N: their texts have no digit, or are fixed texts below)
# structure: the only gids that carry no data are the exact structural records below; everything else must be expected
STRUCTURAL = re.compile(r"(axes|xticks|yticks|legend)\|\d+|alltext")
N_AXES = {"fig_e1_cells": 5, "fig_e2_lr": 11, "fig_e2_curves": 10, "fig_e3_pairs": 6, "fig_e3_epipolar": 5, "fig_selection": 4,
          "fig_confirm": 3, "fig_cost": 5}
LOG_Y = {"fig_e1_cells": {4}, "fig_e3_epipolar": {2}}
LEGENDS = {
    "fig_e1_cells": [["H P00", "H P01", "H P10", "H P11", "fixed P00 = P01", "fixed P10 = P11", "k0, k1"],
                     ["exposure P01 − P00", "registration P11 − P01", "fr1 plain", "fr3 hatched"],
                     ["H P01 − fixed P00", "H P11 − fixed P11", "(P11 − P01)_H − (P11 − P01)_fixed", "open: fr3"]],
    "fig_e2_lr": [["H", "L", "S", "D"]], "fig_e2_curves": [["H", "L", "S", "D", "DOFrot", "DOFtrans"]],
    "fig_e3_pairs": [["H", "L", "S", "D"]], "fig_selection": [["item passes (a)", "item fails (a)", "H", "HE"]],
    "fig_confirm": [["rule met", "rule not met", "± R0b rerun difference"]], "fig_cost": [["HE / H", "LE / L", "SE / S", "DE / D"]]}


def ax_of(f, g):
    """the axes (creation order in make_figures) an element must be drawn in"""
    p = g.split("|")
    if f == "fig_e1_cells":
        if p[0] in ("seed", "mean", "fixedP00", "fixedP11", "scene"):
            return SCENES.index(p[1])
        return {"exp": 2, "reg": 2, "g01": 3, "g11": 3, "e16": 3}.get(p[0]) if g not in ("zero|c", "zero|d") else 2 + (p[1] == "d")
    if f == "fig_e2_lr":
        if p[0] in ("p11", "ate", "rot"):
            return ("p11", "ate", "rot").index(p[0])
        q, c = (p[1], p[2])
        return 3 + ("rot", "trans").index(c) * 4 + ("p11", "ate", "rot", "mv").index(q)
    if f == "fig_e2_curves":
        return ("rot", "trans").index(p[1]) * 5 + ("P01", "P11", "ate", "rot", "mv").index(p[3])
    if f == "fig_e3_pairs":
        if p[0] in ("pair", "zero"):
            return ("p11", "ate", "rot", "mae").index(p[1])
        if p[0] in ("band02", "band_label"):
            return 1
        return 4 + (p[1] == "p11")
    if f == "fig_selection":
        if p[0] in ("p11", "ate_trans", "cov", "rule1", "head"):
            return 0
        if p[0] in ("rule2_ate", "thr_rule2_ate") or g.startswith("rule2_value|b"):
            return 1
        if p[0] in ("rule2_rot", "thr_rule2_rot") or g.startswith("rule2_value|c"):
            return 2
        return 3
    if f == "fig_confirm":
        if p[0] in ("conf", "conf_value", "thr", "zero", "rule_label"):
            return ("rot", "trans", "exp").index(p[1])
        return 0
    if f == "fig_cost":
        if p[0] in ("tw", "tw_range", "vr", "ng", "ng_range"):
            return {"tw": 0, "tw_range": 0, "vr": 1, "ng": 2, "ng_range": 2}[p[0]]
        if p[0] in ("epair", "median", "median_label", "zero_epair"):
            return 3
        return 4
    raise KeyError(f)


TAGS = {"fig_e1_cells": "abcde", "fig_e2_lr": {"a": 0, "b": 1, "c": 2, "d": 3, "e": 7}, "fig_e2_curves": "",
        "fig_e3_pairs": "abcdef", "fig_e3_epipolar": "abcd", "fig_selection": "abc", "fig_confirm": "abc", "fig_cost": "abcde"}
INV_Y = {("fig_e3_epipolar", 0), ("fig_e3_epipolar", 1), ("fig_e3_epipolar", 3), ("fig_selection", 0), ("fig_selection", 1),
         ("fig_selection", 2)}


def tags(f):
    t = TAGS[f]
    return t if isinstance(t, dict) else {c: k for k, c in enumerate(t)}


def axes_meta(f, I):
    """(xlabel, ylabel, title) of every axes, in creation order"""
    if f == "fig_e1_cells":
        return [("", "val PSNR (dB), run mean", "")] * 2 + [("", "H: P11 − P00 split (dB)", ""), ("", "H − fixed (dB)", ""),
                                                         ("", "max |Δ| (dB), log", "")]
    if f == "fig_e2_lr":
        rows = [("", "P11 (dB),\naxis from %s" % fx(DOF_P11_FLOOR, 0), ""), ("", "ATE (cm)", ""), ("", "rot mean (°)", ""),
                ("", "centre move (cm)", "")]
        out = [("", "P11 PSNR (dB)", ""), ("", "ATE (cm)", ""), ("", "rot mean (°)", "")]
        for t in I["titles"]:
            out += [rows[0][:2] + (t,)] + rows[1:]
        return out
    if f == "fig_e2_curves":
        tops = ["P01 PSNR (dB)", "P11 PSNR (dB)", "ATE (cm)", "rot mean (°)", "centre movement (cm)"]
        return [("", rc.LABEL["rot"] if k == 0 else "", tops[k]) for k in range(5)] + \
               [("% of training", rc.LABEL["trans"] if k == 0 else "", "") for k in range(5)]
    if f == "fig_e3_pairs":
        return [("", y, "") for y in ("ΔP11 PSNR (dB)", "ΔATE (cm)", "Δrot mean (°)", "ΔMAE common (m)",
                                      "(SE − S) − (HE − H): ΔΔATE (cm)", "(SE − S) − (HE − H): ΔΔP11 (dB)")]
    if f == "fig_e3_epipolar":
        return [("training frame %d (i): lines F^T x_j" % I["i"], "", ""), ("training frame %d (j = i + 3): lines F x_i" % I["j"], "", ""),
                ("point (numbers as in a, b)", "symmetric residual r (px), log", ""),
                ("frame %d, final camera: |rendered − GT depth|\nmedian %s m on %s %% of pixels (grey: no support)"
                 % (I["i"], fx(I["depth_med"], 3), fx(100 * I["depth_frac"], 1)), "", ""),
                ("", "|depth error| (m), clipped at 0.5", "")]
    if f == "fig_selection":
        return [("", "", ""), ("ATE Rotation L5 (cm); limit H − %s" % fx(R2_ATE_MARGIN, 1), "", ""),
                ("rot mean Rotation L5 (°); limit H", "", ""), ("", "", "")]
    if f == "fig_confirm":
        return [("", "HE − H: ΔATE Rotation L5 (cm)", ""), ("", "HE − H: ΔATE Translation L5 (cm)", ""),
                ("", "HE − H: ΔP11 Exposure L5 (dB)", "")]
    if f == "fig_cost":
        n = list({I["nconf"][sc][0] for sc in SCENES})[0]
        return [("", "training time (min), mean (min–max)", ""), ("", "peak VRAM reserved (MB)", ""),
                ("", "Gaussians (k), mean (min–max)", ""), ("", "X+E vs X training time (%)", ""),
                ("", "mean training time (min)\n%d runs each; HE + first cache build" % n, "")]
    raise KeyError(f)


def ax_of_all(f, g, info):
    if g.startswith("tag|"):
        return tags(f)[g.split("|")[1]]
    if g in ("scale_note", "verdict_note"):
        return None
    if f == "fig_e1_cells" and g.split("|")[0] in ("ctrl", "tol", "recompute_P11", "tol_label", "recompute_label", "zero_note"):
        return 4
    if f == "fig_e3_epipolar":
        p = g.split("|")
        if p[0] in ("image", "pts", "ptlabel", "lines"):
            return 0 if int(p[1]) == info["i"] else 1
        return 2 if p[0] == "r" else 3
    return ax_of(f, g)


def coords(el, spec):
    """(xs, ys) of a data element in data coordinates (axhline/axvline/axhspan run over the axes in the other direction)"""
    k = spec["k"]
    if k == "hline":
        return [], el.get("y", [])
    if k == "vline":
        return el.get("x", []), []
    if k == "hband":
        return [], [el["y"], el["y"] + el["h"]]
    t = el["type"]
    if t == "points":
        return [q[0] for q in el["xy"]], [q[1] for q in el["xy"]]
    if t == "rect":
        return [el["x"], el["x"] + el["w"]], [el["y"], el["y"] + el["h"]]
    if t == "line":
        return el["x"], el["y"]
    if t == "segments":
        return [q[0] for sg in el["segs"] for q in sg], [q[1] for sg in el["segs"] for q in sg]
    if t == "image":
        return el["extent"][:2], el["extent"][2:]
    return [], []


def tick_value(lab):
    """the number a tick label shows ('−1.5', '$\\mathdefault{10^{-1}}$'); None if it is not a number"""
    m = re.fullmatch(r"\$\\mathdefault\{10\^\{([−\-]?\d+)\}\}\$", lab)
    if m:
        return 10.0 ** int(m.group(1).replace("−", "-"))
    try:
        return float(lab.replace("−", "-"))
    except ValueError:
        return None


def check_structure(f, els, E, X, Y, I, errs):
    """M: axes count and scales, exact structural gids, axes membership, inside the limits, legends, ticks"""
    n = sum(1 for g in els if re.fullmatch(r"axes\|\d+", g))
    if n != N_AXES[f]:
        errs.append("M %s axes: %d axes, expected %d" % (f, n, N_AXES[f]))
    meta = axes_meta(f, I)
    for a in range(N_AXES[f]):
        ax = els.get("axes|%d" % a)
        if ax is None:
            errs.append("M %s axes|%d: axes record missing" % (f, a))
            continue
        want = "log" if a in LOG_Y.get(f, set()) else "linear"
        if ax["yscale"] != want or ax["xscale"] != "linear":
            errs.append("M %s axes|%d: scales %s/%s, expected linear/%s" % (f, a, ax["xscale"], ax["yscale"], want))
        inv = (f, a) in INV_Y
        if (ax["ylim"][0] > ax["ylim"][1]) != inv or ax["xlim"][0] > ax["xlim"][1]:
            errs.append("M %s axes|%d: direction xlim %r ylim %r (y %s expected)" % (f, a, ax["xlim"], ax["ylim"],
                                                                                 "inverted" if inv else "increasing"))
        if f == "fig_e2_curves" and a in (0, 1, 5, 6) and min(ax["ylim"]) != CURVE_PSNR_FLOOR:
            errs.append("M %s axes|%d: PSNR axis floor %r != %s (caption)" % (f, a, min(ax["ylim"]), CURVE_PSNR_FLOOR))
        if a < len(meta) and (ax["xlabel"], ax["ylabel"], ax["title"]) != meta[a]:
            errs.append("M %s axes|%d: labels/title %r != %r" % (f, a, (ax["xlabel"], ax["ylabel"], ax["title"]), meta[a]))
    # exact structural set: one axes, xticks and yticks record per axes (n of them), legends as expected
    want_struct = {"%s|%d" % (k, a) for k in ("axes", "xticks", "yticks") for a in range(N_AXES[f])} | {"alltext"} | \
        {"legend|%d" % a for a in range(len(LEGENDS.get(f, [[]])) if f != "fig_e3_epipolar" else 1)}
    have = {g for g in els if STRUCTURAL.fullmatch(g)}
    if have != want_struct:
        errs.append("M %s structure: records %s missing, %s unexpected" % (f, sorted(want_struct - have), sorted(have - want_struct)))
    # axis limits: explicit ones exactly; autoscaled ones within 10 % of the span of the data in the axes
    data = {}
    for g, spec in E.items():
        if g in els and spec["k"] != "text" and isinstance(els[g].get("ax"), int):
            xs, ys = coords(els[g], spec)
            if els[g]["type"] == "rect" and spec["k"] == "bar":
                ys = list(ys) + [spec["bottom"]]
            d = data.setdefault(els[g]["ax"], ([], []))
            d[0].extend(xs)
            d[1].extend(ys)
    if f == "fig_e2_curves":            # one y scale per column (both rows), drawn from a floor (0, or 9 dB for PSNR)
        cols = {}
        for a in range(10):
            cols.setdefault(a % 5, []).extend(data.get(a, ([], []))[1] + [0.0 if a % 5 >= 2 else 9.0])
        for a in range(10):
            data.setdefault(a, ([], []))
            data[a] = (data[a][0], cols[a % 5])
    for a in range(N_AXES[f]):
        ax = els.get("axes|%d" % a)
        if ax is None:
            continue
        xl, yl = AXLIM.get((f, a), (None, None))
        for name, lim, got, vals in (("x", xl, sorted(ax["xlim"]), data.get(a, ([], []))[0]),
                                     ("y", yl, sorted(ax["ylim"]), data.get(a, ([], []))[1])):
            if lim is not None:
                if any(not close(u, v) for u, v in zip(got, sorted(lim))):
                    errs.append("M %s axes|%d: %slim %r != %r" % (f, a, name, got, sorted(lim)))
            elif vals:
                lo, hi = min(vals), max(vals)
                sp = (hi - lo) or 1.0
                if got[0] < lo - 0.1 * sp - 1e-9 or got[1] > hi + 0.1 * sp + 1e-9:
                    errs.append("M %s axes|%d: %slim %r inflated beyond 10 %% of the data span [%r, %r]" % (f, a, name, got, lo, hi))
            else:
                errs.append("M %s axes|%d: %slim neither fixed nor backed by data" % (f, a, name))
    # ticks: categorical ones as expected (X, Y); every other tick label must be the number at its position (or empty)
    for a in range(N_AXES[f]):
        for axis, D_ in (("x", X), ("y", Y)):
            t = els.get("%sticks|%d" % (axis, a))
            if t is None or a in D_:
                continue
            for pos, lab in zip(t["pos"], t["labels"]):
                if lab == "":
                    continue
                v = tick_value(lab)
                if v is None or not close(v, pos, 1e-6):
                    errs.append("X %s %sticks|%d: tick label %r at position %r" % (f, axis, a, lab, pos))
    for g in els:
        if STRUCTURAL.fullmatch(g):
            if g.startswith(("axes|", "xticks|", "yticks|")) and int(g.split("|")[1]) >= n:
                errs.append("M %s %s: structural record of a missing axes" % (f, g))
            continue
        if g not in E:
            continue                                      # reported by E (drawn but not expected)
        el, spec = els[g], E[g]
        want = ax_of_all(f, g, I)
        if el.get("ax") != want:
            errs.append("M %s %s: drawn in axes %r, expected axes %d" % (f, g, el.get("ax"), want))
            continue
        if spec["k"] in ("text", "image"):
            continue
        if "axes|%d" % want not in els:
            continue
        ax = dict(els["axes|%d" % want])
        ax["xlim"], ax["ylim"] = sorted(ax["xlim"]), sorted(ax["ylim"])
        xs, ys = coords(el, spec)
        if el["type"] == "rect" and ax["yscale"] == "log" and el["y"] == 0.0:
            ys = ys[1:]                                   # a bar from 0 on a log axis starts at the axis floor
        for vs, (lo, hi), name in ((xs, ax["xlim"], "x"), (ys, ax["ylim"], "y")):
            span = hi - lo
            if any(not (lo - 1e-9 * span <= v <= hi + 1e-9 * span) for v in vs):
                errs.append("M %s %s: %s values %r outside the axes limits %r" % (f, g, name, [v for v in vs if not lo <= v <= hi][:3], [lo, hi]))
    legs = [els[g]["labels"] for g in sorted(els, key=lambda g: (len(g), g)) if g.startswith("legend|")]
    want_leg = LEGENDS.get(f) if f != "fig_e3_epipolar" else [
        ["%s cameras (step %d): mean r %s px" % (lab, st["step"], fx(I["mr"][lab], 2)) for lab, st in I["ec"]["sets"].items()]]
    if legs != want_leg:
        errs.append("M %s legends: %r != %r" % (f, legs, want_leg))
    for axis, D_ in (("x", X), ("y", Y)):
        for a, want in D_.items():
            t = els.get("%sticks|%d" % (axis, a))
            labs, pos = want if isinstance(want, tuple) else (want, None)
            if t is None or t["labels"] != labs:
                errs.append("X %s %sticks|%d: labels %r != %r" % (f, axis, a, t and t["labels"], labs))
            elif pos is not None and (len(t["pos"]) != len(pos) or any(not close(u, v) for u, v in zip(t["pos"], pos))):
                errs.append("X %s %sticks|%d: positions %r != %r" % (f, axis, a, t["pos"], pos))


# ====================================================================================== element comparison
def cmp_el(fig, g, spec, el, errs):
    def bad(msg):
        errs.append("E %s %s: %s" % (fig, g, msg))

    k = spec["k"]
    tol = spec.get("tol", TOL)
    if k == "pts":
        if el["type"] != "points":
            return bad("not points")
        ys = [p[1] for p in el["xy"]]
        if len(ys) != len(spec["ys"]):
            return bad("%d points drawn, %d expected (runs / seeds)" % (len(ys), len(spec["ys"])))
        for a, b in zip(ys, spec["ys"]):
            if not close(a, b, tol):
                bad("y %r != %r" % (a, b))
        if spec["x"] is None or any(not close(p[0], spec["x"]) for p in el["xy"]):
            bad("drawn at x %r, expected x %r" % ([p[0] for p in el["xy"]], spec["x"]))
    elif k == "bar":
        if el["type"] != "rect":
            return bad("not a bar")
        lo, hi = el["y"], el["y"] + el["h"]
        if not (close(lo, spec["bottom"], tol) and close(hi, spec["top"], tol)):
            bad("bar [%r, %r] != [%r, %r]" % (lo, hi, spec["bottom"], spec["top"]))
        if spec["x"] is None or spec["w"] is None or not (close(el["x"] + el["w"] / 2, spec["x"]) and close(el["w"], spec["w"])):
            bad("bar centre %r width %r, expected %r / %r" % (el["x"] + el["w"] / 2, el["w"], spec["x"], spec["w"]))
        if spec.get("fail") is not None:
            drawn_fail = el["face"] == "#ffffff" and bool(el["hatch"])
            drawn_pass = el["face"] == PASS_C and not el["hatch"]
            if spec["fail"] and not drawn_fail or (not spec["fail"]) and not drawn_pass:
                errs.append("P %s %s: drawn as %s, rule says %s" % (fig, g, "fail" if drawn_fail else "pass" if drawn_pass else "?",
                                                                    "fail" if spec["fail"] else "pass"))
    elif k == "cell":
        if el["type"] != "rect":
            return bad("not a cell")
        if not (close(el["x"], spec["x"]) and close(el["y"], spec["y"]) and close(el["w"], spec["w"]) and close(el["h"], spec["h"])):
            bad("cell (%r, %r, %r, %r), expected (%r, %r, %r, %r)" % (el["x"], el["y"], el["w"], el["h"], spec["x"], spec["y"],
                                                                     spec["w"], spec["h"]))
        drawn_fail = el["face"] == "#ffffff" and bool(el["hatch"])
        drawn_pass = el["face"] == PASS_BG and not el["hatch"]
        if spec["fail"] and not drawn_fail or (not spec["fail"]) and not drawn_pass:
            errs.append("P %s %s: cell drawn as %s, rule says %s" % (fig, g, "fail" if drawn_fail else "pass" if drawn_pass else "?",
                                                                     "fail" if spec["fail"] else "pass"))
    elif k == "hline":
        if el["type"] != "line" or not all(close(y, spec["y"], tol) for y in el["y"]):
            bad("hline %r != %r" % (el.get("y"), spec["y"]))
        elif el["x"] != [0.0, 1.0] or el.get("tr") != "yaxis":
            bad("hline does not span the axes: x %r in %s" % (el["x"], el.get("tr")))
    elif k == "vline":
        if el["type"] != "line" or not all(close(x, spec["x"], tol) for x in el["x"]):
            bad("vline %r != %r" % (el.get("x"), spec["x"]))
        elif el["y"] != [0.0, 1.0] or el.get("tr") != "xaxis":
            bad("vline does not span the axes: y %r in %s" % (el["y"], el.get("tr")))
    elif k == "hband":
        if el["type"] != "rect" or not (close(el["y"], spec["lo"]) and close(el["y"] + el["h"], spec["hi"])):
            bad("band [%r, %r] != [%r, %r]" % (el.get("y"), el.get("y", 0) + el.get("h", 0), spec["lo"], spec["hi"]))
        elif el["x"] != 0.0 or el["w"] != 1.0 or el.get("tr") != "yaxis":
            bad("band does not span the axes: x %r w %r in %s" % (el["x"], el["w"], el.get("tr")))
    elif k == "segs_y":
        if el["type"] != "segments" or len(el["segs"]) != len(spec["ys"]):
            return bad("segments")
        for s, ys in zip(el["segs"], spec["ys"]):
            if not (close(s[0][1], ys[0], tol) and close(s[1][1], ys[1], tol)):
                bad("segment y %r != %r" % ([s[0][1], s[1][1]], ys))
            if not (close(s[0][0], spec["x0"]) and close(s[1][0], spec["x1"])):
                bad("segment x %r != %r" % ([s[0][0], s[1][0]], [spec["x0"], spec["x1"]]))
    elif k == "vseg":
        if el["type"] != "segments" or len(el["segs"]) != 1:
            return bad("range")
        (x0, y0), (x1, y1) = el["segs"][0]
        if not (close(x0, spec["x"]) and close(x1, spec["x"]) and close(min(y0, y1), spec["lo"], tol) and close(max(y0, y1), spec["hi"], tol)):
            bad("range %r != (%r, %r)" % (el["segs"][0], spec["lo"], spec["hi"]))
    elif k == "segs":
        if el["type"] != "segments":
            return bad("not segments")
        want = [s for s in spec["segs"] if s is not None]
        if len(el["segs"]) != len(want):
            return bad("%d lines drawn, %d expected" % (len(el["segs"]), len(want)))
        for s, w_ in zip(el["segs"], want):
            if max(abs(s[a][b] - w_[a][b]) for a in (0, 1) for b in (0, 1)) > tol * 1e3:
                bad("line %r != %r (bundle/torch on tool)" % (s, w_))
    elif k == "xy":
        if el["type"] != "points" or len(el["xy"]) != len(spec["xy"]) or \
                max(abs(a - b) for p, q in zip(el["xy"], spec["xy"]) for a, b in zip(p, q)) > 1e-4:
            bad("points != picked inliers")
    elif k == "x":
        if el["type"] != "points" or len(el["xy"]) != 1 or not close(el["xy"][0][0], spec["x"]) or el["xy"][0][1] != spec["y"]:
            bad("point %r != (%r, row %d)" % (el.get("xy"), spec["x"], spec["y"]))
    elif k == "curve":
        if el["type"] != "line" or len(el["y"]) != len(spec["ys"]):
            return bad("curve has %d points, expected %d" % (len(el.get("y", [])), len(spec["ys"])))
        if any(not close(a, b) for a, b in zip(el["y"], spec["ys"])) or any(not close(a, b) for a, b in zip(el["x"], spec["xs"])):
            bad("curve %r != %r" % (el["y"], spec["ys"]))
    elif k == "text":
        if el["type"] != "text" or el["text"] != spec["s"]:
            bad("text %r != %r" % (el.get("text"), spec["s"]))
        elif spec["x"] is None or not (close(el["x"], spec["x"]) and close(el["y"], spec["y"]) and el["coords"] == spec["coords"]):
            bad("text at (%r, %r, %s), expected (%r, %r, %s)" % (el["x"], el["y"], el["coords"], spec["x"], spec["y"], spec["coords"]))
    elif k == "image":
        if el["type"] != "image" or el["shape"] != spec["shape"] or el["sha256_pixels"] != spec["sha"]:
            bad("image differs from its source (frame copy / depth render)")
        elif el["masked"] != spec["masked"] or (spec["clim"] is not None and el["clim"] != spec["clim"]) or \
                any(not close(a, b) for a, b in zip(el["extent"], spec["extent"])):
            bad("image mask %r / colour limits %r / extent %r != %r / %r / %r" % (el["masked"], el["clim"], el["extent"],
                                                                               spec["masked"], spec["clim"], spec["extent"]))
    else:
        bad("unknown spec %s" % k)


def drawn_values(el, spec=None):
    """the data values of a drawn element (not its position on a categorical axis)"""
    k = spec and spec["k"]
    if k == "x":
        return [p[0] for p in el.get("xy", [])]
    if k == "vline":
        return list(el.get("x", []))
    if k in ("cell", "text", "image", "segs", "xy", "hband", "vseg", "segs_y"):
        return []
    if el["type"] == "points":
        return [p[1] for p in el["xy"]]
    if el["type"] == "rect":
        return [el["y"] + el["h"]]
    if el["type"] == "line":
        return list(el["y"])
    return []


# ====================================================================================== caption templates
def join_en(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def cap_template(fig, lang, I):
    """the full expected caption: wording held here, every number and claim clause filled from the recomputed values"""
    en = lang == "en"
    if fig == "fig_e1_cells":
        agg = I["agg"]
        below = [c for c in CONDS if all(agg[(s, c)]["g01"] < 0 for s in SCENES)]
        if en:
            return ("**Figure 1 (`fig_e1_cells`).** Experiment 1 on the %d round-1 H models and the %d WP2 `fixed` models "
                    "(%d scenes × %d conditions, seeds k0 and k1; val, run means). (a, b) The four cells of H per condition (large "
                    "marker: seed mean; small open markers: k0 and k1) and `fixed` P00 (= P01, solid dash) and P11 (= P10, dashed), both seed means of k0 and k1. "
                    "(c) H's P11 − P00 split into the exposure part P01 − P00 (lower bar) and the local-registration part P11 − P01 "
                    "(upper bar; measured with interpolated exposure, so it also holds the interaction), seed means per scene (fr3 hatched); the registration part is the larger one in every condition "
                    "and scene. (d) H against `fixed`: under the global pose with exposure (H P01 − fixed P00) H is below `fixed` "
                    "on %s in both scenes; under local registration (H P11 − fixed P11) it is above in every cell; triangles show "
                    "the registration gain of H beyond `fixed`. (e) The %d negative controls (clean condition; largest |Δ| of each control, log "
                    "axis; open triangle = exactly 0) against the tolerance ≤ %s dB; all pass, and the recompute check of the %d "
                    "models stays within %s dB."
                    % (I["n_h"], I["n_fixed"], len(SCENES), len(CONDS), join_en(SHORTC[c] for c in below), I["n_ctrl"],
                       fx(E1_TOL, 2), I["n_models"], "%.1e" % I["m11"]))
        return ("**图 1（`fig_e1_cells`）。** 实验 1：%d 个第一轮 H 模型和 %d 个 WP2 `fixed` 模型（%d 个场景 × %d 个条件，种子 k0 和 k1；"
                "val，运行均值）。(a, b) 每个条件下 H 的四格（大标记：种子均值；小空心标记：k0 和 k1），以及 `fixed` 的 P00（= P01，"
                "实线短横）和 P11（= P10，虚线短横），都是 k0 和 k1 的种子均值。(c) H 的 P11 − P00 拆成曝光部分 P01 − P00（下段）和局部配准部分 P11 − P01"
                "（上段；在插值曝光下量出，因此也包含交互项），按场景取种子均值（fr3 带斜线）；每个条件、每个场景都是配准部分更大。(d) H 对 `fixed`：全局位姿加曝光"
                "（H 的 P01 − fixed 的 P00）下，两个场景的 %s 上 H 都低于 `fixed`；局部配准（H 的 P11 − fixed 的 P11）下每格都高于 "
                "`fixed`；三角形是 H 超出 `fixed` 的配准增益。(e) %d 个负对照（Clean 条件；每个对照的最大 |Δ|，对数轴；空心倒三角 = 正好为 0），"
                "容差 ≤ %s dB，全部通过；%d 个模型的重算检查在 %s dB 以内。"
                % (I["n_h"], I["n_fixed"], len(SCENES), len(CONDS), "、".join(SHORTC[c] for c in below), I["n_ctrl"],
                   fx(E1_TOL, 2), I["n_models"], "%.1e" % I["m11"]))
    if fig == "fig_e2_lr":
        d = I["dof"]
        mvH, mvT = fx(d[("rot", "H")]["mv"], 2), fx(d[("rot", "DOFtrans")]["mv"], 2)
        if en:
            return ("**Figure 2 (`fig_e2_lr`).** Experiment 2, fr1 k0 (one seed, values per run). (a–c) P11 PSNR, ATE and mean "
                    "rotation error of H, L, S and D on the core five. (d, e) DOF diagnostics on Rotation L5 and Translation L5: "
                    "P11, ATE, mean rotation error and mean camera-centre movement (used minus input centre, final cameras) of "
                    "`fixed`, H, S, DOFrot and DOFtrans; dotted = the input error; the P11 axis of (a) starts at %s dB and the P11 bars of "
                    "(d, e) at %s dB; `fixed` learns no "
                    "pose (movement n/a) and gives the map-learning reference. On Rotation L5 the input centres are exact, yet H "
                    "moves them by %s cm; DOFtrans moves them by %s cm and lifts P11 above `fixed` without changing the "
                    "orientations; DOFrot does not move the centres by construction." % (fx(E2_P11_AXIS, 0), fx(DOF_P11_FLOOR, 0), mvH, mvT))
        return ("**图 2（`fig_e2_lr`）。** 实验 2，fr1 k0（一个种子，按运行给值）。(a–c) H、L、S、D 在核心五条件上的 P11 PSNR、ATE "
                "和平均旋转误差。(d, e) Rotation L5 和 Translation L5 上的自由度诊断：`fixed`、H、S、DOFrot、DOFtrans 的 P11、ATE、"
                "平均旋转误差和相机中心平均移动（最终相机的使用中心减输入中心）；点线 = 输入误差；(a) 的 P11 轴从 %s dB 起，(d, e) 的 P11 柱从 %s dB 起画；`fixed` "
                "不学位姿（移动不适用），作为地图学习的参照。Rotation L5 的输入中心是准确的，H 仍把它们平均移动 %s cm；DOFtrans "
                "移动 %s cm，不改朝向就把 P11 提到 `fixed` 之上；DOFrot 按构造不移动中心。" % (fx(E2_P11_AXIS, 0), fx(DOF_P11_FLOOR, 0), mvH, mvT))
    if fig == "fig_e2_curves":
        cv = I["curves"]
        fast = [m for m in ("H", "L", "S", "D", "DOFrot", "DOFtrans") if cv[("rot", m)]["mv"][-1] > 0
                and cv[("rot", m)]["mv"][1] >= 0.9 * cv[("rot", m)]["mv"][-1]]
        ys = cv[("trans", "H")]["ate"]
        pc = "/".join(str(p) for p in PCT)
        if en:
            return ("**Figure 3 (`fig_e2_curves`).** The %d curve runs of experiment 2 (fr1 k0): P01 and P11 PSNR of the model "
                    "snapshots and ATE, mean rotation error and mean camera-centre movement of the camera exports at %s %% of "
                    "training (100 %% = final scoring; the %s points equally spaced on x), Rotation L5 (top) and Translation L5 "
                    "(bottom); same y scale per column; the PSNR axes start at %s dB. On Rotation L5, %s move the centres almost fully within the first %d %%; on "
                    "Translation L5, H's ATE falls from %s to %s cm."
                    % (I["n_runs"], pc, {5: "five"}[len(PCT)], fx(CURVE_PSNR_FLOOR, 0), join_en(fast), PCT[1], fx(ys[0], 2), fx(ys[-1], 2)))
        return ("**图 3（`fig_e2_curves`）。** 实验 2 的 %d 个曲线运行（fr1 k0）：训练 %s %% 时模型快照的 P01、P11 PSNR，以及相机导出的"
                " ATE、平均旋转误差和相机中心平均移动（100 %% = 最终打分；横轴上%s个点等距），上排 Rotation L5，下排 Translation L5；"
                "每列同一纵轴刻度，PSNR 轴从 %s dB 起。Rotation L5 上，%s 在前 %d %% 内几乎完成了中心移动；Translation L5 上，H 的 ATE 从 %s 降到 %s cm。"
                % (I["n_runs"], pc, {5: "五"}[len(PCT)], fx(CURVE_PSNR_FLOOR, 0), "、".join(fast[:-1]) + " 和 " + fast[-1], PCT[1], fx(ys[0], 2), fx(ys[-1], 2)))
    if fig == "fig_e3_pairs":
        dd = I["dd"]
        big = [(c, x) for c in CORE for x in ("H", "L", "S", "D") if abs(dd[(c, x)]["ate"]) > E3_BAND]
        bc = sorted({c for c, x in big}, key=CORE.index)
        bx = [x for x in ("H", "L", "S", "D") if any(xx == x for c, xx in big)]
        others = [c for c in CORE if c not in bc]
        mx = max(abs(dd[(c, x)]["ate"]) for c in others for x in ("H", "L", "S", "D"))
        diffs = ", ".join("%sE − %s %s cm" % (x, x, fx(dd[(bc[0], x)]["ate"], 3)) for x in bx)
        diffs_zh = "，".join("%sE − %s %s cm" % (x, x, fx(dd[(bc[0], x)]["ate"], 3)) for x in bx)
        nz = {4: "four"}[len(others)]
        mxb = math.ceil(mx * 100) / 100     # strict upper bound, 2 decimals (s09, A12-3)
        if not mx < mxb:
            mxb = float("nan")
        if en:
            return ("**Figure 4 (`fig_e3_pairs`).** Experiment 3, paired differences X+E − X on fr1 k0 for X ∈ {H, L, S, D} (one "
                    "seed). (a) ΔP11, (b) ΔATE (grey band ±%s cm), (c) Δ mean rotation error, (d) Δ depth MAE on the common "
                    "support of the pair. Only on %s and only for %s does the term change ATE by more than %s cm (%s); on the "
                    "other %s conditions |ΔATE| < %s cm for every strategy. (e, f) (SE − S) − (HE − H) for ATE and P11. Bottom "
                    "line: the scale negative control and the Sim(3) scale factors (the term cannot recover true scale)."
                    % (fx(E3_BAND, 1), join_en(rc.LABEL[c] for c in bc), join_en(bx), fx(E3_BAND, 1), diffs, nz, fx(mxb, 2)))
        return ("**图 4（`fig_e3_pairs`）。** 实验 3，fr1 k0 上 X+E − X 的配对差，X ∈ {H, L, S, D}（一个种子）。(a) ΔP11，(b) ΔATE"
                "（灰带 ±%s cm），(c) 平均旋转误差的差，(d) 两模型共同有效区域上深度 MAE 的差。只有在 %s、只有对 %s，极线项使 ATE 的"
                "变化超过 %s cm（%s）；其他%s个条件上每种策略的 |ΔATE| < %s cm。(e, f) ATE 和 P11 的 (SE − S) − (HE − H)。图下文字："
                "尺度负对照和 Sim(3) 尺度因子（极线项不能恢复真实尺度）。"
                % (fx(E3_BAND, 1), "、".join(rc.LABEL[c] for c in bc), " 和 ".join(bx), fx(E3_BAND, 1), diffs_zh,
                   {4: "四"}[len(others)], fx(mxb, 2)))
    if fig == "fig_e3_epipolar":
        mr = I["mr"]
        to = [(a, b) for a, b in zip(I["tied"], I["tied_j"]) if a != I["i"]][0]
        rule = "the smaller i is taken" if I["i"] == min(I["tied"]) else "?"
        args = (I["i"], I["j"], to[0], to[1])
        if en:
            return ("**Figure 5 (`fig_e3_epipolar`).** Epipolar figure of experiment 3 (plan §3.3, DECISIONS E3-14): fr1 Rotation "
                    "L5 k0, HE run; the kept gap-%d pair (%d, %d) of its match cache (i closest to n_train/2; pair (%d, %d) is "
                    "equally close and %s), %d of its %d inliers chosen by the term's grid rule with seed %d. (a, b) The two "
                    "training frames with the %d points and their epipolar lines under the input cameras (dotted), the %d %% "
                    "export (dashed) and the final cameras (solid). (c) Symmetric residual r per point (log axis): mean %s px "
                    "under the input cameras, %s px at %d %% and %s px at the end. (d) Absolute depth error of training view i "
                    "rendered by the final model under its final camera (equal to the step-%d export), against the sensor depth, "
                    "on pixels with depth and accumulation ≥ %s: median %s m on %s %% of the pixels; the colour scale is clipped at "
                    "%s m."
                    % ((I["j"] - I["i"],) + args + (rule, I["n_pick"], I["n_inl"], EPI_SEED, I["n_pick"], EPI_PCT, fx(mr["input"], 2),
                                                    fx(mr["30 %"], 2), EPI_PCT, fx(mr["final"], 2), STEPS[-1], fx(0.5, 1),
                                                    fx(I["depth_med"], 3), fx(100 * I["depth_frac"], 1), fx(EPI_CLIP, 1))))
        return ("**图 5（`fig_e3_epipolar`）。** 实验 3 的极线图（计划 §3.3，DECISIONS E3-14）：fr1 Rotation L5 k0 的 HE 运行；其匹配"
                "缓存中保留的间隔 %d 图像对 (%d, %d)（i 最接近 n_train/2；(%d, %d) 同样接近，%s），用极线项的网格规则（种子 %d）从 %d "
                "个内点中选 %d 个。(a, b) 两张训练帧，标出 %d 个点及其在输入相机（点线）、%d %% 导出（虚线）和最终相机（实线）下的极线。"
                "(c) 每个点的对称残差 r（对数轴）：输入相机下平均 %s px，%d %% 时 %s px，最终 %s px。(d) 最终模型在训练视角 i 的最终"
                "相机（与 step %d 的导出相同）下渲染的深度与传感器深度之差的绝对值，只算有深度且累积不透明度 ≥ %s 的像素：中位数 %s m，"
                "覆盖 %s %% 的像素；色标在 %s m 处截断。"
                % ((I["j"] - I["i"],) + args + ("取较小的 i" if I["i"] == min(I["tied"]) else "?", EPI_SEED, I["n_inl"], I["n_pick"],
                                                I["n_pick"], EPI_PCT, fx(mr["input"], 2), EPI_PCT, fx(mr["30 %"], 2), fx(mr["final"], 2),
                                                STEPS[-1], fx(0.5, 1), fx(I["depth_med"], 3), fx(100 * I["depth_frac"], 1), fx(EPI_CLIP, 1))))
    if fig == "fig_selection":
        sel, ps = I["sel"], I["passing"]
        others = [m for m in rc.SCR[1:] if m not in ps]
        fail_ate = [m for m in others if not sel[(m, "ate_trans")][1]]
        narrow = [m for m in fail_ate if sel[(m, "ate_trans")][0] - R1_LIMITS["ate_trans"] < 0.05]
        also = [m for m in narrow if not all(sel[(m, "p11", c)][1] for c in CORE)]
        also_c = [c for c in CORE for m in also if not sel[(m, "p11", c)][1]]
        aH, aC, rH, rC = I["rule2"]
        lim = {k: fx(v, 1, k == "ate_trans") if k != "cov" else fx(v, 0) for k, v in R1_LIMITS.items()}
        vals = [fx(sel[(m, "ate_trans")][0], 3, True) for m in narrow]
        ok2 = aC < aH - R2_ATE_MARGIN and rC <= rH
        alln = {6: "six"}[len(others)] if fail_ate == others else "NOT ALL"
        if en:
            return ("**Figure 6 (`fig_selection`).** Screening selection (plan §3.4, frozen rules; fr1 k0, reference H). (a) Rule 1 "
                    "for the %s methods, one cell per item with its value: ΔP11 against H on each core condition (limit %s dB, "
                    "Clean %s dB), ΔATE on Translation L5 (limit %s cm) and the smallest Δcoverage over the core five (limit %s pp); "
                    "filled green = item passes, hatched with red bold value = item fails. Only %s passes rule 1; the %s others all "
                    "fail the Translation L5 ATE item, %s only narrowly (%s cm; %s also fails %s P11). (b, c) Rule 2 for %s on "
                    "Rotation L5: ATE %s H − %s cm (dashed) and mean rotation error %s H's (dashed); candidate = %s."
                    % ({7: "seven"}[len(rc.SCR) - 1], lim["p11"], lim["p11_clean"], lim["ate_trans"], lim["cov"], join_en(ps),
                       alln, join_en(narrow), join_en(vals), join_en(also), join_en(rc.LABEL[c] for c in also_c), ps[0],
                       "below" if aC < aH - R2_ATE_MARGIN else "NOT below", fx(R2_ATE_MARGIN, 1),
                       "not above" if rC <= rH else "ABOVE", ps[0] if ok2 else "none"))
        return ("**图 6（`fig_selection`）。** 筛选选择（计划 §3.4，冻结的规则；fr1 k0，参照 H）。(a) %s个方法的规则 1，每项一格并写出数值："
                "各核心条件上相对 H 的 ΔP11（下限 %s dB，Clean %s dB）、Translation L5 上的 ΔATE（上限 %s cm）和核心五条件中最小的 "
                "Δ覆盖率（下限 %s pp）；绿色实心 = 该项通过，斜线格加红色粗体数值 = 该项不通过。只有 %s 通过规则 1；其他%s个方法都未通过 "
                "Translation L5 的 ATE 项，其中 %s 只差一点（%s cm；%s 还未通过 %s 的 P11）。(b, c) %s 在 Rotation L5 上的规则 2：ATE %s "
                "H − %s cm（虚线），平均旋转误差%s H（虚线）；candidate = %s。"
                % ({7: "七"}[len(rc.SCR) - 1], lim["p11"], lim["p11_clean"], lim["ate_trans"], lim["cov"], "、".join(ps),
                   {6: "六"}[len(others)] if fail_ate == others else "并非全部", " 和 ".join(narrow), " 和 ".join(vals), "、".join(also),
                   "、".join(rc.LABEL[c] for c in also_c), ps[0], "低于" if aC < aH - R2_ATE_MARGIN else "不低于", fx(R2_ATE_MARGIN, 1),
                   "不高于" if rC <= rH else "高于", ps[0] if ok2 else "none"))
    if fig == "fig_confirm":
        v, pp = I["vals"], I["pp"]
        fails = [(sc, k) for sc in SCENES for k in (1, 2) if not v[(sc, k, "rot")][1]]
        other_ok = all(v[(s, k, c)][1] for s in SCENES for k in (1, 2) for c in ("trans", "exp"))
        fv = ["%s k%d (%s cm)" % (sc, k, fx(v[(sc, k, "rot")][0], 3, v[(sc, k, "rot")][0] > 0)) for sc, k in fails]
        fz = ["%s k%d（%s cm）" % (sc, k, fx(v[(sc, k, "rot")][0], 3, v[(sc, k, "rot")][0] > 0)) for sc, k in fails]
        lim = {c: ("≤ " if CONF_LIMITS[c][0] == "<=" else "≥ ") + fx(CONF_LIMITS[c][1], 1, c == "trans") for c in CONF_LIMITS}
        verdict = "not confirmed" if not I["confirmed"] else "confirmed"
        if en:
            return ("**Figure 7 (`fig_confirm`).** Cross-scene confirmation (plan §3.5, rule 3): HE − H in each of the %d (scene, "
                    "seed) pairs for the three rules, with the rule limits (dashed). (a) ΔATE on Rotation L5 (%s cm), with the "
                    "screening value of fr1 k0 (%s cm, open diamond) and a grey band of ± the R0b difference between two H "
                    "trainings of the same cell (%s cm); (b) ΔATE on Translation L5 (%s cm); (c) ΔP11 on Exposure L5 (%s dB). "
                    "Hatched red = rule not met: %s on Rotation L5, so the verdict is %s; the Translation L5 and Exposure L5 rules "
                    "are met in %s."
                    % (len(pp), lim["rot"], fx(I["scr"], 3), fx(I["r0b"], 3), lim["trans"], lim["exp"], join_en(fv), verdict,
                       "all four pairs" if other_ok and len(pp) == 4 else "NOT all pairs"))
        return ("**图 7（`fig_confirm`）。** 跨场景确认（计划 §3.5，规则 3）：%d 个（场景, 种子）对中三条规则的 HE − H，虚线为规则界限。"
                "(a) Rotation L5 的 ΔATE（%s cm），空心菱形为筛选 fr1 k0 的值（%s cm），灰带为同一格两次 H 训练之差 R0b（± %s cm）；"
                "(b) Translation L5 的 ΔATE（%s cm）；(c) Exposure L5 的 ΔP11（%s dB）。红色斜线 = 不满足规则：Rotation L5 上的 %s，"
                "所以结论是%s；Translation L5 和 Exposure L5 的规则在%s中都满足。"
                % (len(pp), lim["rot"], fx(I["scr"], 3), fx(I["r0b"], 3), lim["trans"], lim["exp"], "和 ".join(fz),
                   "未通过确认（not confirmed）" if not I["confirmed"] else "通过确认", "四个对" if other_ok and len(pp) == 4 else "并非所有对"))
    if fig == "fig_cost":
        cc, r, st = I["cc"], I["ratio"], I["st"]
        n = list({I["nconf"][sc] for sc in SCENES})
        assert len(n) == 1 and n[0][0] == n[0][1]
        ri = CORE.index("rot")
        slow = [x + "E" for x in ("H", "L", "S", "D") if r[(x, "rot")] > 20]
        fast = [x + "E" for x in ("H", "L", "S", "D") if r[(x, "rot")] < 0]
        follows = all(st[m]["ng"][ri] > st[m[:-1]]["ng"][ri] for m in slow) and all(st[m]["ng"][ri] < st[m[:-1]]["ng"][ri] for m in fast)
        high = I["high"] or any(v > 0.2 for v in cc.values())
        if en:
            return ("**Figure 8 (`fig_cost`).** Cost. (a–c) Screening (fr1 k0; number of runs in brackets): training time (mean, "
                    "min–max), peak reserved VRAM (largest run) and final Gaussian count (mean, min–max); X+E hatched. (d) Training "
                    "time of X+E relative to X per condition; median %s %%. The Rotation L5 outliers %s the Gaussian count (%s "
                    "slower, %s faster than %s). (e) Confirmation cost rule: mean training time of H and of HE plus the first "
                    "match-cache build (dark top; a few seconds, drawn in minutes like the bars), %d runs each, against H × %s "
                    "(dashed): %s %% in fr1 and %s %% in fr3, so HE is %s a high-cost control."
                    % (fx(I["med"], 1, True), "follow" if follows else "do NOT follow", join_en(slow), join_en(fast),
                       join_en(m[:-1] for m in fast), n[0][0], fx(1 + COST_HIGH, 1), fx(100 * cc["fr1"], 1, True),
                       fx(100 * cc["fr3"], 1, True), "not" if not high else ""))
        return ("**图 8（`fig_cost`）。** 代价。(a–c) 筛选（fr1 k0；括号内为运行数）：训练时间（平均，最小–最大）、峰值 reserved 显存"
                "（最大的运行）和最终高斯数（平均，最小–最大）；X+E 带斜线。(d) 各条件上 X+E 相对 X 的训练时间；中位数 %s %%。Rotation "
                "L5 的离群值%s高斯数有关（%s 更慢，%s 比 %s 快）。(e) 确认阶段的代价规则：H 的平均训练时间，HE 的平均训练时间加匹配缓存"
                "首次构建（深色顶部；只有几秒，和柱子一样按分钟画），各 %d 次运行，对照 H × %s（虚线）：fr1 %s %%，fr3 %s %%，所以 HE "
                "%s高代价对照。"
                % (fx(I["med"], 1, True), "跟" if follows else "不跟", "、".join(slow), "、".join(fast), "、".join(m[:-1] for m in fast),
                   n[0][0], fx(1 + COST_HIGH, 1), fx(100 * cc["fr1"], 1, True), fx(100 * cc["fr3"], 1, True),
                   "不是" if not high else "是"))
    raise KeyError(fig)


def cap_claims(fig, lang, I):
    """(phrase, holds): phrase must be in the caption, and the recomputed fact must hold"""
    en = lang == "en"
    C = []
    if fig == "fig_e1_cells":
        agg = I["agg"]
        C.append(("the registration part is the larger one in every condition and scene" if en else "每个条件、每个场景都是配准部分更大",
                  all(agg[(s, c)]["reg"] > agg[(s, c)]["exp"] for s in SCENES for c in CONDS)))
        neg = [c for c in CONDS if all(agg[(s, c)]["g01"] < 0 for s in SCENES)]
        C.append(("H is below `fixed` on Clean, Scale L4 and Yaw L4 in both scenes" if en else
                  "两个场景的 Clean、Scale L4、Yaw L4 上 H 都低于 `fixed`", neg == ["clean", "scale", "yaw"]))
        C.append(("it is above in every cell" if en else "每格都高于 `fixed`", all(agg[(s, c)]["g11"] > 0 for s in SCENES for c in CONDS)))
        C.append(("all pass" if en else "全部通过", max(I["ctrl"].values()) <= 0.02 and I["ec"].get("pass", I["ec"].get("ok", True)) in (True, "PASS")))
    elif fig == "fig_e2_lr":
        d = I["dof"]
        C.append(("lifts P11 above `fixed`" if en else "把 P11 提到 `fixed` 之上", d[("rot", "DOFtrans")]["p11"] > d[("rot", "fixed")]["p11"]))
        C.append(("without changing the orientations" if en else "不改朝向",
                  abs(d[("rot", "DOFtrans")]["rot"] - d[("rot", "input")]["rot"]) < 0.1))
        C.append(("DOFrot does not move the centres" if en else "DOFrot 按构造不移动中心", d[("rot", "DOFrot")]["mv"] == 0.0))
        C.append(("the input centres are exact" if en else "输入中心是准确的", d[("rot", "input")]["ate"] < 1e-3))
    elif fig == "fig_e2_curves":
        cv = I["curves"]
        C.append(("H, S, D and DOFtrans move the centres almost fully within the first 10 %" if en else
                  "H、S、D 和 DOFtrans 在前 10 % 内几乎完成了中心移动",
                  all(cv[("rot", m)]["mv"][1] >= 0.9 * cv[("rot", m)]["mv"][-1] for m in ("H", "S", "D", "DOFtrans"))
                  and cv[("rot", "L")]["mv"][1] < 0.9 * cv[("rot", "L")]["mv"][-1]))
    elif fig == "fig_e3_pairs":
        dd = I["dd"]
        big = sorted((c, x) for c in CORE for x in ("H", "L", "S", "D") if abs(dd[(c, x)]["ate"]) > 0.2)
        C.append(("Only on Rotation L5 and only for H and D" if en else "只有在 Rotation L5、只有对 H 和 D", big == [("rot", "D"), ("rot", "H")]))
    elif fig == "fig_e3_epipolar":
        C.append(("equal to the step-30000 export" if en else "与 step 30000 的导出相同", I["depth_cam_ok"]))
        C.append(("the smaller i is taken" if en else "取较小的 i", I["i"] == min(I["tied"])))
    elif fig == "fig_selection":
        sel = I["sel"]
        C.append(("Only HE passes rule 1" if en else "只有 HE 通过规则 1", I["passing"] == ["HE"]))
        C.append(("D also fails Rotation L5 P11" if en else "D 还未通过 Rotation L5 的 P11",
                  not sel[("D", "p11", "rot")][1] and all(sel[("D", "p11", c)][1] for c in CORE if c != "rot")))
        C.append(("candidate = HE", True))
        aH, aC, rH, rC = I["rule2"]
        C.append(("ATE below H − 0.2 cm" if en else "ATE 低于 H − 0.2 cm", aC < aH - 0.2))
        C.append(("not above H's" if en else "不高于 H", rC <= rH))
    elif fig == "fig_confirm":
        v = I["vals"]
        C.append(("so the verdict is not confirmed" if en else "所以结论是未通过确认（not confirmed）", not I["confirmed"]))
        C.append(("rules are met in all four pairs" if en else "规则在四个对中都满足",
                  all(v[(s, k, c)][1] for s in SCENES for k in (1, 2) for c in ("trans", "exp"))))
        C.append(("fr1 k2" if en else "fr1 k2", I["fails"] == ["fr1_k2", "fr3_k1"]))
    elif fig == "fig_cost":
        C.append(("HE is not a high-cost control" if en else "HE 不是高代价对照", I["high"] is False and all(r <= 0.2 for r in I["cc"].values())))
        r = I["ratio"]
        C.append(("LE and SE slower, DE faster than D" if en else "LE、SE 更慢，DE 比 D 快",
                  r[("L", "rot")] > 20 and r[("S", "rot")] > 20 and r[("D", "rot")] < 0))
        st = I["st"]
        C.append(("follow the Gaussian count" if en else "跟高斯数有关",
                  all(st[m + "E"]["ng"][CORE.index("rot")] > st[m]["ng"][CORE.index("rot")] for m in ("L", "S"))
                  and st["DE"]["ng"][CORE.index("rot")] < st["D"]["ng"][CORE.index("rot")]))
    return C


def check_caption(fig, lang, cap, I, errs):
    want = cap_template(fig, lang, I)
    if cap != want:
        k = next((t for t, (u, v) in enumerate(zip(cap, want)) if u != v), min(len(cap), len(want)))
        errs.append("C %s %s template: caption differs from the recomputed template at char %d: %r vs %r"
                    % (fig, lang, k, cap[max(0, k - 25):k + 25], want[max(0, k - 25):k + 25]))
    for phrase, holds in cap_claims(fig, lang, I):
        if phrase not in cap:
            errs.append("C %s %s claim-missing: %r" % (fig, lang, phrase))
        elif not holds:
            errs.append("C %s %s claim-false: %r does not hold for every row" % (fig, lang, phrase))
    if "test" in cap.lower().replace("val/test", "").replace("unit test", "").replace("test_scale", ""):
        errs.append("C %s %s test-word: caption mentions test values" % (fig, lang))


# ====================================================================================== s07 tables
def parse_tables():
    out = {}
    cur = None
    for line in TABLES.read_text().splitlines():
        m = re.match(r"<!-- check:(\w+) -->", line)
        if m:
            cur = m.group(1) if m.group(1) not in out else None
            if cur:
                out[cur] = []
            continue
        if cur and line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if set(cells[0]) <= {"-"}:
                continue
            out[cur].append(cells)
        elif cur and not line.strip() and out[cur]:
            cur = None
    note(TABLES)
    return out


def tcmp(errs, what, figval, cell):
    if figval.replace("−", "-") != cell:
        errs.append("S %s: figure %r != s07 table %r" % (what, figval, cell))


def check_tables(FN, I, errs):
    tb = parse_tables()
    ix = lambda name: {tuple(r[:2]) if name in ("e1_diff",) else r[0]: r for r in tb[name][1:]}
    el = lambda f, g: FN["figures"][f]["elements"].get(g)
    lab = rc.LABEL
    # e1_diff: per (condition, scene): exp, reg, e16, g01, g11
    t = {(r[0], r[1]): r for r in tb["e1_diff"][1:]}
    for sc in SCENES:
        for c in CONDS:
            r = t[(lab[c], sc)]
            e = FN["figures"]["fig_e1_cells"]["elements"]
            ex_ = e["exp|%s|%s" % (sc, c)]
            rg = e["reg|%s|%s" % (sc, c)]
            tcmp(errs, "e1_diff exp %s %s" % (sc, c), rc.fx(ex_["h"], 2, True), r[2])
            tcmp(errs, "e1_diff reg %s %s" % (sc, c), rc.fx(rg["h"], 2, True), r[3])
            tcmp(errs, "e1_diff e16 %s %s" % (sc, c), rc.fx(e["e16|%s|%s" % (sc, c)]["xy"][0][1], 2, True), r[6])
            tcmp(errs, "e1_diff g01 %s %s" % (sc, c), rc.fx(e["g01|%s|%s" % (sc, c)]["xy"][0][1], 2, True), r[8])
            tcmp(errs, "e1_diff g11 %s %s" % (sc, c), rc.fx(e["g11|%s|%s" % (sc, c)]["xy"][0][1], 2, True), r[9])
    # e1_controls: max abs Δ
    rows = tb["e1_controls"][1:]
    nm = {"fixed(WP2)": "fixed", "exp_linear(r1)": "exp_linear", "so3hi(r1)": "so3hi"}
    for r in rows:
        g = "ctrl|%s|%s|%s" % (nm[r[3]], r[1], r[2])
        y = el("fig_e1_cells", g)["xy"][0][1]
        tcmp(errs, "e1_controls " + g, "0" if y <= 1e-7 else "%.1e" % y, "0" if r[5] in ("0", "0.0e+00") else r[5])
    # e2_dof
    for r in tb["e2_dof"][1:]:
        c = {v: k for k, v in lab.items()}[r[1]]
        m = r[2]
        e = FN["figures"]["fig_e2_lr"]["elements"]
        tcmp(errs, "e2_dof p11 %s %s" % (c, m), e["dof_value|p11|%s|%s" % (c, m)]["text"], rc.fx(float(r[4]), 2))
        tcmp(errs, "e2_dof ate %s %s" % (c, m), e["dof_value|ate|%s|%s" % (c, m)]["text"], r[5])
        tcmp(errs, "e2_dof rot %s %s" % (c, m), e["dof_value|rot|%s|%s" % (c, m)]["text"], r[6])
        if m != "fixed":
            tcmp(errs, "e2_dof mv %s %s" % (c, m), e["dof_value|mv|%s|%s" % (c, m)]["text"], r[7])
    # e2_curve_img / e2_curve_traj
    for name, qs in (("e2_curve_img", ("P01", "P11")), ("e2_curve_traj", ("ate", "rot", "mv"))):
        for r in tb[name][1:]:
            c = {v: k for k, v in lab.items()}[r[1]]
            for q, cell in zip(qs, r[3:]):
                ys = el("fig_e2_curves", "curve|%s|%s|%s" % (c, r[2], q))["y"]
                tcmp(errs, "%s %s %s %s" % (name, c, r[2], q), " / ".join(rc.fx(v, 2) for v in ys), cell)
    # e3_pairs
    for r in tb["e3_pairs"][1:]:
        c = {v: k for k, v in lab.items()}[r[0]]
        x = r[1].split(" − ")[1]
        e = FN["figures"]["fig_e3_pairs"]["elements"]
        for q, cell, d in (("p11", r[3], 3), ("ate", r[4], 3), ("rot", r[5], 3), ("mae", r[6], 4)):
            tcmp(errs, "e3_pairs %s %s %s" % (q, c, x), rc.fx(e["pair|%s|%s|%s" % (q, c, x)]["xy"][0][1], d, True), cell)
    # sel_rule1 / sel_rule2
    for r in tb["sel_rule1"][1:]:
        m = r[0]
        for c, cell in zip(CORE, r[1:6]):
            tcmp(errs, "sel_rule1 %s %s" % (m, c), el("fig_selection", "p11|%s|%s|value" % (m, c))["text"], cell)
        tcmp(errs, "sel_rule1 %s ate" % m, el("fig_selection", "ate_trans|%s|value" % m)["text"], r[6])
        tcmp(errs, "sel_rule1 %s cov" % m, el("fig_selection", "cov|%s|value" % m)["text"], r[7])
        tcmp(errs, "sel_rule1 %s rule" % m, el("fig_selection", "rule1|%s" % m)["text"], r[9])
    r = tb["sel_rule2"][1]
    tcmp(errs, "sel_rule2 ATE", el("fig_selection", "rule2_value|b|1")["text"], r[1])
    tcmp(errs, "sel_rule2 H-0.2", rc.fx(el("fig_selection", "thr_rule2_ate")["x"][0], 3), r[2])
    tcmp(errs, "sel_rule2 rot", el("fig_selection", "rule2_value|c|1")["text"], r[4])
    tcmp(errs, "sel_rule2 H rot", el("fig_selection", "rule2_value|c|0")["text"], r[5])
    # conf_verdict
    for r in tb["conf_verdict"][1:]:
        p = r[0].replace(" ", "_")
        for c, cell in zip(("rot", "trans", "exp"), r[1:4]):
            v, okw = cell.split()
            e = el("fig_confirm", "conf|%s|%s" % (c, p))
            tcmp(errs, "conf_verdict %s %s" % (p, c), el("fig_confirm", "conf_value|%s|%s" % (c, p))["text"], v)
            drawn_ok = e["face"] == PASS_C and not e["hatch"]
            if drawn_ok != (okw == "ok"):
                errs.append("S conf_verdict %s %s: drawn %s, table %s" % (p, c, "ok" if drawn_ok else "fail", okw))
    # cost_scr, cost_epair, conf_cost
    for r in tb["cost_scr"][1:]:
        m = r[0]
        e = FN["figures"]["fig_cost"]["elements"]
        tcmp(errs, "cost_scr train %s" % m, rc.fx(e["tw|%s" % m]["h"] * 60, 1), r[2].split()[0])
        tcmp(errs, "cost_scr vram %s" % m, "%d" % round(e["vr|%s" % m]["h"]), r[4])
        tcmp(errs, "cost_scr gaussians %s" % m, "%dk" % round(e["ng|%s" % m]["h"]), r[5])
    for r in tb["cost_epair"][1:]:
        xx = r[0].split(" / ")[1]
        for c, cell in zip(CORE, r[1:6]):
            tcmp(errs, "cost_epair %s %s" % (xx, c), rc.fx(el("fig_cost", "epair|%s|%s" % (xx, c))["h"], 1, True) + " %", cell)
    for r in tb["conf_cost"][1:]:
        tcmp(errs, "conf_cost %s" % r[0], el("fig_cost", "conf_ratio|%s" % r[0])["text"], r[4])


# ====================================================================================== docs, png
def png_dpi(p):
    b = Path(p).read_bytes()
    i = b.find(b"pHYs")
    if i < 0:
        return None
    x, y, u = struct.unpack(">IIB", b[i + 4:i + 13])
    return (round(x * 0.0254), round(y * 0.0254)) if u == 1 else None


def check_png(FN, errs, pre_sync):
    for f in FIGS:
        rec = FN["figures"].get(f)
        p = FIGDIR / (f + ".png")
        if rec is None or not p.exists():
            errs.append("F %s: missing" % f)
            continue
        note(p)
        if sha(p) != rec["sha256"]:
            errs.append("F %s: png sha256 != figure_numbers.json" % f)
        if png_dpi(p) != (300, 300):
            errs.append("F %s: dpi %r" % (f, png_dpi(p)))
        if not pre_sync:
            q = MIRROR_FIG / (f + ".png")
            if not q.exists() or sha(q) != sha(p):
                errs.append("F %s: mirror copy (tool docs/figures) missing or different" % f)


def doc_sections(text):
    out = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"## (\d+)\.", line)
        if m:
            cur = int(m.group(1))
        out.setdefault(cur, []).append(line)
    return {k: "\n".join(v) for k, v in out.items()}


BLOCK_RE = re.compile(r"\n<!-- fig:(\w+) -->\n(.*?)\n<!-- /fig -->\n", re.S)


def check_docs(CAP, errs, texts):
    """each block once, equal to image link + captions.json, in its section, after all the section's other text (only
    blank lines and other figure blocks before the next ## heading), and the blocks in figure order"""
    for lang, items in texts.items():
        for path, text in items:
            found = [(m.start(), m.end(), m.group(1), m.group(2)) for m in BLOCK_RE.finditer(text)]
            names = [b[2] for b in found]
            if names != FIGS:
                errs.append("D %s order: figure blocks %r != %r" % (path.name, names, FIGS))
            if text.count("<!-- fig:") != len(found) or text.count("<!-- /fig -->") != len(found):
                errs.append("D %s markers: %d opening / %d closing markers, %d well-formed blocks"
                            % (path.name, text.count("<!-- fig:"), text.count("<!-- /fig -->"), len(found)))
            for st, en_, f, body in found:
                if f not in FIGS:
                    continue
                img = "![%s](%s/%s.png)" % (f, "figures" if lang == "en" else "../figures", f)
                want = img + "\n\n" + CAP.get(f, {}).get(lang, "<no caption in captions.json>")
                if body.strip() != want:
                    errs.append("D %s %s: block != image link + captions.json" % (path.name, f))
                heads = [m for m in re.finditer(r"^## (\d+)\.", text[:st], re.M)]
                if not heads or int(heads[-1].group(1)) != SECTION[f]:
                    errs.append("D %s %s: not in section %d" % (path.name, f, SECTION[f]))
                nxt = re.search(r"^## ", text[en_:], re.M)
                rest = text[en_:en_ + nxt.start()] if nxt else text[en_:]
                if BLOCK_RE.sub("\n", "\n" + rest + "\n").strip():
                    errs.append("D %s %s: not at the end of its section (text follows before the next heading)" % (path.name, f))
            if "not part of this document" in text or "本文不含图" in text:
                errs.append("D %s: still says that the figures are not part of the document" % path.name)
        if lang == "en" and len(items) == 2 and items[0][1] != items[1][1]:
            errs.append("D en: EN draft != mirror docs/results.md")


# ====================================================================================== run
FIXED_TEXT = {
    # texts with digits that are labels, not values (axis labels, titles, legend entries); everything else with a digit
    # must be an expected text
    "fig_e1_cells": {"val PSNR (dB), run mean", "H: P11 − P00 split (dB)", "exposure P01 − P00", "registration P11 − P01",
                     "fr1 plain", "fr3 hatched", "H P01 − fixed P00", "H P11 − fixed P11", "(P11 − P01)_H − (P11 − P01)_fixed",
                     "open: fr3", "H P00", "H P01", "H P10", "H P11", "fixed P00 = P01", "fixed P10 = P11", "k0, k1"},
    "fig_e2_lr": {"P11 PSNR (dB)", "P11 (dB),\naxis from %s" % fx(DOF_P11_FLOOR, 0), "fr1 k0, one seed; H = rot/trans lr 1e-3, L = 1e-4/1e-4, S = 1e-3/1e-4, D = H decayed ×10 (20–50 %)"},
    "fig_e2_curves": {"P01 PSNR (dB)", "P11 PSNR (dB)"},
    "fig_e3_pairs": {"ΔP11 PSNR (dB)", "(SE − S) − (HE − H): ΔΔP11 (dB)", "X+E − X, fr1 k0 (one seed); marker = strategy X"},
    "fig_e3_epipolar": {"symmetric residual r (px), log", "|depth error| (m), clipped at 0.5"},
    "fig_selection": {"ATE Rotation L5 (cm); limit H − 0.2", "rot mean Rotation L5 (°); limit H", "item passes (a)",
                      "item fails (a)"},
    "fig_confirm": {"HE − H: ΔATE Rotation L5 (cm)", "HE − H: ΔATE Translation L5 (cm)", "HE − H: ΔP11 Exposure L5 (dB)",
                    "± R0b rerun difference"},
    "fig_cost": {"mean training time (min)\n12 runs each; HE + first cache build"},
}


NAMES = set(rc.LABEL.values()) | set(SHORTC.values())


def flat(x, path=""):
    """numeric leaves (int and float, not bool) of a JSON tree: {path: value}"""
    out = {}
    if isinstance(x, dict):
        for k, v in x.items():
            out.update(flat(v, path + "/" + str(k)))
    elif isinstance(x, list):
        for k, v in enumerate(x):
            out.update(flat(v, path + "/%d" % k))
    elif isinstance(x, (int, float)) and not isinstance(x, bool):
        out[path] = float(x)
    return out


def test_leaves(src):
    """test-only numbers of the runs drawn: every numeric leaf of their test summaries, except a leaf equal to the val
    leaf at the same place of the same run (such a number is a val number as well)"""
    only, same = [], 0
    for rel in sorted(src.used):
        tp = O / rel / "sealed_v2" / "test_summary.json"
        if not tp.exists():
            continue
        tv, vv = flat(JT(tp)), flat(src.S(rel))
        for k, v in tv.items():
            if k in vv and vv[k] == v:
                same += 1
            else:
                only.append(v)
    return np.array(sorted(set(only))), same


def numbers_in(s):
    """(value, format) of each number in a text; format = ("f", decimals) or ("e", mantissa decimals)"""
    out = []
    for m in re.finditer(r"[−\-+]?\d+(?:\.(\d+))?(?:[eE]([−\-+]?\d+))?", s):
        t = m.group(0).replace("−", "-")
        d = len(m.group(1) or "")
        out.append((float(t), ("e", d) if m.group(2) is not None else ("f", d)))
    return out


def shown(v, fmt):
    return float(("%." + str(fmt[1]) + "e") % v) if fmt[0] == "e" else round(v, fmt[1])


def run_checks(FN, CAP, docs, src, opts, report=None):
    errs = []
    infos, specs = {}, {}
    for f in FIGS:
        if f not in FN["figures"]:
            errs.append("E %s: figure missing in figure_numbers.json" % f)
            continue
        E, X, I = EXPECT[f](src)
        for letter, a in tags(f).items():
            E["tag|%s" % letter] = text(letter, -0.02, 1.2 if (f, letter) == ("fig_selection", "a") else 1.02, "axes")
        if f == "fig_e3_pairs":
            E["scale_note"] = text(I["scale_note"], 0.5, -0.02, "figure")
        if f == "fig_confirm":
            E["verdict_note"] = text(I["verdict_note"], 0.5, -0.04, "figure")
        infos[f] = I
        specs[f] = E
        els = FN["figures"][f]["elements"]
        # E: data elements = expected elements (exact structural gids only are exempt)
        drawn = {g for g in els if not STRUCTURAL.fullmatch(g)}
        for g in sorted(set(E) - drawn):
            errs.append("E %s %s: expected but not drawn" % (f, g))
        for g in sorted(drawn - set(E)):
            errs.append("E %s %s: drawn but not expected (unchecked data element)" % (f, g))
        for g in sorted(set(E) & drawn):
            cmp_el(f, g, E[g], els[g], errs)
        for e in I.get("cand_err", []):
            errs.append("P %s candidate: frozen rule recompute != %s" % (f, e))
        # M + X: structure, axes membership, limits, legends, ticks on x and y
        Xp = {}
        for a, labs in X.items():
            Xp[a] = labs if isinstance(labs, tuple) else (labs, list(range(len(labs))) if any(labs) else None)
        check_structure(f, els, E, Xp, I.get("Y", {}), I, errs)
        if f == "fig_e2_lr":
            titles = [els.get("axes|%d" % a, {}).get("title") for a in range(N_AXES[f]) if els.get("axes|%d" % a, {}).get("title")]
            if titles != I["titles"]:
                errs.append("E fig_e2_lr titles %r != %r" % (titles, I["titles"]))
        # N: every text with a digit is an expected text or a fixed label
        ok_texts = {s_["s"] for s_ in E.values() if s_["k"] == "text"} | FIXED_TEXT[f] | set(I.get("titles", [])) | NAMES
        ok_texts |= {I.get("scale_note", ""), I.get("verdict_note", "")} | I.get("texts", set())
        if f == "fig_e3_epipolar":
            ok_texts |= set(check_legend_texts(I))
        if f == "fig_cost":
            ok_texts |= {"%sE / %s" % (x, x) for x in ("H", "L", "S", "D")}
        for s_ in els.get("alltext", {}).get("texts", []):
            if re.search(r"\d", s_) and s_ not in ok_texts:
                errs.append("N %s: text with a number not checked: %r" % (f, s_))
    # T: no test file among the inputs of make_figures; no drawn number is a test-only number
    for p_ in list(FN.get("runs_read", [])) + list(FN.get("inputs_sha256", {})):
        if "sealed" in p_ or "test_" in Path(p_).name:
            errs.append("T inputs: figure inputs include a test file: %s" % p_)
    tv, same = test_leaves(src)
    wrong = {e.split(" ")[2].rstrip(":") for e in errs if e.startswith("E ") and len(e.split(" ")) > 2}
    coinc = []
    for f in FIGS:
        for g, el in FN["figures"].get(f, {}).get("elements", {}).items():
            spec = specs.get(f, {}).get(g)
            if STRUCTURAL.fullmatch(g):
                continue
            if el["type"] == "text":
                hit = [v for v, fm in numbers_in(el["text"]) if len(tv) and any(shown(t, fm) == v for t in tv)]
            else:
                xs, ys = coords(el, spec or {"k": "?"})
                vals = list(xs) + list(ys)
                hit = [v for v in vals if len(tv) and np.min(np.abs(tv - v)) <= 1e-12 * max(1.0, abs(v))]
            if not hit:
                continue
            if g in wrong or spec is None:
                errs.append("T %s %s: drawn number(s) %r equal test-only number(s) and differ from the val expectation" % (f, g, hit[:3]))
            elif el["type"] != "text":
                coinc.append("%s %s %r" % (f, g, hit[:2]))
    if report is not None:
        report.update(test_leaves_only=int(len(tv)), test_leaves_same_as_val=same, coincidences_equal_to_val_expectation=coinc)
    # runs drawn = runs read by the asserts
    if sorted(FN.get("runs_read", [])) != sorted(src.used):
        miss = sorted(set(src.used) - set(FN.get("runs_read", [])))
        more = sorted(set(FN.get("runs_read", [])) - set(src.used))
        errs.append("E runs_read: not read by make_figures %s; read but not expected %s" % (miss[:5], more[:5]))
    # captions
    for f in FIGS:
        if f not in CAP:
            errs.append("C %s caption-missing" % f)
            continue
        for lang in ("en", "zh"):
            if f in infos:
                check_caption(f, lang, CAP[f][lang], infos[f], errs)
    # tables
    try:
        check_tables(FN, infos, errs)
    except (KeyError, IndexError, TypeError) as e:
        errs.append("S table comparison could not run: %r" % (e,))
    if not opts.pre_docs:
        check_docs(CAP, errs, docs)
    check_png(FN, errs, opts.pre_sync)
    return errs


def check_legend_texts(I):
    return ["%s cameras (step %d): mean r %s px" % (lab, st["step"], fx(I["mr"][lab], 2)) for lab, st in I["ec"]["sets"].items()]


# ====================================================================================== negatives
def negatives(FN, CAP, docs, src):
    """(name, expected error prefix (check class + figure + gid / item), mutated FN, CAP, docs, src)"""
    out = []

    def mut(name, want, fn=None, cap=None, dc=None, sm=None):
        a, b, c = copy.deepcopy(FN), copy.deepcopy(CAP), copy.deepcopy(docs)
        s2 = src
        if fn:
            fn(a)
        if cap:
            cap(b)
        if dc:
            dc(c)
        if sm:
            s2 = copy.copy(src)
            s2.cand = copy.deepcopy(src.cand)
            s2.used = set()
            sm(s2)
        out.append((name, want, a, b, c, s2))

    E = lambda a, f, g: a["figures"][f]["elements"][g]

    def capr(f, lang, old, new):
        def h(b):
            assert b[f][lang].count(old) == 1, (f, lang, old)
            b[f][lang] = b[f][lang].replace(old, new)
        return h

    def shift(f, g, d):
        def h(a):
            e = E(a, f, g)
            if e["type"] == "points":
                e["xy"][0][1] += d
            elif e["type"] == "rect":
                e["h"] += d
            elif e["type"] == "line":
                e["y"] = [y + d for y in e["y"]]
        return h

    # E: values, runs, cells, snapshots, positions
    mut("change a point (fig_e2_lr P11 Rotation L5 H +0.01 dB)", "E fig_e2_lr p11|rot|H:", shift("fig_e2_lr", "p11|rot|H", 0.01))
    mut("change a bar (fig_cost HE training time +1 %)", "E fig_cost tw|HE:",
        lambda a: E(a, "fig_cost", "tw|HE").update(h=E(a, "fig_cost", "tw|HE")["h"] * 1.01))
    mut("change a seed point (fig_e1_cells fr1 Rotation L5 P11 k1)", "E fig_e1_cells seed|fr1|rot|P11:",
        lambda a: E(a, "fig_e1_cells", "seed|fr1|rot|P11")["xy"][1].__setitem__(1, E(a, "fig_e1_cells", "seed|fr1|rot|P11")["xy"][1][1] + 0.05))
    mut("drop a run: one seed of fr3 Translation L5 P01", "E fig_e1_cells seed|fr3|trans|P01:",
        lambda a: E(a, "fig_e1_cells", "seed|fr3|trans|P01")["xy"].pop())
    mut("drop a cell: fr1 Yaw L4 P10 mean", "E fig_e1_cells mean|fr1|yaw|P10:",
        lambda a: a["figures"]["fig_e1_cells"]["elements"].pop("mean|fr1|yaw|P10"))
    mut("drop a run: L curve on Translation L5", "E fig_e2_curves curve|trans|L|P01:",
        lambda a: [a["figures"]["fig_e2_curves"]["elements"].pop("curve|trans|L|%s" % q) for q in ("P01", "P11", "ate", "rot", "mv")])
    mut("drop a snapshot from a curve", "E fig_e2_curves curve|rot|H|P11:", lambda a: E(a, "fig_e2_curves", "curve|rot|H|P11")["y"].pop())
    mut("point at the wrong condition (fig_e3_pairs ΔATE Rotation L5 H drawn at Clean)", "E fig_e3_pairs pair|ate|rot|H:",
        lambda a: E(a, "fig_e3_pairs", "pair|ate|rot|H")["xy"][0].__setitem__(0, -0.24))

    def swap_hl(a):
        h, l_ = E(a, "fig_e3_pairs", "pair|ate|rot|H"), E(a, "fig_e3_pairs", "pair|ate|rot|L")
        h["xy"][0][0], l_["xy"][0][0] = l_["xy"][0][0], h["xy"][0][0]
    mut("H and L swapped within one condition (x offsets, fig_e3_pairs ΔATE Rotation L5)", "E fig_e3_pairs pair|ate|rot|H:", swap_hl)

    def swap_scene_bars(a):
        p_, q_ = E(a, "fig_e1_cells", "exp|fr1|rot"), E(a, "fig_e1_cells", "exp|fr3|rot")
        p_["x"], q_["x"] = q_["x"], p_["x"]
    mut("fr1/fr3 bars exchange their offsets (fig_e1_cells (c) Rotation L5)", "E fig_e1_cells exp|fr1|rot:", swap_scene_bars)
    mut("bar width changed (fig_confirm Rotation L5 fr1 k1)", "E fig_confirm conf|rot|fr1_k1:",
        lambda a: E(a, "fig_confirm", "conf|rot|fr1_k1").update(w=0.3))
    mut("fixed reference segment moved to the next condition (fig_e1_cells fr1 Clean P00)", "E fig_e1_cells fixedP00|fr1|clean:",
        lambda a: [q.__setitem__(0, q[0] + 1.0) for sg in E(a, "fig_e1_cells", "fixedP00|fr1|clean")["segs"] for q in sg])
    mut("rule-1 cell resized (fig_selection D Translation L5)", "E fig_selection ate_trans|D:",
        lambda a: E(a, "fig_selection", "ate_trans|D").update(w=0.5))
    mut("change a value text (fig_selection D Rotation L5 −0.785 → −0.758)", "E fig_selection p11|D|rot|value:",
        lambda a: E(a, "fig_selection", "p11|D|rot|value").update(text="−0.758"))
    mut("move a threshold line (fig_confirm Rotation L5 −0.2 → −0.25)", "E fig_confirm thr|rot:",
        lambda a: E(a, "fig_confirm", "thr|rot").update(y=[-0.25, -0.25]))
    mut("move a zero line (fig_confirm Rotation L5 0 → 0.05)", "E fig_confirm zero|rot:",
        lambda a: E(a, "fig_confirm", "zero|rot").update(y=[0.05, 0.05]))
    mut("change the R0b band", "E fig_confirm r0b_band:", lambda a: E(a, "fig_confirm", "r0b_band").update(h=E(a, "fig_confirm", "r0b_band")["h"] * 0.9))
    mut("change an epipolar residual bar (final, point 4)", "E fig_e3_epipolar r|final#3:",
        lambda a: E(a, "fig_e3_epipolar", "r|final#3").update(h=E(a, "fig_e3_epipolar", "r|final#3")["h"] * 1.05))
    mut("move an epipolar line (input, frame 110)", "E fig_e3_epipolar lines|110|input:",
        lambda a: E(a, "fig_e3_epipolar", "lines|110|input")["segs"][2][1].__setitem__(1, 300.0))
    mut("depth panel: another image (pixel hash)", "E fig_e3_epipolar depth_err|107:",
        lambda a: E(a, "fig_e3_epipolar", "depth_err|107").update(sha256_pixels="0" * 64))
    mut("depth panel: colour limits changed (0–1 m)", "E fig_e3_epipolar depth_err|107:",
        lambda a: E(a, "fig_e3_epipolar", "depth_err|107").update(clim=[0.0, 1.0]))
    mut("change the input-error line (fig_e2_lr ATE Translation L5)", "E fig_e2_lr dof_input|ate|trans:", shift("fig_e2_lr", "dof_input|ate|trans", 0.1))
    mut("change a negative-control point (fig_e1_cells so3hi fr1 k0 → 0.03 dB)", "E fig_e1_cells ctrl|so3hi|fr1|k0:",
        lambda a: E(a, "fig_e1_cells", "ctrl|so3hi|fr1|k0")["xy"][0].__setitem__(1, 0.03))
    mut("an extra data element nobody checks", "E fig_cost tw|EXTRA:", lambda a: a["figures"]["fig_cost"]["elements"].__setitem__(
        "tw|EXTRA", {"type": "rect", "x": 10, "y": 0, "w": 0.6, "h": 9.9, "face": "#000000", "hatch": "", "alpha": None, "ax": 0}))
    mut("extra data element named like a structural record (axes_payload)", "E fig_cost axes_payload:",
        lambda a: a["figures"]["fig_cost"]["elements"].__setitem__(
            "axes_payload", {"type": "points", "xy": [[1.0, 5.0]], "edge": "#000000", "face": "#000000", "marker": "o", "ax": 0}))
    # M / X: structure
    mut("swap categorical x labels (fig_confirm)", "X fig_confirm xticks|0:", lambda a: E(a, "fig_confirm", "xticks|0")["labels"].reverse())
    mut("reverse the method rows (fig_selection y labels)", "X fig_selection yticks|0:", lambda a: E(a, "fig_selection", "yticks|0")["labels"].reverse())
    mut("element drawn in the other scene's axes (fig_e1_cells fr1 Clean P11 mean in (b))", "M fig_e1_cells mean|fr1|clean|P11:",
        lambda a: E(a, "fig_e1_cells", "mean|fr1|clean|P11").update(ax=1))
    mut("value outside the axes limits (fig_e2_lr ATE y-limit cut to 3 cm)", "M fig_e2_lr ate|rot|",
        lambda a: E(a, "fig_e2_lr", "axes|1").update(ylim=[0.0, 3.0]))
    mut("axis scale changed (fig_e3_epipolar residuals linear)", "M fig_e3_epipolar axes|2:",
        lambda a: E(a, "fig_e3_epipolar", "axes|2").update(yscale="linear"))
    mut("legend entry changed (fig_confirm)", "M fig_confirm legends:",
        lambda a: E(a, "fig_confirm", "legend|0")["labels"].__setitem__(0, "rule not met"))
    mut("numeric tick label changed (fig_e2_lr ATE axis, one y label)", "X fig_e2_lr yticks|1:",
        lambda a: E(a, "fig_e2_lr", "yticks|1")["labels"].__setitem__(2, "9"))
    mut("tick record removed (fig_e2_lr yticks|1)", "M fig_e2_lr structure:",
        lambda a: a["figures"]["fig_e2_lr"]["elements"].pop("yticks|1"))
    mut("autoscaled axis range inflated (fig_e3_pairs ΔP11 y ×3)", "M fig_e3_pairs axes|0: ylim",
        lambda a: E(a, "fig_e3_pairs", "axes|0").update(ylim=[E(a, "fig_e3_pairs", "axes|0")["ylim"][0] * 3, E(a, "fig_e3_pairs", "axes|0")["ylim"][1] * 3]))
    mut("fixed axis range changed (fig_cost (d) y up to 90 %)", "M fig_cost axes|3: ylim",
        lambda a: E(a, "fig_cost", "axes|3").update(ylim=[-20.0, 90.0]))
    mut("PSNR axis floor of the curves moved (fig_e2_curves P11, rotation row, 9 -> 8 dB; s09)",
        "M fig_e2_curves axes|1: PSNR axis floor",
        lambda a: E(a, "fig_e2_curves", "axes|1").update(ylim=[8.0, E(a, "fig_e2_curves", "axes|1")["ylim"][1]]))
    mut("value label moved to another row (fig_selection D Rotation L5 → HE row)", "E fig_selection p11|D|rot|value:",
        lambda a: E(a, "fig_selection", "p11|D|rot|value").update(y=E(a, "fig_selection", "p11|D|rot|value")["y"] + 1))
    mut("value label in axes coordinates instead of data (fig_confirm)", "E fig_confirm conf_value|rot|fr1_k1:",
        lambda a: E(a, "fig_confirm", "conf_value|rot|fr1_k1").update(coords="axes"))
    mut("threshold line shortened (fig_confirm Rotation L5)", "E fig_confirm thr|rot:",
        lambda a: E(a, "fig_confirm", "thr|rot").update(x=[0.0, 0.5]))
    mut("band narrowed (fig_e3_pairs ±0.2 cm)", "E fig_e3_pairs band02:", lambda a: E(a, "fig_e3_pairs", "band02").update(w=0.5))
    # P: pass/fail encoding and the frozen rules
    mut("not-confirmed pair drawn as passing (fig_confirm Rotation L5 fr1 k2)", "P fig_confirm conf|rot|fr1_k2:",
        lambda a: E(a, "fig_confirm", "conf|rot|fr1_k2").update(face=PASS_C, hatch=""))

    def note_confirmed(a):
        el = E(a, "fig_confirm", "verdict_note")
        el["text"] = el["text"].replace("not confirmed", "confirmed")
    mut("verdict note says confirmed", "E fig_confirm verdict_note: text", note_confirmed)
    mut("figure note moved (fig_e3_pairs scale note up to y 0.5)", "E fig_e3_pairs scale_note: text at",
        lambda a: E(a, "fig_e3_pairs", "scale_note").update(y=0.5))

    def swap_ylabels(a):
        e0, e1 = E(a, "fig_e3_pairs", "axes|0"), E(a, "fig_e3_pairs", "axes|1")
        e0["ylabel"], e1["ylabel"] = e1["ylabel"], e0["ylabel"]
    mut("y labels swapped between two panels (fig_e3_pairs ΔP11 ↔ ΔATE)", "M fig_e3_pairs axes|0: labels/title", swap_ylabels)
    mut("y label removed (fig_cost (b) VRAM)", "M fig_cost axes|1: labels/title", lambda a: E(a, "fig_cost", "axes|1").update(ylabel=""))

    def swap_tags(a):
        t0, t1 = E(a, "fig_confirm", "tag|a"), E(a, "fig_confirm", "tag|b")
        t0["ax"], t1["ax"] = t1["ax"], t0["ax"]
    mut("panel tags swapped between axes (fig_confirm a ↔ b)", "M fig_confirm tag|a:", swap_tags)
    mut("y axis inverted (fig_confirm (a))", "M fig_confirm axes|0: direction",
        lambda a: E(a, "fig_confirm", "axes|0").update(ylim=E(a, "fig_confirm", "axes|0")["ylim"][::-1]))
    mut("image y axis not inverted (fig_e3_epipolar (a) upside down)", "M fig_e3_epipolar axes|0: direction",
        lambda a: E(a, "fig_e3_epipolar", "axes|0").update(ylim=sorted(E(a, "fig_e3_epipolar", "axes|0")["ylim"])))
    mut("middle axes record removed (fig_e2_lr axes|5)", "M fig_e2_lr axes|5: axes record missing",
        lambda a: a["figures"]["fig_e2_lr"]["elements"].pop("axes|5"))
    mut("alltext record removed (fig_cost)", "M fig_cost structure:", lambda a: a["figures"]["fig_cost"]["elements"].pop("alltext"))
    mut("failing rule-1 item drawn as pass (fig_selection L Rotation L5)", "P fig_selection p11|L|rot:",
        lambda a: E(a, "fig_selection", "p11|L|rot").update(face=PASS_BG, hatch=""))
    mut("candidate.json limit corrupted, flags unchanged (D Translation L5 limit 0.2 → 0.25)", "P fig_selection candidate:",
        sm=lambda s2: s2.cand["result"]["rule1"]["D"]["ate_trans"].update(limit=0.25))
    mut("candidate.json Clean limit corrupted (L −0.1 → −0.2)", "P fig_selection candidate:",
        sm=lambda s2: s2.cand["result"]["rule1"]["L"]["p11_clean"].update(limit=-0.2))
    # N
    mut("extra figure text with an unchecked number (fig_e3_epipolar legend)", "N fig_e3_epipolar:",
        lambda a: E(a, "fig_e3_epipolar", "alltext")["texts"].append("final cameras (step 30000): mean r 9.99 px"))
    # C: captions = template
    T_ = "template:"
    mut("caption number EN (fig_confirm −0.023 → −0.032)", "C fig_confirm en " + T_, cap=capr("fig_confirm", "en", "fr1 k2 (−0.023 cm)", "fr1 k2 (−0.032 cm)"))
    mut("caption number ZH (fig_cost +8.8 % → +8.6 %)", "C fig_cost zh " + T_, cap=capr("fig_cost", "zh", "fr3 +8.8 %", "fr3 +8.6 %"))
    mut("caption count (fig_e3_epipolar 75 inliers → 76)", "C fig_e3_epipolar en " + T_, cap=capr("fig_e3_epipolar", "en", "of its 75 inliers", "of its 76 inliers"))
    mut("added unchecked number (fig_e2_lr)", "C fig_e2_lr en " + T_, cap=lambda b: b["fig_e2_lr"].update(en=b["fig_e2_lr"]["en"] + " P11 rises by 3.17 dB."))
    mut("rule-1 thresholds swapped in the caption (−0.2 / −0.1)", "C fig_selection en " + T_,
        cap=capr("fig_selection", "en", "(limit −0.2 dB, Clean −0.1 dB)", "(limit −0.1 dB, Clean −0.2 dB)"))
    mut("structural numbers swapped (2 scenes × 6 conditions → 6 × 2)", "C fig_e1_cells en " + T_,
        cap=capr("fig_e1_cells", "en", "2 scenes × 6 conditions", "6 scenes × 2 conditions"))
    mut("epipolar seed 0 → 1 (caption)", "C fig_e3_epipolar en " + T_, cap=capr("fig_e3_epipolar", "en", "with seed 0.", "with seed 1."))
    mut("number inside inline code", "C fig_cost en " + T_, cap=capr("fig_cost", "en", "(`fig_cost`)", "(`fig_cost`, `9.99`)"))
    mut("letter-prefixed number", "C fig_cost en " + T_, cap=lambda b: b["fig_cost"].update(en=b["fig_cost"]["en"] + " x9.99"))
    mut("sign dropped (fig_e3_pairs −0.621 → 0.621)", "C fig_e3_pairs en " + T_, cap=capr("fig_e3_pairs", "en", "HE − H −0.621 cm", "HE − H 0.621 cm"))
    mut("caption claims confirmed (fig_confirm)", "C fig_confirm en " + T_,
        cap=capr("fig_confirm", "en", "so the verdict is not confirmed", "so the verdict is confirmed"))
    mut("negated claim that keeps the phrase (fig_selection)", "C fig_selection en " + T_,
        cap=capr("fig_selection", "en", "Only HE passes rule 1", "It is false that Only HE passes rule 1"))
    mut("claim false for a row (fig_e1_cells adds Exposure L5)", "C fig_e1_cells en " + T_,
        cap=capr("fig_e1_cells", "en", "Clean, Scale L4 and Yaw L4", "Clean, Scale L4, Yaw L4 and Exp L5"))
    mut("caption missing (fig_cost)", "C fig_cost caption-missing", cap=lambda b: b.pop("fig_cost"))
    # T: test numbers
    S0 = src

    def test_only(rel):
        tv, vv = flat(json.loads((O / rel / "sealed_v2" / "test_summary.json").read_text())), flat(S0.S(rel))
        return {k: v for k, v in tv.items() if not (k in vv and vv[k] == v)}

    rel = S0.T.scr[("clean", "H")]
    to = test_only(rel)
    mut("a test value as a point (fig_e2_lr P11 Clean H = its test P11)", "T fig_e2_lr p11|clean|H:",
        lambda a: E(a, "fig_e2_lr", "p11|clean|H")["xy"][0].__setitem__(1, to["/P11/psnr"]))
    small = []
    for rel2 in sorted(S0.T.e1.values()):
        if (O / rel2 / "sealed_v2" / "test_summary.json").exists():
            small += sorted((abs(v), "%s %s" % (rel2, k), v) for k, v in test_only(rel2).items() if 0 < abs(v) < 1e-3)
        if small:
            break
    assert small, "no test-only value below 1e-3 in the E1 runs"
    mut("a test value below 1e-3 (fig_e1_cells control point = %s)" % small[0][1], "T fig_e1_cells ctrl|fixed|fr1|k0:",
        lambda a: E(a, "fig_e1_cells", "ctrl|fixed|fr1|k0")["xy"][0].__setitem__(1, small[0][2]))
    def find(lo, hi):
        for rel2 in sorted(S0.used):
            if (O / rel2 / "sealed_v2" / "test_summary.json").exists():
                c_ = sorted((v, "%s %s" % (rel2, k)) for k, v in test_only(rel2).items() if lo < v < hi)
                if c_:
                    return c_[0]
        raise AssertionError("no test-only value in (%r, %r)" % (lo, hi))

    big = find(1, 13)
    mut("a test value as a bar bottom (fig_cost conf_cache fr1 bottom = %s)" % big[1], "T fig_cost conf_cache|fr1:",
        lambda a: E(a, "fig_cost", "conf_cache|fr1").update(y=big[0]))
    rng = find(5, 15)
    mut("a test value as a range end (fig_cost tw_range H = %s)" % rng[1], "T fig_cost tw_range|H:",
        lambda a: E(a, "fig_cost", "tw_range|H")["segs"][0][1].__setitem__(1, rng[0]))
    mut("a test value in a value text (fig_selection L Clean = test ΔP11 rounded)", "T fig_selection p11|L|clean|value:",
        lambda a: E(a, "fig_selection", "p11|L|clean|value").update(text=fx(to["/P11/psnr"], 3, True)))
    sm_ = small[0][2]
    mut("a test value in scientific notation in a text (fig_e1_cells recompute label = %s)" % small[0][1], "T fig_e1_cells recompute_label:",
        lambda a: E(a, "fig_e1_cells", "recompute_label").update(
            text=re.sub(r"= [0-9.]+e[−\-+]?\d+ dB", "= %s dB" % ("%.1e" % sm_), E(a, "fig_e1_cells", "recompute_label")["text"], count=1)))
    mut("a test file among the figure inputs", "T inputs:",
        lambda a: a["runs_read"].append("fr1/runs/fr1_clean_k0_H/sealed_v2/test_summary.json"))
    # F
    mut("png sha256 changed in figure_numbers.json", "F fig_cost:", lambda a: a["figures"]["fig_cost"].update(sha256="0" * 64))
    if docs:
        mut("doc caption number changed (EN draft, fig_selection +0.231 → +0.213)", "D s09_results_en.md fig_selection:",
            dc=lambda c: c["en"].__setitem__(0, (c["en"][0][0], one(c["en"][0][1], "narrowly (+0.231 and", "narrowly (+0.213 and"))))
        mut("doc figure block missing (ZH, fig_e2_curves)", "D EXPERIMENT_RESULTS.md order:",
            dc=lambda c: c["zh"].__setitem__(0, (c["zh"][0][0], re.sub(r"\n<!-- fig:fig_e2_curves -->.*?<!-- /fig -->\n", "\n", c["zh"][0][1], flags=re.S))))
        mut("doc figure in the wrong section (EN mirror, fig_cost moved to the end of §2)", "D results.md fig_cost: not in section",
            dc=lambda c: c["en"].__setitem__(1, (c["en"][1][0], move_block(c["en"][1][1], "fig_cost", 2))))
        mut("doc figure not at the section end (EN draft, fig_e1_cells before §2's last paragraph)", "D s09_results_en.md fig_e1_cells: not at the end",
            dc=lambda c: c["en"].__setitem__(0, (c["en"][0][0], move_up(c["en"][0][1], "fig_e1_cells"))))
        mut("doc figure inside a table (ZH, fig_confirm between two table rows)", "D EXPERIMENT_RESULTS.md fig_confirm: not at the end",
            dc=lambda c: c["zh"].__setitem__(0, (c["zh"][0][0], into_table(c["zh"][0][1], "fig_confirm", 5))))
        mut("two figures in the wrong order (ZH, §3)", "D EXPERIMENT_RESULTS.md order:",
            dc=lambda c: c["zh"].__setitem__(0, (c["zh"][0][0], swap_blocks(c["zh"][0][1], "fig_e2_lr", "fig_e2_curves"))))
    return out


def one(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def move_up(text, f):
    """move the block of f above the last paragraph before it"""
    m = re.search(r"\n<!-- fig:%s -->.*?<!-- /fig -->\n" % f, text, re.S)
    t = text[:m.start()] + "\n" + text[m.end():]
    k = t.rfind("\n\n", 0, m.start() - 1)
    return t[:k] + "\n" + m.group(0) + t[k:]


def into_table(text, f, sec):
    m = re.search(r"\n<!-- fig:%s -->.*?<!-- /fig -->\n" % f, text, re.S)
    t = text[:m.start()] + "\n" + text[m.end():]
    a = t.find("\n## %d." % sec)
    b = t.find("\n## %d." % (sec + 1))
    rows = [r for r in re.finditer(r"\n\|[^\n]*\|(?=\n\|)", t[a:b])]
    k = a + rows[len(rows) // 2].end()
    return t[:k] + m.group(0).rstrip("\n") + t[k:]


def swap_blocks(text, f, g):
    mf = re.search(r"<!-- fig:%s -->.*?<!-- /fig -->" % f, text, re.S)
    mg = re.search(r"<!-- fig:%s -->.*?<!-- /fig -->" % g, text, re.S)
    a, b = sorted([mf, mg], key=lambda m: m.start())
    return text[:a.start()] + b.group(0) + text[a.end():b.start()] + a.group(0) + text[b.end():]


def dump_guard_negative():
    """make_figures.dump must refuse a data artist without a gid (else it would be drawn but never checked)"""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(HERE))
    import make_figures as MF
    out = []
    for case in ("axes", "colorbar"):
        fig, ax = plt.subplots()
        im = ax.imshow(np.arange(4.0).reshape(2, 2), gid="img|0")
        cb = fig.colorbar(im, ax=ax)
        if case == "axes":
            ax.scatter([0.5], [0.5])            # no gid, data axes
        else:
            cb.ax.plot([0, 1], [1, 2])          # no gid, on the colour-bar axes
        try:
            MF.dump(fig)
            out.append("dump() accepted an artist without gid (%s)" % case)
        except AssertionError as e:
            out.append("G dump: %s: %s" % (case, e))
        plt.close(fig)
    return out


def move_block(text, f, sec):
    m = re.search(r"<!-- fig:%s -->.*?<!-- /fig -->\n?" % f, text, re.S)
    if not m:
        return text
    t = text[:m.start()] + text[m.end():]
    i = t.find("\n## %d." % (sec + 1))
    return t[:i] + "\n" + m.group(0) + t[i:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--negative", action="store_true")
    ap.add_argument("--pre-docs", action="store_true", help="skip D (docs not written yet)")
    ap.add_argument("--pre-sync", action="store_true", help="skip the mirror part of F (figures not on tool yet)")
    opts = ap.parse_args()
    note(FN_PATH)
    note(CAP_PATH)
    FN = json.loads(FN_PATH.read_text())
    CAP = json.loads(CAP_PATH.read_text())
    docs = {}
    if not opts.pre_docs:
        for lang, paths in DOC_PATHS.items():
            docs[lang] = []
            for p in paths:
                note(p)
                docs[lang].append((p, p.read_text()))
    src = Src()
    if not opts.negative:
        rep = {}
        errs = run_checks(FN, CAP, docs, src, opts, rep)
        res = {"step": "s09", "stamp": rc.run_stamp(), "result": "PASS" if not errs else "FAIL", "n_errors": len(errs), "errors": errs, "t_scan": rep,
               "figures": {f: {"png": FN["figures"][f]["png"], "sha256": FN["figures"][f]["sha256"],
                               "n_elements": FN["figures"][f]["n_elements"]} for f in FIGS if f in FN["figures"]},
               "options": vars(opts), "files_read_sha256": dict(sorted(READ.items())),
               "checker_only_test_files_read_sha256": dict(sorted(READ_TEST.items()))}
        out = rc.RL / "FIGURE_ASSERTS.json"
        out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
        print("FIGURE_ASSERTS %s (%d errors) -> %s" % (res["result"], len(errs), out.relative_to(ROOT)))
        for e in errs[:40]:
            print("  " + e)
        sys.exit(0 if not errs else 1)
    base = run_checks(FN, CAP, docs, src, opts)
    if base:
        print("the unmutated figures do not pass; fix them first:")
        for e in base[:20]:
            print("  " + e)
        sys.exit(2)
    rows = []
    for name, want, a, b, c, s2 in negatives(FN, CAP, docs, src):
        errs = run_checks(a, b, c, s2, opts)
        hit = [e for e in errs if e.startswith(want)]
        rows.append({"mutation": name, "expected_error": want, "detected": bool(hit), "n_errors": len(errs),
                     "first_expected": (hit or [""])[0], "others": [e for e in errs if not e.startswith(want)][:5]})
        print("%-4s %-90s %s" % ("ok" if hit else "MISS", name, (hit or errs or ["-"])[0][:110]))
    for case, g in zip(("axes", "colorbar"), dump_guard_negative()):
        rows.append({"mutation": "a data artist without gid in make_figures.dump (fixture figure, %s)" % case,
                     "expected_error": "G dump: %s:" % case, "detected": g.startswith("G dump: %s:" % case), "n_errors": 1,
                     "first_expected": g, "others": []})
        print("%-4s %-90s %s" % ("ok" if rows[-1]["detected"] else "MISS", rows[-1]["mutation"], g[:110]))
    det = sum(r["detected"] for r in rows)
    res = {"step": "s09", "stamp": rc.run_stamp(), "result": "PASS" if det == len(rows) else "FAIL", "detected": det, "total": len(rows), "rows": rows,
           "options": vars(opts), "files_read_sha256": dict(sorted(READ.items())),
           "checker_only_test_files_read_sha256": dict(sorted(READ_TEST.items()))}
    out = rc.RL / "FIGURE_ASSERTS_negative.json"
    out.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print("FIGURE_ASSERTS negatives %d/%d detected -> %s" % (det, len(rows), out.relative_to(ROOT)))
    sys.exit(0 if det == len(rows) else 1)


if __name__ == "__main__":
    main()
