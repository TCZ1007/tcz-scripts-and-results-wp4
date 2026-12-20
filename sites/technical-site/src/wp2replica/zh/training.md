# 训练：两组、seed、命令、冒烟与计时、战役及其开销

每个 run 是怎样训练的，以及这 164 个 run 是怎样产生的。全部文档的索引：[../README.md](../README.md)；输入：[data.md](data.md)；环境：[environment.md](environment.md)；打分：[evaluation.md](evaluation.md)。所有时间均为 CET。

## 1. 模型与两组

Nerfstudio 1.1.5 `splatfacto`，默认设置，30,000 步，在每个条件上从零训练，只用 RGB 损失（深度用于点云和评测，从不作为损失）。两组只差一个设置：

| 组 | `--pipeline.model.camera-optimizer.mode` | 用于 |
|---|---|---|
| `fixed` | `off`（默认值，显式写出） | 每种退化，两个场景 |
| `so3` | `SO3xR3`（camera optimizer 的其他设置保持默认） | `pose_rot` 和 `pose_trans`，每一档，k = 0, 1，两个场景，另加每个场景 5 个干净参照 |

一个 `so3` run 与它的 `fixed` 伙伴用完全相同的条件目录（相同的文件）和相同的 seed。两份 `config.yml` 只允许在实验名、输出文件夹和 camera optimizer 模式上不同。`so3` 组是计划规定的配对比较，不是一个调过参的方法。

## 2. seed 与重复

重复 k（以及干净参照 k）同时使用 `--machine.seed k` **和** `--pipeline.datamanager.train-cameras-sampling-seed k`（同 WP2 v2：只设 `machine.seed` 不会改变训练相机的顺序）。退化条件的重复 k 使用噪声抽样 k（[data.md §6](data.md#6-the-four-degradations)），并与干净参照 k 配对。相同的 seed 并不能让两次 GPU 运行逐位相同；配对只去掉训练波动中依赖 seed 的部分，其余部分由 5 个干净参照的离散程度反映。重复：每一档 k = 0, 1；干净参照 k = 0–4。粗网格协议没有加密轮（没有第三、第四次重复）；之后的细档一轮（第 7 节）加的是档位，不是重复。

## 3. 命令与 run 记录的内容

包装脚本 `scripts/s04_10_run.sh` 依次运行这些阶段：`pre`（检查、记录）、`train`、`slim`、`eval`、`drop_full`。一个 run 的训练命令，如其 `run_meta.json`（`argv`）中所记录：

```
ns-train splatfacto --vis tensorboard --output-dir outputs/room0/runs/room0_pose_rot_0p0132deg_k0_fixed/a1/ns --experiment-name room0_pose_rot_0p0132deg_k0_fixed --timestamp run --machine.seed 0 --pipeline.datamanager.train-cameras-sampling-seed 0 --pipeline.model.camera-optimizer.mode off nerfstudio-data --data data/room0/conditions/room0_pose_rot_0p0132deg_k0 --orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.6293124621993521
```

- 训练前用白名单检查参数列表（`scripts/s04_62_verify.py argv`），训练后检查 `config.yml`（`config`）：与参考配置（`outputs/reference/env_trainer_config_clean_s0.yml`，在 s04 中设定）相比，只允许实验名、输出文件夹、数据路径、组别和 seed 不同。
- 训练结束后，只把最后一个 checkpoint 的 `{step, pipeline}` 保留为 `slim.ckpt`；评测加载 `slim.ckpt`，然后删除完整的 checkpoint。
- `run_meta.json` 记录 run 规格、主机、槽位、`CUDA_VISIBLE_DEVICES`、物理 GPU 和 UUID、JIT 记录、条件目录和 manifest 的 sha256、请求的和实测的档位、输入哈希及其文件列表、两个 seed、命令、每个脚本的 sha256、nerfstudio HEAD 和 `git status`、环境锁文件的 sha256、各阶段时间和退出码，以及 run 之后的检查（`fixed` run 有 13 项，例如缓存命中、配置白名单和 seed、输入哈希和条件未变、nerfstudio 干净、显存按物理 GPU 采样、slim 存在且完整 checkpoint 已删除、评测成功、封存文件存在）；`status.json` 给出 ok / 失败类别 / 失败的检查 / 训练墙钟时间。只有 run 之后的每项检查都为 true，这个 run 才计入。
- run 文件夹：`outputs/<scene>/runs/<run_id>/a<attempt>/`（每个研究 run 都是 `a1`）。

## 4. 冒烟、计时与预算门（s04）

两个冒烟 run（room0 干净，seed 0，`fixed` 和 `so3`）和两个计时 run，都在 va 上。最初的冒烟尝试（`a1`）因为缺少环境锁文件在 `pre` 阶段被拒绝（没有训练，没有使用 GPU；决定 O11）；写出锁文件之后，冒烟 run 以 `a2` 通过。两个计时 run 同时运行在 GPU 6（`fixed`）和 GPU 7（`so3`）上；从开始训练到评测结束分别用了 **778.3 s**（`fixed`）和 **894.6 s**（`so3`）（`docs/timing.json`）。

冻结的预算门把战役估计为 P = (106 × t_fixed + 58 × t_so3) / 2 / 3600 h = **18.66 h**（两个槽位，始终满载），超过 50 h 就会停下交给用户。这个门没有触发；没有削减任何 run。四个 s04 run 不进入任何结果表（角色为 `smoke_va`、`timing_va`）。

## 5. 战役（s05）

在两个 va 槽位 `va_gpu6` 和 `va_gpu7` 上连续运行的一次战役，从 **2026-12-05 20:09:16** 到 **2026-12-06 18:03:52** CET（**21.91 h**；2026-12-05 20:07:05 的第一次启动在领取任何 run 之前停下：缺少代码部署记录，决定 S05-1）。

- **队列。** 状态保存在 va 上的动态拉取队列（`outputs/campaign/state.json`）：每个空闲槽位按固定优先级取下一个符合条件的 run（干净参照 > 粗网格 > `so3` 配对，然后按 run id）。
- **按冻结规则排序。** 20 个干净参照先跑；它们通过干净检查之后，calibration 被锁定（2026-12-05 22:48:57 CET），粗网格的 `fixed` run 进入队列；一个位姿类 `fixed` run 成功之后，它的 `so3` 配对进入队列。每一步都记录在 `outputs/campaign/progress.txt`（其中时间为 CST = CET + 7 h）和 `outputs/decisions.jsonl` 中。
- **结果。** 164 个 run 中 164 个成功，每个都在第一次尝试成功（共 164 次尝试）；没有失败，没有重试，没有停止。

| 组别 | 内容 | run 数 |
|---|---|---|
| 干净参照 | 每个场景 5 个 `fixed` + 5 个 `so3` | 20 |
| 粗网格 | 2 个场景 × 4 种退化 × 6 档 × k = 0, 1（`fixed`） | 96 |
| `so3` 配对 | 2 个场景 × 2 个位姿类 × 6 档 × k = 0, 1 | 48 |
| 合计 | | **164** |

按槽位：`va_gpu6` 82 个，`va_gpu7` 82 个。manifest 锁有 168 行：164 个研究 run，加上 s04 的 4 个冒烟和计时 run，后者不进入任何表。

### 排除的尝试

有 2 次尝试被排除，在任何地方都不使用（文件保留，列在 `outputs/excluded_attempts.json` 中）：s04 的两次冒烟尝试 `a1`（room0_clean_k0_fixed__smoke_va a1、room0_clean_k0_so3__smoke_va a1），因为缺少环境锁文件在 `pre` 阶段被拒绝（没有训练，没有使用 GPU；决定 O11、S04-3）。战役中没有排除任何尝试。

## 6. 时间与开销

战役用了 21.91 h，估计值为 18.66 h（比值 1.17）。va 与其他用户共用，所以墙钟时间取决于他们的负载；计时 run 与战役一样，是在 GPU 6 和 7 上同时测的。每个 run 的训练墙钟时间、显存峰值和最终 Gaussian 数在 run 记录里（`status.json`、`run_meta.json`）；它们不与 WP2 v2 比较（GPU、分辨率和负载都不同）。

## 7. 细档一轮（计划修订 V2，s14）

档位见 [data.md §9](data.md#9-fine-round-levels-and-conditions-plan-revision-v2)。2 个干净对照 run（`<scene>_clean_k0_fixed__ctl_v2`，每个场景一个，输入和设置与 `<scene>_clean_k0_fixed` 相同）先跑。对照门（计划修订 V2 §4.3；`outputs/ctl_check_v2.json`，sha256 `a05154240b23cb10afe349a273b425ce576d46fbaee2bb64399c1928add8d4fc`，写于 2026-12-07 14:33:57 CET）把它们的验证 PSNR 和 SSIM 与粗网格的参照比较，在两个场景都通过（[results.md §11.3](results.md#113-run-set-control-runs-and-locks)）。然后 60 个细档 run（`fixed`，k = 0, 1）在同样的两个槽位上运行，用与粗网格 run 相同的 wrapper、检查和 seed；没有重跑任何粗网格 run。

- **结果。** 62 个 run 中 62 个成功，62 个在第一次尝试成功，0 个失败；按槽位 `va_gpu6` 31 个、`va_gpu7` 31 个。
- **时间。** 对照 run 用了 0.25 h、细档 run 用了 6.69 h 的队列时间，合计 6.94 h，从 2026-12-07 14:19:03 到 2026-12-07 21:15:37 CET（驱动状态文件 `logs/data/s14_driver_20261207_211621.status`，其中的时间是 CST）。
- 对照 run 不进入任何结果表；细档 run 只进入 [results.md §11](results.md#11-fine-round-plan-revision-v2) 的合并网格表。
