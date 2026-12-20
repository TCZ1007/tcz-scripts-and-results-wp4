# WP4 第一轮：结果（validation，tool）

2026-12-13 的状态。本文是 `实验计划.md` 中 WP4 第一轮的结果，在 tool 上跑。每个 run 在 WP2 v2 的退化上训练一种修正方法，或重新打分一个 WP2 的 run。只跑了 WP2 临界点附近的档位。

分析用的规则在看到任何结果之前就定了。`analyze.py` 开头的判定数字没有改：
- `MIN_ADV` = 0.2 dB；
- `SIDE` = −0.1 dB；
- `COLLAPSE` = 1.0 dB；
- `ATE_MARGIN` = 0.2 cm；
- `N_BOOT` = 2000。

所有数字都是 validation 视角上的；test 视角没有打开。时间一律 CET。

**主分数：localw PSNR。** 主报告是 `outputs/report_v2_localw/`：k0 + k1，224 个 run，判定 17 个格子。`outputs/report_v2/` 是同一批 run 用 analyze.py 默认的 local 分数判定的结果，本文把它作为副分数。`outputs/report_v1_localw/` 只有 k0（116 个 run），只在 §2.3 里用来说明加第二个 seed 后哪些判定变了。

## 1. run 集合和分数

主队列（s04）从 2026-12-12 14:25 跑到 2026-12-13 16:34，中间用户暂停 17:16–19:03（`refine-logs/orchestration/s04_report.md`）。在它之前，s03 跑了阶段 A 对照和 B0 的 clean 重新打分（第一个结果 2026-12-12 12:45，`refine-logs/orchestration/s03_report.md`）。
- **run：** 共 240 个，全部 ok，没有重试。其中 120 个训练（阶段 A 4、C1 34、C2 26、D 56），120 个 WP2 run 的重新打分（B0 72、B1 48）。
- **报告 v2：** 224 个 run。去掉了 4 个阶段 A 的对照重训（这些键用 WP2 自己的 run），以及 WP2 clean 上 k2–k4 的 seed 波动 run（12 个）。
- **seed：** noise L5 和 stride L2 只跑了 k0，其他格子都有两个 seed。

| 方法 | 学什么 | 角色 |
|---|---|---|
| fixed | 不学（WP2 的 run，重新打分） | 基线 |
| so3 | 每帧位姿，学习率 1e-4（WP2 的 run，重新打分） | WP2 的位姿优化组 |
| so3hi | 每帧位姿，学习率 1e-3 | 消融 |
| exp | 每帧线性曝光增益（`exp_linear`） | 消融 |
| so3hi+exp | so3hi + exp（`so3hi_exp_linear`） | **主方法** |
| so3hi+exp+blur | 主方法 + 运动模糊模型（`so3hi_exp_blur`） | 消融 |

分数按计划（§5）和 `analyze.py` 的定义：
- **localw：** 留出视角的位姿用前后约 5 个训练帧的修正量配准。
- **local：** 同上，但只用 2 个相邻帧。
- **tto：** 在留出图上做测试时位姿优化，是上限，不参与任何判定。只优化位姿（Adam 200 步，学习率 1e-3，从 aligned 位姿开始，地图固定）；曝光增益固定为从训练帧插值得到的值。实验设置的分数表写的是"位姿（和增益）"；冻结的评测器（`robust3dgs/wp2/evaluate.py`，和 va 代码包逐字节相同）只优化位姿。
- **aligned：** WP2 用的协议，留着和 WP2 对比。
- **LPIPS：** 越低越好。
- **ATE：** 修正后的训练位姿和真值比，只算平移，单位 cm（`../WP4_formal_20261211/实验设置.md` 的分数表）。

表格怎么读：
- "相对 fixed 的增益" = 方法 − fixed：按留出视角配对，先对 seed 平均，再对两个场景平均（fr1/desk、fr3/long_office_household）。
- "比自己 clean 低多少" = 方法自己 clean 的分数减去它在该档位的分数。

## 2. 每种退化 × 档位的胜者（localw）

**规则（`analyze.py`）。** 方法 A 赢方法 B 需要同时满足三条：
- A 领先 ≥ 0.2 dB；
- 在每个（场景, seed）上都领先；
- 两个场景都领先。

最好的方法赢不了的所有方法都和它算平局。平局取参数最少的方法，顺序是 fixed、exp、so3、so3hi、so3hi+exp、so3hi+exp+blur。

`analyze.py` 的具体做法：只在格子里所有方法都有的（场景, seed）上比较；"每个（场景, seed）上都领先"指每一对上 A − B 的视角平均为正；参数一样多的方法（so3 和 so3hi）按上面的顺序。95% 区间是胜者 − fixed 平均值的 bootstrap（先在每个场景内重抽 seed，再在每个 seed 内重抽视角，`N_BOOT` 次）；判定本身不用它。

**表格的列。**
- "平局方法" = 平局的集合。
- "胜者 > fixed 的（场景, seed）" 数出胜者高于 fixed 的组数。
- 后面两列是这四组各自的差值。
- 最后两列是 local 分数下的胜者和增益（`report_v2/winners.csv`）。

来源：`report_v2_localw/winners.csv`（胜者、增益、95% bootstrap 区间、备注）和 `cells.csv`（每组的差值）。

<!-- check:winners -->
| 格子 | 胜者 | 相对 fixed 的增益（dB） | 95% 区间 | 平局方法 | 胜者 > fixed 的（场景, seed） | fr1 k0 / k1 | fr3 k0 / k1 | local 胜者 | local 增益（dB） |
|---|---|---|---|---|---|---|---|---|---|
| clean | so3hi+exp | +1.09 | 0.86 – 1.33 | — | 4/4 | +1.23 / +1.23 | +0.90 / +0.99 | so3 | +0.61 |
| pose_rot L3 | so3hi | +1.56 | 1.30 – 1.81 | so3hi, so3hi+exp | 4/4 | +1.99 / +2.06 | +1.03 / +1.16 | so3hi | +1.81 |
| pose_rot L4 | so3hi+exp | +5.18 | 4.76 – 5.59 | — | 4/4 | +5.79 / +5.81 | +4.47 / +4.67 | so3hi+exp | +5.72 |
| pose_rot L5 | so3hi+exp | +7.74 | 7.27 – 8.22 | — | 4/4 | +7.24 / +7.06 | +8.41 / +8.26 | so3hi+exp | +8.03 |
| pose_trans L3 | so3hi | +1.22 | 0.98 – 1.48 | so3hi, so3hi+exp | 4/4 | +1.32 / +1.24 | +1.24 / +1.09 | so3 | +1.32 |
| pose_trans L4 | so3 | +3.60 | 3.19 – 4.03 | so3, so3hi, so3hi+exp | 4/4 | +3.08 / +3.40 | +3.98 / +3.95 | so3 | +4.10 |
| pose_trans L5 | so3hi+exp | +8.19 | 7.73 – 8.63 | — | 4/4 | +8.30 / +8.17 | +8.08 / +8.21 | so3hi+exp | +8.39 |
| drift_scale L3 | so3hi+exp | +1.08 | 0.86 – 1.33 | — | 4/4 | +1.25 / +1.24 | +1.01 / +0.82 | so3hi+exp | +0.80 |
| drift_scale L4 | so3hi+exp | +1.01 | 0.80 – 1.22 | — | 4/4 | +1.30 / +1.26 | +0.72 / +0.77 | so3 | +0.54 |
| drift_yaw L3 | so3 | +0.79 | 0.54 – 1.02 | so3, so3hi+exp | 4/4 | +1.10 / +1.01 | +0.39 / +0.64 | so3 | +0.53 |
| drift_yaw L4 | so3hi+exp | +1.42 | 1.18 – 1.68 | — | 4/4 | +1.72 / +1.66 | +1.26 / +1.05 | so3hi+exp | +1.15 |
| blur L5 | so3hi+exp | +1.04 | 0.85 – 1.24 | — | 4/4 | +1.26 / +1.24 | +0.79 / +0.86 | so3hi+exp | +0.79 |
| blur L6 | so3hi+exp | +0.94 | 0.76 – 1.11 | so3hi+exp, so3hi+exp+blur | 4/4 | +1.09 / +1.11 | +0.79 / +0.76 | so3hi+exp | +0.73 |
| exposure L4 | so3hi+exp | +1.90 | 1.61 – 2.22 | — | 4/4 | +1.97 / +2.01 | +2.00 / +1.61 | so3hi+exp | +1.62 |
| exposure L5 | so3hi+exp | +4.24 | 3.72 – 4.78 | — | 4/4 | +3.50 / +3.70 | +5.20 / +4.55 | so3hi+exp | +3.95 |
| noise L5 | so3hi+exp | +1.41 | 1.16 – 1.66 | — | 2/2 | +1.45 | +1.38 | so3hi+exp | +1.23 |
| stride L2 | so3hi+exp | +0.67 | 0.40 – 0.92 | — | 2/2 | +0.40 | +0.94 | so3hi+exp | +1.24 |

**表里看到的。**
- **每个胜者在每个（场景, seed）上都高于 fixed。** 两个 seed 的格子是 4/4；noise L5 和 stride L2 只有一个 seed，是 2/2。
- **主方法 so3hi+exp 在 17 个格子里有 12 个明确胜出**，包括 clean（`report_v2_localw/report.md` 里加粗的格子）。在全部 17 个格子里它也是平均分最高的方法（`winners.csv` 的 `best` 列）。
- **另外 5 个格子是平局：** pose_rot L3、pose_trans L3、pose_trans L4、drift_yaw L3、blur L6。每个格子的胜者都是平局里参数最少的方法：so3hi、so3 或 so3hi+exp。
- **pose_trans L3。** 平局的胜者是 so3hi。主方法在这里赢 so3：+0.21 dB，四组都为正。但它赢不了 so3hi，所以 so3 不在平局里，尽管 so3hi − so3 只有 +0.01 dB（§2.1）。

<!-- fig:fig_winners -->
![每个格子的胜者和它相对 fixed 的 localw 增益](figures/fig_winners.png)

**图 `fig_winners`。** 每个格子的胜者（`report_v2_localw/winners.csv`）和它相对 fixed 的 localw 增益。条：增益，先对 seed、再对场景平均；颜色是胜者；横线是 95% bootstrap 区间。点：每个（场景, seed）上胜者减 fixed；圆 fr1，方 fr3，实心 k0，空心 k1。斜线条是 5 个平局：条画的是平局里最简单的方法，标签给出平局集合，空心菱形标出平均分最高的 so3hi+exp（只在条画的不是它时）。虚线框：noise L5 和 stride L2，各只有一个 seed（k0）。
<!-- /fig -->

### 2.1 差距 < 0.3 dB 的方法对，以及阶段 E

下表列出 localw 下两个 seed 平均后差距小于 0.3 dB 的所有方法对，共 **22 对**。每个差值是 A − B 的场景平均。来源：`refine-logs/orchestration/s04_stageE_candidates_report_v2.csv`，并从 `report_v2_localw/cells.csv` 重新算过。

<!-- check:ties -->
| 格子 | A | B | A − B k0 | A − B k1 | 平均 | 胜者 / 最高分 | 规则（§2） |
|---|---|---|---|---|---|---|---|
| blur L5 | so3hi+exp+blur | so3hi+exp | -0.263 | -0.268 | -0.266 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| blur L6 | so3hi+exp+blur | so3hi+exp | +0.003 | -0.054 | -0.026 | so3hi+exp / so3hi+exp | 平局 |
| clean | exp | fixed | +0.232 | +0.330 | +0.281 | so3hi+exp / so3hi+exp | 不直接比较 |
| clean | so3 | so3hi | +0.036 | +0.318 | +0.177 | so3hi+exp / so3hi+exp | 不直接比较 |
| clean | so3 | so3hi+exp+blur | +0.239 | +0.196 | +0.218 | so3hi+exp / so3hi+exp | 不直接比较 |
| clean | so3 | so3hi+exp | -0.216 | -0.221 | -0.218 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| clean | so3hi | so3hi+exp+blur | +0.204 | -0.122 | +0.041 | so3hi+exp / so3hi+exp | 不直接比较 |
| drift_scale L3 | so3 | so3hi+exp | -0.209 | -0.244 | -0.226 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| drift_scale L4 | so3 | so3hi+exp | -0.268 | -0.181 | -0.225 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| drift_yaw L3 | so3 | so3hi+exp | -0.295 | -0.086 | -0.191 | so3 / so3hi+exp | 平局 |
| drift_yaw L4 | so3 | so3hi+exp | -0.293 | -0.250 | -0.271 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| pose_rot L3 | so3 | so3hi | -0.171 | -0.035 | -0.103 | so3hi / so3hi+exp | 不直接比较 |
| pose_rot L3 | so3 | so3hi+exp | -0.367 | -0.227 | -0.297 | so3hi / so3hi+exp | 最高分方法胜 |
| pose_rot L3 | so3hi | so3hi+exp | -0.196 | -0.193 | -0.195 | so3hi / so3hi+exp | 平局 |
| pose_rot L4 | so3 | so3hi | +0.157 | -0.012 | +0.072 | so3hi+exp / so3hi+exp | 不直接比较 |
| pose_rot L4 | so3 | so3hi+exp | -0.247 | -0.293 | -0.270 | so3hi+exp / so3hi+exp | 最高分方法胜 |
| pose_trans L3 | so3 | so3hi | -0.005 | -0.013 | -0.009 | so3hi / so3hi+exp | 不直接比较 |
| pose_trans L3 | so3 | so3hi+exp | -0.246 | -0.169 | -0.208 | so3hi / so3hi+exp | 最高分方法胜 |
| pose_trans L3 | so3hi | so3hi+exp | -0.241 | -0.156 | -0.199 | so3hi / so3hi+exp | 平局 |
| pose_trans L4 | so3 | so3hi | -0.229 | +0.010 | -0.110 | so3 / so3hi+exp | 平局 |
| pose_trans L4 | so3 | so3hi+exp | -0.418 | -0.020 | -0.219 | so3 / so3hi+exp | 平局 |
| pose_trans L4 | so3hi | so3hi+exp | -0.189 | -0.030 | -0.109 | so3 / so3hi+exp | 平局 |

**这些方法对只是差距小，差距本身不决定胜负。** "规则"一列写的是 §2 的规则对每一对的判定。规则只拿平均分最高的方法和其他每个方法比。22 对里：
- **平局（7）：** 两个方法都在该格子的平局集合里，谁也没赢谁。§2 的 5 个平局格子就由这些方法对构成。
- **最高分方法胜（8）：** 按规则，平均分最高的方法赢了另一个方法（领先 ≥ 0.2 dB，且每个（场景, seed）都为正），尽管平均差距不到 0.3 dB。
- **不直接比较（7）：** 两个方法都不是平均分最高的，也不同时在平局集合里，规则不在它们之间判胜负。

这些都只有两个 seed 的依据。

**阶段 E 没有跑。** 阶段 E 是在这样的方法对决定结论的格子上补第三个重复（k2）。用户 2026-12-13 决定：先写结果，k2 和第二轮计划（`实验计划.md` §7）一起再定。所以本文中凡是依赖这 22 对的说法，都只有两个 seed 的依据。

<!-- fig:fig_ties -->
![差距 < 0.3 dB 的 22 对方法，k0 和 k1](figures/fig_ties.png)

**图 `fig_ties`。** 上表的 22 对。每行是 localw 上的 A − B，取两个场景的平均：实心圆 k0，空心方 k1，黑色短线是两者的平均。虚线：±0.2 dB（`MIN_ADV`）。点线：±0.3 dB，即这张表的列入范围。灰带：±0.1 和 ±0.15 dB，即同一个 seed 在两台机器上相差的大小（s03 对照，§10）。虚线只是参考：§2 的规则看两个 seed 的平均和每个（场景, seed）的符号，而且只拿平均分最高的方法和其他方法比（见表中"规则"一列）。
<!-- /fig -->

### 2.2 localw 和 local：3 个格子的胜者不同

两种分数在 17 个格子里有 3 个选出的胜者不同。这三个格子里，local 的胜者都是 so3（WP2 自己的位姿组），而且都在平局里。两种分数下平均分最高的都还是主方法。本文按计划（§5、§8）以 localw 为准。

<!-- check:localdiff -->
| 格子 | localw 胜者 | localw 平局方法 | localw 增益（dB） | local 胜者 | local 平局方法 | local 增益（dB） |
|---|---|---|---|---|---|---|
| clean | so3hi+exp | — | +1.09 | so3 | so3, so3hi+exp | +0.61 |
| pose_trans L3 | so3hi | so3hi, so3hi+exp | +1.22 | so3 | so3, so3hi, so3hi+exp | +1.32 |
| drift_scale L4 | so3hi+exp | — | +1.01 | so3 | so3, so3hi+exp | +0.54 |

### 2.3 v1（只有 k0）→ v2（k0 + k1）

加第二个 seed 后，17 个判定里有 3 个变了，另有一个格子只是平均分最高的方法变了（`report_v1_localw/winners.csv` → `report_v2_localw/winners.csv`）：
- **pose_trans L3 和 drift_yaw L3：** 主方法在一个 seed 下的明确胜出变成了平局。平局取较简单的方法，分别是 so3hi 和 so3。
- **pose_trans L4：** v1 里已经是 so3hi 和 so3hi+exp 的平局。v2 里 so3 也进了平局，所以胜者变成 so3。
- **blur L6（判定没有变）：** 胜者和平局都不变，只是平均分最高的方法从 so3hi+exp+blur 变成了 so3hi+exp。

drift_yaw L3 的轨迹标记还在，ATE 差从 +1.28 cm 变成 +0.74 cm。其他胜者和平局在 v1、v2 里都一样。

<!-- check:v1v2 -->
| 格子 | v1 胜者 | v1 最高分 | v1 平局方法 | v1 增益（dB） | v2 胜者 | v2 最高分 | v2 平局方法 | v2 增益（dB） |
|---|---|---|---|---|---|---|---|---|
| pose_trans L3 | so3hi+exp | so3hi+exp | — | +1.52 | so3hi | so3hi+exp | so3hi, so3hi+exp | +1.22 |
| pose_trans L4 | so3hi | so3hi+exp | so3hi, so3hi+exp | +3.76 | so3 | so3hi+exp | so3, so3hi, so3hi+exp | +3.60 |
| drift_yaw L3 | so3hi+exp | so3hi+exp | — | +1.04 | so3 | so3hi+exp | so3, so3hi+exp | +0.79 |
| blur L6 | so3hi+exp | so3hi+exp+blur | so3hi+exp, so3hi+exp+blur | +0.94 | so3hi+exp | so3hi+exp | so3hi+exp, so3hi+exp+blur | +0.94 |

## 3. 主分数之外的其他分数

方法行写的是相对 fixed 的差；fixed 行写的是 fixed 自己的绝对值（PSNR 单位 dB，LPIPS，ATE 单位 cm）。先对 seed 平均，再对场景平均，来源 `report_v2_localw/cells.csv`。LPIPS 和 ATE 的差为负，表示比 fixed 好。

<!-- check:scores -->
| 格子 | 方法 | localw | local | tto | aligned | LPIPS（localw） | ATE（cm） |
|---|---|---|---|---|---|---|---|
| clean | fixed（绝对值） | 22.82 | 22.82 | 25.01 | 22.82 | 0.194 | 0.00 |
| clean | exp | +0.28 | +0.28 | +0.39 | -1.62 | -0.007 | +0.00 |
| clean | so3 | +0.87 | +0.61 | +1.81 | -2.21 | -0.041 | +0.74 |
| clean | so3hi | +0.69 | +0.46 | +1.67 | -2.82 | -0.031 | +1.41 |
| clean | so3hi+exp | +1.09 | +0.81 | +2.17 | -3.78 | -0.039 | +1.41 |
| clean | so3hi+exp+blur | +0.65 | +0.35 | +1.78 | -4.09 | -0.039 | +1.37 |
| pose_rot L3 | fixed（绝对值） | 22.15 | 21.63 | 23.83 | 22.17 | 0.237 | 0.00 |
| pose_rot L3 | so3 | +1.46 | +1.73 | +2.89 | -1.67 | -0.083 | +0.74 |
| pose_rot L3 | so3hi | +1.56 | +1.81 | +2.93 | -2.27 | -0.076 | +1.44 |
| pose_rot L3 | so3hi+exp | +1.76 | +1.99 | +3.33 | -3.17 | -0.081 | +1.38 |
| pose_rot L4 | fixed（绝对值） | 18.66 | 17.85 | 19.52 | 18.66 | 0.374 | 0.00 |
| pose_rot L4 | so3 | +4.91 | +5.44 | +7.07 | +1.90 | -0.214 | +0.99 |
| pose_rot L4 | so3hi | +4.84 | +5.41 | +6.97 | +0.81 | -0.207 | +1.60 |
| pose_rot L4 | so3hi+exp | +5.18 | +5.72 | +7.53 | +0.11 | -0.216 | +1.59 |
| pose_rot L5 | fixed（绝对值） | 13.50 | 13.21 | 15.17 | 13.40 | 0.598 | 0.00 |
| pose_rot L5 | so3 | +2.85 | +3.04 | +2.98 | +1.39 | -0.156 | +3.91 |
| pose_rot L5 | so3hi | +7.25 | +7.58 | +7.47 | +1.46 | -0.330 | +5.11 |
| pose_rot L5 | so3hi+exp | +7.74 | +8.03 | +8.14 | +1.41 | -0.349 | +4.95 |
| pose_trans L3 | fixed（绝对值） | 22.47 | 22.10 | 24.29 | 22.30 | 0.218 | 0.54 |
| pose_trans L3 | so3 | +1.21 | +1.32 | +2.51 | -1.75 | -0.065 | +0.20 |
| pose_trans L3 | so3hi | +1.22 | +1.33 | +2.43 | -2.31 | -0.057 | +0.83 |
| pose_trans L3 | so3hi+exp | +1.42 | +1.51 | +2.84 | -3.21 | -0.063 | +0.81 |
| pose_trans L4 | fixed（绝对值） | 19.98 | 19.20 | 21.06 | 19.77 | 0.328 | 2.33 |
| pose_trans L4 | so3 | +3.60 | +4.10 | +5.68 | +0.66 | -0.171 | -1.52 |
| pose_trans L4 | so3hi | +3.71 | +4.22 | +5.67 | +0.31 | -0.166 | -0.84 |
| pose_trans L4 | so3hi+exp | +3.82 | +4.31 | +5.98 | -0.76 | -0.169 | -0.87 |
| pose_trans L5 | fixed（绝对值） | 15.13 | 14.59 | 16.38 | 15.07 | 0.533 | 10.01 |
| pose_trans L5 | so3 | +4.98 | +5.22 | +6.61 | +2.58 | -0.258 | -4.34 |
| pose_trans L5 | so3hi | +7.72 | +7.96 | +9.14 | +3.13 | -0.339 | -6.80 |
| pose_trans L5 | so3hi+exp | +8.19 | +8.39 | +9.74 | +2.66 | -0.358 | -7.19 |
| drift_scale L3 | fixed（绝对值） | 22.84 | 22.84 | 25.01 | 22.19 | 0.194 | 0.43 |
| drift_scale L3 | so3 | +0.85 | +0.59 | +1.78 | -1.67 | -0.041 | +0.43 |
| drift_scale L3 | so3hi+exp | +1.08 | +0.80 | +2.18 | -3.34 | -0.039 | +1.24 |
| drift_scale L4 | fixed（绝对值） | 22.90 | 22.88 | 25.01 | 18.54 | 0.192 | 1.89 |
| drift_scale L4 | so3 | +0.79 | +0.54 | +1.75 | -0.65 | -0.039 | +0.12 |
| drift_scale L4 | so3hi+exp | +1.01 | +0.73 | +2.13 | -1.25 | -0.037 | +0.89 |
| drift_yaw L3 | fixed（绝对值） | 22.85 | 22.85 | 25.04 | 22.50 | 0.193 | 0.38 |
| drift_yaw L3 | so3 | +0.79 | +0.53 | +1.73 | -2.06 | -0.039 | +0.44 |
| drift_yaw L3 | so3hi+exp | +0.98 | +0.70 | +2.06 | -3.60 | -0.036 | +1.15 |
| drift_yaw L4 | fixed（绝对值） | 22.43 | 22.43 | 24.50 | 20.31 | 0.202 | 1.59 |
| drift_yaw L4 | so3 | +1.15 | +0.92 | +2.14 | -0.94 | -0.047 | -0.10 |
| drift_yaw L4 | so3hi+exp | +1.42 | +1.15 | +2.58 | -2.15 | -0.046 | +0.48 |
| blur L5 | fixed（绝对值） | 23.06 | 23.06 | 25.13 | 23.06 | 0.207 | 0.00 |
| blur L5 | so3hi+exp | +1.04 | +0.79 | +1.95 | -3.71 | -0.038 | +1.38 |
| blur L5 | so3hi+exp+blur | +0.77 | +0.52 | +2.03 | -4.10 | -0.053 | +1.36 |
| blur L6 | fixed（绝对值） | 23.04 | 23.04 | 24.87 | 23.04 | 0.229 | 0.00 |
| blur L6 | so3hi+exp | +0.94 | +0.73 | +1.58 | -3.54 | -0.034 | +1.34 |
| blur L6 | so3hi+exp+blur | +0.91 | +0.70 | +2.20 | -3.79 | -0.070 | +1.26 |
| exposure L4 | fixed（绝对值） | 21.99 | 21.99 | 23.74 | 21.99 | 0.205 | 0.00 |
| exposure L4 | exp | +1.04 | +1.04 | +1.62 | -0.81 | -0.017 | +0.00 |
| exposure L4 | so3hi+exp | +1.90 | +1.62 | +3.39 | -2.91 | -0.049 | +1.38 |
| exposure L5 | fixed（绝对值） | 19.46 | 19.46 | 20.56 | 19.46 | 0.256 | 0.00 |
| exposure L5 | exp | +3.48 | +3.48 | +4.53 | +1.72 | -0.066 | +0.00 |
| exposure L5 | so3hi+exp | +4.24 | +3.95 | +6.19 | -0.51 | -0.097 | +1.39 |
| noise L5 | fixed（绝对值） | 19.95 | 19.95 | 21.08 | 19.95 | 0.539 | 0.00 |
| noise L5 | so3hi+exp | +1.41 | +1.23 | +2.17 | -2.07 | -0.137 | +1.32 |
| stride L2 | fixed（绝对值） | 20.84 | 20.84 | 22.49 | 20.84 | 0.235 | 0.00 |
| stride L2 | so3hi+exp | +0.67 | +1.24 | +2.55 | -2.46 | -0.053 | +1.33 |

**怎么读。**
- **tto** 是带测试时位姿优化的上限。每种修正在 tto 下的增益都比 localw 下大。
- **clean 上 aligned 比 fixed 低。** 凡是学位姿或曝光的方法都比 fixed 低 1.62–4.09 dB，主方法低 3.78 dB。这和协议的预期一致（`实验计划.md` §6 clean 行），不能据此说方法变差。aligned 用真值位姿（加一个全局 SE(3) 对齐）和中性曝光来渲染，用不上方法学到的每帧修正（`../WP4_formal_20261211/实验设置.md` 的分数表）。aligned 只用来和 WP2 对比。
- **LPIPS 的方向在每个格子里都和 localw 一致：** 每种修正的 LPIPS 都比 fixed 低。

## 4. 崩、副作用、漂移

**崩**是指比自己 clean 低超过 1 dB（`COLLAPSE`）。每个方法第一个崩的档位见 §5 的临界点表。
- **窗口内崩的：** fixed 在 pose_rot、pose_trans、exposure 上（分别从 L4、L4、L5 起）；so3 在 pose_rot、pose_trans 上（L5）；so3hi 和主方法在 pose_rot 上（L5）；fixed 和主方法在 noise L5、stride L2 上。
- **不崩的：** so3hi 和主方法在 pose_trans 上到 L5 都不崩；exp 和主方法在 exposure 上到 L5 都不崩；所有方法在 drift 和 blur 上都不崩。

**副作用**是指在 clean 或方法不针对的退化上比 fixed 低超过 0.1 dB（`SIDE`）。结果：本轮测过的 clean 和非目标格子里**没有**（`report_v2_localw/report.md` 的 "Side effects" 一节写 "none"）。每个方法在非目标格子上的最低增益：

<!-- check:side -->
| 方法 | 非目标格子数 | 相对 fixed 的最低 localw 增益（dB） | 位置 |
|---|---|---|---|
| exp | 1 | +0.28 | clean |
| so3 | 1 | +0.87 | clean |
| so3hi | 1 | +0.69 | clean |
| so3hi+exp | 5 | +0.67 | stride L2 |
| so3hi+exp+blur | 1 | +0.65 | clean |

**漂移。** 胜者的 ATE 比 fixed 差超过 0.2 cm（`ATE_MARGIN`）时标记；`analyze.py` 取各（场景, seed）里最大的差。四个漂移格子都有"地图更好、轨迹更差"的标记（`report_v2_localw/report.md` 的 Notes）。
- **fixed：** 它不修正位姿，所以它的 ATE 就是带漂移的训练位姿和真值的差。它的 ATE 和 aligned 损失都随档位变大。
- **主方法：** 在这四个格子里没有降低 ATE。四个格子里它的平均 ATE 都比 fixed 高；它在 localw 上比自己 clean 的损失都不超过 0.08 dB。

<!-- check:drift -->
| 格子 | 胜者 | ATE fixed（cm） | ATE so3（cm） | ATE so3hi+exp（cm） | 胜者 − fixed，各（场景, seed）中最大（cm） | 标记 | 比自己 clean 的 aligned 损失：fixed / so3 / so3hi+exp（dB） |
|---|---|---|---|---|---|---|---|
| drift_scale L3 | so3hi+exp | 0.43 | 0.86 | 1.67 | +1.68 | 地图更好、轨迹更差 | 0.63 / 0.08 / 0.18 |
| drift_scale L4 | so3hi+exp | 1.89 | 2.01 | 2.79 | +1.53 | 地图更好、轨迹更差 | 4.28 / 2.72 / 1.74 |
| drift_yaw L3 | so3 | 0.38 | 0.82 | 1.53 | +0.74 | 地图更好、轨迹更差 | 0.32 / 0.17 / 0.14 |
| drift_yaw L4 | so3hi+exp | 1.59 | 1.49 | 2.07 | +0.54 | 地图更好、轨迹更差 | 2.51 / 1.24 / 0.87 |

<!-- fig:fig_drift -->
![漂移格子：localw 增益对 ATE 变化](figures/fig_drift.png)

**图 `fig_drift`。** 四个漂移格子里地图和轨迹的对比，so3 和 so3hi+exp。y：相对 fixed 的 localw 增益。x：ATE 减 fixed 的 ATE。小标记：每个（场景, seed）；圆 fr1，方 fr3，实心 k0，空心 k1。大标记：先对 seed、再对场景平均。虚线和灰色区域：比 fixed 的 ATE 高出 `ATE_MARGIN` = 0.2 cm 以上。所有点的增益都为正，so3hi+exp 的平均点在四个格子里都落在灰色区域：地图更好、轨迹更差（这是对平均点的描述）。§4 的标记是按胜者在各（场景, seed）里最大的差来定的，drift_yaw L3 的胜者是 so3。
<!-- /fig -->

## 5. 每个方法的临界点

临界点是第一个比方法自己 clean 低超过 1 dB 的档位（`实验计划.md` §5）。窗口只有 2–3 档，所以写成区间：
- "L4–L5" = L4 没崩、L5 崩了；
- "> L5" = 跑到的最后一档都没崩；
- "≤ L5" = 跑的第一档已经崩了。

来源：`report_v2_localw/report.md` 的临界点表，每档损失用 localw。

<!-- check:critical -->
| 退化 | 方法 | 比自己 clean 低多少（localw，dB） | 临界点 |
|---|---|---|---|
| pose_rot | fixed | L3 0.67, L4 4.16, L5 9.31 | L3–L4 |
| pose_rot | so3 | L3 0.08, L4 0.11, L5 7.33 | L4–L5 |
| pose_rot | so3hi | L3 -0.20, L4 0.00, L5 2.75 | L4–L5 |
| pose_rot | so3hi+exp | L3 0.00, L4 0.06, L5 2.66 | L4–L5 |
| pose_trans | fixed | L3 0.35, L4 2.84, L5 7.68 | L3–L4 |
| pose_trans | so3 | L3 0.01, L4 0.11, L5 3.57 | L4–L5 |
| pose_trans | so3hi | L3 -0.18, L4 -0.18, L5 0.65 | > L5 |
| pose_trans | so3hi+exp | L3 0.02, L4 0.11, L5 0.58 | > L5 |
| drift_scale | fixed | L3 -0.02, L4 -0.08 | > L4 |
| drift_scale | so3 | L3 -0.01, L4 0.00 | > L4 |
| drift_scale | so3hi+exp | L3 -0.02, L4 -0.00 | > L4 |
| drift_yaw | fixed | L3 -0.03, L4 0.39 | > L4 |
| drift_yaw | so3 | L3 0.05, L4 0.10 | > L4 |
| drift_yaw | so3hi+exp | L3 0.08, L4 0.05 | > L4 |
| blur | fixed | L5 -0.24, L6 -0.22 | > L6 |
| blur | so3hi+exp | L5 -0.19, L6 -0.08 | > L6 |
| blur | so3hi+exp+blur | L5 -0.36, L6 -0.49 | > L6 |
| exposure | fixed | L4 0.83, L5 3.36 | L4–L5 |
| exposure | exp | L4 0.07, L5 0.16 | > L5 |
| exposure | so3hi+exp | L4 0.02, L5 0.21 | > L5 |
| noise | fixed | L5 2.87 | ≤ L5 |
| noise | so3hi+exp | L5 2.54 | ≤ L5 |
| stride | fixed | L2 1.98 | ≤ L2 |
| stride | so3hi+exp | L2 2.39 | ≤ L2 |

WP2 里 fixed、so3 的 1 dB 点是 WP2 自己在全部 6 档上插值得到的（aligned 分数，判据 (b)）。来源：
- 1 dB 点：`../wp2-v2-degradations/refine-logs/EXPERIMENT_RESULTS.md` §4.1、§4.3（`实验计划.md` §1 里也有）；
- 已测档位的区间：`report_v2_localw/report.md` 临界点表里的 WP2 列，由 `analyze.py` 从 WP2 的 `levels.csv` 读出（只用粗档位）。

fr1 上 so3 的 pose_trans 两个来源对不上：插值的 1 dB 点（7.52 cm）刚好在 L5（7.46 cm）之上，粗档位的区间却是 L4–L5。`data/wp2_window_table.md` 里，so3 在 fr1 L5 的损失是 1.01 dB。

<!-- check:wp2crit -->
| 退化 | WP2 fixed 1 dB 点，fr1 / fr3 | fixed 区间，fr1 / fr3 | WP2 so3 1 dB 点，fr1 / fr3 | so3 区间，fr1 / fr3 | WP4 窗口 |
|---|---|---|---|---|---|
| pose_rot | 0.488° / 0.291° | L3–L4 / L3–L4 | 2.42° / 1.33° | L4–L5 / L4–L5 | L3–L5 |
| pose_trans | 0.638 cm / 0.746 cm | L3–L4 / L3–L4 | 7.52 cm / 3.91 cm | L4–L5 / L4–L5 | L3–L5 |
| drift_scale | 0.405 % / 0.297 % | L3–L4 / L3–L4 | 0.552 % / 0.487 % | L3–L4 / L3–L4 | L3–L4 |
| drift_yaw | 0.0509 °/m / 0.0413 °/m | L3–L4 / L3–L4 | 0.0837 °/m / 0.106 °/m | L3–L4 / L4–L5 | L3–L4 |
| blur | 到 0.032 s / 0.0321 s 都未超过 | > L6 / > L6 | — | — | L5–L6 |
| exposure | 0.464 EV / 0.368 EV | L4–L5 / L4–L5 | — | — | L4–L5 |
| noise | 17.9 DN / 15.9 DN | L4–L5 / L4–L5 | — | — | L5 |
| stride | 2.87 / 最小档已 > 1 dB | L1–L2 / ≤ L1 | — | — | L2 |

**临界点移到了哪里。**
- **pose_rot：** fixed 在 L3–L4，so3 在 L4–L5，都和 WP2 一样。so3hi 和主方法也在 L4–L5，区间没有移动。变的是 L5 掉多少：主方法 2.66 dB、so3hi 2.75 dB，而 so3 是 7.33 dB、fixed 是 9.31 dB。
- **pose_trans：** 主方法和 so3hi 把临界点推出了窗口（> L5；L5 的损失分别是 0.58 和 0.65 dB）。fixed 在 L3–L4，so3 在 L4–L5。
- **exposure：** exp 和主方法把它推出了窗口（> L5）。fixed 在 L4–L5。
- **drift：** 窗口内没有一个方法在 localw 上崩，fixed 也不崩。WP2 里漂移的临界点是按 aligned 分数算的，aligned 确实会掉（§4）。
- **noise、stride：** fixed 和主方法在唯一跑的那一档都崩了。这两种退化不是修正的对象。
- **blur：** 在测过的 L5–L6 上所有方法的 PSNR 都不掉，所以 blur 看 LPIPS（§6）。

<!-- fig:fig_loss_vs_clean -->
![比自己 clean 的损失，pose_rot](figures/fig_loss_vs_clean_pose_rot.png)
![比自己 clean 的损失，pose_trans](figures/fig_loss_vs_clean_pose_trans.png)
![比自己 clean 的损失，drift_scale](figures/fig_loss_vs_clean_drift_scale.png)
![比自己 clean 的损失，drift_yaw](figures/fig_loss_vs_clean_drift_yaw.png)
![比自己 clean 的损失，blur](figures/fig_loss_vs_clean_blur.png)
![比自己 clean 的损失，exposure](figures/fig_loss_vs_clean_exposure.png)
![比自己 clean 的损失，noise](figures/fig_loss_vs_clean_noise.png)
![比自己 clean 的损失，stride](figures/fig_loss_vs_clean_stride.png)

**图 `fig_loss_vs_clean_<kind>`**，每种退化一张（pose_rot、pose_trans、drift_scale、drift_yaw、blur、exposure、noise、stride）。每个方法比自己 clean 低多少（localw PSNR），按场景分开：左 fr1/desk，右 fr3/long_office_household，两个面板坐标轴相同。x：档位的物理量，对数刻度。小标记：每个 seed，即该场景 clean 的平均减这个 run（实心 k0，空心 k1），按方法在档位左右稍微错开，相同的值也能看见；线：场景平均，画在档位上。虚线：1 dB（`COLLAPSE`）。星：WP2 里 fixed（黑）和 so3（蓝）的 1 dB 点，由 WP2 用 aligned 分数在它自己的档位上插值（判据 (b)）。它们和 y 轴不是同一种分数，只标出 WP2 在哪里越过 1 dB；每个面板的框里写了数值。blur 上 WP2 的 fixed 到 L6 都没到 1 dB；stride 在 fr3 上最小档已经超过 1 dB。pose_trans 在 fr1 上，so3 的点（7.52 cm）刚好在 L5（7.46 cm）之上，但按粗档位算的区间是 L4–L5（so3 在 L5 的 aligned 损失 1.01 dB），见上文。noise 和 stride 只有 k0。
<!-- /fig -->

## 6. blur（LPIPS、最清晰的 1/3 视角）

按计划（§5 最后一条），blur 主要看 LPIPS 和"最清晰 1/3 val 图"那张表。

每个方法比自己 clean 差多少，LPIPS（local）和 localw PSNR 各一列。来源 `cells.csv`。

<!-- check:blurlpips -->
| 方法 | blur L5：LPIPS（local）比自己 clean 差 | blur L6 | blur L5：localw PSNR 损失（dB） | blur L6 |
|---|---|---|---|---|
| fixed | +0.013 | +0.035 | -0.24 | -0.22 |
| so3hi+exp | +0.014 | +0.040 | -0.19 | -0.08 |
| so3hi+exp+blur | -0.002 | +0.003 | -0.36 | -0.49 |

**带模糊模型减去主方法。** 来源：`report_v2_localw/report.md` 的 "Motion-blur model" 表。不管主分数是什么，`analyze.py` 都用 local 和 tto 算这张表。

<!-- check:blurmodel -->
| 类别 | 档位 | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean |  | -0.46 | +0.000 | -0.38 |
| blur | L5 | -0.28 | -0.015 | +0.08 |
| blur | L6 | -0.03 | -0.037 | +0.62 |

**只看最清晰的 1/3 留出图**，和 fixed 的差。来源：`report_v2_localw/report.md` 的 "Blur, sharpest third" 表。这些视角在看到任何结果之前就由 WP2 的划分和真值位姿定下：每个场景里相机速度最低的那三分之一留出视角（fr1 36 个里 12 个，fr3 31 个里 10 个；`analyze.py` 的 slow_views）。相机慢只是"真实运动模糊少"的代理，图像里的模糊本身没有测。所有方法都在同样的视角上打分。表里用 local 和 tto。

<!-- check:sharp -->
| 档位 | 方法 | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean | exp | +0.37 | -0.010 | +0.42 |
| clean | so3 | +1.10 | -0.041 | +2.03 |
| clean | so3hi | +0.70 | -0.028 | +1.85 |
| clean | so3hi+exp | +1.28 | -0.039 | +2.35 |
| clean | so3hi+exp+blur | +0.94 | -0.041 | +2.07 |
| blur L5 | so3hi+exp | +1.17 | -0.035 | +2.01 |
| blur L5 | so3hi+exp+blur | +1.07 | -0.052 | +2.24 |
| blur L6 | so3hi+exp | +1.03 | -0.031 | +1.60 |
| blur L6 | so3hi+exp+blur | +1.21 | -0.067 | +2.27 |

**说明什么。**
- **主方法在 blur L6：** PSNR 不比自己 clean 低；LPIPS 差 +0.040，L5 差 +0.014。
- **模糊模型收回了大部分 LPIPS 损失：** L6 −0.037，L5 −0.015；clean 上的差四舍五入后是 +0.000。
- **代价在 PSNR 上：** 带模糊模型减主方法，localw 在 L5 是 −0.27 dB、L6 是 −0.03 dB、clean 是 −0.44 dB（§2.1 的方法对）。这些是两个场景的平均；L6 上两个场景符号不同（fr1 +0.06 dB，fr3 −0.11 dB）。胜者规则看的是 PSNR，所以 blur L5 归主方法，blur L6 是平局。
- **最清晰 1/3 上，blur L6：** 模糊模型的平均 LPIPS 更低（相对 fixed −0.067，主方法 −0.031），平均 PSNR 也更高（+1.21 对 +1.03）。分场景看，两个场景的 LPIPS 都更低，但 PSNR 只在 fr1 更高（fr3：比主方法 −0.11 dB）。L5 上它在这些视角的 PSNR 比主方法低 0.11 dB。

<!-- fig:fig_blur -->
![blur：所有视角和最清晰 1/3 上的 LPIPS 和 PSNR](figures/fig_blur.png)

**图 `fig_blur`。** fixed、so3hi+exp、so3hi+exp+blur 在 clean、blur L5、blur L6 上。(a) 所有 held-out 视角上的 LPIPS（local）：每个（场景, seed），以及先对 seed、再对场景的平均（线）。(b) 所有视角上相对 fixed 的 localw PSNR 增益：条 = 平均，点 = （场景, seed）。(c)、(d) 最清晰的 1/3 held-out 视角（相机速度最低，§6）：local LPIPS 和 local PSNR 减 fixed，先对这些视角、再对 seed、再对场景平均（`report_v2_localw/report.md` 的 "Blur, sharpest third"）。按 seed 和场景平均，模糊模型在 L5、L6 上的 LPIPS 和自己 clean 相差不超过 0.003，在最清晰 1/3 上两档的 LPIPS 都更低。它相对 fixed 的平均 localw 增益在 clean、L5、L6 上都比主方法低；L6 上在 fr1 的两个 seed 里都比主方法高。
<!-- /fig -->

用 LPIPS 判 blur 的阈值还没有商定。`analyze.py` 的 `--blur-lpips` 选项没有用，所以不报告按 LPIPS 判出的胜者。

## 7. 位姿学习率（so3hi − so3）

来源：`report_v2_localw/report.md` 的 "Pose learning rate" 表。`analyze.py` 在这张表里标成 "local PSNR" 的那一列，实际用的是报告的主分数（`analyze.py`:346 用的是 `st`），所以在 localw 报告里就是 localw。so3hi、so3hi+exp、so3hi+exp+blur 的全部 104 个训练都带 `--optimizers.camera-opt.optimizer.lr 0.001`（`run_meta.json` 的 `argv`）；阶段 A 的 2 个 so3 重训没有这个选项（Nerfstudio 默认 1e-4）。

<!-- check:poselr -->
| 类别 | 档位 | PSNR，主分数 localw（report.md 里标为 "local PSNR"） | 95% | ATE so3 -> so3hi（cm） |
|---|---|---|---|---|
| clean |  | -0.18 | [-0.65, 0.02] | 0.74 -> 1.41 |
| pose_rot | L3 | +0.10 | [0.02, 0.25] | 0.74 -> 1.44 |
| pose_rot | L4 | -0.07 | [-0.27, 0.05] | 0.99 -> 1.60 |
| pose_rot | L5 | +4.40 | [3.96, 4.84] | 3.91 -> 5.11 |
| pose_trans | L3 | +0.01 | [-0.03, 0.05] | 0.74 -> 1.38 |
| pose_trans | L4 | +0.11 | [-0.03, 0.35] | 0.81 -> 1.49 |
| pose_trans | L5 | +2.74 | [2.12, 3.37] | 5.67 -> 3.22 |

按行平均看，so3hi（1e-3）只在窗口的最大一档上明显高于 so3（1e-4）：pose_rot L5 上 so3hi − so3 是 +4.40 dB，pose_trans L5 上是 +2.74 dB。在 L3–L4 和 clean 上，两者相差不超过 0.2 dB。so3hi 学到的轨迹 ATE 比 so3 高（学习率 1e-3 对 1e-4），只有 pose_trans L5 例外。so3 的 run 是 WP2 在 va 上训练的 checkpoint，so3hi 是在 tool 上训练的，所以这些差别不只归因于学习率（§10）。

## 8. 代价

每次训练的代价都在 tool 上测（RTX 4060 Ti 16 GB；WP4 队列一次只跑一个任务，见 §10）。
- **来源：** `run_meta.json` 给出 `train_wall_s` 和 `cost.peak_gpu_mem_{allocated,reserved}_mb`；`eval/val_record.json` 给出 `wall_s`（评测，含 tto）和 `n_gaussians`。
- **统计方式：** 每个方法对它全部的训练取平均（共 120 个训练），峰值显存取最大值。各方法训练的格子按计划各不相同（`实验计划.md` §2），所以平均值不是按格子配对的。
- **fixed 和 so3：** 它们的训练只有阶段 A 的对照，各 2 个；其他 run 都是重新打分的 WP2 checkpoint。
- **每帧参数数：** 由方法的开关得出，即每个训练帧多几个值：
  - 位姿 `SO3xR3`：6 个；
  - 线性曝光：1 个 log 增益（`model.py`:104）；
  - 每帧模糊模型：6 个运动量（`model.py`:126），另加 1 个全局曝光时间（`model.py`:124）。

  合计按 clean 训练集算：fr1 215 帧，fr3 186 帧。

<!-- check:cost -->
| 方法 | 训练数 | 训练 s 平均（最小–最大） | 评测 s 平均 | 训练 + 评测 min | 峰值 allocated MB | 峰值 reserved MB | 高斯数平均（k） | 每帧参数数 | 多出的参数，clean fr1 / fr3 |
|---|---|---|---|---|---|---|---|---|---|
| fixed | 2 | 534 (534–535) | 84 | 10.3 | 950 | 1278 | 238 | 0 | 0 / 0 |
| exp | 12 | 540 (521–553) | 86 | 10.4 | 949 | 1280 | 229 | 1 | 215 / 186 |
| so3 | 2 | 573 (570–576) | 84 | 11.0 | 960 | 1292 | 228 | 6 | 1290 / 1116 |
| so3hi | 28 | 540 (510–567) | 81 | 10.4 | 1148 | 1498 | 196 | 6 | 1290 / 1116 |
| so3hi+exp | 64 | 548 (522–586) | 82 | 10.5 | 1130 | 1482 | 189 | 7 | 1505 / 1302 |
| so3hi+exp+blur | 12 | 1053 (1021–1088) | 82 | 18.9 | 1183 | 1704 | 196 | 13 + 1 个全局 | 2796 / 2419 |

**模糊模型是贵的那部分。** 它的训练时间是主方法的 1.92 倍（1053 s 对 548 s），计划假设是 1.5 倍。这个比值拿全部 12 个模糊模型训练和主方法全部 64 个训练比，后者覆盖的格子更多；在相同的 12 个格子和 seed 上，主方法是 541 s，比值是 1.95 倍；峰值保留显存最高 1704 MB。

**主方法的代价和 fixed 差不多。** 每个 run 10.5 min，fixed 是 10.3 min；每帧多 7 个参数。它的平均高斯数更少：全部训练平均 189k，fixed 是 238k（fixed 只有阶段 A 的 clean 训练）。

重新打分一个 WP2 run 平均 83 s（72–112 s，共 120 个）。

<!-- fig:fig_cost -->
![每个方法的代价](figures/fig_cost.png)

**图 `fig_cost`。** tool 上每次训练的代价，来自 120 个训练的 run 文件；每个方法的 n 写在标签里（fixed 和 so3 只有阶段 A 的 2 个 clean run）。左：训练时间，平均值和最小–最大。模糊模型上的虚线是计划的假设（主方法的 1.5 倍），条是实测的 1.92 倍（全部模糊模型 run 对全部主方法 run）；在相同的格子和 seed 上是 1.95 倍（§8）。各方法训练的格子不同，条之间不是按格子配对的。中：峰值显存，取所有 run 的最大值（深色 reserved，浅色 allocated）。右：平均高斯数。模糊模型（斜线）和其他方法分开画。
<!-- /fig -->

## 9. 预期和结果对照（`实验计划.md` §6）

预期数字来自计划，计划又取自本地机器（RTX 5070 Ti，环境不同）。结果不一样时，只用计划表里"如果不一样"那一列已有的解释方向，不新编原因。

| 类别 | 预期（§6） | 结果（localw，v2） | 判断 |
|---|---|---|---|
| pose_rot | 主方法 L3、L4 在自己 clean 的 0.2 dB 以内；L5 掉 1.5–3.5 dB；临界点在 L4–L5 之间、更靠近 L5 | L3 0.00、L4 0.06、L5 2.66 dB；临界点 L4–L5 | **符合**。临界点在 L4–L5 里的哪个位置，从窗口读不出来 |
| pose_trans | L3–L5 都在 clean 的 0.5 dB 以内（本地 L5 −0.36）；临界点推过 L5 | L3 0.02、L4 0.11、L5 0.58 dB；临界点 > L5 | **部分符合**。临界点如预期推过了 L5，但 L5 超出 0.5 dB 的范围 0.08 dB。"如果不一样"那一列的情形（L5 掉很多：收敛范围比本地小）不适用，因为 L5 离 1 dB 还远 |
| drift | localw 几乎不掉（fixed 也一样）；aligned 和 ATE 随档位变差；主方法修不了 ATE | 主方法 localw 损失 ≤ 0.08 dB，fixed ≤ 0.39 dB。fixed 的 aligned 损失：scale 0.63 → 4.28、yaw 0.32 → 2.51 dB。fixed 的 ATE：0.43 → 1.89、0.38 → 1.59 cm。主方法的 ATE 在四个格子里都高于 fixed | **符合** |
| exposure | 主方法 L4、L5 ≈ clean（本地 L5 −0.11）；exp 也接近自己的 clean，但比主方法低约 0.9 dB | 主方法 L4 0.02、L5 0.21 dB；exp L4 0.07、L5 0.16 dB；主方法 − exp：+0.86（L4）、+0.76（L5）、+0.80 dB（clean） | **符合** |
| blur | L6：主方法 PSNR 不变、LPIPS 差约 0.05；加模糊模型后收回大部分；L5 收益小 | L6：localw 损失 −0.08 dB（不掉），LPIPS（local）+0.040；模糊模型 L6 −0.037、L5 −0.015、clean +0.000 | **符合**。LPIPS 的收益出现在加了模糊的档位上，clean 上没有，所以计划里"如果不一样"的情形（L5、L6、clean 上收益差不多）不适用。另外模糊模型会让 localw PSNR 变低（§6），计划 §6 没有涉及这一点 |
| noise、stride | 主方法不比 fixed 差（本地 noise L5 +1.3、stride L4 +1.4 dB） | noise L5 +1.41、stride L2 +0.67 dB（一个 seed，k0） | **符合**（一个 seed） |
| clean | 主方法 localw 比 fixed 高约 1 dB；aligned 低约 4 dB（协议） | localw +1.09 dB；aligned −3.78 dB | **符合** |

## 10. 局限

- **窗口。** 每种退化只跑了 1–3 档，所以临界点只能给出已测档位之间的区间。窗口外的行为（例如 pose L6、exposure L6）这一轮不知道（`实验计划.md` §9）。
- **两个 seed。** 赢的规则要求每个 seed 同号。只有 k0、k1，所以 5 个平局格子，以及 §2.1 里 22 个 < 0.3 dB 方法对的判定（7 对在平局集合里，8 对由规则判定，7 对不直接比较），都只有两个 seed 的依据。阶段 E（k2）没有跑（用户 2026-12-13 决定）。noise L5 和 stride L2 只有一个 seed。
- **两台机器。** 基线 fixed 和 so3 是 WP2 的 checkpoint：120 个里 113 个在 va 上训练，另外 7 个在 tool 上训练，全部在 tool 上重新打分。WP4 的方法都在 tool 上训练。
  - 阶段 A/B0 的对照 8/8 PASS（`refine-logs/orchestration/s03_report.md`）；重新打分和 WP2 逐视角相差 ≤ 3.8e-06 dB。
  - 但同一个 seed 在两台机器上训练，结果相差约 0.1–0.15 dB：fr3 fixed clean k0 在 tool 上（阶段 A 重训）是 23.514（aligned），WP2 自己的 k0 checkpoint 在 tool 上重新打分是 23.36（+0.15 dB；WP2 5 个 seed 的平均是 23.379）。
  - 这和 `SIDE`（0.1 dB）一样大，也接近 `MIN_ADV`（0.2 dB）。所以 WP4 方法和 fixed、so3 之间 0.3 dB 左右以下的差距（§2.1 里 clean、位姿、漂移的方法对）可能有一部分来自机器。≥ 1 dB 的增益远大于这些对照看到的机器差异，但对照没有直接测出机器对它们的影响。
- **一台机器、一张卡。** 所有训练都在 tool 的一张 RTX 4060 Ti 上依次跑，所以 §8 的时间只对这台机器成立；WP4 的队列用自己的 GPU 锁一次只跑一个任务，运行期间 tool 上没有安排别的 GPU 任务（`实验计划.md` §9）；这个锁本身挡不住 WP4 以外的程序。
- **只用 validation。** test 视角没有打开（`sealed/` 没动）。等方法和规则都定稿后，再对 test 单独评一次。
- **计划数字来自另一台机器。** §9 的预期值来自环境不同的本地机器，只作参考。
- **暂停。** 用户在 2026-12-12 17:16–19:03 暂停了队列，对结果没有影响：被打断的 run 恢复后从头重跑并且成功，没有 run 被计两次（`s04_report.md`）。
- **位姿学习率表的列名。** `report.md` 里那张表把 PSNR 列标成 "local"，实际用的是主分数（§7），只是标签的问题。

## 11. 文件

路径都在 tool `/home/ryan/ws/vamr/wp4/` 下；本地镜像在 `wp4-correction/remote-mirror/`。
- `outputs/report_v2_localw/{report.md,cells.csv,winners.csv}`：主报告。
- `outputs/report_v2/`：local，副分数。
- `outputs/report_v1_localw/`：只有 k0。
- `outputs/<scene>/runs/<run>/{run_meta.json,cost.json,eval/val_metrics.json,eval/val_record.json}`：120 个训练。
- `outputs/wp2_rescore/<scene>/<run>/eval/`：120 个重新打分。
- `outputs/formal_log.tsv`：每个 run 一行。
- `wp4-correction/scripts/s06_tables.py`：§3–§8 的派生表，输出 `refine-logs/orchestration/s06_tables.{json,md}`。
- `docs/figures/`：本文的图（本地也在 `wp4-correction/figures/`）；`figures/data/figure_numbers.json` 里有图中画出的每个数。由 `wp4-correction/scripts/make_figures.py` 生成，由 `wp4-correction/scripts/figure_asserts.py` 核对（`refine-logs/FIGURE_ASSERTS.json`，负对照在 `FIGURE_ASSERTS_negative.json`）。
- `wp4-correction/scripts/results_check.py`：本文和英文版的数字检查（`refine-logs/RESULTS_CHECK.json`，负对照在 `RESULTS_CHECK_negative.json`）。
