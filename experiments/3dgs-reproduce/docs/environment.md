# Environment Setup — Official 3D Gaussian Splatting on RTX 4060 Ti 16GB

Status: final for this reproduction (Phase 1, 2026-11-15; Phase-2 addition 2026-11-15 18:33, Section 3.2;
links added 2026-11-16). Environment spec hash:
`e175637c` (current; how it is computed: Section 3.1). The Phase-1 spec had hash `ee8fb151`; it was
superseded when tensorboard and six were added (Section 3.2).

This document explains how to build, from scratch, a working environment for the **official**
3DGS implementation ([graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting),
commit `54c035f`) on our host, and records every way in which our procedure differs from the
official README, with the failure that forced each difference.

Part of the reproduction documents: overview in [../README.md](../README.md); next step
[training.md](training.md); all deviations in one table in [discussion.md §1](discussion.md#1-what-differs-from-the-official-setup).

## 1. Host

| Item | Value |
|---|---|
| Host | `tool` (hostname `forge`, user `ryan`) |
| OS | Ubuntu 22.04.5 LTS, kernel 6.8 |
| GPU | 1x NVIDIA GeForce RTX 4060 Ti 16 GB, compute capability 8.9 (sm_89, Ada) |
| Driver | 580.178.04 (supports CUDA runtime up to 13.0) |
| System CUDA SDK | **none** (no `nvcc` on the system, nothing in `/usr/local/cuda`) |
| GCC | 11.4.0 (system) |
| Conda | Miniforge3 at `~/miniforge3` |
| CPU / RAM | AMD Ryzen 7 5800X (16 threads) / 31 GiB |

Full snapshot: `logs/env/00_host_snapshot.txt`.

## 2. Quick start (from scratch)

Prerequisite: the official repository cloned **with submodules** at the workspace path. All
paths are hard-coded in the scripts (`WS=/home/ryan/ws/vamr/3dgs`). To use another location,
edit `WS` in `scripts/01_setup_env.sh` and `REPO` in `scripts/02_kernel_witness.py`.

On a host **without** the clone:

```bash
mkdir -p /home/ryan/ws/vamr/3dgs && cd /home/ryan/ws/vamr/3dgs
git clone --recursive https://github.com/graphdeco-inria/gaussian-splatting
git -C gaussian-splatting checkout 54c035f          # leaves a detached HEAD; that is expected
git -C gaussian-splatting submodule update --init --recursive
```

If the clone **already exists** (as on `tool`), do not re-clone or check out. Only confirm the
commit; the script also checks it:

```bash
git -C /home/ryan/ws/vamr/3dgs/gaussian-splatting rev-parse --short HEAD   # must print 54c035f
```

Then build the environment. With conda and pip packages already cached, this takes about 3 min,
almost all of it compiling the three CUDA extensions. The first build on a new host also
downloads the conda packages (about 2 GB for the official set; this host had them cached, so
that time was not measured).

```bash
cd /home/ryan/ws/vamr/3dgs
scripts/01_setup_env.sh                       # creates/updates conda env "gaussian_splatting"
scripts/01_setup_env.sh my_env_name           # same, with another env name
```

`FORCE=1` **deletes** the named env and rebuilds it. Without a name, that is the main
`gaussian_splatting` env, and its lock files in `logs/env/` are overwritten too. Always pass the
env name explicitly:

```bash
FORCE=1 scripts/01_setup_env.sh my_env_name   # delete my_env_name and rebuild it from zero
```

The script writes a full log to `logs/env/setup_<env>_<timestamp>.log`. It succeeds only if all
validation steps pass (see Section 5); the last lines of a good run look like:

```
WITNESS ALL OK
official entrypoints: train.py / render.py / metrics.py --help OK
VERSIONS python=3.7.13 torch=1.12.1 torch_cuda=11.6 nvcc=11.6 gcc=11.4.0 driver=580.178.04
=== <timestamp> DONE env=<env> log=<log path>
```

Use the environment:

```bash
source ~/miniforge3/etc/profile.d/conda.sh
conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
python train.py --help
```

All steps are user-level: no `sudo`, no `apt`, no driver change, nothing written in
`/usr/local` or `/etc`. Things the script writes:
- the conda env, under `~/miniforge3/envs/`;
- conda and pip caches (`~/miniforge3/pkgs`, `~/.cache/pip`);
- build artifacts inside the official repo tree (`submodules/*/build`, `*.egg-info`);
- logs and lock files in `logs/env/`;
- `__pycache__/` folders in the repo tree (ignored by git), created when it runs the official
  entrypoints and the witness;
- pip's temporary build directories and conda's own bookkeeping.

It uses the system GCC 11.4 (`/usr/bin/gcc`) as nvcc's host compiler, read-only.

**Licence note:** installing the NVIDIA `cuda-*` conda packages (FIX-2) means accepting the
[CUDA Toolkit EULA](https://docs.nvidia.com/cuda/eula/index.html). Conda prints this notice
during `conda env create` but does not ask for confirmation, so running the script accepts the
EULA. A system-wide CUDA SDK install, which the official README assumes, comes under the same
EULA.

## 3. What the script does

| Step | Command (inside the script) | Files |
|---|---|---|
| 0. Sanity | checks repo is at `54c035f`, submodules present, no local modifications to tracked files | — |
| 1. Conda phase | `conda env create -n <env> -f scripts/env/environment.tool.yml` (skipped if env exists, unless `FORCE=1`) | `scripts/env/environment.tool.yml` |
| 2. Pip phase | from the repo root: remove `submodules/*/build` and `*.egg-info`, then `python -m pip install -U -r scripts/env/pip_official.txt --exists-action=b` | `scripts/env/pip_official.txt` |
| 2b. Pip phase 2 (added 2026-11-15, Section 3.2) | `python -m pip install -r scripts/env/pip_extra_d1.txt` (`tensorboard==2.11.2`, `six==1.16.0`) | `scripts/env/pip_extra_d1.txt` |
| 3. Validation | tier-1 imports (since Section 3.2 also `torch.utils.tensorboard.SummaryWriter` and `tensorboard`), tier-2 kernel witness (`scripts/02_kernel_witness.py`), `--help` of `train.py`, `render.py`, `metrics.py` | — |
| 4. Lock files | `conda list --explicit`, `pip freeze` | `logs/env/lock_<env>_conda_explicit.txt`, `logs/env/lock_<env>_pip_freeze.txt` |

`scripts/env/environment.tool.yml` is the official `environment.yml` with these changes:
- a comment header explaining the differences;
- one line for FIX-1 (`mkl`) and three for FIX-2 (`cuda-nvcc`, `cuda-cudart-dev`, `cuda-cccl`);
- no `pip:` section.

It keeps `name: gaussian_splatting`; the script overrides the name with `-n <env>`. `scripts/env/pip_official.txt` is the official `pip:`
section, unchanged. Step 2 runs it with the same arguments that `conda env create` itself uses
for a `pip:` section, so the pip behaviour is identical to the official install. The official
`environment.yml` file is not modified.

Step 0's commit check compares the 7-character short hash. The modification check runs in the
main repo only. A changed tracked file inside a submodule still makes it fail, because the
main repo then reports that submodule entry as modified. It checks for `setup.py` only in
the three CUDA submodules; `SIBR_viewers` (viewer, not built here) and the rasterizer's `glm`
are not checked.

### 3.1 Environment spec and hash

Following the ARIS compute-env contract, the environment is also described declaratively in
`scripts/env/env-spec.json`: conda deps, pip phases, smoke tests. `environment.tool.yml` and
`pip_official.txt` are hand-written renderings of that spec. The setup script **reads** them;
it does not generate them. When you change one, update the spec as well.

The spec hash is not the hash of the file bytes. It is the first 8 hex characters of the
SHA-256 of the spec re-serialised as canonical JSON (sorted keys, no whitespace), so formatting
changes do not change it. It is stored in `scripts/env/env-spec.hash`:

```bash
cd /home/ryan/ws/vamr/3dgs/scripts/env
python3 -c 'import sys,json,hashlib; s=json.dumps(json.load(open(sys.argv[1])),sort_keys=True,separators=(",",":")); print(hashlib.sha256(s.encode()).hexdigest()[:8])' env-spec.json
# -> e175637c   (current spec; the Phase-1 spec printed ee8fb151, see Section 3.2)
```

If the printed hash differs from the one in this document and in the ledger, the spec has
changed and the env must be rebuilt and re-validated.

### 3.2 Phase-2 addition: tensorboard and six (2026-11-15, hash `ee8fb151` → `e175637c`)

Why: the official `train.py` writes loss / PSNR / `total_points` / `iter_time` curves only if it can
import TensorBoard (`TENSORBOARD_FOUND`); the Phase-1 env had no tensorboard, so no curves were
logged. This is decision D1 = (b) in the experiment plan. No official code was changed.

What changed (applied by `scripts/env/patch_env_d1.py`):
- new file `scripts/env/pip_extra_d1.txt`: `tensorboard==2.11.2` (pinned; verified only to install and
  run in this Python 3.7.13 env, see the logs below) and `six==1.16.0` (torch 1.12's `SummaryWriter` imports `six`; without it the
  import fails and `train.py` silently sets `TENSORBOARD_FOUND=False`);
- `scripts/01_setup_env.sh`: after the official pip phase, runs
  `python -m pip install -r scripts/env/pip_extra_d1.txt` (step 2b in the table above), and the
  tier-1 import check also imports `torch.utils.tensorboard.SummaryWriter` and `tensorboard`;
- `scripts/env/env-spec.json`: a second entry in `pip_phases`, two more smoke import names, and
  the `rendered_files.pip_phases` note. This is what changed the hash to `e175637c`
  (`scripts/env/env-spec.hash`).

How it was applied to the existing env, in this order (2026-11-15):
1. `logs/env/lock_gaussian_splatting_pip_freeze_pre_tb.txt` (18:32): pip lock of the env before the change.
2. Manual install, log `logs/env/09_install_tensorboard.log` (18:33): `pip install tensorboard==2.11.2`;
   the `SummaryWriter` import then failed with `ModuleNotFoundError: No module named 'six'`;
   `pip install six==1.16.0`; the import check printed `TB OK 2.11.2 1.16.0`,
   `TENSORBOARD_FOUND= True` and `WITNESS ALL OK`.
3. The patched `scripts/01_setup_env.sh gaussian_splatting` was re-run with `FORCE=0` to confirm that
   the script reproduces this env: the conda env was kept, the pip phases re-ran, and pip reported
   tensorboard and six as "Requirement already satisfied" (they were *not* installed by this run).
   Kernel witness `WITNESS ALL OK`; new lock files written. Log:
   `logs/env/setup_gaussian_splatting_20261115_183328.log`.

The ledger (kept on the Mac in
`.aris/compute/tool.md`) marks `gaussian_splatting@e175637c` as current and `@ee8fb151` as
superseded. All training runs (M0, E0, E0b) used `e175637c`; their `run_meta.json` records it.

The verification rounds described in Section 8 were run on the Phase-1 spec (`ee8fb151`); they
were not repeated after this addition.

## 4. Differences from the official installation, and why

The official README installs with:

```bash
conda env create --file environment.yml
conda activate gaussian_splatting
```

and notes that it "assumes that you have CUDA SDK 11 installed". We first ran this command
verbatim with no preventive changes, then fixed one problem at a time.

### Issue 1 — PyTorch fails to import: `undefined symbol: iJIT_NotifyEvent`

- **Log:** `logs/env/02_official_conda_env_create.log` (official command, verbatim).
- **Error** (while pip runs `setup.py` of the first submodule, which imports torch):
  ```
  ImportError: .../envs/gaussian_splatting/lib/python3.7/site-packages/torch/lib/libtorch_cpu.so:
  undefined symbol: iJIT_NotifyEvent
  ...
  CondaEnvException: Pip failed
  ```
- **Cause:** `environment.yml` does not pin `mkl`. Today the solver picks `mkl 2025.0.0`
  (defaults channel). MKL 2024.1 and later no longer export the `iJIT_*` symbols that the
  conda builds of PyTorch ≤ 2.2 (here 1.12.1, `py3.7_cuda11.6_cudnn8.3.2_0`) link against. So
  `import torch` fails in a freshly solved environment. This is caused by the package index
  changing since the yml was written, not by our hardware.
- **Fix (FIX-1):** pin `mkl=2024.0` (resolves to `mkl 2024.0.0` from conda-forge). Verified in
  `logs/env/03_fix_mkl_pin.log`: `torch 1.12.1 cuda 11.6 avail True`.
- **Difference from official:** one extra conda dependency `mkl=2024.0`.

### Issue 2 — submodules cannot build: `CUDA_HOME environment variable is not set`

- **Log:** `logs/env/04_pip_submodules_after_mkl.log` (official pip phase re-run after FIX-1).
- **Error:**
  ```
  File ".../submodules/diff-gaussian-rasterization/setup.py", line 29, in <module>
  ...
  OSError: CUDA_HOME environment variable is not set. Please set it to your CUDA install root.
  ```
- **Cause:** the official install needs a CUDA SDK (compiler `nvcc` plus headers) installed on
  the system. The conda `cudatoolkit=11.6` package only ships runtime libraries, and this host
  has no system CUDA SDK.
- **Fix (FIX-2):** install a user-level CUDA 11.6 compiler and headers **into the conda env**
  from NVIDIA's conda label, matching PyTorch's CUDA 11.6 exactly:
  `nvidia/label/cuda-11.6.2::cuda-nvcc=11.6.124`, `cuda-cudart-dev=11.6.55`, `cuda-cccl=11.6.55`
  (`cuda-cccl` provides `cub`/`thrust`, used by the rasterizer and simple-knn).
  `nvcc` lands in `$CONDA_PREFIX/bin`, so PyTorch finds it through `PATH` after
  `conda activate`; no `CUDA_HOME` export is needed. Verified in
  `logs/env/05_install_nvcc_11.6.log` and `logs/env/06_pip_submodules_after_nvcc116.log`
  (`Successfully built diff_gaussian_rasterization simple_knn fused_ssim`).
- **Difference from official:** the CUDA SDK comes from conda (inside the env) instead of a
  system-wide install. The version (11.6) is the same as PyTorch's CUDA runtime, which is what
  the README asks for.

### Note — sm_89 (Ada) with CUDA 11.6: no error, and why

We expected CUDA 11.6 `nvcc` to fail because it cannot target sm_89. It did not fail. PyTorch
1.12.1 (`torch.utils.cpp_extension._get_cuda_arch_flags`), when `TORCH_CUDA_ARCH_LIST` is
unset, clamps the GPU's capability (8.9) to the highest architecture its own binary supports
(8.6), and builds the extensions with:

```
-gencode=arch=compute_86,code=sm_86  -gencode=arch=compute_86,code=compute_86
```

sm_86 binaries run on sm_89 (same major version 8, binary compatible). PyTorch 1.12.1 itself
also ships only up to `sm_86`. So both PyTorch and the extensions run sm_86 code on the Ada
GPU, and the tier-2 witness passes. The flags above come from calling PyTorch's own function
in the final env. The pip build logs are not verbose and do not show them. Record:
`logs/env/08_extension_arch_flags.log`. To reproduce:
`python -c "from torch.utils.cpp_extension import _get_cuda_arch_flags as f; print(f())"`.
No change was needed. We do not set
`TORCH_CUDA_ARCH_LIST`. One consequence: no kernel is compiled natively for sm_89. Any
performance comparison with other setups should keep this in mind.

### Issue 3 — "fresh" builds silently reuse old object files

- **Log:** `logs/env/setup_gs_script_test_20261115_162725.log` (pip phase took 7 s, compared
  with about 2.5 min for a real build).
- **Cause:** the submodules are built with setuptools *inside the source tree*
  (`submodules/<name>/build/`, `submodules/<name>/*.egg-info`). A later build in another env
  reuses those object files if they look up to date, so the new env did not really compile from
  source.
- **Fix:** before the pip phase, `scripts/01_setup_env.sh` deletes these generated directories.
  They are build artifacts, not official code. Verified in
  `logs/env/setup_gs_script_test_20261115_162846.log` (wheel builds took about 2.5 min).
- **Difference from official:** none in behaviour. The official flow builds once in a fresh
  clone, where these directories do not exist yet.

### Changes to official code

**None.** No file tracked by the official repository or its submodules was modified. The
script refuses to run if the repo has local modifications to tracked files
(`git status --porcelain --untracked-files=no`).

Note: after a build, `git status` in the repo reports
`modified:   submodules/simple-knn (untracked content)` (` M submodules/simple-knn` with
`--porcelain`). This is **not** a code change. `diff-gaussian-rasterization` and `fused-ssim` have a `.gitignore` that
covers `build/` and `*.egg-info`, but `simple-knn` does not. Its build artifacts therefore appear
as untracked content, and git marks the submodule as modified. To confirm that no tracked file
changed, run:

```bash
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
git status --porcelain --untracked-files=no                 # empty
git submodule foreach --quiet 'git status --porcelain --untracked-files=no'   # empty
```

## 5. Validation

The three validation tiers follow the ARIS compute-env contract:

1. **Imports**: `torch, torchvision, torchaudio, numpy, cv2, plyfile, tqdm, joblib,
   diff_gaussian_rasterization, simple_knn._C, fused_ssim`.
2. **GPU kernel witness**: `scripts/02_kernel_witness.py` (seeded) runs one forward and one
   backward pass through each compiled extension on the GPU:
   - `simple_knn._C.distCUDA2` on 1000 random points;
   - `diff_gaussian_rasterization` rendering 2000 Gaussians (SH degree 3) at 160x128, with
     `antialiasing=False` and `True`, then `backward()` on image and depth;
   - `fused_ssim` forward and backward on a 64x64 image pair.

   Each step checks that outputs are non-empty and finite and that gradients are non-zero.
   Expected output on this host (values are deterministic with the seed):
   ```
   INFO torch 1.12.1 cuda 11.6 device NVIDIA GeForce RTX 4060 Ti cap (8, 9) arch_list ['sm_37', 'sm_50', 'sm_60', 'sm_61', 'sm_70', 'sm_75', 'sm_80', 'sm_86', 'compute_37']
   WITNESS simple_knn distCUDA2 shape=(1000,) mean=0.006192
   WITNESS diff_gaussian_rasterization aa=False img=(3, 128, 160) depth=(1, 128, 160) visible=2000 img_mean=0.103319 grad_abs_sum=5.680637
   WITNESS diff_gaussian_rasterization aa=True img=(3, 128, 160) depth=(1, 128, 160) visible=2000 img_mean=0.090018 grad_abs_sum=6.260043
   WITNESS fused_ssim ssim=0.986308 grad_abs_sum=0.447704
   WITNESS ALL OK
   ```
   Run it by hand with:
   ```bash
   source ~/miniforge3/etc/profile.d/conda.sh   # needed in non-interactive shells such as ssh
   conda activate gaussian_splatting
   python /home/ryan/ws/vamr/3dgs/scripts/02_kernel_witness.py
   ```
3. **Fresh-agent reproduction**: an agent with no prior context followed this document in a
   new env name and reported every place where the document and reality disagreed (see
   Section 8).

## 6. Final versions

| Component | Version |
|---|---|
| Python | 3.7.13 |
| PyTorch / torchvision / torchaudio | 1.12.1 (`py3.7_cuda11.6_cudnn8.3.2_0`) / 0.13.1 / 0.12.1 |
| CUDA runtime (PyTorch) | 11.6 (conda-forge `cudatoolkit 11.6.2`) |
| nvcc (in env) | 11.6.124 (`nvidia/label/cuda-11.6.2`) |
| GCC (host compiler for nvcc) | 11.4.0 (system) |
| mkl | 2024.0.0 (conda-forge) |
| numpy | 1.21.6 |
| opencv-python | 5.0.0.93 (pip, unpinned as in official; latest at install time) |
| joblib | 1.3.2 (pip, unpinned as in official) |
| tensorboard / six | 2.11.2 / 1.16.0 (pip, phase 2, Section 3.2; not in the official yml) |
| diff_gaussian_rasterization / simple_knn / fused_ssim | built from submodules `9c5c202` / `86710c2` / `1272e21` |
| Driver | 580.178.04 |

The exact package set is in `logs/env/lock_gaussian_splatting_conda_explicit.txt` and
`logs/env/lock_gaussian_splatting_pip_freeze.txt`. Like the official yml, the spec leaves
`plyfile`, `tqdm`, `opencv-python` and `joblib` unpinned, so a later rebuild may pick newer
versions. To reproduce the exact package set, install from the lock files.

## 7. Attempt log

| # | Log (`logs/env/`) | What | Result |
|---|---|---|---|
| 01 | `01_official_conda_env_create.log` | official `conda env create`, interrupted on purpose during download | — |
| 02 | `02_official_conda_env_create.log` | official `conda env create`, verbatim | **fail**: Issue 1 |
| 03 | `03_fix_mkl_pin.log` | FIX-1 `mkl=2024.0` in the failed env | `import torch` OK |
| 04 | `04_pip_submodules_after_mkl.log` | official pip phase | **fail**: Issue 2 (the log's last line `pip exit: 0` was written by our wrapper and is wrong; the error lines above it show the failure) |
| 05 | `05_install_nvcc_11.6.log` | FIX-2 nvcc 11.6 + headers in env | nvcc 11.6.124 OK |
| 06 | `06_pip_submodules_after_nvcc116.log` | official pip phase | all 3 submodules built |
| 07 | `07_validate_tier1_tier2.log` | imports + kernel witness | `WITNESS ALL OK` |
| 08 | `setup_gs_script_test_20261115_162725.log` | script, fresh env `gs_script_test` | OK but stale objects reused (Issue 3) |
| 09 | `setup_gs_script_test_20261115_162846.log` | script with clean step, `FORCE=1` | OK, real compile |
| 10 | `setup_gaussian_splatting_20261115_163206.log` | script, `FORCE=1`, final env `gaussian_splatting` | OK; lock files identical to attempt 09 |
| 11 | `setup_gs_doccheck_20261115_163636.log` | tier-3 fresh agent following this document, env `gs_doccheck` | OK; lock files identical (Section 8) |
| 12 | `setup_gs_doccheck2_20261115_165821.log` | tier-3 re-check of the revised document, env `gs_doccheck2` | OK; lock files identical (Section 8) |
| — | `08_extension_arch_flags.log` | `_get_cuda_arch_flags()` in the final env | `compute_86/sm_86` + PTX |

The test envs `gs_script_test`, `gs_doccheck` and `gs_doccheck2` were deleted after the checks.
Their logs and lock files are kept.

Attempts 03–07 were applied step by step to the env created by attempt 02. The final
`gaussian_splatting` env was then deleted and rebuilt from zero by the script (attempt 10), so
it does not depend on that sequence of manual steps.

## 8. Fresh-agent reproduction report

On 2026-11-15, a separate agent with no prior context ran this document's Quick start
verbatim, with env name `gs_doccheck`. It was given only this document, the ledger entry and
the invocation, and was not allowed to fix anything.

**Result: no blocker.**
- `scripts/01_setup_env.sh gs_doccheck` exited 0 in 2 min 51 s; 2 min 28 s of that was the
  compile.
- The witness lines were identical to Section 5.
- The `VERSIONS` line and the conda/pip package lists matched Section 6.
- Its lock files (`logs/env/lock_gs_doccheck_*`) are byte-identical to those of
  `gaussian_splatting`.

It reported ten places where this document was inaccurate. All were fixed in this revision:

| # | Divergence found | Fix in this document |
|---|---|---|
| 1 | Prerequisite `git checkout 54c035f` on the existing clone moved it from `main` to a detached HEAD (same commit, no file change; switched back to `main` afterwards) | split into "new host" and "clone already exists" cases (Section 2) |
| 2 | `FORCE=1 scripts/01_setup_env.sh` without a name silently deletes the main env | warning added; examples always pass the env name |
| 3 | plain `git status` shows ` M submodules/simple-knn` although the doc said "clean" | explained (simple-knn has no `.gitignore`), exact clean-check commands given (Section 4) |
| 4 | manual witness command fails in a non-interactive shell (`conda: command not found`) | `source ~/miniforge3/etc/profile.d/conda.sh` added |
| 5 | expected witness output omitted the `INFO` line | added |
| 6 | build time stated as about 4 min, measured about 3 min; 2 GB download not verified | corrected; download size marked as not measured |
| 7 | "everything lives under `~/miniforge3`" was imprecise | list of everything the script writes (Section 2) |
| 8 | spec hash could not be verified: method and files undocumented; spec claimed the script "renders" the yml | Section 3.1 added; spec field corrected (hash changed `a61ea66c` → `ee8fb151`, content otherwise identical) |
| 9 | hard-coded paths and what Step 0 checks were not stated | stated (Sections 2 and 3) |
| 10 | unpinned `opencv-python`/`joblib` came from the pip cache | already covered in Section 6; no change |

**Re-check of the revised document** (second fresh agent, env `gs_doccheck2`, same rules):
**no blocker.**
- It took the "clone already exists" branch and left the repo on `main`.
- The spec-hash command printed `ee8fb151`.
- The git clean-check commands printed nothing, both before and after the build.
- The build exited 0 in 2 min 51 s, 2 min 27 s of it compiling.
- The witness output, the `VERSIONS` line and Section 6 matched.
- Its lock files are byte-identical to `gaussian_splatting`'s.

It reported nine smaller divergences. Fixed in this revision:

| # | Divergence | Fix |
|---|---|---|
| 1 | NVIDIA CUDA EULA is accepted without the doc saying so | licence note (Section 2) |
| 2 | "things the script writes" omitted `__pycache__/`, pip temp dirs and conda bookkeeping | added |
| 3 | log 04 ends with `pip exit: 0` although it failed | noted in Section 7 (wrapper bug in our attempt script; the error lines are the evidence) |
| 4 | plain `git status` wording was really the `--porcelain` form | corrected (Section 4) |
| 5 | the modification check runs in the main repo only | stated, with why it still catches submodule changes (Section 3) |
| 6 | yml comment header and `name:` field not mentioned | described (Section 3) |
| 7 | the manual witness comment contained single quotes, which break the outer `ssh tool '...'` quotes | quotes removed |
| 8 | no log showed the gencode flags quoted in the sm_89 note | `logs/env/08_extension_arch_flags.log` added, with the command |
| 9 | "latest at install time" for opencv-python not verifiable from cache | no change (already marked as unpinned) |

The setup script, `environment.tool.yml`, `pip_official.txt` and `env-spec.json` were not
changed by these fixes, so the spec hash stays `ee8fb151`. After this second round only wording
changed, and nothing affects the build, so no third agent run was made.
(Historical: this refers to the Phase-1 spec. The spec was changed afterwards, see Section 3.2; the
current hash is `e175637c`.)
