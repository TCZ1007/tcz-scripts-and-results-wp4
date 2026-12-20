# 环境搭建：在 RTX 4060 Ti 16GB 上运行官方 3D Gaussian Splatting

状态：本次复现的最终版（Phase 1，2026-11-15；Phase 2 补充于 2026-11-15 18:33，见 3.2 节；2026-11-16 加入链接）。环境 spec hash：`e175637c`（当前值；计算方法见 3.1 节）。Phase 1 的 spec hash 是 `ee8fb151`，加入 tensorboard 和 six 之后被取代（见 3.2 节）。

本文说明如何在我们的主机上从零搭建一个能运行 **官方** 3DGS 实现（[graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting)，commit `54c035f`）的环境，并记录我们的流程和官方 README 的每一处差异，以及迫使每处差异出现的那次失败。

属于复现文档的一部分：总览见 [../README.md](../README.md)；下一步见 [training.md](training.md)；所有偏离官方的地方汇总在 [discussion.md §1](discussion.md#1-what-differs-from-the-official-setup) 的一张表里。

## 1. 主机

| 项目 | 值 |
|---|---|
| Host | `tool`（hostname `forge`，user `ryan`） |
| OS | Ubuntu 22.04.5 LTS，kernel 6.8 |
| GPU | 1x NVIDIA GeForce RTX 4060 Ti 16 GB，compute capability 8.9（sm_89，Ada） |
| Driver | 580.178.04（最高支持 CUDA runtime 13.0） |
| 系统 CUDA SDK | **无**（系统里没有 `nvcc`，`/usr/local/cuda` 下也没有内容） |
| GCC | 11.4.0（系统自带） |
| Conda | Miniforge3，位于 `~/miniforge3` |
| CPU / RAM | AMD Ryzen 7 5800X（16 线程）/ 31 GiB |

完整快照：`logs/env/00_host_snapshot.txt`。

## 2. 快速开始（从零开始）

前提：官方仓库已经 **连同 submodule 一起** clone 到工作区路径下。所有路径都写死在脚本里（`WS=/home/ryan/ws/vamr/3dgs`）。要换位置，需要改 `scripts/01_setup_env.sh` 里的 `WS` 和 `scripts/02_kernel_witness.py` 里的 `REPO`。

在 **还没有** clone 的主机上：

```bash
mkdir -p /home/ryan/ws/vamr/3dgs && cd /home/ryan/ws/vamr/3dgs
git clone --recursive https://github.com/graphdeco-inria/gaussian-splatting
git -C gaussian-splatting checkout 54c035f          # leaves a detached HEAD; that is expected
git -C gaussian-splatting submodule update --init --recursive
```

如果 clone **已经存在**（比如在 `tool` 上），不要重新 clone，也不要 checkout，只确认 commit 即可；脚本自己也会检查：

```bash
git -C /home/ryan/ws/vamr/3dgs/gaussian-splatting rev-parse --short HEAD   # must print 54c035f
```

然后搭建环境。conda 和 pip 包都已经缓存时，大约需要 3 min，几乎全部时间花在编译三个 CUDA extension 上。在新主机上第一次搭建还要下载 conda 包（官方那一套大约 2 GB；这台主机已有缓存，所以这部分时间没有测）。

```bash
cd /home/ryan/ws/vamr/3dgs
scripts/01_setup_env.sh                       # creates/updates conda env "gaussian_splatting"
scripts/01_setup_env.sh my_env_name           # same, with another env name
```

`FORCE=1` 会 **删除** 指定的 env 并重建。如果不写名字，删掉的就是主 env `gaussian_splatting`，`logs/env/` 里它的 lock 文件也会被覆盖。所以一定要显式写上 env 名：

```bash
FORCE=1 scripts/01_setup_env.sh my_env_name   # delete my_env_name and rebuild it from zero
```

脚本把完整日志写到 `logs/env/setup_<env>_<timestamp>.log`。只有所有验证步骤都通过时才算成功（见第 5 节）；成功运行的最后几行类似：

```
WITNESS ALL OK
official entrypoints: train.py / render.py / metrics.py --help OK
VERSIONS python=3.7.13 torch=1.12.1 torch_cuda=11.6 nvcc=11.6 gcc=11.4.0 driver=580.178.04
=== <timestamp> DONE env=<env> log=<log path>
```

使用这个环境：

```bash
source ~/miniforge3/etc/profile.d/conda.sh
conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
python train.py --help
```

所有步骤都在用户级完成：不用 `sudo`，不用 `apt`，不改 driver，不往 `/usr/local` 或 `/etc` 写任何东西。脚本会写入的内容：
- conda env，位于 `~/miniforge3/envs/`；
- conda 和 pip 的缓存（`~/miniforge3/pkgs`、`~/.cache/pip`）；
- 官方仓库目录内的编译产物（`submodules/*/build`、`*.egg-info`）；
- `logs/env/` 下的日志和 lock 文件；
- 仓库目录里的 `__pycache__/` 文件夹（被 git 忽略），在运行官方入口脚本和 witness 时生成；
- pip 的临时编译目录，以及 conda 自己的记录文件。

它用系统的 GCC 11.4（`/usr/bin/gcc`）作为 nvcc 的 host compiler，只读使用。

**许可说明：** 安装 NVIDIA 的 `cuda-*` conda 包（FIX-2）意味着接受 [CUDA Toolkit EULA](https://docs.nvidia.com/cuda/eula/index.html)。conda 在 `conda env create` 时会打印这条提示，但不会要求确认，所以运行脚本即视为接受 EULA。官方 README 默认的系统级 CUDA SDK 安装同样受这份 EULA 约束。

## 3. 脚本做了什么

| 步骤 | 命令（脚本内部） | 文件 |
|---|---|---|
| 0. Sanity | 检查仓库位于 `54c035f`、submodule 齐全、tracked 文件没有本地修改 | — |
| 1. Conda 阶段 | `conda env create -n <env> -f scripts/env/environment.tool.yml`（env 已存在时跳过，除非 `FORCE=1`） | `scripts/env/environment.tool.yml` |
| 2. Pip 阶段 | 在仓库根目录：删除 `submodules/*/build` 和 `*.egg-info`，然后 `python -m pip install -U -r scripts/env/pip_official.txt --exists-action=b` | `scripts/env/pip_official.txt` |
| 2b. Pip 阶段 2（2026-11-15 加入，见 3.2 节） | `python -m pip install -r scripts/env/pip_extra_d1.txt`（`tensorboard==2.11.2`、`six==1.16.0`） | `scripts/env/pip_extra_d1.txt` |
| 3. 验证 | tier-1 import（3.2 节之后还包括 `torch.utils.tensorboard.SummaryWriter` 和 `tensorboard`）、tier-2 kernel witness（`scripts/02_kernel_witness.py`）、`train.py`、`render.py`、`metrics.py` 的 `--help` | — |
| 4. Lock 文件 | `conda list --explicit`、`pip freeze` | `logs/env/lock_<env>_conda_explicit.txt`、`logs/env/lock_<env>_pip_freeze.txt` |

`scripts/env/environment.tool.yml` 就是官方的 `environment.yml`，只有这些改动：
- 一段说明差异的注释开头；
- FIX-1 加了一行（`mkl`），FIX-2 加了三行（`cuda-nvcc`、`cuda-cudart-dev`、`cuda-cccl`）；
- 没有 `pip:` 部分。

它保留了 `name: gaussian_splatting`；脚本用 `-n <env>` 覆盖这个名字。`scripts/env/pip_official.txt` 就是官方的 `pip:` 部分，原样未改。第 2 步运行它时使用的参数，和 `conda env create` 自己处理 `pip:` 部分时用的参数相同，所以 pip 的行为和官方安装一致。官方的 `environment.yml` 文件没有被修改。

第 0 步的 commit 检查比较的是 7 位短 hash。修改检查只在主仓库里运行。如果某个 submodule 里的 tracked 文件被改了，检查依然会失败，因为主仓库会把那个 submodule 条目报告为 modified。`setup.py` 只在三个 CUDA submodule 里检查；`SIBR_viewers`（viewer，这里不编译）和光栅化器里的 `glm` 不检查。

### 3.1 环境 spec 和 hash

按照 ARIS compute-env contract，环境另外用 `scripts/env/env-spec.json` 做了声明式描述：conda 依赖、pip 阶段、smoke test。`environment.tool.yml` 和 `pip_official.txt` 是照着这份 spec 手写出来的。安装脚本 **读取** 它们，而不是生成它们。改其中一个时，也要同步更新 spec。

spec hash 不是文件字节的 hash。它是把 spec 重新序列化成规范 JSON（key 排序、无空白）后，取 SHA-256 的前 8 个十六进制字符，所以格式上的改动不会改变它。它保存在 `scripts/env/env-spec.hash`：

```bash
cd /home/ryan/ws/vamr/3dgs/scripts/env
python3 -c 'import sys,json,hashlib; s=json.dumps(json.load(open(sys.argv[1])),sort_keys=True,separators=(",",":")); print(hashlib.sha256(s.encode()).hexdigest()[:8])' env-spec.json
# -> e175637c   (current spec; the Phase-1 spec printed ee8fb151, see Section 3.2)
```

如果打印出的 hash 和本文以及 ledger 里的不同，说明 spec 变了，env 必须重建并重新验证。

### 3.2 Phase 2 补充：tensorboard 和 six（2026-11-15，hash `ee8fb151` → `e175637c`）

原因：官方 `train.py` 只有在能 import TensorBoard 时（`TENSORBOARD_FOUND`）才会写 loss / PSNR / `total_points` / `iter_time` 曲线；Phase 1 的 env 里没有 tensorboard，所以没有记录任何曲线。这对应实验计划里的决定 D1 = (b)。没有修改任何官方代码。

改了什么（由 `scripts/env/patch_env_d1.py` 完成）：
- 新文件 `scripts/env/pip_extra_d1.txt`：`tensorboard==2.11.2`（锁定版本；只验证了它能在这个 Python 3.7.13 env 里安装和运行，见下方日志）和 `six==1.16.0`（torch 1.12 的 `SummaryWriter` 会 import `six`；缺了它 import 就会失败，`train.py` 会悄悄设成 `TENSORBOARD_FOUND=False`）；
- `scripts/01_setup_env.sh`：在官方 pip 阶段之后运行 `python -m pip install -r scripts/env/pip_extra_d1.txt`（上表中的 2b 步），tier-1 import 检查也加上 `torch.utils.tensorboard.SummaryWriter` 和 `tensorboard`；
- `scripts/env/env-spec.json`：`pip_phases` 里多了第二项，smoke import 名单多了两个，并加上 `rendered_files.pip_phases` 的说明。正是这些改动让 hash 变成 `e175637c`（`scripts/env/env-spec.hash`）。

在已有 env 上的应用顺序（2026-11-15）：
1. `logs/env/lock_gaussian_splatting_pip_freeze_pre_tb.txt`（18:32）：改动前 env 的 pip lock。
2. 手动安装，日志 `logs/env/09_install_tensorboard.log`（18:33）：`pip install tensorboard==2.11.2`；随后 import `SummaryWriter` 失败，报 `ModuleNotFoundError: No module named 'six'`；`pip install six==1.16.0`；import 检查打印出 `TB OK 2.11.2 1.16.0`、`TENSORBOARD_FOUND= True` 和 `WITNESS ALL OK`。
3. 用 `FORCE=0` 重新运行打过补丁的 `scripts/01_setup_env.sh gaussian_splatting`，确认脚本能复现这个 env：conda env 保留，pip 阶段重新运行，pip 报告 tensorboard 和 six 为 "Requirement already satisfied"（这次运行 *没有* 安装它们）。kernel witness 输出 `WITNESS ALL OK`；写入了新的 lock 文件。日志：`logs/env/setup_gaussian_splatting_20261115_183328.log`。

ledger（保存在 Mac 上的 `.aris/compute/tool.md`）把 `gaussian_splatting@e175637c` 标为当前版本，`@ee8fb151` 标为已被取代。所有训练运行（M0、E0、E0b）都用的是 `e175637c`；它们的 `run_meta.json` 里有记录。

第 8 节描述的几轮验证是在 Phase 1 的 spec（`ee8fb151`）上做的；加入这次补充之后没有重复。

## 4. 和官方安装的差异，以及原因

官方 README 的安装命令是：

```bash
conda env create --file environment.yml
conda activate gaussian_splatting
```

并说明它 "assumes that you have CUDA SDK 11 installed"（假设已安装 CUDA SDK 11）。我们先原样运行这条命令，不做任何预防性修改，然后一次只修一个问题。

### Issue 1：PyTorch 无法 import，`undefined symbol: iJIT_NotifyEvent`

- **日志：** `logs/env/02_official_conda_env_create.log`（官方命令，原样运行）。
- **报错**（pip 运行第一个 submodule 的 `setup.py` 时，该脚本会 import torch）：
  ```
  ImportError: .../envs/gaussian_splatting/lib/python3.7/site-packages/torch/lib/libtorch_cpu.so:
  undefined symbol: iJIT_NotifyEvent
  ...
  CondaEnvException: Pip failed
  ```
- **原因：** `environment.yml` 没有锁定 `mkl`。现在 solver 会选到 `mkl 2025.0.0`（defaults channel）。MKL 2024.1 及之后的版本不再导出 `iJIT_*` 符号，而 PyTorch ≤ 2.2 的 conda 包（这里是 1.12.1，`py3.7_cuda11.6_cudnn8.3.2_0`）链接时依赖这些符号。所以在新解析出的环境里 `import torch` 会失败。这是 yml 写成之后包索引发生了变化导致的，和我们的硬件无关。
- **修复（FIX-1）：** 锁定 `mkl=2024.0`（解析为 conda-forge 的 `mkl 2024.0.0`）。验证见 `logs/env/03_fix_mkl_pin.log`：`torch 1.12.1 cuda 11.6 avail True`。
- **和官方的差异：** 多一个 conda 依赖 `mkl=2024.0`。

### Issue 2：submodule 无法编译，`CUDA_HOME environment variable is not set`

- **日志：** `logs/env/04_pip_submodules_after_mkl.log`（FIX-1 之后重新运行官方 pip 阶段）。
- **报错：**
  ```
  File ".../submodules/diff-gaussian-rasterization/setup.py", line 29, in <module>
  ...
  OSError: CUDA_HOME environment variable is not set. Please set it to your CUDA install root.
  ```
- **原因：** 官方安装需要系统里装有 CUDA SDK（编译器 `nvcc` 加头文件）。conda 的 `cudatoolkit=11.6` 包只带 runtime 库，而这台主机没有系统级 CUDA SDK。
- **修复（FIX-2）：** 从 NVIDIA 的 conda label 把用户级的 CUDA 11.6 编译器和头文件 **装进 conda env**，版本和 PyTorch 的 CUDA 11.6 完全一致：`nvidia/label/cuda-11.6.2::cuda-nvcc=11.6.124`、`cuda-cudart-dev=11.6.55`、`cuda-cccl=11.6.55`（`cuda-cccl` 提供 `cub`/`thrust`，光栅化器和 simple-knn 会用到）。`nvcc` 装在 `$CONDA_PREFIX/bin`，所以 `conda activate` 之后 PyTorch 能通过 `PATH` 找到它，不需要导出 `CUDA_HOME`。验证见 `logs/env/05_install_nvcc_11.6.log` 和 `logs/env/06_pip_submodules_after_nvcc116.log`（`Successfully built diff_gaussian_rasterization simple_knn fused_ssim`）。
- **和官方的差异：** CUDA SDK 来自 conda（装在 env 内部），而不是系统级安装。版本（11.6）和 PyTorch 的 CUDA runtime 相同，这正是 README 的要求。

### Note：sm_89（Ada）配 CUDA 11.6，没有报错，原因如下

我们原本预计 CUDA 11.6 的 `nvcc` 会因为不支持 sm_89 而失败，结果没有。PyTorch 1.12.1（`torch.utils.cpp_extension._get_cuda_arch_flags`）在 `TORCH_CUDA_ARCH_LIST` 没设置时，会把 GPU 的 capability（8.9）截到它自身二进制支持的最高架构（8.6），并用下面的参数编译 extension：

```
-gencode=arch=compute_86,code=sm_86  -gencode=arch=compute_86,code=compute_86
```

sm_86 的二进制可以在 sm_89 上运行（major version 同为 8，二进制兼容）。PyTorch 1.12.1 本身也只带到 `sm_86`。所以 PyTorch 和 extension 都是在 Ada GPU 上跑 sm_86 代码，tier-2 witness 也能通过。上面的参数是在最终 env 里调用 PyTorch 自己的函数得到的。pip 的编译日志不够详细，看不到这些参数。记录：`logs/env/08_extension_arch_flags.log`。复现方法：`python -c "from torch.utils.cpp_extension import _get_cuda_arch_flags as f; print(f())"`。不需要任何改动。我们没有设置 `TORCH_CUDA_ARCH_LIST`。一个后果是：没有任何 kernel 是为 sm_89 原生编译的。和其他配置做性能对比时要记住这一点。

### Issue 3："全新"编译悄悄复用了旧的 object 文件

- **日志：** `logs/env/setup_gs_script_test_20261115_162725.log`（pip 阶段只用了 7 s，而真正编译大约要 2.5 min）。
- **原因：** submodule 是用 setuptools *在源码目录里* 编译的（`submodules/<name>/build/`、`submodules/<name>/*.egg-info`）。之后在另一个 env 里编译时，如果这些 object 文件看起来是最新的，就会被直接复用，所以新 env 实际上并没有从源码编译。
- **修复：** 在 pip 阶段之前，`scripts/01_setup_env.sh` 删除这些生成的目录。它们是编译产物，不是官方代码。验证见 `logs/env/setup_gs_script_test_20261115_162846.log`（wheel 编译用了大约 2.5 min）。
- **和官方的差异：** 行为上没有差异。官方流程是在全新的 clone 里只编译一次，那时这些目录还不存在。

### 对官方代码的修改

**没有。** 官方仓库及其 submodule 里没有任何 tracked 文件被修改。如果仓库里的 tracked 文件有本地修改，脚本会拒绝运行（`git status --porcelain --untracked-files=no`）。

注意：编译之后，在仓库里运行 `git status` 会报告 `modified:   submodules/simple-knn (untracked content)`（用 `--porcelain` 时显示为 ` M submodules/simple-knn`）。这 **不是** 代码修改。`diff-gaussian-rasterization` 和 `fused-ssim` 有覆盖 `build/` 和 `*.egg-info` 的 `.gitignore`，`simple-knn` 却没有。所以它的编译产物会显示为 untracked content，git 就把这个 submodule 标成 modified。确认没有 tracked 文件被改动的方法：

```bash
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
git status --porcelain --untracked-files=no                 # empty
git submodule foreach --quiet 'git status --porcelain --untracked-files=no'   # empty
```

## 5. 验证

三级验证遵循 ARIS compute-env contract：

1. **Import**：`torch, torchvision, torchaudio, numpy, cv2, plyfile, tqdm, joblib, diff_gaussian_rasterization, simple_knn._C, fused_ssim`。
2. **GPU kernel witness**：`scripts/02_kernel_witness.py`（固定 seed）在 GPU 上让每个编译好的 extension 跑一次 forward 和一次 backward：
   - `simple_knn._C.distCUDA2`，输入 1000 个随机点；
   - `diff_gaussian_rasterization` 渲染 2000 个 Gaussian（SH degree 3），分辨率 160x128，分别用 `antialiasing=False` 和 `True`，然后对图像和深度做 `backward()`；
   - `fused_ssim` 在一对 64x64 图像上做 forward 和 backward。

   每一步都检查输出非空、有限，并且梯度不为零。这台主机上的预期输出（固定 seed 下数值是确定的）：
   ```
   INFO torch 1.12.1 cuda 11.6 device NVIDIA GeForce RTX 4060 Ti cap (8, 9) arch_list ['sm_37', 'sm_50', 'sm_60', 'sm_61', 'sm_70', 'sm_75', 'sm_80', 'sm_86', 'compute_37']
   WITNESS simple_knn distCUDA2 shape=(1000,) mean=0.006192
   WITNESS diff_gaussian_rasterization aa=False img=(3, 128, 160) depth=(1, 128, 160) visible=2000 img_mean=0.103319 grad_abs_sum=5.680637
   WITNESS diff_gaussian_rasterization aa=True img=(3, 128, 160) depth=(1, 128, 160) visible=2000 img_mean=0.090018 grad_abs_sum=6.260043
   WITNESS fused_ssim ssim=0.986308 grad_abs_sum=0.447704
   WITNESS ALL OK
   ```
   手动运行：
   ```bash
   source ~/miniforge3/etc/profile.d/conda.sh   # needed in non-interactive shells such as ssh
   conda activate gaussian_splatting
   python /home/ryan/ws/vamr/3dgs/scripts/02_kernel_witness.py
   ```
3. **Fresh-agent 复现**：一个没有任何先前上下文的 agent 用一个新的 env 名照着本文执行，并报告文档和实际情况不一致的每一处（见第 8 节）。

## 6. 最终版本

| 组件 | 版本 |
|---|---|
| Python | 3.7.13 |
| PyTorch / torchvision / torchaudio | 1.12.1（`py3.7_cuda11.6_cudnn8.3.2_0`）/ 0.13.1 / 0.12.1 |
| CUDA runtime（PyTorch） | 11.6（conda-forge `cudatoolkit 11.6.2`） |
| nvcc（env 内） | 11.6.124（`nvidia/label/cuda-11.6.2`） |
| GCC（nvcc 的 host compiler） | 11.4.0（系统自带） |
| mkl | 2024.0.0（conda-forge） |
| numpy | 1.21.6 |
| opencv-python | 5.0.0.93（pip，和官方一样没有锁版本；安装时的最新版） |
| joblib | 1.3.2（pip，和官方一样没有锁版本） |
| tensorboard / six | 2.11.2 / 1.16.0（pip，阶段 2，见 3.2 节；不在官方 yml 里） |
| diff_gaussian_rasterization / simple_knn / fused_ssim | 从 submodule `9c5c202` / `86710c2` / `1272e21` 编译 |
| Driver | 580.178.04 |

精确的包集合在 `logs/env/lock_gaussian_splatting_conda_explicit.txt` 和 `logs/env/lock_gaussian_splatting_pip_freeze.txt` 里。和官方 yml 一样，spec 没有锁定 `plyfile`、`tqdm`、`opencv-python` 和 `joblib`，所以以后重建可能装到更新的版本。要精确复现这套包，请按 lock 文件安装。

## 7. 尝试记录

| # | 日志（`logs/env/`） | 内容 | 结果 |
|---|---|---|---|
| 01 | `01_official_conda_env_create.log` | 官方 `conda env create`，在下载阶段被主动中断 | — |
| 02 | `02_official_conda_env_create.log` | 官方 `conda env create`，原样运行 | **失败**：Issue 1 |
| 03 | `03_fix_mkl_pin.log` | 在失败的 env 里做 FIX-1 `mkl=2024.0` | `import torch` 正常 |
| 04 | `04_pip_submodules_after_mkl.log` | 官方 pip 阶段 | **失败**：Issue 2（日志最后一行 `pip exit: 0` 是我们的 wrapper 写的，是错的；上面的报错行才说明了失败） |
| 05 | `05_install_nvcc_11.6.log` | FIX-2，在 env 里装 nvcc 11.6 和头文件 | nvcc 11.6.124 正常 |
| 06 | `06_pip_submodules_after_nvcc116.log` | 官方 pip 阶段 | 3 个 submodule 全部编译成功 |
| 07 | `07_validate_tier1_tier2.log` | import + kernel witness | `WITNESS ALL OK` |
| 08 | `setup_gs_script_test_20261115_162725.log` | 脚本，全新 env `gs_script_test` | 成功，但复用了旧 object 文件（Issue 3） |
| 09 | `setup_gs_script_test_20261115_162846.log` | 带清理步骤的脚本，`FORCE=1` | 成功，真正编译 |
| 10 | `setup_gaussian_splatting_20261115_163206.log` | 脚本，`FORCE=1`，最终 env `gaussian_splatting` | 成功；lock 文件和第 09 次完全相同 |
| 11 | `setup_gs_doccheck_20261115_163636.log` | tier-3：fresh agent 照着本文执行，env `gs_doccheck` | 成功；lock 文件相同（第 8 节） |
| 12 | `setup_gs_doccheck2_20261115_165821.log` | tier-3：复查修订后的文档，env `gs_doccheck2` | 成功；lock 文件相同（第 8 节） |
| — | `08_extension_arch_flags.log` | 在最终 env 里调用 `_get_cuda_arch_flags()` | `compute_86/sm_86` + PTX |

测试用的 env `gs_script_test`、`gs_doccheck` 和 `gs_doccheck2` 在检查完成后已删除。它们的日志和 lock 文件保留。

第 03–07 次是在第 02 次创建的 env 上一步步手动完成的。之后最终的 `gaussian_splatting` env 被删除，并由脚本从零重建（第 10 次），所以它不依赖那串手动步骤。

## 8. Fresh-agent 复现报告

2026-11-15，一个没有任何先前上下文的独立 agent 用 env 名 `gs_doccheck` 原样执行了本文的快速开始。它只拿到本文、ledger 条目和调用命令，并且不允许修正任何东西。

**结果：没有阻塞性问题。**
- `scripts/01_setup_env.sh gs_doccheck` 在 2 min 51 s 后以 0 退出；其中 2 min 28 s 是编译。
- witness 输出和第 5 节完全相同。
- `VERSIONS` 那一行以及 conda/pip 包列表和第 6 节一致。
- 它的 lock 文件（`logs/env/lock_gs_doccheck_*`）和 `gaussian_splatting` 的逐字节相同。

它报告了本文 10 处不准确的地方。都已在本次修订中修正：

| # | 发现的偏差 | 本文中的修正 |
|---|---|---|
| 1 | 对已有 clone 执行前提步骤 `git checkout 54c035f`，会把它从 `main` 切到 detached HEAD（commit 相同，文件没变；之后切回了 `main`） | 拆成"新主机"和"clone 已存在"两种情况（第 2 节） |
| 2 | 不带名字运行 `FORCE=1 scripts/01_setup_env.sh` 会悄悄删掉主 env | 加了警告；示例一律写上 env 名 |
| 3 | 文档说"干净"，但普通 `git status` 显示 ` M submodules/simple-knn` | 给出解释（simple-knn 没有 `.gitignore`），并给出准确的检查命令（第 4 节） |
| 4 | 手动 witness 命令在非交互 shell 里失败（`conda: command not found`） | 加上 `source ~/miniforge3/etc/profile.d/conda.sh` |
| 5 | 预期的 witness 输出漏了 `INFO` 行 | 已补上 |
| 6 | 编译时间写的是大约 4 min，实测大约 3 min；2 GB 下载量没有验证 | 已更正；下载量标注为未测 |
| 7 | "所有东西都在 `~/miniforge3` 下"这个说法不准确 | 列出脚本写入的所有位置（第 2 节） |
| 8 | spec hash 无法核对：计算方法和相关文件没写；spec 里说脚本会"生成"yml | 新增 3.1 节；修正 spec 字段（hash 从 `a61ea66c` 变为 `ee8fb151`，其余内容相同） |
| 9 | 没说明写死的路径和第 0 步检查什么 | 已说明（第 2、3 节） |
| 10 | 没锁版本的 `opencv-python`/`joblib` 来自 pip 缓存 | 第 6 节已经涵盖；不改 |

**修订后文档的复查**（第二个 fresh agent，env `gs_doccheck2`，规则相同）：**没有阻塞性问题。**
- 它走了"clone 已存在"的分支，仓库留在 `main` 上。
- spec hash 命令打印出 `ee8fb151`。
- git 干净检查命令在编译前后都没有输出。
- 编译在 2 min 51 s 后以 0 退出，其中 2 min 27 s 是编译。
- witness 输出、`VERSIONS` 行和第 6 节一致。
- 它的 lock 文件和 `gaussian_splatting` 的逐字节相同。

它报告了九处较小的偏差。都已在本次修订中修正：

| # | 偏差 | 修正 |
|---|---|---|
| 1 | NVIDIA CUDA EULA 被默认接受，但文档没提 | 许可说明（第 2 节） |
| 2 | "脚本会写入的内容"漏了 `__pycache__/`、pip 临时目录和 conda 记录文件 | 已补上 |
| 3 | 日志 04 实际失败，最后却是 `pip exit: 0` | 在第 7 节注明（是我们尝试脚本里 wrapper 的 bug；报错行才是证据） |
| 4 | 所说的普通 `git status` 措辞其实是 `--porcelain` 的输出形式 | 已更正（第 4 节） |
| 5 | 修改检查只在主仓库里运行 | 已说明，并解释了为什么它仍能发现 submodule 的修改（第 3 节） |
| 6 | 没提 yml 的注释开头和 `name:` 字段 | 已描述（第 3 节） |
| 7 | 手动 witness 的注释里有单引号，会打断外层 `ssh tool '...'` 的引号 | 引号已去掉 |
| 8 | 没有日志能证明 sm_89 说明里引用的 gencode 参数 | 新增 `logs/env/08_extension_arch_flags.log` 并附上命令 |
| 9 | opencv-python 的"安装时的最新版"无法从缓存核实 | 不改（已标为未锁版本） |

这些修正没有改动安装脚本、`environment.tool.yml`、`pip_official.txt` 和 `env-spec.json`，所以 spec hash 仍是 `ee8fb151`。第二轮之后只改了措辞，都不影响编译，所以没有再做第三次 agent 运行。（历史说明：这里指的是 Phase 1 的 spec。之后 spec 又有改动，见 3.2 节；当前 hash 是 `e175637c`。）
