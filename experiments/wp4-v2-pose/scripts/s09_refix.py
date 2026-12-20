#!/usr/bin/env python3
"""s09 re-review fixes (wording only), EN draft + ZH; each old text must occur exactly once.  Usage: s09_refix.py ROUND_TAG"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
EN = ROOT / "refine-logs" / "orchestration" / "s09_results_en.md"
ZH = ROOT / "refine-logs" / "EXPERIMENT_RESULTS.md"
FIX = {
 "A11-1_re1": (
  [("- **Q3 (single-pair epipolar term).** On Rotation L5 the term lowers ATE",
    "- **Q3 (single-pair epipolar term).** In the fr1 k0 screening (one seed), on Rotation L5 the term lowers ATE"),
   ("By the reading rule of plan §3.2 this points to the camera movement\n  rather than map learning; the maps are trained jointly with their cameras (and DOFtrans also learns exposure), so the\n  difference cannot be split",
    "By the reading rule of plan §3.2 this supports a role for letting the\n  cameras move; the maps are trained jointly with their cameras (and DOFtrans also learns exposure), so the\n  difference cannot be split")],
  [("- **Q3（单对极线项）。** 在 Rotation L5 上，极线项使", "- **Q3（单对极线项）。** 在 fr1 k0 筛选中（一个种子），Rotation L5 上极线项使"),
   ("按计划 §3.2 的解读规则，这指向相机\n  移动而不是地图学习；但地图", "按计划 §3.2 的解读规则，这支持\n  “允许相机移动”起了作用；但地图")]),
 "A2_pre": (
  [("so the s04–s06 trainings and all scorings ran the bundle d code. The s03 pre-runs (smokes, λ calibration T016, R0 T018) ran on bundle c",
    "so the s04–s06 trainings with their scorings, the E1 re-scores and the test scoring ran the bundle d code. The s03 pre-runs (smokes, λ calibration T016, R0 T018, with their val scoring) ran on bundle c")],
  [("所以 s04–s06 的训练和全部评分运行的是 bundle d 的代码。s03 的预运行（smoke、λ 标定 T016、R0 T018）用的是 bundle c",
    "所以 s04–s06 的训练及其评分、E1 重新评分和 test 评分运行的是 bundle d 的代码。s03 的预运行（smoke、λ 标定 T016、R0 T018，连同它们的 val 评分）用的是 bundle c")]),
 "A2_re1": (
  [("the s03 pre-runs, R0 included, used bundle `…c`, which differs from d only in queue/gate code; bundle",
    "the s03 v2 pre-runs, R0 included, used bundle `…c` (smoke T002 used the round-1 bundle on purpose); c differs from d\nin the gate/check code, the queue, `env.sh`, a test and `CODE_VERSION.txt`, not in training, scoring or calibration code; bundle"),
   ("s03 pre-runs (smokes, λ calibration T016, R0 T018, with their val scoring) ran on bundle c (T018's `run_meta.json` names it), which differs from d only in queue/gate code (`CODE_CHANGES.md` §7).",
    "s03 v2 pre-runs (the v2 smokes, λ calibration T016, R0 T018, with their val scoring) ran on bundle c (T018's `run_meta.json` names it; smoke T002 used the round-1 bundle on purpose); c differs from d in the gate/check code, the queue, `env.sh`, a test and `CODE_VERSION.txt`, not in training, scoring or calibration code (`CODE_CHANGES.md` §7).")],
  [("s03 的预运行（包括 R0）用的是 bundle `…c`，它与 d 只在队列/闸门代码上不同；",
    "s03 的 v2 预运行（包括 R0）用的是 bundle `…c`（smoke T002 按设计用第一轮 bundle）；c 与 d 的差别在闸门/检查代码、队列、`env.sh`、一个测试和 `CODE_VERSION.txt`，不在训练、评分或标定代码；"),
   ("s03 的预运行（smoke、λ 标定 T016、R0 T018，连同它们的 val 评分）用的是 bundle c（T018 的 `run_meta.json` 记录了它），它与 d 只在队列/闸门代码上不同（`CODE_CHANGES.md` §7）。",
    "s03 的 v2 预运行（v2 smoke、λ 标定 T016、R0 T018，连同它们的 val 评分）用的是 bundle c（T018 的 `run_meta.json` 记录了它；smoke T002 按设计用第一轮 bundle）；c 与 d 的差别在闸门/检查代码、队列、`env.sh`、一个测试和 `CODE_VERSION.txt`，不在训练、评分或标定代码（`CODE_CHANGES.md` §7）。")]),
 "A7_re1": (
  [("are read by the bundle from `run_meta.json` (`cost.train_wall_s`), equal to `cost.json` `train_wall_s` in all\n116 trainings.",
    "are read by the bundle from `run_meta.json` (top-level `train_wall_s`, also stored as `cost.train_wall_s`), equal to\n`cost.json` `train_wall_s` in all 116 trainings (`scripts/results_check.py` checks this)."),
   ("**All paired differences** (HE − H on every cell; HE − fixed for P11 and ATE):",
    "**All paired differences** (HE − H on every cell; HE − fixed for P11 and ATE; the common-support ΔMAE from\n`checks/s06_common_depth.json`, entries `HE_vs_H`):")],
  [("代价规则的训练时间由 bundle 从 `run_meta.json`（`cost.train_wall_s`）读取，在全部\n116 次训练中都等于 `cost.json` 的 `train_wall_s`。",
    "代价规则的训练时间由 bundle 从 `run_meta.json`（顶层的 `train_wall_s`，也存为 `cost.train_wall_s`）读取，在全部\n116 次训练中都等于 `cost.json` 的 `train_wall_s`（`scripts/results_check.py` 检查这一点）。"),
   ("**全部配对差**（每个单元的 HE − H；P11 和 ATE 的 HE − fixed）：",
    "**全部配对差**（每个单元的 HE − H；P11 和 ATE 的 HE − fixed；共同区域 ΔMAE 来自\n`checks/s06_common_depth.json` 的 `HE_vs_H` 条目）：")]),
 "A9-1_re1": (
  [("models without a\nstored `localw`, the WP2 `fixed` ones, are compared with `aligned`, E1-4)",
    "the eight WP2\n`fixed` models of Clean and Exposure L5 have no stored `localw` and are compared with `aligned`, E1-4)")],
  [("没有保存 `localw` 的模型，即 WP2 的 `fixed`，与 `aligned` 比较，E1-4）",
    "Clean 和 Exposure L5 的 8 个 WP2 `fixed` 模型没有保存 `localw`，与 `aligned` 比较，E1-4）")]),
 "A10_re1": (
  [("the E1 re-scores and the test scoring ran the bundle d code. The s03 v2 pre-runs (the v2 smokes, λ calibration T016, R0 T018, with their val scoring)",
    "the 55 E1 re-scores of s05 (T062–T116) and the test scoring ran the bundle d code. The s03 v2 pre-runs (the v2 smokes, λ calibration T016, the RS re-score T017, R0 T018, with their val scoring)")],
  [("所以 s04–s06 的训练及其评分、E1 重新评分和 test 评分运行的是 bundle d 的代码。s03 的 v2 预运行（v2 smoke、λ 标定 T016、R0 T018，连同它们的 val 评分）",
    "所以 s04–s06 的训练及其评分、s05 的 55 个 E1 重新评分（T062–T116）和 test 评分运行的是 bundle d 的代码。s03 的 v2 预运行（v2 smoke、λ 标定 T016、RS 重新评分 T017、R0 T018，连同它们的 val 评分）")]),
 "A14_pre": (
  [("s07 and s08; s01 and s02 wrote nothing on tool outside `wp4v2`. A whole-period check",
    "s07 and s08; s01, s02 and s04 have no check of their own, and there are short unchecked intervals between one step's check and the next step's marker. A whole-period check")],
  [("s07 和 s08；s01 和 s02 没有在 tool 上 `wp4v2` 以外写入。s09 的全时段检查",
    "s07 和 s08；s01、s02 和 s04 没有自己的检查，相邻步骤的检查与下一步的标记之间也有短的未检查间隔。s09 的全时段检查")]),
}
def apply(p, edits):
    t = p.read_text()
    for a, b in edits:
        if t.count(a) != 1:
            sys.exit("%s: %d x %r" % (p.name, t.count(a), a[:70]))
        t = t.replace(a, b)
    return t
tag = sys.argv[1]
e, z = FIX[tag]
te, tz = apply(EN, e), apply(ZH, z)
EN.write_text(te); ZH.write_text(tz)
print(tag, "EN", len(e), "ZH", len(z))
