# 评测：渲染和深度指标、对齐接口、运行检查

训练好的 WP1 模型怎样变成数字，以及每个 run 的数字要算数之前必须通过哪些检查。数据、划分和点云见 [data.md](data.md)。除了以 `/` 开头的路径，路径都相对于 `/home/ryan/ws/vamr/wp1`。评测代码在 M0（2026-11-28）定型，WP2–WP4 原样复用。

## 1. 两套渲染指标，从不混用

| | **统一评测（主表）** | nerfstudio `ns-eval`（只放附录） |
|---|---|---|
| 渲染图 | 我们导出的无损 8-bit PNG | 在内存里渲染，浮点 |
| GT 像素 | TUM 源 RGB PNG 的逐字节副本 | nerfstudio 缓存的 uint8 图像（= 同一 PNG 的 PIL 解码，有断言） |
| PSNR / SSIM | 官方 3DGS `metrics.py`（`utils/image_utils.psnr`、`utils/loss_utils.ssim`） | torchmetrics PSNR、`pytorch_msssim` SSIM |
| LPIPS | `lpipsPyTorch` **VGG** | torchmetrics LPIPS **AlexNet** |
| 代码 | 官方 `metrics.py`，版本 `54c035f`（`/home/ryan/ws/vamr/3dgs/gaussian-splatting`），未修改，env `gaussian_splatting` | nerfstudio 1.1.5，未修改 |
| 输出 | `outputs/<run>/unified/{results,per_view}.json` | `logs/train/<run>/ns_eval.json` |

两者都用划分 A 的 32 个 test view，640×480。因为 TUM 的 RGB 图是 PNG，两边看到的 GT 像素相同；两套指标的 PSNR 差只来自渲染图的 8-bit 量化（运行检查 C13，门槛 0.05 dB；五个 run 实测 −0.0005 到 −0.0014 dB）。LPIPS-VGG 和 LPIPS-AlexNet 的尺度不同（B0：0.2415 对 0.1900），从不放进同一张表。

## 2. 统一评测

**第 1 步，导出：`scripts/30_render_test.py`**（从 truck 复现的 `30_render_test_png.py` 改写而来；nerfstudio 没有修改）。

- `eval_setup(config, test_mode="test")` 加载最终 checkpoint，并像 `ns-eval` 一样构建 datamanager；view 来自 `datamanager.fixed_indices_eval_dataloader`，在 `torch.no_grad()` 下用 `get_outputs_for_camera` 渲染。测试相机始终用 **ground-truth 位姿**（可选地经过对齐接口变换，§4）。
- 评测状态（有断言）：不在训练模式，评测降采样因子为 1，checkpoint = 最后一步（30k run 是 `step-000029999`，smoke run 是 `step-000000999`），评测背景 = splatfacto 的常量 `(0.1490, 0.1647, 0.2157)`（`splatfacto.py:300-302`；训练时用随机背景）。splatfacto 加载 checkpoint 时会设 `model.step = 30000`，所以用的是 SH degree 3。
- 对每个 view *i*（按划分文件的测试顺序）写入 `outputs/<run>/unified/test/ours_<step>/`：
  - `renders/{i:05d}.png`：`outputs["rgb"]` 截断到 [0, 1]，用 `torchvision.utils.save_image` 保存；
  - `gt/{i:05d}.png`：源 PNG 的逐字节副本；它的 sha256 必须等于 `CONVERT_MANIFEST.json` 里的值；
  - `depth_m/{i:05d}.npy`：渲染深度，单位**米**（场景值 / dataparser scale），float32；
  - `alpha/{i:05d}.npy`：累积不透明度，float32；
  - 以及 `outputs/<run>/unified/names.txt`（第 *i* 行 = view *i* 在划分文件里的路径）。
- 必须通过的断言（exit 1 → 包装脚本跳过 `metrics.py`）：test 和 train 名单 = 划分文件，顺序一致；val = test；train ∪ test = 全部帧；每个相机都是 640×480，内参恰好是冻结值（按 float32），无畸变；dataparser scale = `dataparser_transforms.json`；32 张 640×480 的渲染图和 GT；GT 字节 = 源文件；nerfstudio 缓存的测试图 = 源 PNG 的 PIL 解码；深度和 alpha 已保存；RGB（在截断之前计数）、深度和 alpha 里**没有非有限值**。

**第 2 步，官方指标（未修改）。** 在 3DGS 仓库里运行 `python -B metrics.py -m <dir>`，它读取每个 `<dir>/test/<method>/{renders,gt}`（多出来的 `depth_m/` 和 `alpha/` 文件夹会被忽略），逐 view 计算 PSNR、SSIM 和 LPIPS-VGG，写出均值和逐 view 的值。`metrics.py` 用裸 `except:` 吞掉所有异常，仍然以 exit 0 退出，所以由 collector 验证这些文件（只有一个 method，每个指标有 32 个有限的逐 view 值，均值 = 汇总值，日志里没有 "Unable to compute metrics"；C12）。

## 3. 深度指标：`scripts/40_depth_metrics.py`

- **只在测试帧上**，按划分文件的顺序。GT 用 `cv2.IMREAD_ANYDEPTH` 从关联到的源深度 PNG 读出，再除以 5000（米）；它**不**经过 nerfstudio 的 `DepthDataset`，所以评测路径独立于训练路径。深度 PNG 的 sha256 必须等于 manifest。
- 渲染深度是 splatfacto 的**期望 z 深度** Σwᵢzᵢ / Σwᵢ（gsplat `RGB+ED`；gsplat 1.4 的 3DGS 没有中值深度）。alpha = 0 的地方，splatfacto 用该图的最大深度填充（`splatfacto.py:636-637`），所以有下面的 alpha 屏蔽。
- 像素类别（占全部像素的比例，互斥，加起来等于 1）：GT 无效（0 或非有限值）| 量程外（GT 不在 0.1–5.0 m 内）| alpha 屏蔽（在量程内，alpha < 0.5）| 预测值非有限 | **有效**。0.1–5.0 m 这个量程与 B1 损失和点云用的是同一个。
- 每帧在有效像素上计算（p = 渲染值，g = GT，单位米）：
  L1 = mean |p − g|；AbsRel = mean |p − g| / g；RMSE = √mean (p − g)²；δ<1.25 = 满足 max(p/g, g/p) < 1.25 的像素比例，其中 p ≤ 0 算作不满足。
- **帧均值**（主值）和像素池化值都报告。没有任何有效像素的帧得到 NaN，被标记并排除，从不算作 0（实际没有出现）。每个深度数字旁边都给出有效像素的 GT 深度中位数和渲染深度中位数。
- **单位检测器（C16）**：全部测试帧全部有效像素上的 median(渲染) / median(GT) 必须落在 [0.5, 2.0] 内。它检测 5 倍这类单位错误，不衡量质量（五个 run 实测 0.984–1.014）。
- 输出：`logs/train/<run>/depth_metrics.json`（逐帧 + 汇总）。
- 含义：这些数字衡量的是**与 Xtion 传感器深度的一致性**，不是几何误差（没有网格真值）。B1 是用训练帧的传感器深度训练的，所以 B1 的深度数字是与它所受监督的同一类信号的一致性。

已知答案测试（离线）：p = 1.1 g → AbsRel 0.1、δ 1；p = g + 0.5 → L1 = RMSE = 0.5；p = 2g → AbsRel 1、δ 0；GT 为 0 / 0.05 / 5.01 m 以及 alpha 0.49 的像素被屏蔽，比例精确，alpha 0.5 保留；全部无效的帧 → NaN；在手算的帧上比较帧均值和池化值；负的预测值使 δ 判为不满足。

## 4. 给 WP2 的对齐接口：`--pose-transform`

`30_render_test.py --pose-transform none | identity | <file.json>` 对每个测试相机左乘一个矩阵：`c2w' = T @ c2w`，其中 `c2w` 在 **nerfstudio 场景坐标系**里（平移用场景单位，`scene = scale · (T_dp · world)`，具体数值见 [data.md §5](data.md#5-poses-and-the-nerfstudio-dataset)）。`file.json` 存的是 `{"matrix": 4×4}`。Sim(3)/SE(3) 对齐怎样估计、怎样换算由 WP2 决定；WP1 只固定接口。WP1 用 `none`（主导出），另做两项检查（C17），每个训练 run 都做：

- `identity`：全部 32 张渲染 PNG、深度 `.npy` 和 alpha `.npy` 都与 `none` 导出逐字节相同，`results.json` 给出完全相同的三个数字（实测：每个 run 都相同）；
- `scripts/pose_small_transform.json`（绕场景上轴旋转 2°，沿 x 平移 0.02 个场景单位）：渲染图必须改变，相对 `none` 渲染的平均 PSNR < 40 dB（五个 run 实测 14.7–15.5 dB）。

## 5. 代价指标

由 `scripts/collect_run.py` 对每个 run 记录（`summary.json`）：训练 wall 时间；TB 的 `Train Total (time)`；从 TB 的滑动平均还原出的逐步时间合计；`nvidia-smi` 每 0.5 s 采样一次得到的设备峰值显存（按阶段），以及训练进程和 `ns-eval` 进程里 PyTorch 的 `max_memory_allocated/reserved`（0.5 s 采样可能漏掉短暂峰值，所以两者都报告）；最终 Gaussian 数（checkpoint = TB 最后一个值）；`ns-eval` 的 fps；gsplat JIT 缓存是否命中（C14；每个 run 都命中了）。

## 6. 训练前的检查（M0a）

`scripts/12_check_ns_dataparser.py`（通过 `scripts/14_recheck.sh m0a` 运行；`logs/train/M0a_dataparser/`，2026-11-28 18/18 PASS）用与训练完全相同的参数运行 nerfstudio 的 dataparser，stdin 为 `/dev/null`，检查：没有交互提问（stdout 和 stderr 都捕获）；train/test 名单 = 划分文件，顺序一致；val = test；相机和内参；`depth_unit_scale_factor` = 2e-4；深度文件 = 关联到的那些；加载出的 PLY = 文件；全部 249 个图像张量 = 源 PNG 的 PIL 解码；没有写任何文件。**深度单位检查**：在 3 个测试帧上，B1 数据集类给出的深度 / scale 在量程内像素上等于 PNG / 5000，相对误差在 1e-5 以内（实测 ≤ 7.6e-8），量程外像素置 0。**负对照**：同一检查改用 nerfstudio 默认的 1e-3 时必须失败，三个帧上都失败了（其中两帧的 5 倍深度处处超过 5 m，被量程屏蔽清零；第三帧剩下的像素直接显出因子 5，相对误差 4.000）。

## 7. 运行检查 C01–C20

`scripts/20_run_ns.sh RUN METHOD [--max-num-iterations N]` 在 tmux 里配合 `tee` 依次运行：preflight →
`ns-train` → `ns-eval` → 导出（none）→ 官方指标 → 深度指标 → 导出（identity）→ 官方指标 → 导出（小变换）→ `collect_run.py post`。只接受计划内的 run（`M0_smoke`、`B0_A`、`B0b_A`、`B1_smoke`、`B1_A`）；唯一允许的额外参数是 smoke run 的 `--max-num-iterations`。整个 run 期间持有三把 GPU 锁（本工作区的、nerfstudio-reproduce 的和 3dgs 的）。只有全部检查通过，run 的数字才算数。

| ID | 检查 |
|---|---|
| C01 | 所有日志里都没有 `Generating pseudodepth`、`No depth data found`、`ZoeDepth`、`torch.hub`、`Would you like` |
| C02 | 所有相机都是 640×480，内参 = 冻结值，无畸变 |
| C03 | 实际 train/test 名单 = 划分文件，逐个且按顺序；val = test |
| C04 | 原始数据树 digest、派生文件（sha256）和符号链接目标：前 = 后 = manifest |
| C05 | nerfstudio 在 `6b60855`，前后 porcelain 都是 0 行；3dgs 仓库干净（忽略其 submodule 里未跟踪的编译产物）；gsplat 1.4.0、nerfstudio 1.1.5 |
| C06 | `config.yml` 和 `dataparser_transforms.json` 已复制；`depth_unit_scale_factor` = 0.0002；用到的 PLY = manifest |
| C07 | 最终 checkpoint 存在；它的 Gaussian 数 = TB `gaussian_count` 最后一个值 |
| C08 | `vram.csv` 有采样，时间戳单调，每个阶段前后都有采样且间隔 ≤ 2 s |
| C09 | TB 里有 loss、`main_loss`、`gaussian_count`、逐步时间和 `Train Total`，全部有限，并在预期的步数上 |
| C10 | `ns_eval.json` 对通过验证的 checkpoint 给出 PSNR/SSIM/LPIPS/fps |
| C11 | 导出：32 张 640×480 的渲染图 + GT，GT sha256 = manifest，缓存 = 源 PNG，`names.txt` = 划分顺序 |
| C12 | 官方 `results.json` / `per_view.json` 有效（§2） |
| C13 | 统一评测 PSNR − `ns-eval` PSNR 在 0.05 dB 以内 |
| C14 | gsplat JIT 缓存命中（没有编译信息，`.so` 未变） |
| C15 | `depth_metrics.json` 有效，帧 = 测试名单，与训练名单不相交，平均有效比例 ≥ 0.5 |
| C16 | median(渲染) / median(GT) 在 [0.5, 2.0] 内 |
| C17 | 恒等变换逐字节相同、数字相同；小变换改变渲染图（§4） |
| C18 | PLY 源帧 = 训练帧，与测试帧不相交 |
| C19 | 只针对 B1：`depth_loss` 每 10 步记录一次，有限且 > 0；smoke：第 [900, 1000) 步的均值 < 第 [0, 100) 步的均值（**计划修订 R2**，在任何 B1 run 之前决定；替换了原来的"第 1000 步附近的值 < 第 0 步的值"，后者比较的是两张随机帧）；`config.yml` 与参照 run（M0_smoke / B0_A）只在插件的五个键上不同；G1：第 0 步的 `main_loss` 与参照 run 相差在 1e-6 以内 |
| C20 | 没有 OOM（日志行和 torch 分配器的 `num_ooms`），损失、checkpoint、导出数组和深度指标里没有 NaN/Inf，每个阶段的 exit code 都是 0 |

preflight 另外检查：cwd 和 stdin、run 配置、env（`CONDA_DEFAULT_ENV=nerfstudio_wp1`、`TORCH_EXTENSIONS_DIR`、`pip freeze` 和 `conda list` 与锁文件比对）、GPU（一张 RTX 4060 Ti，空闲）以及插件状态：插件已安装时 B0 类 run 拒绝启动；B1 run 要求插件恰好是记录的那个（version 0.1.0，可编辑源码，一个 entry point），并且 `pip freeze` = 锁文件 + 它的两行。

## 8. 运行间噪声（一次同 seed 重跑）

B0b 用相同的 seed（`machine.seed=42`）重复 B0 的命令；gsplat 的反向传播用了 atomic 加法，所以两次 run 不是逐位相同的。一次重跑给出噪声的一个样本，**不是**方差或置信区间：统一评测 PSNR −0.041 dB，SSIM +0.0004，LPIPS-VGG −0.0004；深度 L1 −0.003 m，AbsRel −0.001，RMSE −0.016 m，δ<1.25 −0.001；Gaussian 数 +537；训练时间 +1.5 s。逐 view 看，PSNR 差在 −0.64 到 +0.30 dB 之间（标准差 0.18 dB），远大于均值之差。WP3 只能带着这个限定来用这些数字（"大于 / 小于一次重跑的差"）。

## 9. 重新评测已有的 checkpoint

```
conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1
CFG=outputs/<run>/<method>/run/config.yml
python scripts/30_render_test.py --config $CFG --out outputs/<run>/<new_dir> --report <report.json> \
       [--pose-transform identity|<T.json>] </dev/null
(conda activate gaussian_splatting && cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/wp1/outputs/<run>/<new_dir>)
python scripts/40_depth_metrics.py --export outputs/<run>/<new_dir> --render-report <report.json> --out <depth.json> </dev/null
```

导出目录从不覆盖（脚本拒绝已存在的文件夹）。

## 10. 局限

- 深度指标是与传感器深度的一致性，只覆盖 79.7 % 的测试像素（GT 缺失 16.5 %，量程外 3.8 %），用的是期望（不是中值）渲染深度。
- 一个 seed，一次重跑（§8）；32 个 test view 来自一条序列、一种划分。
- 训练期间 test view 被监控过：`val_filenames` 等于 `test_filenames`，每 1000 步对全部 32 个 view 评测一次（每 100 步评测一个 view）。这些数字没有被用来挑选 checkpoint、模型或超参数，但 test 划分是被监控过的，并非从未碰过。
- 对齐接口只证明了是逐位中性的（identity）和有效的（小变换）；用于对齐后评测的效果要到 WP2 才验证。
- C16 是粗略的单位检测器：单位正确但模型很差时可能不通过，相互抵消的错误也可能通过；决定性的单位检查是 M0a 的负对照（§6）。
