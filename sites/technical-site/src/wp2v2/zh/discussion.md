# 讨论：局限、修订，以及结果没有说明的内容

使用 [results.md](results.md) 的数字之前读者必须知道的事。全部文档索引：
[../README.md](../README.md)。这是对一个固定 3DGS baseline（Nerfstudio 1.1.5 `splatfacto`，使用
默认设置）的分析研究，不是新方法：它在任何数据产生之前冻结的计划下，测量训练输入可以退化到什么程度；它不调任何参数，也不解释机制。

## 1. 判据 (a) 测的是什么（O15）

campaign 期间，判据 (a) 在最小档就把 fr1 `pose_rot` 和 `pose_trans` 的部分 repeat 判为 degraded，而
平均 validation SSIM 与干净参照相同。诊断（决定 O15）：不是 bug。5 个干净参照只有 seed 不同，所以 (a) 的逐 view 带很窄（fr1 `fixed` m_range 为 SSIM 0.0016）；
训练 pose 的任何变化，即使远小于 TUM ground truth 本身的误差，都会重排逐 view SSIM，让
一些 view 落到带下方。用户决定不修改该判据。按报告中的写法，后果如下：

- 对位姿类，(a) onset 是"重建可察觉变化的开始"，不是画质损失；画质损失从 (b)，即 PSNR −1 dB 点读出。
- 这一效应不限于位姿类：在最小档，平均值不变而单个 repeat 为 degraded 的情况，
  也出现在 fr1 `blur`（validation）和 test 上的其他几种中，且始终 |ΔPSNR| < 0.1 dB
  （[results.md §5](results.md#5-criterion-a-for-the-pose-kinds-decisions-o15)）。
- **局限：** densify 轮只按 (a) 放置额外档位。位姿类的 (a) onset 位于
  最小档或其附近，因此它们的 (b) 点是在相距约 4 倍的粗档之间插值得到的（例如 fr1
  `pose_rot` 0.439° → 1.8°），而不是在 densify 后的网格上测得。
- 看到数据之后再改 (a) 就是事后修订（post-hoc revision）；没有这样做。

## 2. 数据和退化的局限

- **分辨率。** 每种退化的粗档按固定倍数递增（r ≈ 1.9–4.4，[data.md §7](data.md#7-levels-frozen-in-levelsjson--levelslockjson-before-any-training)）；一轮 densify 在对数尺度上最多把 onset
  区间减半，而 mixed 的中点不会缩小区间。Onset 和 collapse 只对这些档位和
  repeat 成立。2–4 个 repeat 只给出计数和 min–max：没有置信区间，没有显著性检验；"mixed" 的意思是
  用 n 个 repeat 不可复现。
- **确定性的种类。** `drift_scale`、`drift_yaw` 和 `blur` 在每个 repeat 中输入完全相同（repeat 之间只有训练 seed 不同）；`stride` 的 repeat 是不同的帧偏移。
- **不对种类排序。** 八种退化单位不同，档位之间不可比，因此不说任何一种比另一种
  "更敏感"。
- **深度** 是与 Kinect 传感器深度的一致程度，不是 ground-truth 几何；支持像素集合随
  条件变化（coverage 是 (c) 的一部分）。
- **fr1** 图像本身已含运动模糊和自动曝光：它的"干净"参照并不完全干净，这对
  `blur` 和 `exposure` 有影响。fr1 用公布的标定去畸变，深度图也用
  同一映射去畸变，前提假设是深度图已配准到原始彩色网格；TUM 自己的页面建议不要对预配准的深度去畸变。fr1 的干净深度检查通过了（深度比在 [0.95, 1.05] 内）。
- **帧率。** fr3 结果只对 WP1 的 1/10 帧抽样（186 个训练帧）成立，fr1 结果只对 1/2（215）成立。
- **漂移类。** 对齐评测只去掉最佳的刚体部分；区分"地图坏了"和"地图
  平移了"已记录在计划中，但没有运行。
- **模糊模型。** 用干净深度沿动捕轨迹对干净图像做前向 warp；曝光期间的遮挡和
  深度变化被忽略。
- **指标。** splatfacto 自己的 PSNR/SSIM/LPIPS(AlexNet)；WP1 和试点的数字（官方 3DGS 指标，LPIPS-VGG）
  只作参照。

## 3. `so3` arm 和 joint 格子

- **`so3` 干净参照低于 `fixed` 干净参照**（validation PSNR fr1 19.217 对 22.375 dB，fr3 21.891 对
  23.379 dB，对齐分数；[results.md §3](results.md#3-calibration-validation-primary-score)）。每个 `so3` 差值
  都相对 `so3` 干净参照计算：`so3` 某行 ΔPSNR 接近 0 意思是"与 `so3` 干净参照一样好"，而不是"与 `fixed` 干净参照一样好"。
- `so3` 结果是对这些输入打开位姿优化后的配对差值（同一条件、seed 和
  主机）。它们不被描述为一种校正，也不归因于某种机制。在最小的位姿档，
  优化后的训练 pose 离 ground truth 比输入 pose 更远（[results.md §6](results.md#6-pose-optimisation-so3-versus-fixed-poses)）。
- `so3` 只在粗档上以 k = 0, 1 运行（没有 densify 配对），且只针对位姿类。results.md 第 6 节表格中的 `fixed`
  列是档位结果（在 densify 档中包含 k = 2, 3），不只是配对的 run（S13-2）。
- **fr1 joint 格子只覆盖弱位姿误差。** joint 轴是 (a) 的最后稳定 / 第一个下降粗档；
  对位姿类来说是两个最小档（fr1 `pose_rot` 0.0263° / 0.107°，`pose_trans` 0.0221 cm /
  0.0947 cm），在这些档上平均 SSIM 几乎不变。全部 12 个格子中的"未检测到交互作用"只对这些格子成立；
  runbook 中的减半/细化后续步骤没有运行。

## 4. 执行事实和修订

下面各项都没有改变计划中的任何判据、阈值、档位、seed、训练设置或 run 集合。

| 项 | 发生了什么 | 对结果的影响 |
|---|---|---|
| V1 / O5 | 任何 GPU run 之前的计划修订：动态拉取队列、tool 尾部规则、campaign 按冻结规则推进 | 只影响调度 |
| O7, S05-1b, S05-2 | tool 的启动门槛按阶段复查；之后 tool 被移除（记录推送速度 ≈ 20 KB/s） | va 有一段时间单独运行 |
| O8, S05-4, S05-7, O12 | tool 以小批量推送重新加入；一次短暂的 ssh 错误先让它再次被移除，之后推送被重试 | 跨主机检查较晚运行（两次都 PASS） |
| O9, S05-5 | 记录完整性偶发错误 → 该 attempt 排除，用同一 seed 重试；规则：此类偶发错误自动重试一次 | 排除 1 个 attempt |
| O10, S05-6 | 在 run 进行中复制代码 → 该 attempt 排除；只在队列排空时复制，并强制执行 | 排除 1 个 attempt |
| O11, O14, S05-9 | 诊断出 va 变慢（共享主机）；va 上线程上限 8，nerfstudio 输出放在节点本地 | 每台主机的成本，耗时注意事项（[environment.md §4](environment.md#4-thread-setting-and-output-location-on-va-decision-o14)） |
| O13, S05-8 | tool 的参与变稳定（异步推送；若 tool 推送阻塞了 va 需要的输入，则在 va 上用同一 seed 重复） | 只影响调度 |
| O15 | (a) 对位姿类敏感，已记录，未修改 | 位姿类 (a) 的措辞；按 (a) densify 的局限（第 1 节） |
| O16 | tool 的 NVIDIA 用户态库于 2026-12-04 06:49:39–06:51:01 CET 被 unattended-upgrade 升级 | 排除 2 个 attempt，run 在 va 上重做；之后不再使用 tool（[environment.md §5](environment.md#5-tool-driver-event-decision-o16)） |
| S11-1, O17 | 计数为 406，而不是 campaign 报告中的 405（重复认领的 "skip" 覆盖了一条记录） | 计数已更正（[training.md §4](training.md#4-the-campaign)） |
| S11-3 | 1516 个只在 tool 上的文件（渲染图、`poses.npz`、tool run 的训练日志）不在 va 上；打分不用它们 | 图直接从 tool 读取（S12-1） |
| S11-4 | 恰好相等 q = q_min；一个格子因最后一位的一个单位被判为 degraded | 没有档位判定改变 |
| s13 审计（A7, S13-1…S13-5） | 22 个审计项，最终 21 PASS / 1 WARN：A7（O16 对基础设施故障的重新排队不是事先冻结的规则；这是一个已披露的偏差，事后无法冻结）；其他发现通过措辞、图注、一处图的轮廓和额外检查修正 | 没有改变任何数字、run、判定或协议 |

### 与团队 runbook 的差异（摘要）

计划列出了 29 处差异（R1–R29，计划 §12）；主要的有：

| Runbook | 本实验 | 原因 |
|---|---|---|
| fr3 stride 4，val 0 / test 4 | WP1 的 249 帧（1/10），test 0 / val 4 | 保留 WP1 的 test 集 |
| 自适应加倍，最多 5 个 repeat | 固定粗网格（6 档 × 2 个 repeat）+ 一轮 densify（≤ 4 个 repeat），投票表 | 预算（用户决定 D6） |
| 加倍（2×）的档位间距 | 从可分辨的起点到配置上限按几何级数取 6 档（r ≈ 1.9–4.4） | 用 6 档覆盖 onset 和 collapse（O1） |
| fr1 上做位姿优化，包括细化档 | 两个场景，只在粗档，2 个 repeat，同一主机和条件 | D7 |
| joint 2×2 + 减半/细化 | 只做 2×2 × k = 0, 1，轴取自粗网格 | D7 |
| 一块 RTX 4070，Windows | 两台 Linux 主机上三个槽位，跨主机检查 | D5, F5 |
| 换一个 seed 重试 | 用同一 seed 重试（保持配对） | S02-18 |
| 初始化 1 cm，≤ 200k 点 | WP1 的参数（2 cm，≤ 300k，0.1–5 m） | D2 |
| （runbook 中没有） | fr1 去畸变，深度保留还要求 coverage，额外的探索性 test 列 | S02-6, S02-2 |

## 5. 与试点（WP2 pose jitter）的关系

试点（`wp2-pose-jitter`）在 fr3 上用固定 pose、217 个训练帧、
不同的 split 和官方 3DGS 指标测量了旋转和平移抖动；它的 PSNR −1 dB 容忍度是旋转 0.25°、
平移 0.5 cm。WP2 v2 把同一容忍度定义用作判据 (b)：在 fr3 validation 上（`fixed`，对齐），
`pose_rot` 的 ℓ_tol 为 0.241°，`pose_trans` 为 0.683 cm，交点在 0.291° 和 0.746 cm。由于 split、
训练帧、指标实现和档位都不同，两者互为参照，而不是复现检验。

## 6. 结果没有说明的内容

- 不对八种退化排序；不声称位姿优化"修复"或"校正"了任何东西。
- 不对已测档位、repeat、场景和帧率之外做任何声称；没有置信区间或显著性检验。
- 不对 12 个 fr1 格子之外做任何交互作用声称。
- 成本数字按主机给出，不是性能指标。
