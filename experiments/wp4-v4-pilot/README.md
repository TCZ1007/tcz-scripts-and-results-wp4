# wp4-v4-pilot：WP4 第三轮之后的诊断（旋转修正、trust region）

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
