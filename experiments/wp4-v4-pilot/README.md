# wp4-v4-pilot：WP4 第四轮（位姿和曝光的修正）

**现状（2026-12-22 上午）**：方法已定，完整实验在跑。第一阶段（最强档）的 1a（Frozen 和 B）正在训练，1b 的准备已完成。
设计一览见 [`FINAL_EXPERIMENT_OVERVIEW.md`](FINAL_EXPERIMENT_OVERVIEW.md)。接手先读 [`HANDOFF.md`](HANDOFF.md) 第 0 节；
方法的实现说明见 [`README_METHODS.md`](README_METHODS.md)；规则和每一步的结果见
[`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md) 和 [`EXPERIMENTS.md`](EXPERIMENTS.md)。

**最终方法（Method B）**：
- 先判断输入位姿有没有逐帧抖动（输入和只用图像的解在相邻帧上的残差之比，平移、旋转分开）。
- 有抖动：用 RGB-D 的相对位姿边（SIFT + 深度 + RANSAC，再用重投影误差细化）解位姿图；拉向输入的先验拆成相机中心和朝向两项，
  判为干净的分量锁在输入，有抖动的分量用 SURE 选先验强度（**B3s**）。
- 没有抖动：用回环拟合旋转漂移和恒定的平移漂移率，超过门槛才修（**C1g**）。
- 抖动和漂移同时出现时只修抖动（两种同时修的尝试都没有通过，第 20.1、22.1 节）。
- 曝光：每帧学一个线性增益；评测视角的增益用重建地图在该视角的渲染亮度预测（渲染测光 **P**）。
- 方法内部任何一步都不读参考位姿。
- 代码：解算模式 `e1s`（`robust3dgs/v4p/solve_v4p.py`，从代码包 `wp4v4p_bundle_20261222j` 起没有变），配置 `e1s`
  （带曝光增益）。完整实验用的代码包见 [`README_METHODS.md`](README_METHODS.md) §6b。

**中期结果**（k4、k5，验证集，相对不修正的 PSNR 增益，fr1 / fr3）：旋转抖动 L5 +4.04 / +4.53 dB，平移抖动 L5
+3.26 / +4.08 dB，混合抖动 +2.38 / +2.86 dB，航向漂移 L4 +3.33 / +4.18 dB，平移漂移 L4 +0.71 / +1.54 dB，
曝光 L5 约 +0.97 / +2.28 dB。剩下的损失基本是 RGB-D 自身相对动捕参考的误差下限。最终数字以完整实验为准。

**完整实验**：一览（场景、种子、档位、33 种条件、配置、判定、顺序）见
[`FINAL_EXPERIMENT_OVERVIEW.md`](FINAL_EXPERIMENT_OVERVIEW.md)，规则是 [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md)
第 23 节。外部对照用 ORB-SLAM3（规则 23.13–23.15）：fr1 的 3 次运行里有 2 次在同一段跟丢约 2.9 s，训练帧覆盖 85.1 %
（缺的帧插值）；fr3 的 3 次都完整。记录在 [`outputs/ext_v23/`](outputs/ext_v23/README.md)。

---

## 最初的诊断计划（2026-12-20，第四轮开始时）

以下是第四轮开始时写的说明，保留作记录；当时的状态描述已过时。


只用 CPU、不训练的诊断。它读训练帧的真值位姿，所以只算诊断，不是方法的一部分。要验证什么、已有结果和决策规则见
**[PLAN.md](PLAN.md)**（2026-12-20，看结果之前写定）。

状态（2026-12-20）：数据已经按 PLAN.md 的方式 B 拉到本地，并核对过；诊断脚本 `scripts/s00_diag.py` **还没写**。

## 目录

| 路径 | 内容 |
|---|---|
| `PLAN.md` | 诊断计划：两个问题、本地已有结果、需要的数据、脚本要算的 6 项、决策规则 |
| `scripts/fetch_from_tool.sh`、`scripts/fetch_filter.txt` | 从 GPU 主机只读拉取 PLAN.md §3 的文件（rsync 过滤规则），再在主机和本地各算一次 sha256，一致才写清单 |
| `data/tool/` | 拉下来的文件，相对路径和主机根目录 `/data/vamr/wp4v3/` 相同（`data/…`、`outputs/…`） |
| `data/FILES.txt`、`data/MANIFEST.sha256` | 文件列表；主机上算的 sha256（本地 `cd data/tool && sha256sum -c ../MANIFEST.sha256` 全部通过） |
| `code/v3_pose_graph/` | 第三轮 Robust 用到的代码，从 `../wp4-v3-direct/code/wp4v3_bundle_20261216d` 原样拷贝（`MANIFEST.sha256` 是 bundle d 清单里的对应行，全部通过）：`proto.py`（常量）、`match_v3.py`（匹配缓存的格式）、`ransac.py`（每条边的 RANSAC + Kabsch）、`pose_graph.py`（位姿图）、`solve.py`（把它们串起来、写 `Y.npz` / `edges_solve.npz`） |
| `outputs/` | 诊断结果（空，等 `s00_diag.py`） |

用法：`PYTHONPATH=code/v3_pose_graph python -c "from robust3dgs.v3 import ransac, pose_graph"`（需要 numpy、scipy；
不需要 torch、nerfstudio）。

## 拉下来的数据（749 个文件，83 MB）

主机根目录是 `/data/vamr/wp4v3/`；`/home/ryan/ws/vamr/wp4v3/` 下的 `data`、`outputs` 是指向它的链接，两种写法指的是同一批文件。

**必需**（PLAN.md §3）

| `data/tool/` 下的路径 | 内容 |
|---|---|
| `outputs/match_cache_v3/c2692fe9…/`（fr1）、`…/ed850675…/`（fr3） | `matches.npz`（每对帧 `i_j`：`uvi_`、`uvj_` 像素坐标，`di_`、`dj_` 两端深度，`m_` 帧内索引，`cand_` 候选、`samp_` 抽样下标，`ratio_`）、`meta.json` |
| `data/pkg/<场景>/<场景>_clean/train/` | `X.npz`（`X` 输入位姿、`names`、`timestamps`）、`transforms.json`（内参）、`PKG_MANIFEST.json`、`norm_cell.json` |
| `data/pkg/<场景>/<场景>_clean/score/` | `heldout.npz`（`G_train` / `G_val` / `G_test` 真值位姿和帧名）、`score_pkg.json` |
| `outputs/<场景>/traj/<场景>_clean_k{3,4,5}_robust/` | `Y.npz`（Robust 轨迹）、`edges_solve.npz`（`pairs`、`accepted`、`reason`、`Z`、匹配和内点数；fr1 631 条边，fr3 544 条）、`edge_summary.json`、`solve_record.json`、`components.json`、`psolve_meta.json`、`cost.json`、`eval_v3/{traj_metrics,edges}.json` |
| `data/pkg/<场景>/frames_train/` | `depth/*.png`（fr1 215 张，fr3 186 张，和训练帧数一致）、`POOL_MANIFEST.json` |

**可选**（也拉了，都很小）

- `outputs/<场景>/runs/<场景>_clean_k{3,4,5}_nf/delivery/cameras_final.npz`：NF 训练结束时的相机。
- 有位姿误差的输入：Rotation L5（fr1 `pose_rot_7p34deg`，fr3 `pose_rot_4p44deg`）、Translation L5（fr1 `pose_trans_7p46cm`，
  fr3 `pose_trans_12p6cm`）、Mixed（`pose_rot_2deg__pose_trans_3cm`），种子 k3–k5，每个都有 `data/pkg/…/train/`、`score/` 和对应的
  `outputs/…/traj/…_robust/`。

**没拉**：点云 `*.ply`、沙箱访问日志 `access/`、checkpoint、RGB 图像、渲染结果（PLAN.md §3 说明不需要）。

**已核对**：主机和本地 sha256 全部一致；拉下来的 48 个 `eval_v3/*.json` 和仓库里 `../wp4-v3-direct/outputs/` 的副本逐字节相同；
所有 npz 都能读，形状见上表。

重新拉取：`bash scripts/fetch_from_tool.sh`（在本文件夹下运行；主机名和根目录可用 `HOST=`、`ROOT=` 改）。
