# WP2 Replica：在两个 Replica 场景上对 3DGS 训练输入施加四种退化，并与 WP2 v2（TUM）并列

这个工作区存放 VAMR 项目（面向机器人建图的退化感知 3DGS）的 WP2 Replica。它在两个合成的 Replica 场景（`room0`、`office0`，NICE-SLAM 渲染版，1200×680）上重跑精简的 WP2 v2 协议，看 WP2 v2 在 TUM RGB-D（fr1/desk、fr3/long_office_household）上观察到的现象，在位姿精确、深度是渲染真值、图像没有模糊和曝光变化的数据上是否仍然出现。对训练帧施加四种单一退化：位姿抖动（`pose_rot`、`pose_trans`）、运动模糊（`blur`）和曝光变化（`exposure`），强度用 fr3 的绝对档位；训练位姿固定（`fixed`），两个位姿类另有一个配对的位姿优化组（`SO3xR3`，`so3`）。运行期间一切决定只看验证视角；test 视角一直封存，直到 run 集合锁定。之后的细档一轮（计划修订 V2，决定 O16）为 `fixed` 组加了 15 个小档位，有自己的锁和 test 开封（[docs/results.md §11](docs/results.md#11-fine-round-plan-revision-v2)）。

这是对一个固定 3DGS 基线的分析研究，不是新方法：不调参、不做消融、不发明 claim，也不把 Replica 与 TUM 的差别归因到单一的 TUM 特性（两者同时在很多方面不同）。重复 k = 噪声抽样 k + 训练 seed k，与干净参照 k 配对。所有时间均为 CET。

| 项目 | 值 |
|---|---|
| 实现 | nerfstudio **v1.1.5**（commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`，未修改）`splatfacto` 默认设置，30,000 步；gsplat **1.4.0** |
| 两组 | `fixed`（camera optimizer 关闭）、`so3`（camera optimizer `SO3xR3`）；其他一律相同 |
| 场景与划分 | `room0`、`office0`：2000 帧中每 10 帧取 1 = 200 帧，每个场景 train/val/test **150 / 25 / 25** |
| 退化 | 每个场景 4 种 × 6 档（= fr3 的粗网格档位，逐元素相同）× 2 次重复；2 个位姿类有 `so3` 配对；这个粗网格协议没有加密轮。细档一轮（计划修订 V2）：4 种扰动共 15 个新的小档位，只做 `fixed` 组，每个场景 2 次重复 |
| Run | **164** 个 run（20 个干净参照、96 个 `fixed` 粗网格、48 个 `so3` 配对），全部在 va 上，全部第一次尝试成功；排除了 2 个 smoke 尝试 |
| 细档一轮的 run | **62** 个 run（60 个细档 run、2 个干净对照 run），全部在 va 上，全部第一次尝试成功；研究 run 合计 226 个 |
| 主机 | va（RTX 4090，只用 GPU 6 和 7）；tool 只用于数据（它的 GPU 不可用） |
| Conda 环境 | `nerfstudio_wp2`（WP2 v2 的环境，只读使用） |
| 我们的代码 | `scripts/`（63 个文件，当前部署清单 sha256 `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`；历史见 [docs/environment.md §4](docs/environment.md#4-code-and-its-deployment-record)） |

## 1. 主要结果速览

数字来自 [docs/results.md](docs/results.md)（验证集，除非注明都是 `fixed` 组；test 用验证阈值原样评分，大多一致，例外在那里列出）。下面把 Replica 和 v2 的数字并列；哪些 v2 现象在 Replica 上出现、哪些没有出现，在 [docs/results.md §7](docs/results.md#7-replica-vs-tum-plan-12) 中逐表写明。

- **干净基线（Q4）。** 干净验证 PSNR：room0 38.668 dB、office0 44.781 dB，v2 中 fr3 为 23.379 dB、fr1 为 22.375 dB。在最小的 `pose_rot` 档，Replica 的 ΔPSNR 为 0.415 dB（room0）和 0.200 dB（office0）；fr3 为 -0.083 dB。
- **位姿类（Q1）。** `pose_rot` 的 PSNR −1 dB 交点 (b) 在 0.0169°（room0）和 0.0238°（office0），`pose_trans` 在 0.0785 cm 和 0.106 cm；v2：fr3 0.291° / 0.746 cm，fr1 0.488° / 0.638 cm。在 fr3 的粗网格上，大多数 Replica `fixed` 格子的 (a) onset 在最小档或更低（[docs/discussion.md §2](docs/discussion.md#2-limitations)）；下面的细档一轮加了更小的档位。
- **`so3` 干净参照（Q1）。** 即使输入位姿精确，位姿优化仍会移动训练相机：优化后的 ATE 为 0.296 cm（room0）、0.146 cm（office0），对比 0.589 cm（fr3）和 0.888 cm（fr1）；`so3` − `fixed` 干净验证 PSNR 为 -6.027 dB（room0）、-3.185 dB（office0）、-1.488 dB（fr3）、-3.157 dB（fr1）。
- **模糊与曝光（Q2）。** 在名义 30 Hz 时间基准上（这是假设：Replica 没有时间戳），blur 在 0.00649 s（room0）和 0.00808 s（office0）越过 1 dB；在 fr3 和 fr1 上直到最大档都没有超过 1 dB。exposure 的交点在 0.037 EV 和 0.0354 EV，对比 0.368 EV（fr3）和 0.464 EV（fr1）。
- **深度判据（Q3）。** 在 Replica（`fixed`）上凡是观察到 (c) 的地方，它的 onset 都比 (a) onset 高，也高于 (b) 交点；Replica 的深度是网格的渲染深度。
- **细档一轮（计划修订 V2，[docs/results.md §11](docs/results.md#11-fine-round-plan-revision-v2)）。** 由用户在 2026-12-07 决定，当时已经看过粗网格的验证与 test 结果。按一条固定规则得到 15 个新档位，位于最小粗档以下和较低的粗档之间（只做 `fixed` 组，两次重复，两个场景）：60 个 run 加 2 个干净对照 run，全部第一次尝试成功。它们用原样的粗网格 calibration 和 q_low 在合并网格上评分。验证集是主结果；test 划分在这些档位选定之前已经开封，所以它的列是次要结果。在合并的验证网格上，每个 `fixed` 的 (a) 格子都有一个 onset 区间（对齐分数）：`pose_rot` (0.00308, 0.00638]°（room0）和 (0.00638, 0.0132]°（office0），`pose_trans` (0.018, 0.0372] cm 和 (0.018, 0.0769] · mixed 0.0372 cm，`blur` (0.00101, 0.00139] s 和 (0.00101, 0.00259] · mixed 0.00139, 0.0019 s（名义 30 Hz 时间基准，这是假设），`exposure` (0.00507, 0.017] · mixed 0.0093 EV 和 (0.0093, 0.017] EV。在每个 `fixed` 格子中，合并网格的 collapse 都不高于粗网格的 collapse，(c) 的深度 onset 不变。在最小的新 exposure 档 0.00276 EV，150 个训练帧中有 147–149 个与干净帧逐字节相同，所以这些 run 接近干净输入。

这些数字不说明什么、全部局限和两次计划修订：[docs/discussion.md](docs/discussion.md)。

## 2. 文档

| 文档 | 内容 |
|---|---|
| [docs/data.md](docs/data.md) | 来源、许可与引用；压缩包与完整性链（数据路线 = 计划修订 V1，已由用户于 2026-12-07 接受，决定 O15）；TUM 格式适配（深度重编码、JPEG → PNG、名义 30 Hz 时间戳）；帧、划分与哈希；归一化；初始点云；四种退化及其档位，包括细档一轮的档位（计划修订 V2）；条件的构建与检查 |
| [docs/environment.md](docs/environment.md) | va GPU 6/7、共用的环境及其锁文件（O11）、nerfstudio/gsplat 版本、每个槽位的 JIT 缓存、tool 的角色、代码部署记录 |
| [docs/training.md](docs/training.md) | 两组、seed、命令与 run 记录、s04 冒烟和计时及预算门、战役及其 run、排除的尝试、时间；细档一轮（对照门、run、时间） |
| [docs/evaluation.md](docs/evaluation.md) | 留出视角与指标、对齐/不对齐分数、calibration、判据 (a)(b)(c)、投票规则、onset/collapse、报告、test 封存与锁链、数字检查；合并网格的评分和细档一轮自己的锁链 |
| [docs/results.md](docs/results.md) | 全部结果：run 集合、锁、calibration、每个场景和划分的 onset/collapse/(b)/(c)、每档表、与 v2 并列的 T1–T6、局限、文件、图；results.md 的 §11：细档一轮（计划修订 V2） |
| [docs/discussion.md](docs/discussion.md) | 判据测的是什么、局限、修订与决定、与 WP2 v2 的关系、结果不说明什么 |

冻结计划、决定日志、审计和中文结果在项目仓库里（`wp2-replica/refine-logs/`：`EXPERIMENT_PLAN.md`、`DECISIONS.md`、`EXPERIMENT_AUDIT.md`、`EXPERIMENT_RESULTS.md`），不在这个工作区。

## 3. 工作区结构

```
wp2replica/
├── README.md              this file
├── docs/                  data, environment, training, evaluation, results, discussion; figures/; timing.json
├── scripts/               our code (deployed code set), tests/ (offline tests, negative controls, campaign simulation)
├── tools_s04/ … tools_s06/  step helpers kept outside the deployed code set (driver, env locks, exclusion, lock/open)
├── tools_s09/             repro_ws.sh: builds the reproduction folder of Section 4
├── data/<scene>/          split, views, locks, prepare.json, norm, levels, frames/, raw_tum/, conditions/<name>/
├── data/raw/Replica/      extracted sources (read-only; never synced)
├── outputs/<scene>/runs/<run_id>/a<N>/   run_meta.json, status.json, eval/, slim.ckpt, sealed/ (never read before the lock)
├── outputs/<scene>/report_{val,val_frozen,test}/   report tables
├── outputs/               calibration/, manifest/, manifest.lock.json, val_frozen.json, test_opened/, campaign/, queue/
└── logs/{env,data,train}/ environment facts and locks, data and check logs, training logs
```

小文件镜像到项目仓库（`wp2-replica/remote-mirror/va/`，不含 `sealed/`）；checkpoint、渲染图和条件图像留在 va 上。

## 4. 复现 CPU 检查

下面所有步骤都在 va 的 CPU 上运行（GPU 隐藏），放在一个**新文件夹 `repro_s09/`** 里，它作为一个独立的工作区：它位于本工作区文件夹之内，但不会写 `repro_s09/` 以外的任何东西，也从不读 `sealed/`。指向 `outputs/<scene>/runs/` 的链接也能到达各 run 的 `sealed/` 文件夹：不要打开它们。训练和评测需要 GPU，不在其中（命令见 [docs/training.md §3](docs/training.md#3-command-and-what-a-run-records)）。

```bash
ssh va
cd /mnt/public/users/va/vamr/wp2replica
bash tools_s09/repro_ws.sh /mnt/public/users/va/vamr/wp2replica/repro_s09     # copy of scripts/ + read-only links; prints READY
cd /mnt/public/users/va/vamr/wp2replica/repro_s09
```

`repro_ws.sh` 复制 `scripts/`，把副本的 sha256 清单（每个文件，排序后的 `sha256sum` 行）与当前的部署记录比较：记录链 `logs/env/code_deployed.json`（s05，清单 `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495`）→ `logs/env/s13_deploy_v2.json`（计划修订 V2 的代码，`91ccf9d6c17dafc85a0404f52ca1a824363011b9a8f5d96f3b0f9c39a3bf1ae7`）→ `logs/env/s15b/deploy_t24.json`（测试 t24，`c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`）；副本必须等于最后一个。它链接冻结的场景文件（包括每个场景原始的 `traj.txt` 和 `cam_params.json`，构建条件时会对它们求哈希）和粗网格的 run 记录，不链接 62 个细档 run（只要某个场景有细档 run，粗网格报告脚本就会拒绝运行；`data/` 和 `outputs/` 下的符号链接；只按约定只读，目标本身可写，所以绝不要通过它们写入），并建空的 `logs/`。然后在新工作区里执行（每条命令记日志到 `logs/data/<tag>_<time>.log`，失败时退出码非零；va 上写的日志里的时间是 CST = CET + 7 h）：

1. **离线测试**（合成输入、已知答案，以及扰动、适配器、打分、对齐、指标、队列的负对照）：

   ```bash
   bash scripts/run_cpu.sh repro_testA scripts/tests/test_offline.py --out logs/data/testA.json
   bash scripts/run_cpu.sh repro_testB scripts/tests/test_offline_b.py --out logs/data/testB.json
   ```

   源工作区里最近一次运行的结果是测试 A 26/26、测试 B 33/33（`logs/data/tests/test_offline_20261206_005201.json`、`logs/data/tests/test_offline_b_20261206_005511.json`）；测试 t24 改动之后（s15b），测试 B 为 33/33（`logs/data/tests/s15b_test_offline_b.json`）。在 `repro_s09/` 里测试 A 有一项预期的失败：`t26_lock_manifest_single_runlist` 通过工作区的上级目录（`<parent>/wp2v2/...`）读取 WP2 v2 的 fr3 `levels.json`，而 `repro_s09/` 的上级就是 `wp2replica/` 本身，所以找不到这个文件；测试 B 应当全部通过。其他任何失败都要连同报错信息一起报告。测试 B 要跑一到几分钟；在 `tmux` 里带日志启动它。
2. **重建一个条件并检查它**（这里是 room0 上 `pose_rot` 0.0132°，k = 0），放进 `repro` 组：

   ```bash
   bash scripts/run_cpu.sh repro_make scripts/s03_60_make_condition.py room0 --comp pose_rot=0.0132 --k 0 --group repro
   bash scripts/run_cpu.sh repro_check scripts/s03_70_check_condition.py data/room0/repro/room0_pose_rot_0p0132deg_k0 --out logs/data/check_repro.json
   ```

   第一条命令打印 seed (0, 0) 的输入哈希；它必须等于 `fixed` run 记录的输入哈希（`outputs/room0/runs/room0_pose_rot_0p0132deg_k0_fixed/a1/run_meta.json`，键 `input_hash`），并且新 `CONDITION_MANIFEST.json` 里的每个 sha256（`files_sha256`：条件自己的文件；`referenced_clean_files_sha256`：它用到的干净图像和深度）都必须等于生产条件的（`data/room0/conditions/room0_pose_rot_0p0132deg_k0/CONDITION_MANIFEST.json`）。检查必须以 0 退出。
3. **用部署的打分代码从 run 文件重新给一个场景打分。** 新工作区的 `outputs/` 只读链接了 run 记录（`outputs/<scene>/runs/`）、calibration、`rules.json`、`val_frozen.json`、排除的尝试和 run 列表；报告脚本只写新工作区的 `outputs/<scene>/report_val/`：

   ```bash
   bash scripts/run_cpu.sh repro_report_room0 scripts/s04_60_report.py --scene room0 --split val --ws "$PWD"
   for f in levels.csv onset_collapse.csv onset_collapse.md per_view.csv trajectory.csv summary.md; do
     cmp outputs/room0/report_val/$f /mnt/public/users/va/vamr/wp2replica/outputs/room0/report_val_frozen/$f && echo "SAME $f"
   done
   ```

   预期：每张表都与冻结的验证报告逐字节相同（每个格子的 onset、collapse、(b)、(c) 和票数在 `onset_collapse.csv` 中，每档的 q、判定和 ΔPSNR 在 `levels.csv` 中）。规则见 [docs/evaluation.md](docs/evaluation.md#4-criteria-and-votes)。不要用 `--split test` 或不带 `--ws` 运行报告脚本（那样会写进源工作区）；绝不要打开 `sealed/`。细档一轮的合并网格表（`outputs/<scene>/report_val_v2/`、`outputs/<scene>/report_test_v2/`）不在这个检查里；项目仓库的 `scripts/results_check.py`（检查 R11）独立地重算它们。

## 5. 状态

- 已完成（所有 GPU 工作都在 va 上）：按记录的路线准备数据（s03），代码、离线测试与审查（s03），冒烟与计时（s04），战役（164 个 run，2026-12-05 20:09:16 到 2026-12-06 18:03:52 CET），manifest 锁定、开 test 与结果（s06），图（s07），审计（s08），这些交付文档和一次零上下文的 CPU 复现检查（s09）；计划修订 V1 已由用户于 2026-12-07 接受（决定 O15）；计划修订 V2 的细档一轮（s12–s15a：规则与档位，62 个 run，2026-12-07 14:19:03 到 2026-12-07 21:15:37 CET，自己的冻结、锁和 test 开封，结果在 §11）；细档一轮的审计和 A11/A12 的复审（s15b，部分完成：见待定）。
- 待定：s15b 的审计停在复审者的额度上限：还有六条复审（V-A10 和五个范围改动的条目）没有发出；A11 在第三次复审后仍是 FAIL（之后的修改通过了检查但没有复审），需要用户决定；V-A10 在第一次复审时是 FAIL，修改已经做完。这些涉及检查脚本和措辞，都不改变任何数字。

## 6. 修订与勘误

| # | 日期 | 位置 | 改动 |
|---|---|---|---|
| 1 | 2026-12-06 | docs/data.md §2、docs/discussion.md §3 | 数据路线（tool 的压缩包副本、中转的源文件、va 重新准备）在任何训练之前取代了冻结计划中 va 自己的下载：计划修订 V1，在审计之后才记录（O13）；已由用户于 2026-12-07 接受（决定 O15）。没有改动任何数字。 |
| 2 | 2026-12-07 | README §4、`tools_s09/repro_ws.sh`、docs/evaluation.md §4–§5、docs/discussion.md §3 | 零上下文复现检查（s09）：构建条件需要原始的 `traj.txt` 和 `cam_params.json`（辅助脚本现在链接它们；检查时是手动加的两个链接）；解释了 `repro_s09/` 中测试 A 的预期 t26 失败；写明了测试 B 的耗时和日志的 CST 时间戳；(b) 在每档各次重复的平均实测强度上插值；冻结的 `val_frozen_sha256` 为 null。没有改动任何数字。 |
| 3 | 2026-12-07 | docs/results.md §11、docs/data.md §9、docs/training.md §7、docs/evaluation.md §8、docs/discussion.md §2–§3 | 计划修订 V2（决定 O16），在看过粗网格的验证与 test 结果之后决定：按固定规则做一轮小档位的细档，只做 `fixed` 组（62 个 run），用粗网格的 calibration 和 q_low 在合并网格上评分；有自己的冻结、锁和 test 开封；test 是次要结果。结果的粗网格各节不变。 |
| 4 | 2026-12-08 | README §4、`tools_s09/repro_ws.sh`、docs/environment.md §4 | 复现辅助脚本把代码副本与当前的部署记录比较（V2 代码，然后是 s15b 对测试 t24 的改动），并且只链接粗网格的 run 文件夹；"no densify round"（没有加密轮）的措辞现在写明"在粗网格协议中"；V1 标为已接受。没有改动任何数字。 |
