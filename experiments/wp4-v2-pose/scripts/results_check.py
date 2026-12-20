#!/usr/bin/env python3
"""s07 number check of the WP4 v2 results doc, English and Chinese (local, read-only, CPU, stdlib only).

    python3 scripts/results_check.py --emit       -> refine-logs/orchestration/s07_tables.md (every checked table, EN + ZH)
    python3 scripts/results_check.py              -> refine-logs/RESULTS_CHECK.json          (exit 1 on any failure)
    python3 scripts/results_check.py --negative   -> refine-logs/RESULTS_CHECK_negative.json (exit 1 if a mutation is missed)

Docs: remote-mirror/docs/results.md (EN, synced from tool wp4v2/docs/results.md; its draft
refine-logs/orchestration/s07_results_en.md must be byte-identical) and refine-logs/EXPERIMENT_RESULTS.md (ZH).

Every table value is computed here from the run files in remote-mirror/outputs/ (= tool wp4v2/outputs/), independently of
scripts/s04_interim_table.py, s05_tables.py, s06_tables.py and s06t_tables.py:
  - run index: plan.tsv (id, run_rel, out_dir; CAND -> candidate.json's candidate), status: formal_log.tsv;
  - val: <run>/eval_v2/val_summary.json (four cells, trajectory, coverage), <run>/eval_v2/val_record.json
    (trajectory_exports = camera exports at 0/3000/9000/18000/30000 steps, checks), <run>/eval_v2_snap/step-N/val_summary.json
    (curve runs), <run>/cost.json, <run>/run_meta.json, <run>/v2rec/epi_log.tsv;
  - test: <run>/sealed_v2/test_summary.json (report only);
  - decisions: candidate.json, verdict.json, e1_checks.json, lambda.json, lambda/lambda_calib.json, match_cache/index.json +
    <key>/meta.json + inspect_check.json, checks/{R0,R0b_T0xx,s06_repro,s06_common_depth,K2,K3,K23_acceptance}.json,
    test/pre_test_hashes.json, test/pre_test_extra_hashes.json;
  - new in s07: remote-mirror/logs/env/s07_common_depth.json (scripts/s07_depth.py on tool: common-support depth of the
    screening pairs, with the bundle's robust3dgs.v2.geometry.common_support_depth).
The selection (plan §3.4) and the verdict (§3.5) are recomputed from the summaries and must equal candidate.json /
verdict.json (every intermediate value within 1e-9).

Checks per doc:
  1. tables marked <!-- check:NAME -->: header and every row and cell equal to the emitted table (same rounding, sign strict);
  2. prose numbers: every number outside tables, inline code, HTML comments, dates, times and versions must be a value of a
     checked table of the same "## " section (any rounding to fewer decimals; a signed token must match the signed value, an
     unsigned token the absolute value), or a listed fact (computed from the files above, or a string that occurs verbatim
     in the named report file); unsigned integers <= 10 are structural;
  3. claims: Q4 outcome (candidate, verdict, failing pairs, cost label) as in candidate.json / verdict.json; no affirmative
     "confirmed"; sentences on true scale, cross-scene gains of HE, exposure-as-pose gain and test re-selection must carry a
     negation;
  4. required statements: one per deviation / event of the brief (item 8), the test-once statement, rule 5, the limitations.
"""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics as stt
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
O = ROOT / "remote-mirror" / "outputs"
LOGS = ROOT / "remote-mirror" / "logs"
RL = ROOT / "refine-logs"
DOCS = {"en": ROOT / "remote-mirror" / "docs" / "results.md", "zh": RL / "EXPERIMENT_RESULTS.md"}
EN_DRAFT = RL / "orchestration" / "s09_results_en.md"   # s09: s08 draft + audit wording fixes (s08 draft kept as history)

SCENES = ("fr1", "fr3")
CONDS = ["clean", "rot", "trans", "scale", "yaw", "exp"]
CORE = CONDS[:5]
BASE = {"clean": ("fr1_clean", "fr3_clean"), "rot": ("fr1_pose_rot_7p34deg", "fr3_pose_rot_4p44deg"),
        "trans": ("fr1_pose_trans_7p46cm", "fr3_pose_trans_12p6cm"), "scale": ("fr1_drift_scale_1p62pct", "fr3_drift_scale_1p15pct"),
        "yaw": ("fr1_drift_yaw_0p165degpm", "fr3_drift_yaw_0p0981degpm"), "exp": ("fr1_exposure_1p27ev", "fr3_exposure_1p19ev")}
LABEL = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "scale": "Scale L4", "yaw": "Yaw L4",
         "exp": "Exposure L5"}
SCR = ["H", "L", "S", "D", "HE", "LE", "SE", "DE"]
DOF = ["DOFrot", "DOFtrans"]
E1M = {"so3hi_exp_linear": "H(r1)", "fixed": "fixed(WP2)", "exp_linear": "exp_linear(r1)", "so3hi": "so3hi(r1)"}
D6 = {"clean": "clean", "rot": "rot", "trans": "trans", "scale": "scale", "yaw": "yaw", "exp": "exposure"}
STEPS = [0, 3000, 9000, 18000, 30000]
ZH_WORDS = {"yes": "是", "no": "否", "pass": "通过", "fail": "不通过", "closer": "更近", "apart": "更远",
            "global P01": "全局 P01", "local P11": "局部 P11", "both": "两场景"}


def J(p):
    with open(p) as f:
        return json.load(f)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run_stamp():
    """s09 (A13): when and by which checker code a JSON receipt was written"""
    import datetime
    here = Path(__file__).resolve().parent
    return {"written_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "checker_sha256": {n: sha256(here / n) for n in ("results_check.py", "figure_asserts.py", "make_figures.py")
                               if (here / n).exists()}}


def mean(x):
    x = list(x)
    return sum(x) / len(x)


def fx(v, d, sign=False):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    s = ("%+." if sign else "%.") + str(d) + "f"
    return s % v


class Fail(Exception):
    pass


def need(ok, what):
    if not ok:
        raise Fail(what)


# ====================================================================================== data
class Truth:
    def __init__(self):
        self.plan = list(csv.DictReader(open(O / "plan.tsv"), delimiter="\t"))
        self.cand = J(O / "candidate.json")
        self.C = self.cand["result"]["candidate"]
        self.verdict = J(O / "verdict.json")
        self.byid = {r["id"]: r for r in self.plan}
        self.status = {}
        for row in csv.reader(open(O / "formal_log.tsv"), delimiter="\t"):
            if len(row) >= 4:
                self.status.setdefault(row[2], []).append(row[3])
                self.step = getattr(self, "step", {})
                self.step.setdefault(row[2], []).append(row[1])
        self.depth7 = J(LOGS / "env" / "s07_common_depth.json")
        self.depth6 = J(O / "checks" / "s06_common_depth.json")
        self.load_runs()

    # ---------- run index
    def rel(self, r):
        rr = r["run_rel"] or r["out_dir"].rsplit("/eval_v2", 1)[0]
        return rr.replace("CAND-noE", "XX").replace("CAND", self.C)

    def load_runs(self):
        self.scr, self.e1, self.conf = {}, {}, {}
        self.ids = {}
        for r in self.plan:
            if r["action"] not in ("train", "rescore") or r["exp"] in ("smoke", "lambda", "conf-pair"):
                continue
            rel = self.rel(r)
            m = r["method"].replace("CAND", self.C)
            sc = r["scene"]
            c = next(c for c in CONDS if r["cond_base"] == BASE[c][SCENES.index(sc)])
            k = int(r["k"])
            if r["exp"] in ("screen", "min8", "dof"):
                self.scr[(c, m)] = rel
            elif r["exp"] in ("exp1", "exp1-negctl"):
                mm = {"H(r1)": "so3hi_exp_linear", "fixed(WP2)": "fixed", "exp_linear(r1)": "exp_linear",
                      "so3hi(r1)": "so3hi"}[m]
                self.e1[(sc, c, k, mm)] = rel
            elif r["exp"] == "conf":
                self.conf[(sc, c, k, m)] = rel
            self.ids[rel] = r["id"]
            need(self.status.get(r["id"], [None])[-1] == "ok", "run %s: last formal_log status is not ok" % r["id"])
        need(len(self.scr) == 44, "screening runs %d != 44" % len(self.scr))
        need(len(self.e1) == 56, "E1 models %d != 56" % len(self.e1))
        need(len(self.conf) == 72, "confirmation runs %d != 72" % len(self.conf))

    def S(self, rel):
        return J(O / rel / "eval_v2" / "val_summary.json")

    def R(self, rel):
        return J(O / rel / "eval_v2" / "val_record.json")

    def T(self, rel):
        return J(O / rel / "sealed_v2" / "test_summary.json")

    def cost(self, rel):
        return J(O / rel / "cost.json")

    def meta(self, rel):
        return J(O / rel / "run_meta.json")

    def snap(self, rel, step):
        if step == 30000:
            return self.S(rel)
        return J(O / rel / "eval_v2_snap" / ("step-%06d" % step) / "val_summary.json")

    def exports(self, rel):
        return self.R(rel)["trajectory_exports"]

    def epi(self, rel):
        rows = list(csv.DictReader(open(O / rel / "v2rec" / "epi_log.tsv"), delimiter="\t"))
        return {int(r["step"]): r for r in rows}

    def dpair7(self, c, a, b):
        return self.depth7["pairs"]["%s|%s|%s" % (c, a, b)]


# ====================================================================================== tables
class Tables:
    """name -> {"h": {"en": [...], "zh": [...]}, "rows": [[str]]}; facts: token -> source"""

    def __init__(self, T: Truth):
        self.T = T
        self.t = {}
        self.facts = {}           # token -> [(source note, window regex, pre regex, post regex)]
        self.rfacts = []          # (token, file) : token occurs in file
        self.build()

    def add(self, name, h_en, h_zh, rows):
        need(len(h_en) == len(h_zh), "header length %s" % name)
        for r in rows:
            need(len(r) == len(h_en), "row length %s %s" % (name, r))
        self.t[name] = {"h": {"en": h_en, "zh": h_zh}, "rows": rows}

    def fact(self, tok, src, ctx=None, pre=None, post=None, sec=None):
        """a prose number allowed outside its section's tables: only where every given condition holds — ctx matches the
        text around it (60 chars before, 30 after), pre the 25 chars before it, post the 25 chars after it."""
        need(ctx or pre or post, "fact %s without context" % tok)
        self.facts.setdefault(tok.replace("−", "-"), []).append((src, ctx, pre, post, sec))

    def rfact(self, tok, rel):
        self.rfacts.append((tok, rel))

    # ------------------------------------------------------------------ build all
    def build(self):
        self.b_e1()
        self.b_e2()
        self.b_e3()
        self.b_sel()
        self.b_conf()
        self.b_test()
        self.b_repro()
        self.b_cost()
        self.b_facts()

    # ------------------------------------------------------------------ experiment 1
    def b_e1(self):
        T = self.T
        rows = []
        for sc in SCENES:
            for c in CONDS:
                for k in (0, 1):
                    rel = T.e1[(sc, c, k, "so3hi_exp_linear")]
                    s = T.S(rel)
                    rows.append([T.ids[rel], sc, LABEL[c], "k%d" % k] + [fx(s[p]["psnr"], 2) for p in ("P00", "P01", "P10", "P11")]
                                + [fx(s["trajectory"]["ate_cm"], 2)])
        self.add("e1_h", ["ID", "Scene", "Condition", "Seed", "P00", "P01", "P10", "P11", "ATE (cm)"],
                 ["ID", "场景", "条件", "种子", "P00", "P01", "P10", "P11", "ATE（cm）"], rows)
        rows = []
        for sc in SCENES:
            for c in CONDS:
                for k in (0, 1):
                    rel = T.e1[(sc, c, k, "fixed")]
                    s = T.S(rel)
                    rows.append([T.ids[rel], sc, LABEL[c], "k%d" % k, fx(s["P00"]["psnr"], 2), fx(s["P10"]["psnr"], 2),
                                 fx(s["psnr_differences"]["P10-P00"], 2, True), fx(s["trajectory"]["ate_cm"], 2)])
        self.add("e1_fixed", ["ID", "Scene", "Condition", "Seed", "P00 = P01", "P10 = P11", "P10 − P00", "ATE (cm)"],
                 ["ID", "场景", "条件", "种子", "P00 = P01", "P10 = P11", "P10 − P00", "ATE（cm）"], rows)
        # differences, aggregated: seed mean per scene, then scene mean (E1-9)
        keys = [("P01-P00", "P01-P00"), ("P11-P01", "P11-P01"), ("P10-P00", "P10-P00")]
        rows = []
        self.e1agg = {}
        for c in CONDS:
            per = {}
            for sc in SCENES:
                v = {}
                for k in (0, 1):
                    h = T.S(T.e1[(sc, c, k, "so3hi_exp_linear")])
                    f = T.S(T.e1[(sc, c, k, "fixed")])
                    d = h["psnr_differences"]
                    x = {"a": d["P01-P00"], "b": d["P11-P01"], "c": d["P10-P00"], "i": h["interaction"],
                         "e16": d["P11-P01"] - f["psnr_differences"]["P11-P01"], "f": f["psnr_differences"]["P10-P00"],
                         "g01": h["P01"]["psnr"] - f["P00"]["psnr"], "g11": h["P11"]["psnr"] - f["P11"]["psnr"]}
                    for kk, vv in x.items():
                        v.setdefault(kk, []).append(vv)
                per[sc] = {kk: mean(vv) for kk, vv in v.items()}
            per["both"] = {kk: mean(per[sc][kk] for sc in SCENES) for kk in per["fr1"]}
            self.e1agg[c] = per
            for sc in ("fr1", "fr3", "both"):
                p = per[sc]
                rows.append([LABEL[c], sc, fx(p["a"], 2, True), fx(p["b"], 2, True), fx(p["c"], 2, True), fx(p["i"], 2, True),
                             fx(p["e16"], 2, True), fx(p["f"], 2, True), fx(p["g01"], 2, True), fx(p["g11"], 2, True)])
        self.add("e1_diff", ["Condition", "Scene", "P01 − P00 (exposure, global pose)", "P11 − P01 (registration, with exposure)",
                             "P10 − P00 (registration, neutral)", "Interaction", "(P11 − P01)_H − (P11 − P01)_fixed",
                             "fixed P10 − P00", "H P01 − fixed P00", "H P11 − fixed P11"],
                 ["条件", "场景", "P01 − P00（曝光，全局位姿）", "P11 − P01（配准，带曝光）", "P10 − P00（配准，中性曝光）", "交互项",
                  "(P11 − P01)_H − (P11 − P01)_fixed", "fixed 的 P10 − P00", "H 的 P01 − fixed 的 P00", "H 的 P11 − fixed 的 P11"], rows)
        # which side moved, relative to clean (:72)
        rows = []
        for sc in SCENES:
            cl = {p: mean(T.S(T.e1[(sc, "clean", k, "so3hi_exp_linear")])[p]["psnr"] for k in (0, 1)) for p in ("P01", "P11")}
            for c in CONDS[1:]:
                v = {p: mean(T.S(T.e1[(sc, c, k, "so3hi_exp_linear")])[p]["psnr"] for k in (0, 1)) for p in ("P01", "P11")}
                d01, d11 = v["P01"] - cl["P01"], v["P11"] - cl["P11"]
                g0, g1 = cl["P11"] - cl["P01"], v["P11"] - v["P01"]
                rows.append([sc, LABEL[c], fx(d01, 2, True), fx(d11, 2, True), fx(g0, 2), fx(g1, 2),
                             "closer" if g1 < g0 else "apart", "global P01" if abs(d01) > abs(d11) else "local P11"])
        self.add("e1_gap", ["Scene", "Condition", "ΔP01 vs clean", "ΔP11 vs clean", "gap P11 − P01, clean", "gap P11 − P01, condition",
                            "local vs global", "moved more"],
                 ["场景", "条件", "P01 相对 clean", "P11 相对 clean", "clean 的差距 P11 − P01", "该条件的差距 P11 − P01",
                  "局部与全局", "移动更多的一方"], rows)
        # controls
        ec = J(O / "e1_checks.json")
        need(ec.get("pass") is True and len(ec["models"]) == 56, "e1_checks.json not pass / 56")
        need(ec["completeness"]["pass"] is True and ec["n_controls"] == 12, "e1_checks completeness / controls")
        ecc = {c["id"]: c for c in ec["negative_controls"]}
        ecm = {m["id"]: m for m in ec["models"]}
        need(sorted(ecm) == sorted(T.ids[r] for r in T.e1.values()), "e1_checks model ids != plan E1 ids")
        rows = []
        ctrl = [(sc, k, m) for m in ("fixed", "exp_linear", "so3hi") for sc in SCENES for k in (0, 1)]
        pairs = {"fixed": ["P01-P00", "P10-P00", "P11-P00", "P10-P01", "P11-P01", "P11-P10"], "exp_linear": ["P10-P00", "P11-P01"],
                 "so3hi": ["P01-P00", "P11-P10"]}
        worst = 0.0
        for sc, k, m in ctrl:
            rel = T.e1[(sc, "clean", k, m)]
            d = T.S(rel)["psnr_differences"]
            mx = max(abs(d[p]) for p in pairs[m])
            need(mx <= 0.02, "negative control %s outside 0.02 dB" % rel)
            ref = ecc[T.ids[rel]]
            need(sorted(ref["diffs_db"]) == sorted(pairs[m]) and ref["pass"] is True, "e1_checks control pairs %s" % rel)
            for p in pairs[m]:
                need(abs(ref["diffs_db"][p] - d[p]) < 1e-9, "e1_checks control value %s %s" % (rel, p))
            worst = max(worst, mx)
            rows.append([T.ids[rel], sc, "k%d" % k, E1M[m], ", ".join(pairs[m]), "%.1e" % mx, "pass" if mx <= 0.02 else "fail"])
        self.add("e1_controls", ["ID", "Scene", "Seed", "Model (clean)", "Pairs checked", "max abs Δ (dB)", "≤ 0.02 dB"],
                 ["ID", "场景", "种子", "模型（clean）", "检查的差", "最大 abs Δ（dB）", "≤ 0.02 dB"], rows)
        # scorer checks over the 56 models
        m00 = m11 = rot = cen = dep = 0.0
        for key, rel in T.e1.items():
            ch = T.R(rel)["checks"]
            em = ecm[T.ids[rel]]
            for q in ("max_abs_P00_db", "max_abs_P11_db"):
                need(ch["recompute"][q] <= 0.02 and abs(ch["recompute"][q] - em["recompute"][q]) < 1e-12, "E1-4 %s %s" % (q, rel))
            need(em["scorer_checks_pass"] is True and em["recompute"]["pass"] is True and em["depth_identity_worst_m"] <= 1e-6,
                 "e1_checks model %s" % rel)
            m00 = max(m00, ch["recompute"]["max_abs_P00_db"])
            m11 = max(m11, ch["recompute"]["max_abs_P11_db"])
            for fr in ch["train_camera_check"]["frames"]:
                rot = max(rot, fr["rot_max_abs"])
                cen = max(cen, fr["centre_max_abs_scene"])
        for mm in ec["models"]:
            dep = max(dep, mm["depth_identity_worst_m"])
        need(rot <= 1e-5 and cen <= 1e-5 and dep <= 1e-6, "E1-5/E1-7 tolerances")
        self.add("e1_checks", ["Check", "Max over the 56 models", "Tolerance"], ["检查", "56 个模型中的最大值", "容差"], [
            ["E1-4 max abs(P00 − aligned, round 1)", "%.1e dB" % m00 if m00 else "0 dB", "0.02 dB"],
            ["E1-4 max abs(P11 − localw, round 1; aligned where localw is not stored)", "%.1e dB" % m11, "0.02 dB"],
            ["E1-5 depth, exposure switch at a fixed pose", "%.1e m" % dep if dep else "0 m", "1e-6 m"],
            ["E1-7 train cameras, rotation entries", "%.1e" % rot, "1e-5"],
            ["E1-7 train cameras, centre (scene units)", "%.1e" % cen, "1e-5"]])
        self.fact("%.1e" % worst, "e1 controls worst run-mean |Δ|", r"largest|最大")
        # s09 (A10): E1 re-scores run in s05 (the bundle-d ones; T017 ran in s03 on bundle c)
        n_s05 = sum(1 for rel in T.e1.values() if T.step.get(T.ids[rel], [None])[-1] == "s05")
        self.fact(str(n_s05), "E1 re-scores run in s05", r"re-scores of s|重新评分", post=r"^\s*(个\s*)?E")
        # s09 (A9-1): models whose P11 recompute reference is aligned (no stored localw)
        n_al = sum(1 for rel in T.e1.values() if T.R(rel)["checks"]["recompute"]["P11_ref"].startswith("aligned"))
        self.fact(str(n_al), "E1 models compared with aligned (no localw stored)", r"没有保存|have no stored", post=r"^\s*个 WP")

    # ------------------------------------------------------------------ experiment 2
    def b_e2(self):
        T = self.T
        rows_i, rows_t = [], []
        for c in CORE:
            for m in ("H", "L", "S", "D"):
                rel = T.scr[(c, m)]
                s = T.S(rel)
                tr = s["trajectory"]
                rows_i.append([T.ids[rel], LABEL[c], m] + [fx(s[p][q], d) for p in ("P01", "P11") for q, d in
                                                           (("psnr", 3), ("ssim", 4), ("lpips", 4))])
                dH = "—" if m == "H" else fx(T.dpair7(c, m, "H")["mae_a"], 4) + " / " + fx(T.dpair7(c, m, "H")["mae_b"], 4)
                rows_t.append([T.ids[rel], LABEL[c], m, fx(tr["ate_cm"], 3), fx(tr["rot_err_mean_deg"], 3), fx(tr["rot_err_rms_deg"], 3),
                               fx(tr["rpe1"]["trans_rms_cm"], 2), fx(tr["rpe1"]["rot_rms_deg"], 2), fx(tr["rpe10"]["trans_rms_cm"], 2),
                               fx(tr["rpe10"]["rot_rms_deg"], 2), fx(s["P00"]["mae"], 4), dH, fx(s["coverage_P00"], 4),
                               fx(T.cost(rel)["train_wall_s"], 1)])
        self.add("e2_img", ["ID", "Condition", "Method", "P01 PSNR", "P01 SSIM", "P01 LPIPS", "P11 PSNR", "P11 SSIM", "P11 LPIPS"],
                 ["ID", "条件", "方法", "P01 PSNR", "P01 SSIM", "P01 LPIPS", "P11 PSNR", "P11 SSIM", "P11 LPIPS"], rows_i)
        self.add("e2_traj", ["ID", "Condition", "Method", "ATE (cm)", "rot mean (°)", "rot RMS (°)", "RPE1 t (cm)", "RPE1 r (°)",
                             "RPE10 t (cm)", "RPE10 r (°)", "depth MAE (m)", "MAE common vs H (m, this / H)", "coverage",
                             "train (s)"],
                 ["ID", "条件", "方法", "ATE（cm）", "平均旋转误差（°）", "旋转误差 RMS（°）", "RPE1 t（cm）", "RPE1 r（°）",
                  "RPE10 t（cm）", "RPE10 r（°）", "深度 MAE（m）", "与 H 共同区域 MAE（m，本方法 / H）", "覆盖率", "训练（s）"], rows_t)
        # DOF
        rows = []
        for c in ("rot", "trans"):
            fr = T.e1[("fr1", c, 0, "fixed")]
            for m in ("fixed", "H", "S", "DOFrot", "DOFtrans"):
                rel = fr if m == "fixed" else T.scr[(c, m)]
                s = T.S(rel)
                tr = s["trajectory"]
                mv = "—" if m == "fixed" else fx(T.exports(rel)["30000"]["move_cm"]["mean"], 2)
                dF = "—" if m == "fixed" else fx(T.dpair7(c, m, "fixed")["mae_a"], 4) + " / " + fx(T.dpair7(c, m, "fixed")["mae_b"], 4)
                rows.append([T.ids[rel], LABEL[c], m, fx(s["P01"]["psnr"], 3), fx(s["P11"]["psnr"], 3), fx(tr["ate_cm"], 2),
                             fx(tr["rot_err_mean_deg"], 2), mv, dF])
        self.add("e2_dof", ["ID", "Condition", "Method", "P01 PSNR", "P11 PSNR", "ATE (cm)", "rot mean (°)",
                            "centre movement, mean (cm)", "MAE common vs fixed (m, this / fixed)"],
                 ["ID", "条件", "方法", "P01 PSNR", "P11 PSNR", "ATE（cm）", "平均旋转误差（°）", "相机中心移动，平均（cm）",
                  "与 fixed 共同区域 MAE（m，本方法 / fixed）"], rows)
        # input error of the two conditions (step-0 export = input cameras)
        for c in ("rot", "trans"):
            e0 = T.exports(T.scr[(c, "H")])["0"]
            self.fact(fx(e0["rot_err_mean_deg"], 2), "input rot err %s" % c, r"rot mean|旋转误差")
            self.fact(fx(e0["ate_cm"], 2), "input ATE %s" % c, r"ATE")
        # curves
        ri, rt = [], []
        curve = [(c, m) for c in ("rot", "trans") for m in ("H", "S", "L", "D", "DOFrot", "DOFtrans")]
        for c, m in curve:
            rel = T.scr[(c, m)]
            ss = [T.snap(rel, st) for st in STEPS]
            ex = T.exports(rel)
            ri.append([T.ids[rel], LABEL[c], m, " / ".join(fx(s["P01"]["psnr"], 2) for s in ss),
                       " / ".join(fx(s["P11"]["psnr"], 2) for s in ss)])
            rt.append([T.ids[rel], LABEL[c], m, " / ".join(fx(ex[str(st)]["ate_cm"], 2) for st in STEPS),
                       " / ".join(fx(ex[str(st)]["rot_err_mean_deg"], 2) for st in STEPS),
                       " / ".join(fx(ex[str(st)]["move_cm"]["mean"], 2) for st in STEPS)])
            for st in STEPS[:4]:       # snapshot ATE equals the camera export of the same step
                need(abs(T.snap(rel, st)["trajectory"]["ate_cm"] - ex[str(st)]["ate_cm"]) < 1e-6, "snapshot vs export ATE %s %d" % (rel, st))
        self.add("e2_curve_img", ["ID", "Condition", "Method", "P01 PSNR 0/10/30/60/100 %", "P11 PSNR 0/10/30/60/100 %"],
                 ["ID", "条件", "方法", "P01 PSNR 0/10/30/60/100 %", "P11 PSNR 0/10/30/60/100 %"], ri)
        self.add("e2_curve_traj", ["ID", "Condition", "Method", "ATE (cm) 0/10/30/60/100 %", "rot mean (°) 0/10/30/60/100 %",
                                   "centre movement mean (cm) 0/10/30/60/100 %"],
                 ["ID", "条件", "方法", "ATE（cm）0/10/30/60/100 %", "平均旋转误差（°）0/10/30/60/100 %",
                  "相机中心平均移动（cm）0/10/30/60/100 %"], rt)

    # ------------------------------------------------------------------ experiment 3
    def b_e3(self):
        T = self.T
        rows, dd = [], {}
        for c in CORE:
            for x in ("H", "L", "S", "D"):
                a, b = T.S(T.scr[(c, x + "E")]), T.S(T.scr[(c, x)])
                dp = T.dpair7(c, x + "E", x)
                d = {"p01": a["P01"]["psnr"] - b["P01"]["psnr"], "p11": a["P11"]["psnr"] - b["P11"]["psnr"],
                     "ate": a["trajectory"]["ate_cm"] - b["trajectory"]["ate_cm"],
                     "rot": a["trajectory"]["rot_err_mean_deg"] - b["trajectory"]["rot_err_mean_deg"],
                     "mae": dp["mae_a"] - dp["mae_b"], "cov": 100 * (a["coverage_P00"] - b["coverage_P00"])}
                dd[(c, x)] = d
                rows.append([LABEL[c], "%sE − %s" % (x, x), fx(d["p01"], 3, True), fx(d["p11"], 3, True), fx(d["ate"], 3, True),
                             fx(d["rot"], 3, True), fx(d["mae"], 4, True), fx(d["cov"], 2, True)])
        self.add("e3_pairs", ["Condition", "Pair", "ΔP01 PSNR (dB)", "ΔP11 PSNR (dB)", "ΔATE (cm)", "Δrot mean (°)",
                              "ΔMAE common (m)", "Δcoverage (pp)"],
                 ["条件", "配对", "ΔP01 PSNR（dB）", "ΔP11 PSNR（dB）", "ΔATE（cm）", "Δ平均旋转误差（°）", "Δ共同区域 MAE（m）",
                  "Δ覆盖率（pp）"], rows)
        self.e3 = dd
        rows = []
        for c in CORE:
            rows.append([LABEL[c]] + [fx(dd[(c, "S")][q] - dd[(c, "H")][q], 3, True) for q in ("p11", "ate", "rot")])
        self.add("e3_dd", ["Condition", "ΔΔP11 (dB)", "ΔΔATE (cm)", "ΔΔrot mean (°)"],
                 ["条件", "ΔΔP11（dB）", "ΔΔATE（cm）", "ΔΔ平均旋转误差（°）"], rows)
        # rebound: 30 % vs 100 % (camera exports)
        rows = []
        for c in CORE:
            for x in ("H", "L", "S", "D"):
                ea, eb = T.exports(T.scr[(c, x)]), T.exports(T.scr[(c, x + "E")])
                rows.append([LABEL[c], x, fx(ea["9000"]["ate_cm"], 2) + " → " + fx(ea["30000"]["ate_cm"], 2),
                             fx(eb["9000"]["ate_cm"], 2) + " → " + fx(eb["30000"]["ate_cm"], 2),
                             fx(ea["9000"]["rot_err_mean_deg"], 2) + " → " + fx(ea["30000"]["rot_err_mean_deg"], 2),
                             fx(eb["9000"]["rot_err_mean_deg"], 2) + " → " + fx(eb["30000"]["rot_err_mean_deg"], 2)])
        self.add("e3_rebound", ["Condition", "X", "ATE X, 30 % → 100 % (cm)", "ATE X+E, 30 % → 100 % (cm)",
                                "rot X, 30 % → 100 % (°)", "rot X+E, 30 % → 100 % (°)"],
                 ["条件", "X", "ATE X，30 % → 100 %（cm）", "ATE X+E，30 % → 100 %（cm）", "旋转 X，30 % → 100 %（°）",
                  "旋转 X+E，30 % → 100 %（°）"], rows)
        rows = []
        for sc in SCENES:
            for k in (1, 2):
                for c in CONDS:
                    ea, eb = T.exports(T.conf[(sc, c, k, "H")]), T.exports(T.conf[(sc, c, k, T.C)])
                    rows.append([sc, "k%d" % k, LABEL[c], fx(ea["9000"]["ate_cm"], 2) + " → " + fx(ea["30000"]["ate_cm"], 2),
                                 fx(eb["9000"]["ate_cm"], 2) + " → " + fx(eb["30000"]["ate_cm"], 2),
                                 fx(ea["9000"]["rot_err_mean_deg"], 2) + " → " + fx(ea["30000"]["rot_err_mean_deg"], 2),
                                 fx(eb["9000"]["rot_err_mean_deg"], 2) + " → " + fx(eb["30000"]["rot_err_mean_deg"], 2)])
        self.add("e3_rebound_conf", ["Scene", "Seed", "Condition", "ATE H, 30 % → 100 % (cm)", "ATE HE, 30 % → 100 % (cm)",
                                     "rot H, 30 % → 100 % (°)", "rot HE, 30 % → 100 % (°)"],
                 ["场景", "种子", "条件", "ATE H，30 % → 100 %（cm）", "ATE HE，30 % → 100 %（cm）", "旋转 H，30 % → 100 %（°）",
                  "旋转 HE，30 % → 100 %（°）"], rows)
        # epipolar term statistics, every E run (screening + confirmation)
        rows = []
        lam = J(O / "lambda.json")["lambda"]
        eruns = [(("fr1", 0, c, x + "E"), T.scr[(c, x + "E")]) for c in CORE for x in ("H", "L", "S", "D")]
        eruns += [((sc, k, c, T.C), T.conf[(sc, c, k, T.C)]) for sc in SCENES for k in (1, 2) for c in CONDS]
        shares, rf, rl = [], [], []
        for (sc, k, c, m), rel in eruns:
            co = T.cost(rel)
            ep = co["epipolar"]
            lg = T.epi(rel)
            need(abs(T.meta(rel)["epipolar"]["lambda"] - lam) < 1e-15, "lambda of %s" % rel)
            need(ep["calls"] == 9000 and ep["skipped_pairs"] == 0 and ep["skipped_points"] == 0, "epipolar counts %s" % rel)
            r0, r1 = float(lg[99]["mean_r_px"]), float(lg[8999]["mean_r_px"])
            shares.append(co["epipolar_time_share"])
            rf.append(r0)
            rl.append(r1)
            rows.append([T.ids[rel], sc, "k%d" % k, LABEL[c], m, str(ep["steps_with_term"]), str(ep["no_partner"]),
                         fx(100.0 * ep["no_partner"] / ep["calls"], 2) + " %", fx(r0, 1), fx(r1, 1), fx(100 * co["epipolar_time_share"], 1) + " %"])
        self.add("e3_epi", ["ID", "Scene", "Seed", "Condition", "Method", "steps with term", "steps without partner", "skip rate",
                            "mean r, steps 0–99 (px)", "mean r, steps 8900–8999 (px)", "term time share"],
                 ["ID", "场景", "种子", "条件", "方法", "有极线项的步数", "无伙伴的步数", "跳过率", "平均 r，第 0–99 步（px）",
                  "平均 r，第 8900–8999 步（px）", "极线项时间占比"], rows)
        self.fact(fx(100 * min(shares), 1), "min term time share %", r"share|训练时间")
        self.fact(fx(100 * max(shares), 1), "max term time share %", r"share|训练时间")
        self.fact(fx(min(rf), 1), "min first-window r", r"residual|残差")
        self.fact(fx(max(rf), 1), "max first-window r", r"residual|残差")
        self.fact(fx(min(rl), 1), "min last-window r", r"residual|残差")
        self.fact(fx(max(rl), 1), "max last-window r", r"residual|残差")
        self.fact(str(len(eruns)), "number of E runs", post=r"^\s*(E runs|个 E 运行)")
        # match caches
        idx = J(O / "match_cache" / "index.json")
        keys = {}
        for cond, v in idx["conditions"].items():
            keys.setdefault(v["key"], []).append(cond)
        rows = []
        for key, cl in keys.items():
            m = J(O / "match_cache" / key / "meta.json")
            ins = J(O / "match_cache" / key / "inspect_check.json")["summary"]
            sc = cl[0][:3]
            st = m["status_counts"]
            g = m["kept_per_gap"]
            rows.append(["`%s`" % key[:8], sc, str(len(cl)), str(m["n_frames"]), str(m["n_candidates"]),
                         "%d (%s / %s / %s)" % (m["n_kept"], g["1"], g["3"], g["10"]),
                         "%d / %d / %d / %d / %d" % (st["few_matches"], st["inliers"], st["coverage"], st["cheirality"], st["parallax"]),
                         "%d (%s %%)" % (m["frames_without_partner"], fx(100 * m["frac_without_partner"], 1)),
                         fx(m["build_time_s"], 2), "%d / %d" % (ins["ok"], ins["n_items"])])
            need(m["build_time_s"] == idx["conditions"][cl[0]]["first_build_time_s"], "build time index vs meta %s" % key)
            need(not m["rule_10pct_triggered"], "10 %% rule %s" % key)
            self.fact(fx(m["build_time_s"], 2), "first build %s" % key, r"first build|首次构建|cache|缓存")
        self.add("e3_cache", ["Key", "Scene", "Conditions", "Frames", "Candidate pairs", "Kept (gap 1 / 3 / 10)",
                              "Rejected: few matches / inliers / coverage / cheirality / parallax", "Frames without partner",
                              "First build (s)", "Inspection ok"],
                 ["键", "场景", "条件数", "帧数", "候选对", "保留（间隔 1 / 3 / 10）", "拒绝：匹配少 / 内点 / 覆盖 / 正深度 / 视差",
                  "无伙伴帧", "首次构建（s）", "检查 ok"], rows)
        # λ
        cal = J(O / "lambda" / "lambda_calib.json")
        need(sha256(O / "lambda" / "lambda_calib.json") == J(O / "lambda.json")["calib_sha256"], "lambda calib sha")
        self.lam = lam
        self.fact("1.41052e-4", "lambda.json", r"λ")
        self.fact("0.77015", "lambda_calib median g_base", r"median|中位数|λ")
        self.fact("546.006", "lambda_calib median g_E", r"median|中位数|λ")
        self.fact("768.98", "lambda_calib diagnostic g_E (i and j)", r"diagnostic|诊断")
        txt = json.dumps(cal)
        for tok in ("0.77015", "546.00", "768.9"):
            need(tok in txt, "lambda calib value %s" % tok)
        need(fx(lam * 1e4, 5) == "1.41052", "lambda value")
        # scale diagnostic: Sim(3) scale factor of H / HE on Scale L4
        for x in ("H", "HE"):
            self.fact(fx(T.S(T.scr[("scale", x)])["trajectory"]["sim3_scale"], 4), "sim3 scale scale L4 %s" % x, r"scale factor|尺度因子")

    # ------------------------------------------------------------------ selection
    def b_sel(self):
        T = self.T
        idx = J(O / "match_cache" / "index.json")
        build = idx["conditions"]["fr1_pose_rot_7p34deg_k0"]["first_build_time_s"]
        v = {}
        for m in SCR:
            v[m] = {}
            for c in CORE:
                rel = T.scr[(c, m)]
                s = T.S(rel)
                v[m][c] = {"p11": s["P11"]["psnr"], "ate": s["trajectory"]["ate_cm"], "rot": s["trajectory"]["rot_err_mean_deg"],
                           "cov": s["coverage_P00"], "train": T.meta(rel)["train_wall_s"]}
        cin = self.T.cand["inputs"]
        for m in SCR:
            for c in CORE:
                for a, b in (("p11", "p11"), ("ate", "ate"), ("rot", "rot_mean"), ("cov", "cov"), ("train", "train_s")):
                    need(abs(v[m][c][a] - cin[m][c][b]) < 1e-9, "candidate input %s %s %s" % (m, c, a))
        H = v["H"]
        rows, passing = [], []
        for m in SCR[1:]:
            dp = {c: v[m][c]["p11"] - H[c]["p11"] for c in CORE}
            dat = v[m]["trans"]["ate"] - H["trans"]["ate"]
            dcov = min(100 * (v[m][c]["cov"] - H[c]["cov"]) for c in CORE)
            fails = []
            for c in CORE:
                if dp[c] < (-0.1 if c == "clean" else -0.2):
                    fails.append("p11_" + c)
            if dat > 0.2:
                fails.append("ate_trans")
            if dcov < -1.0:
                fails.append("cov")
            ok = not fails
            if ok:
                passing.append(m)
            # every rule-1 intermediate of candidate.json
            cr = self.T.cand["result"]["rule1"][m]
            for c in CORE:
                lim = -0.1 if c == "clean" else -0.2
                need(abs(cr["p11_" + c]["diff_db"] - dp[c]) < 1e-9 and cr["p11_" + c]["limit"] == lim
                     and cr["p11_" + c]["ok"] == (dp[c] >= lim), "candidate rule1 p11 %s %s" % (m, c))
                dc = 100 * (v[m][c]["cov"] - H[c]["cov"])
                need(abs(cr["cov_" + c]["diff_pp"] - dc) < 1e-9 and cr["cov_" + c]["limit"] == -1.0
                     and cr["cov_" + c]["ok"] == (dc >= -1.0), "candidate rule1 cov %s %s" % (m, c))
            need(abs(cr["ate_trans"]["diff_cm"] - dat) < 1e-9 and cr["ate_trans"]["limit"] == 0.2
                 and cr["ate_trans"]["ok"] == (dat <= 0.2) and cr["pass"] == ok, "candidate rule1 ate/pass %s" % m)
            rows.append([m] + [fx(dp[c], 3, True) for c in CORE] + [fx(dat, 3, True), fx(dcov, 2, True),
                                                                     ", ".join(fails) if fails else "—", "pass" if ok else "fail"])
        self.add("sel_rule1", ["Method", "ΔP11 clean", "ΔP11 rot", "ΔP11 trans", "ΔP11 scale", "ΔP11 yaw", "ΔATE Translation L5 (cm)",
                               "min Δcoverage (pp)", "failing items", "rule 1"],
                 ["方法", "ΔP11 clean", "ΔP11 rot", "ΔP11 trans", "ΔP11 scale", "ΔP11 yaw", "ΔATE Translation L5（cm）",
                  "最小 Δ覆盖率（pp）", "未通过的项", "规则 1"], rows)
        rows, r2 = [], []
        for m in passing:
            aok = v[m]["rot"]["ate"] <= H["rot"]["ate"] - 0.2
            rok = v[m]["rot"]["rot"] <= H["rot"]["rot"]
            M = mean([v[m]["rot"]["ate"], v[m]["yaw"]["ate"]])
            cost = (build if m.endswith("E") else 0.0) + mean(v[m][c]["train"] for c in CORE)
            rows.append([m, fx(v[m]["rot"]["ate"], 3), fx(H["rot"]["ate"] - 0.2, 3), "yes" if aok else "no", fx(v[m]["rot"]["rot"], 3),
                         fx(H["rot"]["rot"], 3), "yes" if rok else "no", fx(M, 3), fx(cost, 1)])
            if aok and rok:
                r2.append((M, cost, m))
            c2 = self.T.cand["result"]["rule2"][m]
            for key, val in (("ate_rot", v[m]["rot"]["ate"]), ("ate_rot_H", H["rot"]["ate"]), ("rot_mean_rot", v[m]["rot"]["rot"]),
                             ("rot_mean_rot_H", H["rot"]["rot"]), ("M", M), ("cost_s", cost)):
                need(abs(c2[key] - val) < 1e-9, "candidate rule2 %s %s" % (m, key))
            need(c2["ate_rot_ok"] == aok and c2["rot_ok"] == rok and c2["pass"] == (aok and rok), "candidate rule2 flags %s" % m)
        need(sorted(self.T.cand["result"]["rule2"]) == sorted(passing), "candidate rule2 method set")
        self.add("sel_rule2", ["Method", "ATE Rotation L5 (cm)", "H − 0.2", "ATE ok", "rot mean Rotation L5 (°)", "H", "rot ok",
                               "M (cm)", "cost (s)"],
                 ["方法", "ATE Rotation L5（cm）", "H − 0.2", "ATE 通过", "平均旋转误差 Rotation L5（°）", "H", "旋转通过", "M（cm）",
                  "代价（s）"], rows)
        need(len(r2) >= 1, "no method passes rule 2 (recompute)")
        best = min(r2)[0]
        Tset = [x for x in r2 if x[0] - best < 0.2]
        choice = sorted(Tset, key=lambda x: (round(x[1]), x[0], SCR.index(x[2])))[0][2]
        need(choice == T.C, "recomputed candidate %s != candidate.json %s" % (choice, T.C))
        cres = T.cand["result"]
        need(cres["tie_key"] == "(cost rounded to whole s, M, fixed order L,S,D,HE,LE,SE,DE)", "candidate tie_key")
        need(cres["candidates"] == SCR[1:] and abs(cres["best_M"] - best) < 1e-9 and cres["set_T"] == [x[2] for x in Tset]
             and cres["decision"] == "candidate" and cres["candidate_has_E"] == choice.endswith("E")
             and cres["candidate_noE"] == (choice[:-1] if choice.endswith("E") else choice)
             and cres["pairing_runs_needed"] == (choice.endswith("E") and choice[:-1] != "H")
             and T.cand["fr1_cache_first_build_s"] == build, "candidate.json result fields")
        self.sel = {"passing": passing, "choice": choice, "build": build, "v": v}
        self.fact(fx(build, 2), "fr1 cache first build (index.json)", r"first build|首次构建|cache|缓存")
        self.fact(fx(v["HE"]["rot"]["ate"] - H["rot"]["ate"], 3, True), "HE - H screening ATE Rotation L5", r"HE|ΔATE")
        ratio = abs(v["HE"]["rot"]["ate"] - H["rot"]["ate"]) / J(O / "checks" / "R0b_T019.json")["diff"]["ATE_cm"]
        self.fact(fx(ratio, 1), "HE screening ΔATE_RotL5 / R0b T019 ΔATE", post=r"^\s*(times|倍)")

    # ------------------------------------------------------------------ confirmation
    def b_conf(self):
        T = self.T
        V = T.verdict["result"]
        rows, fails = [], []
        for sc in SCENES:
            for k in (1, 2):
                g = lambda c, m: T.S(T.conf[(sc, c, k, m)])
                d1 = g("rot", T.C)["trajectory"]["ate_cm"] - g("rot", "H")["trajectory"]["ate_cm"]
                d2 = g("trans", T.C)["trajectory"]["ate_cm"] - g("trans", "H")["trajectory"]["ate_cm"]
                d3 = g("exp", T.C)["P11"]["psnr"] - g("exp", "H")["P11"]["psnr"]
                ok = (d1 <= -0.2, d2 <= 0.2, d3 >= -0.2)
                p = V["pairs"]["%s_k%d" % (sc, k)]
                for a, b in ((d1, "ate_rot_diff_cm"), (d2, "ate_trans_diff_cm"), (d3, "p11_exposure_diff_db")):
                    need(abs(a - p[b]) < 1e-9, "verdict value %s %s %s" % (sc, k, b))
                need(all(ok) == p["pass"] and (p["ate_rot_ok"], p["ate_trans_ok"], p["p11_exposure_ok"]) == ok,
                     "verdict pass flags %s k%d" % (sc, k))
                if not all(ok):
                    fails.append("%s_k%d" % (sc, k))
                rows.append(["%s k%d" % (sc, k), fx(d1, 3, True) + (" ok" if ok[0] else " fail"), fx(d2, 3, True) + (" ok" if ok[1] else " fail"),
                             fx(d3, 3, True) + (" ok" if ok[2] else " fail"), "pass" if all(ok) else "fail"])
        need(sorted(fails) == sorted(V["failing_pairs"]), "failing pairs")
        need(V["confirmed"] == (len(fails) == 0), "verdict confirmed flag")
        need(sorted(V["pairs"]) == ["fr1_k1", "fr1_k2", "fr3_k1", "fr3_k2"], "verdict pair set")
        self.conf_fails = fails
        self.add("conf_verdict", ["(scene, seed)", "ΔATE Rotation L5 (cm; ≤ −0.2)", "ΔATE Translation L5 (cm; ≤ +0.2)",
                                  "ΔP11 Exposure L5 (dB; ≥ −0.2)", "pair"],
                 ["（场景, 种子）", "ΔATE Rotation L5（cm；≤ −0.2）", "ΔATE Translation L5（cm；≤ +0.2）", "ΔP11 Exposure L5（dB；≥ −0.2）",
                  "该对"], rows)
        # cost D27
        idx = J(O / "match_cache" / "index.json")
        rows = []
        self.cost27 = {}
        for sc in SCENES:
            build = idx["conditions"]["%s_k1" % BASE["rot"][SCENES.index(sc)]]["first_build_time_s"]
            he = mean(T.meta(T.conf[(sc, c, k, T.C)])["train_wall_s"] for c in CONDS for k in (1, 2))
            h = mean(T.meta(T.conf[(sc, c, k, "H")])["train_wall_s"] for c in CONDS for k in (1, 2))
            r = (build + he) / h - 1
            vc = V["cost"][sc]
            need(abs(vc["relative_extra"] - r) < 1e-9 and vc["cache_first_build_s"] == build and abs(vc["mean_cand_train_s"] - he) < 1e-9
                 and abs(vc["mean_H_train_s"] - h) < 1e-9 and vc["high"] == (r > 0.20), "verdict cost %s" % sc)
            self.cost27[sc] = r
            rows.append([sc, fx(build, 2), fx(he, 1), fx(h, 1), fx(100 * r, 1, True) + " %", "yes" if r > 0.2 else "no"])
        need(V["high_cost_control"] == any(V["cost"][sc]["high"] for sc in SCENES) and sorted(V["cost"]) == list(SCENES),
             "verdict high_cost_control")
        self.add("conf_cost", ["Scene", "First cache build (s)", "Mean HE train (s)", "Mean H train (s)", "Extra cost", "high-cost (> +20 %)"],
                 ["场景", "缓存首次构建（s）", "HE 平均训练（s）", "H 平均训练（s）", "额外代价", "高代价（> +20 %）"], rows)
        # rule 4
        rows = []
        for sc in SCENES:
            for k in (1, 2):
                cl = V["pairs"]["%s_k%d" % (sc, k)]["claims_rule4"]
                for c in ("trans", "scale", "yaw"):
                    a, b = T.S(T.conf[(sc, c, k, T.C)]), T.S(T.conf[(sc, c, k, "fixed")])
                    dpt = T.depth6["cells"]["%s_k%d_%s" % (sc, k, D6[c])]["%s_vs_fixed" % T.C]
                    for q in ("mae_a", "rmse_a", "mae_b", "rmse_b", "n_views", "n_pixels"):
                        need(abs(dpt[q] - cl[c]["common_depth"][q]) < 1e-12, "rule4 depth %s k%d %s %s" % (sc, k, c, q))
                    p_ate = a["trajectory"]["ate_cm"] < b["trajectory"]["ate_cm"]
                    p_mae = dpt["mae_a"] <= dpt["mae_b"]
                    p_cov = a["coverage_P00"] >= b["coverage_P00"]
                    claim = p_ate and p_mae and p_cov
                    need((cl[c]["ate_lower_than_fixed"], cl[c]["mae_not_worse_than_fixed"], cl[c]["cov_not_lower_than_fixed"],
                          cl[c]["improves_trajectory_and_map"]) == (p_ate, p_mae, p_cov, claim), "rule4 claim %s k%d %s" % (sc, k, c))
                    rows.append(["%s k%d" % (sc, k), LABEL[c], fx(a["trajectory"]["ate_cm"], 3) + " / " + fx(b["trajectory"]["ate_cm"], 3),
                                 fx(dpt["mae_a"], 4) + " / " + fx(dpt["mae_b"], 4),
                                 fx(a["coverage_P00"], 4) + " / " + fx(b["coverage_P00"], 4), "yes" if claim else "no"])
        self.add("conf_rule4", ["(scene, seed)", "Condition", "ATE HE / fixed (cm)", "MAE common HE / fixed (m)", "coverage HE / fixed",
                                "improves trajectory and map"],
                 ["（场景, 种子）", "条件", "ATE HE / fixed（cm）", "共同区域 MAE HE / fixed（m）", "覆盖率 HE / fixed", "改善轨迹和地图"], rows)
        # paired differences per cell
        rows, means = [], {}
        for sc in SCENES:
            for k in (1, 2):
                for c in CONDS:
                    a, h, f = (T.S(T.conf[(sc, c, k, m)]) for m in (T.C, "H", "fixed"))
                    dh = T.depth6["cells"]["%s_k%d_%s" % (sc, k, D6[c])]["%s_vs_H" % T.C]
                    x = {"p11": a["P11"]["psnr"] - h["P11"]["psnr"], "p01": a["P01"]["psnr"] - h["P01"]["psnr"],
                         "ate": a["trajectory"]["ate_cm"] - h["trajectory"]["ate_cm"],
                         "rot": a["trajectory"]["rot_err_mean_deg"] - h["trajectory"]["rot_err_mean_deg"],
                         "mae": dh["mae_a"] - dh["mae_b"]}
                    for q in x:
                        means.setdefault(c, {}).setdefault(q, []).append(x[q])
                    rows.append(["%s k%d" % (sc, k), LABEL[c], fx(x["p01"], 3, True), fx(x["p11"], 3, True), fx(x["ate"], 3, True),
                                 fx(x["rot"], 3, True), fx(x["mae"], 4, True),
                                 fx(a["P11"]["psnr"] - f["P11"]["psnr"], 3, True), fx(a["trajectory"]["ate_cm"] - f["trajectory"]["ate_cm"], 3, True)])
        self.add("conf_pairs", ["(scene, seed)", "Condition", "HE − H ΔP01 (dB)", "HE − H ΔP11 (dB)", "HE − H ΔATE (cm)",
                                "HE − H Δrot mean (°)", "HE − H ΔMAE common (m)", "HE − fixed ΔP11 (dB)", "HE − fixed ΔATE (cm)"],
                 ["（场景, 种子）", "条件", "HE − H ΔP01（dB）", "HE − H ΔP11（dB）", "HE − H ΔATE（cm）", "HE − H Δ平均旋转误差（°）",
                  "HE − H Δ共同区域 MAE（m）", "HE − fixed ΔP11（dB）", "HE − fixed ΔATE（cm）"], rows)
        rows = []
        for c in CONDS:
            rows.append([LABEL[c]] + [fx(mean(means[c][q]), 3, True) for q in ("p11", "ate", "rot")])
        self.add("conf_means", ["Condition", "mean HE − H ΔP11 (dB)", "mean ΔATE (cm)", "mean Δrot mean (°)"],
                 ["条件", "HE − H ΔP11 均值（dB）", "ΔATE 均值（cm）", "Δ平均旋转误差均值（°）"], rows)
        rows = []
        for sc in SCENES:
            for k in (1, 2):
                h, a = T.conf[(sc, "rot", k, "H")], T.conf[(sc, "rot", k, T.C)]
                e0 = T.exports(a)["0"]
                eh, ea = T.exports(h)["30000"], T.exports(a)["30000"]
                rows.append(["%s k%d" % (sc, k), fx(e0["rot_err_mean_deg"], 2), fx(eh["rot_err_mean_deg"], 2), fx(ea["rot_err_mean_deg"], 2),
                             fx(e0["ate_cm"], 2), fx(eh["ate_cm"], 2), fx(ea["ate_cm"], 2), fx(eh["move_cm"]["mean"], 2), fx(ea["move_cm"]["mean"], 2)])
                need(abs(ea["ate_cm"] - T.S(a)["trajectory"]["ate_cm"]) < 1e-6, "final export vs summary ATE %s" % a)
        self.add("conf_rotl5", ["(scene, seed)", "rot mean input (°)", "rot mean H (°)", "rot mean HE (°)", "ATE input (cm)", "ATE H (cm)",
                                "ATE HE (cm)", "centre movement H (cm)", "centre movement HE (cm)"],
                 ["（场景, 种子）", "输入平均旋转误差（°）", "H 平均旋转误差（°）", "HE 平均旋转误差（°）", "输入 ATE（cm）", "H 的 ATE（cm）",
                  "HE 的 ATE（cm）", "H 相机中心移动（cm）", "HE 相机中心移动（cm）"], rows)

    # ------------------------------------------------------------------ test (report only)
    def b_test(self):
        T = self.T
        pre = J(O / "test" / "pre_test_hashes.json")
        need(pre["candidate.json"] == sha256(O / "candidate.json") and pre["verdict.json"] == sha256(O / "verdict.json"),
             "pre-test hashes differ from the current decision files")
        ext = J(O / "test" / "pre_test_extra_hashes.json")
        need(ext["sha256"]["lambda.json"] == sha256(O / "lambda.json"), "lambda hash pre-test")
        # the pre-test model list = exactly the 116 v2 trainings + the 56 E1 model folders (no smoke, lambda, prep, duplicate)
        want = {"/data/vamr/wp4v2/outputs/" + rel for rel in list(T.scr.values()) + list(T.conf.values())}
        ecm = J(O / "e1_checks.json")["models"]
        e1dirs = {m["recompute"]["ref"].rsplit("/eval/", 1)[0] for m in ecm}
        need(len(e1dirs) == 56, "E1 model folders %d" % len(e1dirs))
        got = pre["models"]
        need(len(got) == len(set(got)) == 172, "pre-test model list length / duplicates")
        v2 = {g for g in got if g.startswith("/data/vamr/wp4v2/")}
        need(v2 == want, "pre-test v2 models differ from the 116 plan trainings")
        # E1: the full model folder each E1 re-score read (run_dir of its record; /data/vamr/<ws>/outputs is the target of
        # the workspace link <ws>/outputs, so both spellings name the same folder)
        norm = lambda x: x.rstrip("/").replace("/data/vamr/wp4/", "/home/ryan/ws/vamr/wp4/").replace(
            "/data/vamr/wp2v2/", "/home/ryan/ws/vamr/wp2v2/")
        rest = {norm(g) for g in got if not g.startswith("/data/vamr/wp4v2/")}
        e1run = {norm(T.R(rel)["run_dir"]) for rel in T.e1.values()}
        need(len(e1run) == 56 and rest == e1run, "pre-test E1 model paths differ from the E1 records' run_dir")
        names = lambda xs: sorted(x.rstrip("/").rsplit("/a1", 1)[0].rsplit("/", 1)[-1] for x in xs)
        need(names(e1run) == names(e1dirs), "E1 record folders differ from e1_checks.json")
        n = 0
        for rel in list(T.scr.values()) + list(T.e1.values()) + list(T.conf.values()):
            s = T.T(rel)
            need(s["checks_pass"] is True, "test checks %s" % rel)
            n += 1
        need(n == 172, "test models %d" % n)
        rows = []
        for m in SCR + DOF:
            rows.append([m] + [fx(T.T(T.scr[(c, m)])["P11"]["psnr"], 2) if (c, m) in T.scr else "—" for c in CORE])
        self.add("test_scr", ["Method", "Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4"],
                 ["方法", "Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4"], rows)
        rows = []
        for c in CONDS:
            per = {}
            for sc in SCENES:
                acc = {}
                for k in (0, 1):
                    s = T.T(T.e1[(sc, c, k, "so3hi_exp_linear")])
                    for q in ("P00", "P01", "P10", "P11"):
                        acc.setdefault(q, []).append(s[q]["psnr"])
                    for q in ("P01-P00", "P11-P01", "P10-P00"):
                        acc.setdefault(q, []).append(s["psnr_differences"][q])
                per[sc] = {q: mean(v) for q, v in acc.items()}
            b = {q: mean(per[sc][q] for sc in SCENES) for q in per["fr1"]}
            rows.append([LABEL[c]] + [fx(b[q], 2) for q in ("P00", "P01", "P10", "P11")] +
                        [fx(b[q], 2, True) for q in ("P01-P00", "P11-P01", "P10-P00")])
        self.add("test_e1", ["Condition", "P00", "P01", "P10", "P11", "P01 − P00", "P11 − P01", "P10 − P00"],
                 ["条件", "P00", "P01", "P10", "P11", "P01 − P00", "P11 − P01", "P10 − P00"], rows)
        rows = []
        for sc in SCENES:
            for k in (1, 2):
                rows.append(["%s k%d" % (sc, k)] + [fx(T.T(T.conf[(sc, c, k, T.C)])["P11"]["psnr"] - T.T(T.conf[(sc, c, k, "H")])["P11"]["psnr"], 3, True)
                                                   for c in CONDS])
        self.add("test_conf", ["(scene, seed)"] + ["HE − H ΔP11 %s" % LABEL[c] for c in CONDS],
                 ["（场景, 种子）"] + ["HE − H ΔP11 %s" % LABEL[c] for c in CONDS], rows)

    # ------------------------------------------------------------------ reproduction
    def b_repro(self):
        rows = []
        for name, f in (("R0 fr1 Clean (T018 vs T017)", "R0.json"), ("R0b fr1 Rotation L5 (T019 vs T063)", "R0b_T019.json"),
                        ("R0b fr1 Translation L5 (T023 vs T065)", "R0b_T023.json"), ("R0b fr1 Scale L4 (T027 vs T067)", "R0b_T027.json"),
                        ("R0b fr1 Yaw L4 (T028 vs T069)", "R0b_T028.json")):
            d = J(O / "checks" / f)
            rows.append([name, fx(d["diff"]["P11_db"], 3, True), fx(d["diff"]["ATE_cm"], 3, True), fx(d["diff"]["coverage_pp"], 3, True),
                         "yes" if d["pass"] else "no"])
        self.add("rep_r0", ["Comparison (v2 H − round-1 H re-scored)", "ΔP11 (dB; ≤ 0.20)", "ΔATE (cm; ≤ 0.2)", "Δcoverage (pp; ≤ 1)",
                            "within tolerance"],
                 ["比较（v2 H − 重新打分的第一轮 H）", "ΔP11（dB；≤ 0.20）", "ΔATE（cm；≤ 0.2）", "Δ覆盖率（pp；≤ 1）", "在容差内"], rows)
        rp = J(O / "checks" / "s06_repro.json")
        rows = []
        for r in rp["rows"]:
            c = next(c for c in CONDS if r["cond"] == BASE[c][SCENES.index(r["scene"])] or r["cond"].startswith(BASE[c][SCENES.index(r["scene"])]))
            rows.append([r["scene"], LABEL[c], r["method"], fx(r["diff"]["P11_db"], 3, True), fx(r["diff"]["ATE_cm"], 3, True),
                         fx(r["diff"]["coverage_pp"], 2, True), fx(r["tolerance"]["P11_db"], 2), "yes" if r["pass"] else "no"])
        need(rp["n"] == 24 and rp["n_pass"] == 22, "repro counts")
        self.add("rep_k1", ["Scene", "Condition", "Method", "ΔP11 (dB)", "ΔATE (cm)", "Δcoverage (pp)", "P11 tolerance (dB)", "within"],
                 ["场景", "条件", "方法", "ΔP11（dB）", "ΔATE（cm）", "Δ覆盖率（pp）", "P11 容差（dB）", "在容差内"], rows)
        k2, k3 = J(O / "checks" / "K2.json"), J(O / "checks" / "K3.json")
        acc = J(O / "checks" / "K23_acceptance.json")
        need(acc["accepted"] is True, "K23 accepted")
        for d in (k2, k3):
            txt = json.dumps(d)
            for key in ("d", "tolerance"):
                pass
        self.fact("1.296e-3", "K2 d (checks/K2.json)", r"\bK\b|K2|K3|smoke")
        self.fact("3.943e-4", "K2 tolerance", r"\bK\b|K2|K3|smoke")
        self.fact("2.465e-3", "K3 d", r"\bK\b|K2|K3|smoke")
        self.fact("7.000e-3", "K3 tolerance", r"\bK\b|K2|K3|smoke")
        for tok in ("1.296e-3", "3.943e-4", "2.465e-3", "7.000e-3"):
            self.rfact(tok, "refine-logs/orchestration/s03_report.md")

    # ------------------------------------------------------------------ cost
    def b_cost(self):
        T = self.T
        rows = []
        for m in SCR + DOF:
            rels = [T.scr[(c, m)] for c in CORE if (c, m) in T.scr]
            tw = [T.meta(r)["train_wall_s"] for r in rels]
            ev = [T.cost(r)["eval_wall_s"]["eval_v2:val"] for r in rels]
            vr = [T.cost(r)["peak_gpu_mem_reserved_mb"] for r in rels]
            ng = [T.cost(r)["n_gaussians"] for r in rels]
            rows.append([m, str(len(rels)), "%s (%s–%s)" % (fx(mean(tw), 1), fx(min(tw), 1), fx(max(tw), 1)), fx(mean(ev), 1),
                         "%d" % max(vr), fx(mean(ng) / 1000, 0) + "k", fx(min(ng) / 1000, 0) + "k–" + fx(max(ng) / 1000, 0) + "k"])
        self.add("cost_scr", ["Method", "Runs", "Train s, mean (min–max)", "Val scoring s, mean", "Peak VRAM reserved (MB)",
                              "Gaussians, mean", "Gaussians, min–max"],
                 ["方法", "运行数", "训练 s，平均（最小–最大）", "验证打分 s，平均", "峰值显存 reserved（MB）", "高斯数平均", "高斯数最小–最大"], rows)
        rows, allr = [], []
        for x in ("H", "L", "S", "D"):
            r = []
            for c in CORE:
                a, b = T.meta(T.scr[(c, x + "E")])["train_wall_s"], T.meta(T.scr[(c, x)])["train_wall_s"]
                r.append(100 * (a / b - 1))
            allr += r
            rows.append(["%sE / %s" % (x, x)] + [fx(v, 1, True) + " %" for v in r])
        self.add("cost_epair", ["Pair", "Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4"],
                 ["配对", "Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4"], rows)
        self.fact(fx(stt.median(allr), 1), "median E-pair train overhead %", r"median|中位数")
        rows = []
        for sc in SCENES:
            for m in ("fixed", "H", T.C):
                rels = [T.conf[(sc, c, k, m)] for c in CONDS for k in (1, 2)]
                tw = [T.meta(r)["train_wall_s"] for r in rels]
                vr = [T.cost(r)["peak_gpu_mem_reserved_mb"] for r in rels]
                ng = [T.cost(r)["n_gaussians"] for r in rels]
                rows.append([sc, m, str(len(rels)), "%s (%s–%s)" % (fx(mean(tw), 1), fx(min(tw), 1), fx(max(tw), 1)), "%d" % max(vr),
                             fx(mean(ng) / 1000, 0) + "k"])
        self.add("cost_conf", ["Scene", "Method", "Runs", "Train s, mean (min–max)", "Peak VRAM reserved (MB)", "Gaussians, mean"],
                 ["场景", "方法", "运行数", "训练 s，平均（最小–最大）", "峰值显存 reserved（MB）", "高斯数平均"], rows)
        # test and re-score scoring time
        tws = [J(O / rel / "sealed_v2" / "test_record.json")["wall_s"] for rel in list(T.scr.values()) + list(T.e1.values()) + list(T.conf.values())]
        self.fact(fx(min(tws), 1), "min test scoring s", r"on\s+test|test\s*上")
        self.fact(fx(max(tws), 1), "max test scoring s", r"on\s+test|test\s*上")
        e1w = [T.R(rel)["wall_s"] for rel in T.e1.values()]
        self.fact(fx(min(e1w), 1), "min E1 re-score s", r"re-score|重新评分")
        self.fact(fx(max(e1w), 1), "max E1 re-score s", r"re-score|重新评分")
        drivers = {T.meta(r)["versions"]["gpu_driver"] for r in list(T.scr.values()) + list(T.conf.values())}
        need(drivers == {"NVIDIA GeForce RTX 4060 Ti, 580.196.07"}, "driver set %s" % drivers)
        bundles = {T.meta(r)["code"]["bundle"] if isinstance(T.meta(r)["code"], dict) and "bundle" in T.meta(r)["code"] else None
                   for r in list(T.scr.values()) + list(T.conf.values())}
        self.bundles = bundles
        nulls = sum(1 for r in list(T.scr.values()) + list(T.conf.values()) if T.meta(r)["inputs"]["condition_input_hash"] is None)
        need(nulls == 116, "condition_input_hash null in %d of 116 v2 trainings" % nulls)
        # s09 (A7): the cost rules read run_meta.json train_wall_s; it must equal cost.json (and run_meta cost) in all 116 trainings
        tw_bad = [r for r in list(T.scr.values()) + list(T.conf.values())
                  if not float(T.meta(r)["train_wall_s"]) == float(T.meta(r)["cost"]["train_wall_s"]) == float(T.cost(r)["train_wall_s"])]
        need(len(T.scr) + len(T.conf) == 116 and not tw_bad, "run_meta train_wall_s != cost.json train_wall_s in %s" % tw_bad[:3])
        self.fact("116", "v2 trainings (44 + 72) with condition_input_hash null / cost.json with the test key",
                  post=r"^\s*(v\s*\d?\s*trainings|trainings|次训练|个 v\s*\d?\s*训练)")
        ntest = sum(1 for r in list(T.scr.values()) + list(T.conf.values()) if "sealed_v2:test" in T.cost(r)["eval_wall_s"])
        need(ntest == 116, "cost.json with sealed_v2:test %d" % ntest)

    # ------------------------------------------------------------------ facts
    def b_facts(self):
        T = self.T
        F = [  # (token, source, window ctx, pre, post)
            ("44", "screening trainings (plan §4)", None, None, r"^\s*(trainings|次训练)"),
            ("44", "screening trainings", None, r"(screening|筛选)\s*$", None),
            ("56", "E1 re-scores / models", None, None, r"^\s*(re-scores|models|次重新评分|个模型)"),
            ("56", "E1 models", None, r"E1?\s*$", None),
            ("72", "confirmation trainings", None, None, r"^\s*(trainings|次训练)"),
            ("72", "confirmation models", None, r"(confirmation|确认)\s*$", None),
            ("172", "test models", None, None, r"^\s*(models|non-smoke|个模型|个非)"),
            ("172", "test models", None, r"(test|全部)\s*[（(]?\s*$", None),
            ("24", "round-1 H / WP2 fixed models", None, None, r"^\s*(round-1\s+H|WP|个\s*第一轮|个\s*WP)"),
            ("24", "reproduction rows", None, r"(of|共)\s*$", None),
            ("24", "reproduction rows", None, None, r"^\s*个中"),
            ("12", "negative controls / runs per scene and method / K23 input files", None, None,
             r"^\s*(negative|input files|runs per|个负对照|个输入文件|次运行)"),
            ("12", "curve runs", None, None, r"^\s*(curve runs|个曲线运行)"),
            ("20", "inspected pairs per key / E-pairs", None, None, r"^\s*(inspected|pairs|对图像|个配对)"),
            ("20", "D decay start 20 %", None, None, r"^\s*%"),
            ("50", "D decay end 50 %", None, None, r"^\s*%"),
            ("116", "v2 trainings", None, None, r"^\s*(v\s*\d?\s*trainings|trainings|次训练|个 v\s*\d?\s*训练)"),
            ("215", "fr1 train frames", None, r"fr\s*$", None), ("186", "fr3 train frames", None, r"fr\s*$", None),
            ("36", "fr1 val/test views", None, r"fr\s*$", None), ("31", "fr3 val views", None, r"fr\s*$", None),
            ("32", "fr3 test views", None, r"fr\s*$", None),
            ("32", "lambda valid steps / F inliers", None, None, r"^\s*(valid steps|inliers|个有效步|个内点)"),
            ("30000", "steps", None, None, r"^\s*(steps|步)"), ("300", "lambda snapshot steps", None, None, r"^\s*(steps|步)"),
            ("3000", "w(t) end of plateau", None, r"(step|第)\s*$", None), ("9000", "w(t) zero", None, r"(step|第)\s*$", None),
            ("9000", "w(t) zero", None, None, r"^\s*(that|步之前)"),
            ("30", "term end at 30 %", None, None, r"^\s*%"), ("100", "end of training 100 %", None, None, r"^\s*%"),
            ("40", "8 screening methods x core five", None, r"core five \($|核心五条件（$", None),
            ("4060", "GPU name", None, r"RTX\s*$", None),
            ("0.2", "rule thresholds (plan §3.4)", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*(cm|dB)"), ("-0.2", "rule thresholds", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*(cm|dB)"),
            ("+0.2", "rule thresholds", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*(cm|dB)"), ("-0.1", "clean threshold", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*dB"),
            ("0.1", "lambda factor", None, None, r"^\s*·"), ("-1", "coverage threshold", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*pp"),
            ("0.20", "R0 tolerance", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*dB"), ("0.35", "fr3 tolerance", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*dB"),
            ("0.02", "E1 tolerance", None, r"(≥|≤|−|-|more than|超过|not lower[^.]{0,40}by|没有把[^。]{0,30}降低|tolerances|容差|0\.20 dB,|0\.20 dB、|0\.2 cm and|0\.2 cm、|规则中)\s*$", r"^\s*dB"),
            ("1e-9", "scale-control tolerance", None, None, r"^\s*px"),
            ("0.98", "scale control", r"scal|缩放", None, None), ("1.00", "scale control", r"scal|缩放", None, None),
            ("1.02", "scale control", r"scal|缩放", None, None),
            ("0.2", "LIM-SEED / LIM-NOISE threshold mentions", None, None,
             r"^\s*(cm are of the same order|cm and 0\.2 dB thresholds|cm 左右的差与运行间波动)", 10),
            ("0.5", "parallax threshold", None, None, r"^\s*°"),
            ("+20", "high-cost threshold", r"high-cost|高代价", None, None),
            ("22", "reproduction within tolerance", None, None, r"^\s*(of 24|个在容差内)"),
            ("24", "reproduction", None, r"(22 of|共)\s*$", None),
            ("11", "H-configuration smokes", None, None, r"^\s*(H-configuration|个 H 配置)"),
            ("1e-3", "lr", r"lr|学习率|rotation 1e-3|旋转 1e-3", None, None), ("1e-4", "lr", r"lr|学习率|translation|平移", None, None),
            ("10", "10 % no-partner rule / first 10 %", None, None, r"^\s*%"), ("10", "D factor", None, r"factor\s*$", None),
            ("67", "bundle unit tests", None, None, r"^\s*/\s*67"), ("67", "bundle unit tests", None, r"67\s*/\s*$", None),
            # small integers: numbering and structural counts (value-specific)
            ("1", "item 1", None, r"(item|条目|rule|Rule|规则|experiment|Experiment|实验|round)\s*$", None),
            ("2", "item 2 / round 2 / rule 2 / experiment 2", None, r"(item|条目|rule|Rule|规则|experiment|Experiment|实验|round)\s*$", None),
            ("3", "item 3 / rule 3 / experiment 3", None, r"(item|条目|rule|规则|experiment|实验)\s*$", None),
            ("4", "item 4 / rule 4", None, r"(item|条目|rule|Rule|规则)\s*$", None),
            ("5", "item 5 / rule 5", None, r"(item|条目|rule|Rule|规则)\s*$", None),
            ("6", "item 6", None, r"(item|条目)\s*$", None), ("7", "item 7", None, r"(item|条目)\s*$", None),
            ("8", "item 8", None, r"(item|条目)\s*$", None), ("9", "item 9", None, r"(item|条目)\s*$", None),
            ("2", "scenes / seeds per cell", None, None, r"^\s*(scenes|个场景|个种子)"),
            ("6", "conditions / pose parameters", None, None, r"^\s*(conditions|pose parameters|个条件|个位姿参数)"),
            ("4", "(scene, seed) pairs / DOF runs", None, None, r"^\s*(\(scene|pairs|个（场景|个对中)"),
            ("4", "DOF runs", None, r"[(（]\s*$", r"^\s*[)）]"),
            ("8", "negative-control models", None, None, r"^\s*(negative|个负对照)"),
            ("1", "1 % snapshot / 1 pp", None, None, r"^\s*(%|pp)"),
            ("1", "w(t) value", None, r"(=|为)\s*$", None), ("0", "w(t) value / frame 0 / step 0", None, r"(to|为|frame|第)\s*$", None),
        ]
        for e in F:
            self.fact(*e)
        # cross-check: key decision values also appear in the summaries written by the s05/s06/s06t table scripts
        for tok in ("0.785", "0.231", "0.222", "5.056", "3.150", "604.7", "0.700", "0.621"):
            self.rfact(tok, "refine-logs/s05_tables.md")
        for tok in ("0.314", "0.023", "0.010", "0.557", "596.0", "0.320", "0.429"):
            self.rfact(tok, "refine-logs/s06_tables.md")
        for tok in ("20.55", "19.79", "0.563"):
            self.rfact(tok, "refine-logs/s06t_test_tables.md")
        self.rfact("Ran 67 tests", "remote-mirror/logs/env/s06_tests.txt")
        for tok in ("7.34", "4.44", "7.46", "12.6", "1.62", "1.15", "0.165", "0.0981", "1.27", "1.19"):
            self.fact(tok, "condition level (plan §2.1), condition list of section 1", None,
                      r"((Rotation|Translation|Scale|Yaw|Exposure)\s+L\s*[（(]\s*(fr\s*)?|(°|cm|%|°/m|EV)?\s*(fr\s*)?/\s*(fr\s*)?)$",
                      r"^\s*(°|cm|%|EV|/)", sec=1)
            self.rfact(tok, "refine-logs/EXPERIMENT_PLAN.md")
        # GPU hours and times from the step reports
        for tok, rep in (("0.75", "CLAUDE.md"), ("1.45", "CLAUDE.md"), ("6.19", "refine-logs/orchestration/s05_report.md"),
                         ("11.49", "refine-logs/orchestration/s06_report.md"), ("0.48", "refine-logs/orchestration/s06t_report.md"),
                         ("20.4", "refine-logs/orchestration/s06t_report.md"), ("23.7", "refine-logs/orchestration/s06t_report.md"),
                         ("32.7", "refine-logs/EXPERIMENT_PLAN.md"), ("9.25", "refine-logs/orchestration/s03_report.md"),
                         ("9.35", "refine-logs/orchestration/s04_report.md"), ("580.178.04", "refine-logs/orchestration/s06_report.md"),
                         ("5.6", "refine-logs/orchestration/s06_report.md"), ("9.7", "refine-logs/orchestration/s06_report.md")):
            if tok in ("580.178.04", "5.6", "9.7"):
                continue
            self.fact(tok, rep, r"≈|budget|预算|first build|首次构建|s03|9\.25|9\.35" if tok not in ("9.25", "9.35") else r"first build|首次构建|s03|9\.25|9\.35")
            self.rfact(tok, rep)


# ====================================================================================== emit
def md_table(tb, lang):
    h = tb["h"][lang]
    out = ["| " + " | ".join(h) + " |", "|" + "|".join("---" for _ in h) + "|"]
    for r in tb["rows"]:
        out.append("| " + " | ".join(tr_cell(c, lang) for c in r) + " |")
    return "\n".join(out)


def tr_cell(c, lang):
    if lang != "zh":
        return c
    for a, b in ZH_WORDS.items():
        c = re.sub(r"(?<![\w])%s(?![\w])" % re.escape(a), b, c)
    return c


def emit(TB, path):
    out = ["# s07 tables (generated by scripts/results_check.py --emit; paste into the docs, do not edit by hand)", ""]
    for lang in ("en", "zh"):
        out.append("## %s" % lang)
        for name, tb in TB.t.items():
            out += ["", "<!-- check:%s -->" % name, md_table(tb, lang)]
        out.append("")
    out += ["## facts", ""] + ["- `%s`: %s" % (k, "; ".join("%s [ctx %s, pre %s, post %s, section %s]" % x for x in v))
                                          for k, v in sorted(TB.facts.items())]
    path.write_text("\n".join(out) + "\n")


# ====================================================================================== check
NUM_RE = re.compile(r"(?<![A-Za-z0-9_.§/:\-−+×])([+\-−±]?)(\d+(?:\.\d+)?(?:e[+\-−]?\d+)?)(?![\d.]\d)(?=([A-Za-z%°×]*))")
UNIT_OK = {"", "k", "h", "s", "m", "×", "%", "°", "cm", "dB", "px", "pp", "MB", "GB", "min"}


def strip_prose(text):
    """remove what is not a reported number: comments, code, link targets, table lines (checked separately), heading
    numbers, dates, times, versions, § references, identifiers with digits (T019, k0, L5, fr1, D1–D28, E1-4, s03),
    source lines (:147), SE(3)/Sim(3)/SO3xR3, the export list 0/10/30/60/100, the gap list 1, 3, 10 and 4×4."""
    t = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"`[^`]*`", " ", t)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = "\n".join(l for l in t.split("\n") if not l.lstrip().startswith("|"))
    t = re.sub(r"^#+ [\d.]*", "", t, flags=re.M)
    t = re.sub(r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2})?)?", " ", t)
    t = re.sub(r"(?<![\d.])\d{1,2}:\d{2}(?::\d{2})?(?![\d])", " ", t)
    t = re.sub(r"\d+\.\d+\.\d+", " ", t)
    t = re.sub(r"§[\d.]+", " ", t)
    t = re.sub(r"S[EO]\(\d\)|Sim\(\d\)", " ", t)
    t = t.replace("0/10/30/60/100", " ").replace("1, 3, 10", " ").replace("1、3、10", " ").replace("4×4", " ")
    t = re.sub(r"(?<=[A-Za-z])\d+(?:[–-]\d+)?", " ", t)       # identifiers
    t = re.sub(r":\d+(?:-\d+)?", " ", t)                       # source lines
    return t


def variants(cell_num):
    """allowed prose tokens for a table number string like '-0.621', '+0.700', '5.677' or '2.2e-05' (one decimal fewer allowed)."""
    out = set()
    s = cell_num.replace("−", "-")
    m = re.fullmatch(r"([+-]?)(\d+)(?:\.(\d+))?(e[+-]?\d+)?", s)
    if not m:
        return out
    sign, ip, dp, ex = m.group(1), m.group(2), m.group(3) or "", m.group(4)
    if ex:                                                   # mantissa may be shortened (rounded), exponent kept
        e = ex.replace("+", "")
        man = float(sign + ip + "." + (dp or "0"))
        for d in range(1 if dp else 0, len(dp) + 1):
            for ee in {ex, e}:
                out.add(("%." + str(d) + "f") % man + ee)
        out.add(s.lstrip("+"))
        return out
    v = float(s)
    for d in range(max(1, len(dp) - 1) if dp else 0, len(dp) + 1):   # prose may drop one decimal, never round to an integer
        a = ("%." + str(d) + "f") % abs(v)
        out.add(a)
        out.add(("-" if (v < 0 or sign == "-") else "+") + a)
    return out


def table_numbers(rows):
    out = set()
    for r in rows:
        for c in r:
            for tok in re.findall(r"\d+(?:\.\d+)?e[+\-]\d+", c):
                out.add(tok)
            c2 = re.sub(r"\d+(?:\.\d+)?e[+\-]\d+", " ", c)
            c2 = re.sub(r"(?<=[A-Za-z])\d+", " ", c2)           # T019, P11, k1 in cells
            for tok in re.findall(r"[+\-−]?\d+(?:\.\d+)?", c2):
                out |= variants(tok)
    return out


def sections(text):
    return re.split(r"\n(?=## )", text)


def section_no(sec):
    m = re.match(r"## (\d+)\.", sec)
    return int(m.group(1)) if m else None


def fact_ok(TB, tok, num, p, m, secno=None):
    """tok signed token; True if a fact for it (or, for an unsigned token, for its signed forms) matches its context."""
    cands = [tok] if tok[:1] in "+-" else [tok, "+" + tok, "-" + tok]
    before = p[max(0, m.start() - 25): m.start()]
    after = p[m.end(2): m.end(2) + 25]
    window = p[max(0, m.start() - 60): m.end() + 30]
    for key, entries in TB.facts.items():
        if not any(c in variants(key) | {key} for c in cands):
            continue
        for src, ctx, pre, post, sec in entries:
            if sec is not None and sec != secno:
                continue
            if ((not ctx or re.search(ctx, window, re.I)) and (not pre or re.search(pre, before))
                    and (not post or re.search(post, after))):     # every given condition must hold
                return True
    return False


# s08: figure blocks.  The numbers of a figure caption are checked by scripts/figure_asserts.py against the run files
# (its C checks); here each block must be byte-equal to figures/data/captions.json with the figure's own image link,
# FIGURE_ASSERTS.json must be a full PASS (docs and mirror included) read from exactly this captions.json, and the blocks
# are then left out of the prose check.
FIG_CAPTIONS = ROOT / "figures" / "data" / "captions.json"
FIG_ASSERTS = RL / "FIGURE_ASSERTS.json"
FIG_RE = re.compile(r"\n<!-- fig:(\w+) -->\n!\[(\w+)\]\(([^)\n]+)\)\n\n(.*?)\n<!-- /fig -->\n", re.S)


FIG_ORDER = ["fig_e1_cells", "fig_e2_lr", "fig_e2_curves", "fig_e3_pairs", "fig_e3_epipolar", "fig_selection", "fig_confirm",
             "fig_cost"]
FIG_SECTION = {"fig_e1_cells": 2, "fig_e2_lr": 3, "fig_e2_curves": 3, "fig_e3_pairs": 4, "fig_e3_epipolar": 4,
               "fig_selection": 5, "fig_confirm": 5, "fig_cost": 8}


def check_figures(lang, text, fails):
    """the eight figure blocks: always required (a document without them fails), once each, in figure order, each in its
    section and after all of that section's other text; image link and caption = captions.json; and the
    FIGURE_ASSERTS.json receipt is a full PASS made on exactly these captions and documents"""
    cap = json.loads(FIG_CAPTIONS.read_text()) if FIG_CAPTIONS.exists() else {}
    fa = json.loads(FIG_ASSERTS.read_text()) if FIG_ASSERTS.exists() else {}
    rd = fa.get("files_read_sha256", {})
    rel = lambda p: str(Path(p).resolve().relative_to(ROOT.parent))
    if fa.get("result") != "PASS" or fa.get("options", {}).get("pre_docs") or fa.get("options", {}).get("pre_sync") or fa.get("options", {}).get("negative"):
        fails.append(("receipt", "FIGURE_ASSERTS.json is not a full PASS (with docs and mirror)"))   # s09: a status, not a text finding
    if sorted(cap) != sorted(FIG_ORDER):
        fails.append(("figure", "captions.json figures %s != %s" % (sorted(cap), sorted(FIG_ORDER))))
    for p in [FIG_CAPTIONS, EN_DRAFT, ROOT / "remote-mirror" / "docs" / "results.md", RL / "EXPERIMENT_RESULTS.md"]:
        if not p.exists() or rd.get(rel(p)) != sha256(p):
            fails.append(("receipt", "FIGURE_ASSERTS.json receipt: %s changed since (or not read by) figure_asserts" % p.name))
    own = [EN_DRAFT, ROOT / "remote-mirror" / "docs" / "results.md"] if lang == "en" else [RL / "EXPERIMENT_RESULTS.md"]
    if hashlib.sha256(text.encode()).hexdigest() not in {rd.get(rel(p)) for p in own}:
        fails.append(("receipt", "this %s document is not one figure_asserts checked" % lang))
    blocks = list(FIG_RE.finditer(text))
    seen = [m.group(1) for m in blocks]
    if seen != FIG_ORDER:
        fails.append(("figure", "figure blocks %s != %s (all eight, once, in order)" % (seen, FIG_ORDER)))
    for m in blocks:
        name, alt, link, body = m.groups()
        want = ("figures/%s.png" if lang == "en" else "../figures/%s.png") % name
        if alt != name or link != want:
            fails.append(("figure", "%s: image link %s != %s" % (name, link, want)))
        if name not in cap or body != cap[name][lang]:
            fails.append(("figure", "%s: caption in the doc != figures/data/captions.json" % name))
        heads = list(re.finditer(r"^## (\d+)\.", text[:m.start()], re.M))
        if not heads or int(heads[-1].group(1)) != FIG_SECTION.get(name):
            fails.append(("figure", "%s: not in section %s" % (name, FIG_SECTION.get(name))))
        nxt = re.search(r"^## ", text[m.end():], re.M)
        rest = text[m.end():m.end() + nxt.start()] if nxt else text[m.end():]
        if FIG_RE.sub("\n", "\n" + rest + "\n").strip():
            fails.append(("figure", "%s: not at the end of its section (text follows before the next heading)" % name))
    stripped = FIG_RE.sub("\n", text)
    if "<!-- fig:" in stripped or "<!-- /fig -->" in stripped:
        fails.append(("figure", "malformed figure block"))
    return stripped


def check_doc(TB, lang, text):
    fails = []
    text = check_figures(lang, text, fails)
    n_cells = 0
    # 1. tables: every table line belongs to exactly one check block, and every block equals the computed table
    blocks = {}
    covered = set()
    for m in re.finditer(r"<!-- check:([\w]+) -->\n((?:\|.*\n?)+)", text):
        blocks.setdefault(m.group(1), []).append(m.group(2))
        s0 = text.count("\n", 0, m.start(2))
        covered |= set(range(s0, s0 + m.group(2).rstrip("\n").count("\n") + 1))
    for i, line in enumerate(text.split("\n")):
        if line.lstrip().startswith("|") and i not in covered:
            fails.append(("table", "unchecked table line %d: %s" % (i + 1, line[:80])))
    for name, tb in TB.t.items():
        if name not in blocks:
            fails.append(("table", "%s missing" % name))
            continue
        if len(blocks[name]) != 1:
            fails.append(("table", "%s appears %d times" % (name, len(blocks[name]))))
        want = md_table(tb, lang).split("\n")
        got = [l.rstrip() for l in blocks[name][0].rstrip("\n").split("\n")]
        if len(got) != len(want):
            fails.append(("table", "%s: %d lines, expected %d" % (name, len(got), len(want))))
        for i, (g, w) in enumerate(zip(got, want)):
            gc = [c.strip().replace("−", "-") for c in g.strip("|").split("|")]
            wc = [c.strip().replace("−", "-") for c in w.strip("|").split("|")]
            if i == 1:
                continue
            if gc != wc:
                fails.append(("table", "%s line %d: %s != expected %s" % (name, i + 1, g, w)))
            n_cells += len(wc)
    for name in blocks:
        if name not in TB.t:
            fails.append(("table", "unknown check block %s" % name))
    # inline code must not carry a bare reported number
    for m in re.finditer(r"`([^`]*)`", re.sub(r"<!--.*?-->", " ", text, flags=re.S)):
        if re.fullmatch(r"\s*[+\-−]?\d+(?:\.\d+)?\s*(dB|cm|%|s|m|°|px|pp)?\s*", m.group(1)):
            fails.append(("prose", "bare number in inline code: `%s`" % m.group(1)))
    # 2. prose numbers
    for tok, rel in TB.rfacts:
        if tok not in (ROOT / rel).read_text():
            fails.append(("fact", "%s not in %s" % (tok, rel)))
    alltab = set()
    for name, tb in TB.t.items():
        if not name.startswith("test_"):
            alltab |= table_numbers(tb["rows"])
    n_prose = 0
    for sec in sections(text):
        title = sec.split("\n", 1)[0]
        own = set()
        for m in re.finditer(r"<!-- check:([\w]+) -->", sec):
            if m.group(1) in TB.t:
                own |= table_numbers(TB.t[m.group(1)]["rows"])
        allowed = alltab if section_no(sec) == 0 else own
        p = strip_prose(sec)
        for m in NUM_RE.finditer(p):
            sign, num, unit = m.group(1), m.group(2), m.group(3)
            n_prose += 1
            ctx = p[max(0, m.start() - 40): m.end() + 20].replace("\n", " ")
            if unit not in UNIT_OK:
                fails.append(("prose", "%s%s: unknown unit %r (section %r: ...%s...)" % (sign, num, unit, title[:40], ctx)))
                continue
            tok = sign.replace("−", "-").replace("±", "") + num
            if tok in allowed or (sign == "" and num in allowed):
                continue
            if fact_ok(TB, tok, num, p, m, section_no(sec)):
                continue
            fails.append(("prose", "%s has no source (section %r: ...%s...)" % (tok, title[:40], ctx)))
    # 3. claims
    fails += check_claims(TB, lang, text)
    # 4. required statements
    fails += check_required(lang, text)
    return {"lang": lang, "table_cells_checked": n_cells, "prose_numbers_checked": n_prose, "failures": fails}


def sentences(body):
    body = "\n".join(l for l in body.split("\n") if not l.lstrip().startswith("|"))
    body = re.sub(r"\n(?!\n|\s*[-|#*\[<])", " ", body)          # join hard-wrapped lines of one paragraph or list item
    return [x for x in re.split(r"(?<!\d)\.(?!\w)|(?<!\d)\.(?=\s)|[。;；\n]", body) if x.strip()]


# a negation governs a predicate only if it stands right before it: at most two plain words in between, no punctuation
NEG_EN = (r"\b(not|no|never|cannot|can't|neither|nor|fails? to|without)"
          r"(\s+(?!(?:it|they|this|that|which|but|and|so|yet|then|we|he|she|its|HE|H|D|DE|S|SE|L|LE)\b)[A-Za-z][\w-]*){0,5}\s+$")
NEG_ZH = r"(不|没有|未|无法|不能|并非|并未)[^，。；、,;:：（）()]{0,20}$"
# prohibited claims: (name, topic regexes that must all occur in the sentence, predicate regex); every predicate match must
# be governed by a negation directly before it (NEG_EN / NEG_ZH).
CLAIMS = {
    "en": [
        ("true scale", [r"\b(true|real|actual|absolute|metric) (metric )?scale\b"],
         r"\b(recover\w*|restor\w*|estimat\w*|determin\w*|fix\w*|learn\w*|correct\w*|find\w*|get\w*|obtain\w*)\b"),
        ("candidate gain across scenes", [r"\b(HE|candidate|the selected method)\b",
                                           r"\b(across|both|two|all|other) (scenes|scene)\b|cross-scene|\bfr1 and fr3\b"],
         r"\b(improv\w*|reduc\w*|lower\w*|holds?|held|generali[sz]\w*|reproduc\w*|carr\w* over|transfer\w*|better)\b"),
        ("exposure as pose gain", [r"\bexposure\b", r"\bpose (gain|improvement|benefit|contribution)\b"],
         r"\b(counted|attributed|treated|included|reflected|booked)\s+(as|in|under)\b|\bincludes?\b|\b(is|are)\s+(a\s+|the\s+)?pose gain"),
        ("map learning as translation", [r"\bmap(ping)? learning\b", r"\btranslation\b"],
         r"\b(contribut\w*|count\w*|attribut\w*)\b"),
        ("re-selection on test", [r"\btest\b"],
         r"\bre-?select\w*|\bselect\w* again|\bchos\w* again|\bre-?chos\w*|\bselect\w* (on|from|using|by|after) (the )?test"),
    ],
    "zh": [
        ("true scale", [r"(真实|实际|绝对|度量)尺度"], r"(恢复|估计|确定|找回|得到|学到|纠正)"),
        ("candidate gain across scenes", [r"(HE|候选)", r"(跨场景|两个场景|两场景|所有场景|其他场景|各场景|fr1 和 fr3)"],
         r"(改善|提升|降低|更好|成立|重现|延续|泛化|通过确认)"),
        ("exposure as pose gain", [r"曝光", r"位姿(增益|收益|贡献|改善)"], r"(计为|算作|归为|属于|计入|包含)"),
        ("map learning as translation", [r"地图学习", r"平移"], r"(贡献|计为|算作|归为)"),
        ("re-selection on test", [r"(test|测试)"], r"(重新选|再次选|改选|再选)"),
    ],
}


def check_claims(TB, lang, text):
    f = []
    T = TB.T
    body = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    neg, win = (NEG_EN, 60) if lang == "en" else (NEG_ZH, 25)
    # verdict wording
    vtok = "**not confirmed**" if lang == "en" else "**未通过确认（not confirmed）**"
    if vtok not in body:
        f.append(("claim", "missing %r" % vtok))
    for m in re.finditer(r"\bconfirmed\b", body, re.I):
        if body[max(0, m.start() - 4): m.start()].lower() != "not ":
            f.append(("claim", "affirmative 'confirmed' at ...%s..." % body[max(0, m.start() - 40): m.end() + 10].replace("\n", " ")))
    for m in re.finditer(r"通过确认|确认通过|已确认|得到确认|被确认", body):
        if not re.search(r"(未|没有|不)", body[max(0, m.start() - 2): m.start()]):
            f.append(("claim", "affirmative ZH confirmation at ...%s..." % body[max(0, m.start() - 30): m.end() + 10].replace("\n", " ")))
    # candidate: every "candidate = X" names candidate.json's candidate; no other method is called selected / the candidate
    cre = r"candidate = (\w+)" if lang == "en" else r"候选 = (\w+)"
    names = re.findall(cre, body)
    if len(names) < 2 or any(n != T.C for n in names):
        f.append(("claim", "candidate statements %s (need >= 2, all %s)" % (names, T.C)))
    others = [x for x in SCR + DOF if x != T.C]
    oth = "|".join(sorted(others, key=len, reverse=True))
    if lang == "en":
        bad = r"(?<![\w-])(%s)(?![\w-])\s+(is|was|were|are|becomes|became)\s+(the\s+)?(selected|chosen|candidate|picked)" % oth
        bad2 = (r"\b(select\w*|chose|chosen|pick\w*)\s+(method\s+)?(?<![\w-])(%s)(?![\w-])|"
                r"\b(candidate|selected method|chosen method|selection)\s*(is|was|=|:|becomes|became|goes to)\s*(the\s+)?(method\s+)?"
                r"(?<![\w-])(%s)(?![\w-])" % (oth, oth))
    else:
        bad = r"(?<![A-Za-z])(%s)(?![A-Za-z])\s*(被选|入选|是候选|当选|被选为)" % oth
        bad2 = (r"(选出|选中|选定|入选|选择)\s*(?<![A-Za-z])(%s)(?![A-Za-z])|"
                r"(候选|候选方法|选中的方法)\s*(是|为|=|：|:)\s*(?<![A-Za-z])(%s)(?![A-Za-z])" % (oth, oth))
    cw, ng = ((r"\b(candidate|selected method|chosen method|selection|winner)\b", r"\b(not|no|never|instead of|rather than|nor)\b")
              if lang == "en" else (r"(候选|选中的方法|入选方法)", r"(不|没有|未|而非|而不是)"))
    for s_ in sentences(body):
        hit = any(re.search(r_, s_) for r_ in (bad, bad2))
        for mm in re.finditer(cw, s_):
            seg = s_[mm.end(): mm.end() + 40]
            mo = re.search(r"(?<![\w-])(%s)(?![\w-])" % oth, seg)
            if mo and not re.search(ng, seg[:mo.start()]) and not re.match(r"\s*(=|is|是|为)?\s*%s\b" % T.C, seg):
                hit = True
        if hit:
            f.append(("claim", "another method named as selected: %s" % s_.strip()[:120]))
    # pairs: no passing pair described as failing, no failing pair described as passing (prose, 30 chars after the name)
    fp = T.verdict["result"]["failing_pairs"]
    fre_s, pre_s = ((r"\bfail\w*", r"(?<!not )(?<!n't )\bpass(es|ed|ing)?\b") if lang == "en"
                    else (r"(未通过|不通过|失败)", r"(?<![未不])通过"))
    for s_ in sentences(body):
        named = [pk for pk in T.verdict["result"]["pairs"] if re.search(re.escape(pk.replace("_", " ")) + r"(?!\d)", s_)]
        if named and all(pk in fp for pk in named) and re.search(pre_s, s_) and not re.search(fre_s, s_):
            f.append(("claim", "failing pair(s) %s described as passing: %s" % (named, s_.strip()[:120])))
        if named and not any(pk in fp for pk in named) and re.search(fre_s, s_) and not re.search(pre_s, s_):
            f.append(("claim", "passing pair(s) %s described as failing: %s" % (named, s_.strip()[:120])))
        for pk in T.verdict["result"]["pairs"]:
            for mm in re.finditer(re.escape(pk.replace("_", " ")) + r"(?!\d)", s_):
                after = s_[mm.end(): mm.end() + 30]
                before = re.split(r"[,;:()，；：（）]", s_[max(0, mm.start() - 40): mm.start()])[-1]
                if lang == "en":
                    fre, pre_ = r"\bfail\w*", r"(?<!not )\bpass(es|ed|ing)?\b"
                else:
                    fre, pre_ = r"(未通过|不通过|失败)", r"(?<![未不])通过"
                says_fail = re.search(fre, after) or re.search(fre, before)
                says_pass = re.search(pre_, after) or re.search(pre_, before)
                if pk in fp and says_pass and not says_fail:
                    f.append(("claim", "failing pair %s described as passing: %s" % (pk, s_.strip()[:120])))
                if pk not in fp and says_fail and not says_pass:
                    f.append(("claim", "passing pair %s described as failing: %s" % (pk, s_.strip()[:120])))
    # the verdict paragraph of section 5 names every pair with its ΔATE Rotation L5, failing pairs first
    q4 = next((x for x in sections(body) if section_no(x) == 5), "")
    vpar = "Verdict: **not confirmed**" if lang == "en" else "判定：**未通过确认（not confirmed）**"
    para = next((x for x in q4.split("\n\n") if vpar in x), None)
    if para is None:
        f.append(("claim", "verdict paragraph %r missing in section 5" % vpar))
    else:
        flat = para.replace("\n", " ")
        for pk, pv in T.verdict["result"]["pairs"].items():
            name = pk.replace("_", " ")
            val = fx(pv["ate_rot_diff_cm"], 3, True).replace("-", "−")
            if not re.search(re.escape(name) + r" ?[(（][^)）]{0,40}" + re.escape(val), flat):
                f.append(("claim", "verdict paragraph lacks %s with ΔATE %s" % (name, val)))
        lead = flat.split("fr1 k1", 1)[0]
        for pk in T.verdict["result"]["pairs"]:
            named_failing = pk.replace("_", " ") in lead
            if named_failing != (pk in fp):
                f.append(("claim", "pair %s %s among the failing pairs of the verdict paragraph" %
                          (pk, "wrongly" if named_failing else "not")))
    # cost label: every mention of a high-cost control is negated, and there is at least one
    if lang == "en":
        hits = [m.start() for m in re.finditer(r"high-cost control", body)]
        bad_ = [i for i in hits if body[max(0, i - 6): i] != "not a "]
    else:
        hits = [m.start() for m in re.finditer(r"高代价对照", body)]
        bad_ = [i for i in hits if body[max(0, i - 2): i] != "不是"]
    need(not any(T.verdict["result"]["cost"][sc]["high"] for sc in SCENES), "verdict says high-cost; the doc check assumes not")
    if not hits or bad_:
        f.append(("claim", "cost label: %d mentions, %d not negated" % (len(hits), len(bad_))))
    # prohibited claims, negation near the predicate
    for s_ in sentences(body):
        for name, topics, pred in CLAIMS[lang]:
            if not all(re.search(t_, s_, re.I) for t_ in topics):
                continue
            for mm in re.finditer(pred, s_, re.I):
                if not re.search(neg, s_[max(0, mm.start() - win): mm.start()], re.I):
                    f.append(("claim", "%s without a negation before %r: %s" % (name, mm.group(0), s_.strip()[:140])))
    return f


# required statements: tag -> (section number, EN regex, ZH regex); each tag exactly once, on one line, in that section
REQ = {
    "[V1]": (9, r"Revision V1.*gate_s03_k23_accepted\.json.*A吧", r"修订 V1.*gate_s03_k23_accepted\.json.*A吧"),
    "[ORDER]": (9, r"queue order.*tracker order.*independent", r"队列顺序.*tracker 顺序.*独立"),
    "[BUNDLE-E]": (9, r"wp4v2_bundle_20261214e.*make_k2\.py.*env\.sh.*bundle d", r"wp4v2_bundle_20261214e.*make_k2\.py.*env\.sh.*bundle d"),
    "[POWER]": (9, r"power cut.*19:57 CET.*T211.*rerun once.*ok", r"19:57 CET.*断电.*T211.*重跑一次.*ok"),
    "[HASH-NULL]": (9, r"condition_input_hash.*null.*116.*manifest", r"116.*condition_input_hash.*null.*清单"),
    "[CACHE-TIME]": (9, r"9\.35 s.*9\.25 s", r"9\.35 s.*9\.25 s"),
    "[LAMBDA-HASH]": (9, r"lambda\.json.*pre_test_extra_hashes\.json.*20:48:36 CET.*before the first test score",
                      r"lambda\.json.*pre_test_extra_hashes\.json.*20:48:36 CET.*早于第一个 test 分数"),
    "[COST-JSON]": (9, r"sealed_v2:test.*116", r"116.*sealed_v2:test"),
    "[DRIVER]": (9, r"580\.196\.07.*580\.178\.04", r"580\.196\.07.*580\.178\.04"),
    "[D1–D28]": (9, r"D1–D28.*§8", r"§8.*D1–D28"),
    "[TEST-ONCE]": (6, r"once.*pre_test_hashes\.json.*20:48:49 CET.*before the first test score",
                    r"只评分一次.*pre_test_hashes\.json.*20:48:49 CET.*早于第一个 test 分数"),
    "[RULE5]": (5, r"not confirmed.*No method of this round passes cross-scene confirmation.*no re-selection on test",
                r"未通过确认.*没有方法通过跨场景确认.*不在 test 上重新选择"),
    "[R0B]": (7, r"R0b Rotation L5 is outside tolerance.*\+0\.263 dB.*\+0\.293 cm.*report only",
              r"R0b Rotation L5 超出容差.*\+0\.263 dB.*\+0\.293 cm.*只报告"),
    "[HE-NOISE]": (7, r"−0\.621 cm.*2\.1 times.*\+0\.293 cm", r"−0\.621 cm.*\+0\.293 cm.*2\.1 倍"),
    "[LIM-SCENE]": (10, r"one scene", r"单场景"),
    "[LIM-SEED]": (10, r"one seed", r"单种子"),
    "[LIM-CONF]": (10, r"two seeds per", r"每格 2 个种子"),
    "[LIM-NOISE]": (10, r"non-determinism.*0\.2 cm and 0\.2 dB", r"非确定性.*0\.2 cm、0\.2 dB"),
    "[LIM-VAL]": (10, r"validation only.*once", r"只用 val.*一次"),
}


def check_required(lang, text):
    f = []
    secs = {section_no(x): x for x in sections(text)}
    for tag, (sno, en, zh) in REQ.items():
        n = text.count(tag)
        if n != 1:
            f.append(("required", "%s: tag occurs %d times (need 1)" % (tag, n)))
            continue
        sec = secs.get(sno, "")
        i = sec.find(tag)
        if i < 0:
            f.append(("required", "%s: not in section %d" % (tag, sno)))
            continue
        line = sec[i: sec.find("\n", i) if sec.find("\n", i) > 0 else len(sec)]
        if not re.search(en if lang == "en" else zh, line):
            f.append(("required", "%s: statement does not match %r" % (tag, en if lang == "en" else zh)))
    return f


def run_check(TB, texts):
    res = {lang: check_doc(TB, lang, t) for lang, t in texts.items()}
    return res


# ====================================================================================== negatives
def negative_list(texts, TB):
    """text mutations that the check must detect (each applied alone to one language)."""
    out = []

    def add(lang, old, new, what):
        t = texts[lang]
        if old not in t:
            out.append({"what": what, "lang": lang, "applied": False})
            return
        out.append({"what": what, "lang": lang, "applied": True, "texts": dict(texts, **{lang: t.replace(old, new, 1)})})

    def insert(lang, sec, sentence, what):
        add(lang, "\n## %d." % sec, "\n## %d.PLACEHOLDER" % sec, what)
        if out[-1]["applied"]:
            t = out[-1]["texts"][lang]
            k = t.index("PLACEHOLDER")
            e = t.index("\n", k)
            out[-1]["texts"][lang] = t[:k] + t[k + len("PLACEHOLDER"):e] + "\n\n" + sentence + "\n" + t[e:]

    # s08: figure blocks
    add("en", "narrowly (+0.231 and +0.222 cm;", "narrowly (+0.213 and +0.222 cm;",
        "changed number in a figure caption (EN, fig_selection)")
    add("zh", "fr3 +8.8 %，所以 HE", "fr3 +8.6 %，所以 HE", "changed number in body prose before the figures (ZH, §8 cost)")
    add("zh", "中位数 +6.9 %。", "中位数 +6.7 %。", "changed number in a figure caption (ZH, fig_cost)")   # s09 (A13)
    add("en", "![fig_confirm](figures/fig_confirm.png)", "![fig_confirm](figures/fig_cost.png)", "wrong image in a figure block (EN)")
    add("zh", "\n<!-- fig:fig_e3_pairs -->\n", "\n<!-- fig:fig_e3_pairz -->\n", "broken figure block (ZH)")
    # s08 round 2: all blocks removed; a block inside a table; a block before its section's last paragraph; order
    for lang in ("en", "zh"):
        t = texts[lang]
        allgone = FIG_RE.sub("\n", t)
        out.append({"what": "all figure blocks removed (%s)" % lang.upper(), "lang": lang, "applied": allgone != t,
                    "texts": dict(texts, **{lang: allgone})})
    t = texts["zh"]
    m = re.search(r"\n<!-- fig:fig_confirm -->.*?<!-- /fig -->\n", t, re.S)
    t2 = t[:m.start()] + "\n" + t[m.end():]
    a5, b5 = t2.find("\n## 5."), t2.find("\n## 6.")
    rows = list(re.finditer(r"\n\|[^\n]*\|(?=\n\|)", t2[a5:b5]))
    k = a5 + rows[len(rows) // 2].end()
    out.append({"what": "figure block inside a table (ZH, fig_confirm in §5)", "lang": "zh", "applied": bool(rows),
                "texts": dict(texts, zh=t2[:k] + m.group(0).rstrip("\n") + t2[k:])})
    t = texts["en"]
    m = re.search(r"\n<!-- fig:fig_e1_cells -->.*?<!-- /fig -->\n", t, re.S)
    t2 = t[:m.start()] + "\n" + t[m.end():]
    k = t2.rfind("\n\n", 0, m.start() - 1)
    out.append({"what": "figure block before the last paragraph of its section (EN, fig_e1_cells)", "lang": "en", "applied": True,
                "texts": dict(texts, en=t2[:k] + "\n" + m.group(0) + t2[k:])})
    t = texts["en"]
    mf = re.search(r"<!-- fig:fig_e2_lr -->.*?<!-- /fig -->", t, re.S)
    mg = re.search(r"<!-- fig:fig_e2_curves -->.*?<!-- /fig -->", t, re.S)
    out.append({"what": "two figure blocks in the wrong order (EN, §3)", "lang": "en", "applied": True,
                "texts": dict(texts, en=t[:mf.start()] + mg.group(0) + t[mf.end():mg.start()] + mf.group(0) + t[mg.end():])})
    # changed numbers
    for lang in ("en", "zh"):
        add(lang, "| HE | +0.005 | +0.700 |", "| HE | +0.005 | +0.710 |", "changed table number (rule 1, HE ΔP11 rot)")
        add(lang, {"en": "| fr1 k2 | -0.023 fail |", "zh": "| fr1 k2 | -0.023 不通过 |"}[lang], "| fr1 k2 | -0.233 ok |",
            "verdict row changed to pass")
        # s09 (A13): sign flip in a table cell; two rows swapped
        add(lang, "| HE | +0.005 | +0.700 |", "| HE | +0.005 | -0.700 |", "sign flipped in a table cell (rule 1, HE ΔP11 rot)")
        t = texts[lang]
        r1 = re.search(r"\n(\| fr1 k1 \| -0\.314 ok \|[^\n]*)\n(\| fr1 k2 \| -0\.023 [^\n]*)\n", t)
        out.append({"what": "two table rows swapped (verdict table, fr1 k1 / fr1 k2)", "lang": lang, "applied": bool(r1),
                    "texts": dict(texts, **{lang: t[:r1.start()] + "\n" + r1.group(2) + "\n" + r1.group(1) + "\n" + t[r1.end():]}) if r1 else None})
    add("zh", "λ = 1.41052e-4", "λ = 1.41520e-4", "lambda changed in prose (ZH)")
    add("en", "λ = 1.41052e-4", "λ = 1.4152e-4", "lambda changed in prose (EN)")
    add("zh", "ΔATE +0.293 cm（只报告", "ΔATE −0.293 cm（只报告", "sign flipped in prose (ZH, R0b)")
    add("en", "moves the centres by 6.05 cm on average", "moves the centres by 6.50 cm on average", "prose number changed (EN)")
    add("en", "(2 scenes × 6 conditions", "(3 scenes × 6 conditions", "small count changed (EN)")
    add("zh", "（2 个场景 × 6 个条件", "（3 个场景 × 6 个条件", "small count changed (ZH)")
    insert("en", 1, "Screening covered 7 scenes.", "unsourced small integer (EN)")
    insert("en", 4, "The term ran on 8875frames.", "number with an unknown unit (EN)")
    insert("en", 5, "HE improved 44 models.", "fact number used out of context (EN)")
    insert("en", 6, "HE reaches `20.71 dB` on test.", "number hidden in inline code (EN)")
    insert("en", 2, "| extra | 1.23 |\n|---|---|\n| row | 4.56 |", "unchecked table (EN)")
    # verdict written as confirmed
    add("en", "**not confirmed**", "**confirmed**", "verdict written as confirmed (EN)")
    add("zh", "**未通过确认（not confirmed）**", "**通过确认（confirmed）**", "verdict written as confirmed (ZH)")
    add("zh", "**未通过确认（not confirmed）**（`outputs", "**通过确认**（`outputs", "verdict written as confirmed, second place (ZH)")
    add("zh", "| fr3 k1 | +0.010 不通过 |", "| fr3 k1 | +0.010 ok |", "verdict cell flipped (ZH)")
    add("zh", "−0.023 cm）和 fr3 k1（+0.010 cm）；fr1 k1", "−0.023 cm）；fr1 k1", "failing pair dropped from the verdict (ZH)")
    insert("en", 5, "In this round fr3 k1 passes the rule.", "failing pair described as passing (EN)")
    # test number in a val table / val prose
    for lang in ("en", "zh"):
        add(lang, "| 19.878 | 0.7056 |", "| 19.79 | 0.7056 |", "test P11 (H Rotation L5, 19.79) in a val table")
    add("en", "Only HE passes rule 1.", "Only HE passes rule 1. On val HE reaches 20.55 dB on Rotation L5.", "test number as val prose (EN)")
    add("zh", "只有 HE 通过规则 1。", "只有 HE 通过规则 1。HE 在 val 上 Rotation L5 达到 20.55 dB。", "test number as val prose (ZH)")
    insert("en", 6, "On test HE gains +0.79 dB on Rotation L5.", "unsourced number in the test section (EN)")
    # deviation statements deleted or decoyed
    for tag in ("[POWER]", "[BUNDLE-E]", "[LAMBDA-HASH]", "[HASH-NULL]"):
        for lang in ("en", "zh"):
            t = texts[lang]
            i = t.find(tag)
            if i < 0:
                out.append({"what": "deviation %s deleted" % tag, "lang": lang, "applied": False})
                continue
            j, ls = t.find("\n", i), t.rfind("\n", 0, i)
            out.append({"what": "deviation %s deleted" % tag, "lang": lang, "applied": True, "texts": dict(texts, **{lang: t[:ls] + t[j:]})})
    insert("en", 1, "[RULE5] no re-selection on test.", "decoy required tag in another section (EN)")
    add("en", "[POWER] A power cut at about 19:57 CET", "[POWER] A short break at about 19:57 CET", "deviation statement emptied (EN)")
    # prohibited claims
    insert("en", 5, "HE reduces the wrong translation across scenes and improves the image in both scenes.", "HE gain across scenes (EN)")
    insert("en", 5, "In both scenes, HE improves pose.", "HE gain across scenes, reversed order (EN)")
    insert("zh", 5, "HE 在跨场景确认中降低了错误平移，两个场景都改善了画质。", "HE gain across scenes (ZH)")
    insert("zh", 5, "两个场景中 HE 都改善了位姿。", "HE gain across scenes, reversed order (ZH)")
    add("en", "**Q1 (where H's image gain comes from).**", "**Q1 (where H's image gain comes from).** The exposure part is counted as pose gain.",
        "exposure counted as pose gain (EN)")
    insert("en", 2, "The pose gain includes the exposure part.", "exposure in pose gain, other wording (EN)")
    insert("zh", 2, "曝光部分计为位姿增益。", "exposure counted as pose gain (ZH)")
    insert("en", 3, "Map learning counts as a translation contribution here.", "map learning as translation contribution (EN)")
    insert("en", 4, "The epipolar term recovers the true scale of the trajectory.", "true-scale claim (EN)")
    insert("en", 4, "The method recovers true metric scale, but does not run slowly.", "true-scale claim with a far negation (EN)")
    insert("zh", 4, "极线项恢复了真实尺度。", "true-scale claim (ZH)")
    insert("en", 6, "After inspecting test, HE was selected again.", "re-selection on test (EN)")
    insert("zh", 6, "看过 test 之后重新选择了 HE。", "re-selection on test (ZH)")
    add("en", "candidate = HE", "candidate = DE", "candidate changed (EN)")
    insert("en", 5, "DE was selected as the candidate.", "another method called selected (EN)")
    add("en", "not a high-cost", "a high-cost", "cost label flipped (EN)")
    # round-2 review examples
    insert("en", 5, "HE improves ATE by 0.2 cm.", "threshold value used as a result (EN)")
    insert("en", 5, "HE does not fail, it improves across both scenes.", "unrelated negation before the claim (EN)")
    insert("zh", 5, "HE 没有失败，在两个场景都改善了 ATE。", "unrelated negation before the claim (ZH)")
    insert("en", 5, "The candidate is DE.", "candidate named the other way round (EN)")
    insert("zh", 5, "候选是 DE。", "candidate named the other way round (ZH)")
    insert("en", 5, "The pair that passed was fr1 k2.", "failing pair described as passing, status before the name (EN)")
    insert("en", 3, "Rotation L5 is 9.99° here.", "condition level changed (EN)")
    insert("en", 9, "HE runs 7.34 cm better.", "condition-level number used as a result (EN)")
    # round-3 review examples
    insert("en", 1, "On Rotation L5, HE improves rotation error by 7.34°.", "condition level as an improvement, same section (EN)")
    insert("en", 5, "ATE improved by the 0.2 cm reported here.", "threshold misused after a generic word (EN)")
    insert("en", 5, "Our candidate remains DE.", "candidate named with another verb (EN)")
    insert("en", 5, "fr1 k2, despite being one of the confirmation pairs, passed.", "failing pair passing, status far from the name (EN)")
    insert("zh", 5, "fr3 k1 虽然是确认对之一，最后也通过了。", "failing pair passing, status far from the name (ZH)")
    return out


def expected_kind(what):
    """s09 (A13): the failure class a mutation must produce (detection by any other class, e.g. a side effect, does not count)"""
    w = what.lower()
    if "figure" in w and "before the figures" not in w:
        return "figure"
    if "table" in w or "verdict row" in w or "verdict cell" in w:
        return "table"
    if "deviation" in w or "required tag" in w:
        return "required"
    if any(k in w for k in ("prose", "small count", "unsourced", "unknown unit", "out of context", "inline code", "threshold",
                            "condition level", "condition-level")):
        return "prose"
    return "claim"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--negative", action="store_true")
    ap.add_argument("--draft", action="store_true", help="check the local EN draft instead of the synced mirror (iteration only; "
                    "the recorded RESULTS_CHECK.json must come from a run without --draft)")
    a = ap.parse_args()
    if a.draft:
        DOCS["en"] = EN_DRAFT
    try:
        TB = Tables(Truth())
    except Fail as e:
        print("SOURCE FAILURE: %s" % e)
        return 1
    if a.emit:
        p = RL / "orchestration" / "s07_tables.md"
        emit(TB, p)
        print("wrote %s (%d tables, %d facts)" % (p, len(TB.t), len(TB.facts)))
        return 0
    texts = {lang: p.read_text() for lang, p in DOCS.items()}
    base = run_check(TB, texts)
    draft_equal = EN_DRAFT.exists() and EN_DRAFT.read_bytes() == DOCS["en"].read_bytes()
    if not a.negative:
        ok = all(not r["failures"] for r in base.values()) and draft_equal and not a.draft
        out = {"result": "PASS" if ok else "FAIL", "stamp": run_stamp(), "tables": len(TB.t), "facts": len(TB.facts),
               "docs": {lang: {"path": str(DOCS[lang].relative_to(ROOT)), "sha256": sha256(DOCS[lang])} for lang in DOCS},
               "en_draft_equal_mirror": draft_equal,
               "inputs": {"candidate.json": sha256(O / "candidate.json"), "verdict.json": sha256(O / "verdict.json"),
                          "s07_common_depth.json": sha256(LOGS / "env" / "s07_common_depth.json")},
               "per_doc": base}
        (RL / "RESULTS_CHECK.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
        for lang, r in base.items():
            print("%s: cells %d, prose numbers %d, failures %d" % (lang, r["table_cells_checked"], r["prose_numbers_checked"], len(r["failures"])))
            for x in r["failures"][:60]:
                print("   ", x)
        print("EN draft == mirror:", draft_equal)
        print("RESULT", out["result"])
        return 0 if ok else 1
    if any(r["failures"] for r in base.values()):
        print("base check fails; fix the docs first")
        return 1
    res = []
    for m in negative_list(texts, TB):
        if not m["applied"]:
            res.append({"what": m["what"], "lang": m.get("lang"), "applied": False, "detected": False})
            continue
        r = run_check(TB, m["texts"])
        # a mutated text never matches the FIGURE_ASSERTS receipt; that failure alone must not count as a detection
        fl = [x for v in r.values() for x in v["failures"] if x[0] != "receipt"]
        ek = expected_kind(m["what"])
        res.append({"what": m["what"], "lang": m["lang"], "applied": True, "expected_kind": ek,
                    "kinds": sorted({x[0] for x in fl}), "detected": any(x[0] == ek for x in fl), "failures": fl[:5]})
    ok = all(x["applied"] and x["detected"] for x in res)
    (RL / "RESULTS_CHECK_negative.json").write_text(json.dumps({"result": "PASS" if ok else "FAIL", "stamp": run_stamp(), "n": len(res),
                                                                 "detected": sum(x["detected"] for x in res), "mutations": res},
                                                                indent=1, ensure_ascii=False))
    for x in res:
        print("%-8s %-5s %s" % ("DETECTED" if x["detected"] else ("NOT-APPL" if not x["applied"] else "MISSED"), x.get("lang"), x["what"]))
    print("RESULT", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
