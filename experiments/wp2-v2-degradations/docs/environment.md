# Environment: hosts, software, JIT cache and infrastructure events

What the runs ran on. Index of all documents: [../README.md](../README.md); how the environment is used for training:
[training.md](training.md). All times are CET (va's own logs print CST = CET + 7 h).

## 1. Two hosts

| | tool | va |
|---|---|---|
| Workspace | `/home/ryan/ws/vamr/wp2v2` | `/mnt/public/users/va/vamr/wp2v2` (network file system) |
| Host name in the records | `forge` | `is-ddbfr7aczqedftb7-devmachine-0` |
| GPU used | 1× NVIDIA GeForce RTX 4060 Ti 16 GB (`tool_gpu0`) | NVIDIA GeForce RTX 4090 24 GB, **physical GPUs 6 and 7 only** (`va_gpu6`, `va_gpu7`) |
| Driver (as recorded by every run) | 580.178.04 | 550.127.08 |
| Sharing | own machine; other sub-experiments use the same GPU, one job at a time | shared machine with other users' jobs on other GPUs and on the CPUs |
| Counted runs (final attempts) | 118 | 288 (145 on GPU 6, 143 on GPU 7) |

va rule: `CUDA_VISIBLE_DEVICES=6` or `=7` is set **before** `conda activate` (the env's activation guard maps the
visible device to `cuda:0` and replaces any other value by `6,7`). `nvidia-smi` ignores `CUDA_VISIBLE_DEVICES`, so the
VRAM sampler queries the physical index (`nvidia-smi -i 6` / `-i 7`); every run records host, `CUDA_VISIBLE_DEVICES`,
physical GPU index and UUID, and its post-run check `vram_sampled_physical_gpu` confirms that only that index was
sampled. GPUs 0–5 on va were never used.

## 2. Software (identical on both hosts)

| Item | Value |
|---|---|
| Conda env | `nerfstudio_wp2` (the pilot's env on tool, a clone of `nerfstudio`; built on va 2026-12-02 and aligned to tool's lock files) |
| Python packages | torch 2.1.2+cu118 (CUDA 11.8 inside the env), nerfstudio 1.1.5, gsplat 1.4.0, torchmetrics 1.5.2, pytorch-msssim 1.0.0, numpy 1.24.4, opencv 5.1.0, Pillow 10.4.0 |
| nerfstudio | editable install, commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924` (tag v1.1.5), unmodified: `git status --porcelain` = 0 lines before and after every run (run record `nerfstudio_git_before` / `post.nerfstudio_git_after`) |
| gsplat | 1.4.0, CUDA kernels JIT-compiled for sm_89 (Section 3) |
| Env lock | `logs/env/s00_lock_nerfstudio_wp2_{conda_explicit,conda_list,pip_freeze}_<host>.txt`; compared on 2026-12-02: pip freeze (paths normalised) IDENTICAL and conda packages (file name + md5) IDENTICAL to tool's pilot lock on both hosts; pip-freeze sha256 `e4b73a31d7bc331a2c0ab49f5f3a5ad1779b03b75786c4a6d3fe1346afb74d58` on both hosts, and every run re-hashes the live pip freeze (`pip_freeze_live_sha256`) |
| LPIPS weights | AlexNet weights (torchmetrics) sha256 `df73285e35b22355a2df87cdb6b70b343713b667eddbda73e1977e0c860835c0`, the same files on both hosts (`logs/env/s05_lpips_weights.json`) |
| Our code | `scripts/` (53 files), byte-identical on both hosts; list sha256 of the last deployment `5091f7ad1a2874d5238cff1b74432733f0cd94cd2dfa1a4eefd445772702cf65` (`logs/env/code_deployed.json`). The scheduling and record-transport code changed during the campaign (S05-1b … S05-9, each copied only while drained and sha256-checked on both hosts, [training.md §4](training.md#4-the-campaign)); every run records the sha256 of every script it ran with (`run_meta.json` `scripts_sha256`) |

Nothing system-level was changed by this sub-experiment: no apt, driver, `/usr/local` or system CUDA change, no
modification of nerfstudio, gsplat or any env (root rules). Section 5 describes one driver change that happened on tool
without our action.

## 3. JIT cache (one per GPU slot)

The env sets `TORCH_EXTENSIONS_DIR` to the pilot's cache (read-only for us). The training wrapper therefore exports
`TORCH_EXTENSIONS_DIR=<workspace>/.torch_extensions/<slot>` after `conda activate` and before Python starts, without
changing the env. Each slot was compiled cold once in s05 (time reported apart from the run times); every run checks
a cache hit (no compile in its log, `gsplat_cuda.so` sha256 = the slot's record):

| Slot | `gsplat_cuda.so` sha256 | Cold compile (s) |
|---|---|---|
| `tool_gpu0` | `0113797a5c33897cb3fd10efe86362d69d2ef353a659629c9b83e19e390561cc` | 432.5 |
| `va_gpu6` | `9c064178e12ea85f8fc0f97365b80be5ec77ef1e222ac9efddd744d0e15dbd20` | 433.5 |
| `va_gpu7` | `1847586fc520a2d6a9376b36dc6c11609d08f1b88bf76f580e9a570b90640a8e` | 342.3 |

Records: `logs/env/jit_<slot>.json`. Separate caches keep the two va GPUs from deleting each other's build lock and keep
the pilot's folder untouched.

## 4. Thread setting and output location on va (decision O14)

va is shared. During the campaign some va runs took much longer than others; a read-only diagnosis (O11, project
repository `refine-logs/orchestration/s05_va_slowness.md`) found the GPU step time unchanged and the extra time in a
CPU-bound single-thread loop plus logging on the network file system, coinciding with high host load from other
users. The decision (O14, implemented as S05-9) changed only the environment and paths, never a training setting:

- `OMP_NUM_THREADS = MKL_NUM_THREADS = OPENBLAS_NUM_THREADS = 8` per va run, decided by an A/B on two concurrent va
  pairs (limit on `va_gpu6`, none on `va_gpu7`; kept because it was neutral or faster), enabled on both va slots from
  2026-12-03 13:50 CET (`outputs/campaign/run_env_va.json`; A/B record `logs/env/run_env_va_ab_20261203_1314CET.json`).
- nerfstudio's output tree on node-local disk (`/tmp/wp2v2_ns`) during training, restored into the run folder by its
  own stage right after training (paths only; `config.yml` keeps the run-folder path).
- Each run's `run_meta.json` (`env`) records the setting it ran with. Of the 288 counted va runs,
  209 ran with the thread limit 8 and 79 without it (the runs before the
  change, and the unlimited half of the A/B); 212 used the node-local output. tool runs never had a
  thread limit.

Consequence for the cost numbers: va wall times depend on the other tenants' load, so cost is reported per host and
is not a performance measure ([results.md §8](results.md#8-cost-per-host-not-a-performance-measure)).

## 5. tool driver event (decision O16)

On 2026-12-04 between 06:49:39 and 06:51:01 CET, the operating system's `unattended-upgrade` on tool upgraded the NVIDIA
user-space libraries from 580.178.04 to 580.196.07 while the kernel module stayed at 580.178.04 ("Driver/library
version mismatch"); tool's GPU cannot be used until a reboot, which is left to the user. The run on tool at that moment
(`fr3_pose_trans_0p0372cm_k2_fixed`) lost its evaluation (attempt 1) and its next attempt's pre-stage (attempt 2): both
attempts are excluded (files kept) and the run was repeated on va as attempt 3 with the same seed and inputs. Every
other tool attempt used in the results ended before 06:49:39 CET (the last one, `fr3_pose_rot_0p0563deg_k2_fixed`,
at 06:40:41 CET), so the driver recorded for tool runs (580.178.04) is valid for all of them. tool took no further
runs; nothing on tool was rebooted or reconfigured by us.

## 6. Other host facts

- Cross-host data determinism (s05): the same representative conditions generated on both hosts are byte-identical
  (2542 files, verdict IDENTICAL), so each host built its own conditions.
- Cross-host training check (plan §8.2): tool's 5 `fixed` clean references per scene, scored with va's calibration,
  passed on both scenes (`outputs/crosshost_fr1.json`, `outputs/crosshost_fr3.json`); only then did tool take study runs
  of that scene. tool never ran `so3` runs or the `fixed` partners of `so3` runs.
- Transfer: tool reaches va directly over ssh; per-run records are pushed tool → va (small files only); big files of
  tool runs (renders, `poses.npz`, training logs) stay on tool ([discussion.md §4](discussion.md#4-execution-facts-and-revisions)).
