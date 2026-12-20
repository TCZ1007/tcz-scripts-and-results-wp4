# 评测：指标、对齐、判据 (a)(b)(c)、投票与封存的 test 划分

每个 run 是怎样打分的。全部文档的索引：[../README.md](../README.md)；输入：[data.md](data.md)；训练：[training.md](training.md)；数字：[results.md](results.md)。规则沿用 WP2 v2，在任何 Replica run 存在之前就在计划里冻结（§5–§6，经继承）；打分代码是 `scripts/v2_score.py`，配合 `s04_50_calibrate.py`、`s04_60_report.py` 和 `s04_62_verify.py`。所有时间均为 CET。

## 1. 留出视角与指标

- 每个 run 有一个评测进程（`scripts/s04_30_evaluate.py`），以 eval 模式加载 `slim.ckpt`，渲染**每一个**验证视角和 test 视角（每个场景 25 + 25 个）；验证结果写进 run 文件夹（`eval/val_metrics.json`），test 结果和 test 的代表渲染图只写进 `sealed/`（第 6 节）。
- 每个视角的 PSNR、SSIM 和 LPIPS 用 splatfacto 自己的实现（torchmetrics PSNR，data range 1；`pytorch_msssim` SSIM，窗口 11、σ 1.5；torchmetrics LPIPS，AlexNet），在浮点渲染图上计算。
- 深度：真值 = 留出帧的干净深度 PNG / 5000（即适配器重编码后的 Replica 渲染深度）；预测 = splatfacto 的期望 z 深度 / s（米）。有效像素 = 真值有限且 > 0、预测有限、累积不透明度 ≥ 0.5。在有效像素上计算 MAE、RMSE（m）和 AbsRel；覆盖率 = 有效像素 / 参考像素。没有深度范围限制。
- 非有限值：SSIM 记为 −1，该视角在 (a) 中判失败；PSNR 记为 0 dB；LPIPS 记为 1；全部计数。

## 2. 对齐分数与不对齐分数（位姿类）

- **不对齐**：从干净位姿渲染留出视角（nerfstudio 的默认做法；`SO3xR3` 的偏移只作用于训练相机）。
- **对齐**：P = 模型实际使用的训练相机（`fixed`：输入位姿；`so3`：优化后的位姿），Q = 干净的训练位姿，A = 把 P 刚性对齐（不含尺度）到 Q 的变换；留出视角在 A⁻¹ · c2w_gt 处渲染。A 只用训练相机，从不用留出信息。
- **主分数** = 对齐分数。对 `blur`、`exposure` 和 `fixed` 干净参照，P = Q 逐位相同，所以 A = I，两种分数相等。两种分数都报告。
- 训练相机在 A 之后的 ATE（平移，cm；旋转，°）和相邻训练帧的 RPE，分别在优化前（输入位姿）和优化后（`so3` 的优化位姿；`fixed` 的优化后 = 优化前）计算：`trajectory.csv`。

## 3. 由 5 个干净参照得到的 calibration（验证集，在第一个扰动 run 打分之前锁定）

每个（场景，组）的 5 个干净参照（seed 0–4）对每个验证视角 v 给出 SSIM_c(v)、PSNR_c(v)、MAE_c(v)、cov_c(v)。对五个 4 参照集合 𝒞_c 中的每一个（除 c 之外的全部参照）：

- pass_c(v) = [SSIM_x(v) ≥ 𝒞_c 上 SSIM(v) 的最小值]；q_c(x) = 对视角取平均；q(x) = 五个 q_c(x) 的平均。
- 干净留一 q_LOO(c) = q_c(c)；**q_min** = min_c q_LOO(c)；带宽 w = max(q_LOO 的极差, 1/|V|)。
- m_c = 参照 c 的平均 SSIM；m_range = 最大 − 最小；**c_poor** = min_c m_c − m_range（绝对 SSIM）。
- 深度 (c)：同样的做法，条件改为 MAE ≤ 𝒞_c 上的最大值、覆盖率 ≥ 𝒞_c 上的最小值；qd_min 同理。

`outputs/calibration/calibration.json` 写于 2026-12-05 22:48:56 CET，锁定于 2026-12-05 22:48:57 CET，时间在 20 个干净参照通过干净检查之后、任何扰动 run 打分之前；sha256 `a44663905f00706c64a89340e1c2926a5a5da685c52d91086611d39020892675`。各场景和组的数值：[results.md §3](results.md#3-calibration-validation-primary-score)。

干净检查（每个干净参照）：RGB 位移中位数 ≤ 3 px，有效像素上预测/真值深度比的中位数在 [0.95, 1.05] 内，平均 PSNR ≥ 15 dB，平均深度覆盖率 ≥ 0.5（`outputs/check_clean/`）。全部通过。

有一个 calibration 性质按实际结果报告（决定 S06-2）：room0 `so3` 的不对齐分数中，有一个干净参照的留一保持率为 0，所以 q_min = 0.000，(a) 无法把那个格子的任何 run 判为下降；主分数（对齐）不受影响，那个格子的 (b) 和 (c) 照常报告。

## 4. 判据与投票

| | 判据 | 作用 |
|---|---|---|
| (a) | SSIM 视角保持率：若 q(x) ≥ q_min，一次重复为**稳定**，否则为**下降**；若下降且其平均 SSIM ≤ c_poor 且 q(x) ≤ q_low + w，则为 **poor**（q_low = 该（场景，组，种类，分数）在最终验证 run 集合中的最低 q） | onset 与 collapse |
| (b) | PSNR −1 dB：ΔPSNR(ℓ) = 干净平均 PSNR − 该档各次重复的平均 PSNR；ℓ_tol = 它本身以及所有更小档都 ≤ 1 dB 的最大测试档；交点 = 在 ℓ_tol 与下一档之间、按每档各次重复的平均实测强度做的对数线性插值 | 报告 |
| (c) | 深度保持：每个视角的 MAE 不高于、覆盖率不低于那 4 个参照 | 报告 |

由 n 次重复（nS 次稳定、nD 次下降、nP 次 poor）得到的档位判定（领先 2 票）：**可复现稳定** ⇔ nS − nD ≥ 2；**可复现下降** ⇔ nD − nS ≥ 2；否则为**混合**；**可复现 poor** ⇔ nP − (n − nP) ≥ 2。这里每档 2 次重复，1–1 的分票就是混合。

**Onset** = (ℓ_S, ℓ_D]：ℓ_D = 最小的可复现下降档，ℓ_S = 它下面最大的可复现稳定档；下面没有稳定档时写"≤ ℓ_D"。**Collapse** = 本身和下一个测试档都可复现 poor 的最小档。onset 和 collapse 只对测试过的档位和重复成立。

**(a) 对位姿类测的是什么**（WP2 v2 决定 O15，保持不变）。5 个干净参照的输入完全相同，只差 seed，所以每个视角的 SSIM 带很窄；训练位姿的任何改变都可能把一些视角推到带外，而平均 SSIM 几乎不动。对位姿类，(a) onset 是**可检测变化**的起点，图像质量的损失要看 (b)、ΔSSIM 和 ΔPSNR，它们并列报告。

## 5. 报告

`scripts/s04_60_report.py --scene <s> --split val|test` 写出 `outputs/<scene>/report_<split>/`：`levels.csv`（每档：请求的和实测的强度、n、每次重复的 q、判定、ΔSSIM/ΔPSNR/ΔLPIPS、(b)、(c)、覆盖率、两种分数）、`per_view.csv`、`onset_collapse.{csv,md}`、`trajectory.csv`、`summary.md`、`scores_<split>.json`（所用阈值 + calibration 的 sha256）。验证表冻结为 `report_val_frozen/`；新生成的验证报告与冻结的 `scores_val.json` 只差 `val_frozen_sha256`，冻结副本里它是 null（决定 S06-1）。

## 6. test 封存与锁链

1. 每个 run 期间，评测程序只把 test 指标和 test 渲染图写进 `<run>/a<N>/sealed/`，并在 run 记录里记下它们的 sha256；锁定之前，对读取 `sealed/` 的静态扫描结果为 0 项（`logs/data/s06_scan_sealed_prelock_*.log`；扫描不能排除手动读取），同步到项目仓库时也排除 `sealed/`。
2. `val_frozen.json`（每个格子的 q_low、最终验证表）：2026-12-06 18:19:55 CET，sha256 `fb9c27b1011dd326b8f873ca1ef9e426bbcb44716b1a28e0fdd6e87944f256df`。
3. `manifest.lock.json`（168 行：id、尝试、状态、验证指标和封存文件的 sha256；calibration 和 `val_frozen.json` 的 sha256）：2026-12-06 18:21:04 CET，sha256 `fafdaa2cc90f5b5f5800a8dbe7f02fdbbbf172f9eac3a4a5dece8d154a161907`。
4. `test_opened.json`：2026-12-06 18:21:07 CET，sha256 `2e0c26eda8fbda8279bfe21d02a418ac727331e0111d1830f2cb11faaf8289c2`；`open_test.py` 把封存的指标逐个对照 manifest 哈希检查后复制到 `outputs/test_opened/`（168 份副本）。
5. test 打分使用**原样不变的验证阈值**（q_min、w、c_poor、q_low、qd_min）；只有每个视角的参照来自同样 5 个干净参照的 test 指标。

检查 T1–T6（`logs/data/s06_test_checks.json`，全部 PASS）：锁定早于开封，开封早于每一个 test 结果文件，test 阈值 = 验证 calibration，calibration sha256 = 锁中的值，每份开封副本 = manifest 中的 sha256。`scores_test.json` 记录了 calibration 和 `val_frozen.json` 的 sha256，但没有记录 manifest 或开封的哈希；它与开封的联系是上面的时间顺序和副本哈希。test 渲染图留在 `sealed/` 里，所以渲染图只有验证集的。

## 7. 对数字的独立检查

在项目仓库中（本地运行，除图的检查外只用标准库）：`scripts/s06_results_lib.py` 用精确分数重新实现打分，重算两个划分的每个 run、每一档和每个格子；`scripts/results_check.py` 对照它和报告文件检查 `docs/results.md` 及其中文版的每个数字；`scripts/figure_asserts.py` 检查每个绘制的点和图注数字；`scripts/docs_check.py` 检查这些交付文档的数字和链接。每一个都有必须失败的负对照。对这些检查的审计：A12 在 s15b 的复审中通过；A11 在第三次复审后仍是 FAIL（之后的修改通过了检查但没有复审；由用户决定）；s15b 另外六条复审等待复审者的额度。

## 8. 细档一轮：合并网格和它自己的锁链（计划修订 V2）

- **评分。** 每个细档 run 都用锁定的 calibration 和原样的粗网格 q_low 评分。onset、collapse、(b) 和 (c) 按第 4 节的规则在合并网格（粗档 + 新档）上重新计算，写到 `outputs/<scene>/report_val_v2/` 和 `outputs/<scene>/report_test_v2/`（`scripts/s13_50_report_v2.py`）；不写粗网格的报告文件夹。collapse 在合并网格上判断相邻：合并网格的 collapse 是同一条规则用在另一个网格上，不是对粗网格值的细化。对照 run 不评分。
- **锁链。**
  1. `outputs/val_frozen_v2.json`（冻结的合并验证表）：2026-12-07 21:29:39 CET，sha256 `26f5d6f1bf15342cd6ea61ead9921520c2c2d0e42927e857933dc1a214f5f982`。
  2. `outputs/manifest_v2.lock.json`（62 个细档 run 及其封存文件的 sha256；自己的封存扫描：0 项）：2026-12-07 21:29:45 CET，sha256 `78ccbdc4c78b05d91c24ec5f5488e63c71491075cd8996e6252eb325dc93acef`。
  3. `outputs/test_opened_v2.json`：2026-12-07 21:29:47 CET，sha256 `d1c8aa2112a0f343bf5d97b53907a5bf64f20a3dfd03cc1fe1b02252e431b483`；`outputs/test_opened_v2/` 里有 62 份封存 test 指标的副本，每份都等于锁中的 sha256。
- 在 va 的网络文件系统上，文件时间来自文件服务器，它比主机时钟慢；所以先后顺序只在同一个时钟内比较（文件之间比文件时间，记录之间比记录的主机时间；决定 S15-1）。
- **test。** 用原样的验证阈值评分。粗网格的 test 划分在这些档位选定之前已经开封，所以细档一轮的 test 列是次要结果；验证集是主结果。
