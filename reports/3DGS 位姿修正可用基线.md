# 用默认步长的联合优化作主基线

**建议把 L+Depth+E 作为"现行标准修正"的主基线，也就是训练 3DGS 时按 Nerfstudio 默认的位姿学习率 1e-4 联合优化位姿。** 它不能靠引用文献得到：列出的检索没有找到任何论文在 fr1/desk 或 fr3/long_office_household 上给定类似的抖动或漂移位姿、修正后再报分数。ORB-SLAM3 不能顶替它，因为文献没有拿 ORB-SLAM3 和"3DGS 修正给定位姿"比过，而且我们自己的 desk 数据方向相反。MonoGS 也不能直接对照，它不读给定的位姿。对 L+Depth+E，Method B 在 Clean 上高 2.66 / 1.21 dB（desk / office，下同），在 office 的三种 L5 抖动上高 0.38 到 1.31 dB；**desk 的三种 L5 抖动上各种子有正有负，只能写"相当"**。更稳的证据是训练位姿误差，Method B 在比过的条件上全部更低。漂移上的 L+Depth+E 正在训练，结论要等结果。若还要一个外部已发表的方法，抖动先跑 3R-GS，漂移先跑 2DGS-SLAM。

标记：【文献】论文或公开代码；【项目数据】我们的实验，除注明外是测试集 PSNR，三个种子先配对相减再取中位数；【推断】由前两者推出。"未核实"指调研笔记没能在原文确认的内容。

## 没有找到能直接引用的同数据同退化数字

【文献】三份独立的检索都没有命中"同数据、同类退化"。这只说明列出的检索没有找到，补充材料里的小实验可能漏掉。最接近的几项各差一个关键条件：

| 工作 | 相同之处 | 为什么不能放进我们的表 |
|---|---|---|
| [NAP3D](https://arxiv.org/html/2512.15080) | 同一个 fr3 序列，扰动到 ±10 cm、±5° | 地图用准确位姿训练，只定位单张图；没有 PSNR，只给两种方法之差 |
| [LGSBA](https://www.mdpi.com/1424-8220/25/13/4151) | 两个序列都有，先给位姿再用 3DGS 修正 | 输入是 ORB-SLAM 的真实误差，约 1 cm；没有说明训练测试划分和对齐 |
| [MonoGS 补充材料表 15](https://arxiv.org/html/2312.06741) | TUM，ORB-SLAM 位姿加离线 3DGS | 只有 TUM 平均；没有给定的带噪位姿 |
| [EliGSiR](https://arxiv.org/html/2609.20348) | fr3，真值位姿，留出视角，21.52 dB | 没有位姿误差；分辨率和划分没有写明 |
| [Look Gauss, No Pose](https://arxiv.org/html/2410.08743v1) | 混合抖动，每轴标准差 0.05，约 5.0° 和 8.7 cm【推断换算】，接近我们的 L5 | 数据是 Replica；先对齐，再优化测试位姿 200 步 |

评测协议的差别足以改变排名。我们直接用给定的评测位姿渲染，不对齐，也不优化测试位姿。[3R-GS 的代码](https://raw.githubusercontent.com/zsh523/3rgs/main/src/trainer.py)则先把测试相机对齐，再为每张测试图优化 100 步。【项目数据】这不是小事：验证集上先优化评测位姿再打分，步长为 H 的 A+Depth+E 在 Clean 和三种 L5 抖动上都反超 Method B，Clean 高 2.23 / 1.40 dB（[附录第 4 节](../wp4_final_results/APPENDIX.md)）。所以外部论文的 PSNR 不能和我们的同列，我们的优势也必须写明是"直接用给定位姿渲染"时的优势。

LGSBA 适合在正文里作定性引用。【文献，未核实】它在 fr1/desk 上把 PSNR 从 26.68 提到 28.11 dB，位姿误差却从 1.34 升到 2.15 cm；fr3 上 PSNR 从 27.83 到 28.62 dB。**位姿表在提取时错乱**：0.87 到 8.07 cm 那一行，一份笔记归给 fr3/long office，另一份认为序列不明，引用前必须看 PDF。可靠的只有作者自己的文字结论，即多数场景下绝对位姿误差变大（[LGSBA](https://www.mdpi.com/1424-8220/25/13/4151)）。

## ORB-SLAM3 只能当外部参照，不能代替标准修正

"ORB-SLAM3 优于标准 3DGS 修正，所以赢了它就赢了标准修正"这条推理，两步都缺依据。【文献】支持 ORB-SLAM3 的证据比的是完整 SLAM 的跟踪误差，不是修正。最有力的一张表是六个较难的 TUM 序列，ORB-SLAM3 平均 5.35 cm，耦合的 3DGS 系统 7.12 到 22.33 cm（[Dual Covariance GS SLAM](https://arxiv.org/html/2609.25746)）。综述也说多数辐射场方法在 TUM 上不如 ORB-SLAM2，用 ORB-SLAM3 等外部跟踪器的系统名列前茅（[Tosi 等](https://arxiv.org/html/2402.13255v3)）。

可是正好在我们的两个序列上，差距并不稳定。下表是各论文的 ATE（cm，对齐以后）：

| 系统 | fr1/desk | fr3/office | 来源 |
|---|---|---|---|
| ORB-SLAM3 | 1.53 | 0.90 | [Geometry-Aware Online Mapping](https://arxiv.org/html/2608.14902)，作前端 |
| ORB-SLAM3 | 1.72 | 1.70 | [Photo-SLAM](https://arxiv.org/html/2311.16728) |
| ORB-SLAM3 | 2.06 | 1.04 | [TAMBRIDGE](https://arxiv.org/html/2405.19614)，是否重跑不明 |
| ORB-SLAM3 | 2.4 | 无 | [Pi 5 benchmark](https://arxiv.org/html/2611.16472)，单次 |
| ORB-SLAM3 | **5.06** | 1.14 | [SEGS-SLAM](https://arxiv.org/html/2501.05242)，五次平均 |
| MonoGS | 1.50 | 1.49 | [原论文](https://arxiv.org/html/2312.06741) |
| MonoGS | 1.53 | 1.54 | [SEGS-SLAM 重跑](https://arxiv.org/html/2501.05242) |
| MonoGS | 1.41 | 1.69 | [InRaST 重跑](https://arxiv.org/pdf/2612.10725) |

**ORB-SLAM3 在 fr1/desk 上跨 1.53 到 5.06 cm，MonoGS 只在 1.41 到 1.53 cm 之间。** 3DGS 论文里常见的 1.60 / 1.00 cm 是 ORB-SLAM2 的，不能写成 ORB-SLAM3（[MonoGS](https://arxiv.org/html/2312.06741)）。

【项目数据】我们的结果同样不支持这个替代。ORB-SLAM3 减 L+Depth+E：

| 条件 | desk | office |
|---|---|---|
| Clean | −4.01 | −2.11 |
| 旋转抖动 L5 | −2.62 | +1.97 |
| 平移抖动 L5 | −3.36 | +0.63 |
| 混合抖动 L5 | −0.57 | +2.24 |

desk 上有具体原因：三次运行里有两次跟丢 2.9 秒，只覆盖 85.1 % 的训练帧（[实验记录](../experiments/wp4-v4-pilot/EXPERIMENTS.md)），规则文件也记下这两次有一段轨迹是错的（[规则](../experiments/wp4-v4-pilot/FROZEN_RULES_v4_pose.md)）。因此【推断】desk 上赢 ORB-SLAM3，部分是赢了一次跟踪失败，不宜当主要证据。office 上三次覆盖率都是 100 %，那里 ORB-SLAM3 是强参照：Method B 对它在旋转 L5 上低 0.29 dB，混合 L5 低 1.37 dB，平移 L5 高 0.51 dB（[正文数据](../wp4_final_results/README.md)）。

它仍值得保留，只是角色要写对。【文献】有论文把不用先验位姿的 GLOMAP 称为 "prior-free anchor"，和修正给定位姿的方法并列，再各自训练冻结位姿的 3DGS（[Kyriazis](https://arxiv.org/html/2608.21008)），和我们的设计几乎一样。没有找到用 ORB-SLAM3 担任这个角色的先例，所以这是我们的移植。它回答"只靠视频能做到多好"，而且用的是完整的 30 Hz 视频。

## MonoGS 可以引用，不能直接对照

【文献】MonoGS 是同时跟踪和建图的 SLAM，每帧从上一帧的估计出发，只有第 0 帧取数据集位姿（[代码](https://github.com/muskie82/MonoGS/blob/main/utils/slam_frontend.py)）。它没有回环，按 8 个关键帧的窗口优化（[论文](https://arxiv.org/html/2312.06741)）。于是【推断】除了第 0 帧，它的结果不随我们的抖动或漂移变化，和 ORB-SLAM3 是同一类参照，只是又多了一条常数线。

数字也不能同列。它的 ATE 是对齐以后只在关键帧上算的，PSNR 用自己估计的位姿渲染（[评测代码](https://github.com/muskie82/MonoGS/blob/main/utils/eval_utils.py)）。同一套系统在 TUM 上的 PSNR，原论文给 21.89 或 24.37 dB（不带或带球谐），RP-SLAM 重跑只有 17.95 dB（[RP-SLAM](https://arxiv.org/html/2412.09868)）。

有用的是它的补充材料：ORB-SLAM 位姿加离线 3DGS 在 TUM 上 25.44 dB，MonoGS 24.37 dB；作者却写两者渲染指标 "no significant difference"，Replica 上顺序还反过来，37.11 对 38.94 dB（[MonoGS](https://arxiv.org/html/2312.06741)）。它能证明"ORB-SLAM 位姿加 3DGS"是用过的参照流程，不能证明 ORB-SLAM3 更好，那一节也没有写明 ORB-SLAM 的版本。

## 默认步长的联合优化有先例，步长过大有害也有文献

把它称为"标准修正"有三条直接依据。【文献】3R-GS 为了公平，让对照的 3DGS 用同一套不准的位姿，并打开 gsplat 自带的位姿优化（[3R-GS](https://arxiv.org/html/2504.04294)）。"Rethinking 3DGS for Degraded Inputs"（预印本）研究位姿优化时，用的正是 Adam、学习率 1e-4、与 Gaussian 联合优化（[附录 E.1](https://arxiv.org/html/2611.38785)）。Nerfstudio 的 Splatfacto 给位姿优化器配的也是 1e-4，带 1000 步预热并衰减到 5e-7（[配置](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/main/nerfstudio/configs/method_configs.py)）。

措辞有两个限制。Splatfacto 默认**不**优化位姿，模式是 "off"（[代码](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/main/nerfstudio/models/splatfacto.py)），所以要写"打开以后的默认学习率"。1e-4 也不是各家统一的值，gsplat 示例的默认是 1e-5（[代码](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)）。

关于步长，Rethinking 给出了最清楚的曲线。【文献】没有注入误差时，位姿优化使 PSNR 低 0.74 dB，注入 0.5° 时高 5.87 dB。学习率从 3e-5 升到 1e-4、3e-4，"优化不赚不赔"的初始误差从 0.059° 升到 0.072°、0.101°，也就是**步长越大，越准的位姿越容易被改坏**。原因是训练早期 Gaussian 还没收敛，位姿梯度方向是错的。官方 3R-GS 也在 21 个场景中的 14 个上增大了准确位姿的旋转误差（[Rethinking](https://arxiv.org/html/2611.38785)）。

【项目数据】我们的方向一致：L+Depth+E 比 H+Depth+E 高 2.07 / 4.82 dB（Clean）、1.31 / 2.56 dB（旋转 L5）、3.11 / 2.42 dB（平移 L5）、0.81 / 1.36 dB（混合 L5）。但 H 的 1e-3 超出文献测过的范围，文献只解释准确位姿受损，没有解释 L5 上 H 为何仍然更差，后者只能作为我们自己的观察。结论很直接：**正文只和 H 比，会被认为把基线调弱了，应换成 L 或两者并列。**

换成 L 以后，Method B 还剩多少优势：

| 条件 | B 减 L+Depth+E，中位数 | desk 各种子范围 | office 各种子范围 |
|---|---|---|---|
| Clean | +2.66 / +1.21 | +2.63 到 +2.73 | +1.17 到 +1.23 |
| 旋转抖动 L5 | +0.23 / +1.31 | **−0.77 到 +1.01** | +0.62 到 +1.67 |
| 平移抖动 L5 | −0.32 / +0.38 | **−0.77 到 +0.09** | +0.10 到 +1.14 |
| 混合抖动 L5 | +0.99 / +1.30 | **−0.03 到 +1.11** | +0.87 到 +1.77 |

来源是[附录逐种子分数](../wp4_final_results/appendix_scores_per_seed.csv)。Clean 的优势来自"判断要不要修"：Method B 原样返回输入，联合优化则改坏了准确的位姿，这正是 Rethinking 描述的现象。

训练位姿误差更能说明"修正"本身（不对齐，均方根，[附录第 2 节](../wp4_final_results/APPENDIX.md)）：

| 条件 | L+Depth+E，中心 cm | Method B，中心 cm | L+Depth+E，旋转 ° | Method B，旋转 ° |
|---|---|---|---|---|
| 旋转抖动 L5 | 4.06 / 5.04 | 0.00 / 0.00 | 5.50 / 2.86 | 1.44 / 0.73 |
| 平移抖动 L5 | 3.73 / 5.96 | 1.86 / 2.56 | 1.34 / 1.02 | 0.01 / 0.01 |
| 混合抖动 L5 | 6.51 / 9.15 | 1.94 / 2.62 | 5.87 / 3.49 | 1.50 / 0.85 |

还有一处必须公开。【项目数据】步长 S（旋转 1e-3，平移 1e-4，也带 Depth+E）在 desk 上比 Method B 高 1.64 dB（旋转 L5）和 0.93 dB（混合 L5）；office 上仍是 Method B 高 1.60 和 0.77 dB。S 是调出来的，不是任何一家的默认，不影响"标准修正"的定义，但**不能写"优于所有联合优化"**。

L+Depth+E 又多了深度和对极两项损失，严格说是加强过的标准修正。【推断】这对基线大体有利，但不是处处有利：在 H 上，深度损失使 office 的 Clean 低 0.82 dB。本轮没有不带这两项的 L，所以要照实写成"默认学习率，另加深度和对极损失"，不能称为原版 Splatfacto。

## 若要自己跑外部方法，抖动选 3R-GS，漂移选 2DGS-SLAM

没有一个候选能同时覆盖两类误差。以下工时都是调研笔记的估计，没有装过或跑过任何一个。

| 用途 | 首选 | 备选 | 首选的主要风险 |
|---|---|---|---|
| 抖动 | [3R-GS](https://github.com/zsh523/3rgs)，1 到 2 天 | [Look Gauss, No Pose](https://github.com/Schmiddo/noposegs)，2 到 3 天 | L5 误差可能超出它的收敛范围；仓库没有许可证文件 |
| 漂移 | [2DGS-SLAM](https://github.com/PRBonn/2DGS-SLAM)，安装难度低到中 | [LoopSplat](https://github.com/GradientSpaces/LoopSplat)，需加一个分支 | 我们的帧太稀，可能跟丢；显存峰值 10.8 GB，偏紧 |

**抖动**这一项，笔记之间有分歧：一份首选 3R-GS，另一份首选 Look Gauss。我选 3R-GS，因为它最容易被认作现行方法（Rethinking 称它为最强的无位姿基线），基于 gsplat，安装风险低。读代码的那份笔记确认位姿来自普通的数组文件，可以换成我们的（[加载代码](https://raw.githubusercontent.com/zsh523/3rgs/main/src/datasets/mast3r.py)）。要转换匹配的格式，并去掉它打分时的对齐和测试位姿优化。若它在 L5 上发散，换 Look Gauss：后者测过接近 L5 的噪声，自带 TUM 读取器，代码默认也不对齐、不优化测试位姿（[渲染代码](https://raw.githubusercontent.com/Schmiddo/noposegs/main/render.py)），代价是编译多个 CUDA 扩展。

**漂移**需要回环，这两种方法都没有。2DGS-SLAM 有回环和位姿图，代码里已有开关 `use_odom_init_guess`，用给定位姿的相对运动初始化每一帧（[代码](https://github.com/PRBonn/2DGS-SLAM/blob/main/utils/slam_frontend.py)）。漂移几乎不破坏相对运动，所以适合；抖动会让相对运动的噪声变成 √2 倍，所以不适合【推断】。它对齐后的 ATE 是 1.84 / 1.97 cm（[论文](https://arxiv.org/html/2506.00970)），可以作文字参照。

无论跑哪个，公平的做法相同：输入同样的帧和同样的退化位姿，导出修正后的轨迹；需要摆放时只对着给定轨迹做一次刚体拟合，不碰参考位姿；再用我们的 Splatfacto 冻结训练和打分。2DGS-SLAM 最小的一组是两个场景乘以朝向漂移 L5、平移漂移 L5、一种 L5 抖动和 Clean，共 8 次运行加 8 次训练，先在 office 试一次。

漂移上的标准修正仍可先用 L+Depth+E。【文献】间接证据预示它修不好漂移：RigSplat 在注入漂移加抖动的真实驾驶数据上，逐图优化后的旋转误差比不修还大 31 %（[RigSplat](https://arxiv.org/html/2612.17894)）；RoMo-GS 在 TUM 上从 ORB-SLAM3 位姿出发，联合优化平均只把平移 ATE 降低约 2 %（[RoMo-GS](https://arxiv.org/html/2610.24605)）。【项目数据】更早的一轮里，不带 Depth+E 的 L 在朝向漂移 L4 和尺度漂移 L4 上比不修正低 0.3 到 1.1 dB（[规则 23.46](../experiments/wp4-v4-pilot/FROZEN_RULES_v4_pose.md)）。这是预期，不是本轮的结果。

## 结论

问题不必靠"ORB-SLAM3 比 3DGS 好"来绕开。可以站住的比较有三层：Frozen 说明退化有多大，L+Depth+E 是从同一套不准位姿出发的标准修正，ORB-SLAM3 是不看输入位姿的外部参照。LGSBA 和 MonoGS 放在文字里。需要补的只有两处：正在训练的漂移，以及 L 在 L3、L4 抖动上的空缺；后者不补，就不能对这两档说"优于标准修正"。

换成 L 以后，论文的主张也应该变窄，但更可信：**Method B 不损害准确的位姿，训练位姿修得更准，office 上渲染更好，desk 的重度抖动上与标准修正相当。** 漂移很可能是差距最大的地方，因为局部的光度优化没有回环，这一点等结果来定。可用的英文写法是："As the standard correction, camera poses are optimised jointly with the Gaussians at Nerfstudio's default pose learning rate of 1e-4, with additional depth and epipolar losses. ORB-SLAM3 ignores the given poses and serves as an external reference."
