# VAMR：3D Gaussian Splatting 对移动感知误差的反应

[English](README.md)

这个仓库收录 VAMR 项目的代码、冻结的实验计划、每个 run 的结果记录、结果文档和三个网站。VAMR 研究 3D Gaussian
Splatting（3DGS）在 RGB-D 序列上对移动感知误差的反应（相机位姿抖动和漂移、曝光变化、运动模糊、图像噪声、丢帧），并测试一种轻量校正：

- **WP1** 在标定好的 RGB-D 序列（TUM RGB-D）上做基线重建，固定 train/test 划分，渲染指标和深度指标；
- **WP2** 对训练帧施加强度递增的受控扰动；
- **WP3** 失效分析（PSNR、SSIM、LPIPS、深度误差、轨迹误差、伪影），写在 WP2 的结果文档里；
- **WP4** 一种轻量校正及其代价，分四轮：第一轮测试每帧位姿校正（学习率更高）加每帧线性曝光增益；第二轮拆开它的位姿部分，尝试更好的位姿
  优化；第三轮在给定测试位姿上直接渲染、不做任何对齐，比较建图前的几何纠偏和光度联合优化；第四轮让几何纠偏不改动准确的输入，
  加上用回环修漂移，以及评测视角的曝光预测。

文档里的每个数字都来自真实的 run，每张表都写明它从哪个文件算出来。英文文档为准，技术网站的中文页面是译文。

## 从哪里开始

| 想要…… | 打开 |
|---|---|
| 在浏览器里看全部内容（中英双语） | [`sites/technical-site/index.html`](sites/technical-site/index.html)（直接双击打开） |
| 看简短、通俗的介绍 | [`sites/report-site/index.html`](sites/report-site/index.html) |
| 把 WP4 前三轮当成一个故事来看 | [`sites/wp4-report-site/index.html`](sites/wp4-report-site/index.html) |
| 看 WP4 现在的结果（完整实验，还在跑） | [`final_v23.md`](experiments/wp4-v4-pilot/outputs/final_v23/final_v23.md)，每个 run 的记录在[同一个文件夹](experiments/wp4-v4-pilot/outputs/final_v23/README.md) |
| 看或重画报告 WP4 一节的图 | [`report_wp4/`](report_wp4/README.md) |
| 看某一个实验 | 它的 `README.md` 和 `docs/results.md`（见下表） |
| 不用 GPU 复核数字 | 英文 README 的 [Reproducing without a GPU](README.md#reproducing-without-a-gpu) |
| 重跑训练 | 英文 README 的 [Reproducing the GPU runs](README.md#reproducing-the-gpu-runs) |

## 实验

| 文件夹 | 回答的问题 | 实现 | run 数 |
|---|---|---|---|
| [`experiments/3dgs-reproduce`](experiments/3dgs-reproduce/README.md) | 未修改的官方 3DGS 能否在我们的 GPU 上跑通并复现（Tanks&Temples *truck*） | graphdeco-inria 3DGS，commit `54c035f` | `E0_truck_default`（+ 曲线重跑） |
| [`experiments/nerfstudio-reproduce`](experiments/nerfstudio-reproduce/README.md) | 同一评测协议下 nerfstudio `splatfacto` 和官方 3DGS 比较如何 | nerfstudio v1.1.5 + gsplat 1.4.0 | `N0`、`N0b`、`N2` |
| [`experiments/wp1-tum-baseline`](experiments/wp1-tum-baseline/README.md) | WP1：TUM fr3/long_office_household 上的纯 RGB 和 RGB + 传感器深度基线，固定划分 | nerfstudio v1.1.5 + 插件 `splatfacto-depth-wp1` | `B0_A`、`B0b_A`、`B1_A` |
| [`experiments/wp2-pose-jitter`](experiments/wp2-pose-jitter/README.md) | WP2 预实验：在 WP1 基线上给每帧训练位姿加抖动（只旋转、只平移） | nerfstudio v1.1.5 | 43 |
| [`experiments/wp2-v2-degradations`](experiments/wp2-v2-degradations/README.md) | WP2/WP3 主实验：fr1/desk 和 fr3/long_office_household 上 8 种扰动 × 6 档 × 2 次重复，固定位姿 vs 位姿优化，组合扰动 | nerfstudio v1.1.5（`6b60855`，未修改） | 406（计入） |
| [`experiments/wp2-replica`](experiments/wp2-replica/README.md) | WP2 的现象在位姿精确的合成 Replica 场景（`room0`、`office0`）上是否还在 | 同 WP2 v2 | 164 + 62（细化轮） |
| [`experiments/wp4-correction`](experiments/wp4-correction/README.md) | WP4 第一轮：一种轻量校正能否减小 WP2 的损失、有没有副作用、代价多大 | WP2 v2 环境 + WP4 代码包 | 240 |
| [`experiments/wp4-v2-pose`](experiments/wp4-v2-pose/README.md) | WP4 第二轮：第一轮的图像增益从哪来；更好的位姿优化（旋转/平移分开的学习率、极线损失）对建图有没有用 | WP2 v2 环境 + WP4 v2 代码包 | 116 次训练 + 56 次重新打分 |
| [`experiments/wp4-v3-direct`](experiments/wp4-v3-direct/README.md) | WP4 第三轮：在给定测试位姿上直接渲染、不做对齐时，建图前的几何纠偏（`Robust`）是否好于光度联合优化 | WP2 v2 环境 + WP4 v3 代码包 | 84 + 48 次训练，72 个模型重新打分 |
| [`experiments/wp4-v4-pilot`](experiments/wp4-v4-pilot/README.md) | WP4 第四轮：抖动判断、按分量的位姿图先验、用回环修漂移、渲染测光预测曝光。方法已定；完整实验（3 个种子、L3 到 L5、单独和组合退化，外部对照用 ORB-SLAM3，Method A 加深度和对极损失的变体）2026-12-22 开始运行，一览见 `FINAL_EXPERIMENT_OVERVIEW.md` | WP4 v4 代码包 | 试点（种子 k3 到 k5）；完整实验约 880 到 900 次训练，到 2026-12-23 已打分 246 个：最强档的 Frozen 和 Method B、ORB-SLAM3、Method A（不加和加深度、对极损失） |

主要数字和每个结果的局限见英文 README 的 [Results at a glance](README.md#results-at-a-glance) 和各实验的 `docs/results.md`、`docs/discussion.md`。

## 仓库结构

```
pub-vamr/
├── README.md, README.zh.md
├── experiments/<name>/          每个子实验一个文件夹
├── report_wp4/                  报告 WP4 一节的图、画图脚本和图里用到的渲染
├── reports/、research_notes/    WP4 第四轮各个决定背后的文献调研和笔记
└── sites/
    ├── technical-site/          双语技术网站：index.html + assets/（已构建）、build.py、src/（中文译文、首页）
    ├── report-site/             一页通俗进度报告（中英）：index.html、dist/artifact.html（CSS/JS 内联）、build.py、src/、assets/
    └── wp4-report-site/         一页手写的中文页面，把 WP4 三轮讲成一个故事（index.html，KaTeX）
```

每个实验文件夹是跑实验时工作区的筛选副本，相对路径不变，所以文档和脚本里的路径仍然对得上：

```
experiments/<name>/
├── README.md                概览、文档列表、快速开始、状态
├── docs/                    结果文档 + figures/
├── scripts/、code/          实际运行的代码：环境、数据准备、扰动、运行封装、评测、报告、离线测试（WP4 各轮：code/ 里有版本化的代码包，各带 MANIFEST.sha256）
├── data/                    划分、视角列表、归一化、档位、锁文件、每个条件的清单和统计
├── outputs/                 每个 run 的记录（run_meta.json、status.json、eval/*.json、nerfstudio config.yml）、报告表、标定、清单
├── logs/env/                环境锁定（conda explicit、pip freeze）、JIT 记录、部署代码的哈希
├── logs/data/、logs/train/  数据检查、离线测试结果；每个 run 的汇总、loss / 显存 / Gaussian 数量 CSV
├── refine-logs/             冻结的实验计划、决策记录（DECISIONS.md，如有）、最终的诚实度审计；WP4 第二、三轮另有原始计划、代码改动和各步的表
└── analysis/                在本地从上述记录生成结果表和图的脚本
```

**没有放进来的**（太大，或复核结果用不到；留在 GPU 主机上）：训练好的 checkpoint 和点云、渲染出的测试/验证图像（图里用到的除外）、TensorBoard
事件文件、原始训练日志和逐迭代计时 CSV、原始数据集和每个条件生成的扰动图像 / 扰动后的 `transforms.json`（两者都可以用脚本重建；每个条件保留了
`CONDITION_MANIFEST.json`，里面有每个文件的 sha256），以及内部工作记录（进度日志、编排报告、审查对话）。

## 复现

命令和已验证的结果都写在英文 README 里，这里只列要点：

- **不用 GPU**（最近一次 2026-12-20 在本仓库上实测）：用每个 run 的记录重新打分 WP2 v2 fr3 验证集，6 张报告表和冻结版本逐字节相同；Replica room0
  合并网格测试集 7 个文件逐字节相同；WP4 分析（224 个 run、17 个格子）`cells.csv`、`winners.csv`、`report.md` 逐字节相同；WP2 v2 的 16 张图、Replica
  的 22 张图、WP4 第一轮 13 张、第二轮 8 张、第三轮 9 张图重新生成后与 `docs/figures/` 逐字节相同（WP2 v2 和 Replica 的渲染拼图 `fig_renders_*`
  需要 checkpoint 渲染，不在仓库里）。7 个 WP4 代码包都通过 `sha256sum -c MANIFEST.sha256`。两个需要构建的网站都能重新构建，内置检查全部通过。
- **WP4 第四轮**（2026-12-24 实测，不用 GPU）：`experiments/wp4-v4-pilot/code/checks/check_collected_v23.py` 用每个 run 的记录把完整实验的结果表重新算一遍，
  335 条全部一致；`report_wp4/figures/` 里的两个脚本重画报告的图，和存着的文件逐字节相同。
- **用 GPU**：硬件为一块 RTX 4060 Ti 16 GB（WP2 v2 和 Replica 另用了另一台主机的两块 RTX 4090）；conda 环境的精确版本在 `logs/env/`；数据由脚本下载并校验
  sha256；脚本里写死了我们主机上的工作区路径（见英文 README 的表），换机器前要改。

## 第三方代码和数据

3DGS 官方代码有自己的许可（仅限非商业研究）；nerfstudio 和 gsplat 为 Apache-2.0；本仓库不包含也没有修改它们的任何文件。TUM RGB-D（Sturm 等，IROS 2012，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）、Tanks and Temples、Replica
按各自条款使用。数据集本身不在仓库里，只有派生的元数据（划分、视角列表、哈希、统计）、WP4 第四轮的位姿图要读的训练帧深度图（TUM；fr1/desk 的做过去畸变），以及图里用到的少量图像。
