# Environment Setup — Nerfstudio v1.1.5 (splatfacto, gsplat 1.4.0) on RTX 4060 Ti 16GB

Written 2026-11-18 (Phase 1); Section 9 (findings after Phase 1) and the cross-links added 2026-11-19. Remote host
`tool`, workspace `/home/ryan/ws/vamr/nerfstudio`, conda env `nerfstudio`. Index of all documents:
[../README.md](../README.md); how the env is used for the runs: [training.md](training.md); evaluation:
[evaluation.md](evaluation.md).

Result in one line: the official "From source" route from nerfstudio v1.1.5
`docs/quickstart/installation.md` (python 3.8, torch 2.1.2+cu118, conda `cuda-toolkit` 11.8,
`pip install -e .`) installed **without any error and without any fix** on this host. The only
deviations from the official steps are planned ones (Section 4). gsplat's CUDA kernels are
JIT-compiled on the first call (about 3 min) for `sm_89`.

## 1. Host

| Item | Value |
|---|---|
| GPU | 1x NVIDIA GeForce RTX 4060 Ti 16 GB, compute capability 8.9 (sm_89) |
| Driver | 580.178.04 (supports CUDA runtime up to 13.0) |
| OS / kernel | Ubuntu 22.04.5 LTS / 6.8.0-149-generic |
| Compiler | system GCC / G++ 11.4.0 (used as nvcc host compiler) |
| System CUDA | none (no system `nvcc`, no `/usr/local/cuda*`); `CUDA_HOME` unset |
| Conda | miniforge, conda 26.7.2, channel `conda-forge`, `channel_priority: flexible` |
| CPU / RAM / disk | Ryzen 7 5800X (16 threads) / 31 GiB / 205 GB free before install |

Snapshot: `logs/env/00_host_snapshot_20261118_104855.txt` (script `scripts/00_host_snapshot.sh`).
Nothing system-level was changed: no apt, driver, `/usr/local` or system CUDA changes.

## 2. Quick start

Everything is in one re-runnable script. Run it in `tmux` from the workspace root (paths in the commands are
relative to it). Time: the first build on a host with empty conda/pip caches downloads ~6 GB and took 9 min,
plus ~3 min for the gsplat JIT compile; a second env built when the caches are warm downloads almost nothing
and took 4 min 37 s in total, compile included.

```bash
ssh tool
cd /home/ryan/ws/vamr/nerfstudio
tmux new-session -d -s ns_setup "bash scripts/01_setup_env.sh nerfstudio"   # env name is the 1st argument
tail -f $(ls -t logs/env/setup_nerfstudio_*.log | head -1)                    # follow the newest log
```

The tmux session ends when the script ends (success or failure), so `tmux attach` only works while it runs;
afterwards the log `logs/env/setup_<ENV_NAME>_<YYYYmmdd_HHMMSS>.log` is the record (the validation part is also
in its own `logs/env/03_verify_<ENV_NAME>_<timestamp>.log`).

- `bash scripts/01_setup_env.sh <ENV_NAME>`: if the env exists it is reused and each install step is
  re-run (pip/conda do nothing when already satisfied); then validation runs and the lock files are rewritten.
- `FORCE=1 bash scripts/01_setup_env.sh <ENV_NAME>`: delete `<ENV_NAME>` and rebuild it from scratch.
- The script clones the repo at tag `v1.1.5` if `nerfstudio/` is missing, and stops if the clone is at a
  different commit or has local changes. It refuses to run on the env name `gaussian_splatting`.
- Success is the last lines of the log: `WITNESS ALL OK`, `VERIFY OK`, a `VERSIONS ...` line and `DONE`.
  Any failing step stops the script (`set -euo pipefail`).

Afterwards, to use the env:

```bash
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
ns-train splatfacto --help
```

### 2.1 Building a second env next to the main one (e.g. for a check)

Where gsplat's JIT build goes (`torch.utils.cpp_extension._get_build_directory`, torch 2.1.2):

- `TORCH_EXTENSIONS_DIR` unset: `~/.cache/torch_extensions/py38_cu118/gsplat_cuda/`. This path depends only on
  the python and CUDA versions, **not on the env name**, so every py3.8 + cu118 env shares it.
- `TORCH_EXTENSIONS_DIR=<dir>`: `<dir>/gsplat_cuda/` (no `py38_cu118` level).

What a second env does with the shared default directory (reuse the main env's `gsplat_cuda.so`, or rebuild
over it, since its source and include paths differ) was **not tested**, to keep the main cache untouched.
To keep a second env fully separate and force a real compile, give it its own directory. Example for a test env
`ns_doccheck` (env name, tmux session and cache directory are free choices):

```bash
cd /home/ryan/ws/vamr/nerfstudio
export TORCH_EXTENSIONS_DIR=/home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck
tmux new-session -d -s ns_doccheck "TORCH_EXTENSIONS_DIR=$TORCH_EXTENSIONS_DIR bash scripts/01_setup_env.sh ns_doccheck"
```

The validation then prints a `first_access_s` of about 3 min (a compile) and a `so=` path under that directory
(`.../ext_doccheck/gsplat_cuda/gsplat_cuda.so`). Every later run in that env must export the same variable.
The LPIPS weights still go to the shared `~/.cache/torch/hub` (already populated, so nothing is downloaded);
set `TORCH_HOME=<dir>` as well to test the download too. Remove a test env with
`conda env remove -n ns_doccheck -y` and `rm -rf /home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck`.

## 3. What the script does

`scripts/01_setup_env.sh` runs the official steps in the official order:

| # | Official step (installation.md) | Script |
|---|---|---|
| 1 | `conda create --name nerfstudio -y python=3.8`; `conda activate`; `python -m pip install --upgrade pip` | same |
| 2 | `pip uninstall torch torchvision functorch tinycudann` (only when an older torch is installed) | not needed: fresh env |
| 3 | `pip install torch==2.1.2+cu118 torchvision==0.16.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118` | same (`python -m pip`) |
| 4 | `conda install -c "nvidia/label/cuda-11.8.0" cuda-toolkit` | same, plus `-y` |
| 5 | `pip install ninja git+https://github.com/NVlabs/tiny-cuda-nn/#subdirectory=bindings/torch` | **skipped** (D-1) |
| 6 | `git clone` (main) ; `cd nerfstudio` | clone of tag `v1.1.5` (D-2) |
| 7 | `pip install --upgrade pip setuptools` ; `pip install -e .` | same |
| — | — | `pip check`, then `scripts/03_verify_env.sh` (Section 5), then lock files |

### 3.1 Environment spec and hash

The spec is `scripts/env/env-spec.json` (local copy `.aris/compute/tool.nerfstudio.env-spec.json`).
Its hash, computed over the parsed JSON as in the ARIS compute-env contract:

```bash
python3 -c 'import sys,json,hashlib; s=json.dumps(json.load(open(sys.argv[1])),sort_keys=True,separators=(",",":")); print(hashlib.sha256(s.encode()).hexdigest()[:8])' scripts/env/env-spec.json
# -> 37fe5e5f
```

(The first version of the spec hashed to `6de80691`; after the tier-3 check one descriptive field, the JIT cache
path when `TORCH_EXTENSIONS_DIR` is set, was corrected. The packages and install steps did not change and the
env was not rebuilt.)

The official route pins only torch/torchvision, CUDA 11.8 and the packages nerfstudio pins itself
(`gsplat==1.4.0`, `nerfacc==0.5.2`, `opencv-python-headless==4.10.0.84`, `viser==0.2.7`, `timm==0.6.7`, ...).
All other packages resolve to the newest versions that support python 3.8 **on the day of the build**, so a
rebuild later may get different versions. The exact versions of this build are in the lock files
`logs/env/lock_nerfstudio_conda_explicit.txt` and `logs/env/lock_nerfstudio_pip_freeze.txt`.
The pip lock is the authoritative record (the independent tier-3 build gave a byte-identical pip lock). The
conda explicit lock is less stable: the tier-3 build's file had two extra lines, the conda-forge `pip-24.3.1` and
`setuptools-75.3.0` that `conda create` installs and pip then upgrades (in both envs `conda list` shows pip 25.0.1
and setuptools 75.3.4 from PyPI); re-running `conda list --explicit` later no longer listed them.

## 4. Differences from the official installation

No error occurred, so there are no fixes. The differences are:

| ID | Difference | Why | Effect |
|---|---|---|---|
| D-1 | tiny-cuda-nn not installed | splatfacto does not use it (only nerfacto-type methods do); REQUIREMENTS §3. `nerfstudio.models.splatfacto` imports and `ns-train splatfacto --help` run without it | methods that need `tinycudann` (nerfacto, instant-ngp, ...) will not run in this env |
| D-2 | repo cloned at tag `v1.1.5` (`--depth 1`, commit `6b60855`) instead of `main` | pinned version for the experiment | none for the install |
| D-3 | `-y` on `conda install ... cuda-toolkit` | the step runs unattended in tmux | same packages; `-y` only answers conda's `Proceed ([y]/n)?` prompt |
| D-4 | `python -m pip` instead of `pip` | makes sure the env's pip is used | none (same executable after `conda activate`) |

Not done (optional in the doc, not needed): `ns-install-cli` (tab completion), `pip install -e .[dev]` / `.[docs]`.

### Observations (no action taken)

These are results of the official route, recorded so later phases know about them. None of them was changed,
following the root rule "start from defaults; change only for an observed error".

1. **Two OpenCV packages.** nerfstudio pins `opencv-python-headless==4.10.0.84`, but its dependency
   `nuscenes-devkit` (1.1.9) requires `opencv-python`, which pip resolved to **5.1.0.95**. Both write the same
   `cv2` package; the one installed last wins, and `import cv2` reports **5.1.0**. `pip check` reports no
   conflict. To watch in Phase 3: nerfstudio's image loading / undistortion code then runs on OpenCV 5.1.
   Outcome for *truck*: §9.2.
2. **cuDNN warning** on the first conv in LPIPS: `UserWarning: Applied workaround for CuDNN issue, install nvrtc.so`
   (torch 2.1.2, `Conv_v8.cpp:80`). LPIPS gives correct values (`lpips(a,a)=0`); no action.
3. **Size.** The conda `cuda-toolkit` metapackage installs the full CUDA 11.8 toolkit (3.2 GB download,
   including Nsight); the env is **14 GB**.
4. **torch has no sm_89 kernels.** `torch.cuda.get_arch_list()` of the 2.1.2+cu118 wheel is
   `sm_37 … sm_86, sm_90`; torch itself runs on the 4060 Ti through sm_86 binary compatibility. gsplat is
   compiled natively for sm_89 (Section 5).
5. **Weights cache is shared.** LPIPS downloads AlexNet to the default torch hub `~/.cache/torch/hub/checkpoints/`,
   which already holds the VGG weights used by the 3dgs sub-experiment. Only a new file was added; nothing
   existing was changed.

### Changes to official code

None. `git -C nerfstudio status --porcelain` is empty after install and after validation (checked by
`scripts/03_verify_env.sh`). `pip install -e .` writes `nerfstudio/nerfstudio.egg-info/`, which the repo's
`.gitignore` already ignores. gsplat is used as installed from PyPI; its JIT build writes only to the cache
directory, never into site-packages.

## 5. Validation

`scripts/03_verify_env.sh <ENV_NAME>` (called by the setup script; can be run alone, read-only w.r.t. the repo):

**Tier 1 — imports and CLI**
- `import torch, torchvision, nerfstudio, gsplat, torchmetrics, cv2, numpy` and
  `from nerfstudio.models.splatfacto import SplatfactoModel` → `IMPORT OK ...` with all versions.
- `pip check` → `No broken requirements found.`
- `ns-train splatfacto --help` (507 lines) and `ns-train splatfacto colmap --help` run.
- LPIPS: `LearnedPerceptualImagePatchSimilarity(normalize=True)`, the exact call in
  `nerfstudio/models/splatfacto.py:296` (default `net_type="alex"`), instantiated on GPU so torchmetrics
  downloads the weights with its own loader. Result: `LPIPS OK net=alex normalize=True lpips(a,b)=0.018572 lpips(a,a)=0.000000`.
  Weights: AlexNet backbone `~/.cache/torch/hub/checkpoints/alexnet-owt-7be5be79.pth` (`du -sh`: 234M,
  244,408,911 B); the LPIPS linear layers are bundled in the torchmetrics wheel
  (`site-packages/torchmetrics/functional/image/lpips_models/alex.pth`, 6,009 B).

**Tier 2 — GPU kernel witness** (`scripts/02_kernel_witness.py`)
- Calls `gsplat.rasterization` forward + backward on 5,000 seeded random Gaussians (anisotropic scales,
  SH degree 3) with the same arguments splatfacto passes (`packed=False`, `near_plane=0.01`, `far_plane=1e10`,
  `render_mode="RGB+ED"`, `sparse_grad=False`, `absgrad=True`), for `rasterize_mode` `classic` and `antialiased`.
- Checks: output shapes, all values finite, non-empty render, non-zero finite gradients for means, quats,
  scales, opacities and SH, non-zero `absgrad`. Prints `WITNESS ALL OK`.
- Reports where gsplat's CUDA backend comes from. Result on this host:
  - **JIT**, not a prebuilt wheel: the PyPI `gsplat-1.4.0` package has no compiled `gsplat.csrc`, so
    `gsplat/cuda/_backend.py` compiles `gsplat/cuda/csrc/*.cu` with `torch.utils.cpp_extension.load` on the
    first CUDA call (`MAX_JOBS=10` set by gsplat, flags `-O3 --use_fast_math`).
  - Cache: `~/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so` (directory 26 MB).
  - First call with a cold cache: **173.5 s** (compile); later calls: 0.3 s.
  - nvcc used: `$CONDA_PREFIX/bin/nvcc` (11.8.89); torch found `CUDA_HOME=$CONDA_PREFIX` by itself.
  - Architecture actually compiled (from `build.ninja`): `-gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89`.
    `TORCH_CUDA_ARCH_LIST` was unset, so torch took the arch of the visible GPU.

Witness output (`logs/env/03_verify_nerfstudio_20261118_110319.log`):

```
WITNESS gsplat_backend origin=JIT so=/home/ryan/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so first_access_s=0.3
WITNESS gsplat_jit_gencode -gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89
WITNESS gsplat.rasterization mode=classic render=(1, 120, 160, 4) visible=5000 rgb_mean=0.187490 alpha_mean=0.364224 finite=True grad_abs_sum={means: 2.133, quats: 0.1313, scales: 0.2346, opac: 0.07099, sh: 1.033} absgrad_sum=0.1625
WITNESS gsplat.rasterization mode=antialiased render=(1, 120, 160, 4) visible=5000 rgb_mean=0.178664 alpha_mean=0.347590 finite=True grad_abs_sum={means: 2.03, quats: 0.1759, scales: 0.3047, opac: 0.07779, sh: 0.9839} absgrad_sum=0.1727
WITNESS ALL OK
```

(The compile itself, `first_access_s=173.5`, is in `logs/env/03_verify_nerfstudio_20261118_105939.log`; that run
used isotropic test scales, for which the quats gradient is ~1e-7. The witness was then changed to anisotropic
scales so the rotation gradient is meaningful.)

**Tier 3 — fresh agent follows this document**: see Section 8.

## 6. Final versions

| Component | Version |
|---|---|
| python | 3.8.20 (conda-forge) |
| torch / torchvision | 2.1.2+cu118 / 0.16.2+cu118 (pip, download.pytorch.org) |
| CUDA runtime (torch) / cuDNN | 11.8 / 8.7.0 |
| nvcc (in env) | 11.8.89 (`nvidia/label/cuda-11.8.0::cuda-toolkit 11.8.0`; the script's `VERSIONS` line prints the release, `nvcc=11.8`) |
| gcc (system, host compiler) | 11.4.0 |
| nerfstudio | 1.1.5 (editable, tag v1.1.5, commit 6b60855) |
| gsplat | 1.4.0 (PyPI, JIT-compiled for sm_89) |
| torchmetrics / pytorch-msssim | 1.5.2 / 1.0.0 |
| numpy / opencv (`cv2`) | 1.24.4 / 5.1.0 (see Observation 1) |
| nerfacc / viser / tyro / tensorboard | 0.5.2 / 0.2.7 / 1.0.17 / 2.14.0 |
| pip / setuptools | 25.0.1 / 75.3.4 |
| driver | 580.178.04 |

## 7. Attempt log

| # | When | What | Log | Result |
|---|---|---|---|---|
| 1 | 2026-11-18 10:49–10:58 | official steps verbatim (`scripts/01a_official_attempt.sh`) | `logs/env/01a_official_attempt_nerfstudio_20261118_104905.log` | all steps OK, 9 min |
| 2 | 10:58 | first validation | `logs/env/03_verify_nerfstudio_20261118_105851.log` | stopped in the LPIPS check: bug in **our** script (`lp.net_type` does not exist in torchmetrics 1.5.2); weights had downloaded. Fixed in the script |
| 3 | 10:59–11:02 | validation again (cold gsplat cache) | `logs/env/03_verify_nerfstudio_20261118_105939.log` | `WITNESS ALL OK`, JIT compile 173.5 s |
| 4 | 11:03 | `scripts/01_setup_env.sh nerfstudio` on the existing env (anisotropic witness) | `logs/env/setup_nerfstudio_20261118_110309.log` | all steps no-op, `VERIFY OK`, lock files written |
| 5 | 11:06–11:11 | tier 3: fresh agent, test env `ns_doccheck`, own `TORCH_EXTENSIONS_DIR` (Section 8) | `logs/env/setup_ns_doccheck_20261118_110636.log`, `logs/env/03_verify_ns_doccheck_20261118_110759.log` | build OK, real compile 173.2 s; env and cache deleted afterwards |

Guard: before Phase 1 the `gaussian_splatting` env and the 3dgs workspace were fingerprinted
(`logs/env/00_guard_before.txt`: sha256 of its `conda list --explicit` and `pip freeze`, newest mtime under
`/home/ryan/ws/vamr/3dgs` excluding data) and again after the tier-3 check (`logs/env/00_guard_after.txt`).
All three values are identical.

## 8. Fresh-agent reproduction report

A fresh agent with no context got only this document and the ledger entry, built `ns_doccheck` by Section 2.1,
checked the claims, and deleted the test env and its cache afterwards.

- **Build**: all steps OK, no fix needed; `WITNESS ALL OK`, `VERIFY OK`, `DONE`. 4 min 37 s in total (warm
  conda/pip caches).
- **Real compile in the separate cache**: `so=/home/ryan/ws/vamr/nerfstudio/.cache/ext_doccheck/gsplat_cuda/gsplat_cuda.so`,
  `first_access_s=173.2` (`.ninja_log` spans 172.8 s), `-gencode=arch=compute_89,code=compute_89 -gencode=arch=compute_89,code=sm_89`,
  nvcc `/home/ryan/miniforge3/envs/ns_doccheck/bin/nvcc`.
- **Same result**: witness numbers identical to Section 5 to all printed digits; `VERSIONS` / `IMPORT OK` identical;
  pip lock byte-identical (244 lines); conda lock differs only by the two superseded pip/setuptools lines (Section 3.1).
- **Divergences found and fixed in this document** (all doc-only; no script or env change):

| # | Doc said | Reality | Fix |
|---|---|---|---|
| 1 | JIT cache is `$TORCH_EXTENSIONS_DIR/py38_cu118/gsplat_cuda` | with the variable set it is `$TORCH_EXTENSIONS_DIR/gsplat_cuda`; the `py38_cu118` level is only added to the default root (confirmed in torch source) | §2.1 rewritten; spec field corrected (hash `6de80691` → `37fe5e5f`) |
| 2 | a 2nd env "would silently reuse" the main `.so`, and also "compiles again into the default cache" (contradiction) | not tested | §2.1 now says the shared default path is a fact and the reuse/rebuild behaviour is untested |
| 3 | `00_guard_after.txt` cited but did not exist | written after the check; identical to before | §7 |
| 4 | D-3: "the CUDA EULA notice is printed and accepted" | no EULA text in any log; `-y` only answers `Proceed ([y]/n)?` | D-3 corrected |
| 5 | conda explicit lock presented as the exact record | not stable between identical builds | §3.1 note |
| 6 | "~6 GB, ~10 min" | true only with empty caches; warm: 4 min 37 s | §2 |
| 7 | §6 nvcc 11.8.89 vs `VERSIONS nvcc=11.8` | both true (release vs full version) | §6 note |
| 8 | `<name>` placeholder used for env, session and cache | ambiguous | §2.1 uses a concrete example |
| 9 | §2.1 had no `cd` | relative script path needs the workspace root | `cd` added |
| 10 | `tmux attach` shown | session ends with the script; only the log remains | §2 |
| 11 | §2.1 silent on `TORCH_HOME` | LPIPS weights shared, no download tested | §2.1 note |

Confirmed unchanged: hash command output, clean `git status` (HEAD `6b60855`), the host table, `pip check`,
507 help lines, LPIPS values and weight sizes, Observations 1–5 in Section 4.
The revised document was not re-run by a second fresh agent (the changes are wording and one path; no step changed).

## 9. Findings after Phase 1

Found while preparing and running the experiments (Phases 3–4). Nothing in the env was changed because of them.

### 9.1 JPEG decoding differs between the two envs

**Observed.** The two conda envs decode the *truck* JPGs to different pixels:

| Env | Pillow | JPEG library | Decode of the 32 test JPGs vs E0's GT PNGs |
|---|---|---|---|
| `gaussian_splatting` (official 3DGS, E0) | 9.2.0 | IJG libjpeg 9.0 (not turbo) | identical |
| `nerfstudio` (this env) | 10.4.0 | libjpeg-turbo, API 6.2 | different |

- Probes (read-only): `scripts/06_gt_decode_probe.py` (first 4 test views, log `logs/data/06_gt_decode_probe.txt`) and
  `scripts/07_decode_diff_all.py` (all images, log `logs/data/07_decode_diff_all.jsonl`).
- In this env **all 251 images** decode differently from libjpeg 9. Over the 32 test views: 61.5% of pixels differ on
  average, mean |Δ| 0.665 levels (of 255), max 42 levels; per channel mean |Δ| R 0.72 / G 0.41 / B 0.86; the mean
  signed difference is about 0. All files are 4:2:0 chroma-subsampled; the larger R/B differences fit a different
  chroma upsampling in the two libraries, which was not investigated further.
- nerfstudio 1.1.5 requires `Pillow>=10.3.0`, so this env cannot use Pillow 9.2.

**Consequences.**
- nerfstudio trains on the libjpeg-turbo decode, official 3DGS on the libjpeg 9 decode: the two implementations see
  slightly different input pixels ([discussion.md §1.3](discussion.md#13-jpeg-decoding-of-the-input-images)).
- The unified evaluation needed a GT decision (D3): main table on E0's GT bytes, plus a {E0, N0} × {two GTs}
  sensitivity table ([evaluation.md §3](evaluation.md#3-which-gt-pixels-decision-d3),
  [results.md §3](results.md#3-gt-decoder-sensitivity-22)).
- Every run confirms which pixels nerfstudio used: the libjpeg-turbo GT written by the export equals nerfstudio's own
  cached uint8 image (part of check 11).

### 9.2 Two OpenCV packages: outcome

Still as in Observation 1: `opencv-python` 5.1.0.95 and `opencv-python-headless` 4.10.0.84 are both installed and
`import cv2` gives 5.1.0. In nerfstudio 1.1.5 the RGB images are read with Pillow; `cv2` is used by
`full_images_datamanager.py` to undistort images **only if a camera has non-zero distortion parameters**
(`if np.any(distortion_params)`), and by `data_utils.get_depth_image_from_path` to read depth images
(`cv2.imread(..., cv2.IMREAD_ANYDEPTH)`) and resize them.

- *truck* is PINHOLE without distortion (M0a and check 02 confirm it on every run) and has no depth images, so
  neither path ran in these experiments (from reading the source; consistent with no cv2 message in any log).
- For WP1 (RGB-D, possibly distorted cameras) both paths would run on OpenCV 5.1.0 instead of the pinned 4.10.0.84.
  Not tested.

### 9.3 gsplat JIT binary and the runtime warning

- Every run used the JIT binary compiled in Phase 1 (`~/.cache/torch_extensions/py38_cu118/gsplat_cuda/gsplat_cuda.so`,
  sha256 `b12764ef082653bd07993da959db46eb9770f643dfac7a812a1eb0939d08a10a`): no compile message in any training log
  and the same sha256 before and after each run (check 14). `scripts/60_code_state.sh` pins the same value.
- The cuDNN warning of Observation 2 (`Applied workaround for CuDNN issue, install nvrtc.so`) also appears once in
  each training log, from the splatfacto model code. It was not investigated further.
