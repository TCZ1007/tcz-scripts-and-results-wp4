# Experiment Plan — WP2 Replica：在两个 Replica 场景上重跑 WP2 v2 精简协议（4 种退化，固定位姿组 + SO3xR3 配对）

**Problem**：WP2 v2（TUM fr1/desk、fr3/long_office_household）里有几处结果可能来自 TUM 数据本身（位姿真值误差、原图不干净、Kinect 深度、低基线 PSNR）。在 Replica（NICE-SLAM 渲染版）`room0`、`office0` 上用**同一实现、同一协议、fr3 的绝对档位**重跑 4 种退化，看这些现象在没有 TUM 这些特性的数据上是否仍然出现（REQUIREMENTS §1–§2）。
**性质**：固定 3DGS 基线（Nerfstudio 1.1.5 `splatfacto` 默认设置）上的**分析研究**，不是新方法：不发明 claim、不调超参数、不做消融、不做"3 个 seed 的方法比较"。一次重复 = 噪声抽样 k + 训练 seed k（k = 0, 1），与第 k 个干净参照一一配对。`SO3xR3` 组是匹配对照，不是调过的方法。
**写法**：本计划是相对 **WP2 v2 冻结计划** [`../../wp2-v2-degradations/refine-logs/EXPERIMENT_PLAN.md`](../../wp2-v2-degradations/refine-logs/EXPERIMENT_PLAN.md)（下文"v2 §n"，含其修订 V1）的**差异**。v2 的规则凡未在本计划改写的一律**原样继承**；每处不同都在 §14 差异表里给理由。v2 的决定记录见 `../../wp2-v2-degradations/refine-logs/DECISIONS.md`（下文"v2 S02-n / O-n"）。
**Date**：2026-12-05（s02，编排步骤，O5：在 s01 的 session 里执行；计划由编排者签字，O2）
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)（§3 D1–D5 不改；§4 F1–F7 默认值；§5 open items 1–8）、[DECISIONS.md](DECISIONS.md)（O1–O5、S01-1、S01-2）、[orchestration/s01_report.md](orchestration/s01_report.md)（数据事实、"新发现"1–7）、数据事实原件 [`../remote-mirror/tool/logs/data/s01_data_facts.json`](../remote-mirror/tool/logs/data/s01_data_facts.json)（下文"facts"）、v2 冻结计划与 DECISIONS、v2 已审代码（本地镜像 `../../wp2-v2-degradations/remote-mirror/va/scripts/`）、v2 fr3 档位 `../../wp2-v2-degradations/remote-mirror/va/data/fr3_long_office_household/levels.json`（sha256 `9d5cf4acdf6266e99fc86afae207fbc5183eb52dfdc9469869319e9c8c62ffb4`）。
**冻结**：本计划的所有常数、阈值、判定规则都在**任何 Replica 训练 run 存在之前**定下（2026-12-05：只有 s01 在 tool 上的解压数据和事实 JSON，va 上尚无解压数据，两台主机都没有条件、训练或评测结果）。改动按 §17 走修订；看到数据之后改冻结内容 = 用户闸门 3。
**审查**：Codex `gpt-5.6-sol` 分块计划审查 P1（Replica 特有的数据与扰动定义：WARN，3 项必改）、P2（继承关系与差异表的完整性：FAIL，4 项必改），必改项已在签字前修改（下文标 *P1-n*、*P2-n*，汇总见 §17「审查修改」），复审见 `plan_review_*_re1.md`。
**签字的选择**：原标「待编排者确认」的三处（§2.2 TUM 格式适配、§4.3 名义 30 Hz 时间基准、§10 预算门 50 h）和深度范围 0.1–5.0 m 保持不变（§2.6），已由编排者确认（DECISIONS O6）。

**本计划用到的 s01 事实**（facts JSON，tool 上 tool 副本 sha256 `dc18265e…a548` 解压；va 副本在 s03 复核，O4）：每场景 2000 帧（`results/frame%06d.jpg` RGB JPEG 8 位 1200×680、`results/depth%06d.png` uint16）；`cam_params.json`：w 1200、h 680、fx = fy = 600.0、cx 599.5、cy 339.5、scale 6553.5；`traj.txt` 2000 行 × 16 数 = 行优先 4×4 c2w，**OpenCV 约定**（重投影：room0 50/50、office0 49/49 可判定帧对，OpenGL 残差大 198–611 倍）；深度 ÷ 6553.5 = z 深度（米），scale 扫描在 1.0 处最小；深度（每 10 帧）room0 p50 2.90 m、最大 6.11 m、非零像素中 > 5 m 占 2.80 %，office0 p50 2.07 m、最大 4.41 m、> 5 m 占 0 %；相邻原始帧运动中位数 room0 1.25 cm / 0.34°，office0 0.92 cm / 0.46°（office0 p99 2.66°、最大 3.79°）。s02 只读复核（tool，`nerfstudio_wp2`，CPU，不写工作区）：深度按 §2.2 重编码到 5000/m 的最大量化误差 1.0e-4 m、没有非零值变 0、最大值 30540（< 65535）；旋转矩阵 → 四元数 → 旋转矩阵往返最大误差 4.2e-14。

---

## 0. 符号

同 v2 §0，改动：σ ∈ {`room0`, `office0`}；κ ∈ {`pose_rot`, `pose_trans`, `blur`, `exposure`}；k ∈ {0, 1}（粗网格），干净参照 k ∈ {0..4}；没有加密（k ∈ {2, 3} 不出现）。i = 选中帧（每 10 帧 1 帧）的时间序号 0..199，n_raw = 原始帧号 = 10·i。

---

## 1. 要回答的问题与不做的推断

| ID | 问题（REQUIREMENTS §2） | 测量（本计划） |
|---|---|---|
| Q1 | TUM 位姿真值误差是否影响位姿类结果 | `so3` 干净参照的 ATE after（v2 §5.3）；`so3` − `fixed` 干净参照的 val PSNR/SSIM 差；`pose_rot`/`pose_trans` 在 fr3 同一绝对档位上的 (a) 判定、(b) ℓ_tol 和 1 dB 交点、ΔPSNR（§12 表 T2–T5） |
| Q2 | "干净不干净"是否影响 blur/exposure | blur、exposure 的 (a) onset、(b)、ΔPSNR（同档位并列 fr3；fr1 用它自己的档位，并列不插值） |
| Q3 | 深度判据是否受传感器深度限制 | (c) 的 onset 与 (a)(b) 的相对位置；(c) 用渲染真值深度（§3、§6） |
| Q4 | 低基线 PSNR 是否掩盖早期退化 | 干净基线（PSNR/SSIM/LPIPS、q_min、带宽 w）；小档位的 ΔPSNR 与 (a) 判定 |

**不做的推断**（继承 v2 §1 的全部条目，按 Replica 改写；写进结果文档）：
- Replica 与 TUM 同时在多方面不同（合成渲染、场景内容、轨迹、分辨率 1200×680 vs 640×480、帧数 150 vs 186/215 训练帧、JPEG vs PNG、名义帧率）。只说"某现象在 Replica 上是否仍然出现"，**不**把差异归因到单一 TUM 特性（REQUIREMENTS §2 解释边界）。
- 不跨种类比较"谁更敏感"；两次重复只给散点、计数、最小–最大，不给置信区间或显著性；不做统计检验（§12）。
- (a) 对位姿类按 v2 O15 解读为"可检测变化的起点"，画质损失看 (b)；(a)(b)(c) 和平均 ΔSSIM/ΔPSNR 并列报告。
- Replica 的深度是网格渲染的真值深度（不是传感器），(c) 是与渲染真值几何的一致性；有支撑像素集合仍随条件变化（覆盖率并列报告）。
- Replica 的 RGB 是 JPEG（有损），"干净"参照含压缩伪影（§2.2、S02-10）；blur 的时间轴是假设的 30 Hz（§4.3、S02-1），以秒为单位的 blur 档位与 fr3 的可比性依赖这个假设。
- 结论只对每 10 帧取 1（200 帧，150 训练帧）和这两个场景成立；没有加密轮，onset 区间只到粗网格分辨率（比值 r = fr3 的 r，§4.2）。
- `SO3xR3` 的差异只描述为"在这些输入上开/关位姿优化的配对差"。

---

## 2. 数据、划分、归一化、初始化、代表视角（冻结）

### 2.1 来源与核对（O4、s01 报告末尾）
- 数据：NICE-SLAM `Replica.zip`（12,442,855,671 B，Last-Modified 2022-04-05，上游无 checksum），sha256 `dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548`（tool 副本，`remote-mirror/tool/logs/data/s00_download_v2_20261205_012304.log:22`）。
- **va 是唯一的数据生成主机**（S02-13）：s03 第一项 = va 自己的下载完成且 sha256 等于上面的值 → 在 va 用 `scripts/s01_extract.sh`（与 tool 同一字节）解压 → va 清单与 tool 清单按 `LC_ALL=C sort -k3` 后逐行相同（tool 清单 C 排序后 sha256 `2e72325d…f4d7e1`）。任一不等 → BLOCKED，不从 tool 推数据（va 入站限速，S01-2）。
- **已修订（V1，§17；O8/O9，O13）**：上一条的门在 s03 中被替换为 tool 副本 + 中转 + va 重新准备的核对链（见 §17 修订记录）。
- 解压结果只读：`data/raw/Replica/{room0,office0}/{results/,traj.txt}`、`cam_params.json`、两个 mesh（mesh 不参与任何计算，只作来源记录）。

### 2.2 TUM 格式适配（新写 `s03_10_prepare_replica.py`；S02-12，O6）
目的：让 v2 已审代码（读 TUM 风格的 `frames/`、`split.json`、`rgb.txt`、`groundtruth.txt`、5000/m 深度）尽量原样复用（U4）。每个场景在 `data/<scene>/` 下写：
- **选中帧**（§2.3 的 200 帧）`frames/rgb/<name>.png`：PIL 解码原 JPEG（`Image.open(...).convert("RGB")`）后**无损**写 PNG。检查：200 帧的 PNG 解码像素 = JPEG 解码像素（逐位）；原 JPEG 的 sha256 写进 `split.json` 作来源。理由：nerfstudio 也用 PIL 解码，训练看到的像素与直接读 JPEG 相同；图像类条件写 PNG（v2 `v2_cond.py:14`），零扰动与干净逐位相同的检查（v2 §2.5）仍然成立（S02-10）。
- **深度** `frames/depth/<name>.png`：d16 = `np.rint(raw_u16 / 6553.5 * 5000)`（uint16，0 保持 0，5000 = 1 m，与 TUM 相同）。量化误差 ≤ 0.1 mm（s02 复核：最大 1.0e-4 m，没有非零变 0，最大 30540）；检查：每帧 max|d16/5000 − raw/6553.5| ≤ 1.0e-4 m + 1e-9，非零集合相同。这样 v2 代码里所有"PNG / 5000 = 米"的地方（`v2_common.DEPTH_PNG_PER_METRE`、`tum_lib`、`v2_evlib`）不用改。深度是 z 深度（facts `depth_kind_check`），与 TUM 相同。
- **时间戳的唯一写法**（*P1-2*）：原始帧 n 的时间戳**字符串** τ_n = `"%.6f" % (n / 30)`，只生成一次；`rgb.txt`、`depth.txt`、`groundtruth.txt` 写这个字符串，`split.json` 的 `rgb_ts`/`gt_ts` = `float(τ_n)`（同一字符串解析出的同一 double）。所以时间戳不是精确的 n/30：相邻差只有 0.033333 和 0.033334 两种值，**中位数 = 0.033333 s**（由这 2000 个字符串算出，s02；这是显示的十进制值，算出的 double ≈ 0.03333300000000006，上限和门都用算出的 double）。
- **序列元数据**（只给 blur 用，§4.3）`raw_tum/`：`rgb.txt`、`depth.txt`（2000 行，时间戳 τ_n，文件名指向 `results/` 下的原文件，只作记录）、`groundtruth.txt`（2000 行，`t_n tx ty tz qx qy qz qw`，由 `traj.txt` 第 n 行的 c2w（OpenCV）换成平移 + 单位四元数，`repr` 精度；检查：用 v2 `tum_lib.pose_c2w` 读回与 `traj.txt` 逐元素差 ≤ 1e-12（s02 复核往返 4.2e-14））。
- `split.json`（v2 §2.3 的帧表模式：i、split、rgb/depth 文件名、`rgb_ts` = `gt_ts` = `float(τ_{10i})`（名义）、`dt_gt` = 0、`c2w_cv` = `traj.txt` 第 10i 行、JPEG/PNG/深度 sha256、`src_rgb`/`src_depth`）、`SPLIT_v2.txt`（人读）、`views.json`、`split.lock.json`（v2 §2.3：全部 0444，在任何扰动、norm、PLY 之前锁定）。另写 `prepare.json`（cam_params 原文与 sha256、深度重编码与 JPEG→PNG 检查结果、名义帧率 30 Hz 的声明）。

### 2.3 取帧与划分（F3）
- 原始帧 n = 0, 10, 20, …, 1990（每 10 帧 1 帧）→ 200 帧，i = n/10。`traj.txt` 第 n 行（0 起）↔ `frame%06d`/`depth%06d` 的 n（s01：2000 行 = 2000 帧，重投影检验按这个对应关系一边倒）。
- 划分（v2 fr3 规则）：test = i%8==0、val = i%8==4、train = 其余 → **150 / 25 / 25**（facts `selection`）。两场景相同规则。
- 门：选中帧数 = 200、计数 = 150/25/25、不相交且完整；否则停下。

### 2.4 位姿约定（S02-2）
- `c2w_cv` = `traj.txt` 的 4×4（OpenCV：x 右、y 下、z 前；Replica 世界系；米），**不翻转**。v2 的 `c2w_gl = c2w_cv @ diag(1,−1,−1,1)` 等全部照旧。
- 复核（s03，在 va 解压数据上）：用 s01 的 `scripts/s01_data_facts.py`（同一字节，sha256 `8d431651…`）重跑，`pose_convention.verdict.winner == "opencv"` 且 `one_sided == true`（两场景）；结果 JSON 除 `started/host/elapsed_s` 外与 tool 的相同。不满足 → BLOCKED。

### 2.5 归一化（继承 v2 §2.4，S02-3）
机制原样：只用干净训练相机，nerfstudio `auto_orient_and_center_poses(method="up", center_method="poses")` + s = 1/max|t'|；所有条件、两组 arm 共用 (T, s)；N1、N2 检查与负对照照旧。Replica 的场景尺度（facts `traj.position_min_m/max_m`：相机位置在单个轴上最大跨度 room0 约 3.1 m、office0 约 2.5 m）与 TUM 不同，s 由同一规则算出，不另设。米制深度 = 渲染深度 / s。

### 2.6 初始点云（继承 v2 §2.5；S02-9）
参数不变：每 4 像素取点、深度 **0.1–5.0 m**、2 cm 体素、≤ 300,000 点（`default_rng(0)` 抽样）、只用训练帧、点乘 T。room0 有 2.80 % 的非零深度像素 > 5 m（facts），它们不进 PLY；每个条件的 PLY 构建记录"超出范围被丢弃的像素比例"（新记录字段，不改算法）。PLY 内参用 §2.2 的 cam_params（tum_lib 硬编码的是 fr3 内参，v2 `v2_cond.py:79` 已按场景内参包装）。

### 2.7 代表视角（继承 v2 §2.7；S02-5）
规则原样：每个留出划分 V-near / V-mid / V-far，按 GT 有效深度（0.1–5.0 m）的中位数选，只用干净数据，锁进 `views.json`。room0 的 > 5 m 像素不参与中位数（同 §2.6 的范围；记录每个视角被排除的比例）。

### 2.8 数据检查（新写 `s03_30_check_replica.py`，替代 v2 D01–D08；CPU，va）
| ID | 检查 | 门 |
|---|---|---|
| R01 | va 下载 sha256 = §2.1 值；va 清单 = tool 清单（C 排序后逐行） | 相等 |
| R02 | 每场景 2000 帧 + `traj.txt` 2000 行，每行 16 数，最后一行 0 0 0 1，\|RᵀR−I\| ≤ 1e-9、det ∈ [1−1e-9, 1+1e-9] | 全部 |
| R03 | 位姿约定复核（§2.4） | opencv 且 one_sided |
| R04 | 选中帧：RGB uint8 三通道 1200×680、深度 uint16 680×1200、PIL 与 cv2 读深度相等；JPEG→PNG 像素逐位相等；深度重编码误差 ≤ 1.0e-4 m + 1e-9、非零集合相同；`groundtruth.txt` 往返 ≤ 1e-12 | 全部 |
| R05 | 划分：200 帧，150/25/25，不相交且完整，规则 test i%8==0 / val i%8==4 | 全部 |
| R06 | 干净 PLY 只来自训练帧、两次构建逐字节相同、点数 > 0 | 全部 |
| R07 | 选中帧 0.1–5.0 m 有效深度比例的均值 ≥ 0.5（v2 D08 的门）；room0/office0 > 5 m 比例只记录 | 门 + 记录 |
| R08 | 深度 scale 扫描（s01 facts 的方法）在倍数 1.0 处最小；z 深度残差 < 射线长度残差 | 全部 |
| R09 | **适配不变量，经继承的读取代码检查**（*P1-1*）：用 s03 的 `v2_common.load_scene`（验锁）读 `split.json`：`frames` 按 i 排序且 i = 0…199 连续、`frames[i]["i"] == i`、源帧号 n = 10i；每帧 `frame_path` 解析出的 RGB/深度文件存在且 sha256 = `split.json` 记录值，`src_rgb`/`src_depth` = `results/frame%06d.jpg`/`depth%06d.png`（n）且其 sha256 = 记录值；`c2w_all[i]` = `traj.txt` 第 10i 行（逐元素相等，同一解析）；`rgb_ts` = `gt_ts` = `rgb.txt` 与 `groundtruth.txt` 第 10i 行时间戳的 `float`（相等）；`groundtruth.txt` 行数 = 2000、时间戳严格递增、第 n 行时间 = `float(τ_n)`；用 v2 `v2_pert.Trajectory`（`v2_cond.gt_trajectory` 的同一路径）在 `rgb_ts` 处取的位姿与 `c2w_cv` 差 ≤ 1e-12、越界计数 0 | 全部 |

---

## 3. 训练、seed、指标实现、环境（继承 v2 §3，冻结）

- v2 §3.1 训练（splatfacto 默认、30,000 步、`nerfstudio-data` + §2.5 的 4 个选项；`fixed` = `camera-optimizer.mode off`，`so3` = `SO3xR3` 默认参数；配置 diff 白名单）、§3.2 seed（`machine.seed` 和 `train-cameras-sampling-seed` 都 = k）、§3.3 指标（splatfacto 自己的 PSNR/SSIM/LPIPS-alex；深度 GT = 干净深度 PNG / 5000（§2.2 的重编码）、预测 = 渲染深度 / s、有支撑 = GT > 0 ∩ 预测有限 ∩ accumulation ≥ 0.5；**不设量程**，所以 room0 > 5 m 的像素**在 (c) 中参与**，S02-9）、§3.4 训练中 val 评估（默认，只作日志）、§3.6 每个 run 记录与精简 checkpoint：全部原样。
- §3.5 JIT 缓存：`TORCH_EXTENSIONS_DIR = <wp2replica>/.torch_extensions/va_gpu6|va_gpu7`（不用 v2 或试点的缓存）；每槽位在 s04 冷编译一次，之后每个 run 检查命中。
- va 运行环境：继承 v2 战役的最终做法（v2 O14 / S05-9：`OMP/MKL/OPENBLAS_NUM_THREADS` 限制和 nerfstudio 输出放节点本地盘，只是环境与路径，不是训练设置）；s03 把所用的确切值写进 wrapper 并在 `run_meta.json` 记录。

---

## 4. 4 种单一扰动（冻结）

### 4.1 共同约定（继承 v2 §4.1）
- 只作用于训练帧；位姿在 Replica 世界系、OpenCV c2w（米）上施加，然后乘 T；图像在 8 位 sRGB 上读入（§2.2 的 PNG），需要线性光时用 IEC 61966-2-1。
- 随机数流原样：`Generator(PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j]))))`，kind_id 同 v2（pose_rot 1、pose_trans 2、blur 5、exposure 6），**scene_id room0 = 10、office0 = 11**（新值，与 fr1 = 1、fr3 = 3 不冲突；S02-15）。抽样顺序、取整 round3、CRN、`pert.npz`/`pert_stats.json`/`CONDITION_MANIFEST.json` 原样；`sequence_metadata_sha256` 记录 §2.2 的 `raw_tum/{groundtruth.txt, rgb.txt}` 和原 `traj.txt`、`cam_params.json`。
- 确定性种类：`blur` 没有随机数，重复只差训练 seed（v2 R21）。

### 4.2 档位 = fr3 的绝对档位（F4，S02-14）
v2 §4.2 的定义表（4 个种类的行）原样。档位**不**由探测规则生成，而是从 v2 fr3 的 `levels.json`（sha256 `9d5cf4ac…2ffb4`，`kinds.<κ>.levels`）逐字复制：

| κ | 单位（横轴实测量同 v2 §4.2） | ℓ_0 … ℓ_5 | fr3 的 r（只作说明） |
|---|---|---|---|
| `pose_rot` | RMS 旋转角（°） | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19.0 | ≈ 4.3 |
| `pose_trans` | RMS 平移（cm） | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | ≈ 4.3 |
| `blur` | 曝光时间 τ（s） | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | ≈ 1.88 |
| `exposure` | log₂ 增益离散度（EV） | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4.0 | ≈ 3.4 |

- 每场景写 `levels.json`（来源文件路径与 sha256、上表、本场景的记录量，见 §4.4）和 `levels.lock.json`，在任何条件生成之前锁定。
- 门（不满足 → 停下报告，不改档位）：**逐元素相等**（*P1-3*）：来源文件 sha256 = `9d5cf4acdf6266e99fc86afae207fbc5183eb52dfdc9469869319e9c8c62ffb4`，且每个 κ 的 `levels.json` `kinds.<κ>.levels` 与来源 `kinds.<κ>.levels`（JSON 解析后的 6 个 double）逐个 `==`，长度 6；每档 ≤ 该种类的 v2 原生上限（30°、100 cm、4 EV；blur ≤ 本场景的原生上限 0.033333 s，§4.3）；6 档严格递增；k = 0 的输入哈希互不相同。fr3 的档位按构造满足前三项（fr3 blur 上限 0.03215 s < 1/30 s）。
- 命名同 v2 §4.2：`<scene>_<kind>_<level><unit>_k<k>_<arm>`，例如 `room0_pose_rot_0p241deg_k0_fixed`、`office0_blur_0p00486s_k1_fixed`。

### 4.3 运动模糊的时间基准（OI1、s01 新发现 3；S02-1，O6）
- Replica 没有时间戳。冻结：**名义帧率 30 Hz**，原始帧 n 的时刻 = `float(τ_n)`（§2.2 的唯一写法，≈ n/30 s）；`traj.txt` 的 2000 个位姿就是 blur 用的"动捕轨迹"（`raw_tum/groundtruth.txt`，§2.2），按 v2 §4.3 原样插值（平移线性、旋转 SLERP，越界夹到端点并计数）；帧 j 的参考时刻 t0 = `rgb_ts` = `float(τ_{10i})`（曝光中点假设）；采样、M、反投影、有效样本、覆盖率、源深度有效率全部原样（深度有效范围 0.1–5.0 m，超出用该帧有效深度中位数代替并计数，S02-9）。
- 档位仍是 fr3 的**秒数**（F4）；Replica 的 blur 原生上限 = `rgb.txt` 相邻时间戳差的中位数（v2 `s03_50_levels.blur_ceiling` 的同一定义）= **0.033333 s** > fr3 的最高档 0.0321 s（不触上限）。曝光窗 [t0 − τ/2, t0 + τ/2] 以原始位姿节点 10i 为中心，τ/2 ≤ 0.01605 s < 最小相邻间隔 0.033333 s，所以窗跨两个插值区间 [τ_{n−1}, τ_n] 和 [τ_n, τ_{n+1}]（n = 10i），**最多用到 3 个原始位姿** n−1、n、n+1（*P1-2*，原写"两个"有误）。
- **越界门**（*P1-2*）：train 帧的 n 在 10…1990（i = 0 属于 test，i = 199 → n = 1990），窗口两端都在 [τ_0, τ_1999] 内，所以每个 blur 条件（含 selftest）的 `n_time_clamped` 之和必须 **= 0**；≠ 0 → 停下报告（数据或时间戳生成有错），不改规则。
- 理由：s01 facts 显示 Replica 每个原始帧的运动与 fr3 每个源帧的运动量级相同（平移中位数 room0 1.25 cm、office0 0.92 cm vs fr3 ≈ 0.83 cm；旋转 0.34° / 0.46° vs ≈ 0.34°；fr3 的值 = v2 时间戳速度中位数 × 源帧间隔中位数，facts `v2_reference_motion`）。按 30 Hz，同样秒数的曝光对应相近的运动，绝对档位的对照有意义；这只是一个假设，结果文档写明。
- 每个 blur 条件照 v2 记录模糊位移均值和 90 分位（px）、覆盖率、越界次数；结果并列这些像素量作为辅助轴（§4.4）。
- 没选：(b) 把 fr3 档位按"源帧间隔的比例"换算（0.0321/0.03215 × 1/30 …）——与 (a) 只差约 4 %，却破坏"相同绝对档位"（F4）；(c) 用 NICE-SLAM 渲染的某个帧率——上游没有给出。

### 4.4 记录量与辅助对照轴（OI4；S02-4）
- 继承 v2 §4.2 的"另外记录"列：位姿类每个条件的 d̄（全部训练帧的平均重投影位移，px，v2 §4.4 的算法，用 Replica 内参和干净深度 0.1–5.0 m），blur 的模糊位移 px，exposure 的增益范围与截断比例。
- s03 在每场景的 `levels.json` 里**只记录不使用**：v2 §4.4 的 ḡ（8 个探测帧，DN/px）、几何门槛 0.5/ḡ、按 v2 §4.4 探测得到的 Replica 自己的起点 ℓ0（仅供对照"低基线是否掩盖早期退化"，Q4）、每个档位在探测帧上的效应（图像类 RMS DN、几何类 d̄）、W/4 = 300 px 是否被越过。**这些量不改档位、不触发停止**（与 v2 §4.6 的复核不同：v2 复核的是 v2 自己生成的档位；这里档位来自 fr3，可比性优先，S02-14）。
- 结果文档：主轴 = 实测强度 ℓ̂（与 fr3 同单位）；辅助轴 = d̄ / 模糊位移（派生量，标明），用于 OI4 "同一 cm 在不同场景深度下像素位移不同"。

### 4.5 RB 代码问题的负对照（继承 v2 §4.7 的子集）
问题 1（稀疏对齐）、3（模糊覆盖率）、4（test 上不重算阈值）、5（训练坐标）的单元测试与负对照原样重跑（v2 已审脚本，fixture 与场景无关）；问题 2（偏航累积）不涉及（没有 `drift_yaw`），其测试照常跑但不是本实验的门。

---

## 5. 评估：留出视角、对齐、ATE/RPE、位姿导出（继承 v2 §5）
v2 §5.1–§5.5 原样：两组同一评估脚本，从 `slim.ckpt` 加载；位姿类主分数 = 对齐分数（`align_se3`，无尺度），未对齐并列；其余种类与 `fixed` 干净参照 A = I；`so3` 干净参照用对齐分数；ATE/RPE 优化前后；`collect_camera_poses` 导出 + 单位换算 + s04 冒烟上的交叉检查。代价按主机报告（只有 va）。

---

## 6. 评分（继承 v2 §6；差异只来自范围 B）
- 继承：§6.1 干净参照与 leave-one-out（每场景每组 5 个，seed 0–4，va）；§6.2 (a) 的全部公式（q、q_LOO、q_min、w、m̄、c_poor、δ_poor、poor 的三条件、非有限值规则）；§6.3 票数规则；§6.4 onset/collapse 的全部情形与措辞；§6.5 `calibration.json` 内容与锁定时点（va 的 5+5 个干净参照全部通过干净检查后、第一个扰动 run 被评分之前）；§6.6 (b)；§6.7 (c)（含覆盖率条件与 MAE-only 列）；§6.8 test 封存与开封顺序。
- 因范围 B 的不同（S02-16）：
  1. **没有加密轮**（D1）：每档 n ≤ 2，§6.3 表只用 n = 0/1/2 三行（2–0 stable、0–2 degraded、1–1 mixed；n = 1 恒为 mixed；n = 0 missing）。onset 区间的分辨率 = 粗网格比值 r（§4.2）；结果文档照写"一轮粗网格、2 次重复下"。
  2. `q_low` 来自**最终 val 运行集 = 粗网格**（每 (scene, arm, κ, 分数类型) 12 个重复）；`val_frozen.json` 没有 interaction 部分。
  3. 没有 fr1 联合与交互判定；`calibration.json` 没有跨机器部分。
  4. `stop reason`：每个 κ 写"no densify by design (D1)"，代替 v2 §7.2 的案例代码。

---

## 7. 调度（v2 §7 的子集）
- §7.1 输入哈希与去重：原样。
- §7.2 加密：**不跑**（D1）。
- §7.3 位姿优化配对：原样，范围 = 两场景 × {`pose_rot`, `pose_trans`} × 6 档 × k ∈ {0,1} = 48 个 `so3` run，复用配对 `fixed` run 的同一条件目录（同一主机 va、同一输入文件哈希，只差 arm），配对 `fixed` 成功并通过检查后才排；外加每场景 5 个 `so3` 干净参照。
- §7.4 联合：**不跑**（D1）。
- 战役（继承 v2 修订 V1 的第 4、5、6 条，删去所有 tool 相关条目）：s04 冒烟 + 计时通过后，一个连续战役：va 干净参照（每场景 5 `fixed` + 5 `so3`）→ 干净检查 → 锁 calibration → 粗网格 `fixed`（48/场景）→ 每个位姿类 `fixed` 伙伴完成即加入它的 `so3` 配对。动态拉取队列，只有 `va_gpu6`、`va_gpu7` 两个槽位；优先级：干净参照 > 粗网格 > `so3` 配对，同阶段按 run_id 字典序，槽位平局 `va_gpu6` < `va_gpu7`。停下条件同 v2 V1 第 5 条（干净检查不过、配置/seed/哈希检查失败、重试后仍失败 > 3 个、磁盘运行门、va 不可用、§10 的预算门）。

---

## 8. 主机、数据与代码的传输、磁盘、失败（S02-13）
- **只用 va GPU 6/7**（`CUDA_VISIBLE_DEVICES=6|7` 在 activate 之前，显存用 `nvidia-smi -i 6|7`）。tool 的 GPU 不可用（v2 O16，重启由用户决定）；即使 tool 恢复，本实验也不用它（单一主机类型 → 不需要跨机器检查；v2 §8.2 只是为了让 4060 Ti 的 run 能与 4090 的参照混用）。**没有跨机器检查、没有跨主机数据确定性检查**（理由：所有数据在 va 生成、所有 run 在 va 两张同型号卡上跑）。
- 数据：只在 va 上由 va 自己的下载解压并生成（§2.1）；不从 tool 推大数据（va 入站 < 0.2 MB/s，S01-2）。tool 的解压副本只用于 s01 事实和 sha256 交叉核对。**已修订（V1，§17）**：源文件改由 tool 副本解压后中转到 va，va 重新准备。
- 代码：脚本小（v2 全部脚本约 1 MB），可以经 ssh 推到 va；va 上 `wp2replica/scripts/` 是运行副本；本地镜像由 `sync_from_tool.sh` 拉回。复用的 v2 文件必须与 v2 副本**逐字节相同**（§9）；脚本用自身位置推导工作区（与 v2 相同）。
- 磁盘（继承 v2 §8.4 的 va 部分）：开跑门 = 空闲 ≥ 本次战役 run 数 × s04 实测单 run 占用 × 1.5 + 30 GB，且 ≥ 150 GB；运行门 = 空闲 < 30 GB → 当前 run 结束后停。
- 失败（继承 v2 §8.5，删去 tool 分支）：同 seed 同主机重试一次；配对成员只在 va 的 GPU 6/7 之间移动；配对成员必须重跑时两个都用同一条件目录重跑；再失败记 `failures.csv`，该重复缺失；不换 seed、不改设置；干净参照必须补齐。
- 每个 run 记录 v2 §3.6 的全部字段（含脚本 sha256、主机、物理 GPU、实测强度、各阶段耗时、峰值显存）。

---

## 9. 代码复用表（U4；S02-12）
原则：v2 已审脚本能不改就不改（sha256 必须等于 v2 va 副本 `va:~/vamr/wp2v2/scripts/`，s03 写 `logs/env/s03_reuse_sha256.json` 逐个比对）；必须改的集中在少数文件，改动只限于"场景表、路径、种类/阶段子集"；Replica 特有的逻辑放进新文件。**新写和改动的文件 = s03 Codex 审查范围**（逐文件 diff vs v2 副本）；原样复用的不再审查（U4）。**改分类的可判定规则**（*P2-1、P2-3*；re1 后改为可执行的程序）：s03 对每个"原样复用"文件按下面 4 步机械地判定，结果写进 `logs/env/s03_reuse_sha256.json`（文件、sha256、命中列表、每个命中是否执行、是否在允许表、结论）；本节表里的分类（16 原样 / 24 要改 / 4 新写，新写含 `s03_05_reuse_scan.py`；s06 的 `s06_compare_v2.py` 另计）是 s02 的**预期**，最终分类以这个 JSON 为准。
  1. **扫描**（s03 新写的 `s03_05_reuse_scan.py`，Codex 审查范围）：在 va 副本上逐行匹配（Python `re`，区分大小写，整文件含注释）`fr1|fr3|freiburg|rgbd_dataset|wp2v2|attempt1|/wp1|tool|forge|xhost|crosshost|densify|joint|interaction|runlist_s|PLANNED_STEPS|\bs0[5-9]\b|\bs10\b|640|480|5000|INTR` → 命中表（文件:行）。s02 对 v2 镜像的预跑：16 个文件共 71 个命中。
  2. **执行检查**：Python 文件在 s03 的离线测试、`campaign_sim`（模拟战役，覆盖 collect/calibrate/verify/lock/open_test/scan_sealed/report）、负对照、selftest 条件流水线和 R01–R09 运行时用 `sys.settrace` 行追踪（同一个 `s03_05_reuse_scan.py --trace` 包装），记录这 16 个文件里实际执行过的行；注释和文档字符串不产生行事件，自然不算。s04 冒烟的 CPU 步骤同样追踪一次作复核。Shell 文件：以 `#` 开头（去掉前导空格后）的命中行 = 不执行，其余命中行 = 执行。
  3. **允许表 A**（冻结；执行到也不改分类）：A1 `tum_lib.py` 第 19–42 行的模块级常数赋值（导入时执行；值是否进入 Replica 计算由下面的调用点测试判定）；A2 `s03_80_fixtures.py:80` `H, W = 480, 640`（合成夹具自带的 640×480 与 K，与场景无关，v2 已审）；A3 `run_cpu.sh:27` `miniforge3` 路径（匹配 `forge`，不是主机名）；A4 `s04_79_drained_check.sh:13` 锁文件循环（tool 的锁在 va 上不存在，下一行 `[[ -e ]] || continue` 跳过）。
  4. **结论**：没有命中，或命中都没执行，或执行到的命中都在 A 里 → **原样复用**（命中逐条列出）；有执行到且不在 A 里的命中、或调用点测试失败、或本实验的离线测试 / selftest 因该文件失败 → **移到"要改"**，进 s03 Codex 审查，PROGRESS_LOG 记文件:行与原因。s04 冒烟复核新发现的执行命中 → s05 不开始，同样移到"要改"并审查。
- **调用点测试**（P2 可选 1，采纳；*P2-3* 列出替换的符号）：s03 的离线测试加一项，在一个 Replica 夹具（小尺寸、Replica 风格内参）上跑 `v2_cond` 的 PLY 构建、d̄、blur 和 `v2_evlib` 深度指标两次：第一次不替换；第二次先**原地**把 `tum_lib.INTR`、`tum_lib.ROS_INTR` 两个 dict 的每个值改成 `float("nan")`（原地修改，所以 `intr=INTR` 这类默认参数也看到 NaN），并把 `tum_lib.SEQ`、`SEQ_SHORT`、`TGZ_URL`、`TGZ_EXPECTED_BYTES`、`FILE_FORMATS_URL`、`MAX_DT_DEPTH_S`、`MAX_DT_GT_S`、`STEP`、`SPLIT_A_MODULUS` 重新绑定为一个任何使用（取值、格式化、比较、运算、下标）都抛异常的哨兵对象；另外检查 `tum_lib` 所有函数的默认参数里没有这些被重新绑定的原对象（`inspect`，按 `is` 比较）。门：第二次不抛异常、输出与第一次逐位相同。不替换的（本实验有意继承的值）：`DEPTH_PNG_PER_METRE`、`DEPTH_UNIT_SCALE_FACTOR`、`ALPHA_MIN`、`PLY_PIXEL_STRIDE`、`PLY_VOXEL_M`、`PLY_MAX_POINTS`、`PLY_SEED`、`GL_FLIP`。

| 文件（v2 `scripts/`） | 处理 | 改什么 / 为什么 |
|---|---|---|
| `v2_pert.py`、`v2_score.py`、`v2_evlib.py`、`v2_runpy.py`、`tum_lib.py` | 原样复用 | 纯算法 / 库；深度 5000/m 由 §2.2 的重编码满足；`Trajectory` 读 TUM 格式 `groundtruth.txt`（§2.2 生成）；`v2_score.py` 里的加密/联合函数不调用（留着不改）；`tum_lib.INTR`（fr3）只在 `v2_cond.py:79` 的按场景内参包装之外不被使用（s03 复核） |
| `s04_20_collect.py`、`s04_50_calibrate.py`、`s04_62_verify.py`、`open_test.py`、`s04_80_scan_sealed.py`、`s04_11_ns_local.sh`、`s04_79_drained_check.sh`、`run_cpu.sh` | 原样复用 | s02 grep（v2 va 镜像）：没有场景名或工作区路径硬编码；`s04_50_calibrate.py` 的 `crosshost` 子命令和 `xhost` 角色、`s04_79_drained_check.sh` 里 tool 的锁文件名只是不会被触发的路径（不调用 / 文件不存在），保持不改 |
| `lock_manifest.py` | **要改（小）**（*P2-1*，s02 Codex P2 发现；原列为原样复用） | `PLANNED_STEPS = ("s06", …, "s10")` 要求 v2 的 5 个 run 列表（`lock_manifest.py:27`）；本实验只有一个战役，队列写一个 `outputs/queue/runlist_s05.json`（全部 164 个计划 run），所以改成 `PLANNED_STEPS = ("s05",)`；其余逻辑（每个计划 run 有最终 ok 尝试或 `failures.csv` 行；空列表必须带 cut 理由）不改；离线测试加"缺 `runlist_s05.json` → REFUSED"和"164 个都在 → 通过" |
| `s03_70_check_condition.py`、`s03_80_fixtures.py` | 原样复用（预期） | 条件检查；fixture 与场景无关（640×480 合成夹具）。s03 复核；有场景硬编码 → 移到"要改" |
| `v2_results.py` | **要改（小）** | `rules.json` 的常数字典（`v2_results.py:36` 写有 v2 的加密上限与 fr1 交互规则）换成本计划的常数（无加密、无交互、场景、档位来源） |
| `s03_90_negctl.py`、`tests/test_offline.py`、`tests/test_offline_b.py`、`tests/negctl_b.py`、`tests/campaign_sim.py` | **要改** | s02 grep：含 `fr1`/`fr3`（`s03_90_negctl.py:112` 的 `choices`、`:162` 的 fr1 D03 分支）；改成 Replica 场景、去掉 D03/加密/联合/tool 的用例，其余已知答案测试与负对照保留 |
| `v2_common.py` | **要改** | `SCENES` 表换成 `room0`（id 10）、`office0`（id 11）（dir、val_mod 4、test_mod 0、raw_dir → `data/<scene>/raw_tum/`、内参来源 = `split.json` 的 cam_params）；工作区名 `wp2replica`；去掉 fr1/fr3 专用路径（WP1、attempt1） |
| `v2_runs.py` | **要改** | 场景名正则、`HOSTS` 的工作区路径（只 va）、去掉联合对的分支（不允许组合条件） |
| `v2_cond.py` | **要改（小）** | 场景校验（无联合）；blur 轨迹读 `raw_dir/groundtruth.txt`（经 `v2_common` 已指向 `raw_tum/`，若这一行不用改就不改）；`sequence_metadata_sha256` 的文件名 |
| `s03_20_norm.py`、`s03_50_levels.py`、`s03_60_make_condition.py`、`s03_91_selftest_checks.py` | **要改** | 场景 `choices`；`s03_50_levels.py` 改为"复制 fr3 档位 + 只记录的探测"（§4.2、§4.4）；selftest 去掉联合部分 |
| `s04_10_run.sh`、`s04_15_jit_warm.sh`、`s04_05_guard.sh` | **要改** | 工作区路径 → 主机判断（只 va）、槽位（只 `va_gpu6/7`）、guard 扫描的场景目录 |
| `s04_30_evaluate.py` | 原样复用（预期） | 深度 / 5000 经 §2.2 满足（s02 grep：只有文档字符串提到 5000）；若有场景硬编码 → 要改 |
| `v2_queue.py`、`v2_campaign.py`、`s04_71_campaign.py`、`s04_70_queue.py` | **要改** | 阶段子集（干净 → 粗网格 → so3；无加密、无联合、无 tool、无跨机器）；s04 冒烟/计时 run 列表换成 `room0`；预算门（§10） |
| `s04_60_report.py` | **要改（小）** | 交互表分支（fr1）去掉或保持不触发；加 §12 的并列表由新脚本做 |
| `s04_76_timing.py` | **要改** | 计时 run 名单（`room0`）、只 va 两槽位的投影 |
| `s03_95_final_pipeline.sh` | **要改** | 场景与步骤列表 |
| — | **新写** `s03_10_prepare_replica.py` | §2.2–§2.3、§2.7：选帧、JPEG→PNG、深度重编码、`raw_tum/`、`split.json`、`views.json`、锁 |
| — | **新写** `s03_05_reuse_scan.py` | 本节的扫描 + 行追踪 + 允许表 + 结论（`logs/env/s03_reuse_sha256.json`） |
| — | **新写** `s03_30_check_replica.py` | §2.8 R01–R09（含重跑 `s01_data_facts.py` 的位姿约定复核） |
| — | **新写** `s06_compare_v2.py`（s06） | §12 的并列表（读 Replica 结果与 v2 结果文件，只描述） |
| `s03_01_tum_calib.py`、`s03_02_fr1_archive.py`、`s03_10_prepare_scene.py`、`s03_30_check_data.py`、`plan_densify.py`、`plan_joint.py`、`s04_72_push_results.sh`、`s04_74_determinism.py`、`s04_78_copy_code_to_va.sh`、`s00_*.sh` | 不用 | TUM 专用 / 加密 / 联合 / tool / 跨主机；不复制 |
| s01 的 `s01_extract.sh`、`s01_data_facts.py`、`s00_download_replica*.sh` | 已有 | s01 已写；s03 原样用于 va 的解压与复核 |

---

## 10. run 列表与预算（OI7；S02-7）

| 部分 | 公式 | room0 | office0 |
|---|---|---|---|
| 干净参照 `fixed`（va，校准） | 5 | 5 | 5 |
| 干净参照 `so3`（va，校准） | 5 | 5 | 5 |
| 粗网格 `fixed` | 4 κ × 6 档 × 2 k | 48 | 48 |
| 位姿优化配对 `so3` | 2 κ × 6 档 × 2 k | 24 | 24 |
| **小计** | 5 + 5 + 48 + 24 | **82** | **82** |

- 总计 **164** 个 30k 步 run（`fixed` 106、`so3` 58）。s04 另有冒烟 2 个短 run（`room0` 干净 seed 0，`fixed`、`so3` 各一，2000 步）和计时 2 个完整 run（`room0` 干净 seed 0，`fixed`、`so3`，标 `timing`，不进结果）。
- 时间（**假设**，s04 实测后更新 `EXPERIMENT_TRACKER.md` 和本节）：v2 在 va 640×480 上的实测——s05 计时 `fixed` 512.0 s、`so3` 621.4 s（v2 `EXPERIMENT_TRACKER.md` G00-timing），战役平均 `fixed` 625.9 s、`so3` 587.7 s（v2 `docs/results.md` §8，受 va 负载影响，v2 O14）。像素比 1200×680 / 640×480 = 2.656；每 run 时间按因子 f ∈ [1, 2.66] 放大（f = 1：每步的 CPU/Python 开销主导；f = 2.66：光栅化按像素线性）。两槽位始终满载的理想化墙钟：用 s05 计时值 106×512.0 + 58×621.4 = 90,313 s ≈ 25.1 GPU·h → **12.5 h（f = 1）– 33.3 h（f = 2.66）**；用战役平均值 100,432 s ≈ 27.9 GPU·h → 14.0–37.0 h。评估时间（随像素增加）和 CPU 条件生成另计（s04 实测）。显存：v2 峰值均值约 1.8–1.9 GiB，×2.66 仍远低于 24 GB。
- **预算门（阈值 50 h，O6；*P2-2*）**：投影（冻结）：P = (106 × t_fixed + 58 × t_so3) / 2 / 3600 h，t_fixed、t_so3 = s04 两个计时 run（`room0` 干净 seed 0，30k 步）各自从开始训练到评估记录写完的墙钟秒数（`docs/timing.json`，含评估，不含排队）；两槽位、理想化满载。s04 结束时编排者算 P 并记录：**P ≤ 50 h → 照计划全跑**；**P > 50 h → 用户闸门 3（条件闸门，在 s04 之后、s05 之前）**：编排者停下，把 P 和实测值交给用户。本计划不提供任何削减：D1–D5（场景、4 种 κ、6 档、k ∈ {0, 1}、`so3` 配对、5 个干净参照）都不在可砍之列；用户可选 (i) 接受更长时间照计划全跑，(ii) 只改执行顺序（run 集合不变），唯一的顺序是：先跑两个场景的全部 20 个干净参照 → 干净检查 → 锁 calibration（与 §6、§7 相同）；之后在扰动阶段（粗网格 `fixed` 和 `so3` 配对）的 §7 优先级最前面加一个键"场景（`room0` < `office0`）"，即 `room0` 的全部扰动 run 先于 `office0` 的任何扰动 run，同一场景内仍按 §7（粗网格 > `so3` 配对，run_id 字典序，槽位平局 `va_gpu6` < `va_gpu7`）。这是本计划预先写定的条件分支（§17：按条件分支执行不是修订），由用户在闸门里选择。任何偏离 D1–D5 的做法是用户对 REQUIREMENTS 的新决定，走 §17 修订，不是本门的选项。

---

## 11. 里程碑 = 编排步骤（每步有可判定的通过条件和产出）

| 步骤 | 内容 | 产出（va `wp2replica/`，镜像到本地） | 通过条件（全部满足） |
|---|---|---|---|
| **s03 代码 + 数据**（CPU，不上 GPU） | **第一项（O4）**：va 自己的下载完成、sha256 = `dc18265e…a548`（`logs/data/s03_sha256_crosscheck.json`）；`s01_extract.sh` 在 va 解压；va 清单 = tool 清单（C 排序逐行）；然后：复制 v2 脚本（§9）+ 改动 + 新写；`s03_10_prepare_replica.py`（§2.2–§2.3、§2.7）、`s03_30_check_replica.py`（§2.8）、norm（§2.5）、干净 PLY（§2.6）、`levels.json` + 锁（§4.2、§4.4）、selftest 条件（每种 κ 每档 k = 0）+ 条件检查、离线测试、负对照 | `scripts/`、`data/<scene>/{frames/,raw_tum/,split.json,SPLIT_v2.txt,views.json,split.lock.json,prepare.json,norm.json,levels.json,levels.lock.json,check_data.json}`、`logs/data/`、`logs/env/s03_reuse_sha256.json` | R01–R09 全过；复用文件 sha256 = v2 副本（逐个），`s03_reuse_sha256.json` 按 §9 规则给出每个文件的结论；离线测试全过（含 §9 的调用点测试和 `lock_manifest` 测试）、§4.5 的负对照全部检出；selftest 条件检查全过（P01 留出帧不变、P02 只有声明的量变、P03 由 seed 重算 = 文件、P05 实测 = 定义、N1、PLY 两次相同）；`levels.json` 6 档与 fr3 来源逐元素相等、门（§4.2）满足；selftest blur 条件 `n_time_clamped` = 0（§4.3）；Codex 审查（新写 + 改动文件，逐文件分块）无未解决 MAJOR；GPU 上没有本实验进程 |
| **s04 冒烟 + 计时** | va 两槽位冷编译 JIT；2 个冒烟（2000 步）+ 2 个计时（30k）；单 run 磁盘占用；LPIPS 权重 sha256；预算更新与预算门（§10） | `logs/train/smoke_*`、`logs/env/`、`docs/timing.json`（t_fixed、t_so3、P） | 冒烟检查全过（LPIPS、深度指标、初始化核对、渲染、封存 test 存在且未读、slim ckpt 可加载、`so3` 导出交叉检查 v2 §5.4）；缓存命中；P 按 §10 公式算出并记录。**条件用户闸门**（*P2-2*）：P > 50 h → s05 不开始，等用户闸门 3；P ≤ 50 h → 无闸门（`ORCHESTRATION.md` 的 s04 行由编排者在签字时同步这个条件闸门；本步不改编排者的文件）；§9 的追踪复核没有新的执行命中 |
| **s05 战役** | 干净参照（20）→ 干净检查（v2 §8.3）→ calibration 锁 → 粗网格（96）+ `so3` 配对（48） | run 目录、`check_clean/`、`calibration.json` + lock、`decisions.jsonl`、`refine-logs/orchestration/s05_campaign_progress.md` | `outputs/queue/runlist_s05.json` 恰好列出 164 个计划 run（X23）；164 个 run 全部完成或按 §8 记失败；每个 blur 条件 `n_time_clamped` = 0；每个成功 run 的 post 检查全部 true（失败 run 按 §8 记 `failures.csv`）；干净检查 20/20；calibration 在第一个扰动 run 被评分之前锁定；每个 `so3` 与 `fixed` 伙伴输入哈希相同；同步完成；test 未开封（扫描 0） |
| **s06 锁定 + 开 test + 结果** | `val_frozen.json` → `manifest.lock.json` → `test_opened.json` → test 评分；`/analyze-results`；结果 EN `docs/results.md` + ZH；§12 的并列表（读 v2 当时的结果文件，v2 s13 审计可能已改数字） | §13 的交付文件、`RESULTS_CHECK.json` | 时间戳：manifest.lock < test_opened < 任何 test 结果；test 阈值 sha256 = calibration.lock；数字检查脚本全过、负对照全部检出；§1 的"不做的推断"和 §12 的措辞边界全部遵守 |
| **s07 图** | `/paper-figure`（png）：曲线（主轴 ℓ̂、辅助轴 d̄/模糊位移）、判定图、`so3` 轨迹、代表视角渲染、与 fr3 的并列曲线 | `figures/`、`figure_numbers.json` | 断言脚本：每个点 = run 文件的值；每个 (scene, arm, κ, ℓ) 出现且 n 正确；图注数字由检查脚本核对；目视清单（*P2-3*，每图逐项是/否，写 `figures/visual_check.json`，全部"是"才通过）：(1) 每个坐标轴有量和单位；(2) 图例覆盖每个系列且名称与 run_id 的 scene/arm/κ 一致；(3) 辅助轴（d̄、模糊位移）标"派生量"；(4) blur 图注写"名义 30 Hz 时间基准（假设）"；(5) 没有文字或数据点被裁掉或互相遮挡；(6) 代表视角渲染标视角名（V-near/mid/far）、κ、档位、k；(7) 与 fr3 的并列图注明 v2 文件 sha256 |

之后 s08 审计、s09 交付文档、s10 site、s11 收尾按 `ORCHESTRATION.md`。

---

## 12. 与 v2 的对照方式（OI6；S02-6）
- **只并列描述，不做统计检验**；v2 数字在 s06 当时从 v2 结果文件读取（`wp2-v2-degradations/remote-mirror/va/docs/results.md` 的表与其源 JSON；v2 s13 审计可能修改），表里注明 v2 文件 sha256。本计划不固化任何 v2 结果数字。
- 并列表（结果文档 §"Replica vs TUM"，`s06_compare_v2.py` 生成，数字检查脚本覆盖）：
  - **T1 干净基线**（Q4）：每 (scene, arm) 的 5 个干净参照 val 平均 PSNR/SSIM/LPIPS（均值、范围）、q_min、w、c_poor：room0、office0、fr3、fr1。
  - **T2 同档位**（Q1、Q2、Q4）：**只用 `fixed` 组**（*P2-4*；`so3` 的对应行在 T5）：4 种 κ × fr3 的 6 个档位：每档 ΔPSNR、平均 ΔSSIM、(a) 判定（对齐/主分数）、(c) 判定，room0、office0、fr3 三列；fr1 用它自己的档位另列（档位不同，不插值）。
  - **T3 (b)**：每 (scene, κ, arm) 的 ℓ_tol 和 1 dB 交点（插值标注）+ 交点处的 d̄ / 模糊位移（辅助轴）。
  - **T4 (a) onset / collapse**：每 (scene, κ, arm) 的 onset 区间、collapse、每档 nS/nD/nP。
  - **T5 位姿优化**（Q1）：`so3` 干净参照的 ATE after（cm、°）、`so3` − `fixed` 干净 val PSNR/SSIM 差；位姿类每档 `so3` − `fixed` 的 ΔPSNR 与 ATE before/after。
  - **T6 深度**（Q3）：每 (scene, arm, κ) 一行（*P2-4*）：`fixed` 4 种 κ；`so3` 只有 `pose_rot`、`pose_trans`（行标 arm）；(c) onset 相对同一 arm 的 (a)(b) 的位置（低于 / 同档 / 高于 / 未观察到）、覆盖率；fr3/fr1 的对应行同样按 arm 分开。
- 措辞边界（REQUIREMENTS §2）：只写"在 Replica 上 X 仍然出现 / 没有出现"；不写"因为 TUM 的 Y"；每张表下列出 Replica 与 TUM 同时不同的方面（§1 第 1 条）。

---

## 13. 交付物与检查脚本（继承 v2 §11，删去联合/交互/跨机器）
`summary.md`、`onset_collapse.{md,csv}`、`levels.csv`、`per_view.csv`、`trajectory.csv`、`fig_*`、`manifest/runs.{csv,json}`、`failures.csv`、`env.json`、`rules.json`、冻结文件（`split.json`、`views.json`、`split.lock.json`、`prepare.json`、`levels.json`、`levels.lock.json`、`norm.json`、`calibration.json`、`calibration.lock.json`、`val_frozen.json`、`manifest.lock.json`、`test_opened.json`、`decisions.jsonl`），加 §12 的并列表。检查脚本：结果文档每个数字 → JSON → run 文件；run 完整性（164 个都在、没有多余）；负对照（改一个数、删一个 run、改 calibration 一位 → 检出）；图断言。onset/collapse 由两条独立实现计算并要求一致（v2 §11）。
- 许可（OI8；S02-8）：Replica 数据集只许非商业研究使用；交付文档写明来源与引用（Straub et al. 2019, *The Replica Dataset*；NICE-SLAM（Zhu et al. 2022）的渲染序列，基于 iMAP（Sucar et al. 2021）的渲染设置）；数据不进 git、不同步到本地（同步排除 `data/raw/`、`frames/`）；结果图中的渲染只用于本课程报告。

---

## 14. 与 v2 冻结计划的差异表（完整；每项都有理由）

| # | 项目 | v2 计划 | 本计划 | 理由 / 决定 |
|---|---|---|---|---|
| X1 | 场景 | fr1/desk、fr3（§2.1–2.2） | Replica `room0`、`office0`（§2.1） | D2 |
| X2 | 分辨率 / 内参 | 640×480，fr3 WP1 内参、fr1 去畸变 | 1200×680，fx = fy = 600、cx 599.5、cy 339.5，无畸变（§2.2） | D3；facts `cam_params` |
| X3 | 数据来源与核对 | TUM 包，D01–D08 | NICE-SLAM zip（两份独立下载 sha256 相等）、R01–R08（§2.1、§2.8） | O4；S02-12 |
| X4 | 帧格式 | TUM PNG、深度 5000/m | JPEG → 无损 PNG（像素相同）、深度 6553.5/m → 重编码 5000/m（≤ 0.1 mm）（§2.2） | S02-10、S02-12（复用 v2 代码，U4） |
| X5 | 取帧 / 划分 | fr3 WP1 249 帧（test 0/val 4）；fr1 每 2 帧（val 0/test 4） | 每 10 帧 → 200 帧，test 0/val 4，150/25/25（§2.3） | F3 |
| X6 | 位姿 | TUM 动捕关联行，OpenCV c2w | `traj.txt` 行 = 帧号，OpenCV c2w（重投影判定）（§2.4） | S02-2；facts |
| X7 | 时间戳 / blur 轨迹 | 真实 RGB 时间戳、100 Hz 动捕 | 名义 30 Hz，`traj.txt` 2000 位姿作轨迹（§4.3） | S02-1 |
| X8 | 档位 | 每场景探测 + 上限 + 等比 6 档（§4.4–4.6，O1） | fr3 的绝对档位逐字复制；探测只记录（§4.2、§4.4） | F4；S02-14 |
| X9 | 种类 | 8 种 | 4 种（`pose_rot`、`pose_trans`、`blur`、`exposure`） | D1 |
| X10 | 加密 | 一轮（§7.2），≤ 4 次重复 | 不做；每档 2 次重复，票数表只用 n ≤ 2 | D1；S02-16 |
| X11 | 联合 / 交互 | fr1 三对（§7.4） | 不做 | D1 |
| X12 | `so3` 配对 | 4 种位姿/漂移类，两场景 | 2 种位姿类，两场景（§7） | D1 |
| X13 | 主机 | tool + va 三槽位、跨机器检查、跨主机确定性、动态队列含 tool 规则（§8、V1） | 只 va GPU 6/7；无跨机器、无跨主机确定性；数据只在 va 生成（§8） | tool GPU 不可用（v2 O16）、va 入站限速（S01-2）；S02-13 |
| X14 | 随机流 scene_id | fr1 1、fr3 3 | room0 10、office0 11（§4.1） | S02-15 |
| X15 | 深度有效范围 | 0.1–5.0 m（PLY、blur 源深度、d̄、视角），(c) 无量程 | 同（F6）；room0 2.80 % 像素 > 5 m 被这些步骤排除并记录；(c) 无量程，照样参与 | S02-9 |
| X16 | run 数 / 预算 | ≤ 438，≈ 16.8 h（理想化），砍法门 34 h（编排者） | 164，≈ 12.5–37 h（假设），预算门 50 h（冻结的投影公式）→ s04 后的条件用户闸门 3，不砍任何 D1–D5 内容（§10、§11） | D1；S02-7；O6 |
| X17 | 冒烟 / 计时 | 4 + 3（fr1，两主机） | 2 + 2（room0，va） | 单主机 |
| X18 | 结果对照 | — | §12 并列表 T1–T6，只描述 | S02-6 |
| X19 | 不做的推断 | §1（Kinect 深度、fr1 原图模糊等） | §1 改写（合成、JPEG、名义帧率、渲染深度） | REQUIREMENTS §2 |
| X20 | office0 快速旋转 | — | 不改规则；blur 记录越界与覆盖率，d̄ 记录（§4.3、§4.4） | S02-11 |
| X21 | 许可 | — | 交付文档注明（§13） | S02-8 |
| X22 | 代码 | 试点流程扩展、全部审查 | v2 已审脚本原样复用（sha256 相等，不再审）+ 少数改动 + 新写（§9）；改分类按 §9 的 grep + 调用检查规则 | U4；S02-12 |
| X23 | 步骤 / run 列表约定（*P2-4*） | s05 计时（两主机）；战役 s06–s10 各写一个 `runlist_s06…s10.json`（干净、粗网格、加密、联合、`so3`），`lock_manifest.py` 要求 5 个都在 | s04 冒烟 + 计时（va）；s05 一个战役，只写 `outputs/queue/runlist_s05.json`（164 个计划 run）；`lock_manifest.PLANNED_STEPS = ("s05",)`；锁定和开封在 s06（§9、§11） | D1（无加密、无联合）、单主机；S02-17 |

继承不变（逐节）：v2 §2.3（锁的机制）、§2.4、§2.5（参数）、§2.6、§2.7、§3 全部、§4.1（除 scene_id）、§4.2 四个种类的定义行、§4.3（除时间基准）、§4.7 的问题 1/3/4/5、§5 全部、§6 全部（除 §6 列出的范围 B 差异）、§7.1、§7.3、§8.3、§8.4（va 部分）、§8.5（除 tool）、§11（除联合/跨机器）、§15 修订规则、v2 O15 的 (a) 解读。

---

## 15. 记录了但先不跑
- v2 的其余 4 种扰动（`drift_scale`、`drift_yaw`、`noise`、`stride`）、加密轮、联合（D1，范围 B）。
- Replica 其余 6 个场景；原始 2000 帧全用；按 Replica 自己的探测起点生成档位（只记录 ℓ0，§4.4）。
- v2 §13 的全部条目。
要做须走计划修订（§17）。已做的修订见 §17 修订记录（V1：数据路线，O8/O9/O13）。

## 16. 风险与对策
- **va 下载未完成或 sha256 不等** → s03 BLOCKED；不从 tool 推（S01-2）；编排者决定。（实际发生：见 §17 修订 V1。）
- **单 run 时间远超假设**（像素 2.66 倍）→ §10 预算门（> 50 h 问用户）。
- **blur 名义帧率假设**（无时间戳）→ 结果写明；辅助轴给像素量。
- **room0 > 5 m 深度**（2.80 %）→ PLY/视角/d̄ 排除、blur 用中位深度代替并计数；(c) 不受量程影响。
- **office0 快速旋转**（单帧最大 3.79°）→ blur 的覆盖率和越界次数照记；某帧没有有效深度 → v2 规则报错停下。
- **(a) 对位姿类过敏**（v2 O15）→ 并列 (a)(b)(c)，(a) 写"可检测变化"。
- **v2 结果被 s13 审计修改** → s06 读当时的 v2 文件并记 sha256。
- **va 主机负载 / 网络** → 时间只按主机报告；代码小文件推送可行；同步只拉小文件。

## 17. 计划修订规则（继承 v2 §15）
任何冻结值的改动写成修订 V1、V2…（原值、新值、理由、在看到哪些 Replica 数据之前/之后），记 DECISIONS 和 PROGRESS_LOG；看到数据后改冻结内容 = 用户闸门 3；审计 FAIL 改数字/协议 = 用户闸门 4；放宽检查门 = 修订。按本计划条件分支执行（失败重试、预算门的记录）不是修订，但要记录。

### 修订记录
- **V1（数据路线；冻结之后、任何训练之前；追记于 s08，O13）**。
  - 时间：O7 签字（2026-12-05，s02 结束，早于 s03 开始 05:11 CET）之后；决定 O8 2026-12-05 05:29 CET、O9 06:06 CET（中转开始
    05:47、06:12 CET；`orchestration/s03_progress.md`）；早于 s03 的条件生成
    （va 流水线 14:59–17:56 CET）和第一个训练 run（s04 冒烟 a2，19:21 CET）。
  - 原门（§2.1、§2.8 R01、§8、§11 s03 行、§16）：va 自己下载压缩包，sha256 = `dc18265e…`；va 用同一脚本解压，清单与 tool 清单
    （C 排序）逐行相同；数据只在 va 由 va 的下载生成；不从 tool 推数据；不满足 → BLOCKED。
  - 新门（O8 检查 1–3 + O9）：tool 副本 sha256 = `dc18265e…` 且整个压缩包 `unzip -t` 无错误（32,035 项）；s01 提取清单
    （C 排序 sha256 `2e72325d…`）为原始输入参照；tool 上 prepare 两次输出相同；只把选中的 803 个源文件中转到 va，va 上与 s01
    清单逐个 sha256 + 大小相等（`s03_sources_verify.json`）；中转包两端 IDENTICAL；va 用逐字节相同的脚本重新 prepare，输出
    （frames/、raw_tum/、JSON）与 tool 的相等（`s03_prepared_compare.json`）。证据索引：`refine-logs/audit/s08_A2_provenance_index.json`。
  - 理由：va 的下载丢失 6.1 GB 后只剩 20–50 kB/s，va 入站被限速（S01-2、S03-1），独立下载需要数天。
  - 影响：不改变任何档位、run 列表、阈值、判据或分数；所用数据与压缩包内容逐字节对应（经上述哈希链）。当时编排者把 O8/O9 归为
    "基础设施路线"，审计 A8 判定为对冻结来源门的修订（O13 接受）；它在用户不在时做出，**事后的用户确认待定（O13）**。
- **V2（小扰动区间加密；看过粗网格全部 val 和 test 结果之后，2026-12-07；用户 O16）**：全文见
  [EXPERIMENT_PLAN_V2.md](EXPERIMENT_PLAN_V2.md)。只 `fixed` 组、4 种 κ、两场景同一套档位；机械规则（最小粗档以下 2 个半步 +
  到较大 val (b) 交点所在粗区间上端为止的几何中点，round3）→ 15 个新档位 × k 0/1 × 2 场景 = 60 run + 2 个干净对照 = 62 run，
  理想化 6.70 h；calibration 与 q_low 原样；合并网格另出新表，粗网格的全部数字、判定、表不变；新 run 的 test 为次要（test 在
  档位选定前已开）。审查：fresh-context Claude 子 agent（`plan_review_V2_claude.md`），Codex 在 s15 复审（O14、O16）。
- 下面的审查修改发生在签字之前、没有任何 Replica 训练 run 之前，不是修订。

### 审查修改（s02，2026-12-05，签字前；S02-17）
- *P1-1* §2.8 新增 R09（经继承读取代码检查的适配不变量）。*P1-2* §2.2 时间戳唯一写法 τ_n、中位数 0.033333 s；§4.3 上限值、"最多 3 个原始位姿"、越界门 = 0。*P1-3* §4.2 档位逐元素相等门。
- re1（*P2* 复审）：§9 改分类规则改成可执行程序（扫描 + 行追踪 + 允许表 A1–A4 + 结论；新写 `s03_05_reuse_scan.py`）、调用点测试列出替换的符号、分类数标"预期"；§10 选项 (ii) 写明对 §7 优先级的覆盖（re2：改成唯一的顺序：干净参照 + 锁 calibration 在前，然后扰动 run 按场景先后）；§11 s04 行注明 `ORCHESTRATION.md` 由编排者同步；s05 行 post 检查只针对成功 run。
- *P2-1* §9 `lock_manifest.py` 移到"要改"（`PLANNED_STEPS = ("s05",)`）。*P2-2* §10 投影公式冻结、去掉削减选项（D1–D5 不可砍）、§11 s04 条件用户闸门。*P2-3* §9 可判定的改分类规则 + 调用点测试；§11 s07 目视清单 7 项。*P2-4* §12 T2 只用 `fixed`、T6 按 arm 分行；§14 X23。

---

## 18. Open items 与 s01 新发现 → 本计划 → DECISIONS

| 来源 | 项 | 本计划 | DECISIONS |
|---|---|---|---|
| REQUIREMENTS §5-1 | blur 时间基准 | §4.3 | S02-1 |
| §5-2 | 位姿约定 | §2.4 | S02-2 |
| §5-3 | 归一化 / 尺度 | §2.5 | S02-3 |
| §5-4 | 相同绝对档位的可比性（d_px） | §4.4 | S02-4 |
| §5-5 | 代表视角 | §2.7 | S02-5 |
| §5-6 | 对照方式 | §12 | S02-6 |
| §5-7 | 预算 | §10 | S02-7 |
| §5-8 | 许可 | §13 | S02-8 |
| s01 新发现 1 | room0 深度 > 5 m | §2.6、§2.7、§3、§4.3、X15 | S02-9 |
| s01 新发现 2 | JPEG | §2.2、§1 | S02-10 |
| s01 新发现 3 | blur 时间基准 | §4.3 | S02-1 |
| s01 新发现 4 | office0 快速旋转 | §4.3、§4.4、§16 | S02-11 |

另：S02-12 TUM 格式适配与代码复用表（§2.2、§9）、S02-13 主机 / 数据生成位置 / 无跨机器（§8）、S02-14 档位复制与只记录的探测（§4.2、§4.4）、S02-15 scene_id（§4.1）、S02-16 范围 B 对评分的影响（§6、§7）。REQUIREMENTS §4 的 F1–F7 全部按默认值采用，没有改动。

## 19. 检查清单
- [x] open items 1–8 和 s01 新发现 1–4 都有冻结值（§18）
- [x] 数据准备：取帧、划分、位姿约定、深度单位、归一化、PLY、视角、锁（§2）
- [x] 4 种扰动：定义继承、档位 = fr3 绝对档位、blur 时间基准、上限、记录量与辅助轴（§4）
- [x] 判据、calibration、onset/collapse、test 封存：继承与差异（§6）
- [x] `so3`：继承 v2 §5（§5、§7）
- [x] 主机、传输、磁盘、失败、记录（§3、§8）
- [x] 代码复用表（§9）
- [x] 里程碑 s03–s07 有通过条件与产出（§11）
- [x] run 列表 164 + 预算 + 预算门（§10）
- [x] 对照方式与措辞边界（§12）
- [x] 差异表完整（§14）；没有改 REQUIREMENTS §3；没有发明 claim、调参、消融
