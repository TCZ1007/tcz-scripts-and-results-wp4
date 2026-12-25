# WP4 第四轮：方法实现说明（B3、B3s、E1、E1-dz、曝光组和对照方法）

这份说明面向要复现或继续开发第四轮方法的组员：每个方法做什么、算法细节、代码在哪、数据和输出放在哪、怎么跑。判定规则和结果以 [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md) 和 [`EXPERIMENTS.md`](EXPERIMENTS.md) 为准；本目录原有的 [`README.md`](README.md) 是第三轮之后诊断的说明，与本文件互不替代。

**现状（2026-12-24）**：完整实验（规则第 23 节）在跑，主方法是 `e1h`，也就是下面的 B3s 加 C1g，修不修由没用过的回环决定（规则 23.25，见 §1 和 §6b）；到目前的结果在 §10.1。

**2026-12-21 晚的说明（保留作记录）**：最终方法已定（第 20.1、21.2 节）：有抖动时用 **B3s**（按分量加权的先验），无抖动时用 **C1g**（回环 + 旋转漂移和恒定平移漂移率，第 18.5 节），曝光用 **Frozen 加渲染测光 P**（第 13、15 节）。两步版 `e1q`（修完抖动再查漂移）按第 20 节未采用（纯抖动上 fr1 −0.235、fr3 −0.244 dB，低于 −0.2 dB），抖动和漂移同时出现时只修抖动，写成局限。尺度漂移不在 WP4 处理。k4、k5 已训练并打了中期分数；下一步是方案 A（最终实验，k4–k6，多档位、单独和组合退化），开跑前先把设计和判定规则写成新的一节冻结。旧的现状说明（B3 + E1-dz）已过时，下面各节保留作记录。

## 1. 方法一览

| 方法 | 做什么 | 代码入口 | 状态 |
|---|---|---|---|
| **X**（`plain`） | 原样使用输入位姿，相机冻结，splatfacto 训练 30,000 步，不带曝光模型 | `configs/wp4v3/methods.yaml` 的 `plain` | 基线 |
| **B3**（主方法，`b3_plain`） | 先判断输入位姿有没有逐帧抖动；有就用图像加深度的位姿图修正（B1），没有就原样返回输入，然后冻结相机建图 | `psolve.py solve --mode b3` → `robust3dgs/v4p/solve_v4p.py` | 被 B3s 取代（第 21.2 节） |
| **B3s**（`b3s_plain`，事后） | 同 B3；有抖动时把每个相机的先验拆成位置、朝向两项：抖动判断说没抖的分量几乎锁住输入，抖了的分量按 SURE 选先验强度 | `psolve.py solve --mode b3s` → `robust3dgs/v4p/splitprior.py` | **最终方法的抖动分支**（第 21.2 节） |
| **E1**（`e1_plain`） | 同 B3；没有抖动、且接受的回环边 ≥ 10 条时，拟合一个只含旋转的漂移模型来修正输入 | `psolve.py solve --mode e1` | 作为"代价和收益"报告 |
| **E1-dz** | E1 加一个门槛：拟合出的累计旋转漂移 \|ω\| < 0.5° 时原样返回输入 | 目前只在选 run 时实现（`code/score_k45.py`），见 §5 | 被 C1g 取代（第 18.5 节；C1g 的只修旋转分支就是 E1-dz） |
| **C1g**（`e1t` 的漂移分支） | 没有抖动、回环 ≥ 10 条时，拟合旋转漂移 ω 和恒定平移漂移率 v：‖v‖ ≥ 1.40 cm 用联合修正，否则 \|ω\| ≥ 0.5° 只修旋转，否则原样返回 | `robust3dgs/v4p/drift_t.py`（`c1g`），`psolve.py solve --mode e1t` | **最终方法的漂移分支**（第 18.5 节） |
| **e1q**（两步版） | 有抖动时先修抖动（B3h 的分支），再对结果做 C1g | `psolve.py solve --mode e1q` | 不采用（第 20.1 节） |
| **第六版**（最终方法，2026-12-25 23:56 起） | 抖动同 e1h；漂移不事先知道长相：输入的误差怎样沿路变大从录像里读，读到多大就信输入多少，和图像测量一起解一张位姿图。没有漂移时和 e1h 逐位相同 | `scripts/real_errors_v6.py`（`decide`）、`scripts/drift_law.py`；正在放进代码包 | **新的 Method B**（规则 23.40；检验 `scripts/real_errors_v6_test.py`） |
| **e1h**（旧 B，2026-12-23 到 12-25 的最终方法） | 修正与 e1s 相同；修不修看它没用过的回环是否明显更一致（抖动 25 %，漂移 15 %），否则原样返回输入 | `psolve.py solve --mode e1h` → `robust3dgs/v4p/heldout_decide.py`；配置 `e1h`（带曝光增益） | **完整实验的主方法**（代码包 s；规则 23.24、23.25；核对 `code/checks/check_e1h_v23.py`） |
| **e1hqs**（分析组） | 同 e1h，但判出抖动时修完再对结果做 C1g | `psolve.py solve --mode e1hqs`；配置 `e1hqs` | 完整实验里的分析组 |
| **e1s**（固定阈值，2026-12-23 前的最终方法） | 抖动比值 > 4 用 B3s，否则回环 ≥ 10 条时用 C1g | `psolve.py solve --mode e1s`；配置 `e1s`（带曝光增益）、`e1s_plain` | 只保留已训练的 1a，作消融 |
| **e1qs** | 同 e1s，但有抖动时修完再对结果做 C1g | `psolve.py solve --mode e1qs`；配置 `e1qs`、`e1qs_plain` | 被 e1hqs 取代，没有训练 |
| **A+D**、**Frozen+D** | Method A（`nf`）和 Frozen 加传感器深度 L1 损失（权重 0.2，前 1000 步线性升到 0.2） | 配置 `nf_depth`、`frozen_depth` | 完整实验里的变体（事后加入） |
| **Robust**（`robust_plain`） | 第三轮方法：Kabsch 边加逐相机先验的位姿图，总是修正 | 第三轮 `robust3dgs/v3/solve.py` | 对照 |
| **Frozen**（`frozen`） | 每张图一个线性光照增益（对数增益零均值惩罚），相机冻结；验证视角的曝光用渲染测光 P 推测（§6） | `methods.yaml` 的 `frozen`；P：`scripts/expo_metering_probe.py` | 曝光组（第 15 节按 P 判定，同时报告 N） |

**最终方法**：2026-12-25 23:56 起是第六版（规则 23.40），和旧 B 只在带漂移的输入上不同。旧 B（第 21.2 节）：有抖动用 B3s，没有抖动用 C1g，曝光用每帧增益加渲染测光 P。完整实验的主方法是解算模式 `e1h`（B3s + C1g，修不修由没用过的回环决定，规则 23.25，代码包 `wp4v4p_bundle_20261223s`），配置是带曝光增益的 `e1h`；2026-12-23 18:14 之前是固定阈值的 `e1s`。完整实验的设计见 [`HANDOFF.md`](HANDOFF.md) §3。

所有方法内部都不读参考位姿：解算和训练在沙箱里进行，沙箱只挂载训练包、帧池、缓存和代码（§7）。

## 2. 共同前端：相对位姿边（gap edges）

B3 和 E1 共用这部分，代码在 [`v4p/edges.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/edges.py) 的 `gap_edges` 和 [`v4p/geom.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/geom.py)。

1. **匹配**：沿用第三轮的匹配缓存（`robust3dgs/v3/match_v3.py`：SIFT 默认参数，互为最近邻加 0.8 比值测试），帧对为间隔 1、3、10 的训练帧。缓存只取决于图像、深度和内参，同一场景同一图像集的所有条件共用。
2. **抬升到 3D**：匹配点取最近像素的深度，两端都要在 0.1–5 m。
3. **RANSAC + Kabsch**：第三轮的 [`ransac.py`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/ransac.py)，3 点采样，512 次，内点门限 5 cm；随机流 `edge_rng(scene, k, i, j)`，所以结果可复现、只随种子 k 变化。
4. **`reproj_all` 精修**：在 RANSAC 内点上做对称重投影精修（Huber 2 px）；再从全部匹配里取两个方向重投影误差都 ≤ 3 px 的内点，≥ 16 个时再精修一次（`GAP_REPROJ_PX`、`MIN_REFINE`）。
5. **位姿图的噪声模型**（[`v4p/fastpg.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/fastpg.py)）：边 σ = 5 cm / 3°，逐相机先验 σ = 20 cm / 10°，归一化残差上的 Huber δ = 1，Levenberg–Marquardt 最多 30 次迭代。

## 3. B3（主方法）

代码：[`v4p/backend.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/backend.py)（`jitter_test`、`b1`）和 [`v4p/solve_v4p.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/solve_v4p.py)（`cmd_solve`）。

1. **抖动判断**（`jitter_test`）：只用 gap edges、固定第 0 帧解一个位姿图（≤ 100 次迭代），得到与图像自洽的轨迹 Ye。分别计算输入 X 和 Ye 在间隔 1 的边上的残差中位数，平移、旋转各一份。只要有一个比值 X / Ye 大于 4（`JIT_THR`），就判为有抖动。
   - 原理：抖动是逐帧独立的噪声，相邻两帧的输入位姿和图像测出的运动对不上；干净输入、曝光、模糊不改位姿，而漂移是慢慢累积的，在相邻帧之间几乎看不出来。
   - 实测比值（k3–k5）：没有注入抖动的条件，两个比值都在 1.4–2.9 之间；有抖动的条件，两个比值中较大的那个在 12.3–45.6 之间。到目前为止约 90 次判断全部正确（CPU 阶段 48 次，试点 10 次，k4、k5 32 次）。
2. **有抖动 → B1**（`b1`）：gap edges 加逐相机先验（把每个相机拉向自己的输入位姿，20 cm / 10°）解位姿图，输出 Y。
3. **没有抖动 → Y = X**：逐位原样返回（`solve_record.json` 里 `X_sha256 == Y_sha256`），这时 B3 的地图就是 X 的地图，不另训。
4. **建图**：用 Y 生成初始点云（`package.cloud_bytes`），打成 Y 包（`package.py ypkg`），相机冻结训练（`b3_plain`）。

无泄露检验：[`code/checks/leak_test_b3.sh`](code/checks/leak_test_b3.sh)（把标签和位姿交换，判断只跟位姿走；结果见 `outputs/checks/leak_test_b3_20261221.txt`）。

## 3b. B3s（B3 + 按抖动分量加权的先验，事后）

规则第 14、14.1、16 节。代码 [`v4p/splitprior.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/splitprior.py)（`b1s`），在 `solve_v4p.py` 里是模式 `b3s`；bundle `wp4v4p_bundle_20261221f`。

**动机**：B3 的修正分支 B1 对每个相机用同一个宽松的先验（20 cm / 10°），基本只听图像。只抖旋转的 Rotation L5 输入里，相机位置本来是准的，B3 却按图像把位置也改了，修完离参考约 1.4–2.0 cm；只抖平移的 Translation L5 里，旋转本来是准的，也被改偏 0.7–1.2°。抖动判断本来就分别测了平移和旋转的残差比，可以用来决定输入的每个分量该信多少。

**算法**（只改有抖动的分支；边、抖动判断、无抖动时原样返回，都和 B3 相同）：
1. 每个相机的先验拆成两项，都用 L2（不加鲁棒核）：位置项 (C_Y − C_X) / σ_c（世界坐标）和朝向项 Log(R_Xᵀ R_Y) / σ_r。边不变（5 cm / 3°，Huber）。
2. 抖动判断里比值 ≤ 4 的分量（没抖）：σ 取每轴 1 mm / 0.05°，基本锁住输入。
3. 比值 > 4 的分量（抖了）：先估输入噪声 σ̂ = 间隔 1 残差中位数 ÷ 2.175（把相邻帧残差范数的中位数换算成单帧每轴标准差），再从 {1, 1.5, 2, 3, 4, 6} × σ̂ 里选 σ（封顶 20 cm / 10°）。
   - 选法是 SURE（Stein 无偏风险估计）。输入 = 真值 + 零均值、逐帧独立的噪声，所以"解离真值多远"可以不用真值、从输入本身无偏地估出来：SURE = Σ‖Y − X‖² − 3Nσ̂² + 2σ̂² tr(S)，tr(S) 由解处 Gauss–Newton 矩阵的逆算出。
   - 两个分量都抖时，在 6 × 6 网格上联合选：各自除以不修正时的风险 3Nσ̂² 后相加。
   - 每个网格点解一次位姿图（约 0.3 s），一条轨迹最多 36 次。

**CPU 初筛**：12 个抖动格子（k4、k5），中心 RMSE / 旋转 RMS 相对参考、不对齐。结果在 [`outputs/b3_prior_screen/`](outputs/b3_prior_screen/b3_prior_screen.md)，脚本是 [`scripts/b3_prior_screen.py`](scripts/b3_prior_screen.py)。

| 条件 | B3（V0） | B3s（V3） |
|---|---|---|
| Rotation L5，中心 | 2.01 / 1.97 / 1.50 / 1.44 cm | 0.00 cm |
| Rotation L5，旋转 | 1.61 / 1.55 / 0.79 / 0.78° | 1.51 / 1.44 / 0.75 / 0.72° |
| Translation L5，旋转 | 1.19 / 1.18 / 0.69 / 0.71° | 0.00° |
| Translation L5，中心 | 1.98 / 2.16 / 2.19 / 2.61 cm | 1.85 / 1.86 / 2.08 / 2.56 cm |
| Mixed，中心 | 1.91 / 1.97 / 1.48 / 1.51 cm | 1.44 / 1.33 / 1.09 / 1.17 cm |
| Mixed，旋转 | 1.25 / 1.25 / 0.68 / 0.67° | 0.87 / 0.86 / 0.62 / 0.61° |

顺序是 fr1 k4、k5，fr3 k4、k5。另外两个变体没有带上 GPU：V1 只做分量门控、不用 SURE，在 Mixed 上等于 B3；V2 直接取 σ = σ̂，在 fr3 上变差，没通过。

**GPU 结果**（k4、k5，验证集，N；B3s − B3，fr1 k4 / k5，fr3 k4 / k5）：
- Rotation L5：+0.08 / −0.09，−0.97 / +0.02（平均 −0.00 / −0.48）；
- Translation L5：+0.18 / +1.14，+0.65 / +1.22（平均 +0.66 / +0.94，4 个配对全正）；
- Mixed：+1.19 / +1.31，+0.05 / −0.03（平均 +1.25 / +0.01）。

PSNR 涨在 B3 留下较大旋转误差的地方（Translation L5 的旋转误差 0.7–1.2° 变成 0，Mixed fr1 从 1.25° 降到 0.87°）；Rotation L5 上只锁了位置（1.5–2 cm 变成 0），PSNR 没有涨，fr3 k4 还低了 0.97 dB（分布在多数视角上）。第 16 节的条件 (ii) 由 Translation L5 满足，条件 (i) 因 Rotation L5 的 fr3（−0.48 dB）不满足，所以**不替换 B3**。


## 4. E1（B3 + 只修旋转的漂移拟合）

在 B3 判为"没有抖动"、且接受的回环边 ≥ 10 条（`MIN_LOOPS`）时执行；判为有抖动时和 B3 完全相同。

**回环边**（`edges.py` 的 `loop_match`、`loop_edges`；规则第 2 节）：
1. 候选：所有间隔 > 10 的训练帧对；帧池里的图像做 SIFT 匹配，结果按图像集缓存（`psolve.py loopmatch` → `~/wp4v4p/outputs/loop_cache_v4p/<key>/`）。深度有效的匹配少于 30 个的帧对直接跳过。
2. 位姿：按 4×4 网格抽样最多 128 个匹配跑 RANSAC（512 次、5 cm），再做与 gap edges 相同的重投影精修。
3. 验证：
   - **L1**：用 RANSAC 的变换，3D 距离 ≤ 5 cm 的内点 ≥ 30 个；
   - **L2**：不退化，帧 i 内点在前两个主方向上的标准差满足 4σ₁σ₂ ≥ 0.032 m²；
   - **L3**：至少有一个相邻帧对（两端各差 ≤ 2 帧）也通过 L1、L2，并且用间隔 1 的边换算过来后与本边相差 ≤ 3° / 5 cm；
   - **L4**：在只含边和回环、固定第 0 帧的位姿图里，剔除归一化残差 > 中位数 + 3 × 1.4826 × MAD 的回环，重复两轮。

**漂移模型和拟合**（`backend.py` 的 `apply_drift`、`fit_rot_drift`）：
- s_i 是输入轨迹从第 0 帧起的累计中心距离除以总长（0 到 1）。修正为 R'_i = Exp(s_i ω) R_i，C'_0 = C_0，C'_{i+1} = C'_i + Exp(s_i ω)(C_{i+1} − C_i)：走得越远，往回转的角度越大，把慢慢弯掉的轨迹掰直。
- ω 是三维旋转漂移（单位：整条轨迹终点处的累计角度），用 gap edges 加回环边、IRLS Huber（6 次迭代，σ 5 cm / 3°）拟合，带先验 ω 每个分量 ~ N(0, (10°)²)。
- 尺度项 κ 固定为 0。原因（规则第 7 节）：图像加深度的几何与动捕参考在 fr1 上本来就差约 1.5% 的尺度；在 Clean 上拟合尺度会把准确的轨迹改偏 2.3 cm，而且和 Scale L4 的 1.62% 分不开。所以 E1 修不了尺度漂移。

解算耗时见 `outputs/cost_summary.md`：E1 每条轨迹 80–257 s（串行），回环缓存首次构建 26–56 s。

## 5. E1-dz（E1 加门槛，事后变体）

**定义**（规则 11.1）：E1 拟合出的 |ω|（`solve_record.json` 中 `omega_deg` 的模）小于 0.5° 时原样返回输入，否则用 E1 的输出。

- 门槛依据：动捕参考自身的朝向精度约 0.3–0.5°；k3 上 Clean、Exposure、Blur 的 |ω| 为 0.07–0.32°，Yaw L4 为 1.35° / 2.44°（fr1 / fr3）。门槛在看 k4、k5 的 ω 和任何分数之前定下；k4、k5 上 Clean、Exposure、Scale、Blur 都 ≤ 0.32°，只有 Yaw L4 超过（1.35° / 2.44°）。
- **实现现状**：还没有独立的解算模式。现在是在打分时选 run：|ω| < 0.5° 用 X 的 run，否则用 E1 的 run（[`code/score_k45.py`](code/score_k45.py) 的 `runs()`）。要把它做成独立方法，只需在 `solve_v4p.py` 里 `fit_rot_drift` 之后加这个判断，让 Y = X（待做，改动后要新建 bundle）。

## 6. 对照方法

- **Robust**（第三轮）：[`robust3dgs/v3/solve.py`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/solve.py)，Kabsch 边加逐相机先验（20 cm / 10°）的位姿图，不判断有没有抖动，总是修正。第四轮用 `robust_plain`（plain 建图）。
- **Frozen**：`methods.yaml` 的 `frozen` = `{exposure: linear, exposure_reg: 1.0}`，每张训练图学一个对数增益，惩罚所有增益的平均值，防止整张地图变亮或变暗；N 分数下验证视角按增益 0（中性）渲染。
- **渲染测光 P**（规则第 13、15 节；[`scripts/expo_metering_probe.py`](scripts/expo_metering_probe.py)）：评测时推测验证视角当时的曝光，不看验证帧的像素。
  1. 每个视角用模型渲染中性图像，算平均线性亮度 M（Rec. 709）。
  2. 相机的自动曝光会把画面拉到差不多的亮度，所以训练视角上 ln M + 学到的增益 a_j 近似是常数 C（取训练视角的平均）。验证视角的增益 ≈ C − ln M。
  3. 训练视角上剩下的残差按时间做高斯过程插值（OU 核，超参数按边际似然在网格上选），加到验证视角上，截在 ±2 ln 2。
  - 第 15 节规定曝光组按 Frozen-P 对 X-N 判定，同时报告 N。
- 第四轮新增的方法项在 [`configs/wp4v3/methods.yaml`](code/overlay/Towards_Robuster_3DGS/configs/wp4v3/methods.yaml)：`plain`、`robust_plain`、`b3`、`b3_plain`、`e1`、`e1_plain`（不带 `_plain` 的版本带线性曝光增益，正式实验不用）。

## 6b. 完整实验新增的部分（规则第 23 节，2026-12-22）

- **新的 Method B（第六版，规则 23.40）**：抖动用 B3s；漂移按读出来的可靠程度用输入，修不修仍由没用过的回环决定；建图和评测同旧 B。
  1. **图像测量的误差**在同一台相机的其他录像上标定（[`scripts/drift_law_calibrate.py`](scripts/drift_law_calibrate.py)，[`outputs/diagnostics/image_error_laws.json`](outputs/diagnostics/image_error_laws.json)）：固定的一部分，加随视角变化的一部分。
  2. **输入的误差**：位姿对的时候，两张看到同一处的图和图像测量差多少，和中间走了多远无关；有漂移时会沿路变大。变大的部分用里程计误差的两个标准成分描述（随机的，和每米固定的），用贝叶斯信息准则判断有没有，大小在几种解释上按概率平均。
  3. **解一次位姿图**：输入的每一步和图像测量按各自的误差加权。没有抖动时坐标系由第一张图的给定位姿定。位置和旋转都比图像差时，输入没有可留的部分，整条按图像重新测。
  4. **已知的弱点**：漂移小的时候（主实验 L3、L4 的朝向漂移）数据分不清随机的还是固定的，不修或者只修一部分。
- **旧 B** = 解算模式 `e1h`（抖动用 B3s，漂移用 C1g，修不修由没用过的回环决定），建图带每帧曝光增益，评测用 P。分析组 `e1hqs` = B3s 之后再做 C1g。
  **原来的固定阈值（`e1s`）的弱点**（规则 23.22）：抖动判断是比值，没有以 cm 和 ° 表示的下限，也不检查相邻帧的边够不够多；漂移判断只数回环条数，不看它们是不是同一对地点。所以在
  9 条新的 TUM 序列里，有 5 条的准确位姿被改动（4 条很小，1 条 1.9 cm / 0.7°）。
  **现在的判断**（规则 23.24、23.25，`scripts/heldout_decide.py`）：修正照算，只有让它没用过的回环明显更一致才接受（抖动：中位偏差小 25 % 以上；漂移：每次留出十分之一的时间段，小 15 % 以上），
  否则原样返回；回环少于 10 个也原样返回。在另外 9 条没参与设计的序列上，准确位姿 9 / 9 条原样返回。
- **A+D、Frozen+D**（`nf_depth`、`frozen_depth`）：在 Method A（`nf`）和 Frozen 上加深度 L1 损失，权重 0.2，前 1000 步线性升上去（第一轮的默认值，没有调）。Frozen+D 用来分开"深度损失让地图变好"和"修位姿"。
- **不带增益的对照**：`plain` 另加曝光 L3、L4（规则 23.12），这样曝光修正能按 23.7 第 4 条逐档判定。
- **外部 RGB-D 流程**（`ext`，ORB-SLAM3；规则 23.5、23.13–23.15）：ORB-SLAM3 v1.0 RGB-D（[`code/ext/build_orbslam3.sh`](code/ext/build_orbslam3.sh) 编译，去掉查看器；示例程序另外用 `SaveTrajectoryEuRoC` 保存结束时最大那张地图的轨迹，库本身不变）。
  1. 输入序列（[`robust3dgs/v4p/ext_slam.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/ext_slam.py) `seq`）：场景时间窗口里的全部原始 30 Hz 帧，按 TUM 的 associate 规则配深度，去掉所有验证帧和测试帧；内参和畸变与 WP2 一致，深度系数 5000。比我们的方法用的帧多（fr3 的训练帧只有约 2 Hz），报告里要写明。
  2. 运行（`ext_slam run`）：同一个 bwrap 沙箱，同样做访问检查。每个场景、每个种子只跑一次，不重跑；同一场景同一种子的条件共用这条轨迹。
  3. 轨迹：取结束时关键帧最多的那张地图里的帧，这是 ORB-SLAM3 自带的多地图规则。跟丢后开新图、回到见过的地方再合并，是它设计好的行为，不算失败。跟丢期间它会在轨迹文件里重复写最后一行占位，所以有位姿的帧要数不同的时间戳。
  4. 解算模式 `ext`（[`ext_place.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/ext_place.py)，沙箱里）：取训练帧时间戳上的位姿，缺的按时间插值（中心线性、旋转 SLERP，两端取最近的位姿），用一次 SE(3) 刚体拟合（只用相机中心，不带尺度）放进输入位姿 X 的坐标系，之后像其他 Y 一样建图。只读输入位姿，不读参考位姿。
  5. 覆盖率：每次运行的训练帧覆盖率写进报告；低于 80 % 时准备停下来，由用户决定（23.15）。实际：fr1 k4 85.1 %、k5 100 %、k6 85.1 %（k4、k6 缺的是同一段，约 2.9 s），fr3 的三次都是 100 %（[`outputs/ext_v23/`](outputs/ext_v23/README.md)）。
  - 备选 Open3D（[`ext_o3d.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/ext_o3d.py)）：Open3D 0.19.0 自带的重建流程（片段内 RGB-D 里程计，片段间配准和回环，位姿图优化），默认参数；0.20.0 的 `ScalableTSDFVolume` 提取不出表面，所以用 `wp2-replica-cpu` 环境里的 0.19.0。现在不用（23.15），主实验跑完后再决定。
- **Method A 的变体**（规则 23.16、23.17）：在 Method A（H，`nf`）和 A+D（`nf_depth`）之外加 H+E（`nf_e`）、H+Depth+E（`nf_depth_e`），
  以及 L、S、D 三种步长各加 Depth+E（`nfL_depth_e`、`nfS_depth_e`、`nfD_depth_e`），在 Clean 和三种 L5 抖动上；H 上的 2 × 2 另在 L3、L4
  抖动上跑（阶段 4，放在全部实验最后）。步长沿用第二轮的定义（`configs/wp4v2`），+E 是第二轮的单对对称对极损失，λ 用第二轮冻结的
  1.41 × 10⁻⁴，权重日程不变（3000 步前为 1，9000 步降到 0）。
  - 对极损失要的 SIFT 匹配缓存由 [`robust3dgs/v4p/epi_cache.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v4p/epi_cache.py) 在 P-solve
    沙箱里构建（第二轮的 `robust3dgs.v2.matches` 不改，访问检查 PASS）。WP2 的 frames 文件夹是指向 Windows 盘的符号链接，过不了
    "输入绑定里不能有符号链接"，所以从训练包自己的图像池构建，先核对键值与 WP2 条件的键值相同。同一场景的位姿条件图像相同，共用一个缓存。
  - [`train_v3.py`](code/overlay/Towards_Robuster_3DGS/robust3dgs/v3/train_v3.py) 对 +E 方法按第二轮加 5 个训练选项，并把缓存只读绑定进训练沙箱。
    开跑前核对过：9 个现有配置的训练命令逐字不变；5 个变体各 600 步冒烟，访问 PASS，对极损失 591 / 600 步非零。
- **文献协议的测试时位姿优化（TTO）**（[`scripts/tto_v23.py`](scripts/tto_v23.py)，只报告）：每个验证视角从参考位姿出发，地图冻结，只优化这个视角的 6 自由度位姿（Adam，学习率 1e-3，300 步，RGB 的 L1），带增益的配置用该视角的 P。
- **驱动和打分**：[`code/v23_spec.py`](code/v23_spec.py)（33 个条件、档位、阶段），[`code/final_v23.py`](code/final_v23.py)（生成条件、N 包、缓存、解算、逐格检查、Y 包、串行 GPU 队列；`prep --sub <段> [--modes …]`、`train --subs …`、`status`），[`code/run_final_prep.sh`](code/run_final_prep.sh)（一段的 CPU 准备，期间保留 `prep_running` 标记让 GPU 队列等它），[`code/run_final_chain.sh`](code/run_final_chain.sh)（无人值守的接续：准备链；GPU 队列结束后打中期分、拷表、再开下一段队列），[`code/score_v23.py`](code/score_v23.py)（官方打分加 P、第 23.7 节的全部比较、"不放大"测试、轨迹误差、对齐 ATE、TTO、各阶段用时）。
- **代码包**：`wp4v4p_bundle_20261222l`（1a：j 加新配置、生成器扩展、访问检查修正）、`m`（加外部流程）、`n`（加 ORB-SLAM3 最大地图的封装和 Open3D 备选）、`o`（Open3D 改用 0.19.0 的环境）、`p`（打包程序支持位姿 × 光度的组合条件；24 个组合包交叉核对逐位通过）、`q`（Method A 的变体：对极缓存、+E 训练选项、5 个配置）、`r`（带深度损失的训练改正深度图单位，规则 23.21）、**`s`**（`wp4v4p_bundle_20261223s`：Method B 换成 `e1h`、分析组换成 `e1hqs`，规则 23.25；2026-12-23 19:57 起的队列都用 s）。修正本身（B3s、C1g）的代码从 j 起没有变，单元测试 38 项。
- **队列顺序**：1b 到 H+E 为止按配置依次训练（外部对照 → Method A → H+Depth+E → A+D → Frozen+D → H+E，每种配置两个场景、三个种子连着训，`v23_spec.CONFIG_MAJOR`）；从 12-24 上午起按 `v23_spec.STAGES` 分段（规则 23.27）：robust → combined → exposure → levels → followup → a_levels → ablation → show → a_variants → schedules → robust_plain，报告正文要用的在前。每一段训完就打分。

## 7. 流程、沙箱和代码位置

第四轮的代码是在第三轮代码包 bundle d（[`../wp4-v3-direct/code/wp4v3_bundle_20261216d/`](../wp4-v3-direct/code/wp4v3_bundle_20261216d/)）上叠加改动。改动放在 [`code/overlay/`](code/overlay/)，由 [`code/build_bundle.sh`](code/build_bundle.sh) 组装成只读的 bundle（带 sha256 清单），放到 WSL 的 `~/wp4v4p/code/<名字>`。B3s 之前的全部运行都用 `wp4v4p_bundle_20261220e`；B3s 用 `wp4v4p_bundle_20261221f`（= e 加上 `splitprior.py`、模式 `b3s`、方法 `b3s_plain`，其余代码相同）。

| 阶段 | 做什么 | 代码 |
|---|---|---|
| P-gen | 帧池、N 包（来自 WP2 条件文件夹）、Y 包（来自解算输出）、包检查 | `robust3dgs/v3/package.py`（`pool`、`cell`、`ypkg`、`verify`） |
| P-solve | 匹配缓存、回环缓存、位姿解算，在 bwrap 沙箱里运行，strace 记录文件访问 | `robust3dgs/v3/psolve.py`（`match`、`loopmatch`、`solve`）；B3、E1、B3s 实际调用 `robust3dgs/v4p/solve_v4p.py` |
| P-map | 检查包，在沙箱里训练 splatfacto，写 `run_meta.json` | `robust3dgs/v3/train_v3.py` |
| P-score | 宿主侧在验证视角上渲染并打分：N（中性曝光）和额外曝光分数 I、S、I−inj | `robust3dgs/v3/score_v3.py run --split val [--extra-exposure]` |
| 访问检查 | 按挂载清单逐条检查 strace 日志，失败即不通过；本机特有的两处放宽见 HANDOFF.md 的 Decisions 4 | `robust3dgs/v3/check_access.py`、`sandbox_v3.py` |

overlay 里的文件：

- `robust3dgs/v4p/`：第四轮新增（`edges.py`、`backend.py`、`fastpg.py`、`geom.py`、`solve_v4p.py`；B3s 的 `splitprior.py`）；前五个与 CPU 阶段脚本逐项对照过（`code/checks/check_v4p_port.py`），`splitprior.py` 的输出与初筛脚本逐位对照（`code/formal_b3s_k45.py cpucheck`）。
- `robust3dgs/v3/`：对第三轮的改动，包括曝光和模糊条件的打包、b3 / e1 / b3s 解算模式、额外曝光打分、沙箱适配本机。
- `formal_v4p/`：环境变量 `env.sh` 和试点驱动 `pilot.py`。
- `tests/test_v4p_units.py`（31 项）和更新后的 `tests/test_v3_newproto.py`。

运行驱动（都在 `code/` 下，WSL 里执行）：

| 脚本 | 用途 |
|---|---|
| `make_conditions.sh`、`make_conditions_formal.sh` | 用 WP2 生成器生成条件（k3 和 k4、k5） |
| `prep_caches.sh` | 建只读的 gsplat 编译缓存和 torch hub 缓存 |
| `run_pilot.sh <bundle> <命令>` | 试点：`packages`、`probes`、`caches`、`solves`、`cpucheck`、`ypkgs`、`run P1…`、`decide P1…` |
| `formal_train_baseline.sh` | k4、k5 的 N 包和基线 X 训练（不打分） |
| `formal_prep_k45.sh` + `.py` | k4、k5 的 B3、Robust 解算、CPU 确认、Y 包，B3、Robust、Frozen 训练（不打分） |
| `formal_prep_e1_k45.sh` + `.py` | E1：回环缓存、解算（`SOLVE_JOBS` 个并行）、Y 包、训练（`GPU_JOBS`，**建议 1**，两个并行实测更慢） |
| `formal_b3s_k45.sh` + `.py` | B3s：32 格解算、第 16 节的训练前检查、Y 包、12 次串行训练（不打分） |
| `score_k45.sh` + `.py` | 按冻结的第 11 节打分，生成中期表 `~/wp4v4p/outputs/formal/interim_k45.md`（含 B3s 的比较） |
| `collect_*.sh` | 把小记录文件拷进仓库 `outputs/` |
| `keep_awake.ps1` | Windows 端：跑 GPU 期间请求不睡眠，停止文件出现后退出 |

## 8. 数据和输出路径

| 内容 | 位置 |
|---|---|
| WP2 条件（输入） | WSL `~/wp2_local/data/<scene>/{conditions,v4p}/<cell>/`，`<scene>` = `fr1_desk` 或 `fr3_long_office_household`；生成器副本 `~/wp2_local/scripts_v4p`（conda 环境 `wp2-replica-cpu`）；Windows 原始副本 `F:\ETH\Vision Algorithm\WP2\vamr_scripts\wp2v2_for_wp4\` |
| 帧池 | `~/wp4v4p/data/pkg/<fr1\|fr3>/frames_train/`（干净 RGB 和配准深度）、`frames_train__<cell>/`（曝光、模糊条件的退化 RGB） |
| 训练包 | N 包 `~/wp4v4p/data/pkg/<fr1\|fr3>/<cell>/{train,score}/`（`score/` 只给打分用）；Y 包 `~/wp4v4p/data/pkg/<fr1\|fr3>/<traj 名>/` |
| 缓存 | `~/wp4v4p/outputs/match_cache_v3/<key>/`、`~/wp4v4p/outputs/loop_cache_v4p/<key>/`；只读编译缓存 `~/wp4v4p/.torch_extensions`、`.torch_hub` |
| 解算输出 | `~/wp4v4p/outputs/<fr1\|fr3>/traj/<traj 名>/`：`Y.npz`、`solve_record.json`（抖动判断、分支、ω、Y 是否等于 X）、`edges_v4p.npz`、`sparse_pc_Y.ply`、`cost.json`、`psolve_meta.json`、`access/` |
| 训练输出 | `~/wp4v4p/outputs/<fr1\|fr3>/runs/<run 名>/`：`run_meta.json`、`cost.json`、`record_check.json`、`access/`、`slim.ckpt`；打分后多出 `eval_v3/`（`val_summary.json` 等） |
| 日志和汇总 | `~/wp4v4p/outputs/pilot/`（试点）、`~/wp4v4p/outputs/formal/`（正式：日志、CPU 确认、中期表、驱动副本） |
| 完整实验的逐次记录（仓库里） | `outputs/final_v23/{runs,solve,logs}/`，说明见 [`outputs/final_v23/README.md`](outputs/final_v23/README.md)；`code/collect_final_v23.py` 从 `~/wp4v4p/outputs/` 拷来，`code/checks/check_collected_v23.py` 用它们把结果表重新算一遍 |
| 仓库里的其他小记录 | `outputs/gpu_pilot/`、`outputs/formal_baseline/`、`outputs/formal_prep_k45/`、`outputs/formal_interim/`、`outputs/checks/`、`outputs/expo_diag/`、`outputs/cost_summary.md` |

命名规则：

- **cell**（条件）= WP2 条件文件夹名。和种子有关的带 `_k<k>`，例如 `fr1_pose_rot_7p34deg_k4`、`fr3_exposure_1p19ev_k5`；与种子无关的不带，例如 `fr1_clean`、`fr1_drift_scale_1p62pct`、`fr1_drift_yaw_0p165degpm`、`fr1_blur_0p032s`。
- **traj 名** = `<cell>_k<k>_<mode>`，例如 `fr1_clean_k4_e1`、`fr3_pose_trans_12p6cm_k5_b3`（已带 `_k<k>` 的 cell 不重复）。
- **run 名** = `<cell 或 traj 名>_<method>`，例如 `fr1_clean_k4_plain`、`fr1_pose_rot_7p34deg_k4_b3_plain`、`fr3_clean_k5_frozen`。

| 条件 | fr1 | fr3 |
|---|---|---|
| Clean | `v4p/fr1_clean` | `v4p/fr3_clean` |
| Rotation L5 | `v4p/fr1_pose_rot_7p34deg_k<k>` | `v4p/fr3_pose_rot_4p44deg_k<k>` |
| Translation L5 | `v4p/fr1_pose_trans_7p46cm_k<k>` | `v4p/fr3_pose_trans_12p6cm_k<k>` |
| Mixed（2° + 3 cm） | `v4p/fr1_pose_rot_2deg__pose_trans_3cm_k<k>` | `v4p/fr3_pose_rot_2deg__pose_trans_3cm_k<k>` |
| Scale L4 | `v4p/fr1_drift_scale_1p62pct` | `v4p/fr3_drift_scale_1p15pct` |
| Yaw L4 | `conditions/fr1_drift_yaw_0p165degpm` | `v4p/fr3_drift_yaw_0p0981degpm` |
| Exposure L5 | `v4p/fr1_exposure_1p27ev_k<k>` | `v4p/fr3_exposure_1p19ev_k<k>` |
| Blur（32 ms） | `conditions/fr1_blur_0p032s` | `v4p/fr3_blur_0p0321s` |

注意：曝光档位是对数增益（log2）的**标准差**，每帧独立地从正态分布抽取，不是均匀分布。

## 9. 怎么跑

环境：WSL Ubuntu（用户 `devcontainers`），conda 环境 `r3dgs-sfw`（Python 3.11、torch 2.13 + cu129、gsplat 1.4.0、nerfstudio 1.1.5），已装 `bwrap`、`strace`。从 Windows 调用时把命令写进脚本文件，再用 `wsl.exe -d Ubuntu -u devcontainers -- bash <脚本>` 执行（PowerShell 会改写复杂的引号）。

```bash
# 组装 bundle（第三轮 bundle d + overlay），只读，带清单
bash code/build_bundle.sh wp4v4p_bundle_20261220e
# 单元测试（在 bundle 的 Towards_Robuster_3DGS 目录里；不要写成 python -m unittest tests.test_v4p_units：
# conda 环境里另有一个叫 tests 的包，会把它遮住）
python tests/test_v4p_units.py
# k4/k5：基线 X → B3、Robust、Frozen → E1（都只训练、不打分），然后按冻结规则打分
bash code/formal_train_baseline.sh wp4v4p_bundle_20261220e [停止文件]
bash code/formal_prep_k45.sh       wp4v4p_bundle_20261220e [停止文件] [起始步骤]
GPU_JOBS=1 bash code/formal_prep_e1_k45.sh wp4v4p_bundle_20261220e [停止文件] [起始步骤]
bash code/score_k45.sh             wp4v4p_bundle_20261220e score table
# B3s（第 16 节）：新 bundle，解算 → 检查 → Y 包 → 串行训练，然后打分
bash code/build_bundle.sh wp4v4p_bundle_20261221f
bash code/formal_b3s_k45.sh        wp4v4p_bundle_20261221f [停止文件] [起始步骤]
bash code/score_k45.sh             wp4v4p_bundle_20261221f score table
```

完整实验（规则第 23 节）：

```bash
# 一段的 CPU 准备（条件、N 包、缓存，然后解算、逐格检查、Y 包），再开 GPU 队列；中期打分
bash code/run_final_prep.sh wp4v4p_bundle_20261223s 1c
bash code/final_v23.sh wp4v4p_bundle_20261223s train --stages combined        # 段的定义见 code/v23_spec.py 的 STAGES
bash code/final_v23.sh wp4v4p_bundle_20261223s status
bash code/score_v23.sh wp4v4p_bundle_20261223s score --subs 1a
bash code/score_v23.sh wp4v4p_bundle_20261223s table
# 打完分后：把结果表用到的每个 run 的记录拷进仓库，再只用仓库里的文件把表重新算一遍
python code/collect_final_v23.py && python code/checks/check_collected_v23.py
```

每个驱动都会跳过已经完成且检查通过的输出，在第一个失败处停下。驱动先拷一份到 `~/wp4v4p/outputs/formal/driver/` 再运行，sha256 记在 `commands.log` 里。

## 10. 当前结果

### 10.1 完整实验（到 2026-12-25 04:20；k4、k5、k6，验证集，带增益的配置用 P，中位数，fr1 / fr3，dB）

| 条件 | Frozen − Clean | B − Frozen（配对差的中位数） | B − Clean | 判定 |
|---|---|---|---|---|
| 旋转抖动 L5 | −9.74 / −9.40 | +3.69 / +4.64 | −6.04 / −4.29 | 成立，k6 同向 |
| 平移抖动 L5 | −7.14 / −8.47 | +3.23 / +4.16 | −3.91 / −4.58 | 成立，k6 同向 |
| 混合抖动 L5（同档） | −10.77 / −10.17 | +4.44 / +4.35 | −6.33 / −6.04 | 成立，k6 同向 |
| 航向漂移 L4 / L5（旧 B） | −3.71 / −5.42，−8.93 / −9.85 | +3.40 / +4.40，+8.70 / +8.50 | −0.29 / −0.99，−0.23 / −1.35 | 成立，k6 同向 |
| 平移漂移 L4 / L5（旧 B） | −5.84 / −6.39，−10.22 / −10.67 | +0.89 / 0.00，+0.67 / +0.09 | −5.00 / −6.39，−9.56 / −10.28 | 保持（L4 是 23.25 换判断之后的数；之前 +0.90 / +0.57，成立） |
| Clean、曝光 L5、模糊 L6 | – | 0（B 原样返回输入） | – | 保持 |
| 曝光 L5：Frozen（增益，P）− plain（N） | | +1.15 / +1.87 | | 成立，k6 同向（Clean 上 +0.20 / +0.18，保持；L3、L4 等 Frozen） |
| 模糊 L6：Frozen − Clean Frozen | | +0.13 / +0.15 | | 不需要修正 |

组合条件（1c；差 = 组合上的 B − Frozen 减去只有这种位姿误差时的 B − Frozen，逐种子配对；位姿误差和说明见 [`README.md`](README.md)）：

| 条件 | B − Frozen | 差 | 判定 |
|---|---|---|---|
| 混合 L5 + 曝光 L5 / + 模糊 L6 | +3.97 / +4.72，+4.34 / +4.37 | +0.07 / +0.20，+0.02 / −0.04 | 都成立，k6 同向 |
| 航向漂移 L5 + 曝光 L5 / + 模糊 L6 | +7.63 / +7.49，+8.73 / +8.65 | −1.03 / −1.10，+0.02 / +0.15 | 都成立，k6 同向 |
| 混合 L5 + 航向漂移 L5 / + 平移漂移 L5 | +1.78 / +0.99，+0.75 / +0.42 | 只修抖动，漂移留下 | 成立，k6 同向；保持 |
| 旋转 L5 + 平移 L3 / 旋转 L3 + 平移 L5 | +3.80 / +4.54，+3.06 / +4.01 | 0.00 / 0.00，−0.04 / −0.14 | 都成立，k6 同向 |

曝光修正自己的增益（Frozen − plain）在组合上：混合 L5 + 曝光 L5 +0.60 / +0.91，航向漂移 L5 + 曝光 L5 +0.12 / +0.32；与只有曝光时逐种子配对，少 0.43 / 0.61 和 0.97 / 1.55 dB。
"不放大"（规则 23.7 第 6 条）只有航向漂移加模糊通过，另外三个组合补 L3、L4（规则 23.18）。

B 减其他方法（同一批种子和条件；"成立"和"保持"按规则 23.7）：

| B 减 | Clean | 旋转抖动 L5 | 平移抖动 L5 | 混合抖动 L5 | 判定 |
|---|---|---|---|---|---|
| Method A（H，`nf`） | +5.96 / +5.51 | +3.27 / +3.53 | +3.85 / +3.20 | +3.25 / +3.86 | 都成立，k6 同向 |
| H+Depth（`nf_depth`） | +5.58 / +6.39 | +1.85 / +4.14 | +3.12 / +3.39 | +2.23 / +2.77 | 都成立，k6 同向 |
| H+Depth+E（`nf_depth_e`） | +5.17 / +6.41 | +1.85 / +3.83 | +2.89 / +3.55 | +2.08 / +2.28 | 都成立，k6 同向 |
| ORB-SLAM3（`ext`） | +9.33 / +4.34 | +3.28 / −0.14 | +5.36 / +0.69 | +2.83 / −1.13 | Clean 成立，旋转、平移保持，混合未定 |
| Robust（`robust`） | +4.10 / +3.28 | +0.02 / −0.28 | +0.61 / +0.92 | −0.04 / −0.09 | Clean 成立，k6 同向；平移、混合保持，旋转未定，k6 都不同向 |

深度损失（规则 23.7 第 3 条；权重 0.2，不调）：

| 比较 | Clean | 旋转抖动 L5 | 平移抖动 L5 | 混合抖动 L5 | 判定 |
|---|---|---|---|---|---|
| Frozen+Depth − Frozen：位姿不动，只加深度损失 | +0.05 / +0.06 | +0.82 / +1.61 | +0.24 / +0.82 | +1.39 / +1.47 | 旋转、混合成立；Clean、平移保持 |
| H+Depth − H：优化位姿时加深度损失 | +0.35 / −0.76 | +1.25 / −0.62 | +0.77 / −0.19 | +1.01 / +1.09 | 混合成立；平移保持；Clean、旋转未定 |
| H+Depth − Frozen+Depth：都加深度损失，只差优化位姿 | −5.62 / −6.50 | +1.00 / −0.33 | −0.13 / −0.06 | +0.79 / −0.26 | Clean 反向成立；平移保持；旋转、混合未定 |

对极损失和两种损失的交互（规则 23.16，只报告；对极损失的权重沿用第二轮）：

| 比较 | Clean | 旋转抖动 L5 | 平移抖动 L5 | 混合抖动 L5 | 三个种子同号的格子 |
|---|---|---|---|---|---|
| H+E − H：只加对极损失 | +0.22 / +0.05 | +0.04 / −0.18 | −0.01 / +0.14 | +0.26 / +0.35 | 0 / 8 |
| H+Depth+E − H+Depth：已有深度损失，再加对极损失 | +0.44 / −0.24 | +0.03 / +0.20 | +0.08 / −0.12 | +0.15 / +0.18 | 3 / 8 |
| H+Depth+E − H+E：已有对极损失，再加深度损失 | +0.65 / −0.96 | +1.37 / −0.24 | +0.53 / −0.04 | +1.37 / +1.03 | 6 / 8 |
| 交互：上一行减去 H+Depth − H（逐种子配对） | +0.27 / −0.08 | +0.09 / +0.38 | −0.03 / −0.16 | −0.15 / −0.05 | 2 / 8 |

完整表（逐 run 的 P、N、SSIM、LPIPS、深度 MAE、三种轨迹误差，以及优化评测位姿之后的分数）：[`outputs/final_v23/final_v23.md`](outputs/final_v23/final_v23.md)。

### 10.2 试点阶段（k4、k5 两个种子的平均，验证集，N 分数，fr1 / fr3）

| 比较 | 条件 | Δ（dB） |
|---|---|---|
| B3 − X | Rotation L5 / Translation L5 / Mixed | +4.04 / +5.01，+2.60 / +3.14，+1.13 / +2.85 |
| B3 − Robust | 同上 | +0.12 / +0.04，+0.19 / −0.01，+0.17 / +0.32 |
| B3 − Robust | Clean（第 12 节；B3 在这里就是 X） | +4.00 / +3.09（Robust 把本来准确的位姿按图像改了） |
| X 的退化损失 | Scale L4 / Yaw L4 / Exposure L5 / Blur | −5.44 / −5.96，−3.62 / −5.28，−2.25 / −3.87，+0.11 / +0.13 |
| E1 − X | Clean / Exposure L5 / Blur / Scale L4 / Yaw L4 | −0.34 / −0.95，−0.03 / −0.54，−0.03 / −0.86，−0.13 / +0.17，+3.33 / +4.18 |
| E1-dz − X | Clean、Exposure、Scale、Blur / Yaw L4 | 0 / +3.33 / +4.18（收回 Yaw 损失的 92% / 79%） |
| Frozen − X（N 分数） | Clean / Exposure L5 | −1.68 / −1.75，+0.55 / +1.75 |
| Frozen-P − X-N（第 15 节，事后） | Clean / Exposure L5 | +0.18 / +0.18，+0.97 / +2.28（收回曝光损失的 43% / 59%；8 个配对全正） |
| B3s − B3（第 16 节，事后） | Rotation L5 / Translation L5 / Mixed | −0.00 / −0.48，+0.66 / +0.94，+1.25 / +0.01（不替换 B3，§3b） |
| B3s − X（事后） | 同上 | +4.04 / +4.53，+3.26 / +4.08，+2.38 / +2.86（修回 41 / 51 %、46 / 49 %、42 / 44 %；B3 为 41 / 56、37 / 38、20 / 44 %） |

完整表：[`outputs/formal_interim/interim_k45.md`](outputs/formal_interim/interim_k45.md)。计算代价：[`outputs/cost_summary.md`](outputs/cost_summary.md)（B3 每条轨迹约 30 s CPU，训练约 6.5 分钟，显存约 1.1 GB）。

## 11. 还没实现、但有希望的方向

- **真实里程计的漂移**（规则 23.29，2026-12-24）：Method B 的漂移模型是恒定的漂移率，跟不上真实里程计（17 段录像剩 22.9 cm、8.7° 的中位误差；相信相邻输入位姿的标准位姿图剩 9.8 cm、2.6°）。
  漂移改由标准位姿图修、修不修仍由留出的回环决定，已在轨迹上试过（规则 23.30）：准确位姿 51 / 51 原样返回，里程计没有变差，但按原办法定的 80 % 门槛只接受了约一半，17 段里 9 段改善，剩 16.7 cm、5.5°。
  准确位姿的 η 最高 54.5 %，多数里程计在 66.7 % 以上，门槛有调整的余地；这是看过结果才知道的，要换没看过的录像再检验。
  另外，解算里的旋转对数（`fastpg.so3_log`）在相对旋转与 180° 相差不到 1e-4 rad 时报错；`scripts/real_odometry.py` 的 `half_turns()` 补了这种情况，代码包没有改。
  **2026-12-25 接着做了（规则 23.31 到 23.38，`scripts/real_errors_v5.py`）**：Method B 之后让每个相机自己动，之前去掉离谱的单张，并先由图像决定能不能用。在 41 段满足条件的录像上，有明显漂移的 RGB-D 里程计 35 / 35 段改善，准确位姿都原样返回；五次盲测里最后一次（Replica 6 段）全部通过；GPU 小检查见 README。同一天又做了第六版（规则 23.40），拿掉了事先知道的漂移形式；检验的四条标准全部成立，用户 23:56 定为新的 Method B。
- **尺度漂移**：同时估尺度和旋转的版本（CPU 阶段的 B4）在 fr3 上有效、在 fr1 上不行，卡在 fr1 那约 1.5% 的尺度差上。诊断已做完（[`outputs/floor_diag/`](outputs/floor_diag/)）：WP2 的预处理没问题，公开的标定修正也消不掉这个差；深度比彩色早约 21 ms 只解释约 10%，其余在参考轨迹自身标称精度的量级。
- **锁住地图修位姿再重建**：预计只有 +0.1–0.5 dB，暂不做。见 [`reports/先修位姿联合优化还是交替.md`](../../reports/先修位姿联合优化还是交替.md)。
- **运动连续性约束和机器人数据集**：调研过；机器人数据集 pioneer_slam3 已下载检查（见 [`../../research_notes/机器人数据集可行性/`](../../research_notes/机器人数据集可行性/)），按用户 2026-12-21 的决定暂缓。

## 12. 相关文件

- [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md)：判定规则（第 1–6、8、9、11–16 节；第 13–16 节是事后补充，都在运行之前写定）和结果（第 7、10 节）。
- [`EXPERIMENTS.md`](EXPERIMENTS.md)：每一步的记录（只追加）。
- [`FINAL_EXPERIMENT_OVERVIEW.md`](FINAL_EXPERIMENT_OVERVIEW.md)：完整实验一览（场景、种子、档位、33 种条件、配置、判定、顺序）。
- [`outputs/ext_v23/`](outputs/ext_v23/README.md)：外部流程（ORB-SLAM3）每次运行的记录和覆盖率。
- [`outputs/final_v23/`](outputs/final_v23/final_v23.md)：完整实验的中期表（验证集）。
- [`outputs/checks/combo_pkg_check_v23.json`](outputs/checks/combo_pkg_check_v23.json)：24 个位姿 × 光度组合包的交叉核对。
- [`HANDOFF.md`](HANDOFF.md)：当前状态、自行做的决定、待定问题、环境和踩过的坑。
- [`../../reports/`](../../reports/)：调研报告；对应笔记在 [`../../research_notes/`](../../research_notes/)。
