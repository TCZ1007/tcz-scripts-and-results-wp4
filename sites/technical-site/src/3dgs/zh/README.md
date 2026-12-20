# 在 RTX 4060 Ti 16GB 上复现官方 3D Gaussian Splatting

本工作区在单张 RTX 4060 Ti 16GB 上，用 Tanks&Temples 的 *truck* 场景复现 **官方** 3D Gaussian Splatting 实现（[graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting)，commit `54c035f`，未修改）。它是 VAMR 项目（面向机器人建图、关注退化问题的 3DGS 研究）的 baseline 步骤（WP1）。

**一句话结论。** 全部使用官方默认参数，在 *truck* 上训练没有出现 OOM，得到 test PSNR **25.439 dB**、SSIM **0.8808**、LPIPS **0.1433**（单次运行；论文在这个场景上报告的是 25.187 / 0.879 / 0.148）。训练峰值显存为 8005 MiB，整卡 16380 MiB（nvidia-smi 读数）。不需要任何显存适配。细节见 [docs/results.md](docs/results.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [docs/environment.md](docs/environment.md) | 从零搭建 conda 环境；每一处和官方安装流程的差异，以及迫使我们这样做的报错 |
| [docs/training.md](docs/training.md) | 数据、运行用的 wrapper、使用的参数、显存方案（为什么没有跑适配实验）、具体命令 |
| [docs/evaluation.md](docs/evaluation.md) | train/test 划分、渲染、指标定义、显存和时间的测量方法、每次运行的自动检查 |
| [docs/results.md](docs/results.md) | 主结果表、和论文的对比、曲线、图、同 seed 重跑、审计状态 |
| [docs/discussion.md](docs/discussion.md) | 和官方设置的差异、局限性、下一步 |
| [docs/reference/paper_3dgs_tables.md](docs/reference/paper_3dgs_tables.md) | 论文 PDF 的 sha256，以及我们拿来对比的 Table 1 / 7–9 的那几行 |

每条事实只写在一份文档里，其他文档链接过去。

## 怎么读这些文档

文档把三类说法严格分开：

- **Official（官方）**：官方代码和数据本身的行为或默认值，没有改动。
- **Our change（我们的改动）**：我们添加的东西，或者和官方做法不同的地方。完整列表在 [docs/discussion.md §1](docs/discussion.md#1-what-differs-from-the-official-setup)。官方仓库及其 submodule 里没有任何文件被修改。
- **Observed（观察）**：我们的运行实际产出的结果。每个数字都注明了原始文件。凡是给出了但没有经过测试的解释，都会明确说明。

## 快速开始

主机相关的路径是写死的（`/home/ryan/ws/vamr/3dgs`）；要改路径见 [docs/environment.md §2](docs/environment.md#2-quick-start-from-scratch)。

```bash
cd /home/ryan/ws/vamr/3dgs
# 1. environment (about 3 min with cached packages)
scripts/01_setup_env.sh gaussian_splatting
# 2. official tandt_db data, sha256-checked
scripts/10_get_data.sh
# 3. main experiment E0: official defaults, train -> render -> metrics (about 45 min)
tmux new-session -d -s e0 "scripts/20_run_3dgs.sh E0_truck_default"
```

wrapper 不允许覆盖已存在的 run 名，所以重跑时要换一个新名字。结果写在 `outputs/<run>/results.json`（官方）和 `logs/train/<run>/summary.json`（我们的 collector）。不用 wrapper 的话，同一个实验就是三条官方命令，见 [docs/training.md §4](docs/training.md#4-running-an-experiment)。

## 各次运行

| Run | 用途 | 状态 |
|---|---|---|
| `M0_smoke`, `M0_smoke_r2` | 流程检查，1000 个 iteration；不算结果 | r2：15/15 项检查通过 |
| **`E0_truck_default`** | **主结果**：官方默认参数，30k 个 iteration | 15/15 项检查通过，无 OOM |
| `E0b_truck_curves` | 和 E0 相同，另外每 500 个 iteration 做一次评估；只用于画曲线和计算同 seed 重跑的差值 | 15/15 项检查通过，无 OOM |
| E1–E3（显存适配） | 只在 E0 出现 OOM 时才跑 | 未触发 |

## 工作区结构

```
/home/ryan/ws/vamr/3dgs/
├── README.md                  this file
├── docs/                      the documents above; docs/figures/ holds the result figures
├── gaussian-splatting/        official repo at 54c035f with submodules (unmodified)
├── scripts/                   our scripts: env build, data, run wrapper, collector, tests
├── data/tandt_db/             official dataset + DATA_MANIFEST.json (immutable)
├── outputs/<run>/             official model dirs (point clouds, renders, results.json); _wrap/ = ours
└── logs/{env,data,train}/     every log, lock file and per-run CSV/JSON
```

这个目录不是 git 仓库。每次运行结束后，小文件（脚本、日志、文档、每个 run 的 JSON/CSV，以及 50 MB 以内的 TensorBoard 文件）会被镜像到项目仓库的 `vamr/3dgs-reproduce/remote-mirror/`。点云、渲染图和数据集只留在这台主机上。Phase 5 的分析、画图脚本、审计报告和进度日志放在那个仓库里（`3dgs-reproduce/refine-logs/`、`figures/`、`PROGRESS_LOG.md`）。

## 状态

- 已完成：环境、数据、E0（主结果）、E0b（曲线 + 重跑）、分析、图、三轮外部审计：核心检查全部通过，每个结果数字都能追溯到原始文件，但严格的可追溯性检查在过程记录上仍然判 FAIL（见 [docs/results.md §7](docs/results.md#7-verification-and-audit)）。
- 未完成：其他场景、用于估计方差的重复运行、24 GB 显卡对照、TUM RGB-D（后续计划）。见 [docs/discussion.md](docs/discussion.md)。
