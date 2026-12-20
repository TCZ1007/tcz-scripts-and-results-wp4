# Trust mask 只能止损，修不了位姿

**这个想法做得出来，但不该指望它解决第三轮的主要问题。** "训练时只用可信像素"在文献里是成熟路线，在干扰物基准上比 vanilla 3DGS 高约 2–4 dB；但所有先例都针对 transient distractors 并假设位姿已知，没有一篇在受控位姿噪声下测过，最接近的证据（UP-NeRF）反而显示：不确定性分支和位姿共享梯度时，旋转误差从 1.05° 升到 2.33°。时机上的明确推荐是**在位姿修正之后计算**：在 Robust 的轨迹 Y 上做静态的多视图深度一致性掩码，与位姿无关的像素线索取交集，相机冻结训练；修正之前只能用位姿无关线索，单独使用不构成鲁棒性方法；联合计算只在 NF 里、并且只 gate Gaussians 不 gate 位姿时才值得做。项目自己的数据说明第三轮的主导误差恰好是逐像素掩码看不见的两类：NF 的整图刚性偏移（无 GT 重锚定可恢复 +0.93 到 +3.09 dB）和 Robust 每帧约 2 cm 的非刚性误差（Clean 上比 Frozen 低 3.14 / 2.59 dB）。所以合理的预期是"减少重影和 Gaussian 膨胀"的小幅改善，量级很可能落在 0.263 dB 的重跑噪声以内。最省的验证方案是 54 次训练、约 7.7 GPU 小时；完整四变体方案是 104 次训练、约 15–17 GPU 小时。开 GPU 之前应先做零 GPU 的 CPU 预研究：如果掩码几乎保留全部像素，或者剔除的主要是纹理边缘，就不必再跑。

*证据标记：【文献】= 论文或官方代码里写明的事实；【项目数据】= 本项目第一到第三轮的记录、代码和结果表；【推断】= 调研者或本报告的推理，没有被直接测量过。术语上，优化里的 trust region 指"限制每一步走多远"，和这里"限制哪些像素算数"不是一回事，下文把后者叫 trust mask。*

## 先例都在处理干扰物，没有一篇在位姿噪声下测过掩码

【文献】训练时屏蔽或降权像素的方法可以分成四族，下表列出与本项目最相关的代表。成功的 3DGS 做法有四个共同点：**掩码是二值的**；**有 500–2000 步以上的预热**或渐进启用；掩码信号**与地图梯度解耦**（在冻结的 DINOv2 / Stable Diffusion 特征上训练一个 detach 的预测器）或事先算好；并且**显式修改了 adaptive density control 和 opacity reset**。

| 方法 | 掩码信号 | 何时生效 | 软 / 硬 | 对致密化和 opacity reset 的处理 | 针对什么 |
|---|---|---|---|---|---|
| RobustNeRF | 上一迭代的残差，中位数截断加空间平滑 | 从头在线 | 硬 | 不适用（NeRF） | 干扰物 |
| SpotLessSplats | 残差截断 + Stable Diffusion 特征聚类或 MLP | Bernoulli 采样、逐步退火 | 硬 | 关掉 opacity reset，加利用率剪枝 | 干扰物 |
| WildGaussians | DINOv2 余弦相似度 → 每图仿射 + softplus | 2000 步后；每次 reset 后暂停 500 步 | 硬 | 二值化以避免过度致密化 | 遮挡物（外观另建模） |
| RobustSplat | DINOv2 → MLP，残差加余弦监督 | 1 万步前低分辨率 | 软 | 致密化推迟到 1 万步，reset 从 1.5 万步开始 | transient |
| NeRF-HuGS | SIFT 匹配频次 + 5k 步 Nerfacto 残差 + SAM | 训练前算好 | 硬 | 不适用 | 干扰物 |
| UP-NeRF | 独立的 2D TransientNet | 权重在训练 10%–50% 之间从 0 升到 1 | 软 | 不适用 | pose-free 训练中的 transient |
| WildGS-SLAM | DINOv2 → MLP 的 β，梯度与地图 detach | 前 12 个关键帧不用 | 软 | — | 动态物体（SLAM） |

来源：([RobustNeRF](https://arxiv.org/html/2302.00833v1))、([SpotLessSplats](https://arxiv.org/html/2406.20055v2))、([WildGaussians](https://arxiv.org/html/2407.08447))、([RobustSplat](https://arxiv.org/html/2506.02751v3))、([NeRF-HuGS](https://arxiv.org/html/2403.17537))、([UP-NeRF](https://arxiv.org/html/2311.03784))、([WildGS-SLAM](https://arxiv.org/html/2504.03886v1))。

【文献】收益的量级是清楚的，但只在干扰物数据上成立。SpotLessSplats 在 RobustNeRF 和 On-the-go 场景上的平均 PSNR 为：3DGS **22.60**，纯残差过滤 **24.85**，加语义特征后 **26.08–26.11** ([SpotLessSplats](https://arxiv.org/html/2406.20055v2))；WildGaussians 在 On-the-go 上是 22.15 对 3DGS 的 19.30，训练时间 0.50 对 0.35 GPU 小时 ([WildGaussians](https://arxiv.org/html/2407.08447))。这里有两个对本项目不利的细节：纯残差掩码比语义特征掩码低 1.2 dB 以上；在没有干扰物的数据上，RobustNeRF 的质量和训练时间都"略低于" mip-NeRF 360，也就是说**丢像素本身有代价** ([RobustNeRF](https://arxiv.org/html/2302.00833v1))。调研没有找到任何论文报告掩码 3DGS 在 TUM fr1/desk 或 fr3/long_office_household 上的建图质量，也没有找到带注入位姿噪声的结果。

### 五种已知失败方式，前两种直接对应本项目的风险

【文献】第一是**对高频内容的确认偏差**：RobustNeRF 的截断估计器"在训练早期把细纹理误判为离群点"，加空间平滑之前 PSNR 只有 18.21 ([RobustNeRF](https://arxiv.org/html/2302.00833v1))；NeRF On-the-go 进一步指出它在中低遮挡场景里"保不住细节" ([NeRF On-the-go](https://arxiv.org/html/2405.18715))。第二是**空洞**：几乎在所有图里都被屏蔽的区域重建不出来 ([WildGaussians](https://arxiv.org/html/2407.08447))。第三是**与致密化和 opacity reset 的相互作用**：WildGaussians 发现软权重会放大梯度、引发"过度致密化"，所以改用二值掩码；SpotLessSplats 因为 reset"干扰残差分布跟踪"而直接关掉它 ([SpotLessSplats](https://arxiv.org/html/2406.20055v2))。第四是**阈值随场景变**：NeRF-HuGS 的 SfM 阈值在两个数据集之间差 20 倍 ([NeRF-HuGS](https://arxiv.org/html/2403.17537))，RobustNeRF 保留不到 50% 的损失时训练显著变慢 ([RobustNeRF](https://arxiv.org/html/2302.00833v1))。第五是 **SSIM 与掩码的配合没有定论**：nerfstudio v1.1.5 的 splatfacto 把 GT 和渲染图的被屏蔽部分同时置黑，再算 L1 和 SSIM，源码注释自己写着"This is a little bit sketchy for the SSIM loss" ([splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py))。

### 位姿相关的文献把"可信"放在位姿那一步，而不是地图那一步

【文献】这是整个调研里最重要的结构性发现。在 GS-SLAM 里，**跟踪（更新位姿）只用地图已经解释得好的像素，建图（更新地图）用全部有效像素**。SplaTAM 跟踪时只用轮廓值大于 0.99 的像素，去掉这个掩码后 ATE 从 0.27 cm 变成 115.80 cm；建图时则明说"不用轮廓掩码，因为我们要在所有像素上优化" ([SplaTAM](https://arxiv.org/html/2312.02126))。Gaussian-SLAM 在 **TUM fr1/desk** 上的消融是：跟踪不加掩码时 ATE 12.77 cm / PSNR 22.96 dB，加上 α 掩码和内点掩码后 2.50 cm / 24.32 dB ([Gaussian-SLAM](https://arxiv.org/html/2312.10070))。带位姿优化的 NeRF / 3DGS 也是同一模式：SPARF 在训练开始前一次性算好稠密匹配，只保留置信度不低于 0.95 的匹配来约束位姿，地图一侧的光度损失不加掩码，位姿在前 30% 迭代后冻结 ([SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738))。**本项目的想法是给地图更新加掩码，方向和这个惯例相反。**

【文献】唯一接近"掩码会不会把位姿误差藏起来"的定量证据来自 UP-NeRF：把与位姿隔离的 TransientNet 换成 NeRF-W 式的 transient 渲染加不确定性之后，旋转误差 **1.053° → 2.329°**，平移误差 0.129 → 0.314，PSNR 23.73 → 22.51 dB；这个变体同时改了别的模块，所以效应没有被完全隔离 ([UP-NeRF](https://arxiv.org/html/2311.03784))。经典直接法给出了同方向的证据：DVO 在四条 TUM desk 序列上的平均漂移是不加权 0.0588 m/s、Student-t 权重 0.0432 m/s，而硬截断的 Tukey 权重是 **0.1491 m/s，比不加权还差**，作者的解释是它"高估了离群像素的数量，丢掉了有价值的信息" ([DVO](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf))。

【文献】还要注意，这批文献大多看不到本项目的失败方式。BARF、NoPe-NeRF、CF-3DGS、InstantSplat、Robust Gaussian Splatting 评测新视角时都做测试时位姿优化，这会吸收地图的整体偏移。被吸收掉的差距很大：Robust Gaussian Splatting 的示例从 14.82 dB 变成 25.85 dB ([Robust GS](https://arxiv.org/html/2404.04211))，NoPe-NeRF 在一个 ScanNet 场景上从 17.24 dB 变成 32.47 dB ([NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388))。第三轮"不对齐、直接在给定测试位姿上渲染"的协议更严格，文献里的增益数字不能直接搬过来。

## L5 误差让整张图错位 40–70 px，掩码挑不出"好像素"

【推断，可自行验算】位姿误差到像素位移的换算很简单。旋转误差 δθ 造成的位移约为 f·tan δθ，**与深度无关**；平移误差 δt 造成的位移约为 f·|δt|/Z，远处像素受影响小。LSD-SLAM 对残差噪声给出了同样的结论（"纯旋转时深度噪声不影响残差"）([LSD-SLAM](https://jakobengel.github.io/pdf/engel14eccv.pdf))。代入第三轮的误差水平和内参（fr1 的 fx≈546.8，fr3 的 fx≈535.4，见 ([DECISIONS.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>))）得到下表；深度取 1.5 m 是假设。

| 误差来源 | 大小 | 图像位移（约） |
|---|---|---|
| Rotation L5，fr1 | 7.34° RMS | 图像中心 70 px，角上约 100 px |
| Rotation L5，fr3 | 4.44° RMS | 图像中心 42 px，角上约 60 px |
| Translation L5，fr1 | 7.46 cm | Z=1.5 m 处 27 px，Z=4 m 处仍有 10 px |
| Translation L5，fr3 | 12.6 cm | Z=1.5 m 处 45 px，Z=4 m 处仍有 17 px |
| Mixed | 2° + 3 cm | 旋转 19 px + 平移 11 px（Z=1.5 m） |
| Robust 修正后的残余 | 1.8–2.6 cm、0.7–1.2° | 约 6–11 px |
| WP2 的 1 dB 交叉点 | 0.323° / 0.831 cm | 约 3 px |

WP2 的交叉点来自 ([WP2 results.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp2-pose-jitter/docs/results.md>))，换成像素是本报告的换算。这张表有三个含义。第一，**在 L5 下没有"位置正确的像素子集"可以保留**：旋转让每个像素都偏几十像素，平移即使在 Kinect 有效量程的最远端也偏 10 px 以上。第二，光度残差近似等于图像梯度乘位移，所以对地图伤害最大的像素和携带位姿信息最多的像素是同一批——高梯度的边缘和纹理。按误差传播推出的最优软权重是 w = 1/(σ_I² + ∇Iᵀ Σ_d ∇I)，在 L5 下它退化成"只学平坦区域的颜色"，纹理只能靠修正位姿拿回来。第三，Robust 修正之后的残余大约是 WP2 容忍度的两到三倍，这时残差掩码会把大部分边缘判为不可信，换来的是一张更糊的地图。DSO 的经验数字支持这个量级判断：图像线性化只在 1–2 px 半径内有效 ([DSO](https://arxiv.org/abs/1607.02565))。

【推断】更根本的限制是 **gauge**。把整张地图和所有训练相机一起做一个刚体变换，每个训练像素的残差都不变；逐像素权重只是给这些不变的残差乘系数，所以任何掩码、任何训练损失都看不见整体偏移。只有锚（位姿先验、固定参考帧）或者第三轮的评测协议本身能看见它。【文献】Robust Gaussian Splatting 直接把位姿优化后的世界坐标系漂移叫作"gauge freedom" ([Robust GS](https://arxiv.org/html/2404.04211))；nerfstudio v1.1.5 的相机优化器只有一个很弱的非平方范数惩罚（平移 1e-2、旋转 1e-3，对所有相机取均值），所有相机一起平移和各自平移的代价相同 ([camera_optimizers.py v1.1.5](https://github.com/nerfstudio-project/nerfstudio/blob/v1.1.5/nerfstudio/cameras/camera_optimizers.py))。

### 项目自己的数据说明三种方法的误差都不在像素层面

【项目数据】**NF 的问题是刚性偏移。** O12 分析里，对 NF 模型做无 GT 的整图刚体重锚定，PSNR 在四个核心条件上提高 **+0.93 到 +3.09 dB**，相机中心 RMSE 改善 0.66–1.27 cm ([results.md §4](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。在 Rotation L5 上输入相机中心是准确的（Frozen 的中心 RMSE 为 0.00），NF 却把中心移动了 6.19 / 5.39 cm，说明它用平移去补偿旋转 ([results.md §3](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。从评分记录计算，Clean 上 NF 的不对齐中心 RMSE 是 1.97–2.07 cm（fr1），对齐后的 ATE 是 1.12–1.13 cm，约一半误差是刚性的 ([val_record.json 示例](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/runs/fr1_clean_k3_nf/eval_v3/val_record.json>))。

【项目数据】**Robust 的问题是逐帧的非刚性误差，而且无 GT 的一致性信号几乎看不见它。** Robust 的对齐 ATE 与不对齐 RMSE 几乎相等（fr1 Clean 为 2.31–2.34 对 2.39–2.44 cm），轨迹在同一场景的所有条件下几乎相同（fr1 为 2.41–2.48 cm），Clean 上比 Frozen 低 **3.142 / 2.588 dB** ([results.md §3](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。但位姿图求解后的边残差很小也很均匀：12 个求解记录里，归一化残差的中位数是 0.185–0.205，超过 Huber 阈值的边只占 0.2–1.1%，每帧平均残差的 90 分位只有 0.36–0.40 ([solve_record.json 示例](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/outputs/fr1/traj/fr1_clean_k3_robust/solve_record.json>))。【推断】Y 和它自己的深度边是自洽的，所以在 Y 下做深度一致性检查会保留几乎所有像素；这是"修正之后算掩码"这条路最主要的风险——它可能是个空操作。

【项目数据】第一轮 pilot 已经给过一次同类警告。E0 的纯深度位姿 BA 得到深度上自洽的位姿，用它建图却比 clean fixed 低约 2.6 dB，交接文档的原话是"only depth-consistent poses are photometrically inconsistent" ([HANDOFF.md](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>))。此外，项目里已有的"可靠性"开关效果都很小：`blur_weight` 在 smoke 里 PSNR 不变（15.5 对 15.6），深度损失在 drift_scale 上只有 +0.15 ± 0.06 dB ([SUMMARY.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/SUMMARY.md>))、([HANDOFF.md](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>))。而第三轮同格重跑的差异最高到 **0.263 dB / 0.320 cm**，判定阈值是 0.3 ([results.md §10](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。

## 时机：在 Robust 修正之后算静态掩码，联合时只 gate Gaussians

【文献】经典的直接法 VO、RGB-D 融合和 MVS 系统把像素可信度分成三层，各自有固定的时机。**位姿之前**只算与位姿无关的东西：DSO 的梯度选点、深度有效性、传感器噪声模型。**与位姿联合**的是每次迭代重估的鲁棒权重，用重尾分布（Huber、Student-t）而不是硬截断，并配合由粗到细的日程：DVO 每个 IRLS 迭代重估权重和尺度 ([DVO](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf))。**位姿收敛之后**才做验证、剔除和地图融合：BundleFusion 在算出对齐后再做稠密验证，并在位姿变化时把帧按旧位姿"去融合"、按新位姿重新融合 ([BundleFusion](https://arxiv.org/abs/1604.01093))；GLORIE-SLAM 和 Splat-SLAM 在跟踪和 BA 之后，才用"至少在另外两个关键帧里重投影一致"来决定哪些深度可以用于建图 ([Splat-SLAM](https://arxiv.org/html/2405.16544))。调研没有找到直接消融"掩码在位姿修正之前、之后或同时计算"的论文，下面的推荐建立在这些间接证据加项目数据上。

| 时机 | 有效信号 | 依据 | 主要风险 | 结论 |
|---|---|---|---|---|
| 修正之前（基于输入位姿 X） | 只有位姿无关线索：饱和、模糊、深度有效性、3D-RANSAC 的匹配离群证据 | 经典系统的第一层；NeRF-HuGS 的 SfM 匹配频次不依赖位姿 | 同一场景所有条件的图像相同，掩码也相同，**不可能响应注入的位姿误差**；用 X 做多视图一致性只会量到位姿误差本身（Mixed 下也有约 19 px） | 只作为先验掩码参与组合，不单独作为方法 |
| 修正之后（基于 Robust 的 Y，相机冻结） | Y 下的多视图深度一致性，可选曝光不变的颜色一致性 | GLORIE-SLAM / Splat-SLAM / BundleFusion 的"先位姿、后融合"；所有干扰物掩码方法都是在固定位姿下验证的 | Y 与自身深度边自洽，深度一致性可能几乎不剔除像素；颜色一致性主要剔除纹理边缘；对跨视图一致的系统误差无感 | **推荐，作为主实验** |
| 联合（NF 训练中重估） | 训练残差，或用当前相机重算的几何一致性 | 只有 UP-NeRF 和 WildGS-SLAM 两个可行先例，都靠延迟启用加梯度隔离 | 残差掩码剔除的正是携带位姿信息的边缘像素；掩码与误配准的视图可以互相"自洽"而停在错误位姿；动不了刚性偏移 | 只做"只 gate Gaussians"的版本，作为次要对照 |

**推荐是第二行，具体形式是"位姿无关先验 ∧ Y 下一致性"的静态掩码，配 Robust 的冻结相机训练。** 理由有三条。【推断】其一，它是唯一一个信号有效且没有反馈回路的时机：相机冻结，掩码只 gate Gaussians 和曝光增益，不会出现掩码和位姿互相迁就的问题。其二，它最便宜：掩码每格算一次，估计 CPU 约 1 分钟【推断，未实测】，而冻结相机的训练时间不变【项目数据】（Robust 的 P-map 中位 475.3 s 对 Frozen 471.0 s）([results.md §8](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。【项目数据】其三，另一条路已经有反面证据：在 Y 之上再开位姿优化（Robust+NF − Robust，Mixed）是 −0.072 / −2.113 dB，判定为不稳定、fr3 更差 ([results.md §3](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。

对这个推荐要保持清醒：【文献】Splat-SLAM 的消融显示，一致性过滤把几何精度从 18.71 cm 改善到 2.64 cm，PSNR 却几乎不动（36.21 对 36.17 dB）([Splat-SLAM](https://arxiv.org/html/2405.16544))。也就是说，即使掩码做对了，它改变的更可能是深度指标而不是 PSNR。

联合方案如果要做，必须照抄可行先例的四条做法。【文献】延迟启用（UP-NeRF 的权重在训练 10%–50% 之间才升起来；WildGS-SLAM 前 12 个关键帧不用；SpotLessSplats 强调"初始残差是随机的，必须逐步施加掩码"）；掩码预测与地图梯度 detach；位姿梯度来自不加掩码的像素（SplaTAM 和 MonoGS 的跟踪与建图用不同像素集）；位姿在固定预算后冻结。【项目数据】stock splatfacto 每步只有一次 backward，相机位姿只通过渲染图进入损失，所以直接往 `batch["mask"]` 里塞掩码会**同时 gate 位姿梯度**——这正是要避免的配置，只能作为对照臂。

## 落地：约 200 行代码、54 到 104 次训练、7.7 到 17 GPU 小时

以下的信号定义、阈值和变体名都是调研者的提案【推断】，接入点和成本单位来自代码与第三轮记录【项目数据】。所有阈值必须在任何训练之前冻结。

### 信号：Y 下的点到面一致性为主，位姿无关线索为辅

主信号（记作 TR-b）这样算：对训练帧 i 和它在位姿图里被接受的每个邻居 j（间隔 1 / 3 / 10 帧），把 i 的配准深度以步长 2 反投影，用 Y_j⁻¹Y_i 变换并投影到 j，按投影关联找到 j 深度图上的对应点，点到面距离不超过 **τ_d = 5 cm**（与 3D-RANSAC 的内点阈值相同，不需要另调）就记一票"一致"；被遮挡或出视野的点不投票。trust 等于一致票的比例，硬掩码取"至少 50% 一致"。**没有票、没有有效深度的像素一律默认可信**：TUM 深度的空洞恰好落在遮挡边界和反光表面上，如果把"没有证据"当成"不可信"，被剔除的就是携带细节的边缘，而且在所有视图里都被屏蔽的区域测试时只会渲染出初始点或背景色，第三轮的全图评分会直接扣分。可选的颜色一致性必须对曝光不变（例如 7×7 NCC），因为 fr1 有真实的自动曝光（学到的增益标准差 0.30 EV）([HANDOFF.md](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>))。

辅助信号（TR-a）是位姿无关的：饱和像素（任一通道 ≥ 250 或全部 ≤ 5），以及 3D-RANSAC 离群匹配点用高斯核（σ≈16 px）投出的"不信任"票。它在同一 (场景, 种子) 的所有条件下相同，只和 TR-b 取交集使用。联合版本（TR-c）用 detach 的逐像素残差，9×9 盒滤波，按帧中位数归一化后截断或用 Cauchy 权重，每张训练图维护一个 1/4 分辨率的 EMA，从第 6000 步（训练升到全分辨率时）开始生效。

【项目数据】一个零成本但预期无效的变体值得知道：直接用已经落盘的每帧边残差做逐帧权重。由于每帧平均残差几乎均匀（90 分位约 0.4），这个权重接近常数，它的价值是当对照而不是当方法。

### 接入：走项目自己的 hook，不走 `mask_path`

【项目数据】掩码可以从两条路进训练。nerfstudio 原生的 `mask_path` 只支持二值 PNG，要求每一帧都有，而且在第三轮意味着往 N2 白名单包里加新文件，`TRAIN_PKG_FILES`、`Y_PKG_EXTRA`、manifest 和 `verify_pkg` 都要改 ([proto.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/proto.py>))。**推荐走项目已有的 hook**：`RobustDataManager._load_images` 已经在给每张缓存的训练图挂 `sharpness_rel` 这样的逐帧张量（`data.py` 第 233–250 行），`RobustSplatfactoModel.get_loss_dict` 已经在 stock 损失之后重标 `main_loss` 并追加深度、曝光、对极等项（`model.py` 第 273–290 行），缓存字典里的任何键都会经 `next_train` 进入 `batch` ([data.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/data.py>))、([model.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/methods/model.py>))。

【推断】具体改动是四处。数据管理器加配置项 `trust: off|file|ycons|sat`，在 `_load_images` 里给每张图挂 `c["mask"]`（bool）或 `c["trust"]`（软权重），并把每帧保留率和掩码的 sha256 写进运行记录。模型加 `trust_mode: off|stock|weighted|gauss_only`，在 `get_loss_dict` 里重建损失。`cli.py` 和新一轮的 methods 文件加对应的键。测试加三条：trust 关闭时配置等于第三轮配置（照 `tests/test_v2_config_equiv.py` 的写法）、全 1 掩码在数值上复现 stock 损失、fr1 的掩码尺寸是 639×479。公共管线约 60–100 行，TR-b 约 120 行，联合的两个版本约 30 和 60 行。

TR-b 最省事的计算位置是 **P-map 进程里、数据管理器初始化时**：robust 包里 dataparser 给出的相机就是 Y，帧池里有每张训练帧的配准深度，不需要改包、不需要新的沙箱角色，现有的访问检查照常覆盖。【项目数据】有一个必须注意的坑：第三轮的训练命令没有传 `--depth-unit-scale-factor`，nerfstudio 的默认值是 1e-3，而 TUM 深度是 5000 对应 1 m，所以经 nerfstudio 元数据读深度的任何变体都要显式传 0.0002，否则深度会大 5 倍 ([train_v3.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/train_v3.py>))。投影关联和点到面残差可以从第一轮 pilot 的 `prelim/depth_pose_ba.py`（第 48–66、146–179 行）移植，但它原样会读 clean 位姿来报告 ATE / RPE，移植前必须删掉这部分，否则过不了第三轮的 N1 访问检查 ([depth_pose_ba.py](<F:/ETH/Vision Algorithm/3DGS/prelim/depth_pose_ba.py>))。需要匹配缓存的那部分 TR-a 只能在 P-solve 里算：`ransac()` 本来就返回内点索引，但 `solve.py` 目前只把 `n_inliers` 存进 `edges_solve.npz`，补存内点索引是很小的改动 ([solve.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/solve.py>))。

"只 gate Gaussians"的联合版本需要两条梯度路径：先算不加掩码的 L_full 和加掩码的 L_trust，用 `torch.autograd.grad(L_full, [pose_trans, pose_rot], retain_graph=True)` 取位姿梯度，再照 N12 首帧锁的写法在 `pose_trans` / `pose_rot` 上注册一次性 hook，在 trainer 对 L_trust 的那次 backward 里把位姿梯度替换掉 ([lock.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/v3/lock.py>))。加掩码的 backward 要放在最后，因为 gsplat 的 `means2d.absgrad` 是赋值而不是累加，最后一次 backward 决定哪些像素驱动致密化。额外开销估计是 NF 训练墙钟的 +20–60%，没有实测，需要 2000 步 smoke 量一下。

第一轮 pilot 的脚本同样能用。【项目数据】第一轮和第三轮代码包里的 `methods/model.py` 只差第二轮加的对极项和记录，所以同一套 hook 在 `robust3dgs.wp2.train --method <新键>` 下直接生效，WP2 的 wrapper 在方法用到深度文件时已经会传 `--depth-unit-scale-factor 1/5000`，`run.sh` 的 200 步 smoke 可以原样用来验数据流 ([formal/run.sh](<F:/ETH/Vision Algorithm/3DGS/formal/run.sh>))、([wp2/train.py](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/Towards_Robuster_3DGS/robust3dgs/wp2/train.py>))。【推断】但 pilot 没有 Robust 的 Y，评分用的是对齐后的 local / localw / tto 而不是第三轮的原位渲染，所以它适合做 smoke 和位姿无关掩码的快速试验，正式判定应在第三轮协议下做。

### stock 掩码在 v1.1.5 里有六个副作用，至少要处理三个

【项目数据，读代码得到，未实测】把掩码交给 stock 路径会发生这些事：SSIM 在置黑的图上算，掩码边界处的窗口会看到人为的黑边；L1 仍然对全部像素取均值，不按掩码面积归一化，保留率低的帧被隐式降权；gsplat 1.4.0 的 `DefaultStrategy` 对视图里半径大于 0 的每个 Gaussian 都把 `count` 加 1，梯度却只来自未屏蔽像素，所以被屏蔽区域的平均梯度被稀释、致密化变少；opacity reset 每 3000 步把不透明度压到不超过 0.2，只被屏蔽像素看到的 Gaussian 之后得不到梯度、恢复不了；训练前 6000 步按 4×、2× 降采样，二值掩码在边界上变成分数值；掩码还会同时 gate 位姿和曝光增益的梯度 ([splatfacto.py @6b60855](https://github.com/nerfstudio-project/nerfstudio/blob/6b60855003011b2ca23c2fe3f8e2ca6314c69924/nerfstudio/models/splatfacto.py#L696-L743))、([gsplat default.py v1.4.0](https://github.com/nerfstudio-project/gsplat/blob/v1.4.0/gsplat/strategy/default.py#L203-L254))。

【推断】建议的处理是：L1 改成按 Σw 归一化的加权 L1；SSIM 改成逐像素 SSIM 图乘掩码再按未屏蔽面积归一化，这是 WildGaussians 和 T-3DGS 的做法 ([T-3DGS](https://arxiv.org/html/2412.00155v2))，更简单的退路是 SSIM 保持在全图上算，但那样 20% 的损失仍来自不可信像素；掩码用二值而不是软权重；保证每个区域至少在一部分视图里可信。种子 Gaussian 的初始不透明度正好等于剪枝阈值 0.1，没被可信像素看到的种子会不会在第一次 refine 被剪掉取决于 float32 舍入，应在 smoke 里确认。

### 对照：随机块掩码和逐帧权重缺一不可

【推断】只比较"加掩码"和"不加掩码"分不清三种解释：像素少了、帧的权重变了、还是掩码的位置真的有信息。所以主变体 `robust_trb`（Robust 加静态 TR-b，可与 TR-a 取交集）需要两个对照：`robust_rnd` 用 32×32 的随机块掩码，逐帧匹配 `robust_trb` 的保留率；`robust_fw` 把每帧的平均权重作为常数逐帧权重施加。联合方向是 `nf_trc_g`（只 gate Gaussians）对 `nf_trc_gp`（stock 路径，同时 gate 位姿）。可选的 `frozen_trb` 在 Clean 上最有诊断价值：那里 X 就是准确位姿，掩码标出的只能是非位姿原因，标出的比例很大就说明掩码主要由传感器驱动。另外需要两次等价性运行（`robust_ones`、`nf_ones`，全 1 掩码过新代码），结果必须落在同格第三轮运行的重跑差异（0.263 dB / 0.320 cm）之内，这是闸门不是结果。

判定沿用第三轮冻结的规则：【项目数据】种子 k3–k5，val 上判定，"成立"要求两个场景的 6 个配对差同号且每个场景的中位数达到 0.3 dB / 0.3 cm，Clean 上的"保持"要求每场景 PSNR 中位下降不超过 0.2 dB、共同支撑深度 MAE 增加不超过 5 mm、覆盖率下降不超过 1 个百分点，test 只评一次 ([DECISIONS.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/refine-logs/DECISIONS.md>))。【推断】主比较是 `robust_trb − robust`（轨迹按构造完全相同，只看图像和深度指标）；特异性比较是 `robust_trb − robust_rnd` 和 `robust_trb − robust_fw`；NF 方向的任何增减都要在 O12 式的刚体重锚定之后再读一遍，否则掩码可能只是因为挪动了偏移量而显得好或坏。

### 次数和 GPU 小时

【项目数据】成本单位来自第三轮：84 次训练加 val 评分用了 11.44 GPU 小时，即**每次训练约 0.136 小时**；峰值显存 758–1324 MB；整轮用了 20.58 小时，上限 32 小时 ([results.md §8](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))。【推断】按这个单位估算如下。

| 方案 | 内容 | 训练次数 | GPU 小时 |
|---|---|---|---|
| 精简（只验证推荐的时机） | 闸门 6 次 + `robust_trb`、`robust_rnd` × 4 条件 × 2 场景 × 3 种子 + test 一次 | 54 | 约 7.7 |
| 完整四变体 | 闸门 6 + 等价性 2 + `robust_trb`、`robust_rnd`、`nf_trc_g`、`nf_trc_gp` × 24 格 + 双 backward 开销 + 重锚定评分 + test | 104 | 约 15–17 |
| 可选加项 | `robust_fw` 或 `frozen_trb`，各 24 次 | 各 +24 | 各 +3.3 |
| 基线无法复用时 | 重训 Frozen、NF、Robust 的 72 次 | +72 | +9.8 |

CPU 侧是 TR-b 每格约 1 分钟共 24 格、TR-a 每个 (场景, 种子) 约 1 分钟共 6 次，都是估计值，没有实测。最后一行是一个真实的不确定性：第三轮的 `Y.npz`、`edges_solve.npz`、匹配缓存和 checkpoint 没有镜像到本地，只在主机的 `/data/vamr/wp4v3/` 下，开工前要先确认它们还在。

**建议的顺序是先花零 GPU。** 第一步，在 CPU 上对 24 格算出 TR-b 和 TR-a，统计每帧保留率和被剔除像素的空间分布；这是目前完全没有的数据。第二步，在评分侧（可以读 GT，但结果绝不能回流到阈值）把无 GT 掩码与"用 GT 位姿重算的不一致图"对比，报告"不信任"的精确率和召回率，并事先写好开 GPU 的条件。第三步，把现有的第三轮 Robust 模型在它们自己的训练相机 Y 上渲染一遍（每个模型约 1 分钟 GPU），看训练残差和 Gaussian 数与 Frozen-Clean 的差别——这能把 Robust 在 Clean 上的缺口拆成"训练帧互相不一致造成的模糊"（掩码管得到）和"地图建在 Y 坐标系里的错位"（掩码管不到）两部分。只有前一部分占比可观时，精简方案才值得跑。

## 能压重影和 Gaussian 膨胀，动不了 3 dB 的位姿缺口

下表把第三轮暴露的问题逐个对到 trust mask 上。"证据"列是项目数据，"判断"列是推断。

| 第三轮的问题 | 证据 | trust mask 的作用 |
|---|---|---|
| NF 的整图刚性偏移 | 重锚定恢复 +0.93 到 +3.09 dB | **不能解决**：残差对整体刚体变换不变，任何逐像素权重都看不见 |
| NF 用平移补偿旋转 | Rotation L5 上中心被移动 6.19 / 5.39 cm | **不能解决**；只保留远处或中心像素的掩码还会让旋转和平移更难区分 |
| Robust 在 Clean 上低于 Frozen | −3.142 / −2.588 dB，逐帧误差约 2 cm | **基本不能**：掩码移不动地图；只能减少不一致监督造成的重影，占比未知 |
| Robust 在漂移条件下不降误差 | Scale L4 为 3.08 / 3.69 cm，方法没有回环 | **不能解决**：跨视图一致的误差通过一致性检查 |
| Frozen 在扰动条件下的重影和 Gaussian 膨胀 | Rotation L5 上最多 477,901 个 Gaussian，中位约 0.19–0.23 M | **可能改善** Gaussian 数和重影；但 L5 下没有正确子集，PSNR 上限很低 |
| Frozen 在 Clean 上 | 位姿准确，20.70 / 21.65 dB | **只会丢信息**，"保持"规则会成为约束 |
| 真实模糊和自动曝光 | val 照片约 16 ms 运动模糊；增益标准差 0.30 EV | 属于逐帧效应，已有曝光增益和 `blur_weight`；逐像素掩码的边际很小 |

数据来源：([results.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>))、([HANDOFF.md](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>))。

【推断】有一处对掩码有利的反方论据值得认真对待：即使位姿完全准确，fr1/desk 的图像本身也不是像素级对齐的。按 TUM 给出的平均运动速度（fr1/desk 为 0.413 m/s、23.3°/s）([TUM 序列统计](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download))，RGB 与深度半帧的时间差对应约 3.7 px，彩色相机的卷帘快门（BAD SLAM 估计约 26.1 ms）([BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)) 对应上下约 5.8 px 的倾斜，与 WP2 的 1 dB 容忍度同量级；fr3 运动慢一半，影响也小一半。这说明按帧速度或按行的可信度在 Clean 上也有物理依据。但它是逐帧、逐行的效应，不是逐像素的，而且项目里逐帧清晰度加权的 smoke 结果是 PSNR 不变。

## 结论

这次调研改变的不是"掩码能不能做"的判断，而是"可信"应该放在哪个粒度、哪一步的判断。想法的字面形式是逐像素的，而第三轮的三类误差分别在地图层面（NF 的 gauge）、帧层面（Robust 每帧约 2 cm）和传感器时序层面（fr1 的卷帘和异步），没有一类在像素层面。文献和经典系统把可信度用在位姿那一步、让地图吃全部像素，这个方向对本项目更有指导意义：对 NF 真正对症的是给位姿加几何（深度）残差、加带协方差的位姿先验和显式的 gauge 锚定；对 Robust 是回环或更强的位姿图约束。这些是推断出的方向，不在本次调研的验证范围内。

因此 trust mask 这一轮最有价值的产出很可能是诊断而不是涨点：CPU 预研究给出的保留率、无 GT 掩码对 GT 不一致图的精确率和召回率、以及 Robust 模型在自身训练相机上的残差，三者合起来能第一次回答"Robust 在 Clean 上丢的 3 dB 里有多少来自不一致监督"。如果答案是"很少"，就可以用不到一小时的 GPU 关掉这条线；如果答案是"可观"，7.7 GPU 小时的精简方案加两个对照就足以在冻结协议下给出干净的结论。两种结果都比直接跑完整方案更划算。
