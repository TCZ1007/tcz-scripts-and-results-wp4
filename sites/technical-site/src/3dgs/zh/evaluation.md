# 评测：划分、指标、测量和检查

训练好的模型如何变成 [results.md](results.md) 里的数字。训练和运行 wrapper 见 [training.md](training.md)。

## 1. Train/test 划分

**Official。** 使用 `--eval` 时，`readColmapSceneInfo`（`scene/dataset_readers.py`，`llffhold=8`）先把图像名排序，然后把下标满足 `idx % 8 == 0` 的图像设为 test view，其余是 training view。test 图像从不参与优化。

**Observed。** *truck*：251 张图像 → **219 train / 32 test**。test 列表（`000001.jpg`、`000009.jpg`、`000017.jpg`……）保存在 `outputs/SPLIT_truck_llffhold8.txt`。这个文件是 collector 在第一次运行（`M0_smoke`）时写出的，写之前和官方的 `cameras.json` 核对过。之后每次运行的 `logs/train/<run>/test_views.txt` 都必须和它逐字节相同，所以所有运行用的是同一个划分。`M0_smoke`、`M0_smoke_r2`、`E0_truck_default` 和 `E0b_truck_curves` 的划分完全一致。

## 2. 渲染

**Official。** `python render.py -m <model>` 加载最新保存的 iteration（30000），渲染所有 train 和 test 相机，把 `renders/` 和 `gt/` 两组 PNG 写到 `<model>/{train,test}/ours_30000/`。`gt/` 里的图像就是官方相机 loader 加载的数据集图像（*truck* 不做缩放，见 [training.md §1](training.md#1-data)）。渲染文件按 test 相机顺序编号为 `00000.png`–`00031.png`。每个编号对应的原始图像名记在 `logs/train/<run>/test_views.txt` 里，顺序相同。

## 3. 指标

**Official。** `python metrics.py -m <model>` 读取 test 的 `renders/` 和 `gt/` PNG，以 8-bit 图像读入后转成 [0, 1] 区间的 float，并逐 view 计算：

| 指标 | 实现 | 定义 |
|---|---|---|
| PSNR ↑ | `utils/image_utils.psnr` | 20·log10(1 / sqrt(MSE))，MSE 在所有像素和 RGB 通道上计算，峰值为 1 |
| SSIM ↑ | `utils/loss_utils.ssim` | 用 11×11 Gaussian 窗口计算的平均 SSIM |
| LPIPS ↓ | `lpipsPyTorch.lpips(net_type='vgg')` | 基于 VGG 特征的 LPIPS |

它把 32 个 test view 的平均值写进 `results.json`，逐 view 的值写进 `per_view.json`，key 都是 `ours_30000`。我们原样使用这两个文件；没有对任何分数重新归一化或重新计算。

两个需要知道的官方行为：
- 第一次运行会下载 VGG16 和 LPIPS 的权重（VGG16 为 528 MB）。
- `metrics.py` 用一个不带类型的 `except:` 包住了计算过程。出错时它打印 `Unable to compute metrics for model`，但仍然以 0 退出。所以退出码为 0 并不能证明指标真的算出来了。我们的 collector 改为检查文件本身（§5）。

**训练中的评估（官方，和 `metrics.py` 是两回事）。** 在每个 `--test_iterations` 步，`train.py` 里的 `training_report` 会渲染所有 test view，以及固定的 5 个 training view（`idx` 5、10、15、20、25）。它在 float 图像上计算 L1 和 PSNR，不经过 PNG 存取，并在评估前后各调用一次 `torch.cuda.empty_cache()`。这些值写在 `train.log`（`[ITER N] Evaluating test: L1 … PSNR …`）和 TensorBoard 里，和 `metrics.py` 的结果略有不同。E0 在 30k 时：训练中为 25.449，`metrics.py` 为 25.439 dB。我们认为是 8-bit PNG 的 quantisation（量化）造成的，但没有验证。**所有报告的指标都来自 `metrics.py`。** 训练中的评估值只用来画曲线。

## 4. 时间和显存的测量

这些全部是 **我们的** 实现，在官方代码之外。

| 量 | 测法 | 包含 / 不包含 |
|---|---|---|
| 阶段 wall time | 每个阶段前后各取一次 `date +%s.%N` → `stages.tsv` | train 的 wall time 包含进程启动、数据加载、densification、官方评估和保存 |
| `iter_time` | 官方 TensorBoard 标量：用 CUDA event 计时，从 forward pass 开始到 `loss.backward()` 结束 | 不包含 densification、optimiser step、评估和保存。E0：合计 1588 s，而 train wall time 是 2583 s；差额没有细分 |
| 显存，nvidia-smi | 整块 GPU 的 `memory.used`，每 0.5 s 采样一次，取每个阶段的最大值 | 包含 CUDA context、PyTorch 的缓存，以及其他进程（空闲基线 91 MiB）。可能漏掉短于 0.5 s 的尖峰 |
| 显存，torch allocated | 阶段结束时读取 `torch.cuda.max_memory_allocated()`（`gs_runpy.py`） | 进程在整个阶段内 tensor 占用的峰值。不包含 CUDA context 和缓存中空闲的块 |
| 显存，torch reserved | `torch.cuda.max_memory_reserved()` | PyTorch 的 caching allocator 从驱动申请到的峰值（≥ allocated）。它和 nvidia-smi 的差距主要来自 CUDA context 和非 PyTorch 的分配；没有细分 |
| OOM | 从 `torch.cuda.memory_stats()` 读取 `num_ooms`、`num_alloc_retries`；traceback 能给出准确的 iteration | 一次运行有没有 OOM，以这些为准，而不是看显存读数 |
| 显存随 iteration 的变化 | `scripts/31_vram_by_iter.py`：用官方 `iter_time` 事件的 wall_time 做线性插值，把每个采样的时间戳映射到 iteration → `vram_by_iter.csv` | iteration 1 之前或 30000 之后的采样没有对应的 iteration |

这三种显存读数测的是不同的东西。它们并排报告，从不互相替代。

## 5. 每次运行的自动检查

`scripts/collect_run.py post` 写出 `logs/train/<run>/summary.json`，里面有 `all_checks_pass` 和未通过的检查列表。[results.md](results.md) 里报告的每次运行 15 项检查全部通过：

| 检查 | 通过条件 |
|---|---|
| `preflight_clean` | Preflight（官方代码、env、GPU、数据、参数；[training.md §4.2](training.md#42-our-wrapper-what-we-actually-ran)）没有报错 |
| `pipeline_exit_zero` | train、render 和 metrics 都以 0 退出（进程本身和 `tee` 都是） |
| `training_complete` | 解析出的 `train.log` 里有官方的 "Training complete" 结束标志 |
| `cfg_args_match` | 官方 `cfg_args` 里 `eval=True`，source/model 路径、`images`、`depths`、`resolution` 都符合预期 |
| `split_matches_official_cameras_json` | `cameras.json` 里的顺序等于我们重新算出的 test 列表加上 train 列表 |
| `split_identical_to_reference` | `test_views.txt` 和 `outputs/SPLIT_truck_llffhold8.txt` 相同 |
| `ema_loss_finite` | 从 `train.log` 解析出的官方进度条 EMA loss 存在且有限 |
| `loss_curve_complete` | TensorBoard 里每个 iteration 都有有限的 L1、total loss 和 iter_time |
| `official_evals_present` | TensorBoard 在且仅在请求的评估 iteration 上有 test/train 的 PSNR、L1 和 `total_points`，日志在这些 iteration 上也有 test 和 train 的评估行。所有值都有限，`total_points` 是正整数，日志里的 PSNR 和 TensorBoard 里的 PSNR 相差在 1e-3 以内 |
| `vram_sampled` | nvidia-smi 采样覆盖所有阶段，间隔 ≤ 2 s |
| `torch_peak_recorded` | 每个阶段都写出了 torch 峰值显存 JSON，且 reserved 峰值 > 0 |
| `final_ply_valid` | 保存的最高 `point_cloud/iteration_*` 等于请求的迭代次数，其 PLY header 给出正的 vertex 数 |
| `test_renders_exact`, `train_renders_exact` | test 和 train 的渲染文件与 GT 文件恰好是预期的那些 |
| `results_json_valid` | `results.json` 和 `per_view.json` 只包含 `ours_<final iteration>`；逐 view 的 key 恰好是 32 个 test view 对应的 `00000.png`……；所有值有限；每个平均值和逐 view 平均值相差在 1e-4 以内（相对误差）；`metrics.log` 里没有 "Unable to compute metrics" |

对 collector 的修改用 `scripts/tests/regress_collect.sh CANDIDATE.py RUN` 测试。它在临时目录里重新收集一个已完成的运行，从不写入原始目录。为 E0b 扩展 collector 时，用新版本重新收集 E0 和 M0_smoke_r2，仍然是 15/15 通过。

## 6. 从已完成的运行复现这些数字

```bash
cat outputs/E0_truck_default/results.json                 # official mean metrics
python3 -c "import json;d=json.load(open('outputs/E0_truck_default/per_view.json'))['ours_30000'];print(sorted(d['PSNR'].items(),key=lambda x:x[1])[:3])"
cat logs/train/E0_truck_default/summary.json              # our collected summary (times, VRAM, checks)
```

[results.md](results.md) 里的图和派生统计量由项目仓库里的脚本生成（`3dgs-reproduce/figures/gen_fig*.py`、`3dgs-reproduce/analysis/*.py`）。这些脚本只读取镜像过来的原始文件。
