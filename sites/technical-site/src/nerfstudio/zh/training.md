# 训练：数据、划分、命令和记录内容

每次运行是怎么产生的。环境见 [environment.md](environment.md)；输出怎样打分和检查见 [evaluation.md](evaluation.md)；数字见 [results.md](results.md)。除了以 `/` 开头的路径，其余路径都相对于工作区根目录 `/home/ryan/ws/vamr/nerfstudio`。

## 1. 数据

**官方数据，共享使用。** `data/tandt_db` 是指向 `/home/ryan/ws/vamr/3dgs/data/tandt_db` 的软链接，也就是官方 3DGS 的 E0 用的那份官方 `tandt_db` 下载。没有复制任何文件。*truck* 在 `tandt/truck/images/` 下有 251 张 979×546 的 JPG 图像，在 `tandt/truck/sparse/0/` 下有一个 COLMAP 模型。

数据当作只读处理。它的身份是 `/home/ryan/ws/vamr/3dgs/data/tandt_db/DATA_MANIFEST.json` 里的 *truck* digest（`2a4b69404447089405185a6f3ded714e940416e2004f0d1e1418d78ea2424c90`，对 `images/` 和 `sparse/0/` 排序后的 `(relative path, file sha256)` 列表算 sha256，不包括官方 3DGS 之前写出的 `points3D.ply`）。collector 在每次运行前后都重算这个值，变了就判失败（检查 04，[evaluation.md §6](evaluation.md#6-the-run-checks)）。

## 2. Train/test 划分

**官方行为（nerfstudio v1.1.5）。** colmap dataparser 的默认值是 `eval_mode="interval"`、`eval_interval=8`：图像按 COLMAP image ID 排序，`idx % 8 == 0` 的图像都是 test view。

**和 E0 的划分相同。** 对 *truck* 来说，COLMAP image ID 的顺序等于文件名顺序（`scripts/00_check_split_order.py`，日志 `logs/data/00_check_split_order.txt`），所以 nerfstudio 选出的 **219 train / 32 test** 个 view 和官方 3DGS（对排序后的文件名用 `llffhold=8`）完全相同。参照名单是官方划分文件 `/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt`（32 个文件名，`000001.jpg`、`000009.jpg`、…、`000249.jpg`）。

**在真实运行上检查过，不只是读源码。** M0a 写出 nerfstudio 实际用的 test 名单（`logs/train/M0a_dataparser/test_names.txt`）；每次训练运行都写出它导出的 view 名单（`logs/train/<run>/names.txt` 和 `outputs/<run>/unified/names.txt`）。每份名单都必须和划分文件逐行相同（检查 03）。全部相同；审计比较了它们的 sha256（[evaluation.md §7](evaluation.md#7-independent-re-checking)）。

## 3. 相机尺寸不一致和 D2 设置

**问题（官方行为）。** *truck* 的 `sparse/0/cameras.bin` 是一个 **1957×1091** 的 PINHOLE 相机（fx 1163.2547、fy 1156.2804、cx 978.5、cy 545.5），但图像是 **979×546**。官方 3DGS 只用 COLMAP 尺寸算视场角，再按图像尺寸渲染，所以不受影响。nerfstudio 的 colmap dataparser 用 COLMAP 尺寸建相机；它根据图像尺寸自动选的降采样因子是 1。于是默认设置会在"图像尺寸等于相机尺寸"这个断言上失败（`nerfstudio/data/datamanagers/full_images_datamanager.py:207`）。**默认命令在这份数据上跑不起来。**

**我们的改动：方案 A（决定 D2）。** 不改代码，也不往数据里写任何东西：

1. `bash scripts/05_make_truck_ns.sh` 建立 `data/truck_ns/`，里面正好三个软链接（日志 `logs/data/05_make_truck_ns.txt`）：

   | 链接 | 目标 |
   |---|---|
   | `data/truck_ns/images` | `/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images` |
   | `data/truck_ns/images_2` | 同一个 `images/` 目录 |
   | `data/truck_ns/sparse` | `/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/sparse` |

   这个脚本可以重复执行；如果 `truck_ns` 本身是软链接、里面有别的东西、或者某个链接指向别处，它就报错。
2. 每条 nerfstudio 命令都用 dataparser 参数 `colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil`。因子为 2、取整方式为 `ceil` 时，相机变成 979×546，fx、fy、cx、cy 都减半；dataparser 从 `images_2/` 读图，而那里就是原始的 979×546 图像。

**对内参的影响（观察，M0a，`logs/train/M0a_dataparser/intrinsics_table.md`）。** 官方 3DGS 渲染时，焦距按"图像尺寸 / COLMAP 尺寸"缩放，主点在图像中心；nerfstudio 用的是减半后的 COLMAP 值：

| | nerfstudio（D2-A，实测） | 官方 3DGS 渲染时的等效值 | 差 |
|---|---|---|---|
| fx | 581.6274 | 581.9246 | −0.051% |
| fy | 578.1402 | 578.6701 | −0.092% |
| cx | 489.2500 | 489.5000 | −0.250 px |
| cy | 272.7500 | 273.0000 | −0.250 px |

这是 N0 和 E0 之间已记录、但没有隔离的差异之一（[discussion.md §1](discussion.md#1-differences-from-official-3dgs)）。

### 3.1 为什么每条 nerfstudio 命令都带 `</dev/null`

nerfstudio 的 colmap dataparser 判断降采样图像是否存在，只看文件夹 `images_2/` 在不在。如果不在，它会在终端上问要不要生成降采样图像，然后把它们写进 `images_2/`。这里的 `images_2/` **就是原始图像目录**，所以一旦有人回答了这个提问，就可能写进共享数据。为了让这种情况不可能发生：

- 每条 nerfstudio 命令（ns-train、ns-eval、我们的导出脚本、M0a）都以 stdin = `/dev/null` 运行；
- `scripts/ns_runpy.py`、`scripts/collect_run.py` 和 `scripts/10_check_ns_dataparser.py` 除非 stdin 是 `/dev/null` 且工作目录是工作区根目录，否则拒绝启动（非 tty 的管道也可能回答提问，所以"不是终端"还不够；`config.yml` 里存的是相对路径，所以要在根目录）；
- 检查 01 在每个阶段的日志里搜索提问文字（`Would you like to downscale`、`Downscaled images do not exist`），检查 04 比较运行前后的数据 digest 以及 `images/` / `sparse/` 的 stat digest。

没有任何一次运行出现过提问文字，数据也从来没有变过。

## 4. 训练设置

**官方默认值，没有改动。** 每次运行都用 nerfstudio 的预设（`splatfacto`）及其默认值。包装脚本只加了输出命名和 D2 的 dataparser 参数：

| 包装脚本设置的参数 | 值 | 原因 |
|---|---|---|
| `--vis` | `tensorboard` | 主机没有图形界面：不开网页 viewer，改写 TensorBoard 日志。不改变任何训练参数 |
| `--output-dir` / `--experiment-name` / `--timestamp` | `outputs` / `<run>` / `run` | 固定的运行目录 `outputs/<run>/splatfacto/run/` |
| dataparser | `colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil` | D2（§3） |
| `--max-num-iterations` | `1000` | 只用于 `M0_smoke` |
| `--pipeline.model.camera-optimizer.mode` | `SO3xR3` | 只用于 `N2_truck_camopt` |

**保留的默认值（每次运行都检查）。** 训练结束后，collector 读取这次运行的 `config.yml`，把下面这些字段和 nerfstudio 自己的预设及 dataparser 默认值比较（`config_matches_plan`）。下表是 N0 的 `config.yml` 里的值（`logs/train/N0_truck_default/run_meta.json`，`config_key_fields`）；N0b 完全相同，N2 只有 `camera_optimizer_mode` 不同：

| 字段 | 值 | 字段 | 值 |
|---|---|---|---|
| `max_num_iterations` | 30000 | `seed`（`machine.seed`） | 42 |
| `mixed_precision` | false | `steps_per_save` | 2000（`save_only_latest_checkpoint` 为 true） |
| `steps_per_eval_image` | 100（一张 test 图） | `steps_per_eval_all_images` | 1000（全部 32 张 test 图） |
| `eval_mode` / `eval_interval` | interval / 8 | `load_3D_points` | true |
| `auto_scale_poses` | true | `orientation_method` / `center_method` | up / poses |
| `cache_images` / `cache_images_type` | gpu / uint8 | `camera_optimizer.mode` | off |
| `background_color` | random（训练时） | `sh_degree` | 3 |
| `num_downscales` / `resolution_schedule` | 2 / 3000 | `use_bilateral_grid` | false |
| `cull_alpha_thresh` | 0.1 | `densify_grad_thresh` | 0.0008 |
| `steps_per_log` / `max_buffer_size` | 10 / 20 | | |

默认值带来的三点后果，在和 E0 比较时很重要：

- `num_downscales=2`、`resolution_schedule=3000` 时，第 0–3k 步用 1/4 分辨率训练，第 3k–6k 步用 1/2，之后全分辨率。
- nerfstudio 默认在训练中做评测（每 100 步一张图，每 1000 步全部 32 张），并每 2000 步保存一次；训练的 wall time 和峰值显存都包含这些。E0 只在 7k 和 30k 评测。见 [results.md §5](results.md#5-time-memory-and-gaussian-count)。
- 最终 checkpoint 是 `step-000029999.ckpt`（30k 次更新，第 0–29999 步）；E0 的编号是 iteration 30000。

## 5. 运行包装脚本

`scripts/20_run_ns.sh RUN METHOD [extra args]` 端到端地跑完一个实验。它只是在未经修改的 nerfstudio 和官方 3DGS 入口外面加了测量和检查。

**开跑之前的保护。**
- 一次只跑一个 GPU 任务：它会拿到这里的 `.gpu.lock` 和 3dgs 工作区的 `.gpu.lock`（以只读方式打开）。
- `mkdir outputs/<run>` 和 `mkdir logs/train/<run>`：任何一个已存在就失败。**已有的运行永远不会被覆盖。**
- `collect_run.py pre`（preflight，运行前检查）：run 名必须是计划好的 profile 之一，方法和额外参数必须和它完全一致；nerfstudio HEAD = `6b60855`，clone 干净；3dgs HEAD = `54c035f`，tracked 文件干净；当前 env = spec hash `37fe5e5f`，并且和 lock 文件完全一致；只有一张 RTX 4060 Ti，GPU 上没有 compute 进程；数据 digest = manifest = 固定值；251 张 979×546 的图像；划分文件有 32 个文件名；D2 软链接正确；gsplat 的 JIT 二进制存在（记录它的 sha256）。

**计划好的 profile。** `scripts/collect_run.py`：

```python
PROFILES = {
    "M0_smoke": ("splatfacto", {"max-num-iterations": 1000}),
    "M0_doccheck": ("splatfacto", {"max-num-iterations": 1000}),   # added 2026-11-19 for the documentation check
    "N0_truck_default": ("splatfacto", {}),
    "N0b_truck_rerun": ("splatfacto", {}),
    "N2_truck_camopt": ("splatfacto", {"pipeline.model.camera-optimizer.mode": "SO3xR3"}),
    "N1_truck_big": ("splatfacto-big", {}),
}
```

额外参数只接受 `--max-num-iterations <int>` 和 `--pipeline.model.camera-optimizer.mode off|SO3xR3`（`ALLOWED_EXTRA`）。新的运行（比如一次重跑）需要在 `PROFILES` 里加一项；这是对我们脚本的改动，要记在项目的 `PROGRESS_LOG.md` 里（到目前为止唯一的一次这类改动是 `M0_doccheck`，插入了一行；改动前的文件保存为 `doccheck_20261119/collect_run.py.orig`）。`scripts/tests/test_offline.py` 检查每个 profile 都能被解析。

**各阶段**（每个阶段 stdin 都是 `</dev/null`，输出 `tee` 到 `logs/train/<run>/<stage>.log`，开始和结束时间以及退出码追加到 `logs/train/<run>/stages.tsv`）。一个 nvidia-smi 采样进程（`--query-gpu=timestamp,memory.used,utilization.gpu`，每 500 ms 一次，`stdbuf -oL`）从训练开始前 3 s 到最后一个阶段结束后 3 s 写入 `logs/train/<run>/vram.csv`。

| 阶段 | 命令（包装脚本实际执行的） |
|---|---|
| `train` | `python scripts/ns_runpy.py --stats outputs/<run>/_wrap/train_torch_mem.json -- ns-train <method> --vis tensorboard --output-dir outputs --experiment-name <run> --timestamp run [extra] colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil` |
| `ns_eval` | `python scripts/ns_runpy.py --stats outputs/<run>/_wrap/ns_eval_torch_mem.json -- ns-eval --load-config outputs/<run>/splatfacto/run/config.yml --output-path logs/train/<run>/ns_eval.json` |
| `render` | `python scripts/30_render_test_png.py --config outputs/<run>/splatfacto/run/config.yml --out outputs/<run>/unified --out-turbo outputs/<run>/unified_gt_turbo --report logs/train/<run>/render_export.json --names-out logs/train/<run>/names.txt` |
| `metrics` | `(conda activate gaussian_splatting && cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/nerfstudio/outputs/<run>/unified)` |
| `metrics_gt_turbo` | 同上，作用于 `outputs/<run>/unified_gt_turbo` |
| （收集） | `python scripts/collect_run.py post --run <run> --method <method> --out outputs/<run> --logdir logs/train/<run> --pipeline-exit <rc>` |

- `ns_runpy.py` 在同一个进程里调用 `nerfstudio.scripts.train:entrypoint` / `eval:entrypoint`，和 console script 的做法完全一样，并在退出时（包括出异常时）记录 `torch.cuda.max_memory_allocated/reserved`。没有打任何补丁。
- 如果训练失败，后面的阶段就跳过；如果 PNG 导出或它的某个断言失败，就不跑 `metrics.py`。collector 总会运行，并总会写出 `run_meta.json` / `summary.json`。
- 只有每个阶段和每项检查都通过，包装脚本才以 0 退出。包装脚本自己的输出写到 `logs/train/<run>/wrapper.log`。
- `PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0` 和 `python -B` 保证在读取 3dgs 工作区的 `metrics.py` 和 git 状态时不改动它（不生成 `__pycache__`，不刷新 git index）。

## 6. 每次运行的命令

所有运行都在 2026-11-18，远程主机时间（+0100）。每次运行用的都是审查过的脚本；没有一次重跑。

| Run | 命令（在工作区根目录） | 时间 | 结果 |
|---|---|---|---|
| D2 设置 | `bash scripts/05_make_truck_ns.sh` | 17:15 | 建了 3 个链接 |
| `M0a_dataparser` | `conda activate nerfstudio; mkdir -p logs/train/M0a_dataparser; python scripts/10_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 \| tee logs/train/M0a_dataparser/check.log` | 17:15 | 13/13 项检查 |
| `E0_gt_sensitivity` | `scripts/40_gt_sensitivity_e0.sh` | 17:15:39–17:17:06 | build 5/5，collect 3/3 |
| `M0_smoke` | 在 tmux 会话 `m0` 里运行 `scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000 </dev/null`（见下面的说明） | 17:17:29–17:20:03 | 19/19 项检查 |
| `N0_truck_default` | `tmux new-session -d -s n0 "scripts/20_run_ns.sh N0_truck_default splatfacto </dev/null; echo \$? > logs/train/N0_truck_default.exit"` | 18:43:54–19:02:01 | 19/19 项检查 |
| `N0b_truck_rerun` | `tmux new-session -d -s n0b "scripts/20_run_ns.sh N0b_truck_rerun splatfacto </dev/null; echo \$? > logs/train/N0b_truck_rerun.exit"` | 19:23:20–19:41:29 | 19/19 项检查 |
| `N2_truck_camopt` | `tmux new-session -d -s n2 "scripts/20_run_ns.sh N2_truck_camopt splatfacto --pipeline.model.camera-optimizer.mode SO3xR3 </dev/null; echo \$? > logs/train/N2_truck_camopt.exit"` | 19:42:31–20:01:33 | 19/19 项检查 |
| `M0_doccheck`（2026-11-19，文档检查） | `tmux new-session -d -s m0dc "scripts/20_run_ns.sh M0_doccheck splatfacto --max-num-iterations 1000 </dev/null; echo \$? > doccheck_20261119/M0_doccheck.exit"` | 12:53:46–12:56:22 | 19/19 项检查 |

- **M0a** 用 tyro 从包装脚本传给 ns-train 的同一组参数构建 `TrainerConfig`，按 `FullImageDatamanager.__init__` 的方式设置 dataparser，然后调用 `get_dataparser_outputs("train")` / `("test")`。只用 CPU，不训练。它的 13 项检查：cwd 是工作区根目录；stdin 是 `/dev/null`；219/32；test 名单 = 划分文件；train 和 test 不重叠且覆盖全部 251 张；图像经 `images_2` 读取；每个相机都是 979×546；图像文件尺寸 = 相机尺寸；没有畸变；只有一组内参；没有提问文字；preflight 干净；没有写入任何东西（数据 digest、`images/` 和 `sparse/` 的 stat digest、`truck_ns` 的条目前后相同）。输出：`check.log`、`dataparser.json`、`intrinsics_table.md`、`{train,test}_names.txt`。`--out` 可以是任意目录（不存在会自动创建）。
- **E0_gt_sensitivity** 不训练。它把 E0 已有的 test 渲染图和 GT 从 `/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/` 复制到 `outputs/E0_gt_sensitivity/e0_gt/`，把同样的渲染图和 libjpeg-turbo 解码的 GT 配成 `outputs/E0_gt_sensitivity/turbo_gt/`，然后对两者各跑一次官方 `metrics.py`。它必须在 1e-5 之内重现 E0 公布的 `results.json`（实际完全相同）。它只读取 3dgs 工作区，并检查运行前后其状态是干净的（当前版本在这次运行之后、2026-11-19 修订过，还要求 HEAD 为 `54c035f` 并检查 untracked 文件）。日志：`logs/train/E0_gt_sensitivity/`。如果输出目录已存在，它拒绝运行。
- **N0b** 和 N0 是同一条命令，只换了 run 名；它的 `config.yml` 除了名字、路径和时间戳之外都和 N0 相同。**N2** 和 N0 只差 `camera_optimizer.mode`（`'off'` → `SO3xR3`）。
- **M0_smoke**：项目日志里记录的命令是 `tmux new -s m0 "scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000 </dev/null"`。这种写法会 attach 到会话上，也不写退出文件，但 `logs/train/M0_smoke.exit` 存在（写于 17:20:03，即包装脚本结束时），内容是 `EXIT=0`，而 N 系列运行的退出文件里只有一个 `0`。所以实际输入的命令和日志里记录的不同（detached，带一个 `echo EXIT=...`）；它的原文没有保留。以后跑新的冒烟运行，请用 N0 那一行的 detached 写法。
- **M0_doccheck** 是文档检查（README，"修订与勘误"）里的冒烟运行：参数和 M0_smoke 相同，用了一个新的 profile 名；它写入 `outputs/M0_doccheck/` 和 `logs/train/M0_doccheck/`。它的数字不是结果。
- **N1**（`splatfacto-big`）是计划好的 profile，但没有运行。

## 7. 每次运行记录什么

每次运行，在 `logs/train/<run>/`（小文件，有镜像）和 `outputs/<run>/`（大文件留在这台主机上）下：

| 文件 | 内容 |
|---|---|
| `wrapper.log`、`<stage>.log`、`stages.tsv` | 完整的控制台输出；每个阶段的开始/结束 epoch 时间和退出码 |
| `vram.csv` | nvidia-smi 采样：时间戳、显存占用（MiB）、GPU 利用率，每 500 ms 一次 |
| `outputs/<run>/_wrap/{train,ns_eval}_torch_mem.json` | train / ns-eval 进程的 torch 分配器峰值 |
| `config.yml`、`dataparser_transforms.json` | 从 `outputs/<run>/splatfacto/run/` 复制而来 |
| `loss.csv` | TensorBoard 每 10 步的数据：总 loss、主 loss、scale 正则项、训练 PSNR、Gaussian 数、torch GPU 显存 |
| `gaussians.csv` | 每 10 步的 Gaussian 数 |
| `iter_time.csv` | TensorBoard 的 `Train Iter (time)`，以及还原出的每步耗时（见下） |
| `eval_all.csv`、`eval_image.csv` | nerfstudio 训练中的评测（每 1000 步测全部 32 张；每 100 步测一张） |
| `ns_eval.json` | nerfstudio 自己的指标（只放在附录） |
| `render_export.json`、`names.txt` | PNG 导出报告（断言、eval 状态、checkpoint、view 名称） |
| `metrics.log`、`metrics_gt_turbo.log` | 官方 `metrics.py` 的控制台输出 |
| `run_meta.json` | 全部信息：preflight、运行前后的快照（git、数据 digest、软链接、gsplat 二进制）、配置字段、checkpoint、各阶段时间、各阶段显存、torch 峰值、TensorBoard 字段检查、检查结果、备注 |
| `summary.json` | 主要数字和 14 项检查（`plan_B0_checks`）、`all_checks_pass`、`failed_checks` |
| `outputs/<run>/unified/`、`unified_gt_turbo/` | `test/ours_<step>/{renders,gt}/*.png`、`names.txt`、`results.json`、`per_view.json` |
| `outputs/<run>/splatfacto/run/` | nerfstudio 的运行目录：`config.yml`、`nerfstudio_models/step-000029999.ckpt`、TensorBoard 事件文件 |

**每步耗时。** TensorBoard 的 `Train Iter (time)` 不是单步的时间：nerfstudio 记录的是最近 ≤20 步（`max_buffer_size`）的滑动平均。直接求和会高估总时间。collector 把滑动平均反推回每步耗时（离线用 nerfstudio 自己的 `put_time` 验证过），报告它们的和（`iter_time_recovered_sum_s`），并列给出 `Train Total (time)`（整个训练循环，包括训练中的评测和保存）和 `train` 阶段的 wall time（还包括建 datamanager 和缓存图像）。

**显存。** 并列报告两种读数：nvidia-smi 的整卡显存（包括 CUDA context；空载基线 91 MiB），以及进程的 torch `max_memory_allocated` / `max_memory_reserved`。500 ms 的采样可能漏掉短暂的峰值；见 [evaluation.md §5](evaluation.md#5-time-and-memory)。

TensorBoard 事件文件很大（N0：458 MB，主要是评测图像），没有镜像；上面的 CSV 是从中抽取的。

## 8. 不用包装脚本运行

同样的实验，只用 nerfstudio 和官方 3DGS 的命令（不做检查，不做测量），在工作区根目录、先运行 `bash scripts/05_make_truck_ns.sh` 之后：

```bash
conda activate nerfstudio
ns-train splatfacto --vis tensorboard --output-dir outputs --experiment-name MY_RUN --timestamp run \
  colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil </dev/null
ns-eval --load-config outputs/MY_RUN/splatfacto/run/config.yml --output-path MY_RUN_ns_eval.json </dev/null
python scripts/30_render_test_png.py --config outputs/MY_RUN/splatfacto/run/config.yml \
  --out outputs/MY_RUN/unified --out-turbo outputs/MY_RUN/unified_gt_turbo \
  --report MY_RUN_render_export.json --names-out MY_RUN_names.txt </dev/null
conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/nerfstudio/outputs/MY_RUN/unified
```

`30_render_test_png.py` 是我们写的（nerfstudio 的 `ns-eval --render-output-path` 把 GT 和渲染图左右拼在一起、按序号命名，官方 `metrics.py` 读不了）。它的说明见 [evaluation.md §2](evaluation.md#2-unified-evaluation-main-table)。
