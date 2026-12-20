# 数据：TUM RGB-D 序列、转换、划分和初始点云

WP1 在什么数据上训练和评测，数据怎么获得、怎么转换，以及哪些文件 WP2–WP4 必须原样复用。评测见 [evaluation.md](evaluation.md)。除了以 `/` 开头的路径，路径都相对于 `/home/ryan/ws/vamr/wp1`。计划：`EXPERIMENT_PLAN.md`（本地 `wp1-tum-baseline/refine-logs/`）；这里引用的常量是计划 §3 在 2026-11-24 冻结的值，实现在 `scripts/tum_lib.py` 里。

## 1. 序列和下载

| | |
|---|---|
| 序列 | `rgbd_dataset_freiburg3_long_office_household`（TUM RGB-D，Freiburg 3） |
| 传感器 | Asus Xtion（官网序列描述）；RGB 和深度都是 640×480、30 Hz，动作捕捉真值 100 Hz |
| 来源 | `https://cvg.cit.tum.de/rgbd/dataset/freiburg3/rgbd_dataset_freiburg3_long_office_household.tgz`（HTTP 302 跳转到 `webshare.cvg.cit.tum.de`） |
| 压缩包 | 1,483,556,251 字节（= HEAD 请求的 `Content-Length`），sha256 `c7cd8e1afb87c80e5744a356214819b110fa09b4744fa4ba0cc2382f9ba59e9c`，2026-11-24 下载 |
| 解压后 | `data/tum/rgbd_dataset_freiburg3_long_office_household/`：5098 个文件，2585 张 RGB PNG，2509 张深度 PNG，8710 条真值位姿 |
| 时长 | RGB 87.140 s，深度 87.140 s，真值 87.089 s（官网：87.09 s） |

官网**没有发布校验和**，所以这里所有的 sha256 都是首次下载时的指纹，不是对照来源的校验。`scripts/05_get_tum.sh` 负责下载（可断点续传），把大小与冻结值比对，运行 `gzip -t` 和 `tar -tzf`（每个成员都必须位于序列目录下，不能有 `..`），解压到一个新的空目录，然后调用 `scripts/05_data_manifest.py` 写出 `data/tum/DATA_MANIFEST.json`：

- 每个文件的 sha256，以及一个**整树 digest** `bd0f1de4b9a4ec00a71959bd84a69fc6faa382decef6bba3464f41c45a49a1b8`
  （对排序后的 `relpath\0file_sha256\n` 各行求 sha256；与 truck 的 manifest 算法相同）；
- 压缩包的大小和 sha256、各数据流的条数和时间范围、URL 和日期；
- 内参来源：URL `https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats`，以及下载时从该页面摘出的原文句子（"Freiburg 3 RGB" 一行
  `535.4 | 539.2 | 320.1 | 247.6 | 0 | 0 | 0 | 0 | 0`，"both the color and IR images of the Freiburg 3 sequences have already been undistorted"，"a pixel value of 5000 in the depth image corresponds to a distance of 1 meter"，以及深度已重投影到彩色相机、像素 1:1 对应的说明）。

之后原始数据树和压缩包设为只读（`chmod -R a-w`），manifest 设为 mode 444。每个 run 在前后都重新计算整树 digest（运行检查 C04），每次 M-data 检查也会重新计算（D01）。原始数据树里不得有符号链接。

## 2. 格式和内参

- RGB：8-bit PNG，三通道。深度：16-bit PNG，**5000 = 1 m**，0 = 无测量值，已配准到彩色相机（深度图的像素 (u, v) 对应 RGB 图的像素 (u, v)）。
- 真值：`timestamp tx ty tz qx qy qz qw`，即彩色相机光心在动作捕捉世界坐标系下的位姿，也就是 camera-to-world，相机坐标轴为 OpenCV 约定（x 向右、y 向下、z 向前）。
- 内参（冻结）：**fx 535.4、fy 539.2、cx 320.1、cy 247.6，640×480，无畸变**，即官网给出的 fr3 标定值。页面上还给了一组"ROS 默认"参数（525、525、319.5、239.5）；没有使用（深度已配准到彩色图，所以彩色内参同时用于反投影深度），只在 D04 里作为记录用的敏感性数字出现（§8）。
- **像素中心约定（已知，未修正）。** TUM 的标定遵循 OpenCV（像素中心在整数坐标上）；nerfstudio 和 COLMAP 把像素中心放在 +0.5 处。`cx`/`cy` 原样写入冻结值，所以等效主点偏了 0.5 px（约 0.05°，在 2 m 处约 2 mm）。我们自己的反投影（D04、初始点云）用的是 OpenCV 约定。

## 3. 时间戳关联

`scripts/10_tum_to_ns.py` 按 TUM 工具 `associate.py` 的规则关联各数据流（offset 0）：取所有 |Δt| < 0.02 s 的配对，按 |Δt| 排序（相等时序号小的优先），一对一选取。先关联 RGB ↔ 深度，再把有深度的 RGB 帧 ↔ 真值。位姿取最近的真值样本，不做插值。

| | |
|---|---|
| 关联后的帧数 N | 2486（2585 个 RGB 帧的 96.2 %；门槛 2000 ≤ N ≤ 3009） |
| 丢弃 | 97 个 RGB 帧没有深度，2 个没有真值 |
| \|Δt\| RGB ↔ 深度（全部关联帧） | 中位数 0.03 ms，最大 8.2 ms，没有超过 10 ms 的 |
| \|Δt\| RGB ↔ 真值（全部关联帧） | 中位数 2.8 ms，最大 9.1 ms，没有超过 10 ms 的 |
| 真值速度（整条数据流） | 平移中位数 0.26 m/s，p95 0.41 m/s，最大 2.52 m/s；旋转中位数 0.27 rad/s，最大 2.77 rad/s |
| 位姿时间误差上界 | 最大 \|Δt\| × 最大速度 = 2.3 cm、0.025 rad（这是宽松的上界：最大速度只是一个短暂峰值） |

D02 从原始文本文件独立重做一遍关联，要求选出的（RGB、深度、真值）时间戳三元组、各项计数以及 `transforms.json` 里的路径与转换结果完全相同。

## 4. 降采样和划分

- **降采样**：从第 0 帧开始，每 10 个关联帧取 1 个（30 Hz → 约 3 Hz）：**249 帧**（门槛：200–300）。
- **划分 A**（目前唯一用到的划分）：选出帧的序号 *i*（从 0 开始）满足 `i % 8 == 0` 的为测试帧，其余为训练帧：**217 train / 32 test**。`val_filenames` = `test_filenames`（不做模型选择；只是 nerfstudio 需要三个名单齐全）。
- **划分文件**：`outputs/SPLIT_fr3_long_office_household_A.txt`（mode 444，sha256
  `8355617a52b41f31b956ef0bc0784e02541cc74117fbcd70cdcf703d97ae8d1d`）。`#` 开头的头部各行给出序列、步长、Δt 上限、规则和计数；然后每帧一行，按时间排序：`split<TAB>rgb_timestamp<TAB>file_path`，
  例如 `test	1341847980.786856	rgb/1341847980.786856.png`。
- nerfstudio 从 `transforms.json` 的三个名单读取划分（`nerfstudio_dataparser.py:194-203`），所以它的默认 `eval_mode="fraction"` 从不被使用。nerfstudio 按文件路径给帧排序；时间戳位宽固定，所以路径顺序 = 时间顺序（D06 检查）。每个 run 都把 nerfstudio 实际使用的 train 和 test 名单与划分文件逐个、按顺序比对（C03）。
- **划分 B**（已定义，未生成）：连续块 `[round(0.45·249), round(0.55·249))`，即选出帧的序号 112–136 作为测试帧，并用它自己的训练帧单独生成点云（`scripts/10_tum_to_ns.py --split B` 会另外写出 `transforms_B.json`、`init_points_B.ply` 和 `SPLIT_..._B.txt`）。A 和 B 的结果会分开报告。

## 5. 位姿和 nerfstudio 数据集

- 转换：`c2w_gl = c2w_cv @ diag(1, -1, -1, 1)`（OpenCV → nerfstudio/OpenGL 相机坐标轴，世界坐标系不变），按行优先写成 `transform_matrix`。
- 派生数据集 `data/tum_ns/fr3_long_office_household_s10/`（目录和文件都只读）：两个符号链接 `rgb → data/tum/<sequence>/rgb` 和 `depth → data/tum/<sequence>/depth`（绝对路径目标），以及 `transforms.json`：顶层 `camera_model: PINHOLE`、`fl_x fl_y cx cy w h`（§2）、没有畸变键、`ply_file_path: init_points_A.ply`、三个划分名单；每帧 `file_path`（`rgb/<ts>.png`）、`depth_file_path`（**关联到的**深度帧，`depth/<ts>.png`）和 `transform_matrix`。
- 每条训练命令都用这组 dataparser 参数
  `nerfstudio-data --data data/tum_ns/fr3_long_office_household_s10 --depth-unit-scale-factor 0.0002 --downscale-factor 1`
  （`scripts/20_run_ns.sh`，与 `collect_run.DP_ARGS` 相同；有离线测试比对两者）。nerfstudio 的默认深度单位是 1e-3（毫米，`nerfstudio_dataparser.py:74`），会让 TUM 深度大 5 倍；`2e-4` = 1/5000。
- `orientation_method=up`、`center_method=poses`、`auto_scale_poses=True` 保持默认。由此得到从 TUM 世界坐标（米）到 nerfstudio 场景坐标的映射为 `scene = scale · (T · world)`，划分 A 的取值如下（`outputs/<run>/<method>/run/dataparser_transforms.json`（M0、B0、B0b 的 `<method>` 是 `splatfacto`，B1 是 `splatfacto-depth-wp1`），每个 run 都相同）：

  ```
  T (3×4) = [[ 0.99112135, -0.00567858,  0.13283914,  0.38151515],
             [-0.00567858,  0.99636811,  0.08496073, -0.51881504],
             [-0.13283914, -0.08496073,  0.98748946, -1.48518491]]
  scale   = 0.3719864320820986
  ```

  深度（米）= 场景深度 / scale。因为 `scale = 1 / max |t|` 是对全部相机位置取的，**位姿一旦改变，scale 就可能改变**（WP2：位姿噪声也会改变场景单位，从而改变 B1 深度损失的实际强度；WP2 要么固定 scale，要么如实报告这一点）。

## 6. 初始点云

`init_points_A.ply`（sha256 `e9cc4756347b38edf68f5c1a1e50bfa1eeddc6364c49b00949c4a4ce2e42a831`），由 `10_tum_to_ns.py` **只用 217 个训练帧**生成：

- 两个方向上每 4 个像素取 1 个，深度在 **0.1–5.0 m**（含端点）内，用冻结内参和 ground-truth 位姿反投影到 TUM 世界坐标系（米）：3,305,926 个点；
- 用 numpy 写的 0.02 m 体素滤波，以保证位级可复现（键为 `floor(xyz / 0.02)`，体素按 `np.unique` 的顺序，位置取均值，颜色取均值后四舍五入）：389,778 个点；
- 超过 300,000 个 → `numpy.random.default_rng(0).choice(..., replace=False)`，下标排序后取用：**300,000 个点**；
- 二进制小端 PLY，`x y z` 为 float32，`red green blue` 为 uint8。

它被生成两次，两次的 sha256 完全相同（D07）。包围盒 (−6.91, −4.25, −0.19) – (3.61, 4.76, 1.68) m 落在真值轨迹包围盒外扩 5 m 的范围内。nerfstudio 用 open3d 读取它，并施加同样的 `T` 和 `scale`（`_load_3D_points`）；M0a 测得颜色与文件相差 0 个等级（open3d 的 `(colors*255).astype(uint8)` 可能丢掉 1 个等级，但实际没有），位置与我们自己的变换相差 ≤ 3.7e-7 个场景单位。C18 对每个 run 检查 PLY 的源帧恰好就是训练帧。

## 7. WP2–WP4 必须复用的文件

| 文件 | sha256 | 作用 |
|---|---|---|
| `data/tum/DATA_MANIFEST.json` | —（整树 digest `bd0f1de4…`） | 原始数据身份 |
| `outputs/SPLIT_fr3_long_office_household_A.txt` | `8355617a…` | 划分 |
| `data/tum_ns/fr3_long_office_household_s10/transforms.json` | `eee05843…` | 相机、位姿、名单 |
| `data/tum_ns/fr3_long_office_household_s10/init_points_A.ply` | `e9cc4756…` | 初始点云 |
| `data/tum_ns/fr3_long_office_household_s10/frames_index.csv` | `0beb445e…` | 每帧：时间戳、Δt、划分、Laplacian 方差、深度有效性（只记录，不据此过滤任何帧） |
| `data/tum_ns/fr3_long_office_household_s10/CONVERT_MANIFEST.json` | — | 全部常量、计数、Δt 统计、上面的各个 sha256、每个选出帧的源 PNG sha256、PLY 源帧、符号链接目标 |

每个 run 在前后都检查这些哈希和符号链接目标（C04）。WP2 的退化版本必须是一个新的派生目录，带自己的 manifest；上面这些文件从不修改。

## 8. M-data 检查（D01–D08）及其结果

`scripts/11_check_tum_conversion.py`（报告 `logs/data/11_check_tum_conversion_<timestamp>.json`，从不覆盖）。最终一次运行 2026-11-28（`..._20261128_135115.json`）：**ALL PASS**。

| ID | 检查 | 结果 |
|---|---|---|
| D01 | 重做压缩包大小/sha/`gzip -t`/`tar -tzf`，成员 = manifest，时长 87.09 ± 0.5 s，数据树和 manifest 只读，整树 digest | PASS |
| D02 | 关联：≥ 95 % 的 RGB，N 的门槛，严格递增，独立重新关联 | PASS |
| D03 | 位姿转换：已知答案测试、往返一致、全部 8710 个真值旋转都正交（最大偏差 2.0e-15），写入的位姿 = 真值（最大误差 0.0） | PASS |
| D04 | 反投影一致性，**自计划修订 R1 起只记录**（见下） | 已执行 |
| D05 | `transforms.json` 内参恰好是冻结值；全部 RGB 为 640×480×3 uint8、深度为 640×480 uint16，PIL 和 cv2（opencv-python 5.1.0）读出结果相同；来源证据齐全 | PASS |
| D06 | 划分：不相交、完整、32 = ceil(249/8) 个测试帧，划分文件 = `transforms.json` 名单，val = test，PLY 源帧 ∩ test = ∅，路径顺序 = 时间顺序 | PASS |
| D07 | PLY：两次生成相同，≤ 300,000 个点，uint8 颜色，包围盒 | PASS |
| D08 | 深度有效性：平均有效比例（GT > 0 且在量程内）0.795（最小 0.627；门槛 ≥ 0.5）；GT = 0 的像素占 16.6 %，量程外 3.9 %，超过 4 m 的 5.3 % | PASS |

**D04（只记录）。** 按确定性规则选出三个有序帧对（相机距离在 1–3 m 内取最大、视角 20–60°、重叠 ≥ 30 %），用各自的位姿反投影，测量帧 *i* 的点到帧 *j* 点云的最近邻距离。选出的对是 9→169 和 169→9（3.000 m，45.0°），以及 169→217（2.999 m，53.2°）。

| 测量方式 | 中位数 (cm) | p90 (cm) |
|---|---|---|
| *i* 中落在 *j* 视野内的全部点（原计划 §4） | 3.24 / 3.29 / 3.51 | 49.7 / 40.1 / 64.6 |
| 只取在 *j* 中没被遮挡的点（点的深度 ≤ *j* 的实测深度 + 5 cm） | 1.49 / 1.45 / 1.17 | 4.87 / 3.23 / 3.26 |
| 同上，但 *j* 的位姿旋转 5°（负对照 n3） | 5.91 / 1.79 / 1.62 | 16.6 / 6.2 / 5.4 |

原门槛（中位数 ≤ 2 cm 且 p90 ≤ 5 cm，在看到任何数据之前冻结）没有通过。原因主要是遮挡：基线 3 m 时，*i* 落在 *j* 视锥内的点约有一半在 *j* 中被挡住。两个负对照（把 OpenGL 矩阵当 OpenCV 用；深度因子 1/1000）在这些点对上**完全没有对应点**，所以计划的规则"中位数 ≥ 0.10 m"对它们没有定义；在合成数据上，去遮挡的测量也不能可靠地检出 5° 的负对照。**计划修订 R1（2026-11-28，在看到这些数字之后做出）**因此把 D04 保留为记录用的测量，只要求它跑完。位姿约定和深度单位改由 D03（上表）、M0a 的深度单位检查及其故意使用 1e-3 的负对照（[evaluation.md §6](evaluation.md#6-checks-before-training-m0a)），以及每个 run 的单位检查 C16 把关。

**局限**：没有任何检查直接证明两帧反投影后在 2 cm 内重合；去遮挡的数字（中位数 1.2–1.5 cm，p90 最高 4.87 cm，离 5 cm 线只差 1.3 mm）只是旁证。在这条序列和这种选点规则下，这项检查对 5° 量级的位姿误差没有可靠的判别力。用 ROS 默认内参时，原测量方式给出的中位数是 3.55 / 3.47 / 3.56 cm（只记录）。

## 9. 复现

```
conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1
scripts/05_get_tum.sh                                   # in tmux; refuses if the sequence exists
python scripts/10_tum_to_ns.py --split A </dev/null     # refuses to overwrite; gates on N
scripts/14_recheck.sh mdata                             # D01-D08 only (does not convert again)
scripts/14_recheck.sh m0a                               # nerfstudio dataparser check (evaluation.md §6)
```

离线测试：`python scripts/tests/test_offline.py </dev/null`（CPU；包括与逐字照搬的 `associate.py` 重新实现对照的关联测试、体素/PLY 的确定性、在光线投射生成的合成房间上测试 D04 机制、深度指标的已知答案测试、插件测试）。

## 10. 局限

- 传感器深度（Xtion）不是真实几何：没有网格真值，所以深度数字衡量的是与传感器的一致性（结构光噪声随距离增大；16.6 % 的像素没有深度）。
- 位姿是最近邻样本（上界见 §3）；动作捕捉真值本身也有误差。
- 场景是静态办公室；降采样到 3 Hz 后，2486 帧里保留 249 帧。
- D04 只作记录（§8）；0.5 px 的主点约定差异没有修正（§2）。
