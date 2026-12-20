# Training: data, parameters, memory plan and commands

Prerequisite: the environment from [environment.md](environment.md) (`gaussian_splatting`, spec
hash `e175637c`). How the outputs are evaluated is in [evaluation.md](evaluation.md); the numbers
are in [results.md](results.md).

## 1. Data

**Official.** The official README links the COLMAP-processed Tanks&Temples + Deep Blending archive
`tandt_db.zip` (`https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/datasets/input/tandt_db.zip`).
We use only the *truck* scene, as distributed: `tandt/truck/images/` (251 JPEGs) and
`tandt/truck/sparse/0/` (COLMAP model). No re-run of COLMAP, no `convert.py`.

**Our script.** `scripts/10_get_data.sh` downloads from that URL only, unzips to
`data/tandt_db/`, checks that `truck/images` and `truck/sparse/0` exist, and writes
`data/tandt_db/DATA_MANIFEST.json` once. After that the manifest is only read and checked, never
rewritten. Log: `logs/data/get_tandt_db_<timestamp>.log`.

| Item | Value (from `DATA_MANIFEST.json`) |
|---|---|
| zip sha256 | `816e62f22a161abbfe841d2a6b10cdf036e297c9fa289b3bfeee9c6ec526d7e1` |
| zip size | 682,628,995 bytes |
| truck images | 251, all 979×546 |
| truck file digest (images/ + sparse/0) | `2a4b69404447089405185a6f3ded714e940416e2004f0d1e1418d78ea2424c90` |

On first load the official reader writes `sparse/0/points3D.ply` (derived from `points3D.bin`).
It is left out of the digest.

**Observed.** The images are 979 px wide. The official loader (`-r -1`, the default) only
downscales images wider than 1600 px, so *truck* is trained at its stored resolution. Our plan
had wrongly expected a downscale; the error is noted in the plan's erratum.

## 2. Parameters

### 2.1 Official defaults used unchanged (E0)

E0 passes nothing to `train.py` except `-s`, `-m` and `--eval`. The main defaults that apply
(from `arguments/__init__.py` and `train.py` at `54c035f`):

| Group | Parameter | Default |
|---|---|---|
| Model | `sh_degree` | 3 |
| Model | `resolution` (`-r`) | -1 (downscale only above 1600 px wide) |
| Model | `data_device` | cuda |
| Model | `white_background` | False |
| Optimisation | `iterations` | 30,000 |
| Optimisation | `position_lr_init` → `position_lr_final` | 1.6e-4 → 1.6e-6 (over 30,000 steps) |
| Optimisation | `feature_lr` / `opacity_lr` / `scaling_lr` / `rotation_lr` | 0.0025 / 0.025 / 0.005 / 0.001 |
| Optimisation | `lambda_dssim` | 0.2 (loss = 0.8·L1 + 0.2·D-SSIM) |
| Densification | `densify_from_iter` / `densify_until_iter` | 500 / 15,000 |
| Densification | `densification_interval` | 100 |
| Densification | `densify_grad_threshold` | 0.0002 |
| Densification | `percent_dense` | 0.01 |
| Densification | `opacity_reset_interval` | 3000 |
| Optimiser | `optimizer_type` | default (Adam) |
| Logging | `--test_iterations` / `--save_iterations` | 7000 30000 / 7000 30000 |
| Seed | `safe_state()` | `random`, `numpy`, `torch` all seeded with 0 |

The recorded `cfg_args` of E0 (`outputs/E0_truck_default/cfg_args`) confirms `eval=True`,
`resolution=-1`, `sh_degree=3`, `data_device='cuda'`, `images='images'`, `depths=''`.

### 2.2 What we passed on top

| Run | Extra `train.py` arguments | Why |
|---|---|---|
| all | `--eval` | Official flag that holds out every 8th image as the test set (see [evaluation.md §1](evaluation.md#1-traintest-split)). Without it there is no test set |
| M0_smoke(_r2) | `--iterations 1000` | Pipeline check only |
| E0_truck_default | none | Main result |
| E0b_truck_curves | `--test_iterations 500 1000 … 30000` (60 values) | Evaluation curve. The official `training_report` runs under `torch.no_grad()` and draws no random numbers; `--save_iterations` is unaffected |

The wrapper accepts only a whitelist of extra arguments (`--iterations`, `-r/--resolution`,
`--densify_grad_threshold`, `--densify_until_iter`, multi-value `--test_iterations`) and never
lets them override `-s`, `-m`, `--eval`, `-i` or `-d`. The whitelist exists so that the planned
memory-adaptation runs could change exactly one parameter each.

## 3. Memory plan for 16 GB

The plan (`3dgs-reproduce/refine-logs/EXPERIMENT_PLAN.md`, milestone M2) fixed the order in
advance: start from official defaults, and change something only after an observed CUDA OOM,
one change per run. E1 would add only `-r 2` (lower resolution). E2 would change only
`--densify_grad_threshold 0.0004`, then, if still OOM, separately `--densify_until_iter 10000`.
E3 would be the smallest combination that runs. Fewer iterations would be considered last, and
only after asking.

**Observed.** E0 completed with `num_ooms=0` and `num_alloc_retries=0`. The training peak was
8005 MiB (nvidia-smi) of 16380 MiB, so E1–E3 were **not run**. For this scene and this machine,
the official default configuration is the 16 GB configuration. This says nothing about larger
scenes, and we have no 24 GB run to compare against. Memory figures and their definitions:
[results.md §2](results.md#2-main-result-e0) and [evaluation.md §4](evaluation.md#4-time-and-memory-measurement).

## 4. Running an experiment

### 4.1 Plain official commands

This is all the wrapper runs, apart from the paths and our instrumentation:

```bash
source ~/miniforge3/etc/profile.d/conda.sh && conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting
python train.py   -s /home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck -m /home/ryan/ws/vamr/3dgs/outputs/<run> --eval
python render.py  -m /home/ryan/ws/vamr/3dgs/outputs/<run>
python metrics.py -m /home/ryan/ws/vamr/3dgs/outputs/<run>
```

### 4.2 Our wrapper (what we actually ran)

```bash
cd /home/ryan/ws/vamr/3dgs
tmux new-session -d -s e0  "scripts/20_run_3dgs.sh E0_truck_default"
tmux new-session -d -s e0b "scripts/20_run_3dgs.sh E0b_truck_curves --test_iterations 500 1000 1500 2000 2500 3000 3500 4000 4500 5000 5500 6000 6500 7000 7500 8000 8500 9000 9500 10000 10500 11000 11500 12000 12500 13000 13500 14000 14500 15000 15500 16000 16500 17000 17500 18000 18500 19000 19500 20000 20500 21000 21500 22000 22500 23000 23500 24000 24500 25000 25500 26000 26500 27000 27500 28000 28500 29000 29500 30000"
```

The exact command lines that ran are the first lines of `logs/train/<run>/wrapper.log`.
`scripts/20_run_3dgs.sh RUN [extra args]` does the following (all **our** code, outside the official repo):

1. Takes a GPU lock (`flock`), so only one job runs at a time. Refuses if `outputs/RUN` or
   `logs/train/RUN` already exists, or if any process is using the GPU.
2. **Preflight** (`scripts/collect_run.py pre`): official repo at `54c035f` with clean tracked
   files and the expected submodule commits; env hash `e175637c` and live `pip freeze` /
   `conda list` equal to the lock files; sha256 of the built extension `.so` files; GPU model
   and 16 GB; data digest equal to the manifest; extra arguments on the whitelist.
3. Starts an `nvidia-smi` sampler (0.5 s, whole-device memory, nvidia-smi's own timestamps).
4. Runs `train.py`, `render.py`, `metrics.py` in turn through `scripts/gs_runpy.py`. This runs
   each official script unchanged as `__main__` via `runpy`, with the same cwd, `sys.argv` and
   `sys.path[0]` as a plain `python train.py`. At the end, or on an exception, it records
   `torch.cuda.max_memory_allocated/reserved` and the OOM count. Each stage is `tee`d to
   `logs/train/RUN/<stage>.log` with its exit code and wall time in `stages.tsv`.
5. **Post** (`scripts/collect_run.py post`): extracts curves and metadata and runs the 15
   checks listed in [evaluation.md §5](evaluation.md#5-automatic-run-checks). The wrapper
   exits 0 only if the pipeline and all checks passed.

### 4.3 Files a run produces

| Path | Owner | Content |
|---|---|---|
| `outputs/RUN/point_cloud/iteration_{7000,30000}/point_cloud.ply` | official | Trained Gaussians |
| `outputs/RUN/{cfg_args,cameras.json}` | official | Model parameters; camera list (test then train) |
| `outputs/RUN/events.out.tfevents.*` | official | TensorBoard scalars (loss, iter_time, evaluations) |
| `outputs/RUN/{test,train}/ours_30000/{renders,gt}/` | official | PNGs from `render.py` |
| `outputs/RUN/{results,per_view}.json` | official | Metrics from `metrics.py` |
| `outputs/RUN/_wrap/` | ours | `run_meta.json`, `summary.json`, `<stage>_torch_mem.json`, three render-vs-GT comparison PNGs |
| `logs/train/RUN/{train,render,metrics,wrapper}.log` | ours (tee) | Full console output |
| `logs/train/RUN/stages.tsv` | ours | Start/end epoch and exit codes per stage |
| `logs/train/RUN/loss.csv`, `loss_ema.csv` | ours (from official TB / log) | Per-iteration L1, total loss, iter_time; tqdm EMA loss |
| `logs/train/RUN/eval.csv`, `eval_tb.csv` | ours (from official log / TB) | In-training evaluations (`eval_tb.csv` only since E0b) |
| `logs/train/RUN/vram.csv`, `vram_by_iter.csv` | ours | nvidia-smi samples; same samples mapped to iteration numbers (`scripts/31_vram_by_iter.py`) |
| `logs/train/RUN/test_views.txt` | ours | Test image names of this run |

**TensorBoard.** The official `train.py` writes TensorBoard only if it can import it. The
official environment does not include it, so we added `tensorboard==2.11.2` and `six==1.16.0`
([environment.md](environment.md) §3.2).
Without `six`, the import fails with an `ImportError` that `train.py` catches, and logging is
silently switched off.

**Observed log buffering.** When stdout is a pipe, the official `print` output is block-buffered.
In E0 even the 7k evaluation line appeared in `train.log` only at the end of training. The
collector reads the complete log after the run, so results are not affected, but these lines
cannot be used for live monitoring and could be lost on a hard crash. Setting
`PYTHONUNBUFFERED=1` in the wrapper would fix this without touching official code. It has not
been done.

## 5. Run time

| Run | train | render | metrics | Source |
|---|---|---|---|---|
| M0_smoke_r2 (1000 it) | 44.7 s | 88.9 s | 38.7 s | `logs/train/M0_smoke_r2/summary.json` |
| E0_truck_default | 2583 s (43.1 min) | 94 s | 39 s | `logs/train/E0_truck_default/summary.json` |
| E0b_truck_curves | 2769 s | 94 s | 39 s | `logs/train/E0b_truck_curves/summary.json` |

E0b's training time includes 58 more evaluations and is not comparable with E0. The first
`metrics.py` on a new host also downloads the VGG16 and LPIPS weights (528 MB for VGG16, a few
minutes; this happened in `M0_smoke`).
