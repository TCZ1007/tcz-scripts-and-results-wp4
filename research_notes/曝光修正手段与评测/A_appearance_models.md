# 逐图曝光 / 外观补偿模型（NeRF 与 3DGS）：参数化、held-out 视图取值、增益与评测协议、失败模式、nerfstudio 1.1.5 / gsplat 1.4.0 可用性

本笔记不重复早先调研已覆盖的内容：WildGaussians 由嵌入生成逐图仿射的机制，以及 TUM val 帧学到的增益标准差 0.30 EV，见 [3DGS trust region 可行性.md](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>)。

协议记号：
- **【中性】**：测试视图不带任何逐视图外观信息（零码、恒等或均值码，逐条注明），与本项目的评分口径一致。
- **【预测】**：不用测试像素，由模型给出测试视图的参数（PPISP 控制器读渲染图，IBGS 用最近训练视图，Block-NeRF/RawNeRF 用记录的曝光）。
- **【半图TTO】**：在测试图左半拟合逐图参数，在右半打分（NeRF-W 协议）。
- **【全图TTA】**：在整张测试图上拟合。
- **【CC】**：打分前用 GT 对渲染做颜色对齐。

文中 "Δ" 均为笔者按原表数字算出的差值。

## 1. 方法族与参数化：每族学什么，held-out 视图渲染时拿到什么参数

### Takeaway
共六族：
- (A) 逐图标量曝光：线性域有 ADOP、RawNeRF、PPISP；sRGB 域有 MonoGS 的 exp(a)·I+b。
- (B) 逐图仿射颜色：3DGS 官方的 3×4、Robust GS、WildGaussians、Luminance-GS 的 3×3。
- (C) 逐图潜码 + MLP：NeRF-W 48 维、Block-NeRF 32 维、nerfacto 32 维、Splatfacto-W 48 维、gsplat app_opt 16 维、VastGaussian 64 维 + CNN；GS-W 从参考图编码外观。
- (D) 逐图双边网格（BilaRF，每格一个 3×4 仿射，用亮度作引导）。
- (E) 物理相机 / ISP 模型：ADOP、PPISP、RawNeRF、HDR-GS、Luminance-GS 曲线、EvenSplat 光照分解。
- (F) 为新视图预测参数：PPISP 控制器、IBGS 最近视图回归。

论文报告的数字里，held-out 视图大多用两种处理：
- 用测试像素拟合（【半图TTO】、【全图TTA】或【CC】）；
- 直接丢掉外观模块，等于恒等或【中性】（VastGaussian、BilaRF、splatfacto 双边网格、EvenSplat、MonoGS）。

不看测试像素、又能给出逐视图参数的，只有 PPISP 控制器、IBGS，以及依赖元数据的 Block-NeRF、RawNeRF、HDR 类。

### Cited Findings

**A. 逐图标量曝光 / 增益**
- PPISP 给每帧一个可优化标量 Δt，作用为 I = L·2^Δt，在线性辐射上、CRF 之前生效。新视图有两种取法：w/ ctrl. 由控制器预测，w/o ctrl. 用零修正 — [PPISP](https://arxiv.org/html/2601.18336)
- ADOP 把 HDR 输出除以 2^EV_i。有 EXIF 时，EV_i 初始化为 log2(f²/t)+log2(S/100) 减去全体图像的平均 EV，否则初始化为 0。处理顺序为 exposure → white balance → vignetting → CRF。论文没说新视图怎样选曝光或白平衡；评测时先对测试图重新对齐位姿、估计曝光再打分，有、无这一步的结果都报告了 — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)
- RawNeRF 的模型是 min(ŷ^c_i·t_i·α^c_{t_i}, 1)。t_i 是记录的快门时间，α 是"for each unique shutter speed"的逐颜色通道可学习缩放，最长曝光固定 α=1。理由是"varying exposures cannot be precisely aligned using shutter speed alone due to sensor miscalibration" — [RawNeRF](https://ar5iv.labs.arxiv.org/html/2111.13679)
- Block-NeRF 的曝光取 shutter speed × analog gain / t（t=1000），经 4 级正弦位置编码，与 32 维外观嵌入、视角、特征一起输入颜色 MLP f_c — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263)
- HDR-GS 用 SH 表示 HDR 颜色，用 MLP tone-mapper 生成 LDR，LDR 渲染"with a user input exposure time"。摘要没说训练是否需要已知曝光时间 — [HDR-GS](https://arxiv.org/abs/2405.15125)
- MonoGS 在 sRGB 域用逐帧仿射亮度：get_loss_tracking 和 get_loss_mapping 中都有 `image_ab = (torch.exp(viewpoint.exposure_a)) * image + viewpoint.exposure_b` — [MonoGS slam_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_utils.py)。render() 本身不含曝光 — [MonoGS renderer](https://raw.githubusercontent.com/muskie82/MonoGS/main/gaussian_splatting/gaussian_renderer/__init__.py)
- GauS-SLAM 也为每帧引入可学习的线性补偿系数 a、b（仅见搜索摘要）— [GauS-SLAM](https://arxiv.org/pdf/2505.01934)
- EvenSplat 的 CRN 是每图一个"spatially uniform per-image gain"。新视图上："At novel views, their image-specific gains are set to the identity" — [EvenSplat](https://arxiv.org/html/2610.01876)

**B. 逐图仿射颜色变换**
- 3DGS 官方仓库 2024 年 10 月加入曝光补偿，为每张图优化一个仿射变换，"just as in Hierarchical 3dgs" — [3DGS README](https://github.com/graphdeco-inria/gaussian-splatting)
  - 参数初始化为 `torch.eye(3, 4, device="cuda")`，按图重复，即每图 12 个数 — [gaussian_model.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/scene/gaussian_model.py)
  - 开启参数：`--exposure_lr_init 0.001 --exposure_lr_final 0.0001 --exposure_lr_delay_steps 5000 --exposure_lr_delay_mult 0.001 --train_test_exp` — [3DGS README](https://github.com/graphdeco-inria/gaussian-splatting)
- 3DGS 的 `--train_test_exp` 用 alpha_mask 把测试图切成两半 — [cameras.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/scene/cameras.py)：
  - 测试视图放在训练集合里时，右半被置零；
  - 放在测试集合里时，左半被置零。
- 3DGS 的 render.py 在 train_test_exp 下对渲染和 GT 都只保留右半，并用 `use_trained_exp=train_test_exp` 施加该视图训练得到的曝光；不加此参数时，测试渲染不施加曝光 — [render.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/render.py)
- H3DGS 两种用法 — [H3DGS](https://arxiv.org/html/2406.12080)：
  - 与 Mega-NeRF 比较时，"optimize the exposure affine transforms for test views by including the left half of the test images in the training set, using the remaining half for testing"；
  - 主实验"disable exposure optimization"，因为其他方法默认不处理曝光。
- Robust GS 用 Ψ = W_π·Φ_RGB + q_π，每图一组。新视图上，平均变换"can be absorbed into a modification of the spherical harmonics"。评测时所有方法都在测试图上做 1000 步【全图TTA】，"we freeze all model parameters except the pose offsets and the per-image color parameters" — [Robust GS](https://arxiv.org/html/2404.04211)
- WildGaussians 用逐图 32 维、逐高斯 24 维嵌入，经 MLP 得到仿射参数，增益 = 1 + 0.01·out，偏置 = 0.01·out — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Photo Tourism："the image appearance embedding is optimized on the left half of the image. The metrics are then computed on the right half"，从零向量开始；
  - NeRF On-the-go："there is no test-time optimization"。
- Luminance-GS 给每视图一个 3×3 可逆矩阵 M_k，单位阵初始化，lr 2.5e-4，weight decay 1e-5；映射为 C_out = L_k(C_in·M_k)·M_k⁻¹ — [Luminance-GS](https://arxiv.org/html/2504.01503v2)
- IBGS 在新视图上用最小二乘拟合一个 3×4 仿射 A*，把光栅化的基础色映到"从最近源视图 warp 过来的颜色"（只用有效投影像素），不复制最近相机的参数 — [IBGS](https://arxiv.org/html/2511.14357)
- PPISP 的颜色模块：每帧由 4 个色度偏移 Δc_k（R、G、B、W）构造 3×3 单应 H，归一化后为 8 自由度；强度归一化让它与曝光解耦 — [PPISP](https://arxiv.org/html/2601.18336)

**C. 逐图潜码（GLO）+ MLP**
- NeRF-W：外观嵌入 n(a)=48，瞬态嵌入 n(τ)=16；外观嵌入只输入发射颜色的分支，密度不依赖它 — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
  - Photo Tourism："we optimize an appearance embedding ℓ(a) on the left half of each image and report metrics on the right half"；
  - 合成 Lego：第一张训练图不扰动，"its embedding is used to render novel views"。
- Block-NeRF 用 32 维 GLO 嵌入。消融时把测试图竖直对半，"appearance embeddings being optimized on one half and tested on the other" — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263)
- nerfacto（nerfstudio 1.1.5）的 appearance_embedding_dim 为 32。推理时，use_average_appearance_embedding 为真取全部训练嵌入的均值，否则取零向量；field 构造函数中该参数默认 False — [nerfacto_field.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/fields/nerfacto_field.py)
- Splatfacto-W 用逐图 48 维嵌入加逐高斯 72 维特征，经 3 层宽 256 的 MLP 预测 SH 系数。MLP 不输入视角，因此可缓存。背景由宽 128 的 3 层 MLP 从嵌入预测 3 阶 SH。论文报告的数字用【半图TTO】 — [Splatfacto-W](https://arxiv.org/html/2407.12306)
- 本项目的 Splatfacto-W 封装只包了 `splatfacto-w-light`。测试视图用均值外观嵌入（其 `use_avg_appearance` 默认值），不做逐测试图拟合 — [项目 DECISIONS.md #58](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/DECISIONS.md>)
- gsplat 1.4.0 的 app_opt — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)、[gsplat utils.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/utils.py)：
  - 构造为 `AppearanceOptModule(len(self.trainset), feature_dim=32, app_embed_dim=16, sh_degree)`；
  - MLP 输入是 [嵌入、高斯特征、(sh_degree+1)² 个 SH 基]，宽 64、深 2，输出 3 维；
  - eval() 不传 image_ids，embed_ids=None，模块因此用 `torch.zeros(C, self.embed_dim)`，即零嵌入。
- VastGaussian 的"decoupled appearance modeling"在训练后丢弃，测试只渲染高斯 — [VastGaussian](https://arxiv.org/html/2402.17427)：
  - 渲染图下采样 32 倍，每像素拼上 64 维嵌入，共 67 通道；
  - CNN 结构：3×3 conv 升到 256 通道 → 4 个 pixel-shuffle 上采样块 → 双线性上采样 → 两层 3×3 conv，输出 H×W×3 的变换图，与渲染图逐像素相乘；
  - L1 用变换后的图，D-SSIM 用原始渲染。
- GS-W 每个高斯有一个 48 维 intrinsic 特征，另从参考图特征上采样 dynamic 特征 — [GS-W](https://arxiv.org/html/2403.15704)：
  - 参考图特征来自 UNet（ResNet-18 编码器，输出 16(K+1) 通道，K=3），在其上自适应采样；
  - 两种特征经融合 MLP，再由颜色 MLP 解码；
  - 论文没明确说测试时用哪张图作参考，也没有测试时优化。
- EvenSplat 的 2D 分支用每图 64 维嵌入，经 FiLM 调制多尺度网络，输出通道共享的光照图；光照用仿射 sigmoid 限制在 (0.05, 4.0) — [EvenSplat](https://arxiv.org/html/2610.01876)

**D. 双边网格**
- BilaRF 的参数化 — [BilaRF](https://arxiv.org/html/2406.00448v2)：
  - 每视图一个 3D 网格 A ∈ R^{W×H×M×12}，每格是一个 3×4 仿射；
  - 引导量为亮度 g(C) = [0.299, 0.587, 0.114]·C；
  - 光度变化中等时用 (8,8,4)，变化大时用 (16,16,8)；
  - 每格初始化为恒等；
  - 训练后"we can directly render NeRF without those bilateral grids"。
- BilaRF 另有低秩 4D 网格，尺寸 (16,16,16,8) 或 (32,32,32,16)，CP 秩 5 或 8，用来把单视图上的用户编辑提升到 3D — [BilaRF](https://arxiv.org/html/2406.00448v2)
- 也有工作用 transformer 前馈预测逐视图双边网格，把各视图变换到参考帧的外观（仅见搜索摘要）— [Appearance Harmonization via Bilateral Grid Prediction](https://arxiv.org/html/2507.15748v1)

**E. 物理相机 / ISP 模型**
- PPISP 有四个模块 — [PPISP](https://arxiv.org/html/2601.18336)：
  - 每帧曝光偏移；
  - 每通道暗角：r² 多项式，光心 μ∈R² 加 α∈R³，衰减截断到 [0,1]，初始化 α=0、μ 在图像中心；
  - 每帧色度单应；
  - CRF：带 4 个参数 (τ, η, ξ, γ) 的分段幂 S 曲线，后接 gamma。
- PPISP README 说明暗角和 CRF 按相机共享，曝光和颜色按帧 — [PPISP README](https://github.com/nv-tlabs/ppisp)
- ADOP 的各模块 — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)：
  - 暗角 I_v = I_w·(1 + a₂r² + a₄r⁴ + a₆r⁶)，系数初始化为 0；
  - 白平衡为逐图白点，G 通道固定，以免它改变整体亮度；
  - CRF 为每通道一张 1D 纹理，初始化为 x^0.45，约束 R(0)=0、R(1)=1，并对 R'' 做平滑。
- Luminance-GS 用全局曲线 L^g（长度 256）加每视图曲线偏置 L^b_k。L^b_k 来自注意力块，以相机位姿为 query、图像特征为 key/value。曲线映射"applied only during training to generate pseudo-enhanced images" — [Luminance-GS](https://arxiv.org/html/2504.01503v2)

**F. 不看测试像素、为新视图给出参数**
- PPISP 控制器 — [PPISP](https://arxiv.org/html/2601.18336)：
  - 输入是渲染辐射 L，不是目标图；
  - 结构：1×1 卷积（16/32/64 通道）加池化到 5×5，接 3 层宽 128 的 MLP，输出 1 个曝光偏移和 8 个颜色参数；
  - 可另拼接 EXIF 等标量；
  - 在重建之后的第二阶段训练：冻结场景和逐相机 ISP 参数，训练 5k 步，用同一光度损失。
- PPISP README 的用法：新视图传 `frame_idx=-1`；controller distillation 默认开启；建议训练到约 80% 时冻结场景参数，之后只有控制器接收梯度 — [PPISP README](https://github.com/nv-tlabs/ppisp)
- IBGS 假设邻近相机的全局光照相近，用最近源视图做曝光校正，方法见 B — [IBGS](https://arxiv.org/html/2511.14357)

**各方法对 held-out 视图的处理（汇总）**

| 方法 | 逐图参数 | 报告数字时 held-out 视图用什么 | 不看测试像素时的默认 | 来源 |
|---|---|---|---|---|
| NeRF-W | 48 维 GLO，只进颜色分支 | Photo Tourism：【半图TTO】；Lego：用未扰动第一张图的嵌入 | 论文未定义 | [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268) |
| Block-NeRF | 32 维 GLO + 曝光 PE | 嵌入【半图TTO】，曝光取记录值 | 记录曝光，可手动调 | [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263) |
| nerfacto | 32 维 GLO | — | 均值或零（field 默认零） | [nerfacto_field.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/fields/nerfacto_field.py) |
| Splatfacto-W | 48 维图像 + 72 维高斯 → SH | 【半图TTO】 | 项目封装用均值嵌入 | [Splatfacto-W](https://arxiv.org/html/2407.12306)、[DECISIONS.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/DECISIONS.md>) |
| WildGaussians | 32 维图像 + 24 维高斯 → 仿射 | Photo Tourism：【半图TTO】；On-the-go：不做 TTO | 论文未说明 | [WildGaussians](https://arxiv.org/html/2407.08447) |
| GS-W | 参考图 UNet 特征 + 逐高斯特征 | 参考图（是否即测试图未写明），无 TTO | — | [GS-W](https://arxiv.org/html/2403.15704) |
| VastGaussian | 64 维嵌入 + CNN 变换图（↓32） | 丢弃模块 + 【CC】 | 丢弃（恒等） | [VastGaussian](https://arxiv.org/html/2402.17427) |
| gsplat app_opt | 16 维嵌入 + 32 维高斯特征 + MLP | — | 零嵌入 | [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py) |
| 3DGS 官方曝光 | 3×4 仿射 / 图 | `--train_test_exp`：左半训练、右半打分 | 不加参数时不施加（恒等） | [render.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/render.py) |
| Robust GS | W·RGB + q / 图 | 【全图TTA】1000 步（位姿 + 颜色） | 平均变换折进 SH | [Robust GS](https://arxiv.org/html/2404.04211) |
| BilaRF | 每图 3D 网格，每格 3×4 | 不带网格 + 逐通道仿射【CC】（同时报原始 PSNR） | 恒等 | [BilaRF](https://arxiv.org/html/2406.00448v2) |
| splatfacto 双边网格 | 同上，16×16×8 | — | 恒等（评测不施加） | [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py) |
| ADOP | EV / 图、WB / 图、暗角、CRF | 测试图重估曝光和位姿（也报告不重估的结果） | 论文未说明 | [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635) |
| RawNeRF | 快门时间 × 每快门每通道 α | 【元数据】 + 逐通道仿射【CC】 | 元数据 | [RawNeRF](https://ar5iv.labs.arxiv.org/html/2111.13679) |
| PPISP | 2^Δt / 帧、色度单应 / 帧、暗角和 CRF / 相机 | 主指标：控制器【预测】；w/o ctrl.：零修正；另报 PSNR-CC | 控制器 | [PPISP](https://arxiv.org/html/2601.18336) |
| Luminance-GS | M_k / 视图 + 曲线 | 只渲染变换后的颜色（曲线只用于训练） | — | [Luminance-GS](https://arxiv.org/html/2504.01503v2) |
| EvenSplat | 每图增益 + 局部 log 增益 + 光照分解 | 新视图增益恒等；GT 为干净图或均匀光照采集 | 恒等 | [EvenSplat](https://arxiv.org/html/2610.01876) |
| IBGS | 新视图上对最近源视图回归 3×4 仿射 | 无【CC】 | 最近视图 | [IBGS](https://arxiv.org/html/2511.14357) |
| MonoGS | exp(a)·I+b / 帧（只在损失里） | 【中性】（渲染不含曝光） | 恒等 | [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py) |

### Inferences
- **本项目在文献中的位置**：项目用的是"线性域逐图标量增益 + log 增益零均值惩罚"，最接近 PPISP 曝光模块去掉控制器后的版本，即 PPISP 表中的 w/o ctrl.。PPISP 曝光模块是 I = L·2^Δt，再对帧平均曝光偏移加 Huber 惩罚。项目"按时间插值邻近训练帧的增益"，相当于一个按时间（而不是按渲染内容）工作的控制器，思路也接近 IBGS 的"借最近视图"。
- **"中性"的含义因族而异**：
  - 恒等：3DGS 曝光、双边网格、EvenSplat、MonoGS；
  - 零码：gsplat app_opt、nerfacto 默认；WildGaussians 的 TTO 也从零码起步；
  - 均值码：nerfacto 选项、项目的 Splatfacto-W 封装。

  经过非线性 MLP 后，零码和均值码都不保证等于"训练集的平均外观"。只有直接作用在像素上的乘性或仿射模型，再加上零均值或恒等约束，"中性"才有确定含义。
- **与本项目退化的匹配程度**：本项目注入的是逐图全局增益 2^d。A 族每图 1 个参数，除裁剪和 sRGB 线性段外与这一退化同构。B 族每图 12 个参数，D 族（16×16×8×12）每图 24,576 个参数，容量远超这一退化所需。

### Gaps
- Mip-NeRF 360 / Zip-NeRF 中 GLO 的确切参数化，以及 BilaRF 表里"AGLO（affine GLO）"的定义，都没找到原始描述。
- SWAG 的机制（hash-grid 特征 + 图像嵌入）没有核对原文；本笔记只引用 Splatfacto-W 表中 SWAG 的数字。
- HDR-NeRF 原文没有直接核对；HDR-GS 摘要只说渲染时需要用户输入曝光时间，训练时是否需要已知曝光未确认。
- H3DGS 附录 C.2 "Exposure optimization"（参数化、学习率）的正文没有读到。
- Splatfacto-W 的 light 变体与论文中 -A/-T 变体如何对应，未核对。

## 2. 正则与先验：零均值 / 恒等先验、时间平滑、容量限制及其证据

### Takeaway
文献里防止外观模型"吸收"场景的手段有三类：
- **锚定 / 零均值 / 恒等先验**：PPISP 对帧平均曝光和帧平均色度加 Huber；ADOP 用 EXIF 初始化、减均值并固定 G；RawNeRF 把最长曝光固定为 α=1；以及各方法的恒等初始化。
- **容量限制**：BilaRF 的强 TV（λ=10）、VastGaussian 的 32 倍下采样、NeRF-W 的嵌入只进颜色分支、Splatfacto-W 的 MLP 不输入视角、PPISP 只用物理可解释的模块。
- **训练日程**：3DGS 的曝光学习率延迟 5000 步；PPISP 先重建、后训练控制器。

没有找到对逐图参数施加显式时间平滑先验的工作。证据最强的是 PPISP 的容量分析：模块表达力越强（BilaRF），训练视图越好、新视图越差。

### Cited Findings
- PPISP 的正则项 — [PPISP](https://arxiv.org/html/2601.18336)：
  - 亮度：对各帧平均曝光偏移加 Huber，δ=0.1；
  - 颜色：对帧平均色度偏移加 Huber，δ=0.005；
  - 通道方差：惩罚暗角和 CRF 参数的跨通道方差；
  - 暗角：惩罚光心范数，并软约束 α_j ≤ 0；
  - 除此之外没有恒等或零均值先验。
- PPISP 的权重为 λb=1.0、λc=1.0、λvar=0.1、λv=0.01。所有后处理模块共用一套日程：基础 lr 0.002，无延迟，500 步预热（从 0.01× 起），最终因子 0.01，衰减 30,000 步 — [PPISP 附录](https://arxiv.org/html/2601.18336)
- PPISP 容量分析（T&T，训练视图 TV / 新视图 NV 的 PSNR）— [PPISP](https://arxiv.org/html/2601.18336)：
  - BilaRF 26.87 / 19.78（差 7.09）
  - ADOP 26.08 / 20.28（差 5.80）
  - BilaRF + PC 26.83 / 21.80（"PC"在抓取文本中未定义）
  - PPISP + BilaRF 26.66 / 23.52
  - PPISP 25.85 / 24.62（差 1.23）
- PPISP 模块消融（T&T NV PSNR）：完整 24.62；去曝光 23.33（Δ −1.29）；去暗角 24.08；去颜色校正 24.27；去 CRF 24.36 — [PPISP](https://arxiv.org/html/2601.18336)
- ADOP 的 EV 用 EXIF 初始化并减去全体均值；除初始化外，论文没有描述把 EV 锚定到 EXIF 或均值的正则。白平衡 G 通道固定 — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)
- RawNeRF 把最长曝光固定为 α=1，作为尺度锚 — [RawNeRF](https://ar5iv.labs.arxiv.org/html/2111.13679)
- BilaRF 称 λ_TV=10 是"the key to the success of bilateral grid optimization"。TV 不够大时，平移项"can partially encode low-frequency appearance"，产生 ghosting。网格初始化为恒等 — [BilaRF](https://arxiv.org/html/2406.00448v2)
- nerfstudio 的 lib_bilagrid 在每格平铺恒等 3×4，grids 形状为 (N, 12, L, H, W)。TV 取相邻差的平方和，按元素数归一，再除以 batch — [lib_bilagrid.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/model_components/lib_bilagrid.py)
- VastGaussian 先 32 倍下采样再进 CNN，只能产生低频变换图。逐像素乘法"works well on the datasets we use"，仿射和 gamma 变体只有边际收益。D-SSIM 用未变换的渲染图 — [VastGaussian](https://arxiv.org/html/2402.17427)
- NeRF-W："changes to the appearance embedding cannot alter the underlying scene's geometry" — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
- Splatfacto-W 的颜色 MLP 不输入视角方向 — [Splatfacto-W](https://arxiv.org/html/2407.12306)
- WildGaussians 的初始化 — [WildGaussians](https://arxiv.org/html/2407.08447)：
  - 仿射输出按 0.01 缩放；末层初始化和 MLP 学习率也乘 0.01，理由是"for stability"；
  - 逐高斯嵌入用归一化位置的 Fourier 特征初始化，以施加局部性。
- Luminance-GS 的正则 — [Luminance-GS](https://arxiv.org/html/2504.01503v2)：
  - M_k 恒等初始化，weight decay 1e-5；
  - 曲线损失 ω‖L − L_cdf‖² + 0.5‖L − L_po·L_s‖²，前 3000 步 ω=1.0，之后 0.1；
  - 曲线 TV（×1/255），另加 Zero-DCE 式空间一致性；总损失 L_reg + L_spa + L_tv + 10·L_curve；
  - 没有把每视图曲线拉向全局曲线的正则。
- Luminance-GS 消融（PSNR；buu 低光 / buu 过曝 / garden 变曝光）— [Luminance-GS](https://arxiv.org/html/2504.01503v2)：
  - 只 L^g：17.98 / 19.00 / 14.51
  - 只 L^b：17.78 / 16.43 / 19.15
  - L^g + L^b：18.05 / 19.37 / 20.26
  - + M_k：18.09 / 19.67 / 20.93
- 3DGS 曝光用 Adam，学习率每步由 `get_expon_lr_func(exposure_lr_init, exposure_lr_final, lr_delay_steps, lr_delay_mult, max_steps=iterations)` 给出 — [gaussian_model.py](https://raw.githubusercontent.com/graphdeco-inria/gaussian-splatting/main/scene/gaussian_model.py)；README 建议 delay_steps 5000、delay_mult 0.001 — [3DGS README](https://github.com/graphdeco-inria/gaussian-splatting)
- gsplat 1.4.0 app_opt 的正则只有 Adam weight decay（app_opt_reg=1e-6）。嵌入 lr = app_opt_lr·sqrt(batch_size)·10，app_opt_lr 默认 1e-3 — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)
- nerfstudio splatfacto 的双边网格：tv_loss = 10·TV — [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)；优化器为 Adam lr 0.002、eps 1e-15，ExponentialDecay 到 1e-4，max_steps 30000，warmup 1000，cosine ramp — [项目 config.yml](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/nerfstudio-reproduce/logs/train/M0_doccheck/config.yml>)
- EvenSplat — [EvenSplat](https://arxiv.org/html/2610.01876)：
  - 局部 log 增益图（ILEC）有 ℓ1 幅度惩罚、引导加权收缩和亮区促进项，并由 ramp r(t) 逐渐放开；
  - 全局增益（CRN）没有零均值或恒等正则。
- NeRF-W 合成实验的锚定方式：第一张训练图不扰动，用它的嵌入渲染新视图 — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)

### Inferences
- **3DGS 的 lr 延迟**：按该仓库 `get_expon_lr_func` 的通常语义（本次未抓 docstring 核对），delay_mult=0.001 表示曝光学习率从约 1e-6 起步，前 5000 步平滑升到 1e-3，等于先让几何和颜色定型、再放开曝光。PPISP 的"先重建、后训练控制器"和 EvenSplat 的 ramp 属于同一类日程手段。
- **PPISP 的零均值是软约束**：它用 Huber 而不是硬约束；δ=0.1 EV 意味着平均曝光偏移在 0.1 EV 以内受二次惩罚，超过后变为线性。项目的 log 增益零均值惩罚如果是二次的，作用相近。两者都在 log 域取均值，与项目做法一致。
- **中性渲染落在哪里**：在【中性】评分下，零均值约束决定了 held-out 视图被渲染成"训练集的平均（log）曝光"。
- **对选型的支持**：PPISP 表 5 显示，逐视图模块表达力越强，训练视图越好、新视图越差。这给"在本项目用标量增益而不是双边网格"提供了文献依据。

### Gaps
- 没有找到在 NeRF/3DGS 里对逐图外观参数加时间平滑先验（例如惩罚相邻帧 log 增益之差）的论文或消融。最接近的三个：IBGS（最近视图回归）、PPISP 控制器（从渲染图预测）、Luminance-GS（用位姿作 query 生成每视图曲线偏置）。
- 没有找到单独消融"零均值 / 锚定先验"本身的数字；PPISP 只消融了模块，没有消融 Huber 正则。
- PPISP 曝光参数和颜色参数各自的学习率未单独给出，附录只给了统一日程。

## 3. 报告的增益（按协议分组），含真实自动曝光数据与合成逐图曝光扰动

### Takeaway
数字大小几乎由协议决定。

**允许使用测试像素时，增益很大：**
- NeRF-W 在 Photo Tourism 上比 NeRF 高 6.2–10.6 dB（NeRF-A 高 5.8–10.2 dB），协议为【半图TTO】；
- Robust GS 的颜色模块在 ScanNet++ 上 +1.37 dB，协议为【全图TTA】；
- BilaRF 在【CC】下 +2.36 dB；
- Splatfacto-W 比 3DGS 平均高 5.3 dB，协议为【半图TTO】。

**在与本项目一致的【中性】协议下**，PPISP 论文给出了最系统的对照：
- 它自己的逐帧补偿在新视图用零修正（w/o ctrl.）时，相对基线的变化是：Mip-NeRF 360 −0.19、Waymo −0.53、PPISP-Auto −0.98、T&T −1.34 dB，只有 ISP 变化最强的 BilaRF 数据集 +1.48 dB；
- 同时 PSNR-CC 在所有数据集上都上升（+0.25 到 +2.59 dB）；
- BilaRF、ADOP、GLO 基线在 Mip-NeRF 360、T&T、Waymo、PPISP-Auto 上的原始 PSNR 掉 1.2–6.4 dB；
- 改用控制器预测新视图参数后，变化变成 +0.13 到 +2.84 dB。

### Cited Findings

**3.1 【中性】/【预测】协议（不用测试像素）**
- PPISP 表 1，3DGUT 为基线（PSNR / PSNR-CC）。BilaRF 数据集那一块在抓取文本中没有标题，按其中含 BilaRF 行推断 — [PPISP](https://arxiv.org/html/2601.18336)

| 数据集 | 基线 | + BilaRF | + ADOP | + PPISP w/o ctrl. | + PPISP w/ ctrl. |
|---|---|---|---|---|---|
| Mip-NeRF 360 | 27.74 / 27.65 | 24.97 / 26.64（Δ −2.77 / −1.01） | 26.42 / 27.75（−1.32 / +0.10） | 27.55 / 28.02（−0.19 / +0.37） | 28.15 / 28.06（+0.41 / +0.41） |
| Tanks & Temples | 22.86 / 23.46 | 19.78 / 23.46（−3.08 / 0.00） | 20.28 / 24.20（−2.58 / +0.74） | 21.52 / 24.87（−1.34 / +1.41） | 24.62 / 25.25（+1.76 / +1.79） |
| Waymo | 25.56 / 25.21 | 21.83 / 23.66（−3.73 / −1.55） | 24.28 / 25.18（−1.28 / −0.03） | 25.03 / 25.46（−0.53 / +0.25） | 25.69 / 25.48（+0.13 / +0.27） |
| PPISP-Auto | 22.05 / 22.20 | 20.81 / 22.30（−1.24 / +0.10） | 19.94 / 22.52（−2.11 / +0.32） | 21.07 / 23.14（−0.98 / +0.94） | 22.87 / 23.21（+0.82 / +1.01） |
| BilaRF 数据集 | 22.60 / 23.57 | 21.41 / 25.63（−1.19 / +2.06） | 22.95 / 25.73（+0.35 / +2.16） | 24.08 / 26.16（+1.48 / +2.59） | 24.12 / 25.92（+1.52 / +2.35） |

- PPISP 表 1，3DGS 为基线（PSNR / PSNR-CC）— [PPISP](https://arxiv.org/html/2601.18336)

| 数据集 | 3DGS | + BilaRF | + GLO | + ADOP | + PPISP |
|---|---|---|---|---|---|
| Mip-NeRF 360 | 27.67 / 27.54 | 25.46 / 26.48 | 21.26 / 23.23 | 26.51 / 27.49 | 27.97 / 27.87 |
| T&T | 23.08 / 23.73 | 20.58 / 23.34 | 18.74 / 20.95 | 20.63 / 24.28 | 24.36 / 25.16 |
| PPISP-Auto | 22.29 / 22.42 | 20.92 / 22.37 | 19.62 / 20.53 | 20.22 / 22.49 | 22.86 / 23.17 |
| BilaRF 数据集 | 22.55 / 24.20 | 23.06 / 25.72 | 21.76 / 23.28 | 23.42 / 26.14 | 25.39 / 26.62 |

- PPISP 表 1，Zip-NeRF 为基线（PSNR）：Mip-NeRF 360 27.80 → +BilaRF 26.65、+PPISP 28.13；T&T 22.20 → 20.82、23.54；BilaRF 数据集 21.23 → 22.94、22.85 — [PPISP](https://arxiv.org/html/2601.18336)
- PPISP 的协议 — [PPISP](https://arxiv.org/html/2601.18336)：
  - 主指标用控制器预测的参数，w/o ctrl. 用零修正；
  - PSNR-CC 沿用 RawNeRF 的仿射颜色对齐；作者认为它用到实际不可得的目标图，会掩盖方法间的差异；
  - 文中说基线"do not support appearance compensation for novel views"，但没说明它们在新视图上用零码、恒等网格还是均值。
- PPISP 使用的数据：Mip-NeRF 360 全部 9 个场景；T&T 的 train、truck、caterpillar、ignatius；BilaRF 全部 7 个场景；HDR-NeRF 的 4 个真实序列；Waymo 9 段基本静止的序列，5 个相机全用。PPISP-Auto 是把 ±2 EV 包围曝光的 raw，以自动曝光补偿和自动白平衡重新显影得到的 — [PPISP 附录](https://arxiv.org/html/2601.18336)、[数据集页](https://huggingface.co/datasets/nvidia/PhysicalAI-NuRec-PPISP)
- PPISP 表 3：在 HDR-NeRF 数据上使用元数据时 PSNR 从 17.86 升到 34.30。抓取工具提示该表版式难解析，需对照 PDF 核对 — [PPISP](https://arxiv.org/html/2601.18336)
- EvenSplat 的协议 — [EvenSplat](https://arxiv.org/html/2610.01876)：
  - 新视图的逐图增益设为恒等；
  - 模拟数据的 GT 是同位姿的干净原图；真实数据的 GT 是另一组光照更均匀的采集；
  - 每 8 张留 1 张做测试。

  它的模拟 CEV 沿用 Luminance-GS 的变曝光基准，共 6 个 Mip-NeRF 360 场景。PSNR 结果：

| 方法 | 模拟 CEV | 真实 CEV（3 个场景） |
|---|---|---|
| 3DGS | 17.288 | 14.197 |
| Bilateral Grid | 18.777 | 16.337 |
| GS-W | 17.517 | 12.404 |
| Luminance-GS | 17.538 | 16.585 |
| PPISP | 19.222 | 17.794 |
| EvenSplat | 20.977 | 19.526 |

  SSIM / LPIPS：模拟 CEV 上 3DGS 0.605 / 0.312、PPISP 0.726 / 0.199、EvenSplat 0.796 / 0.158；真实 CEV 上 PPISP 0.723 / 0.269，好于 EvenSplat 的 0.708 / 0.305 — [EvenSplat](https://arxiv.org/html/2610.01876)
- Luminance-GS 的变曝光实验 — [Luminance-GS](https://arxiv.org/html/2504.01503v2)：
  - 数据：Mip-NeRF 360，每视图按 MSEC 的方式合成不同曝光，再加轻微 gamma；
  - 具体曝光范围和 GT 定义正文都没给，也没用【CC】；
  - PSNR（3DGS / GS-W / Luminance-GS）：

| 场景 | 3DGS | GS-W | Luminance-GS |
|---|---|---|---|
| bicycle | 18.63 | 18.33 | 18.52 |
| garden | 20.39 | 20.49 | 20.93 |
| counter | 14.01 | 15.79 | 16.29 |
| bonsai | 12.50 | 15.46 | 15.61 |
| kitchen | 22.26 | 20.77 | 23.09 |
| room | 14.22 | 17.19 | 16.77 |
| stump | 16.61 | 14.65 | 15.63 |
| 7 场景平均（笔者计算） | 16.95 | 17.53 | 18.12 |

  - NeRF-W 为 9.64–13.98，Aleth-NeRF 为 7.02–12.41。
- Luminance-GS 的代价（单张 V100，10k 迭代）— [Luminance-GS](https://arxiv.org/html/2504.01503v2)：

| 方法 | 训练时间 | FPS |
|---|---|---|
| 3DGS | ~3 min | ~150 |
| GS-W | ~45 min | ~80 |
| Luminance-GS | ~18 min | ~150 |

- BilaRF 表 1 的原始 sRGB PSNR（测试不带网格；GT 本身带每视图 ISP；数据为 7 个手机夜景，2 个用 iPhone 13 拍，其余用 OnePlus 9）— [BilaRF](https://arxiv.org/html/2406.00448v2)：

| 方法 | PSNR |
|---|---|
| ZipNeRF | 23.07 |
| w/GLO | 23.15 |
| w/AGLO | 22.16 |
| HDRNeRF | 22.56 |
| LLNeRF | 18.37 |
| Ours | 23.83（Δ +0.76） |

- WildGaussians 表 3（On-the-go 不做测试时优化），有 / 无外观模型的 PSNR / SSIM / LPIPS — [WildGaussians](https://arxiv.org/html/2407.08447)：

| 设置 | 有外观模型 | 无外观模型 |
|---|---|---|
| Mip-NeRF 360 bicycle（0% 遮挡） | 23.73 / 0.643 / 0.304 | 23.31 / 0.641 / 0.319 |
| On-the-go 低遮挡 | 20.62 / 0.658 / 0.235 | 20.80 / 0.669 / 0.228 |
| On-the-go 高遮挡 | 23.03 / 0.771 / 0.172 | 22.80 / 0.755 / 0.183 |

  作者的结论是"it is safe to use appearance embeddings"。
- IBGS（T&T，每 8 张留 1 张，不对 GT 做颜色匹配）：完整 24.84 / 0.869 / 0.148；去掉最近视图曝光校正 24.28 / 0.866 / 0.152（Δ −0.56）— [IBGS](https://arxiv.org/html/2511.14357)
- Block-NeRF（Alamo Square；嵌入用【半图TTO】，曝光取记录值）— [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263)：

| 模型 | PSNR / SSIM / LPIPS |
|---|---|
| mip-NeRF | 17.86 / 0.563 / 0.509 |
| − Appearance | 20.13 / 0.611 / 0.458 |
| − Exposure | 23.55 / 0.649 / 0.418 |
| − Pose Opt. | 23.05 / 0.625 / 0.442 |
| Full | 23.60 / 0.649 / 0.417 |

  作者说曝光输入"marginally improves the reconstruction"，主要价值在于推理时可以调曝光。
- MonoGS 的评测是【中性】：eval_rendering 每 5 帧取一帧、跳过关键帧，直接 render()（不含曝光）后计算指标；PSNR 只在 gt>0 的像素上算，SSIM 和 LPIPS 用全图 — [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py)、[MonoGS renderer](https://raw.githubusercontent.com/muskie82/MonoGS/main/gaussian_splatting/gaussian_renderer/__init__.py)

**3.2 允许测试像素的协议（【半图TTO】/【全图TTA】）**
- NeRF-W，Photo Tourism，【半图TTO】，PSNR — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)：

| 场景 | NeRF | NeRF-A | NeRF-U | NeRF-W |
|---|---|---|---|---|
| Brandenburg | 21.05 | 27.96 | 19.49 | 29.08 |
| Sacre Coeur | 17.12 | 24.43 | 15.99 | 25.34 |
| Trevi | 17.46 | 26.24 | 15.03 | 26.58 |
| Taj Mahal | 15.77 | 25.99 | 10.23 | 26.36 |
| Prague | 15.67 | 22.52 | 15.03 | 22.81 |
| Hagia Sophia | 16.04 | 21.83 | 13.74 | 22.23 |

- NeRF-W 合成 Lego 颜色扰动（与本项目的注入方式最接近的公开合成实验）— [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)：
  - 扰动：每图每通道 s~U(0.8, 1.2)、b~U(−0.2, 0.2)，结果裁剪到 [0,1]；
  - 渲染：第一张图不扰动，用它的嵌入渲染新视图；
  - 结果为 5 次运行的均值 ± 标准差，单位 PSNR：

| 模型 | 干净 Lego | 颜色扰动 Lego |
|---|---|---|
| NeRF | 33.35 ± 0.05 | 23.38 ± 0.05 |
| NeRF-A | 33.04 ± 0.06 | 30.66 ± 1.38 |
| NeRF-U | 33.07 ± 0.27 | 24.87 ± 0.52 |
| NeRF-W | 32.89 ± 0.14 | 31.51 ± 0.28 |

- Splatfacto-W 表 1，【半图TTO】，PSNR（Brandenburg / Trevi / Sacre Coeur）— [Splatfacto-W](https://arxiv.org/html/2407.12306)：

| 方法 | Brandenburg | Trevi | Sacre Coeur |
|---|---|---|---|
| 3DGS | 19.99 | 18.47 | 17.57 |
| NeRF-W | 24.17 | 18.97 | 19.20 |
| SWAG | 26.33 | 23.10 | 21.16 |
| GS-W | 27.96 | 22.91 | 23.24 |
| Splatfacto-W | 26.87 | 22.66 | 22.53 |
| -A（只有外观模型） | 27.50 | 22.81 | 22.62 |
| -T（外观 + 鲁棒掩码） | 26.16 | 22.88 | 22.78 |

  摘要称平均比 3DGS 高 5.3 dB，训练比 NeRF 类方法快约 150 倍。
- GS-W：参考图协议，未说明是否就是测试图本身，也不做 TTO — [GS-W](https://arxiv.org/html/2403.15704)
  - PSNR / SSIM / LPIPS：Brandenburg 27.96 / 0.9319 / 0.0862；Sacre 23.24 / 0.8632 / 0.1300；Trevi 22.91 / 0.8014 / 0.1563；
  - 3DGS 的 PSNR 为 19.33 / 17.70 / 17.08；
  - GS-W 认为与做 TTO 的 NeRF-W 比较是"unfair"。
- Robust GS 在 ScanNet++ 上的实验 — [Robust GS](https://arxiv.org/html/2404.04211)
  - 数据：49 个验证场景，手机视频，每场景 10 张按模糊程度挑出的测试图；
  - 协议：所有方法都在测试图上做 1000 步【全图TTA】，调位姿和颜色；
  - 消融（PSNR / SSIM / LPIPS，模块逐级加入）：

| 配置 | PSNR / SSIM / LPIPS |
|---|---|
| 无任何模块 | 21.71 / .807 / .395 |
| + 颜色 | 23.08 / .817 / .380 |
| + 位姿 | 23.87 / .843 / .349 |
| + 运动模糊 | 24.08 / .850 / .341 |

  - 表 1（PSNR）：Mip-NeRF 360 + image codes 23.90、+ affine colour 25.61；Nerfacto + image codes 27.09、+ affine colour 26.74；Gaussian splatting 23.87；Ours 24.08；
  - 图 3 的单图示例：原始 14.82，TTA 后 25.85。
- ADOP 测试时对测试图重新对齐并估计曝光（有 / 无此 refinement）：Train 23.19 / 21.62；M60（固定曝光）25.84 / 25.07 — [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)
- ADOP 消融用 VGG 损失（越低越好）。TM 这一步把曝光、白平衡、暗角、CRF 一起加入。从 Env 到 Env+TM 的变化（相对降幅为笔者计算）— [ADOP](https://ar5iv.labs.arxiv.org/html/2110.06635)：

| 场景 | 曝光 | Env → Env+TM | 降幅 |
|---|---|---|---|
| Train | 自动 | 490.8 → 412.0 | −16.1% |
| Lighthouse | 自动 | 440.1 → 381.1 | −13.4% |
| Boat | 自动 | 646.1 → 555.7 | −14.0% |
| Office | 自动（另有自动白平衡） | 185.5 → 145.4 | −21.6% |
| M60 | 固定 | 364.1 → 360.3 | −1.0% |

  作者称 tone mapper 对曝光方差大的场景最重要。ADOP 列为自动曝光的场景有 Train、Playground、Lighthouse、Boat、Office；恒定曝光的有 M60、Kemenate。Boat 的 EV 范围约 8.7，线性约 427 倍。
- H3DGS 只给了定性证据：曝光补偿"removes spurious Gaussians attempting to model differences in intensity between images"；没有有 / 无曝光补偿的数字 — [H3DGS](https://arxiv.org/html/2406.12080)

**3.3 【CC】协议（打分前用 GT 做颜色对齐）**
- BilaRF 按 Mildenhall et al. 2022 和 Barron et al. 2022 做逐通道仿射对齐，7 个场景平均的 PSNR / SSIM / LPIPS — [BilaRF](https://arxiv.org/html/2406.00448v2)：

| 方法 | PSNR / SSIM / LPIPS |
|---|---|
| ZipNeRF | 25.17 / 0.8224 / 0.1823 |
| w/GLO | 26.54 / 0.8521 / 0.1439 |
| w/AGLO | 25.39 / 0.8156 / 0.2003 |
| HDRNeRF | 24.03 |
| LLNeRF | 21.71 |
| Ours | 27.53 / 0.8696 / 0.1336 |

  逐场景看，Ours 在 7 个场景中 6 个最高；例外是 NighttimePond（26.42，ZipNeRF 为 26.54）。
- VastGaussian 对所有方法都做逐图最小二乘颜色校正（"following Mip-NeRF 360"）。在 Sci-Art 上，去掉解耦外观模块为 25.08 / 0.858 / 0.148，完整模型为 26.81 / 0.885 / 0.121（Δ PSNR −1.73）— [VastGaussian](https://arxiv.org/html/2402.17427)
- RawNeRF 的对齐（PSNR-CC 的来源之一）：逐通道 a = Cov(x,y)/Var(x)、b = ȳ − a·x̄，再把 (y − b)/a 作用到输出上。理由是不同去噪器会带来不同色调 — [RawNeRF](https://ar5iv.labs.arxiv.org/html/2111.13679)
- nerfstudio 的 cc_psnr / cc_ssim / cc_lpips 用 color_correct — [lib_bilagrid.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/model_components/lib_bilagrid.py)：
  - 对每个输出通道解一次最小二乘；
  - 特征为二次项（通道 c 与 c 之后各通道的乘积）、线性项和偏置；
  - 迭代 5 次，每次剔除 [eps, 1−eps] 以外的饱和像素，eps=0.5/255。

**3.4 真实自动曝光数据（视频 / 机器人 / RGB-D）**
- 现有证据的出处：
  - ScanNet++ 手机视频：Robust GS（见 3.2）；
  - T&T 部分场景和 Boat、Office 的自动曝光：ADOP（见 3.2）；
  - Waymo：Block-NeRF 用记录曝光，PPISP 用了 9 段序列；
  - PPISP-Auto（见 3.1）。
- RGB-D / SLAM：
  - MonoGS 在损失里用 exp(a)·I+b，评测是【中性】（见 3.1）。
  - RGS-SLAM 在光度损失里联合估计增益和偏置（仅见搜索摘要）— [RGS-SLAM](https://arxiv.org/html/2601.00705v1)
  - VGGT-GS SLAM 在 TUM 上的组件消融表有"Affine"一列，正文说去掉曝光补偿会降低定位精度（ATE）；搜索摘要里表格版式错乱，无法对应到具体数值 — [VGGT-GS SLAM](https://arxiv.org/pdf/2609.19628)
  - AERGS-SLAM（CVPR 2026，双目）用学习的曝光网络建模 CRF，并指出 MonoGS 的两参数曝光在部分情况下失败（仅见搜索摘要）— [AERGS-SLAM](https://openaccess.thecvf.com/content/CVPR2026/papers/Zhou_AERGS-SLAM_Auto-Exposure-Robust_Stereo_3D_Gaussian_Splatting_SLAM_CVPR_2026_paper.pdf)

### Inferences
- **PPISP w/o ctrl. 与本项目现象一致**：在自动曝光数据（T&T、PPISP-Auto、Waymo）上，【中性】原始 PSNR 降 0.5–1.3 dB，PSNR-CC 升 0.25–1.41 dB。本项目在干净 TUM 上【中性】−1.6 dB、按时间插值增益时 +0.2–0.4 dB，量级和方向都对得上。也就是说，补偿模块确实改善了地图：【CC】和【预测】下都更好。但【中性】把每个测试视图都渲染成训练集的平均曝光，测试帧自身的曝光偏差就全部计入误差。PPISP 的 T&T 子集含 train，ADOP 把它列为自动曝光场景，这与该数据集上【中性】掉分最多相符。
- **基线 3DGS 在【中性】下"白拿"了一部分曝光跟踪**：VastGaussian 观察到 3DGS 在高曝光相机附近生成亮 blob、在低曝光相机附近生成暗 blob；BilaRF 观察到 ZipNeRF 把 ISP 亮度变化当成视角相关效应。TUM 的 held-out 帧与训练帧在时间上交错，位姿相近、曝光也相近（Kinect 自动曝光随时间缓慢变化），这些视角相关的"作弊"正好迁移到测试帧。外观模型把它们解释掉之后，【中性】渲染就失去了这部分收益。这是"干净数据上【中性】变差"最可能的机制（推断）。在项目内可以用"按插值增益渲染"与"【中性】渲染"之差直接量化。
- **粗略量级**（笔者计算，忽略裁剪和 sRGB 线性段）：线性域 d EV 的增益误差，在 gamma≈2.2 的 sRGB 中约为 2^(d/2.2) 倍；d=0.30 EV 约为 ×1.10。对均方根亮度约 0.45 的帧，单这一项就把 PSNR 上限压到约 27 dB。本项目最强档 d~U[−s, s] 的标准差为 s/√3，fr1 约 0.73 EV、fr3 约 0.69 EV。
- **时间插值在退化数据上的风险**：如果 held-out 帧的 GT 是未注入增益的原始 TUM 帧（只含 Kinect 自动曝光），那么注入的 i.i.d. 增益在相邻帧之间不相关。直接对相邻训练帧学到的增益做插值，会把注入噪声带进来；两帧平均后标准差仍约 0.73/√2 ≈ 0.52 EV。只有先平滑掉 i.i.d. 部分、保留 Kinect 的慢变部分（例如在宽窗口内对 log 增益做中值或高斯平滑），插值才会有帮助。PPISP 控制器和 IBGS 在退化数据上同样会受到邻近训练图注入增益的影响；IBGS 直接回归最近训练图的颜色，影响更明显。
- **与本项目最接近的先例**：没有找到"随机逐图增益 + 【中性】打分 + 干净 GT"的直接先例。最接近的两个：
  - EvenSplat 的模拟 CEV：GT 为干净原图，新视图增益为恒等；补偿方法比 3DGS 高 +1.5 到 +3.7 dB（Bilateral Grid +1.49、PPISP +1.93、EvenSplat +3.69）。
  - NeRF-W 的 Lego 扰动：用未扰动图的嵌入渲染；补偿带来 +7.3 到 +8.1 dB，而在干净 Lego 上只损失 0.31–0.46 dB。
- **报告建议**：可以照 PPISP 的方式同时报三列：【中性】作为主指标；【预测】（时间插值或控制器）用来说明地图质量；【CC】仅作诊断。nerfstudio 的 cc 指标用二次颜色拟合，会把全局增益误差整个抹掉，因此不适合作主指标。

### Gaps
- 没有找到在 TUM RGB-D 上报告"有 / 无曝光补偿"渲染质量（PSNR）的消融。MonoGS 没有曝光消融数字；VGGT-GS SLAM 只涉及 ATE，且没能对应到具体行。MonoGS 论文用了哪些 TUM 序列，本次没有核对。
- 没有找到与本项目注入方式相同（逐图 2^d、d 在 [−s, s] 上均匀）的合成基准。Luminance-GS 和 EvenSplat 都没在正文给出曝光范围；EvenSplat 的范围在附录 A.3.2，本次未读到。
- PPISP 论文没说 Mip-NeRF 360、T&T、Waymo 是固定曝光还是自动曝光。ADOP 只列出 T&T 中的 Train、Playground、Lighthouse 为自动曝光。
- PPISP 的基线 BilaRF、ADOP、GLO 在新视图上具体取零码、恒等还是均值，原文没有说明，这会影响对这些负值的解读。
- Robust GS 表 1 中"Gaussian splatting 23.87"与其消融里"颜色 + 位姿"一行相同；3DGS 基线是否也带了颜色和位姿的 TTA，未能确认。
- 没有找到 TUM Kinect 自动曝光行为的官方描述，本笔记沿用项目自己测得的 0.30 EV。

## 4. 失败模式

### Takeaway
失败模式有四类：
1. **逐训练视图的参数推广不到新视图**：表达力越强，训练视图和新视图的差距越大（PPISP 表 5：BilaRF 7.09 dB，PPISP 1.23 dB）。
2. **外观模型吸收场景内容**：GLO 会吸收镜面等视角相关效应，在低光下调制高频噪声，可能把几何与反射纠缠在一起；双边网格在 TV 不够时出现 ghosting。
3. **不建模曝光时，曝光差被几何吸收**，变成 floaters 或视角相关颜色（VastGaussian、BilaRF、H3DGS、Block-NeRF）。
4. **颜色偏移与可辨识性问题**：CRF 退化、通道失准、饱和。

干净数据上的代价：弱约束、低容量的补偿只损失 0.2–0.5 dB；高容量或不能推广的模块在【中性】下损失 1–6 dB。

### Cited Findings
- **推广不到新视图**：
  - PPISP 指出 BilaRF 一类方法只在训练视图上优化光度补偿，不推广到新视图。表 5 的训练 / 新视图 PSNR：BilaRF 26.87 / 19.78，ADOP 26.08 / 20.28，PPISP 25.85 / 24.62 — [PPISP](https://arxiv.org/html/2601.18336)
  - IBGS：逐训练视图的仿射"can not generalize to correct the exposure of images rendered at novel views" — [IBGS](https://arxiv.org/html/2511.14357)
- **GLO 吸收场景内容**：
  - BilaRF：GLO "will explain away some view-dependent effects (e.g., specular highlights)"，在低光下"will modulate the high-frequency noise" — [BilaRF](https://arxiv.org/html/2406.00448v2)
  - PPISP：外观嵌入"risk entangling scene geometry with reflectance when optimized end-to-end"；3DGS+GLO 在 Mip-NeRF 360 新视图上为 21.26，3DGS 为 27.67 — [PPISP](https://arxiv.org/html/2601.18336)
  - NeRF-W：在 Lego 遮挡实验中，NeRF-A 用嵌入去模仿底层几何的颜色 — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
- **双边网格** — [BilaRF](https://arxiv.org/html/2406.00448v2)：
  - TV 不够大时，平移项会编码低频外观，产生 ghosting；
  - 不能建模瞬态物体（如移动的云），"fails to support in-the-wild NeRF reconstruction"；与 AGLO 组合时略有改善；
  - 学习的引导函数"may not generalize well"。
- **不补偿时的 floaters**：
  - VastGaussian：3DGS 用大而低不透明度的高斯去抵消曝光差，高曝光相机附近是亮 blob、低曝光附近是暗 blob，在新视图下就成了 floaters — [VastGaussian](https://arxiv.org/html/2402.17427)
  - BilaRF：ISP 不一致会产生 floaters — [BilaRF abs](https://arxiv.org/abs/2406.00448)；ZipNeRF "tends to model the inconsistent brightness and color changes introduced by camera processing as view-dependent lighting effects" — [BilaRF](https://arxiv.org/html/2406.00448v2)
  - H3DGS：曝光补偿去除了那些试图拟合图像间亮度差的伪高斯 — [H3DGS](https://arxiv.org/html/2406.12080)
  - Block-NeRF：没有外观嵌入时，mip-NeRF "is prone to adding non-existent geometry and cloudy artifacts" — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263)
- **颜色偏移 / 可辨识性**：
  - ADOP 的 CRF 在部分序列中会退化成非单调，曝光变化时出现颜色伪影；PPISP 的曝光与白点之间的相关性"substantially lower"于 ADOP — [PPISP 附录](https://arxiv.org/html/2601.18336)
  - RawNeRF：快门越快亮度衰减越多，且各通道衰减不同，raw 色偏为 (0.89, 0.93, 0.75)；作者"do not fully understand the cause" — [RawNeRF](https://ar5iv.labs.arxiv.org/html/2111.13679)
  - Luminance-GS：部分场景丢失细节（叶子消失），出现颜色错误和像素化，作者归因于曲线伪标签 — [Luminance-GS](https://arxiv.org/html/2504.01503v2)
  - EvenSplat：sRGB 域存在歧义和饱和问题；所有视图都饱和时原色无法恢复 — [EvenSplat](https://arxiv.org/html/2610.01876)
- **其他建模局限**：
  - Splatfacto-W 在阳光阴影、高光等特殊光照下"converges slowly"，掩码会在这些区域造成大损失；SH 背景只能表示低频 — [Splatfacto-W](https://arxiv.org/html/2407.12306)
  - GS-W 难以处理复杂光照变化和镜面反射 — [GS-W](https://arxiv.org/html/2403.15704)
- **干净或近干净数据上的代价**：
  - NeRF-W 干净 Lego：NeRF-A −0.31、NeRF-W −0.46 dB — [NeRF-W](https://ar5iv.labs.arxiv.org/html/2008.02268)
  - PPISP w/o ctrl. 在 Mip-NeRF 360 上 −0.19 dB — [PPISP](https://arxiv.org/html/2601.18336)
  - WildGaussians 在 On-the-go 低遮挡上 −0.18 dB — [WildGaussians](https://arxiv.org/html/2407.08447)
  - Block-NeRF 的曝光输入只带来 +0.05 dB — [Block-NeRF](https://ar5iv.labs.arxiv.org/html/2202.05263)
  - PPISP 在 Mip-NeRF 360 上的原始 PSNR：3DGS+BilaRF −2.21、+ADOP −1.16、+GLO −6.41 dB；PSNR-CC 为 −1.06、−0.05、−4.31 dB — [PPISP](https://arxiv.org/html/2601.18336)
- **协议本身的问题**：
  - GS-W 认为与做 TTO 的 NeRF-W 比较不公平 — [GS-W](https://arxiv.org/html/2403.15704)
  - PPISP：PSNR-CC 用了实际不可得的目标图，会掩盖方法差异 — [PPISP](https://arxiv.org/html/2601.18336)
  - Robust GS 的 TTA 用的是测试 GT，示例图从 14.82 提到 25.85 — [Robust GS](https://arxiv.org/html/2404.04211)
- **开销**：
  - VastGaussian 的解耦外观模块使训练从 1h25m 增至 1h33m，显存从 10.23G 增至 11.18G — [VastGaussian](https://arxiv.org/html/2402.17427)
  - PPISP 表 4（RTX 5090 渲染时间开销）：PPISP w/o ctrl. +3%，w/ ctrl. +26%，BilaRF +36% — [PPISP](https://arxiv.org/html/2601.18336)
  - WildGaussians（RTX 4090）：On-the-go 0.50 GPU·h、108 FPS；Photo Tourism 7.2 GPU·h、117 FPS — [WildGaussians](https://arxiv.org/html/2407.08447)
  - GS-W（RTX 3090，70k 步）约 2 h，FPS 55.8 / 58.3 / 38；缓存后 221 / 301 / 197 — [GS-W](https://arxiv.org/html/2403.15704)

### Inferences
- **与致密化的交互**：直接证据只有"不补偿 → floaters / 伪高斯"（VastGaussian、H3DGS）。反过来，补偿模块把亮度差解释掉后，致密化的梯度信号也会变；没有文献量化这一点。在本项目里，如果开启补偿后高斯数量明显下降，可以作为"补偿吸收的是曝光而不是几何"的旁证。
- **双边网格对本项目的风险**：每图 24,576 个参数的双边网格，比标量增益更容易吸收 TUM 中真实存在的视角相关反光（桌面、屏幕），因此在【中性】下更危险。PPISP 的 Mip-NeRF 360 结果（BilaRF −2.21 / −2.77 dB）表明，即使在近乎干净的数据上也会掉分。

### Gaps
- 没有找到量化"外观模型与 3DGS 致密化 / 剪枝交互"的研究（高斯数量、floater 体积等）。
- 没有找到专门量化"零码 / 均值码偏离训练平均外观、造成色偏"的结果。

## 5. nerfstudio 1.1.5 splatfacto、Splatfacto-W、gsplat 1.4.0 中的可用实现：如何开启、代价

### Takeaway
- **nerfstudio 1.1.5 splatfacto**：自带 BilaRF 双边网格，用 `--pipeline.model.use-bilateral-grid True` 开启。每张训练图一个 16×16×8 网格，TV 权重 10，只在训练时施加；评测时不施加，等于恒等，也就是【中性】。可选打开 `color-corrected-metrics`，额外输出 cc_psnr / cc_ssim / cc_lpips。抓取结果中未见逐图增益、仿射或外观嵌入的选项。
- **gsplat 1.4.0 示例训练器**：有两个标注为"experimental"的选项：
  - `app_opt`：16 维逐图嵌入 + 32 维逐高斯特征 + 小 MLP，评测用零嵌入；
  - `use_bilateral_grid`：同一份实现，只在训练时施加。
- **不在这两个版本里的**：PPISP 和 3DGS 官方的仿射曝光。
- **Splatfacto-W**：nerfstudio 的外部方法；本项目封装了 light 变体，测试时用均值嵌入。

### Cited Findings
- splatfacto 的配置项（nerfstudio 1.1.5）：`use_bilateral_grid: bool = False`；`grid_shape = (16, 16, 8)`（X, Y, W）；`color_corrected_metrics: bool = False` — [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- 对应的命令行参数：`--pipeline.model.use-bilateral-grid {True,False}`、`--pipeline.model.grid-shape INT INT INT`、`--pipeline.model.color-corrected-metrics {True,False}`；帮助文本："If True, use bilateral grid to handle the ISP changes in the image space" — [项目 ns-train splatfacto help](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/nerfstudio-reproduce/logs/env/ns-train_splatfacto_help_nerfstudio.txt>)
- splatfacto 中双边网格的实现 — [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)：
  - 构造：`BilateralGrid(num=self.num_train_data, grid_X, grid_Y, grid_W)`，每张训练图一个网格；
  - 施加条件：`if self.config.use_bilateral_grid and self.training:`，且 `camera.metadata` 中有 `"cam_idx"`，才调用 `_apply_bilateral_grid`；评测渲染跳过；
  - 损失：`loss_dict["tv_loss"] = 10 * total_variation_loss(self.bil_grids.grids)`；参数组名为 `"bilateral_grid"`。
- 优化器（项目 config）：Adam，lr 0.002，eps 1e-15；ExponentialDecay，lr_final 1e-4，warmup_steps 1000，ramp cosine，max_steps 30000 — [项目 config.yml](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/nerfstudio-reproduce/logs/train/M0_doccheck/config.yml>)
- cc 指标 — [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)：
  - `get_image_metrics_and_images` 中 `cc_rgb = color_correct(predicted_rgb, gt_rgb)`，由它算 cc_psnr、cc_ssim、cc_lpips；
  - `get_metrics_dict` 在训练中也记录 cc_psnr；
  - 导入行：`from nerfstudio.model_components.lib_bilagrid import BilateralGrid, color_correct, slice, total_variation_loss`。
- lib_bilagrid 的头部写明"Copyright 2024 Yuehao Wang"，代码借自 BilaRF，Apache-2.0 许可 — [lib_bilagrid.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/model_components/lib_bilagrid.py)
- splatfacto 训练与评测的其他差异：相机优化器只在训练时施加，评测用原始 camera_to_worlds；训练用随机背景，评测用固定背景色 — [splatfacto.py](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- Splatfacto-W 在 nerfstudio 中显示为："[External, run 'ns-train splatfacto-w' to install] Splatfacto in the wild" — [项目 ns-train help（WP1）](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp1-tum-baseline/logs/env/16_ns-train_help_after.txt>)
- 项目对 Splatfacto-W 的封装：`splatfacto-w-light`，环境 `r3dgs-sfw`，均值外观，不做测试图拟合 — [项目 DECISIONS.md #58](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/DECISIONS.md>)、[README](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS/README.md>)
- Splatfacto-W 的代价（论文表 1，RTX 2080Ti，FPS 不含缓存）— [Splatfacto-W](https://arxiv.org/html/2407.12306)：

| 方法 | 训练时间 | FPS |
|---|---|---|
| Splatfacto-W 完整版 | 1.05 | 40.2 |
| -A | 0.83 | 58.8 |
| -T | 0.85 | 59.1 |
| 3DGS（高端 GPU） | 0.30 | 181 |

  表头的时间单位是小时，但同表中 NeRF 类方法的数值（400–452）似乎不是同一单位，原文未说明。
- gsplat 1.4.0 simple_trainer 的配置项 — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)：
  - `app_opt: bool = False`（"experimental"），`app_embed_dim 16`，`app_opt_lr 1e-3`，`app_opt_reg 1e-6`；
  - `use_bilateral_grid: bool = False`（"experimental"），`bilateral_grid_shape (16, 16, 8)`；
  - 没有其他后处理选项。
- gsplat app_opt 的实现 — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)、[gsplat utils.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/utils.py)：
  - `feature_dim = 32 if cfg.app_opt`；
  - 颜色由 `self.app_module(features=self.splats["features"], embed_ids=image_ids, ...)` 给出；
  - train() 传 image_ids；eval()、render_traj 和 viewer 都不传，因此用零嵌入；
  - 没有额外损失，正则只有 weight decay。
- gsplat 的双边网格 — [gsplat simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)：
  - 只在 train() 中用 `slice(self.bil_grids, grid_xy, colors, image_ids)` 施加；
  - `tvloss = 10 * total_variation_loss(self.bil_grids.grids)`；
  - eval() 的 PSNR/SSIM/LPIPS 在原始渲染上计算；开了双边网格时另算 cc_psnr。
- PPISP 的使用方式 — [PPISP README](https://github.com/nv-tlabs/ppisp)：
  - Apache-2.0 许可；
  - 安装：`pip install . --no-build-isolation`，或在 requirements 里写 `ppisp @ git+https://github.com/nv-tlabs/ppisp.git@v1.0.0`；
  - 通用接口：`PPISP(num_cameras=..., num_frames=...)`；对渲染器输出调用 `ppisp(rgb_raw, pixel_coords, resolution=(W, H), camera_idx=..., frame_idx=...)`；损失中加 `ppisp.get_regularization_loss()`；
  - README 没有 gsplat 专用参数或版本要求。
- PPISP 论文称已集成到 3DGUT、GSplat、Zip-NeRF — [PPISP](https://arxiv.org/html/2601.18336)
- 3DGS 官方的曝光补偿在 graphdeco-inria 仓库（2024 年 10 月更新），不是 nerfstudio 或 gsplat 的功能 — [3DGS README](https://github.com/graphdeco-inria/gaussian-splatting)

### Inferences
- **参数量与开销**（笔者按代码中的张量形状计算）：
  - splatfacto 双边网格每图 12×8×16×16 = 24,576 个 float，N 张训练图共 24,576·N 个；N=300 时约 7.4M 参数、29.5 MB（fp32），Adam 状态再加一倍半到两倍；
  - 评测时不施加，所以不增加评测渲染时间；
  - 训练时每步多一次全分辨率三线性 slice；nerfstudio 中的这项开销没见到测量，PPISP 在其实现中测得 BilaRF 使渲染时间 +36%。
- **实际坑：cam_idx**：splatfacto 只在 `camera.metadata` 含 `"cam_idx"` 时才施加网格，条件不满足就静默跳过，TV 损失却照常计算。项目若用自定义 datamanager 或 dataparser，需要在 smoke 中确认 cam_idx 存在，并检查网格确实偏离了恒等。
- **splatfacto 双边网格在【中性】下的含义**：它就是"BilaRF + 测试时恒等"，即 PPISP 表 1 中原始 PSNR 掉分那几行的设置。cc_psnr 可以诊断"地图本身是否变好"，但它用 GT 做二次颜色拟合，会把全局增益误差整个抹掉，不能作主指标。
- **gsplat app_opt 的局限**：
  - 评测用零嵌入，而训练中嵌入没有零均值约束，只有 1e-6 的 weight decay，所以零嵌入对应的外观不保证接近训练平均；
  - 它的颜色走 MLP，不同于 splatfacto 的 SH 颜色路径，在 nerfstudio splatfacto 里没有对应开关。
- **未测选项按实现成本排序**：
  1. 标量增益（已测）；
  2. 每图 3×4 仿射：每图 12 个参数，需自己实现，可参照 3DGS 官方；
  3. splatfacto 双边网格：只需打开开关；
  4. Splatfacto-W：已装，用均值嵌入。

### Gaps
- gsplat 1.4.0 的 pip 包是否包含 examples/（simple_trainer.py、utils.py）未核对。AppearanceOptModule 的输出如何与逐高斯基础色组合（是否相加、是否过 sigmoid），没有抓到原文。
- nerfacto 模型配置（不是 field）中 use_average_appearance_embedding 的默认值未核对；field 构造函数默认是 False。
- nerfstudio 1.1.5 中双边网格的训练时间开销没有官方数字。
- PPISP 与 gsplat 1.4.0 / nerfstudio 1.1.5 是否兼容（CUDA 扩展能否编译、需要的 torch 版本）未验证。
- Splatfacto-W light 变体的具体差异和开销未核对。
- 可跟进的线索（只看到搜索摘要，未读原文）：
  - Luminance-GS++ 增加了像素级局部调整的残差分支，并指出原版假设白色环境光 — [Luminance-GS++](https://arxiv.org/html/2602.18322)
  - 用 transformer 前馈预测双边网格的外观统一方法 — [arXiv 2507.15748](https://arxiv.org/html/2507.15748v1)
