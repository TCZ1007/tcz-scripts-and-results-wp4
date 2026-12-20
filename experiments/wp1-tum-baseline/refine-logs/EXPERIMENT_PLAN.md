# Experiment Plan — WP1：TUM RGB-D 上的 splatfacto 基线与评测协议

**Problem**：在 TUM RGB-D `fr3/long_office_household` 上，用真值位姿和原始图像训练 Nerfstudio v1.1.5 `splatfacto`（gsplat 1.4.0），得到仅 RGB（B0）和 RGB+传感器深度（B1）两个基线；固定 train/test 划分和渲染/深度/代价指标的评测代码，WP2–WP4 原样复用。
**性质**：基线建立 + 评测协议，不是新方法。没有方法 claim、没有 ablation、不调参；单 seed（`machine.seed=42` 默认），只做一次同 seed 重跑 B0b 估计运行间差异。
**Date**：2026-11-24
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)、[../CLAUDE.md](../CLAUDE.md)、[../PROGRESS_LOG.md](../PROGRESS_LOG.md)（Phase 1 源码确认）；方法参考 [../../nerfstudio-reproduce/refine-logs/EXPERIMENT_PLAN.md](../../nerfstudio-reproduce/refine-logs/EXPERIMENT_PLAN.md)。环境 `nerfstudio_wp1` 已完成（M-env，不再排）。
**依据与未核实项**：
- 关于 nerfstudio 行为的描述来自 2026-11-24 对远程 v1.1.5（`6b60855`，`git status` 0 行）的只读源码阅读，文件和行号写在对应位置。凡写"M0 确认"的都还没有被真实运行证实。
- TUM 的格式、内参、已去畸变的说明，2026-11-24 已对照官网 file_formats 页面核对（§3 表中标"官网"）。**官网没有给校验和**（在已看到的页面文本里没有看到），所以 sha256 只是首次下载的指纹，不是对上游的校验。
- DN-Splatter 的深度权重来自其 GitHub README（2026-11-24 读取），见 §7。

---

## 1. 要核实的事实（代替 Claim Map）

| ID | 要核实的事实 | 最低证据 | 块 |
|----|-------------|---------|----|
| F1 | TUM → `transforms.json` 的转换正确：位姿约定（OpenCV c2w → OpenGL）、fr3 内参、深度单位（5000 = 1 m）都对；两帧真值位姿反投影的点云重合 | §4 的 D01–D08 全部通过，含 3 个负对照被检出。**R1（§15）起**：D01–D03、D05–D08 通过；D04 只记录，点云重合只作旁证 | M-data |
| F2 | 划分 A 被 nerfstudio 原样使用：实际 train/test 名单 = 划分文件；GT 像素与源 PNG 一致；初始化点云只用训练帧 | M0a + 每个 run 的 C03、C11 | M0 |
| F3 | 深度单位和换算正确（`--depth-unit-scale-factor 2e-4`，dataparser scale 换回米），评测深度与源 PNG 独立路径一致 | M0a 的单位检查 + M0b 的 C16 | M0 |
| F4 | 评测代码正确：深度指标单元测试（已知输入→已知输出）；对齐接口在恒等变换下结果不变 | 离线测试 + C17 | M0 |
| F5 | B0 基线（仅 RGB）：渲染 + 深度 + 代价指标，全流程检查通过 | B0 全部字段 | B0 |
| F6 | 运行间差异：B0b 与 B0 同命令同 seed，记下一次重跑的差（一次重跑的差；不是 noise floor、方差、置信区间或显著性阈值） | B0b 全部字段 + 与 B0 的差 | B0b |
| F7 | B1 与 B0 只差一项传感器深度 L1；训练和评测都没有静默用到伪深度 | §7 的 T1–T8 + G1 + B1 的 C19 | B1 |

**明确不做的推断**：
- B1−B0 的差只描述，不归因、不说"深度监督有效/无效"；不宣称哪个配置更好。
- B0b−B0 只有一次重跑，只当"一次重跑的差"，不是 noise floor、方差或显著性阈值。WP3 只能描述差值比这一次重跑的差更大或更小，不得据此推断显著性。
- 划分 A（插值）与划分 B（外推）的结果分开报告，不合并。
- 没有网格真值：深度指标是"与传感器深度的一致性"，不是几何误差；不做 Chamfer / F-score。

## 2. 故事线

- **主结果**：B0（划分 A）的渲染（统一评测）+ 深度 + 代价；B1 同表并列；B0b 给出一次重跑的差 ε。
- **协议产出（WP2–WP4 依赖）**：`SPLIT_*_A.txt`、`transforms.json`、初始化 PLY（sha256 固定）、统一评测脚本（含对齐接口）、深度评测脚本、`docs/data.md`、`docs/evaluation.md`。这些的正确性是本计划的第一目标，比任何一个指标数字重要。
- **附录**：M-data 检查报告（含负对照）、`ns-eval` 数字（另表，不混用）、训练曲线（TB 导出 CSV）、逐帧指标。
- **刻意不做**：多 seed；调参（含 `background_color`、增密阈值、深度权重、深度损失类型）；任何 ablation；第二条序列（可选，WP3 前再定）；基于模糊度/质量的帧过滤；位姿插值；改 nerfstudio/gsplat 代码。

## 3. 冻结的协议常量（D1–D8 落成具体做法）

下表的值在本计划中冻结，**看到任何训练结果之前就定了**。改任何一项都要在 `PROGRESS_LOG.md` 记录理由，并写成本计划的修订（R1…）。标"任意但固定"的值没有理论依据，只是为了可复现。

| 项 | 冻结值 | 来源 / 理由 |
|---|---|---|
| 序列 | `rgbd_dataset_freiburg3_long_office_household`（D3） | 官网 87.09 s、轨迹 21.455 m（官网下载页）；有回环 |
| 下载 | `https://cvg.cit.tum.de/rgbd/dataset/freiburg3/rgbd_dataset_freiburg3_long_office_household.tgz`，`Content-Length` = 1,483,556,251 B（2026-11-24 HEAD 请求） | 官网 |
| 传感器 | **Asus Xtion**（官网序列描述）。REQUIREMENTS 里写的"Kinect 深度"应读作"Xtion 深度" | 官网 |
| 深度格式 | 16-bit PNG，5000 = 1 m，0 = 无数据；深度已配准到彩色（像素 1:1） | 官网 file_formats |
| 位姿格式 | `timestamp tx ty tz qx qy qz qw`，彩色相机光心在动捕世界系下的位姿（c2w，OpenCV 朝向） | 官网 file_formats |
| 内参 | fx 535.4、fy 539.2、cx 320.1、cy 247.6，640×480，畸变全为 0 | 官网 "Freiburg 3 RGB" 行；官网明确写 fr3 的彩色和红外图都已去畸变 |
| 内参备注 | 官网另推荐"ROS 默认"525/525/319.5/239.5（不去畸变）。**我们用 fr3 标定值**，因为深度已配准到彩色图，彩色内参同时决定深度反投影。ROS 默认值只在 D04 里作敏感性对照，不作选择依据 | 预先声明 |
| 关联最大时间差 | RGB↔深度 0.02 s；RGB↔真值 0.02 s；一对一贪心（按 abs(dt) 升序取，等价 `associate.py`）。不插值位姿，最近邻；位姿时间误差上界 = 实测 dt 最大值 × 速度，记录 | REQUIREMENTS §3 |
| 降采样步长 | **10**（30 Hz → 3 Hz），从关联后时间序列的第 0 帧开始取。门：关联后帧数 N 满足 2000 ≤ N ≤ 3009，使选取帧数落在 200–300；否则停下来重定步长 | D5 |
| 划分 A | 降采样后的序号 i（0 起）满足 `i % 8 == 0` 为测试，其余训练；`val_filenames` = `test_filenames`（不做模型选择，val 只是 nerfstudio 要求三个名单齐全） | D6 |
| 划分 B（可选） | 降采样序号 `[round(0.45 N), round(0.55 N))` 为测试（约 10%，连续），其余训练；初始化 PLY 用 B 的训练帧单独生成 | D6 |
| 位姿转换 | `c2w_gl = c2w_cv @ diag(1, -1, -1, 1)`，写入 `transform_matrix`（行主序 4×4） | OpenCV (x右 y下 z前) → nerfstudio OpenGL (x右 y上 z后) |
| 深度有效量程 | **0.1–5.0 m**（含端点），GT 为 0 的像素无效 | D8，REQUIREMENTS 倾向值；评测、B1 损失、PLY 反投影共用同一个范围 |
| alpha 屏蔽 | 评测时 alpha < 0.5 的像素屏蔽，并报告被屏蔽比例 | 任意但固定；nerfstudio 把 alpha==0 的深度填成该图最大值（`splatfacto.py:636-637`） |
| 渲染深度 | gsplat `RGB+ED`，期望 z 深度 Σwᵢzᵢ/Σwᵢ；米 = 渲染值 / `dataparser_transforms.json["scale"]` | D8；`splatfacto.py:588-591`，gsplat `rendering.py:572-577` |
| 初始化 PLY | 只用训练帧；每帧每 4 个像素取 1 个；有效量程内；用真值位姿反投影到世界系（米）；体素 **0.02 m**（自写 numpy：`floor(xyz/0.02)` 键，`np.unique` 排序，体素内取均值，颜色取均值四舍五入）；超过 **300,000** 点则用 `numpy.random.default_rng(0)` 无放回抽样后再按下标排序；二进制 PLY，字段 x y z red green blue（uint8） | D7；体素和上限任意但固定。自写体素是为了位级可复现（Open3D 的输出顺序不保证） |
| dataparser 参数 | `nerfstudio-data --data data/tum_ns/<seq>_s10 --depth-unit-scale-factor 0.0002 --downscale-factor 1`；`orientation_method=up`、`center_method=poses`、`auto_scale_poses=True` 保持默认；划分来自 `transforms.json` 的三个名单，`eval_mode` 不起作用 | `nerfstudio_dataparser.py:74`（默认 1e-3 是毫米）、`:194-199` |
| 训练参数 | splatfacto 全默认：30k 步、`mixed_precision=False`、`cache_images=gpu`（训练图少于 500 张）、`camera_optimizer=off`；`--vis tensorboard --output-dir outputs --experiment-name <RUN> --timestamp run` 只决定日志和路径 | `method_configs.py:601-604`（Phase 1 记录） |
| Seed | `machine.seed=42`（默认）。gsplat 反向有 atomic 加法，不声称 bit-exact | |
| B1 深度权重 | `depth_lambda = 0.2`；损失 = 有效像素上的 L1，**场景单位**；来源 DN-Splatter README 的推荐值（"Float 0.2 recommended"，示例命令 `--pipeline.model.depth-lambda 0.2`）。**注意**：DN-Splatter 代码里 `depth_lambda` 默认 0.0（=关闭），0.2 是推荐值不是默认值；它搭配的损失默认是 EdgeAwareLogL1，不是纯 L1。我们的损失是纯 L1（用户要求只加一项传感器深度 L1），所以 0.2 只是一个有出处的数量级，不是"等价配置"。不调 | 见 §7 |

## 4. M-data：下载、转换、检查

脚本都在远程 `scripts/`（§12），纯函数放进 `tum_lib.py`，离线单元测试放 `tests/test_offline.py`。

**步骤**
1. **下载**（`05_get_tum.sh`）：下到 `data/tum/_dl/`；文件大小 = 1,483,556,251 B；`tar -tzf` 完整；解压到新的空目录 `data/tum/rgbd_dataset_freiburg3_long_office_household/`；记录 tgz sha256、RGB/深度/真值行数、首末时间戳、时长；写 `data/tum/DATA_MANIFEST.json`（含所有文件的 sha256、整树 digest——算法同 truck 的 manifest：相对路径 + 文件 sha256 排序后再哈希、官网 URL、下载日期、内参来源（URL + 原文行 + "已去畸变"原文）），然后 `chmod -R a-w` 并把 manifest 设成 444。之后每次运行前后核对整树 digest。
2. **关联**（`10_tum_to_ns.py`）：§3 的规则；丢弃的帧数分别记录（RGB 无深度 / RGB 无真值）。
3. **降采样 + 划分 A**：§3 的规则；写 `outputs/SPLIT_fr3_long_office_household_A.txt`（`#` 注释头写序列、步长、最大时间差、规则、帧数；正文每行 `split<TAB>rgb_timestamp<TAB>file_path`，按时间排序），sha256 写进 manifest，设 444。
4. **转换**：派生目录 `data/tum_ns/fr3_long_office_household_s10/`，里面只有两个软链接 `rgb → 原始 rgb/`、`depth → 原始 depth/`，加 `transforms.json`（顶层：`camera_model: PINHOLE`、`fl_x fl_y cx cy w h`、无畸变键、`ply_file_path`、`train_filenames/val_filenames/test_filenames`；每帧：`file_path`、`depth_file_path`（用**关联到的深度**帧的文件名）、`transform_matrix`）和 `init_points_A.ply`。另写 `frames_index.csv`（每帧：RGB/深度/真值时间戳、两个 dt、划分、Laplacian 方差——只记录，不用来过滤）。写 `CONVERT_MANIFEST.json`：`transforms.json`、PLY、split 文件的 sha256，所有选中帧的源 PNG sha256，PLY 的源帧时间戳列表，所有常量。
5. **PLY**（同一脚本）：§3 的规则；**构建两次，sha256 必须相同**。

**检查（`11_check_tum_conversion.py` + 离线测试），全部通过才进 M0**（**R1 起 D04 只记录、不是门，见 §15**）

| ID | 检查 | 通过条件 |
|----|------|---------|
| D01 | 下载与 manifest | 大小 = Content-Length；`tar -tzf` 无错；时长在 87.09 ± 0.5 s；manifest 已写且只读；整树 digest 重算相同 |
| D02 | 关联 | 关联成功帧 ≥ RGB 总帧数的 95% 且 N 满足 2000 ≤ N ≤ 3009；时间戳严格递增、无重复；两个 dt 的中位数/最大值/超过 0.01 s 的比例都已记录 |
| D03 | 位姿转换（离线，已知输入→已知输出） | 单位旋转 → `diag(1,-1,-1,1)`；一个朝 +z 的 OpenCV 相机转换后朝 −z；已知四元数（绕 z 轴 90°）→ 已知矩阵（误差 < 1e-9）；往返一致；所有真值旋转矩阵满足 abs(RᵀR−I) < 1e-6、det = 1 |
| D04 | **反投影一致性** | 见下。**R1（§15）起只记录**：只要求它确实跑完（3 对、正例有对应点） |
| D05 | 内参与单位 | `transforms.json` 的 fl_x fl_y cx cy w h 与 §3 完全相等；所有选中 RGB 为 640×480 三通道 uint8，深度为 640×480 uint16（用 PIL 和 cv2 各读一次，数组相等）；`CONVERT_MANIFEST` 里有内参来源条目 |
| D06 | 划分 | 训练与测试不相交、并集 = 全部选中帧；测试数 = ceil(N_sel/8)；从 split 文件解析的名单 = `transforms.json` 三个名单；`val` = `test`；PLY 的源帧时间戳与测试帧交集为空 |
| D07 | PLY 可复现 | 两次构建 sha256 相同；点数 ≤ 300,000；有 uint8 颜色；记录体素后点数、是否触发上限；包围盒落在真值相机轨迹包围盒外扩 5 m 内 |
| D08 | 深度有效性（记录 + 一个门） | 记录每帧有效像素比例（GT>0 且在量程内）、量程外比例、4 m 以上比例；选中帧平均有效比例 ≥ 0.5 才通过。**量程不因此改变** |

**D04 反投影一致性的做法**：
- **选对规则**（确定性，不手选）：在选中帧中找满足"相机中心距 1.0–3.0 m、前向夹角 20°–60°、帧 i 的点落进帧 j 视野且在量程内的比例 ≥ 0.3"的有序对，取中心距最大的 3 对（并列取序号小的）；记录每对的距离、夹角、重叠比例。找不到 3 对则放宽中心距下限到 0.5 m 并记录。
- **度量**：两帧都用真值位姿和 §3 内参反投影（像素步长 2，量程内）；对 i 的落在 j 视野内的点，求它到 j 点云的最近邻距离（KD-tree），报告中位数、p90、点数。
- **阈值（冻结）**：每对的**中位数 ≤ 0.02 m 且 p90 ≤ 0.05 m**。依据：Kinect/Xtion 类结构光深度在 2 m 处的噪声约 1 cm 量级（Khoshelham & Elberink 2012，凭记忆引用，未重读）；点云是两帧各自的带噪采样，最近邻距离的下限就是这个量级。超过阈值先查原因，不事后放宽；放宽须写成计划修订。
- **负对照（必须被检出）**：（n1）把 OpenGL 矩阵当 OpenCV 用（漏掉 y/z 翻转）；（n2）深度因子错成 1/1000（5 倍尺度）；（n3）对其中一个位姿加 5° 旋转。要求 n1、n2 的中位数 ≥ 0.10 m，n3 的中位数 > 0.02 m。负对照没被检出 = 这个检查没有判别力，D04 判失败。（以上是原规则；2026-11-24 在真实数据上不过，R1 改为只记录，见 §15）
- **ROS 默认内参的敏感性**：用 525/525/319.5/239.5 再算一遍，只记录，不影响选择。

## 5. 统一运行协议（所有 run 共用）

| 项 | 设置 |
|---|---|
| 代码 | `/home/ryan/ws/vamr/nerfstudio/nerfstudio` @ v1.1.5 = `6b60855`，**不改动**；每次运行前后记录 HEAD 和 `git status --porcelain`（应为 0 行），不一致判失败；gsplat 版本 1.4.0 记入 run_meta |
| 环境 | 每次先 `conda activate nerfstudio_wp1`（`TORCH_EXTENSIONS_DIR` 靠它设置，不得直接调用其 python）；run_meta 记录 `pip freeze` 的 md5；统一评测第二步在 `gaussian_splatting` 环境（只调用，不改） |
| 数据 | 运行前后各算一次：原始整树 digest（= manifest）、派生目录的 `transforms.json` / PLY / split 文件 sha256、两个软链接的目标；前后必须相同且等于 manifest |
| 划分 | 每个 run 导出 nerfstudio 实际的 train / test 名单（basename），与 split 文件逐个比对；不一致判失败 |
| 运行方式 | tmux，一次一个 GPU 任务，stdout/stderr `tee` 到 `logs/train/<RUN>/`；包装脚本开跑前同时拿三把锁：`wp1/.gpu.lock`、`nerfstudio/.gpu.lock`（只读打开）、`3dgs/.gpu.lock`（只读打开），并记录空载显存。所有 nerfstudio 命令 `</dev/null` |
| 白名单参数 | 只允许 `--max-num-iterations`（仅 M0 类 run）；其余固定。方法名只允许 `splatfacto` 和 `splatfacto-depth-wp1`（B1，含固定的 `depth_lambda=0.2`，不接受命令行覆盖） |
| 禁止出现在日志里 | `Generating pseudodepth`、`No depth data found`、`ZoeDepth`、`torch.hub`、`Would you like`；出现即判失败 |

**每个 run 记录的字段**（`collect_run.py`，沿用 truck 的做法）：命令和参数；`run_meta.json`（git、env、digest 前后、软链接、起止时间、各阶段退出码）；`config.yml`、`dataparser_transforms.json`；相机内参和尺寸；训练 wall 时间 + TB `Train Total` + 逐步时间合计；nvidia-smi 0.5 s 采样的峰值显存及其所在步数 + `ns_runpy.py` 记录的 torch `max_allocated/reserved`（truck 上发现 0.5 s 采样会漏掉 <0.5 s 的评测瞬时峰值，两个数并列报告）；最终 checkpoint 的高斯数与 TB `gaussian_count` 末值；loss/高斯数/每 1000 步评测曲线的 CSV；`ns_eval.json`；统一评测与深度评测的结果；gsplat JIT 缓存是否命中（命中 ≈ 0.3–0.4 s，未命中要把编译时间单列）。

## 6. 评测（评测代码在 M0 定型，之后不再改）

### 6.1 渲染指标
两套数字分开：
- **主表（统一评测）**：`30_render_test.py` 加载最终 checkpoint，按测试名单顺序渲染（`eval_setup(test_mode="test")`，同 truck 的做法），渲染图 clamp 到 [0,1]，`torchvision.utils.save_image` 存无损 PNG 为 `test/ours_<step>/renders/{i:05d}.png`；**GT = 逐字节复制源 RGB PNG** 为 `gt/{i:05d}.png`（TUM 的 RGB 是 PNG，没有 truck 的 JPEG 解码库差异问题）；写 `names.txt`。然后在 `gaussian_splatting` 环境跑官方 `metrics.py`（LPIPS-VGG），输出 `results.json`、`per_view.json`。
- **附表**：`ns-eval` 的 PSNR / SSIM / LPIPS（Alex）/ fps，不与主表混用。不用 `--render-output-path`（v1.1.5 存的是 GT|渲染拼接图，按序号命名）。
- **GT 像素一致**：对所有训练和测试帧断言 nerfstudio 缓存的图像张量 == PIL 解码源 PNG 的数组（M0a 做，每个 run 的 C11 对测试帧再做）；复制出的 GT 的 sha256 == manifest 里的源 PNG sha256。
- **背景**：评测固定背景色（truck 上读到 `(0.1490, 0.1647, 0.2157)`，`splatfacto.py:300-302`，M0 再确认）。TUM 无 alpha 图，GT 不受影响；渲染图与背景混合只发生在 alpha < 1 处，`render_export.json` 记录每帧 alpha < 0.99 的像素比例。

### 6.2 深度指标（`40_depth_metrics.py`）
- **只在测试帧上算**。GT 读自源 PNG（cv2 `IMREAD_ANYDEPTH` / 5000，米），**不经过** nerfstudio 的 DepthDataset，与训练路径独立。
- 渲染深度：`30_render_test.py` 另存 `depth_m/{i:05d}.npy`（float32，已除以 dataparser scale，米；原始值，不插值）和 `alpha/{i:05d}.npy`。
- 有效像素 = GT > 0 且 0.1 ≤ GT ≤ 5.0 且 alpha ≥ 0.5 且渲染值有限。分别报告 GT 无效、量程外、alpha 屏蔽三类的比例，以及有效像素比例（每帧、均值、最小值）。
- 指标（每帧算，**帧均值为主**；像素池化值也写进 json）：L1 = mean(abs(p−g))；AbsRel = mean(abs(p−g)/g)；RMSE = sqrt(mean((p−g)²))；δ<1.25 = mean(max(p/g, g/p) < 1.25)。每个深度数字旁边写 GT 有效像素的中位深度和渲染深度的中位深度，并注明渲染深度是**期望深度**。
- **离线单元测试（已知输入→已知输出）**：p = 1.1·g → AbsRel 0.1、δ 1.0；p = g + 0.5 → L1 = RMSE = 0.5；p = 2g → AbsRel 1.0、δ 0；GT 含 0、0.05、5.01 的像素 → 被屏蔽且比例精确；alpha = 0.49/0.5 的边界；全部无效的帧 → 返回 NaN 并标记，不静默为 0；帧均值与池化值各自的手算值。
- **单位端到端检查（C16）**：有效像素上 median(渲染深度，米) / median(GT，米) ∈ [0.5, 2.0]。这不是质量门槛，是单位错误（如 5 倍）检测器。

### 6.3 为 WP2 预留的对齐接口
`30_render_test.py --pose-transform <identity|path.json>`：对每个测试相机的 c2w（**nerfstudio 场景坐标系，平移用场景单位**）左乘一个 4×4：`c2w' = T @ c2w`。场景与 TUM 世界系（米）的关系是 `scene = scale · (transform @ world)`，具体的 Sim(3)/SE(3) 对齐怎么求、怎么换算由 WP2 定，WP1 只定接口。
- **恒等变换检查（C17）**：同一 checkpoint 上，不给 `--pose-transform` 与 `--pose-transform identity` 两次渲染，所有渲染 PNG 的 sha256 和深度 npy 完全相同；`results.json` 数字相同。
- **接口有效性**：给一个小变换（绕上轴 2°、平移 2 cm 场景单位）→ 渲染相对无变换的 PSNR < 40 dB（证明参数没有被忽略）。
- 离线测试：已知相机 + 已知 T → 新 c2w = T @ c2w（误差 < 1e-6）。

### 6.4 代价
训练 wall、TB `Train Total`、逐步时间合计、nvidia-smi 峰值 + torch 峰值、最终高斯数（§5）。可选：渲染 FPS（`ns-eval` 自带）。B1−B0 的 wall 和显存差如实记录（这是 WP4 "修正的代价"的参照），不作质量判断。

## 7. B1 插件（D4 = b）

**设计**（包 `scripts/ns_wp1_plugin/`，不改 nerfstudio）：
- `DepthDatasetWP1(DepthDataset)`：**在 `super().__init__` 之前**检查 `dataparser_outputs.metadata["depth_filenames"]` 非空、数量 = 图像数、文件都存在，否则 `RuntimeError`（ZoeDepth 回退发生在 `DepthDataset.__init__` 里，`depth_dataset.py:49-103`，所以必须在它之前拦住）。`get_metadata` 里把量程外（米 = depth/`dataparser_scale` 不在 [0.1, 5.0]）的像素置 0；有效像素 = 值 > 0。这样模型侧不需要知道 scale。
- `SplatfactoDepthModel(SplatfactoModel)`：`get_loss_dict` 先取父类的 dict，再加 `"depth_loss"` = `depth_lambda · mean(abs(pred − gt)[valid])`（valid = GT > 0；分母 clamp(min=1)）。GT 深度（`batch["depth_image"]`，在 `exclude_batch_keys_from_device` 里，要自己搬到 GPU）用**最近邻**缩放到当前渲染尺寸（训练前 6000 步分辨率是 1/4、1/2，`resolution_schedule=3000`）。`pred` = `outputs["depth"]`，场景单位。alpha=0 的像素在渲染里被填常数（无梯度），不额外屏蔽——按用户要求只用 GT 有效性。
- 方法配置：从 `method_configs["splatfacto"]` 深拷贝，**只改** `method_name`、`pipeline.datamanager._target`（`FullImageDatamanager[DepthDatasetWP1]`）、`pipeline.model` 的类和字段（继承全部 splatfacto 字段，加 `depth_lambda=0.2`，设 `output_depth_during_training=True`——splatfacto 已有的开关，`splatfacto.py:201,588`，渲染 `"RGB+ED"` 不需要改渲染代码）。
- 注册：`pyproject.toml` entry point `nerfstudio.method_configs`；`pip install -e scripts/ns_wp1_plugin --no-deps --no-build-isolation` **只装进 `nerfstudio_wp1`**（D2 允许在新环境加包）。**在 B0、B0b 之后安装**，使它们的环境与 M-env 验证时完全相同；安装前后记录 `pip freeze` 差（应只多一行）。
- 已知后果（写进 `docs/discussion.md`）：dataparser 的 `auto_scale_poses` 的 scale 由位姿决定，WP2 给位姿加噪声会改变 scale，也就改变场景单位下 `depth_lambda` 的实际强度。WP2 要么固定 scale，要么承认这一点。

**离线测试（`tests/test_offline.py`，CPU，必须全过才允许 B1 上 GPU）**

| ID | 测试 | 通过条件 |
|----|------|---------|
| T1 | 配置中立性 | B1 与 B0 的 `TrainerConfig` 展开成字典后，差异键集合 = {`method_name`、`pipeline.datamanager._target`、`pipeline.model._target`、`pipeline.model.output_depth_during_training`、`pipeline.model.depth_lambda`}，**不多不少**；`optimizers`、`max_num_iterations` 等逐项相同 |
| T2 | 损失结构 | 合成输入（模拟 `outputs`/`batch`）上，B1 的 loss dict 键 = B0 的键 ∪ {`depth_loss`}；共有键的值 `torch.equal` 相同；总和 = B0 总和 + depth_loss |
| T3 | λ=0 | depth_loss 精确为 0，B1 总损失 = B0 总损失 |
| T4 | 掩码与数值（已知输入→已知输出） | GT 取 {0, 0.05, 0.1, 1, 5, 5.01} m：有效 = {0.1, 1, 5}；pred = gt + 0.1 时 depth_loss = 0.2 × 0.1（场景单位，相对误差 < 1e-6） |
| T5 | 快速失败 | `depth_filenames` 为 None / 数量不符 / 文件缺失 → 抛 `RuntimeError`；monkeypatch `torch.hub.load` 为"被调用即失败"，证明没走到 ZoeDepth |
| T6 | 单位 | 合成 PNG 值 5000、scale = s → `get_metadata` 的 depth_image = 1.0 × s（相对误差 < 1e-6）；值 25000（5 m）有效、25005 置 0 |
| T7 | 最近邻缩放 | 缩放后的取值集合 ⊂ 原取值集合（不产生新值）；0 保持为 0；尺寸 = 渲染尺寸 |
| T8 | 注册与隔离 | `ns-train --help` 列出 `splatfacto-depth-wp1`；`ns-train splatfacto --help` 的输出与安装前逐字相同（diff 为空）；用新环境生成的 splatfacto 默认配置与 B0 的 `config.yml` 只在输出路径/时间戳上不同 |
| T9 | 对齐接口、深度指标、转换函数 | §6.2、§6.3、D03 的离线测试 |

**GPU 级中立性（G1，并入 B1 smoke）**：同 seed、同数据下，B1 smoke 的第一个被记录步的 `main_loss`（TB `Train Loss Dict/main_loss`）与 M0 smoke 的相同——第 0 步只有前向，没有 atomic 加法，要求绝对差 ≤ 1e-6；若第一个记录步不是第 0 步，则放宽到相对差 ≤ 1e-3 并记录。两个 `config.yml` 的差只有 T1 的白名单键。

## 8. 实验块

### M0a：dataparser 检查（CPU，约 1–2 分钟）— MUST
`12_check_ns_dataparser.py`：用 §3 的参数实例化 `NerfstudioDataParserConfig`，`</dev/null`，调 `get_dataparser_outputs("train")` 和 `("test")`。
- **通过条件**：无交互提问；digest 前后相同；train/test 数 = split 文件；test 名单逐个相同；所有相机 640×480、内参 = §3、畸变全 0；`metadata["depth_unit_scale_factor"] == 2e-4`；加载的 PLY 点数 = 文件点数，且颜色与写入的相差 ≤ 1 个等级（`_load_3D_points` 用 `(colors*255).astype(uint8)` 截断，可能少 1，见 `nerfstudio_dataparser.py` 的 `_load_3D_points`，只记录）；图像张量 = PIL 解码源 PNG（全部训练 + 测试帧）；记录 `dataparser_scale`。
- **深度单位检查（F3）**：对 3 个测试帧，用 `DepthDatasetWP1`（B1 的数据集类，先于 B1 GPU 运行，只做 CPU）和 cv2 直读源 PNG 比较：`get_metadata()["depth_image"] / dataparser_scale` 与 `PNG / 5000` 在有效像素上相对误差 < 1e-5。**如果单位因子写成默认 1e-3，这个检查会差 5 倍而失败**——用一个故意错的 1e-3 配置跑一遍作负对照，必须失败。

### M0b：B0 全流程 smoke（GPU，1000 步，约 5–10 分钟，未实测）— MUST
`20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000`，然后 ns-eval → `30_render_test.py` → 官方 `metrics.py` → `40_depth_metrics.py` → C17 恒等变换检查 → `collect_run.py post`。1000 步在 1/4 分辨率阶段，不会触发每 1000 步的全测试集评测。
- **通过条件**：C01–C18、C20 全部通过（见下表）；**指标只证明流程能跑通，不进结果表**。
- 失败解读：只允许改包装脚本或派生数据；需要改 nerfstudio、环境或原始数据则停下来问用户。

**检查表（`collect_run.py`，B0/B0b/B1/M0 共用；"B1"列表示仅 B1 适用）**

| ID | 检查 |
|----|------|
| C01 | 日志无 §5 的禁用字符串 |
| C02 | 训练/测试相机全部 640×480，内参 = §3，畸变全 0 |
| C03 | 实际 train/test 名单 = split 文件（逐个），val = test |
| C04 | 原始整树 digest、`transforms.json`、PLY、split 文件、软链接目标：前 = 后 = manifest |
| C05 | nerfstudio HEAD = `6b60855` 且 porcelain 前后 0 行；3dgs 仓库前后干净；gsplat 1.4.0 |
| C06 | `config.yml`、`dataparser_transforms.json` 已复制；`depth_unit_scale_factor == 0.0002`；运行使用的 PLY sha256 = manifest |
| C07 | checkpoint 存在；其高斯数 = TB `gaussian_count` 末值 |
| C08 | `vram.csv` 有数据且时间戳单调（truck 上遇到过缓冲导致时间戳错误） |
| C09 | TB 能读出 loss、`gaussian_count`、`Train Total` |
| C10 | `ns_eval.json` 含 PSNR/SSIM/LPIPS |
| C11 | 渲染导出：N_test 张 renders + gt（640×480）；gt sha256 = manifest 源 PNG；nerfstudio 缓存的测试图 = PIL 解码源 PNG；`names.txt` = split 测试名单（顺序一致） |
| C12 | 官方 `results.json` 存在且含 PSNR/SSIM/LPIPS（`metrics.py` 的裸 `except` 失败也会返回，必须检查文件） |
| C13 | 统一评测 PSNR 与 `ns-eval` PSNR 之差 ≤ 0.05 dB（两边 GT 像素相同，只差 8 位量化；truck 上两边 GT 像素相同的那组差为 0.0005–0.002 dB） |
| C14 | gsplat JIT 缓存命中（或编译时间已单列） |
| C15 | 深度评测：`depth_metrics.json` 存在；帧都属于测试名单且与训练名单无交；平均有效像素比例 ≥ 0.5 |
| C16 | 单位端到端：median(渲染)/median(GT) ∈ [0.5, 2.0] |
| C17 | 恒等变换：渲染 PNG sha256 与深度 npy 逐个相同；小变换使 PSNR < 40 dB |
| C18 | PLY 源帧 ∩ 测试帧 = ∅（读自 `CONVERT_MANIFEST`） |
| C19 | B1：TB 有 `depth_loss`，全程有限、>0；第 1000 步附近的值 < 第 0 步的值（只在 smoke 上做）【**R2（§15）改为**：前 100 步与最后 100 步各自记录值的均值，后者 < 前者，每个窗口至少 10 个点】；`config.yml` 与 B0 的差 = T1 白名单；G1 |
| C20 | 无 OOM、无 NaN；所有阶段退出码为 0 |

### B0：仅 RGB，划分 A，30k（主结果）— MUST
`20_run_ns.sh B0_A splatfacto`，tmux 会话 `b0`。
- **指标**：统一评测 PSNR/SSIM/LPIPS-VGG（主表）；深度 L1/AbsRel/RMSE/δ<1.25 + 有效像素比例；`ns-eval` 另表；训练 wall、`Train Total`、显存峰值（两种）、最终高斯数、曲线。
- **通过条件**：30k 步完成、C01–C18、C20 全过。**质量没有门槛**：好或差都是结果，不因此改参数重跑。
- 失败解读：OOM → 记录步数、阶段、报错原文、当时显存，停下来问用户，按根目录规则一次只改一项。非 OOM 崩溃 → 先排查，不改参数。

### B0b：同 seed 重跑 — MUST
`20_run_ns.sh B0b_A splatfacto`（与 B0 完全相同的命令，不同 run 名）。
- **通过条件**：同 B0；且 `config.yml` 与 B0 的差只有输出路径/时间戳。
- **报告**：与 B0 的差：PSNR、SSIM、LPIPS、深度四项、高斯数、wall、显存。写成"一次同 seed 重跑的差（ε）"。GPU 反向有 atomic 加法，同 seed 不是 bit-exact（truck 上 N0b−N0 = −0.037 dB），这个差就是要测的东西。

### B1：RGB + 传感器深度，划分 A，30k — MUST
**前置（B1-pre，CPU，约几分钟）**：T1–T9 全过；安装插件（§7）；T8。
**B1 smoke**：`20_run_ns.sh B1_smoke splatfacto-depth-wp1 --max-num-iterations 1000`，C01–C20（含 C19、G1）全过才进 B1 正式 run。
**B1**：`20_run_ns.sh B1_A splatfacto-depth-wp1`，tmux 会话 `b1`。字段与 B0 相同，另加 `depth_loss` 曲线。
- **通过条件**：C01–C20 全过。质量无门槛；不调 `depth_lambda`。
- **报告**：B1、B0、ε（B0b−B0）并列；B1−B0 只描述，是否超过 ε 只用"大于/小于一次重跑的差"表述，不写显著性。代价差（wall、显存、高斯数）如实记录。
- 失败解读：深度损失为 NaN 或发散 → 记录后停下来问用户（不自行改权重）。

### B0-B：划分 B 上的仅 RGB — NICE
用划分 B 重新生成 `SPLIT_..._B.txt`、`transforms_B.json`（只有三个名单不同）和 `init_points_B.ply`（B 的训练帧）；同 B0 的命令和检查，`B0_B`。A、B 结果分开报告。只在 B0、B0b、B1 都通过后由用户决定是否运行。

## 9. 运行顺序与里程碑

| 里程碑 | 目标 | Runs | 决策门 | 预计成本（未实测） | 风险 |
|---|---|---|---|---|---|
| M-env | 环境 | — | 已完成（2026-11-24，`nerfstudio_wp1`，`VERIFY OK`） | 0 | — |
| M-data | 下载、转换、划分、PLY、D01–D08 | R001–R003 | D01–D08 全过 → M0a；D04 或 D02 的门不过 → 停下来排查。**R1 起**：D01–D03、D05–D08 全过且 D04 已执行 → M0a | CPU 约 30–40 分钟（下载 1.5 GB + 反投影） | 位姿约定/内参错；时间戳关联丢帧多；负对照未检出 |
| M0a | dataparser + 深度单位检查 | R004 | §8 M0a 通过 → M0b；单位负对照未失败 → 检查无判别力，修脚本 | CPU 约 2 分钟 | 交互提问；cv2 5.1 读 16-bit PNG 行为；PLY 颜色截断 |
| M0b | B0 全流程 smoke + 评测脚本定型 | R005 | C01–C18、C20 → B0 | GPU 约 5–10 分钟 | 包装脚本 bug；TB 字段读不出；评测脚本断言 |
| B0 | 仅 RGB，划分 A，30k | R006 | 全检查通过、无 OOM → B0b | GPU 约 15–25 分钟 + 评测约 5 分钟（truck 906 s，TUM 图更小，估计偏短） | OOM（预计低）；评测时间 |
| B0b | 同 seed 重跑 | R007 | 同 B0 → B1-pre | 同 B0 | — |
| B1-pre | 插件 + 离线测试 + 安装 | R008 | T1–T9 全过 → B1 smoke | CPU 约几分钟 | 插件注册失败；T1 白名单对不上 |
| B1 smoke | 1000 步 + G1 | R009 | C01–C20 → B1 | GPU 约 5–10 分钟 | ZoeDepth 回退未被拦住（T5 应已覆盖）；depth_loss 全 0 |
| B1 | RGB+深度，30k | R010 | 全检查通过 → 写结果 | 略多于 B0（多渲染一个深度通道，未实测） | 深度损失数值问题 |
| B0-B（可选） | 划分 B | R011 | 用户决定 | 同 B0 | — |

**must-run**：M-data、M0a、M0b、B0、B0b、B1-pre、B1 smoke、B1。**nice-to-have**：B0-B。
每个 run 结束：`wp1-tum-baseline/scripts/sync_from_tool.sh`；`PROGRESS_LOG.md` 追加记录；更新 tracker；更新 `.aris/compute/` 台账。

## 10. 算力与数据预算

- GPU：must-run 合计约 1.2–1.8 GPU 小时（M0b 约 0.1、B0 和 B0b 各约 0.3–0.5、B1 smoke 约 0.1、B1 约 0.3–0.5，含评测），B0-B 另加约 0.4。**全是估计，M0b 和 B0 实测后更新。**
- 磁盘：原始数据 tgz 1.5 GB + 解压约 1.5–2 GB；远程剩余约 174 GB，足够。大于 50 MB 的文件不同步到本地（列入 `REMOTE_INVENTORY.txt`）。
- 不需要人工评估。
- 最大瓶颈：M-data 的 D04（位姿约定 + 内参）。它不过，后面的数字都没有意义。（R1 起 D04 只记录；位姿约定和单位改由 D03、M0a 负对照和 C16 把关，见 §15）

## 11. 风险与对策

- **位姿约定或内参错** → D03、D04 + 3 个负对照；不过不进 M0。（R1 起 D04 只记录，见 §15）
- **时间戳关联丢帧或错配** → D02 的 95% 门和 dt 记录。
- **深度单位错 5 倍** → M0a 的离线对照 + 故意错配的负对照 + C16。
- **DepthDataset 静默回退到 ZoeDepth** → 数据集子类先于 `super().__init__` 报错（T5）+ 日志禁用串（C01）。
- **划分被 `eval_mode="fraction"` 悄悄替代** → 三个名单齐全；C03 逐个比对。
- **测试帧深度泄漏进训练** → PLY 只用训练帧（D06、C18）；B1 损失只读训练帧的 `depth_image`；深度评测只在测试帧（C15）。
- **评测代码有 bug 却"跑通"** → 离线已知输入→已知输出测试；C13 对照 `ns-eval`；C16。
- **插件改变了 B0 的行为** → T1/T2/T3 + G1；插件在 B0/B0b 之后才安装；T8 比对 `ns-train splatfacto --help`。
- **同 seed 非 bit-exact** → 本来就是 B0b 要测的；不声称 bit-exact。
- **cv2 是 opencv-python 5.1.0**（env 里不是固定的 4.10）→ M0a 的 16-bit PNG 读取检查覆盖；日志留意 cv2 警告。
- **gsplat 冷编译混进训练时间** → C14。
- **长任务中断** → tmux + tee；一次一个 GPU 任务；三把锁。

## 12. 交给 `/experiment-bridge` 的实现清单（只列，不在本步写）

远程 `/home/ryan/ws/vamr/wp1/scripts/`，全部是我们自己的代码，不改 nerfstudio：
1. `05_get_tum.sh` — 下载、校验、解压、`DATA_MANIFEST.json`、只读化。
2. `tum_lib.py` — 关联、四元数→矩阵、OpenCV→OpenGL、降采样/划分、体素降采样、PLY 读写、深度指标（纯函数，便于离线测试）。
3. `10_tum_to_ns.py` — M-data 步骤 2–5（`--split A|B`）。
4. `11_check_tum_conversion.py` — D01–D08 及负对照，输出 JSON 报告。
5. `12_check_ns_dataparser.py` — M0a（含深度单位检查与故意错配负对照）。
6. `20_run_ns.sh RUN METHOD [--max-num-iterations N]` — 从 `nerfstudio-reproduce/scripts/20_run_ns.sh` 改来：换 `DP_ARGS`、三把锁、白名单；其余阶段（preflight → 采样 → ns-train → ns-eval → 渲染 → 官方 metrics → 深度评测 → collect）沿用。
7. `ns_runpy.py` — 原样复制（torch 峰值）。
8. `30_render_test.py` — 渲染 PNG + 深度 npy + alpha npy + GT 字节复制 + 名单/像素断言 + `--pose-transform`。
9. `40_depth_metrics.py` — §6.2。
10. `collect_run.py` — 从 truck 版改来，检查表换成 §8 的 C01–C20。
11. `ns_wp1_plugin/`（`pyproject.toml`、`depth_dataset.py`、`depth_model.py`、`config.py`）。
12. `tests/test_offline.py` — D03、T1–T9、§6.2/§6.3 的单元测试；运行时 `PYTHONDONTWRITEBYTECODE=1`。
13. `60_code_state.sh` — 从 truck 版改来（可选，审计时用）。

## 13. 检查清单

- [ ] 里程碑顺序 = REQUIREMENTS §8：M-data → M0 → B0 → B0b → B1 → 可选 B0-B；M-env 已完成不重排
- [ ] D1–D8 全部落成冻结的具体值（§3），没有悬空项
- [ ] 每个里程碑都有可判定的通过条件；质量指标没有门槛，没有调参
- [ ] 没有发明 claim、没有 ablation、没有多 seed；B0b 只有一次同 seed 重跑
- [ ] 划分文件 + 名单逐个比对；初始化 PLY 只用训练帧、共用一份、sha256 固定
- [ ] 深度：单位因子 2e-4 有检查和负对照；只在测试帧；换回米；屏蔽 GT=0、量程外、alpha≈0；报告有效像素比例
- [ ] B1 只差一项深度 L1，T1–T8 + G1 证明；无深度文件会报错；权重来源和局限写明
- [ ] 两套渲染指标分开；GT 像素与源 PNG 一致
- [ ] 评测脚本有单元测试；恒等变换检查
- [ ] 单卡 16 GB，一次一个 GPU 任务

## 14. 对 REQUIREMENTS 的勘误与补充（2026-11-24，没有改 REQUIREMENTS）

- §6.2 "TUM Kinect 深度"：fr3 用的是 **Asus Xtion**（官网序列描述）。文档里写"传感器深度"或"Xtion 深度"。
- §3 的 fr3 内参（535.4 / 539.2 / 320.1 / 247.6）、5000 = 1 m、已去畸变、真值格式：已对照官网核对，**一致**，不再是"未核实"。
- §5.1 "权重按 DN-Splatter 默认"：DN-Splatter 的 `depth_lambda` 代码默认是 0.0（关闭），README 推荐 0.2，且配套的损失默认不是纯 L1（§3、§7）。
- §5.1 插件约束：`DepthDataset` 的 ZoeDepth 回退发生在 `__init__`，所以 fail-fast 必须在数据集子类里、先于 `super().__init__`，只在模型里检查来不及。
- 官网没有提供校验和（在已看到的页面中）：manifest 的 sha256 是首次下载指纹。

## 15. 计划修订

### R1（2026-11-28 定稿）：D04 改为只记录

**这是看过 D04 在真实数据上的结果之后做的修订。** 原阈值（§4）是在看任何 TUM 数据之前冻结的；下面的决定在看到第一次运行的数字之后才做，不能当作事先声明的检查。

**第一次运行（2026-11-24，`logs/data/11_check_tum_conversion_20261124_162436.json`，原规则）**：D01–D03、D05–D08 通过，D04 不过。
- 自动选出的 3 个有序点对都在距离上限：(9→169)、(169→9) 3.000 m / 45.0°，(169→217) 2.999 m / 53.2°。
- 原度量（j 视野内全部点）：中位数 3.24 / 3.29 / 3.51 cm，p90 49.7 / 40.1 / 64.6 cm（门：≤ 2 cm、≤ 5 cm）。
- 只算 j 中没被遮挡的点（点在 j 中的深度 ≤ j 在该像素的实测深度 + 5 cm，当时只是诊断量）：中位数 1.49 / 1.45 / 1.17 cm，p90 **4.87** / 3.23 / 3.26 cm。第一对的 p90 离 5 cm 只差 1.3 mm，**余量很薄**。
- 负对照：n3（5°）原度量中位数 8.7 / 8.1 / 9.3 cm；n1、n2 三对都**没有任何对应点**，原规则（"中位数 ≥ 0.10 m"）在这种情况下没有定义。
- ROS 默认内参（只记录）：中位数 3.55 / 3.47 / 3.56 cm，比 fr3 标定值略差。

**判断**：失败主要来自遮挡，不是位姿或内参错了。选点规则挑的是基线最大的点对，i 的点约一半落在 j 的视锥内但被别的东西挡住。

**先试过、又放弃的方案（R1 草案）**：正例改用未遮挡度量（阈值不变）；n1、n2 重叠为空算检出；n3 改为 p90 > 5 cm。离线测试（合成房间，3 个合格点对）上，在未遮挡度量下 n3 的 p90 只有 3.7 / 18.3 / 3.0 cm，三对里只有一对检出。原因是遮挡过滤会把被转动推到表面背后的点当作"被遮挡"剔除，误差信号也去掉了一半。而真实数据上正例自己的 p90 已经有 3.2–4.9 cm，5° 的误差和噪声分不开。反过来，n3 用原度量、p90 > 5 cm 也没有意义：真实数据上正例原度量的 p90 本身就有 40–65 cm。

**R1 定稿**：
- D04 照常计算，两种度量（原度量 `v0_all_in_view`、未遮挡度量）的正例、三个负对照、ROS 内参对照全部记录，**不判 PASS/FAIL，不挡 M0a**。唯一的要求是 D04 确实跑完了（`executed_ok`：找到 3 对，正例在两种度量下都有对应点）。
- 一并记录（不设门）：原规则和 R1 草案规则各自的判定结果，以及"n3 在未遮挡度量下是否至少有一对会被正例门槛拒绝"（中位数 > 2 cm 或 p90 > 5 cm）。
- M-data 的门改为：D01–D03、D05–D08 全过，且 D04 已执行。
- D04 原本要防的两类错误改由下列检查把关：
  - 位姿约定：D03（已知答案测试、往返一致、全部真值旋转正交），以及 `transforms.json` 的位姿与真值逐帧比对（第一次运行误差 0.0）。
  - 深度单位：M0a 的深度单位检查，加上故意用 1e-3 的负对照（必须失败），以及每个 run 的 C16。
- **局限**（报告和 `docs/data.md` 里要写明）：没有哪项检查直接证明"两帧点云在 2 cm 内重合"；未遮挡度量下的数字（中位数 1.2–1.5 cm）只作为旁证。在这条序列、这种选点规则下，反投影一致性检查对 5° 量级的位姿误差没有可靠的判别力。
- 离线测试里另外记下：平行点对（0°，超出选点规则的 20°–60°）上 n1、n2 完全检不出（中位数 0.7 mm），说明选点规则里的角度限制本身是必要的。
- 代码：`tum_lib.d04_record`、`11_check_tum_conversion.py`（报告带时间戳，不覆盖）；离线测试 111 PASS、0 FAIL、T8 待装插件（`logs/tests/test_offline_20261128_121456_R1.txt`）。
- 不受影响：§3 的所有冻结常量，D04 的选点规则、度量方式和阈值数值（只是不再作为门），D01–D03、D05–D08。

### R2（2026-11-28）：C19 的 depth_loss 趋势检查改用窗口均值

**这是在任何 B1 运行之前做的修订**（B1 smoke 和 B1 都还没跑，插件还没安装；B0、B0b 已完成，不受影响）。

- 原文（§8 C19）："第 1000 步附近的值 < 第 0 步的值（只在 smoke 上做）"。问题：nerfstudio 每步随机抽一张训练图，第 0 步和第 990 步的 depth_loss 来自两张不同的图，比较结果主要由这两张图本身的难易决定，不反映是否在学习（Codex 审查第 1 轮指出）。
- 改为：只在 smoke（1000 步）上做；取 TB `Train Loss Dict/depth_loss` 中步数在 [0, 100) 的记录值和步数在 [900, 1000) 的记录值（每 10 步记一次，各 10 个点），**后一窗口的均值 < 前一窗口的均值**；任一窗口少于 10 个点或含非有限值，检查失败。两个窗口都在 1/4 分辨率阶段（`resolution_schedule = 3000`），分辨率相同。
- 局限：仍然是随机帧，只是每边平均了 10 帧，是"在学习"的粗检查，不是收敛判据。30k 的正式 B1 不做趋势判定，窗口均值只记录。
- C19 的其余部分不变：`depth_loss` 存在、全程有限且 > 0；`config.yml` 与参照 run 的差 = T1 白名单；G1。
- 代码：`collect_run.depth_loss_window_check`（常量 `C19_WINDOW_STEPS = 100`、`C19_MIN_POINTS_PER_WINDOW = 10`）；离线测试新增 6 项（递减 → 通过；平坦、递增、点数不足、窗口内 NaN → 失败；单个噪声点不能单独决定结果）。

