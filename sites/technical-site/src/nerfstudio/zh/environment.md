# 环境搭建：在 RTX 4060 Ti 16GB 上安装 Nerfstudio v1.1.5（splatfacto，gsplat 1.4.0）

写于 2026-11-18（Phase 1）；第 9 节（Phase 1 之后的发现）和交叉链接于 2026-11-19 补充。远程主机 `tool`，工作区 `/home/ryan/ws/vamr/nerfstudio`，conda env `nerfstudio`。全部文档的索引：[../README.md](../README.md)；env 在运行中怎么用：[training.md](training.md)；评测：[evaluation.md](evaluation.md)。

一句话结论：nerfstudio v1.1.5 的 `docs/quickstart/installation.md` 里官方的 "From source" 路线（python 3.8、torch 2.1.2+cu118、conda `cuda-toolkit` 11.8、`pip install -e .`）在这台主机上**一次装成，没有报错，也没有做任何修复**。和官方步骤的偏差只有预先计划好的几项（第 4 节）。gsplat 的 CUDA kernel 在第一次调用时针对 `sm_89` 做 JIT 编译（大约 3 min）。

## 1. 主机

| 项目 | 值 |
|---|---|
| GPU | 1x NVIDIA GeForce RTX 4060 Ti 16 GB，compute capability 8.9（sm_89） |
| Driver | 580.178.04（支持最高 13.0 的 CUDA runtime） |
| OS / kernel | Ubuntu 22.04.5 LTS / 6.8.0-149-generic |
| 编译器 | 系统的 GCC / G++ 11.4.0（作为 nvcc 的 host compiler） |
| 系统 CUDA | 没有（没有系统 `nvcc`，没有 `/usr/local/cuda*`）；`CUDA_HOME` 未设置 |
| Conda | miniforge，conda 26.7.2，channel `conda-forge`，`channel_priority: flexible` |
| CPU / 内存 / 磁盘 | Ryzen 7 5800X（16 线程）/ 31 GiB / 安装前剩余 205 GB |

快照：`logs/env/00_host_snapshot_20261118_104855.txt`（脚本 `scripts/00_host_snapshot.sh`）。没有做任何系统级改动：没有 apt、驱动、`/usr/local` 或系统 CUDA 的改动。

## 2. 快速开始

全部步骤都在一个可以重复执行的脚本里。在 `tmux` 里、在工作区根目录下运行（命令里的路径都相对于它）。用时：在 conda/pip 缓存都为空的主机上第一次搭建，要下载约 6 GB，用了 9 min，另加约 3 min 的 gsplat JIT 编译；缓存已经热了的时候再搭第二个 env，几乎不用下载，连编译总共 4 min 37 s。

```bash
ssh tool
cd /home/ryan/ws/vamr/nerfstudio
tmux new-session -d -s ns_setup "bash scripts/01_setup_env.sh nerfstudio"   # env name is the 1st argument
tail -f $(ls -t logs/env/setup_nerfstudio_*.log | head -1)                    # follow the newest log
```

脚本结束时（无论成功还是失败）tmux 会话也随之结束，所以 `tmux attach` 只在脚本运行期间有用；之后的记录就是日志 `logs/env/setup_<ENV_NAME>_<YYYYmmdd_HHMMSS>.log`（验证部分另外也写在 `logs/env/03_verify_<ENV_NAME>_<timestamp>.log`）。

- `bash scripts/01_setup_env.sh <ENV_NAME>`：如果 env 已存在就复用它，每个安装步骤再执行一遍（已满足时 pip/conda 什么也不做）；然后运行验证，并重写 lock 文件。
- `FORCE=1 bash scripts/01_setup_env.sh <ENV_NAME>`：删除 `<ENV_NAME>`，从头重建。
- 如果 `nerfstudio/` 不存在，脚本会按 tag `v1.1.5` clone 仓库；如果 clone 处在别的 commit 或有本地改动，脚本就停下。它拒绝在 env 名 `gaussian_splatting` 上运行。
- 成功的标志是日志的最后几行：`WITNESS ALL OK`、`VERIFY OK`、一行 `VERSIONS ...` 和 `DONE`。任何一步失败都会让脚本停下（`set -euo pipefail`）。

之后要用这个 env：

```bash
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
ns-train splatfacto --help
```

### 2.1 在主 env 旁边再搭一个 env（比如用于检查）

gsplat 的 JIT 编译产物放在哪里（`torch.utils.cpp_extension._get_build_directory`，torch 2.1.2）：

- `TORCH_EXTENSIONS_DIR` 未设置：`~/.cache/torch_extensions/py38_cu118/gsplat_cuda/`。这个路径只取决于 python 和 CUDA 的版本，**和 env 名无关**，所以所有 py3.8 + cu118 的 env 共用它。
- `TORCH_EXTENSIONS_DIR=<dir>`：`<dir>/gsplat_cuda/`（没有 `py38_cu118` 这一层）。

第二个 env 遇到这个共享的默认目录时会怎么做（复用主 env 的 `gsplat_cuda.so`，还是因为源码和 include 路径不同而在上面重新编译），为了不碰主缓存，**没有测试**。要让第二个 env 完全独立并强制真正编译一次，就给它一个单独的目录。下面以测试 env `ns_doccheck` 为例（env 名、tmux 会话名和缓存目录都可以随意取）：

```bash
cd /home/ryan/ws/vamr/nerfstudio
export TORCH_EXTENSIONS_DIR=/home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck
tmux new-session -d -s ns_doccheck "TORCH_EXTENSIONS_DIR=$TORCH_EXTENSIONS_DIR bash scripts/01_setup_env.sh ns_doccheck"
```

这样验证时会输出约 3 min 的 `first_access_s`（说明发生了编译），以及这个目录下的一个 `so=` 路径（`.../ext_doccheck/gsplat_cuda/gsplat_cuda.so`）。之后在这个 env 里的每次运行都必须设置同样的变量。LPIPS 的权重仍然放在共享的 `~/.cache/torch/hub`（已经有了，所以不会下载）；如果也想测试下载，就再设置 `TORCH_HOME=<dir>`。删除测试 env：`conda env remove -n ns_doccheck -y` 和 `rm -rf /home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck`。

## 3. 脚本做了什么

`scripts/01_setup_env.sh` 按官方顺序执行官方步骤：

| # | 官方步骤（installation.md） | 脚本 |
|---|---|---|
| 1 | `conda create --name nerfstudio -y python=3.8`；`conda activate`；`python -m pip install --upgrade pip` | 相同 |
| 2 | `pip uninstall torch torchvision functorch tinycudann`（只在装了旧版 torch 时） | 不需要：全新的 env |
| 3 | `pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118` | 相同（`python -m pip`） |
| 4 | `conda install -c "nvidia/label/cuda-11.8.0" cuda-toolkit` | 相同，另加 `-y` |
| 5 | `pip install ninja git+https://github.com/NVlabs/tiny-cuda-nn/#subdirectory=bindings/torch` | **跳过**（D-1） |
| 6 | `git clone`（main）；`cd nerfstudio` | clone tag `v1.1.5`（D-2） |
| 7 | `pip install --upgrade pip setuptools`；`pip install -e .` | 相同 |
| — | — | `pip check`，然后 `scripts/03_verify_env.sh`（第 5 节），然后写 lock 文件 |

### 3.1 环境 spec 和 hash

spec 是 `scripts/env/env-spec.json`（本地副本 `.aris/compute/tool.nerfstudio.env-spec.json`）。它的 hash 按 ARIS compute-env contract 的方法，对解析后的 JSON 计算：

```bash
python3 -c 'import sys,json,hashlib; s=json.dumps(json.load(open(sys.argv[1])),sort_keys=True,separators=(",",":")); print(hashlib.sha256(s.encode()).hexdigest()[:8])' scripts/env/env-spec.json
# -> 37fe5e5f
```

（spec 的第一版 hash 是 `6de80691`；tier-3 检查之后改正了一个描述性字段，即设置了 `TORCH_EXTENSIONS_DIR` 时的 JIT 缓存路径。包和安装步骤都没变，env 也没有重建。）

官方路线只固定了 torch/torchvision、CUDA 11.8 以及 nerfstudio 自己固定的包（`gsplat==1.4.0`、`nerfacc==0.5.2`、`opencv-python-headless==4.10.0.84`、`viser==0.2.7`、`timm==0.6.7`、...）。其他包都解析为**搭建当天**支持 python 3.8 的最新版本，所以以后重建可能拿到不同的版本。这次搭建的确切版本在 lock 文件 `logs/env/lock_nerfstudio_conda_explicit.txt` 和 `logs/env/lock_nerfstudio_pip_freeze.txt` 里。pip lock 是权威记录（独立的 tier-3 搭建得到了逐字节相同的 pip lock）。conda explicit lock 没那么稳定：tier-3 搭建的那份多了两行，是 `conda create` 装上、随后又被 pip 升级掉的 conda-forge `pip-24.3.1` 和 `setuptools-75.3.0`（两个 env 里 `conda list` 显示的都是来自 PyPI 的 pip 25.0.1 和 setuptools 75.3.4）；之后再运行 `conda list --explicit` 就不再列出它们了。

## 4. 和官方安装流程的差异

没有出现错误，所以没有修复。差异如下：

| ID | 差异 | 原因 | 影响 |
|---|---|---|---|
| D-1 | 没有安装 tiny-cuda-nn | splatfacto 用不到它（只有 nerfacto 一类方法用）；REQUIREMENTS §3。没有它，`nerfstudio.models.splatfacto` 也能 import，`ns-train splatfacto --help` 也能运行 | 需要 `tinycudann` 的方法（nerfacto、instant-ngp、...）在这个 env 里跑不了 |
| D-2 | 仓库按 tag `v1.1.5` clone（`--depth 1`，commit `6b60855`），而不是 `main` | 实验固定版本 | 对安装没有影响 |
| D-3 | `conda install ... cuda-toolkit` 加了 `-y` | 这一步在 tmux 里无人值守地运行 | 装的包相同；`-y` 只是回答 conda 的 `Proceed ([y]/n)?` 提问 |
| D-4 | 用 `python -m pip` 代替 `pip` | 确保用的是这个 env 的 pip | 没有影响（`conda activate` 之后是同一个可执行文件） |

没有做的（文档里是可选的，这里不需要）：`ns-install-cli`（tab 补全）、`pip install -e .[dev]` / `.[docs]`。

### 观察（没有采取行动）

这些是官方路线的结果，记下来是为了让后面的阶段知道。按根目录的规则"从默认值开始；只在观察到错误时才改"，它们都没有改动。

1. **两个 OpenCV 包。** nerfstudio 固定了 `opencv-python-headless==4.10.0.84`，但它的依赖 `nuscenes-devkit`（1.1.9）需要 `opencv-python`，pip 解析成了 **5.1.0.95**。两者写入的是同一个 `cv2` 包；后装的那个生效，`import cv2` 报告的是 **5.1.0**。`pip check` 不报冲突。Phase 3 要留意：nerfstudio 的图像读取 / 去畸变代码因此运行在 OpenCV 5.1 上。对 *truck* 的结论：§9.2。
2. **cuDNN 警告**：LPIPS 第一次卷积时出现 `UserWarning: Applied workaround for CuDNN issue, install nvrtc.so`（torch 2.1.2，`Conv_v8.cpp:80`）。LPIPS 给出的值正确（`lpips(a,a)=0`）；不做处理。
3. **体积。** conda 的 `cuda-toolkit` 元包会装上完整的 CUDA 11.8 toolkit（下载 3.2 GB，包括 Nsight）；env 一共 **14 GB**。
4. **torch 没有 sm_89 的 kernel。** 2.1.2+cu118 wheel 的 `torch.cuda.get_arch_list()` 是 `sm_37 … sm_86, sm_90`；torch 本身靠 sm_86 的二进制兼容在 4060 Ti 上运行。gsplat 是针对 sm_89 原生编译的（第 5 节）。
5. **权重缓存是共享的。** LPIPS 把 AlexNet 下载到默认的 torch hub `~/.cache/torch/hub/checkpoints/`，那里已经有 3dgs 子实验用的 VGG 权重。只是新增了一个文件，没有改动已有的文件。

### 对官方代码的改动

没有。安装之后和验证之后，`git -C nerfstudio status --porcelain` 都是空的（由 `scripts/03_verify_env.sh` 检查）。`pip install -e .` 会写出 `nerfstudio/nerfstudio.egg-info/`，仓库的 `.gitignore` 已经忽略了它。gsplat 按 PyPI 安装的样子使用；它的 JIT 编译只写入缓存目录，从不写进 site-packages。

## 5. 验证

`scripts/03_verify_env.sh <ENV_NAME>`（由安装脚本调用；也可以单独运行，对仓库只读）：

**Tier 1：import 和 CLI**
- `import torch, torchvision, nerfstudio, gsplat, torchmetrics, cv2, numpy` 和 `from nerfstudio.models.splatfacto import SplatfactoModel` → `IMPORT OK ...`，附带全部版本号。
- `pip check` → `No broken requirements found.`
- `ns-train splatfacto --help`（507 行）和 `ns-train splatfacto colmap --help` 都能运行。
- LPIPS：`LearnedPerceptualImagePatchSimilarity(normalize=True)`，和 `nerfstudio/models/splatfacto.py:296` 里的调用完全一样（默认 `net_type="alex"`），在 GPU 上实例化，让 torchmetrics 用它自己的加载器下载权重。结果：`LPIPS OK net=alex normalize=True lpips(a,b)=0.018572 lpips(a,a)=0.000000`。权重：AlexNet 主干 `~/.cache/torch/hub/checkpoints/alexnet-owt-7be5be79.pth`（`du -sh`：234M，244,408,911 B）；LPIPS 的线性层随 torchmetrics wheel 一起分发（`site-packages/torchmetrics/functional/image/lpips_models/alex.pth`，6,009 B）。

**Tier 2：GPU kernel witness**（`scripts/02_kernel_witness.py`）
- 对 5,000 个固定 seed 的随机 Gaussian（各向异性的 scale，SH degree 3）调用 `gsplat.rasterization` 的前向 + 反向，参数和 splatfacto 传入的相同（`packed=False`、`near_plane=0.01`、`far_plane=1e10`、`render_mode="RGB+ED"`、`sparse_grad=False`、`absgrad=True`），`rasterize_mode` 分别用 `classic` 和 `antialiased`。
- 检查：输出形状、所有值都是有限值、渲染结果非空、means、quats、scales、opacities 和 SH 的梯度非零且有限、`absgrad` 非零。输出 `WITNESS ALL OK`。
- 报告 gsplat 的 CUDA 后端从哪里来。这台主机上的结果：
  - **JIT**，不是预编译的 wheel：PyPI 上的 `gsplat-1.4.0` 包里没有编译好的 `gsplat.csrc`，所以 `gsplat/cuda/_backend.py` 在第一次 CUDA 调用时用 `torch.utils.cpp_extension.load` 编译 `gsplat/cuda/csrc/*.cu`（gsplat 设置 `MAX_JOBS=10`，编译选项 `-O3 --use_fast_math`）。
  - 缓存：`~/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so`（目录 26 MB）。
  - 冷缓存的第一次调用：**173.5 s**（编译）；之后的调用：0.3 s。
  - 用到的 nvcc：`$CONDA_PREFIX/bin/nvcc`（11.8.89）；torch 自己找到了 `CUDA_HOME=$CONDA_PREFIX`。
  - 实际编译的架构（来自 `build.ninja`）：`-gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89`。`TORCH_CUDA_ARCH_LIST` 未设置，所以 torch 取了当前可见 GPU 的架构。

witness 输出（`logs/env/03_verify_nerfstudio_20261118_110319.log`）：

```
WITNESS gsplat_backend origin=JIT so=/home/ryan/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so first_access_s=0.3
WITNESS gsplat_jit_gencode -gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89
WITNESS gsplat.rasterization mode=classic render=(1, 120, 160, 4) visible=5000 rgb_mean=0.187490 alpha_mean=0.364224 finite=True grad_abs_sum={means: 2.133, quats: 0.1313, scales: 0.2346, opac: 0.07099, sh: 1.033} absgrad_sum=0.1625
WITNESS gsplat.rasterization mode=antialiased render=(1, 120, 160, 4) visible=5000 rgb_mean=0.178664 alpha_mean=0.347590 finite=True grad_abs_sum={means: 2.03, quats: 0.1759, scales: 0.3047, opac: 0.07779, sh: 0.9839} absgrad_sum=0.1727
WITNESS ALL OK
```

（编译本身，`first_access_s=173.5`，在 `logs/env/03_verify_nerfstudio_20261118_105939.log` 里；那次运行用的是各向同性的测试 scale，此时 quats 的梯度只有约 1e-7。之后 witness 改成了各向异性的 scale，让旋转梯度有意义。）

**Tier 3：零上下文 agent 按本文档操作**：见第 8 节。

## 6. 最终版本

| 组件 | 版本 |
|---|---|
| python | 3.8.20（conda-forge） |
| torch / torchvision | 2.1.2+cu118 / 0.16.2+cu118（pip，download.pytorch.org） |
| CUDA runtime（torch）/ cuDNN | 11.8 / 8.7.0 |
| nvcc（env 内） | 11.8.89（`nvidia/label/cuda-11.8.0::cuda-toolkit 11.8.0`；脚本的 `VERSIONS` 行打印的是发行版本号 `nvcc=11.8`） |
| gcc（系统，host compiler） | 11.4.0 |
| nerfstudio | 1.1.5（editable，tag v1.1.5，commit 6b60855） |
| gsplat | 1.4.0（PyPI，针对 sm_89 JIT 编译） |
| torchmetrics / pytorch-msssim | 1.5.2 / 1.0.0 |
| numpy / opencv（`cv2`） | 1.24.4 / 5.1.0（见观察 1） |
| nerfacc / viser / tyro / tensorboard | 0.5.2 / 0.2.7 / 1.0.17 / 2.14.0 |
| pip / setuptools | 25.0.1 / 75.3.4 |
| driver | 580.178.04 |

## 7. 尝试记录

| # | 时间 | 做了什么 | 日志 | 结果 |
|---|---|---|---|---|
| 1 | 2026-11-18 10:49–10:58 | 原样执行官方步骤（`scripts/01a_official_attempt.sh`） | `logs/env/01a_official_attempt_nerfstudio_20261118_104905.log` | 全部步骤 OK，9 min |
| 2 | 10:58 | 第一次验证 | `logs/env/03_verify_nerfstudio_20261118_105851.log` | 在 LPIPS 检查处停下：是**我们**脚本的 bug（torchmetrics 1.5.2 里没有 `lp.net_type`）；权重已经下载好了。已修复脚本 |
| 3 | 10:59–11:02 | 再次验证（gsplat 冷缓存） | `logs/env/03_verify_nerfstudio_20261118_105939.log` | `WITNESS ALL OK`，JIT 编译 173.5 s |
| 4 | 11:03 | 在已有 env 上运行 `scripts/01_setup_env.sh nerfstudio`（各向异性 witness） | `logs/env/setup_nerfstudio_20261118_110309.log` | 所有步骤都是 no-op，`VERIFY OK`，写出 lock 文件 |
| 5 | 11:06–11:11 | tier 3：零上下文 agent，测试 env `ns_doccheck`，单独的 `TORCH_EXTENSIONS_DIR`（第 8 节） | `logs/env/setup_ns_doccheck_20261118_110636.log`、`logs/env/03_verify_ns_doccheck_20261118_110759.log` | 搭建 OK，真正编译了 173.2 s；之后删除了 env 和缓存 |

保护检查：Phase 1 之前给 `gaussian_splatting` env 和 3dgs 工作区记了指纹（`logs/env/00_guard_before.txt`：它的 `conda list --explicit` 和 `pip freeze` 的 sha256，以及 `/home/ryan/ws/vamr/3dgs` 下除数据外的最新 mtime），tier-3 检查之后又记了一次（`logs/env/00_guard_after.txt`）。三个值都完全相同。

## 8. 零上下文 agent 的复现报告

一个没有任何上下文的 agent 只拿到本文档和台账条目，按 2.1 节搭建了 `ns_doccheck`，核对了文中的说法，之后删除了测试 env 及其缓存。

- **搭建**：所有步骤 OK，不需要任何修复；`WITNESS ALL OK`、`VERIFY OK`、`DONE`。总共 4 min 37 s（conda/pip 缓存是热的）。
- **在单独的缓存里真正编译**：`so=/home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck/gsplat_cuda/gsplat_cuda.so`，`first_access_s=173.2`（`.ninja_log` 跨度 172.8 s），`-gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89`，nvcc 为 `/home/ryan/miniforge3/envs/ns_doccheck/bin/nvcc`。
- **结果相同**：witness 的数字和第 5 节在所有打印出的位数上完全一致；`VERSIONS` / `IMPORT OK` 相同；pip lock 逐字节相同（244 行）；conda lock 只差那两行被取代的 pip/setuptools（3.1 节）。
- **发现并在本文档中改正的偏差**（全部只是文档问题；没有改脚本或 env）：

| # | 文档原来写的 | 实际 | 修正 |
|---|---|---|---|
| 1 | JIT 缓存在 `$TORCH_EXTENSIONS_DIR/py38_cu118/gsplat_cuda` | 设置了这个变量时是 `$TORCH_EXTENSIONS_DIR/gsplat_cuda`；`py38_cu118` 这一层只加在默认根目录上（已在 torch 源码中确认） | 重写 §2.1；改正 spec 字段（hash `6de80691` → `37fe5e5f`） |
| 2 | 第二个 env "会悄悄复用"主 env 的 `.so`，同时又说"会在默认缓存里重新编译"（自相矛盾） | 没有测试 | §2.1 改为：共享的默认路径是事实，复用还是重新编译没有测试 |
| 3 | 引用了 `00_guard_after.txt`，但它当时不存在 | 检查之后写出；与之前相同 | §7 |
| 4 | D-3："会打印并接受 CUDA EULA 声明" | 所有日志里都没有 EULA 文字；`-y` 只回答 `Proceed ([y]/n)?` | 改正 D-3 |
| 5 | 把 conda explicit lock 当作确切记录 | 两次相同的搭建之间并不稳定 | §3.1 加注 |
| 6 | "~6 GB，~10 min" | 只在缓存为空时成立；热缓存：4 min 37 s | §2 |
| 7 | §6 写 nvcc 11.8.89，而脚本打印 `VERSIONS nvcc=11.8` | 两者都对（发行版本号对完整版本号） | §6 加注 |
| 8 | env、会话和缓存都用 `<name>` 占位 | 有歧义 | §2.1 改用具体的例子 |
| 9 | §2.1 没有 `cd` | 相对路径的脚本需要在工作区根目录运行 | 加上 `cd` |
| 10 | 给出了 `tmux attach` | 会话随脚本结束；只剩日志 | §2 |
| 11 | §2.1 没提 `TORCH_HOME` | LPIPS 权重是共享的，没有测试下载 | §2.1 加注 |

确认没有变化的：hash 命令的输出、干净的 `git status`（HEAD `6b60855`）、主机表、`pip check`、507 行帮助输出、LPIPS 的值和权重大小、第 4 节的观察 1–5。改正后的文档没有再让第二个零上下文 agent 跑一遍（改动只是措辞和一个路径；没有改任何步骤）。

## 9. Phase 1 之后的发现

在准备和运行实验时（Phase 3–4）发现的。env 没有因为它们做任何改动。

### 9.1 两个 env 的 JPEG 解码不同

**观察。** 两个 conda env 把 *truck* 的 JPG 解码成不同的像素：

| Env | Pillow | JPEG 库 | 32 张 test JPG 的解码结果与 E0 的 GT PNG 相比 |
|---|---|---|---|
| `gaussian_splatting`（官方 3DGS，E0） | 9.2.0 | IJG libjpeg 9.0（不是 turbo） | 完全相同 |
| `nerfstudio`（本 env） | 10.4.0 | libjpeg-turbo，API 6.2 | 不同 |

- 探针（只读）：`scripts/06_gt_decode_probe.py`（前 4 个 test view，日志 `logs/data/06_gt_decode_probe.txt`）和 `scripts/07_decode_diff_all.py`（全部图像，日志 `logs/data/07_decode_diff_all.jsonl`）。
- 在本 env 里，**全部 251 张图像**的解码结果都和 libjpeg 9 不同。在 32 个 test view 上：平均 61.5% 的像素不同，平均 |Δ| 0.665 级（满分 255），最大 42 级；各通道的平均 |Δ| 为 R 0.72 / G 0.41 / B 0.86；带符号的平均差约为 0。所有文件都是 4:2:0 色度子采样；R/B 的差更大，符合两个库的色度上采样方式不同这一解释，但没有进一步调查。
- nerfstudio 1.1.5 要求 `Pillow>=10.3.0`，所以本 env 用不了 Pillow 9.2。

**后果。**
- nerfstudio 在 libjpeg-turbo 的解码结果上训练，官方 3DGS 在 libjpeg 9 的解码结果上训练：两个实现看到的输入像素略有不同（[discussion.md §1.3](discussion.md#13-jpeg-decoding-of-the-input-images)）。
- 统一评测需要对 GT 做一个决定（D3）：主表用 E0 的 GT 字节，另加 {E0, N0} × {两种 GT} 的敏感性表（[evaluation.md §3](evaluation.md#3-which-gt-pixels-decision-d3)、[results.md §3](results.md#3-gt-decoder-sensitivity-22)）。
- 每次运行都确认了 nerfstudio 用的是哪些像素：导出脚本写出的 libjpeg-turbo GT 等于 nerfstudio 自己缓存的 uint8 图像（检查 11 的一部分）。

### 9.2 两个 OpenCV 包：结论

仍然和观察 1 一样：`opencv-python` 5.1.0.95 和 `opencv-python-headless` 4.10.0.84 都装着，`import cv2` 得到 5.1.0。在 nerfstudio 1.1.5 里，RGB 图像用 Pillow 读取；`cv2` 只在两处用到：`full_images_datamanager.py` 里**只有当相机的畸变参数非零时**才用它去畸变（`if np.any(distortion_params)`），以及 `data_utils.get_depth_image_from_path` 用它读深度图（`cv2.imread(..., cv2.IMREAD_ANYDEPTH)`）并缩放。

- *truck* 是没有畸变的 PINHOLE 相机（M0a 和每次运行的检查 02 都确认了这一点），也没有深度图，所以这两条路径在这些实验里都没有执行（这是读源码得出的；和所有日志里都没有 cv2 信息一致）。
- 对 WP1（RGB-D，相机可能带畸变）来说，这两条路径都会运行在 OpenCV 5.1.0 上，而不是固定的 4.10.0.84。没有测试。

### 9.3 gsplat 的 JIT 二进制和运行时警告

- 每次运行用的都是 Phase 1 编译的 JIT 二进制（`~/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so`，sha256 `b12764ef082653bd07993da959db46eb9770f643dfac7a812a1eb0939d08a10a`）：所有训练日志里都没有编译信息，每次运行前后的 sha256 都相同（检查 14）。`scripts/60_code_state.sh` 固定了同一个值。
- 观察 2 里的 cuDNN 警告（`Applied workaround for CuDNN issue, install nvrtc.so`）在每个训练日志里也出现一次，来自 splatfacto 的模型代码。没有进一步调查。
