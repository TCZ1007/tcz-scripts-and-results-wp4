# 讨论：差异、局限和下一步

结果见 [results.md](results.md)。这一页列出 splatfacto 的各次运行和官方 3DGS E0 之间的全部差异、结果不能说明什么，以及接下来可以做什么。

## 1. 和官方 3DGS 的差异

**第三方代码：没有改动。** nerfstudio（tag v1.1.5，`6b60855`）、gsplat 1.4.0 和官方 3DGS（`54c035f`）的文件一个都没有改。每次运行前后都检查过（检查 05、检查 14），之后又用 `scripts/60_code_state.sh` 检查了一遍（两个包的 RECORD sha256、干净的 clone、固定的 JIT 二进制；`RESULT: OK`）。

下面的差异全部**只做了记录，没有一项被隔离**：N0 − E0 是它们共同作用的结果，这里没有任何实验能把它们分开。

### 1.1 实现和默认值

| 项目 | N0（splatfacto 默认值） | E0（官方 3DGS 默认值） |
|---|---|---|
| 实现 | nerfstudio 1.1.5 + gsplat 1.4.0 光栅化器 | graphdeco-inria 官方代码 `54c035f` 及其光栅化器 |
| 训练分辨率 | `num_downscales=2`：第 0–3k 步用 1/4，第 3k–6k 步用 1/2，之后全分辨率 | 始终全分辨率 |
| 加密 / 剔除 | `densify_grad_thresh=0.0008`、`cull_alpha_thresh=0.1`、`stop_split_at=15000`（splatfacto 预设） | 官方默认值 |
| 训练背景 | 每一步随机颜色 | 黑色 |
| 评测背景 | `(0.1490, 0.1647, 0.2157)` | 黑色 |
| 坐标 | 重新定向、居中并缩放（`auto_scale_poses=True`、`orientation_method=up`、`center_method=poses`） | 原始 COLMAP 坐标 |
| Seed | 42（nerfstudio 默认） | 0（官方 `safe_state`） |
| 最后一步的编号 | step 29999（30k 次更新） | iteration 30000 |
| 训练中的评测 / 保存 | 每 100 步测一张 test 图，每 1000 步测全部 32 张；每 2000 步存一次 checkpoint | 只在 7k 和 30k |
| 日志 | `--vis tensorboard`（不开网页 viewer） | 官方的 TensorBoard 日志 |

splatfacto 的默认值是有意保留的（根目录规则：从实现自己的默认值开始）。保留的完整字段列表见 [training.md §4](training.md#4-training-settings)。

### 1.2 数据处理上的不同（我们的设置，决定 D2）

*truck* 的 COLMAP 相机是 1957×1091，而图像是 979×546，nerfstudio 的默认设置在这种数据上跑不起来（[training.md §3](training.md#3-camera-size-mismatch-and-the-d2-setup)）。我们的 D2 设置（软链接 + `--downscale-factor 2 --downscale-rounding-mode ceil`）把 COLMAP 内参直接减半；官方 3DGS 则是按"图像尺寸 / COLMAP 尺寸"缩放焦距，并把主点放在图像中心。实测差异（nerfstudio − 官方等效值）：fx −0.051%、fy −0.092%、cx 和 cy 都是 −0.25 px。

### 1.3 输入图像的 JPEG 解码

nerfstudio 1.1.5 要求 Pillow ≥ 10.3；它的 env 里 Pillow 10.4.0 用 libjpeg-turbo 解码 JPEG。E0 的 env 用 Pillow 9.2.0 + IJG libjpeg 9 解码。两者解码出的 truck 图像在全部 251 个文件上都不同（test view：平均 61.5% 的像素不同，平均 |Δ| 0.665 级，最大 42）。所以 **N0 和 E0 训练时用的输入像素略有不同**。评测这一侧消除了这个差异（主表 GT = E0 的 GT 字节），并用敏感性表展示了它的大小（[evaluation.md §3](evaluation.md#3-which-gt-pixels-decision-d3)、[results.md §3](results.md#3-gt-decoder-sensitivity-22)）。训练这一侧的差异仍然存在。细节见 [environment.md §9.1](environment.md#91-jpeg-decoding-differs-between-the-two-envs)。

### 1.4 环境

单独的 conda env `nerfstudio`（python 3.8、torch 2.1.2+cu118、CUDA 11.8 装在 env 里），按官方 v1.1.5 的 "From source" 路线搭建，没有做任何修复；唯一的偏差都是预先计划好的（不装 tiny-cuda-nn、clone tag、`-y`、`python -m pip`）。`cv2` 是 OpenCV 5.1.0，而不是固定的 headless 4.10.0.84（装了两个包）；对 *truck* 来说它不在训练路径上（[environment.md §9.2](environment.md#92-two-opencv-packages-outcome)）。

### 1.5 评测

主表的两行完全相同：同样的 32 个 view、同样的分辨率、同样的 GT 字节，在无损 PNG 渲染图上用官方 `metrics.py` 和 LPIPS-VGG。评测这一侧剩下的差异只有模型本身带来的：上面提到的评测背景，以及 nerfstudio 的渲染路径（我们的导出脚本用的是 nerfstudio 自己的 `get_outputs_for_camera`）。nerfstudio 自带的 `ns-eval` 用的是另一套指标代码和另一份 GT，只放在附录里。

## 2. 局限

1. **一个场景，一个分辨率。** 只有 979×546 的 *truck*。
2. **每个配置只跑一次，只有一次重跑。** N0b − N0 和 E0b − E0 都只是一次重跑的差。它们给出"多小算小"的尺度，不是 variance；没有做显著性检验。32 个 test view 来自同一个模型，不是独立样本。
3. **没有隔离任何一项。** §1 里的系统差异是一起变化的。SSIM/LPIPS 的差距在这几次运行里可以复现，但来源不明。
4. **时间和显存是在不同条件下测的**（nerfstudio 训练中的评测、不同的计时器），所以只报告方向；500 ms 的 nvidia-smi 采样在 N0/N0b 里漏掉了一个短暂的显存峰值（旁边并列给出了 torch 峰值）。
5. **N2 没有测试时位姿对齐**，所以它较低的 test 指标不能解读为重建质量。
6. **N2 运行时写入的旋转统计是错的**（float32 `acos`）；改正后的值在 [results.md §7](results.md#7-camera-optimization-n2--test-poses-not-aligned)。collector 里仍然是 float32 的公式。
7. **主机相关的路径**在脚本里是写死的（`/home/ryan/ws/vamr/...`）。

## 3. 没有下的结论

- splatfacto 在 *truck* 上的 PSNR 比官方 3DGS 高还是低。
- N0 较低的 SSIM/LPIPS 来自 gsplat、某个默认值、D2 的内参、JPEG 解码器、评测背景还是 seed。
- 没有估计 variance 或置信区间。
- 两个实现之间训练时间或峰值显存的确切比值。
- 没有证明：位姿优化（SO3xR3）让重建变差。
- N0 在 turbo GT 下 PSNR 变化更大（+0.0526 dB，E0 是 +0.0280 dB），是因为 N0 的训练输入和这份 GT 用的是同一个解码器（说得通，但没有验证）。

## 4. 下一步

这些都没有跑；由用户决定。

| # | 步骤 | 它回答的问题 | 备注 |
|---|---|---|---|
| 1 | **N1** `splatfacto-big`（已经是计划好的 profile） | 更大的预设会不会改变 SSIM/LPIPS 相对 E0 的方向？代价多大？ | 用同一个包装脚本跑一次，`scripts/20_run_ns.sh N1_truck_big splatfacto-big` |
| 2 | **N2 + 测试时位姿对齐**：冻结 Gaussian，只优化 32 个 test 位姿，然后再评测 | N2 的下降是不是来自 train/test 位姿不一致？ | 需要新脚本和审查；任何位姿修正方法的评测都以它为前提 |
| 3 | 把逐 view 差异最大的几张并排看（000049 PSNR +1.54、000001 −0.85、000145 LPIPS +0.036） | 逐 view 的差异来自哪里（背景、边缘、远处细节）？ | 渲染图在这台主机上；不需要 GPU |
| 4 | 两边各多跑几次 | SSIM/LPIPS 的运行间波动 | 每个 N run 约 15–20 min，每个 E run 约 45 min |
| 5 | 一次只改一项地隔离（评测背景、输入解码器、`num_downscales`、加密阈值……） | N0 − E0 的来源 | 不在当前计划内 |

### 这对 WP1 意味着什么

WP1 需要在一条标定过的 RGB-D 序列上建一个基线重建。从这次对比可以得出：

- nerfstudio 1.1.5 的 splatfacto 是一个可用的 3DGS 基线：在 *truck* 上，它的 PSNR 和官方 3DGS 在一次重跑的差之内持平，SSIM/LPIPS 略低，训练成本更低。任何基于它的 WP1 结果都应写明用的是 splatfacto，而不是官方 3DGS。
- 要逐 view 比较，不能只看均值：两个实现在单个 view 上的差远大于均值的差。
- 在协议里固定 GT 像素（解码器、文件格式）和评测背景，并用同一套指标代码给所有方法打分。对于以 PNG 存储的序列，解码器的问题不会以同样的形式出现，但这一点没有检查。
- 如果 WP1 的数据集带畸变参数，nerfstudio 的去畸变路径会用到 `cv2`，而这个 env 里是 OpenCV 5.1.0，不是固定的 4.10.0.84；信任相机之前要先检查。
- 位姿修正（WP4 的候选方案）不能用 nerfstudio 默认的评测来衡量：要先做测试时位姿对齐（第 2 步）。
- 这个 env 里没有深度监督；DN-Splatter 固定 nerfstudio 1.1.3 + gsplat 1.0.0，需要单独的 env（决定 D1 推迟到 WP1）。
