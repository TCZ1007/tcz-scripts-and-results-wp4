# Evaluation: split, metrics, measurement and checks

How a trained model is turned into the numbers in [results.md](results.md). Training and the
run wrapper are in [training.md](training.md).

## 1. Train/test split

**Official.** With `--eval`, `readColmapSceneInfo` (`scene/dataset_readers.py`, `llffhold=8`)
sorts the image names and makes every image with index `idx % 8 == 0` a test view. The rest are
training views. Test images are never used for optimisation.

**Observed.** *truck*: 251 images → **219 train / 32 test**. The test list (`000001.jpg`,
`000009.jpg`, `000017.jpg`, …) is stored in `outputs/SPLIT_truck_llffhold8.txt`. The collector
wrote that file from the first run (`M0_smoke`), after checking it against the official
`cameras.json`. Every later run's `logs/train/<run>/test_views.txt` must equal it byte for
byte, so the same split is used everywhere. It was identical for `M0_smoke`, `M0_smoke_r2`,
`E0_truck_default` and `E0b_truck_curves`.

## 2. Rendering

**Official.** `python render.py -m <model>` loads the latest saved iteration (30000), renders
every train and test camera, and writes `renders/` and `gt/` PNGs to
`<model>/{train,test}/ours_30000/`. The `gt/` images are the dataset images as loaded by the
official camera loader (no resize for *truck*, see [training.md §1](training.md#1-data)).
Render file names are sequence numbers `00000.png`–`00031.png` in test-camera order. The
original image name for each number is in `logs/train/<run>/test_views.txt`, in the same order.

## 3. Metrics

**Official.** `python metrics.py -m <model>` reads the test `renders/` and `gt/` PNGs as 8-bit
images converted to float in [0, 1] and computes, per view:

| Metric | Implementation | Definition |
|---|---|---|
| PSNR ↑ | `utils/image_utils.psnr` | 20·log10(1 / sqrt(MSE)), MSE over all pixels and RGB channels, peak value 1 |
| SSIM ↑ | `utils/loss_utils.ssim` | Mean SSIM with an 11×11 Gaussian window |
| LPIPS ↓ | `lpipsPyTorch.lpips(net_type='vgg')` | LPIPS with VGG features |

It writes the mean over the 32 test views to `results.json` and the per-view values to
`per_view.json`, both under the key `ours_30000`. We use these files unchanged; no score is
re-normalised or recomputed.

Two official behaviours to know about:
- The first run downloads the VGG16 and LPIPS weights (VGG16 is 528 MB).
- `metrics.py` wraps the computation in a bare `except:`. It prints
  `Unable to compute metrics for model` and still exits 0. A zero exit code therefore does not
  prove that metrics exist. Our collector checks the files instead (§5).

**In-training evaluation (official, separate from `metrics.py`).** At each `--test_iterations`
step, `training_report` in `train.py` renders all test views and a fixed subset of 5 training
views (`idx` 5, 10, 15, 20, 25). It logs L1 and PSNR on float images, with no PNG
round-trip, and calls `torch.cuda.empty_cache()` before and after. These values are in
`train.log` (`[ITER N] Evaluating test: L1 … PSNR …`) and TensorBoard. They differ slightly from
`metrics.py`. For E0 at 30k: 25.449 (in training) vs 25.439 dB (`metrics.py`). We think the
8-bit PNG quantisation causes this, but did not test it. **All reported metrics come from
`metrics.py`.** The in-training values are used only for the curves.

## 4. Time and memory measurement

All of this is **ours** and sits outside the official code.

| Quantity | How | Includes / excludes |
|---|---|---|
| Stage wall time | `date +%s.%N` before and after each stage → `stages.tsv` | Train wall includes process start, data loading, densification, the official evaluations and saving |
| `iter_time` | Official TensorBoard scalar: CUDA events from the forward pass to the end of `loss.backward()` | Excludes densification, optimiser step, evaluation, saving. E0: sum 1588 s vs train wall 2583 s; the gap was not broken down |
| VRAM, nvidia-smi | `memory.used` of the whole GPU, sampled every 0.5 s, maximum per stage | Includes CUDA context, PyTorch's cache, other processes (idle baseline 91 MiB). Can miss spikes shorter than 0.5 s |
| VRAM, torch allocated | `torch.cuda.max_memory_allocated()` at stage end (`gs_runpy.py`) | Peak tensor memory of the process over the whole stage. Excludes CUDA context and free cached blocks |
| VRAM, torch reserved | `torch.cuda.max_memory_reserved()` | Peak memory PyTorch's caching allocator took from the driver (≥ allocated). The gap to nvidia-smi is mainly CUDA context and non-PyTorch allocations; not broken down |
| OOM | `num_ooms`, `num_alloc_retries` from `torch.cuda.memory_stats()`; a traceback gives the exact iteration | Whether a run hit OOM is decided by these, not by a memory reading |
| VRAM vs iteration | `scripts/31_vram_by_iter.py`: each sample's timestamp is mapped to an iteration by linear interpolation on the wall_time of the official `iter_time` events → `vram_by_iter.csv` | Samples before iteration 1 or after 30000 get no iteration |

The three memory readings measure different things. They are reported side by side and never
used in place of each other.

## 5. Automatic run checks

`scripts/collect_run.py post` writes `logs/train/<run>/summary.json` with `all_checks_pass`
and the list of failed checks. Every run reported in [results.md](results.md) passed all 15:

| Check | Passes when |
|---|---|
| `preflight_clean` | Preflight (official code, env, GPU, data, arguments; [training.md §4.2](training.md#42-our-wrapper-what-we-actually-ran)) had no errors |
| `pipeline_exit_zero` | train, render and metrics each exited 0 (process and `tee`) |
| `training_complete` | The parsed `train.log` shows the official "Training complete" end of training |
| `cfg_args_match` | Official `cfg_args` has `eval=True`, the expected source/model paths, `images`, `depths`, `resolution` |
| `split_matches_official_cameras_json` | The order in `cameras.json` is our recomputed test list followed by train list |
| `split_identical_to_reference` | `test_views.txt` equals `outputs/SPLIT_truck_llffhold8.txt` |
| `ema_loss_finite` | The EMA loss values of the official progress bar, parsed from `train.log`, exist and are finite |
| `loss_curve_complete` | TensorBoard has finite L1, total loss and iter_time for every iteration |
| `official_evals_present` | Test/train PSNR and L1 and `total_points` are in TensorBoard at exactly the requested evaluation iterations, and the log has the test and train evaluation lines at those iterations. All values are finite, `total_points` is a positive integer, and log PSNR equals TensorBoard PSNR within 1e-3 |
| `vram_sampled` | nvidia-smi samples cover every stage with gaps ≤ 2 s |
| `torch_peak_recorded` | Each stage wrote its torch peak-memory JSON with a reserved peak > 0 |
| `final_ply_valid` | The highest saved `point_cloud/iteration_*` equals the requested iteration count, and its PLY header gives a positive vertex count |
| `test_renders_exact`, `train_renders_exact` | Exactly the expected render and GT files exist for test and train |
| `results_json_valid` | `results.json` and `per_view.json` hold only `ours_<final iteration>`; per-view keys are exactly `00000.png`… for the 32 test views; all values are finite; each mean equals the per-view mean within 1e-4 (relative); `metrics.log` has no "Unable to compute metrics" |

A change to the collector is tested with `scripts/tests/regress_collect.sh CANDIDATE.py RUN`.
It re-collects a finished run in a temporary directory and never writes to the original. When
the collector was extended for E0b, E0 and M0_smoke_r2 still passed 15/15 with it.

## 6. Reproducing the numbers from a finished run

```bash
cat outputs/E0_truck_default/results.json                 # official mean metrics
python3 -c "import json;d=json.load(open('outputs/E0_truck_default/per_view.json'))['ours_30000'];print(sorted(d['PSNR'].items(),key=lambda x:x[1])[:3])"
cat logs/train/E0_truck_default/summary.json              # our collected summary (times, VRAM, checks)
```

The figures and derived statistics in [results.md](results.md) are produced by scripts in the
project repository (`3dgs-reproduce/figures/gen_fig*.py`, `3dgs-reproduce/analysis/*.py`). They
read only the mirrored raw files.
