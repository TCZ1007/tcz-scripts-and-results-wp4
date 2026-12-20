#!/usr/bin/env python3
"""s09: wording fixes from the Codex audit (refine-logs/audit/), EN draft + ZH.  Wording, source lines and qualifiers only:
no result number, run set, verdict, score definition or frozen number changes.  Each `old` must occur exactly once.

    python3 scripts/s09_doc_fixes.py      (idempotence: refuses to run if an `old` is missing; run once on the s08 texts)

EN: refine-logs/orchestration/s09_results_en.md (copy of tool docs/results.md after s08; pushed to tool afterwards)
ZH: refine-logs/EXPERIMENT_RESULTS.md
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EN = ROOT / "refine-logs" / "orchestration" / "s09_results_en.md"
ZH = ROOT / "refine-logs" / "EXPERIMENT_RESULTS.md"

E = []   # (finding, old, new)
Z = []

# ---------------------------------------------------------------- §0 summary (A4, A5/A11, A6, A12-3)
E.append(("A4", "local registration of the val view: P11 − P01 is +3.70 to +5.99 dB",
          "local registration of the val view: P11 − P01 (registration measured with interpolated exposure, so it also holds\n"
          "  the interaction) is +3.70 to +5.99 dB"))
Z.append(("A4", "P11 − P01 为 +3.70 到 +5.99 dB（每个条件两场景的均值）",
          "P11 − P01（在插值曝光下量出的配准部分，因此也包含交互项）为 +3.70 到 +5.99 dB（每个条件两场景的均值）"))
E.append(("A11-1", "Yes, on fr1 k0 Rotation L5, whose input centres are exact:",
          "Yes in the one tested case (fr1 k0 Rotation L5, one seed), whose input centres are exact:"))
Z.append(("A11-2", "是。fr1 k0 Rotation L5 的输入相机中心是准确的：",
          "在唯一测试的情形（fr1 k0 Rotation L5，一个种子）中是。该条件的输入相机中心是准确的："))
E.append(("A5", "S keeps the centres (ATE 1.39 cm)", "S keeps the centres much closer (ATE 1.39 cm)"))
Z.append(("A11-2", "S 保住了中心（ATE 1.39 cm）", "S 让中心偏离得少得多（ATE 1.39 cm）"))
E.append(("A12-3", "and on the other four conditions it changes ATE by at most\n  0.055 cm.",
          "and on the other four conditions it changes ATE by less than\n  0.06 cm."))
Z.append(("A12-3", "在其余四个条件上 ATE 的变化最多 0.055 cm", "在其余四个条件上 ATE 的变化小于 0.06 cm"))
E.append(("A6", "The term is scale-invariant by construction (unit test), so it\n  cannot recover true scale.",
          "For the pairs that take part (baseline above the 1 mm skip) the term is scale-invariant by\n"
          "  construction (unit test), so it cannot recover true scale."))
Z.append(("A6", "极线项在构造上与尺度无关（单元测试），所以它不能恢复真实尺度。",
          "对参与计算的图像对（基线大于 1 mm 的跳过界限），极线项在构造上与尺度无关（单元测试），所以它不能恢复真实尺度。"))

# ---------------------------------------------------------------- §1 (A2/A14 bundle c, read-only wording; A1/A9-7 GPU-hour sources)
E.append(("A2/A14", "bundle `wp4v2_bundle_20261214d` for training and scoring (MANIFEST `7a0e2c5a…3729`;\n"
                    "bundle `…e` only for the queue and the k2 folders, §9), env `nerfstudio_wp2` read-only,",
          "bundle `wp4v2_bundle_20261214d` for training and scoring from s04 on (MANIFEST `7a0e2c5a…3729`;\n"
          "the s03 pre-runs, R0 included, used bundle `…c`, which differs from d only in queue/gate code; bundle `…e` only for\n"
          "the queue and the k2 folders, §9), env `nerfstudio_wp2` used read-only (write checks, §9),"))
Z.append(("A2/A14", "训练和评分用 bundle `wp4v2_bundle_20261214d`（MANIFEST `7a0e2c5a…3729`；\n"
                    "bundle `…e` 只用于队列和 k2 条件目录，§9），env `nerfstudio_wp2` 只读，",
          "从 s04 起训练和评分用 bundle `wp4v2_bundle_20261214d`（MANIFEST `7a0e2c5a…3729`；\n"
          "s03 的预运行（包括 R0）用的是 bundle `…c`，它与 d 只在队列/闸门代码上不同；bundle `…e` 只用于队列和 k2 条件目录，§9），"
          "env `nerfstudio_wp2` 只读使用（写入检查见 §9），"))
E.append(("A1/A9-7", "of the updated budget ≤ 23.7 h (frozen plan ≤ 32.7 h).",
          "of the updated budget ≤ 23.7 h (frozen plan ≤ 32.7 h). Sources: the step reports (`orchestration/s03_report.md` to\n"
          "`s06_report.md`, queue spans in `formal_log.tsv`; s06 includes the lost first attempt of T211) and, for test, the sum of\n"
          "`wall_s` over the `test_record.json` files (`orchestration/s06t_report.md`). The updated budget is the s03 estimate\n"
          "(`orchestration/s03_report.md`), not a measurement."))
Z.append(("A1/A9-7", "≤ 23.7 h（冻结计划 ≤ 32.7 h）。",
          "≤ 23.7 h（冻结计划 ≤ 32.7 h）。来源：各步报告（`orchestration/s03_report.md` 到 `s06_report.md`，`formal_log.tsv` 中的队列\n"
          "时间段；s06 包括 T211 丢失的第一次尝试），test 为所有 `test_record.json` 中 `wall_s` 之和（`orchestration/s06t_report.md`）。"
          "更新后的预算是 s03 的估计（`orchestration/s03_report.md`），不是测量值。"))

# ---------------------------------------------------------------- §2 (A4 ordered split; A9-1 sources)
E.append(("A4", "This part comes from\n  the learned exposure gains and is not counted as pose gain.",
          "This part comes from\n  the learned exposure gains and is not counted as pose gain. The split is ordered: P11 − P01 is measured with\n"
          "  interpolated exposure and so also holds the positive interaction below; P10 − P00 is the registration part with\n"
          "  neutral exposure."))
Z.append(("A4", "这部分来自学到的曝光增益，不计为\n  位姿增益。",
          "这部分来自学到的曝光增益，不计为\n  位姿增益。这个拆分有先后顺序：P11 − P01 是在插值曝光下量的，所以也包含下面为正的交互项；P10 − P00 是中性曝光下的\n"
          "  配准部分。"))
E.append(("A9-1", "All controls pass (largest 2.2e-05 dB); the recompute of the round-1 scores is within 4.9e-04 dB. `e1_checks.json`:\npass.",
          "All controls pass (largest 2.2e-05 dB); the recompute of the round-1 scores is within 4.9e-04 dB. `e1_checks.json`:\npass. "
          "Sources: E1-4 from each model's `eval_v2/val_record.json` `checks.recompute` (= `e1_checks.json`; models without a\n"
          "stored `localw`, the WP2 `fixed` ones, are compared with `aligned`, E1-4); E1-5 from `e1_checks.json`; E1-7 from\n"
          "`checks.train_camera_check` of the same records (training frames, not val images)."))
Z.append(("A9-1", "第一轮分数的重算误差在 4.9e-04 dB 以内。`e1_checks.json`：通过。",
          "第一轮分数的重算误差在 4.9e-04 dB 以内。`e1_checks.json`：通过。来源：E1-4 来自每个模型的 `eval_v2/val_record.json` 的\n"
          "`checks.recompute`（= `e1_checks.json`；没有保存 `localw` 的模型，即 WP2 的 `fixed`，与 `aligned` 比较，E1-4）；E1-5 来自\n"
          "`e1_checks.json`；E1-7 来自同一记录的 `checks.train_camera_check`（训练帧，不是验证图像）。"))

# ---------------------------------------------------------------- §3 (A5, A11-1/2, A9-2)
E.append(("A5/A11-1", "which learns the same kind of map with the input cameras. The difference is therefore not map learning; it is the\n"
                      "  camera movement (reading rule, plan §3.2).",
          "which learns its map with the input cameras. By the reading rule of plan §3.2 this points to the camera movement\n"
          "  rather than map learning; the maps are trained jointly with their cameras (and DOFtrans also learns exposure), so the\n"
          "  difference cannot be split cleanly into a camera part and a map part (one seed)."))
Z.append(("A5/A11-2", "`fixed` 用输入相机学同样的地图，只有 12.374 dB。所以这个差别不是地图学习，而是相机\n  移动带来的（计划 §3.2 的解读规则）。",
          "`fixed` 用输入相机学它的地图，只有 12.374 dB。按计划 §3.2 的解读规则，这指向相机\n"
          "  移动而不是地图学习；但地图与相机是一起训练的（DOFtrans 还学曝光），所以这个差别不能干净地拆成相机部分和地图部分（一个种子）。"))
E.append(("A11-1", "- **Rotation alone is as good as H.**", "- **Rotation alone comes close to H in this run.**"))
Z.append(("A11-2", "- **只学旋转与 H 一样好。**", "- **在这次运行中只学旋转接近 H。**"))
E.append(("A5", "- **S keeps the centres but loses translation recovery.**",
          "- **S keeps the centres much closer but loses translation recovery.**"))
Z.append(("A11-2", "- **S 保住了中心，但失去了平移恢复。**", "- **S 让中心偏离得少得多，但失去了平移恢复。**"))
E.append(("A11-1", "D\n  is close to H on four conditions and worse on Rotation L5",
          "D\n  is close to H on four conditions and worse on Rotation L5 in this run"))
Z.append(("A11-2", "D 在\n  四个条件上接近 H，在 Rotation L5 上更差", "D 在\n  四个条件上接近 H，在这次运行中 Rotation L5 上更差"))
E.append(("A11-1", "Answer to Q2: yes. With a rotation-only input error, H's joint update",
          "Answer to Q2: yes for the one tested case (fr1 k0 Rotation L5, one seed). With this rotation-only input error, H's joint update"))
Z.append(("A11-2", "Q2 的回答：是。输入只有旋转误差时，", "Q2 的回答：在唯一测试的情形（fr1 k0 Rotation L5，一个种子）中是。输入只有这个旋转误差时，"))

# ---------------------------------------------------------------- §4 (A11, A12-3, A6)
E.append(("A11-1", "For L the term is harmful\n  (P11 −0.434 dB, ATE +0.037 cm)",
          "For L the term lowers P11 in this run\n  (P11 −0.434 dB, ATE +0.037 cm)"))
Z.append(("A11-2", "对 L，极线项有害（P11 −0.434 dB，ATE +0.037 cm）", "对 L，这次运行中极线项降低了 P11（P11 −0.434 dB，ATE +0.037 cm）"))
E.append(("A12-3", "|ΔATE| ≤ 0.055 cm and |ΔP11| ≤ 0.036 dB for every strategy.",
          "|ΔATE| < 0.06 cm and |ΔP11| ≤ 0.036 dB for every strategy."))
Z.append(("A12-3", "|ΔATE| ≤ 0.055 cm、|ΔP11| ≤ 0.036 dB。", "|ΔATE| < 0.06 cm、|ΔP11| ≤ 0.036 dB。"))
E.append(("A6", "The term therefore cannot see the scale of the trajectory, and it does not recover true\nscale.",
          "For every pair that takes part (baseline above the 1 mm skip of the pair loss) the term therefore cannot see the\n"
          "scale of the trajectory, and it does not recover true scale."))
Z.append(("A6", "因此极线项看不到轨迹的\n尺度，不能恢复真实尺度。",
          "因此对每个参与计算的图像对（基线大于对损失中 1 mm 的跳过界限），极线项看不到轨迹的\n尺度，不能恢复真实尺度。"))
E.append(("A11-1", "Answer to Q3: in screening the term gives a large joint gain (ATE change of more than 0.2 cm, with lower rotation error and\n"
                    "higher P11) only on Rotation L5 and only for H and D. S also improves all three there, but its ATE changes by only\n"
                    "−0.029 cm; elsewhere the term changes ATE by at most 0.055 cm. §5 shows that this does\nnot hold across scenes.",
          "Answer to Q3: in screening (one seed) the term gives a large joint change (ATE change of more than 0.2 cm, with lower\n"
          "rotation error and higher P11) only on Rotation L5 and only for H and D. S moves all three in the same direction there,\n"
          "but its ATE changes by only −0.029 cm; elsewhere the term changes ATE by less than 0.06 cm. §5 shows that HE's\n"
          "Rotation L5 gain is not reproduced in all four (scene, seed) pairs of the confirmation."))
Z.append(("A11-2", "Q3 的回答：在筛选中，只有在 Rotation L5 上、只有对 H 和 D，极线项带来大的联合改善（ATE 变化超过 0.2 cm，同时旋转\n"
                    "误差更低、P11 更高）。S 在那里三项也都改善，但 ATE 只变化 −0.029 cm；在其他地方极线项对 ATE 的影响最多 0.055 cm。§5 表明这一点在跨场景时不成立。",
          "Q3 的回答：在筛选中（一个种子），只有在 Rotation L5 上、只有对 H 和 D，极线项带来大的联合变化（ATE 变化超过 0.2 cm，同时旋转\n"
          "误差更低、P11 更高）。S 在那里三项都朝同一方向变化，但 ATE 只变化 −0.029 cm；在其他地方极线项对 ATE 的影响小于 0.06 cm。"
          "§5 表明 HE 在 Rotation L5 上的增益没有在确认的全部四个（场景, 种子）对上重现。"))

# ---------------------------------------------------------------- §5 (A11, A7 provenance)
E.append(("A11-1", "The screening gain of HE on Rotation L5 (−0.621 cm) is not reproduced across scenes and seeds.",
          "The screening gain of HE on Rotation L5 (−0.621 cm) is not reproduced in all four (scene, seed) pairs: it fails in\n"
          "fr1 k2 and fr3 k1."))
Z.append(("A11-2", "HE 在筛选中 Rotation L5 上的增益（−0.621 cm）没有在其他场景和种子上重现。",
          "HE 在筛选中 Rotation L5 上的增益（−0.621 cm）没有在全部四个（场景, 种子）对上重现：在 fr1 k2 和 fr3 k1 上未通过。"))
E.append(("A7", "HE ends at ATE 4.28 to 5.52 cm although the input centres are exact (H 4.27 to 5.84 cm) and reduces rot mean from\n"
                "6.92° / 6.64° (fr1) and 4.11° / 4.22° (fr3) to between 1.35° and 2.72°.",
          "HE ends at ATE 4.28 to 5.52 cm although the input centres are exact (H 4.27 to 5.84 cm) and reduces rot mean from\n"
          "6.92° / 6.64° (fr1) and 4.11° / 4.22° (fr3) to between 1.35° and 2.72°.\n\n"
          "Sources of the two rule-4 tables: ATE and coverage from `<run>/eval_v2/val_summary.json`; common-support MAE from\n"
          "`checks/s06_common_depth.json` (equal to `verdict.json` `claims_rule4`); input and final rot mean, ATE and centre\n"
          "movement from the camera exports in `<run>/eval_v2/val_record.json` (`trajectory_exports`). The training times of the\n"
          "cost rule are read by the bundle from `run_meta.json` (`cost.train_wall_s`), equal to `cost.json` `train_wall_s` in all\n"
          "116 trainings."))
Z.append(("A7", "输入中心是准确的，HE 最终的 ATE 却为 4.28 到 5.52 cm（H 为 4.27 到 5.84 cm）；平均旋转误差从 6.92° / 6.64°（fr1）和\n"
                "4.11° / 4.22°（fr3）降到 1.35° 到 2.72° 之间。",
          "输入中心是准确的，HE 最终的 ATE 却为 4.28 到 5.52 cm（H 为 4.27 到 5.84 cm）；平均旋转误差从 6.92° / 6.64°（fr1）和\n"
          "4.11° / 4.22°（fr3）降到 1.35° 到 2.72° 之间。\n\n"
          "规则 4 两张表的来源：ATE 和覆盖率来自 `<run>/eval_v2/val_summary.json`；共同区域 MAE 来自 `checks/s06_common_depth.json`\n"
          "（与 `verdict.json` 的 `claims_rule4` 相同）；输入和最终的平均旋转误差、ATE 和相机中心移动来自 `<run>/eval_v2/val_record.json`\n"
          "中的相机导出（`trajectory_exports`）。代价规则的训练时间由 bundle 从 `run_meta.json`（`cost.train_wall_s`）读取，在全部\n"
          "116 次训练中都等于 `cost.json` 的 `train_wall_s`。"))
E.append(("A11-1", "where the image improves but depth gets worse: e.g. fr3 k1 Rotation L5, HE − H ΔP11\n+0.114 dB with",
          "where the image score rises but depth gets worse: e.g. fr3 k1 Rotation L5, HE − H ΔP11\n+0.114 dB (one pair) with"))
Z.append(("A11-2", "画面改善而深度变差的权衡：例如 fr3 k1 Rotation L5，HE − H 的 ΔP11 为 +0.114 dB，",
          "画质分数升高而深度变差的权衡：例如 fr3 k1 Rotation L5，HE − H 的 ΔP11 为 +0.114 dB（一个对），"))

# ---------------------------------------------------------------- §7 (A3)
E.append(("A3", "with one seed in screening this is close to the run-to-run spread.",
          "with one seed in screening this is close to the one observed same-cell H–H difference."))
Z.append(("A3", "筛选只有一个种子，这接近运行间的波动。", "筛选只有一个种子，这接近唯一一次观察到的同单元 H–H 差。"))

# ---------------------------------------------------------------- §9 (A10, A2, A14, A9-7)
E.append(("A10", "every run is independent (own folder, seed and config), so no result depends on the order.",
          "every run is independent (own folder, seed and config), so no result is expected to depend on the order; with GPU\n"
          "non-determinism (§7) another order could still move single numbers by run-to-run amounts."))
Z.append(("A10", "每个运行相互独立（各自的目录、种子和配置），所以没有结果依赖顺序。",
          "每个运行相互独立（各自的目录、种子和配置），所以预计没有结果依赖顺序；由于 GPU 非确定性（§7），换一种顺序仍可能让单个数字有运行间量级的变化。"))
E.append(("A10/A2", "its test and `CODE_VERSION.txt`; its `env.sh` still points to bundle d, so all training and scoring code is d.",
          "its test and `CODE_VERSION.txt` (hence also `MANIFEST.sha256`); its `env.sh` still points to bundle d, so the s04–s06\n"
          "trainings and all scorings ran the bundle d code. The s03 pre-runs (smokes, λ calibration T016, R0 T018) ran on bundle c\n"
          "(T018's `run_meta.json` names it), which differs from d only in queue/gate code (`CODE_CHANGES.md` §7). The per-step\n"
          "manifest checks verify d in s04–s05 and e (= d plus these files) in s06 and the test step. Score records name the\n"
          "scorer module, not the bundle."))
Z.append(("A10/A2", "它的测试和 `CODE_VERSION.txt`；它的 `env.sh` 仍指向 bundle d，所以训练和评分代码全部是 d。",
          "它的测试和 `CODE_VERSION.txt`（因此 `MANIFEST.sha256` 也不同）；它的 `env.sh` 仍指向 bundle d，所以 s04–s06 的训练和全部评分运行的是\n"
          "bundle d 的代码。s03 的预运行（smoke、λ 标定 T016、R0 T018）用的是 bundle c（T018 的 `run_meta.json` 记录了它），它与 d 只在\n"
          "队列/闸门代码上不同（`CODE_CHANGES.md` §7）。各步的清单检查在 s04–s05 验证的是 d，在 s06 和 test 步骤验证的是 e（= d 加上这些文件）。\n"
          "评分记录写的是评分模块，不是 bundle。"))
E.append(("A9-7", "T211 was rerun once at 20:01:28 and ended ok. Evidence: `orchestration/s06_report.md`, `formal_log.tsv`.",
          "T211 was rerun once at 20:01:28 and ended ok. Evidence: `orchestration/s06_report.md`, `formal_log.tsv`, the last write\n"
          "of the interrupted attempt (`outputs/prep/s06_set_aside/fr3_exposure_1p19ev_k1_HE.poweroff_20261215_200116/train.log`,\n"
          "mtime 19:57:32 CET) and `logs/env/s06_reboot_check.txt`."))
Z.append(("A9-7", "T211 于 20:01:28 重跑一次，结果 ok。证据：`orchestration/s06_report.md`，`formal_log.tsv`。",
          "T211 于 20:01:28 重跑一次，结果 ok。证据：`orchestration/s06_report.md`，`formal_log.tsv`，被中断那次的最后一次写入\n"
          "（`outputs/prep/s06_set_aside/fr3_exposure_1p19ev_k1_HE.poweroff_20261215_200116/train.log`，mtime 19:57:32 CET）和\n"
          "`logs/env/s06_reboot_check.txt`。"))
E.append(("A10", "the sha256 of the condition manifest is recorded instead. Evidence: `orchestration/s04_report.md`, `<run>/run_meta.json`.",
          "the sha256 of the condition manifest is recorded instead. This loses the WP2-style single join key to the condition\n"
          "folder; the manifest and file hashes still pin the training inputs. Evidence: `orchestration/s04_report.md`,\n"
          "`<run>/run_meta.json`."))
Z.append(("A10", "记录的是条件清单文件的 sha256。证据：`orchestration/s04_report.md`，`<run>/run_meta.json`。",
          "记录的是条件清单文件的 sha256。这样少了 WP2 那种通向条件目录的单一键；清单和文件哈希仍然固定了训练输入。证据：\n"
          "`orchestration/s04_report.md`，`<run>/run_meta.json`。"))
E.append(("A10", "while the s03 report gave 9.25 s. Evidence: `orchestration/s04_report.md`.",
          "while the s03 report gave 9.25 s. Evidence: `match_cache/index.json`, `match_cache/<fr1 key>/meta.json`, `candidate.json`,\n"
          "`orchestration/s03_report.md`."))
Z.append(("A10", "s03 报告写的是 9.25 s。证据：`orchestration/s04_report.md`。",
          "s03 报告写的是 9.25 s。证据：`match_cache/index.json`，`match_cache/<fr1 key>/meta.json`，`candidate.json`，\n"
          "`orchestration/s03_report.md`。"))
E.append(("A10", "(and `e1_checks.json`, the K2/K3 acceptance, `plan.tsv`)",
          "(and `e1_checks.json`, the K2/K3 input-hash list `checks/k23_inputs.json`, `plan.tsv`, the expected model list and the\n"
          "pre-test snapshot)"))
Z.append(("A10", "（以及 `e1_checks.json`、K2/K3 接受文件、`plan.tsv`）",
          "（以及 `e1_checks.json`、K2/K3 输入哈希列表 `checks/k23_inputs.json`、`plan.tsv`、预期模型列表和 test 前的快照）"))
_D1 = ("- [S03-ATTEMPTS] s03 needed three attempts and four bundles before the final table: bundle `…20261214` failed at the\n"
       "  first start (`formal_v2/queue.py` shadowed the stdlib), bundle `…b` failed in the λ calibration (attempt b, kept in\n"
       "  `outputs/_s03_attempt_b/`), the s03 table was then rerun on bundle `…c` (attempt c, with K2/K3 smokes T003–T005 rerun\n"
       "  after K3 failed), and bundle `…d` only changed the gate for V1. Evidence: `orchestration/s03_report.md`,\n"
       "  `CODE_CHANGES.md` §5–§7.\n"
       "- [S06T-POST] The first post-check of the test step failed because the two files rewritten by the queue's gate re-run\n"
       "  (`checks/K23_acceptance.json`, `time` field only, and `logs/checks.log`, appended) were not yet in its list; with\n"
       "  those two allowed (written before `pre_test_hashes.json`) it passes. Evidence: `checks/s06t_post_run1.json`,\n"
       "  `checks/s06t_post.json`, `orchestration/s06t_report.md`.\n"
       "- [WRITECHECK] Per-step write checks exist for s00, s03, s05 (from the s02 marker, so it covers s04), s06, the test step,\n"
       "  s07 and s08; s01 and s02 wrote nothing on tool outside `wp4v2`. A whole-period check in s09 (`logs/env/s09_fullcheck.txt`)\n"
       "  finds no file newer than s00's start in `wp4`, `wp2v2`, `/data/vamr-va`, the env or nerfstudio. It is based on\n"
       "  modification times.\n")
_Z1 = ("- [S03-ATTEMPTS] s03 在得到最终表之前用了三次尝试和四个 bundle：bundle `…20261214` 在第一次启动时失败（`formal_v2/queue.py`\n"
       "  遮蔽了标准库），bundle `…b` 在 λ 标定中失败（尝试 b，保存在 `outputs/_s03_attempt_b/`），之后整张 s03 表在 bundle `…c` 上重跑\n"
       "  （尝试 c，K3 未通过后又重跑了 K2/K3 smoke T003–T005），bundle `…d` 只为 V1 改了闸门。证据：`orchestration/s03_report.md`，\n"
       "  `CODE_CHANGES.md` §5–§7。\n"
       "- [S06T-POST] test 步骤的第一次事后检查未通过，因为队列的闸门重跑改写的两个文件（`checks/K23_acceptance.json`，只有 `time`\n"
       "  字段；`logs/checks.log`，追加）还不在它的列表里；允许这两个文件（都写于 `pre_test_hashes.json` 之前）之后检查通过。证据：\n"
       "  `checks/s06t_post_run1.json`，`checks/s06t_post.json`，`orchestration/s06t_report.md`。\n"
       "- [WRITECHECK] 逐步的写入检查有 s00、s03、s05（从 s02 的标记起，所以包括 s04）、s06、test 步骤、s07 和 s08；s01 和 s02 没有在\n"
       "  tool 上 `wp4v2` 以外写入。s09 的全时段检查（`logs/env/s09_fullcheck.txt`）在 `wp4`、`wp2v2`、`/data/vamr-va`、env 和 nerfstudio\n"
       "  中没有找到比 s00 开始时间更新的文件。它基于修改时间。\n")
E.append(("A10/A14", "- [D1–D28] The plan's interpretations", _D1 + "- [D1–D28] The plan's interpretations"))
Z.append(("A10/A14", "- [D1–D28] 计划 §8 的解读", _Z1 + "- [D1–D28] 计划 §8 的解读"))

# ---------------------------------------------------------------- §10 (A11, A10)
E.append(("A11-1/A10", "- [LIM-SCENE] Screening used one scene (fr1); the selected method did not carry over to fr3 and the second seed (§5).",
          "- [LIM-SCENE] Screening used one scene (fr1); the selected method met the confirmation rules in fr1 k1 and fr3 k2 but\n"
          "  failed in fr1 k2 and fr3 k1, so it is not confirmed (§5)."))
Z.append(("A11-2", "- [LIM-SCENE] 筛选是单场景（fr1）；选出的方法没有延续到 fr3 和第二个种子（§5）。",
          "- [LIM-SCENE] 筛选是单场景（fr1）；选出的方法在 fr1 k1 和 fr3 k2 上满足确认规则，在 fr1 k2 和 fr3 k1 上未通过，所以未通过确认（§5）。"))

# ---------------------------------------------------------------- §11 (A9-3)
E.append(("A9-3", "  `e1_checks.json`, `lambda.json`, `match_cache/`, `checks/`, `test/`, `plan.tsv`, `formal_log.tsv`.",
          "  `e1_checks.json`, `lambda.json`, `match_cache/`, `checks/`, `test/`, `plan.tsv`, `formal_log.tsv`. In `plan.tsv` the\n"
          "  candidate's confirmation rows are written `…_CAND`; they resolve to the `…_HE` run folders (`candidate.json`)."))
Z.append(("A9-3", "  `e1_checks.json`、`lambda.json`、`match_cache/`、`checks/`、`test/`、`plan.tsv`、`formal_log.tsv`。",
          "  `e1_checks.json`、`lambda.json`、`match_cache/`、`checks/`、`test/`、`plan.tsv`、`formal_log.tsv`。`plan.tsv` 中候选的确认行写作\n"
          "  `…_CAND`；它们对应 `…_HE` 运行目录（`candidate.json`）。"))


def apply(path, edits):
    t = path.read_text()
    bad = []
    for what, old, new in edits:
        n = t.count(old)
        if n != 1:
            bad.append("%s: %s: old text occurs %d times: %r" % (path.name, what, n, old[:90]))
            continue
        t = t.replace(old, new, 1)
    return t, bad


if __name__ == "__main__":
    out = {p: apply(p, e) for p, e in ((EN, E), (ZH, Z))}
    bad = [b for _, bb in out.values() for b in bb]
    if bad:
        sys.exit("\n".join(bad) + "\nnothing written")
    if "--dry" in sys.argv:
        sys.exit(print("dry run ok: EN %d, ZH %d edits" % (len(E), len(Z))))
    for p, (t, _) in out.items():
        p.write_text(t)
    print("written: EN %d, ZH %d edits" % (len(E), len(Z)))
