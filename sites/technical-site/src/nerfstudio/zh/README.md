# 在 RTX 4060 Ti 16GB 上对比 Nerfstudio splatfacto 和官方 3D Gaussian Splatting

这个工作区用 **Nerfstudio 的 `splatfacto`** 在 Tanks&Temples 的 *truck* 场景上训练 3D Gaussian Splatting，并在同一套评测协议下（同样的 32 个 test view、同样的 GT 像素、同样的指标代码），和隔壁工作区 `/home/ryan/ws/vamr/3dgs` 里的 **官方 3DGS** 结果 E0 做对比。这是一次复现和实现之间的对比，不是新方法。它属于 VAMR 项目（degradation-aware 3DGS for robotic mapping，面向机器人建图的退化感知 3DGS）WP1 基线工作的一部分。

| 项目 | 值 |
|---|---|
| 实现 | nerfstudio **v1.1.5**（git tag，commit `6b60855`，editable install，未修改） |
| 光栅化器 | gsplat **1.4.0**（nerfstudio 固定的版本；CUDA kernel 针对 sm_89 做 JIT 编译） |
| Conda env | `nerfstudio`，env spec hash **`37fe5e5f`**（`scripts/env/env-spec.json`） |
| 对照 | 官方 3DGS `54c035f`，run `E0_truck_default`（env `gaussian_splatting`） |
| 数据 | 官方 `tandt_db` 的 *truck*，251 张 979×546 的图像，219 train / 32 test |
| GPU | 1× RTX 4060 Ti 16 GB |

**几句话说结果。** 全部用 splatfacto 默认值，在主协议下（官方 `metrics.py`，LPIPS-VGG，E0 的 GT 像素），N0 得到 PSNR **25.4301** / SSIM **0.87485** / LPIPS **0.15744**，官方 3DGS（E0）是 **25.4392 / 0.88076 / 0.14329**。PSNR 的差（−0.0091 dB）比两边各自一次同 seed 重跑的差都小，而且如果 GT 改用 libjpeg-turbo 解码，符号会反过来（+0.0155 dB）。SSIM 和 LPIPS 在两种 GT 下、在 28/32 个 view 里都是 splatfacto 略差。splatfacto 最终有 572,691 个 Gaussian（E0：2,050,685），训练时间和显存都更少。这些差异同时来自好几项系统差异，没有一项被单独隔离，所以不归因到任何单一原因。细节见 [docs/results.md](docs/results.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [docs/environment.md](docs/environment.md) | 从零搭建 conda env；和官方安装流程的差异；搭建之后的发现（JPEG 解码器、两个 OpenCV 包） |
| [docs/training.md](docs/training.md) | 数据和划分、D2 的软链接方案、为什么每条命令都带 `</dev/null`、每个 run 的完整命令、包装脚本做什么和记录什么、保持不变的默认值 |
| [docs/evaluation.md](docs/evaluation.md) | 两套指标、统一评测、GT 的选择（D3）、敏感性 2×2、14 项运行检查、如何独立复核结果 |
| [docs/results.md](docs/results.md) | 主表、GT 敏感性、逐 view 对比、时间 / 显存 / Gaussian 数、同 seed 重跑 N0b、位姿优化 N2、图表 |
| [docs/discussion.md](docs/discussion.md) | 和官方 3DGS 的全部差异、局限、没有下的结论、下一步 |

每个事实只写在一份文档里，其他文档链接过去。每个结果数字都注明了它来自哪个文件。

## 怎么读这些文档

- **Official（官方）**：nerfstudio / gsplat / 官方 3DGS 代码本身的行为或默认值，未做改动。
- **Our change（我们的改动）**：我们加上的东西或做法不同的地方。完整列表在 [docs/discussion.md §1](docs/discussion.md#1-differences-from-official-3dgs)。nerfstudio、gsplat 和官方 3DGS 的文件一个都没有改。
- **Observed（观察）**：我们的运行实际得到的结果。凡是给出了原因但没有验证的，正文都会写明。

## 快速开始

这台主机上的前提：隔壁的 3dgs 工作区 `/home/ryan/ws/vamr/3dgs`，包括它的数据（`data/tandt_db`，只读）、它的 `gaussian_splatting` env（只用来调用官方 `metrics.py`）、E0 这次运行（`outputs/E0_truck_default`）以及划分文件 `outputs/SPLIT_truck_llffhold8.txt`。路径都是按这台主机写死的。

```bash
ssh tool
cd /home/ryan/ws/vamr/nerfstudio
# 1. environment (once; 9 min with empty caches plus ~3 min gsplat JIT compile), see docs/environment.md
tmux new-session -d -s ns_setup "bash scripts/01_setup_env.sh nerfstudio"
# 2. D2 data layout: data/truck_ns with three symlinks (idempotent)
bash scripts/05_make_truck_ns.sh
# 3. M0a: dataparser check, CPU only. It writes into --out; logs/train/M0a_dataparser already exists on
#    this host, so a repeat goes to a new directory (here MY_M0A)
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
mkdir -p MY_M0A
python scripts/10_check_ns_dataparser.py --out MY_M0A </dev/null 2>&1 | tee MY_M0A/check.log
# 4. main run N0: train -> ns-eval -> PNG export -> official metrics x2 -> checks (~18 min).
#    N0 exists on this host, so this exact command is refused; it is shown as it was run
tmux new-session -d -s n0 "scripts/20_run_ns.sh N0_truck_default splatfacto </dev/null; echo \$? > logs/train/N0_truck_default.exit"
```

包装脚本拒绝覆盖已有的 run，而且只接受 `scripts/collect_run.py` 的 `PROFILES` 里列出的 run 名；重跑需要一个新名字（见 [docs/training.md §5](docs/training.md#5-the-run-wrapper)）。结果写在 `outputs/<run>/unified/results.json`（主表）、`outputs/<run>/unified_gt_turbo/results.json`（敏感性）、`logs/train/<run>/ns_eval.json`（nerfstudio 自己的指标）和 `logs/train/<run>/summary.json`（检查、时间、显存、Gaussian 数）。

## 运行列表

| Run | 目的 | 状态 |
|---|---|---|
| `M0a_dataparser` | 在 CPU 上检查 dataparser 设置（D2）、划分和相机 | 13/13 项检查通过 |
| `E0_gt_sensitivity` | 用官方 `metrics.py` 给 E0 已有的渲染图对照两种 GT 解码各算一次分 | 通过；用 E0 GT 重算的结果等于 E0 公布的 `results.json` |
| `M0_smoke` | 1000 步的流程检查；不是结果 | 19/19 项检查通过 |
| **`N0_truck_default`** | **主结果**：splatfacto，全部默认值，30k 步 | 19/19 项检查通过，没有 OOM |
| `N0b_truck_rerun` | 再跑一次 N0，命令和 seed 都相同（一次重跑） | 19/19 项检查通过 |
| `N2_truck_camopt` | N0 + `camera-optimizer.mode SO3xR3`（test 位姿没有对齐） | 19/19 项检查通过 |
| `N1_truck_big` | `splatfacto-big`；已计划，可选 | 未运行 |
| `M0_doccheck` | 文档检查用的冒烟运行（2026-11-19）；参数和 `M0_smoke` 相同；不是结果 | 19/19 项检查通过 |

## 工作区结构

```
/home/ryan/ws/vamr/nerfstudio/
├── README.md            this file
├── docs/                the documents above; docs/figures/ holds the 5 result figures
├── nerfstudio/          official repo at tag v1.1.5 (6b60855), editable install, unmodified
├── scripts/             our scripts: env build, data layout, run wrapper, export, collector, audit, tests
├── data/tandt_db        -> /home/ryan/ws/vamr/3dgs/data/tandt_db   (shared, read-only)
├── data/truck_ns/       images, images_2, sparse: symlinks into the shared truck data (D2)
├── outputs/<run>/       nerfstudio run dir (splatfacto/run/), unified/ and unified_gt_turbo/ PNGs + metrics, _wrap/
└── logs/{env,data,train,audit,figures}/   every log, lock file and per-run CSV/JSON
```

这里没有 git 仓库。小文件（脚本、日志、文档、每个 run 的 JSON/CSV）镜像到项目仓库的 `vamr/nerfstudio-reproduce/remote-mirror/`；checkpoint、渲染图、TensorBoard 事件文件和数据集留在这台主机上（镜像里的 `REMOTE_INVENTORY.txt` 列出了它们）。实验计划、结果分析、作图脚本、审计报告和进度日志都在项目仓库里（`nerfstudio-reproduce/refine-logs/`、`figures/`、`PROGRESS_LOG.md`）。

## 状态

- 已完成（2026-11-18/19）：环境、M0a、E0 GT 敏感性、M0_smoke、N0、N0b、N2、分析、作图、实验审计（第 1 轮因两处文档和证据问题 FAIL，已修复；第 2 轮 PASS，见 [docs/evaluation.md §7](docs/evaluation.md#7-independent-re-checking)），以及这些文档和对它们的检查（数字核对和零上下文 agent 复现，见"修订与勘误"）。
- 未完成：N1（`splatfacto-big`）、N2 的测试时位姿对齐、更多重跑、其他场景。见 [docs/discussion.md §4](docs/discussion.md#4-next-steps)。

## 修订与勘误

**2026-11-19，第一版** README.md、training.md、evaluation.md、results.md 和 discussion.md；environment.md（Phase 1，2026-11-18）只加了第 9 节和交叉链接，其余没有重写。

**数字核对。** 这些文档里的每个数字都由 `nerfstudio-reproduce/scripts/docs_check.py`（在项目仓库里）追溯到原始文件或 `EXPERIMENT_RESULTS.md`，关键表格行从原始文件重新生成，并检查了措辞规则（重跑不叫"variance"，N2 不说"重建变差"，每个因果句都经过审核）：全部检查通过（`refine-logs/DOCS_CHECK.json`；故意注入的 8 个错误全部被拦下，`refine-logs/DOCS_CHECK_NEGATIVE_TESTS.txt`）。

**零上下文 agent 检查（2026-11-19）。** 一个没有任何上下文、只拿到这些文档的 agent 做了这些事：把 M0a 重跑到一个新目录（13/13，输出和原 M0a 逐字节相同）；用官方 `metrics.py` 在新目录里重算 N0 的主表指标（`results.json` 和 `per_view.json` 逐字节相同）；重新核对 GT 一致性（32/32）；跑离线测试（ALL PASS）；通过包装脚本跑了冒烟运行 `M0_doccheck`（19/19 项检查，2 min 36 s）；并把 results.md 里的 57 个数字和原始文件抽查比对。它的工作在 `doccheck_20261119/`（另有 `outputs/M0_doccheck/`、`logs/train/M0_doccheck/`）。我们的脚本只需要改一处：在 `scripts/collect_run.py` 的 `PROFILES` 里插入一行（`"M0_doccheck": ("splatfacto", {"max-num-iterations": 1000}),`；原文件保存为 `doccheck_20261119/collect_run.py.orig`）。没有改动任何已有的 run。

它发现的偏差，在这一版里都已改正：

| # | 位置 | 原来 | 现在 |
|---|---|---|---|
| 1 | results.md §4 | E0 逐 view PSNR 在各 view 之间的 SD 写成"1.219"（对已经四舍五入的值再四舍五入） | **1.218**（原始 `per_view.json`：1.218455）。`refine-logs/EXPERIMENT_RESULTS.md` 里同样的错值也已改正 |
| 2 | results.md §7 | 位姿修正量的来源只写了导出文件，没有说明其中的 `summary`/`rotation_deg` 字段是已被取代的 float32-acos 值 | 来源改为 `raw_se3_6d` 字段；给出公式和计算脚本 |
| 3 | training.md §6 | M0a 命令没有 `2>&1` | 改成 `2>&1 \| tee`，和快速开始一致 |
| 4 | training.md §6 | M0_smoke 写成日志里记录的 `tmux new -s m0 "…"`，这种写法会 attach 而且不写退出文件，但 `M0_smoke.exit` 存在且内容是 `EXIT=0` | 加注：实际输入的命令和日志记录的不同，原文没有保留 |
| 5 | training.md §1 | `DATA_MANIFEST.json` 没写路径 | 写全路径 |
| 6 | evaluation.md §7a | 没有 `source …conda.sh`；写了"只读"，但测试可能改写一个 `.pyc` | 给出带 `PYTHONDONTWRITEBYTECODE=1` 的完整命令；加注 |
| 7 | evaluation.md §7b | `diff <(python …) <(python …) && echo SAME` 在两条命令都失败时也会输出 SAME | 改为对 `results.json` 和 `per_view.json` 用 `cmp` |
| 8 | evaluation.md §7c | 哈希列表写到 `/tmp` 里的固定文件名 | 改用 `mktemp -d` |
| 9 | evaluation.md §7e、results.md | 没有说明分析和检查脚本以及报告只在项目仓库里 | 已写明 |
| 10 | README | 勘误一节是空的 | 就是这一节 |
| 11 | README 快速开始（修订时发现） | M0a 步骤写进已有的 `logs/train/M0a_dataparser`（会覆盖 `check.log`） | 改为新目录；N0 步骤注明在这台主机上会被拒绝 |
| 12 | results.md §4（2026-11-20 搭项目网站时发现） | "其他几对"那张表的表头把 Δ 两边的绝对值竖线写成了普通的竖线字符，表头的单元格比列数多，整张表被渲染成纯文本 | 竖线已转义；没有改任何数字。`refine-logs/EXPERIMENT_RESULTS.md` 里同一张表也已修正 |

改正之后，evaluation.md §7a–c 的新命令在这台主机上各跑了一次（`doccheck_20261119/verify_fixed_cmds.{sh,log}`）：N0 输出 `SAME`，作为反例的 N0b 不同，GT 32/32，离线测试 `ALL PASS` 且 `.pyc` 没有被改动。改正后的文档没有再让第二个零上下文 agent 读一遍。

agent 记录的副作用：它对 3dgs 仓库做的只读 `git status`（没有设 `GIT_OPTIONAL_LOCKS=0`）和 `scripts/60_code_state.sh`，在 12:57 更新了两个 `.git` 目录下一些目录的 mtime；没有改动任何文件内容，也没有改动 `index`。这只影响 [docs/environment.md §7](docs/environment.md#7-attempt-log) 里"最新 mtime"那项保护检查。
