# 环境：主机、软件、JIT 缓存和基础设施事件

各 run 运行在什么上。所有文档的索引：[../README.md](../README.md)；训练如何使用这个环境：
[training.md](training.md)。所有时间均为 CET（va 自己的日志打印 CST = CET + 7 h）。

## 1. 两台主机

| | tool | va |
|---|---|---|
| 工作区 | `/home/ryan/ws/vamr/wp2v2` | `/mnt/public/users/va/vamr/wp2v2`（网络文件系统） |
| 记录中的主机名 | `forge` | `is-ddbfr7aczqedftb7-devmachine-0` |
| 使用的 GPU | 1× NVIDIA GeForce RTX 4060 Ti 16 GB（`tool_gpu0`） | NVIDIA GeForce RTX 4090 24 GB，**只用物理 GPU 6 和 7**（`va_gpu6`、`va_gpu7`） |
| 驱动（每个 run 都有记录） | 580.178.04 | 550.127.08 |
| 共享情况 | 自己的机器；其他子实验用同一块 GPU，一次一个作业 | 共享机器，其他 GPU 和 CPU 上有其他用户的作业 |
| 计入的 run（最终尝试） | 118 | 288（GPU 6 上 145 个，GPU 7 上 143 个） |

va 规则：`CUDA_VISIBLE_DEVICES=6` 或 `=7` 在 `conda activate` **之前**设置（env 的激活守卫把
可见设备映射为 `cuda:0`，并把其他任何取值替换为 `6,7`）。`nvidia-smi` 忽略 `CUDA_VISIBLE_DEVICES`，所以
显存采样器按物理编号查询（`nvidia-smi -i 6` / `-i 7`）；每个 run 记录主机、`CUDA_VISIBLE_DEVICES`、
物理 GPU 编号和 UUID，其运行后检查 `vram_sampled_physical_gpu` 确认只采样了该编号。va 上的 GPU 0–5 从未使用。

## 2. 软件（两台主机上相同）

| 项目 | 取值 |
|---|---|
| Conda env | `nerfstudio_wp2`（tool 上是试点的 env，克隆自 `nerfstudio`；va 上于 2026-12-02 构建，并对齐到 tool 的 lock 文件） |
| Python 包 | torch 2.1.2+cu118（env 内的 CUDA 11.8）、nerfstudio 1.1.5、gsplat 1.4.0、torchmetrics 1.5.2、pytorch-msssim 1.0.0、numpy 1.24.4、opencv 5.1.0、Pillow 10.4.0 |
| nerfstudio | 可编辑安装，commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`（tag v1.1.5），未修改：每个 run 前后 `git status --porcelain` = 0 行（run 记录 `nerfstudio_git_before` / `post.nerfstudio_git_after`） |
| gsplat | 1.4.0，CUDA kernel 为 sm_89 JIT 编译（第 3 节） |
| Env lock | `logs/env/s00_lock_nerfstudio_wp2_{conda_explicit,conda_list,pip_freeze}_<host>.txt`；2026-12-02 比较：两台主机上 pip freeze（路径归一化后）IDENTICAL，conda 包（文件名 + md5）与 tool 的试点 lock IDENTICAL；两台主机的 pip-freeze sha256 都是 `e4b73a31d7bc331a2c0ab49f5f3a5ad1779b03b75786c4a6d3fe1346afb74d58`，每个 run 还会重新哈希当时的 pip freeze（`pip_freeze_live_sha256`） |
| LPIPS 权重 | AlexNet 权重（torchmetrics）sha256 `df73285e35b22355a2df87cdb6b70b343713b667eddbda73e1977e0c860835c0`，两台主机上是同样的文件（`logs/env/s05_lpips_weights.json`） |
| 我们的代码 | `scripts/`（53 个文件），两台主机上逐字节相同；最后一次部署的列表 sha256 `5091f7ad1a2874d5238cff1b74432733f0cd94cd2dfa1a4eefd445772702cf65`（`logs/env/code_deployed.json`）。调度和记录传输代码在 campaign 期间有改动（S05-1b … S05-9，每次都只在队列清空时复制，并在两台主机上核对 sha256，[training.md §4](training.md#4-the-campaign)）；每个 run 记录它所用每个脚本的 sha256（`run_meta.json` `scripts_sha256`） |

这个子实验没有做任何系统级改动：没有 apt、驱动、`/usr/local` 或系统 CUDA 的改动，没有
修改 nerfstudio、gsplat 或任何 env（根规则）。第 5 节描述 tool 上一次不是由我们操作引起的驱动变更。

## 3. JIT 缓存（每个 GPU 槽位一个）

env 把 `TORCH_EXTENSIONS_DIR` 设为试点的缓存（对我们只读）。因此训练包装脚本在 `conda activate` 之后、Python 启动之前
导出 `TORCH_EXTENSIONS_DIR=<workspace>/.torch_extensions/<slot>`，不改动 env。每个槽位在 s05 中冷编译一次（时间与 run 时间分开报告）；每个 run 都检查
缓存命中（日志里没有编译，`gsplat_cuda.so` sha256 = 该槽位的记录）：

| 槽位 | `gsplat_cuda.so` sha256 | 冷编译（s） |
|---|---|---|
| `tool_gpu0` | `0113797a5c33897cb3fd10efe86362d69d2ef353a659629c9b83e19e390561cc` | 432.5 |
| `va_gpu6` | `9c064178e12ea85f8fc0f97365b80be5ec77ef1e222ac9efddd744d0e15dbd20` | 433.5 |
| `va_gpu7` | `1847586fc520a2d6a9376b36dc6c11609d08f1b88bf76f580e9a570b90640a8e` | 342.3 |

记录：`logs/env/jit_<slot>.json`。分开的缓存使 va 的两块 GPU 不会互相删除对方的构建锁，也使
试点的文件夹保持不动。

## 4. va 上的线程设置和输出位置（决定 O14）

va 是共享的。campaign 期间有些 va run 比其他 run 慢很多；一次只读诊断（O11，项目
仓库 `refine-logs/orchestration/s05_va_slowness.md`）发现 GPU 每步时间不变，多出的时间在一个
受 CPU 限制的单线程循环和网络文件系统上的日志写入，且与其他用户造成的主机高负载同时出现。
该决定（O14，以 S05-9 实施）只改动环境和路径，从不改动训练设置：

- 每个 va run 设 `OMP_NUM_THREADS = MKL_NUM_THREADS = OPENBLAS_NUM_THREADS = 8`，由两对并发 va
  run 的 A/B 决定（`va_gpu6` 上限制，`va_gpu7` 上不限制；因为它持平或更快而保留），从
  2026-12-03 13:50 CET 起在两个 va 槽位上启用（`outputs/campaign/run_env_va.json`；A/B 记录 `logs/env/run_env_va_ab_20261203_1314CET.json`）。
- 训练期间 nerfstudio 的输出树放在节点本地磁盘（`/tmp/wp2v2_ns`），训练结束后立即由
  它自己的 stage 恢复到 run 文件夹（只涉及路径；`config.yml` 保留 run 文件夹的路径）。
- 每个 run 的 `run_meta.json`（`env`）记录它运行时的设置。在 288 个计入的 va run 中，
  209 个使用线程上限 8，79 个没有（改动之前的 run，以及 A/B 中
  不限制的那一半）；212 个使用节点本地输出。tool run 从未设线程
  上限。

对代价数字的影响：va 的墙钟时间取决于其他租户的负载，所以代价按主机报告，
不是性能指标（[results.md §8](results.md#8-cost-per-host-not-a-performance-measure)）。

## 5. tool 驱动事件（决定 O16）

2026-12-04 06:49:39 到 06:51:01 CET 之间，tool 上操作系统的 `unattended-upgrade` 把 NVIDIA
用户态库从 580.178.04 升级到 580.196.07，而内核模块仍是 580.178.04（"Driver/library
version mismatch"）；tool 的 GPU 在重启前无法使用，重启留给用户。当时在 tool 上的 run
（`fr3_pose_trans_0p0372cm_k2_fixed`）丢失了它的评测（尝试 1）和下一次尝试的前置 stage（尝试 2）：两次
尝试都被排除（文件保留），该 run 在 va 上作为尝试 3 以相同的 seed 和输入重做。结果中用到的其他每一次
tool 尝试都在 06:49:39 CET 之前结束（最后一次是 `fr3_pose_rot_0p0563deg_k2_fixed`，
06:40:41 CET），所以 tool run 记录的驱动（580.178.04）对它们全部有效。tool 之后不再接
run；我们没有重启或重新配置 tool 上的任何东西。

## 6. 其他主机事实

- 跨主机数据确定性（s05）：在两台主机上生成的同一批代表性条件逐字节相同
  （2542 个文件，判定 IDENTICAL），所以每台主机各自构建自己的条件。
- 跨主机训练检查（计划 §8.2）：tool 在每个场景上的 5 个 `fixed` 干净参照，用 va 的校准打分，
  在两个场景上都通过（`outputs/crosshost_fr1.json`、`outputs/crosshost_fr3.json`）；只有通过之后 tool 才接
  该场景的研究 run。tool 从未运行 `so3` run，也没有运行 `so3` run 的 `fixed` 配对。
- 传输：tool 通过 ssh 直接连到 va；每个 run 的记录从 tool 推送到 va（只有小文件）；tool run 的大文件
  （渲染图、`poses.npz`、训练日志）留在 tool 上（[discussion.md §4](discussion.md#4-execution-facts-and-revisions)）。
