# 训练：arm、seed、命令、campaign 及其开销

每个 run 是怎么训练的，以及 406 个计入的 run 是怎么来的。所有文档的索引：[../README.md](../README.md)；
输入：[data.md](data.md)；环境：[environment.md](environment.md)；打分：[evaluation.md](evaluation.md)。
所有时间均为 CET。

## 1. 模型和两个 arm

Nerfstudio 1.1.5 `splatfacto`，使用默认设置，30,000 步，在每个条件（condition）上从头训练，只用 RGB 损失（深度只用于点云和评测，从不作为损失）。两个 arm 只有一项设置不同：

| Arm | `--pipeline.model.camera-optimizer.mode` | 用于 |
|---|---|---|
| `fixed` | `off`（默认值，显式写出） | 所有种类，两个场景 |
| `so3` | `SO3xR3`（camera-optimizer 的其他设置保持默认） | 四种 pose 类，粗档位，k = 0, 1，两个场景，另加每个场景 5 个干净参照 |

`so3` run 与它的 `fixed` 搭档使用完全相同的条件目录（相同文件、相同输入哈希）和 seed，并在同一台主机（va）上运行。检查 `pair_only_arm_differs` 要求两个 `config.yml` 只在 `experiment_name`、`output_dir` 和 `pipeline.model.camera_optimizer.mode` 上不同。`so3` arm 是计划规定的配对对照（给 WP4 提供开销数据），不是一个调过参的方法。

## 2. Seed 和 repeat

Repeat k（以及干净参照 k）同时使用 `--machine.seed k` **和** `--pipeline.datamanager.train-cameras-sampling-seed k`（决定 S02-4：只设 `machine.seed` 不会改变训练相机的顺序）。退化条件的 repeat k 使用 [data.md](data.md#6-the-eight-degradations) 第 6 节的第 k 组噪声抽样，并与干净参照 k 配对。相同 seed 并不能让两次 GPU run 逐位相同（WP1 的同 seed 重跑相差 −0.04 dB）；配对只去掉训练波动中依赖 seed 的那部分，其余部分由 5 个干净参照的离散程度体现。Repeat 数：粗网格 k = 0, 1；加密 k = 2（以及 3）；干净参照 k = 0–4。

## 3. 命令以及一个 run 记录什么

包装脚本 `scripts/s04_10_run.sh` 依次运行各阶段 `pre`（检查、记录）、`train`、`ns_restore`（只在 va 上，决定 O14 之后）、`slim`、`eval`、`drop_full`。一个 run 的训练命令，按其 `run_meta.json`（`argv`）中的记录：

```
ns-train splatfacto --vis tensorboard --output-dir outputs/fr1/runs/fr1_pose_rot_0p107deg_k0_fixed/a1/ns \
  --experiment-name fr1_pose_rot_0p107deg_k0_fixed --timestamp run \
  --machine.seed 0 --pipeline.datamanager.train-cameras-sampling-seed 0 \
  --pipeline.model.camera-optimizer.mode off \
  nerfstudio-data --data data/fr1_desk/conditions/fr1_pose_rot_0p107deg_k0 \
  --orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.7716238155816608
```

- 训练前用白名单检查参数列表（`scripts/s04_62_verify.py argv`），训练后检查 `config.yml`（`config`）：与参考配置（`outputs/reference/env_trainer_config_clean_s0.yml`）相比，只允许实验名、输出文件夹、数据路径、arm 和 seed 不同。
- 训练结束后，最后一个 checkpoint 只保留 `{step, pipeline}`，存为 `slim.ckpt`（sha256 记在 `checkpoints.json` 和 `outputs/manifest/checkpoints.json` 里），评测加载 `slim.ckpt`，然后删除完整 checkpoint。
- `run_meta.json` 记录 run 规格、主机、slot、`CUDA_VISIBLE_DEVICES`、物理 GPU 及其 UUID、JIT 记录、条件目录及其 manifest sha256、实测档位、输入哈希及其文件列表、两个 seed、命令、每个脚本的 sha256、nerfstudio HEAD 以及前后的 `git status`、env lock sha256、线程/输出设置、各阶段时间和退出码、显存峰值（物理 GPU）、最终高斯数、`so3` camera-optimizer 统计、轨迹误差，以及 run 后检查；`status.json` 给出 ok / 失败类别 / 未通过的检查 / 训练墙钟时间。只有每一项 run 后检查都为真，run 才计入（13–15 项检查，取决于 arm 和角色，例如缓存命中、配置白名单
  和 seed、输入哈希和条件未变、nerfstudio 干净、显存在物理 GPU 上采样、slim 存在且完整 checkpoint 已删除、评测 ok、封存文件存在）。
- Run 文件夹：`outputs/<scene>/runs/<run_id>/a<attempt>/`（除非某个 run 重做过，否则为 `a1`）。

## 4. Campaign

GPU 阶段 s06–s10 作为一个连续的 campaign 运行（计划修订 V1，决定 O5），时间从 2026-12-03 01:04:27 到 2026-12-04 13:05:52 CET（36.0 h），共三个 slot：`va_gpu6`、`va_gpu7` 和 `tool_gpu0`。

- **Queue。** 一个动态拉取式 queue，状态存在 va 上（`outputs/campaign/state.json`）：每个空闲 slot 按固定优先级（干净参照 > 粗网格 > 加密 / `so3` 配对 > 联合，然后按 run id）取下一个它有资格运行的 run。tool 通过 ssh 认领。资格：校准参照、每个 `so3` run 以及每个 `so3` run 的 `fixed` 搭档只在 va 上跑；tool 只有在该场景的跨主机检查通过之后才参与。
- **tool 收尾规则。** 只有当剩余的 va 可运行工作量 × t_va / 2 ≥ t_tool 时，tool 才接一个 run，这样一个阶段不会等待 tool 较慢的最后一个 run。
- **跨主机检查。** tool 上每个场景的 5 个 `fixed` 干净参照与 va 的校准参照并行运行，并用 va 锁定的校准打分（计划 §8.2）：fr1 于 2026-12-03 09:12:51 PASS，fr3 于 2026-12-03 10:31:47 PASS（此前 tool 被中断过两次，决定 S05-2 和 S05-7，列在 [discussion.md](discussion.md#4-execution-facts-and-revisions) 里）。
- **按冻结规则自动推进。** va 的 20 个干净参照通过其干净检查后，校准立即锁定（2026-12-03 03:00:08），随后 192 个粗网格 run 入队；某个 (scene, kind) 的粗网格完成时，对它运行冻结的加密规则并把相应 run 入队；某个 pose 类的 `fixed` 粗网格 run 成功时，它的 `so3` 配对入队；联合轴涉及的 fr1 种类全部完成时，联合规则把 24 个联合 run 入队（2026-12-03 15:56:45）。每次推进都把输入和输出写入 `outputs/decisions.jsonl` 和 `outputs/campaign/progress.txt`（该文件里的时间是 CST）。
- **加密轮**（计划 §7.2，fixed arm，主分数，每种最多 6 个 run）：情形 A1（onset 已被夹住：中点 ×3，两端各加第三个 repeat）、A3（中间是混合档位：第三和第四个 repeat）、B0/B1（在最小档位就已下降 / 下面没有稳定档位：第三个 repeat 以及混合档位的 repeat）。fr1 上 30 个加密 run，fr3 上 34 个；每个种类属于哪种情形，见结果表的"加密停止原因"一列。
- **停止。** 检查失败会停止 queue（计划 §8.5）。这发生过一次（O9，一个记录完整性方面的偶发失败）；代码修改 S05-4 到 S05-9 都在计划好的排空期部署（没有活动 run，复制后在两台主机上用 sha256 验证）。

### 每个步骤的 run 数

| 步骤 | 内容 | Run 数 | va | tool |
|---|---|---|---|---|
| s06 | 干净参照：每个场景在 va 上 5 个 `fixed` + 5 个 `so3`（校准），在 tool 上 5 个 `fixed`（跨主机） | 30 | 20 | 10 |
| s07 | 粗网格：2 个场景 × 8 种 × 6 个档位 × k = 0, 1（`fixed`） | 192 | 136 | 56 |
| s08 | 加密轮（`fixed`） | 64 | 12 | 52 |
| s09 | `so3` 配对：2 个场景 × 4 种 pose 类 × 6 个档位 × k = 0, 1 | 96 | 96 | 0 |
| s10 | fr1 联合：3 对 × 2 × 2 个档位 × k = 0, 1（`fixed`） | 24 | 24 | 0 |
| 合计 | | **406** | **288** | **118** |

按 arm 和主机：va `fixed` 182，va `so3` 106，tool `fixed` 118。
406 个计入的 run 由 396 个研究 run 和 10 个跨主机干净参照组成
（`__xhost`，只用于跨主机检查）。Manifest lock 有 413 行：即计入的 run
加上 s05 的 7 个 smoke 和计时 run，它们不进入任何表格。

**计数更正。** Campaign 报告（s06）统计为 405 个 run，tool 上 117 个。`fr3_clean_k0_fixed__xhost` 在 tool 上有一次成功的 attempt，但之后对同一个 run 的一次重复认领在 campaign 状态里被记为 "skip"，并覆盖了那里的条目。这个 run 只计一次：406 个 run，va 上 288 个，tool 上 118 个（决定 S11-1、O17）。

### 排除的 attempt

有四个 attempt 被排除，任何地方都不使用（文件保留，列在 `outputs/excluded_attempts.json` 里）；两个 run 都使用其 attempt 3：

| Attempt | 原因 | 决定 |
|---|---|---|
| `fr1_drift_yaw_2p82degpm_k1_fixed` a1 | 仅记录完整性问题：最后一个 TensorBoard 标量 "Train Total" 没有写出（训练到达 step 29999，exit 0，评测正常） | O9, S05-5 |
| `fr1_drift_yaw_2p82degpm_k1_fixed` a2 | 部署竞争：代码复制进行中时，它的最后一个阶段导入了一个只写了一半的脚本 | O10, S05-6 |
| `fr3_pose_trans_0p0372cm_k2_fixed` a1, a2 | run 期间 tool 的 NVIDIA 用户态库被升级（评测在 CUDA 初始化时失败；下一次 attempt 在其 pre 阶段失败） | O16 |

每次重做的 attempt 都用相同的 seed 和相同的输入（计划 §8.5 不改变 seed）。

## 5. 时间和开销

在 s05 中按 run 测量（从 pre 到 drop_full，`docs/timing.json`）：va `fixed` 512.0 s，va `so3`
621.4 s，tool `fixed` 537.8 s，据此预估三个 slot 上需 22.6 h
（只用 va 为 33.7 h）。计划曾假设 16.8 h（理想情况：三个 slot 始终忙碌）。Campaign 实际用了 36.0 h。
原因：va 上其他用户的白天负载（O14），tool 两段时间不可用（先是链路速度，后是 ssh 故障：S05-2、S05-7），为代码修改 S05-4 到 S05-9 做的排空，以及因 O16 的停止。没有任何 run 被截断。

每台主机的训练墙钟时间、显存峰值和最终高斯数见
[results.md §8](results.md#8-cost-per-host-not-a-performance-measure)。各主机分开列出，不做比较：GPU 不同，而且 va 的墙钟时间取决于其他租户的负载（O14）。va 上 `so3` − `fixed` 的时间差反映的是两个搭档各自何时运行，而不是 pose 优化的性质。
