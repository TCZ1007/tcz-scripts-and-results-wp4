# 训练：数据、参数、显存方案和命令

前提：[environment.md](environment.md) 里搭建的环境（`gaussian_splatting`，spec hash `e175637c`）。输出如何评测见 [evaluation.md](evaluation.md)；具体数字见 [results.md](results.md)。

## 1. 数据

**Official。** 官方 README 给出了经过 COLMAP 处理的 Tanks&Temples + Deep Blending 压缩包 `tandt_db.zip`（`https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/datasets/input/tandt_db.zip`）。我们只用 *truck* 场景，按发布时的样子原样使用：`tandt/truck/images/`（251 张 JPEG）和 `tandt/truck/sparse/0/`（COLMAP 模型）。没有重新跑 COLMAP，也没有用 `convert.py`。

**我们的脚本。** `scripts/10_get_data.sh` 只从上面那个 URL 下载，解压到 `data/tandt_db/`，检查 `truck/images` 和 `truck/sparse/0` 存在，并且只写一次 `data/tandt_db/DATA_MANIFEST.json`。之后 manifest 只读取和校验，从不改写。日志：`logs/data/get_tandt_db_<timestamp>.log`。

| 项目 | 值（来自 `DATA_MANIFEST.json`） |
|---|---|
| zip sha256 | `816e62f22a161abbfe841d2a6b10cdf036e297c9fa289b3bfeee9c6ec526d7e1` |
| zip 大小 | 682,628,995 bytes |
| truck 图像 | 251 张，全部为 979×546 |
| truck 文件 digest（images/ + sparse/0） | `2a4b69404447089405185a6f3ded714e940416e2004f0d1e1418d78ea2424c90` |

第一次加载时，官方读取器会写出 `sparse/0/points3D.ply`（由 `points3D.bin` 转换而来）。它不计入 digest。

**Observed。** 图像宽 979 px。官方 loader（默认 `-r -1`）只对宽度超过 1600 px 的图像做缩小，所以 *truck* 是在原始分辨率下训练的。我们的计划当初错误地以为会被缩小；这个错误已在计划的勘误中注明。

## 2. 参数

### 2.1 原样使用的官方默认值（E0）

E0 传给 `train.py` 的只有 `-s`、`-m` 和 `--eval`。起作用的主要默认值如下（来自 `54c035f` 的 `arguments/__init__.py` 和 `train.py`）：

| 类别 | 参数 | 默认值 |
|---|---|---|
| Model | `sh_degree` | 3 |
| Model | `resolution`（`-r`） | -1（只对宽度超过 1600 px 的图像缩小） |
| Model | `data_device` | cuda |
| Model | `white_background` | False |
| Optimisation | `iterations` | 30,000 |
| Optimisation | `position_lr_init` → `position_lr_final` | 1.6e-4 → 1.6e-6（在 30,000 步内衰减） |
| Optimisation | `feature_lr` / `opacity_lr` / `scaling_lr` / `rotation_lr` | 0.0025 / 0.025 / 0.005 / 0.001 |
| Optimisation | `lambda_dssim` | 0.2（loss = 0.8·L1 + 0.2·D-SSIM） |
| Densification | `densify_from_iter` / `densify_until_iter` | 500 / 15,000 |
| Densification | `densification_interval` | 100 |
| Densification | `densify_grad_threshold` | 0.0002 |
| Densification | `percent_dense` | 0.01 |
| Densification | `opacity_reset_interval` | 3000 |
| Optimiser | `optimizer_type` | default（Adam） |
| Logging | `--test_iterations` / `--save_iterations` | 7000 30000 / 7000 30000 |
| Seed | `safe_state()` | `random`、`numpy`、`torch` 的 seed 都设为 0 |

E0 记录下来的 `cfg_args`（`outputs/E0_truck_default/cfg_args`）确认了 `eval=True`、`resolution=-1`、`sh_degree=3`、`data_device='cuda'`、`images='images'`、`depths=''`。

这里的 **densification**（增密）是 3DGS 的核心机制：训练过程中，在重建不足的区域把 Gaussian 克隆或分裂成更多个，同时剪掉透明度过低的 Gaussian，所以 Gaussian 的数量会在训练中不断变化。

### 2.2 我们额外传入的参数

| Run | 额外的 `train.py` 参数 | 原因 |
|---|---|---|
| 全部 | `--eval` | 官方 flag，每 8 张图留出 1 张作为 test set（见 [evaluation.md §1](evaluation.md#1-traintest-split)）。不加它就没有 test set |
| M0_smoke(_r2) | `--iterations 1000` | 只用于流程检查 |
| E0_truck_default | 无 | 主结果 |
| E0b_truck_curves | `--test_iterations 500 1000 … 30000`（60 个值） | 评估曲线。官方 `training_report` 在 `torch.no_grad()` 下运行，不消耗随机数；`--save_iterations` 不受影响 |

wrapper 只接受白名单内的额外参数（`--iterations`、`-r/--resolution`、`--densify_grad_threshold`、`--densify_until_iter`、多值的 `--test_iterations`），并且绝不允许它们覆盖 `-s`、`-m`、`--eval`、`-i` 或 `-d`。设这个白名单，是为了让原计划的显存适配实验每次只改一个参数。

## 3. 16 GB 显存方案

计划（`3dgs-reproduce/refine-logs/EXPERIMENT_PLAN.md`，里程碑 M2）事先定好了顺序：从官方默认值出发，只有在实际出现 CUDA OOM 之后才改动，每次运行只改一处。E1 只加 `-r 2`（降低分辨率）。E2 只改 `--densify_grad_threshold 0.0004`，如果仍然 OOM，再单独试 `--densify_until_iter 10000`。E3 是能跑通的最小组合。减少迭代次数放在最后考虑，而且要先征求同意。

**Observed。** E0 跑完时 `num_ooms=0`、`num_alloc_retries=0`。训练峰值是 8005 MiB（nvidia-smi），整卡 16380 MiB，所以 E1–E3 **没有跑**。对这个场景和这台机器来说，官方默认配置就是 16 GB 配置。这不能说明更大场景的情况，我们也没有 24 GB 的运行可以对比。显存数字及其定义见 [results.md §2](results.md#2-main-result-e0) 和 [evaluation.md §4](evaluation.md#4-time-and-memory-measurement)。

## 4. 运行一次实验

### 4.1 纯官方命令

除了路径和我们的测量工具之外，wrapper 运行的就是下面这些：

```bash
source ~/miniforge3/etc/profile.d/conda.sh && conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
python train.py   -s /home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck -m /home/ryan/ws/vamr/3dgs/outputs/<run> --eval
python render.py  -m /home/ryan/ws/vamr/3dgs/outputs/<run>
python metrics.py -m /home/ryan/ws/vamr/3dgs/outputs/<run>
```

### 4.2 我们的 wrapper（实际运行的方式）

```bash
cd /home/ryan/ws/vamr/3dgs
tmux new-session -d -s e0  "scripts/20_run_3dgs.sh E0_truck_default"
tmux new-session -d -s e0b "scripts/20_run_3dgs.sh E0b_truck_curves --test_iterations 500 1000 1500 2000 2500 3000 3500 4000 4500 5000 5500 6000 6500 7000 7500 8000 8500 9000 9500 10000 10500 11000 11500 12000 12500 13000 13500 14000 14500 15000 15500 16000 16500 17000 17500 18000 18500 19000 19500 20000 20500 21000 21500 22000 22500 23000 23500 24000 24500 25000 25500 26000 26500 27000 27500 28000 28500 29000 29500 30000"
```

实际执行的完整命令行写在 `logs/train/<run>/wrapper.log` 的开头几行。`scripts/20_run_3dgs.sh RUN [extra args]` 依次做下面几件事（全部是 **我们的** 代码，在官方仓库之外）：

1. 获取 GPU 锁（`flock`），保证同一时间只跑一个任务。如果 `outputs/RUN` 或 `logs/train/RUN` 已存在，或者有任何进程在用 GPU，就拒绝运行。
2. **Preflight**（`scripts/collect_run.py pre`）：官方仓库位于 `54c035f`、tracked 文件干净、submodule commit 符合预期；env hash 为 `e175637c`，实时的 `pip freeze` / `conda list` 和 lock 文件一致；编译出的 extension `.so` 文件的 sha256；GPU 型号和 16 GB 显存；数据 digest 和 manifest 一致；额外参数在白名单内。
3. 启动 `nvidia-smi` 采样（0.5 s 一次，整卡显存，使用 nvidia-smi 自带的时间戳）。
4. 通过 `scripts/gs_runpy.py` 依次运行 `train.py`、`render.py`、`metrics.py`。它用 `runpy` 把每个官方脚本原样当作 `__main__` 运行，cwd、`sys.argv` 和 `sys.path[0]` 都和直接 `python train.py` 一样。运行结束或抛出异常时，它记录 `torch.cuda.max_memory_allocated/reserved` 和 OOM 次数。每个阶段都 `tee` 到 `logs/train/RUN/<stage>.log`，退出码和 wall time 记在 `stages.tsv`。
5. **Post**（`scripts/collect_run.py post`）：提取曲线和元数据，并运行 [evaluation.md §5](evaluation.md#5-automatic-run-checks) 里列出的 15 项检查。只有流程和所有检查都通过时，wrapper 才以 0 退出。

### 4.3 一次运行产出的文件

| 路径 | 归属 | 内容 |
|---|---|---|
| `outputs/RUN/point_cloud/iteration_{7000,30000}/point_cloud.ply` | 官方 | 训练好的 Gaussian |
| `outputs/RUN/{cfg_args,cameras.json}` | 官方 | 模型参数；相机列表（先 test 后 train） |
| `outputs/RUN/events.out.tfevents.*` | 官方 | TensorBoard 标量（loss、iter_time、评估结果） |
| `outputs/RUN/{test,train}/ours_30000/{renders,gt}/` | 官方 | `render.py` 输出的 PNG |
| `outputs/RUN/{results,per_view}.json` | 官方 | `metrics.py` 算出的指标 |
| `outputs/RUN/_wrap/` | 我们 | `run_meta.json`、`summary.json`、`<stage>_torch_mem.json`、三张渲染与 GT 对比的 PNG |
| `logs/train/RUN/{train,render,metrics,wrapper}.log` | 我们（tee） | 完整的控制台输出 |
| `logs/train/RUN/stages.tsv` | 我们 | 每个阶段的起止 epoch 时间和退出码 |
| `logs/train/RUN/loss.csv`、`loss_ema.csv` | 我们（取自官方 TB / 日志） | 每个 iteration 的 L1、total loss、iter_time；tqdm 的 EMA loss |
| `logs/train/RUN/eval.csv`、`eval_tb.csv` | 我们（取自官方日志 / TB） | 训练中的评估结果（`eval_tb.csv` 从 E0b 开始才有） |
| `logs/train/RUN/vram.csv`、`vram_by_iter.csv` | 我们 | nvidia-smi 采样；同一批采样映射到 iteration 编号后的版本（`scripts/31_vram_by_iter.py`） |
| `logs/train/RUN/test_views.txt` | 我们 | 这次运行的 test 图像名 |

**TensorBoard。** 官方 `train.py` 只有能 import TensorBoard 时才会写入。官方环境不包含它，所以我们加了 `tensorboard==2.11.2` 和 `six==1.16.0`（[environment.md](environment.md) 3.2 节）。缺少 `six` 时，import 会抛出 `ImportError`，被 `train.py` 捕获，记录功能就悄悄关闭了。

**观察到的日志缓冲。** stdout 是管道时，官方 `print` 的输出是块缓冲的。在 E0 里，连 7k 的评估那一行都是训练结束时才出现在 `train.log` 里。collector 是在运行结束后读完整日志，所以结果不受影响，但这些行没法用于实时监控，硬崩溃时还可能丢失。在 wrapper 里设 `PYTHONUNBUFFERED=1` 就能解决，不用碰官方代码。这一点还没有做。

## 5. 运行时间

| Run | train | render | metrics | 来源 |
|---|---|---|---|---|
| M0_smoke_r2（1000 it） | 44.7 s | 88.9 s | 38.7 s | `logs/train/M0_smoke_r2/summary.json` |
| E0_truck_default | 2583 s（43.1 min） | 94 s | 39 s | `logs/train/E0_truck_default/summary.json` |
| E0b_truck_curves | 2769 s | 94 s | 39 s | `logs/train/E0b_truck_curves/summary.json` |

E0b 的训练时间包含额外的 58 次评估，不能和 E0 比较。在新主机上第一次运行 `metrics.py` 还会下载 VGG16 和 LPIPS 权重（VGG16 为 528 MB，需要几分钟；这发生在 `M0_smoke` 里）。
