# wp4-v4-pilot：WP4 第四轮（位姿和曝光的修正）

**现状（2026-12-24）**：方法已定，完整实验在跑。第一阶段（最强档）的 1a（Frozen 和 B）已全部训练、打分；1b 的外部对照
ORB-SLAM3、Method A（H）、H+Depth+E、H+Depth、Frozen+Depth、H+E 和 Robust 已训完并打分，正在训组合条件。12-24 上午起剩下的训练换了顺序（规则 23.27）：报告正文要用的先训（组合条件、曝光、L3 和 L4），
只进附录的后训（消融、展示格子、Method A 的变体）。全部训练预计 12 月 28 日前后结束，测试集最后只评一次。从 2026-12-22 23:36 起由无人值守的编排
（`code/run_final_orchestrator.sh`）接管后面的打分、准备和队列。
**结果和数据**：结果表是 [`outputs/final_v23/final_v23.md`](outputs/final_v23/final_v23.md)，每个 run 的分数、位姿、设置和检查记录在同一个文件夹
（[说明](outputs/final_v23/README.md)）；`python code/checks/check_collected_v23.py` 不用 GPU 就能从这些记录把整张表重新算一遍。报告里的图、画图脚本和用到的渲染在
[`report_wp4/`](../../report_wp4/README.md)。
设计一览见 [`FINAL_EXPERIMENT_OVERVIEW.md`](FINAL_EXPERIMENT_OVERVIEW.md)。接手先读 [`HANDOFF.md`](HANDOFF.md) 第 0 节；
方法的实现说明见 [`README_METHODS.md`](README_METHODS.md)；规则和每一步的结果见
[`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md) 和 [`EXPERIMENTS.md`](EXPERIMENTS.md)。

**最终方法（Method B）**：
- 先算出修正，再用它没用过的回环检查：抖动的修正要让回环的中位偏差小 25 % 以上（平移、旋转分开判断），漂移的修正每次留出十分之一的时间段，要小 15 % 以上；
  达不到、或者回环少于 10 条，就原样返回输入（[`scripts/heldout_decide.py`](scripts/heldout_decide.py)，规则 23.24、23.25）。2026-12-23 18:14 之前用的是在 desk 和 office 上定的固定阈值。
- 有抖动：用 RGB-D 的相对位姿边（SIFT + 深度 + RANSAC，再用重投影误差细化）解位姿图；拉向输入的先验拆成相机中心和朝向两项，
  判为干净的分量锁在输入，有抖动的分量用 SURE 选先验强度（**B3s**）。
- 没有抖动：用回环拟合旋转漂移和恒定的平移漂移率（**C1g**）。
- 抖动和漂移同时出现时只修抖动（两种同时修的尝试都没有通过，第 20.1、22.1 节）。
- 曝光：每帧学一个线性增益；评测视角的增益用重建地图在该视角的渲染亮度预测（渲染测光 **P**）。
- 方法内部任何一步都不读参考位姿。
- 代码：解算模式 `e1h`（`robust3dgs/v4p/solve_v4p.py`、`heldout_decide.py`，代码包 `wp4v4p_bundle_20261223s`），配置 `e1h`
  （带曝光增益）。完整实验用的代码包见 [`README_METHODS.md`](README_METHODS.md) §6b。

**完整实验 1a 的中期结果**（验证集；带曝光增益的配置用渲染测光 P，按规则 23.19 修正后；k4、k5、k6 三个种子的中位数，
fr1 / fr3，单位 dB；完整表 [`outputs/final_v23/final_v23.md`](outputs/final_v23/final_v23.md)）：

| 条件 | Frozen 比 Clean 低 | B 比 Frozen 高 | B 离 Clean 还差 | 判定（23.7） |
|---|---|---|---|---|
| 旋转抖动 L5 | −9.74 / −9.40 | +3.69 / +4.64 | −6.04 / −4.29 | 成立，k6 同向 |
| 平移抖动 L5 | −7.14 / −8.47 | +3.23 / +4.16 | −3.91 / −4.58 | 成立，k6 同向 |
| 混合抖动 L5 | −10.77 / −10.17 | +4.44 / +4.35 | −6.33 / −6.04 | 成立，k6 同向 |
| 航向漂移 L4 | −3.71 / −5.42 | +3.40 / +4.40 | −0.29 / −0.99 | 成立，k6 同向 |
| 航向漂移 L5 | −8.93 / −9.85 | +8.70 / +8.50 | −0.23 / −1.35 | 成立，k6 同向 |
| 平移漂移 L4 | −5.84 / −6.39 | +0.89 / 0.00 | −5.00 / −6.39 | 保持 |
| 平移漂移 L5 | −10.22 / −10.67 | +0.67 / +0.09 | −9.56 / −10.28 | 保持 |
| Clean、曝光 L5、模糊 L6 | – | 0（原样返回输入） | – | 保持 |

- 抖动：B 稳定多出 3.2–4.6 dB，离 Clean 还差 4–6 dB。航向漂移基本修回。平移漂移是随机游走，B 的漂移模型只有恒定的漂移率，
  最多修回 0.9 dB；fr3 的 L4 三个种子都查不出来，原样返回（fr3 的 L5 还被判成抖动）。
- 曝光：带增益加 P 比不带增益的 plain 高 +0.97 / +2.28 dB（目前只有 k4、k5；k6 的 plain 在 1c）。模糊 L6 比 Clean 还高
  +0.13 / +0.15 dB，记"不需要修正"。
- 与试点阶段（k4、k5，N 分数）基本一致；新种子 k6 在所有条件上方向都相同。
- **原来的固定阈值在新序列上的检验（规则 23.22，2026-12-23，只看轨迹，不训练；标准写于下载之前）**：它们是在 desk 和 office 上定的，Clean 的
  "原样返回"不能直接推广。在 9 条没用过的 TUM 序列上，准确位姿原样返回的只有 4 条；另外 4 条改动不超过 0.3 cm / 0.3°，fr2 dishes 改动 1.9 cm / 0.7°。
  强抖动（L5）81 / 81 次改善，航向漂移 L5 改善 18 / 27 次（其余先被判成抖动）。阈值没有因此调整。结果
  [`outputs/diagnostics/threshold_new_scenes.json`](outputs/diagnostics/threshold_new_scenes.json)，原因见规则 23.22。
- **不用固定阈值的判断（规则 23.24，2026-12-23，方法、序列和标准都写于下载之前，只检验一次）**：先算出修正，再看它没用过的回环是否明显更一致，是才接受，否则原样返回。
  在另外 9 条没参与设计的 TUM 序列上，准确位姿 9 / 9 条原样返回（其中 7 条有回环可以检查；固定阈值在同样 9 条上是 5 条）；有回环的 7 条上强抖动 63 / 63 次改善；
  航向漂移 L5 改善 15 / 27（固定阈值 12），没有变坏。代价：没有回环就不修，朝向误差 0.6° 以下的航向漂移查不出来。
  因此 Method B 从 2026-12-23 18:14 起改用这个判断（规则 23.25，用户决定，测试集打分之前）；上表里只有平移漂移 L4 因此改变（换之前是 +0.89 / +0.56 dB，成立）。结果 [`outputs/diagnostics/heldout_test.json`](outputs/diagnostics/heldout_test.json)，程序 [`scripts/heldout_decide.py`](scripts/heldout_decide.py)。
- **三项事后检验（2026-12-24，只算轨迹，不训练；标准写于计算之前，结果好坏都写进报告的附录）**：
  - **图像噪声和更少的帧（规则 23.28）**：强噪声（L5）下回环少 39 %，但准确位姿 6 / 6 原样返回，36 个判断里 34 个不变，修正后的误差最多多 0.24 cm、0.12°。
    只用每第四帧时，抖动和航向漂移仍然每次都减小，但修得差一些；准确位姿 5 / 6 原样返回，有一次朝向被改动 0.66°。逐行 [`outputs/diagnostics/noise_frames.jsonl`](outputs/diagnostics/noise_frames.jsonl)。
  - **真实 RGB-D 里程计的位姿（规则 23.29）：Method B 不适用。** 20 段录像里 17 段有足够的回环，里程计的误差中位数 60.9 cm、19.0°。Method B 在 9 段上改善、3 段上有一种误差变差，剩 22.9 cm、8.7°；
    SLAM 里常用的位姿图（相信相邻的输入位姿，用同样的测量）17 段全部改善，剩 9.8 cm、2.6°，每一段都比 Method B 准。恒定漂移率的模型跟不上真实里程计。
    反过来，准确的位姿 Method B 在 20 段上全部原样返回，那种位姿图会把相机移动 2.3 / 4.1 cm（desk / office）。逐行 [`outputs/diagnostics/real_odometry.jsonl`](outputs/diagnostics/real_odometry.jsonl)，程序 [`scripts/real_odometry.py`](scripts/real_odometry.py)。
  - **用 Method B 的判断来管这种位姿图（规则 23.30）：部分能用。** 准确的位姿 51 / 51 原样返回，里程计没有一段变差；但按原办法定的门槛（80 %）只接受了约一半，17 段里 9 段改善，剩 16.7 cm、5.5°。
    逐行 [`outputs/diagnostics/graph_check.jsonl`](outputs/diagnostics/graph_check.jsonl)，程序 [`scripts/graph_check.py`](scripts/graph_check.py)。
- **P 的修正（规则 23.19，事后）**：探针原来给 B、外部对照、Method A 等配置的训练视角测光时，用的是输入位姿 X，而不是模型训练用的
  位姿。改正后 B 比 Frozen 的中位数变化 0.00 到 +0.21 dB（航向漂移 L5 最大），没有任何判定改变；修正前的数保留在完整表的一节里。
  Frozen 的 P 仍逐位复现 8 / 8。

**外部对照 ORB-SLAM3 的中期结果**（同上，P 修正后）：

| 条件 | ORB-SLAM3 比 Frozen | B 比 ORB-SLAM3 | 判定（23.7） |
|---|---|---|---|
| Clean | −9.33 / −4.34 | +9.33 / +4.34 | 成立，k6 同向 |
| 旋转抖动 L5 | +0.41 / +4.87 | +3.28 / −0.14 | 保持 |
| 平移抖动 L5 | −2.12 / +3.47 | +5.36 / +0.69 | 保持，k6 不同向 |
| 混合抖动 L5 | +1.35 / +4.91 | +2.83 / −1.13 | 未定 |
| 航向漂移 L4 | −5.04 / −0.71 | +8.42 / +5.16 | 成立，k6 同向 |
| 平移漂移 L4 | −4.43 / +0.57 | +4.56 / −0.57 | 未定 |

- ORB-SLAM3 不读输入位姿，只靠图像和深度重建轨迹，再用一次刚体拟合放进输入位姿的坐标系，所以 Clean 上反而丢掉了本来准确的
  输入；fr3 上它的轨迹好（约 1 cm、0.6°），在 L5 抖动上与 B 相当，fr1 上它两次跟丢，明显差。

**Method A（H，nerfstudio 的相机优化）的中期结果**（同上）：

| 条件 | A 比 Frozen | B 比 A | 判定（23.7） | 训练位姿误差 A / B（中心 cm、旋转 °，fr1；fr3） |
|---|---|---|---|---|
| Clean | −5.96 / −5.51 | +5.96 / +5.51 | 成立，k6 同向 | 2.01、0.80 / 0.00、0.01；2.27、0.44 / 0.00、0.01 |
| 旋转抖动 L5 | +0.41 / +1.96 | +3.27 / +3.53 | 成立，k6 同向 | 5.90、2.78 / 0.00、1.44；5.28、1.50 / 0.00、0.73 |
| 平移抖动 L5 | −0.66 / +0.84 | +3.85 / +3.20 | 成立，k6 同向 | 3.40、1.10 / 1.86、0.01；5.54、0.86 / 2.56、0.01 |
| 混合抖动 L5 | +1.38 / +0.41 | +3.25 / +3.86 | 成立，k6 同向 | 6.89、3.27 / 1.94、1.50；9.18、2.18 / 2.62、0.85 |

- **H+Depth+E（Method A 加深度和对极损失，24 / 24）**：B 比它高 Clean +5.17 / +6.41，旋转抖动 +1.85 / +3.83，平移抖动 +2.89 / +3.55，混合抖动 +2.08 / +2.28 dB，都成立，k6 同向。
  它比 H 在 fr1 上高 0.79–1.42 dB；在 fr3 上只有混合抖动更好（+1.58），其余低 0.33–1.00 dB。深度误差比 H 小 37–70 %。
  这是改正深度图单位之后重训的结果；2026-12-23 06:00 写过的数作废（目标曾是真实深度的 5 倍，规则 23.21）。
- **H+Depth（只加深度损失，24 / 24）**：B 比它高 Clean +5.58 / +6.39，旋转抖动 +1.85 / +4.14，平移抖动 +3.12 / +3.39，混合抖动 +2.23 / +2.77 dB，都成立，k6 同向。
  深度损失单独的作用（减 H）：fr1 上 +0.35 / +1.25 / +0.77 / +1.01 dB，fr3 上 −0.76 / −0.62 / −0.19 / +1.09 dB（Clean、旋转、平移、混合）。再加对极损失只改变 −0.24 到 +0.44 dB，方向不定。
- **Frozen+Depth（位姿固定、不修正，只加深度损失，24 / 24，2026-12-24 03:02 训完）**：比 Frozen 高 Clean +0.05 / +0.06，旋转抖动 +0.82 / +1.61，平移抖动 +0.24 / +0.82，混合抖动 +1.39 / +1.47 dB，
  24 对全部为正；旋转、混合成立，Clean、平移保持。深度误差 24 对全部下降，Clean 上 8.2 → 4.1 cm 和 17.5 → 5.8 cm。
  - 两边都加深度损失时，优化位姿本身的作用（H+Depth 减 Frozen+Depth）：Clean −5.62 / −6.50（反向成立），旋转 +1.00 / −0.33（未定），平移 −0.13 / −0.06（保持），混合 +0.79 / −0.26 dB（未定）。
    抖动下 LPIPS 低 0.18–0.25，所以地图更清楚，但放在给定位姿上的 PSNR 没有稳定提高。Method A 加深度之后的收益有一部分来自深度损失，不是来自更准的位姿。
  - B 不用深度损失，在抖动下仍比 Frozen+Depth 高 +2.85 / +3.36，+3.00 / +3.33，+3.02 / +2.62 dB（只报告），Clean 上低 0.05 / 0.06 dB。B 加深度损失没有跑过（用户 12-24 决定不加）。
- **H+E（只加对极损失，24 / 24，2026-12-24 07:26 训完）**：和 H 几乎一样。H+E 减 H 的中位数是 Clean +0.22 / +0.05，旋转抖动 +0.04 / −0.18，平移抖动 −0.01 / +0.14，混合抖动 +0.26 / +0.35 dB，
  8 格里没有一格的三个种子方向一致；抖动下旋转误差 18 对里 13 对变小，中位数只小 0.01–0.22°（平移抖动 desk 反而大 0.01°）。所以 H+Depth+E 在抖动下和 H 的差别主要来自深度损失。
- **Robust（第三轮的位姿图：一个统一的先验，没有回环，总是修正；24 / 24，2026-12-24 10:48 打完分）**：B 比它高 Clean +4.10 / +3.28（成立，k6 同向），旋转抖动 +0.02 / −0.28（未定），平移抖动 +0.61 / +0.92（保持，office 的 k6 反向），
  混合抖动 −0.04 / −0.09 dB（保持）。B 的中心误差和旋转误差 24 对全部更小；但旋转和平移抖动下 B 的 LPIPS 12 对全部更高（旋转 0.347 / 0.241 对 0.284 / 0.237，平移 0.304 / 0.275 对 0.256 / 0.251），desk 的深度误差也是 12 对全部更高。
  所以在 L5 抖动上 B 的图像不比 Robust 好；稳定的优势是 B 不动准确的输入，Robust 在 Clean 上把中心移了 2.4 / 1.9 cm。
- Method A（H）在训练中移动全部位姿，按我们的协议（评测视角放在参考位姿上，不对齐）在 Clean 上比 Frozen 低约 6 dB；第二轮已经
  发现 H 的图像增益主要来自把评测视角在局部配准上。所以按规则 23.20 另给 Method A 和外部对照做测试时位姿优化（TTO，只报告）。

**先优化评测位姿再打分（TTO，只报告，不参与判定）**：每张评测图的位姿先对着图像优化 300 步，地图不动。B 减各方法，fr1 / fr3，dB：

| 条件 | 对 Method A（H）：优化前 → 后 | 对 ORB-SLAM3：优化前 → 后 |
|---|---|---|
| Clean | +5.96 / +5.51 → −2.25 / −1.33 | +9.33 / +4.34 → +0.93 / −1.09 |
| 旋转抖动 L5 | +3.27 / +3.53 → −0.56 / +0.76 | +3.28 / −0.14 → −1.77 / −2.21 |
| 平移抖动 L5 | +3.85 / +3.20 → −4.67 / −1.69 | +5.36 / +0.69 → −1.92 / −3.16 |
| 混合抖动 L5 | +3.25 / +3.86 → +1.43 / +2.95 | +2.83 / −1.13 → +0.42 / −1.92 |

- 位姿优化之后，A 在 8 格里有 5 格比 B 高，ORB-SLAM3 有 6 格。它们的地图是清楚的，在给定位姿上低分主要因为地图放错了位置。
  B 的优势是位姿准、地图留在给定的坐标系里，不是画面更清楚。H+Depth 和 H+Depth+E 的 TTO 在第一阶段末尾补做。

**完整实验**：一览（场景、种子、档位、33 种条件、配置、判定、顺序）见
[`FINAL_EXPERIMENT_OVERVIEW.md`](FINAL_EXPERIMENT_OVERVIEW.md)，规则是 [`FROZEN_RULES_v4_pose.md`](FROZEN_RULES_v4_pose.md)
第 23 节（到 23.25）。
- 外部对照用 ORB-SLAM3（规则 23.13–23.15）：fr1 的 3 次运行里有 2 次在同一段跟丢约 2.9 s，训练帧覆盖 85.1 %（缺的帧插值）；
  fr3 的 3 次都完整。记录在 [`outputs/ext_v23/`](outputs/ext_v23/README.md)。
- Method A 的变体（规则 23.16、23.17，用户要求）：H 上的 2 × 2（加不加深度损失 × 加不加第二轮的对极损失），步长 L、S、D 只在
  最强组合上比较；Clean 和 L5 在 1b，L3、L4 放在全部实验最后（阶段 4）。主比较新增"B 对最强的 Method A（H+Depth+E）"。
- 1b 按配置依次训练（外部对照 → Method A → H+Depth+E → A+D → Frozen+D → H+E → Robust），之后的顺序见规则 23.27（步长变体移到最后）；每一段训完就打一次中期分。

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
