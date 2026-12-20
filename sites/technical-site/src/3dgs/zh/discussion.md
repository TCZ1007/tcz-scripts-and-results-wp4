# 讨论：差异、局限性、下一步

结果见 [results.md](results.md)。本页列出所有和官方设置不同的地方、结果 **不能** 说明什么，以及接下来可以做什么。

## 1. 和官方设置的差异

**官方代码：没有改动。** 官方仓库及其 submodule 里没有任何 tracked 文件被修改。每次运行前都会检查这一点（在仓库和每个 submodule 里运行 `git status --porcelain --untracked-files=no`，并核对 submodule 的 commit），外部审计也确认过。编译会在 `submodules/simple-knn` 里留下 untracked 文件；这不是代码修改（[environment.md §4](environment.md#4-differences-from-the-official-installation-and-why)）。

所有差异都在官方代码之外：

| 方面 | 官方 | 我们 | 原因 | 详情 |
|---|---|---|---|---|
| 环境 | 原样使用 `environment.yml` | 加 `mkl=2024.0` | `import torch` 失败：`undefined symbol: iJIT_NotifyEvent`（mkl ≥ 2024.1） | [environment.md](environment.md) Issue 1 |
| 环境 | 默认装有系统 CUDA SDK | 在 env 内从 `nvidia/label/cuda-11.6.2` 安装 `cuda-nvcc 11.6.124`、`cuda-cudart-dev`、`cuda-cccl` | 主机上没有 `nvcc`；`CUDA_HOME` 未设置；不做系统级安装 | Issue 2 |
| 环境 | 对 submodule 执行 `pip install` | 先删除 `submodules/*/build` 和 `*.egg-info` | 重新编译时悄悄复用了过期的 object 文件 | Issue 3 |
| 环境 | 没有 TensorBoard | 加 `tensorboard==2.11.2`、`six==1.16.0` | loss 和评估曲线；缺少 `six` 时官方的 import 会静默失败 | §3.2 |
| 编译 | — | extension 编译为 `sm_86` + PTX，在 sm_89 GPU 上运行 | PyTorch 1.12.1 把架构列表截到 8.6；没有出现报错 | "Note：sm_89" |
| 运行 | `python train.py / render.py / metrics.py` | 同样的脚本，由我们的 wrapper 通过 `runpy` 原样运行，加上 nvidia-smi 采样、torch 峰值记录、preflight 和事后检查 | 测量和来源追溯 | [training.md §4](training.md#4-running-an-experiment) |
| 参数 | 默认值 | 每次运行都加 `--eval`；E0b 另加每 500 次一个的 `--test_iterations` | 留出的 test set；E0b 的曲线 | [training.md §2](training.md#2-parameters) |
| 数据 | `tandt_db.zip` | 同一个文件，校验了 sha256；只用 *truck* | 范围 | [training.md §1](training.md#1-data) |
| 硬件 | 论文：NVIDIA A6000 | RTX 4060 Ti 16 GB | 任务要求 | — |

因为 E0 没有出现显存不足，所以没有做任何显存适配（降低分辨率、调整 densification、减少迭代次数）。

## 2. 局限性

结果 **不能** 说明的事：

1. **只有一个场景。** 只做了 *truck*。论文的 Tanks&Temples 平均值还包括 *train*，其他数据集（Mip-NeRF360、Deep Blending）也没有跑。显存结论（峰值 8005 MiB）只对这个 979×546 的场景成立。更大的场景或更高的分辨率可能需要更多显存。
2. **每种配置只跑了一次。** E0 是单次运行。唯一的重复是 E0b，而它还多了评估。两个样本给不出运行之间的方差。所以我们无法判断比论文高出的 +0.25 dB 是否有意义。
3. **没有 24 GB 对照。** 这里没有任何东西能支持"16 GB 显卡改变了质量或速度"的说法，所以我们不做这类判断。
4. **软件和硬件都和论文不同。** driver、CUDA、PyTorch 和 GPU 都不一样。extension 在 sm_89 GPU 上以 `sm_86` 代码（加 PTX）运行，不是为 Ada 原生编译的。这对速度或数值的影响没有测量。
5. **测量手段的局限。** nvidia-smi 每 0.5 s 采样一次，可能漏掉短的尖峰。torch 的峰值是整个阶段的最大值，没有时间戳。`iter_time` 只覆盖 forward 和 backward pass。E0 训练 wall time 里约有 995 s（2583 s − 1588 s）没有细分。
6. **没有解释清楚的观察。** E0b 在频繁评估时用的 GPU 显存比 E0 多（峰值 12281 对比 8005 MiB），原因没有被单独隔离出来。训练中评估和 `metrics.py` 之间 0.01 dB 的 PSNR 差距被归因于 8-bit PNG 量化，但没有测试。PSNR 和 Gaussian 数量的下降与 opacity reset 的对应关系，是根据训练日程推断的，不是来自日志里记录的事件。
7. **论文数字。** 对比用的是每个指标一个公开数字，取自 arXiv v1 的 PDF。没有核对之后的版本或官方的评测图像。
8. **审计状态。** 外部审计里严格的可追溯性检查在过程记录上仍然失败。第三轮之后的修正没有经过复审（[results.md §7](results.md#7-verification-and-audit)）。
9. **实时监控。** 官方控制台输出接到管道时是块缓冲的，所以评估结果那几行要到运行结束才出现（[training.md §4.3](training.md#43-files-a-run-produces)）。

## 3. 下一步

都还没做；按对 VAMR 项目的用处大致排序：

1. **TUM RGB-D（里程碑 M3）。** 在 TUM RGB-D 序列上运行同一套官方流程。这会让 baseline 更接近 VAMR 关注的机器人建图数据。它的数据准备不属于本阶段。协议上的决定写在 WP1 文献调研里（`vamr/wp1-baseline-3dgs-rgbd-literature-review.md`）。
2. **运行之间的方差。** 再用同一个 seed 跑三次或更多次 E0（每次大约 45 min GPU 时间），就能得到真实的波动范围，再拿和论文的差值来比。
3. **更多场景。** 先跑 *train*，再跑完整的 Tanks&Temples 和 Deep Blending。这样就能和论文 Table 1 做同口径的比较。
4. **E0b 的显存。** 做一个只改变评估频率、并在每次评估前后记录 torch 显存的隔离实验，就能看出是不是评估导致了额外的显存。
5. **wrapper 的小改进**（不改官方代码）：设置 `PYTHONUNBUFFERED=1`；收紧 `EXPERIMENT_AUDIT.md` 里列出的审计辅助脚本中偏弱的检查。
