# Experiment Plan — WP2 v2：两个 TUM 场景上的 8 种受控退化（固定位姿组 + SO3xR3 位姿优化组 + fr1 联合扰动）

**Problem**：Nerfstudio 1.1.5 `splatfacto`（默认设置）建出的 3DGS 地图，能容忍多大的训练观测退化（位姿抖动/漂移、运动模糊、曝光、图像噪声、稀疏帧）？在 TUM RGB-D `fr1/desk` 和 `fr3/long_office_household` 上，用"未见视角保留干净画质的比例"对"实测扰动强度"作图（WP2_v2_PLAN 与团队 runbook Protocol v2）。
**性质**：固定 3DGS 基线上的**分析研究**，不是新方法。不发明 claim、不调超参数、不做消融、不做"3 个 seed 的方法比较"。一次重复 = 噪声抽样 k + 训练 seed k，与第 k 个干净参照一一配对（REQUIREMENTS D3）。`SO3xR3` 组是 PLAN §7 规定的匹配对照（给 WP4 的代价数据），不是调过的方法。
**Date**：2026-12-02（s02，编排步骤；计划由编排者签字，U2）
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)（§3 决定 D1–D9/F1–F5/U1–U6 不改；§4 runbook 差异 R1–R18；§5 open items 1–14）、[../CLAUDE.md](../CLAUDE.md)、[../PROGRESS_LOG.md](../PROGRESS_LOG.md)（s00 源码事实 F1–F8，下文写作"事实 F1"等，带文件:行号的出处在那里）、[DECISIONS.md](DECISIONS.md)、[../../WP2_v2_PLAN.md](../../WP2_v2_PLAN.md)（下文 "PLAN §n"）、[../../WP2_GPU_Runbook.md](../../WP2_GPU_Runbook.md)（下文 "RB §n"，只是描述）、试点 [../../wp2-pose-jitter/refine-logs/](../../wp2-pose-jitter/refine-logs/EXPERIMENT_PLAN.md)（计划、DECISIONS、结果、审计）、WP1 [../../wp1-tum-baseline/](../../wp1-tum-baseline/CLAUDE.md)。
**冻结**：本计划的所有常数、阈值和判定规则都在**任何 WP2 v2 数据存在之前**定下（2026-12-02：两台主机的 `wp2v2/` 只有 s00 的环境日志和脚本，没有划分、扰动、训练或评测结果）。有些数值（如各扰动的起点和档位）由本计划冻结的**确定性规则**在 s03 从干净输入计算，不看任何训练结果；它们在任何训练之前写入并锁定（§4.6）。改动按 §15 走修订。
**审查**：Codex `gpt-5.6-sol` 分块计划审查 P1（扰动定义与 5 个 runbook 问题）、P2（判据/校准/加密与联合规则/test 泄漏）、P3（SO3xR3 评估、归一化、seed/指标/环境、主机、预算），第一轮都是 FAIL，修完后复审 P1 re2 PASS、P2 re3 PASS、P3 re2 PASS（`plan_review_P*.md`）。
**标记**：「待编排者确认」= 与 PLAN 字面不同、本步按推荐写入的选择，见 [orchestration/s02_report.md](orchestration/s02_report.md)「需要决定」。

**本计划用到的事实（只读查询，非 v2 数据；2026-12-02）**
- fr3：WP1 249 帧（`wp1/outputs/SPLIT_fr3_long_office_household_A.txt`）；按 i%8 划分后训练 186 帧。8 个探测帧（§4.4 的取法）的平均亮度梯度 ḡ = 5.28 DN/px（单帧 3.19–6.40）。动捕 8710 行、87.09 s、轨迹长 22.20 m；原始 RGB 帧间隔中位数 0.03215 s。来源：tool 上 `wp1/data/tum/rgbd_dataset_freiburg3_long_office_household/{rgb,groundtruth}.txt` 和 8 个 PNG（s02 只读脚本，脚本放在 tool `/tmp`，跑完即删，没有写工作区）。
- fr1：旧尝试的原始包（tool `wp2v2_attempt1_20261202/data/fr1_desk/raw/`，sha256 见 CLAUDE.md）：rgb 613、depth 595、groundtruth 2335 行（中位间隔 0.0100 s）、时长 23.40 s、轨迹长 10.60 m；原始 RGB 帧间隔中位数 0.03208 s。按 WP1 的关联规则（|Δt| < 0.02 s、贪心一一配对）粗算：rgb–depth 573 对、573 帧三者都有；每 2 帧取 1 → 287 帧，i%8 划分 → 训练 215 / val 36 / test 36；训练相机相邻间距中位数 3.8 cm、训练轨迹长 9.26 m；8 个探测帧（未去畸变）ḡ = 5.72 DN/px。**这些是粗算，s03 用冻结脚本重算并以 s03 的数为准。**
- 试点（fr3，217 训练帧，固定位姿，只作参照）：ΔPSNR 旋转 0.125–4° 为 0.24 / 0.73 / 1.80 / 3.51 / 5.98 / 8.54 dB，平移 0.5–16 cm 为 0.38 / 1.03 / 2.28 / 4.16 / 6.42 / 8.60 dB；ℓ_tol 旋转 0.25°、平移 0.5 cm；4060 Ti 上每 run 604.7 s（`wp2-pose-jitter/CLAUDE.md` s05、s06、s08）。WP1 B0：PSNR 23.35 dB、depth L1 0.126 m；同 seed 重跑 B0b − B0 = −0.04 dB（根 CLAUDE.md）。

---

## 0. 符号

| 符号 | 含义 |
|---|---|
| σ ∈ {fr1, fr3} | 场景；arm ∈ {`fixed`, `so3`}（camera optimizer `off` / `SO3xR3`） |
| κ | 扰动种类：`pose_rot`、`pose_trans`、`drift_scale`、`drift_yaw`、`blur`、`exposure`、`noise`、`stride` |
| ℓ | 请求（名义）强度，单位见 §4.2；ℓ̂ 实测强度（横轴） |
| k | 重复编号 = 噪声抽样 k = 训练 seed k；粗网格 k ∈ {0,1}，加密 k ∈ {2,3}；干净参照 k ∈ {0..4} |
| V | 一个留出划分（val 或 test）的视角集合，|V| 视角数 |
| 𝒞_c | 第 c 个"4 参照集" = 5 个干净参照中去掉 seed c 的 4 个（c = 0..4） |

---

## 1. 要回答的问题（代替 Claim Map）与不做的推断

本研究不预设结论。PLAN §12 / RB §4 的问题落成下面的测量：

| ID | 问题 | 测量 / 最低证据 | 块 |
|---|---|---|---|
| Q1 | 每个场景、每种扰动在哪里开始下降（onset）、在哪里崩溃（collapse）？ | §6.4 的冻结定义：val 上的 onset 区间、collapse 档位，test 上用 val 阈值原样套用；实测单位、区间、重复证据、最强档、停止原因 | B1 干净参照、B2 粗网格、B3 加密 |
| Q2 | 画质怎么随强度变化？ | 每档每次重复的视角保留率 (a)、ΔSSIM/ΔPSNR/ΔLPIPS、PSNR −1 dB 交点 (b)、深度合格率与覆盖率 (c)；位姿类另有不对齐分数 | B2、B3 |
| Q3 | 位姿优化（`SO3xR3`）对 4 种位姿类扰动有没有影响、代价多少？ | 同一输入、同一 seed 的配对：(a)(b)(c) 之差、ATE/RPE 优化前后、训练时间、显存、高斯数 | B4 |
| Q4 | fr1 上两种扰动叠加是否有交互作用？ | §7.4 的四元组规则（≥ 2 组完整同 seed 四元组、差超过干净 SSIM 范围且同向） | B5 |
| Q5 | 失败长什么样？ | 固定代表视角（§2.7）上 GT、干净、过渡、下降档的 RGB 与深度误差图 | 全部 |

**明确不做的推断**（写进结果文档）：
- 不跨种类比较"谁更敏感"：8 种扰动的横轴单位不同；只有 4 种几何类可以在派生的平均重投影位移 d̄（px，§4.4）上并排画（辅助图，明确标为派生量）。
- 2–4 次重复只给散点、计数和最小–最大，不给置信区间或显著性。"可复现"只指 §6.3 的票数规则。
- 深度误差是与 Kinect 传感器深度的一致性，不是真值几何误差；有支撑像素集合随条件变化（覆盖率并列报告）。
- fr1 原图本身有运动模糊和自动曝光，"干净"参照不完全干净；模糊和曝光的结论要注明这一点（PLAN §2）。
- fr3 结论只对 WP1 的 1/10 取帧（3 Hz）成立，fr1 只对 1/2 取帧成立（R1、R3）。
- 漂移类在对齐后的评估只去掉了最佳刚体部分；"地图坏了"与"地图整体错位"的分离是 §13 的"记录了但先不跑"。
- `SO3xR3` 组的差异只描述为"在这些输入上开/关位姿优化的配对差"，不归因于更深的机制，不写"修正了"。

---

## 2. 数据、划分、归一化、初始化、代表视角（冻结）

### 2.1 fr3/long_office_household（R1、R2，D1、F1）
- 帧：WP1 的 249 帧（WP1 `CONVERT_MANIFEST.json` 的 `selected_frames`，时间顺序 = WP1 划分文件顺序，索引 i = 0..248），RGB/深度/位姿直接读 WP1 原始数据（只读），内参 fx 535.4、fy 539.2、cx 320.1、cy 247.6，640×480，无畸变（WP1 计划 §3）。位姿 = WP1 的关联真值行（不插值），OpenCV c2w，TUM 世界系，米。
- 划分：test = i%8==0（32 帧，与 WP1 test 逐个相同，检查 D06 比对 WP1 划分文件）；val = i%8==4（31 帧）；train = 其余 186 帧。
- 结果是新基线；WP1 B0（217 训练帧）和 43 个试点 run 只作参考，不并入。

### 2.2 fr1/desk（R3、R4，F3）
- 原始包：只用 tool 上旧尝试的下载（`…/_dl/rgbd_dataset_freiburg1_desk.tgz`，344,011,403 B，sha256 `e983d683…530c`）。s03 先在 tool 上复核 sha256 和 `tar -tzf`，解压到 `wp2v2/data/fr1_desk/raw/`（新目录，复核整树 digest 与旧 `DATA_MANIFEST.json` 的 `files_digest_sha256` `62714a80…` 相同），再经本地中转（tool → 本机 → va，`tar` 流，va 上复核 tgz sha256 和整树 digest）。va 不直接从 TUM 下载（旧日志 0.1–0.4 MB/s）。
- 关联：与 WP1 `10_tum_to_ns.py` 相同（rgb→depth、rgb→groundtruth，|Δt| < 0.02 s，贪心一一配对，按 RGB 时间排序），位姿取关联到的真值行（不插值）。取帧：关联帧序号 0, 2, 4, …（每 2 帧取 1）。门：选中帧数 ∈ [200, 400]，否则停下报告（粗算 287）。关联比例只记录，不设门（粗算 573/613 = 0.935，所以旧尝试的 0.95 门不采用）。
- 划分：val = i%8==0、test = i%8==4、train = 其余（i 为选中帧的时间序号）。粗算 215 / 36 / 36。
- **去畸变（S02-6）**：TUM 官网 Freiburg 1 RGB 标定 K = (fx 517.3, fy 516.5, cx 318.6, cy 255.3)，D = (0.2624, −0.9531, −0.0054, 0.0026, 1.1633)，按 OpenCV 顺序 (k1, k2, p1, p2, k3) 解读（s03 对照官网原文，原文行写进 `undist.json`）。`K' , roi = cv2.getOptimalNewCameraMatrix(K, D, (640,480), alpha=0)`；`map = cv2.initUndistortRectifyMap(K, D, None, K', (640,480), CV_32FC1)`；RGB 用 `INTER_LINEAR`、深度用 `INTER_NEAREST`（不跨深度边缘插值），`BORDER_CONSTANT 0`；再裁到 roi（全部像素有效），`cx' −= x_roi`、`cy' −= y_roi`；输出尺寸 = roi 的 w×h（写进 `undist.json`，之后所有 fr1 内参用它）。深度 PNG 值不缩放（5000 = 1 m，不做 TUM 的 1.035 类修正，记录为假设：TUM 的 fr1 深度已配准到原始彩色像素网格，所以对深度用同一张映射）。
- fr1 数据检查（照 WP1 D01–D08，s03，CPU）：D01 包大小/sha256/`tar -tzf`/整树 digest/时长 23.40 ± 0.5 s；D02 关联与选中帧数门；D03 去畸变映射核对：在输出图上取 1000 个确定性网格点，用独立的 numpy 实现的 OpenCV 畸变公式把 K'⁻¹ 的归一化坐标正向畸变再乘 K，与 `map` 在这些点上的值差 ≤ 0.01 px（负对照：系数按 (k1,k2,k3,p1,p2) 错序 → 必须失败）；D04 两帧点云重合（只记录，WP1 R1 的教训）；D05 尺寸/内参/单位（RGB uint8 三通道、深度 uint16，PIL 和 cv2 各读一次相等）；D06 划分不相交且完整、计数 = 冻结规则；D07 PLY 只来自训练帧、两次构建逐字节相同；D08 选中帧平均有效深度比例 ≥ 0.5。
- 去畸变后的 fr1 RGB/深度（只选中的 287 帧）在 tool 上生成一次、锁定（`undist.json` 含每个文件 sha256），再原样拷到 va（中转，sha256 复核）；va 不自己去畸变（避免 cv2 浮点路径在不同 CPU 上的差异，S02-17）。

### 2.3 划分冻结（PLAN §2、RB §1 Split）
- 每个场景写 `split.json`（帧表：i、split、rgb/depth 文件名、时间戳、Δt、c2w_cv）、`SPLIT_v2.txt`（人读）、`views.json`（§2.7）、`split.lock.json`（前三个文件的 sha256、生成脚本 sha256、主机、时间）。全部 444 只读。**在生成任何扰动、norm、PLY 之前**写好并锁定；之后每个脚本读划分时先复核锁。
- 旧尝试的 fr3 划分文件不复用；s03 重算后与旧 `SPLIT_v2.txt` 比较，只记录是否相同（S02-13）。

### 2.4 归一化（R15，PLAN §2，RB code check 5；S02-5）
- 每个场景只用**干净训练相机**：`c2w_gl = c2w_cv @ diag(1,−1,−1,1)`（float32 torch，时间顺序），调用 nerfstudio 自己的 `auto_orient_and_center_poses(poses, method="up", center_method="poses")`（与 dataparser 默认相同的函数，`camera_utils.py:520`），得到 3×4 的 T；`s = 1 / max|t'|`（对变换后的训练相机中心的坐标绝对值取最大，与 `nerfstudio_dataparser.py:245-246` 相同）。写 `norm.json`（T、T 的 float32 十六进制、s 的 `repr`、训练名单及其 sha256、split.lock 的 sha256）。
- 应用（试点方案 A 的机制，事实 F3）：每个条件的 `transforms.json` 里**所有帧**（train/val/test）`transform_matrix = T · c2w_gl`（float32 torch 批量乘法），加 `"applied_transform": T`；PLY 点也乘 T；训练参数 `--orientation-method none --center-method none --auto-scale-poses False --scale-factor s`。所有条件、所有划分、两组 arm 共用同一 (T, s)。
- 场景坐标 x_sc = s·(R_T x_w + t_T)；米制深度 = 渲染深度 / s。
- 检查（s03，CPU）：N1 对每个条件实例化 dataparser（`</dev/null`）：`dataparser_scale == s`（逐位）；val/test 相机 `camera_to_worlds` 与干净条件逐元素差 ≤ 1e-6；PLY 点数与文件相同。N2（RB 问题 5 的负对照）：把 val 第一个帧和 test 第一个帧的相机中心各加固定向量 (+0.01, 0, 0) m 后重算 norm → T、s 逐位不变；用"全部帧"算 norm 的错误变体 → 必须检出 T 或 s 改变。

### 2.5 初始点云（R5、D2；PLAN §3）
- 每个条件用**自己保留的训练帧**、**自己的输入位姿**和**自己的训练图像颜色**（图像类扰动后的颜色），配准的干净深度（深度从不扰动）建 `sparse_pc.ply`：每 4 像素取点、深度 0.1–5.0 m、2 cm 体素、≤ 300,000 点（超出用 `numpy.random.default_rng(0)` 抽样）、只用训练帧；参数与 WP1 `tum_lib` 相同（从试点 `tum_lib.py` 原样复制，文件头写来源 sha256）。点乘 T（§2.4）。
- 两次构建逐字节相同；加载后核对数据目录、点数和变换后坐标（RB §1 Initialization 的检查）。零扰动生成器的输出与干净 PLY 逐位相同（负对照：用扰动位姿建 PLY 的条件，若误用干净位姿 → 检出）。

### 2.6 训练图像的范围
扰动只作用于**训练帧**（位姿、图像或保留与否）。val/test 帧的 RGB、深度、位姿始终是干净的（检查 P01 类：留出帧的 `file_path`、`transform_matrix`、图像 sha256 与干净条件逐个相同）。漂移类也一样：只有训练相机漂移，留出视角用干净位姿渲染。

### 2.7 代表视角（RB §1 Split；S02-12）
每个场景、每个留出划分固定 3 个代表视角，**只用干净数据**选（s03，和划分一起锁进 `views.json`）：
- V-near：GT 有效深度（0.1–5.0 m）中位数最小的视角；V-far：最大的视角；V-mid：中位深度最接近该划分所有视角中位深度的中位数的视角。并列取序号小的；三个必须不同（若重合，V-mid 改取次接近者）。
- 每个 run 为这 6 个视角保存渲染 RGB（PNG）、渲染深度（米，float16 `.npy`）、accumulation（float16）；test 的 3 个写进 `sealed/`。

---

## 3. 训练、seed、指标实现、环境（冻结）

### 3.1 训练
- Nerfstudio 1.1.5 `splatfacto` 默认设置，30,000 步，每个条件从头训练；`nerfstudio-data` dataparser，参数只加 §2.4 的 4 个选项和 `--pipeline.datamanager.dataparser.data <条件目录>`。
- arm：`fixed` = `--pipeline.model.camera-optimizer.mode off`（默认值，显式写出）；`so3` = `SO3xR3`（其余 camera optimizer 设置为默认：`trans_l2_penalty 1e-2`、`rot_l2_penalty 1e-3`、Adam lr 1e-4 衰减到 5e-7、warmup 1000，事实 F1）。两组的完整 `config.yml` diff 只能是 {实验名、数据路径、`camera_optimizer.mode`}（检查 C06v2）。
- 不用深度损失（RGB-only，与 WP1 B0 / 试点相同）；深度只用于 PLY 和评估。

### 3.2 seed 语义（R18；S02-4）
- 第 k 次重复（以及第 k 个干净参照）：`--machine.seed k` **且** `--pipeline.datamanager.train-cameras-sampling-seed k`。理由：`machine.seed` 不改训练相机顺序（事实 F2），只设它会让 5 个干净参照的差异只剩初值四元数、随机背景、分裂采样和 GPU 非确定性，低估训练本身的波动，(a) 的干净带会偏窄。两个都 = k 才是"训练 seed k"的完整含义（D3）。这是相对默认值的一处配置改动，理由记在 S02-4；所有 run 一致。
- 配对的含义：同 k 的扰动 run 与干净 run 共享两个 seed，但 GPU 原子操作使同 seed 重跑也不逐位相同（WP1 B0b − B0 = −0.04 dB）。所以"配对"只去掉 seed 相关的那部分训练波动，不是逐位相同的对照；这部分残差由 5 个干净参照的范围体现。

### 3.3 指标实现（S02-7，事实 F4）
- 逐视角 PSNR、SSIM、LPIPS 用 **splatfacto 自己的实现**：评估脚本加载 checkpoint，在 eval 模式下对每个留出视角调用 `model.get_outputs_for_camera(camera)`，再调用 `model.get_image_metrics_and_images(outputs, batch)`（`splatfacto.py:758-803`：torchmetrics PSNR `data_range=1`、`pytorch_msssim` SSIM（win 11、σ 1.5、valid 卷积）、torchmetrics LPIPS AlexNet `normalize=True`），float 渲染，不经 8 位量化。eval 模式下背景是固定色（`splatfacto.py:498-503`），TUM 无 alpha 图，GT 不受影响。
- 不用 WP1/试点的"渲染 PNG + 官方 3DGS `metrics.py`（LPIPS-VGG）"链：两者 SSIM 不同（padding、量化），v2 数字与 WP1/试点只作参考、不直接比较（结果文档注明）。理由：一个 env、一次调用拿到全部逐视角指标、与 nerfstudio 的 eval 完全相同、不需要第二个 env 和权重下载。LPIPS AlexNet 权重文件的 sha256 两台主机都记进 `env.json`（s05 核对相同）。
- 深度（PLAN §9、RB §2，事实 F5）：GT = 该留出帧的干净深度 PNG / 5000（fr1 为去畸变后的），预测 = `outputs["depth"]`（期望 z 深度，场景单位）/ s；参考像素 = GT 有限且 > 0；有支撑像素 = 参考像素 ∩ 预测有限 ∩ `accumulation ≥ 0.5`；在有支撑像素上算 MAE、RMSE（米）、AbsRel = mean(|p−g|/g)；覆盖率 = 有支撑像素数 / 参考像素数。没有有支撑像素的视角：MAE/RMSE/AbsRel 记 NaN 并计数（不静默为 0）。注意：与 WP1 不同，PLAN/RB 不设 0.1–5 m 量程。
- 离线已知答案测试（s04）：PSNR/SSIM 对恒等图像（∞/1）、已知加性偏移；深度 p = 1.1·g → AbsRel 0.1；p = g + 0.5 → MAE = RMSE = 0.5；GT 含 0/NaN/inf、accumulation 0.49/0.5 边界；全无支撑 → NaN + 计数。

### 3.4 训练中的 val 评估（S02-11，事实 F7）
沿用 splatfacto 默认（每 100 步渲 1 张 val 图、每 1000 步渲全部 val 视角，只写日志）。不改设置（不调参原则；它不进训练，也不读 test）。代价：从 TensorBoard 的时间记录（若有）或 wrapper 的阶段计时记录，单列报告。这些训练中的 val 数字**不用于任何决定**，只用 §3.3 评估脚本的数字。

### 3.5 JIT 缓存（S02-9，事实 F8）
`conda activate nerfstudio_wp2` 之后，wrapper **在启动 Python 之前**把 `TORCH_EXTENSIONS_DIR` 改设为 `<wp2v2 工作区>/.torch_extensions/<host>_gpu<物理号>`（tool：`tool_gpu0`；va：`va_gpu6`、`va_gpu7`），不改 env 本身。每个槽位在 s05 冷编译一次（编译时间单列，不计入 run 时间），之后每个 run 检查"缓存命中"（日志没有编译、`.so` 的 sha256 与该槽位 s05 记录相同）。这样：不写试点目录（只读规则）；va 两张卡不共用一个构建目录（避免 import 时互删 lock 的竞争）。没选：共用试点目录（违反只读）；每个 job 冷编译（浪费时间）；克隆新 env（v2 不需要新包）。

### 3.6 每个 run 记录（试点审计 A5 的教训）
`run_meta.json`：run id、scene、arm、kind、请求/实测强度、k、两个 seed、条件目录与**输入哈希**（§7.1）、命令行、`config.yml` 和 `dataparser_transforms.json` 的 sha256、**`scripts/` 下每个 .py/.sh 的 sha256**、nerfstudio HEAD 与 `git status --porcelain` 行数（前后）、env lock 文件 sha256、主机名、`CUDA_VISIBLE_DEVICES`、物理 GPU 号与 UUID（`nvidia-smi -i <物理号>`）、JIT 缓存目录与命中、各阶段起止与退出码、训练 wall 时间、TB `Train Total`、nvidia-smi 0.5 s 采样的峰值显存（物理号）、torch `max_memory_allocated/reserved`、最终高斯数、`so3` 组的 camera_opt 统计（事实 F1 的 TB 标量末值）、失败类别。
- **精简 checkpoint**：训练结束后从最新 checkpoint 只保留 `{step, pipeline}` 写 `slim.ckpt`，评估脚本**从 slim.ckpt 加载**（证明它可用），然后删除完整 checkpoint；`manifest/checkpoints.json` 记录路径和 sha256。

---

## 4. 8 种单一扰动（冻结；S02-1、S02-15）

### 4.1 共同约定
- 只作用于训练帧（§2.6）。位姿在 TUM 世界系、OpenCV c2w（米）上施加，然后 §2.4 的 T。图像在 8 位 sRGB 上读入，需要线性光时用 IEC 61966-2-1 sRGB 解码/编码（编码后 `np.rint` 取整到 uint8，round half to even）。
- **随机数流**（PLAN §8、RB §1）：`Generator(PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j]))))`，scene_id fr1=1、fr3=3；kind_id pose_rot 1、pose_trans 2、drift_scale 3、drift_yaw 4、blur 5、exposure 6、noise 7、stride 8；j = 训练帧在干净训练名单（时间顺序，不受 stride 影响）中的位置（逐帧流）。每个 (scene, kind, k) 独立；联合扰动时每种扰动用自己的流，与叠加顺序无关。
- **抽样顺序（冻结）**：位姿类 z = 流 (scene, κ, k) 的 `standard_normal((n, 3))`（float64，第 j 行 = 训练位置 j，列 = 轴 x, y, z）；`exposure` 的 z_j = 流 (scene, 6, k, j) 的 `standard_normal()`（一个标量）；`noise` 的 z = 流 (scene, 7, k, j) 的 `standard_normal((H, W, 3))`（C 顺序，通道 R, G, B）。
- **取整（冻结）**：round3(x) = `float(format(x, ".3g"))`（Python 对二进制值的正确舍入，平局取偶）。生产档位在生成**之前**取整，生成、命名、记录都用取整后的值（§4.6）；探测阶梯 λ_m 不取整，只用于探测。
- **元数据**：模糊用到的整条动捕轨迹（`groundtruth.txt`）和原始 RGB 帧间隔是序列级元数据，只用于生成训练帧的模糊；不读任何留出帧的图像、深度或位姿。每个条件的 `CONDITION_MANIFEST.json` 记录 numpy、opencv、Pillow 版本。
- **公共随机数（CRN）**：同一 (scene, kind, k) 在所有档位用同一个标准正态 z，只按 ℓ 缩放（试点 S02-2）。所以重复 k 的输入只由 (scene, kind, ℓ, k) 决定。
- **确定性种类**：`drift_scale`、`drift_yaw`、`blur` 没有随机数（输入与 k 无关），重复之间只差训练 seed k；`stride` 的"抽样 k" = 保留帧的偏移 k mod s。结果文档注明这 4 种的"重复"含义不同。
- 每个条件写 `pert.npz`（z、逐帧扰动量、干净与输入位姿、逐帧统计）和 `pert_stats.json`（请求 ℓ、实测 ℓ̂ 和 §4.2 表里的全部记录量），sha256 写进 `CONDITION_MANIFEST.json`。

### 4.2 定义表（数学定义、单位、请求 vs 实测）

| κ | 请求量 ℓ（单位） | 定义（j 为训练帧，时间顺序；n = 训练帧数） | 实测 ℓ̂（横轴） | 另外记录 |
|---|---|---|---|---|
| `pose_rot` | RMS 旋转角（°） | r_j = (ℓ_rad/√3) z_j，z_j ~ N(0, I₃)；R'_j = R_j·Exp([r_j]×)（OpenCV 相机系右乘，Rodrigues，float64）；C'_j = C_j | √(mean_j angle(R_jᵀR'_j)²)（°） | 最大角；ATE、RPE（§5.3，对齐前的输入位姿）；平均重投影位移 d̄（px，全部训练帧，§4.4 的算法） |
| `pose_trans` | RMS 平移（cm） | t_j = (ℓ_m/√3) z_j（世界系）；C'_j = C_j + t_j；R'_j = R_j | √(mean_j ‖C'_j − C_j‖²)（cm） | 同上 |
| `drift_scale` | 尺度偏差 ε（%） | 锚定第一个训练帧：C'_j = C_0 + (1+ε)(C_j − C_0)，R'_j = R_j（= 把相邻帧的相对平移乘 1+ε 后累加）；ε = ℓ/100 | 100·(c − 1)，c = 把**干净**中心映到**输入**中心的 Umeyama 相似变换（src = 干净、dst = 输入）的尺度（锚定在 C_0 时精确等于 1+ε） | 逐帧路径长 s_j 与位置误差 ‖C'_j − C_j‖（cm）随 s_j 的累积、终点误差；d̄ |
| `drift_yaw` | 每米偏航（°/m） | u = 干净训练相机 GL y 轴（= −OpenCV y 列）均值归一化（世界系，与 nerfstudio `up` 定向相同的"上"）；s_0 = 0，s_j = s_{j−1} + ‖C_j − C_{j−1}‖（训练轨迹累积路径长，m）；ψ_0 = 0，ψ_j = ψ_{j−1} + ℓ·(s_j − s_{j−1})（带符号增量，**不回绕**）；R_u(ψ) = Exp([u·ψ_rad]×)（绕 u 的右手旋转）；R'_j = R_u(ψ_j)·R_j；C'_0 = C_0，C'_j = C'_{j−1} + R_u(ψ_j)(C_j − C_{j−1}) | κ̂ = Σψ̂_j s_j / Σs_j²（过原点最小二乘，°/m），ψ̂ 由输入朝向恢复：W_j = R'_j R_jᵀ，ψ̂_0 = sang(W_0)，ψ̂_j = ψ̂_{j−1} + sang(W_j W_{j−1}ᵀ)；sang(W) = atan2(v·u, (tr W − 1)/2)，v = ½(W₃₂−W₂₃, W₁₃−W₃₁, W₂₁−W₁₂)（单步增量 < 180°，对绕 u 的旋转精确） | ψ_j 与位置误差随 s_j 的累积、终点误差；d̄ |
| `blur` | 曝光时间 τ（s） | 见 §4.3 | τ（确定性，实测 = 请求） | 模糊位移均值和 90 分位（px）、有效投影覆盖率、源深度有效率（分开字段）、采样数 M、时间越界次数 |
| `exposure` | log₂ 增益离散度 σ_EV（EV） | g_j = ℓ·z_j（每帧一个 z_j ~ N(0,1)，逐帧流 j）；线性光 L' = 2^{g_j}·L，裁到 [0,1]，sRGB 编码 | 训练帧 g_j 的总体标准差（ddof 0，EV） | 增益范围 [min g_j, max g_j]、新截断比例（L' > 1 且 L < 1 的值 / L < 1 的值）、从图像估计的 ĝ_j（中间调像素 log₂ 比的中位数）与 g_j 的最大差 |
| `noise` | 噪声标准差 σ（8 位 DN） | I' = clip(rint(I + ℓ·z), 0, 255)，z 逐像素逐通道 ~ N(0,1)（逐帧流 j） | 全部训练帧 (I' − I) 的总体标准差（DN） | 截断比例（I + ℓz < −0.5 或 ≥ 255.5 的值占比） |
| `stride` | 保留间隔 s（整数） | 在冻结的干净训练名单（时间顺序，位置 p）中保留 p ≡ k (mod s) 的帧 | s | 保留帧 ID、相邻保留帧平均/最大间距（cm）、平均相邻旋转（°）、保留帧数 |

- 名义值 ℓ 一律取 3 位有效数字（`float(f"{x:.3g}")`），stride 为整数。命名 `<scene>_<kind>_<level><unit>[_k<k>]_<arm>`，小数点写 `p`（如 `fr1_pose_rot_0p0141deg_k0_fixed`）；干净 = `<scene>_clean_k<k>_<arm>`。

### 4.3 运动模糊模型（RB §1 blur，问题 3）
- 轨迹：该场景 `groundtruth.txt`（约 100 Hz）插值：平移线性、旋转 SLERP；查询时间越界时夹到端点并计数。
- 帧 j 的参考时刻 t0 = 其 RGB 时间戳（作为曝光中点的假设，记录）。采样时刻 t_m = t0 − τ/2 + τ(m + 0.5)/M，m = 0..M−1。相对位姿 P_m = P(t0)⁻¹P(t_m)。
- 像素坐标约定：像素 (列 x, 行 y) 的中心坐标就是 (x, y)（与 TUM/OpenCV 内参的 cx、cy 同一约定，不加 0.5）。每个像素 u 用干净深度 D(u)（米）反投影成参考相机系点 X_u（D 不在 [0.1, 5.0] m 时用该帧有效深度的中位数代替，并计数；该帧没有任何有效深度 → 生成报错停下）；投影到 t_m 相机：(u_m, z_m) = π(K, P_m⁻¹X_u)；**有效样本** ⇔ z_m > 0 且 0 ≤ u_m ≤ W−1 且 0 ≤ v_m ≤ H−1；在线性光的干净图像上双线性采样 L(u_m)（左上邻 x0 = min(⌊u⌋, W−2)、y0 = min(⌊v⌋, H−2)，权重按 u − x0、v − y0）；B(u) = 有效样本的均值；没有有效样本的像素保持 L(u) 并计数；sRGB 编码（rint）。（这是对称曝光窗下"向前流"近似：忽略遮挡和视差引起的深度变化，结果文档注明。）
- M = clamp(⌈2·p99(端点模糊长度)⌉, 16, 256)；端点模糊长度 = ‖u(+τ/2) − u(−τ/2)‖，只在两个端点都是有效样本的像素上取；百分位用 `numpy.percentile`（默认线性插值）；该集合为空 → M = 16，p99/均值/90 分位记 NaN 并计数。
- **有效投影覆盖率**（RB 问题 3 的修正）= Σ_m #{u: z_m > 0 且 u_m 在图内} / (像素数 × M)；源深度有效率 = D(u) ∈ [0.1, 5.0] 的比例，**单独字段**。
- fr1 用去畸变后的图像和内参 K'；fr3 用 WP1 内参。

### 4.4 起点探测规则（RB §1 step 1、PLAN §5 档位；R7）
- **探测帧**：干净训练名单（时间顺序，n 帧）中位置 p_i = round(i·(n−1)/7)，i = 0..7（8 帧）。
- **探测阶梯**：λ_m = u_κ·2^{m/4}（四分之一倍频程），u_κ = 该种类单位的 1（° / cm / % / °/m / s / EV / DN）；m_hi = ⌊4·log₂(ℓ_ceil,native)⌋（原生上限，§4.5），m_lo = m_hi − 80（上限以下 20 个倍频程）；从 m_lo 起逐个向上探测，直到首次满足门槛。**终止与报错**（都停下报告，不猜）：m_lo 处已满足门槛；到 m_hi 仍未满足时再探测原生上限 ℓ_ceil,native 本身（记入探测表），它满足 → ℓ0 = ℓ_ceil,native（此时 6 档退化为同一值，按 §4.6 的复核停下报告），仍不满足 → "上限内不可分辨"；ḡ ≤ 0 或非有限；某个探测帧没有有效深度点或投影后没有保留点（几何类）；效应值非有限。随机种类用 k = 0 的流。探测表（每个 λ_m 的效应值）全部写进 `levels.json`。
- **图像类门槛**（`blur`、`exposure`、`noise`）：8 个探测帧全部像素、通道上 (I' − I) 的 RMS ≥ **0.5 DN**。
- **几何类门槛**（4 种位姿/漂移）：平均重投影位移 d̄ ≥ **0.5 / ḡ px**。d̄：在探测帧上以 8 px 步长（像素坐标 (8a, 8b)，从 (0,0) 起）取干净深度 ∈ [0.1, 5.0] m 的点，用干净位姿反投影到世界、用输入位姿投影回同一帧，位移 = ‖u' − u‖；投影深度 ≤ 0.1 m 的点剔除并计数，出图但深度 > 0.1 m 的点保留；帧内取均值、再对 8 帧取均值（试点 d_px 的定义，换成该场景内参）。ḡ = 8 个探测帧的平均亮度梯度：Y = 0.299R + 0.587G + 0.114B（8 位干净图），内部像素中心差分 g = √(((Y[x+1]−Y[x−1])/2)² + ((Y[y+1]−Y[y−1])/2)²)，帧内均值再取 8 帧均值（DN/px）。漂移类的 d̄ 用整条训练轨迹的漂移后位姿，只在探测帧上测。
- **起点** ℓ0 = 满足门槛的最小阶梯值。`stride` 的 ℓ0 = 2。
- 粗估（只为说明量级，不冻结）：ḡ ≈ 5.3–5.7 DN/px → 几何门槛约 0.09 px，旋转起点约 0.01°、平移约 0.04 cm；噪声起点约 0.5 DN。

### 4.5 上限（RB configured ceilings，R8，全部沿用；S02-1）

| κ | 原生上限 ℓ_ceil,native | 附加上限 |
|---|---|---|
| `pose_rot` | 30°（RB 的 "rotation σ ≤ 30°" 按我们的横轴 RMS 角解读，记录） | 探测帧 d̄ ≤ W/4（W = 该场景训练图像宽度：fr3 640，fr1 = roi 宽） |
| `pose_trans` | 100 cm（同上，按 RMS） | d̄ ≤ W/4 |
| `drift_scale` | 50% | d̄ ≤ W/4 |
| `drift_yaw` | 90°/m | d̄ ≤ W/4 |
| `blur` | 一个源帧间隔 = 该场景原始 `rgb.txt` 相邻时间戳差的中位数（粗算 fr3 0.03215 s、fr1 0.03208 s） | — |
| `exposure` | 4 EV | — |
| `noise` | 0.5（0–1 尺度）= 127.5 DN | — |
| `stride` | 每个用到的 k（≤ 3）都保留 ≥ 2 帧 | 档位固定 {2,4,8,16,32,64}；fr3 n=186：s=64 保留 3 帧；fr1 n≈215：4 帧 |

ℓ_ceil 的取法：候选集 = {λ_m : ℓ0 ≤ λ_m < ℓ_ceil,native} ∪ {ℓ_ceil,native}（原生上限本身也在 8 个探测帧上实测），按升序；没有附加上限的种类 ℓ_ceil = ℓ_ceil,native；几何类从 ℓ0 起向上找**第一个**使 d̄ > W/4 的候选，ℓ_ceil = 它前一个候选（之前所有候选都 d̄ ≤ W/4）；没有越过 → ℓ_ceil = ℓ_ceil,native。若第一个越过的就是 ℓ0（ℓ_ceil < ℓ0）→ 停下报告。d̄ 或模糊效应不一定单调（偏航、模糊）：规则只看"第一次越过"，确定性；整张探测表记录下来供结果文档说明。

### 4.6 粗网格档位（6 档，冻结的生成规则；R6、R19 — 档位间距「待编排者确认」）
- **推荐（写入本计划，选项 A）**：x_j = ℓ0 · (ℓ_ceil/ℓ0)^{j/5}，j = 0..5（比值 r_κ = (ℓ_ceil/ℓ0)^{1/5}，按 §4.4 粗估 r 约 2.3–4.5）；生产档位 ℓ_j = round3(x_j)，但 ℓ_0 在第 3 位有效数字上**向上**取整、ℓ_5 **向下**取整（保证 ℓ_0 ≥ ℓ0、ℓ_5 ≤ ℓ_ceil）。`stride` 例外：{2,4,8,16,32,64}。
- **取整后复核**（`levels.json` 生成时）：在 8 个探测帧上重测全部 6 个生产档位：ℓ_0 的效应 ≥ 门槛；几何类每档 d̄ ≤ W/4；每档 ≤ 原生上限；6 档严格递增且 k = 0 的输入哈希互不相同。任一不满足 → 停下报告（不就地改规则）。
- 理由：PLAN §5 同时要求"从可分辨的最小扰动开始""按 2 倍取 6 档""一直覆盖到崩溃"。按 RB 的可分辨门槛（约 0.09 px，§4.4），2 倍 × 6 档只覆盖 32 倍：旋转约 0.01°→0.3°、平移约 0.04→1.3 cm、噪声 0.5→16 DN；试点的旋转 1–2° 突降、4° 掉 8.5 dB 都在范围外，多数种类连 onset 都可能到不了。三条要求不能同时满足；推荐保留"可分辨起点"（RB 规则）和"6 档 × 2 次重复"（D6，预算不变），放弃"严格 2 倍"，让 6 档按等比铺到 RB 的 configured ceiling（RB 自己的搜索边界）。
- 选项 A 的代价（结果文档照写）：粗网格上 onset 只能定位到一个 r 倍（约 2.3–4.5 倍）的区间；加密只取一个几何中点，最好也只能缩到 √r（约 1.5–2.1 倍，与 RB 的倍增分辨率相当），中点档 mixed 时区间不缩；r > 2 可能一步跨过很窄的过渡区（相邻两档一稳一崩）；靠近上限的 1–3 档很可能全部崩溃，这些 run 只提供"两个相邻 poor 档"（RB 的 collapse 证据），对 onset 没有信息。
- **状态**：本计划按选项 A 冻结（**编排者 2026-12-02 确认，DECISIONS O1**；用户可在 s03 生成 `levels.json` 之前改选）；选 B 或 C 是一次计划修订（§15），必须在 s03 生成 `levels.json` 之前做（那时仍没有任何 v2 数据），只改本节和 §9 的计数。
- **备选 B（PLAN 字面）**：ℓ_j = ℓ0·2^j；预计多数种类"在测试范围内未观察到"onset/collapse。**备选 C**：ℓ_j = ℓ0·2^j 但档数延长到 ℓ_ceil（每种约 9–12 档）；覆盖完整、分辨率 2 倍，粗网格 run 数约翻倍（约 +150–200 run）。
- 档位在 s03 由 `levels.json`（每场景：ℓ0、ḡ、探测表（每个阶梯值的效应）、ℓ_ceil 与约束来源、r、6 个档位、每档 k=0 的输入哈希）生成，`levels.lock.json` 锁定；**之后不因任何结果改动**。若相邻两档 round3 后相同或输入哈希相同 → 停下报告（不就地改规则）。

### 4.7 RB 的 5 个代码问题（PLAN §5、R14）：实现要求与负对照（s03/s04 离线，负对照必须被检出、退出非零）

| # | 问题 | 实现要求 | 负对照 |
|---|---|---|---|
| 1 | 稀疏相机对齐 | `align_se3(P, Q)`（§5.2）：P 与 Q 逐位相同 → 恰为单位阵；n ≥ 3 且中心不共线（中心矩阵去均值后第二奇异值 ≥ 1e-3·第一奇异值）→ 中心上的 Umeyama（无尺度，反射修正）；否则（n = 2、共线、n = 1）→ R = 投影到 SO(3)(Σ_j R_Qj R_Pjᵀ)（SVD，行列式修正），t = mean(C_Q) − R·mean(C_P)。单元测试：随机已知 SE(3) 作用于 N = 50 个位姿后恢复误差 ≤ 1e-9；两个相同位姿 → 修正量逐位为单位阵；5 个共线中心 + 已知绕该线旋转 → 恢复 ≤ 1e-9 | 固定夹具：Q = 两台相机，中心 (0,0,0)、(1,0,0) m，朝向 I 与 R_y(30°)；P = 把 Q 整体绕 x 轴（两中心的连线）旋转 90°（中心不变、朝向变）。正确实现恢复 R_x(−90°)（误差 ≤ 1e-9）；"只用中心做 Umeyama"的变体看不见绕连线的旋转，返回单位阵（误差 90°）→ 检出。共线夹具（5 台）同理 |
| 2 | 偏航累积 | ψ 按带符号增量累加，不回绕；ψ̂ 从输入朝向逐步恢复（§4.2 的 sang 增量求和）；检查：κ̂ 与 ℓ 相对差 ≤ 1e-6，|ψ̂_j − ψ_j| ≤ 1e-6°，κ>0 时 ψ 单调 | 固定夹具：u = (0,0,1)，226 台相机沿 x 轴每 0.1 m 一台（22.5 m），朝向 I，ℓ = +15°/m（终点 337.5°）。RB 报告的历史错误变体 = 对每帧取主值偏航角 wrap(sang(W_j)) ∈ (−180°, 180°] 再回归：恢复的斜率与 15°/m 相差 > 1°/m → 检出；正确实现相差 ≤ 1e-6 相对 |
| 3 | 模糊覆盖率 | §4.3 的覆盖率在曝光采样点上统计（有效样本：z > 0 且在图内）；源深度有效率单独字段 | 固定夹具：640×480、K = (500, 500, 319.5, 239.5)、常数深度 2 m 全部有效、相机在曝光窗内沿 x 匀速平移使端点位移为 ±320 px（采样点水平位移 d_m 在 [−320, 320] px 均匀）；解析覆盖率 = mean_m #{x ∈ 0..639 : 0 ≤ x + d_m ≤ 639} / 640（测试里逐 m 精确计算）；实现与解析值差 ≤ 1e-9；"用源深度有效率当覆盖率"的变体给 1.0 → 检出 |
| 4 | test 上不重算阈值 | 判定阈值只在 val 上算、写进 `calibration.json` 和 `val_frozen.json` 并锁定（§6.5）；test 评分只读它们（记录 sha256），不重算 q_min、带宽、poor 截断、q_low；interaction 声称要求每个四元组的干净 run 与扰动 run 同 seed | 固定合成夹具：5 个干净参照的 val 表使 q_min^val = 0.6，test 表使在 test 上重算的 q_min = 0.4；一个被评 run 在 test 上 q = 0.5。(i) 正确实现判 degraded（0.5 < 0.6）；重算变体判 stable → "所用阈值 = calibration.json 的值"和判定都失败 → 检出；(ii) 已知坏输入：逐视角 SSIM = 干净最小值 − 0.05（val 与 test），平均 SSIM 低于 poor 截断 → 必须判 degraded 且 poor；(iii) 四元组里干净 run 的 seed ≠ k → 拒绝 |
| 5 | 训练坐标 | §2.4 的固定变换只读干净训练相机 | §2.4 N2：固定平移向量 (+0.01, 0, 0) m 加到 val 第一个帧和 test 第一个帧的中心 → norm 逐位不变；"全部帧"变体的中心 = 全部相机中心均值，必然改变（均值移动 0.02/N m）→ 检出 |

---

## 5. 评估：留出视角、对齐、ATE/RPE、位姿导出（S02-8，事实 F1）

### 5.1 渲染哪些位姿
- 两组都用同一个评估脚本，从 `slim.ckpt` 加载，eval 模式。**未对齐分数**：留出视角用 dataparser 给的干净位姿（nerfstudio 默认行为；`SO3xR3` 的偏移只作用于训练相机，`splatfacto.py:543-547`）。
- **对齐分数**：令 P = 模型最终使用的训练相机（`fixed`：输入位姿；`so3`：优化后位姿，§5.4），Q = 干净训练位姿（都在米制世界、OpenCV c2w），A = `align_se3(P, Q)`（把地图坐标系映到真值）。对齐后渲染留出视角的位姿 = A⁻¹·c2w_gt（把真值留出相机搬进地图坐标系），再经 §2.4 的 (T, s) 换成场景坐标，构造 `Cameras` 渲染。A 只用训练相机算，不看任何留出信息。
- **主分数**：位姿类（4 种，两组）用对齐分数，未对齐分数并列保存和报告（RB §2 "keep unaligned scores"）；其他种类和 `fixed` 干净参照 P = Q 逐位相同 → A = I，对齐分数 = 未对齐分数（只算一次，标 `identity`）。`so3` 的干净参照 A ≠ I，用对齐分数。
- (a)(b)(c) 都对两种分数各算一遍；调度（加密、联合轴）只用主分数。

### 5.2 `align_se3`
见 §4.7 问题 1。Umeyama 无尺度（"保持尺度"，PLAN §7、RB §2）。记录 A、所用分支、对齐后中心残差 RMS。

### 5.3 ATE / RPE（训练相机）
- ATE_trans（cm）= √(mean_j ‖R_A C_Pj + t_A − C_Qj‖²)；ATE_rot（°）= √(mean_j angle(R_Qjᵀ R_A R_Pj)²)，A 同 §5.2。
- RPE：干净训练名单里相邻两帧 (j, j+1)：E_j = (Q_j⁻¹Q_{j+1})⁻¹(P_j⁻¹P_{j+1})；RPE_trans（cm）= √(mean ‖t(E_j)‖²)，RPE_rot（°）= √(mean angle(E_j)²)（不对齐，相对量）。`stride` 不进位姿优化组，不需要按保留帧定义。
- "优化前" = 输入位姿 vs 干净；"优化后" = `so3` 的优化位姿 vs 干净；`fixed` 的优化后 = 优化前。两组都写进 `trajectory.csv`。

### 5.4 优化位姿的导出与单位换算
- 在评估进程里调用 nerfstudio 的 `collect_camera_poses(pipeline)`（`exporter_utils.py:329-352`，即 `ns-export cameras` 的同一函数，对训练相机调 `apply_to_camera`）取场景坐标 3×4 c2w（GL），**按训练帧文件名**（`file_path`）与干净真值和输入位姿逐个对应（不假设顺序）；换回米制世界：R_w = R_Tᵀ R_sc，C_w = R_Tᵀ(C_sc/s − t_T)，再 GL→CV（右乘 diag(1,−1,−1)）。
- 交叉检查（s04 在冒烟 run 上）：checkpoint 的 `pose_adjustment` + `exp_map_SO3xR3` 自己重算的位姿与上面导出的差 ≤ 1e-5（场景单位）；零偏移 → 导出 = 输入（≤ 1e-6 m）；干净位姿正变换再逆变换往返 ≤ 1e-6 m。

### 5.5 代价（WP4 数据，PLAN §7）
每个 run 记录 §3.6 的训练 wall 时间、峰值显存、高斯数；`so3` 与配对 `fixed` 的差按主机分开报告（4060 Ti 与 4090 的时间/显存不可直接比较，va README）。

---

## 6. 评分（冻结；S02-2）

### 6.1 干净参照与 leave-one-out
每个 (scene, arm) 有 5 个干净参照（seed 0–4，va 上训练）。对 val（以及 s11 起的 test）上每个视角 v，记 SSIM_c(v)、PSNR_c(v)、MAE_c(v)、cov_c(v)。

### 6.2 (a) SSIM 视角保留率（唯一决定调度的判据）
- 对任一 run x（扰动 run、或作为被评者的干净参照）和 4 参照集 𝒞_c：pass_c(v) = [SSIM_x(v) ≥ min_{r∈𝒞_c} SSIM_r(v)]，q_c(x) = mean_{v∈V} pass_c(v)。
- 扰动 run：q(x) = (1/5)Σ_{c=0..4} q_c(x)（5 组平均）。干净参照 c 的留一值：q_LOO(c) = q_c(c)（用其余 4 个作参照）。
- 校准量（val）：q_min = min_c q_LOO(c)；q_range = max_c q_LOO(c) − q_min；带宽 w = max(q_range, 1/|V|)。m_c = 干净参照 c 的平均 SSIM（对 V 取均值）；m̄ = mean_c m_c；m_min、m_range = max − min；**poor 截断** c_poor = m_min − m_range（绝对 SSIM）；另存相对版 δ_poor = c_poor − m̄（只用于 test 上的次要列，§6.5）。
- 一次重复 x 的类别：**stable** ⇔ q(x) ≥ q_min；否则 **degraded**。degraded 且同时满足 m_x ≤ c_poor **且** q(x) ≤ q_low + w → **poor**，其中 c_poor = m_min − m_range（val 校准的**绝对** SSIM 截断，RB §2），q_low = 该 (scene, arm, κ, 分数类型) 在**最终 val 运行集**（s10 结束、清单锁定前的全部成功重复）上的 q 最小值（RB "lowest observed for this disturbance"）。q_low 只在最终评分时算一次并写进 `val_frozen.json`（§6.5）；该单元没有任何成功重复 → q_low 记"不可用"，poor 不可判定，collapse 记"证据不足"；加密和联合轴只用 stable/degraded，不用 poor，所以不受它影响。
- **非有限值与缺失（冻结）**：评估脚本必须为 V 的每个视角都给出结果，缺视角 = 该 run 检查失败（按 §8.5 重试）。某视角 SSIM 非有限 → 该视角在 (a) 中不合格，并在求 m_x 时按 −1（SSIM 下界）计；PSNR 非有限 → 在均值中按 0 dB 计；LPIPS 非有限 → 在均值中按 1 计；全部计数并报告。干净参照的 SSIM/PSNR/LPIPS 出现任何非有限值 → 干净检查失败（§8.3）；深度的逐视角 NaN（该视角没有有支撑像素）不算干净检查失败，按 §6.7 把该视角从 (c) 中剔除。|V| = 0 不可能（划分计数门）；出现即停。
- 图上把干净参照画成"leave-one-out，4 参照"的点（RB 要求的标注）。

### 6.3 档位判定（票数规则，RB §2 "lead by two"；R6）
记某档 n 次重复中 nS 个 stable、nD = n − nS 个 degraded、nP 个 poor：
- **reproducibly stable** ⇔ nS − nD ≥ 2；**reproducibly degraded** ⇔ nD − nS ≥ 2；否则 **mixed**。
- **reproducibly poor** ⇔ nP − (n − nP) ≥ 2。

| n | stable | degraded | mixed | poor（另判） |
|---|---|---|---|---|
| 0（全部失败） | — | — | 记 **missing**（调度时当作 mixed，但不给它补重复；§7.2） | 否 |
| 1（失败缺一） | — | — | 恒为 mixed（证据不足） | 否 |
| 2（粗网格） | 2–0 | 0–2 | 1–1 | 2 个都 poor |
| 3（加密后） | 3–0 | 0–3 | 2–1、1–2 | 3 个都 poor |
| 4（混合档补 2 次后） | 4–0、3–1 | 0–4、1–3 | 2–2 | ≥ 3 个 poor |

- 与 RB 的不同（R6）：RB 在重复不一致时一直加到 5 次；我们只做一轮加密，最多 4 次重复。所以 3 次重复下 2–1 仍是 mixed，2 次下 1–1 是 mixed；结果文档把这类档写成"在 n 次重复下不可复现（mixed）"，不写"稳定"或"下降"，并说明更多重复可能改变判定。

### 6.4 onset 与 collapse（RB §2）
对一个 (scene, arm, κ, 分数类型)，按 ℓ 升序取全部已跑档（粗 + 加密）；missing 档（0 个成功重复）不参与判定，但在报告中列出。所有档都 missing → 整个单元记"证据不足"（不写"未观察到"）。
- ℓ_D = 最小的 reproducibly degraded 档；ℓ_S = 小于 ℓ_D 的最大 reproducibly stable 档。**onset 区间** = (ℓ_S, ℓ_D]，用两端的实测强度范围（各重复 ℓ̂ 的最小–最大）报告，并列出区间内的 mixed 档。
  - 没有 degraded 档 → "onset 在可评估的测试范围内未观察到"，给出最强的**非 missing** 档；若它就是 ℓ_ceil 注明"到达 configured ceiling"，若它之上还有 missing 档则写"更强的档证据不足"。
  - 有 ℓ_D 但它下面没有 stable 档 → "onset 不高于最小测试档 ℓ_D"（区间 (0, ℓ_D]）。
  - ℓ_D 之上出现 reproducibly stable 档 → 标"后续恢复"，逐个列出。
- **collapse**：最小的 ℓ_P 使 ℓ_P 和紧邻的下一个已跑档都 reproducibly poor（两个相邻的 reproducibly poor 档 = 低性能区，RB）。没有 → "collapse 在测试范围内未观察到"；只有最强档是 reproducibly poor → "最强档 poor，但上限内没有第二个档可测"（停止原因 input bound）。collapse 之上的非 poor 档标为恢复。
- 措辞：onset/collapse 只在这些档位、这些重复下成立；粗网格比值 r 和单轮加密决定了分辨率（§4.6、§7.2），结果文档写出区间宽度。

### 6.5 `calibration.json`（s06 锁定）
- 内容（每个 scene × arm × 分数类型）：val 视角名单及顺序（= views/split 锁里的名单）；5 个干净参照的 run id、seed、主机、逐视角指标文件的 sha256；逐视角 SSIM/PSNR/LPIPS/MAE/cov 的 5×|V| 表；q_LOO[5]、q_min、q_range、w；m[5]、m̄、m_min、m_range、c_poor、δ_poor；PSNR 每 run 均值和 5 个的均值、范围；(c) 的 qd_LOO[5]、qd_min（§6.7）；`rules.json` 的 sha256；生成脚本 sha256；时间。
- 锁定：s06 在 5+5 个 va 干净参照全部完成、干净检查（§8.3）全部通过后写 `calibration.json` 和 `calibration.lock.json`（sha256），**在 s07 的第一个扰动 run 被评分之前**；之后只读。tool 上的 10 个跨机器干净 run 不进入校准。
- `val_frozen.json`（s10 结束后、清单锁定前写，sha256 进 `manifest.lock.json`）：每个 (scene, arm, κ, 分数类型) 的 q_low、最终 val 判定表、onset/collapse、(b) 交点、(c) 判定、`interaction_val.csv` 的 sha256。
- test（s11，清单锁定之后）：逐视角参照（min SSIM、max MAE、min cov）由同 5 个干净参照的 **test** 指标给出（RB "each test view needs its own clean references"）；q_min、w、c_poor、q_low（来自 `val_frozen.json`）、qd_min 等**全局阈值原样用 val 的值**，不重算（RB 问题 4）。poor 在 test 上 ⇔ degraded 且 m_x^test ≤ c_poor 且 q^test(x) ≤ q_low^val + w（RB 的规则）。次要列（标"探索性，不用于判定"）：m_x^test − m̄_test ≤ δ_poor 的相对版本（m̄_test = 5 个干净参照的 test 平均 SSIM 均值），因为 test 视角的难度与 val 不同（R23）。test 的干净参照 q_LOO 只作描述，不用于判定。

### 6.6 (b) PSNR −1 dB 实用阈值（只报告；试点 §7.2 的冻结定义）
- run 的 PSNR = 对 V 的逐视角 PSNR 取均值；ΔPSNR(ℓ) = mean_c PSNR_c（5 个干净参照）− mean_k PSNR_k(ℓ)（该档全部成功重复）；missing 档不在"已跑档"序列里（跳过，报告中列出）；序列为空（所有档都 missing）→ (b) 记"证据不足 / 不可用"，不套用下面的任何措辞。
- ℓ_tol^b = 最大的已跑档，使它和所有更小的已跑档都 ΔPSNR ≤ 1.0 dB；不存在 → "最小测试档已超过 1 dB"。交点：若 ℓ_tol^b 存在且不是最大档，在 ℓ_tol^b 与紧邻的更大已跑档之间按 log(实测强度均值) 线性插值得 ΔPSNR = 1 dB 的位置（标"插值"）；否则"无交点"（"测试范围内未超过 1 dB"）。`stride` 同样在 log s 上插值，报告为实数并标"插值"。两端实测强度均值相等或非正（log 无定义）→ "无交点（强度退化）"。PSNR 非有限按 §6.2 处理。

### 6.7 (c) 深度判据（只报告）
- 视角 v 对 4 参照集 𝒞_c 合格 ⇔ MAE_x(v) ≤ max_{r∈𝒞_c} MAE_r(v) **且** cov_x(v) ≥ min_{r∈𝒞_c} cov_r(v)；MAE_x(v) 为 NaN → 不合格。任一干净参照在 v 上 MAE 为 NaN → v 从 (c) 中剔除（所有 run 一致，记录）。某视角任一干净参照的覆盖率无定义（参考像素数 0）→ 同样剔除。剔除后没有视角 → qd 记 NaN，(c) 记"不可评估"。qd(x) = 5 组平均；qd_min = 干净参照留一值的最小值。按 §6.3 同样的票数规则给出"深度 stable/degraded"，只报告。
- 加覆盖率条件是对 PLAN §9 的细化（R22）：否则 MAE 可以因为只剩少数有支撑像素而"变好"。MAE-only 的合格率另列一列。
- 覆盖率 = 有支撑像素 / 参考像素（§3.3），每视角、每 run 均值都报告。

### 6.8 test 封存（PLAN §9、RB §2 Final test）
- 每个 run 的评估在同一进程里算 val 和 test：val 写进 run 目录；test 指标和 3 个 test 代表视角渲染**只写进 `sealed/`**，同时把 sealed 文件的 sha256 写进 run 记录（评估脚本自己算，不由人读）。同步脚本排除 `sealed/`（S00-2）。
- 不跑 `ns-eval`（它默认用 test 划分，事实 F7），也不让任何其他脚本读 `sealed/`；s04 的检查扫描所有脚本中对 `sealed` 路径的读取，只有 s11 的 `open_test.py` 可以。
- s11：全部 run 完成并通过检查 → `manifest.lock.json`（每个 run：id、状态、val 指标与 sealed 文件 sha256；calibration.lock 与 `val_frozen.json` 的 sha256）→ `test_opened.json`（时间、清单锁 sha256、calibration sha256）→ test 评分。时间戳顺序本身就是检查项。

---

## 7. 调度（冻结的确定性算法；S02-3）

### 7.1 输入哈希与去重
输入哈希 = sha256(规范 JSON：[(相对路径, 文件 sha256) 对条件目录里的 `transforms.json`、`sparse_pc.ply` 和全部**训练**图像/深度文件], arm, 两个 seed)。候选 run 的输入哈希若与已有 run 相同 → 跳过，停止原因 "identical input"（RB step 1）。同一档不同 k 的确定性种类输入文件相同、seed 不同 → 哈希不同，正常训练。

### 7.2 加密轮（PLAN §6 / F4 的确定性写法；每 (scene, κ) 最多 6 run，只对 `fixed` 组、只用主分数）
输入：粗网格 6 档（k = 0, 1）在 val 上的 §6.3 判定（用锁定的 calibration）。输出：`densify_plan_<scene>.json`（每个 κ 的 run 列表和理由），由 s04 的 `plan_densify.py` 计算、编排者核对后执行（不经人工判断）。

```
for each kind κ (fixed arm, primary score):
  V[j] = verdict of coarse level j (j = 0..5) ∈ {stable, degraded, mixed, missing}   # missing: 0 successful repeats
  jD = min{j : V[j] == degraded}               # None if no degraded level
  jS = max{j < jD : V[j] == stable}            # None if none (or jD is None)
  M(range) = [j in range : V[j] == mixed]      # missing levels never receive repeats
  runs = []
  if jD is not None and jS is not None:                                  # case A: bracket
      if jD - jS == 1:
          mid = midpoint(ℓ[jS], ℓ[jD])                                   # see below
          if mid is not None:
              runs += [(mid, 0), (mid, 1), (mid, 2)]
              stop = "A1: onset bracketed; midpoint + third repeats"
          else:
              stop = "A2: onset bracketed; no midpoint (resolution)"
          runs += [(ℓ[jS], 2), (ℓ[jD], 2)]                                # third repeat at both ends
      else:                                                              # only mixed/missing levels between
          runs += [(ℓ[jS], 2), (ℓ[jD], 2)]
          for j in M((jS, jD)) ascending, first 2: runs += [(ℓ[j], 2), (ℓ[j], 3)]
          stop = "A3: onset bracketed with non-reproducible levels between; repeats added"
  elif jD is not None:                                                   # case B: degraded, no stable below
      runs += [(ℓ[jD], 2)]
      for j in M([0, jD)) ascending, first 2: runs += [(ℓ[j], 2), (ℓ[j], 3)]
      stop = "B0: onset at or below the smallest tested level" if jD == 0
             else "B1: onset at or below ℓ[jD]; no reproducibly stable level below"
  elif all V[j] == missing:                                              # case D: nothing evaluable
      stop = "D: insufficient evidence (no successful coarse runs); no densify runs"
  else:                                                                  # case C: no degraded level
      j* = max{j : V[j] != missing}                                      # strongest evaluable level
      for j in M([0, 5]) descending, first 3: runs += [(ℓ[j], 2), (ℓ[j], 3)]
      base = "onset not observed up to ℓ[j*]" + (" = configured ceiling" if j* == 5
                                                 else "; levels above ℓ[j*] missing (insufficient evidence)")
      stop = ("C1: " + base + "; repeats added to mixed levels") if runs else ("C2: " + base + "; no densify runs")
  dedupe, in list order: drop a candidate whose (level, k) already ran or appeared earlier in the list,
      or whose input hash equals an existing run's or an earlier candidate's ("identical input", recorded)
  assert len(runs) <= 6
  write (κ, V, jS, jD, mid or reason, runs, stop) to densify_plan_<scene>.json and decisions.jsonl
```
- **几何中点** midpoint(a, b)：连续种类 = round3(√(ab))，条件：(b 档各重复 ℓ̂ 的最小值) − (a 档各重复 ℓ̂ 的最大值) ≥ 2·ℓ0（RB："gap ≥ twice the resolution"，分辨率 = 可分辨起点 ℓ0）且两端的实测范围不重叠；否则不加中点，停止原因 "resolution"。`stride` = 离 √(ab) 最近的、严格介于 a 和 b 之间的整数（并列取小的）；不存在 → "resolution"。
- 中点档用 k = 0, 1, 2（与已有档相同的 CRN 流）。加密后按全部重复重新判定，并按 §6.4 得到最终 onset/collapse；加密不再递归（只有一轮，D6）。每个 κ 的停止原因写进 `decisions.jsonl` 和 `onset_collapse.csv`。
- 预期：案例 A 相邻 → 5 run；上限 6 run（R20）。

### 7.3 位姿优化配对（PLAN §7、R9）
- 4 种位姿类 × 6 个粗网格档 × k ∈ {0,1} × 两场景，`so3` arm，**复用与配对 `fixed` run 完全相同的条件目录**（同一主机、同一文件、同一输入文件哈希；只有 arm 不同），seed 相同；外加每场景 5 个 `so3` 干净参照。只有配对的 `fixed` run 成功完成并通过检查时才排 `so3` 版本（RB "replay every successful fixed-arm input"）。加密档不配对（R9）。
- 不依赖 `fixed` 的结果数值（档位在 s03 已确定），但每个 `so3` run 要等它的 `fixed` 伙伴在 s07 成功完成并通过检查后才排队。

### 7.4 fr1 联合扰动（PLAN §8、R10；S02-16）
- 三对：(`pose_rot`, `blur`)、(`pose_trans`, `blur`)、(`exposure`, `noise`)。
- **轴的选取（确定性，`plan_joint.py` → `joint_axes.json`，用 fr1 `fixed` 组粗网格的主分数判定，s07 结束后）**：对每个轴 κ：用 §7.2 的 jD、jS：若都存在 → 档位 (ℓ[jS], ℓ[jD])（"最后可容忍""第一个已下降"）；若只有 jD → (ℓ[jD−1], ℓ[jD])（jD = 0 时用 (ℓ[0], ℓ[1])），标"无可容忍档"；若没有 jD → (ℓ[4], ℓ[5])，标"无已下降档"。只用粗网格档（PLAN §8 "粗网格上"），所以不必等加密结果。所选档在某个 k 没有成功的单一 run（missing/失败）→ 该 k 的四元组记"不完整"，不另补 run。
- 2×2 网格（低/高 × 低/高）× k ∈ {0,1} = 每对 8 个新训练 run；四元组的干净 run = `fr1_clean_k<k>_fixed`，单一 run = 已有的粗网格 run（同 k）。
- 叠加顺序 stride → blur → exposure → noise → pose → drift（RB）：图像类按 blur → exposure → noise 依次作用于前一步的 uint8 图像；位姿类作用于位姿；PLY 用最终的图像颜色和位姿。每种扰动用自己的流（§4.1）。实测强度对每个分量单独记录。
- **交互判定**（只用 val 定规则，test 在 s11 原样套用）：Δ_X,k = m_clean,k − m_X,k（平均 SSIM 的下降，同 k 配对）；I_k = Δ_AB,k − (Δ_A,k + Δ_B,k)。一个格子"有交互" ⇔ 两个 k 的四元组都完整（4 个 run 都成功，干净 run 的 seed = k，否则拒绝）且 |I_0| > m_range、|I_1| > m_range（m_range = fr1 `fixed` 的干净 SSIM 范围，calibration）且符号相同；I > 0 写"联合损失大于两单项之和"，I < 0 写"小于"。不满足 → "未检出交互"。不做 RB 的减半/细化后续（R10），未测区域留空。

---

## 8. 主机、队列、跨机器、磁盘、失败（S02-10）

### 8.1 槽位与分配
- 3 个 GPU 槽位：`tool_gpu0`（RTX 4060 Ti 16 GB）、`va_gpu6`、`va_gpu7`（RTX 4090 24 GB，`CUDA_VISIBLE_DEVICES=6`/`7` 在 activate **之前**设，VRAM 用 `nvidia-smi -i 6/7` 采样）。每槽位同一时间一个 job；每台主机一个队列进程，槽位锁文件 `wp2v2/.slot_<name>.lock`；tool 另外只读检查其他子实验的 GPU 锁（`wp1/.gpu.lock`、`wp2/.gpu.lock` 等，试点做法）。
- 分配约束：(i) 校准用的 5+5 个干净参照（每场景）全在 va；跨机器检查的 5 个（每场景）在 tool；(ii) **所有 `so3` run（干净参照 + 配对）都在 va**，它们的 `fixed` 配对伙伴（4 种位姿类的粗网格 run）也在 va（同一条件目录，§7.3）——tool 只跑不配对的 run（图像类、stride、加密、联合、跨机器）；(iii) 跨机器检查（§8.2）不通过的场景不分配到 tool。
- 分配算法（确定性，`assign_queue.py`）：d(slot, run) = s05 实测的该主机、该 arm 每 run 平均时间（s05 之前用 §9 的假设值）。把本步的 run 按 (−d(va, run), run_id 字典序) 排序；依次把每个 run 放到其允许槽位中"当前累计负载 + d(slot, run)"最小的槽位，平局按槽位顺序 `va_gpu6` < `va_gpu7` < `tool_gpu0`。每个槽位按分到的顺序串行执行。分配表写进 `queue_<step>.json`，执行中不改。某槽位故障或停机 → 它尚未开始的 run 用同一算法在其余允许槽位上重分（以各槽位当时的剩余负载为起点），记进 `decisions.jsonl`。
- 条件数据在训练它的主机上由同一份脚本生成（CPU，队列的 make 阶段或批量预生成），前提是 s05 的跨主机确定性检查（§8.2）逐字节相同；否则全部条件数据改为只在 va 生成，tool 的 run 用原样拷贝（sha256 复核）；干净场景数据（划分、norm、fr1 去畸变图、干净 PLY、views）只在 tool 上生成一次，原样拷到 va 并核对 sha256（S02-17）。
- 代码：s03/s04 在 tool 的 `wp2v2/scripts/` 写，经本地中转原样拷到 va（不改字节；脚本用自身位置推导工作区路径，不硬编码主机路径），两边 `scripts/` 每个文件 sha256 相同是每一步开跑前的门（S02-19）。

### 8.2 跨机器检查（R11、F5）
- tool 上每场景 5 个 `fixed` 干净参照（seed 0–4，与 va 的同 seed）当作"扰动 run"用 va 的 calibration 评分：**通过** ⇔ 5 个中至少 4 个是 stable（(a)，即 reproducibly stable：nS − nD ≥ 2 且 nS ≥ 4）**且** tool 5 个 run 的平均 val PSNR 落在 [va 最小 − va 范围, va 最大 + va 范围] 内。
- 另外记录（不设门）：同 seed 的 tool − va 差（PSNR、SSIM、depth MAE、高斯数）。
- 不通过：该场景的所有 run 只在 va 上跑（tool 只跑另一场景或闲置），写进 DECISIONS；不调任何设置。`so3` 组没有跨机器检查（F5 只规定 fixed 组 10 个），因此 `so3` run 全部在 va（§8.1 约束 ii），`so3` 的扰动 run 与其校准参照总在同一主机类型上。
- 跨主机数据确定性（s05）：同一批代表性条件（每种 κ 在每场景最低档和最高档、k = 0，加干净条件）在两台主机上各生成一次，要求全部文件**逐字节相同**。不相同 → 记录差异（像素差最大值与占比、位姿/点云最大差），并按 §8.1 改为只在 va 生成条件数据（不放宽、不按容差接受）；每个 run 的 `run_meta.json` 都记录生成主机。

### 8.3 干净检查（PLAN §11.4、RB Steps 4–8）
对每个已有的干净参照（`fixed`：va 和 tool；`so3`：只在 va），val 上：RGB 偏移（渲染与 GT 亮度图的 `cv2.phaseCorrelate` 位移模长）中位数 ≤ 3 px；有支撑像素上 median(预测/GT 深度)（全部 val 视角汇总）∈ [0.95, 1.05]；平均 PSNR ≥ 15 dB；平均深度覆盖率 ≥ 0.5。任一不过 → 停下报告（`check_clean/`），不改阈值。

### 8.4 磁盘（R16）
- 每个 run 的占用在 s05 实测（slim.ckpt + 条件数据 + 渲染 + 日志）。**开跑门**（每一步开始前，每台主机）：空闲 ≥ 本步分配到该主机的 run 数 × 实测单 run 占用 × 1.5 + 30 GB，且 va 另外 ≥ 150 GB（RB 原值，共享盘）。**运行门**：任一主机空闲 < 30 GB → 该主机的队列在当前 run 结束后停止（RB）。tool 不用 RB 的 150 GB 启动门（138 GB 空闲，s00），改用上面的按需估计，理由：精简 checkpoint、只存代表视角渲染、图像类条件可在 run 后删除（见下）。
- 图像类条件的训练图像（每条件约百 MB 级）在该条件所有 run（含配对、联合复用）完成、输入哈希已记录后可以删除，保留 `CONDITION_MANIFEST.json`（含每个文件 sha256）和生成命令；需要时可由冻结脚本逐字节重建（s03 的确定性测试保证）。

### 8.5 失败处理
- 类别：OOM、数据/加载错误、数值发散（NaN loss）、检查失败、其他。同一 seed 重试一次（同主机；OOM 在 tool 上时改到 va 重试，记录主机变化——tool 上只有不配对的 run，§8.1）；配对 run（`fixed` 伙伴或 `so3`）只能在 va 的 GPU 6/7 之间移动（同一主机、同一条件目录），不能换到 tool；va 不可用 → 这些 run 停下并报告编排者（除非另行批准一个 `so3` 跨机器检查，属计划修订）。若一个配对成员必须重跑（例如条件目录损坏），**两个成员都用同一条件目录（同一输入哈希）重跑**，旧成员保留为记录的额外 run、不进分析；再失败 → 写 `failures.csv`，该重复记为缺失，档位用剩余重复判定（§6.3 的 n 行）。**不换 seed、不改任何训练设置**。干净参照失败必须补齐（同 seed）才能锁 calibration。
- 检查失败（数据完整性、配置白名单、seed、输入哈希）→ 队列在该 run 之后停下，报告编排者。

---

## 9. run 列表与预算（PLAN §10；S02-14）

| 部分 | 公式 | fr1 | fr3 |
|---|---|---|---|
| 干净参照 `fixed`（va，校准） | 5 | 5 | 5 |
| 干净参照 `so3`（va，校准） | 5 | 5 | 5 |
| 跨机器干净参照（tool，`fixed`） | 5 | 5 | 5 |
| 粗网格 | 8 κ × 6 档 × 2 k | 96 | 96 |
| 加密（上限） | 8 κ × ≤ 6 | ≤ 48 | ≤ 48 |
| 位姿优化配对 | 4 κ × 6 档 × 2 k | 48 | 48 |
| 联合（fr1） | 3 对 × 4 格 × 2 k | 24 | — |
| **小计** | | **≤ 231** | **≤ 207** |

- 总计 ≤ 438 个 30k 步 run（= PLAN 的 ≤ 428 + 10 个跨机器）；不加密 342。s05 另有冒烟 4 个短 run（每主机 `fixed`、`so3` 各一，2000 步）和计时 3 个完整 run（va `fixed`、va `so3`、tool `fixed`，fr1 干净 seed 0，标 `timing`，不进结果）。
- 时间（假设，s05 实测后更新）：4090 约 6 min/run、4060 Ti 约 10 min/run（试点实测 604.7 s）→ 吞吐约 2×10 + 6 = 26 run/h → 438 run ≈ 16.8 h **理想化墙钟**（3 槽位始终满载、没有步骤间等待；va 有 212 个固定分配的 run，按 6 min 约 21 h/2 槽 ≈ 10.6 h，不是瓶颈）；只有 va（tool 跨机器检查不通过）时 428 run / 20 run/h ≈ 21.4 h；加冒烟/计时约 0.6 h，加 CPU 条件生成（模糊最重，s03 实测每条件时间后估计）。依赖：s06 → s07 → s08；s09 依赖 s06（`so3` 干净参照）和 s07 中对应 `fixed` 伙伴的成功完成（§7.3），档位本身在 s03 就已确定；s10 依赖 s07。
- **砍法（PLAN §10 的顺序，U5 之下的地位）**：默认**不砍**。只有当 s05 实测后预计的剩余墙钟 > 34 h（PLAN 估计 17 h 的 2 倍，"明显超出"）时，编排者才考虑按 PLAN 顺序砍：(1) 加密只给 4 种位姿类；(2) fr3 位姿优化配对只保留 k = 0；(3) 联合从三对减到两对（去掉 exposure×noise）；(4) 去掉 fr3 位姿优化配对。是否砍、砍到哪一刀由编排者决定并记进 DECISIONS（含实测数字）；不为"一天跑完"牺牲结果质量（U5）。
- 每一步结束后用实测时间更新 `EXPERIMENT_TRACKER.md` 和 `.aris/compute/` 台账。

---

## 10. 里程碑 = 编排步骤（每步有可判定的通过条件和产出）

| 步骤 | 内容 | 产出（远程 `wp2v2/`，镜像到本地） | 通过条件（全部满足） |
|---|---|---|---|
| **s03 代码 A**（CPU，不上 GPU） | fr1 包复核 + 中转到 va；关联、划分、去畸变（§2.2）、数据检查 D01–D08；norm（§2.4）；干净 PLY（§2.5）；views（§2.7）；划分锁；探测与 `levels.json`（§4.4–4.6）；8 种扰动 + 叠加 + 5 个修正（§4）；条件构建器 + 条件检查（P01 留出帧不变、P02 训练帧只有声明的量变、P03 由 seed 重算 = 文件、P05 实测 = 定义、N1 dataparser、PLY 两次构建相同）；离线测试 | `scripts/`、`data/<scene>/{split.json,SPLIT_v2.txt,views.json,split.lock.json,norm.json,levels.json,levels.lock.json,undist.json(fr1),check_data.json}`、`logs/data/`、`tests/` 输出 | 离线测试全过；§4.7 的 5 个负对照 + §2.2 D03、§2.4 N2、§2.5 的负对照全部检出；每种 κ 的已知答案测试（单位旋转、已知轴角、平移只改中心、ε 与 Umeyama 尺度、κ̂ 恢复、曝光 ĝ = g、噪声 σ̂、stride 保留集、模糊零速度 = 恒等图）通过；fr1/fr3 的 D01–D08 通过；`levels.json` 每种 κ 有 6 个互不相同的档位且 ℓ_5 = ℓ_ceil；两台主机上干净场景数据 sha256 相同；Codex 代码审查（分块）无未解决 MAJOR；GPU 上没有任何进程 |
| **s04 代码 B**（CPU，不上 GPU） | 训练 wrapper（两组、seed §3.2、JIT §3.5、记录 §3.6、slim ckpt）；评估脚本（val + 封存 test、对齐 §5、深度、代表视角、导出 §5.4）；评分（§6：calibration、判定、onset/collapse、(b)(c)）；`plan_densify.py`、`plan_joint.py`、交互；队列（§8：3 槽位、锁、磁盘门、重试、分配）；`lock_manifest.py`、`open_test.py`；报告表（§11）；离线测试（合成指标文件） | `scripts/`、`tests/` 输出 | 离线测试全过：评分用合成数据的已知答案（含 §6.3 表的每一格、§6.4 的每种情况、§7.2 的 A/B/C 三种情况和中点规则、§7.4 的三种轴情况）；负对照：§4.7 问题 4 的 (i)(ii)(iii)、配置白名单（多一个 `--pipeline.model.*` 参数 → 拒绝）、seed 不一致 → 拒绝、读 `sealed/` 的脚本扫描 → 检出；Codex 代码审查无未解决 MAJOR；**用户闸门 2**（首次上 GPU 前） |
| **s05 冒烟 + 计时** | 两台主机冷编译 JIT（每槽位）；4 个短冒烟 run；3 个计时 run；跨主机数据确定性（§8.2）；单 run 磁盘占用；LPIPS 权重 sha256 | `logs/train/smoke_*`、`logs/env/`、`docs/timing.json` | 冒烟检查全过（LPIPS、深度指标、初始化核对、渲染、封存 test 文件存在且未被读、slim ckpt 可加载、`so3` 导出交叉检查 §5.4）；每槽位缓存命中检查；数据确定性按 §8.2（逐字节相同，否则切换到 va 生成）；更新预算（§9）并写明是否触发砍法门 |
| **s06 干净参照 + 跨机器 + 校准** | va：每场景 5 `fixed` + 5 `so3`；tool：每场景 5 `fixed` | 30 个 run、`check_clean/`、`calibration.json` + lock、`crosshost_<scene>.json` | 30 个 run 全部完成且记录完整；§8.3 干净检查全过；§8.2 跨机器判据结果已记录（不过时按 §8.2 处理，不算本步失败）；calibration 在 s07 之前锁定 |
| **s07 粗网格** | 8 κ × 6 × 2 × 2 场景 = 192 run（`fixed`） | run 目录、val 评分表、`joint_axes.json`（fr1） | 全部 run 完成或按 §8.5 记失败；每个 run 的检查通过；同步完成；tracker 更新 |
| **s08 加密** | `densify_plan_<scene>.json`（§7.2）→ ≤ 96 run | 同上 + `decisions.jsonl` 停止原因 | 计划由脚本从 s07 结果和锁定的 calibration 算出，编排者核对输入哈希后原样执行；每 κ ≤ 6；检查通过 |
| **s09 位姿优化配对** | 每场景 5 个 `so3` 干净参照已在 s06；96 个配对 run | run 目录、`trajectory.csv` 片段 | 每个配对的条件目录与输入文件哈希与 `fixed` 伙伴相同；只有 arm 不同（config diff 检查）；检查通过 |
| **s10 fr1 联合** | `joint_axes.json` → 24 run | run 目录、`interaction_val.csv` | 每个四元组完整或缺失已记录；叠加顺序与流检查（重算 = 文件）通过 |
| **s11 锁定 + 开 test + 结果** | `lock_manifest.py` → `test_opened.json` → test 评分；`/analyze-results`；结果文档 EN/ZH；数字检查 | §11 的交付文件、`docs/results.md`、`refine-logs/EXPERIMENT_RESULTS.md`、`RESULTS_CHECK.json` | 时间戳：manifest.lock < test_opened < 任何 test 结果文件；test 评分所用阈值的 sha256 = calibration.lock；数字检查脚本全过，负对照全部检出；§1 的"不做的推断"全部遵守 |
| **s12 图** | `/paper-figure`（png） | `fig_curve_*`、`fig_scores_*`、`fig_trajectory_*`、`fig_joint_*`、`fig_renders_*`、`figure_numbers.json` | 断言脚本：每个画出的点 = 对应 run 文件的值；每个 (scene, arm, κ, ℓ) 都出现且 n 正确；图注每个数字由检查脚本核对（试点审计 A10 的教训）；目视清单逐项通过 |

之后 s13 审计、s14 交付文档、s15 site、s16 收尾按 `ORCHESTRATION.md`。

---

## 11. 交付物（PLAN §12 / RB §4）与检查脚本

| 问题 | 文件（每场景 `wp2v2/outputs/<scene>/report_{val,test}/`，test 版在 s11 后生成） |
|---|---|
| 在哪里开始下降、哪里崩溃？ | `summary.md`、`onset_collapse.{md,csv}`：每 (arm, κ, 分数类型) 的实测单位、onset 区间（实测范围）、collapse、重复证据（每档 nS/nD/nP）、最强档、停止原因 |
| 质量怎么变化？ | `levels.csv`（每档：请求/实测强度、n、q 每重复、判定、ΔSSIM/ΔPSNR/ΔLPIPS、(b)、(c)、覆盖率、对齐与不对齐）、`per_view.csv`（每 run 每视角全部指标）、`fig_curve_*.png`（三种判据分开画，重复散点，干净点标"leave-one-out，4 参照"）、`fig_scores_*.png` |
| 位姿优化和联合扰动？ | `trajectory.csv`（ATE/RPE 前后、对齐分支、代价）、`fig_trajectory_*.png`、`interaction.csv`、`fig_joint_*.png` |
| 失败长什么样？ | `fig_renders_*.png`：同一组代表视角（§2.7）的 GT、干净、过渡（onset 区间两端）、下降（collapse 或最强档）的 RGB 与深度误差 |
| 能否复现？ | `manifest/runs.csv`、`manifest/runs.json`、`failures.csv`、`env.json`、`env_trainer_config_clean_s0.yml`、`rules.json`（本计划全部冻结常数的机器可读版，sha256 写进 calibration）；代码版本与脚本哈希、相机/深度约定、命令、seed、实测强度、耗时、主机/GPU、状态、checkpoint 路径 |
| 什么时候冻结了什么？ | `split.json`、`views.json`、`split.lock.json`、`levels.json`、`levels.lock.json`、`norm.json`、`calibration.json`、`calibration.lock.json`、`decisions.jsonl`（每次加密/轴选择/停止原因/砍法）、`joint_axes.json`（fr1）、`check_clean/`、`manifest.lock.json`、`manifest/checkpoints.json`、`test_opened.json` |

- 我们自己的检查（试点 s08–s10 的做法）：本地 `scripts/results_check.py`（结果文档里每个数字 → JSON 路径 → run 文件；含 run 完整性检查：所有计划 run 都在、没有多余的）+ 负对照脚本（改一个数、删一个 run、改 calibration 一位 → 必须检出）；`scripts/figure_asserts.py`（图中每个点、图注每个数字）+ 负对照；两者把所读文件的 sha256 写进输出 JSON。onset/collapse 由两条独立实现（远程 `report.py` 与本地 `results_check.py`）计算并要求一致。

---

## 12. Runbook 差异表（继承 REQUIREMENTS §4，补上本计划的新差异）

| # | 项目 | RB | 我们 | 理由 / 状态 |
|---|---|---|---|---|
| R1 | fr3 取帧 | stride 4 | WP1 249 帧（1/10） | 保持 WP1 test 集；已定（D1） |
| R2 | fr3 划分 | val 0、test 4 | test 0、val 4 | 保持 WP1 test 集；已定（D1、F1） |
| R3 | fr1 取帧/划分 | 2；val 0/test 4 | 同 | 已定（F3） |
| R4 | fr1 畸变 | 未提 | §2.2 去畸变 + 裁边；深度同映射最近邻 | **本步定（S02-6）** |
| R5 | 初始化 | 1 cm、≤ 200k、≤ 5 m | WP1 参数（2 cm、≤ 300k、0.1–5 m） | 已定（D2） |
| R6 | 档位调度 | 自适应倍增、重复到 5 次 | 固定粗网格 6 档 × 2 + 一轮加密（≤ 4 次重复）；票数表 §6.3 | 已定（D6）；票数与措辞本步定（S02-2） |
| R7 | 起点探测 | 8 帧、0.5 DN 规则 | 同，§4.4 写成确定性算法（探测帧、阶梯、ḡ 定义） | **本步定（S02-1）** |
| R8 | configured ceilings | 列表 | 全部沿用（§4.5），旋转/平移的 σ 按我们的 RMS 横轴解读 | **本步定（S02-1）** |
| R9 | 位姿优化配对 | 只 fr1、含细化档 | 两场景、只粗网格档、2 次重复、同主机同条件目录 | 已定（D7） |
| R10 | 联合 | 2×2 + 减半/细化 | 只 2×2 × k 0/1；轴来自粗网格（§7.4） | 已定（D7）；轴规则本步定（S02-16） |
| R11 | 主机 | 1 张 4070 | 3 槽位两主机；跨机器判据 §8.2 | 已定（D5、F5）；判据本步定（S02-10） |
| R12 | 软件环境 | Windows | Linux `nerfstudio_wp2`，两主机 lock 一致 | 已定 |
| R13 | 代码 | 团队 ZIP | 试点流程扩展；ZIP 到手后二次核对 | 已定（D9） |
| R14 | 5 个代码问题 | 列出 | §4.7 实现 + 负对照 | 已定 |
| R15 | 训练坐标 | 训练相机的固定变换 | §2.4（nerfstudio `up`/`poses` + 1/max\|t\|，只用干净训练相机） | **本步定（S02-5）** |
| R16 | 磁盘 | ≥ 150 GB 启动、< 30 GB 停 | va 同 RB；tool 用按需估计 + 30 GB 底线（§8.4） | **本步定（S02-10）** |
| R17 | 时间估计 | 3–6 天 | ≈ 17 h（假设），s05 实测 | U5 |
| R18 | 训练 seed | 0–4、配对 | `machine.seed` 和 `train_cameras_sampling_seed` 都 = k | **本步定（S02-4）** |
| R19 | 粗网格档位间距 | 倍增（2×） | 6 档等比铺到 configured ceiling，r = (ℓ_ceil/ℓ0)^{1/5}（§4.6） | 本步推荐，**待编排者确认**（与 PLAN §5 "2 倍" 字面不同） |
| R20 | 加密细节 | 在可复现稳定/下降之间细化；不一致补 seed | §7.2 算法：中点 3 次 + 两端第 3 次；混合档补 2 次；≤ 6 run/κ；中点门槛 = 2× 分辨率 + 实测范围不重叠 | 本步定（S02-3）；PLAN §6 未规定的情形（无区间、混合档）补成确定性规则 |
| R21 | 确定性种类 | 未说明 | `drift_scale`、`drift_yaw`、`blur` 无随机数，重复只差 seed；`stride` 重复 = 偏移 k | 本步定（S02-15） |
| R22 | 深度合格 | — （PLAN：MAE ≤ 最差参照） | 另加覆盖率 ≥ 参照最小覆盖率；MAE-only 另列 | 本步定（S02-2） |
| R23 | test 上的 poor 阈值 | 原样用 val 的截断值 | 判定与 RB 相同（val 的绝对截断 c_poor 和 val 的 q_low）；另加一列相对版（m_x − m̄_test ≤ δ_poor），标"探索性，不用于判定" | 本步定（S02-2，P2 审查后改为 RB 规则）：只多一个描述列 |
| R24 | 指标实现 | Splatfacto 评估（未细说） | splatfacto 自己的 PSNR/SSIM/LPIPS(alex)（§3.3）；不用 WP1/试点的官方 3DGS 链 | 本步定（S02-7） |
| R25 | 主分数 | 对齐并保留不对齐 | 位姿类主分数 = 对齐；其余 A = I | 本步定（S02-8） |
| R26 | 数据生成位置 | 单机 | 干净场景数据只在 tool 生成后拷贝；条件数据在训练主机生成，前提是跨主机逐字节相同，否则只在 va 生成后拷贝（§8.2） | 本步定（S02-17） |
| R29 | 主机分配 | 单机 | 3 槽位确定性分配（§8.1）；所有 `so3` run 和它们的 `fixed` 伙伴在 va | 本步定（S02-10，P3 审查后加约束） |
| R27 | 失败重试 | 重试一次，可换替代 seed | 重试一次，不换 seed（保配对） | 本步定（S02-18） |
| R28 | 训练中 val 评估 | 未说明 | 默认设置保留，只作日志 | 本步定（S02-11） |

与 WP2_v2_PLAN 字面不同的地方：R19（档位间距）、R20（加密每 κ 5–6 run，PLAN 写 ≤ 6，上限不变）、R22（PLAN 未细说）、R29（PLAN 说两个场景都可以分到 va 和 tool；我们把 `so3` 和配对伙伴限定在 va，场景仍可跨机器）、§9 的 run 总数含 10 个跨机器 run（PLAN 已在正文提到）。其余与 PLAN 一致。

---

## 13. 记录了但先不跑（PLAN §13、D8）
- 训练视角指标和伪影统计（输入位姿下的训练视角 PSNR/SSIM、高斯数量与尺度分布、深度离群像素比例）——只增加评估。
- 漂移的自洽评估（用同一漂移模型变换后的留出位姿再渲染一次）——只增加渲染。
- 真实 SLAM/VO 轨迹条件（需新环境）。
- 时间相关的位姿噪声（平滑噪声或随机游走）。
- 本步新增：RB 的联合"减半/细化"后续；`stride` 的不同偏移策略；SO3xR3 的加密档配对。
都不在本计划的 run 列表里；要做须走计划修订（§15）。

## 14. 风险与对策
- **档位间距不被认可**（R19）→ 编排者在签字时选 A/B/C；选 B 或 C 只改 §4.6 和 §9 的一个公式，其余规则不变。
- **fr1 去畸变/深度配准假设错** → D03 映射核对 + 负对照；D04 只记录；干净检查的深度中位比 ±5% 门（若 fr1 深度相对动捕有约 3.5% 的尺度偏差会接近门边；不过即停下报告，不放宽、不事后修正）。
- **起点探测失效**（m_lo 已满足门槛、ℓ_ceil < ℓ0、相邻档重合）→ 停下报告，不就地改规则。
- **重复太少导致大量 mixed** → 如实报告"在 n 次重复下不可复现"；不加计划外重复。
- **极端扰动下 OOM / 发散**（噪声、曝光的高档可能使高斯数暴涨）→ §8.5：tool 上 OOM 改到 va 重试；va 上再失败记失败，不改设置。
- **跨主机差异** → §8.2 两项检查；不通过的场景只在 va 跑。
- **test 泄漏** → §6.8：封存、同步排除、脚本扫描、时间戳顺序。
- **预算** → §9 的砍法门（> 34 h 才考虑，由编排者定）。
- **JIT 竞争/冷编译混入计时** → §3.5 每槽位缓存 + 命中检查。

## 15. 计划修订规则
- 任何冻结值（定义、流、探测规则、上限、档位规则、票数规则、校准、加密/轴算法、检查阈值、分配约束、砍法门）的改动都写成本节的修订 V1、V2…：改了什么、原值、新值、理由、**在看到哪些 v2 数据之前/之后**（列出已存在的 run），并在 DECISIONS 追加、PROGRESS_LOG 记录。看到数据之后的修订不能当作事先声明，结果文档标注受影响的结论。
- 按本计划的条件分支执行（加密案例、中点条件、轴回退、失败重试、跨机器不通过、砍法）**不是**修订，但每次都在 `decisions.jsonl` 和 DECISIONS 记下输入数字与结果。
- 放宽任何检查门槛 = 修订，需编排者放行；改数字或协议的审计 FAIL → 用户闸门 4。

### 修订记录
**V1（2026-12-02，编排者按用户要求，在任何 v2 GPU run 之前；已存在的 v2 数据：只有 s03 的干净场景数据、levels 和 selftest 条件，没有任何训练 run）— 主机调度：4090 不等 tool**
用户原话："先开4090的实验，等tool的结果出来的时候再对比跨机器是否可行；如果可行，再把部分实验分配给tool，如果不行，就全部在4090上跑；不要让4090等tool"。改动（取代 §8.1 的"分配算法"一条、§8.2 中跨机器检查在 s06 内完成的前提、§10 s06–s10 的分步）：
1. **动态拉取队列（取代静态 `assign_queue.py` 分配）**：每个槽位空闲时从全局待办表里按固定优先级取下一个"它有资格跑"的 run（取用用原子锁记录，`queue_<step>.json` 记录实际取用顺序和时间）。资格约束不变：§8.1 (i)(ii)(iii)——校准用干净参照、全部 `so3` run 及其 `fixed` 配对伙伴只在 va；tool 只跑不配对的 run，且只在该场景跨机器检查通过之后。优先级（冻结）：依赖链上更早的阶段优先（干净参照 > 粗网格 > 加密 / 位姿优化配对 > 联合），同阶段内按 run_id 字典序；va 槽位间平局 `va_gpu6` < `va_gpu7`。
2. **tool 收尾规则（4090 不等 tool）**：tool 只有在"取走这个 run 之后，剩余的 va 有资格跑的待办 run 数 × t_va / 2 ≥ t_tool"时才取（t 为 s05 实测的每 run 平均时间；s05 之前用 §9 假设值），否则不取，留给 va。效果：每个阶段的最后一批 run 只在 va 上跑，tool 的 run 不会成为阶段的最后完成者。
3. **跨机器检查不阻塞**：tool 的 10 个跨机器干净参照（每场景 5 个）与 va 的校准参照同时开始；calibration 只用 va 的参照，va 的 20 个干净参照完成并通过干净检查后**立即**锁定，va 立即进入粗网格，不等 tool。tool 的跨机器结果出来后按 §8.2 判定：通过 → 从那时起 tool 进入该场景的拉取队列（只取不配对的 run）；不通过 → 该场景全部在 va，tool 不再用于该场景（写进 DECISIONS）。判据本身（§8.2）不变。
4. **GPU 阶段合并为一个连续战役**（取代 §10 中 s06–s10 各开一个 session）：s05 冒烟 + 计时全部通过后，同一个执行 session 直接进入 s06–s10，阶段之间按冻结规则自动推进，不等编排者或用户：va 干净参照通过干净检查 → 锁 calibration → 粗网格；每种 κ 的粗网格 6 档 × 2 重复完成 → 立刻对该 κ 运行 `plan_densify.py` 并把它的加密 run 加入待办；每个位姿类粗网格 `fixed` 伙伴完成 → 它的 `so3` 配对加入待办；fr1 粗网格中联合轴所需的种类完成 → `plan_joint.py` → 联合 run 加入待办。每次自动推进都把输入哈希、输出 run 列表写进 `decisions.jsonl`，并在 `refine-logs/orchestration/s06_campaign_progress.md` 追加一行；阶段通过条件（§10 s06–s10 各行）照旧逐条记录。
5. **停下来的条件（不变或更严）**：任何干净检查不过（§8.3）、配置/seed/输入哈希检查失败、同一 run 重试后仍失败超过 3 个、s05 实测后预计总墙钟 > 34 h（砍法门，§9，由编排者决定）、磁盘运行门触发、va 不可用。停下 = 当前 run 结束后不再取新 run，写报告给编排者。
6. 不变：所有判据、阈值、档位、加密和联合算法、seed、配对规则、test 封存、§8.5 失败处理（"OOM 在 tool 上改到 va 重试"保留）。

## 16. Open items → 本计划 → DECISIONS

| REQUIREMENTS §5 | 本计划 | DECISIONS |
|---|---|---|
| 1 常数和档位 | §4.2、§4.4–4.6 | S02-1 |
| 2 判据细节 | §6 | S02-2 |
| 3 加密规则 | §7.1–7.2 | S02-3 |
| 4 seed 语义 | §3.2 | S02-4 |
| 5 归一化 | §2.4 | S02-5 |
| 6 fr1 去畸变 | §2.2 | S02-6 |
| 7 指标实现 | §3.3 | S02-7 |
| 8 SO3xR3 评估 | §5 | S02-8 |
| 9 JIT 缓存 | §3.5 | S02-9 |
| 10 跨机器/磁盘/分配 | §8 | S02-10 |
| 11 训练中 val 评估 | §3.4 | S02-11 |
| 12 代表视角 | §2.7 | S02-12 |
| 13 旧尝试复用 | §2.2、§2.3、§10 s03 | S02-13 |
| 14 预算和砍法 | §9 | S02-14 |

另：S02-15 随机流与确定性种类（§4.1）、S02-16 联合轴（§7.4）、S02-17 数据生成位置（§2.2、§8.1）、S02-18 失败处理（§8.5）、S02-19 代码中转（§8.1）。

## 17. 检查清单
- [x] 8 种扰动：定义、单位、请求 vs 实测、探测规则、档位生成规则、上限、随机流（§4）
- [x] RB 的 5 个问题各有实现要求和负对照（§4.7）；漂移类留出位姿干净（§2.6）
- [x] (a)(b)(c) 精确公式、票数表、onset/collapse、calibration 内容与锁定时点、test 封存（§6）
- [x] 加密与联合轴是确定性算法（§7）
- [x] SO3xR3：评估、对齐、两种分数、ATE/RPE、导出与单位、代价（§5）
- [x] 环境：JIT、seed、指标、训练中 val、分配、跨机器、磁盘、记录、精简 checkpoint（§3、§8）
- [x] 里程碑 = s03–s12，各有通过条件和产出（§10）
- [x] run 列表、公式、预算、砍法地位（§9）
- [x] 差异表与"记录了但先不跑"（§12、§13）
- [x] 交付物映射与检查脚本（§11）
- [x] 没有发明 claim、没有调参、没有消融；没有改 REQUIREMENTS §3 的决定
