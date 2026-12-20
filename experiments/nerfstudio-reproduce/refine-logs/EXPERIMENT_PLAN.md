# Experiment Plan — Nerfstudio splatfacto 与官方 3DGS E0 的实现间对照

**Problem**：在 RTX 4060 Ti 16GB 上，用 Nerfstudio v1.1.5 的 `splatfacto`（后端 gsplat 1.4.0）全部默认参数训练 Tanks&Temples *truck*，与官方 3DGS 的 E0 在**相同数据、相同 32 张测试视角、相同指标代码**下比较质量、时间、显存和 Gaussian 数。
**性质**：复现 + 实现间对照，不是新方法。没有方法 claim、没有 ablation 矩阵、没有 frontier 组件；不调参追分；单 seed（nerfstudio 默认 `machine.seed=42`），不默认 3 个 seed。
**Date**：2026-11-18
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)、[../CLAUDE.md](../CLAUDE.md)；环境 `nerfstudio@37fe5e5f`（M-env 已完成，本计划不安排环境步骤）；对照对象 [../../3dgs-reproduce/refine-logs/EXPERIMENT_RESULTS.md](../../3dgs-reproduce/refine-logs/EXPERIMENT_RESULTS.md) 的 E0。
**依据**：下文所有关于 nerfstudio 行为的描述，都来自 2026-11-18 在远程只读查看的 v1.1.5 源码（`/home/ryan/ws/vamr/nerfstudio/nerfstudio` @ `6b60855`，`git status` 0 行），文件和行号写在对应位置。凡是"要在 M0 确认"的，都还没有被真实运行证实。

---

## 1. 要核实的事实（代替 Claim Map）

| ID | 要核实的事实 | 最低证据 | Block |
|----|-------------|---------|-------|
| F1 | 按 D2 方案 A，splatfacto 在 truck 上能端到端跑通（训练 → ns-eval → PNG 渲染 → 官方指标），而且：没有交互式提问；相机尺寸 = 图片尺寸 979×546；nerfstudio 实际测试名单 = `SPLIT_truck_llffhold8.txt`（32 张，逐个相同） | M0a 的 dataparser 检查日志 + M0b 的全部检查项通过 | B0 |
| F2 | 统一评测与 E0 的协议一致：GT 与 E0 的 GT PNG **逐像素相同**、文件编号顺序相同、分辨率相同、指标代码是同一份官方 `metrics.py` | M0b 的 GT 比对结果 + 目录结构 | B0 |
| F3 | splatfacto 默认配置（N0）与官方 E0 的对照：PSNR / SSIM / LPIPS-VGG（统一评测）、训练时间、峰值显存、最终 Gaussian 数 | N0 全部字段 + 与 E0 的同表对照 | B1 |
| F4（可选） | N0b：同 seed 重跑与 N0 的差（一次重跑，不是方差估计）；N1：splatfacto-big 预设；N2：打开 `camera_optimizer` SO3xR3 后测试指标是否变差 | 各自全部字段 | B2 |

**明确不做的推断**：
- N0 与 E0 之间同时存在多项差异（§6 的默认值表 + D2 的内参差异 + 框架本身），本计划不跑隔离实验，所以**不把 N0−E0 的差归因到任何单一原因**。结果文档里只能写"差异可能来自以下几项（未隔离）"。
- 没有 24GB 对照，不做显存容量归因。
- N0b 只有一次重跑，不叫"方差"或"置信区间"。

## 2. 故事线

- **主结果**：N0（splatfacto 全默认，30k）与 E0 同表，主表数字用统一评测（无损 PNG + 官方 3DGS 指标代码，LPIPS-VGG）；ns-eval 自带数字放在另一张表，不和主表混用。
- **附录**：M0 记录；N0 的曲线（loss、Gaussian 数、每 1000 步的全测试集 ns 指标，都来自 TensorBoard，不需要额外运行）；可选 N0b / N1 / N2。
- **刻意不做**：多 seed；truck 以外的场景；任何为追分而改的参数（包括 `background_color`、`num_downscales`、`auto_scale_poses`、增密阈值、`steps_per_eval_all_images`）；为了让内参与官方完全一致而改 `cameras.bin` 或改代码；DN-Splatter；隔离 N0−E0 差异来源的 ablation。

## 3. D2 决定：采用方案 A

**问题**（REQUIREMENTS §4）：`sparse/0/cameras.bin` 是 PINHOLE 1957×1091（fx 1163.2547, fy 1156.2804, cx 978.5, cy 545.5，2026-11-18 只读解析），`images/` 是 979×546。nerfstudio 按 COLMAP 宽高建相机，自动降采样因子为 1，`full_images_datamanager.py:207` 的尺寸断言会失败。

**方案 A**：建派生目录 `/home/ryan/ws/vamr/nerfstudio/data/truck_ns/`，只放软链接，不复制、不改原始数据：

```
data/truck_ns/images   -> /home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images
data/truck_ns/images_2 -> /home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images
data/truck_ns/sparse   -> /home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/sparse
```

dataparser 参数：`colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil`。

按源码推出的效果（M0a 要用真实输出确认）：
- `colmap_dataparser.py:535` 用给定的因子 2；`:536-537` 只检查 `images_2/` 目录是否存在 → 存在 → 不进入 `:544` 的 `Confirm.ask` 交互提问，也不调用 `_downscale_images`（**不会写任何文件**）。
- `:367-368` `rescale_output_resolution(1/2, ceil)`：宽 ceil(1957/2)=979，高 ceil(1091/2)=546，与图片一致；fx, fy, cx, cy 都除以 2。
- `:580` 图片路径换成 `images_2/<name>`，经软链接读到原图。划分在 `:234` 按原 `images/<name>` 列表计算，`get_train_eval_split_interval`（`dataparsers_utils.py:71-85`）取 `idx % 8 == 0`，与 Phase 0 的 `00_check_split_order.py` 结论一致。
- `_load_3D_points`：points3D 的 xyz/rgb 不受降采样影响（只有 2D 观测坐标除以因子，splatfacto 不用）。

**方案 A 带来的、只记录不修正的内参差异**（数值是按源码公式算的，M0a 用 dataparser 实际输出替换）：

| | nerfstudio（方案 A） | 官方 3DGS 渲染时等效 | 差 |
|---|---|---|---|
| fx | 1163.2547 / 2 = 581.627 | fx·979/1957 = 581.925 | −0.051% |
| fy | 1156.2804 / 2 = 578.140 | fy·546/1091 = 578.670 | −0.092% |
| cx | 978.5 / 2 = 489.25 | 979/2 = 489.5（投影矩阵假设主点在中心） | −0.25 px |
| cy | 545.5 / 2 = 272.75 | 546/2 = 273.0 | −0.25 px |

两边用的是同一份 COLMAP 位姿，差异只在内参（量级在亚像素）。结果文档必须把这张表放在主表旁边。

**安全措施**：`images_2` 指向原 `images/`。如果交互提问被触发并回答"是"，`_downscale_images` 会把降采样图写进原图目录。所以：(1) 所有 nerfstudio 命令 `</dev/null` 运行，`Confirm.ask` 读到 EOF 会直接报错，不会写文件；(2) 日志里 grep `Would you like to downscale` 和 `Downscaled images do not exist`，出现即判失败；(3) 每次运行前后核对 truck digest。

## 4. 统一协议（所有 run 共用）

| 项 | 设置 |
|---|---|
| 代码 | `/home/ryan/ws/vamr/nerfstudio/nerfstudio` @ v1.1.5 = `6b60855`，**不改动**；每次运行前后记录 `git rev-parse HEAD` 和 `git status --porcelain`（应为 0 行），前后不一致判失败 |
| 环境 | `conda activate nerfstudio`，run_meta 记录 spec hash `37fe5e5f`；统一评测第二步在 `gaussian_splatting` 环境（只调用，不改） |
| 数据 | `data/truck_ns`（§3 的软链接）；运行前后用与 `DATA_MANIFEST.json` 相同的算法算 truck digest（images/ + sparse/0 文件级，不含 points3D.ply），必须等于 `2a4b6940…` 且前后相同；同时记录三个软链接的目标 |
| 划分 | colmap 默认 `eval_mode=interval`、`eval_interval=8` → 219 train / 32 test。每个 run 导出 nerfstudio 实际的 train / test 名单（basename），test 名单与 `/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt` 逐行比对，**不一致判失败** |
| Seed | nerfstudio 默认 `machine.seed=42`（`base_config.py:61`），不改。gsplat 反向传播有 atomic 加法，不声称 bit-exact |
| 训练命令（N0 模板） | `ns-train splatfacto --vis tensorboard --output-dir outputs --experiment-name <RUN> --timestamp run colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil </dev/null`。`--vis tensorboard`、`--output-dir`、`--experiment-name`、`--timestamp` 只决定日志方式和输出路径，不改训练参数。其余全部默认：30k 迭代（最后一步 29999）、`mixed_precision=False`、`cache_images=gpu`、`cache_images_type=uint8`、`save_only_latest_checkpoint=True` |
| 运行方式 | tmux，一次一个 GPU 任务；stdout/stderr 经 `tee` 写到 `logs/train/<RUN>/`；开跑前确认 GPU 空闲并记录空载显存 |

### 4.1 每个 run 必须记录的字段（包装脚本采集，不改 nerfstudio 代码）

| 字段 | 来源 / 方法 |
|---|---|
| 命令、参数 | `run_meta.json`：完整命令行、git HEAD + porcelain 行数（前/后）、env hash、truck digest（前/后）、软链接目标、开始/结束时间、各阶段退出码 |
| `config.yml`、`dataparser_transforms.json` | 从 `outputs/<RUN>/splatfacto/run/` 复制到 `logs/train/<RUN>/`（小文件，会同步回本地） |
| 相机 | dataparser 实际输出的 W、H、fx、fy、cx、cy（train 和 test 各取全部相机，确认全部为 979×546、内参一致） |
| 训练时间 | (a) `ns-train` 的 wall-clock；(b) TensorBoard 中 `ITER_TRAIN_TIME` 的合计（纯训练步时间，`trainer.py:256`）。(b) 在 M0 确认能从事件文件读出；读不出就只报 (a) 并注明 |
| 峰值显存 | 后台 `nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader -lms 500` → `vram.csv`，取最大值；口径与 E0 相同（整卡已用显存，含 CUDA context 和缓存）。另外参照 3dgs 的 `gs_runpy.py`，用 runpy 运行 `nerfstudio.scripts.train` 的入口，退出时记录 `torch.cuda.max_memory_allocated/reserved`（不改代码）；如果 M0 中这种方式影响了 ns-train 的行为，就去掉，只报 nvidia-smi |
| 最终 Gaussian 数 | 读最终 checkpoint（`nerfstudio_models/step-000029999.ckpt`）中 `means` 的行数；同时从 TensorBoard 读 `gaussian_count`（`splatfacto.py:691`，每 10 步记录）得到曲线，两者在最后一步应一致 |
| loss / 曲线 | TensorBoard 事件 → `loss.csv`（train loss）、`gaussians.csv`（gaussian_count）、`eval_all.csv`（每 1000 步全测试集 ns 指标，见 §6.3） |
| ns-eval 指标 | §5.1 |
| 统一评测指标 | §5.2 |
| gsplat JIT | 记录训练开始时是否重新编译（缓存应命中，0.3–0.4 s）；如果重新编译，把编译时间从训练时间中单独列出 |

## 5. 评测：两套数字分开报告

### 5.1 nerfstudio 自带（附表）

`ns-eval --load-config outputs/<RUN>/splatfacto/run/config.yml --output-path logs/train/<RUN>/ns_eval.json`。

- PSNR（torchmetrics，浮点图）、SSIM（pytorch_msssim）、LPIPS（torchmetrics，**AlexNet**，`normalize=True`）、fps；GT 先与评测背景合成（truck 是无 alpha 的 JPG，合成不改变 GT）。
- 这套数字**不和 E0 比**：SSIM 实现不同、LPIPS 是 Alex 不是 VGG、是浮点图不是 8 位 PNG。
- 不用 `--render-output-path`：v1.1.5 会把 GT 和渲染图左右拼成一张 `eval_img_{idx}.png`（`base_pipeline.py:389-392`），文件名是序号而不是图名，不适合统一评测。

### 5.2 统一评测（主表）

两步，都由我们的脚本完成，不改 nerfstudio，也不改官方 3DGS 代码：

1. **渲染导出**（`nerfstudio` 环境，新脚本，暂名 `scripts/30_render_test_png.py <config.yml> <out_dir>`）：
   - `eval_setup(config, test_mode="test")` 载入最终 checkpoint；遍历 `pipeline.datamanager.fixed_indices_eval_dataloader`（与 ns-eval 用的是同一个列表和同一组相机）；`model.eval()` + `torch.no_grad()` 调 `get_outputs_for_camera`。
   - 渲染图 clamp 到 [0,1]，用 `torchvision.utils.save_image` 存成 `<out_dir>/test/ours_<step>/renders/{i:05d}.png`（与官方 `render.py` 相同的量化方式和编号规则）。
   - ~~GT 存成 `gt/{i:05d}.png`：取原始 JPG 用 PIL 解码后无损保存，并断言与 nerfstudio 缓存的 `data["image"]` 逐像素相同。~~ **（R1 修订，见文末）** 主表 GT = 逐字节复制 E0 的 GT PNG；另导出 `unified_gt_turbo/`：同一批渲染图 + 本环境（libjpeg-turbo）解码的 GT，断言它与 nerfstudio 缓存逐像素相同，用于敏感性表。
   - 写 `names.txt`（第 i 行 = 第 i 张的原图名），并断言：名单 = SPLIT 文件；每张尺寸 979×546；**GT 与 E0 的 `/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/{i:05d}.png` 逐像素相同**。任一断言失败就停下来排查，不继续算指标。
2. **官方指标**（`gaussian_splatting` 环境；R1 起对 `unified/` 和 `unified_gt_turbo/` 各跑一次）：`cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python metrics.py -m <out_dir>`。官方 `evaluate()` 读 `<out_dir>/test/<method>/{renders,gt}`，在 `<out_dir>` 下写 `results.json` 和 `per_view.json`。
   - `metrics.py` 用裸 `except:`，失败也返回 0（见 3dgs 计划 §3）→ 包装脚本检查 `results.json` 存在且含 PSNR/SSIM/LPIPS。
   - 运行前后检查 3dgs 仓库 `git status --porcelain --untracked-files=no` 为空。

因为编号顺序与 E0 相同，N0 的 `per_view.json` 可以和 E0 的 `per_view.json` 逐视角比较（附录用）。

### 5.3 M0 的一致性检查

同一个 checkpoint 上，统一评测的 PSNR（8 位 PNG）与 ns-eval 的 PSNR（浮点）应只差量化误差（E0 上同样的差是 0.01 dB）。差异超过 0.05 dB 就当作配对或背景出错，停下来查。SSIM、LPIPS 实现不同，不做这个检查。

## 6. 只记录、不修改的差异

### 6.1 REQUIREMENTS §6 表中的默认值差异（不改）

| 项目 | splatfacto 默认（v1.1.5 源码） | 官方 3DGS |
|---|---|---|
| 训练初期分辨率 | `num_downscales=2`、`resolution_schedule=3000`：0–3k 步 1/4，3k–6k 步 1/2，之后全分辨率 | 全分辨率 |
| 背景 | 训练时每步随机色；评测/渲染时固定为 `(0.1490, 0.1647, 0.2157)`（`splatfacto.py:300-302`，Viser 默认色，偏蓝的深灰；REQUIREMENTS §6 写的"灰色"不精确） | 黑色 |
| 坐标系 | 重定向、居中、缩放（`auto_scale_poses=True`） | COLMAP 原坐标 |
| 增密/剔除 | `densify_grad_thresh=0.0008`、`cull_alpha_thresh=0.1`、`stop_split_at=15000` | 官方默认 |
| 评测 SSIM / LPIPS | pytorch_msssim / torchmetrics（Alex） | 自带 SSIM / lpipsPyTorch VGG |
| 训练输入的 JPG 解码（R1 新增） | Pillow 10.4.0 / libjpeg-turbo（nerfstudio 1.1.5 要求 Pillow>=10.3） | Pillow 9.2.0 / IJG libjpeg 9 |

### 6.2 D2 带来的内参差异

见 §3 的表（不改）。

### 6.3 源码中新确认、影响"时间和显存能否直接比"的默认值（不改，只记录）

| 项目 | splatfacto 默认 | E0 | 影响 |
|---|---|---|---|
| 训练中全测试集评测 | `steps_per_eval_all_images=1000`（`method_configs.py:597`），30k 步内约 29–30 次，每次渲染全部 32 张 | 只在 7k、30k 两次 | 训练 wall 时间和峰值显存都包含这些评测，与 E0 不能直接比；`ITER_TRAIN_TIME` 合计更接近可比 |
| 训练中单张评测 | `steps_per_eval_image=100` | 无 | 同上 |
| 保存 | `steps_per_save=2000`，只保留最新 | 7k、30k 各一份 | 同上 |
| 最后一步 | step 29999（checkpoint 名 `step-000029999.ckpt`） | iteration 30000 | 都是 30k 次更新，记录即可 |

这些评测在 `torch.no_grad()` 下运行、不改参数；但 `next_eval_image` 会消耗 Python 的 `random`。这是默认行为的一部分，不改。

## 7. 实验块

### B0：Smoke（M0）— MUST-RUN

**M0a：dataparser 检查（CPU，不训练，约 1 分钟）**
- 新脚本 `scripts/05_make_truck_ns.sh` 建 §3 的三个软链接（已存在则只校验目标）。
- 新脚本 `scripts/10_check_ns_dataparser.py`：用与训练完全相同的 dataparser 参数实例化 `ColmapDataParserConfig` 并调用 `get_dataparser_outputs("train")` 和 `("test")`，`</dev/null` 运行。输出：train/test 数量、test 名单（与 SPLIT 文件比对）、全部相机的 W/H/fx/fy/cx/cy、§3 内参差异表的实测版。
- 通过标准：没有交互提问、没有写文件（digest 前后相同、`images/` 文件数和 mtime 不变）；train 219 / test 32；test 名单逐行相同；所有相机 979×546。

**M0b：1000 次迭代 smoke（GPU，预计 5–10 分钟，未实测）**
- 命令：N0 模板只加 `--max-num-iterations 1000`，`--experiment-name M0_smoke`。然后 ns-eval → 渲染导出 → 官方指标，全部走包装脚本。
- 1000 步的覆盖范围：都在 1/4 分辨率阶段（<3000 步）；增密从约第 500 步开始；不会触发每 1000 步的全测试集评测（只到 step 999）。渲染导出和评测都在全分辨率。
- 检查项（全部通过才进 N0）：
  1. 日志里没有 `Would you like to downscale` / `Downscaled images do not exist`；
  2. 训练和测试相机都是 979×546；
  3. 实际 test 名单 = SPLIT 文件（32 张，逐行）；
  4. truck digest 前后相同，等于 `2a4b6940…`；
  5. nerfstudio `git status --porcelain` 前后都是 0 行；3dgs 仓库前后干净；
  6. `config.yml`、`dataparser_transforms.json` 已复制；
  7. checkpoint 存在，Gaussian 数从 checkpoint 读出，并与 TB 的 `gaussian_count` 最后一个值一致；
  8. `vram.csv` 有数据、时间戳正常（E0 曾出现缓冲导致时间戳错误）；
  9. TB 事件中能读出 loss、`gaussian_count`、`ITER_TRAIN_TIME`；
  10. `ns_eval.json` 有 PSNR/SSIM/LPIPS；
  11. 渲染导出 32 张 renders + 32 张 gt，979×546；**（R1）主表 GT 与 E0 的 GT 字节相同；turbo GT 与 nerfstudio 缓存逐像素相同；两个目录的渲染图字节相同**；turbo GT 与 E0 GT 的差只记录；
  12. 官方 `results.json` 存在且有三个指标；
  13. §5.3 的 PSNR 一致性检查通过（R1：用 turbo GT 的统一评测 PSNR 与 ns-eval 比，两者 GT 像素相同，只差 8 位量化）；
  14. gsplat JIT 缓存命中（或已单独记录编译时间）。
- **M0 的指标只证明流程能跑通，不进结果表。**
- 失败解读：修复只能在包装脚本或派生数据目录层面；如果需要改 nerfstudio 代码、改环境或改原始数据，停下来问用户。

### B1：N0 splatfacto 全默认（主结果）— MUST-RUN

- 命令：§4 的 N0 模板，`--experiment-name N0_truck_default`，tmux 会话 `n0`。
- 指标：统一评测 PSNR / SSIM / LPIPS-VGG（主表）；ns-eval 三项 + fps（附表）；训练 wall 时间与 `ITER_TRAIN_TIME` 合计；ns-eval、渲染导出、官方指标各自的耗时；nvidia-smi 峰值显存及其所在步数；torch 峰值（如果 M0 里可用）；最终 Gaussian 数；loss / Gaussian 数 / 每 1000 步 ns 指标的曲线。
- 成功标准：完成 30k 步、无 OOM、§7 B0 的 1–14 项检查（换成 N0 的产物）全部通过。
- 质量方面**没有通过门槛**：N0 比 E0 好或差都是结果，不因此改参数重跑。
- 主表格式（结果文档里）：

  | | E0（官方 3DGS） | N0（splatfacto） | 是否可直接比 |
  |---|---|---|---|
  | PSNR / SSIM / LPIPS-VGG（统一评测） | 25.439 / 0.8808 / 0.1433 | — | 协议相同（同 GT 像素、同 32 视角、同分辨率、同指标代码）；系统差异见 §6、§3 |
  | 训练 wall | 43.1 min（2583 s，含 7k/30k 两次评测和保存） | — | 不能直接比（§6.3） |
  | 纯训练步时间合计 | 1588 s（官方 TB `iter_time`） | — | 较接近可比，但框架不同 |
  | 峰值显存（nvidia-smi） | 8005 MiB | — | 口径相同；评测次数不同 |
  | 最终 Gaussian 数 | 2,050,685 | — | 数字可比；增密/剔除默认值不同 |

- 失败解读：OOM → 记录 OOM 的步数、阶段、报错原文、当时显存，停下来；按根目录规则一次只改一项，改哪一项先问用户（例如 `--pipeline.datamanager.cache-images cpu`；按图片大小估算 GPU 缓存只有约 0.4 GB，所以预计不会因它 OOM）。非 OOM 崩溃 → 先排查，不改参数。
- 表格目标：远程 `docs/results.md` 主表。

### B2：可选运行（N0 完成后由用户决定是否运行、运行哪些）— NICE-TO-HAVE

建议顺序 N0b → N2 → N1：先有一次重跑的差，才能判断 N1/N2 与 N0 的差是否超出重跑的波动。

**N0b：同 seed 重跑**
- 与 N0 完全相同的命令，`--experiment-name N0b_truck_rerun`。
- 报告：与 N0 的最终统一评测指标差、ns-eval 差、Gaussian 数差。写成"一次重跑的差"，并与 E0/E0b 的重跑差（PSNR −0.053 dB，Gaussians +0.54%）并列。

**N2：N0 + camera_optimizer SO3xR3（为 WP4 做准备）**
- 只加 `--pipeline.model.camera-optimizer.mode SO3xR3`（splatfacto 默认 `off`，`splatfacto.py:213`）；`camera_opt` 优化器用方法配置里现成的默认值（Adam lr 1e-4，指数衰减到 5e-7，warmup 1000），不调。
- **协议上的已知事实（源码）**：位姿修正只作用于带 `cam_idx` 的训练相机（`camera_optimizers.py:157-162`；`full_images_datamanager.py:362` 只给训练相机加 `cam_idx`）。测试相机没有 `cam_idx`，**测试视角始终用原始 COLMAP 位姿渲染**，也没有测试时位姿对齐。所以 N2 的测试指标衡量的是"训练位姿被修正后，场景在原始测试位姿下的表现"；如果整体坐标发生漂移，测试指标会下降。这是 N2 要观察的现象，结果文档里必须写明这一点，不加测试时位姿优化。
- 额外记录：训练结束时每个训练相机的位姿修正量（平移、旋转角度）的统计——如果能从 checkpoint 里的 `camera_optimizer.pose_adjustment` 读出（M0 不验证，N2 运行后读；读不出就不报）。

**N1：splatfacto-big**
- `ns-train splatfacto-big ...`，其余同 N0，`--experiment-name N1_truck_big`。
- 与 splatfacto 的配置差异（`method_configs.py` 两段逐行 diff）：`cull_alpha_thresh=0.005`、`densify_grad_thresh=0.0005`，以及 `bilateral_grid` 的 lr 2e-3 → 5e-3。后者只在 `use_bilateral_grid=True` 时起作用，默认是 False，所以实际生效的只有前两项。
- 风险：nerfstudio 文档写 splatfacto-big 约 12GB 显存，加上训练中的评测，有可能接近 16GB。OOM → 记录后停下来问用户，不为可选实验改配置。

**各可选运行都做同样的检查和记录（§4.1、§5），统一评测进附录表，不进主表。**

## 8. 运行顺序与里程碑

| 里程碑 | 目标 | Runs | 决策门 | 预计成本 | 风险 |
|---|---|---|---|---|---|
| M-env | 环境 + kernel witness | — | 已完成（`nerfstudio@37fe5e5f`） | 0 | — |
| M0a | dataparser 检查（D2-A、划分、相机） | `M0a_dataparser` | §7 B0 M0a 的通过标准 → M0b；否则停下来 | CPU 约 1 min | 交互提问 / 名单不一致 / 相机尺寸不对 |
| M0b | 1000 步全流程 smoke | `M0_smoke` | 14 项检查全部通过 → N0 | GPU 约 5–10 min（未实测） | 包装脚本 bug；GT 与 E0 不逐像素相同（解码器差异）；TB 字段读不出 |
| N0 | splatfacto 全默认 30k（主结果） | `N0_truck_default` | 无 OOM、检查全部通过 → 写结果 / 询问是否跑可选；OOM → 停下来问用户 | 训练约 40–70 min（未实测；E0 43.1 min，加上约 30 次全测试集评测）+ 评测约 5 min | OOM（可能性低）；评测时间比预期长 |
| N0b（可选） | 同 seed 重跑 | `N0b_truck_rerun` | 用户决定 | 同 N0 | — |
| N2（可选） | 打开 SO3xR3 | `N2_truck_camopt` | 用户决定 | 同 N0 或略多 | 测试指标下降（这本身是要观察的结果） |
| N1（可选） | splatfacto-big | `N1_truck_big` | 用户决定 | 比 N0 多（Gaussian 更多，未实测） | 接近 16GB 显存 |

**must-run**：M0a、M0b、N0。**nice-to-have**：N0b、N2、N1（各自独立，一次一个）。

每个 run 结束：`nerfstudio-reproduce/scripts/sync_from_tool.sh`；在 `PROGRESS_LOG.md` 追加记录；更新 tracker。

## 9. 算力与数据预算

- GPU：must-run 约 1.0–1.5 GPU 小时；三个可选全跑再加约 2.5–4 GPU 小时（都是估计，M0b 和 N0 实测后更新）。
- 磁盘：每个 30k run 的 checkpoint 预计几百 MB（Gaussian 数 × 每个约 59 个 float），TB 事件文件可能较大（每 100 步写一张评测图）；超过 50 MB 的文件不同步到本地（`sync_from_tool.sh` 会打印 WARNING），需要的曲线先导出成 CSV。远程剩余约 205 GB，足够。
- 数据：不下载新数据；只新建 `data/truck_ns/` 的三个软链接。
- 不需要人工评估。
- 最大瓶颈：M0 的协议检查（名单、相机尺寸、GT 逐像素一致）。这些不通过，N0 的数字就不能和 E0 比。

## 10. 风险与对策

- **交互提问写坏原图**（`images_2` 指向原 `images/`）→ `</dev/null` + 日志 grep + digest 前后核对（§3）。
- **GT 不逐像素相同**（PIL 版本或解码路径不同）→ ~~M0b 第 11 项会发现；发现后停下来，不换 GT 来源，先找原因再问用户。~~ 已在 M0 之前由只读探针确认，用户决定见 R1。
- **ns-eval 与统一评测 PSNR 差得太多**（配对或背景错误）→ §5.3。
- **TB 字段名与预期不同** → M0b 第 9 项确认实际字段名，再写导出脚本。
- **cv2 是 opencv-python 5.1.0**（不是固定的 headless 4.10）：truck 是 PINHOLE、无畸变，colmap/full-image 路径不调用 `cv2.undistort`，风险低；M0 日志里留意 cv2 警告。
- **gsplat 冷编译混进训练时间** → 记录是否命中缓存（§4.1）。
- **非确定性** → 单 seed；N0b 只给出一次重跑的差。
- **长任务中断** → tmux + tee；一次一个 GPU 任务，开跑前确认 GPU 空闲（3dgs 子实验也用这块卡）。

## 11. 交给 `/experiment-bridge` 的实现清单（只列，不在本步写）

远程 `scripts/` 下，全部是我们自己的包装脚本，不改 nerfstudio：
1. `05_make_truck_ns.sh` — 建/校验软链接。
2. `10_check_ns_dataparser.py` — M0a。
3. `20_run_ns.sh RUN [白名单参数]` — 前后核对（digest、git、软链接）、nvidia-smi 采样、计时、`</dev/null`、tee、调用 ns-train（可选 runpy 包装 `ns_runpy.py` 记录 torch 峰值）→ ns-eval → 渲染导出 → 官方指标；写 `run_meta.json`。白名单参数：`--max-num-iterations`（只给 M0）、方法名 `splatfacto|splatfacto-big`、`--pipeline.model.camera-optimizer.mode`、`--experiment-name`。
4. `30_render_test_png.py` — §5.2 第 1 步。
5. `collect_run.py` — 从 TB 事件、checkpoint、vram.csv、各 json 汇总 `summary.json`，并逐项给出检查结果（仿照 3dgs 的 15 项检查）。

## 12. 检查清单

- [x] 主表覆盖：E0 vs N0，统一评测；ns-eval 另表
- [x] 没有发明 claim、没有 ablation 矩阵、没有调参追分；单 seed（默认 42）
- [x] 不涉及 frontier 组件（明确不声称）
- [x] D2 定为方案 A，M0 检查无交互提问、相机尺寸 = 图片尺寸、测试名单 = SPLIT 文件
- [x] 两套指标分开报告，主表用官方指标代码统一重算
- [x] 每个 run 前后核对 truck digest 和 nerfstudio git 干净；记录时间、峰值显存、Gaussian 数、config.yml、dataparser_transforms.json
- [x] §6 的默认值差异和 D2 的内参差异只记录、不修改
- [x] must-run（M0a、M0b、N0）与可选（N0b、N2、N1）分开
- [x] 单卡 16GB，一次一个 GPU 任务

## 勘误 / 对 REQUIREMENTS 的补充（2026-11-18 读源码时发现，没有改 REQUIREMENTS）

- REQUIREMENTS §6 写评测背景为"固定灰色"：实际是 `(0.1490, 0.1647, 0.2157)`（`splatfacto.py:300-302`）。
- REQUIREMENTS §6 的表没有列 `steps_per_eval_all_images=1000`、`steps_per_eval_image=100`；它们影响时间和显存的可比性，已加到 §6.3。
- REQUIREMENTS §7 写 N1 "只改 `cull_alpha_thresh`、`densify_grad_thresh`"：配置里还有 `bilateral_grid` lr 不同，但该模块默认关闭，实际不生效（§7 B2）。
- REQUIREMENTS §6 第 2 点提到 `ns-eval --render-output-path` 可作渲染导出：v1.1.5 保存的是 GT|渲染左右拼接图、按序号命名，所以统一评测改用自写的导出脚本（§5.2）。

## R1 修订（2026-11-18，用户决定）：JPEG 解码差异与 GT 选择

**事实**（只读探针 `scripts/06_gt_decode_probe.py`（用户写，4 张）、`scripts/07_decode_diff_all.py`（全部），日志 `logs/data/06_gt_decode_probe.txt`、`logs/data/07_decode_diff_all.jsonl`）：
- `gaussian_splatting` 环境（Pillow 9.2.0，IJG libjpeg 9）解码 = E0 的 GT PNG，32/32 张 0 像素不同。
- `nerfstudio` 环境（Pillow 10.4.0，libjpeg-turbo）：251/251 张图的解码结果与上面不同；32 张测试图与 E0 GT 相比平均约 62% 像素不同，平均 |差| 0.67 级，最大 42 级，通道平均 |差| R 0.72 / G 0.41 / B 0.86，没有系统偏移。
- 全部 JPG 是 4:2:0 色度子采样；R/B 差比 G 大，符合"两库色度上采样方式不同"的解释（未深入验证）。
- nerfstudio v1.1.5 要求 Pillow>=10.3.0，不能在它的环境里换回 9.2。

**决定**：
1. 主表：两边都用 **E0 的 GT PNG** 作为共同 GT。`30_render_test_png.py` 逐字节复制 E0 GT 到 `outputs/<RUN>/unified/`；检查 11 改为"复制的 GT 与 E0 GT 字节相同"。原"GT = nerfstudio 缓存"不再针对主表 GT。
2. 敏感性表 {E0, N0} × {E0 GT, turbo GT}：N0 行由 `20_run_ns.sh` 的第二次 metrics（`unified_gt_turbo/`，同一批渲染图字节）给出；E0 行由 `scripts/40_gt_sensitivity_e0.sh` 给出（E0 已有渲染图分别配两种 GT 重算指标；不训练、不渲染、只读 3dgs 工作区；并检查 E0-GT 重算结果与 E0 公布的 `results.json` 相差 ≤1e-5）。
3. 训练输入不同（JPEG 解码库）写入 §6.1 系统差异表，与 D2 的内参差异并列；不归因、不消除。
4. §5.3 一致性检查改用 turbo GT 的统一评测 PSNR（ns-eval 用的就是 turbo 解码的缓存）；主表 GT 与 ns-eval 的 PSNR 差只记录。
