# 环境：主机、软件、JIT 缓存与部署记录

run 在哪里运行、用了哪些软件。全部文档的索引：[../README.md](../README.md)；训练：[training.md](training.md)。所有时间均为 CET。

## 1. 主机

| 主机 | 角色 | GPU |
|---|---|---|
| va | 每一个训练和评测 run、run 用到的全部数据产物、报告 | NVIDIA GeForce RTX 4090 24 GB，驱动 550.127.08；**只用 GPU 6 和 7**（其他 GPU 属于其他用户，从未使用） |
| tool | 压缩包的下载与解压、s01 数据事实、第一次准备（数据路线，[data.md §2](data.md#2-archive-and-integrity-chain-plan-revision-v1-accepted-by-the-user)） | 它的 GPU 自 2026-12-04 起不可用（WP2 v2 决定 O16；是否重启由用户决定）；没有任何 run 用过它 |

在 va 上，每个 GPU 进程都在激活环境**之前**设好 `CUDA_VISIBLE_DEVICES=6` 或 `=7` 再启动，每块 GPU 同一时间只跑一个任务；显存按物理编号采样（`nvidia-smi -i 6` / `-i 7`）。工作区：`/mnt/public/users/va/vamr/wp2replica`（与其他用户共用的网络文件系统）。

## 2. 软件

| 组件 | 版本 |
|---|---|
| nerfstudio | v1.1.5，commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`，editable 安装，未修改（`git status --porcelain` 行数：0，每个 run 前后都检查） |
| gsplat | 1.4.0（JIT 编译的 CUDA 扩展） |
| torch | 2.1.2+cu118 |
| Conda 环境 | `nerfstudio_wp2`，即 WP2 v2 的环境，**只读使用**（从未修改） |

环境锁文件（决定 O11、S04-3）：wp2-replica 自己的准备步骤没有写出 run 包装脚本要检查的环境锁文件，所以最初两次 smoke 尝试在训练之前就被拒绝（没有使用 GPU）。随后在激活的环境里用 WP2 v2 的命令写出三个锁文件（`logs/env/s00_lock_nerfstudio_wp2_{conda_explicit,conda_list,pip_freeze}_va.txt`），它们与 WP2 v2 的锁文件逐字节相同。每个 run 都记录这些锁文件和一次实时 `pip freeze` 的 sha256（`run_meta.json`）；没有锁文件时 run 包装脚本拒绝运行。

## 3. JIT 缓存（每个 GPU 槽位一份）

gsplat 在第一次 import 时编译它的 CUDA 扩展。每个槽位在工作区下有自己的缓存（`.torch_extensions/va_gpu6`、`.torch_extensions/va_gpu7`），从不用 WP2 v2 或 pilot 的缓存。两份缓存都在第一个 run 之前编译了一次（`scripts/s04_15_jit_warm.sh`）；编译时间与 run 时间分开报告：

| 槽位 | 冷编译（s） | 扩展 `.so` 的 sha256（前缀） |
|---|---|---|
| `va_gpu6` | 317.8 | `acd682b36c66` |
| `va_gpu7` | 317.8 | `13fc62922a59` |

每个 run 都记录所在槽位的 JIT 记录，并要求命中缓存（run 期间不编译）。

## 4. 代码及其部署记录

我们的代码是 `scripts/`（57 个文件）：审查过的 WP2 v2 脚本的副本（在计划的复用规则允许的地方保持不变），加上为 Replica 适配器、检查和档位新写的代码；相对 v2 副本的每处改动都经过审查。战役开始之前，`logs/env/code_deployed.json` 记录了部署清单（sha256 `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495`，57 个文件；决定 S05-1，只在每个文件都等于核对过的部署清单之后才写出）。战役的代码守卫在每个槽位领取 run 之前都把当前的 `scripts/` 与它比较。粗网格研究每一步前后的守卫快照（`logs/env/s04_guard_*`）都显示同一个摘要，直到 `logs/env/s04_guard_after_s07_is-ddbfr7aczqedftb7-devmachine-0_20261207_025207.log`，摘要为 `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495`，没有 gsplat 进程。

之后还有两次部署，每次都记录了部署前后的代码清单：计划修订 V2 的代码（`logs/env/s13_deploy_v2.json`：改了 6 个文件、新增 6 个，共 63 个文件，清单 `91ccf9d6c17dafc85a0404f52ca1a824363011b9a8f5d96f3b0f9c39a3bf1ae7`），在细档一轮之前部署；以及 s15b 对离线测试 t24 的改动（`logs/env/s15b/deploy_t24.json`：`scripts/tests/test_offline_b.py`，清单 `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`；这是测试文件，没有 run 用到它）。最新的守卫 `logs/env/s04_guard_after_s15b_is-ddbfr7aczqedftb7-devmachine-0_20261208_181852.log` 的摘要为 `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`（63 个文件）。

## 5. tool 的角色

tool 保存核对过的压缩包及其解压结果（只读，从不同步），运行了 s01 数据事实和帧的第一次准备。tool 上没有运行任何训练、评测或打分，结果也不依赖 tool 的 GPU。
