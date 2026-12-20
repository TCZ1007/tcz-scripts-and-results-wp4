# 结果

下面所有数字都来自在这台主机上的真实运行。每张表都注明了原始文件。路径相对于 `/home/ryan/ws/vamr/3dgs/`；同样的文件在项目仓库的 `3dgs-reproduce/remote-mirror/` 下也有镜像。指标定义、显存和时间的测量方法见 [evaluation.md](evaluation.md)。命令和参数见 [training.md](training.md)。

**所有运行的共同条件。** 官方代码 `54c035f`（未修改）· env `gaussian_splatting@e175637c` · 官方 `tandt_db` 的 *truck*，251 张 979×546 的图像 · `--eval`，llffhold 8 → 219 train / 32 test，每次运行都是同一个划分 · seed 0（官方 `safe_state`）· RTX 4060 Ti 16GB（16380 MiB）。**每次运行都只做了一次。**

| Run | 在本文中的作用 |
|---|---|
| `E0_truck_default` | **唯一的主结果**（§2、§3、§4） |
| `E0b_truck_curves` | 和 E0 完全相同，另加每 500 个 iteration 一次的 `--test_iterations`。只用于评估曲线（§5）和同 seed 重跑的差值（§6） |
| `M0_smoke_r2` | 流程检查（1000 个 iteration）；不作为结果报告 |

## 1. 概要

- 未经修改的官方 3DGS，全部使用默认参数，在 16 GB 的 RTX 4060 Ti 上把 *truck* 训练到 30k 个 iteration，**没有 OOM**。训练峰值显存为 8005 MiB（7.82 GiB，nvidia-smi 整卡读数），占整卡的 49%。因此不需要做显存适配实验 E1–E3（[training.md §3](training.md#3-memory-plan-for-16-gb)）。
- Test 指标（E0）：PSNR **25.439 dB**、SSIM **0.8808**、LPIPS **0.1433**，共 2,050,685 个 Gaussian，训练用时 43.1 min。
- 论文在 *truck* 上的数字是 25.187 / 0.879 / 0.148。我们的单次运行和它在同一量级，三项指标都略好。我们不把这个差异归因到任何原因上。
- 同 seed 重跑（E0b）的差值是 PSNR −0.053 dB、Gaussian 数量 +0.54%。这只是两个样本，不是方差估计。

## 2. 主结果（E0）

**表 1. 官方 3DGS 默认配置在 Tanks&Temples *truck* 上的结果，32 个 test view。**
来源：`outputs/E0_truck_default/results.json`（指标）、`logs/train/E0_truck_default/summary.json`（时间、nvidia-smi 峰值、Gaussian 数量）、`outputs/E0_truck_default/_wrap/{train,render,metrics}_torch_mem.json`（torch 峰值）。

| 项目 | 值 |
|---|---|
| PSNR ↑ | **25.439** dB |
| SSIM ↑ | **0.8808** |
| LPIPS (VGG) ↓ | **0.1433** |
| 最终 Gaussian 数量 | 2,050,685（7k 时为 1,680,282） |
| 训练时间（`train.py` wall time，30k 个 iteration，含 7k/30k 两次评估和保存） | 2583 s（43.1 min） |
| 渲染时间（`render.py` wall time：加载 + 219 个 train view + 32 个 test view） | 94 s |
| 评测时间（`metrics.py` wall time，32 个 test view） | 39 s |
| 峰值显存，nvidia-smi（train / render / metrics） | 8005 / 4917 / 2943 MiB |
| 峰值显存，torch max allocated（train / render / metrics） | 5377 / 3457 / 1208 MiB |
| 峰值显存，torch max reserved（train / render / metrics） | 7188 / 3852 / 1416 MiB |
| OOM | 无（`num_ooms=0`，`num_alloc_retries=0`） |

三种显存读数测的是不同的东西（nvidia-smi 包含 CUDA context 和 PyTorch 的缓存；空闲基线是 91 MiB）。见 [evaluation.md §4](evaluation.md#4-time-and-memory-measurement)。

E0 的其他观察：
- 官方训练中评估的 test PSNR：7k 时 23.981，30k 时 25.449（`summary.json`，`test_evals_from_log`）。`metrics.py` 在 30k 时给出 25.439。0.010 dB 的差距可能来自 8-bit PNG 的存取过程；没有验证。
- 第 30000 个 iteration 的最终 loss：L1 0.02323，total 0.03754（官方 TensorBoard，`loss.csv`）。平均 `iter_time` 为 52.9 ms/iteration（合计 1588 s）。
- 训练显存峰值出现在第 13.2k 个 iteration 附近，处于 densification 阶段（densification 在 15k 结束）。15k 之后显存保持在 7541 MiB。
- 逐 view 的 test 指标（`per_view.json`，32 个 view）：PSNR 22.01–27.71 dB，中位数 25.497，view 之间的样本标准差（ddof=1）为 1.22 dB；SSIM 0.826–0.916；LPIPS 0.100–0.197。

![逐 view PSNR](figures/fig4_E0_psnr_per_view.png)

**图 4. E0（单次运行）：32 个 test view 的 PSNR，已排序。** 来自官方 `per_view.json`（iteration 30000）。平均 25.439 dB（和 `results.json` 相同），中位数 25.497 dB，view 之间的标准差（ddof=1）为 1.22 dB。横轴标签是 `render.py` 的文件编号（00000–00031）；对应的原始图像名在 `logs/train/E0_truck_default/test_views.txt`。三个彩色点是图 5 展示的 view：最好的 00009，最接近中位数的 00016，最差的 00027。

![渲染与 GT 对比](figures/fig5_E0_render_vs_gt.png)

**图 5. E0（单次运行）：最好、中位、最差三个 test view 的渲染结果（左）与 ground truth（右）。** 两列都是官方 `render.py` 在 iteration 30000 时写出的 PNG，原样拷贝，没有处理。指标来自 `per_view.json`。在最差的 view 00027（22.01 dB）里，有两处明显扣分最多：（1）卡车后面出现在 GT 里的行人，在渲染图里缺失或只剩一团模糊；（2）驾驶室车窗上映出的树和天空，和 GT 对不上。卡车车身和地面看起来和其他 view 一样好。这是目测判断；没有按区域拆分误差。

## 3. 和论文的对比

**表 2. *truck*，单场景。** 论文数字见 [reference/paper_3dgs_tables.md](reference/paper_3dgs_tables.md)（arXiv:2308.04079v1，附录 D，第 14 页的 Table 8 / 7 / 9；第 8 页的 Table 1；PDF 的 sha256 也记在那里）。

| | 场景 | PSNR ↑ | SSIM ↑ | LPIPS ↓ |
|---|---|---|---|---|
| 本复现，E0（30k，单次运行） | truck | 25.439 | 0.8808 | 0.1433 |
| 论文 3DGS "Ours-30k" | truck | 25.187 | 0.879 | 0.148 |
| 差值（本复现 − 论文） | | +0.252 | +0.002 | −0.005 |
| *仅供参考：论文 Table 1 "Ours-30K"* | *T&T 两场景平均（truck + train）* | *23.14* | *0.841* | *0.183* |

怎么理解这张表：
- 两边各自只有一次运行，硬件不同（RTX 4060 Ti 16GB 对比论文的 A6000），driver、CUDA 和 PyTorch 的版本也不同。这个差值说明结果在同一量级、略高一点。我们 **不** 把它归因到任何单一因素，尤其 **不归因于显存容量**：我们没有 24 GB 的运行可以对比。
- +0.252 dB 比 §6 里同 seed 重跑的差值（0.053 dB）大。只有一次运行对一个公开数字，我们无法判断它是否显著。
- Table 1 那一行是两场景平均。它用来确认哪些单场景数字是论文的（见参考文件里的一致性检查），不和我们的单场景结果比较。
- 官方项目页没有逐场景的表格；这些数字来自 arXiv 的 PDF。

## 4. 训练动态（E0）

图 1–3 和图 6–7 里的竖线标出的是官方默认的训练日程（未改动）：在 3k/6k/9k/12k 做 opacity reset（`opacity_reset_interval=3000`，只在 `densify_until_iter` 之前进行），以及 15k 时 densification 结束。**opacity reset** 是官方定期把所有 Gaussian 的透明度压低的操作，随后的 densification 会把透明度一直上不来的 Gaussian 剪掉。

![训练 loss](figures/fig1_E0_train_loss.png)

**图 1. E0（单次运行）：训练 loss。** 浅色：每个 iteration 的 total loss（1−λ）·L1 + λ·D-SSIM，λ = 0.2（官方 TensorBoard `train_loss_patches/total_loss`）。深色：我们算的 500 个 iteration 滑动平均；它不是官方进度条里的 EMA。对数坐标。每次 opacity reset 之后 loss 会跳高，然后恢复。15k 之后 densification 停止，loss 继续缓慢下降。数据：`logs/train/E0_truck_default/loss.csv`。

![每个 iteration 的耗时](figures/fig2_E0_iter_time.png)

**图 2. E0（单次运行）：每个 iteration 的耗时。** 官方 TensorBoard 的 `iter_time`（CUDA event，从 forward pass 到 `loss.backward()` 结束）。它 **不** 包含 densification、optimiser step、评估或保存，所以 30k 个 iteration 加起来是 1588 s，少于 2583 s 的训练 wall time。实线：500 个 iteration 的滚动中位数。纵轴截在第 99.9 百分位数的 1.05 倍（76 ms）；超出的 11 个点没有画出来。15k 之前，每个 iteration 的耗时随 Gaussian 数量增加而上升（对照图 6）。15k 之后数量固定，耗时缓慢下降。两者都只是观察；我们没有对耗时做 profiling。数据：同图 1。

![训练时的显存](figures/fig3_E0_vram.png)

**图 3. E0（单次运行）：训练时的 GPU 显存（nvidia-smi）。** 整卡的 `memory.used`，每 0.5 s 采样一次，包含 CUDA context 和 PyTorch 的缓存。采样时间通过官方 `iter_time` 事件的 wall_time 线性插值映射到 iteration（`scripts/31_vram_by_iter.py`）。iteration 1 之前或 30000 之后的 41 个采样没有对应的 iteration，没有画出来。红线：显存容量 16380 MiB。训练峰值 8005 MiB（49%），在第 13.2k 个 iteration 附近。0.5 s 的采样可能漏掉更短的尖峰。torch 的峰值见表 1。数据：`logs/train/E0_truck_default/vram_by_iter.csv`。

## 5. 评估曲线（E0b）

E0b 就是 E0 加上每 500 个 iteration 一次的 `--test_iterations`（60 个点）。所有值都是官方 TensorBoard 的标量，汇总在 `logs/train/E0b_truck_curves/eval_tb.csv`。

**表 3. E0b（单次运行）：Gaussian 数量和 test PSNR（32 个 test view，训练中评估）。**

| iteration | 500 | 1k | 2k | 3k | 3.5k | 5k | 7k | 10k | 12k | 15k | 20k | 25k | 30k |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Gaussian 数量 | 136,029 | 202,489 | 647,012 | 1,051,692 | 1,017,554 | 1,481,518 | 1,684,297 | 1,882,125 | 2,043,791 | 2,061,681 | 2,061,681 | 2,061,681 | 2,061,681 |
| test PSNR (dB) | 19.37 | 20.93 | 22.13 | 22.65 | 22.12 | 23.44 | 23.98 | 24.41 | 24.68 | 24.83 | 25.15 | 25.26 | 25.40 |

![Gaussian 数量和 PSNR](figures/fig6_E0b_gaussians_psnr.png)

**图 6. E0b（单次运行）：Gaussian 数量和 PSNR 随 iteration 的变化。** 上：`total_points`。下：test PSNR（32 个 test view）和 train PSNR（官方固定的 5 个 training view 子集）；30k 时 test 为 25.40 dB，train 为 27.60 dB。数据：`eval_tb.csv`。

观察：
1. 15k 之后 Gaussian 数量不再变化（2,061,681）。这和官方默认的 `densify_until_iter=15000` 吻合。
2. 在每个 3k 整数倍之后的第一次评估（3.5k、6.5k、9.5k、12.5k），Gaussian 数量和 test PSNR 都会下降，然后恢复。时间点和默认的 `opacity_reset_interval=3000` 吻合。这个对应关系是根据默认值推断的；日志里没有记录 reset 或剪枝事件。
3. 15k 之后 test PSNR 仍在上升（从 15k 到 30k 提高了 0.57 dB），到 30k 还没有完全平稳。相邻两个点之间大约有 ±0.1 dB 的波动（例如 28k 25.36 → 28.5k 25.26 → 30k 25.40）。

## 6. 同 seed 重跑（E0 对比 E0b）

**表 4. seed、代码、数据、划分和环境都相同的两次运行的最终指标。**
来源：`outputs/{E0_truck_default,E0b_truck_curves}/{results,per_view}.json`，PLY header 通过 `summary.json` 读取。

| 指标 | E0 | E0b | 平均差值 E0b − E0 | 逐 view 差值：均值 ± 样本标准差（ddof=1，n = 32 个 view） | 逐 view 差值范围 |
|---|---|---|---|---|---|
| PSNR (dB) | 25.4392 | 25.3864 | −0.0528 | −0.0528 ± 0.2264 | [−0.662, +0.549] |
| SSIM | 0.88076 | 0.88065 | −0.00011 | −0.00011 ± 0.00114 | [−0.00219, +0.00250] |
| LPIPS | 0.14329 | 0.14299 | −0.00030 | −0.00030 ± 0.00122 | [−0.00338, +0.00216] |
| 最终 Gaussian 数量 | 2,050,685 | 2,061,681 | +10,996（+0.54%） | — | — |

- 只有 **两次运行**。标准差那一列描述的是差值在 32 个 test view 上的分布，不是对运行之间方差的估计。
- 在 PSNR 上，E0b 有 12 个 view 更高，E0 有 20 个 view 更高。
- 逐 view 的 PSNR 差值（标准差 0.23 dB）远小于 view 之间 PSNR 本身的差异（标准差 1.22 dB）。
- 即使 seed 相同，两次运行也不是逐位相同的。官方光栅化器有一个已知特性：它的 backward pass 用 atomic add 累加梯度，累加顺序不确定。这是一个可能的原因，但我们没有验证。E0b 额外的评估在 `torch.no_grad()` 下运行，不消耗随机数。我们认为它们没有改变训练，但这一点同样没有测试。

**E0 和 E0b 之间不能比较的项**（E0b 多跑了 58 次评估）：

| | E0 | E0b |
|---|---|---|
| 训练 wall time | 2583 s | 2769 s |
| `iter_time` 合计 | 1588 s | 1590 s |
| 峰值显存，nvidia-smi | 8005 MiB（约 13.2k） | 12281 MiB（约 13.4k） |
| 峰值显存，torch allocated / reserved | 5377 / 7188 MiB | 10243 / 11964 MiB |

![E0 与 E0b 的显存](figures/fig7_E0_vs_E0b_vram.png)

**图 7. E0 与 E0b 的 GPU 显存（nvidia-smi），各一次运行，不能直接比较。** 测量方法和映射到 iteration 的方式同图 3。15k 之后：E0 保持在 7541 MiB。E0b 在 15k 到 16.5k 之间为 8399–11277 MiB，约 16.5k 之后为 7683–8109 MiB。这些区间是 `vram_by_iter.csv` 里每个 iteration 区间内所有采样的范围。E0b 的曲线呈锯齿状：显存偏高和频繁评估同时出现。**原因没有确定**；没有做隔离实验。这里只作为观察记录。两次运行都远低于 16380 MiB。

## 7. 核查和审计

**自动检查。** 上面每次运行都通过了全部 15 项 collector 检查（[evaluation.md §5](evaluation.md#5-automatic-run-checks)）。

**外部审计。** 这个实验由外部审查者审计了三次（`/experiment-audit`，通过 Codex 调用 gpt-5.6-sol，只读，2026-11-16）：run01 是完整审计；run02 和 run03 是针对修正的精简复查。报告在项目仓库里：`3dgs-reproduce/refine-logs/EXPERIMENT_AUDIT.md`（run03，最新），run01 和 run02 放在同一目录。

| 检查 | 结果 |
|---|---|
| Ground truth 来源 | 三轮都是 PASS。`metrics.py` 用的 GT 图像来自数据集（run01：四次运行的全部 128 张 GT PNG 和数据集图像逐像素相同） |
| 分数归一化 | PASS：官方指标，没有重新归一化 |
| 范围、评测类型（真实 GT）、划分一致性、官方代码未修改 | PASS |
| 不归因于 16 GB / 对 E0b 的显存不下因果结论 | run01 为 FAIL，改写措辞后从 run02 起为 PASS |
| 数字 / 事实可追溯性（严格：每条事实性陈述都必须可追溯） | **三轮都是 FAIL**。run03 中审查者确认每个 *结果* 数字和单位换算都能追溯到原始文件。剩下的失败项都在 *过程记录* 里（进度日志和审计报告的措辞、没有保存输出的自测说法） |

小结：核心检查全部通过，所有结果数字都能追溯到原始文件。严格的可追溯性检查在过程记录上仍然失败。run03 之后，这些过程记录项都已修正，但按用户的决定没有做第四次审计，所以这些修正 **没有经过复审**。未关闭的事项列在 `EXPERIMENT_AUDIT.md` 的 "Fix status" 一节：辅助脚本 `analysis/check_audit_fixes.py` 里偏弱的检查，这个脚本只是工具，不是任何结果的证据。可选事项"把论文摘录和 sha256 放进仓库"已在之后完成，见 [reference/paper_3dgs_tables.md](reference/paper_3dgs_tables.md)。这一项同样没有经过审计。

## 8. 原始文件

| 内容 | 位置（这台主机） |
|---|---|
| 指标 | `outputs/<run>/results.json`、`per_view.json` |
| 汇总结果、全部检查 | `logs/train/<run>/summary.json`、`run_meta.json` |
| 控制台日志 | `logs/train/<run>/{wrapper,train,render,metrics}.log` |
| 曲线 | `logs/train/<run>/{loss,loss_ema,eval,eval_tb,vram,vram_by_iter}.csv` |
| torch 显存峰值 | `outputs/<run>/_wrap/<stage>_torch_mem.json` |
| 划分 | `outputs/SPLIT_truck_llffhold8.txt`、`logs/train/<run>/test_views.txt` |
| 渲染图、点云 | `outputs/<run>/{test,train}/ours_30000/`、`outputs/<run>/point_cloud/`（只在这台主机上） |
| 图 | `docs/figures/`。它们由项目仓库里的 `3dgs-reproduce/figures/gen_fig*.py` 生成（PNG，300 dpi），只读取镜像过来的原始文件。图 5 的三组渲染图/GT 是从这台主机拷贝到 `3dgs-reproduce/figures/data/E0_views/` 的 |
| 分析 | `3dgs-reproduce/refine-logs/RESULTS_ANALYSIS.md`、`RESULTS_TABLE.md`；`3dgs-reproduce/analysis/` |
