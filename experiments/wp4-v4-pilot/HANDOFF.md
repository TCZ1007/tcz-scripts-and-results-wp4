# Handoff: WP4 第四轮试点（位姿 + 曝光），2026-12-20 晚
仓库 `F:\ETH\Vision Algorithm\scripts-and-results`，分支 `main`，提交 `781c14fa`（队友 Yiwei Wang 推送的 pilot 数据）。
未提交：`experiments/wp4-v4-pilot/` 下的 `FROZEN_RULES_v4_pose.md`、`HANDOFF.md`、`EXPERIMENTS.md`、`outputs/`、`scripts/s00–s06*.py`、`sim_line_translation/`、`sim_loop_drift/`，以及仓库根目录的 `reports/`、`research_notes/`。用户还没同意提交。

## Goal
VAMR 课程项目 "Degradation-Aware 3DGS for Robotic Mapping"，2027-01-04 23:59（苏黎世时间）发邮件提交给 Rong Zou 和 Roberto Pellerito。任务书要求的退化只有四种：位姿 jitter、drift、曝光变化、运动模糊（噪声和丢帧是 WP2 自己加的，不算必做）。WP4 要求"一种轻量校正，评估效果和计算代价"。
当前阶段是**试点**：用最少的训练定下最终的 WP4 方案。试点数据不写进报告；方案定下后，再做 3 个种子、多档位的正式实验，然后写报告。

## State
- 本会话完成：
  - 总结了第三轮的问题（12 条）；
  - 写了三份调研报告：trust region、3D 线对齐修平移、回环与漂移；
  - 用真实数据跑了诊断 `s00` 到 `s06`；
  - 写了 `FROZEN_RULES_v4_pose.md`：第 1–6 节是看数据前定的规则，第 7 节记结果，第 8 节是修订 1；
  - 写了 `C:\Users\TCZ\Downloads\WP4_诊断_README.md`（早期版本，部分已过时）。
- 卡在：我提出了 18 次训练的试点方案（见 Next steps），**用户还没确认**，接着就要求写 handoff。新的代码还没写，GPU 一次也没跑。

## 已有的结论（全部是 CPU 上的轨迹结果；读参考位姿的部分只作诊断）
- **重投影精修有效。** 把 Robust 的 Kabsch（3D 对 3D）换成对称重投影精修（`reproj_all`）：
  - 抖动输入的不对齐中心误差：fr1 Rotation L5 / Translation L5 / Mixed 从 2.48 / 2.47 / 2.41 降到 2.00 / 2.09 / 1.96 cm；fr3 从 1.88 / 2.59 / 1.91 降到 1.45 / 2.19 / 1.48 cm。
  - Clean 上：2.41 → 1.90 cm（fr1），1.81 → 1.39–1.50 cm（fr3）。
- **抖动判断 48 个输入全对。** 统计量是间隔 1 边残差的比值：无抖动 1.8–2.7，有抖动 12.3–45.6。其中新数据（k5 和组合输入）24 个全对。
- **真实回环边质量好**，在本地生成：
  - fr1 每个种子约 2,740 条，中位误差 1.63 cm / 0.99°，无粗差；
  - fr3 约 980 条，1.56 cm / 0.57°，粗差 0.1–0.2 %，只分布在序列首尾约 80 帧。
  - 本地 SIFT 与第三轮缓存一致（20/20）。
- **按冻结规则第 5 节，没有可接受的设置。** 原因之一是规则本身的缺陷（见 Pitfalls）。修订 1 之后，轨迹层面只做初筛，最终按画质判定。
- **逐相机先验相当于低通加均值锚。**
  - 周期长于约 264 帧的误差原样从输入传到输出，而序列只有 186–215 帧；
  - 输出的质心永远等于输入的质心；
  - 削弱先验在任何情况下都更差。
- **图像加深度的尺度和动捕对不上。** 三种边与参考相对位移的长度比：fr1 为 0.983–0.986，fr3 为 0.996–1.004。所以 drift 模型在 fr1 Clean 上会拟合出 κ = −1.66 %，误差从 0 变成 2.32 cm。fr1 的尺度 drift（1.62 %）和这个尺度差一样大，对着这个参考分不开。
- **E1（κ 固定为 0，只修旋转漂移）是事后探索的结果：**
  - Yaw L4：fr1 1.39 → 0.18 cm，fr3 4.82 → 0.66 cm；
  - 代价是 Clean 上 fr1 0 → 0.17 cm，fr3 0 → 0.69 cm（fr3 拟合出约 0.3° 的旋转漂移）。
  - 两组变量（κ=0）在 Mixed + Yaw L4 上：fr3 5.60 → 1.74 cm，fr1 3.29 → 2.13 cm；但在纯抖动输入上比 B1 差 0.1–0.4 cm。
- **合成的 drift 落在模型的表示范围内。** 直接拿参考位姿拟合，残差只有 0.03–0.09 cm，所以 drift 修正的数字是上限。
- **新发现，最重要：曝光增益加中性渲染在 Clean 上可能低约 1.7 dB。** 第三轮同一个打分器下：不修曝光（WP2 普通地图，种子 k1/k2）为 22.35 / 23.46 dB，Frozen（线性曝光增益、渲染时中性曝光，种子 k3–k5）为 20.70 / 21.65 dB（来源：`wp4-v3-direct/refine-logs/s03_tables.md` 第 56、62 行，`docs/results.md` 第 217、229 行）。原因未证实。推测：TUM 有真实的自动曝光，增益把训练图的亮度归一化了，测试帧却保留自己的曝光。第一轮的曝光收益是在"按时间插值测试帧的增益"打分下得到的。
- **评测协议的一个事实：** 在所有条件下（包括两种 drift），留出帧用的都是干净的参考位姿（`wp2-v2-degradations/docs/data.md` 第 94 行）。所以直接渲染会奖励修正 drift。另外，drift 的生成以第 0 帧为准、第 0 帧完全准确。

## User's ideas（尽量用原话）
- "给每一个图片…规定一个 trust region，只用 trust region 里面的东西来 update 3DG"；"修正过后…选取较远的 pixel 来 update"。**已否决**：Robust 在训练图上的损失和 Frozen 一样，没有不一致可剔除；旋转误差约 10 px，和深度无关，远处像素在 fr1 反而更差。
- "用 epipolar matching…可以轻松推断出真实 rotation"。由此找到瓶颈在 3D 对 3D 的 Kabsch，方案是重投影精修，**已采用**。
- "先修正旋转，再对比 3DG 里最精细的一条 3D 线…修正 translation"。**字面版本已否决**：一条线只约束平移的一个分量，旋转误差会按深度变成平移误差，地图线还继承建图位姿的误差。线只适合作为联合代价里的附加项，**暂缓**。
- "零均值 translation 修正是不是反而会阻挠 drift"。是的，见上面的"低通加均值锚"。
- "两个 optimiser，一个针对 jitter 可以零均值，另一个修复 drift 可以非零均值"。已实现为 B5/B7（两组变量联合求解），κ 必须固定为 0。只在组合输入上有用，纯抖动输入上吃亏；**作为候选保留**。
- "我们现在不是在做写进 report 的数据，而是先通过 pilot 确定最终完整 wp4 方案"；"先测一个挡位，等找到好方法再做细致的有挡位的分析"。
- 想在自己的电脑上本地跑（WSL）。

## Decisions
- 退化范围：jitter、drift、曝光、模糊。
- 规则先定、后看数据。改规则要另写一节，写明时间、原因，以及当时已看过哪些结果。
- 修订 1：最终按画质判定，用第三轮的规则（DECISIONS S3）：
  - "成立"：两个场景、各 3 个种子的配对差全部同号，每个场景中位数 ≥ 0.3 dB；
  - "保持"：PSNR 下降 ≤ 0.2 dB、深度 MAE 增加 ≤ 5 mm、覆盖率下降 ≤ 1 个百分点。
- 候选方法：
  - **B3**：抖动判断；有抖动用 `reproj_all` 边加逐相机先验；无抖动原样返回输入；然后冻结相机建图。
  - **E1**：同 B3，但无抖动且接受的回环 ≥ 10 条时，用 κ=0 的 drift 模型修正输入。
- 本地运行：WSL 环境 `r3dgs-sfw`。它和第三轮的 torch/CUDA/GPU 不同，所以要比较的每一组都在本地训练，不复用第三轮的 run。
- 不做：trust region、字面版本的线对齐、削弱先验、把 NF 当主方法、网络阶段 3b、带尺度参数的 drift 模型（κ 自由）。

## Key constants and settings
- 位姿图（第三轮 v3）：
  - 边 σ = 5 cm / 3°；每个相机拉向输入的先验 σ = 20 cm / 10°；
  - Huber δ = 1，作用在归一化 6 维残差的范数上；LM 最多 30 次迭代；
  - 边的间隔 1 / 3 / 10 帧。
- 匹配和 RANSAC：SIFT 默认参数，比值 0.8 加互为最近邻；深度取最近像素，0.1–5 m，深度 PNG 值除以 5000；4×4 网格抽样最多 128 个；RANSAC 512 次、内点 5 cm、至少 16 个内点；随机流 `SeedSequence([20261216, scene_id, k, i, j])`。
- `reproj_all`：先在 RANSAC 内点上做对称重投影 Huber 精修（尺度 2 px），再用 3 px 门限从全部匹配里取内点，再精修一次（`s00_diag.refine_reproj`）。
- 抖动判断：先解只用边、固定第 0 帧的轨迹（最多 100 次迭代）；分别算 X 和该轨迹在间隔 1 边上的残差中位数（平移、旋转各一个）；平移或旋转的比值 > 4 即判为有抖动。
- 回环：
  - 候选：间隔 > 10 的帧对，深度有效的匹配 ≥ 30；
  - L1：在全部匹配上数 5 cm 内的刚体内点，≥ 30；
  - L2：4σ₁σ₂ ≥ 0.032 m²；
  - L3：±2 帧内至少一个支持帧对，用间隔 1 边换算后旋转差 ≤ 3°、平移差 ≤ 5 cm；
  - L4：在不带先验、固定第 0 帧的图上，剔除 r > median + 3·1.4826·MAD 的回环边，重复两轮。
- drift 模型 D_θ，θ = (κ, ω)，s_i 为输入轨迹的归一化累计路径长度：
  - R'_i = Exp(s_i ω) R_i；C'_0 = C_0；C'_{i+1} = C'_i + (1+κ) Exp(s_i ω)(C_{i+1} − C_i)；
  - 收缩先验：κ ~ N(0, 5 %²)，ω 每个分量 ~ N(0, 10°²)；
  - 用 IRLS Huber 拟合到边和回环上；E1 中 κ 固定为 0。
- B5（两组变量）：在"先验拉向 D_θ(X) 的位姿图"和"把 θ 拟合到 Y"之间交替，共 8 轮。
- 曝光（Frozen = `exp_linear`）：每张图一个线性光照增益，`exposure_reg` = 1.0，惩罚所有图对数增益的平均值；测试时用中性增益。
- 档位：

  | 退化 | fr1 | fr3 |
  |---|---|---|
  | Rotation L5 | 7.34° | 4.44° |
  | Translation L5 | 7.46 cm | 12.6 cm |
  | Mixed | 2° + 3 cm | 2° + 3 cm |
  | Scale L4 | 1.62 % | 1.15 % |
  | Yaw L4 | 0.165 °/m | 0.0981 °/m |
  | Exposure L5 | 1.27 EV | 1.19 EV |
  | Blur | 32 ms | 32 ms |

- 本地训练每次约 8–9 分钟（训练 410–488 s，评测约 70 s）。

## Dead ends（不要重试）
- trust region（逐像素掩码）：报告 1。
- "选远处像素"：旋转误差在所有深度都约 10 px。
- 只用像素的本质矩阵求旋转：相邻帧基线太短，经常解不出来。
- 时间偏移补偿（估计 13–17 ms）：只改善约 0.3 px。
- κ 自由的 drift 模型：把 fr1 的 1.5 % 尺度差带进来。
- 没有回环时用 drift 模型：结果不可靠（笔记 D）。
- 相对形式（B6）：在抖动输入上失败。
- 削弱先验（×4、×16）：都更差。
- 在先验图里加回环：fr1 的 Clean 和抖动输入都略变差。

## Pitfalls（流程上踩过的坑）
- 第 5 节"可接受"把 X 和 B0 的中心、旋转误差**分开**取最小作参照，但 Rotation L5 的输入中心准、Translation L5 的输入旋转准，任何修正都不可能满足。**写规则后，先拿已知格子检查一遍规则能不能被满足。**
- 曾把"闸门 1"（要读参考位姿）写进了方法的分支条件，在看数据前改掉了。**方法内部的任何条件都不能读参考位姿。**
- 我曾错说"本地没有 RGB"。实际在 `F:\ETH\Vision Algorithm\WP2\vamr_scripts\wp2v2_for_wp4\data\<scene>\frames\rgb\`，里面也有验证帧和测试帧；只能按 `X.npz` 里的 `names` 取训练帧，并按 `POOL_MANIFEST.json` 核对 sha256。
- 我曾错说"测试位姿也带 drift"，实际是干净的。
- Git Bash 会改写 `/mnt/...` 路径：调用 `wsl.exe` 时加 `MSYS_NO_PATHCONV=1`，或者把命令写成脚本文件。
- Windows 的系统 Python 没有 numpy。用临时目录里的虚拟环境（可能被清理）：`F:\Temp\claude\s\174793706671\scratchpad\venv_diag`；重建方法：`python -m venv` 之后 `pip install numpy scipy opencv-python-headless`。
- 事后的探索必须标成"事后"，不能当作按规则做的选择。

## Next steps
1. **先问用户确认试点方案。** 1 个种子（k3），两个场景，共 18 次训练，约 2.7 GPU 小时：
   - **P1 曝光（8 次）**：Clean 和 Exposure L5 上各训"不修曝光"和 Frozen。Frozen 再按三种方式打分（不用多训）：中性曝光、按时间插值训练帧的增益、先对增益做时间平滑再插值。
   - **P2 位姿（4 次）**：Mixed 上训第三轮 Robust 和 B3。
   - **P3 drift（6 次）**：Yaw L4 上训 B3（即原样输入）和 E1；Clean 上训 E1。
   - P1 先跑，P2、P3 用 P1 选出的曝光方式。
   - 不训的部分：Rotation L5、Translation L5（三类抖动的轨迹改善几乎一样）、Scale L4（E1 不改尺度）、Blur（WP2 普通地图的位姿准确，打分等于直接渲染，32 ms 时 PSNR 反而高 0.13 / 0.22 dB）、Robust 在 drift 上、和第三轮的复现检查。
   - 单种子判定规则（提案，跑之前写进规则文件第 9 节）：两个场景都 ≥ +0.5 dB 就采用；任一场景 < −0.3 dB 就不采用；其余不下结论。
2. **写本地版代码。** 复制第三轮代码包 `experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d`，改成 WSL 本地路径（`~/wp2_local`、`~/wp4_runs`）。新增方法：`plain`（不修曝光，冻结相机）、`frozen`、`robust`（B0）、`b3`、`e1`。参考实现在 `s00_diag.py`（`part_a`、`refine_reproj`）、`s03_loops.py`、`s04_backends.py`（`jitter_test`、`fit_drift_to_edges`、`apply_drift`）。
   - 数据包：Exposure L5 k3 和 Yaw L4 的条件用 `wp2gen/s03_60_make_condition.py` 生成，核对方法见 WP2 v2 README 第 4 节。
   - 打分器新增两种曝光方式（按时间插值；先时间平滑再插值）。
3. **装 strace**：用户在 WSL 里执行 `sudo apt install strace`，这样能保留第三轮的访问检查。不装就在报告里记一笔偏差。
4. **CPU 检查**：在 Exposure L5 和 Blur 的图像上跑抖动判断和 E1 的 drift 拟合，确认它们会原样返回位姿，或者只挪动很少。
5. 跑 P1，定曝光方式；再跑 P2、P3；按单种子规则得出最终的 WP4 方案。
6. 写正式实验的冻结计划（3 个种子，再加档位细扫），跑 GPU，test 只评一次；补 WP3 伪影分析；更新报告和网站。

## Owed to the user
- 试点方案和单种子规则的确认。
- 是否允许打分时用测试帧的时间戳去插值曝光增益（协议问题）。
- 是否提交、提交到哪个分支。提交时排除 `outputs/loops/match_*.npz`（约 52 MB，1.5 分钟就能重建）。
- 两份过时的说明要更新：队友写的 `experiments/wp4-v4-pilot/README.md` 还写着"`s00_diag.py` 还没写"（那是队友的文件，没动过）；`Downloads\WP4_诊断_README.md` 是早期版本。

## Key files
- `experiments/wp4-v4-pilot/FROZEN_RULES_v4_pose.md`：规则（第 1–6 节）、结果（第 7 节）、修订 1（第 8 节）。
- `experiments/wp4-v4-pilot/outputs/backends/summary.md`：B0–B7 的表和判定；`explore_rotonly.md`：E1 探索；`scale_check.json`：尺度差。
- `experiments/wp4-v4-pilot/outputs/loops/`：回环边 `loops_<scene>_k<k>.npz`、间隔边 `gap_*.npz`、闸门 1 结果 `gate1_*.json`、日志 `../loops_run.log`。
- `experiments/wp4-v4-pilot/outputs/diag_*.md`、`offset_fit.json`、`time_shift.json`：s00–s02 的诊断。
- `experiments/wp4-v4-pilot/scripts/`：`s00_diag.py`（诊断）、`s03_loops.py`（回环）、`s04_backends.py`（B0–B7）、`s05_scale_check.py`、`s06_explore_rotonly.py`。
- `experiments/wp4-v4-pilot/sim_loop_drift/fastpg.py`：向量化的位姿图求解器，与第三轮完全一致（误差 ≤ 2.6·10⁻¹¹ m），比原版快约 8 倍。
- `reports/`：三份调研报告；`research_notes/`：对应的笔记。
- `experiments/wp4-v3-direct/`：第三轮的代码包、`docs/results.md`、`refine-logs/DECISIONS.md`。
- `F:\ETH\Vision Algorithm\3DGS\HANDOFF.md`：整个 WP4 的总 handoff，包括第一轮 pilot、本地环境和 WSL 的坑。

## Run and verify
- 在 `experiments/wp4-v4-pilot` 下，用 `PY=F:/Temp/claude/s/174793706671/scratchpad/venv_diag/Scripts/python`，并设 `PYTHONDONTWRITEBYTECODE=1`：
  - `$PY scripts/s03_loops.py all`：约 5 分钟。成功的标志是闸门 1 全部通过，日志里有"gap-1 match counts equal to the round-3 cache: 20 / 20"。
  - `$PY scripts/s04_backends.py`：约 4 分钟。B0 与存档 `Y.npz` 的最大差应 ≤ 3·10⁻¹¹ m。
  - `$PY scripts/s00_diag.py --root data/tool --bundle ../wp4-v3-direct/code/wp4v3_bundle_20261216d --scene fr1 --k 3 --out outputs`：成功的标志是"stored edges reproduced: True"。

## Assumptions
- Clean 上 1.7 dB 的差来自"曝光增益加中性渲染"。这未经证实：两组的种子和训练批次不同。P1 就是为了检验它。
- 本地 `r3dgs-sfw` 环境给出的相对比较可信。
- 动捕参考的精度约为 0.34–0.5° 和 1 cm 以内（TUM 论文第 VI-C 节，只覆盖 fr1、fr2）。
- 合成 drift 落在模型范围内，所以 drift 修正的数字是上限。

## Environment
- Setup：
  - git：是，仓库 scripts-and-results，分支 main，远程 GitHub `Towards-Robuster-3DGS/scripts-and-results`，与队友共用。
  - 实验追踪工具：无。每个 run 的记录是 `outputs/` 下的 JSON。
  - 第三轮在 GPU 主机 `tool` 上跑（`/data/vamr/wp4v3`），从本机访问不到。
  - 新的运行计划在本机 WSL Ubuntu 上：GPU 是 RTX 5070 Ti Laptop 12 GB；conda 环境 `r3dgs-sfw`（torch 2.13+cu129、nerfstudio 1.1.5、gsplat 1.4.0）；工作区 `~/wp2_local`、`~/wp4_runs`；有 bwrap，没装 strace；WSL 内存约 23 GB。
  - 第三轮环境：torch 2.1.2+cu118、nerfstudio 1.1.5、gsplat 1.4.0，RTX 4060 Ti。
- 本地数据：pilot 数据在 `experiments/wp4-v4-pilot/data/tool/`，是主机上的文件，用 sha256 核对过；RGB 在 WP2 文件夹里（见 Pitfalls）。
- 进行中的任务：无。

## Experiments
- 目前只有 CPU 上的轨迹实验，还没有训练。完整记录在 `experiments/wp4-v4-pilot/EXPERIMENTS.md`。

## Open questions
- 试点方案（18 次）和单种子规则是否确认？
- 打分时能否用测试帧的时间戳插值曝光增益？
- 是否装 strace？
- 是否提交，提交到哪个分支？
