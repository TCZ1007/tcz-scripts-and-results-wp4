# 评测：指标、GT 的选择、运行检查和复核

训练好的模型怎样变成 [results.md](results.md) 里的数字。运行是怎么启动的、记录了什么，见 [training.md](training.md)。除了以 `/` 开头的路径，其余路径都相对于 `/home/ryan/ws/vamr/nerfstudio`。

## 1. 两套指标，从不混用

| | **统一评测（主表）** | nerfstudio `ns-eval`（只放附录） |
|---|---|---|
| 渲染图 | 我们导出的，存为无损 8-bit PNG | 在内存中渲染，浮点 |
| GT 像素 | 逐字节复制 E0 的 GT PNG（IJG libjpeg 9 解码，见 §3） | nerfstudio 缓存的图像（libjpeg-turbo 解码） |
| PSNR | 官方 3DGS 的 `utils/image_utils.psnr`，作用于 PNG | torchmetrics PSNR，作用于浮点图像 |
| SSIM | 官方 3DGS 的 `utils/loss_utils.ssim`（11×11 高斯窗口） | `pytorch_msssim` SSIM |
| LPIPS | `lpipsPyTorch` **VGG** | torchmetrics LPIPS **AlexNet**（`normalize=True`） |
| 代码 | `54c035f` 的官方 `metrics.py`，未修改，在 env `gaussian_splatting` 里运行 | nerfstudio 1.1.5，未修改 |
| 输出 | `outputs/<run>/unified/{results,per_view}.json` | `logs/train/<run>/ns_eval.json` |

统一评测用的代码、32 个 view、979×546 分辨率和 GT 像素，与给官方 3DGS E0 打分时完全相同，所以两个实现之间只有渲染图不同。LPIPS-VGG 和 LPIPS-AlexNet 的量级不同（N0：0.157 对 0.105），从不放在同一张表里。`ns-eval` 的数字只出现在 [results.md §8](results.md#8-appendix-nerfstudios-own-ns-eval)。

## 2. 统一评测（主表）

**第 1 步，导出（我们写的）：`scripts/30_render_test_png.py`。** nerfstudio 的 `ns-eval --render-output-path` 把 GT 和渲染图左右拼在一起、按序号命名，官方 `metrics.py` 读不了，所以我们在不改 nerfstudio 的前提下自己导出这些 view：

- `eval_setup(config, test_mode="test")` 加载最终 checkpoint，并以和 `ns-eval` 完全相同的方式建立 datamanager。view 来自 `pipeline.datamanager.fixed_indices_eval_dataloader`，也就是 `ns-eval` 遍历的那个列表。
- 每个 view 在 eval 模式、`torch.no_grad()` 下用 `model.get_outputs_for_camera` 渲染；`outputs["rgb"]` 截断到 [0, 1]，再像官方 `render.py` 那样对 CUDA tensor 调用 `torchvision.utils.save_image` 写出。
- eval 状态（有断言）：不在训练状态；eval 降采样因子为 1；checkpoint 是最后一步（29999）；加载后 `model.step` 为 30000，所以用的是 SH degree 3；评测背景是 splatfacto 的常量 `(0.1490, 0.1647, 0.2157)`（训练用随机背景；官方 3DGS 用黑色）。
- 目录结构和官方 `render.py` 一样：`outputs/<run>/unified/test/ours_29999/{renders,gt}/00000.png … 00031.png`；`names.txt` 的第 *i* 行是第 *i* 个 view 的图像名，顺序与划分文件一致（= E0 的顺序）。渲染图逐字节复制到 `outputs/<run>/unified_gt_turbo/`，配上另一份 GT（§4）。
- 断言（任何一项失败就以 1 退出；包装脚本随后跳过 `metrics.py`）：test 名单 = 划分文件；每个相机都是 979×546，没有畸变，只有一组内参；eval 状态如上；两个目录里都有 32 张渲染图 + 32 张 GT，都是 979×546；两个目录里的渲染图字节相同；主 GT 的字节 = E0 GT PNG 的字节；turbo GT = nerfstudio 缓存的 uint8 图像（并且 PNG 读写一个来回无损）。只记录、不判定：逐 view 地记录 turbo GT 和 E0 GT 差多少。

**第 2 步，官方指标（未修改）。** 在 `/home/ryan/ws/vamr/3dgs/gaussian-splatting`（env `gaussian_splatting`）里运行 `python -B metrics.py -m <dir>`，它读取每个 `<dir>/test/<method>/{renders,gt}`，把 8-bit PNG 转成 [0, 1] 的浮点数，逐 view 计算 PSNR（对全部像素和通道求 20·log10(1/√MSE)）、SSIM 和 LPIPS-VGG，把均值写到 `<dir>/results.json`，把逐 view 的值写到 `<dir>/per_view.json`，以方法目录名为键（这里是 `ours_29999`，E0 是 `ours_30000`）。VGG16 和 LPIPS 的权重在共享的 torch hub 缓存里。`metrics.py` 用一个裸 `except:` 包住循环，出错时仍以 0 退出，所以 collector 检查的是输出文件，而不是退出码（检查 12）。

## 3. 用哪份 GT 像素：决定 D3

**观察（Phase 3a，在任何训练运行之前）。** truck 的 JPG 在两个 env 里解码出的结果不同（[environment.md §9.1](environment.md#91-jpeg-decoding-differs-between-the-two-envs)）：

| Env | Pillow | JPEG 库 | 与 E0 的 GT PNG 相比 |
|---|---|---|---|
| `gaussian_splatting`（E0） | 9.2.0 | IJG libjpeg 9.0 | 完全相同（32/32 个 test view） |
| `nerfstudio` | 10.4.0 | libjpeg-turbo（API 6.2） | 251/251 张都不同；test view 平均 61.5% 的像素不同，平均 \|Δ\| 0.665 级，最大 42 |

nerfstudio 1.1.5 要求 `Pillow>=10.3.0`，所以它的 env 用不了 E0 的解码器。因此两个实现**训练**时用的像素略有不同（记为一项系统差异），而统一评测必须选定一份 GT。

**决定（用户，计划修订 R1）。**

- **主表：GT = 逐字节复制 E0 的 GT PNG**（`/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/`）。理由：E0 正是在这些像素上打的分，所以 E0 公布的数字不用重算就仍然有效，两行之间唯一不同的就是渲染图。
- **敏感性表：{E0, N0} × {E0 GT, libjpeg-turbo GT}**，让读者看到换 GT 会让每一行变化多少，以及 N0 − E0 的符号是否保持（[results.md §3](results.md#3-gt-decoder-sensitivity-22)）。
- 训练输入的差异只做记录；不改 nerfstudio 的依赖就无法消除它。

## 4. 敏感性 2×2

| 格子 | 渲染图 | GT | 由谁生成 |
|---|---|---|---|
| E0，E0 GT | E0 的官方 PNG | E0 的 GT | `scripts/40_gt_sensitivity_e0.sh` → `outputs/E0_gt_sensitivity/e0_gt/`（必须在 1e-5 之内等于 E0 公布的 `results.json`；实际完全相等） |
| E0，turbo GT | E0 的官方 PNG | libjpeg-turbo 解码 | 同一个脚本 → `outputs/E0_gt_sensitivity/turbo_gt/` |
| N0，E0 GT | N0 的导出 | E0 的 GT | 包装脚本的 `metrics` 阶段 → `outputs/N0_truck_default/unified/` |
| N0，turbo GT | N0 的导出（同样的字节） | libjpeg-turbo 解码（= nerfstudio 的缓存） | 包装脚本的 `metrics_gt_turbo` 阶段 → `outputs/N0_truck_default/unified_gt_turbo/` |

四个格子用的都是同一个官方 `metrics.py`。N0b 和 N2 也有同样的两个目录。

## 5. 时间和显存

这些都是我们自己测的，在 nerfstudio 之外。

- **阶段 wall time**：`stages.tsv`，每个阶段前后各取一次 `date +%s.%N`。`train` 阶段还包括建 datamanager 和缓存图像。
- **TB `Train Total (time)`**：nerfstudio 在整个训练循环外面的计时器，包括它训练中的评测和保存。
- **每步耗时之和**：从 TB `Train Iter (time)`（20 步的滑动平均；[training.md §7](training.md#7-what-each-run-records)）还原出的每步耗时之和。官方 3DGS 的 `iter_time` 只覆盖前向 + 反向，所以两个"每步"之和覆盖的代码不同，不做比较。
- **nvidia-smi**：每 500 ms 一次的整卡显存（空载基线 91 MiB）；每个阶段的峰值是该阶段开始到结束之间的最高采样值。
- **torch 峰值**：进程退出时读取的 `torch.cuda.max_memory_allocated/reserved`（`ns_runpy.py`）；不受采样间隔限制，但不包括 CUDA context。
- **采样会漏掉短暂的峰值。** 在 M0_smoke、N0 和 N0b 里，训练的 torch `max_memory_reserved` 比每一个 nvidia-smi 采样值都高。TB 的 `GPU Memory (MB)` 显示，torch 已分配显存在大约第 110 步（第一次单图评测前后，这时也会缓存评测图像）就达到最大值，而这块显存在一个采样间隔内就被释放了。释放机制没有查明。N2 的采样确实在第 100 步附近采到了一个 2551 MiB 的值。所以两种读数都报告。

## 6. 运行检查

`scripts/collect_run.py post` 把 14 项编号检查写进 `summary.json`（`plan_B0_checks`），另外 5 项写进 `run_meta.json`（`checks`）。只有 19 项全部通过且 collector 没有出错，`all_checks_pass` 才为 true。M0_smoke、N0、N0b 和 N2 都是 19/19 通过。

| # | 检查 | 通过条件 |
|---|---|---|
| 01 | `01_no_downscale_prompt` | 所有阶段日志里都没有 `Would you like to downscale` 或 `Downscaled images do not exist`，并且 `train.log` 存在 |
| 02 | `02_cameras_979x546` | （导出报告）每个相机都是 979×546，没有畸变，只有一组内参 |
| 03 | `03_test_names_equal_split_file` | 导出的 32 个 view 名和官方划分文件逐行相同，并且 train/test 恰好划分了 251 张图（219/32） |
| 04 | `04_data_digest_unchanged` | truck digest 运行前 = 运行后 = manifest = 固定值 `2a4b6940…`；`images/` 和 `sparse/` 的 stat digest 以及 `truck_ns` 的链接都没变 |
| 05 | `05_git_clean_pre_post` | nerfstudio HEAD 为 `6b60855` 且 `git status --porcelain` 为空；3dgs HEAD 为 `54c035f` 且没有 tracked 改动；运行前后相同 |
| 06 | `06_config_and_transforms_copied` | `config.yml` 和 `dataparser_transforms.json` 已复制到日志目录 |
| 07 | `07_final_ckpt_valid_and_gaussians_equal_tb_last` | 唯一的 checkpoint 是 `step-<iters−1>`，其中的 step 字段一致，它的 Gaussian 数等于 TB 里最后一个 `gaussian_count`（每 10 步记录一次；这之间不会发生 refinement） |
| 08 | `08_vram_sampled_timestamps_ok` | 每个阶段前后都有 nvidia-smi 采样，时间戳单调递增，没有超过 2.0 s 的间隔（包括到阶段边界的间隔） |
| 09 | `09_tb_fields_readable` | TB 里每 10 步有 loss 和 Gaussian 数，每步有迭代时间，每 1000 步有全图评测（PSNR、SSIM、LPIPS、fps、rays/s），最后一步有 `Train Total`，并且都是有限值 |
| 10 | `10_ns_eval_json_valid` | `ns_eval.json` 有有限的 PSNR、SSIM、LPIPS 和 fps，并且用的是检查 07 的 checkpoint |
| 11 | `11_render_export_ok` | 导出报告没有错误，用的是检查 07 的 checkpoint 且处于 eval 状态，写出了 32 张渲染图 + 32 张 979×546 的 GT，两个目录的渲染图字节相同，主 GT 的字节 = E0 的 GT，turbo GT = nerfstudio 的缓存 |
| 12 | `12_official_results_json_valid` | 两个目录里都是：正好一个方法键，`00000.png`–`00031.png` 每个指标都有 32 个有限的逐 view 值，逐 view 值的均值等于 `results.json`，并且 `metrics.log` 里没有 `Unable to compute metrics` |
| 13 | `13_psnr_unified_vs_ns_eval_within_0.05dB` | \|turbo GT 统一评测 PSNR − ns-eval PSNR\| ≤ 0.05 dB（GT 像素相同，所以只差 8-bit PNG 读写和指标代码）；主 GT 的差只做记录 |
| 14 | `14_gsplat_jit_cache_hit` | `train.log` 里没有 gsplat 的编译信息，并且 gsplat 的 JIT 二进制存在、运行前后 sha256 相同 |
| — | `config_matches_plan` | [training.md §4](training.md#4-training-settings) 里列出的 `config.yml` 字段等于 profile 和 nerfstudio 的默认值 |
| — | `torch_peak_recorded` | `train` 和 `ns_eval` 的 torch 峰值文件存在且 > 0 |
| — | `training_complete` | `train.log` 里有 `Training Finished` |
| — | `preflight_clean` | preflight（[training.md §5](training.md#5-the-run-wrapper)）通过且没有错误 |
| — | `pipeline_exit_zero` | 五个阶段都运行了，每个阶段及其 `tee` 都以 0 退出 |

观察到的检查 13 差值：−0.0020 dB（N0、N0b）和 −0.0017 dB（N2）。

## 7. 独立复核

下面这些步骤都不会写入已有的运行。

**a. 离线测试（CPU）。**

```bash
cd /home/ryan/ws/vamr/nerfstudio
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
PYTHONDONTWRITEBYTECODE=1 python scripts/tests/test_offline.py </dev/null
```

输出必须以 `ALL PASS` 结尾。如果不设 `PYTHONDONTWRITEBYTECODE=1`，只要 `collect_run.py` 改过，Python 就会重写 `scripts/__pycache__/collect_run.cpython-38.pyc`（在 `collect_run.py` 内部设置这个变量，对它自己的 import 来说已经太晚了）；除此之外这些测试不写任何东西。它们测试参数白名单和 profile、每步耗时的还原、包装脚本构建的 tyro 配置、预设里的字面值、splatfacto 源码里的评测背景常量、位姿统计辅助函数以及 stdin 保护。

**b. 从已有的 PNG 重算主表指标**，写到一个新目录（以 N0 为例）：

```bash
cd /home/ryan/ws/vamr/nerfstudio
NEW=/home/ryan/ws/vamr/nerfstudio/recheck_N0            # any directory that does not exist yet
mkdir -p $NEW/test
cp -r outputs/N0_truck_default/unified/test/ours_29999 $NEW/test/
source ~/miniforge3/etc/profile.d/conda.sh && conda activate gaussian_splatting
(cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m $NEW)
cmp $NEW/results.json outputs/N0_truck_default/unified/results.json && \
cmp $NEW/per_view.json outputs/N0_truck_default/unified/per_view.json && echo SAME
```

在这台主机上，重算结果和这次运行的 `results.json`、`per_view.json` 逐字节相同（2026-11-19 检查；数值见 [results.md §2](results.md#2-main-result-unified-evaluation-e0-gt)）。请像上面那样用 `cmp`：`diff <(python …) <(python …)` 这种写法在两条命令都失败时什么也不输出，看起来就像一致。

**c. GT 字节一致性。** `logs/audit/gt_hash_manifest.tsv`（576 行：目录、类型、PNG、view 名、sha256）保存了 E0、E0_gt_sensitivity、N0、N0b 和 N2 的每一张 GT 和渲染 PNG 的 sha256；它由 `scripts/70_gt_hash_manifest.py` 在 2026-11-19 写出，这个脚本同时断言了 N0/N0b/N2 的主 GT 在 32/32 个 view 上等于 E0 的官方 GT（日志 `logs/audit/70_gt_hash_manifest.txt`）。**重新运行这个脚本会覆盖清单**；要复核的话，请自己计算哈希再比较：

```bash
cd /home/ryan/ws/vamr/nerfstudio
T=$(mktemp -d)
sha256sum outputs/N0_truck_default/unified/test/ours_29999/gt/*.png | awk '{print $1}' > $T/n0_gt.sha
sha256sum /home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/*.png | awk '{print $1}' > $T/e0_gt.sha
cmp $T/n0_gt.sha $T/e0_gt.sha && echo "main GT == E0 GT (32 files)"
```

**d. 第三方代码状态。** `bash scripts/60_code_state.sh`（只读，输出到 stdout）检查：nerfstudio 的 clone（HEAD = tag v1.1.5，没有 tracked 或 untracked 改动）；import 的 nerfstudio 就是这个 clone 的 editable install；nerfstudio 和 gsplat 的 RECORD 里每个文件的 sha256；gsplat 包目录里没有 RECORD 之外的文件；gsplat 的 JIT 二进制的 sha256 和所有运行记录的相同。它最后输出一行 `RESULT: OK` 或 `RESULT: FAIL`（exit 1）。保存的输出：`logs/audit/60_code_state_20261119_v3.txt`（RESULT: OK）。

**e. 确定性的数字审计（在项目仓库里，不在这台主机上）。** `nerfstudio-reproduce/scripts/reaudit_check.py`（只用标准库）从镜像的 `results.json`、`per_view.json` 和原始日志重新生成结果文档里的数字，并要求每个数字都精确出现在对应表格的对应行；它还从清单行重新推出 GT 一致性，并检查代码状态日志。216 项检查，全部通过（`refine-logs/REAUDIT_CHECK.json`）。这些文档也用了同样的方法：`nerfstudio-reproduce/scripts/docs_check.py` → `refine-logs/DOCS_CHECK.json`。这些脚本、`analyze_results.py` 以及 `refine-logs/` 里的报告只在工作站上的项目仓库里，不在这台主机上；在这台主机上可以用镜像的原始文件重算推导出的数字，但不能用这些脚本比对。

**f. 外部审计。** 第 1 轮（Codex，2026-11-19）在两点上失败：一个推导比值是用四舍五入后的值算的（写成 49×，应为 47×）；从镜像文件只能复核 3/32 个 view 的 GT 字节一致性。两点当天都已修复（比值，以及上面的 32 个 view 的清单）。第 2 轮（缩小范围：上面的确定性检查脚本，由 Codex 审查）通过。报告：`nerfstudio-reproduce/refine-logs/EXPERIMENT_AUDIT.{md,json}`。

## 8. nerfstudio 的 `ns-eval`

`ns-eval --load-config outputs/<run>/splatfacto/run/config.yml --output-path logs/train/<run>/ns_eval.json` 渲染同样的 32 个 view（同一个 checkpoint，同样的 eval 状态），在内存中对照 nerfstudio 缓存的 GT（libjpeg-turbo 解码），用 torchmetrics PSNR、`pytorch_msssim` SSIM 和 torchmetrics LPIPS-AlexNet 打分。它还报告 fps。因为它的 GT 是 turbo 解码，所以只和 turbo GT 的统一评测结果比较（检查 13），从不和主表比较。
