# WP1：TUM RGB-D 上的 3DGS 基线和评测协议

这个工作区建立 VAMR 项目（面向机器人建图、考虑退化的 3DGS）的 WP1 基线：在一条 TUM RGB-D 序列上，用 ground-truth 位姿和原始图像，以 **Nerfstudio 的 `splatfacto`** 训练 3D Gaussian Splatting；固定一份写成文件的 train/test 划分；固定渲染、深度和代价指标，WP2–WP4 原样复用。这是基线工作，不是新方法：没有 claim，不搜索超参数，只用一个 seed，外加一次同 seed 重跑。

| 项目 | 取值 |
|---|---|
| 实现 | nerfstudio **v1.1.5**（commit `6b60855`，可编辑安装，未修改）加 gsplat **1.4.0** |
| 我们的代码 | 只在 `scripts/` 里：数据转换、运行包装脚本、评测、检查，以及一个 nerfstudio method 插件（`scripts/ns_wp1_plugin/`） |
| Conda env | `nerfstudio_wp1`，克隆自 truck 复现的 `nerfstudio` env |
| 数据 | TUM RGB-D `rgbd_dataset_freiburg3_long_office_household`（Asus Xtion），249 帧，640×480 |
| 划分 | 划分 A：**217 train / 32 test**，`outputs/SPLIT_fr3_long_office_household_A.txt` |
| GPU | 1× RTX 4060 Ti 16 GB |

**几句话说结果。** splatfacto 全用默认值时（B0，只用 RGB），32 个 test view 给出 PSNR **23.349** / SSIM **0.7980** / LPIPS-VGG **0.2415**（官方 3DGS `metrics.py`，无损 PNG），渲染的期望深度与传感器深度的一致性为 L1 **0.1258 m**。同一条命令用同一个 seed 再跑一次（B0b），PSNR 相差 −0.041 dB；这一次重跑的差记作 ε，它不是方差。加上一项传感器深度 L1 损失（B1，权重 0.2）后 PSNR 为 **23.316**，深度 L1 为 **0.0441 m**，训练时间多 41.8 s。B1 − B0 只作描述、不做归因，而且 B1 所受的监督与它的深度数字所比较的是同一类信号。详见 [docs/results.md](docs/results.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [docs/data.md](docs/data.md) | 序列和下载、格式和内参、时间戳关联、降采样和划分、位姿和 nerfstudio 数据集、初始点云、WP2–WP4 必须复用的文件、M-data 检查 D01–D08 |
| [docs/evaluation.md](docs/evaluation.md) | 两套渲染指标、统一评测、深度指标、给 WP2 的对齐接口、代价指标、M0a 检查、运行检查 C01–C20、运行间噪声 |
| [docs/results.md](docs/results.md) | B0、B0b、B1 的渲染、深度和代价，B1 的深度损失记录，每个 run 的一致性检查，`ns-eval` 附录，局限 |

还没写的：`docs/environment.md`、`docs/training.md`、`docs/discussion.md`（见"状态"）。

## Run 列表

| Run | 目的 | 状态 |
|---|---|---|
| `M0a_dataparser` | 用训练参数在 CPU 上检查 nerfstudio 的 dataparser，包括深度单位检查及其 1e-3 负对照 | 18/18 项检查通过 |
| `M0_smoke` | 只用 RGB 的 run 的 1000 步流程检查；不是结果 | C01–C18、C20 通过 |
| **`B0_A`** | **主结果**：splatfacto，全部默认值，30k 步，只用 RGB | C01–C18、C20 通过 |
| `B0b_A` | 再跑一次 B0，命令和 seed 都相同（一次重跑，ε） | C01–C18、C20 通过 |
| `B1_smoke` | RGB + 深度 run 的 1000 步流程检查；不是结果 | C01–C20 通过 |
| **`B1_A`** | B0 加一项传感器深度 L1（`splatfacto-depth-wp1`），30k 步 | C01–C20 通过 |
| `B0_B` | 在划分 B（连续留出的一段）上只用 RGB；可选 | 未运行 |

## 状态

- 已完成（2026-11-24 到 2026-11-29）：数据下载和转换及检查 D01–D08（自计划修订 R1 起 D04 只记录）、M0a、两个 smoke run、B0、B0b、插件及其离线测试（在 B0 和 B0b 之后才安装）、B1、上面这些文档，以及由另一个模型做的实验审计。审计第一次因为文档里五处措辞而判定不通过（没有任何数字出错，也没有发现泄漏）；修改之后重审的判定是 **WARN**。未解决的警告涉及本地没有镜像的证据（转换 manifest 和原始数据字节）、偏弱的检查（结果数字核对脚本、只比较键名的配置白名单、部分单元测试），以及训练期间对 test view 的监控（已在 [docs/results.md §7](docs/results.md#7-limitations) 中说明）。
- 未完成：`docs/environment.md`、`docs/training.md`、`docs/discussion.md`；由零上下文 agent 按文档复现；可选的 run `B0_B`；审计指出的检查加固。

计划、tracker、结果分析、审计报告和进展日志都在项目仓库里（`vamr/wp1-tum-baseline/refine-logs/` 和 `PROGRESS_LOG.md`），不在这个工作区。

## 工作区结构

```
/home/ryan/ws/vamr/wp1/
├── README.md            this file
├── docs/                data.md, evaluation.md, results.md
├── scripts/             our scripts: download, conversion, checks, run wrapper, export, depth metrics, collector, plugin, tests
├── data/tum/            raw sequence (read-only) + DATA_MANIFEST.json
├── data/tum_ns/         derived nerfstudio dataset (transforms.json, init_points_A.ply, CONVERT_MANIFEST.json)
├── outputs/<run>/       nerfstudio run dir, unified/ exports and metrics; SPLIT_fr3_long_office_household_A.txt
└── logs/{env,data,tests,train}/   every log and per-run JSON/CSV
```

小文件（脚本、日志、文档、每个 run 的 JSON/CSV）镜像到项目仓库 `vamr/wp1-tum-baseline/remote-mirror/`；checkpoint、渲染图、TensorBoard 事件文件和数据集留在这台主机上。

## 修订和勘误

| # | 日期 | 位置 | 修改 |
|---|---|---|---|
| 1 | 2026-11-29 | docs/evaluation.md §4 | 构建项目网站时发现：有一段行内代码（`scene = scale · (T_dp · world)`）被拆成两行，网站构建脚本会把它当作反引号不配对。换行已移到这段代码之外；没有改动任何文字或数字（备份 `logs/site/evaluation.md.before_site_20261129`）。 |
