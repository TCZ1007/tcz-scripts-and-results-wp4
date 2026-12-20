# 数据：场景、划分、归一化和八种扰动

WP2 v2 每个 run 的输入是怎么生成的。所有文档的索引：[../README.md](../README.md)。训练和 campaign（整轮 GPU 实验）：[training.md](training.md)；打分：[evaluation.md](evaluation.md)；数字：[results.md](results.md)。
路径都相对于工作区根目录（va `/mnt/public/users/va/vamr/wp2v2`，tool `/home/ryan/ws/vamr/wp2v2`；两台主机上的数据逐字节相同）。这里引用的规则在任何 WP2 v2 数据生成之前就已冻结（项目仓库 `wp2-v2-degradations/refine-logs/EXPERIMENT_PLAN.md`，下称"计划"，§2 和 §4）；本文描述按这些规则实际生成了什么。

## 1. 两个场景

| | fr3/long_office_household | fr1/desk |
|---|---|---|
| 序列 | `rgbd_dataset_freiburg3_long_office_household` | `rgbd_dataset_freiburg1_desk` |
| 原始数据 | WP1 下载的原始数据，只读（`wp1/data/tum/`） | TUM 压缩包 `rgbd_dataset_freiburg1_desk.tgz`，344,011,403 B，sha256 `e983d6830916e66dc4a46a71368046b149b283de87769690e7aa4e0b9483530c`，解压到 `data/fr1_desk/raw/` |
| 原始数据树 digest | `bd0f1de4b9a4ec00a71959bd84a69fc6faa382decef6bba3464f41c45a49a1b8`（= WP1 的 `DATA_MANIFEST.json`） | `62714a80e7c35671f75e28adf04c4925f55bf018d355a3abcf8d9694a84f3836` |
| 真值时长 | 87.09 s | 23.40 s |
| RGB / 深度 / 真值条数 | 2585 / 2509 / 8710 | 613 / 595 / 2335 |
| 关联后的帧（rgb→depth、rgb→groundtruth，\|Δt\| < 0.02 s，贪心一对一，WP1 规则） | 2486 | 573 |
| 使用的帧 | WP1 的 249 帧（每 10 个关联帧取 1 个，WP1 `CONVERT_MANIFEST.json`） | 每 2 个关联帧取 1 个：287 |
| 图像尺寸 | 640×480 | 639×479（去畸变之后，第 3 节） |
| 内参 fx、fy、cx、cy（px） | 535.4、539.2、320.1、247.6（无畸变） | 546.75、543.09、320.08、251.85（新相机矩阵） |
| Pose | 关联到的动作捕捉行（不插值），OpenCV camera-to-world，TUM 世界坐标系，单位米 | 同左 |

每个场景文件夹 `data/<scene>/` 里有 `split.json`（帧表：序号 i、split、文件名、时间戳、Δt、camera-to-world pose）、`SPLIT_v2.txt`（可读名单）、`views.json`（代表视角）、`split.lock.json`、`norm.json`、`levels.json`、`levels.lock.json`、`check_data.json`，以及 `frames/` 下选出的帧（fr1：去畸变后的图像；`undist.json`）。数据检查 D01–D08（压缩包 / 数据树 digest、关联计数、去畸变映射、点云重叠（只记录）、尺寸和单位、划分、点云构建两次、有效深度比例）在两个场景上全部通过（`check_data.json`）。

## 2. 划分（在任何扰动生成之前冻结并计算哈希）

| 场景 | 规则（i = 选出帧的时间序号） | train | val | test |
|---|---|---|---|---|
| fr3 | val：i % 8 == 4，test：i % 8 == 0，train：其余 | 186 | 31 | 32 |
| fr1 | val：i % 8 == 0，test：i % 8 == 4，train：其余 | 215 | 36 | 36 |

- fr3 的 test 视角就是 WP1 的 32 个 test 视角（已检查：`test_equals_wp1_test`）；fr3 的 validation 视角取自 WP1 的训练帧，所以 WP2 v2 用 186 帧训练，而不是 WP1 的 217 帧。WP1 B0 只作参照。
- campaign 期间一切由 validation 视角决定；test 视角在 manifest lock 之前一直封存（[evaluation.md §7](evaluation.md#7-test-sealing-and-the-lock-chain)）。
- `split.lock.json` 保存 `split.json`、`SPLIT_v2.txt`、`views.json` 以及每个脚本的 sha256；之后的每个脚本都会重新核对。`split.json` 的 sha256：fr3 `3742a477b9c701218a5759530686d1289909a4dad3789170da66a33e4eb81127`，fr1 `6fcbbbce943e1098e9900c70111775fd56255405591d818226599ca37da55485`。
- 代表视角（`views.json`，只根据干净的真值深度选出）：每个 split 里中位深度最小、最大和居中的视角（V-near、V-far、V-mid）。每个 run 都保存它们的渲染图（test 渲染只放在 `sealed/` 里）。

## 3. fr1 去畸变

fr1 的图像有畸变，fr3 的没有。标定取自 TUM file-formats 页面（"Freiburg 1 RGB" 一行，连同该页面的 sha256 存在 `undist.json` 里）：K = (517.3, 516.5, 318.6, 255.3)，D = (0.2624, −0.9531, −0.0054, 0.0026, 1.1633)，按 OpenCV 顺序（k1, k2, p1, p2, k3）读取。

- `cv2.getOptimalNewCameraMatrix(K, D, (640, 480), alpha=0)` 给出新矩阵和有效区域；`cv2.initUndistortRectifyMap(..., CV_32FC1)`；RGB 用 `INTER_LINEAR`，深度用 `INTER_NEAREST`（不在深度边缘处插值），边界填常数 0；裁剪到有效区域：输出 639×479，内参见第 1 节的表。
- 深度值不重新缩放（5000 = 1 m）。假设（记录在 `undist.json`）：TUM 的 fr1 深度配准到原始彩色像素网格，所以对深度使用同一个映射。TUM 页面本身建议不要对预配准的深度图去畸变（[discussion.md §2](discussion.md#2-limitations-of-the-data-and-the-degradations)）。
- 只在 tool 上去畸变一次，用每个文件的 sha256 锁定，再逐字节复制到 va（va 从不做去畸变）。检查 D03 在 1000 个网格点上把映射与畸变公式的一个独立实现比对（容差 0.01 px；系数顺序错误时必须失败）。

## 4. 归一化（每个场景一个固定变换）

每个场景只计算一次，**只用干净的训练相机**，调用 nerfstudio 自己的 `auto_orient_and_center_poses(method="up", center_method="poses")`（OpenCV → OpenGL 通过 `diag(1, −1, −1, 1)`，float32），并取 s = 1 / max |t'|，t' 为定向后的训练相机中心（`norm.json`）：

| 场景 | s（`scale_repr`） | max \|t'\| |
|---|---|---|
| fr3 | 0.37338231640317704 | 2.6782 |
| fr1 | 0.7716238155816608 | 1.2960 |

每个条件（condition）对所有帧（train、val、test）写出 `transform_matrix = T · c2w_gl`，并把它的点云乘以 T；训练时使用 `--orientation-method none --center-method none --auto-scale-poses False
--scale-factor s`，所以每个条件、两个 arm 和两个留出 split 共用同一个 (T, s)。度量深度 = 渲染深度 / s。
检查 N1 在每个条件上实例化 nerfstudio 的 dataparser（`dataparser_scale` 与 s 逐位相同，留出相机与干净相机相差在 1e-6 以内）；它的反向对照用全部帧计算变换，结果必须改变。

## 5. 初始点云

每个条件各自生成：用它自己保留的训练帧、它自己的输入 pose、它自己的训练图像颜色（图像类扰动之后的颜色），配上干净的配准深度：每 4 个像素取 1 个，深度 0.1–5.0 m，2 cm 体素，最多 300,000 个点（超过时用 `numpy.random.default_rng(0)` 抽样），再乘以 T（WP1 的参数，`tum_lib.py` 从试点复制而来）。构建两次并逐字节比较；强度为零的扰动逐位复现干净的 `sparse_pc.ply`。

## 6. 八种扰动

只改动训练帧（它的 pose、它的图像，或它是否被保留）。validation 和 test 帧在每个条件下都保留干净的 RGB、深度和 pose，漂移类也一样。深度从不加扰动。

| κ | 设定档位 ℓ（单位） | 定义（j = 按时间顺序的训练帧） | 实测强度 ℓ̂（横轴） |
|---|---|---|---|
| `pose_rot` | RMS 旋转角（°） | r_j = (ℓ/√3) z_j，z_j ~ N(0, I₃)；R'_j = R_j Exp([r_j]×)（相机坐标系），中心不变 | angle(R_jᵀR'_j) 的 RMS |
| `pose_trans` | RMS 平移（cm） | C'_j = C_j + (ℓ/√3) z_j（世界坐标系），旋转不变 | ‖C'_j − C_j‖ 的 RMS |
| `drift_scale` | 尺度误差（%） | C'_j = C_0 + (1 + ℓ/100)(C_j − C_0)，以第一个训练帧为锚点 | 100 (c − 1)，c = 干净 → 输入的 Umeyama 相似变换尺度 |
| `drift_yaw` | 每米偏航（°/m） | 偏航 ψ_j = ℓ · (到帧 j 的路径长度)，带符号、不回绕，绕平均"up"轴；位置重新积分 | 恢复出的偏航对路径长度的最小二乘斜率 |
| `blur` | 曝光时间 τ（s） | 把干净的线性光图像按插值后的动作捕捉轨迹在 τ 内的 M 个采样 pose 做 warp 后取平均（干净深度，前向 warp） | τ（确定性） |
| `exposure` | log₂ 增益离散度 σ_EV（EV） | 每帧在线性光下乘以增益 2^(ℓ z_j)，截断，重新编码为 sRGB | 增益的总体标准差（EV） |
| `noise` | 噪声标准差（8-bit DN） | I' = clip(rint(I + ℓ z), 0, 255)，逐像素逐通道 | 所有训练帧上 (I' − I) 的标准差 |
| `stride` | 保留间隔 s | 保留训练位置 p ≡ k (mod s) | s |

- 随机数：`PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j])))`；同一个 (scene, kind, k) 在每个档位上使用同一组 z（公共随机数），所以 repeat k 在不同档位之间只有 ℓ 不同。
- 确定性种类：`drift_scale`、`drift_yaw` 和 `blur` 不用随机数；它们的 repeat 只在训练 seed 上不同。`stride` 的 repeat k 保留不同的帧偏移。
- 档位在生成前四舍五入到三位有效数字；run 名和条件名带有取整后的档位（`fr1_pose_rot_0p107deg_k0`：`p` = 小数点）。
- 每个条件保存 `pert.npz`（随机抽样、每帧改动、干净和输入 pose）和 `pert_stats.json`（设定和实测档位、输入 pose 的 ATE/RPE、平均重投影位移、截断比例、模糊采样数、保留的帧 id），全部在 `CONDITION_MANIFEST.json` 里记录哈希。
- 模糊模型忽略曝光期间的遮挡和深度变化（"前向光流"近似）；fr1 的原始图像本身已经含有真实的运动模糊和自动曝光。

## 7. 档位（在任何训练之前冻结在 `levels.json` / `levels.lock.json` 里）

起点 ℓ0 = 四分之一倍频程阶梯上对 8 个探测帧的影响达到可分辨阈值的最小值（图像类：RMS 图像变化 ≥ 0.5 DN；几何类：平均重投影位移 ≥ 0.5 / ḡ px，ḡ = 探测帧的平均亮度梯度）。上限 = runbook 配置的上限（旋转 30°，平移 100 cm，尺度 50 %，偏航 90°/m，模糊一个源帧间隔，曝光 4 EV，噪声 127.5 DN），几何类再降到探测帧位移仍 ≤ W/4 的最后一个值。六个粗档位从 ℓ0 到上限按固定倍数 r 增长（选项 A，决定 O1）；`stride` 用 {2, 4, 8, 16, 32, 64}。

| | fr3 | fr1 |
|---|---|---|
| ḡ（DN/px）/ 几何阈值（px） | 5.28 / 0.0947 | 5.39 / 0.0928 |
| 探测帧在训练名单中的位置 | 0, 26, 53, 79, 106, 132, 159, 185 | 0, 31, 61, 92, 122, 153, 183, 214 |
| 模糊上限（原始 RGB 帧间隔中位数，s） | 0.03215 | 0.03208 |

粗档位（单位见第 6 节）和倍数 r：

| κ | fr3 档位 | r | fr1 档位 | r |
|---|---|---|---|---|
| `pose_rot` | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19 | 4.29 | 0.0263, 0.107, 0.439, 1.8, 7.34, 30 | 4.09 |
| `pose_trans` | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | 4.29 | 0.0221, 0.0947, 0.406, 1.74, 7.46, 32 | 4.29 |
| `drift_scale` | 0.0132, 0.0583, 0.259, 1.15, 5.1, 22.6 | 4.44 | 0.0186, 0.0825, 0.366, 1.62, 7.21, 32 | 4.44 |
| `drift_yaw` | 0.00139, 0.00572, 0.0237, 0.0981, 0.406, 1.68 | 4.14 | 0.00233, 0.00962, 0.0398, 0.165, 0.683, 2.82 | 4.14 |
| `blur` | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | 1.88 | 0.00117, 0.00226, 0.00438, 0.00851, 0.0165, 0.032 | 1.94 |
| `exposure` | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4 | 3.36 | 0.0132, 0.0412, 0.129, 0.406, 1.27, 4 | 3.14 |
| `noise` | 0.5, 1.51, 4.59, 13.9, 42.1, 127 | 3.03 | 0.5, 1.51, 4.59, 13.9, 42.1, 127 | 3.03 |
| `stride` | 2, 4, 8, 16, 32, 64 | — | 2, 4, 8, 16, 32, 64 | — |

`levels.json` 的 sha256：fr3 `9d5cf4acdf6266e99fc86afae207fbc5183eb52dfdc9469869319e9c8c62ffb4`，fr1 `d7a33faf7353e02d451389a52139ec926af887547ffea78e529e794526ae7bdc`。加密轮按一条冻结规则加入了中点档位（[training.md §4](training.md#4-the-campaign)）；用到的每个档位都连同实测范围列在结果表里（[results.md §4](results.md#4-onset-collapse-psnr-tolerance-and-depth-per-scene)）。
读横轴时值得知道的两点：最高档的实测噪声标准差低于设定值（截断所致）；fr1 上最高的 `pose_rot` 档在全部训练帧上的点位移远大于在 8 个探测帧上的（决定 O4，训练前已记录）。

## 8. 构建和检查一个条件

`scripts/s03_60_make_condition.py <scene> --comp <kind>=<level> --k <k>` 把一个条件构建到 `data/<scene>/conditions/<name>/`（联合条件：两个 `--comp`；干净条件：`--clean`；`--group <g>` 则改写到 `data/<scene>/<g>/<name>/`，README 的复现部分就是这样用的）。它拒绝覆盖已有目录，并打印输入哈希。`scripts/s03_70_check_condition.py <dir>` 检查它（只有每一项都通过才返回 exit 0）：

| 项 | 检查内容 |
|---|---|
| FILES, ID | 每个文件与 manifest 的 sha256 一致，没有多余文件，只读；名字 = 组成部分和 k |
| P01 | 留出帧与干净条件相同，也与 T · c2w 的独立重算相同 |
| P02 | 训练帧只在声明的量上改变 |
| P03 | 从 (scene, kinds, levels, k) 重新生成：随机抽样和 pose 逐位相同，每张训练图像逐像素相同，点云逐字节相同 |
| P05 | 从文件重算的实测档位 = `pert_stats.json` = 定义 |
| N1 | 在这个条件上运行 nerfstudio 的 dataparser：scale 与 s 逐位相同，留出相机与干净相机相差在 1e-6 以内 |
| PLY | 点数和 sha256 = manifest；构建两次结果相同 |

每个 run 用到的条件都在训练它的那台主机上检查过（`logs/data/cond_checks/<host>/`）；run 记录保存检查记录的 sha256 和条件 manifest 的 sha256。条件在训练主机上生成；s05 的跨主机确定性检查发现两台主机生成的文件逐字节相同（2542 个文件，`logs/env/crosshost_determinism.json`）。一个 run 的输入哈希是训练输入（`transforms.json`、`sparse_pc.ply`、每张训练图像和深度文件）、arm 和两个 seed 的 sha256；成对的 `fixed`/`so3` run 共用同一个条件目录和输入文件。

如何在另一个工作区重建一个条件并比较：[../README.md §4](../README.md#4-reproducing-the-cpu-checks)。
