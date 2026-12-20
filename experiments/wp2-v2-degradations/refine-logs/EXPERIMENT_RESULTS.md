# WP2 v2 结果：两个 TUM 场景上的 8 种受控退化（validation 与 test）

WP2 v2 流程的 s11 步（2026-12-04）。Nerfstudio 1.1.5 `splatfacto` 默认设置；固定训练位姿组（`fixed`）和配对的
`SO3xR3` 位姿优化组（`so3`，只用于位姿类）。这是固定 3DGS 基线上的分析研究，不是新方法：本文只报告冻结计划
（`refine-logs/EXPERIMENT_PLAN.md`）下的测量结果，不调参，不解释机制。时间一律为 CET。

下文每个数字都来自 run 文件：表格由本地仓库的 `scripts/s11_results_tables.py` 生成，读取的是已审查的 s04 评分代码
在评分主机 va 上写出的报告表（`outputs/<scene>/report_val_frozen/`、`outputs/<scene>/report_test/`）。评分另用
`scripts/s11_results_lib.py` 独立重算；`scripts/results_check.py` 检查本文和英文版的每个数字 →
`refine-logs/RESULTS_CHECK.json`。

## 1. run 集合

| 步骤 | 计划 | 最终成功 | va | tool | 排除的 attempt |
|---|---|---|---|---|---|
| s06 | 30 | 30 | 20 | 10 | 0 |
| s07 | 192 | 192 | 136 | 56 | 2 |
| s08 | 64 | 64 | 12 | 52 | 2 |
| s09 | 96 | 96 | 96 | 0 | 0 |
| s10 | 24 | 24 | 24 | 0 | 0 |
| 合计 | 406 | 406 | 288 | 118 | 4 |

来源：`outputs/queue/runlist_s06..s10.json`、`outputs/manifest.lock.json`、每个 run 最终 attempt 的
`run_meta.json` / `status.json`。

- 计数 run 共 406 个，每个都有成功的最终 attempt，运行后检查全部为 true：396 个研究 run
  （干净参照、粗网格、加密、`so3` 配对、fr1 联合）加上 tool 上的 10 个跨机器干净参照（`__xhost`，
  只用于跨机器检查，从不进入评分）。
- 清单锁共 413 行：406 个 run 加上 s05 的冒烟与计时 run
  （7 个；不进入任何表）。
- 4 个 attempt 被排除、从不使用（文件保留）：`fr1_drift_yaw_2p82degpm_k1_fixed` 的两个
  （DECISIONS O9、O10）和 `fr3_pose_trans_0p0372cm_k2_fixed` 的两个（O16）。这两个 run 都用 attempt 3。
- campaign 报告（s06）记为 405 个 run、tool 117 个：`fr3_clean_k0_fixed__xhost` 有成功的 attempt（tool，a1），
  但之后同一 run 被重复领取，在 campaign 状态里记为 "skip" 并覆盖了原记录。这个 run 只算一次；正确总数为
  406 个 run，va 288 个，tool 118 个。

## 2. 冻结、锁定与打开 test

- calibration（每场景每组 5 个干净参照，只在 va）在第一个粗网格 run 之前锁定：calibration sha256
  `8fcd717c…`。
- `val_frozen.json`（每个单元的 q_low、最终 validation 表）sha256 `a626979b…`；
  `manifest.lock.json` 写于 2026-12-04 16:34:17，sha256 `f9e5da3c…`；`test_opened.json`
  写于 2026-12-04 16:34:27。
- 检查（va 上 `tools_s11/s11_test_checks.py`，`logs/data/s11_test_checks.json`，全部 PASS）：清单锁早于打开 test
  （内部纳秒时间，以及 va 文件系统上的文件时间），打开 test 早于每一个 test 结果文件；test 上用的阈值就是
  validation 的 calibration 值，原样不变，calibration sha256 与 `calibration.lock.json` 中的相同；每个打开的 test
  副本都与评估脚本写进清单的 sha256 一致。锁定之前，两台主机上的 `sealed/` 读取静态扫描都没有发现任何问题；它只检查脚本源代码
  （`s04_80_scan_sealed.py`），所以只说明未检测到锁定前由脚本读取 `sealed/` 的情况，不能排除人工读取。
- test 上从不重算阈值：q_min、w、c_poor、q_low、qd_min 都来自 validation；只有逐视角参照（干净最低 SSIM、干净最高
  MAE、干净最低覆盖率）来自同 5 个干净参照的 test 指标。

## 3. calibration（validation；主分数）

| 场景 | arm | q_min | w | c_poor | m_range | val 干净 SSIM | val 干净 PSNR（dB） | test 干净 SSIM | test 干净 PSNR（dB） |
|---|---|---|---|---|---|---|---|---|---|
| fr1 | fixed | 0.778 | 0.083 | 0.7813 | 0.0016 | 0.7835 | 22.375 | 0.7712 | 21.868 |
| fr1 | so3 | 0.556 | 0.417 | 0.6588 | 0.0056 | 0.6667 | 19.217 | 0.6600 | 18.852 |
| fr3 | fixed | 0.742 | 0.129 | 0.7910 | 0.0048 | 0.7988 | 23.379 | 0.7981 | 23.382 |
| fr3 | so3 | 0.613 | 0.290 | 0.7443 | 0.0050 | 0.7526 | 21.891 | 0.7770 | 22.586 |

来源：`outputs/calibration/calibration.json`（val），test 列来自 `outputs/<scene>/report_test/per_view.csv`
（5 个干净参照）。

两个场景上 `so3` 干净参照的平均 SSIM 和 PSNR 都低于 `fixed` 干净参照（对齐分数）。下文 `so3` 的差值都相对
`so3` 干净参照，`fixed` 的差值都相对 `fixed` 干净参照。

## 4. 每个场景的 onset、collapse、PSNR 容忍度与深度

读表方法。(a) 是 SSIM 视角保留判据，也是唯一决定调度的判据：一次重复的保留率 q 低于 q_min 即为下降；一个档位按
票数规则（领先 2 票）判为可复现的下降 / 稳定 / 混合。"(a) onset" 是区间（最后一个可复现稳定档，第一个可复现
下降档]；"≤ x" 表示第一个下降档 x 之下没有可复现稳定档。"(a) collapse" 是两个相邻的可复现 poor 档中的第一个。
(b) 是平均 PSNR 比干净参照低 1 dB 的档位（在两个已测档之间按对数线性插值；ℓ_tol = 自身及所有更小档的 ΔPSNR
都不超过 1 dB 的最大档）。(c) 是深度判据（MAE 不高于、覆盖率不低于干净参照）。档位是请求档位，单位见表（每次
重复的实测强度在 `levels.csv`）。"加密停止原因" 是冻结的加密情形（A1 有区间 + 中点，A3 区间内有不可复现档，
B0/B1 最小档就下降；计划 §7.2）。位姿类同时列出对齐（主）分数和不对齐分数。

### 4.1 fr1/desk，validation

| arm | κ | 分数 | 单位 | 档位（n） | (a) onset | onset 两端的实测强度 | (a) collapse | (b) PSNR −1 dB | (c) 深度 onset | 加密停止原因 |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 对齐 | ° | 0.0263–30 (6) | ≤ 0.107 · 混合 0.0263 | — / 0.104–0.109 | 1.8 | 0.488（ℓ_tol 0.439） | (0.107, 0.439] | B1 |
| fixed | pose_rot | 不对齐 | ° | 0.0263–30 (6) | ≤ 0.107 · 混合 0.0263 | — / 0.104–0.109 | 1.8 | 0.488（ℓ_tol 0.439） | (0.107, 0.439] | — |
| fixed | pose_trans | 对齐 | cm | 0.0221–32 (6) | ≤ 0.0947 · 混合 0.0221 | — / 0.0959–0.0995 | 1.74 | 0.638（ℓ_tol 0.406） | (0.406, 1.74] | B1 |
| fixed | pose_trans | 不对齐 | cm | 0.0221–32 (6) | ≤ 0.0947 · 混合 0.0221 | — / 0.0959–0.0995 | 1.74 | 0.64（ℓ_tol 0.406） | (0.406, 1.74] | — |
| fixed | drift_scale | 对齐 | % | 0.0186–32 (7) | (0.0186, 0.0392] | 0.0186 / 0.0392 | 1.62 | 0.405（ℓ_tol 0.366） | (1.62, 7.21] | A1 |
| fixed | drift_scale | 不对齐 | % | 0.0186–32 (7) | (0.0186, 0.0392] | 0.0186 / 0.0392 | 1.62 | 0.215（ℓ_tol 0.0825） | (1.62, 7.21] | — |
| fixed | drift_yaw | 对齐 | °/m | 0.00233–2.82 (7) | (0.00233, 0.00473] | 0.00233 / 0.00473 | 0.165 | 0.0509（ℓ_tol 0.0398） | (0.0398, 0.683] | A1 |
| fixed | drift_yaw | 不对齐 | °/m | 0.00233–2.82 (7) | ≤ 0.00962 · 混合 0.00233, 0.00473 | — / 0.00962 | 0.683 | 0.0423（ℓ_tol 0.0398） | (0.0398, 0.683] | — |
| fixed | blur | 对齐 | s | 0.00117–0.032 (7) | (0.0165, 0.023] | 0.0165 / 0.023 | 未观察到 | 未超过（ℓ_tol 0.032） | 到 0.032 未观察到 | A1 |
| fixed | exposure | 对齐 | EV | 0.0132–4 (6) | (0.129, 0.406] | 0.112–0.133 / 0.353–0.42 | 4 poor（仅最强档） | 0.464（ℓ_tol 0.406） | (0.129, 1.27] | A3 |
| fixed | noise | 对齐 | DN | 0.5–127 (6) | (1.51, 4.59] | 1.53 / 4.5 | 13.9 | 17.9（ℓ_tol 13.9） | (4.59, 42.1] | A3 |
| fixed | stride | 对齐 | — | 2–64 (6) | ≤ 2 | — / 2 | 4 | 2.87（ℓ_tol 2） | ≤ 4 | B0 |
| so3 | pose_rot | 对齐 | ° | 0.0263–30 (6) | (1.8, 7.34] | 1.83–1.84 / 7.45–7.51 | 7.34 | 2.42（ℓ_tol 1.8） | (0.439, 1.8] | — |
| so3 | pose_rot | 不对齐 | ° | 0.0263–30 (6) | (0.0263, 1.8] · 混合 0.107, 0.439 | 0.0267–0.0269 / 1.83–1.84 | 7.34 | 2.26（ℓ_tol 1.8） | (0.439, 1.8] | — |
| so3 | pose_trans | 对齐 | cm | 0.0221–32 (6) | (0.406, 7.46] · 混合 1.74 | 0.411–0.427 / 7.56–7.84 | 32 poor（仅最强档） | 7.52（ℓ_tol 1.74） | (1.74, 7.46] | — |
| so3 | pose_trans | 不对齐 | cm | 0.0221–32 (6) | (0.0947, 1.74] · 混合 0.406 | 0.0959–0.0995 / 1.76–1.83 | 32 poor（仅最强档） | 3.84（ℓ_tol 1.74） | (0.406, 7.46] | — |
| so3 | drift_scale | 对齐 | % | 0.0186–32 (6) | (0.0825, 0.366] | 0.0825 / 0.366 | 1.62 | 0.552（ℓ_tol 0.366） | (0.366, 7.21] | — |
| so3 | drift_scale | 不对齐 | % | 0.0186–32 (6) | ≤ 0.0825 · 混合 0.0186 | — / 0.0825 | 1.62 | 0.489（ℓ_tol 0.366） | (0.366, 1.62] | — |
| so3 | drift_yaw | 对齐 | °/m | 0.00233–2.82 (6) | (0.00962, 0.0398] | 0.00962 / 0.0398 | 0.0398 | 0.0837（ℓ_tol 0.0398） | (0.0398, 0.165] | — |
| so3 | drift_yaw | 不对齐 | °/m | 0.00233–2.82 (6) | ≤ 0.00962 · 混合 0.00233 | — / 0.00962 | 0.165 | 0.066（ℓ_tol 0.0398） | (0.00962, 0.165] | — |

来源：`outputs/fr1/report_val_frozen/onset_collapse.csv`（每档票数见 `onset_collapse.md`、`levels.csv`）。

### 4.2 fr1/desk，test（validation 阈值原样不变）

| arm | κ | 分数 | 单位 | 档位（n） | (a) onset | onset 两端的实测强度 | (a) collapse | (b) PSNR −1 dB | (c) 深度 onset | 加密停止原因 |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 对齐 | ° | 0.0263–30 (6) | (0.0263, 0.107] | 0.0256–0.0269 / 0.104–0.109 | 1.8 | 0.499（ℓ_tol 0.439） | (0.107, 0.439] | B1 |
| fixed | pose_rot | 不对齐 | ° | 0.0263–30 (6) | (0.0263, 0.107] | 0.0256–0.0269 / 0.104–0.109 | 1.8 | 0.499（ℓ_tol 0.439） | (0.107, 0.439] | — |
| fixed | pose_trans | 对齐 | cm | 0.0221–32 (6) | (0.0221, 0.406] · 混合 0.0947 | 0.0222–0.0232 / 0.411–0.427 | 1.74 | 0.649（ℓ_tol 0.406） | (0.406, 1.74] | B1 |
| fixed | pose_trans | 不对齐 | cm | 0.0221–32 (6) | (0.0221, 0.406] · 混合 0.0947 | 0.0222–0.0232 / 0.411–0.427 | 1.74 | 0.652（ℓ_tol 0.406） | (0.406, 1.74] | — |
| fixed | drift_scale | 对齐 | % | 0.0186–32 (7) | ≤ 0.0392 · 混合 0.0186 | — / 0.0392 | 7.21 | 0.431（ℓ_tol 0.366） | (1.62, 7.21] | A1 |
| fixed | drift_scale | 不对齐 | % | 0.0186–32 (7) | (0.0186, 0.0392] | 0.0186 / 0.0392 | 1.62 | 0.223（ℓ_tol 0.0825） | (1.62, 7.21] | — |
| fixed | drift_yaw | 对齐 | °/m | 0.00233–2.82 (7) | ≤ 0.00962 · 混合 0.00233, 0.00473 | — / 0.00962 | 0.683 | 0.0571（ℓ_tol 0.0398） | (0.0398, 0.683] | A1 |
| fixed | drift_yaw | 不对齐 | °/m | 0.00233–2.82 (7) | ≤ 0.0398 · 混合 0.00233, 0.00473, 0.00962 | — / 0.0398 | 0.683 | 0.0431（ℓ_tol 0.0398） | (0.0398, 0.683] | — |
| fixed | blur | 对齐 | s | 0.00117–0.032 (7) | (0.0165, 0.023] | 0.0165 / 0.023 | 未观察到 | 未超过（ℓ_tol 0.032） | 到 0.032 未观察到 | A1 |
| fixed | exposure | 对齐 | EV | 0.0132–4 (6) | (0.129, 0.406] | 0.112–0.133 / 0.353–0.42 | 4 poor（仅最强档） | 0.558（ℓ_tol 0.406） | (0.129, 1.27] | A3 |
| fixed | noise | 对齐 | DN | 0.5–127 (6) | (1.51, 4.59] | 1.53 / 4.5 | 13.9 | 20（ℓ_tol 13.9） | (4.59, 42.1] | A3 |
| fixed | stride | 对齐 | — | 2–64 (6) | ≤ 2 | — / 2 | 8 | 3.17（ℓ_tol 2） | ≤ 4 | B0 |
| so3 | pose_rot | 对齐 | ° | 0.0263–30 (6) | (0.439, 7.34] · 混合 1.8 | 0.445–0.449 / 7.45–7.51 | 7.34 | 2.46（ℓ_tol 1.8） | (0.107, 1.8] | — |
| so3 | pose_rot | 不对齐 | ° | 0.0263–30 (6) | (0.0263, 1.8] · 混合 0.107, 0.439 | 0.0267–0.0269 / 1.83–1.84 | 7.34 | 2.27（ℓ_tol 1.8） | (0.439, 1.8] | — |
| so3 | pose_trans | 对齐 | cm | 0.0221–32 (6) | (0.0947, 32] · 混合 0.406, 1.74, 7.46 | 0.0959–0.0995 / 32.4–33.6 | 32 poor（仅最强档） | 7.08（ℓ_tol 1.74） | (1.74, 7.46] | — |
| so3 | pose_trans | 不对齐 | cm | 0.0221–32 (6) | (0.0947, 1.74] · 混合 0.406 | 0.0959–0.0995 / 1.76–1.83 | 32 poor（仅最强档） | 4.63（ℓ_tol 1.74） | (0.406, 1.74] | — |
| so3 | drift_scale | 对齐 | % | 0.0186–32 (6) | (0.0825, 0.366] | 0.0825 / 0.366 | 0.366 | 0.512（ℓ_tol 0.366） | (1.62, 7.21] | — |
| so3 | drift_scale | 不对齐 | % | 0.0186–32 (6) | ≤ 0.0825 · 混合 0.0186 | — / 0.0825 | 1.62 | 0.491（ℓ_tol 0.366） | (0.366, 1.62] | — |
| so3 | drift_yaw | 对齐 | °/m | 0.00233–2.82 (6) | (0.00962, 0.0398] | 0.00962 / 0.0398 | 0.0398 | 0.107（ℓ_tol 0.0398） | (0.00233, 0.165] | — |
| so3 | drift_yaw | 不对齐 | °/m | 0.00233–2.82 (6) | ≤ 0.00962 · 混合 0.00233 | — / 0.00962 | 0.165 | 0.0686（ℓ_tol 0.0398） | (0.00962, 0.165] | — |

来源：`outputs/fr1/report_test/onset_collapse.csv`。

### 4.3 fr3/long_office_household，validation

| arm | κ | 分数 | 单位 | 档位（n） | (a) onset | onset 两端的实测强度 | (a) collapse | (b) PSNR −1 dB | (c) 深度 onset | 加密停止原因 |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 对齐 | ° | 0.0132–19 (7) | (0.0132, 0.0563] · 混合 0.0273 | 0.0134–0.0139 / 0.057–0.0592 | 1.04 | 0.291（ℓ_tol 0.241） | (0.241, 1.04] | A1 |
| fixed | pose_rot | 不对齐 | ° | 0.0132–19 (7) | (0.0132, 0.0563] · 混合 0.0273 | 0.0134–0.0139 / 0.057–0.0592 | 1.04 | 0.291（ℓ_tol 0.241） | (0.241, 1.04] | — |
| fixed | pose_trans | 对齐 | cm | 0.0372–53.8 (7) | (0.0769, 0.683] · 混合 0.159 | 0.0756–0.0773 / 0.672–0.673 | 2.93 | 0.746（ℓ_tol 0.683） | (0.683, 2.93] | A1 |
| fixed | pose_trans | 不对齐 | cm | 0.0372–53.8 (7) | (0.0769, 0.683] · 混合 0.159 | 0.0756–0.0773 / 0.672–0.673 | 2.93 | 0.75（ℓ_tol 0.683） | (0.683, 2.93] | — |
| fixed | drift_scale | 对齐 | % | 0.0132–22.6 (6) | (0.0132, 0.0583] | 0.0132 / 0.0583 | 1.15 | 0.297（ℓ_tol 0.259） | (1.15, 5.1] | A3 |
| fixed | drift_scale | 不对齐 | % | 0.0132–22.6 (6) | ≤ 0.259 · 混合 0.0132, 0.0583 | — / 0.259 | 1.15 | 0.135（ℓ_tol 0.0583） | (0.259, 5.1] | — |
| fixed | drift_yaw | 对齐 | °/m | 0.00139–1.68 (7) | (0.00572, 0.0237] · 混合 0.0116 | 0.00572 / 0.0237 | 0.0981 | 0.0413（ℓ_tol 0.0237） | (0.0981, 0.406] | A1 |
| fixed | drift_yaw | 不对齐 | °/m | 0.00139–1.68 (7) | (0.00139, 0.00572] | 0.00139 / 0.00572 | 0.0981 | 0.0217（ℓ_tol 0.0116） | (0.0237, 0.0981] | — |
| fixed | blur | 对齐 | s | 0.00139–0.0321 (7) | (0.0171, 0.0321] · 混合 0.0234 | 0.0171 / 0.0321 | 未观察到 | 未超过（ℓ_tol 0.0321） | 到 0.0321 未观察到 | A1 |
| fixed | exposure | 对齐 | EV | 0.0093–4 (6) | (0.105, 0.354] | 0.0976–0.112 / 0.329–0.378 | 1.19 | 0.368（ℓ_tol 0.354） | (0.354, 1.19] | A3 |
| fixed | noise | 对齐 | DN | 0.5–127 (7) | (1.51, 4.59] · 混合 2.63 | 1.53 / 4.57 | 13.9 | 15.9（ℓ_tol 13.9） | (4.59, 13.9] | A1 |
| fixed | stride | 对齐 | — | 2–64 (6) | ≤ 2 | — / 2 | 4 | 最小档已 > 1 dB | ≤ 4 | B0 |
| so3 | pose_rot | 对齐 | ° | 0.0132–19 (6) | (0.0563, 0.241] | 0.057–0.0592 / 0.244–0.253 | 4.44 | 1.33（ℓ_tol 1.04） | (1.04, 4.44] | — |
| so3 | pose_rot | 不对齐 | ° | 0.0132–19 (6) | (0.0563, 4.44] · 混合 0.241, 1.04 | 0.057–0.0592 / 4.5–4.67 | 4.44 | 1.34（ℓ_tol 1.04） | (1.04, 4.44] | — |
| so3 | pose_trans | 对齐 | cm | 0.0372–53.8 (6) | (0.683, 12.6] · 混合 2.93 | 0.672–0.673 / 12.4 | 12.6 | 3.91（ℓ_tol 2.93） | (2.93, 12.6] | — |
| so3 | pose_trans | 不对齐 | cm | 0.0372–53.8 (6) | (0.683, 12.6] · 混合 2.93 | 0.672–0.673 / 12.4 | 12.6 | 4.25（ℓ_tol 2.93） | (2.93, 12.6] | — |
| so3 | drift_scale | 对齐 | % | 0.0132–22.6 (6) | (0.259, 1.15] | 0.259 / 1.15 | 1.15 | 0.487（ℓ_tol 0.259） | (1.15, 5.1] | — |
| so3 | drift_scale | 不对齐 | % | 0.0132–22.6 (6) | (0.0583, 0.259] | 0.0583 / 0.259 | 1.15 | 0.313（ℓ_tol 0.259） | (0.0583, 1.15] | — |
| so3 | drift_yaw | 对齐 | °/m | 0.00139–1.68 (6) | (0.0237, 0.0981] | 0.0237 / 0.0981 | 0.406 | 0.106（ℓ_tol 0.0981） | (0.0981, 0.406] | — |
| so3 | drift_yaw | 不对齐 | °/m | 0.00139–1.68 (6) | (0.00139, 0.0237] · 混合 0.00572 | 0.00139 / 0.0237 | 0.0981 | 0.0311（ℓ_tol 0.0237） | (0.0237, 0.0981] | — |

来源：`outputs/fr3/report_val_frozen/onset_collapse.csv`。

### 4.4 fr3/long_office_household，test（validation 阈值原样不变）

| arm | κ | 分数 | 单位 | 档位（n） | (a) onset | onset 两端的实测强度 | (a) collapse | (b) PSNR −1 dB | (c) 深度 onset | 加密停止原因 |
|---|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 对齐 | ° | 0.0132–19 (7) | ≤ 0.0563 · 混合 0.0132, 0.0273 | — / 0.057–0.0592 | 1.04 | 0.286（ℓ_tol 0.241） | (0.241, 1.04] | A1 |
| fixed | pose_rot | 不对齐 | ° | 0.0132–19 (7) | ≤ 0.0563 · 混合 0.0132, 0.0273 | — / 0.057–0.0592 | 1.04 | 0.286（ℓ_tol 0.241） | (0.241, 1.04] | — |
| fixed | pose_trans | 对齐 | cm | 0.0372–53.8 (7) | (0.0769, 0.159] | 0.0756–0.0773 / 0.156–0.16 | 2.93 | 0.765（ℓ_tol 0.683） | (0.683, 2.93] | A1 |
| fixed | pose_trans | 不对齐 | cm | 0.0372–53.8 (7) | (0.0769, 0.159] | 0.0756–0.0773 / 0.156–0.16 | 2.93 | 0.759（ℓ_tol 0.683） | (0.683, 2.93] | — |
| fixed | drift_scale | 对齐 | % | 0.0132–22.6 (6) | ≤ 0.0583 · 混合 0.0132 | — / 0.0583 | 1.15 | 0.208（ℓ_tol 0.0583） | (1.15, 5.1] | A3 |
| fixed | drift_scale | 不对齐 | % | 0.0132–22.6 (6) | ≤ 0.0583 · 混合 0.0132 | — / 0.0583 | 1.15 | 0.094（ℓ_tol 0.0583） | (0.0583, 5.1] | — |
| fixed | drift_yaw | 对齐 | °/m | 0.00139–1.68 (7) | ≤ 0.00572 · 混合 0.00139 | — / 0.00572 | 0.0981 | 0.0324（ℓ_tol 0.0237） | (0.0981, 0.406] | A1 |
| fixed | drift_yaw | 不对齐 | °/m | 0.00139–1.68 (7) | ≤ 0.00572 · 混合 0.00139 | — / 0.00572 | 0.0981 | 0.014（ℓ_tol 0.0116） | (0.0237, 0.406] | — |
| fixed | blur | 对齐 | s | 0.00139–0.0321 (7) | (0.00913, 0.0234] · 混合 0.0171 | 0.00913 / 0.0234 | 未观察到 | 未超过（ℓ_tol 0.0321） | 到 0.0321 未观察到 | A1 |
| fixed | exposure | 对齐 | EV | 0.0093–4 (6) | (0.0093, 0.354] · 混合 0.0312, 0.105 | 0.00923–0.00993 / 0.329–0.378 | 1.19 | 0.407（ℓ_tol 0.354） | (0.354, 1.19] | A3 |
| fixed | noise | 对齐 | DN | 0.5–127 (7) | (1.51, 2.63] | 1.53 / 2.64 | 13.9 | 15.3（ℓ_tol 13.9） | (4.59, 13.9] | A1 |
| fixed | stride | 对齐 | — | 2–64 (6) | ≤ 2 | — / 2 | 4 | 2.06（ℓ_tol 2） | ≤ 4 | B0 |
| so3 | pose_rot | 对齐 | ° | 0.0132–19 (6) | (0.0563, 4.44] · 混合 0.241, 1.04 | 0.057–0.0592 / 4.5–4.67 | 4.44 | 1.29（ℓ_tol 1.04） | (1.04, 4.44] | — |
| so3 | pose_rot | 不对齐 | ° | 0.0132–19 (6) | (0.241, 4.44] · 混合 1.04 | 0.244–0.253 / 4.5–4.67 | 4.44 | 1.31（ℓ_tol 1.04） | (1.04, 4.44] | — |
| so3 | pose_trans | 对齐 | cm | 0.0372–53.8 (6) | (0.683, 12.6] · 混合 2.93 | 0.672–0.673 / 12.4 | 12.6 | 3.54（ℓ_tol 2.93） | (2.93, 12.6] | — |
| so3 | pose_trans | 不对齐 | cm | 0.0372–53.8 (6) | (2.93, 12.6] | 2.88–2.89 / 12.4 | 12.6 | 3.64（ℓ_tol 2.93） | (2.93, 12.6] | — |
| so3 | drift_scale | 对齐 | % | 0.0132–22.6 (6) | (0.0583, 0.259] | 0.0583 / 0.259 | 1.15 | 0.35（ℓ_tol 0.259） | (0.0583, 5.1] | — |
| so3 | drift_scale | 不对齐 | % | 0.0132–22.6 (6) | (0.0132, 0.259] · 混合 0.0583 | 0.0132 / 0.259 | 1.15 | 0.152（ℓ_tol 0.0583） | (0.0583, 1.15] | — |
| so3 | drift_yaw | 对齐 | °/m | 0.00139–1.68 (6) | (0.0237, 0.0981] | 0.0237 / 0.0981 | 0.0981 | 0.0588（ℓ_tol 0.0237） | (0.0981, 0.406] | — |
| so3 | drift_yaw | 不对齐 | °/m | 0.00139–1.68 (6) | (0.00139, 0.0237] · 混合 0.00572 | 0.00139 / 0.0237 | 0.0981 | 0.0196（ℓ_tol 0.00572） | (0.0237, 0.0981] | — |

来源：`outputs/fr3/report_test/onset_collapse.csv`。

### 4.5 观察

1. `fixed` 组的 4 种位姿类，(a) 给出的 onset 均低于 PSNR −1 dB 点 (b)。fr1 validation：`pose_rot` (a) onset
   ≤ 0.107°，(b) 交点 0.488°；`pose_trans` (a) ≤ 0.0947 cm，(b) 0.638 cm。fr3 validation：`pose_rot` (a)
   (0.0132, 0.0563]°，(b) 0.291°；`pose_trans` (a) (0.0769, 0.683] cm，(b) 0.746 cm。第 5 节说明 (a) 对这些种类
   测的是什么。
2. validation 上 `fixed` 组的 collapse（两个相邻可复现 poor 档）：fr1 `pose_rot` 1.8°、`pose_trans` 1.74 cm、
   `noise` 13.9 DN、`stride` 4；fr3 `pose_rot` 1.04°、`pose_trans` 2.93 cm、`noise` 13.9 DN、`stride` 4。`blur`
   在两个场景上直到 configured ceiling（一个源帧间隔：fr1 0.032 s，fr3 0.0321 s）都没有 collapse，PSNR 损失也
   一直低于 1 dB。
3. `stride` 在两个场景上最小档 2 就下降；fr3 的最小档在 validation 上已损失超过 1 dB（"最小档已 > 1 dB"），
   test 上交点为 2.06。
4. test（validation 阈值原样不变）在很多单元给出与 validation 相同的 onset 和 collapse；不同之处见表，例如 fr1
   `pose_rot` test (0.0263, 0.107]°（validation ≤ 0.107°），fr3 `exposure` test (0.0093, 0.354] EV（validation
   (0.105, 0.354] EV），fr1 `stride` test 上 collapse 8（validation 4）。
5. 四张表中 `fixed` 组的每一行，深度判据 (c) 的第一个下降档都不低于 (a) 的第一个下降档（例如 fr1 `pose_rot`
   validation：(c) (0.107, 0.439]°，(a) ≤ 0.107°）；`blur` 的 (c) 直到上限都未观察到。

**图（第 4 节）。** PNG 文件在 `remote-mirror/va/docs/figures/`（= va `wp2v2/docs/figures/`）；图中每个画出的值和图注里每个数字都由 `scripts/figure_asserts.py` 核对（输出 `refine-logs/FIGURE_ASSERTS.json`）。

![fig_curve_fr1_val_fixed](../remote-mirror/va/docs/figures/fig_curve_fr1_val_fixed.png)

![fig_curve_fr1_val_so3](../remote-mirror/va/docs/figures/fig_curve_fr1_val_so3.png)

![fig_curve_fr1_test_fixed](../remote-mirror/va/docs/figures/fig_curve_fr1_test_fixed.png)

![fig_curve_fr1_test_so3](../remote-mirror/va/docs/figures/fig_curve_fr1_test_so3.png)

![fig_curve_fr3_val_fixed](../remote-mirror/va/docs/figures/fig_curve_fr3_val_fixed.png)

![fig_curve_fr3_val_so3](../remote-mirror/va/docs/figures/fig_curve_fr3_val_so3.png)

![fig_curve_fr3_test_fixed](../remote-mirror/va/docs/figures/fig_curve_fr3_test_fixed.png)

![fig_curve_fr3_test_so3](../remote-mirror/va/docs/figures/fig_curve_fr3_test_so3.png)

*判据曲线*（`fig_curve_<scene>_<split>_<arm>.png`）：每行一种扰动，每列一种判据——(a) SSIM 视角保留率 q，(b) ΔPSNR = 5 个干净参照的平均 PSNR 减去该重复的 PSNR，(c) 深度视角保留率 qd——用主分数（对齐；非位姿类与未对齐相同）。每个重复一个点，横轴为实测强度（对数轴）；(a)(c) 中颜色和形状表示该重复的类别（stable、degraded、poor）。(b) 中的折线连接各档均值，× 是插值得到的 1 dB 交点。干净参照画在"clean"位置，是相对其余 4 个参照的 leave-one-out 点（(b) 中为其余 4 个的平均 PSNR 减去它自己的）。`so3` 面板相对 `so3` 干净参照。虚线：val 校准阈值，test 上原样使用（fr1 `fixed` q_min 0.778 / qd_min 0.472；fr1 `so3` q_min 0.556 / qd_min 0.639；fr3 `fixed` q_min 0.742 / qd_min 0.452；fr3 `so3` q_min 0.613 / qd_min 0.613）。每个文件每种判据的重复点数（两个划分相同）：fr1 `fixed` 126，fr1 `so3` 48，fr3 `fixed` 130，fr3 `so3` 48；levels 表中每个档位都出现，n 为 2–4 次重复。qd 不可评估的重复不画进 (c)：fr1 0 个，fr3 0 个。同一种扰动在两个场景、两个划分、两个组上的横轴范围和 (b) 纵轴范围相同。

![fig_scores_fr1_val](../remote-mirror/va/docs/figures/fig_scores_fr1_val.png)

![fig_scores_fr1_test](../remote-mirror/va/docs/figures/fig_scores_fr1_test.png)

![fig_scores_fr3_val](../remote-mirror/va/docs/figures/fig_scores_fr3_val.png)

![fig_scores_fr3_test](../remote-mirror/va/docs/figures/fig_scores_fr3_test.png)

*判定图*（`fig_scores_<scene>_<split>.png`）：行 = 组和扰动种类，列 = 按升序排列的已测档位（数值用该种类的单位）；颜色 = 主分数上 (a) 的档位判定（蓝 reproducibly stable，灰 mixed，橙 reproducibly degraded，朱红斜线 reproducibly poor）；S/D/P = stable、degraded、poor 重复的个数。虚线框 ℓ_S，实线框 ℓ_D（onset 区间 (ℓ_S, ℓ_D]），点线框 ℓ_P（collapse；与 ℓ_D 是同一档时画在 ℓ_D 框外侧）。P 是被判为 poor 的重复个数；只有投票为 reproducibly poor 的档位才画斜线。列只是行内的位置：同一列在不同种类上是不同的强度，不能跨行比较。每张图的档位格数：fr1 75，fr3 77。

*代表视角*（`fig_renders_<scene>_val_<arm>_<kind>.png`，24 个文件，只有 val：test 渲染只在 `sealed/` 里，任何脚本都不打开）：行为 V-near、V-mid、V-far（RGB，然后是 GT 深度或 |深度误差|）；列为 GT、干净参照 k0，以及 val 判定的最后稳定档 ℓ_S、第一个下降档 ℓ_D 和 collapse 档 ℓ_P（没有 collapse 时用最强档），每档用编号最小的成功重复。深度误差 = |渲染 − GT|（米），只在有 GT 深度且 accumulation ≥ 0.5 的像素上，色标 0–0.5 m（更大的值饱和；灰色 = 不评估）；GT 深度 0–5 m；图块缩小 2 倍（box 滤波）。其中 13 个 run 的渲染直接从 tool 读取（O17），54 个来自 va；每个渲染源文件的主机、路径和 sha256，以及每个 GT 帧的路径和 sha256，都在 `figures/data/figure_numbers.json`。文件：[fig_renders_fr1_val_fixed_pose_rot](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_pose_rot.png), [fig_renders_fr1_val_fixed_pose_trans](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_pose_trans.png), [fig_renders_fr1_val_fixed_drift_scale](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_drift_scale.png), [fig_renders_fr1_val_fixed_drift_yaw](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_drift_yaw.png), [fig_renders_fr1_val_fixed_blur](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_blur.png), [fig_renders_fr1_val_fixed_exposure](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_exposure.png), [fig_renders_fr1_val_fixed_noise](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_noise.png), [fig_renders_fr1_val_fixed_stride](../remote-mirror/va/docs/figures/fig_renders_fr1_val_fixed_stride.png), [fig_renders_fr1_val_so3_pose_rot](../remote-mirror/va/docs/figures/fig_renders_fr1_val_so3_pose_rot.png), [fig_renders_fr1_val_so3_pose_trans](../remote-mirror/va/docs/figures/fig_renders_fr1_val_so3_pose_trans.png), [fig_renders_fr1_val_so3_drift_scale](../remote-mirror/va/docs/figures/fig_renders_fr1_val_so3_drift_scale.png), [fig_renders_fr1_val_so3_drift_yaw](../remote-mirror/va/docs/figures/fig_renders_fr1_val_so3_drift_yaw.png), [fig_renders_fr3_val_fixed_pose_rot](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_pose_rot.png), [fig_renders_fr3_val_fixed_pose_trans](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_pose_trans.png), [fig_renders_fr3_val_fixed_drift_scale](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_drift_scale.png), [fig_renders_fr3_val_fixed_drift_yaw](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_drift_yaw.png), [fig_renders_fr3_val_fixed_blur](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_blur.png), [fig_renders_fr3_val_fixed_exposure](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_exposure.png), [fig_renders_fr3_val_fixed_noise](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_noise.png), [fig_renders_fr3_val_fixed_stride](../remote-mirror/va/docs/figures/fig_renders_fr3_val_fixed_stride.png), [fig_renders_fr3_val_so3_pose_rot](../remote-mirror/va/docs/figures/fig_renders_fr3_val_so3_pose_rot.png), [fig_renders_fr3_val_so3_pose_trans](../remote-mirror/va/docs/figures/fig_renders_fr3_val_so3_pose_trans.png), [fig_renders_fr3_val_so3_drift_scale](../remote-mirror/va/docs/figures/fig_renders_fr3_val_so3_drift_scale.png), [fig_renders_fr3_val_so3_drift_yaw](../remote-mirror/va/docs/figures/fig_renders_fr3_val_so3_drift_yaw.png)。

## 5. 判据 (a) 对位姿类的含义（DECISIONS O15）

campaign 期间，(a) 在最小档就把 fr1 `pose_rot` 和 `pose_trans` 判为下降（部分重复），而 validation 平均 SSIM
不变。用户决定不改判据；本节用同一份已审查的评分代码报告并解释这一现象。没有改任何判据、阈值或判定。

(a) 测的是什么。一个视角合格的条件是它的 SSIM 不低于该视角上 4 个干净参照中的最低值。5 个干净参照的输入完全
相同，只差两个 seed 设置（machine seed 和相机采样 seed，都 = k），所以这条带很窄（fr1 `fixed` 的 m_range 为
0.0016 SSIM，第 3 节）。扰动 run 的 q 是 5 组这样的"4 参照"比较的平均。在这些 run 中，远小于 TUM 真值本身误差的
位姿改动就已让一部分视角落到带下面，使 q 低于 q_min，而平均 SSIM 不动（这是对这些 run 的观察；文件里看不出
逐视角 SSIM 为什么变化）。因此位姿类的 (a) onset 写作**重建可察觉变化的开始**，画质损失看 (b)，即 PSNR −1 dB 容忍度（试点的容忍度
定义；试点在 fr3 上得到旋转 ℓ_tol 0.25°，指标实现和划分都不同，仅作参照）。

每种扰动的最小粗网格档（`fixed`，主分数）。ΔSSIM 与 ΔPSNR = 干净均值 − run 均值（正值 = run 低于干净）：

| 场景 | κ | 最小档 | val 每次重复的 q | val nD/n | val 判定 | val ΔSSIM | val ΔPSNR（dB） | test nD/n | test 判定 | test ΔPSNR（dB） |
|---|---|---|---|---|---|---|---|---|---|---|
| fr1 | pose_rot | 0.0263 | 0.756, 0.839, 0.772, 0.778 | 2/4 | 混合 | 0.0002 | 0.024 | 1/4 | 稳定 | 0.002 |
| fr1 | pose_trans | 0.0221 | 0.806, 0.733, 0.744, 0.933 | 2/4 | 混合 | -0.0001 | 0.006 | 1/4 | 稳定 | 0.001 |
| fr1 | drift_scale | 0.0186 | 0.783, 0.856, 0.783 | 0/3 | 稳定 | 0.0004 | 0.037 | 1/3 | 混合 | 0.014 |
| fr1 | drift_yaw | 0.00233 | 0.833, 0.783, 0.800 | 0/3 | 稳定 | 0.0004 | 0.014 | 1/3 | 混合 | 0.021 |
| fr1 | blur | 0.00117 | 0.906, 0.772 | 1/2 | 混合 | 0.0004 | 0.027 | 0/2 | 稳定 | -0.019 |
| fr1 | exposure | 0.0132 | 0.894, 0.856 | 0/2 | 稳定 | 0.0001 | 0.015 | 0/2 | 稳定 | -0.022 |
| fr1 | noise | 0.5 | 0.883, 0.822, 0.822 | 0/3 | 稳定 | 0.0001 | 0.019 | 1/3 | 混合 | 0.011 |
| fr1 | stride | 2 | 0.261, 0.222, 0.183 | 3/3 | 下降 | 0.0174 | 0.516 | 3/3 | 下降 | 0.273 |
| fr3 | pose_rot | 0.0132 | 0.903, 0.819, 0.923 | 0/3 | 稳定 | -0.0011 | -0.083 | 1/3 | 混合 | 0.034 |
| fr3 | pose_trans | 0.0372 | 0.781, 0.781, 0.968 | 0/3 | 稳定 | -0.0006 | 0.038 | 0/3 | 稳定 | 0.016 |
| fr3 | drift_scale | 0.0132 | 0.755, 0.903, 0.929 | 0/3 | 稳定 | -0.0016 | -0.078 | 1/3 | 混合 | 0.004 |
| fr3 | drift_yaw | 0.00139 | 0.819, 0.929 | 0/2 | 稳定 | -0.0009 | -0.036 | 1/2 | 混合 | 0.046 |
| fr3 | blur | 0.00139 | 0.839, 0.787 | 0/2 | 稳定 | -0.0009 | -0.042 | 0/2 | 稳定 | 0.028 |
| fr3 | exposure | 0.0093 | 0.852, 0.884 | 0/2 | 稳定 | -0.0007 | -0.005 | 0/2 | 稳定 | 0.065 |
| fr3 | noise | 0.5 | 0.813, 0.916 | 0/2 | 稳定 | -0.0008 | 0.064 | 0/2 | 稳定 | 0.066 |
| fr3 | stride | 2 | 0.148, 0.090, 0.090 | 3/3 | 下降 | 0.0298 | 1.022 | 3/3 | 下降 | 0.926 |

来源：`outputs/<scene>/report_val_frozen/levels.csv`、`outputs/<scene>/report_test/levels.csv`（每种扰动的最小档；
每次重复的 q 按 k = 0, 1, 2, 3 排列）。

表的读法：
- "最小档有下降的重复而平均值不变" 并不只出现在位姿类。fr1 validation 上它出现在 `pose_rot` 和 `pose_trans`
  （各 4 次重复中 2 次）以及 `blur`（2 次中 1 次）；test 上 fr1 `drift_scale`、`drift_yaw`、`noise` 和 fr3
  `pose_rot`、`drift_scale`、`drift_yaw` 也各出现一次；fr1 `pose_rot` 和 `pose_trans` 在 test 上也各有一次下降的重复，档位判定为稳定。
  fr3 validation 上除 `stride` 外没有任何种类在最小档出现下降的重复。
- 这些单元的 |ΔPSNR| 都低于 0.1 dB。`stride` 不同：最小档 2 把训练帧减半，validation 上损失 0.516 dB（fr1）和
  1.022 dB（fr3），每次重复都下降。
- 各种类的最小档不能相互比较（单位不同；计划 §1），所以本表不给种类排序。

由此而来的局限：加密轮只按 (a) 放置额外的档位和重复（计划 §7.2）。位姿类的 (a) onset 在最小档或其附近，所以它们
的 (b) 点是在相距约 4 倍的粗网格档之间插值得到的（fr1 `pose_rot` 0.439° → 1.8°），
不是在加密网格上测得的。

## 6. 位姿优化（`so3`）与固定位姿

条件目录、输入和 seed 都相同，只有 `camera_optimizer.mode` 不同；全部在 va。`so3` 列用粗网格档的 k = 0, 1
（配对 run）。`fixed` 列照搬第 4 节的档位结果，即该档全部重复：加密轮补过重复的档位包含额外的 k = 2, 3（每档 n 见
`levels.csv`），所以这些列比较的是档位结果，而不只是配对 run。ATE 是训练
相机经 SE(3) 对齐到真值后的平移误差（"优化前" 用输入位姿，"优化后" 用优化后的位姿；k = 0, 1 的均值）。

### 6.1 fr1/desk

| κ | 档位 | fixed (a) val | so3 (a) val | fixed ΔPSNR val | so3 ΔPSNR val | fixed (a) test | so3 (a) test | fixed ΔPSNR test | so3 ΔPSNR test | so3 ATE 优化前 → 后（cm） |
|---|---|---|---|---|---|---|---|---|---|---|
| pose_rot | 0.0263 | 混合 | 稳定 | 0.024 | -0.028 | 稳定 | 稳定 | 0.002 | -0.027 | 0.000 → 0.885 |
| pose_rot | 0.107 | 下降 | 稳定 | 0.029 | -0.022 | 下降 | 稳定 | 0.037 | -0.017 | 0.000 → 0.888 |
| pose_rot | 0.439 | 下降 | 稳定 | 0.769 | -0.027 | 下降 | 稳定 | 0.744 | -0.047 | 0.000 → 0.887 |
| pose_rot | 1.8 | 下降 | 稳定 | 4.478 | -0.239 | 下降 | 混合 | 4.052 | -0.224 | 0.000 → 1.190 |
| pose_rot | 7.34 | 下降 | 下降 | 9.836 | 6.022 | 下降 | 下降 | 9.259 | 5.641 | 0.000 → 3.232 |
| pose_rot | 30 | 下降 | 下降 | 14.587 | 11.394 | 下降 | 下降 | 13.848 | 10.939 | 0.000 → 1.988 |
| pose_trans | 0.0221 | 混合 | 稳定 | 0.006 | -0.039 | 稳定 | 稳定 | 0.001 | -0.034 | 0.023 → 0.884 |
| pose_trans | 0.0947 | 下降 | 稳定 | 0.025 | 0.007 | 混合 | 稳定 | 0.023 | -0.004 | 0.097 → 0.887 |
| pose_trans | 0.406 | 下降 | 稳定 | 0.364 | 0.061 | 下降 | 混合 | 0.358 | 0.035 | 0.418 → 0.891 |
| pose_trans | 1.74 | 下降 | 混合 | 2.562 | 0.256 | 下降 | 混合 | 2.491 | 0.101 | 1.791 → 0.926 |
| pose_trans | 7.46 | 下降 | 下降 | 7.164 | 1.012 | 下降 | 混合 | 6.703 | 1.055 | 7.677 → 3.588 |
| pose_trans | 32 | 下降 | 下降 | 13.681 | 10.583 | 下降 | 下降 | 13.325 | 10.482 | 32.929 → 33.065 |
| drift_scale | 0.0186 | 稳定 | 稳定 | 0.037 | -0.015 | 混合 | 稳定 | 0.014 | 0.002 | 0.016 → 0.885 |
| drift_scale | 0.0825 | 下降 | 稳定 | 0.069 | 0.029 | 下降 | 稳定 | 0.058 | 0.072 | 0.072 → 0.875 |
| drift_scale | 0.366 | 下降 | 下降 | 0.773 | 0.450 | 下降 | 下降 | 0.654 | 0.581 | 0.319 → 0.889 |
| drift_scale | 1.62 | 下降 | 下降 | 4.143 | 2.442 | 下降 | 下降 | 3.805 | 2.439 | 1.410 → 1.520 |
| drift_scale | 7.21 | 下降 | 下降 | 9.323 | 6.514 | 下降 | 下降 | 8.916 | 6.244 | 6.278 → 6.127 |
| drift_scale | 32 | 下降 | 下降 | 12.862 | 9.813 | 下降 | 下降 | 12.440 | 9.506 | 27.861 → 27.664 |
| drift_yaw | 0.00233 | 稳定 | 稳定 | 0.014 | 0.000 | 混合 | 稳定 | 0.021 | -0.015 | 0.010 → 0.890 |
| drift_yaw | 0.00962 | 下降 | 稳定 | 0.060 | 0.066 | 下降 | 稳定 | 0.052 | 0.050 | 0.043 → 0.892 |
| drift_yaw | 0.0398 | 下降 | 下降 | 0.584 | 0.355 | 下降 | 下降 | 0.410 | 0.287 | 0.177 → 0.914 |
| drift_yaw | 0.165 | 下降 | 下降 | 2.993 | 1.589 | 下降 | 下降 | 2.735 | 1.313 | 0.733 → 1.076 |
| drift_yaw | 0.683 | 下降 | 下降 | 8.142 | 5.301 | 下降 | 下降 | 7.642 | 4.983 | 3.031 → 2.967 |
| drift_yaw | 2.82 | 下降 | 下降 | 12.844 | 9.775 | 下降 | 下降 | 12.287 | 9.349 | 12.442 → 12.683 |

来源：`outputs/fr1/report_val_frozen/levels.csv`、`outputs/fr1/report_test/levels.csv`、`trajectory.csv`。

### 6.2 fr3/long_office_household

| κ | 档位 | fixed (a) val | so3 (a) val | fixed ΔPSNR val | so3 ΔPSNR val | fixed (a) test | so3 (a) test | fixed ΔPSNR test | so3 ΔPSNR test | so3 ATE 优化前 → 后（cm） |
|---|---|---|---|---|---|---|---|---|---|---|
| pose_rot | 0.0132 | 稳定 | 稳定 | -0.083 | -0.027 | 混合 | 稳定 | 0.034 | 0.031 | 0.000 → 0.586 |
| pose_rot | 0.0563 | 下降 | 稳定 | 0.015 | -0.035 | 下降 | 稳定 | 0.066 | -0.051 | 0.000 → 0.587 |
| pose_rot | 0.241 | 下降 | 下降 | 0.642 | 0.140 | 下降 | 混合 | 0.686 | 0.014 | 0.000 → 0.598 |
| pose_rot | 1.04 | 下降 | 混合 | 3.961 | 0.235 | 下降 | 混合 | 3.967 | 0.268 | 0.000 → 0.786 |
| pose_rot | 4.44 | 下降 | 下降 | 9.122 | 5.502 | 下降 | 下降 | 8.946 | 6.064 | 0.000 → 4.593 |
| pose_rot | 19 | 下降 | 下降 | 13.013 | 11.524 | 下降 | 下降 | 13.071 | 12.355 | 0.000 → 3.070 |
| pose_trans | 0.0372 | 稳定 | 稳定 | 0.038 | 0.017 | 稳定 | 稳定 | 0.016 | -0.001 | 0.036 → 0.589 |
| pose_trans | 0.159 | 混合 | 稳定 | -0.009 | 0.007 | 下降 | 稳定 | 0.063 | -0.006 | 0.156 → 0.592 |
| pose_trans | 0.683 | 下降 | 稳定 | 0.796 | -0.054 | 下降 | 稳定 | 0.751 | 0.005 | 0.670 → 0.597 |
| pose_trans | 2.93 | 下降 | 混合 | 3.647 | -0.005 | 下降 | 混合 | 3.574 | 0.256 | 2.873 → 0.688 |
| pose_trans | 12.6 | 下降 | 下降 | 8.453 | 4.802 | 下降 | 下降 | 8.413 | 5.549 | 12.353 → 7.758 |
| pose_trans | 53.8 | 下降 | 下降 | 13.185 | 11.667 | 下降 | 下降 | 13.053 | 12.380 | 52.748 → 53.147 |
| drift_scale | 0.0132 | 稳定 | 稳定 | -0.078 | -0.108 | 混合 | 稳定 | 0.004 | -0.012 | 0.027 → 0.590 |
| drift_scale | 0.0583 | 下降 | 稳定 | -0.114 | -0.219 | 下降 | 稳定 | 0.154 | -0.083 | 0.121 → 0.605 |
| drift_scale | 0.259 | 下降 | 稳定 | 0.640 | -0.392 | 下降 | 下降 | 1.146 | 0.278 | 0.535 → 0.830 |
| drift_scale | 1.15 | 下降 | 下降 | 4.526 | 2.890 | 下降 | 下降 | 4.871 | 3.858 | 2.377 → 2.508 |
| drift_scale | 5.1 | 下降 | 下降 | 9.679 | 8.153 | 下降 | 下降 | 9.793 | 8.972 | 10.543 → 10.594 |
| drift_scale | 22.6 | 下降 | 下降 | 12.908 | 11.464 | 下降 | 下降 | 12.901 | 12.152 | 46.720 → 46.846 |
| drift_yaw | 0.00139 | 稳定 | 稳定 | -0.036 | -0.069 | 混合 | 稳定 | 0.046 | -0.018 | 0.035 → 0.589 |
| drift_yaw | 0.00572 | 稳定 | 稳定 | -0.013 | -0.096 | 下降 | 稳定 | 0.088 | -0.039 | 0.142 → 0.598 |
| drift_yaw | 0.0237 | 下降 | 稳定 | 0.265 | -0.126 | 下降 | 稳定 | 0.519 | 0.015 | 0.589 → 0.723 |
| drift_yaw | 0.0981 | 下降 | 下降 | 2.142 | 0.780 | 下降 | 下降 | 2.714 | 1.556 | 2.439 → 1.905 |
| drift_yaw | 0.406 | 下降 | 下降 | 6.389 | 4.995 | 下降 | 下降 | 6.808 | 6.101 | 10.146 → 9.624 |
| drift_yaw | 1.68 | 下降 | 下降 | 10.569 | 9.164 | 下降 | 下降 | 10.817 | 10.075 | 42.749 → 43.579 |

来源：`outputs/fr3/report_val_frozen/levels.csv`、`outputs/fr3/report_test/levels.csv`、`trajectory.csv`。

观察（描述为两组在这些输入上的结果之差，不说成"修正"；`so3` run 与其 `fixed` 伙伴是配对的，`fixed` 的档位结果还包含加密轮的重复）：
1. 用 `so3` 时，(a)（对齐分数）的第一个可复现下降档在两个场景、两个划分上的 4 种位姿类都比 `fixed` 大（第 4 节的
   表），例如 fr1 `pose_rot` validation (1.8, 7.34]°，`fixed` 为 ≤ 0.107°。
2. fr1 validation 上，`so3` 相对自己的干净参照的 ΔPSNR 一直到 1.8°（`pose_rot`）和 1.74 cm（`pose_trans`）都低于
   1 dB，而 `fixed` 在这两档损失 4.478 dB 和 2.562 dB；在 `pose_rot` 和 `pose_trans` 的最大档（fr1 30° 和 32 cm，
   fr3 19° 和 53.8 cm），两组在两个划分上都损失超过 10 dB。
3. 在最小档，优化后的训练位姿比输入位姿离真值更远（`pose_rot` 0.0263° / 0.0132° 时优化后 ATE 为 fr1 0.885 cm、
   fr3 0.586 cm，输入 ATE 为 0.000 cm）；`pose_trans` 从 1.74 cm（fr1）和 0.683 cm（fr3）到第二大档，优化后的 ATE 小于优化前（fr1 7.46 cm：
   7.677 → 3.588 cm），在最大档（fr1 32 cm、fr3 53.8 cm）则不是。
4. `so3` 干净参照低于 `fixed` 干净参照（第 3 节）；`so3` 行的 ΔPSNR 接近 0 表示 "与 `so3` 干净参照一样好"，
   不表示 "与 `fixed` 干净参照一样好"。

**图（第 6 节）。**

![fig_trajectory_fr1](../remote-mirror/va/docs/figures/fig_trajectory_fr1.png)

![fig_trajectory_fr3](../remote-mirror/va/docs/figures/fig_trajectory_fr3.png)

*训练相机轨迹*（`fig_trajectory_<scene>.png`，`so3` 组）：行 = 位姿类扰动，列 = ATE 平移（cm）、ATE 旋转（°）、RPE 平移（cm）、RPE 旋转（°）；空心灰点 = 输入位姿（优化前），实心绿点 = 优化后位姿；每个重复一个点，横轴为实测强度；5 个 `so3` 干净参照画在"clean"位置。纵轴为对数轴：低于 0.0001 的值（该种类不扰动的分量，数值上为零；以及最小几档 `drift_yaw` 输入位姿的 RPE 平移）画成 0.0001 处的三角形。5 个 `so3` 干净参照优化后位姿的平均 ATE 平移：fr1 0.888 cm，fr3 0.589 cm。轨迹表对 val 和 test 是同一个。

## 7. fr1 联合扰动（交互作用）

| 格子 | I_0 val | I_1 val | val | I_0 test | I_1 test | test |
|---|---|---|---|---|---|---|
| pose_rot=0.0263 lo × blur=0.0165 lo | -3.86e-04 | 2.44e-04 | 无 | -6.90e-05 | 3.66e-04 | 无 |
| pose_rot=0.0263 lo × blur=0.032 hi | -3.03e-05 | 5.96e-04 | 无 | 2.57e-04 | -3.58e-04 | 无 |
| pose_rot=0.107 hi × blur=0.0165 lo | 1.53e-04 | 3.24e-04 | 无 | 4.24e-04 | 4.64e-04 | 无 |
| pose_rot=0.107 hi × blur=0.032 hi | 2.57e-04 | 8.74e-04 | 无 | 3.02e-04 | 8.07e-05 | 无 |
| pose_trans=0.0221 lo × blur=0.0165 lo | 3.53e-04 | 2.42e-04 | 无 | 3.62e-04 | -1.19e-04 | 无 |
| pose_trans=0.0221 lo × blur=0.032 hi | -1.31e-04 | 4.89e-04 | 无 | 8.47e-05 | -3.34e-04 | 无 |
| pose_trans=0.0947 hi × blur=0.0165 lo | 4.89e-04 | 5.20e-04 | 无 | 4.73e-04 | 1.74e-04 | 无 |
| pose_trans=0.0947 hi × blur=0.032 hi | 5.06e-04 | 7.14e-04 | 无 | 6.61e-04 | 1.11e-04 | 无 |
| exposure=0.0412 lo × noise=0.5 lo | -2.89e-04 | 2.18e-04 | 无 | 1.21e-04 | -5.39e-04 | 无 |
| exposure=0.0412 lo × noise=4.59 hi | 1.09e-04 | -3.01e-05 | 无 | 3.11e-04 | -2.86e-04 | 无 |
| exposure=0.406 hi × noise=0.5 lo | -4.39e-04 | 9.95e-05 | 无 | -3.59e-05 | -2.68e-04 | 无 |
| exposure=0.406 hi × noise=4.59 hi | -5.37e-04 | 4.86e-04 | 无 | 1.48e-04 | 3.34e-04 | 无 |

来源：`outputs/fr1/report_val_frozen/interaction.csv`（= `outputs/fr1/interaction_val.csv`，sha256 记在
`val_frozen.json`）、`outputs/fr1/report_test/interaction.csv`。

I_k = Δ_AB − (Δ_A + Δ_B)，用平均 SSIM（同 seed k）。判为交互需要 |I_0| 和 |I_1| 都大于 m_range（fr1 `fixed`，
0.0016）且符号相同。12 个格子在 validation 和 test 上都未检出交互。轴取自 (a) 的最后可容忍 /
第一个下降粗网格档；位姿类没有可容忍档，所以按冻结的后备规则（计划 §7.4）取最小的两档（fr1 `pose_rot` 0.0263° / 0.107°，`pose_trans` 0.0221 cm /
0.0947 cm），平均 SSIM 在这里几乎不变，所以这项检验只覆盖很弱的位姿误差。

**图（第 7 节）。**

![fig_joint_fr1_val](../remote-mirror/va/docs/figures/fig_joint_fr1_val.png)

![fig_joint_fr1_test](../remote-mirror/va/docs/figures/fig_joint_fr1_test.png)

*交互*（`fig_joint_fr1_<split>.png`）：每个联合格子的 I_0（圆）和 I_1（方块）（横轴标签：两个档位及 lo/hi）；灰带 |I| ≤ m_range = 0.00156。最大 |I_k|：val 0.000874，test 0.000661；所有点都在灰带内。

## 8. 代价（按主机分列；不是性能指标）

| 主机 | arm | run 数 | 训练墙钟均值（s） | 训练墙钟中位数（s） | 显存峰值均值（MiB） | 高斯数均值 |
|---|---|---|---|---|---|---|
| va | fixed | 182 | 625.9 | 519.8 | 1837 | 269800 |
| va | so3 | 106 | 587.7 | 570.8 | 1933 | 287766 |
| tool | fixed | 118 | 524.9 | 525.9 | 1461 | 238657 |

来源：406 个 run 的最终 attempt：`status.json` 的 `train_wall_s`，`run_meta.json` 的
`post.vram.peak_MiB` 和 `post.n_gaussians`。

| 场景 | 配对数 | so3 − fixed 训练墙钟均值（s） | so3 − fixed 显存峰值均值（MiB） | so3 − fixed 高斯数均值 |
|---|---|---|---|---|
| fr1 | 48 | -152.1 | 21 | -6812 |
| fr3 | 48 | 97.0 | 46 | -5013 |

来源：同上，96 个 `so3` run 及其 `fixed` 伙伴（全部在 va）。

- va（RTX 4090，GPU 6/7）是共享主机：墙钟时间取决于其他租户带来的主机负载（DECISIONS O14；GPU 每步时间本身
  不变）。两台主机分开列出，不作比较；配对 run 在不同时段、不同主机负载下运行，所以 `so3` − `fixed` 的时间差
  （fr1 上为负）不能读作位姿优化本身的性质。
- campaign 墙钟 2026-12-03 01:04 → 2026-12-04 13:05:52 = 36.0 h。计划假设
  16.8 h（理想化，3 个槽位始终满载）；s05 计时预测 3 槽位 22.6 h、只用 va
  33.7 h。已知的影响因素（不是定量分解）：va 白天的负载（O14）、tool 有两段时间不在（链路速度和一次 ssh 失败，决定
  S05-2、S05-7）、代码改动 S05-4 到 S05-9 和 O16 的排空。没有砍任何组。

## 9. 基础设施事实

- **O16，tool 驱动。** 2026-12-04 06:49:39 到 06:51:01 CET 之间，unattended-upgrade 升级了 tool 的 NVIDIA 用户态库
  （580.178.04 → 580.196.07，内核模块未变）；重启前 tool 的 GPU 不能用（由用户决定）。结果中用到的每个 tool
  attempt 都在 06:49:39 CET 之前结束：最后一个是 `fr3_pose_rot_0p0563deg_k2_fixed`，结束于
  06:40:41 CET。之后结束的 tool attempt 只有 `fr3_pose_trans_0p0372cm_k2_fixed` 被排除的
  两个（在 va 上重跑为 attempt 3）。
- **O14，va 负载。** 见第 8 节。campaign 中做过两处只涉及环境的改动（DECISIONS O14、S05-9）：部署之后开始的
  va run 在训练期间把 nerfstudio 输出目录放在节点本地磁盘；CPU 线程上限（OMP/MKL/OPENBLAS = 8）先做 A/B（va GPU 6
  限制、va GPU 7 不限制），从 2026-12-03 13:50 CET 起两个 va 槽位都使用（tool 从未使用）；没有改任何训练设置，
  每个 run 的设置都记在它的 `run_meta.json` 里。
- **S03-6 / O4，档位探测（在锁定档位之前）。** 计划 §4.4 规定：某个探测帧没有保留点时探测停止。这条规则用于
  第一次越过四分之一图像宽度为止（含）的每个候选，它们决定起始档和上限。越过之后的探测候选（两个场景的 `drift_yaw`）
  只做记录，按仍有保留点的探测帧取平均；它们不改变任何档位。
- **O6，无人值守启动（在第一个 GPU run 之前）。** 编排者决定：预计时间的砍法门只记录、不停止 campaign；干净检查
  失败只停受影响的场景和组。这是决定记录，不是计划修订；两种情况都没有发生（没有砍任何组，干净检查全部通过）。
- **记录用参数。** 每个 run 都带 `--vis tensorboard` 启动（只写日志，DECISIONS S04-2），不进入训练。
- **重复领取。** tool 重新加入后 `fr3_clean_k0_fixed__xhost` 被第二次领取；第二次领取被跳过（"already has a
  successful attempt"）。见第 1 节。
- **规则 q ≥ q_min 的精确相等。** q 和 q_min 都是视角比例，所以一个 run 的 q 可以恰好等于 q_min。validation 上有
  8 个这样的 run × 分数单元，test 上 3 个。已审查的评分代码比较浮点数；在一个
  validation 单元（`fr1_drift_yaw_0p00473degpm_k0_fixed`，不对齐分数，q = 7/9）中，它的求和
  在最后一位比 q_min 低一个单位，这次重复被判为下降而不是稳定。档位判定不变（两种情况都是混合），onset、collapse
  和其他判定都不变。表格报告的是已审查代码的结果；独立检查列出了这个单元。

## 10. 局限与不做的推断

- 不按"敏感程度"给扰动种类排序：8 种扰动的横轴单位不同。
- 每档 2–4 次重复只给计数和最小–最大，不给置信区间或显著性。"可复现"只指票数规则（领先 2 票）。2–2 或 1–1
  的档写作"混合（n 次重复下不可复现）"；更多重复可能改变判定。
- 深度误差是与 Kinect 传感器深度的一致性，不是真值几何误差；有支撑像素集合随条件变化（覆盖率是 (c) 的一部分）。
- fr1 原图本身有运动模糊和自动曝光；"干净"参照并不完全干净，这对 `blur` 和 `exposure` 有影响。
- fr3 的结果只对 WP1 的 1/10 取帧成立，fr1 只对 1/2 取帧成立。
- 漂移类在对齐后的评估只去掉了最佳刚体部分；"地图坏了"与"地图整体错位"的分离已记录，但没有跑。
- `so3` 的结果是在这些输入上打开位姿优化的配对差（按 run 配对；第 6 节的表比较的是档位结果，见该节）；不归因于机制，不说"修正了"。
- 分辨率：每种扰动的粗网格档按固定倍数增长（选项 A）；一轮加密在对数尺度上最多把 onset 区间减半，中点为混合时
  区间不缩小。onset 和 collapse 只在这些档位和重复下成立。
- (a) 与加密轮：见第 5 节（位姿类的 (a) 标出的是可察觉的变化；(b) 在粗网格档之间插值）。
- 确定性种类（`drift_scale`、`drift_yaw`、`blur`）每次重复的输入完全相同（重复之间只差训练 seed）；`stride` 的
  一次重复是一个不同的帧偏移。
- v2 的指标用 splatfacto 自己的 PSNR/SSIM/LPIPS 实现；WP1 和试点的数字只作参照。

## 11. 文件

- validation 表（冻结）：`outputs/<scene>/report_val_frozen/`（`onset_collapse.{csv,md}`、`levels.csv`、
  `per_view.csv`、`trajectory.csv`、fr1 的 `interaction.csv`、`scores_val.json`），`report_val/` 中有相同副本；
  `outputs/fr1/interaction_val.csv`。
- test 表：`outputs/<scene>/report_test/`；打开的 test 指标：`outputs/test_opened/`。
- 锁：`outputs/calibration/calibration{,.lock}.json`、`outputs/val_frozen.json`、`outputs/manifest.lock.json`、
  `outputs/manifest/{runs.csv,runs.json,checkpoints.json}`、`outputs/test_opened.json`。
- 检查：`logs/data/s11_precheck.json`、`logs/data/s11_test_checks.json`；本地 `refine-logs/RESULTS_CHECK.json`。
