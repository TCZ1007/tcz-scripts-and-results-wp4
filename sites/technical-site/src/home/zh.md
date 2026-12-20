# VAMR 实验记录

VAMR 研究 3D Gaussian Splatting（3DGS）在 RGB-D 序列上如何受移动传感误差影响（位姿抖动和漂移、曝光变化、运动模糊），并测试一种轻量的修正方法。这个网站收集了各个子实验的文档。每个子实验都在一张 RTX 4060 Ti 16 GB 上运行（WP2 v2 另外用了一台 RTX 4090 主机上的两张 GPU；WP2 Replica 对照只在这两张 GPU 上运行；WP4 只在 RTX 4060 Ti 上训练，但它的基线是 WP2 v2 的 checkpoint，其中大部分是在 RTX 4090 主机上训练的）；英文文档在 GPU 主机上写成，并镜像到项目仓库。中文页面是翻译版，内容以英文为准。

## 子实验

| | 官方 3DGS | Nerfstudio splatfacto | WP1 TUM RGB-D 基线 | WP2 v2 扰动实验 | WP2 Replica 对照 | WP4 校正（第一轮） | WP4 位姿校正（第二轮） | WP4 直接渲染（第三轮） |
|---|---|---|---|---|---| --- | --- | --- |
| 问题 | 未修改的官方 3DGS 代码能否在这张 GPU 上跑通并复现？ | 在同一套评测协议下，nerfstudio 的 3DGS 实现（`splatfacto`）和官方 3DGS 相比如何？ | 在一条标定好的 RGB-D 序列上，用固定的划分和 WP2–WP4 复用的固定指标，只用 RGB 和 RGB + 传感器深度的基线各给出什么结果？ | 训练帧受到多大程度的破坏（位姿抖动和漂移、运动模糊、曝光、噪声、丢帧）时，`splatfacto` 的地图还能承受？分别在固定位姿和位姿优化下测 | WP2 v2 在 TUM 上看到的现象，在位姿精确、深度为渲染真值、图像没有模糊和曝光变化的合成 Replica 场景上是否仍然出现？ | 一种轻量的修正（逐帧位姿修正用更高的学习率，加逐帧线性曝光增益）能否减小 WP2 v2 里的损失，有没有副作用，代价多大？ | 第一轮的画质提升从哪里来？位姿更新能不能更忠实于真实位姿（旋转和平移分开设学习率、加一个单对极线损失）？ | 地图交付以后，查询直接在给定的 test 位姿上渲染，不和参考轨迹对齐：不用参考轨迹能不能估计出地图的整体偏移？建图前先做几何修正，是否比光度联合优化更好？锁定一个正确的首帧有没有帮助？ |
| 实现 | graphdeco-inria 官方代码，commit `54c035f` | nerfstudio v1.1.5 + gsplat 1.4.0 | nerfstudio v1.1.5 + gsplat 1.4.0，加我们的插件 `splatfacto-depth-wp1` | nerfstudio v1.1.5（commit `6b60855`，未修改）+ gsplat 1.4.0；两个 arm：`fixed` 和 `so3`（`SO3xR3`） | 与 WP2 v2 相同（环境只读使用） | WP2 v2 的环境（nerfstudio v1.1.5 + gsplat 1.4.0，只读使用）加 WP4 的修正代码；基线 `fixed` 和 `so3` 是 WP2 v2 的 run，重新打分 | WP2 v2 的环境（只读使用）加上在第一轮代码上新增的部分；参照 `H` = 第一轮的 `so3hi_exp_linear`；位姿学习率的变体 `L`、`S`、`D`，以及每种都加 SIFT 单对极线损失的版本（`HE`、`LE`、`SE`、`DE`） | WP2 v2 的环境（只读使用）加上在第二轮代码上新增的部分；`Frozen` 用带噪声的输入位姿建图，`NF`（= 第二轮的 `H`）用光度信号优化相机，`Robust` 在建图前解一个位姿图（SIFT + 深度 + 3D RANSAC），之后冻结相机；不用 GT 的整图变换 `T`（平移）和 `R`（刚体） |
| 数据 | Tanks&Temples 的 *truck*，251 张 979×546 的图像，219 train / 32 test | 同样的图像，同样的 32 个 test view | TUM RGB-D fr3/long_office_household，249 帧，640×480，217 train / 32 test | TUM RGB-D fr1/desk，287 帧，215 / 36 / 36（train / val / test，去畸变后 639×479）；fr3/long_office_household，249 帧，186 / 31 / 32 | Replica `room0` 和 `office0`（NICE-SLAM 渲染版，1200×680），各 200 帧，150 / 25 / 25 | WP2 v2 在 fr1/desk 和 fr3/long_office_household 上的条件，每种退化只跑 WP2 临界点旁边的 1–3 个档位；只用 validation 视角 | WP2 v2 的条件 Clean、Rotation L5、Translation L5、Scale L4、Yaw L4 和 Exposure L5，场景 fr1/desk 和 fr3/long_office_household；所有决定都只用 validation 视角（fr1 36，fr3 31）；test 视角（fr1 36，fr3 32）最后只评一次 | TUM RGB-D fr1/desk（215 / 36 / 36）和 fr3/long_office_household（186 / 31 / 32）；实验一：Clean、Rotation L5、Translation L5、Scale L4、Yaw L4、Exposure L5；主实验：Clean、Rotation L5、Translation L5、Mixed；所有决定都只用 validation 视角；test 最后只评一次 |
| 主实验 | `E0_truck_default` | `N0_truck_default`（另有同 seed 重跑 `N0b_truck_rerun` 和打开位姿优化的 `N2_truck_camopt`） | `B0_A`（另有同 seed 重跑 `B0b_A` 和加深度监督的 `B1_A`） | **406** 个计数 run：每个场景 8 种扰动 × 6 个粗粒度等级 × 2 个 repeat，加一轮加密，4 种位姿扰动的 `so3` 配对，fr1 的联合扰动配对 | **164** 个 run：每个场景 4 种扰动 × fr3 的 6 个等级 × 2 个 repeat，2 种位姿扰动的 `so3` 配对，20 个干净参照；细档一轮（计划修订 V2）：15 个更小等级上的 **62** 个 run，只做 `fixed` arm | **240** 个 run，全部 ok：主方法 `so3hi_exp_linear` 和消融 `so3hi`、`exp_linear`、`so3hi_exp_blur` 的 120 次训练，加 WP2 run 的 120 次重新打分；17 个格子，2 个 seed（k0、k1） | **44** 个筛选训练（fr1，seed k0），**56** 次对已有模型的重新评分（实验 1），**72** 个确认训练（fr1 和 fr3，seed k1 和 k2）；test 在这 172 个模型上评一次 | **72** 个第二轮模型重新评分（实验一，不训练），**84** 个主实验训练（seed k3–k5，其中 12 个是可选对照），**48** 个实验二训练；补充分析 O12 对 72 个核心模型重新评分；网络阶段 3b 没有跑；test 只评一次（280 个作业） |
| 文档 | [概览](3dgs/README.md)、[结果](3dgs/docs/results.md) | [概览](nerfstudio/README.md)、[结果](nerfstudio/docs/results.md) | [概览](wp1/README.md)、[数据](wp1/docs/data.md)、[评测](wp1/docs/evaluation.md)、[结果](wp1/docs/results.md) | [概览](wp2v2/README.md)、[数据](wp2v2/docs/data.md)、[评测](wp2v2/docs/evaluation.md)、[结果](wp2v2/docs/results.md)、[讨论](wp2v2/docs/discussion.md) | [概览](wp2replica/README.md)、[数据](wp2replica/docs/data.md)、[评测](wp2replica/docs/evaluation.md)、[结果](wp2replica/docs/results.md)、[讨论](wp2replica/docs/discussion.md) | [结果](wp4/docs/results.md) | [结果](wp4v2/docs/results.md) | [结果](wp4v3/docs/results.md) |

## *truck* 上的主要数字

同样的 32 个 test view，官方 3DGS 的 `metrics.py`（LPIPS 用 VGG），同样的 ground truth（GT）像素。每个配置只跑了一次。

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | 最终 Gaussian 数 | 训练峰值显存（nvidia-smi） |
|---|---|---|---|---|---|
| E0，官方 3DGS | 25.4392 | 0.88076 | 0.14329 | 2,050,685 | 8005 MiB |
| N0，nerfstudio splatfacto | 25.4301 | 0.87485 | 0.15744 | 572,691 | 2121 MiB |

- 3DGS 论文在 *truck* 上报告的数字是 25.187 / 0.879 / 0.148（[官方 3DGS 结果 §3](3dgs/docs/results.md#3-comparison-with-the-paper)）。
- 两个实现的 PSNR 打平：差值小于一次同 seed 重跑的差，而且换用另一个 JPEG 解码器生成 GT 时符号会反过来。SSIM 和 LPIPS 是 splatfacto 稳定地略差。没有把差异归因到任何原因上（[nerfstudio 结果 §1](nerfstudio/docs/results.md#1-summary)）。
- 训练时间和显存是在不同条件下测的，只比较方向（[nerfstudio 结果 §5](nerfstudio/docs/results.md#5-time-memory-and-gaussian-count)）。

## TUM RGB-D 上的主要数字（WP1）

划分 A 的 32 个 test view，官方 3DGS 的 `metrics.py`（LPIPS 用 VGG），无损 PNG；深度是渲染的期望深度对测试帧的 Xtion 传感器深度，单位米。每个配置跑一次，另外对 B0 做了一次同 seed 重跑。

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | 深度 L1 (m) ↓ | 训练 wall 时间 | 最终 Gaussian 数 |
|---|---|---|---|---|---|---|
| B0，只用 RGB | 23.349 | 0.7980 | 0.2415 | 0.1258 | 526.6 s | 233,362 |
| B0b，再跑一次 B0（同 seed） | 23.309 | 0.7984 | 0.2411 | 0.1230 | 528.1 s | 233,899 |
| B1，RGB + 传感器深度 L1 | 23.316 | 0.7999 | 0.2404 | 0.0441 | 568.4 s | 242,019 |

- 重跑的 B0b 与 B0 的 PSNR 相差 −0.041 dB；这一次重跑的差不是方差。B1 − B0 的 PSNR 差（−0.033 dB）绝对值比它小（[WP1 结果 §1](wp1/docs/results.md#1-rendering-main-table-unified-evaluation)）。
- B1 用传感器深度监督，与它的深度数字所比较的是同一类信号，所以它更低的深度 L1 只作描述，不解读为几何更准确（[WP1 结果 §2](wp1/docs/results.md#2-depth-test-frames-only-metres)）。
- 状态：所有必跑的 run 和检查都已通过；实验审计在修改措辞后的判定是 WARN。还没做的：环境、训练和讨论三份文档，零上下文 agent 复现，以及可选的划分 B run（[WP1 概览](wp1/README.md#status)）。

## WP2 v2 的主要数字（validation）

两个 TUM RGB-D 场景，对训练帧施加 8 种单一扰动，强度逐级增加，每个等级 2 个 repeat；每个 repeat 都与 5 个干净参照比较。test split 沿用 validation 的阈值打分，结果大体一致（[WP2 v2 结果](wp2v2/docs/results.md)）。

- 对 `fixed` arm 的位姿类扰动，判据 (a)（SSIM view retention）的 onset 落在最小等级或接近最小等级处；对这些扰动，(a) 表示重建出现了可察觉变化。`fixed` arm 的 PSNR −1 dB 点 (b)：fr1 `pose_rot` 0.488°、`pose_trans` 0.638 cm，fr3 `pose_rot` 0.291°、`pose_trans` 0.746 cm（[WP2 v2 概览 §1](wp2v2/README.md#1-main-results-in-a-few-lines)）。
- fr1 上 `fixed` arm 的 collapse，例如 `pose_rot` 1.8°、`pose_trans` 1.74 cm、`noise` 13.9 DN、`stride` 4；`blur` 在两个场景上都没有 collapse。
- 打开位姿优化（`so3`）后，fr1 validation 上的 PSNR 损失在 1.8° 和 1.74 cm 以内都低于 1 dB，而 `fixed` 在这两处分别损失 4.478 dB 和 2.562 dB；`so3` 的干净参照本身就更低（PSNR 19.217 对 22.375 dB），所有 `so3` 的差值都是相对它们算的（[WP2 v2 结果 §6](wp2v2/docs/results.md#6-pose-optimisation-so3-versus-fixed-poses)）。
- fr1 联合扰动：12 个格子里都没有检测到交互作用；这些格子只覆盖较弱的位姿误差。局限见 [WP2 v2 讨论](wp2v2/docs/discussion.md)。

## WP2 Replica 对照的主要数字（validation）

两个 Replica 场景，`pose_rot`、`pose_trans`、`blur`、`exposure` 四种扰动，用 fr3 的等级，每个等级 2 个 repeat，与 WP2 v2 并列。Replica 和 TUM 同时在很多方面不同，所以任何差别都不归因到单一的 TUM 特性（[WP2 Replica 对照结果](wp2replica/docs/results.md)）。

- `fixed` arm 的干净 validation PSNR：room0 38.668 dB、office0 44.781 dB，对比 fr3 23.379 dB 和 fr1 22.375 dB。
- `fixed` arm 的 PSNR −1 dB 点 (b)：`pose_rot` 0.0169°（room0）和 0.0238°（office0），`pose_trans` 0.0785 cm 和 0.106 cm；在 fr3 的粗网格上，大多数 Replica 的 (a) onset 落在最小等级或更低（[WP2 Replica 对照概览 §1](wp2replica/README.md#1-main-results-in-a-few-lines)）。
- 细档一轮（计划修订 V2，在看过粗网格的 validation 与 test 结果之后决定；test 是次要结果）：`fixed` arm 的 15 个更小等级，60 个 run 加 2 个干净对照 run。在合并的 validation 网格上，每个 `fixed` 的 (a) 格子都有一个 onset 区间，例如 `pose_rot` (0.00308, 0.00638]°（room0）和 (0.00638, 0.0132]°（office0）（[WP2 Replica 对照结果 §11](wp2replica/docs/results.md#11-fine-round-plan-revision-v2)）。
- `so3` 干净参照（输入位姿精确）：优化后的 ATE 为 0.296 cm（room0）和 0.146 cm（office0）。
- 在名义 30 Hz 时间基准上（这是假设），blur 在 0.00649 s（room0）和 0.00808 s（office0）越过 1 dB；在 fr3 和 fr1 上直到最大等级都没有超过 1 dB。局限以及两次计划修订（数据路线，已由用户接受；细档一轮）见 [WP2 Replica 对照讨论](wp2replica/docs/discussion.md)。

## WP4 第一轮的主要数字（validation）

主分数是 localw PSNR：held-out 视角的位姿用大约 5 个相邻训练帧的修正量来配准。判定规则在看到任何结果之前就定了：一个方法要赢另一个，需要领先 ≥ 0.2 dB，并且在每个 (scene, seed) 和两个场景里都领先；打平时归参数最少的方法（[WP4 结果 §2](wp4/docs/results.md#2-winner-per-degradation-and-level-localw)）。

- 主方法 `so3hi_exp_linear`（so3hi+exp）在 17 个格子里有 12 个是明确的胜者，在全部 17 个格子里平均分都最高；另外 5 个格子是打平，归打平的方法里参数最少的那个。相对 `fixed` 的增益：clean +1.09 dB，`pose_rot` L5 +7.74 dB，`pose_trans` L5 +8.19 dB，`exposure` L5 +4.24 dB。
- 没有副作用：在 clean 和不针对的退化上，没有一个方法比 `fixed` 低 0.1 dB 以上。漂移：地图变好，轨迹变差；在全部四个漂移格子里，主方法的 ATE 都高于 `fixed`（[WP4 结果 §4](wp4/docs/results.md#4-collapse-side-effects-drift)）。
- 代价：主方法每次训练 10.5 min，`fixed` 是 10.3 min，每帧多 7 个参数。运动模糊模型的训练时间是主方法的 1.92×（计划假设 1.5×）；它在 blur 档位上消掉了大部分 LPIPS 损失（L6 上 −0.037），但会降低 localw PSNR（[WP4 结果 §6](wp4/docs/results.md#6-blur-lpips-sharpest-third-of-the-views)、[§8](wp4/docs/results.md#8-cost)）。
- 局限：只跑了 WP2 临界点旁边的档位，两个 seed，只用 validation；同一个 seed 在两台主机上训练相差约 0.1–0.15 dB，所以低于约 0.3 dB 的差距可能部分来自主机。第三个 seed（阶段 E）还没跑（[WP4 结果 §10](wp4/docs/results.md#10-limitations)）；第二轮见下一节。

## WP4 第二轮的主要数字（validation）

在第一轮主方法 `H` 的基础上做位姿校正。所有选择都只用 validation，规则在跑之前就冻结了；筛选只用了一个场景（fr1）和一个 seed（k0），所以筛选里的单个数值没有区间（[WP4 第二轮结果 §0](wp4v2/docs/results.md#0-summary)）。

- `H` 的画质提升从哪里来（实验 1，24 个第一轮 `H` 模型）：大部分来自对 held-out 视角做局部配准。这一部分是 +3.70 到 +5.99 dB，曝光部分只有 +0.45 到 +1.08 dB。如果只用一个全局位姿加曝光，`H` 在 Clean（−2.70 dB）、Scale L4 和 Yaw L4 上低于 `fixed`，在 Rotation L5（+1.86 dB）和 Translation L5（+3.44 dB）上高于 `fixed`（[§2](wp4v2/docs/results.md#2-q1--scoring-decomposition-experiment-1)）。
- 旋转误差被错误的平移补偿（实验 2，fr1 Rotation L5，一个 seed）：输入的相机中心是准确的，但 `H` 平均把它们移动了 6.05 cm，最后 ATE 为 5.68 cm。`S`（平移学习率 1e-4）让中心离得更近（ATE 1.39 cm），但在 Translation L5 上失去了平移恢复能力（5.62 cm，`H` 是 1.73 cm）（[§3](wp4v2/docs/results.md#3-q2--rotationtranslation-learning-rates-and-dof-diagnostics-experiment-2)）。
- 单对极线损失（实验 3）：在 Rotation L5 上，它让 `H` 的 ATE 降低（−0.621 cm），`D` 也降低（−0.743 cm）；在其他条件上 ATE 的变化小于 0.06 cm。这个损失对尺度不敏感（scale-invariant），所以无法恢复真实尺度（[§4](wp4v2/docs/results.md#4-q3--single-pair-epipolar-loss-experiment-3)）。
- 选择和确认：冻结的筛选规则选出 `HE`（`H` 加极线损失），它是唯一通过规则 1 的方法。在 4 个 (scene, seed) 组合上做跨场景确认：**not confirmed（未通过确认）**。`HE` 只在 fr1 k1（−0.314 cm）和 fr3 k2（−0.557 cm）上让 Rotation L5 的 ATE 降低至少 0.2 cm，在 fr1 k2（−0.023 cm）和 fr3 k1（+0.010 cm）上没有做到。额外训练代价 +9.0 %（fr1）和 +8.8 %（fr3）（[§5](wp4v2/docs/results.md#5-q4--selection-and-cross-scene-confirmation)）。
- 负结果（规则 5）：这一轮没有任何位姿校正策略被选用于建图。test（172 个模型）在所有 validation 决定之后只评了一次，只作报告，不用来重新选择（[§6](wp4v2/docs/results.md#6-test-report-only)）。
- 局限：筛选只用一个场景和一个 seed；同一个 seed 重跑的差异和规则的 0.2 cm、0.2 dB 门槛是同一个量级（[§10](wp4v2/docs/results.md#10-limitations)）。

## WP4 第三轮的主要数字（validation）

直接渲染：地图交付以后，每个查询都在它原来的 test 位姿上渲染；评分时不和参考轨迹做任何对齐，也不对单个视角做局部摆放，曝光取中性值，所以一切修正都必须在交付之前完成。所有决定都只用 validation，规则在跑之前就冻结了。一个比较*成立*，是指两个场景里每个配对差的符号都相同，并且每个场景的中位数达到 0.3 dB（PSNR）或 0.3 cm（[WP4 第三轮结果 §0](wp4v3/docs/results.md#0-overview)）。

- 实验一（72 个第二轮模型，不训练）：训练出的地图整体偏了一段，不用 GT 估计的平移是 1.37 到 3.23 cm，即使在输入完全准确的 Clean 上也有 1.37 到 1.71 cm。在训练相机和带噪声的输入相机之间不用 GT 拟合一个刚体变换，就能提高原位渲染的 PSNR，例如 Clean +2.15 / +2.11 dB（fr1 / fr3），所以闸门 G1 = true。如果输入本身有偏差（Translation、Scale、Yaw），这个变换只能把地图带回输入的坐标系（fr1 Scale L4 上 R − P00 低到 −2.09 dB）（[§2](wp4v3/docs/results.md#2-q1--experiment-1-can-the-global-map-offset-be-estimated-without-the-reference-trajectory)）。
- 主实验（`Frozen` / `NF` / `Robust`，原位渲染）：`Robust` 在全部四个条件上都胜过 `NF`（PSNR 成立，+1.476 到 +3.528 dB），在 Rotation L5、Translation L5 和 Mixed 上胜过 `Frozen`（+0.899 到 +4.053 dB），但在输入位姿准确的 Clean 上不如 `Frozen`（−3.142 / −2.588 dB）。G2 = true 只是因为 Clean，所以网络阶段 3b 没有跑，Q4 在这一轮没有答案（[§3](wp4v3/docs/results.md#3-q2--main-experiment-3a-geometric-correction-before-mapping-vs-photometric-joint-optimisation)）。
- 补充分析 O12（只报告）：给 `NF` 也补上同一类不用 GT 的整图变换（NF∘R）以后，`Robust` 只在 Rotation L5 上仍然更好（NF∘R − Robust −2.413 / −1.507 dB，成立）；NF∘R 在 Clean 的 validation 上更好（+0.897 / +0.616 dB），但在 test 上落在噪声内；Translation L5 和 Mixed 不稳定。这是对主结果的限定，冻结的判定不变（[§4](wp4v3/docs/results.md#4-added-analysis-o12-nf-and-robust-with-a-gt-free-whole-map-transform-report-only)）。
- 实验二（锁定首帧，CL − CF）：画质有小幅提升（PSNR 在 Clean +0.409 / +0.526 dB 和 Rotation L5 +0.409 / +0.335 dB 上成立），后面各帧的轨迹没有稳定的改善，RPE 也没有下降；结论只限于固定坐标。所有 CL、CF 和 NF 运行，不管锁没锁，都保留 1.22 到 4.18 cm 的共同偏移（[§5](wp4v3/docs/results.md#5-q3--experiment-2-locking-a-correct-first-frame)）。
- Test（只评一次，只报告）：在 validation 上成立的 52 个比较，在 test 上全部保持符号，4 个画质判定变弱，没有判定改变（[§7](wp4v3/docs/results.md#7-test-scored-once-report-only)）。代价：GPU 时间 20.58 h，上限 32 h；`Robust` 每次运行多一个约 68 s 的 CPU 求解（[§8](wp4v3/docs/results.md#8-cost)）。
- 局限：两个场景，每个新格子三个 seed；`Robust` 没有回环；没有 GT 时，地图只能被带回输入坐标系。实验审计的结论是 WARN，没有数字或判定因此改变（[§10](wp4v3/docs/results.md#10-limitations)）。

## 怎么读这些页面

- 每个数字都来自真实运行，文档里的每张表都注明了原始文件。
- 每个子实验都分清了哪些是官方行为、哪些是我们的改动、哪些只是观察；没有验证过的原因都会标明。
- 图表页按子实验收集了全部结果图及图注。
