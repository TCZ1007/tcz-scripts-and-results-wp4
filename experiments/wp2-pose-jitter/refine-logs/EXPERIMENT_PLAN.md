# Experiment Plan — WP2：WP1 B0 基线上的逐帧训练位姿扰动（jitter）

**Problem**：在 WP1 B0（TUM RGB-D `fr3/long_office_household`，217 训练 / 32 测试帧，仅 RGB 的 Nerfstudio v1.1.5 `splatfacto`，gsplat 1.4.0）上，只给**训练**相机位姿加可复现的零均值逐帧随机扰动，分旋转族（相机中心不变）和平移族（朝向不变），逐步加大扰动，测量在不变的测试位姿上 PSNR / SSIM / depth L1（及 WP1 其他指标、有效深度比例、代价）如何变化。
**性质**：WP1 B0 上的受控退化**分析研究**，不是新方法。没有方法 claim、不调超参数、不做消融、不做训练 seed 重复（训练 seed 固定为 B0 的 `machine.seed=42`）；"重复" = 同一档位的独立噪声抽样。
**Date**：2026-12-01（s02，编排步骤，计划由编排者审核放行，见 DECISIONS O1）
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)、[../CLAUDE.md](../CLAUDE.md)、[../PROGRESS_LOG.md](../PROGRESS_LOG.md)（s01 源码事实 B1–B5）、[DECISIONS.md](DECISIONS.md)（O1–O5、S00-1、S01-1）、[../ref/example_main_figure.jpg](../ref/example_main_figure.jpg)、WP1 的 [计划](../../wp1-tum-baseline/refine-logs/EXPERIMENT_PLAN.md) 与 [结果](../../wp1-tum-baseline/refine-logs/EXPERIMENT_RESULTS.md)、远程 `wp1/scripts/`、`wp1/logs/train/B0_A/`（只读）。
**冻结时间**：本计划所有数值、规则和阈值都在**看到任何 WP2 数据之前**定下（WP2 至今没有生成任何扰动数据，也没有训练任何模型）。改动按 §14 走计划修订。

**本节用到的 WP1 事实（2026-12-01 只读查询远程 WP1 文件得到，非 WP2 数据）**：
- 选中帧（3 Hz）相邻两帧的相机中心距离：中位数 9.0 cm（p5 3.2 cm，p95 13.6 cm，最大 15.4 cm）；相邻帧相对旋转角：中位数 3.6°（p5 1.2°，p95 8.1°，最大 12.8°）。来源 `wp1/data/tum_ns/fr3_long_office_household_s10/transforms.json`（249 帧按文件名即时间排序）。
- 每个测试帧到最近训练帧的中心距：中位数 8.3 cm（最大 12.8 cm），相对旋转中位数 3.8°。
- 相机中心包围盒尺寸 5.12 × 4.89 × 0.54 m。
- B0 测试帧 GT 有效深度中位数（池化）1.632 m，帧均值表中位 1.68 m（`wp1/logs/train/B0_A/depth_metrics.json`；WP1 结果表 1.6795 m）。
- fr3 内参 fx 535.4、fy 539.2（WP1 计划 §3）。由此：1° 视线偏转 ≈ 535.4 × 0.01745 ≈ 9.3 px；在 1.68 m 深度处 1 cm 横向平移 ≈ 535.4 × 0.01 / 1.68 ≈ 3.2 px。
- B0 一个完整 run 694 s ≈ 11.6 min；只保留 train + ns_eval + render + metrics + depth_metrics 约 10.5 min（s01 B5，`wp1/logs/train/B0_A/stages.tsv`、`wrapper.log`）。

---

## 1. 要回答的问题与要测量的事实（代替 Claim Map）

本研究不预设结论。REQUIREMENTS §1 的三个问题落成下面可测量的量：

| ID | 问题 | 测量 / 最低证据 | 块 |
|----|------|----------------|----|
| Q1 | 3DGS 能容忍多大的训练位姿误差？ | 每族的"可容忍档位" ℓ_tol（§7.1 的冻结定义）；ΔPSNR、ΔSSIM、Δdepth L1 随档位的曲线（相对 E0） | E0、COARSE、DENSE |
| Q2 | 逐渐下降，还是存在明显恶化区间？ | 每族均值曲线上按 §7.2 的冻结规则判定"突降区间"或"平滑下降"；关键档位 3 次独立抽样的均值与最小–最大范围 | COARSE、DENSE |
| Q3 | 旋转与平移误差分别产生哪些渲染与结构伪影？ | 3 个固定测试视角（§9）在每个条件下的 RGB 渲染与深度误差图；逐视角指标；高斯数、有效深度像素比例 | 全部 run |
| F1 | 归一化固定后零扰动与 B0 一致 | E0 的数据解析检查（§3.3）通过；\|E0−B0\| 在 §4 的容差内 | E0 |
| F2 | 结论是否依赖干净初始化点云 | 4 个用扰动位姿重建点云的补测 run 与同噪声、干净点云 run 的差（§8） | INIT |

**明确不做的推断**：
- 不说"3DGS 对旋转比平移更敏感"之类的跨族比较，除非用 §2.4 的像素等效位移横轴并明确写出它是派生量；两族的原始单位不同（度 vs 厘米），不直接比。
- 3 次独立噪声抽样只给均值与最小–最大范围，不给置信区间或显著性；训练 seed 固定，所以抽样间差异混有训练本身的不确定性（E0 与 B0 / B0b 的差是这部分的参照，只有一个样本）。
- 深度指标是**与传感器深度的一致性**，不是真值几何误差；扰动会改变 alpha ≥ 0.5 的像素集合，所以各条件的 depth L1 是在不同的有效像素集合上算的（并列报告有效像素比例）。
- 只有一条序列、一种划分（A，插值）。结论只适用于这条序列和这种逐帧独立噪声；不外推到累积漂移、真实 SLAM 位姿误差或其他场景。
- 不做纠正方法（WP4），不开位姿优化，不做图像退化。

## 2. 噪声定义（冻结）

### 2.1 共同约定
- **只扰动 217 个训练帧**的位姿。32 个测试帧的位姿、全部 RGB、深度、内参、划分文件与 WP1 完全相同（§10 的 P01、P02）。
- **扰动施加的坐标**：在 TUM 原始世界系（动捕系，米）、在 OpenCV 相机约定的 c2w（`c2w_cv`，x 右 y 下 z 前，WP1 `tum_lib.py:41`、`:205-213`）上施加；之后 `c2w_gl = c2w_cv @ diag(1,−1,−1,1)`（WP1 计划 §3），再按 §3 左乘 `T_B0`。
- **分布**：逐帧独立、零均值、各向同性三维高斯：`z_i ~ N(0, I₃)`，i 为训练帧（按 WP1 `transforms.json` 的 `train_filenames` 顺序）。
- **横轴 = 名义 RMS 幅值** ℓ = √E[‖v_i‖²]（v_i 为第 i 帧的扰动向量：旋转为轴角向量、平移为中心位移；单位：旋转度、平移厘米）。每轴标准差 σ = ℓ / √3。由 χ₃ 分布：模长的期望中位数 ≈ 0.888 ℓ、均值 ≈ 0.921 ℓ。每个抽样另外报告**实测** RMS、中位数、p95、最大值（§2.5）。
- **不对样本去均值**。217 个样本的均值向量（约 σ/√217 ≈ 0.04 ℓ）不减去，作为诊断量记录（平移：世界系均值向量及其模长；旋转：把每帧相机系旋转向量转到世界系 `R_i r_i` 后的均值及其模长）。
- **随机数与 seed（公共随机数，CRN）**：`seed(family, draw) = 20261201 + 100000·f + draw`，f = 1（旋转）、2（平移），draw ∈ {0,1,2}；`z = numpy.random.default_rng(seed).standard_normal((217, 3))`（float64）。同一族、同一 draw 在所有档位上用同一个 z，只按 ℓ 缩放。于是噪声完全由 (family, level, draw) 决定：`noise = (ℓ/√3)·z(family, draw)`（旋转再换成弧度）。理由与没选的选项见 DECISIONS S02-2。
- **噪声文件**：每个条件写 `noise.npz`（`family`、`level`、`unit`、`draw`、`seed`、`sigma_per_axis`、`train_filenames`、`z`（217×3）、`vec`（217×3，旋转为弧度轴角、平移为米）、`c2w_cv_clean`、`c2w_cv_pert`（217×4×4））和 `noise_stats.json`（§2.5），sha256 写进该条件的 `CONDITION_MANIFEST.json`。

### 2.2 旋转族（相机中心不变，只改朝向）
- `r_i = (ℓ_rad/√3)·z_i`，ℓ_rad = ℓ_deg·π/180；`R_cv,i' = R_cv,i · Exp([r_i]×)`（**相机系右乘**，OpenCV 相机轴），`C_i' = C_i`（相机中心不变）。Exp 用 Rodrigues 公式（float64）。
- 等价性记录：右乘相机系与左乘世界系对各向同性分布等价（`R·Exp(r) = Exp(R r)·R`，`R r` 仍各向同性）；OpenCV 与 OpenGL 相机轴差 `F = diag(1,−1,−1)`，`F r` 与 r 同分布。所以选哪个约定不改变分布，只改变 z 到具体扰动的映射；选定 OpenCV 相机系右乘并记录（s01 发现 5）。
- 每帧扰动角 = ‖r_i‖（弧度→度）。生成时断言所有 ‖r_i‖ < π（8° 档的最大值远小于此，只防实现错误）。

### 2.3 平移族（朝向不变，只移相机中心）
- `t_i = (ℓ_m/√3)·z_i`，ℓ_m = ℓ_cm/100；`C_i' = C_i + t_i`（**世界系**，米），`R_i' = R_i`。
- 世界系与相机系的各向同性平移同分布（同 §2.2 理由），选世界系因为它与位姿文件的单位、`T_B0` 的作用顺序直接对应。`T_B0` 是刚体变换，平移长度在 `T_B0` 后不变；之后的 dataparser scale 0.3719864… 把米换成场景单位（所有条件相同）。

### 2.4 派生横轴：像素等效位移 d_px（辅助，只作第二横轴，定义冻结）
对每个条件（每个抽样），在训练帧 i 上：取该帧传感器深度（PNG 值 / 5000 = 米），像素步长 8（像素整数坐标 (u, v) = (8a, 8b)，从 (0,0) 起，不加 0.5），GT 在 [0.1, 5.0] m；用 fr3 内参（针孔，无畸变）和**干净**位姿 `c2w_cv_clean` 反投影到世界点 X；再用**扰动后**位姿 `c2w_cv_pert` 投影回该帧图像 u' = π(K, (c2w_cv_pert)⁻¹ X)（OpenCV 约定）；位移 = ‖u' − u‖（像素）。投影后深度 ≤ 0.1 m 的点剔除并计数；投影落在图像外但深度 > 0.1 m 的点**保留**（位移照算）。帧内取均值，再对 217 帧取均值 = `d_px_mean`；同时记录帧内中位数的帧均值 `d_px_median`。含义：训练时，模型认为该像素观测的光线相对真实光线在图像上偏了多少像素。它只依赖噪声、干净位姿、训练帧深度和内参，不依赖任何训练结果。用途：在一张辅助图上把两族画在同一横轴上（DECISIONS O5 备选 a）；主图仍是每族一个面板、各用原始单位。

### 2.5 实测扰动统计（每个抽样写进 `noise_stats.json`）
名义 ℓ、σ、seed；实测 RMS、均值、中位数、p95、最大值（旋转：度；平移：厘米；另给平移各轴的 RMS）；均值向量及其模长（§2.1）；`d_px_mean`、`d_px_median`、被剔除点数；由扰动后位姿重算的每帧角度/位移与 `vec` 的一致性误差（P05）。

## 3. 归一化（冻结：采用 S01-1 方案 A）

### 3.1 做法
- `T_B0` = WP1 B0 `wp1/logs/train/B0_A/dataparser_transforms.json` 的 3×4 `transform`（补成 4×4），scale_B0 = 0.3719864320820986。
- WP2 每个条件的 `transforms.json`：从 WP1 `transforms.json` 复制全部键；每帧 `transform_matrix` 写成 `T_B0 · c2w_gl`（训练帧用扰动后的 c2w_gl，测试帧用 WP1 原值）。矩阵乘法用 float32 torch，与 nerfstudio 在 `nerfstudio_dataparser.py` 中对位姿施加 `transform_matrix` 的方式相同（s03 实现时以 E0 数据解析检查为准，不以"相同方式"的说法为准）；加 `"applied_transform": T_B0`（3×4）；`ply_file_path` 指向本条件目录里的 PLY。
- PLY：WP1 `init_points_A.ply` 的点乘 `T_B0`（同样 float32），颜色原样（主实验）；INIT 补测用 §8 的扰动点云，同样乘 `T_B0`。
- `rgb`、`depth` 两个软链接指向 WP1 原始数据目录（与 WP1 派生目录的软链接目标相同），不复制、不改动。
- 训练参数在 B0 的基础上只加 4 个 dataparser 选项：`--orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.3719864320820986`。其余与 B0 完全相同（`--depth-unit-scale-factor 0.0002 --downscale-factor 1`，splatfacto 全默认，30k 步，seed 42，camera optimizer off，`--vis tensorboard --timestamp run`）。

### 3.2 选择理由（与 S01-1 相同，s02 确认）
方案 A 让每个条件的 `dataparser_transforms.json` = (T_B0, scale_B0)，测试相机在场景坐标里与 B0 一致；WP1 评测链用 dataparser scale 把深度换回米的逻辑不用改；splatfacto 在场景单位里的绝对阈值（致密化/剪枝）对应同一个米制尺度。nerfstudio 默认用全部 249 帧（含测试帧）计算定向/居中/尺度（s01 B1），不固定就会让扰动同时移动测试相机和尺度。没选：方案 B（评测深度会差 1/0.372 倍，要改评测）、C（训练路径上的插件代码，违反 O2 的无插件 env）、D（违反 O4）。见 DECISIONS S02-1。

### 3.3 E0 数据解析检查（CPU，`P06`；s03 离线完成，s04 在 E0 训练前再跑一次）
在 `nerfstudio_wp2` 中用 B0 的 dataparser 参数实例化 WP1 数据（参照 B0），用方案 A 参数实例化 E0 数据，各调 `get_dataparser_outputs("train")` 和 `("test")`，`</dev/null`：

| 项 | 通过条件 |
|---|---|
| `dataparser_scale` | E0 = B0 = 0.3719864320820986（`==`，逐位相同） |
| `dataparser_transform` | E0 与 B0 每个元素绝对差 ≤ 1e-6 |
| 训练、测试相机 `camera_to_worlds` | 名单与顺序相同；每个元素绝对差 ≤ 1e-6（场景单位；相机中心在场景中 ≲ 2 单位，float32 的 ulp ≈ 1e-7–2.4e-7，1e-6 约 4–10 ulp） |
| 内参、尺寸、畸变 | 逐值相同（`==`） |
| `points3D_xyz` | 点数相同；每个元素绝对差 ≤ 1e-6；`points3D_rgb` 逐值相同 |
| 深度文件名、`depth_unit_scale_factor` | 相同；2e-4 |
| 记录 | 每项的最大绝对差（是否逐位相同单独记录） |

**负对照（s03 离线，必须被检出）**：(n1) scale-factor 写成 1.0；(n2) 一个测试帧位姿平移 1e-4 m；(n3) `--auto-scale-poses` 留默认 True（T_B0 之后相机中心最大模长约 1/0.372 ≈ 2.7 m ≠ 1，会再缩放，不是幂等的）；(n4) 条件数据不乘 `T_B0`（原始世界系位姿）而 dataparser 参数照方案 A。每个都必须使上表至少一项失败。（没用"`--orientation-method` 留默认 `up`"作负对照：对已按 B0 定向的位姿再做一次 `up` 可能近似幂等，检不出。）

**任一项不通过**：s04 不开始 E0 训练，停下报告（不放宽阈值）。

## 4. E0 与容差 ε（冻结）

- **E0** = 零扰动（`vec` 全 0），方案 A 机制，其余与 B0 相同，单次训练；跑**全部 WP1 阶段**（含 identity / small 两个对齐接口检查，C17）。
- **与 B0 比较的容差（全部满足才算通过）**：

| 指标（统一评测 / 深度，测试帧） | 容差 \|E0 − B0\| | 参照 WP1 一次重跑 ε（B0b−B0） |
|---|---|---|
| PSNR | ≤ 0.15 dB | −0.041 dB |
| SSIM | ≤ 0.003 | +0.0004 |
| LPIPS-VGG | ≤ 0.003 | −0.0004 |
| depth L1（帧均值） | ≤ 0.010 m | −0.0028 m |
| 有效深度像素比例（均值） | ≤ 0.005 | 0.0000 |

  只记录不设门：AbsRel、RMSE、δ<1.25、高斯数、训练时间、显存、逐视角 PSNR 差的范围。
- **理由**：WP1 只有一次同 seed 重跑（以及 truck 上的 −0.037 dB），PSNR、depth L1 的容差约为该差的 3.6–3.7 倍（0.15 / 0.041；0.010 / 0.0028）；SSIM、LPIPS 的重跑差只有 0.0004，取 0.003（约 7.5 倍）作为小数点后第三位的取整下限；有效像素比例的重跑差为 0，取 0.005 作为允许 alpha 屏蔽集合有少量变化的取整值。目的是给 GPU atomic 加法的非确定性留余量；同时远小于后面要分辨的效应（§7 的 0.5 / 1 / 3 dB 级别）。这个容差只用来判断"方案 A 机制没有改变基线"，不是噪声底或显著性阈值。没选：(a) 1× ε（单个样本，太紧，同 seed 重跑本身可能超过）；(b) 1 dB（太松，会放过归一化错误带来的小偏差）。见 DECISIONS S02-4。
- **E0 失败时**：停下，不开始粗扫描；在报告中给出所有差值和 P06 结果。不重跑 E0 来"凑"通过；不放宽容差。是否继续由编排者 / 用户决定，任何变更走 §14 计划修订。
- **后续比较的参照**：所有 Δ 指标都相对 **E0**（同一机制），B0 并列给出。

## 5. 档位（冻结）

### 5.1 粗扫描（COARSE，每族 6 档，单抽样 draw 0）

| 族 | 档位 ℓ（名义 RMS） | 像素量级（粗估，用文件开头的 WP1 事实） |
|---|---|---|
| 旋转 rot | 0.125°, 0.25°, 0.5°, 1°, 2°, 4° | 约 1.2 – 37 px |
| 平移 trn | 0.5, 1, 2, 4, 8, 16 cm | 1.68 m 处横向约 1.6 – 51 px（深度越近越大） |

- 每族按 2 倍等比，覆盖 6 个倍频程。起点：一档约 1–2 px 的位移，预期接近 E0（不排除已有可测差异，由 §5.2 处理）。终点：旋转 4° 约等于相邻训练帧之间的中位相对旋转（3.6°）、平移 16 cm 大于相邻帧中位基线（9.0 cm）和测试帧到最近训练帧的最大距离（12.8 cm），而 WP1 D04 负对照里 5° 的位姿误差已经让两帧点云错开 8–9 cm（中位数）——即终点处单帧位姿误差已与帧间运动同量级，预期"明显影响重建"。
- **延伸规则（冻结，每族最多一次）**：若某族最大粗档的 ΔPSNR（E0 − 该档）≤ 3 dB，追加一档 2ℓ_max（旋转 8°、平移 32 cm），单抽样；仍 ≤ 3 dB 就不再延伸，并如实报告"扫描范围内 ΔPSNR 未超过 3 dB"。
- 两族的档位名义上用像素量级对齐（旋转 0.125° ≈ 1.2 px；平移 0.5 cm 在 1.68 m ≈ 1.6 px），但只是起止范围的依据，不作为跨族比较的依据（跨族用 §2.4 的实测 d_px）。

### 5.2 加密档位的确定性选档规则（s06 由编排者按此执行并记录）
对每族分别，用粗扫描（含延伸档）的 draw 0 结果，ΔPSNR(ℓ) = PSNR(E0) − PSNR(ℓ)（统一评测）：
1. **L_lo** = 最大的粗档 ℓ，使得它和所有更小的粗档都满足 ΔPSNR < 0.5 dB。若最小粗档已 ≥ 0.5 dB，则 L_lo 不存在，取虚拟下端 L_lo' = 最小粗档 / 4（不运行）。
2. **L_hi** = 最小的粗档 ℓ，使得 ΔPSNR > 3 dB。若不存在（含延伸档），L_hi = 最大的已跑粗档，并记录"未达 3 dB"。
3. **加密档位**：候选位置按固定顺序 k = 1, 2, 3, 0.5, 3.5，ℓ_k = L_lo · (L_hi/L_lo)^(k/4)（L_lo 不存在时用 L_lo'），四舍五入到 3 位有效数字。按这个顺序逐个考察候选：若它与任一已跑粗档（含延伸档）或任一已接受的加密档 c 满足 |ℓ_k / c − 1| < 0.05（"冲突"，分母为已有档位 c），跳过；否则接受。接受满 3 个即停；候选用完仍不足 3 个就只用已接受的，不另补。
   - 特例：若**所有**粗档（含延伸档）都 ΔPSNR < 0.5 dB（即 L_lo = 最大粗档），没有过渡区：不设加密档位，只给最大粗档补 draw 1、2，并报告"扫描范围内 ΔPSNR 未达 0.5 dB"。按定义 L_lo 的 ΔPSNR < 0.5 dB、L_hi 的 > 3 dB，所以其余情况下 L_lo < L_hi，二者不会重合。
4. **重复**：每个加密档位跑 draw 0、1、2；**关键粗档** L_lo（存在时）和 L_hi 补跑 draw 1、2（draw 0 即粗扫描的 run；L_lo' 是虚拟的，不跑）。
5. 编排者在 `DECISIONS.md` 和 `PROGRESS_LOG.md` 记下：粗扫描 ΔPSNR 表、L_lo、L_hi、计算出的加密档位、取整/替换过程。规则本身不因结果改动。

示例（只说明算法，不是预测）：若旋转粗扫描 ΔPSNR 在 0.25° 为 0.3 dB、0.5° 为 1.2 dB、1° 为 3.5 dB，则 L_lo = 0.25°、L_hi = 1°，加密档位 = 0.354°, 0.5°（与粗档 0.5° 冲突 → 改用 k = 0.5 → 0.297°）, 0.707°。

**为什么是 0.5 dB 与 3 dB**：0.5 dB 约为 E0 容差（0.15 dB）的 3 倍，是"已可见下降"的下沿；3 dB 是"重建明显变差"的上沿（信号误差功率翻倍）；二者都是任意但固定的约定值，没有理论依据。没选：按固定档位（不看结果）加密——会把 9 个 run 浪费在平台区；按 PSNR 斜率最大的一段加密——单抽样下斜率噪声大。见 DECISIONS S02-5。

### 5.3 重复次数
关键区间 3 次独立噪声抽样（draw 0, 1, 2），训练 seed 固定 42。唯一例外：§6 预算规则的第 5 刀（只在前 4 刀之后仍 > 9 h 时）会去掉加密档位的 draw 2，此时这些档位 n = 2，结果文档要写明。不做训练 seed 重复（REQUIREMENTS §8，分析研究）。不在其他粗档上做重复。

## 6. 运行清单与预算（冻结，`EXPERIMENT_TRACKER.md` 逐行列出）

| 组 | Run | 个数 | 每个估时 | 小计 |
|---|---|---|---|---|
| E0 | `E0`（全部 WP1 阶段，含 C17） | 1 | 11.6 min | 11.6 min |
| COARSE | `rot_<ℓ>_d0` × 6、`trn_<ℓ>_d0` × 6 | 12 | 10.5 min | 126 min |
| COARSE 延伸（条件触发，上限） | `rot_8deg_d0`、`trn_32cm_d0` | ≤ 2 | 10.5 min | ≤ 21 min |
| DENSE | 每族 3 个加密档位 × 3 draw = 9，+ L_lo、L_hi 各 2 个补抽样 = 4；两族共 | ≤ 26 | 10.5 min | ≤ 273 min |
| INIT | 每族 2 个条件 × 扰动点云，各 1 抽样 | 4 | 10.5 min | 42 min |
| **合计（上限）** | | **≤ 45 run** | | **≤ 473.6 min ≈ 7.9 GPU 小时** |

- 估时来自 B0（s01 B5）。若按全部阶段 11.6 min/run 计，45 run 为 8.7 h，仍 ≤ 9 h；硬上限 50 run。
- **执行中的预算规则（冻结）**：s05 结束时用实测的平均每 run 时间重算剩余预算。若"已用 + 预计剩余" > 9 h：按顺序砍，直到 ≤ 9 h——(1) 先砍 L_lo 的 2 个补抽样（每族），(2) 再砍 L_hi 的 2 个补抽样，(3) 再把 INIT 降为每族 1 个条件（只保留 L_hi 档，砍掉 ℓ_tol 档）；(4) 再砍掉剩余的 INIT run；(5) 再砍加密档位的 draw 2（从旋转族最大的加密档开始，依次向小档、再到平移族）。砍完 (5) 仍 > 9 h：停下，报告编排者，不继续跑。每一刀记入 DECISIONS。任何时候"已用 + 预计剩余" > 18 h（约 2× 估计），按 O1 停下等用户。
- **GPU 串行**：一次一个 run，tmux + `tee`；可以用队列脚本串行跑一组 run（s05、s06、s07 各一个队列），但每个 run 有自己的 preflight、检查和 `summary.json`；任一 run 的检查失败，队列在该 run 之后停止（不跳过继续跑）。GPU 锁：`wp2/.gpu.lock` + `wp1/.gpu.lock`、`nerfstudio/.gpu.lock`、`3dgs/.gpu.lock`（只读打开）。
- 每个 run 后（或每个队列后）跑 `wp2-pose-jitter/scripts/sync_from_tool.sh`；更新 tracker 与 `.aris/compute/` 台账。
- **非 E0 run 的阶段**：preflight（含 P01–P10）→ ns-train → ns-eval → render（none）→ 官方 metrics → depth metrics → 固定视角导出（§9）→ collect post。去掉 identity/small 两个对齐接口阶段（与 run 无关的接口检查，E0 做一次即可）。
- **命名**：level 字符串 = 3 位有效数字，小数点写 `p`，带单位：`rot_0p125deg_d0`、`trn_16cm_d2`；INIT 补测加前缀 `init_`：`init_rot_1deg_d0`。数据目录 `wp2/data/conditions/<run>/`，输出 `wp2/outputs/<run>/`，日志 `wp2/logs/train/<run>/`。

## 7. 指标、代价与"可容忍 / 突降"定义（冻结）

### 7.1 指标
- **主指标**：统一评测（官方 3DGS `metrics.py`，LPIPS-VGG，GT = 源 PNG 字节复制，32 测试视角，640×480）的 PSNR、SSIM；深度 L1（帧均值，米）。
- **补充（沿用 WP1 全部）**：LPIPS-VGG；深度 AbsRel、RMSE、δ<1.25、像素池化值；GT 中位深度、渲染（期望）中位深度；有效深度像素比例（均值、最小值）及三类屏蔽比例（GT 无效、量程外、alpha < 0.5）；`ns-eval` PSNR/SSIM/LPIPS-Alex/fps（附表，不与主表混用）；逐视角 PSNR/SSIM/LPIPS 与逐帧深度指标。
- **代价**：训练 wall、TB `Train Total`、逐步时间合计、nvidia-smi 峰值显存（训练）+ torch 峰值 allocated / reserved、最终高斯数（checkpoint = TB `gaussian_count` 末值）。
- **扰动量**：名义 ℓ、实测统计、d_px（§2.5）。
- **解释约束（写进结果文档）**：深度误差 = 与 Xtion 传感器深度的一致性，不是真值几何误差；渲染深度是期望深度；有效像素集合随条件变化。
- **汇总**：每个 (族, 档位) 的均值、最小值、最大值、抽样数 n（只有 draw 0 的档位 n = 1）；Δ = 条件 − E0（PSNR、SSIM 用 E0 − 条件表示下降量时在表头注明符号）。差值由未舍入的值计算。

### 7.2 "可容忍档位"与"突降区间"（冻结定义）
- **可容忍档位 ℓ_tol**（每族）：在所有已跑档位（粗 + 延伸 + 加密）中，最大的 ℓ，使得它以及所有更小的已跑档位的**均值** ΔPSNR（E0 − 条件，按该档已有的全部抽样平均）≤ **1.0 dB**。若最小档已 > 1.0 dB，ℓ_tol 不存在，报告"在最小测试档位已超过 1 dB"。另外报告（只作辅助，标明"插值"）：若 ℓ_tol 存在且不是最大已跑档，取 ℓ_tol 与紧邻的下一个更大已跑档 ℓ_b（其均值 ΔPSNR 必 > 1 dB），按 log ℓ 线性插值得到 1-dB 交点；若 ℓ_tol 不存在或是最大已跑档，报告"无插值交点"（分别为"最小档已超过 1 dB"/"测试范围内未超过 1 dB"）。
  - 同样用这个规则报告 depth L1 的辅助值（均值 depth L1 增量 ≤ 0.02 m 的最大档位），只记录，不画阴影。
  - 1.0 dB 是任意但固定的约定（约 E0 容差 0.15 dB 的 7 倍），没有理论依据。没选：固定百分比（如 PSNR 的 5%）、基于 SSIM 的定义。见 DECISIONS S02-6。
- **阴影区间**（主图，DECISIONS O5）：只在 ℓ_tol 存在时画，范围从图中最小的已画档位（对数横轴的左端；E0 画在单独的参照线 / 左侧单独位置，不在对数轴上）到 ℓ_tol，图注写明定义；ℓ_tol 不存在就不画。
- **突降区间**：在每族按档位排序的均值曲线（不含 0 档）上，相邻档位之间的斜率 s_k = (ΔPSNR_{k+1} − ΔPSNR_k) / log₂(ℓ_{k+1}/ℓ_k)（dB / 倍频程）。若最大斜率 s_max ≥ 2 dB/倍频程 **且** s_max ≥ 2 × 其余各段斜率的中位数，则称该段为"本扫描中的突降区间"并报告其端点（多段并列最大时取档位最小的一段）；否则：若均值 ΔPSNR 随档位单调不减，报告"在测试范围内平滑下降（最大斜率 s_max）"，若不单调，报告"没有符合定义的突降区间；均值曲线非单调"并列出下降的段。**不强行找突变点**。只用于描述，不用于选档。

## 8. 扰动点云补测（INIT，冻结）

- **选哪些条件（每族 2 个，各 1 抽样 draw 0）**：(a) ℓ_tol（§7.2；若不存在，用最小已跑档位）；(b) L_hi（§5.2，第一个 ΔPSNR > 3 dB 的粗档；若不存在，用最大已跑档位）。若 (a) 与 (b) 是同一档，(a) 改用 ℓ_tol 下一个更小的已跑档位（不存在则只跑 (b)）。这些档位都有 draw 0 的干净点云 run，作为配对参照。
- **点云生成**：WP2 自己的脚本（不能直接跑 WP1 `10_tum_to_ns.py`，它写 WP1 目录且拒绝覆盖，s01 B2）：import WP1 `tum_lib`（只读），复用 `build_init_points` 和 `write_ply`，常量与 WP1 完全相同（只用 217 训练帧、每 4 像素、0.1–5.0 m、体素 0.02 m、上限 300,000、`default_rng(0)`）；唯一的改动是把 `10_tum_to_ns.py:181` 生成器里的 `s["c2w_cv"]` 换成该条件 `noise.npz` 的 `c2w_cv_pert`（与训练用的扰动位姿逐位相同）。然后点乘 `T_B0`（§3.1）。构建两次 sha256 必须相同；记录点数、是否触发上限、与 WP1 PLY 的点数差。
- **对照**：用一个零扰动的 `c2w_cv_pert`（= 干净位姿）跑同一生成脚本，输出点云的点坐标必须与 WP1 `init_points_A.ply` 逐位相同（离线检查 P07b，s03 做）。
- **报告**：INIT run 与同 (族, 档位, draw 0) 的干净点云 run 的差（PSNR、SSIM、depth L1、高斯数），并与该档 3 次抽样的最小–最大范围并列（若该档只有 1 次抽样，写 n = 1）。只描述，不归因到"初始化导致"以外的机制。

## 9. 伪影分析（固定测试视角，冻结）

- **视角选择规则**（只用 WP1 B0 的逐视角数据，不看任何 WP2 数据）：在 32 个测试视角中，
  - **V-mid**：B0 统一评测 PSNR 最接近 B0 逐视角 PSNR 中位数（23.584 dB）的视角 → 序号 7，`rgb/1341848000.426772.png`（B0 PSNR 23.591 dB，GT 中位深度 1.853 m）。
  - **V-near**：GT 有效中位深度最小的视角 → 序号 12，`rgb/1341848014.234751.png`（0.831 m，B0 PSNR 20.405 dB）。理由：近处物体对平移扰动的视差最敏感。
  - **V-far**：GT 有效中位深度最大的视角 → 序号 1，`rgb/1341847983.570684.png`（2.432 m，B0 PSNR 23.192 dB）。理由：远处主要受旋转影响，与 V-near 对照。
  - 数值来源：`wp1/outputs/B0_A/unified/per_view.json`、`wp1/logs/train/B0_A/depth_metrics.json`（`per_frame[i].median_gt_valid_m`）。
- **每个条件导出**（`collect` 阶段，不另跑 GPU）：这 3 个视角的渲染 RGB（统一评测导出的 PNG 原样复制）、深度误差图 `|d_pred − d_gt|`（米；无效像素——GT 无效、量程外、alpha < 0.5——涂成灰色），固定色标 0–0.5 m（`viridis`，> 0.5 m 饱和），另存 float32 `.npy`；逐视角 PSNR/SSIM/LPIPS、depth L1、有效像素比例写进 `fixed_views.json`。
- 伪影描述（s08/s09）：在这些图上描述所见（模糊、重影、漂浮物、深度断层等），每条描述配条件名和视角，不做定量归因。

## 10. 检查项（冻结）

### 10.1 从 WP1 C01–C20 继承（脚本复制到 `wp2/scripts/` 后修改常量）

| ID | WP2 中 | 改动 |
|---|---|---|
| C01 | 继承 | 无（禁用字符串同 WP1 §5） |
| C02 | 继承 | 无 |
| C03 | 继承 | split 文件 = WP1 `outputs/SPLIT_fr3_long_office_household_A.txt`（只读，sha256 = WP1 manifest） |
| C04 | 修改 | WP1 原始数据整树 digest 前 = 后 = WP1 `DATA_MANIFEST`；本条件的 `transforms.json`、PLY、`noise.npz` 前 = 后 = `CONDITION_MANIFEST`；软链接目标 = WP1 原始 `rgb/`、`depth/` |
| C05 | 继承 | 无（HEAD `6b60855`，porcelain 0 行；3dgs 仓库干净；gsplat 1.4.0） |
| C06 | **修改** | 期望 `orientation_method: none`、`center_method: none`、`auto_scale_poses: false`、`scale_factor: 0.3719864320820986`、`data` = 本条件目录、`depth_unit_scale_factor: 0.0002`；`config.yml` 与 B0 的完整 diff ⊆ 白名单 {`experiment_name`；值等于数据路径的键（`data`、`pipeline.datamanager.data`、`pipeline.datamanager.dataparser.data`，以 config 中实际存在者为准）；`orientation_method`、`center_method`、`auto_scale_poses`、`scale_factor`}（WP1 B0b 与 B0 只差 `experiment_name`，`--output-dir outputs` 与 `--timestamp run` 相同，所以输出路径类键不进白名单）；`dataparser_transforms.json`：scale `==` B0，transform 与 B0 元素差 ≤ 1e-6；PLY sha256 = `CONDITION_MANIFEST` |
| C07–C14 | 继承 | 只改常量（WS、env `nerfstudio_wp2`、锁文件 `lock_nerfstudio_wp2_*`、PROFILES 白名单改为 E0 / `rot_*` / `trn_*` / `init_*` 的命名正则） |
| C15 | 修改 | 名单检查（帧都属于测试名单、与训练名单无交）对所有 run 是门；"平均有效像素比例 ≥ 0.5" 只在 E0 是门，扰动 run 只记录（严重扰动会让 alpha ≥ 0.5 的像素减少，这是要研究的现象，不能把它当失败删掉） |
| C16 | 修改 | E0 上是门 [0.5, 2.0]（单位错误检测器）。扰动 run 上**只记录**（严重扰动下真实的重建崩坏也可能让中位比超出范围，作为失败会删掉要研究的现象）；扰动 run 的单位正确性改由与 E0 相同的代码路径 + C06 的 scale `==` + P06 保证 |
| C17 | 修改 | 只在 E0 做（identity 逐字节相同 + small 变换 PSNR < 40 dB）；其他 run 记 `not_applicable` |
| C18 | 修改 | 主实验 PLY 源帧 ∩ 测试帧 = ∅（源帧来自 WP1 `CONVERT_MANIFEST`）；INIT 的 PLY 源帧来自本条件的点云生成 manifest |
| C19 | 不适用 | B1 专用 |
| C20 | 继承 | 无 |

插件相关的 env 检查（WP1 `collect_run.py:59-62`、`:285-309`）改为"插件不存在"检查（O2）。

### 10.2 新增扰动检查（每个 run 的 preflight，P01–P10；P06 E0 另有 §3.3 全表）

| ID | 检查 | 通过条件 |
|---|---|---|
| P01 | 测试帧不变 | WP2 `transforms.json` 的 32 个测试帧：`file_path`、`depth_file_path` 与 WP1 相同；`transform_matrix` = 用 §3.1 方法从 WP1 原值重算的 `T_B0·c2w_gl`，逐元素 `==`；顶层内参键（`camera_model fl_x fl_y cx cy w h`）、三个名单与 WP1 `==`；软链接目标 = WP1（RGB / 深度字节因此相同，C11 再查测试 GT sha256） |
| P02 | 训练帧只有位姿变 | 训练帧集合、顺序、`file_path`、`depth_file_path` 与 WP1 相同；每帧除 `transform_matrix` 外无其他键差异；顶层只多 `applied_transform` 一个键、`ply_file_path` 改为本条件 PLY |
| P03 | 噪声文件与 transforms 一致 | 从 seed 重新生成 z：与 `noise.npz` 逐位相同；`vec` = (ℓ/√3)·z（旋转乘 π/180、平移除以 100）float64 元素差 ≤ 1e-15·max(1,‖vec‖)；`c2w_cv_pert` 由 `c2w_cv_clean` + `vec` 按 §2.2/§2.3 重算，float64 元素差 ≤ 1e-12；`T_B0·(c2w_cv_pert @ diag(1,−1,−1,1))` 按 §3.1 重算后与 `transforms.json` 训练帧 `==`（两边都在 float32 下比较，即用与生成相同的 float32 路径重算）；`c2w_cv_clean` 与 WP1 `transforms.json` 反推的 c2w_cv 元素差 ≤ 1e-12 |
| P04 | 零档 = 原始位姿 | E0：`vec` 全 0，训练帧 `transform_matrix` 与 `T_B0·c2w_gl(WP1)` 逐元素 `==` |
| P05 | 实测扰动符合定义 | 旋转族：每帧 `angle(R_iᵀR_i')` 与 ‖r_i‖ 差 ≤ 1e-9 rad，相机中心位移 ≤ 1e-9 m；平移族：每帧 `R_i' == R_i`，‖(C_i' − C_i) − t_i‖ ≤ 1e-12 m；所有 ‖r_i‖ < π；非零档：实测 RMS / 名义 ℓ ∈ [0.85, 1.15]（E0 不适用，由 P04 覆盖）（217 个样本下该比值的标准差约 2.8%，此门只抓实现错误，如漏乘 √3 或单位错） |
| P06 | 方案 A 的 dataparser 输出 | 每个 run：用该 run 的数据和参数（CPU）实例化 dataparser：scale `==` 0.3719864320820986；transform 与 B0 元素差 ≤ 1e-6；**测试**相机 `camera_to_worlds` 与 B0 的元素差 ≤ 1e-6。E0 另跑 §3.3 全表（含训练相机和点云） |
| P07 | PLY | 主实验：PLY 点数 = WP1 PLY；点坐标 = WP1 点乘 `T_B0`（§3.1 方法重算，`==`）；颜色 `==`。INIT：构建两次 sha256 相同；P07b（离线一次）：零扰动生成 = WP1 点坐标逐位相同 |
| P08 | WP1 只读 | **每个 run**：WP1 目录 witness（s00 的命令：`find -printf "%p %s %T@"` 排序后 sha256）preflight 时 = collect post 时 = s00 记录值 `2770f2f7…ab7fdd`。**每个队列**开始前和结束后：`nerfstudio_wp1`、`nerfstudio` env 指纹（s01 guard 脚本 `04_guard_check.sh`）= s01 记录值 |
| P09 | 条件记录完整 | `CONDITION_MANIFEST.json` 含 family、level、unit、draw、seed、σ、`noise.npz`/`noise_stats.json`/`transforms.json`/PLY 的 sha256、生成脚本 sha256、生成时间；文件实际 sha256 与之相同 |
| P10 | 配置白名单 | 生成的训练命令与 B0 命令的差 ⊆ {run 名、`--data`、4 个 dataparser 选项}；训练后的 C06 再用 `config.yml` 复核 |

**负对照（s03 离线，必须被检出，退出非零）**：一个测试帧位姿改 1e-6 → P01；一个训练帧 RGB 路径换成另一帧 → P02；`noise.npz` 的 `vec` 改一个元素 → P03；E0 的 `vec` 中一个元素非零 → P04；平移漏乘 1/√3 → P05；scale-factor 1.0 → P06；PLY 少一个点 → P07；`CONDITION_MANIFEST` 里一个 sha256 改一位 → P09；训练命令多一个 `--pipeline.model.*` 参数 → P10；在 WP1 witness 的临时副本（scratch 目录里复制的小树）中改一个文件的 mtime → P08 的 witness 比较函数报不同（不碰真实 WP1 目录）。

## 11. 里程碑与通过条件

| 步骤 | 目标 | 内容 | 通过条件（可判定） |
|---|---|---|---|
| s03 实现（离线） | 脚本 + 离线测试，不上 GPU | `wp2/scripts/`：噪声生成 + 条件构建（`noise.npz`、`noise_stats.json`、`transforms.json`、PLY、`CONDITION_MANIFEST.json`）、P01–P10 检查、E0 数据解析检查（§3.3）、点云生成（§8）、从 WP1 复制并改常量的 `20_run_ns.sh`/`collect_run.py`/`30_render_test.py`/`40_depth_metrics.py`/`ns_runpy.py`、固定视角导出（§9）、队列脚本、`tests/test_offline.py` | 离线测试全过（含 §3.3 和 §10.2 的全部负对照被检出、§2 的已知输入→已知输出：单位旋转、已知轴角→已知矩阵、平移只改中心、CRN 缩放关系、seed 可复现、d_px 在合成相机上与手算值相同）；E0 条件数据已生成并且 P01–P10 + §3.3 全过（CPU）；Codex 代码审查（分块）无未解决 MAJOR；GPU 上没有运行任何东西 |
| s04 E0 | 零扰动 = B0 | E0 run（全部 WP1 阶段） | C01–C18（C17 含）、C20、P01–P10 全过；§4 容差全满足。否则停下报告 |
| s05 粗扫 | 每族 6 档（+ ≤1 延伸） | 12 run（+≤2），队列 | 每个 run 全部检查通过；sync；tracker 填写；粗扫描 ΔPSNR 表；按 §6 重算预算 |
| s06 加密 + 重复 | 按 §5.2 选档 | ≤ 26 run | 编排者按 §5.2 写下选档过程（DECISIONS）；每个 run 全部检查通过；sync；tracker |
| s07 INIT | 扰动点云补测 | ≤ 4 run（按 §8 选条件；§8 的重合规则或 §6 的砍法可减少） | P07（INIT）+ 全部检查通过；sync；tracker |
| s08 结果文档 | `/analyze-results` | 远程 `docs/results.md`（英文）+ `refine-logs/EXPERIMENT_RESULTS.md`（中文）；数字检查脚本 + 负对照 | 数字只来自各 run 的 `summary.json` / `noise_stats.json`；检查脚本全过，负对照全部检出；§7.2 定义按原文应用；§1 的"不做的推断"全部遵守 |
| s09 图 | `/paper-figure`（png） | 主图：每族一个面板（横轴名义 ℓ，对数），PSNR / SSIM / depth L1，均值 + 最小–最大范围，n = 1 的点用不同标记，E0 为参照线，B0 标注；阴影只按 §7.2；伪影网格（3 视角 × 选定档位：E0 + 每族代表档位 {ℓ_tol（不存在则最小已跑档）, L_hi, 最大已跑档}，去重后按档位排序，每档用 draw 0）；辅助图：d_px 横轴 | 断言脚本通过：每个画出的点的值逐一等于对应 `summary.json` 的值（或其均值/最小/最大）、每个 (族, 档位) 都出现且 n 正确、阴影存在当且仅当 ℓ_tol 存在且范围正确、网格图块与 `fixed_views` 导出文件 sha256 相同；图注每个数字由检查脚本核对；目视检查按清单（标签未截断、图例与曲线对应、每个面板非空、单位正确）逐项记录到 `figures/CHECKLIST.md`，任一项不过即修 |
| s10 审计 | `/experiment-audit`（分块） | A1–A10 按 chunked-audit | 每个条目有结论；FAIL 已修复或上报 |

## 12. 风险与对策

- **归一化与 B0 不一致** → §3.3 + P06，E0 容差（§4）；不过不扫描。
- **噪声实现错（单位、√3、约定）** → P03、P05 + 离线已知答案测试 + 负对照。
- **测试数据被误改** → P01、P02、C04、C11。
- **WP1 被写** → P08，WP1 只读路径；所有输出在 `wp2/`。
- **扫描范围没有覆盖"明显影响"** → §5.1 延伸规则（每族最多一次），否则如实报告。
- **单抽样的粗扫描噪声导致选档偏** → 选档阈值（0.5 / 3 dB）远大于 E0 容差；关键粗档补两次抽样。
- **预算超支** → §6 的砍法顺序；> 2× 估计停下（O1）。
- **大扰动下深度有效比例或中位比离开 C15 / C16 的范围** → 扰动 run 上只记录（§10.1），作为结果报告；E0 上仍是门。
- **GPU 与其他子实验冲突** → 四把锁。
- **gsplat 冷编译混入训练时间** → C14（wp2 自己的 JIT 缓存已在 s01 编译）。

## 13. 交给 s03（`/experiment-bridge`）的实现清单（只列，不在本步写）

远程 `/home/ryan/ws/vamr/wp2/scripts/`，全部是我们自己的代码，不改 nerfstudio/gsplat，不改 WP1 文件：
1. `wp2_noise.py` — §2 的纯函数（seed、z、Rodrigues、扰动、统计、d_px）。
2. `10_make_condition.py --family {zero,rot,trn} --level L --draw K [--init-from-perturbed]` — 生成条件目录（§3.1、§8），写 manifest，拒绝覆盖。
3. `11_check_condition.py` — P01–P05、P07、P09、P10（CPU）。
4. `12_check_dataparser_wp2.py` — §3.3 / P06（CPU，`</dev/null`）。
5. `20_run_ns.sh`、`collect_run.py`、`30_render_test.py`、`40_depth_metrics.py`、`ns_runpy.py` — 从 WP1 复制（文件头写来源 sha256），改常量与 C06/C17/C18（§10.1）。
6. `50_fixed_views.py` — §9。
7. `60_queue.sh RUNLIST` — 串行队列，任一失败即停。
8. `tests/test_offline.py` — §2、§3.3、§10 的离线测试与负对照。
9. `scripts/sync_from_tool.sh`（本地）按实际布局收窄 `data/` 过滤（若需要，按 S00-1 记录）。

## 14. 计划修订规则

- 任何冻结值（噪声定义、seed 规则、档位、§5.2 规则、ε、§7.2 定义、视角、检查阈值、预算规则）的改动，都写成本节的修订 R1、R2…，每条注明：改了什么、原值、新值、理由、**在看到哪些 WP2 数据之前 / 之后**（列出已存在的 run），并在 `DECISIONS.md` 追加一条、在 `PROGRESS_LOG.md` 记录。
- 看到数据之后的修订不能当作事先声明；结果文档里要标注受影响的结论。
- 按本计划的条件分支执行（延伸档、§5.2 选档、§6 砍法、§8 选条件）**不是**修订，但每次执行都要在 DECISIONS 记下输入数字与结果。
- 放宽任何检查门槛是修订，需要编排者放行；涉及第三方代码、系统改动或 > 2× 预算时按 O1 停下等用户。

### 修订记录
（暂无）

## 15. 检查清单

- [x] 噪声定义、坐标系、相机约定、分布、横轴、seed、噪声文件（§2）
- [x] 归一化方案 A 与 E0 数据解析检查及阈值、负对照（§3）
- [x] 粗扫描档位与理由；确定性加密规则；重复次数（§5）
- [x] E0 容差与失败处理（§4）
- [x] 可容忍 / 突降定义，阴影规则，平滑下降如实报告（§7.2）
- [x] 扰动点云补测的条件规则与生成方式（§8）
- [x] 指标、代价、深度解释约束（§7.1）
- [x] 固定视角与导出内容（§9）
- [x] 检查项：继承 / 修改 / 新增 + 负对照（§10）
- [x] 运行清单与预算 ≤ 9 h、≤ 50 run，砍法顺序（§6）
- [x] 里程碑与可判定的通过条件（§11）
- [x] 修订规则（§14）
- [x] 没有发明 claim、没有调参、没有消融、没有训练 seed 重复；不引入漂移、图像退化或纠正方法
