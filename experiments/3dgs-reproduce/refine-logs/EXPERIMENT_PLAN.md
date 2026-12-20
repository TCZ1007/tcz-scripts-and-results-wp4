# Experiment Plan — 官方 3DGS 在 RTX 4060 Ti 16GB 上的复现

**Problem**：在单卡 16GB（官方建议 24GB）上，用官方 graphdeco-inria 实现（commit `54c035f`）和官方默认参数，完整跑通 train → render → metrics，得到可信、可复现的 baseline。
**性质**：复现任务，不是新方法。没有方法 claim、baseline 家族、ablation 矩阵，也没有 frontier 组件。
**Date**：2026-11-15
**输入**：[../REQUIREMENTS.md](../REQUIREMENTS.md)；环境 `gaussian_splatting@ee8fb151`（已就绪，见 `../../.aris/compute/tool.md`，本计划不安排环境步骤）。

---

## 1. 复现目标（代替 Claim Map）

这里只有“要核实的事实”，不提出研究 claim。

| ID | 要核实的事实 | 最低证据 | 对应 Block |
|----|-------------|---------|-----------|
| F1 | 官方 pipeline（train → render → metrics）在本机环境上能端到端运行 | M0 产出 `results.json`，三个指标都有数，测试集渲染图存在 | B0 |
| F2 | 官方默认配置在 16GB 上训练 truck 30k 迭代时会不会 OOM；如果不会，峰值显存是多少 | E0 的完整日志 + nvidia-smi 显存采样曲线 + 退出码 | B1 |
| F3 | E0 的重建质量与官方论文报告的量级一致（sanity，不是 claim） | E0 的 PSNR/SSIM/LPIPS，与论文 T&T 结果并列给出，标注来源 | B1 |
| F4 | （仅在 F2 = OOM 时）每项单独改动对显存、时间、质量的影响 | E1/E2 各只改一项；E3 记录最终组合 | B2 |

**明确不做的推断**：没有 24GB 对照，不把任何差异归因于“显存容量”本身（REQUIREMENTS §5）。

## 2. 故事线

- 主结果：E0（官方默认 + `--eval`）在 truck 上的完整指标表，包括质量、时间、峰值显存、Gaussian 数量。
- 附录：M0 smoke test 的记录；M2 的 E1/E2/E3，只在触发时出现；loss 曲线和显存曲线。
- **刻意不做**：多 seed（单 seed，官方 `safe_state` 固定 seed=0）；truck 之外的其他场景；`--antialiasing`、`--fast`（sparse_adam）、深度正则、曝光补偿等非默认选项；任何 baseline 或 ablation。

## 3. 统一协议（所有实验共用）

| 项 | 设置 |
|---|---|
| 代码 | 官方仓库 `/home/ryan/ws/vamr/3dgs/gaussian-splatting` @ `54c035f`，**不改动**；每次运行前记录 `git rev-parse HEAD` 和 `git status --porcelain --untracked-files=no`（应为空） |
| 环境 | `source ~/miniforge3/etc/profile.d/conda.sh && conda activate gaussian_splatting`；run_meta 里记录 spec hash `ee8fb151` |
| 数据 | 官方 `tandt_db.zip`（README 链接 `repo-sam.inria.fr/.../datasets/input/tandt_db.zip`，约 650MB）→ `data/tandt_db/tandt/truck`（COLMAP 格式：`images/` + `sparse/0`）。记录 zip 的 sha256 和图像数量 |
| 划分 | `--eval` → `readColmapSceneInfo` 的 llffhold=8：按文件名排序，`idx % 8 == 0` 为测试视角。每次运行把测试视角列表写进 run_meta；所有实验必须一致（逐字比对） |
| 分辨率 | 官方默认 `-r -1`：宽度大于 1600 时自动缩到 1600 宽（truck 原图约 1957 宽，会触发）。日志里的提示要保留，这属于官方默认行为，不算我们的改动 |
| Seed | 单 seed；`safe_state` 固定 random/np/torch seed=0。光栅化反向传播使用 atomic 加法，结果不严格确定，所以不声称 bit-exact 可复现 |
| 训练命令（E0 模板） | `python train.py -s <truck> -m <out> --eval`（其余全部为默认值：30k 迭代、`test_iterations 7000 30000`、`save_iterations 7000 30000`、`data_device cuda`；viewer 默认监听 127.0.0.1:6009，不影响训练） |
| 渲染 | `python render.py -m <out>`（渲染 train 和 test 两个集合；`--iteration -1` 取最新） |
| 指标 | `python metrics.py -m <out>`，生成 `results.json` 和 `per_view.json`（PSNR、SSIM、LPIPS-VGG，只在 test 集上计算） |

### 每个实验必须记录的内容（由外层包装脚本采集，不改官方代码）

| 字段 | 来源 / 方法 |
|---|---|
| 命令、参数 | 包装脚本写 `run_meta.json`：完整命令行、官方生成的 `cfg_args`、git HEAD、env hash、数据 sha256、测试视角列表、开始和结束时间、退出码 |
| loss | **TensorBoard 未安装**（已确认 `import tensorboard` 失败），所以官方的 `tb_writer` 不会写 loss。方案：`train.py` 的 stdout/stderr 全部经 `tee` 写入日志，从 tqdm postfix 里解析 `Loss`（官方的 EMA loss，每 10 迭代更新一次）和 `[ITER 7000/30000] Evaluating test/train: L1 .. PSNR ..`，导出 `loss.csv`。注意：这是 EMA loss，不是逐迭代原始 loss（见 §8 待决定事项 D1） |
| 训练时间 | 包装脚本记录 `train.py` 的 wall-clock，包括 7k/30k 两次 test 评估和保存；render、metrics 的时间分别记录 |
| 峰值显存 | 后台 `nvidia-smi --query-gpu=timestamp,memory.used --format=csv,noheader -lms 500` 写 `vram.csv`，取 max。定义为**整卡已用显存**（包含 CUDA context 和 PyTorch caching allocator 的缓存），不等于 `torch.cuda.max_memory_allocated`。开跑前记录空载基线（目前约 89 MiB） |
| 最终 Gaussian 数量 | 读 `point_cloud/iteration_<N>/point_cloud.ply` 的 header（`element vertex N`） |
| PSNR / SSIM / LPIPS | 直接取官方 `results.json`；`per_view.json` 原样保存 |
| 产物 | `point_cloud/`、`cfg_args`、`cameras.json`、`test/ours_*/renders` 与 `gt`、训练日志；另外由包装脚本拼几张 test 视角的 render/GT 对比图 |

**metrics.py 的已知陷阱**：`evaluate()` 用的是裸 `except:`，失败时只打印 “Unable to compute metrics”，退出码仍是 0。包装脚本必须检查 `results.json` 是否存在、是否包含三个指标，不能只看退出码。

## 4. 实验块

### B0：Smoke test（M0）
- **核实**：F1
- **数据**：truck，`--eval`，与正式实验同一划分
- **命令**：`python train.py -s <truck> -m outputs/M0_smoke --eval --iterations 1000`，然后跑 render 和 metrics。`train.py` 会自动把 1000 加进 `save_iterations`，所以会保存 iteration_1000 的点云。1000 迭代覆盖了 densification（从第 500 迭代开始，每 100 迭代一次），但到不了 opacity reset（第 3000 迭代）和 7k test 评估。只改 `--iterations` 这一项，其余为默认
- **还要验证**：包装脚本的每个采集字段都产出了（`run_meta.json`、`loss.csv`、`vram.csv`、Gaussian 数量、`results.json`）；首次跑 metrics 时 LPIPS 会下载 VGG16 权重（torchvision）和 LPIPS 线性层（raw.githubusercontent.com），目前 `~/.cache/torch/hub/checkpoints` 为空
- **成功标准**：退出码 0、`results.json` 里三个指标都有数、渲染图数量 = 测试视角数、测试视角列表与预期一致。**M0 的指标只证明流程能跑通，不写进结果表**
- **失败解读**：找出是哪一阶段失败；修复必须是包装脚本或数据层面，如果需要改环境或官方代码，停下来问用户
- **优先级**：MUST-RUN

### B1：E0 官方默认（M1）
- **核实**：F2、F3
- **命令**：`python train.py -s <truck> -m outputs/E0_truck_default --eval`，然后跑 render 和 metrics；在 tmux 会话 `e0` 里运行
- **指标**：PSNR / SSIM / LPIPS（test，iteration 30000）；训练时间；峰值显存；最终 Gaussian 数；7k 时的 test PSNR（官方日志打印的值）；loss 曲线；显存随时间的曲线（用来定位峰值出现在哪个阶段，比如 densification 结束的第 15k 迭代附近）
- **成功标准**：完成 30k 迭代、没有 OOM、所有字段都采集到
- **质量 sanity**：与官方论文 Table 1 的 T&T 结果并列（3DGS-30K，T&T 两个场景的平均值：PSNR 23.14 / SSIM 0.841 / LPIPS 0.183）。论文的数是 truck + train 的平均，又是论文发表时的代码版本，所以只做量级参考，不作为通过门槛。如果要引 truck 单场景的官方数字，必须从官方 supplementary 或官方 evaluation images 里查到原文再引用，不凭记忆写
- **失败解读**：OOM → 记录 OOM 发生的迭代号、阶段、报错原文和当时的显存，然后进入 M2。非 OOM 的崩溃 → 先排查，不进入 M2
- **表格目标**：`docs/results.md` 主表第一行
- **优先级**：MUST-RUN

### B1b：E0b 评估曲线 + 同 seed 重跑（M1b，2026-11-15 用户追加）
- **目的（只有两个）**：(1) 得到 Gaussian 数量和 test PSNR 随迭代的曲线（官方 TensorBoard 只在 test 迭代写 `total_points` 和 test/train PSNR，E0 只有 7k、30k 两个点）；(2) 与 E0 比较同 seed 重跑的最终指标差异（光栅化反向传播用 atomic 加法，不是 bit-exact）
- **命令**：与 E0 完全相同的官方默认参数，只加 `--test_iterations 500 1000 1500 … 30000`（每 500 次迭代，共 60 个点）：`scripts/20_run_3dgs.sh E0b_truck_curves --test_iterations 500 1000 … 30000`，tmux 会话 `e0b`。`--test_iterations` 只决定官方 `training_report` 何时评估（在 `torch.no_grad()` 下运行，不用 RNG），不影响训练本身；`save_iterations` 仍是默认的 7k、30k
- **E0 仍是主结果。** E0b 多了 58 次评估（每次渲染 32 个 test 视角和 5 个 train 视角，并写 10 张 TensorBoard 图），所以它的**训练时间和峰值显存不能和 E0 直接比**，文档里必须写明
- **比较方式**：E0b 与 E0 的最终 PSNR/SSIM/LPIPS（官方 `results.json`）和最终 Gaussian 数并列，报告差值。这是一次重跑的差异，不是方差估计
- **产出**：`logs/train/E0b_truck_curves/eval_tb.csv`（iteration、total_points、test PSNR/L1、5 个 train 视角的 PSNR/L1，全部来自官方 TensorBoard）+ `eval.csv`（官方日志）
- **已知副作用**：60 次评估，每次写 10 张约 0.9 MB 的图，TensorBoard 事件文件预计约 0.5 GB，超过同步脚本 50 MB 的单文件上限，不会被拉回 Mac（会打印 WARNING）。曲线已导出到上面两个 CSV，CSV 会同步
- **优先级**：用户追加，MUST

### B2：16GB 适配（M2，**条件触发**）
- **触发条件**：只在 E0 出现 CUDA OOM 时触发。如果 E0 稳定完成（哪怕峰值接近 16GB），**不跑** E1/E2/E3，只在结果文档里如实记录“官方默认配置在 16GB 上稳定完成，峰值 X MiB”
- **原则**：每次只改一项、从官方默认出发、命令里写明改了什么；划分和 seed 都不变
- **E1 降分辨率**：在 E0 命令上只加 `-r 2`（官方支持的缩放倍数，原图约 1957 宽 → 约 978 宽）。注意：测试 GT 也会被缩到同一分辨率，所以 E1 的 PSNR/SSIM/LPIPS 和 E0 不是同一像素尺度，表里要标注，不能直接说“质量下降 x dB”
- **E2 调 densification**：分辨率保持官方默认，只改 `--densify_grad_threshold 0.0004`（默认 0.0002；阈值越高，densify 越少，Gaussian 越少）。如果仍然 OOM，再单独试 `--densify_until_iter 10000`（另起一个 run，记为 E2b）
- **E3 最终 16GB 配置**：如果 E1 或 E2 单项已经稳定，E3 就是那一项，不重复跑，只在文档里注明。如果单项都不够，E3 = 能稳定运行的最小组合，组合中每项的单独效果都已由 E1/E2 记录。只有在前面这些都无效时才考虑减少迭代次数，而且要先问用户
- **诊断前置**：如果 OOM 发生在训练开始前的数据加载阶段（`data_device cuda` 会把所有图像放到 GPU 上），就不属于分辨率或 densification 能针对的问题。官方的 `--data_device cpu` 不在 REQUIREMENTS 列出的选项里，要用它必须先问用户
- **指标**：与 E0 相同的全套字段
- **优先级**：CONDITIONAL

### M3：TUM RGB-D 准备（本轮**不执行**，只列待办）
1. 选序列：参考 [../../wp1-baseline-3dgs-rgbd-literature-review.md](../../wp1-baseline-3dgs-rgbd-literature-review.md) 的 WP1 落地建议（例如 SplaTAM / MonoGS 常用的 fr1/desk、fr2/xyz、fr3/office）
2. 格式转换：官方只读 COLMAP 和 Blender `transforms.json`。需要写一个转换脚本放在 `scripts/`：RGB 与深度、真值位姿的时间戳关联（TUM `associate.py` 逻辑）；真值位姿是 camera-to-world，要转成 COLMAP 的 world-to-camera 四元数；内参用 TUM 给的 fx, fy, cx, cy；初始点云要么用深度反投影，要么用已知位姿跑 COLMAP triangulation（二选一，需要决策）
3. 划分：决定用 llffhold=8 还是按时间分段，需要与 WP1 协议对齐
4. 深度监督：官方 `-d depths/` 需要 `depth_params.json`（`make_depth_scale.py`）；TUM 已经有传感器深度，怎么接需要单独设计。Depth MAE/RMSE 要写额外的评估脚本（官方 metrics.py 不算深度指标）
5. 下一轮再走 `/experiment-plan` → `/experiment-bridge`

## 5. 运行顺序与里程碑

| 里程碑 | 目标 | Runs | 决策门 | 预计成本 | 风险 |
|---|---|---|---|---|---|
| M-data | 下载、解压、校验 truck | 无 GPU | 存在 `images/` 和 `sparse/0`，图像数量已记录 | 约 650MB 下载，几分钟 | 下载源不可达 → 告诉用户，不换第三方镜像 |
| M0 | 流程 smoke test | R001 | 所有字段产出，`results.json` 有效 → 进入 M1 | 约 5 分钟 GPU（未实测） | LPIPS 权重下载失败；包装脚本 bug |
| M1 | E0 官方默认 | R002 | 无 OOM → 结束 M2（记为“未触发”）；OOM → 进入 M2 | 估计 0.5–1.5 小时（论文在 A6000 上 T&T 约 26 分钟；4060 Ti 未实测） | OOM；峰值接近上限时偶发 OOM |
| M2 | 条件适配 | R003–R005（可能还有 R004b） | 每个 run 结束后决定下一项 | 每个 run 约 0.5–1 小时 | 单项不够，需要组合 |
| M3 | TUM 待办清单 | 无 | — | 0 | — |

**must-run**：M-data、M0、M1。**conditional**：M2。**本轮不跑**：M3。

## 6. 算力与数据预算
- GPU：最好情况（不触发 M2）约 1–2 GPU 小时；最坏情况约 5 GPU 小时
- 磁盘：数据约 650MB 压缩包；每个 30k 模型的输出（7k 和 30k 两份点云 + 渲染图）预计在几百 MB 到 1–2 GB；剩余空间 214 GB，足够
- 不需要人工评估
- 最大瓶颈：E0 是否 OOM（单个二元结果，决定 M2 是否执行）

## 7. 风险与对策
- **loss 只有 EMA**（没有 TensorBoard）→ 默认从日志解析 EMA loss，见 D1
- **metrics 静默失败**（裸 except）→ 包装脚本检查 `results.json`
- **峰值显存的口径**：nvidia-smi 0.5 秒采样可能漏掉很短的尖峰，而且包含缓存 → 文档里写明口径；OOM 的判定以报错为准，不以采样为准
- **一次 test 评估的显存尖峰**：7k/30k 时会在 GPU 上渲染全部 test 和 5 个 train 视角，属于官方默认行为，计入峰值
- **非确定性**：单 seed、atomic 反向传播 → 不声称重跑结果一致；如果之后需要估计方差，再另行决定
- **长任务中断**：在 tmux 会话中运行，日志用 `tee` 写到 `logs/train/<run>/`；单卡，一次只跑一个任务；启动前检查 GPU 空闲

## 8. 待用户决定
- **D1（loss 记录方式）**：(a) 默认：不动环境，从 tqdm 日志解析官方 EMA loss（每 10 迭代一个点）；(b) 在环境里 `pip install tensorboard`，官方代码会自动写逐迭代的 l1/total loss、`total_points` 和 iter_time 曲线。但这会改变 env spec（hash 变化，需要更新台账），而你说过不再安排环境步骤，所以计划按 (a) 走，除非你选 (b)

## 9. 检查清单
- [x] 主表覆盖：E0 一行（M2 触发时再加 E1–E3）
- [x] 没有发明 claim、没有 baseline 家族、没有 ablation 矩阵
- [x] 不涉及 frontier 组件（明确不声称）
- [x] must-run 与 conditional / 后续工作分开
- [x] 划分、seed、代码版本、环境 hash 在所有 run 之间保持一致

## 勘误（2026-11-15，/experiment-bridge 时核实）
- **分辨率**：官方 `tandt_db.zip` 里的 truck 图像是 **979×546**（251 张，全部同尺寸），不是 §3 写的“约 1957 宽”。所以默认 `-r -1` **不会**触发 1600 宽缩放（日志里没有该提示）；B2/E1 的 `-r 2` 实际是约 490×273。
- **D1 已决定为 (b)**：env 里装了 `tensorboard==2.11.2` + `six==1.16.0`（torch 1.12 的 SummaryWriter 需要 six，否则 train.py 静默不写 TB）。spec hash `ee8fb151` → `e175637c`。loss 曲线取自官方 TensorBoard 事件（逐迭代 l1/total/iter_time），tqdm EMA 只作交叉核对。
- **E0 显存/时间数据**：包装脚本 `20_run_3dgs.sh` 除 nvidia-smi 0.5 s 采样外，还用 `gs_runpy.py`（runpy 运行官方脚本，不改代码）记录每个阶段的 `torch.cuda.max_memory_allocated/reserved`。
- **允许的 train.py 附加参数**（白名单）：`--iterations`、`-r/--resolution`、`--densify_grad_threshold`、`--densify_until_iter`；为 E0b 加了 `--test_iterations`（多值）。
