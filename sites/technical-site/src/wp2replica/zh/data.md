# 数据：来源、完整性、TUM 格式适配、划分、归一化与四种退化

图像、深度和位姿从哪里来，以及每个 run 的训练输入是怎样构建的。全部文档的索引：[../README.md](../README.md)；环境：[environment.md](environment.md)；训练：[training.md](training.md)；打分：[evaluation.md](evaluation.md)。这些规则在任何 Replica 训练 run 存在之前就在计划里冻结了（项目仓库的 `refine-logs/EXPERIMENT_PLAN.md` §2、§4）。所有时间均为 CET。

## 1. 来源、许可与引用

Replica（Straub et al. 2019，*The Replica Dataset*），使用 NICE-SLAM（Zhu et al. 2022）发布的渲染序列，这些序列沿用 iMAP（Sucar et al. 2021）的渲染设置。场景为 `room0` 和 `office0`。Replica 数据只许非商业研究使用；使用这些结果时请引用上面三项工作。

每个场景的压缩包有 2000 帧（`results/frame%06d.jpg`：RGB、JPEG、8 位、1200×680；`results/depth%06d.png`：uint16 深度）、`traj.txt`（2000 行，每行 16 个值，行优先的 4×4 camera-to-world 矩阵，OpenCV 约定：x 向右、y 向下、z 向前，单位米），以及共用的 `cam_params.json`（fx = fy = 600，cx = 599.5，cy = 339.5，深度比例 6553.5：深度（m）= 数值 ÷ 6553.5，是 z 深度）。位姿约定和深度比例在计划冻结之前就在数据上确认过（s01：OpenCV 约定的重投影残差远小于 OpenGL 约定；深度比例扫描在乘数 1.0 处最小）。

## 2. 压缩包与完整性链（计划修订 V1，已由用户接受）

冻结计划要求 va 自己下载压缩包，其 sha256 和解压清单都要与 tool 的一致，并且所有数据只能从这份下载生成。va 自己的下载没有完成（入站被限速，已下载的部分也丢失了），所以在任何条件或训练存在之前改了数据路线（决定 O8、O9）：源文件来自 **tool 上核对过的副本**，中转到 va，在 va 上重新准备。这个改动记录为计划修订 **V1**（计划 §17，决定 O13）；用户已于 2026-12-07 事后接受（决定 O15）。证据索引：`refine-logs/audit/s08_A2_provenance_index.json`（在项目仓库中；所有链接都成立：true）。

| 环节 | 证据 |
|---|---|
| 压缩包 | tool 的 `Replica.zip`，sha256 `dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548`（下载日志，s03 中复核），只读 |
| 压缩包测试 | 对每一项做 `unzip -t`，没有错误：32035 项 |
| 解压（tool，s01） | `room0`、`office0`、`cam_params.json` 和两个网格：8005 个文件；清单（C 排序的 sha256 列表）的 sha256 为 `2e72325d788c66fc9abb928534a035c43c3ddd0c8c22df0c89be497b69f4d7e1` |
| 中转 | 只中转准备步骤用到的 803 个源文件；在 va 上每个文件的 sha256 和大小都与 s01 清单相同（`logs/data/s03_sources_verify.json`）；中转包两端一致 |
| 准备 | 在 tool 上准备两次（结果相同），再在 va 上用逐字节相同的脚本准备一次：frames、`raw_tum/` 和 JSON 都与 tool 的相同（`logs/data/s03_prepared_compare.json`） |

解压脚本没有对压缩包本身运行 `sha256sum -c`；压缩包的 sha256 是下载脚本在解压之前算出的，之后又在同一个只读文件上复核过（只记录，不重做）。

## 3. TUM 格式适配（`scripts/s03_10_prepare_replica.py`）

Replica 一次性转换成审查过的 WP2 v2 代码读取的 TUM 布局，所以 v2 代码可以原样运行：

- **图像**：JPEG 解码一次（Pillow 10.4.0）后存成 PNG；对每一帧，OpenCV 和 Pillow 读出的 PNG 都等于这次解码（room0 true，office0 true）。因此干净图像里含有源文件的 JPEG 压缩伪影。
- **深度**：重编码为 TUM 单位 5000 = 1 m：d16 = rint(raw ÷ 6553.5 × 5000)，0 保持为 0；最大重编码误差 0.100 mm（room0）和 0.100 mm（office0）。深于 5 m 的像素：room0 中占非零深度像素的 2.80 %，office0 中为 0.00 %（只记录；点云用 0.1–5.0 m，见第 5 节；评测没有范围限制）。
- **时间戳**：Replica 没有时间戳。第 n 帧的 RGB、深度和位姿都取 τ_n = `"%.6f" % (n / 30)`，这是**名义 30 Hz 时间基准，是一个假设**（计划 §4.3，决定 O6）。它只影响 `blur`，后者的档位是这个时间基准上以秒计的曝光时间。
- **位姿**：`traj.txt` 第 n 行 → `raw_tum/groundtruth.txt` 中 τ_n 处（四元数 + 平移；往返转换在 1e-12 以内精确）。

## 4. 帧与划分（在任何退化存在之前冻结并求哈希）

每 10 个原始帧取 1 个（n = 0, 10, …），i = n ÷ 10；验证 i % 8 = 4，test i % 8 = 0，其余为训练：

| 场景 | 帧数 | 训练 | 验证 | test | `split.lock.json` sha256 |
|---|---|---|---|---|---|
| room0 | 200 | 150 | 25 | 25 | `6320f3aecfd4e9ce9d02f8f4aa0ee9e1b0c092af73be28ef52b2f6698dba17c8` |
| office0 | 200 | 150 | 25 | 25 | `024b06c56d3d492f3d63c5f4175cba17c0d33aa37baeeae786abad0b3de4e729` |

代表视角（V-near / V-mid / V-far，帧序号 i；只用于渲染图和记录）：room0 验证 172 / 76 / 36，test 176 / 64 / 16；office0 验证 68 / 156 / 132，test 72 / 160 / 128。数据检查 R01–R09（`scripts/s03_30_check_replica.py`，`data/<scene>/check_data_va.json`）全部通过：压缩包与源文件、帧数与位姿有效性、位姿约定、图像与深度解码、划分、干净点云、有效深度比例、深度比例、经继承的读取器验证的适配不变量。

## 5. 归一化与初始点云

每个场景只用干净的训练相机算出一个固定变换（nerfstudio 的 `auto_orient_and_center_poses`，method `up`，centre `poses`；比例 s = 1 / max |translation|），存在 `norm.json` 里并传给 dataparser（`--orientation-method none --center-method none --auto-scale-poses False --scale-factor s`）：s = 0.6293124621993521（room0），0.7189915374624181（office0）。一个场景的所有条件都用同一个变换。

每个条件的初始点云来自它自己的训练帧、自己的输入位姿和自己的训练图像颜色，配合干净深度：每 4 个像素取 1 个，深度 0.1–5.0 m，2 cm 体素，最多 300,000 个点（WP1 的参数，`scripts/tum_lib.py`，与 WP2 v2 的副本逐字节相同）。构建两次并逐字节比较。

## 6. 四种退化

只改训练帧（它们的位姿或图像）。验证帧和 test 帧在每个条件里都保持干净的 RGB、深度和位姿。深度从不退化。定义同 WP2 v2（j = 按时间顺序的训练帧）：

| κ | 请求的档位 ℓ（单位） | 定义 | 实测档位（x 轴） |
|---|---|---|---|
| `pose_rot` | RMS 旋转角（°） | r_j = (ℓ/√3) z_j，z_j ~ N(0, I₃)；R'_j = R_j Exp([r_j]×)（相机坐标系），中心不变 | angle(R_jᵀR'_j) 的 RMS |
| `pose_trans` | RMS 平移（cm） | C'_j = C_j + (ℓ/√3) z_j（世界坐标系），旋转不变 | ‖C'_j − C_j‖ 的 RMS |
| `blur` | 曝光时间 τ（s，名义 30 Hz 时间基准：假设） | 把干净的线性光照图像按插值轨迹在 τ 内的采样位姿变换后取平均（干净深度，前向变换） | τ（确定性） |
| `exposure` | log₂ 增益离散度 σ_EV（EV） | 每帧在线性光照中乘增益 2^(ℓ z_j)，截断，重新做 sRGB 编码 | 增益的总体标准差（EV） |

- 随机数同 v2（每个场景、种类和 k 用 `PCG64(SeedSequence(...))`）；同一个（场景，种类，k）的每一档用同一组抽样，所以重复 k 在不同档之间只差 ℓ。`blur` 不用随机数，它的各次重复只差训练 seed。
- 模糊模型忽略曝光期间的遮挡和深度变化。每个 `blur` 条件都在轨迹范围之内（没有时间截断）。
- 每个条件保存 `pert.npz` 和 `pert_stats.json`（请求的和实测的档位、输入位姿的 ATE/RPE、平均重投影位移、模糊采样数），全部在 `CONDITION_MANIFEST.json` 中求哈希。

## 7. 档位（fr3 的粗网格档位，在任何训练之前冻结）

档位是 **WP2 v2 中 fr3 的六个粗网格档位，逐元素相同**（计划 §4.2），所以 Replica 和 fr3 在相同的绝对强度上比较（fr1 在 v2 中有自己的档位）：

| κ | 档位（单位见第 6 节） | 与 fr3 相同 |
|---|---|---|
| `pose_rot` | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19 | true |
| `pose_trans` | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | true |
| `blur` | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | true |
| `exposure` | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4 | true |

`levels.lock.json` 的 sha256：room0 `901d72b6dbf8ba96506101cc39427df0b410bbc24538e935b7ac9ed2a2e10005`，office0 `dc4c202dee8519bb2f4adc04a6f95f67d9da6adda96c4c638e885488542a6139`。v2 的起点探测在 Replica 上运行过，只作记录（计划 §4.4），不改变任何档位。粗网格协议没有加密轮；之后细档一轮（计划修订 V2）的档位见第 9 节。

## 8. 构建与检查一个条件

`scripts/s03_60_make_condition.py <scene> --comp <kind>=<level> --k <k>` 把一个条件构建到 `data/<scene>/conditions/<name>/`（干净条件：`--clean`；`--group <g>` 改为写到 `data/<scene>/<g>/<name>/`，如 README 的复现步骤）。它拒绝覆盖已有目录，并打印输入哈希。`scripts/s03_70_check_condition.py <dir>` 检查它（只有每一项都通过才以 0 退出）：

| 项目 | 检查内容 |
|---|---|
| FILES, ID | 每个文件与 manifest 的 sha256 相符，没有多余文件，只读；名称 = 组成部分和 k |
| P01 | 留出帧与干净条件相同，也与对变换的独立重算相同 |
| P02 | 训练帧只在声明的量上改变 |
| P03 | 由（场景，种类，档位，k）重新生成：抽样和位姿逐位相同，每张训练图像逐像素相同，点云逐字节相同 |
| P05 | 从文件重算的实测档位 = `pert_stats.json` = 定义 |
| N1 | nerfstudio 的 dataparser 读这个条件：比例 = s 逐位相同，留出相机 = 干净的 |
| PLY | 点数和 sha256 = manifest；构建两次结果相同 |

run 用到的每个条件都在 va 上检查过（`logs/data/cond_checks/va/`）；run 记录保存检查记录的 sha256 和条件 manifest 的 sha256。一个 run 的输入哈希是训练输入（`transforms.json`、`sparse_pc.ply`、每张训练图像和深度文件）、组别和两个 seed 的 sha256；配对的 `fixed`/`so3` run 共用同一个条件目录和输入文件。

怎样在一个独立的工作区里重建一个条件并比较：[../README.md §4](../README.md#4-reproducing-the-cpu-checks)。

## 9. 细档一轮的档位与条件（计划修订 V2）

用户在 2026-12-07 决定做细档一轮（决定 O16），当时已经看过粗网格的验证与 test 结果。计划修订 V2（项目仓库中的 `refine-logs/EXPERIMENT_PLAN_V2.md`）在任何新 run 之前写定了规则（计划修订 V2 §3.2）：每种扰动取最小粗档以下的两个半步，以及粗档之间的几何中点，一直到包含两个场景中较大的验证 (b) 交点的那个粗档区间的上端；两个场景用同一套档位；只做 `fixed` 组；两次重复（k = 0, 1）。粗档位直接复用，不重跑。档位在 2026-12-07 13:08:12 CET 于 va 上写出并锁定（`data/<scene>/levels_v2.json`；锁的 sha256：room0 `f9a138e8717bf0037dfff90892a8a7a3b13180ca906a62401190984849080627`，office0 `ef156c2536a0090912d2320f5ae44b342cfde8a505bb2ce7aa75dcb8d04ceaa9`），早于第一个细档 run。

| κ | 新档位（单位同第 6 节） | 合并网格（粗档 + 新档） |
|---|---|---|
| `pose_rot` | 0.00308, 0.00638, 0.0273 | 0.00308, 0.00638, 0.0132, 0.0273, 0.0563, 0.241, 1.04, 4.44, 19 |
| `pose_trans` | 0.00868, 0.018, 0.0769 | 0.00868, 0.018, 0.0372, 0.0769, 0.159, 0.683, 2.93, 12.6, 53.8 |
| `blur` | 0.000741, 0.00101, 0.0019, 0.00355, 0.00666 | 0.000741, 0.00101, 0.00139, 0.0019, 0.00259, 0.00355, 0.00486, 0.00666, 0.00913, 0.0171, 0.0321 |
| `exposure` | 0.00276, 0.00507, 0.017, 0.0572 | 0.00276, 0.00507, 0.0093, 0.017, 0.0312, 0.0572, 0.105, 0.354, 1.19, 4 |

- 50 个新条件，用与粗网格条件相同的生成器构建、相同的检查核对（第 8 节）；`blur` 不用随机数，所以一个档位的两次重复共用一个 `blur` 条件。V2 自检（`logs/data/s13_selftest_v2.json`，ok：true）检查身份、检查记录、请求的档位、blur 没有时间截断、输入哈希互不相同，并且每种扰动逐字节重建一个条件。
- 在最小的新 exposure 档 0.00276 EV，150 个训练帧中有 147–149 个与干净帧逐字节相同（[results.md §11.6](results.md#116-smallest-exposure-level)）。
- `blur` 档位是名义 30 Hz 时间基准上的曝光时间（这是假设，第 3 节）。
