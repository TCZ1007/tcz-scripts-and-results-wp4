# Evaluation: metrics, GT choice, run checks and re-checking

How a trained model becomes the numbers in [results.md](results.md). How the runs were started and what they
record is in [training.md](training.md). Paths are relative to `/home/ryan/ws/vamr/nerfstudio` unless they
start with `/`.

## 1. Two metric sets, never mixed

| | **Unified evaluation (main table)** | nerfstudio `ns-eval` (appendix only) |
|---|---|---|
| Renders | our export, saved as lossless 8-bit PNG | rendered in memory, float |
| GT pixels | byte copy of E0's GT PNGs (IJG libjpeg 9 decode, see §3) | nerfstudio's cached image (libjpeg-turbo decode) |
| PSNR | official 3DGS `utils/image_utils.psnr` on the PNGs | torchmetrics PSNR on float images |
| SSIM | official 3DGS `utils/loss_utils.ssim` (11×11 Gaussian window) | `pytorch_msssim` SSIM |
| LPIPS | `lpipsPyTorch` **VGG** | torchmetrics LPIPS **AlexNet** (`normalize=True`) |
| Code | official `metrics.py` at `54c035f`, unchanged, run in env `gaussian_splatting` | nerfstudio 1.1.5, unchanged |
| Output | `outputs/<run>/unified/{results,per_view}.json` | `logs/train/<run>/ns_eval.json` |

The unified evaluation is the same code, the same 32 views, the same 979×546 resolution and the same GT pixels
that scored official 3DGS E0, so the two implementations differ only in the renders. LPIPS-VGG and
LPIPS-AlexNet have different scales (N0: 0.157 vs 0.105) and are never put in one table. `ns-eval` numbers
appear only in [results.md §8](results.md#8-appendix-nerfstudios-own-ns-eval).

## 2. Unified evaluation (main table)

**Step 1, export (ours): `scripts/30_render_test_png.py`.** nerfstudio's `ns-eval --render-output-path` writes
GT and render side by side under sequence names, which official `metrics.py` cannot read, so we export the
views ourselves without modifying nerfstudio:

- `eval_setup(config, test_mode="test")` loads the final checkpoint and builds the datamanager exactly as
  `ns-eval` does. The views are `pipeline.datamanager.fixed_indices_eval_dataloader`, the list `ns-eval`
  iterates.
- Each view is rendered with `model.get_outputs_for_camera` under `torch.no_grad()` in eval mode;
  `outputs["rgb"]` is clamped to [0, 1] and written with `torchvision.utils.save_image` on the CUDA tensor,
  as the official `render.py` does.
- Eval state (asserted): not training; eval downscale factor 1; the checkpoint is the last step (29999);
  `model.step` is 30000 after loading, so SH degree 3 is used; evaluation background is the splatfacto
  constant `(0.1490, 0.1647, 0.2157)` (training uses a random background; official 3DGS uses black).
- Layout, as official `render.py`: `outputs/<run>/unified/test/ours_29999/{renders,gt}/00000.png … 00031.png`;
  line *i* of `names.txt` is the image name of view *i*, in split-file order (= E0's order). The renders are
  copied byte for byte into `outputs/<run>/unified_gt_turbo/` with the other GT (§4).
- Assertions (exit 1 on any failure; the wrapper then skips `metrics.py`): test names = split file; every
  camera 979×546, no distortion, one intrinsics set; eval state as above; 32 renders + 32 GT of 979×546 in
  both directories; render bytes identical in both; main GT bytes = E0's GT PNG bytes; turbo GT = nerfstudio's
  cached uint8 image (and the PNG round trip is lossless). Recorded only: how much the turbo GT differs from
  E0's GT, per view.

**Step 2, official metrics (unchanged).** `python -B metrics.py -m <dir>` in `/home/ryan/ws/vamr/3dgs/gaussian-splatting`
(env `gaussian_splatting`) reads every `<dir>/test/<method>/{renders,gt}`, converts the 8-bit PNGs to float in
[0, 1], computes PSNR (20·log10(1/√MSE) over all pixels and channels), SSIM and LPIPS-VGG per view, and
writes the means to `<dir>/results.json` and the per-view values to `<dir>/per_view.json`, keyed by the method
directory (`ours_29999` here, `ours_30000` for E0). The VGG16 and LPIPS weights are in the shared torch hub
cache. `metrics.py` wraps its loop in a bare `except:` and still exits 0 on failure, so the collector validates
the files, not the exit code (check 12).

## 3. Which GT pixels: decision D3

**Observed (Phase 3a, before any training run).** The truck JPGs decode differently in the two envs
([environment.md §9.1](environment.md#91-jpeg-decoding-differs-between-the-two-envs)):

| Env | Pillow | JPEG library | vs E0's GT PNGs |
|---|---|---|---|
| `gaussian_splatting` (E0) | 9.2.0 | IJG libjpeg 9.0 | identical (32/32 test views) |
| `nerfstudio` | 10.4.0 | libjpeg-turbo (API 6.2) | differs in 251/251 images; test views: 61.5% of pixels on average, mean \|Δ\| 0.665 levels, max 42 |

nerfstudio 1.1.5 requires `Pillow>=10.3.0`, so its env cannot use the E0 decoder. The two implementations
therefore **train** on slightly different pixels (recorded as a system difference), and the unified evaluation
has to pick one GT.

**Decision (user, plan revision R1).**

- **Main table: GT = byte copy of E0's GT PNGs** (`/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/`).
  Reason: E0 was scored on exactly these pixels, so E0's published numbers stay valid without recomputation and
  the only thing that differs between the two rows is the renders.
- **Sensitivity table: {E0, N0} × {E0 GT, libjpeg-turbo GT}**, so the reader can see how much the GT choice
  moves each row and whether N0 − E0 keeps its sign ([results.md §3](results.md#3-gt-decoder-sensitivity-22)).
- The difference in training input is only recorded; it cannot be removed without changing nerfstudio's
  dependencies.

## 4. The sensitivity 2×2

| Cell | Renders | GT | Produced by |
|---|---|---|---|
| E0, E0 GT | E0's official PNGs | E0's GT | `scripts/40_gt_sensitivity_e0.sh` → `outputs/E0_gt_sensitivity/e0_gt/` (must equal E0's published `results.json` within 1e-5; it is equal exactly) |
| E0, turbo GT | E0's official PNGs | libjpeg-turbo decode | same script → `outputs/E0_gt_sensitivity/turbo_gt/` |
| N0, E0 GT | N0 export | E0's GT | wrapper stage `metrics` → `outputs/N0_truck_default/unified/` |
| N0, turbo GT | N0 export (same bytes) | libjpeg-turbo decode (= nerfstudio's cache) | wrapper stage `metrics_gt_turbo` → `outputs/N0_truck_default/unified_gt_turbo/` |

All four cells use the same official `metrics.py`. N0b and N2 have the same two directories.

## 5. Time and memory

All of this is ours and sits outside nerfstudio.

- **Stage wall time**: `stages.tsv`, `date +%s.%N` before and after each stage. The `train` stage includes
  building the datamanager and caching images.
- **TB `Train Total (time)`**: nerfstudio's timer around the whole training loop, including its in-training
  evaluations and saves.
- **Summed per-step time**: the per-step times recovered from TB `Train Iter (time)` (a 20-step running mean;
  [training.md §7](training.md#7-what-each-run-records)). Official 3DGS's `iter_time` covers forward + backward
  only, so the two "per-step" sums cover different code and are not compared.
- **nvidia-smi**: whole-card memory every 500 ms (idle baseline 91 MiB); the per-stage peak is the highest
  sample between the stage's start and end.
- **torch peaks**: `torch.cuda.max_memory_allocated/reserved` of the process, read at exit (`ns_runpy.py`);
  not limited by sampling, but they exclude the CUDA context.
- **Sampling misses short peaks.** In M0_smoke, N0 and N0b the torch `max_memory_reserved` of training is
  higher than every nvidia-smi sample. TB `GPU Memory (MB)` shows torch allocated memory reaching its maximum by
  about step 110 (around the first single-image evaluation, which also caches the evaluation images), and the
  memory was given back within one sampling interval. The release mechanism was not identified. N2's sampling
  did catch a 2551 MiB sample around step 100. Both readings are therefore reported.

## 6. The run checks

`scripts/collect_run.py post` writes 14 numbered checks to `summary.json` (`plan_B0_checks`) and 5 more to
`run_meta.json` (`checks`). `all_checks_pass` is true only if all 19 pass and the collector had no error.
M0_smoke, N0, N0b and N2 passed 19/19.

| # | Check | Passes when |
|---|---|---|
| 01 | `01_no_downscale_prompt` | none of the stage logs contains `Would you like to downscale` or `Downscaled images do not exist`, and `train.log` exists |
| 02 | `02_cameras_979x546` | (export report) every camera is 979×546, no distortion, one intrinsics set |
| 03 | `03_test_names_equal_split_file` | the 32 exported view names equal the official split file line by line, and train/test partition the 251 images (219/32) |
| 04 | `04_data_digest_unchanged` | truck digest before = after = manifest = the fixed `2a4b6940…`; `images/` and `sparse/` stat digests and the `truck_ns` links unchanged |
| 05 | `05_git_clean_pre_post` | nerfstudio HEAD `6b60855` with empty `git status --porcelain`; 3dgs HEAD `54c035f` with no tracked change; identical before and after |
| 06 | `06_config_and_transforms_copied` | `config.yml` and `dataparser_transforms.json` copied to the log dir |
| 07 | `07_final_ckpt_valid_and_gaussians_equal_tb_last` | the only checkpoint is `step-<iters−1>`, its step field matches, and its Gaussian count equals the last TB `gaussian_count` (logged every 10 steps; no refinement happens in between) |
| 08 | `08_vram_sampled_timestamps_ok` | every stage is bracketed by nvidia-smi samples, timestamps are monotonic, and no gap (including to the stage boundaries) exceeds 2.0 s |
| 09 | `09_tb_fields_readable` | TB has loss and Gaussian count every 10 steps, iteration time every step, the all-images evaluation (PSNR, SSIM, LPIPS, fps, rays/s) at every 1000 steps, and `Train Total` at the final step, all finite |
| 10 | `10_ns_eval_json_valid` | `ns_eval.json` has finite PSNR, SSIM, LPIPS and fps and used the checkpoint of check 07 |
| 11 | `11_render_export_ok` | the export report has no error, used the checkpoint of check 07 in eval state, wrote 32 renders + 32 GT of 979×546, render bytes identical in both directories, main GT bytes = E0's GT, turbo GT = nerfstudio's cache |
| 12 | `12_official_results_json_valid` | in both directories: exactly one method key, 32 finite per-view values per metric for `00000.png`–`00031.png`, the mean of the per-view values equals `results.json`, and `metrics.log` does not contain `Unable to compute metrics` |
| 13 | `13_psnr_unified_vs_ns_eval_within_0.05dB` | \|turbo-GT unified PSNR − ns-eval PSNR\| ≤ 0.05 dB (same GT pixels, so only the 8-bit PNG round trip and the metric code differ); the main-GT difference is only recorded |
| 14 | `14_gsplat_jit_cache_hit` | no gsplat compile message in `train.log`, and the gsplat JIT binary exists with the same sha256 before and after |
| — | `config_matches_plan` | the `config.yml` fields of [training.md §4](training.md#4-training-settings) equal the profile and nerfstudio's defaults |
| — | `torch_peak_recorded` | the torch peak files of `train` and `ns_eval` exist and are > 0 |
| — | `training_complete` | `train.log` contains `Training Finished` |
| — | `preflight_clean` | the preflight ([training.md §5](training.md#5-the-run-wrapper)) passed without error |
| — | `pipeline_exit_zero` | all five stages ran and every stage and its `tee` exited 0 |

Observed check-13 differences: −0.0020 dB (N0, N0b) and −0.0017 dB (N2).

## 7. Independent re-checking

None of these steps writes into an existing run.

**a. Offline tests (CPU).**

```bash
cd /home/ryan/ws/vamr/nerfstudio
source ~/miniforge3/etc/profile.d/conda.sh && conda activate nerfstudio
PYTHONDONTWRITEBYTECODE=1 python scripts/tests/test_offline.py </dev/null
```

The output must end with `ALL PASS`. Without `PYTHONDONTWRITEBYTECODE=1` Python rewrites
`scripts/__pycache__/collect_run.cpython-38.pyc` whenever `collect_run.py` has changed (setting the variable inside
`collect_run.py` comes too late for its own import); otherwise the tests write nothing. They test the argument whitelist and profiles, the per-step time recovery, the tyro
config the wrapper builds, the preset literals, the evaluation background constant in the splatfacto source,
the pose statistics helper and the stdin guards.

**b. Recompute the main-table metrics from existing PNGs** into a new directory (example for N0):

```bash
cd /home/ryan/ws/vamr/nerfstudio
NEW=/home/ryan/ws/vamr/nerfstudio/recheck_N0            # any directory that does not exist yet
mkdir -p $NEW/test
cp -r outputs/N0_truck_default/unified/test/ours_29999 $NEW/test/
source ~/miniforge3/etc/profile.d/conda.sh && conda activate gaussian_splatting
(cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m $NEW)
cmp $NEW/results.json outputs/N0_truck_default/unified/results.json && \
cmp $NEW/per_view.json outputs/N0_truck_default/unified/per_view.json && echo SAME
```

On this host the recomputation is byte-identical to the run's `results.json` and `per_view.json` (checked on
2026-11-19; [results.md §2](results.md#2-main-result-unified-evaluation-e0-gt) lists the values). Use `cmp` as above:
a `diff <(python …) <(python …)` construction prints nothing, and so looks like a match, when both commands fail.

**c. GT byte identity.** `logs/audit/gt_hash_manifest.tsv` (576 rows: directory, kind, PNG, view name, sha256)
holds the sha256 of every GT and render PNG of E0, E0_gt_sensitivity, N0, N0b and N2; it was written on
2026-11-19 by `scripts/70_gt_hash_manifest.py`, which also asserted that the main GT of N0/N0b/N2 equals E0's
official GT in 32/32 views (log `logs/audit/70_gt_hash_manifest.txt`). **Re-running that script overwrites the
manifest**; to re-check, hash the files and compare instead:

```bash
cd /home/ryan/ws/vamr/nerfstudio
T=$(mktemp -d)
sha256sum outputs/N0_truck_default/unified/test/ours_29999/gt/*.png | awk '{print $1}' > $T/n0_gt.sha
sha256sum /home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/test/ours_30000/gt/*.png | awk '{print $1}' > $T/e0_gt.sha
cmp $T/n0_gt.sha $T/e0_gt.sha && echo "main GT == E0 GT (32 files)"
```

**d. Third-party code state.** `bash scripts/60_code_state.sh` (read-only, prints to stdout) checks the
nerfstudio clone (HEAD = tag v1.1.5, no tracked or untracked change), that the imported nerfstudio is the
editable install of that clone, the sha256 of every file in the nerfstudio and gsplat RECORDs, that the gsplat
package directory has no file outside its RECORD, and that the gsplat JIT binary has the sha256 recorded by all
runs. It ends with one line `RESULT: OK` or `RESULT: FAIL` (exit 1). Saved output:
`logs/audit/60_code_state_20261119_v3.txt` (RESULT: OK).

**e. Deterministic number audit (project repository, not on this host).** `nerfstudio-reproduce/scripts/reaudit_check.py`
(standard library only) regenerates the numbers of the result documents from the mirrored `results.json`,
`per_view.json` and raw logs and requires each to appear exactly in the right table row; it also re-derives the
GT identity from the manifest rows and checks the code-state log. 216 checks, all pass
(`refine-logs/REAUDIT_CHECK.json`). The same approach was used for these documents:
`nerfstudio-reproduce/scripts/docs_check.py` → `refine-logs/DOCS_CHECK.json`. These scripts, `analyze_results.py`
and the reports in `refine-logs/` exist only in the project repository on the workstation, not on this host; on this
host the derived numbers can be recomputed from the mirrored raw files but not compared with those scripts.

**f. External audit.** Round 1 (Codex, 2026-11-19) failed on two points: one derived ratio was computed
from rounded values (49× instead of 47×) and GT byte identity could be re-checked for only 3/32 views from the
mirrored files. Both were fixed the same day (the ratio, and the 32-view manifest above). Round 2 (reduced scope:
the deterministic checker above, reviewed by Codex) passed. Reports: `nerfstudio-reproduce/refine-logs/EXPERIMENT_AUDIT.{md,json}`.

## 8. nerfstudio's `ns-eval`

`ns-eval --load-config outputs/<run>/splatfacto/run/config.yml --output-path logs/train/<run>/ns_eval.json`
renders the same 32 views (same checkpoint, same eval state) and scores them in memory against nerfstudio's
cached GT (libjpeg-turbo decode) with torchmetrics PSNR, `pytorch_msssim` SSIM and torchmetrics LPIPS-AlexNet.
It also reports fps. Because its GT is the turbo decode, it is compared only with the turbo-GT unified result
(check 13), never with the main table.
