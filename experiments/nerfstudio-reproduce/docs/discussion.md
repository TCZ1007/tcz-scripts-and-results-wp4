# Discussion: differences, limitations, next steps

Results are in [results.md](results.md). This page lists everything that differs between the splatfacto runs
and official 3DGS E0, what the results do not show, and what could come next.

## 1. Differences from official 3DGS

**Third-party code: no change.** No file of nerfstudio (tag v1.1.5, `6b60855`), gsplat 1.4.0 or official 3DGS
(`54c035f`) was modified. Checked before and after every run (check 05, check 14) and afterwards by
`scripts/60_code_state.sh` (RECORD sha256 of both packages, clean clone, pinned JIT binary; `RESULT: OK`).

The differences below are all **recorded and none is isolated**: N0 − E0 is their combined result, and no
experiment here separates them.

### 1.1 Implementation and defaults

| Item | N0 (splatfacto defaults) | E0 (official 3DGS defaults) |
|---|---|---|
| Implementation | nerfstudio 1.1.5 + gsplat 1.4.0 rasterizer | official graphdeco-inria code `54c035f` with its rasterizer |
| Training resolution | `num_downscales=2`: 1/4 for steps 0–3k, 1/2 for 3k–6k, then full | full resolution throughout |
| Densification / culling | `densify_grad_thresh=0.0008`, `cull_alpha_thresh=0.1`, `stop_split_at=15000` (splatfacto preset) | official defaults |
| Training background | random colour every step | black |
| Evaluation background | `(0.1490, 0.1647, 0.2157)` | black |
| Coordinates | reoriented, centred and scaled (`auto_scale_poses=True`, `orientation_method=up`, `center_method=poses`) | original COLMAP coordinates |
| Seed | 42 (nerfstudio default) | 0 (official `safe_state`) |
| Final step label | step 29999 (30k updates) | iteration 30000 |
| In-training evaluation / saves | one test image every 100 steps, all 32 every 1000 steps; checkpoint every 2000 | at 7k and 30k only |
| Logging | `--vis tensorboard` (no web viewer) | official TensorBoard logging |

The splatfacto defaults were kept on purpose (root rule: start from the implementation's defaults). The full
list of kept fields is in [training.md §4](training.md#4-training-settings).

### 1.2 Data handling that differs (our setup, decision D2)

*truck*'s COLMAP camera is 1957×1091 while the images are 979×546, and nerfstudio's default setup does not run on
that ([training.md §3](training.md#3-camera-size-mismatch-and-the-d2-setup)). Our D2 setup (symlinks +
`--downscale-factor 2 --downscale-rounding-mode ceil`) halves the COLMAP intrinsics; official 3DGS instead scales
the focal length by image size / COLMAP size and puts the principal point at the image centre. Measured
difference (nerfstudio − official equivalent): fx −0.051%, fy −0.092%, cx and cy −0.25 px.

### 1.3 JPEG decoding of the input images

nerfstudio 1.1.5 requires Pillow ≥ 10.3; in its env Pillow 10.4.0 decodes JPEG with libjpeg-turbo. E0's env decodes
with Pillow 9.2.0 + IJG libjpeg 9. The decoded truck images differ in all 251 files (test views: 61.5% of pixels,
mean |Δ| 0.665 levels, max 42). So **N0 and E0 were trained on slightly different input pixels**. The evaluation
removes this difference on the GT side (main table GT = E0's GT bytes) and shows its size with the sensitivity
table ([evaluation.md §3](evaluation.md#3-which-gt-pixels-decision-d3), [results.md §3](results.md#3-gt-decoder-sensitivity-22)).
On the training side it remains. Details: [environment.md §9.1](environment.md#91-jpeg-decoding-differs-between-the-two-envs).

### 1.4 Environment

Separate conda env `nerfstudio` (python 3.8, torch 2.1.2+cu118, CUDA 11.8 in the env) built by the official v1.1.5
"From source" route without any fix; the only deviations are planned (no tiny-cuda-nn, tag clone, `-y`,
`python -m pip`). `cv2` is OpenCV 5.1.0 instead of the pinned headless 4.10.0.84 (two packages installed); for
*truck* this is not on the training path ([environment.md §9.2](environment.md#92-two-opencv-packages-outcome)).

### 1.5 Evaluation

Identical for both rows of the main table: same 32 views, same resolution, same GT bytes, official `metrics.py`
with LPIPS-VGG on lossless PNG renders. The only evaluation-side differences are the ones inherent to the models:
the evaluation background above and nerfstudio's rendering path (our export, which uses nerfstudio's own
`get_outputs_for_camera`). nerfstudio's own `ns-eval` uses different metric code and GT and is reported only in an
appendix.

## 2. Limitations

1. **One scene, one resolution.** Only *truck* at 979×546.
2. **One run per configuration, one rerun.** N0b − N0 and E0b − E0 are single rerun differences. They give a scale
   for "small", not a variance; no significance test was run. The 32 test views come from one model per run and are
   not independent samples.
3. **Nothing isolated.** The system differences in §1 change together. The SSIM/LPIPS gap is reproducible in
   these runs but its source is unknown.
4. **Time and memory are measured under different conditions** (nerfstudio's in-training evaluations, different
   timers), so only directions are reported; the 500 ms nvidia-smi sampling missed a short memory transient in
   N0/N0b (the torch peaks are reported next to it).
5. **N2 has no test-time pose alignment**, so its lower test metrics cannot be interpreted as reconstruction
   quality.
6. **The rotation statistics written at run time for N2 were wrong** (float32 `acos`); corrected values are in
   [results.md §7](results.md#7-camera-optimization-n2--test-poses-not-aligned). The collector still has the
   float32 formula.
7. **Host-specific paths** are hard-coded in the scripts (`/home/ryan/ws/vamr/...`).

## 3. Not concluded

- That splatfacto is better or worse than official 3DGS in PSNR on *truck*.
- That N0's lower SSIM/LPIPS comes from gsplat, from a particular default, from the D2 intrinsics, from the JPEG
  decoder, from the evaluation background or from the seed.
- No variance or confidence interval is estimated.
- Exact ratios of training time or peak memory between the implementations.
- Not shown: that camera optimization (SO3xR3) makes the reconstruction worse.
- That the larger PSNR shift of N0 under the turbo GT (+0.0526 vs +0.0280 dB for E0) is due to the decoder match
  between N0's training input and that GT (fits, not tested).

## 4. Next steps

None of these was run; the user decides.

| # | Step | Question it answers | Note |
|---|---|---|---|
| 1 | **N1** `splatfacto-big` (already a planned profile) | Does the larger preset change the SSIM/LPIPS direction relative to E0? Cost? | One run of the same wrapper, `scripts/20_run_ns.sh N1_truck_big splatfacto-big` |
| 2 | **N2 + test-time pose alignment**: freeze the Gaussians, optimize only the 32 test poses, then evaluate | Does the N2 drop come from a train/test pose mismatch? | Needs a new script and review; prerequisite for any pose-refinement evaluation |
| 3 | Look at the largest per-view differences side by side (000049 PSNR +1.54, 000001 −0.85, 000145 LPIPS +0.036) | Where do the per-view differences come from (background, edges, distant detail)? | Renders are on this host; no GPU needed |
| 4 | More reruns on each side | Run-to-run spread of SSIM/LPIPS | ~15–20 min per N run, ~45 min per E run |
| 5 | One-at-a-time isolation (evaluation background, input decoder, `num_downscales`, densification thresholds, …) | Source of N0 − E0 | Outside the current plan |

### What this means for WP1

WP1 needs a baseline reconstruction on a calibrated RGB-D sequence. From this comparison:

- nerfstudio 1.1.5 splatfacto is a usable 3DGS baseline: on *truck* it matches official 3DGS in PSNR within one
  rerun difference, is slightly lower in SSIM/LPIPS, and is cheaper to train. Any WP1 result built on it should
  state that it is splatfacto, not official 3DGS.
- Compare per view, not only means: the implementations differ per view by much more than their means do.
- Fix the GT pixels (decoder, file format) and the evaluation background in the protocol, and score every
  method with one metric code. For a sequence stored as PNG the decoder question does not arise in the same
  form, but this was not checked.
- If a WP1 dataset has distortion parameters, nerfstudio's undistortion path uses `cv2`, which in this env is
  OpenCV 5.1.0 rather than the pinned 4.10.0.84; check it before trusting the cameras.
- Pose refinement (a WP4 candidate) cannot be evaluated with the default nerfstudio evaluation: test-time pose
  alignment (step 2) comes first.
- Depth supervision is not part of this env; DN-Splatter pins nerfstudio 1.1.3 + gsplat 1.0.0 and would need a
  separate env (decision D1 deferred to WP1).
