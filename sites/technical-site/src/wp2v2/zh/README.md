# WP2 v2：在两个 TUM RGB-D 场景上对 3DGS 训练输入施加八种受控退化

这个工作区是 VAMR 项目（面向机器人建图、考虑退化的 3DGS）的 WP2 v2。它测量在两个 TUM RGB-D 场景
（fr1/desk 和 fr3/long_office_household）上，Nerfstudio 1.1.5 `splatfacto` 地图能容忍训练观测多大程度的损坏：
对训练帧施加八种单一退化，即位姿抖动（`pose_rot`、
`pose_trans`）、位姿漂移（`drift_scale`、`drift_yaw`）、运动模糊（`blur`）、曝光变化（`exposure`）、图像
噪声（`noise`）和丢帧（`stride`），强度逐级增加；训练位姿固定（`fixed`），对
四种位姿类另有一个配对的位姿优化 arm（`SO3xR3`，`so3`）；fr1 上还有联合退化。运行期间一切决定都由 validation
view 做出；test view 一直封存，直到 run 集合锁定之后才打开。

这是对一个固定 3DGS 基线的分析研究，不是新方法：不调参，不做消融，没有自创的 claim。一个
repeat k = 噪声抽样 k + 训练 seed k，与干净参照 k 配对。所有时间均为 CET。

| 项目 | 取值 |
|---|---|
| 实现 | nerfstudio **v1.1.5**（commit `6b60855`，未修改）`splatfacto` 默认值，30,000 步；gsplat **1.4.0** |
| Arm | `fixed`（相机优化器关闭）、`so3`（相机优化器 `SO3xR3`）；其余完全相同 |
| 场景和划分 | fr3：249 帧，train/val/test **186 / 31 / 32**；fr1：287 帧，**215 / 36 / 36**（去畸变后，639×479） |
| 退化 | 每个场景 8 种 × 6 个粗档 × 2 个 repeat，一轮加密；4 种位姿类有 `so3` 配对；fr1 联合配对 3 × 2 × 2 × 2 |
| Run | **406** 个计入的 run（va 上 288 个，tool 上 118 个），每个 run 的所有运行后检查都为 true；4 次被排除的尝试 |
| 主机 | va（RTX 4090，只用 GPU 6 和 7）和 tool（RTX 4060 Ti 16 GB） |
| Conda env | `nerfstudio_wp2`（两台主机上 lock 相同） |
| 我们的代码 | `scripts/`（两台主机上逐字节相同） |

## 1. 几句话说主要结果

数字来自 [docs/results.md](docs/results.md)（validation；test 划分用原样不变的 validation 阈值打分，大部分一致，
少数单元不同，列在该文档中）。

- **判据 (a)**（相对 5 个干净参照的 SSIM 视角保持率）对很小的位姿变化就已有反应：对
  `fixed` 的位姿类，它的 onset 在最小档或其附近（fr1 `pose_rot` ≤ 0.107°，`pose_trans`
  ≤ 0.0947 cm；fr3 `pose_rot` (0.0132, 0.0563]°，`pose_trans` (0.0769, 0.683] cm）。对这些类，它标出的是重建的
  可察觉变化；画质损失看 **(b)**，即 PSNR −1 dB 点：fr1
  `pose_rot` 0.488°，`pose_trans` 0.638 cm；fr3 `pose_rot` 0.291°，`pose_trans` 0.746 cm（决定 O15）。
- `fixed` arm 的 **collapse**（两个相邻的可复现 poor 档），例如 fr1 `pose_rot` 1.8°、`pose_trans`
  1.74 cm、`noise` 13.9 DN、`stride` 4；`blur` 没有 collapse，在两个场景上直到一个源帧间隔，PSNR 损失都低于
  1 dB。`stride` 在两个场景上的最小档 2 就已下降。
- **`so3` 对比 `fixed`**（档位结果，[docs/results.md §6](docs/results.md#6-pose-optimisation-so3-versus-fixed-poses)）：有位姿优化时，(a) 的第一个可复现下降档在两个场景、两个划分上，对全部四种位姿
  类都更大；在 fr1 validation 上，直到 1.8° 和 1.74 cm，`so3` 的 PSNR 损失都低于 1 dB，
  而 `fixed` 在这两处分别损失 4.478 dB 和 2.562 dB。`so3` 的干净参照本身更低（validation PSNR fr1
  19.217 对 22.375 dB），所有 `so3` 的差都是相对这些参照算的。
- **fr1 联合退化**：12 个单元里都没有检测到交互作用（validation 和 test）；这些单元只覆盖
  较弱的位姿误差。

这些数字不能说明什么，以及所有局限：[docs/discussion.md](docs/discussion.md)。

## 2. 文档

| 文档 | 内容 |
|---|---|
| [docs/data.md](docs/data.md) | 两个场景、关联和选帧、划分和哈希、fr1 去畸变、归一化、初始点云、八种退化的定义和单位、起点和上限规则、所有档位、条件的构建和检查 |
| [docs/environment.md](docs/environment.md) | 主机和 GPU（va 只用 GPU 6/7）、env lock、nerfstudio/gsplat 版本、每个槽位的 JIT 缓存、va 上的线程设置（O14）、tool 驱动事件（O16） |
| [docs/training.md](docs/training.md) | Arm、seed、命令和 run 记录、campaign（队列、tool 收尾规则、跨主机检查、自动推进）、每步每台主机的 run 数、被排除的尝试、计数更正、时间和代价 |
| [docs/evaluation.md](docs/evaluation.md) | 指标实现、对齐/未对齐分数、校准、判据 (a)(b)(c)、投票规则、onset/collapse、交互规则、报告、test 封存和锁定链、数字核对 |
| [docs/results.md](docs/results.md) | 全部结果：run 集合、锁定、校准、每个场景和划分的 onset/collapse/(b)/(c)、位姿类的判据 (a)、`so3` 对比 `fixed`、fr1 交互、代价、基础设施事实、图 |
| [docs/discussion.md](docs/discussion.md) | (a) 测的是什么（O15）、局限、`so3` 和联合退化的注意事项、执行事实和修订、与 runbook 的差异、与试点的关系 |

冻结的计划、决定日志、审计和中文结果在项目仓库里
（`wp2-v2-degradations/refine-logs/`：`EXPERIMENT_PLAN.md`、`DECISIONS.md`、`EXPERIMENT_AUDIT.md`、
`EXPERIMENT_RESULTS.md`），不在这个工作区。

## 3. 工作区结构

```
wp2v2/
├── README.md              this file
├── docs/                  data, environment, training, evaluation, results, discussion; figures/
├── scripts/               our code (frozen code set), tests/ (offline tests and negative controls)
├── tools_s05/, tools_s11/ step helpers kept outside the frozen code set (campaign start, s11 tools)
├── tools_s14/             repro_ws.sh: builds the reproduction folder of Section 4
├── data/<scene>/          split, views, locks, norm, levels, frames/, conditions/<name>/ (fr1: raw/, undist.json)
├── outputs/<scene>/runs/<run_id>/a<N>/   run_meta.json, status.json, eval/, slim.ckpt, sealed/ (never read before the lock)
├── outputs/<scene>/report_{val,val_frozen,test}/   report tables
├── outputs/               calibration/, manifest/, manifest.lock.json, val_frozen.json, test_opened/, campaign/, queue/
└── logs/{env,data,train}/ environment facts and locks, data and check logs, training logs
```

小文件镜像到项目仓库（`wp2-v2-degradations/remote-mirror/{va,tool}/`，不含 `sealed/`）；
checkpoint、渲染图和条件图像留在主机上。

## 4. 复现 CPU 检查

下面的一切都在 va 的 CPU 上运行（GPU 隐藏），在一个**新文件夹 `repro_s14/`** 里，它作为一个独立的
工作区：它位于本工作区文件夹内部，但 `repro_s14/` 以外什么都不写，也从不读
`sealed/`。指向 `outputs/<scene>/runs/` 的链接也能到达各 run 的 `sealed/` 文件夹：不要打开它们。训练和评测需要 GPU，不在其中（命令见
[docs/training.md §3](docs/training.md#3-command-and-what-a-run-records)）。

```bash
ssh va
cd /mnt/public/users/va/vamr/wp2v2
bash tools_s14/repro_ws.sh /mnt/public/users/va/vamr/wp2v2/repro_s14     # copy of scripts/ + read-only links; prints READY
cd /mnt/public/users/va/vamr/wp2v2/repro_s14
```

`repro_ws.sh` 复制 `scripts/`，把副本的 sha256 列表与 `logs/env/code_deployed.json` 比较（列表 sha256
`5091f7ad1a2874d5238cff1b74432733f0cd94cd2dfa1a4eefd445772702cf65`），链接冻结的场景文件和 run 记录（`data/` 和 `outputs/` 下的符号链接；只读
仅是约定，目标是可写的，所以绝不要通过它们写入），并创建空的 `logs/`。然后
在新工作区里执行（每条命令记日志到 `logs/data/<tag>_<time>.log`，失败时以非零退出）：

1. **离线测试**（合成输入，扰动、打分、加密、联合、对齐、指标、队列的已知答案和
   负对照）：

   ```bash
   bash scripts/run_cpu.sh repro_testA scripts/tests/test_offline.py --out logs/data/testA.json
   bash scripts/run_cpu.sh repro_testB scripts/tests/test_offline_b.py --out logs/data/testB.json
   ```

   预期：test A 24/24 PASS，exit 0。test B 38/39 PASS，exit 1：唯一的失败是 `t24_queue_locks_and_disk_gates`，
   它需要真实的工作区路径（在副本里它报 "unknown workspace … (not a tool/va wp2v2 workspace)"）。
   在源工作区里它最后几次运行的结果是 tool 39/39、va 38/39；在 va 上 t24 失败在获取
   主机锁的那一步，而当时 campaign 的队列 runner 正持有这把锁（`logs/data/tests/test_offline_b_*.json`）。
   test B 要运行几分钟；在 `tmux` 里启动并记日志。
2. **重建一个条件并检查它**（这里是 fr1 上的 `pose_rot` 0.107°，k = 0），放入组 `repro`：

   ```bash
   bash scripts/run_cpu.sh repro_make scripts/s03_60_make_condition.py fr1 --comp pose_rot=0.107 --k 0 --group repro
   bash scripts/run_cpu.sh repro_check scripts/s03_70_check_condition.py data/fr1_desk/repro/fr1_pose_rot_0p107deg_k0 --out logs/data/check_repro.json
   ```

   第一条打印 seed (0, 0) 对应的输入哈希；它必须等于 `fixed` run 记录的输入哈希
   （`outputs/fr1/runs/fr1_pose_rot_0p107deg_k0_fixed/a1/run_meta.json`，键 `input_hash`），而且
   新 `CONDITION_MANIFEST.json` 里的每个 sha256（`files_sha256`：条件自己的文件 `pert.npz`、`pert_stats.json`、
   `sparse_pc.ply`、`transforms.json`；`referenced_clean_files_sha256`：它用到的干净图像和深度）必须
   等于生产条件的
   （`data/fr1_desk/conditions/fr1_pose_rot_0p107deg_k0/CONDITION_MANIFEST.json`）。检查必须 exit 0。
   `blur` 类的 fr3 条件按相对工作区父文件夹的路径读取 WP1 的原始轨迹，所以请重建
   fr1 条件，或在一个单独的工作区里重建非 blur 的 fr3 条件。
3. **用冻结的打分代码从 run 文件重新给一个场景打分**。新工作区的 `outputs/` 以只读方式链接
   run 记录（`outputs/<scene>/runs/`）、校准、`rules.json`、`val_frozen.json`、被排除的尝试和
   run 列表；报告脚本只写新工作区的 `outputs/<scene>/report_val/`：

   ```bash
   bash scripts/run_cpu.sh repro_report_fr3 scripts/s04_60_report.py --scene fr3 --split val --ws "$PWD"
   for f in levels.csv onset_collapse.csv onset_collapse.md per_view.csv trajectory.csv summary.md; do
     cmp outputs/fr3/report_val/$f /mnt/public/users/va/vamr/wp2v2/outputs/fr3/report_val_frozen/$f && echo "SAME $f"
   done
   ```

   预期：每张表都与冻结的 validation 报告逐字节相同（每个单元的 onset、collapse、(b)、(c) 和票数
   在 `onset_collapse.csv` 里，每档的 q、判定和 ΔPSNR 在 `levels.csv` 里）。`scores_val.json` 只有
   一个键不同：`val_frozen_sha256` 在冻结文件里为 null（写它时 `val_frozen.json` 还不存在），重跑时则有值。
   规则：[docs/evaluation.md](docs/evaluation.md#4-criteria-and-votes)。不要用
   `--split test` 或不带 `--ws` 运行报告脚本（那样会写进源工作区）；绝不打开 `sealed/`。

## 5. 状态

- 已完成（2026-12-02 到 2026-12-05）：数据和档位（s03）、代码及离线测试和评审（s03、s04）、smoke 和
  计时（s05）、GPU campaign s06–s10（406 个计入的 run，2026-12-03 01:04:27 到 2026-12-04 13:05:52 CET）、manifest 锁定、
  打开 test 和结果（s11）、图（s12）、审计（s13：WARN，22 项中 21 项 PASS，A7 WARN = O16 的重新排队
  不是一条事先冻结的规则；见 [docs/discussion.md §4](docs/discussion.md#4-execution-facts-and-revisions)）、这些交付文档，以及一次零上下文的 CPU
  复现检查（s14）。
- tool 的 GPU 在 O16 驱动升级后需要重启才能使用（重启留给用户）；不再计划任何 GPU 工作。

## 6. 修订和勘误

| # | 日期 | 位置 | 修改 |
|---|---|---|---|
| 1 | 2026-12-04 | docs/results.md §1, docs/training.md §4 | 计数更正：计入的 run 是 406 个（va 288，tool 118），不是 campaign 报告中的 405 / 117（S11-1，O17）。 |
| 2 | 2026-12-06 | README §3–§4, docs/data.md §8 | 零上下文复现检查（s14）：发布前修正措辞（结构中列出 `tools_s*/`；`repro_s14/` 位于工作区文件夹内部；链接只读仅是约定，且能到达 `sealed/`；预期的测试数和 t24 主机锁说明；manifest 的键；`--group`）。没有任何数字改变。 |
