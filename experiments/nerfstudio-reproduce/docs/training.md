# Training: data, split, commands and what is recorded

How each run was produced. The environment is in [environment.md](environment.md); how the outputs are
scored and checked is in [evaluation.md](evaluation.md); the numbers are in [results.md](results.md).
All paths are relative to the workspace root `/home/ryan/ws/vamr/nerfstudio` unless they start with `/`.

## 1. Data

**Official data, shared.** `data/tandt_db` is a symlink to `/home/ryan/ws/vamr/3dgs/data/tandt_db`, the
official `tandt_db` download used by the official 3DGS run E0. Nothing is copied. *truck* has 251 JPG images
of 979×546 in `tandt/truck/images/` and a COLMAP model in `tandt/truck/sparse/0/`.

The data is treated as read-only. Its identity is the *truck* digest from `/home/ryan/ws/vamr/3dgs/data/tandt_db/DATA_MANIFEST.json`
(`2a4b69404447089405185a6f3ded714e940416e2004f0d1e1418d78ea2424c90`, a sha256 over the sorted
`(relative path, file sha256)` list of `images/` and `sparse/0/`, excluding the `points3D.ply` that official
3DGS wrote earlier). The collector recomputes it before and after every run and fails if it changed
(check 04, [evaluation.md §6](evaluation.md#6-the-run-checks)).

## 2. Train/test split

**Official (nerfstudio v1.1.5).** The colmap dataparser defaults are `eval_mode="interval"`,
`eval_interval=8`: images are ordered by COLMAP image ID and every image with `idx % 8 == 0` is a test view.

**Same split as E0.** For *truck* the COLMAP image-ID order equals the file-name order
(`scripts/00_check_split_order.py`, log `logs/data/00_check_split_order.txt`), so nerfstudio selects the same
**219 train / 32 test** views as official 3DGS (`llffhold=8` on sorted names). The reference list is the
official split file `/home/ryan/ws/vamr/3dgs/outputs/SPLIT_truck_llffhold8.txt` (32 names, `000001.jpg`,
`000009.jpg`, …, `000249.jpg`).

**Checked on real runs, not only by reading the source.** M0a writes the test names nerfstudio actually uses
(`logs/train/M0a_dataparser/test_names.txt`); every training run writes the names of the views it exports
(`logs/train/<run>/names.txt` and `outputs/<run>/unified/names.txt`). Each must equal the split file line by
line (check 03). All of them do; the audit compares their sha256 ([evaluation.md §7](evaluation.md#7-independent-re-checking)).

## 3. Camera size mismatch and the D2 setup

**The problem (official behaviour).** *truck*'s `sparse/0/cameras.bin` is one PINHOLE camera of **1957×1091**
(fx 1163.2547, fy 1156.2804, cx 978.5, cy 545.5), but the images are **979×546**. Official 3DGS uses the COLMAP
size only to compute the field of view and renders at the image size, so it is not affected. nerfstudio's
colmap dataparser builds cameras with the COLMAP size; its automatic downscale factor, chosen from the image
size, is 1. The default setup then fails the assertion that image size equals camera size
(`nerfstudio/data/datamanagers/full_images_datamanager.py:207`). **The default command does not run on this data.**

**Our change: option A (decision D2).** No code change and nothing written into the data:

1. `bash scripts/05_make_truck_ns.sh` creates `data/truck_ns/` holding exactly three symlinks
   (log `logs/data/05_make_truck_ns.txt`):

   | Link | Target |
   |---|---|
   | `data/truck_ns/images` | `/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/images` |
   | `data/truck_ns/images_2` | the same `images/` directory |
   | `data/truck_ns/sparse` | `/home/ryan/ws/vamr/3dgs/data/tandt_db/tandt/truck/sparse` |

   The script is idempotent and fails if `truck_ns` is itself a symlink, contains anything else, or a link
   points elsewhere.
2. Every nerfstudio command uses the dataparser arguments
   `colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil`.
   With factor 2 and rounding `ceil`, the cameras become 979×546 and fx, fy, cx, cy are halved; the dataparser
   reads the images from `images_2/`, which are the original 979×546 images.

**Effect on the intrinsics (observed, M0a, `logs/train/M0a_dataparser/intrinsics_table.md`).** Official 3DGS
renders with the focal length scaled by image size / COLMAP size and the principal point at the image centre;
nerfstudio uses the halved COLMAP values:

| | nerfstudio (D2-A, measured) | official 3DGS equivalent at render time | difference |
|---|---|---|---|
| fx | 581.6274 | 581.9246 | −0.051% |
| fy | 578.1402 | 578.6701 | −0.092% |
| cx | 489.2500 | 489.5000 | −0.250 px |
| cy | 272.7500 | 273.0000 | −0.250 px |

This is one of the recorded, unisolated differences between N0 and E0 ([discussion.md §1](discussion.md#1-differences-from-official-3dgs)).

### 3.1 Why every nerfstudio command runs with `</dev/null`

nerfstudio's colmap dataparser decides whether downscaled images exist only by checking that the folder
`images_2/` exists. If it does not, it asks on the terminal whether to create the downscaled images and then
writes them into `images_2/`. Here `images_2/` **is the original image directory**, so an answered prompt
could write into the shared data. To make that impossible:

- every nerfstudio command (ns-train, ns-eval, our export, M0a) runs with stdin = `/dev/null`;
- `scripts/ns_runpy.py`, `scripts/collect_run.py` and `scripts/10_check_ns_dataparser.py` refuse to start
  unless stdin is `/dev/null` and the working directory is the workspace root (a non-tty pipe could still
  answer a prompt, so "not a terminal" is not enough; `config.yml` stores relative paths, hence the root);
- check 01 greps every stage log for the prompt texts (`Would you like to downscale`,
  `Downscaled images do not exist`), and check 04 compares the data digest and the `images/` / `sparse/`
  stat digests before and after.

No prompt text appeared in any run, and the data never changed.

## 4. Training settings

**Official defaults, unchanged.** Every run uses nerfstudio's preset (`splatfacto`) with its defaults. The
wrapper adds only output naming and the D2 dataparser arguments:

| Wrapper-set argument | Value | Why |
|---|---|---|
| `--vis` | `tensorboard` | headless host: no web viewer; writes TensorBoard logs instead. Changes no training parameter |
| `--output-dir` / `--experiment-name` / `--timestamp` | `outputs` / `<run>` / `run` | fixed run directory `outputs/<run>/splatfacto/run/` |
| dataparser | `colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil` | D2 (§3) |
| `--max-num-iterations` | `1000` | `M0_smoke` only |
| `--pipeline.model.camera-optimizer.mode` | `SO3xR3` | `N2_truck_camopt` only |

**Defaults kept (checked on every run).** After training, the collector reads the run's `config.yml` and
compares these fields with nerfstudio's own preset and dataparser defaults (`config_matches_plan`). The values
below are N0's `config.yml` (`logs/train/N0_truck_default/run_meta.json`, `config_key_fields`); N0b is
identical and N2 differs only in `camera_optimizer_mode`:

| Field | Value | Field | Value |
|---|---|---|---|
| `max_num_iterations` | 30000 | `seed` (`machine.seed`) | 42 |
| `mixed_precision` | false | `steps_per_save` | 2000 (`save_only_latest_checkpoint` true) |
| `steps_per_eval_image` | 100 (one test image) | `steps_per_eval_all_images` | 1000 (all 32 test images) |
| `eval_mode` / `eval_interval` | interval / 8 | `load_3D_points` | true |
| `auto_scale_poses` | true | `orientation_method` / `center_method` | up / poses |
| `cache_images` / `cache_images_type` | gpu / uint8 | `camera_optimizer.mode` | off |
| `background_color` | random (training) | `sh_degree` | 3 |
| `num_downscales` / `resolution_schedule` | 2 / 3000 | `use_bilateral_grid` | false |
| `cull_alpha_thresh` | 0.1 | `densify_grad_thresh` | 0.0008 |
| `steps_per_log` / `max_buffer_size` | 10 / 20 | | |

Three consequences of the defaults matter for comparisons with E0:

- With `num_downscales=2` and `resolution_schedule=3000`, training runs at 1/4 resolution for steps 0–3k,
  1/2 for 3k–6k, then full resolution.
- nerfstudio evaluates during training by default (one image every 100 steps, all 32 every 1000 steps) and
  saves every 2000 steps; the training wall time and peak memory include this. E0 evaluated only at 7k and 30k.
  See [results.md §5](results.md#5-time-memory-and-gaussian-count).
- The final checkpoint is `step-000029999.ckpt` (30k updates, steps 0–29999); E0's is labelled iteration 30000.

## 5. The run wrapper

`scripts/20_run_ns.sh RUN METHOD [extra args]` runs one experiment end to end. It only adds instrumentation
around unchanged nerfstudio and official-3DGS entry points.

**Guards before anything runs.**
- One GPU job at a time: it takes `.gpu.lock` here and the 3dgs workspace's `.gpu.lock` (opened read-only).
- `mkdir outputs/<run>` and `mkdir logs/train/<run>`: fails if either exists. **A run is never overwritten.**
- `collect_run.py pre` (preflight): the run name must be one of the planned profiles and the method and extra
  arguments must match it exactly; nerfstudio HEAD = `6b60855`, clone clean; 3dgs HEAD = `54c035f`, tracked
  files clean; active env = spec hash `37fe5e5f` and identical to the lock files; one RTX 4060 Ti, no compute
  process on the GPU; data digest = manifest = the fixed value; 251 images of 979×546; split file has 32 names;
  the D2 symlinks are correct; the gsplat JIT binary exists (its sha256 is recorded).

**Planned profiles.** `scripts/collect_run.py`:

```python
PROFILES = {
    "M0_smoke": ("splatfacto", {"max-num-iterations": 1000}),
    "M0_doccheck": ("splatfacto", {"max-num-iterations": 1000}),   # added 2026-11-19 for the documentation check
    "N0_truck_default": ("splatfacto", {}),
    "N0b_truck_rerun": ("splatfacto", {}),
    "N2_truck_camopt": ("splatfacto", {"pipeline.model.camera-optimizer.mode": "SO3xR3"}),
    "N1_truck_big": ("splatfacto-big", {}),
}
```

Only `--max-num-iterations <int>` and `--pipeline.model.camera-optimizer.mode off|SO3xR3` are accepted as
extra arguments (`ALLOWED_EXTRA`). A new run (for example a repeat) needs a new entry in `PROFILES`; that is a
change to our script and is logged in the project's `PROGRESS_LOG.md` (the only such change so far is
`M0_doccheck`, one inserted line; the file before it is kept as `doccheck_20261119/collect_run.py.orig`).
`scripts/tests/test_offline.py` checks that every profile parses.

**Stages** (each with stdin `</dev/null`, output `tee`d to `logs/train/<run>/<stage>.log`, start/end time and
exit codes appended to `logs/train/<run>/stages.tsv`). An nvidia-smi sampler (`--query-gpu=timestamp,memory.used,utilization.gpu`,
every 500 ms, `stdbuf -oL`) writes `logs/train/<run>/vram.csv` from 3 s before training to 3 s after the last stage.

| Stage | Command (as run by the wrapper) |
|---|---|
| `train` | `python scripts/ns_runpy.py --stats outputs/<run>/_wrap/train_torch_mem.json -- ns-train <method> --vis tensorboard --output-dir outputs --experiment-name <run> --timestamp run [extra] colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil` |
| `ns_eval` | `python scripts/ns_runpy.py --stats outputs/<run>/_wrap/ns_eval_torch_mem.json -- ns-eval --load-config outputs/<run>/splatfacto/run/config.yml --output-path logs/train/<run>/ns_eval.json` |
| `render` | `python scripts/30_render_test_png.py --config outputs/<run>/splatfacto/run/config.yml --out outputs/<run>/unified --out-turbo outputs/<run>/unified_gt_turbo --report logs/train/<run>/render_export.json --names-out logs/train/<run>/names.txt` |
| `metrics` | `(conda activate gaussian_splatting && cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/nerfstudio/outputs/<run>/unified)` |
| `metrics_gt_turbo` | the same on `outputs/<run>/unified_gt_turbo` |
| (collect) | `python scripts/collect_run.py post --run <run> --method <method> --out outputs/<run> --logdir logs/train/<run> --pipeline-exit <rc>` |

- `ns_runpy.py` calls `nerfstudio.scripts.train:entrypoint` / `eval:entrypoint` in-process, exactly as the
  console scripts do, and records `torch.cuda.max_memory_allocated/reserved` at exit (also on an exception).
  Nothing is patched.
- If training fails, the later stages are skipped; if the PNG export or one of its assertions fails,
  `metrics.py` is not run. The collector always runs and always writes `run_meta.json` / `summary.json`.
- The wrapper exits 0 only if every stage and every check passed. Wrapper output goes to `logs/train/<run>/wrapper.log`.
- `PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0` and `python -B` keep the 3dgs workspace untouched
  (no `__pycache__`, no git index refresh) while its `metrics.py` and git state are read.

## 6. Commands of every run

All runs are on 2026-11-18, remote time (+0100). Every run used the scripts as reviewed; none was re-run.

| Run | Command (from the workspace root) | Time | Result |
|---|---|---|---|
| D2 setup | `bash scripts/05_make_truck_ns.sh` | 17:15 | 3 links created |
| `M0a_dataparser` | `conda activate nerfstudio; mkdir -p logs/train/M0a_dataparser; python scripts/10_check_ns_dataparser.py --out logs/train/M0a_dataparser </dev/null 2>&1 \| tee logs/train/M0a_dataparser/check.log` | 17:15 | 13/13 checks |
| `E0_gt_sensitivity` | `scripts/40_gt_sensitivity_e0.sh` | 17:15:39–17:17:06 | build 5/5, collect 3/3 |
| `M0_smoke` | `scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000 </dev/null` in a tmux session `m0` (see the note below) | 17:17:29–17:20:03 | 19/19 checks |
| `N0_truck_default` | `tmux new-session -d -s n0 "scripts/20_run_ns.sh N0_truck_default splatfacto </dev/null; echo \$? > logs/train/N0_truck_default.exit"` | 18:43:54–19:02:01 | 19/19 checks |
| `N0b_truck_rerun` | `tmux new-session -d -s n0b "scripts/20_run_ns.sh N0b_truck_rerun splatfacto </dev/null; echo \$? > logs/train/N0b_truck_rerun.exit"` | 19:23:20–19:41:29 | 19/19 checks |
| `N2_truck_camopt` | `tmux new-session -d -s n2 "scripts/20_run_ns.sh N2_truck_camopt splatfacto --pipeline.model.camera-optimizer.mode SO3xR3 </dev/null; echo \$? > logs/train/N2_truck_camopt.exit"` | 19:42:31–20:01:33 | 19/19 checks |
| `M0_doccheck` (2026-11-19, documentation check) | `tmux new-session -d -s m0dc "scripts/20_run_ns.sh M0_doccheck splatfacto --max-num-iterations 1000 </dev/null; echo \$? > doccheck_20261119/M0_doccheck.exit"` | 12:53:46–12:56:22 | 19/19 checks |

- **M0a** builds the `TrainerConfig` with tyro from the same argument list the wrapper gives ns-train, sets up
  the dataparser the way `FullImageDatamanager.__init__` does, and calls `get_dataparser_outputs("train")` /
  `("test")`. CPU only, no training. Its 13 checks: cwd is the workspace root; stdin is `/dev/null`; 219/32;
  test names = split file; train and test are disjoint and cover all 251; images are read through `images_2`;
  every camera is 979×546; image file size = camera size; no distortion; one intrinsics set; no prompt text;
  preflight clean; nothing written (data digest, `images/` and `sparse/` stat digests and `truck_ns` entries
  identical before and after). Outputs: `check.log`, `dataparser.json`, `intrinsics_table.md`,
  `{train,test}_names.txt`. `--out` may be any directory (created if missing).
- **E0_gt_sensitivity** does not train. It copies E0's existing test renders and GT from
  `/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/` into `outputs/E0_gt_sensitivity/e0_gt/`,
  pairs the same renders with the libjpeg-turbo decode in `outputs/E0_gt_sensitivity/turbo_gt/`, and runs the
  official `metrics.py` on both. It must reproduce E0's published `results.json` within 1e-5 (it does, exactly).
  It only reads the 3dgs workspace and checks that its status is clean before and after (the current
  version, revised on 2026-11-19 after the run, also requires HEAD `54c035f` and checks untracked files). Logs: `logs/train/E0_gt_sensitivity/`. It refuses to run if its output directories exist.
- **N0b** is the same command as N0 with another run name; its `config.yml` equals N0's apart from name, path
  and timestamp. **N2** differs from N0 only in `camera_optimizer.mode` (`'off'` → `SO3xR3`).
- **M0_smoke**: the project log records the command as `tmux new -s m0 "scripts/20_run_ns.sh M0_smoke splatfacto --max-num-iterations 1000 </dev/null"`.
  That form attaches to the session and writes no exit file, yet `logs/train/M0_smoke.exit` exists (written at
  17:20:03, the wrapper's end) and contains `EXIT=0`, whereas the N runs' exit files contain a bare `0`. So the
  command actually typed differed from the logged one (detached, with an `echo EXIT=...`); its exact text was not
  kept. For a new smoke run use the detached form of the N0 row.
- **M0_doccheck** is the smoke run of the documentation check (README, "Revisions and errata"): same
  parameters as M0_smoke, under a new profile name; it writes `outputs/M0_doccheck/` and `logs/train/M0_doccheck/`.
  Its numbers are not results.
- **N1** (`splatfacto-big`) is a planned profile but was not run.

## 7. What each run records

Per run, in `logs/train/<run>/` (small files, mirrored) and `outputs/<run>/` (large files stay on this host):

| File | Content |
|---|---|
| `wrapper.log`, `<stage>.log`, `stages.tsv` | full console output; per-stage start/end epoch and exit codes |
| `vram.csv` | nvidia-smi samples: timestamp, memory used (MiB), GPU utilization, every 500 ms |
| `outputs/<run>/_wrap/{train,ns_eval}_torch_mem.json` | torch allocator peaks of the train / ns-eval process |
| `config.yml`, `dataparser_transforms.json` | copied from `outputs/<run>/splatfacto/run/` |
| `loss.csv` | TensorBoard every 10 steps: total loss, main loss, scale regularizer, train PSNR, Gaussian count, torch GPU memory |
| `gaussians.csv` | Gaussian count every 10 steps |
| `iter_time.csv` | TensorBoard `Train Iter (time)` and the recovered per-step time (below) |
| `eval_all.csv`, `eval_image.csv` | nerfstudio's in-training evaluations (all 32 images every 1000 steps; one image every 100 steps) |
| `ns_eval.json` | nerfstudio's own metrics (appendix only) |
| `render_export.json`, `names.txt` | the PNG export report (assertions, eval state, checkpoint, view names) |
| `metrics.log`, `metrics_gt_turbo.log` | console output of the official `metrics.py` |
| `run_meta.json` | everything: preflight, snapshots before/after (git, data digest, symlinks, gsplat binary), config fields, checkpoint, stage times, per-stage VRAM, torch peaks, TensorBoard field checks, check results, notes |
| `summary.json` | headline numbers and the 14 checks (`plan_B0_checks`), `all_checks_pass`, `failed_checks` |
| `outputs/<run>/unified/`, `unified_gt_turbo/` | `test/ours_<step>/{renders,gt}/*.png`, `names.txt`, `results.json`, `per_view.json` |
| `outputs/<run>/splatfacto/run/` | nerfstudio's run dir: `config.yml`, `nerfstudio_models/step-000029999.ckpt`, TensorBoard event file |

**Per-step time.** TensorBoard's `Train Iter (time)` is not the time of one step: nerfstudio logs a running
mean over the last ≤20 steps (`max_buffer_size`). Summing it overstates the total. The collector inverts the
running mean to recover per-step times (checked offline against nerfstudio's own `put_time`) and reports
their sum (`iter_time_recovered_sum_s`), next to `Train Total (time)` (the whole training loop, including the
in-training evaluations and saves) and the wall time of the `train` stage (which also includes building the
datamanager and caching images).

**Memory.** Two readings, reported side by side: whole-card memory from nvidia-smi (includes the CUDA context;
idle baseline 91 MiB) and torch `max_memory_allocated` / `max_memory_reserved` of the process. The 500 ms
sampling can miss short peaks; see [evaluation.md §5](evaluation.md#5-time-and-memory).

TensorBoard event files are large (N0: 458 MB, mostly evaluation images) and are not mirrored; the CSVs above
are extracted from them.

## 8. Running without the wrapper

The same experiment with only nerfstudio and official 3DGS commands (no checks, no measurement), from the
workspace root, after `bash scripts/05_make_truck_ns.sh`:

```bash
conda activate nerfstudio
ns-train splatfacto --vis tensorboard --output-dir outputs --experiment-name MY_RUN --timestamp run \
  colmap --data data/truck_ns --colmap-path sparse/0 --downscale-factor 2 --downscale-rounding-mode ceil </dev/null
ns-eval --load-config outputs/MY_RUN/splatfacto/run/config.yml --output-path MY_RUN_ns_eval.json </dev/null
python scripts/30_render_test_png.py --config outputs/MY_RUN/splatfacto/run/config.yml \
  --out outputs/MY_RUN/unified --out-turbo outputs/MY_RUN/unified_gt_turbo \
  --report MY_RUN_render_export.json --names-out MY_RUN_names.txt </dev/null
conda activate gaussian_splatting
cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/nerfstudio/outputs/MY_RUN/unified
```

`30_render_test_png.py` is ours (nerfstudio's `ns-eval --render-output-path` writes GT|render side by side
with sequence names, which official `metrics.py` cannot read). It is described in
[evaluation.md §2](evaluation.md#2-unified-evaluation-main-table).
