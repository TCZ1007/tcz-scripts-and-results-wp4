# Evaluation: rendering and depth metrics, alignment hook, run checks

How a trained WP1 model becomes numbers, and what every run must pass before its numbers count. The data, split
and point cloud are in [data.md](data.md). Paths are relative to `/home/ryan/ws/vamr/wp1` unless they start with
`/`. The evaluation code was fixed in M0 (2026-11-28) and is reused unchanged by WP2–WP4.

## 1. Two rendering metric sets, never mixed

| | **Unified evaluation (main table)** | nerfstudio `ns-eval` (appendix only) |
|---|---|---|
| Renders | our export, lossless 8-bit PNG | rendered in memory, float |
| GT pixels | byte copy of the source TUM RGB PNG | nerfstudio's cached uint8 image (= PIL decode of the same PNG, asserted) |
| PSNR / SSIM | official 3DGS `metrics.py` (`utils/image_utils.psnr`, `utils/loss_utils.ssim`) | torchmetrics PSNR, `pytorch_msssim` SSIM |
| LPIPS | `lpipsPyTorch` **VGG** | torchmetrics LPIPS **AlexNet** |
| Code | official `metrics.py` at `54c035f` (`/home/ryan/ws/vamr/3dgs/gaussian-splatting`), unchanged, env `gaussian_splatting` | nerfstudio 1.1.5, unchanged |
| Output | `outputs/<run>/unified/{results,per_view}.json` | `logs/train/<run>/ns_eval.json` |

Both use the 32 test views of split A at 640×480. Because the TUM RGB images are PNGs, both sides see the same
GT pixels; the PSNR difference between the two sets is only 8-bit quantisation of the renders (run check C13,
gate 0.05 dB; measured −0.0005 to −0.0014 dB over the five runs). LPIPS-VGG and LPIPS-AlexNet have different scales (B0: 0.2415
vs 0.1900) and never appear in one table.

## 2. Unified evaluation

**Step 1, export: `scripts/30_render_test.py`** (adapted from the truck reproduction's `30_render_test_png.py`;
nerfstudio is not modified).

- `eval_setup(config, test_mode="test")` loads the final checkpoint and builds the datamanager as `ns-eval`
  does; views come from `datamanager.fixed_indices_eval_dataloader`, rendered with `get_outputs_for_camera`
  under `torch.no_grad()`. Test cameras always use the **ground-truth poses** (optionally transformed by the
  alignment hook, §4).
- Eval state (asserted): not training, eval downscale factor 1, checkpoint = last step (`step-000029999` for 30k runs, `step-000000999` for smoke runs),
  eval background = splatfacto's constant `(0.1490, 0.1647, 0.2157)` (`splatfacto.py:300-302`; training uses a
  random background). splatfacto sets `model.step = 30000` when it loads a checkpoint, so SH degree 3 is used.
- Written per view *i* (split-file test order) to `outputs/<run>/unified/test/ours_<step>/`:
  - `renders/{i:05d}.png`: `outputs["rgb"]` clamped to [0, 1], `torchvision.utils.save_image`;
  - `gt/{i:05d}.png`: byte copy of the source PNG; its sha256 must equal the value in `CONVERT_MANIFEST.json`;
  - `depth_m/{i:05d}.npy`: rendered depth in **metres** (scene value / dataparser scale), float32;
  - `alpha/{i:05d}.npy`: accumulated opacity, float32;
  - and `outputs/<run>/unified/names.txt` (line *i* = split-file path of view *i*).
- Required assertions (exit 1 → the wrapper skips `metrics.py`): test and train names = split file, in order;
  val = test; train ∪ test = all frames; every camera 640×480, intrinsics exactly the frozen values (as float32),
  no distortion; dataparser scale = `dataparser_transforms.json`; 32 renders and GT of 640×480; GT bytes =
  source; nerfstudio's cached test images = PIL decode of the source PNGs; depth and alpha saved; **no
  non-finite value** in RGB (counted before the clamp), depth or alpha.

**Step 2, official metrics (unchanged).** `python -B metrics.py -m <dir>` in the 3DGS repo reads every
`<dir>/test/<method>/{renders,gt}` (the extra `depth_m/` and `alpha/` folders are ignored), computes PSNR, SSIM
and LPIPS-VGG per view and writes the means and per-view values. `metrics.py` catches every exception with a bare
`except:` and still exits 0, so the collector validates the files (one method, 32 finite per-view values per
metric, mean = aggregate, no "Unable to compute metrics" in the log; C12).

## 3. Depth metrics: `scripts/40_depth_metrics.py`

- **Test frames only**, in split-file order. GT is read from the associated source depth PNG with
  `cv2.IMREAD_ANYDEPTH` / 5000 (metres); it does **not** go through nerfstudio's `DepthDataset`, so the
  evaluation path is independent of the training path. The depth PNG's sha256 must equal the manifest.
- Rendered depth is splatfacto's **expected z-depth** Σwᵢzᵢ / Σwᵢ (gsplat `RGB+ED`; gsplat 1.4 has no median
  depth for 3DGS). Where alpha = 0, splatfacto fills the depth with the image's maximum (`splatfacto.py:636-637`),
  hence the alpha mask below.
- Pixel categories (fractions of all pixels, exclusive, they add up to 1): GT invalid (0 or non-finite) | out of
  range (GT outside 0.1–5.0 m) | alpha masked (in range, alpha < 0.5) | non-finite prediction | **valid**.
  The 0.1–5.0 m range is the same one the B1 loss and the point cloud use.
- Per frame, on valid pixels (p = rendered, g = GT, metres):
  L1 = mean |p − g|; AbsRel = mean |p − g| / g; RMSE = √mean (p − g)²; δ<1.25 = fraction with
  max(p/g, g/p) < 1.25, where p ≤ 0 counts as a failure.
- **Frame mean** (primary) and pixel-pooled values are both reported. A frame without any valid pixel gets NaN and
  is flagged and excluded, never counted as 0 (none occurred). Next to every depth number: median GT depth and
  median rendered depth of the valid pixels.
- **Unit detector (C16)**: median(rendered) / median(GT) over all valid pixels of all test frames must lie in
  [0.5, 2.0]. It catches unit errors such as 5×, not quality (measured 0.984–1.014 over the five runs).
- Output: `logs/train/<run>/depth_metrics.json` (per frame + aggregate).
- Meaning: these numbers measure **agreement with the Xtion sensor depth**, not geometric error (there is no mesh).
  B1 is trained on the sensor depth of the training frames, so B1's depth numbers are agreement with the same kind
  of signal it was supervised on.

Known-answer tests (offline): p = 1.1 g → AbsRel 0.1, δ 1; p = g + 0.5 → L1 = RMSE = 0.5; p = 2g → AbsRel 1,
δ 0; GT 0 / 0.05 / 5.01 m and alpha 0.49 masked with exact fractions, alpha 0.5 kept; all-invalid frame → NaN;
frame mean vs pooled value on hand-computed frames; negative prediction fails δ.

## 4. Alignment hook for WP2: `--pose-transform`

`30_render_test.py --pose-transform none | identity | <file.json>` left-multiplies every test camera:
`c2w' = T @ c2w`, with `c2w` in **nerfstudio scene coordinates** (translation in scene units, `scene = scale · (T_dp · world)`,
values in [data.md §5](data.md#5-poses-and-the-nerfstudio-dataset)). `file.json` holds
`{"matrix": 4×4}`. How a Sim(3)/SE(3) alignment is estimated and converted is WP2's decision; WP1 fixes only the
interface. WP1 uses `none` (main export) and two checks (C17), run for every training run:

- `identity`: all 32 render PNGs, depth `.npy` and alpha `.npy` are byte-identical to the `none` export, and
  `results.json` gives exactly the same three numbers (measured: identical in every run);
- `scripts/pose_small_transform.json` (rotation 2° about the scene up axis + 0.02 scene units along x): the
  render must change, mean PSNR against the `none` render < 40 dB (measured 14.7–15.5 dB over the five runs).

## 5. Cost metrics

Recorded per run by `scripts/collect_run.py` (`summary.json`): training wall time; TB `Train Total (time)`; the
sum of per-step times recovered from TB's running mean; peak device memory from `nvidia-smi` sampled every
0.5 s (per stage) and PyTorch's `max_memory_allocated/reserved` in the training and `ns-eval` processes (the
0.5 s sampling can miss short peaks, so both are reported); final number of Gaussians (checkpoint = TB last
value); `ns-eval` fps; whether the gsplat JIT cache was hit (C14; it was hit in every run).

## 6. Checks before training (M0a)

`scripts/12_check_ns_dataparser.py` (via `scripts/14_recheck.sh m0a`; `logs/train/M0a_dataparser/`, 18/18 PASS
on 2026-11-28) runs nerfstudio's dataparser with exactly the training arguments, stdin `/dev/null`, and checks: no
prompt (stdout and stderr captured); train/test lists = split file in order; val = test; cameras and intrinsics;
`depth_unit_scale_factor` = 2e-4; depth files = the associated ones; the PLY as loaded = the file; all 249 image
tensors = PIL decode of the source PNGs; nothing written. **Depth-unit check**: on 3 test frames the B1 dataset
class's depth / scale equals PNG / 5000 within relative error 1e-5 on in-range pixels (measured ≤ 7.6e-8), with
out-of-range pixels set to 0. **Negative control**: the same check with nerfstudio's default 1e-3 must fail — it
did on all three frames (in two of them the 5× depth exceeds 5 m everywhere and is zeroed by the range mask; in
the third, the remaining pixels show the factor 5 directly, relative error 4.000).

## 7. Run checks C01–C20

`scripts/20_run_ns.sh RUN METHOD [--max-num-iterations N]` runs, in tmux with `tee`: preflight →
`ns-train` → `ns-eval` → export (none) → official metrics → depth metrics → export (identity) → official
metrics → export (small transform) → `collect_run.py post`. Only planned runs are accepted (`M0_smoke`, `B0_A`,
`B0b_A`, `B1_smoke`, `B1_A`); the only extra argument allowed is `--max-num-iterations` for smoke runs. Three
GPU locks (this workspace's, nerfstudio-reproduce's and 3dgs's) are held for the whole run. A run's numbers
count only if every check passes.

| ID | Check |
|---|---|
| C01 | no `Generating pseudodepth`, `No depth data found`, `ZoeDepth`, `torch.hub`, `Would you like` in any log |
| C02 | all cameras 640×480, intrinsics = frozen values, no distortion |
| C03 | actual train/test lists = split file, name by name and in order; val = test |
| C04 | raw tree digest, derived files (sha256) and symlink targets: before = after = manifests |
| C05 | nerfstudio at `6b60855` with 0 porcelain lines before and after; 3dgs repo clean (untracked build output inside its submodules ignored); gsplat 1.4.0, nerfstudio 1.1.5 |
| C06 | `config.yml` and `dataparser_transforms.json` copied; `depth_unit_scale_factor` = 0.0002; the PLY used = manifest |
| C07 | final checkpoint present; its Gaussian count = TB `gaussian_count` last value |
| C08 | `vram.csv` sampled, timestamps monotonic, every stage bracketed by samples with gaps ≤ 2 s |
| C09 | TB has loss, `main_loss`, `gaussian_count`, per-step time and `Train Total`, all finite, at the expected steps |
| C10 | `ns_eval.json` has PSNR/SSIM/LPIPS/fps for the validated checkpoint |
| C11 | export: 32 renders + GT at 640×480, GT sha256 = manifest, cache = source PNG, `names.txt` = split order |
| C12 | official `results.json` / `per_view.json` valid (§2) |
| C13 | unified PSNR − `ns-eval` PSNR within 0.05 dB |
| C14 | gsplat JIT cache hit (no compile message, `.so` unchanged) |
| C15 | `depth_metrics.json` valid, frames = test list, disjoint from train, mean valid fraction ≥ 0.5 |
| C16 | median(rendered) / median(GT) in [0.5, 2.0] |
| C17 | identity transform byte-identical and same numbers; small transform changes the render (§4) |
| C18 | PLY source frames = training frames, disjoint from test |
| C19 | B1 only: `depth_loss` logged at every 10th step, finite and > 0; smoke: mean over steps [900, 1000) < mean over [0, 100) (**plan revision R2**, decided before any B1 run; replaces "value at step ~1000 < value at step 0", which compared two random frames); `config.yml` differs from the reference run (M0_smoke / B0_A) only in the plugin's five keys; G1: step-0 `main_loss` equals the reference run's within 1e-6 |
| C20 | no OOM (log lines and the torch allocator's `num_ooms`), no NaN/Inf in losses, checkpoint, exported arrays or depth metrics, every stage exit code 0 |

Preflight additionally checks: cwd and stdin, the run profile, the env (`CONDA_DEFAULT_ENV=nerfstudio_wp1`,
`TORCH_EXTENSIONS_DIR`, `pip freeze` and `conda list` against the lock files), the GPU (one RTX 4060 Ti, idle),
and the plugin state: B0-type runs refuse to start if the plugin is installed; B1 runs require exactly the
recorded plugin (version 0.1.0, editable source, one entry point) and `pip freeze` = lock + its two lines.

## 8. Run-to-run noise (one same-seed rerun)

B0b repeats B0's command with the same seed (`machine.seed=42`); gsplat's backward pass uses atomic additions, so
the runs are not bit-identical. One rerun gives one sample of the noise, **not** a variance or a confidence
interval: unified PSNR −0.041 dB, SSIM +0.0004, LPIPS-VGG −0.0004; depth L1 −0.003 m, AbsRel −0.001, RMSE
−0.016 m, δ<1.25 −0.001; Gaussians +537; training time +1.5 s. Per view, the PSNR difference ranges from −0.64 to
+0.30 dB (standard deviation 0.18 dB), much larger than the difference of the means. WP3 should use these
numbers only with this qualification ("larger / smaller than one rerun's difference").

## 9. Re-evaluating an existing checkpoint

```
conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1
CFG=outputs/<run>/<method>/run/config.yml
python scripts/30_render_test.py --config $CFG --out outputs/<run>/<new_dir> --report <report.json> \
       [--pose-transform identity|<T.json>] </dev/null
(conda activate gaussian_splatting && cd /home/ryan/ws/vamr/3dgs/gaussian-splatting && python -B metrics.py -m /home/ryan/ws/vamr/wp1/outputs/<run>/<new_dir>)
python scripts/40_depth_metrics.py --export outputs/<run>/<new_dir> --render-report <report.json> --out <depth.json> </dev/null
```

Export directories are never overwritten (the script refuses existing folders).

## 10. Limitations

- Depth metrics are agreement with sensor depth, on 79.7 % of the test pixels (GT missing on 16.5 %, out of range
  3.8 %), with expected (not median) rendered depth.
- One seed, one rerun (§8); 32 test views from one sequence and one split.
- The test views were monitored during training: `val_filenames` equals `test_filenames` and all 32 views were
  evaluated every 1000 steps (one view every 100 steps). The numbers were not used to select a checkpoint, a model
  or a hyper-parameter, but the test split was monitored, not untouched.
- The alignment hook is only shown to be bit-neutral (identity) and effective (small transform); its use for
  aligned evaluation is untested until WP2.
- C16 is a coarse unit detector: a poor model can fail it with correct units, and compensating errors can pass it;
  the decisive unit check is the M0a negative control (§6).
