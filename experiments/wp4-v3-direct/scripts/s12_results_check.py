#!/usr/bin/env python3
"""s10: build and number-check the WP4 v3 results doc, English and Chinese (local, read-only, CPU, stdlib only).

    python3 scripts/results_check.py --build      -> refine-logs/orchestration/s12_docs_src/build/results.md (EN) and
                                                     refine-logs/EXPERIMENT_RESULTS.md (ZH), from the templates
                                                     refine-logs/orchestration/s12_docs_src/results_{en,zh}.md.tmpl
                                                     (s12: audit fixes; the s10 templates in s10_docs_src/ are kept as
                                                     the s10/s11 record)
    python3 scripts/results_check.py              -> refine-logs/RESULTS_CHECK.json          (exit 1 on any failure)
    python3 scripts/results_check.py --negative   -> refine-logs/RESULTS_CHECK_negative.json (exit 1 if a mutation is missed)

Docs checked: EN = remote-mirror/docs/results.md (synced from tool wp4v3/docs/results.md; must be byte-identical to the
build output) and ZH = refine-logs/EXPERIMENT_RESULTS.md.

Every table is computed here from the step files (no number typed by hand):
  refine-logs/s03_tables.json (exp 1, val), s06_tables.json (3a), s07_tables.json (exp 2), s07b_tables.json (O12),
  s09_test_tables.json + s09_{exp1,s06,s07,s07b}_tables.json (test, report only), orchestration/s10_numbers.json
  (derived numbers, recomputed here by scripts/s10_numbers.py and compared), remote-mirror/outputs/{exp1/g1.json, g2.json,
  exp2/trigger.json, s05/r0_report.json} (= tool wp4v3/outputs/).
Checks per doc:
  1. tables: every `{{table:NAME}}` of the template is rendered after a `<!-- check:NAME -->` marker; in the doc each
     marked table must equal the emitted table (header, rows, every cell; verdict words included); every table name must
     be present in both docs;
  2. prose numbers: every number outside tables, inline code, HTML comments, dates, times, identifiers (k3, fr1, L5, s06,
     O12, E4, §5.3, :223 ...) must match a value of a checked table of the same "## " section (§0 may use any table), or a
     listed fact (computed from the files above, or a string that occurs verbatim in the named report file), at the
     token's own number of decimals (signed token = signed value; unsigned token = absolute value); integers <= 10 are
     structural;
  3. claims: the source's anti-claims (plan §1 end) and the two wrong readings named by the brief (O12 overturns the
     frozen verdict; 3b executed) may appear only with a negation in front;
  4. required statements: one per brief item that is not a table (deviations and events of item 9 one by one, test-once,
     val-only, 3b not run / Q4 unanswered, O12 qualifies, E9 wording, limitations, CET).
  5. figures (s11): --build inserts, at the end of its section, one block per figure of FIG_PLACE
         <!-- fig:NAME -->\n![NAME](LINK)\n\n<caption from figures/data/captions.json>\n<!-- /fig -->
     (EN link figures/NAME.png, ZH ../figures/NAME.png) and one sentence pointing to the figures after the preamble's
     first paragraph; the check requires each block exactly once, in its section, with the caption of captions.json,
     the PNG present in figures/, and no other figure block. Caption numbers are prose: rule 2 applies to them.
     Their values against the run files are checked by scripts/figure_asserts.py.
s12 hardening (audit A13-1): refuses to run under python -O (the asserts are checks); a negative control counts as caught
only if a failure of its own kind (table / prose / claim / required / figure) is reported; RESULTS_CHECK.json hashes
every input file that facts() and the tables read; a number in scientific notation must equal the value rounded to the
token's own mantissa digits (was +-5 %). Known residuals (accepted since s10, re-stated in s12): a prose number is bound to a value, not to
the sentence's subject or verdict, so a correct value in a wrong sentence is not caught; integers <= 10 in prose are
treated as structural and not checked. Wording and verdict words in prose are reviewed by the audit (A11), not here.
RESULTS_CHECK.json "sources" also lists every file the run opened (transitive reads included); rerun both checks after
the last change of any input (ORCHESTRATION.md and the step reports are inputs).
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import math
import re
import statistics as stt
import sys
from pathlib import Path

if not __debug__:
    sys.exit("results_check.py: do not run with python -O (its asserts are checks)")

# s12 (audit A13-1 round 2): record every file this run opens for reading, so RESULTS_CHECK.json can hash all actual
# inputs, including those read transitively by scripts/s10_numbers.py
import builtins as _bi
import io as _io
READS = set()
_open0 = _io.open


def _open_rec(file, mode="r", *a, **k):
    if isinstance(file, (str, Path)) and not any(c in mode for c in "wax+"):
        try:
            READS.add(Path(file).resolve())
        except OSError:
            pass
    return _open0(file, mode, *a, **k)


_io.open = _open_rec
_bi.open = _open_rec

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RL = ROOT / "refine-logs"
OR = RL / "orchestration"
O = ROOT / "remote-mirror" / "outputs"
SRC = OR / "s12_docs_src"
BUILD_EN = SRC / "build" / "results.md"
DOCS = {"en": ROOT / "remote-mirror" / "docs" / "results.md", "zh": RL / "EXPERIMENT_RESULTS.md"}
TMPL = {"en": SRC / "results_en.md.tmpl", "zh": SRC / "results_zh.md.tmpl"}
# s11 figures: name -> section number (order inside a section = order here)
FIG_PLACE = [("fig_exp1_offsets", 2), ("fig_exp1_branches", 2), ("fig_main_psnr", 3), ("fig_main_traj", 3),
             ("fig_o12", 4), ("fig_renders", 4), ("fig_exp2", 5), ("fig_r0", 6), ("fig_val_test", 7)]
FIG_CAPS = ROOT / "figures" / "data" / "captions.json"
S05_GPU = ROOT / "remote-mirror" / "outputs" / "s05" / "results" / "gpu_hours.json"
FIG_LINK = {"en": "figures/%s.png", "zh": "../figures/%s.png"}
FIG_SENT = {"en": ("The\nChinese version is `refine-logs/EXPERIMENT_RESULTS.md` (same numbers).",
                   "The\nChinese version is `refine-logs/EXPERIMENT_RESULTS.md` (same numbers). The figures (step s11) stand at "
                   "the end of the\nsections they belong to; they are drawn by `scripts/make_figures.py` from the same step "
                   "files and checked by\n`scripts/figure_asserts.py` (`refine-logs/FIGURE_ASSERTS.json`)."),
            "zh": ("同一脚本检查正文里的每个数字（`refine-logs/RESULTS_CHECK.json`）。",
                   "同一脚本检查正文里的每个数字（`refine-logs/RESULTS_CHECK.json`）。图（s11 步）放在各自所属小节的\n末尾，"
                   "由 `scripts/make_figures.py` 从同一批步骤文件画出，由 `scripts/figure_asserts.py` 核对\n"
                   "（`refine-logs/FIGURE_ASSERTS.json`）。")}

SC = ("fr1", "fr3")
COND4 = ["clean", "rot", "trans", "mixed"]
CL = {"clean": "Clean", "rot": "Rotation L5", "trans": "Translation L5", "mixed": "Mixed",
      "drift_scale": "Scale L4", "drift_yaw": "Yaw L4"}
E1C = ["Clean", "Rotation L5", "Translation L5", "Scale L4", "Yaw L4", "Exposure L5"]
MINUS = "\u2212"


def J(p):
    with open(p) as f:
        return json.load(f)


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fx(v, d, sign=False):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "—"
    s = (("%+." if sign else "%.") + str(d) + "f") % v
    if s.startswith("-"):
        s = MINUS + s[1:]
    if sign and float(s.replace(MINUS, "-")) == 0:
        s = "±" + s[1:] if s[0] in "+" + MINUS else s
    return s


def med(x):
    return stt.median(x)


# ====================================================================================== words
VW = {"成立": {"en": "holds", "zh": "成立"}, "方向一致但在噪声内": {"en": "within noise", "zh": "方向一致但在噪声内"},
      "不稳定": {"en": "unstable", "zh": "不稳定"}, "incomplete": {"en": "incomplete", "zh": "不完整"}}
DIR = {"minuend better": {"en": "first better", "zh": "前者更好"}, "minuend worse": {"en": "first worse", "zh": "前者更差"}}
YN = {True: {"en": "yes", "zh": "是"}, False: {"en": "no", "zh": "否"}}


def verdict_word(m, lang):
    """m = a metric block {verdict, direction?, per_scene{fr1,fr3:{verdict}}} of the step tables"""
    v = m["verdict"]
    w = VW[v][lang]
    if v == "不稳定":
        ps = m.get("per_scene") or {}
        if ps and all(ps.get(s, {}).get("verdict") for s in SC):
            inner = ", ".join("%s %s" % (s, VW[ps[s]["verdict"]][lang]) for s in SC) if lang == "en" else \
                "，".join("%s %s" % (s, VW[ps[s]["verdict"]][lang]) for s in SC)
            return "%s (%s)" % (w, inner) if lang == "en" else "%s（%s）" % (w, inner)
        return w
    d = m.get("direction")
    if not d:
        sign = m.get("sign")
        d = None if sign is None else ("minuend better" if sign > 0 else "minuend worse")
    if d:
        return "%s (%s)" % (w, DIR[d][lang]) if lang == "en" else "%s（%s）" % (w, DIR[d][lang])
    return w


def verdict_from_text(t, lang):
    """s09 summary stores verdicts as text: '成立 (minuend better)' / '不稳定 (fr1 成立, fr3 不稳定)'"""
    m = re.match(r"^(成立|方向一致但在噪声内|不稳定)(?: \((.*)\))?$", t.strip())
    if not m:
        raise ValueError(t)
    v, rest = m.group(1), m.group(2)
    blk = {"verdict": v}
    if rest in DIR:
        blk["direction"] = rest
    elif rest:
        ps = {}
        for part in rest.split(","):
            s, w = part.strip().split(" ", 1)
            ps[s] = {"verdict": w.strip()}
        blk["per_scene"] = ps
    return verdict_word(blk, lang)


# ====================================================================================== truth
class Truth:
    def __init__(self):
        self.s03 = J(RL / "s03_tables.json")
        self.s06 = J(RL / "s06_tables.json")
        self.s07 = J(RL / "s07_tables.json")
        self.s07b = J(RL / "s07b_tables.json")
        self.t_sum = J(RL / "s09_test_tables.json")
        self.t_e1 = J(RL / "s09_exp1_tables.json")
        self.t06 = J(RL / "s09_s06_tables.json")
        self.t07 = J(RL / "s09_s07_tables.json")
        self.t07b = J(RL / "s09_s07b_tables.json")
        self.num = J(OR / "s10_numbers.json")
        self.g1 = J(O / "exp1" / "g1.json")
        self.g2 = J(O / "g2.json")
        self.trig = J(O / "exp2" / "trigger.json")
        self.r0 = J(O / "s05" / "r0_report.json")
        self.check_numbers()

    def check_numbers(self):
        """s10_numbers.json must be what scripts/s10_numbers.py computes now from the same files"""
        spec = importlib.util.spec_from_file_location("s10n", HERE / "s10_numbers.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fresh = {"exp1_offsets": mod.exp1_offsets(), "cost": mod.cost(), "gpu": mod.gpu(), "edges": mod.edges(),
                 "s07_shift": mod.s07_shift(), "lock": mod.lock()}
        for k, v in fresh.items():
            if json.loads(json.dumps(v)) != self.num[k]:
                raise SystemExit("s10_numbers.json is stale in %s: rerun scripts/s10_numbers.py" % k)


# ====================================================================================== tables
H = {  # header cells per table, EN / ZH
    "e1_medians": (["Method", "Condition", "fr1 T−U", "fr1 R−U", "fr1 S−U", "fr1 R−T", "fr1 R−P00", "fr3 T−U", "fr3 R−U",
                    "fr3 S−U", "fr3 R−T", "fr3 R−P00"],
                   ["方法", "条件", "fr1 T−U", "fr1 R−U", "fr1 S−U", "fr1 R−T", "fr1 R−P00", "fr3 T−U", "fr3 R−U",
                    "fr3 S−U", "fr3 R−T", "fr3 R−P00"]),
    "e1_h": (["Scene", "Condition", "PSNR U", "PSNR T", "PSNR R", "PSNR S", "old P00", "centre RMSE U / T / R / S (cm)",
              "common-support ΔMAE T / R / S (mm)"],
             ["场景", "条件", "PSNR U", "PSNR T", "PSNR R", "PSNR S", "旧 P00", "中心 RMSE U / T / R / S（cm）",
              "公共支撑 ΔMAE T / R / S（mm）"]),
    "e1_offsets": (["Method", "Condition", "fr1 ‖t̂‖ (cm)", "fr1 R angle (°)", "fr1 ‖t_R‖ (cm)", "fr3 ‖t̂‖ (cm)",
                    "fr3 R angle (°)", "fr3 ‖t_R‖ (cm)"],
                   ["方法", "条件", "fr1 ‖t̂‖（cm）", "fr1 R 角度（°）", "fr1 ‖t_R‖（cm）", "fr3 ‖t̂‖（cm）",
                    "fr3 R 角度（°）", "fr3 ‖t_R‖（cm）"]),
    "g1": (["Condition", "fr1 T−U", "fr1 R−U", "fr3 T−U", "fr3 R−U", "rule met in both scenes"],
           ["条件", "fr1 T−U", "fr1 R−U", "fr3 T−U", "fr3 R−U", "两个场景都满足"]),
    "m_methods": (["Scene", "Condition", "Method", "PSNR", "SSIM", "LPIPS", "centre RMSE (cm)", "rot. error (°)",
                   "RPE1 t (cm)", "RPE10 t (cm)", "depth MAE own (m)"],
                  ["场景", "条件", "方法", "PSNR", "SSIM", "LPIPS", "中心 RMSE（cm）", "旋转误差（°）", "RPE1 t（cm）",
                   "RPE10 t（cm）", "自身深度 MAE（m）"]),
    "m_verdicts": (["Comparison", "Condition", "PSNR fr1 / fr3 (dB)", "PSNR verdict", "centre RMSE fr1 / fr3 (cm)",
                    "centre verdict", "common depth MAE fr1 / fr3 (mm)"],
                   ["比较", "条件", "PSNR fr1 / fr3（dB）", "PSNR 判定", "中心 RMSE fr1 / fr3（cm）", "中心判定",
                    "公共深度 MAE fr1 / fr3（mm）"]),
    "m_keep": (["Comparison", "fr1 ΔPSNR / ΔMAE mm / Δcov pp", "fr1 keeps", "fr3 ΔPSNR / ΔMAE mm / Δcov pp", "fr3 keeps",
                "保持 (both scenes)"],
               ["比较", "fr1 ΔPSNR / ΔMAE mm / Δcov pp", "fr1 保持", "fr3 ΔPSNR / ΔMAE mm / Δcov pp", "fr3 保持",
                "保持（两场景）"]),
    "m_traj": (["Scene", "Condition", "input X", "Robust Y", "Uniform", "Robust end state", "Uniform end state"],
               ["场景", "条件", "输入 X", "Robust Y", "Uniform", "Robust 结束状态", "Uniform 结束状态"]),
    "g2_edges": (["Scene", "accepted / candidate edges", "rejected", "median edge error (cm / °)", "fallback frames"],
                 ["场景", "接受边 / 候选边", "拒绝比例", "边误差中位数（cm / °）", "回退帧"]),
    "g2": (["Condition", "(1a) Robust−Frozen PSNR medians fr1 / fr3", "(1a)", "(1b) Robust(c)−Robust(Clean) centre medians",
            "(1b)", "in D*", "(2a)", "(2b) Uniform−Robust centre medians", "(2b)"],
           ["条件", "(1a) Robust−Frozen PSNR 中位数 fr1 / fr3", "(1a)", "(1b) Robust(c)−Robust(Clean) 中心中位数",
            "(1b)", "属于 D*", "(2a)", "(2b) Uniform−Robust 中心中位数", "(2b)"]),
    "o12": (["Comparison", "Condition", "PSNR fr1 / fr3 (dB)", "PSNR verdict", "centre RMSE fr1 / fr3 (cm)",
             "centre verdict"],
            ["比较", "条件", "PSNR fr1 / fr3（dB）", "PSNR 判定", "中心 RMSE fr1 / fr3（cm）", "中心判定"]),
    "x_trigger": (["Scene", "Rotation L5", "Translation L5", "Mixed", "Δ (mean)"],
                  ["场景", "Rotation L5", "Translation L5", "Mixed", "Δ（均值）"]),
    "x_verdicts": (["Comparison", "Condition", "PSNR fr1 / fr3 (dB)", "PSNR verdict", "centre 1… fr1 / fr3 (cm)",
                    "centre 1… verdict", "RPE1 t fr1 / fr3 (cm)"],
                   ["比较", "条件", "PSNR fr1 / fr3（dB）", "PSNR 判定", "中心 1… fr1 / fr3（cm）", "中心 1… 判定",
                    "RPE1 t fr1 / fr3（cm）"]),
    "x_seg": (["Comparison", "Condition", "fr1 seg 1 / 2 / 3 / 4", "fr3 seg 1 / 2 / 3 / 4", "last frame fr1 / fr3 (cm)",
               "last-frame angle fr1 / fr3 (°)", "|common shift| fr1 / fr3 (cm)"],
              ["比较", "条件", "fr1 段 1 / 2 / 3 / 4", "fr3 段 1 / 2 / 3 / 4", "末帧 fr1 / fr3（cm）",
               "末帧角度 fr1 / fr3（°）", "|共同位移| fr1 / fr3（cm）"]),
    "r0": (["Run", "P00 v3 / v2 (dB)", "ΔP00", "aligned ATE v3 / v2 (cm)", "ΔATE", "Δcov (pp)", "within N9", "U PSNR v3"],
           ["运行", "P00 v3 / v2（dB）", "ΔP00", "对齐 ATE v3 / v2（cm）", "ΔATE", "Δcov（pp）", "在 N9 容差内", "U PSNR v3"]),
    "t_main": (["Experiment", "Comparison", "Condition", "val PSNR fr1 / fr3", "val verdict", "test PSNR fr1 / fr3",
                "test verdict"],
               ["实验", "比较", "条件", "val PSNR fr1 / fr3", "val 判定", "test PSNR fr1 / fr3", "test 判定"]),
    "t_weaker": (["Experiment", "Comparison", "Condition", "val medians fr1 / fr3", "val verdict", "test medians fr1 / fr3",
                  "test verdict"],
                 ["实验", "比较", "条件", "val 中位数 fr1 / fr3", "val 判定", "test 中位数 fr1 / fr3", "test 判定"]),
    "t_g1": (["Condition", "val fr1 T−U / R−U", "val fr3 T−U / R−U", "test fr1 T−U / R−U", "test fr3 T−U / R−U",
              "rule met on test"],
             ["条件", "val fr1 T−U / R−U", "val fr3 T−U / R−U", "test fr1 T−U / R−U", "test fr3 T−U / R−U", "test 上满足"]),
    "c_gpu": (["Step", "What", "GPU wall in the step files (s)", "GPU h (step report)"],
              ["步骤", "内容", "步骤文件中的 GPU 时长（s）", "GPU 小时（步骤报告）"]),
    "c_method": (["Method", "runs", "P-map wall (s)", "training (s)", "P-solve CPU wall (s)", "Gaussians", "peak VRAM alloc / reserved (MB)"],
                 ["方法", "运行数", "P-map 时长（s）", "训练（s）", "P-solve CPU 时长（s）", "高斯数", "峰值显存 分配 / 保留（MB）"]),
}
METH = {"frozen": "Frozen", "nf": "NF", "robust": "Robust", "robust_origpc": "Robust/orig. cloud", "robust_nf": "Robust+NF",
        "cf": "CF", "cl": "CL", "robust_ks": "Robust known start"}
CMP = {"robust-nf": "Robust − NF", "robust-frozen": "Robust − Frozen", "nf-frozen": "NF − Frozen",
       "robust_origpc-robust": "Robust/orig. cloud − Robust", "robust_nf-robust": "Robust+NF − Robust",
       "cl-cf": "CL − CF", "cl-(cf∘S)": "CL − (CF∘S)", "cf-nf": "CF − NF", "robust_ks-robust": "Robust known start − Robust"}


def cmpname(c):
    return CMP.get(c, c)


def pair(a, b, d, sign=True):
    return "%s / %s" % (fx(a, d, sign), fx(b, d, sign))


class Tables:
    """each builder returns (rows_neutral, raw_values); rows contain either str or ('w', key) words resolved per language"""

    def __init__(self, T):
        self.T = T
        self.raw = {}

    def build(self, name, lang):
        rows, raw = getattr(self, "t_" + name)(lang)
        self.raw[name] = raw
        hdr = H[name][0 if lang == "en" else 1]
        for r in rows:
            assert len(r) == len(hdr), (name, r)
        return hdr, rows

    def md(self, name, lang):
        hdr, rows = self.build(name, lang)
        out = ["| " + " | ".join(hdr) + " |", "|" + "|".join("---" for _ in hdr) + "|"]
        out += ["| " + " | ".join(r) + " |" for r in rows]
        return "\n".join(out)

    # ---------------- exp 1
    def t_e1_medians(self, lang):
        rows, raw = [], []
        for m in ("H", "HE"):
            for c in E1C:
                r = [m, c]
                for s in SC:
                    cell = self.T.s03["cells"]["%s|%s|%s" % (m, s, c)]
                    for b in ("T-U", "R-U", "S-U", "R-T", "R-P00"):
                        v = cell[b]["median"]
                        r.append(fx(v, 2, True))
                        raw.append(v)
                rows.append(r)
        return rows, raw

    def t_e1_h(self, lang):
        rows, raw = [], []
        for s in SC:
            for c in E1C:
                cell = self.T.s03["cells"]["H|%s|%s" % (s, c)]
                vals = [cell["psnr_U"], cell["psnr_T"], cell["psnr_R"], cell["psnr_S"], cell["P00_old_psnr"]]
                cr = [cell["centre_rmse_cm_%s" % b] for b in "UTRS"]
                dm = [cell["cs_dmae_mm_%s" % b] for b in "TRS"]
                raw += vals + cr + dm
                rows.append([s, c] + [fx(v, 2) for v in vals] + [" / ".join(fx(v, 2) for v in cr),
                                                                  " / ".join(fx(v, 1, True) for v in dm)])
        return rows, raw

    def t_e1_offsets(self, lang):
        rows, raw = [], []
        cells = self.T.num["exp1_offsets"]["cells"]
        for m in ("H", "HE"):
            for c in E1C:
                r = [m, c]
                for s in SC:
                    cell = cells["%s|%s|%s" % (m, s, c)]
                    for f in ("t_hat_cm", "R_angle_deg", "R_t_cm"):
                        v = cell[f]["median"]
                        r.append(fx(v, 2))
                        raw.append(v)
                rows.append(r)
        return rows, raw

    def t_g1(self, lang):
        rows, raw = [], []
        for c in ("Clean", "Rotation L5", "Translation L5"):
            g = self.T.g1["conditions"][c]
            vals = [g["fr1"]["median_T_minus_U_db"], g["fr1"]["median_R_minus_U_db"], g["fr3"]["median_T_minus_U_db"],
                    g["fr3"]["median_R_minus_U_db"]]
            raw += vals
            rows.append([c] + [fx(v, 3, True) for v in vals] + [YN[bool(g["both_scenes"])][lang]])
        return rows, raw

    # ---------------- main 3a
    def t_m_methods(self, lang):
        rows, raw = [], []
        runs = self.T.s06["runs"]
        for s in SC:
            for c in COND4:
                for m in ("frozen", "nf", "robust"):
                    rr = [r for r in runs if r["scene"] == s and r["cond"] == c and r["method"] == m]
                    assert len(rr) == 3, (s, c, m)
                    f = ["U_psnr", "U_ssim", "U_lpips", "centre_rmse_cm", "rot_err_mean_deg", "rpe1_trans_cm",
                         "rpe10_trans_cm", "U_depth_mae_own_m"]
                    v = [med([r[k] for r in rr]) for k in f]
                    raw += v
                    rows.append([s, CL[c], METH[m], fx(v[0], 2), fx(v[1], 3), fx(v[2], 3), fx(v[3], 2), fx(v[4], 2),
                                 fx(v[5], 2), fx(v[6], 2), fx(v[7], 3)])
        return rows, raw

    def t_m_verdicts(self, lang):
        rows, raw = [], []
        for key, c in self.T.s06["comparisons"].items():
            p, ce = c["psnr"], c["centre_rmse_cm"]
            dm = c["other"]["depth_mae_common_mm"]["medians"]
            raw += [p["medians"]["fr1"], p["medians"]["fr3"], ce["medians"]["fr1"], ce["medians"]["fr3"], dm["fr1"], dm["fr3"]]
            rows.append([cmpname(c["comparison"]), CL[c["cond"]], pair(p["medians"]["fr1"], p["medians"]["fr3"], 3),
                         verdict_word(p, lang), pair(ce["medians"]["fr1"], ce["medians"]["fr3"], 3), verdict_word(ce, lang),
                         pair(dm["fr1"], dm["fr3"], 1)])
        return rows, raw

    def t_m_keep(self, lang):
        rows, raw = [], []
        for key in ("robust-nf|clean", "robust-frozen|clean", "nf-frozen|clean"):
            k = self.T.s06["comparisons"][key]["keep_clean"]
            r = [cmpname(key.split("|")[0])]
            for s in SC:
                ps = k["per_scene"][s]
                v = [ps["d_psnr_median"], ps["d_common_mae_mm_median"], ps["d_coverage_pp_median"]]
                raw += v
                r += ["%s / %s / %s" % (fx(v[0], 3, True), fx(v[1], 2, True), fx(v[2], 3, True)), YN[ps["keep"]][lang]]
            r.append(YN[k["keep"]][lang])
            rows.append(r)
        return rows, raw

    def t_m_traj(self, lang):
        rows, raw = [], []
        tj = self.T.s06["trajectory_only"]
        for s in SC:
            for c in ("clean", "rot", "trans", "mixed", "drift_scale", "drift_yaw"):
                rr = [t for t in tj if t["scene"] == s and (t["cond"] == c or t["cond"].startswith(c + "_"))]
                assert len(rr) == 3, (s, c)
                v = [med([t["X_centre_rmse_cm"] for t in rr]), med([t["robust"]["centre_rmse_cm"] for t in rr]),
                     med([t["uniform"]["centre_rmse_cm"] for t in rr])]
                raw += v
                es_r = "/".join(sorted({t["robust"]["end_state"] for t in rr}))
                es_u = "/".join(sorted({t["uniform"]["end_state"] for t in rr}))
                rows.append([s, CL[c]] + [fx(x, 2) for x in v] + [es_r, es_u])
        return rows, raw

    def t_g2_edges(self, lang):
        rows, raw = [], []
        e = self.T.num["edges"]
        for s in SC:
            p = e["per_scene"][s]
            raw += [p["n_accepted_pooled"], p["n_candidates_pooled"], 100 * p["rejected_fraction"],
                    100 * e["accepted_fraction"][s], p["edge_trans_median_cm"], p["edge_rot_median_deg"], 100 * p["fallback_fraction"]]
            rows.append([s, "%d / %d (%s %%)" % (p["n_accepted_pooled"], p["n_candidates_pooled"], fx(100 * e["accepted_fraction"][s], 1)),
                         "%s %%" % fx(100 * p["rejected_fraction"], 1),
                         "%s / %s" % (fx(p["edge_trans_median_cm"], 3), fx(p["edge_rot_median_deg"], 3)),
                         "%s %%" % fx(100 * p["fallback_fraction"], 1)])
        return rows, raw

    def t_g2(self, lang):
        rows, raw = [], []
        for c in COND4:
            g = self.T.g2["conditions"][c]
            a = g["1a"]["medians"]
            raw += [a["fr1"], a["fr3"]]
            b = g["1b"]
            if "medians" in b:
                raw += [b["medians"]["fr1"], b["medians"]["fr3"]]
                bm = pair(b["medians"]["fr1"], b["medians"]["fr3"], 3)
            else:
                bm = "n/a" if lang == "en" else "不适用"
            u = g["2b"]["medians"]
            raw += [u["fr1"], u["fr3"]]
            rows.append([CL[c], pair(a["fr1"], a["fr3"], 3), YN[bool(g["1a"]["holds"])][lang], bm,
                         YN[bool(b["holds"])][lang], YN[bool(g["condition_1"])][lang], YN[bool(g["2a"]["holds"])][lang],
                         pair(u["fr1"], u["fr3"], 3), YN[bool(g["2b"]["holds"])][lang]])
        return rows, raw

    # ---------------- O12
    def t_o12(self, lang):
        rows, raw = [], []
        for c in self.T.s07b["comparisons"]:
            p, ce = c["psnr"], c["centre_rmse_cm"]
            raw += [p["medians"]["fr1"], p["medians"]["fr3"], ce["medians"]["fr1"], ce["medians"]["fr3"]]
            rows.append([c["comparison"], c["cond"], pair(p["medians"]["fr1"], p["medians"]["fr3"], 3), verdict_word(p, lang),
                         pair(ce["medians"]["fr1"], ce["medians"]["fr3"], 3), verdict_word(ce, lang)])
        return rows, raw

    # ---------------- exp 2
    def t_x_trigger(self, lang):
        rows, raw = [], []
        for s in SC:
            ps = self.T.trig["per_scene"][s]
            by = {p["cond"]: p["cl_minus_cf_cm"] for p in ps["pairs"]}
            v = [by["rot"], by["trans"], by["mixed"], ps["delta_cm"]]
            raw += v
            rows.append([s] + [fx(x, 3, True) for x in v])
        return rows, raw

    def t_x_verdicts(self, lang):
        rows, raw = [], []
        for key, c in self.T.s07["comparisons"].items():
            p, ce = c["psnr"], c["centre_1on_cm"]
            r1 = c["other"]["rpe1_t_cm"]["medians"]
            raw += [p["medians"]["fr1"], p["medians"]["fr3"], ce["medians"]["fr1"], ce["medians"]["fr3"], r1["fr1"], r1["fr3"]]
            rows.append([cmpname(c["comparison"]), CL[c["cond"]], pair(p["medians"]["fr1"], p["medians"]["fr3"], 3),
                         verdict_word(p, lang), pair(ce["medians"]["fr1"], ce["medians"]["fr3"], 3), verdict_word(ce, lang),
                         pair(r1["fr1"], r1["fr3"], 3)])
        return rows, raw

    def t_x_seg(self, lang):
        rows, raw = [], []
        for key, c in self.T.s07["comparisons"].items():
            sg = c["seg_centre_diff_median_cm"]
            lc = c["other"]["last_centre_cm"]["medians"]
            lr = c["other"]["last_rot_deg"]["medians"]
            cs = c["other"]["common_shift_norm_cm"]["medians"]
            raw += sg["fr1"] + sg["fr3"] + [lc["fr1"], lc["fr3"], lr["fr1"], lr["fr3"], cs["fr1"], cs["fr3"]]
            rows.append([cmpname(c["comparison"]), CL[c["cond"]], " / ".join(fx(x, 2, True) for x in sg["fr1"]),
                         " / ".join(fx(x, 2, True) for x in sg["fr3"]), pair(lc["fr1"], lc["fr3"], 2),
                         pair(lr["fr1"], lr["fr3"], 2), pair(cs["fr1"], cs["fr3"], 2)])
        return rows, raw

    # ---------------- R0
    def t_r0(self, lang):
        rows, raw = [], []
        for r in self.T.r0["rows"]:
            v3, v2, d = r["v3"], r["v2"], r["delta"]
            raw += [v3["P00_psnr"], v2["P00_psnr"], d["P00_psnr_db"], v3["aligned_ate_cm"], v2["aligned_ate_cm"],
                    d["aligned_ate_cm"], d["coverage_pp"], v3["U_psnr"]]
            w = r["within"]
            within = YN[True][lang] if r["all_within"] else (
                ("P00 %s, ATE %s, cov. %s" % tuple(YN[w[k]]["en"] for k in ("P00_psnr_db", "aligned_ate_cm", "coverage_pp")))
                if lang == "en" else
                ("P00 %s，ATE %s，覆盖率 %s" % tuple(YN[w[k]]["zh"] for k in ("P00_psnr_db", "aligned_ate_cm", "coverage_pp"))))
            rows.append([r["run_id"], "%s / %s" % (fx(v3["P00_psnr"], 3), fx(v2["P00_psnr"], 3)), fx(d["P00_psnr_db"], 3, True),
                         "%s / %s" % (fx(v3["aligned_ate_cm"], 3), fx(v2["aligned_ate_cm"], 3)), fx(d["aligned_ate_cm"], 3, True),
                         fx(d["coverage_pp"], 2, True), within, fx(v3["U_psnr"], 3)])
        return rows, raw

    # ---------------- test
    def t_t_main(self, lang):
        rows, raw = [], []
        for ex, V, T in (("s06", self.T.s06, self.T.t06), ("s07", self.T.s07, self.T.t07)):
            for key, c in V["comparisons"].items():
                t = T["comparisons"][key]
                vp, tp = c["psnr"], t["psnr"]
                raw += [vp["medians"][s] for s in SC] + [tp["medians"][s] for s in SC]
                rows.append([ex, cmpname(c["comparison"]), CL[c["cond"]], pair(vp["medians"]["fr1"], vp["medians"]["fr3"], 3),
                             verdict_word(vp, lang), pair(tp["medians"]["fr1"], tp["medians"]["fr3"], 3), verdict_word(tp, lang)])
        tb = {(c["comparison"], c["cond"]): c for c in self.T.t07b["comparisons"]}
        for c in self.T.s07b["comparisons"]:
            t = tb[(c["comparison"], c["cond"])]
            vp, tp = c["psnr"], t["psnr"]
            raw += [vp["medians"][s] for s in SC] + [tp["medians"][s] for s in SC]
            rows.append(["O12", c["comparison"], c["cond"], pair(vp["medians"]["fr1"], vp["medians"]["fr3"], 3),
                         verdict_word(vp, lang), pair(tp["medians"]["fr1"], tp["medians"]["fr3"], 3), verdict_word(tp, lang)])
        return rows, raw

    def t_t_weaker(self, lang):
        rows, raw = [], []
        for r in self.T.t_sum["val_vs_test"]:
            if r["val_verdict"].split(" ")[0] == r["test_verdict"].split(" ")[0]:
                continue
            raw += [r["val_medians"][s] for s in SC] + [r["test_medians"][s] for s in SC]
            ex = "O12" if r["experiment"] == "s07b" else r["experiment"]
            rows.append([ex, cmpname(r["comparison"]), r["condition"], pair(r["val_medians"]["fr1"], r["val_medians"]["fr3"], 3),
                         verdict_from_text(r["val_verdict"], lang), pair(r["test_medians"]["fr1"], r["test_medians"]["fr3"], 3),
                         verdict_from_text(r["test_verdict"], lang)])
        return rows, raw

    def t_t_g1(self, lang):
        rows, raw = [], []
        for r in self.T.t_sum["exp1_G1_inputs_val_and_test"]:
            v = [r["val_fr1_T-U"], r["val_fr1_R-U"], r["val_fr3_T-U"], r["val_fr3_R-U"], r["test_fr1_T-U"], r["test_fr1_R-U"],
                 r["test_fr3_T-U"], r["test_fr3_R-U"]]
            raw += v
            rows.append([r["condition"], pair(v[0], v[1], 3), pair(v[2], v[3], 3), pair(v[4], v[5], 3), pair(v[6], v[7], 3),
                         YN[bool(r["test_rule_met"])][lang]])
        return rows, raw

    # ---------------- cost
    def t_c_gpu(self, lang):
        g = self.T.num["gpu"]
        q = dict(g["queue_wall_s"])
        # s12 (audit A9-8): s05's GPU wall is in its step file, which s10_numbers lists as a source but did not copy
        q.setdefault("s05", J(S05_GPU)["total_gpu_wall_s"])
        what = {"s03": ("experiment 1: 72 re-scorings + E4 checks", "实验一：72 个模型重评分 + E4 检查"),
                "s05": ("smokes, R0 (4 trainings), bundle-c diagnostics", "冒烟测试、R0（4 次训练）、bundle c 诊断"),
                "s06": ("main 3a: 84 trainings + val scoring", "主实验 3a：84 次训练 + val 评分"),
                "s07": ("experiment 2: 48 trainings + val scoring", "实验二：48 次训练 + val 评分"),
                "s07b": ("O12: T/R scoring of 72 models", "O12：72 个模型的 T/R 评分"),
                "s09": ("test once: 280 scoring jobs", "test 一次：280 个评分作业")}
        rows, raw = [], []
        for st in ("s03", "s05", "s06", "s07", "s07b", "s09"):
            qs = q.get(st)
            h = g["reported_h"][st]
            raw += [h] + ([qs] if qs is not None else [])
            rows.append([st, what[st][0 if lang == "en" else 1], fx(qs, 1) if qs is not None else "—", fx(h, 2)])
        raw.append(g["cumulative_h"])
        rows.append(["Σ" if lang == "en" else "合计", "all GPU work of the round" if lang == "en" else "本轮全部 GPU 工作", "—",
                     "%s / %s" % (fx(g["cumulative_h"], 2), fx(g["ceiling_h"], 1))])
        raw.append(g["ceiling_h"])
        return rows, raw

    def t_c_method(self, lang):
        rows, raw = [], []
        pm = self.T.num["cost"]["per_method"]
        for m in ("frozen", "nf", "robust", "robust_origpc", "robust_nf", "cf", "cl", "robust_ks"):
            o = pm[m]
            v = [o["pmap_s"]["median"], o["train_s"]["median"], o["psolve_s"]["median"] if "psolve_s" in o else None,
                 o["n_gaussians"]["median"], o["vram_alloc_mb"]["median"], o["vram_res_mb"]["median"]]
            raw += [x for x in v if x is not None] + [o["n_runs"]]
            rows.append([METH[m], str(o["n_runs"]), fx(v[0], 1), fx(v[1], 1), fx(v[2], 1) if v[2] is not None else "—",
                         "%d" % round(v[3]), "%s / %s" % (fx(v[4], 0), fx(v[5], 0))])
        return rows, raw


TABLE_NAMES = list(H.keys())


# ====================================================================================== facts (prose numbers)
def report_has(fname, s):
    return s in (OR / fname).read_text()


def facts(T):
    """value -> source; computed from the step files or verbatim in a step report"""
    F = []

    def add(v, src):
        F.append((float(v), src))

    n = T.num
    # rule constants (DECISIONS / EXPERIMENT_PLAN §5)
    for v in (0.3, 0.2, 5, 1, 60, 255, 32, 32.0, 30000, 1e-4):
        add(v, "EXPERIMENT_PLAN §5 / DECISIONS (frozen constants)")
    # counts from step files
    e = J(O / "exp1" / "s03_estimate.json")
    add(e["n_models"], "s03_estimate n_models")
    add(e["n_A_json"], "s03_estimate n_A_json")
    sc = J(O / "exp1" / "s03_score.json")
    add(sc["n_scorings"], "s03_score n_scorings")
    x = J(O / "exp1" / "s03_explicit.json")
    add(x["n_views"], "s03_explicit n_views")
    add(x["n_views_pass"], "s03_explicit n_views_pass")
    add(24, "E6 24/24 fixed models (s03_estimate / s03_report)")
    c6 = J(O / "s06" / "checks.json")
    add(c6["n_runs"], "s06 checks n_runs")
    add(72, "s06 core runs (84 - 12 optional), DECISIONS / s06_report")
    add(12, "s06 optional controls")
    add(66, "s06 runs after the minimal 6 (s06_report)")
    c7 = J(O / "s07" / "checks.json")
    add(c7["n_runs"], "s07 checks n_runs")
    add(28, "s07 k4/k5 runs (trigger.json n_runs_if_triggered)")
    add(14, "s07 k3 runs")
    add(T.trig["n_runs_if_triggered"], "trigger.json")
    sc9 = J(O / "test" / "s09_score.json")
    add(sc9["n_jobs"], "s09_score n_jobs")
    add(sc9["n_branch_scorings"], "s09_score n_branch_scorings")
    lk = n["lock"]
    add(lk["n_files"], "test_lock n_files")
    add(lk["n_cost_json"], "test_lock n_cost_json")
    add(lk["access"]["earliest_minus_lock_s"], "s09_access earliest_minus_lock_s")
    vs = T.t_sum["val_vs_test_summary"]
    for k in ("n", "n_consistent", "n_image_metric", "n_image_metric_consistent"):
        add(vs[k], "s09_test_tables val_vs_test_summary " + k)
    add(22, "s09: 22 image comparisons stay 成立 on test (26 - 4)")
    add(J(O / "test" / "s09_checks.json")["coverage"]["n_view_scores"], "s09_checks coverage n_view_scores")
    assert "fr1 215/36/36, fr3 186/31/32" in (RL / "SOURCE_FACTS.md").read_text()
    add(36, "fr1 val/test views (split)")
    add(32, "fr3 test views (split)")
    add(31, "fr3 val views (split)")
    add(215, "fr1 training frames")
    add(186, "fr3 training frames")
    add(96, "s05 pose graphs 96/96 (s05_report)")
    add(18, "s05 conditions 18/18 (s05_report)")
    add(48, "exp-1 H/HE models (fig1_displacements)")
    add(30, "E4 views")
    add(29, "E4 views passing V1")
    # exp-1 offsets range
    add(n["exp1_offsets"]["range_t_hat_cm"][0], "s10_numbers exp1 range")
    add(n["exp1_offsets"]["range_t_hat_cm"][1], "s10_numbers exp1 range")
    add(n["exp1_offsets"]["range_R_angle_deg"][0], "s10_numbers exp1 range")
    add(n["exp1_offsets"]["range_R_angle_deg"][1], "s10_numbers exp1 range")
    # s07 common shift
    s = n["s07_shift"]
    for k in ("norm_cm_min", "norm_cm_max", "z_cm_min", "z_cm_max", "n_rows"):
        add(s[k], "s10_numbers s07_shift " + k)
    # edges
    for sc_ in SC:
        p = n["edges"]["per_scene"][sc_]
        add(100 * p["rejected_fraction"], "g2.json rejected_fraction")
        add(100 * n["edges"]["accepted_fraction"][sc_], "g2.json accepted fraction")
    # gpu
    for st_, h in n["gpu"]["reported_h"].items():
        # the bold total of each step report, e.g. "**0.35 h**" or "| **6.78** |"
        assert re.search(r"\*\*[^*\n]{0,12}%s( h)?\*\*" % re.escape("%.2f" % h), (OR / ("%s_report.md" % st_)).read_text()), (st_, h)
        add(h, "step report GPU h " + st_)
    assert "**20.58 h of 32 h**" in (OR / "s09_report.md").read_text()
    add(n["gpu"]["cumulative_h"], "sum of step GPU h")
    add(n["gpu"]["s06_train_s"], "s06 gpu_hours train_wall_s")
    add(n["gpu"]["s07_train_s"], "s07 gpu_hours train_wall_s")
    # cost
    pm = n["cost"]["per_method"]
    for m, o in pm.items():
        for f, v in o.items():
            if isinstance(v, dict):
                for k in ("median", "min", "max"):
                    add(v[k], "s10_numbers cost %s %s %s" % (m, f, k))
    for v in n["cost"]["match_cache_first_build_s"]:
        add(v, "cost.json match_cache_first_build_s")
    # R0 v2 range (s05 report, verbatim)
    for v, s_ in ((16.488, "16.488"), (17.511, "17.511"), (4.04, "4.04 – 4.65"), (4.65, "4.04 – 4.65"), (0.263, "0.263 dB"),
                  (0.320, "0.320 cm"), (0.35, "0.35 dB"), (0.611, "+0.611"), (17.06, "17.06 dB"), (4.31, "4.31 cm")):
        assert report_has("s05_report.md", s_), s_
        add(v, "s05_report.md: " + s_)
    # exp 1: O7 blob (s03 report verbatim)
    for v, s_ in ((388, "388 of the 390 pixels"), (390, "388 of the 390 pixels"), (1.224, "1.224"), (72.2, "72.2"),
                  (73397, "73397"), (73354, "73354"), (2.3e-8, "2.3e-8"), (4.6e-8, "4.6e-8"), (99.9995, "99.9995 %")):
        assert report_has("s03_report.md", s_), s_
        add(v, "s03_report.md: " + s_)
    # s06 reports
    for v, s_ in ((38382, "38,382 s"), (0.038, "0.038 m")):
        assert report_has("s06_report.md", s_), s_
        add(v, "s06_report.md: " + s_)
    # s07 early exports (s07 report verbatim)
    for v, s_ in ((0.685, "0.685"), (92.5, "92.5 %"), (0.683, "0.683"), (92.1, "92.1 %"), (4.56e-7, "4.56e-7 m")):
        assert report_has("s07_report.md", s_), s_
        add(v, "s07_report.md: " + s_)
    # s07b
    for v, s_ in ((76.67, "76.67 dB"), (20, "20/20 views"), (6.6e-7, "6.6e-7 m")):
        assert report_has("s07b_report.md", s_), s_
        add(v, "s07b_report.md: " + s_)
    # s09: fr3 drift test frame (verbatim)
    assert report_has("s09_report.md", "The 18 exp1 fr3")
    # misc
    add(5.6, "s05_report: 5.6 mm centre change") if report_has("s05_report.md", "5.6 mm") else None
    add(68, "s05_report: Robust solve median 68 s") if report_has("s05_report.md", "median 68 s") else None
    add(T.s07["trigger"]["per_scene"]["fr1"]["delta_cm"], "trigger fr1")
    add(T.s07["trigger"]["per_scene"]["fr3"]["delta_cm"], "trigger fr3")
    add(T.s07["trigger_check"]["max_abs_diff_cm"], "trigger_check")
    # verbatim in other step files (path relative to wp4-v3-direct, string)
    for v, f_, s_ in ((16.4, "refine-logs/ORCHESTRATION.md", "GPU est. 16.4 / 29.1 h"),
                      (29.1, "refine-logs/ORCHESTRATION.md", "GPU est. 16.4 / 29.1 h"),
                      (1e-3, "refine-logs/EXPERIMENT_PLAN.md", "rot/trans lr 1e-3 (= v2 H)"),
                      (1e-9, "refine-logs/CODE_CHANGES.md", "frozen E4(c) tolerance (1e-9 m)"),
                      (1e-7, "refine-logs/CODE_CHANGES.md", "orthonormal only to ~1e-7"),
                      (3000, "refine-logs/orchestration/s07_report.md", "at step 3000 for fr1 Clean k3"),
                      (-0.2, "refine-logs/EXPERIMENT_PLAN.md", "ΔPSNR ≥ −0.2 dB"),
                      (12, "refine-logs/orchestration/s09_report.md", "280 jobs, 12–18 s each"),
                      (18, "refine-logs/orchestration/s09_report.md", "280 jobs, 12–18 s each")):
        assert s_ in (ROOT / f_).read_text(), (f_, s_)
        add(v, "%s: %s" % (f_, s_))
    return F


# ====================================================================================== doc build / parse
def fig_block(name, lang, caps):
    return "<!-- fig:%s -->\n![%s](%s)\n\n%s\n<!-- /fig -->" % (name, name, FIG_LINK[lang] % name, caps[name]["text"][lang])


def add_figures(text, lang):
    """s11: figure blocks at the end of their sections + one pointer sentence (no number of the body changes)"""
    caps = json.loads(FIG_CAPS.read_text())
    old, new = FIG_SENT[lang]
    assert text.count(old) == 1, "figure pointer sentence anchor not found once (%s)" % lang
    text = text.replace(old, new)
    assert "<!-- fig:" not in text
    lines = text.split("\n")
    heads = [i for i, l in enumerate(lines) if re.match(r"## \d+\.", l)]
    num = {int(re.match(r"## (\d+)\.", lines[i]).group(1)): i for i in heads}
    for sec in sorted({s_ for _, s_ in FIG_PLACE}, reverse=True):
        end = min([i for i in heads if i > num[sec]], default=len(lines))
        while end > 0 and not lines[end - 1].strip():
            end -= 1
        block = []
        for name, s_ in FIG_PLACE:
            if s_ == sec:
                block += [""] + fig_block(name, lang, caps).split("\n")
        lines[end:end] = block
    return "\n".join(lines)


def check_figures(lang, text):
    fails = []
    if not FIG_CAPS.exists():
        return ["figures/data/captions.json missing"]
    caps = json.loads(FIG_CAPS.read_text())
    names = [n for n, _ in FIG_PLACE]
    found = re.findall(r"<!--\s*fig:\s*(.*?)\s*-->", text, flags=re.S)
    for n in found:
        if n not in names:
            fails.append("figure block %s is not in FIG_PLACE" % n)
    if len(re.findall(r"<!--\s*/fig\s*-->", text)) != len(found):
        fails.append("figure blocks: %d openings, %d closings" % (len(found), text.count("<!-- /fig -->")))
    if FIG_SENT[lang][1] not in text:
        fails.append("figure pointer sentence missing or changed")
    secs = sections(text)
    for name, sec in FIG_PLACE:
        blk = fig_block(name, lang, caps) if name in caps else None
        if blk is None:
            fails.append("figure %s has no caption in captions.json" % name)
            continue
        if re.search(r"\{[a-z][a-z0-9_]*\}", caps[name]["text"][lang]):
            fails.append("figure %s: caption has an unfilled placeholder" % name)
        if found.count(name) != 1:
            fails.append("figure %s: %d blocks (want 1)" % (name, found.count(name)))
        if text.count(blk) != 1:
            fails.append("figure %s: block with the caption of captions.json not found once" % name)
            continue
        where = [t for t, b in secs if blk in b]
        if not where or not where[0].startswith("## %d." % sec):
            fails.append("figure %s not in section %d (in %s)" % (name, sec, where[0][:30] if where else None))
        if not (ROOT / "figures" / (name + ".png")).exists():
            fails.append("figure %s: figures/%s.png missing" % (name, name))
    return fails


def build(TB):
    out = {}
    for lang in ("en", "zh"):
        t = TMPL[lang].read_text()

        def rep(m):
            name = m.group(1)
            return "<!-- check:%s -->\n%s" % (name, TB.md(name, lang))
        out[lang] = re.sub(r"^\{\{table:([a-z0-9_]+)\}\}$", rep, t, flags=re.M)
        out[lang] = add_figures(out[lang], lang)
        left = re.findall(r"\{\{[^}]*\}\}|\{[a-z][a-z0-9_]*\}", out[lang])
        if left:
            raise SystemExit("unresolved placeholders in %s: %s" % (lang, left))
    BUILD_EN.parent.mkdir(parents=True, exist_ok=True)
    BUILD_EN.write_text(out["en"])
    DOCS["zh"].write_text(out["zh"])
    return out


DATE_RE = re.compile(r"\b20\d\d-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d)?(?:[+-]\d{4})?)?\b|\b\d{1,2}:\d\d(?::\d\d)?\b")
NUM_RE = re.compile(r"(?<![\w§:.#/\\^])([+\-±]?\d+(?:,\d{3})*(?:\.\d+)?(?:e[+\-]?\d+)?)(?![\w.]*[A-Za-z_][\w]*\d|[\w])")


def strip_prose(text):
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`]*`", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    lines = [ln for ln in text.split("\n") if not ln.lstrip().startswith("|")]
    text = "\n".join(lines)
    text = DATE_RE.sub(" ", text)
    return text.replace(MINUS, "-")


def tokens(text):
    out = []
    for m in NUM_RE.finditer(text):
        tok = m.group(1)
        end = m.end()
        nxt = text[end:end + 1]
        if nxt and (nxt.isalpha() and nxt not in "°" and not ("\u4e00" <= nxt <= "\u9fff")):
            continue
        prev = text[max(0, m.start() - 1):m.start()]
        if prev.isalpha() and not ("\u4e00" <= prev <= "\u9fff"):
            continue
        out.append((tok, m.start()))
    return out


def tok_matches(tok, v):
    t = tok.replace(",", "").replace("±", "")
    signed = t[0] in "+-"
    if "e" in t.lower():
        # s12: equal to the value rounded to the token's own mantissa digits (was +-5 %)
        try:
            mant = t.lower().split("e")[0].lstrip("+-")
            dm = len(mant.split(".")[1]) if "." in mant else 0
            target = v if t[0] in "+-" else abs(v)
            return float(t) == float(("%." + str(dm) + "e") % target)
        except ValueError:
            return False
    d = len(t.split(".")[1]) if "." in t else 0
    target = v if signed else abs(v)
    s = ("%+." if signed else "%.") + str(d) + "f"
    a = s % target
    b = t if not signed else t
    if a == b:
        return True
    if signed and float(t) == 0 and abs(round(target, d)) == 0:
        return True
    return False


def sections(text):
    parts = re.split(r"(?m)^(## .*)$", text)
    out = [("preamble", parts[0])]
    for i in range(1, len(parts), 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


def tables_in(text):
    """name -> table text after the marker"""
    out = {}
    for m in re.finditer(r"<!-- check:([a-z0-9_]+) -->\n((?:\|.*\n?)+)", text):
        out[m.group(1)] = m.group(2).rstrip("\n")
    return out


# ====================================================================================== claims
NEG_EN = re.compile(r"\b(not|no|never|cannot|can't|neither|nor|without|none)\b", re.I)
NEG_ZH = re.compile(r"(不|没有|未|无法|不能|并非|并未|无)")
FORBID = {
    "en": [("aligned ATE replaces the unaligned error", r"aligned ATE\b[^.]{0,60}\b(instead of|in place of|replac)"),
           ("global transform repairs scale drift", r"(repair|fix|correct|remov)\w*\s+(the\s+)?scale drift"),
           ("first-frame zero error counted as gain", r"(zero|0) (first-frame )?error[^.]{0,60}\b(gain|benefit|improvement)"),
           ("historical fixed compared with new-protocol quality", r"historical fixed[^.]{0,80}\b(better|worse|higher|lower) than"),
           ("neighbouring frames as independent repeats", r"(neighbou?ring|adjacent) (video )?frames[^.]{0,40}\b(independent|repeats?)"),
           ("selection on test", r"\b(chose|chosen|choose|select\w*|pick\w*)\b[^.]{0,30}\bon (the )?test\b"),
           ("only the better 3b direction", r"better 3b direction|better of the two 3b"),
           ("3b executed", r"\b3b\b[^.]{0,20}\b(was|were|has been|is)\s+(run|executed|trained|carried out|performed)\b"),
           ("O12 overturns the frozen verdict", r"\bO12\b[^.]{0,120}\b(overturn\w*|revers\w*|invalidat\w*|supersed\w*|replac\w*)\b[^.]{0,60}\b(verdict|conclusion|gate|decision)"),
           ("frozen verdict overturned by O12", r"\b(verdict|conclusion|gate|decision)s?\b[^.]{0,60}\b(overturned|reversed|invalidated|superseded|replaced)\b[^.]{0,20}\bby (the )?O12\b"),
           ("3b ran", r"\b(ran|executed|trained|completed|performed)\b[^.]{0,20}\b(stage )?3b\b|\b3b\b[^.]{0,20}\b(ran|completed)\b")],
    "zh": [("用对齐 ATE 代替未对齐误差", r"对齐\s*ATE[^。；]{0,20}(代替|替代|取代)"),
           ("整体变换修好尺度漂移", r"(修好|修复|消除|纠正)[^。；]{0,6}尺度漂移"),
           ("首帧零误差算作增益", r"首帧[^。；]{0,8}零误差[^。；]{0,20}(增益|收益)"),
           ("历史 fixed 与新协议画质直接比", r"历史\s*fixed[^。；]{0,40}(直接比|高于|低于|优于|差于)"),
           ("相邻帧当独立重复", r"相邻[^。；]{0,6}帧[^。；]{0,15}(独立|重复)"),
           ("在 test 上选择", r"在\s*test\s*上[^。；]{0,6}(选择|挑选|选出|选定)"),
           ("只报较好的 3b 方向", r"较好的\s*(3b\s*)?方向"),
           ("3b 已执行", r"3b[^。；]{0,10}(已执行|执行了|已运行|运行了|已训练|训练了)"),
           ("O12 推翻冻结判定", r"O12[^。；]{0,60}(推翻|取代|替代|否定|改写)[^。；]{0,30}(判定|结论|闸门)"),
           ("判定被 O12 推翻", r"(判定|结论|闸门)[^。；]{0,20}被\s*O12[^。；]{0,10}(推翻|取代|替代|否定)"),
           ("运行了 3b", r"(运行|执行|训练)了[^。；]{0,8}3b")],
}
REQUIRED = {
    "en": [("val only for decisions", r"every decision (was )?(taken|made) on val(idation)? only|decisions? (are|were) (taken|made) on val(idation)? only"),
           ("test changes no conclusion", r"test[^.]{0,80}\bchanges? no (conclusion|verdict)|does not change any (conclusion|verdict)"),
           ("3b not run", r"\b3b (was|is) not (run|executed)"),
           ("Q4 unanswered", r"\bQ4\b[^.]{0,60}\b(no answer|unanswered|not answered)"),
           ("O12 qualifies, does not replace", r"\bO12\b[^.]{0,160}\b(does|did) not (change|overturn|replace)\b"),
           ("E9 wording", r"historical models?; poses read back through the old"),
           ("exp-1 test is a re-evaluation", r"re-evaluation, not (a )?blind"),
           ("dev V1 + O7", r"[Rr]evision V1[^\n]{0,400}\bO7\b"),
           ("dev bundles a-d O5 O9", r"bundle[s]? a\s*→\s*b\s*→\s*c\s*→\s*d[^\n]{0,400}\bO5\b[^\n]{0,400}\bO9\b"),
           ("dev I1", r"\bI1\b[^\n]{0,300}(nearest rigid|rigid transform)"),
           ("dev O6", r"\bO6\b[^\n]{0,300}(mtime|gsplat)"),
           ("dev O8", r"\bO8\b[^\n]{0,300}(AlexNet|TORCH_HOME)"),
           ("dev O10", r"\bO10\b[^\n]{0,300}3b"),
           ("dev O11", r"\bO11\b[^\n]{0,300}(N10|check script)"),
           ("dev O12", r"\bO12\b[^\n]{0,300}(user|added analysis)"),
           ("dev O13", r"\bO13\b[^\n]{0,300}(export|X\.npz|c2w_input)"),
           ("dev O14", r"\bO14\b[^\n]{0,300}(sealed_v3|scoring\.test)"),
           ("dev s05 outage", r"(network|API)[^\n]{0,200}(outage|connection)[^\n]{0,300}orchestrator"),
           ("dev s09 va test frame", r"va archive[^\n]{0,400}test (frame|image|RGB)"),
           ("dev DV1", r"\bDV1\b[^\n]{0,300}(P02|joint invariant)"),
           ("dev DV2", r"\bDV2\b[^\n]{0,300}(scor|budget)"),
           ("dev DV3", r"\bDV3\b[^\n]{0,300}Net-12"),
           ("lim two scenes", r"two TUM scenes"),
           ("lim seeds", r"three seeds per cell|3 seeds per cell"),
           ("lim non-determinism", r"non-determinism"),
           ("lim loop closure", r"no loop closure"),
           ("lim input frame", r"input (coordinate )?frame"),
           ("CET", r"\bCET\b"),
           ("Robust edges condition-independent", r"condition-independent"),
           ("G2 true D* Clean", r"G2 = true[^\n]{0,200}D\* = \{Clean\}"),
           ("G1 true", r"G1 = true"),
           ("first-frame wording rule", r":223[^\n]{0,400}coordinate fix")],
    "zh": [("只用 val 做决定", r"所有决定(都)?只用 val"),
           ("test 不改任何结论", r"test[^。]{0,60}不改变任何(结论|判定)"),
           ("3b 未执行", r"3b\s*未执行"),
           ("Q4 无答案", r"Q4[^。]{0,40}(没有答案|无答案)"),
           ("O12 是限定，不推翻", r"O12[^。]{0,120}(不改变|不推翻|不取代)"),
           ("E9 措辞", r"历史模型；位姿经旧的"),
           ("实验一 test 为复评", r"复评，不是盲测"),
           ("偏差 V1 + O7", r"修订 V1[^\n]{0,400}O7"),
           ("偏差 bundle a-d O5 O9", r"bundle\s*a\s*→\s*b\s*→\s*c\s*→\s*d[^\n]{0,400}O5[^\n]{0,400}O9"),
           ("偏差 I1", r"\bI1\b[^\n]{0,300}(最近刚体|刚体变换)"),
           ("偏差 O6", r"\bO6\b[^\n]{0,300}(mtime|gsplat)"),
           ("偏差 O8", r"\bO8\b[^\n]{0,300}(AlexNet|TORCH_HOME)"),
           ("偏差 O10", r"\bO10\b[^\n]{0,300}3b"),
           ("偏差 O11", r"\bO11\b[^\n]{0,300}(N10|检查脚本)"),
           ("偏差 O12", r"\bO12\b[^\n]{0,300}(用户|补充分析)"),
           ("偏差 O13", r"\bO13\b[^\n]{0,300}(导出|X\.npz|c2w_input)"),
           ("偏差 O14", r"\bO14\b[^\n]{0,300}(sealed_v3|scoring\.test)"),
           ("偏差 s05 断网", r"(断网|API 连接)[^\n]{0,300}编排者"),
           ("偏差 s09 va 归档 test 帧", r"va 归档[^\n]{0,300}test (帧|图像|RGB)"),
           ("偏差 DV1", r"\bDV1\b[^\n]{0,300}(P02|联合不变量)"),
           ("偏差 DV2", r"\bDV2\b[^\n]{0,300}(评分|预算)"),
           ("偏差 DV3", r"\bDV3\b[^\n]{0,300}Net-12"),
           ("局限 两个场景", r"两个 TUM 场景"),
           ("局限 种子", r"每格 3 个种子"),
           ("局限 非确定性", r"非确定性"),
           ("局限 回环", r"没有回环"),
           ("局限 输入坐标系", r"输入坐标系"),
           ("CET", r"CET"),
           ("Robust 边与条件无关", r"与条件无关"),
           ("G2 真 D* Clean", r"G2 = true[^\n]{0,200}D\* = \{Clean\}"),
           ("G1 真", r"G1 = true"),
           ("首帧措辞规则", r":223[^\n]{0,400}坐标固定")],
}


def join_blocks(text):
    """join wrapped lines: one line per paragraph, list item, heading or table row"""
    out = []
    for ln in text.split("\n"):
        st = ln.strip()
        new_block = (not st or st.startswith(("- ", "|", "#", "<!--", "**")) or not out or not out[-1].strip())
        if new_block:
            out.append(ln)
        else:
            out[-1] = out[-1].rstrip() + " " + st
    return "\n".join(out)


def sentences(body, lang):
    body = re.sub(r"\s+", " ", body)
    if lang == "en":
        return re.split(r"(?<=[.;])\s+(?=[A-Z(*\-•])|(?<=[.;])$", body)
    return re.split(r"(?<=[。；])", body)


def check_claims(lang, text):
    fails = []
    body = strip_prose(text)
    neg = NEG_EN if lang == "en" else NEG_ZH
    # clause boundaries: punctuation and coordinating / subordinating conjunctions
    delim = re.compile(r"[,;:—–(]|\b(and|but|while|whereas|so|because|then|although|though|yet)\b" if lang == "en"
                       else r"[，；：、（,;:]|而|但|并且|所以|因为|然后|虽然|然而|于是")
    sents = [x for blk in join_blocks(body).split("\n") if not blk.lstrip().startswith("#")
             for x in sentences(blk, lang)]
    for sent in sents:
        for name, pat in FORBID[lang]:
            for m in re.finditer(pat, sent, flags=re.I):
                # the negation must sit in the same clause as the claim (from the last clause delimiter before
                # the match to the end of the match), so a negation in an unrelated clause does not excuse it
                cut = [d.end() for d in delim.finditer(sent, 0, m.start())]
                clause = sent[(cut[-1] if cut else 0):m.end()]
                if not neg.search(clause):
                    fails.append("forbidden claim without negation [%s]: %s" % (name, sent.strip()[:200]))
    return fails


def check_required(lang, text):
    fails = []
    flat = join_blocks(text)
    for name, pat in REQUIRED[lang]:
        if not re.search(pat, flat, flags=re.I):
            fails.append("required statement missing [%s]" % name)
    return fails


# ====================================================================================== check
def table_structure(text):
    """every Markdown table directly follows a check marker; every marker occurs exactly once"""
    fails = []
    lines = text.split("\n")
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith("|") and (i == 0 or not lines[i - 1].lstrip().startswith("|")):
            if i == 0 or not re.fullmatch(r"<!-- check:[a-z0-9_]+ -->", lines[i - 1]):
                fails.append("table at line %d has no check marker (unchecked table)" % (i + 1))
    names = re.findall(r"<!-- check:([a-z0-9_]+) -->", text)
    for n in sorted(set(names)):
        if names.count(n) > 1:
            fails.append("check marker %s occurs %d times" % (n, names.count(n)))
    for n in names:
        if n not in TABLE_NAMES:
            fails.append("unknown check marker %s" % n)
    return fails


def check_doc(TB, F, lang, text, emitted):
    fails = table_structure(text)
    got = tables_in(text)
    for name in TABLE_NAMES:
        if name not in got:
            fails.append("table %s missing" % name)
        elif got[name] != emitted[name]:
            a, b = got[name].split("\n"), emitted[name].split("\n")
            diff = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y][:2]
            fails.append("table %s differs from the source (%s)" % (name, diff if diff else "row count %d vs %d" % (len(a), len(b))))
    # section -> allowed table values
    secs = sections(text)
    # §0 restates the body: a §0 number must be a sourced fact or the same token (sign, decimals) must occur in the
    # body (§1 onwards, prose or table) — not just any value of any table
    body_text = text[text.index("\n## 1."):] if "\n## 1." in text else ""
    body_toks = {tk.replace(MINUS, "-") for tk, _ in tokens(re.sub(r"<!--.*?-->", " ", body_text.replace(MINUS, "-"), flags=re.S))}
    fact_vals = [v for v, _ in F]
    used_facts = set()
    n_tok = 0
    for title, body in secs:
        names = re.findall(r"<!-- check:([a-z0-9_]+) -->", body)
        vals = [v for n in names for v in TB.raw.get(n, [])]
        overview = title.startswith("## 0")
        prose = strip_prose(body)
        for tok, pos in tokens(prose):
            n_tok += 1
            t = tok.replace(",", "").replace("±", "")
            try:
                fv = float(t)
            except ValueError:
                continue
            if "." not in t and "e" not in t.lower() and abs(fv) <= 10 and t[0] not in "+-":
                continue
            if overview:
                ok_tok = tok in body_toks or any(tok_matches(tok, v) for v in fact_vals)
            else:
                ok_tok = any(tok_matches(tok, v) for v in vals + fact_vals)
            if ok_tok:
                used_facts.update(i for i, v in enumerate(fact_vals) if tok_matches(tok, v))
            if not ok_tok:
                ctx = prose[max(0, pos - 40):pos + 30].replace("\n", " ")
                fails.append("prose number %s in '%s' has no source: …%s…" % (tok, title[:40], ctx))
    fails += check_claims(lang, text)
    fails += check_required(lang, text)
    fails += check_figures(lang, text)
    return fails, n_tok, used_facts


def stamp():
    return {"written_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "checker_sha256": {n: sha256(HERE / n) for n in ("results_check.py", "s10_numbers.py")},
            "captions_sha256": sha256(FIG_CAPS) if FIG_CAPS.exists() else None}


def load_docs():
    texts = {}
    for lang, p in DOCS.items():
        texts[lang] = p.read_text() if p.exists() else ""
    return texts


def run_all(TB, F, texts, emitted):
    res = {}
    for lang in ("en", "zh"):
        f, n, u = check_doc(TB, F, lang, texts[lang], emitted[lang])
        res[lang] = {"fails": f, "n_prose_tokens": n, "used_facts": u}
    return res


# ====================================================================================== negatives
KIND_RE = {"table": r"^(table |check marker )", "prose": r"^prose number ", "claim": r"^forbidden claim ",
           "required": r"^required statement missing ", "figure": r"^figure"}


def fail_kind_hit(kind, fails):
    """s12 (audit A13-1): a mutation is caught only by a failure of its own kind"""
    return any(re.match(KIND_RE[kind], f) for f in fails)


def input_files():
    """every file the tables, facts() and the figure check read (s12, audit A13-1)"""
    fs = [RL / "s03_tables.json", RL / "s06_tables.json", RL / "s07_tables.json", RL / "s07b_tables.json",
          RL / "s09_test_tables.json", RL / "s09_exp1_tables.json", RL / "s09_s06_tables.json", RL / "s09_s07_tables.json",
          RL / "s09_s07b_tables.json", OR / "s10_numbers.json", O / "exp1" / "g1.json", O / "g2.json",
          O / "exp2" / "trigger.json", O / "s05" / "r0_report.json", S05_GPU,
          O / "exp1" / "s03_estimate.json", O / "exp1" / "s03_score.json", O / "exp1" / "s03_explicit.json",
          O / "s06" / "checks.json", O / "s07" / "checks.json", O / "test" / "s09_score.json", O / "test" / "s09_checks.json",
          RL / "SOURCE_FACTS.md", RL / "ORCHESTRATION.md", RL / "EXPERIMENT_PLAN.md", RL / "CODE_CHANGES.md", FIG_CAPS,
          TMPL["en"], TMPL["zh"]]
    fs += [OR / ("%s_report.md" % st) for st in ("s03", "s05", "s06", "s07", "s07b", "s09")]
    fs += sorted((ROOT / "figures").glob("*.png"))
    fs += [BUILD_EN]
    # every other file this run actually opened (transitive reads of s10_numbers.py etc.)
    seen = {f.resolve() for f in fs}
    out_files = {(RL / n).resolve() for n in ("RESULTS_CHECK.json", "RESULTS_CHECK_negative.json")}
    fs += sorted(f for f in READS if f not in seen and f not in out_files and f.is_file()
                 and str(f).startswith(str(ROOT)) and f.suffix != ".py")
    return fs


def negative_list(texts, TB):
    en, zh = texts["en"], texts["zh"]
    M = []

    def mut(lang, what, kind, old, new, count=1):
        src = texts[lang]
        if src.count(old) < 1:
            raise SystemExit("negative %r: text not found in %s: %r" % (what, lang, old))
        M.append({"lang": lang, "what": what, "kind": kind, "old": old, "new": new})

    # 1. change a number (table cell and prose)
    rn = TB.T.s06["comparisons"]["robust-nf|clean"]["psnr"]["medians"]
    old = pair(rn["fr1"], rn["fr3"], 3)
    mut("en", "change a number in a table (Robust − NF Clean PSNR fr1)", "table", "| Robust − NF | Clean | " + old,
        "| Robust − NF | Clean | " + old.replace(fx(rn["fr1"], 3, True), fx(rn["fr1"] + 0.1, 3, True)))
    mut("zh", "change a prose number (G1 cumulative GPU hours)", "prose", "20.58 / 32", "20.68 / 32")
    # 2. write an unstable verdict as holds (table) and in ZH
    nf = TB.T.s06["comparisons"]["nf-frozen|rot"]["psnr"]
    w_en, w_zh = verdict_word(nf, "en"), verdict_word(nf, "zh")
    mut("en", "write an unstable verdict as holds (NF − Frozen Rotation L5 PSNR)", "table",
        "| NF − Frozen | Rotation L5 | %s | %s |" % (pair(nf["medians"]["fr1"], nf["medians"]["fr3"], 3), w_en),
        "| NF − Frozen | Rotation L5 | %s | holds (first better) |" % pair(nf["medians"]["fr1"], nf["medians"]["fr3"], 3))
    mut("zh", "把不稳定写成成立（NF − Frozen Rotation L5 PSNR）", "table",
        "| NF − Frozen | Rotation L5 | %s | %s |" % (pair(nf["medians"]["fr1"], nf["medians"]["fr3"], 3), w_zh),
        "| NF − Frozen | Rotation L5 | %s | 成立（前者更好） |" % pair(nf["medians"]["fr1"], nf["medians"]["fr3"], 3))
    # 3. put a test number into a val table
    tn = TB.T.t06["comparisons"]["robust-nf|clean"]["psnr"]["medians"]
    mut("en", "put a test number into a val table (Robust − NF Clean: val medians replaced by test)", "table",
        "| Robust − NF | Clean | " + old, "| Robust − NF | Clean | " + pair(tn["fr1"], tn["fr3"], 3))
    mut("zh", "把 test 数字放进 val 表（Robust − NF Clean）", "table",
        "| Robust − NF | Clean | " + old, "| Robust − NF | Clean | " + pair(tn["fr1"], tn["fr3"], 3))
    # 4. delete a deviation statement
    m = re.search(r"(?m)^- \*\*O14\b.*(?:\n  .*)*", en)
    mut("en", "delete the O14 deviation statement", "required", m.group(0), "- (removed)")
    m = re.search(r"(?m)^- \*\*O8\b.*(?:\n  .*)*", zh)
    mut("zh", "删掉 O8 偏差说明", "required", m.group(0), "- （删除）")
    m = re.search(r"(?m)^- \*\*DV2\b.*(?:\n  .*)*", en)
    mut("en", "delete the DV2 deviation statement", "required", m.group(0), "- (removed)")
    # 5. write O12 as overturning the frozen verdict
    m = re.search(r"O12[^.]{0,160}does not (change|overturn|replace)[^.]*\.", en)
    mut("en", "write O12 as overturning the frozen verdict", "claim", m.group(0),
        "O12 overturns the frozen verdict of the main experiment: NF with a whole-map transform is the better method.")
    m = re.search(r"O12[^。]{0,120}(不改变|不推翻|不取代)[^。]*。", zh)
    mut("zh", "把 O12 写成推翻冻结判定", "claim", m.group(0), "O12 推翻了主实验的冻结判定：NF 加整体变换才是更好的方法。")
    # 6. write 3b as executed
    m = re.search(r"3b was not run[^.]*\.", en)
    mut("en", "write 3b as executed", "claim", m.group(0), "3b was run in both directions (24 trainings).")
    m = re.search(r"3b\s*未执行[^。]*。", zh)
    mut("zh", "把 3b 写成执行过", "claim", m.group(0), "3b 已执行，两个方向共 24 次训练。")
    # 7. anti-claims of the source
    sec = re.search(r"(?m)^## 2\..*$", en).group(0)
    mut("en", "add: aligned ATE used instead of the unaligned error", "claim", sec,
        sec + "\n\nThe aligned ATE is used instead of the unaligned centre RMSE in this section.\n")
    mut("en", "add: the whole-map transform repairs scale drift", "claim", sec,
        sec + "\n\nThe rigid transform R repairs the scale drift of Scale L4.\n")
    sec = re.search(r"(?m)^## 5\..*$", zh).group(0)
    mut("zh", "加一句：首帧零误差算作锁定的增益", "claim", sec, sec + "\n\n首帧的零误差是锁定带来的增益。\n")
    mut("zh", "加一句：在 test 上选择", "claim", sec, sec + "\n\n我们在 test 上选择了更好的方法。\n")
    # 8. a table removed
    name = "t_weaker"
    blk = re.search(r"<!-- check:%s -->\n(?:\|.*\n?)+" % name, zh).group(0)
    mut("zh", "删掉 test 变弱判定表", "table", blk, "")
    # 9. (Codex C review) collisions, rogue tables, reordered claims, unrelated nearby negation
    mut("en", "§0: change the cumulative GPU hours to an earlier cumulative value (20.58 -> 19.52)", "prose",
        "took 20.58 h of the 32 h", "took 19.52 h of the 32 h")
    sec3 = re.search(r"(?m)^## 3\..*$", en).group(0)
    mut("en", "add an unmarked (unchecked) table", "table", sec3,
        sec3 + "\n\n| Method | PSNR |\n|---|---|\n| Robust | 25.00 |\n")
    blk = re.search(r"<!-- check:r0 -->\n(?:\|.*\n?)+", en).group(0)
    mut("en", "a wrong copy of a marked table placed before the correct one (duplicate marker)", "table", blk,
        blk.replace("+0.611", "+0.111") + "\n" + blk)
    sec4 = re.search(r"(?m)^## 4\..*$", en).group(0)
    mut("en", "passive form: the frozen verdicts are overturned by O12", "claim", sec4,
        sec4 + "\n\nThe frozen verdicts of §3 are overturned by O12.\n")
    mut("en", "O12 overturns, with a negation in an unrelated clause", "claim", sec4,
        sec4 + "\n\nWe did not tune anything, and O12 overturns the frozen verdict of §3.\n")
    mut("en", "O12 overturns, negation in an unrelated clause joined by 'and' (no comma)", "claim", sec4,
        sec4 + "\n\nWe did not tune anything and O12 overturns the frozen verdict of §3.\n")
    mut("en", "an unmarked table indented by two spaces", "table", sec3,
        sec3 + "\n\n  | Method | PSNR |\n  |---|---|\n  | Robust | 25.00 |\n")
    mut("en", "active form: the orchestrator ran 3b", "claim", sec4,
        sec4 + "\n\nThe orchestrator then ran 3b in both directions.\n")
    sec4z = re.search(r"(?m)^## 4\..*$", zh).group(0)
    mut("zh", "被动式：冻结判定被 O12 推翻", "claim", sec4z, sec4z + "\n\n主实验的冻结判定被 O12 推翻。\n")
    mut("zh", "无关从句里的否定：O12 推翻冻结判定", "claim", sec4z,
        sec4z + "\n\n我们没有调参，O12 推翻了主实验的冻结判定。\n")
    mut("zh", "无关从句里的否定（用“而”连接，没有逗号）", "claim", sec4z,
        sec4z + "\n\n我们没有调参而 O12 推翻了主实验的冻结判定。\n")
    mut("zh", "主动式：运行了 3b", "claim", sec4z, sec4z + "\n\n编排者随后运行了 3b 的两个方向。\n")
    # 10. (s11) figures and captions
    caps = json.loads(FIG_CAPS.read_text())
    v = caps["fig_main_psnr"]["values"]
    mut("en", "change a caption number (fig_main_psnr: Robust − NF upper end)", "figure",
        caps["fig_main_psnr"]["text"]["en"], caps["fig_main_psnr"]["text"]["en"].replace(v["hi"], "+3.582"))
    v = caps["fig_r0"]["values"]
    mut("zh", "改图注数字（fig_r0：P00 差）", "figure", caps["fig_r0"]["text"]["zh"],
        caps["fig_r0"]["text"]["zh"].replace(v["dp"], "+0.711"))
    o12 = caps["fig_o12"]["text"]
    mut("en", "caption of O12 written as a frozen verdict", "figure", o12["en"],
        o12["en"].replace("Added analysis O12 (report only, val; the frozen verdicts of §3 are not changed)",
                          "O12 (frozen verdict, val)"))
    mut("zh", "O12 图注写成冻结判定", "figure", o12["zh"],
        o12["zh"].replace("补充分析 O12（只报告，val；§3 的冻结判定不变）", "O12（冻结判定，val）"))
    mut("en", "O12 caption: drop the weak-on-test sentence", "figure", o12["en"],
        o12["en"].replace(" On test the Clean advantage of NF∘R shrinks to within noise (§7), so it is weak.", ""))
    blk = fig_block("fig_exp2", "en", caps)
    mut("en", "delete a figure block (fig_exp2)", "figure", "\n" + blk, "")
    blk = fig_block("fig_val_test", "zh", caps)
    sec2z = re.search(r"(?m)^## 2\..*$", zh).group(0)
    mut("zh", "把 test 图移到 val 小节（§2）", "figure", "\n" + blk, "")
    M[-1]["new"] = ""
    M[-1]["move_to"] = (sec2z, sec2z + "\n\n" + blk + "\n")
    blk = fig_block("fig_main_psnr", "en", caps)
    mut("en", "a figure block twice", "figure", blk, blk + "\n\n" + blk)
    mut("en", "an unclosed figure marker with a hyphenated name", "figure", sec3, sec3 + "\n\n<!-- fig:extra-name -->\n")
    mut("en", "a figure block that is not in the plan", "figure", sec3,
        sec3 + "\n\n<!-- fig:fig_extra -->\n![fig_extra](figures/fig_extra.png)\n\nExtra.\n<!-- /fig -->\n")
    # 11. (s12 audit fixes) new table cells, scientific-notation tolerance, causal wording
    s05w = fx(J(S05_GPU)["total_gpu_wall_s"], 1)
    mut("en", "change the s05 GPU wall cell (c_gpu, s12)", "table", "| %s |" % s05w,
        "| %s |" % fx(J(S05_GPU)["total_gpu_wall_s"] + 10, 1))
    oc = TB.T.s07["comparisons"]["cl-cf|clean"]["other"]
    lc, lr = oc["last_centre_cm"]["medians"], oc["last_rot_deg"]["medians"]
    anchor = "| %s | %s |" % (pair(lc["fr1"], lc["fr3"], 2), pair(lr["fr1"], lr["fr3"], 2))
    mut("zh", "改末帧角度单元格（x_seg，s12）", "table", anchor,
        "| %s | %s |" % (pair(lc["fr1"], lc["fr3"], 2), pair(lr["fr1"] + 0.05, lr["fr3"], 2)))
    mut("en", "scientific notation 1 % off (lock centre 4.56e-7 -> 4.60e-7)", "prose", "4.56e-7 m", "4.60e-7 m")
    return M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--negative", action="store_true")
    ap.add_argument("--draft", action="store_true", help="check the local EN build instead of the mirror (no JSON written)")
    a = ap.parse_args()
    T = Truth()
    TB = Tables(T)
    emitted = {lang: {n: TB.md(n, lang) for n in TABLE_NAMES} for lang in ("en", "zh")}
    if a.build:
        build(TB)
        print("built", BUILD_EN, DOCS["zh"])
        return 0
    F = facts(T)
    texts = load_docs()
    if a.draft:
        texts["en"] = BUILD_EN.read_text()
        res = run_all(TB, F, texts, emitted)
        for l in ("en", "zh"):
            for f in res[l]["fails"]:
                print(l, f)
        print("DRAFT", {l: len(res[l]["fails"]) for l in ("en", "zh")})
        return 0
    problems = []
    if not texts["en"]:
        problems.append("EN doc missing: %s (sync from tool)" % DOCS["en"])
    elif texts["en"] != BUILD_EN.read_text():
        problems.append("EN doc on tool (mirror) differs from the build output %s" % BUILD_EN)
    if not a.negative:
        res = run_all(TB, F, texts, emitted)
        ok = not problems and all(not r["fails"] for r in res.values())
        out = {"result": "PASS" if ok else "FAIL", "stamp": stamp(), "problems": problems,
               "docs": {l: {"path": str(DOCS[l].relative_to(ROOT)), "sha256": sha256(DOCS[l]) if DOCS[l].exists() else None,
                            "n_tables_checked": len(TABLE_NAMES), "n_prose_tokens": res[l]["n_prose_tokens"],
                            "n_fails": len(res[l]["fails"]), "fails": res[l]["fails"]} for l in ("en", "zh")},
               "tables": TABLE_NAMES, "n_facts": len(F),
               "facts_never_matched": sorted({"%g  (%s)" % F[i] for i in range(len(F))
                                              if i not in res["en"]["used_facts"] and i not in res["zh"]["used_facts"]}),
               "sources": {str(p.relative_to(ROOT)): sha256(p) for p in input_files()}}
        (RL / "RESULTS_CHECK.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
        for l in ("en", "zh"):
            for f in res[l]["fails"][:60]:
                print(l, f)
        for p in problems:
            print("PROBLEM", p)
        print(out["result"], {l: (out["docs"][l]["n_prose_tokens"], out["docs"][l]["n_fails"]) for l in ("en", "zh")})
        return 0 if ok else 1
    # negatives
    base = run_all(TB, F, texts, emitted)
    if any(r["fails"] for r in base.values()):
        print("base docs do not pass; fix them before the negatives")
        return 1
    res = []
    for m in negative_list(texts, TB):
        t2 = dict(texts)
        t2[m["lang"]] = texts[m["lang"]].replace(m["old"], m["new"], 1)
        if "move_to" in m:
            t2[m["lang"]] = t2[m["lang"]].replace(m["move_to"][0], m["move_to"][1], 1)
        f, _, _ = check_doc(TB, F, m["lang"], t2[m["lang"]], emitted[m["lang"]])
        caught = fail_kind_hit(m["kind"], f)
        res.append({"lang": m["lang"], "what": m["what"], "expected_kind": m["kind"], "caught": caught,
                    "any_fail": bool(f), "first_fails": [x for x in f if re.match(KIND_RE[m["kind"]], x)][:3] or f[:3]})
        print("%-3s %-6s %s  %s" % (m["lang"], "CAUGHT" if caught else "MISSED", m["what"], (f[:1] or [""])[0][:140]))
    ok = all(r["caught"] for r in res)
    (RL / "RESULTS_CHECK_negative.json").write_text(json.dumps(
        {"result": "PASS" if ok else "FAIL", "stamp": stamp(), "n": len(res), "n_caught": sum(r["caught"] for r in res),
         "mutations": res}, indent=1, ensure_ascii=False) + "\n")
    print("negatives", sum(r["caught"] for r in res), "/", len(res))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
