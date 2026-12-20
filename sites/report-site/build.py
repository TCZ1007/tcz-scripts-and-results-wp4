#!/usr/bin/env python3
"""Build the VAMR progress report for people outside the team (one page, EN + ZH).

Inputs : src/{en,zh}.html (hand-written text), src/style.css, src/app.js, src/renders/*.jpg (validation renders, fr3 view
         V-far, rotation error, k0), src/figures/*.jpg (figures from the experiments' own figure folders and the WP4 round 2 example view, as JPEG),
         the WP2 report tables (levels.csv, onset_collapse.csv) in the remote mirrors, and WP4's
         main report table (report_v2_localw/cells.csv) with WP4's level table (data/wp2_window_table.md), and WP4 round 2's
         decision files (outputs/candidate.json, outputs/verdict.json) for the confirmation chart.
Outputs: index.html (open locally, needs assets/), dist/artifact.html (same page for a claude.ai artifact), assets/renders/,
         assets/figures/.
The slider values and all charts are generated from the report tables. Checks (the build fails on any):
  * EN and ZH have the same sections in the same order and the same set of numbers; in-page links resolve;
  * every number in the text is in a source document (CORPUS), a small integer / year, a checked rounding (ROUNDED),
    a value computed from the tables (TABLE), or listed in ALLOW with a reason.
Usage: python3 build.py   (standard library only)
"""
import csv
import html
import json
import math
import os
import re
import shutil
import sys
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))  # repo root (sites/report-site/..)
SRC = os.path.join(HERE, "src")
V2 = "experiments/wp2-v2-degradations/"
REP = "experiments/wp2-replica/"
REPORT = {"fr3": V2 + "outputs/fr3/report_val_frozen", "fr1": V2 + "outputs/fr1/report_val_frozen",
          "room0": REP + "outputs/room0/report_val_v2", "office0": REP + "outputs/office0/report_val_v2"}
W4 = "experiments/wp4-correction/"
CELLS = W4 + "outputs/report_v2_localw/cells.csv"
WINDOW = W4 + "data/wp2_window_table.md"
W42 = "experiments/wp4-v2-pose/"
E1VIEW = W42 + "outputs/e1/fr1/fr1_pose_rot_7p34deg_k0_so3hi_exp_linear/eval_v2/val_view_figure/view.json"
W43 = "experiments/wp4-v3-direct/"   # WP4 round 3: results doc (mirror of tool wp4v3/docs/results.md) + step tables for the chart
W43_TABLES = (W43 + "refine-logs/s06_tables.json", W43 + "refine-logs/s07b_tables.json")
CORPUS = [W43 + "docs/results.md", W42 + "docs/results.md", E1VIEW, W4 + "docs/results.md", WINDOW, "experiments/wp1-tum-baseline/docs/results.md", "experiments/wp1-tum-baseline/docs/data.md", REP + "docs/data.md", V2 + "README.md", V2 + "docs/results.md", V2 + "docs/data.md", REP + "README.md", REP + "docs/results.md"]

# text value -> (value in CORPUS, factor), or a list of them when the same text stands for several values:
# text must equal each corpus value x factor, rounded to the text's digits
ROUNDED = {"87": ("87.09", 1), "12.6": ("0.1258", 100), "4.4": ("0.0441", 100), "2.9": ("2.93", 1), "0.41": ("0.406", 1), "42": ("42.1", 1), "32": ("0.0321", 1000),
           "0.29": ("0.291", 1), "0.49": ("0.488", 1), "6.4": ("0.638", 10), "7.5": ("0.746", 10), "0.022": ("0.0215", 1),
           "0.032": ("0.0316", 1), "0.5": ("0.488", 1), "0.04": ("0.0413", 1), "0.05": ("0.0509", 1), "0.3": ("0.291", 1),
           "0.4": ("0.405", 1), "39": ("38.668", 1), "45": ("44.781", 1), "22": ("22.375", 1), "23": ("23.40", 1),
           "16": ("15.9", 1), "18": ("17.9", 1), "1.0": ("1.022", 1), "1.5": ("1.488", 1), "6.0": ("6.027", 1),
           "0.24": ("0.241", 1), "4.4": [("0.0441", 100), ("4.44", 1)], "7.3": ("7.34", 1),
           # WP1 details (results.md: delta<1.25 fraction, wall time in s), WP4 round 2 example view (view.json PSNR)
           "92.3": ("0.9234", 100), "98.6": ("0.9862", 100), "8.8": ("526.6", 1 / 60), "9.5": ("568.4", 1 / 60),
           "11.5": ("11.487475395202637", 1), "17.9": ("17.943872451782227", 1)}
# WP4 round 3 (wp4-v3-direct s13): the rounded values of the round-3 sections, each a rounding of the listed
# wp4-v3-direct/remote-mirror/docs/results.md values (most of these short strings also occur verbatim in some corpus
# file, which alone would pass; listing them ties each one to the value it stands for)
W43_ROUNDED = {"1.4": [("1.37", 1)], "3.2": [("3.23", 1)], "1.7": [("1.71", 1)], "0.4": [("0.383", 1), ("0.389", 1)],
               "3.6": [("3.62", 1)], "2.1": [("2.09", 1)], "1.5": [("1.476", 1), ("1.507", 1)], "3.5": [("3.528", 1)],
               "0.9": [("0.899", 1), ("0.897", 1), ("0.930", 1)], "4.1": [("4.053", 1)], "3.1": [("3.142", 1), ("3.085", 1)],
               "2.6": [("2.588", 1), ("2.59", 1)], "2.4": [("2.41", 1), ("2.413", 1)], "1.8": [("1.83", 1), ("1.826", 1)],
               "0.6": [("0.616", 1)], "0.2": [("0.177", 1)], "0.5": [("0.526", 1)], "1.2": [("1.22", 1)], "4.2": [("4.18", 1)]}
for _k, _v in W43_ROUNDED.items():
    _old = ROUNDED.get(_k, [])
    ROUNDED[_k] = (_old if isinstance(_old, list) else [_old]) + _v
# text value -> (scene, arm, kind, level): mean validation PSNR in levels.csv
TABLE = {"19.4": ("fr3", "fixed", "pose_rot", 1.04), "21.7": ("fr3", "so3", "pose_rot", 1.04),
         "27.0": ("room0", "fixed", "pose_rot", 0.241), "33.3": ("room0", "so3", "pose_rot", 0.241)}
ALLOW = {"30": "2^0.368 = 1.29 brightness; 1/30 s = 0.0321 s", "40": "2^0.464 = 1.38 brightness", "255": "8-bit range",
         "145": "1/0.00689 s = 145", "120": "1/0.00826 s = 121", "12": "date; 12 joint cells", "2.4": "2^1.27 = 2.41 (WP4 strongest brightness, desk)",
         "632": "406 + 226 maps (WP2 real + generated)",
         "25": "WP1 delta < 1.25 = within 25 % of the measured depth"}


def read(p):
    return open(p, encoding="utf-8").read()


def rows(scene, name):
    with open(os.path.join(REPO, REPORT[scene], name), encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["score_type"] == "aligned"]


def curve(scene, arm, kind):
    """[(level, mean PSNR)], starting with (0, clean PSNR = mean + delta)."""
    out, clean = [], None
    for r in rows(scene, "levels.csv"):
        if r["arm"] == arm and r["kind"] == kind:
            v = json.loads(r["psnr"]); m = sum(v) / len(v)
            out.append((float(r["level"]), m)); clean = m + float(r["delta_psnr"])
    return [(0.0, clean)] + sorted(out)


def crossing(scene, kind):
    r, = [r for r in rows(scene, "onset_collapse.csv") if r["arm"] == "fixed" and r["kind"] == kind]
    return json.loads(r["psnr_b"])["crossing"]


T = {"en": {"fr3": "Office (real)", "fr1": "Desk (real)", "room0": "Living room (generated)", "office0": "Lounge (generated)",
            "rot": "Error in camera direction (degrees)", "pos": "Error in camera position (millimetres)", "off": "Correction off",
            "on": "Correction on", "y": "Quality, PSNR (dB)", "slide": "Direction error", "none": "none", "deg": "°",
            "cap": "Below each picture: average quality over all validation photos. The pictures show one of them.",
            "tolcap": "Camera error at which 1 dB of quality is lost, without correction. Each step on the scale is ten times the one before.",
            "refcap": "Map quality as the error in camera direction grows. Where the green line is above the blue one, correction helps. The two charts use different vertical scales.",
            "loss": "Quality lost (dB)", "never": "not reached", "below": "under half dropped", "nt": "not tested", "warn": "warning line, 1 dB", "to": " to ", "cm": " mm", "permille": " ms", "pm": "° per metre", "steps": " of 255 steps", "keep": "1 photo in %s kept", "allk": "1 in 2 to 1 in 64 kept", "ev": "×%s brighter or darker",
            "k": {"pose_rot": "Wrong direction (degrees)", "pose_trans": "Wrong position (millimetres)", "drift_scale": "Stretched path (%)", "drift_yaw": "Turning drift (degrees per metre)", "blur": "Motion blur (milliseconds)", "exposure": "Brightness (EV, 1 = factor 2)", "noise": "Grain (steps out of 255)", "stride": "One photo kept out of …"},
            "w4none": "none", "w4pm": "°/m", "w4keep": "1 in %s kept", "w4plain": "Without the fix", "w4fix": "With the fix", "w4clean": "Clean map without the fix",
            "k4": {"clean": "Clean input", "pose_rot": "Wrong direction", "pose_trans": "Wrong position", "drift_scale": "Stretched path", "drift_yaw": "Turning drift", "blur": "Motion blur", "exposure": "Brightness", "noise": "Grain", "stride": "Fewer photos"},
            "w4th": ["Error", "Strength (office / desk)", "Plain map", "WP2's camera correction", "The fix", "Gain"],
            "w4cap": "Map quality without and with the fix, in the two real scenes (average of office and desk, two training runs each). Each row is one tested setting; the strength is given as office / desk. Right: what the fix gains. Dashed: the clean map without the fix.",
            "w42first": "First selection: desk, 1 run", "w42rows": ["Desk, new run A", "Desk, new run B", "Office, new run A", "Office, new run B"],
            "w42need": "required", "w42x": "Change in camera error with wrong directions (cm); left = lower = better",
            "w42cap": "WP4 round 2: how much the geometric check changed the camera error when the camera directions were wrong (the fix with the check minus the fix without it). Top: the first selection, one training run. Below: the four confirmation cases. Green: lowered by at least the required 0.2 cm; yellow: not.",
            "losscap": "Higher means more quality lost. Each dot is a tested strength (average of its runs). Dashed: the 1 dB warning line. Strengths grow by multiplication from left to right.", "alt": "View of a desk drawn from the map",
            "w43m": {"frozen": "Keep the given cameras", "nf": "Fix while building", "nfR": "Fix while building, then shift back", "robust": "Correct first, then build"},
            "w43c": {"clean": "Clean input", "rot": "Wrong direction", "trans": "Wrong position", "mixed": "Both, smaller"},
            "w43s": {"fr1": "Desk", "fr3": "Office"},
            "w43cap": "WP4 round 3: picture quality when each held-back photo is drawn straight from its given camera position (typical value of three training runs per scene). Each row is one scene and one input; further right is better. The light orange marks (fix while building, then shift back) come from the extra comparison that was added afterwards and only reported."},
     "zh": {"fr3": "办公室（真实）", "fr1": "书桌（真实）", "room0": "客厅（生成）", "office0": "休息室（生成）",
            "rot": "相机朝向误差（度）", "pos": "相机位置误差（毫米）", "off": "不校正", "on": "自动校正", "y": "质量 PSNR（dB）",
            "slide": "朝向误差", "none": "无", "deg": "°",
            "cap": "图下的数字是所有验证照片的平均质量，图片是其中一张。",
            "tolcap": "不校正时，相机误差到多大会损失 1 dB 质量。横轴每一格是前一格的十倍。",
            "refcap": "相机朝向误差变大时，地图质量的变化。绿线高于蓝线的地方，校正有帮助。两张图的纵轴范围不同。",
            "loss": "质量损失（dB）", "never": "没有达到", "below": "不到一半就达到", "nt": "没有测", "warn": "警戒线 1 dB", "to": " 到 ", "cm": " 毫米", "permille": " 毫秒", "pm": "°/米", "steps": " 级（共 255）", "keep": "每 %s 张留一张", "allk": "每 2 张到每 64 张留一张", "ev": "亮度差 %s 倍",
            "k": {"pose_rot": "朝向不准（度）", "pose_trans": "位置不准（毫米）", "drift_scale": "路线拉长（%）", "drift_yaw": "越走越偏（度/米）", "blur": "运动模糊（毫秒）", "exposure": "亮度（EV，1 = 两倍）", "noise": "噪点（共 255 级）", "stride": "每几张留一张"},
            "w4none": "无", "w4pm": "°/米", "w4keep": "每 %s 张留一张", "w4plain": "不加校正", "w4fix": "加上校正", "w4clean": "不校正的干净地图",
            "k4": {"clean": "干净输入", "pose_rot": "朝向不准", "pose_trans": "位置不准", "drift_scale": "路线拉长", "drift_yaw": "越走越偏", "blur": "运动模糊", "exposure": "亮度", "noise": "噪点", "stride": "照片变少"},
            "w4th": ["误差", "强度（办公室 / 书桌）", "普通地图", "WP2 的相机校正", "补救方法", "提升"],
            "w4cap": "两个真实场景里，不加和加上校正时的地图质量（办公室和书桌的平均，每个设置训练两次）。每一行是一个测过的设置，强度写成“办公室 / 书桌”。右边是校正带来的提升。虚线是不校正的干净地图。",
            "w42first": "初选：书桌，1 次训练", "w42rows": ["书桌，新训练 A", "书桌，新训练 B", "办公室，新训练 A", "办公室，新训练 B"],
            "w42need": "要求", "w42x": "朝向不准时相机误差的变化（cm）；越靠左 = 越低 = 越好",
            "w42cap": "WP4 第二轮：相机朝向不准时，几何检查让相机误差变了多少（加检查的补救方法减去不加的）。最上面是初选，只有一次训练；下面是四组确认。绿色：至少降低了要求的 0.2 cm；黄色：没有。",
            "losscap": "越高，质量损失越多。每个点是一个测过的强度（多次训练取平均）。虚线是 1 dB 警戒线。横轴从左到右按倍数增大。", "alt": "从地图画出的桌面画面",
            "w43m": {"frozen": "保持给定的相机", "nf": "边建边修", "nfR": "边建边修，再整体挪回", "robust": "先纠偏，再建图"},
            "w43c": {"clean": "干净输入", "rot": "朝向不准", "trans": "位置不准", "mixed": "两者都有，较小"},
            "w43s": {"fr1": "书桌", "fr3": "办公室"},
            "w43cap": "WP4 第三轮：每张留出照片直接从给定的相机位置画出来时的画面质量（每个场景三次训练的典型值）。每一行是一个场景和一种输入；越靠右越好。浅橙色的标记（边建边修，再整体挪回）来自事后补充的比较，只作报告。"}}


def sig(v):
    return "%.2g" % v


def text(x, y, s, anchor="start", fill="var(--muted)", size=13, weight=400):
    return '<text x="%.1f" y="%.1f" text-anchor="%s" font-size="%d" font-weight="%d" style="fill:%s">%s</text>' % (
        x, y, anchor, size, weight, fill, html.escape(s))


def line(x1, y1, x2, y2):
    return '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" style="stroke:var(--line)"/>' % (x1, y1, x2, y2)


def figure(svg, w, h, label, cap):
    return ('<figure class="chart"><div class="scroll"><svg viewBox="0 0 %d %d" role="img" aria-label="%s">%s</svg></div>'
            '<figcaption>%s</figcaption></figure>' % (w, h, html.escape(label), svg, cap))


def chart_tol(t):
    s, L, W = [], 180, 250
    panels = [("rot", "pose_rot", 1, -2, 0), ("pos", "pose_trans", 10, -0.5, 1.2)]
    for p, (key, kind, f, lo, hi) in enumerate(panels):
        x0 = L + p * (W + 40)
        X = lambda v: x0 + (math.log10(v) - lo) / (hi - lo) * W
        s.append(text(x0, 20, t[key], fill="var(--fg)", weight=600))
        for tick in (0.01, 0.1, 1, 10):
            if lo <= math.log10(tick) <= hi:
                s += [line(X(tick), 36, X(tick), 196), text(X(tick), 214, "%g" % tick, "middle")]
        for i, sc in enumerate(("fr3", "fr1", "office0", "room0")):
            y = 60 + i * 38; v = crossing(sc, kind) * f; c = "var(--b0)" if i < 2 else "var(--b0b)"
            if p == 0: s.append(text(L - 14, y + 4, t[sc], "end", "var(--fg)"))
            s.append('<circle cx="%.1f" cy="%.1f" r="6" style="fill:%s"/>' % (X(v), y, c))
            right = X(v) < x0 + W - 55
            s.append(text(X(v) + (12 if right else -12), y + 4, sig(v), "start" if right else "end", "var(--fg)", 13, 600))
    return figure("".join(s), 740, 224, t["tolcap"], t["tolcap"])


def chart_refine(t):
    s = []
    for p, (sc, lo, hi, step) in enumerate((("fr3", 10, 25, 5), ("room0", 10, 40, 10))):
        x0, W, y0, H = 50 + p * 365, 300, 60, 190
        f, o = dict(curve(sc, "fixed", "pose_rot")), dict(curve(sc, "so3", "pose_rot"))
        lv = sorted(set(f) & set(o))
        X = lambda i: x0 + 14 + i * (W - 28) / (len(lv) - 1)
        Y = lambda v: y0 + H - (v - lo) / (hi - lo) * H
        s.append(text(x0, 24, t[sc], fill="var(--fg)", size=14, weight=600))
        if p == 0: s.append(text(x0, 46, t["y"], size=12))
        for v in range(lo, hi + 1, step):
            s += [line(x0, Y(v), x0 + W, Y(v)), text(x0 - 8, Y(v) + 4, str(v), "end", size=12)]
        for i, l in enumerate(lv): s.append(text(X(i), y0 + H + 20, "%g" % l, "middle", size=12))
        s.append(text(x0 + W / 2, y0 + H + 42, t["rot"], "middle", size=12))
        for d, c, dash in ((f, "var(--b0)", ""), (o, "var(--b1)", ";stroke-dasharray:7 4")):
            pts = " ".join("%.1f,%.1f" % (X(i), Y(d[l])) for i, l in enumerate(lv))
            s.append('<polyline points="%s" style="fill:none;stroke:%s;stroke-width:2.5%s"/>' % (pts, c, dash))
            for i, l in enumerate(lv): s.append('<circle cx="%.1f" cy="%.1f" r="4" style="fill:%s"/>' % (X(i), Y(d[l]), c))
    for k, (key, c) in enumerate((("off", "var(--b0)"), ("on", "var(--b1)"))):
        x = 450 + k * 130
        s.append('<line x1="%d" y1="42" x2="%d" y2="42" style="stroke:%s;stroke-width:2.5%s"/>' % (x, x + 24, c, ";stroke-dasharray:7 4" if k else ""))
        s.append(text(x + 30, 46, t[key], fill="var(--fg)", size=12))
    return figure("".join(s), 730, 306, t["refcap"], t["refcap"])


FACTOR = {"pose_trans": 10, "blur": 1000}
SCENES = ("fr3", "fr1", "room0", "office0")
COLOR = {"fr3": "var(--b0)", "fr1": "var(--s2)", "room0": "var(--b0b)", "office0": "var(--s4)"}
TICKS = {"pose_rot": (0.01, 0.1, 1, 10), "pose_trans": (0.1, 1, 10, 100), "drift_scale": (0.1, 1, 10), "drift_yaw": (0.01, 0.1, 1),
         "blur": (1, 3, 10, 30), "exposure": (0.01, 0.1, 1), "noise": (1, 10, 100), "stride": (2, 4, 8, 16, 32, 64)}


def loss(scene, kind):
    return sorted((float(r["level"]), float(r["delta_psnr"])) for r in rows(scene, "levels.csv") if r["arm"] == "fixed" and r["kind"] == kind)


def chart_loss(t, kinds, hi, step):
    s, n = [], len(kinds); H = 170; cw = 350; W = 280; used = []
    cols = 2; nrow = (n + 1) // cols
    for p, k in enumerate(kinds):
        x0, y0 = 50 + (p % cols) * cw, 70 + (p // cols) * 245
        d = {sc: loss(sc, k) for sc in SCENES}; d = {sc: [(l * FACTOR.get(k, 1), v) for l, v in c] for sc, c in d.items() if c}
        used += [sc for sc in d if sc not in used]
        lv = [l for c in d.values() for l, _ in c]; a, z = math.log(min(lv)), math.log(max(lv))
        X = lambda v: x0 + 8 + (math.log(v) - a) / (z - a) * (W - 16)
        Y = lambda v: y0 + H - max(0.0, v) / hi * H
        s.append(text(x0, y0 - 16, t["k"][k], fill="var(--fg)", weight=600))
        for v in range(0, hi + 1, step): s += [line(x0, Y(v), x0 + W, Y(v)), text(x0 - 8, Y(v) + 4, str(v), "end", size=12)]
        for v in TICKS[k]:
            if min(lv) * 0.99 <= v <= max(lv) * 1.01: s.append(text(X(v), y0 + H + 18, "%g" % v, "middle", size=12))
        s.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" style="stroke:var(--warn-line);stroke-width:1.5;stroke-dasharray:5 4"/>' % (x0, Y(1), x0 + W, Y(1)))
        for sc, c in d.items():
            s.append('<polyline points="%s" style="fill:none;stroke:%s;stroke-width:2.2"/>' % (" ".join("%.1f,%.1f" % (X(l), Y(v)) for l, v in c), COLOR[sc]))
            s += ['<circle cx="%.1f" cy="%.1f" r="3.5" style="fill:%s"/>' % (X(l), Y(v), COLOR[sc]) for l, v in c]
    for i, sc in enumerate(sc for sc in SCENES if sc in used):
        x = 50 + i * 172
        s.append('<circle cx="%d" cy="14" r="5" style="fill:%s"/>' % (x + 5, COLOR[sc])); s.append(text(x + 16, 18, t[sc], fill="var(--fg)", size=12))
    cap = t["loss"] + ". " if t is T["en"] else t["loss"] + "。"
    return figure("".join(s), 740, 30 + nrow * 245, cap + t["losscap"], cap + t["losscap"])


def fmt(v):
    return "%.0f" % v if v >= 9.95 else "%.2g" % v


def with_unit(t, kind, v):
    if kind == "exposure": return t["ev"] % ("%.3f" % 2 ** v if v < 0.01 else "%.2f" % 2 ** v if v < 1 else fmt(2 ** v))
    if kind == "stride": return t["keep"] % fmt(v)
    return fmt(v * FACTOR.get(kind, 1)) + {"pose_rot": t["deg"], "pose_trans": t["cm"], "drift_scale": "%", "drift_yaw": t["pm"], "blur": t["permille"], "noise": t["steps"]}[kind]


def macro(t, m):
    op, a = m.group(1), m.group(2).split(":")
    if op == "W": return "%.1f" % wp4(a[0], int(a[1]), a[2])
    if op == "C": return "%.1f" % curve(a[0], "fixed", "pose_rot")[0][1]
    if op == "D": return "%.1f" % dict(loss(a[0], a[1]))[float(a[2])]
    if op == "N":
        v = -dict(loss(a[0], a[1]))[float(a[2])]; return ("+" if v > 0 else "−") + "%.1f" % abs(v)
    if op == "R":
        if a[0] == "stride": return t["allk"]
        lv = [l for sc in SCENES for l, _ in loss(sc, a[0])]
        return with_unit(t, a[0], min(lv)) + t["to"] + with_unit(t, a[0], max(lv))
    if op == "F": return " → ".join("%.1f" % dict(curve(a[0], arm, "pose_rot"))[float(a[1])] for arm in ("fixed", "so3")) + ("" if a[1] == "0" else "<br><small>%.2g°</small>" % float(a[1]))
    kind, sc = a                                                                   # L = 1 dB limit
    if not loss(sc, kind): return '<span class="dir">%s</span>' % t["nt"]
    r, = [r for r in rows(sc, "onset_collapse.csv") if r["arm"] == "fixed" and r["kind"] == kind]
    b = json.loads(r["psnr_b"])
    return with_unit(t, kind, b["crossing"]) if b["crossing"] else t["never" if b["case"] == "no_crossing" else "below"]


# ---------- WP4: plain map (fixed) against the fix (so3hi_exp_linear), localw PSNR, mean over seeds, then scenes ----------
W4_CELLS = [("clean", 0), ("pose_rot", 3), ("pose_rot", 4), ("pose_rot", 5), ("pose_trans", 3), ("pose_trans", 4), ("pose_trans", 5),
            ("drift_scale", 3), ("drift_scale", 4), ("drift_yaw", 3), ("drift_yaw", 4), ("blur", 5), ("blur", 6),
            ("exposure", 4), ("exposure", 5), ("noise", 5), ("stride", 2)]
W4_METHOD = {"fix": "so3hi_exp_linear", "plain": "fixed", "rot": "so3hi", "exp": "exp_linear", "blur": "so3hi_exp_blur", "so3": "so3"}


def wp4_has(kind, level, method):
    with open(os.path.join(REPO, CELLS), encoding="utf-8") as f:
        return any(r["kind"] == kind and int(r["level"]) == level and r["method"] == W4_METHOD.get(method, method) for r in csv.DictReader(f))


def wp4(kind, level, method):
    """Main WP4 score (localw PSNR) of one method in one cell: mean over seeds per scene, then over the two scenes."""
    with open(os.path.join(REPO, CELLS), encoding="utf-8") as f:
        v = {}
        for r in csv.DictReader(f):
            if r["kind"] == kind and int(r["level"]) == level and r["method"] == W4_METHOD.get(method, method):
                v.setdefault(r["scene"], []).append(float(r["localw_psnr"]))
    if sorted(v) != ["fr1", "fr3"]: sys.exit("WP4 cell %s L%d %s not found" % (kind, level, method))
    return sum(sum(x) / len(x) for x in v.values()) / 2


def window():
    """{(kind, level): (desk value, office value)} as numbers, from WP4's level table (fr1 = desk, fr3 = office)."""
    out, kind = {}, None
    for ln in read(os.path.join(REPO, WINDOW)).splitlines():
        m = re.match(r"## (\w+)", ln)
        if m: kind = m.group(1); continue
        m = re.match(r"\|\s*\**L(\d)\**\s*\|\s*([\d.]+)[^|]*\|[^|]*\|[^|]*\|[^|]*\|\s*([\d.]+)", ln)
        if m and kind: out[(kind, int(m.group(1)))] = (float(m.group(2)), float(m.group(3)))
    return out


def strength(t, kind, level):
    if kind == "clean": return t["w4none"]
    desk, office = window()[(kind, level)]
    def one(v):
        if kind == "exposure": return "×" + ("%.2f" % 2 ** v)
        if kind == "stride": return t["w4keep"] % fmt(v)
        if kind == "pose_trans": return fmt(v * 10) + t["cm"]
        if kind == "pose_rot": return "%.3g" % v + t["deg"]
        return fmt(v) + {"drift_scale": "%", "drift_yaw": t["w4pm"], "blur": t["permille"], "noise": t["steps"]}[kind]
    a, b = one(office), one(desk)
    return a if a == b else a + " / " + b


def chart_wp4(t):
    s, L, x0, W, top, RH = [], 14, 300, 330, 62, 27
    lo, hi = 12, 26
    X = lambda v: x0 + (v - lo) / (hi - lo) * W
    n = len(W4_CELLS); bottom = top + n * RH
    for v in range(lo, hi + 1, 2):
        s += [line(X(v), top - 8, X(v), bottom), text(X(v), bottom + 18, str(v), "middle", size=12)]
    s.append(text(X((lo + hi) / 2), bottom + 40, t["y"], "middle", size=12))
    c = wp4("clean", 0, "plain")
    s.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" style="stroke:var(--warn-line);stroke-width:1.5;stroke-dasharray:5 4"/>' % (X(c), top - 8, X(c), bottom))
    prev = None
    for i, (k, l) in enumerate(W4_CELLS):
        y = top + i * RH + RH / 2
        if k != prev and i: s.append(line(L, y - RH / 2, x0 + W + 70, y - RH / 2))
        if k != prev: s.append(text(L, y + 4, t["k4"][k], fill="var(--fg)", size=13, weight=600))
        prev = k
        s.append(text(x0 - 12, y + 4, strength(t, k, l), "end", size=12))
        a, b = wp4(k, l, "plain"), wp4(k, l, "fix")
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" style="stroke:var(--b1);stroke-width:3;opacity:0.45"/>' % (X(a), y, X(b), y))
        s.append('<circle cx="%.1f" cy="%.1f" r="5.5" style="fill:var(--b0)"/>' % (X(a), y))
        s.append('<circle cx="%.1f" cy="%.1f" r="5.5" style="fill:var(--b1)"/>' % (X(b), y))
        s.append(text(x0 + W + 14, y + 4, "+%.1f dB" % (b - a), fill="var(--b1-text)", size=12, weight=600))
    for k, (key, col) in enumerate((("w4plain", "var(--b0)"), ("w4fix", "var(--b1)"))):
        x = L + k * 190
        s.append('<circle cx="%d" cy="20" r="5.5" style="fill:%s"/>' % (x + 5, col)); s.append(text(x + 16, 24, t[key], fill="var(--fg)", size=12))
    s.append('<line x1="%d" y1="20" x2="%d" y2="20" style="stroke:var(--warn-line);stroke-width:1.5;stroke-dasharray:5 4"/>' % (L + 380, L + 404))
    s.append(text(L + 410, 24, t["w4clean"], fill="var(--fg)", size=12))
    return figure("".join(s), 720, bottom + 52, t["w4cap"], t["w4cap"])


def table_wp4(t):
    """All 17 WP4 settings: plain map, WP2's camera correction (where it was run), the fix, and the fix's gain."""
    out, prev = [], None
    for k, l in W4_CELLS:
        a, b = wp4(k, l, "plain"), wp4(k, l, "fix")
        so3 = "%.1f" % wp4(k, l, "so3") if wp4_has(k, l, "so3") else "—"
        name = t["k4"][k] if k != prev else ""
        prev = k
        out.append('<tr><td><b>%s</b></td><td>%s</td><td class="n">%.1f</td><td class="n">%s</td><td class="n">%.1f</td><td class="n">+%.1f</td></tr>'
                   % (name, strength(t, k, l), a, so3, b, b - a))
    h = t["w4th"]
    return ('<div class="tbl"><table><thead><tr><th>%s</th><th>%s</th><th class="n">%s</th><th class="n">%s</th><th class="n">%s</th>'
            '<th class="n">%s</th></tr></thead><tbody>%s</tbody></table></div>' % (h[0], h[1], h[2], h[3], h[4], h[5], "".join(out)))


# ---------- WP4 round 2: HE - H change of Rotation L5 ATE, screening (fr1 k0) and the 4 confirmation pairs ----------
def chart_wp4v2(t):
    root = os.path.join(REPO, W42, "outputs")
    cand, verd = (json.loads(read(os.path.join(root, f))) for f in ("candidate.json", "verdict.json"))
    if cand["result"].get("candidate") not in (None, "HE") or verd["candidate"] != "HE" or verd["result"]["confirmed"]:
        sys.exit("WP4 round 2 decision files do not match the text (candidate HE, not confirmed)")
    i = cand["inputs"]; pairs = verd["result"]["pairs"]
    rows = [(t["w42first"], i["HE"]["rot"]["ate"] - i["H"]["rot"]["ate"], None)]
    rows += [(lab, pairs[k]["ate_rot_diff_cm"], pairs[k]["ate_rot_ok"]) for lab, k in zip(t["w42rows"], ("fr1_k1", "fr1_k2", "fr3_k1", "fr3_k2"))]
    lo, hi, x0, W, top, RH, need = -0.8, 0.2, 250, 380, 40, 40, -0.2
    X = lambda v: x0 + (v - lo) / (hi - lo) * W
    s, bottom = [], top + len(rows) * RH + 10
    for v in (-0.8, -0.6, -0.4, -0.2, 0.0, 0.2):
        s += [line(X(v), top - 6, X(v), bottom), text(X(v), bottom + 18, ("%.1f" % v).replace("-", "−"), "middle", size=12)]
    s.append(text(X((lo + hi) / 2), bottom + 40, t["w42x"], "middle", size=12))
    s.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" style="stroke:var(--fg);stroke-width:1.5"/>' % (X(0), top - 6, X(0), bottom))
    s.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" style="stroke:var(--warn-line);stroke-width:2;stroke-dasharray:5 4"/>' % (X(need), top - 14, X(need), bottom))
    s.append(text(X(need), top - 20, "%s ≤ −0.2 cm" % t["w42need"], "middle", "var(--fg)", 12, 600))
    for k, (lab, v, ok) in enumerate(rows):
        y = top + k * RH + (10 if k else 0) + RH / 2
        col = "var(--b0)" if ok is None else "var(--b1)" if ok else "var(--warn-line)"
        a, b = sorted((X(0), X(v)))
        s.append(text(14, y + 4, lab, fill="var(--fg)", size=13, weight=600 if ok is None else 400))
        s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="18" rx="2" style="fill:%s"/>' % (a, y - 9, max(b - a, 1.5), col))
        lbl = ("%+.3f cm" % v).replace("-", "−")
        left = v < 0 and b - a > 60                                       # short bars: label right of the zero line
        s.append(text(a - 8, y + 4, lbl, "end", "var(--fg)", 12, 600) if left else text(max(b, X(0)) + 8, y + 4, lbl, "start", "var(--fg)", 12, 600))
    s.append(line(14, top + RH + 5, x0 + W, top + RH + 5))
    return figure("".join(s), 680, bottom + 52, t["w42cap"], t["w42cap"])


# ---------- WP4 round 3: median val PSNR at the given test pose per method, condition and scene ----------
W43_METHODS = (("frozen", "var(--b0)", "circle"), ("nf", "var(--s4)", "square"), ("nfR", "var(--b0b)", "diamond"),
               ("robust", "var(--b1)", "triangle"))


def wp4v3_medians():
    """Medians over k3-k5 of the val PSNR (branch U = in place; NF∘R = NF's branch R of the added analysis O12).
    Frozen / NF / Robust are checked against the results doc's method table (m_methods, 2 decimals)."""
    s06, s07b = (json.loads(read(os.path.join(REPO, f))) for f in W43_TABLES)
    med = lambda v: sorted(v)[len(v) // 2] if len(v) == 3 else sys.exit("WP4 round 3: expected 3 seeds, got %d" % len(v))
    out = {}
    for sc in ("fr1", "fr3"):
        for c in ("clean", "rot", "trans", "mixed"):
            d = {m: med([r["U_psnr"] for r in s06["runs"] if (r["scene"], r["cond"], r["method"]) == (sc, c, m)])
                 for m in ("frozen", "nf", "robust")}
            d["nfR"] = med([r["branches"]["R"]["psnr"] for r in s07b["models"] if (r["scene"], r["cond"], r["method"]) == (sc, c, "nf")])
            out[sc, c] = d
    doc = read(os.path.join(REPO, W43, "docs/results.md"))
    names = {"Clean": "clean", "Rotation L5": "rot", "Translation L5": "trans", "Mixed": "mixed"}
    seen = 0
    for sc, cond, meth, psnr in re.findall(r"^\| (fr[13]) \| (Clean|Rotation L5|Translation L5|Mixed) \| (Frozen|NF|Robust) \| ([\d.]+) \|", doc, flags=re.M):
        seen += 1
        if "%.2f" % out[sc, names[cond]][meth.lower()] != psnr:
            sys.exit("WP4 round 3 chart: %s %s %s median does not match results.md (%s)" % (sc, cond, meth, psnr))
    if seen != 24:
        sys.exit("WP4 round 3 chart: found %d of 24 method rows in results.md" % seen)
    return out


def marker(shape, x, y, col):
    if shape == "circle":
        return '<circle cx="%.1f" cy="%.1f" r="6" style="fill:%s"/>' % (x, y, col)
    if shape == "square":
        return '<rect x="%.1f" y="%.1f" width="11" height="11" style="fill:%s"/>' % (x - 5.5, y - 5.5, col)
    if shape == "diamond":
        return '<path d="M%.1f %.1fl7 7l-7 7l-7 -7z" style="fill:%s"/>' % (x, y - 7, col)
    return '<path d="M%.1f %.1fl7 12h-14z" style="fill:%s"/>' % (x, y - 7, col)


def chart_wp4v3(t):
    M = wp4v3_medians()
    s, L, x0, W, top, RH, lo, hi = [], 14, 230, 420, 74, 26, 11, 23
    X = lambda v: x0 + (v - lo) / (hi - lo) * W
    rows = [(c, sc) for c in ("clean", "rot", "trans", "mixed") for sc in ("fr1", "fr3")]
    bottom = top + len(rows) * RH
    for v in range(lo, hi + 1, 2):
        s += [line(X(v), top - 8, X(v), bottom), text(X(v), bottom + 18, str(v), "middle", size=12)]
    s.append(text(X((lo + hi) / 2), bottom + 40, t["y"], "middle", size=12))
    for i, (c, sc) in enumerate(rows):
        y = top + i * RH + RH / 2
        if sc == "fr1":
            if i: s.append(line(L, y - RH / 2, x0 + W, y - RH / 2))
            s.append(text(L, y + 4, t["w43c"][c], fill="var(--fg)", size=13, weight=600))
        s.append(text(x0 - 12, y + 4, t["w43s"][sc], "end", size=12))
        vals = [M[sc, c][m] for m, _, _ in W43_METHODS]
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" style="stroke:var(--line);stroke-width:2"/>' % (X(min(vals)), y, X(max(vals)), y))
        for m, col, shape in W43_METHODS:
            s.append(marker(shape, X(M[sc, c][m]), y, col))
    for k, (m, col, shape) in enumerate(W43_METHODS):
        x, y = L + (k % 2) * 330, 18 + (k // 2) * 22
        s.append(marker(shape, x + 6, y, col)); s.append(text(x + 18, y + 4, t["w43m"][m], fill="var(--fg)", size=12))
    return figure("".join(s), 680, bottom + 52, t["w43cap"], t["w43cap"])


# slider position -> (index in src/renders file names, level)
SLIDER = [(0, 0.0), (2, 0.0563), (3, 0.241), (4, 1.04), (5, 4.44), (6, 19.0)]


def slider(lang):
    t = T[lang]; f, o = dict(curve("fr3", "fixed", "pose_rot")), dict(curve("fr3", "so3", "pose_rot"))
    data = [{"label": t["none"] if l == 0 else "%.2g%s" % (l, t["deg"]), "fixed": "%.1f" % f[l], "so3": "%.1f" % o[l]} for _, l in SLIDER]
    start = 3
    shots = ""
    for arm, key in (("fixed", "off"), ("so3", "on")):
        imgs = "".join('<img src="assets/renders/rot%d_%s.jpg" width="640" height="480" alt="%s, %s, %s"%s>' % (
            i, arm, t["alt"], t[key], data[k]["label"], "" if k == start else " hidden") for k, (i, _) in enumerate(SLIDER))
        shots += '<div class="shot" data-arm="%s">%s<div><span>%s</span><b>%s dB</b></div></div>' % (arm, imgs, t[key], data[start][arm])
    return ('<div class="compare" data-levels="%s"><div class="ctl"><label for="%s-level">%s</label>'
            '<input id="%s-level" type="range" min="0" max="%d" value="%d"><output for="%s-level">%s</output></div>'
            '<div class="pair">%s</div><p>%s</p></div>' % (html.escape(json.dumps(data, ensure_ascii=False)), lang, t["slide"], lang,
                                                         len(SLIDER) - 1, start, lang, data[start]["label"], shots, t["cap"]))


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts = []

    def handle_data(self, d):
        self.parts.append(d)


def numbers(s):
    return {n.rstrip(",").replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s)}


def text_numbers(markup):
    p = TextOnly(); p.feed(markup); return numbers(" ".join(p.parts))


def same(txt, value):
    return abs(float(txt) - value) <= 0.5 * 10 ** -len(txt.partition(".")[2]) + 1e-9


def main():
    errors = []
    doc = {l: read(os.path.join(SRC, l + ".html")) for l in ("en", "zh")}
    keys = {l: re.findall(r'<section id="%s-([^"]+)" data-key="\1"' % l, doc[l]) for l in doc}
    if keys["en"] != keys["zh"] or len(keys["en"]) != doc["en"].count("<section"): errors.append("sections differ: %s" % keys)
    ids = set(re.findall(r'\sid="([^"]+)"', doc["en"] + doc["zh"]))
    errors += ["broken link #" + h for h in re.findall(r'href="#([^"]+)"', doc["en"] + doc["zh"]) if h not in ids]
    nums = {l: text_numbers(doc[l]) for l in doc}
    if nums["en"] != nums["zh"]: errors.append("numbers differ: EN only %s, ZH only %s" % (sorted(nums["en"] - nums["zh"]), sorted(nums["zh"] - nums["en"])))
    corpus = set().union(*(numbers(read(os.path.join(REPO, c))) for c in CORPUS))
    for n in sorted(nums["en"]):
        if re.fullmatch(r"\d+", n) and (int(n) <= 10 or 1990 <= int(n) <= 2030): continue
        if n in TABLE:
            sc, arm, kind, lv = TABLE[n]
            if not same(n, dict(curve(sc, arm, kind))[lv]): errors.append("%s does not match the table" % n)
        elif n in ROUNDED:
            for src, f in ROUNDED[n] if isinstance(ROUNDED[n], list) else [ROUNDED[n]]:
                if src not in corpus or not same(n, float(src) * f): errors.append("%s is not a rounding of %s" % (n, src))
        elif n not in corpus and n not in ALLOW:
            errors.append("number without a source: " + n)
    out = os.path.join(HERE, "assets", "renders")
    os.makedirs(out, exist_ok=True)
    for d, img in set(re.findall(r'src="assets/(renders|figures)/([^"]+)"', doc["en"] + doc["zh"])):
        os.makedirs(os.path.join(HERE, "assets", d), exist_ok=True)
        if os.path.isfile(os.path.join(SRC, d, img)): shutil.copy2(os.path.join(SRC, d, img), os.path.join(HERE, "assets", d))
        else: errors.append("missing image " + img)
    for i, _ in SLIDER:
        for arm in ("fixed", "so3"):
            name = "rot%d_%s.jpg" % (i, arm)
            if os.path.isfile(os.path.join(SRC, "renders", name)): shutil.copy2(os.path.join(SRC, "renders", name), out)
            else: errors.append("missing render " + name)
    if errors:
        for e in errors: print("ERROR:", e)
        sys.exit(1)

    for l in doc:
        doc[l] = (doc[l].replace("<!--SLIDER-->", slider(l)).replace("<!--CHART-TOL-->", chart_tol(T[l]))
                  .replace("<!--CHART-REFINE-->", chart_refine(T[l])).replace("<!--CHART-WP4-->", chart_wp4(T[l])).replace("<!--CHART-WP4V2-->", chart_wp4v2(T[l]))
                  .replace("<!--CHART-WP4V3-->", chart_wp4v3(T[l]))
                  .replace("<!--TABLE-WP4-->", table_wp4(T[l])))
        for name, kinds, hi, step in (("pose", ("pose_rot", "pose_trans"), 30, 10), ("drift", ("drift_scale", "drift_yaw"), 15, 5),
                                      ("image", ("blur", "exposure", "noise", "stride"), 30, 10)):
            doc[l] = doc[l].replace("<!--CHART-%s-->" % name, chart_loss(T[l], kinds, hi, step))
        doc[l] = re.sub(r"<!--([CDNRFLW]):([\w.:]+)-->", lambda m: macro(T[l], m), doc[l])
        if "<!--" in doc[l]: errors.append("unresolved placeholder in " + l)
    if errors: sys.exit("\n".join(errors))
    head = ('<title>VAMR Progress Report</title>\n<meta name="claude:search" content="A bilingual (English and Chinese) progress report '
            'on a research project about robot 3D mapping with Gaussian Splatting. It explains each experiment in plain language: '
            'its goal, how it was run, what came out and what it means, with charts, example renders and a before-and-after slider. '
            'A long scrolling report page with a table of contents and a language switch.">\n'
            '<meta name="claude:viewport-fit-sides" content="cover">\n'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&amp;'
            'family=JetBrains+Mono&amp;family=Space+Grotesk:wght@500;600&amp;display=swap">\n<style>\n%s</style>\n' % read(os.path.join(SRC, "style.css")))
    body = ('<div class="topbar"><div class="topbar-inner"><div class="brand">VAMR</div>'
            '<div class="lang" role="group" aria-label="Language"><button type="button" data-set-lang="en" aria-pressed="false">EN</button>'
            '<button type="button" data-set-lang="zh" aria-pressed="false">中文</button></div></div></div>\n'
            '<div class="layout">\n<details class="toc" open><summary>Contents</summary><nav><ol></ol></nav></details>\n<main>\n%s\n%s\n</main>\n</div>\n'
            '<script>\n%s</script>\n' % (doc["en"], doc["zh"].replace("<article ", "<article hidden ", 1), read(os.path.join(SRC, "app.js"))))
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    with open(os.path.join(HERE, "dist", "artifact.html"), "w", encoding="utf-8") as f: f.write(head + body)
    with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8") as f:
        f.write('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, '
                'initial-scale=1, viewport-fit=cover">\n<style>[hidden]{display:none!important}</style>\n%s</head>\n<body>\n%s</body>\n</html>\n' % (head, body))
    print("OK: %d sections per language, %d numbers checked" % (len(keys["en"]), len(nums["en"])))


if __name__ == "__main__":
    main()
