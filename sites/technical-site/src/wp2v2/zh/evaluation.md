# 评测：指标、对齐、判据 (a)(b)(c)、投票、交互作用和封存的 test split

每个 run 怎样打分。全部文档索引：[../README.md](../README.md)；输入：[data.md](data.md)；训练：
[training.md](training.md)；数字：[results.md](results.md)。规则在任何 WP2 v2 数据产生之前就已冻结在计划中（§5–§7）；打分代码是 `scripts/v2_score.py`，配合 `s04_50_calibrate.py`、`s04_60_report.py` 和
`s04_62_verify.py`。

## 1. 留出 view 和指标

- 每个 run 一个评测进程（`scripts/s04_30_evaluate.py`），在 eval 模式下加载 `slim.ckpt`，渲染**每一个**
  validation 和 test view；validation 结果写进 run 文件夹（`eval/val_metrics.json`），test 结果和 3 张
  test 代表渲染图只写进 `sealed/`（第 7 节）。从不运行 `ns-eval`（它用的是 test split）。
- 每个 view 的 PSNR、SSIM 和 LPIPS 用 splatfacto 自己的实现（`model.get_image_metrics_and_images`：
  torchmetrics PSNR，data range 1；`pytorch_msssim` SSIM，窗口 11，σ 1.5；torchmetrics LPIPS，
  AlexNet），在浮点渲染图上计算，不做 8-bit 量化。WP1 和试点（pilot）用的是官方 3DGS `metrics.py`，在 PNG
  渲染图上计算（LPIPS-VGG）；它们的数字只作参照，不能逐位比较。
- 深度：ground truth = 留出帧的干净深度 PNG / 5000（fr1：已去畸变）；预测 = splatfacto 的
  期望 z 深度 / s（米）。参照像素 = ground truth 有限且 > 0；支持像素 = 参照像素中预测有限且
  accumulation ≥ 0.5 的像素。在支持像素上算 MAE、RMSE（m）和 AbsRel；coverage = 支持像素数
  / 参照像素数。没有支持像素的 view 记为 NaN（计数，从不记为 0）。不限制 0.1–5 m 深度范围（和 WP1 不同）。
- 非有限值：SSIM 记为 −1，该 view 在 (a) 中判为不通过；PSNR 记为 0 dB；LPIPS 记为 1；全部计数。

## 2. 对齐分数和不对齐分数（位姿类）

- **不对齐**：留出 view 从 dataparser 给出的干净 pose 渲染（nerfstudio 的默认做法；
  `SO3xR3` 偏移只作用于训练相机）。
- **对齐**：P = 模型实际使用的训练相机（`fixed`：输入 pose；`so3`：用 nerfstudio 的 `collect_camera_poses` 导出的优化后 pose，按文件名与帧对应），Q = 干净的训练 pose。
  A = `align_se3(P, Q)`：相机中心不共线时用刚体（不含尺度）Umeyama 对齐中心，否则用朝向求一个旋转。留出 view 在 A⁻¹ · c2w_gt 处渲染（把 ground-truth 相机移进地图坐标系）。
  A 只用训练相机，从不用留出信息。
- **主分数** = 四种位姿类在两个 arm 中都用对齐分数；其他种类和 `fixed` 干净参照的
  P = Q 逐位相同，所以 A = I，对齐 = 不对齐（只算一次）。`so3` 干净参照的 A ≠ I，用对齐
  分数。两种分数都报告；调度（densify、joint 轴）只用主分数。
- 训练相机经 A 变换后的 ATE（平移，cm；旋转，°），以及相邻训练帧的 RPE，分别在
  优化前（输入 pose）和优化后（`so3` 优化后的 pose；`fixed` 的优化后 = 优化前）计算：`trajectory.csv`。

## 3. 用 5 个干净参照做校准（validation，在第一个扰动 run 打分之前锁定）

每个（场景，arm）的 5 个干净参照（seed 0–4，都在 va 上）对每个 validation view v 给出 SSIM_c(v)、PSNR_c(v)、
MAE_c(v)、cov_c(v)。对五个 4 参照集合 𝒞_c 中的每一个（除 c 以外的所有参照）：

- pass_c(v) = [SSIM_x(v) ≥ 𝒞_c 上 SSIM(v) 的最小值]；q_c(x) = 对 view 取平均；q(x) = 五个 q_c(x) 的平均。
- 干净参照的 leave-one-out q_LOO(c) = q_c(c)；**q_min** = min_c q_LOO(c)；带宽 w = max(q_LOO 的极差, 1/|V|)。
- m_c = 参照 c 的平均 SSIM；m_range = max − min；**c_poor** = min_c m_c − m_range（SSIM 绝对值）。
- 深度 (c)：同样的做法，条件为 MAE ≤ 𝒞_c 上的 max 且 coverage ≥ min；qd_min 同理。

`outputs/calibration/calibration.json`（所有表格、阈值、`rules.json` 的 sha256、脚本 sha256）和
`calibration.lock.json` 写于 2026-12-03 03:00:08 CET，此时 va 上 20 个干净参照已通过干净检查，且还没有任何扰动 run 被打分；校准 sha256 `8fcd717c29cb05deb76247a8edaf10756e5a380177b547b88f609e46b6012191`。各场景和
arm 的数值：[results.md §3](results.md#3-calibration-validation-primary-score)。tool 上 10 个跨主机参照从不进入
校准。

干净检查（计划 §8.3，每个干净参照都做）：RGB 偏移中位数（相位相关）≤ 3 px，支持像素上预测/ground
truth 深度比的中位数在 [0.95, 1.05] 内，平均 PSNR ≥ 15 dB，平均深度 coverage ≥ 0.5
（`outputs/check_clean/`）。全部通过。

## 4. 判据和投票

| | 判据 | 作用 |
|---|---|---|
| (a) | SSIM view 保留率：repeat 若 q(x) ≥ q_min 则为 **stable**，否则为 **degraded**；若 degraded 且平均 SSIM ≤ c_poor 且 q(x) ≤ q_low + w，则为 **poor**（q_low = 该（场景，arm，种类，分数）在最终 validation run 集合中最低的 q） | 唯一用于调度 run 的判据 |
| (b) | PSNR −1 dB：ΔPSNR(ℓ) = 干净参照平均 PSNR − 该档 repeat 的平均 PSNR；ℓ_tol = 满足它及所有更小档都 ≤ 1 dB 的最大已测档；交点 = 在 ℓ_tol 和下一档之间对实测强度做 log-linear 插值 | 只报告（试点的容忍度定义） |
| (c) | 深度保留率：每个 view 的 MAE 不高于、coverage 不低于 4 个参照 | 只报告 |

n 个 repeat 中有 nS 个 stable、nD 个 degraded、nP 个 poor 时的档位判定（领先 2 票）：
**reproducibly stable** ⇔ nS − nD ≥ 2；**reproducibly degraded** ⇔ nD − nS ≥ 2；否则为 **mixed**（用 n 个
repeat 不可复现）；**reproducibly poor** ⇔ nP − (n − nP) ≥ 2。2 个 repeat 时 1–1 为 mixed；3 个时 2–1 为 mixed；
4 个时 3–1 可复现，2–2 为 mixed。

**Onset** = (ℓ_S, ℓ_D]：ℓ_D = 最小的 reproducibly degraded 档，ℓ_S = 它之下最大的 reproducibly stable 档，
同时报告两端的实测范围以及中间的 mixed 档；若下面没有 stable 档，写作 "≤ ℓ_D"。**Collapse** = 最小的、与下一个已测档一起都是 reproducibly poor 的档；只有最强档 poor 时写作 "strongest level poor (only)"（仅最强档 poor）。Onset 和 collapse 只对已测的档位和 repeat 成立。

**(a) 对位姿类测的是什么（决定 O15）。** 5 个干净参照输入相同，只有 seed 不同，所以逐 view 的 SSIM 带很窄。训练 pose 的任何变化都会重排逐 view SSIM，可能让一些 view 落到带下方，而平均 SSIM 不变。因此对位姿类，(a) onset 报告为"重建可察觉变化的开始"，画质损失从 (b) 读出。判据、
它的校准和 densify 规则都没有改（[discussion.md §1](discussion.md#1-what-criterion-a-measures-o15)）。

**恰好相等。** q 和 q_min 都是 view 的比例，所以 q 可能恰好等于 q_min。打分代码比较浮点数；在
一个 validation 格中，求和结果比 q_min 小最后一位的一个单位，该 repeat 被判为 degraded 而不是
stable；没有任何档位判定因此改变（决定 S11-4，[results.md §9](results.md#9-infrastructure-facts)）。

## 5. fr1 联合退化（交互作用）

三对：(`pose_rot`, `blur`)、(`pose_trans`, `blur`)、(`exposure`, `noise`)。每种的轴档位 = `fixed` 主分数下的（最后一个
reproducibly stable，第一个 reproducibly degraded）粗档（fallback 冻结在计划
§7.4），在 fr1 粗网格之后由 `scripts/plan_joint.py` 选出（`outputs/fr1/joint_axes.json`）。施加顺序
stride → blur → exposure → noise → pose；每种用各自的随机流。

Δ_X,k = 干净参照平均 SSIM（seed k）− X 的平均 SSIM（seed k）；I_k = Δ_AB,k − (Δ_A,k + Δ_B,k)。一个格子只有在两个四元组（k = 0, 1）都完整（干净 run 的 seed = k，否则拒收），并且 |I_0|、|I_1| > m_range
（fr1 `fixed` 干净 SSIM 极差）且符号相同时，才算显示交互作用；否则为"未检测到交互作用"。该规则在
validation 上定下，原样用于 test。

## 6. 报告

`scripts/s04_60_report.py --scene <s> --split val|test` 写出 `outputs/<scene>/report_<split>/`：`levels.csv`（每档：
请求强度和实测强度、n、每个 repeat 的 q、判定、ΔSSIM/ΔPSNR/ΔLPIPS、(b)、(c)、coverage、两种分数），
`per_view.csv`、`onset_collapse.{csv,md}`（含 densify 停止情况）、`trajectory.csv`、`interaction.csv`（fr1）、
`summary.md`、`scores_<split>.json`（所用阈值 + 校准 sha256；在写表之前由 `s04_62_verify.py scores` 检查）。validation 表冻结为 `report_val_frozen/`（与 `report_val/` 相同）。

## 7. Test 封存和锁链

1. 每个 run 期间，评测器只把 test 指标和 test 渲染图写进 `<run>/a<N>/sealed/`，并在 run 记录中记下它们的
   sha256；没有发现锁定前有脚本读取 `sealed/`（静态扫描 `scripts/s04_80_scan_sealed.py`，锁定前在两台主机上
   0 个发现；扫描无法排除人工读取），同步到项目仓库时排除 `sealed/`。
2. campaign 结束后：`val_frozen.json`（每格的 q_low、最终 validation 表、交互作用表 sha256），sha256
   `a626979b3b79508e468d1f4076cf356bd6620eed0efad6636c749ee39ec56131`。
3. `manifest.lock.json`（每个 run：id、attempt、状态、validation 指标和封存文件的 sha256；校准和
   `val_frozen.json` 的 sha256）：写于 2026-12-04 16:34:17 CET。
4. `test_opened.json`（时间、manifest-lock sha256、校准 sha256）：2026-12-04 16:34:27 CET；`open_test.py` 在逐个对照 manifest 哈希检查后，把
   封存的指标复制到 `outputs/test_opened/`。
5. Test 打分时 **validation 阈值不变**（q_min、w、c_poor、q_low、qd_min、m_range）；只有
   逐 view 参照（干净最低 SSIM、干净最高 MAE、干净最低 coverage）取自同样 5 个干净参照的
   test 指标。

检查 T1–T6（`logs/data/s11_test_checks.json`，全部 PASS）：锁定早于开封（纳秒时间和文件
时间），开封早于每个 test 结果文件，test 阈值 = validation 校准，校准 sha256 =
锁，每个开封副本 = manifest 中的 sha256。Test 渲染图留在 `sealed/` 中，所以渲染图只有
validation。

## 8. 数字的独立检查

在项目仓库中（本地，只用标准库）：`scripts/s11_results_lib.py` 用精确分数重新实现打分，
重算两个 split 的每个 run、档位和格子；`scripts/results_check.py` 对照它和报告文件检查
`docs/results.md` 及其中文版的每个数字（`refine-logs/RESULTS_CHECK.json`）；
`scripts/figure_asserts.py` 检查每个绘制的点和图注数字；`scripts/docs_check.py` 检查这些交付文档的数字
和链接。每个检查都有必须失败的反例对照（negative controls）。
