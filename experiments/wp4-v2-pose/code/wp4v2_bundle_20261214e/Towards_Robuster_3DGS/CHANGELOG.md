# Changelog

## Step 1: environment + one plain Splatfacto run (2026-11-16)

Works
- Conda env `r3dgs` (recipe `envs/setup_r3dgs.sh`, exact pins in `envs/r3dgs.*`):
  Python 3.11.18, torch 2.13.0+cu129, torchvision 0.28.0+cu129, CUDA toolkit 12.9
  (nvcc 12.9.86), gcc 14.4.0, nerfstudio 1.1.5, gsplat 1.5.3, numpy 1.26.4.
- gsplat CUDA backend compiles and runs on the RTX 5070 Ti Laptop GPU (sm_120).
- `python -m robust3dgs.data.tum <dataset.yaml>` converts TUM RGB-D to Nerfstudio
  format with depth paths and a train/test split (250 frames: 219 train, 31 test).
- Plain Splatfacto (pose optimizer off, bilateral grid off) trains 3000
  iterations in 70 s and evaluates on the 31 held-out views:
  PSNR 18.62, SSIM 0.619, LPIPS 0.400, about 300k Gaussians.
- 6 converter unit tests on a synthetic TUM sequence.

Assumed / not done
- `ns-eval` fails in this env (PyTorch safe loading); evaluation goes through our own code.
- The 3000-iteration run is a functional check, not a tuned baseline.
- Random initialisation (no SfM points).

## Step 2: runner + evaluator + results table, baseline only (2026-11-16)

Works
- `python -m robust3dgs.runner run <matrix.yaml>` expands a YAML matrix
  (datasets x degradations x data seeds x methods x seeds, plus optional groups),
  runs each run through train, export and eval, skips finished runs, resumes at the
  failed stage, restarts runs whose spec changed, and keeps going after failures.
- Adapter interface with per-method conda environment; adapters `splatfacto`
  (stock Nerfstudio) and `dummy` (no GPU).
- Common export for Nerfstudio models: test renders, metric depth, training poses,
  test-pose alignment when poses were refined.
- Evaluator: PSNR, SSIM, LPIPS, depth L1/RMSE, pose ATE/rotation error, cost.
  Agrees with Nerfstudio's own evaluation on the step 1 model.
- `results.csv` with one row per run; baseline row confirms camera optimizer `off`
  and bilateral grid `False` read back from the saved training config.
- 38 tests (37 fast + 1 GPU smoke test of 300 iterations), all passing in 25 s.

Assumed / not done
- Degradations are not implemented yet; only `clean` runs.
- Test-pose alignment is exercised by unit tests only until `pose_opt` is used in step 4.
- Training cannot be resumed from the middle of a run (it is repeated instead).

## Step 3: degradation generators (2026-11-16)

Works
- Four operators behind one registry: `pose_jitter`, `pose_drift`, `exposure`,
  `motion_blur` (frame averaging from the 30 Hz stream, or a kernel).
- Four severity levels each, defined in `configs/degradations.yaml`.
- Applied to training frames only; test images, test poses and all depth maps are unchanged
  (checked byte for byte in the tests).
- Composition in a fixed order with independent random streams per operator.
- `manifest.json` per dataset: resolved parameters, seed, order, and the exact twist,
  gain or frame list for every training frame; poses can be reproduced from it exactly.
- `python -m robust3dgs.degrade <clean_dir> --ops '[...]'` and use from matrices.
- 63 tests (61 fast + 2 GPU smoke tests), all passing.

Assumed / not done
- sRGB is assumed as the camera response.
- Drift is a tangent-space random walk, not a simulated odometry chain.
- No rolling-shutter or depth degradation.

## Step 4: custom Splatfacto subclass with switches (2026-11-16)

Works (each switch has its own GPU smoke test, 300 iterations on 24 frames)
- `robust-splatfacto` registered with Nerfstudio; with all switches off it matches stock Splatfacto.
- `pose_opt`: poses are refined, test poses are aligned before rendering. With depth
  initialisation on jittered poses: ATE 3.14 to 2.18 cm, rotation error 1.82 to 0.74 degrees.
- `exposure` scalar and affine: learned gains correlate 0.97 with the injected exposure changes.
  `bilateral_grid` maps to the built-in grid.
- `depth_loss`: depth L1 0.68 to 0.18 m. `depth_init`: PSNR 15.6 to 22.4, depth L1 0.13 m.
- `blur_weight`: sharpness scores separate blurred from sharp frames on real data.
- `pose_precond`: preconditioner built for all cameras, Jacobian verified numerically.
- `pose_prior`: pose corrections shrink by more than 10x at weight 1.
- `exposure_reg`: mean log-gain stays below 0.05 while per-image gains are still learned.
- Evaluator additionally reports colour-corrected PSNR.
- 100 tests (89 fast in 15 s, 11 GPU in about 6 minutes), all passing at that point.

Assumed / not verified
- All numbers above are from 300-iteration smoke runs on 24 frames. They show that the
  switches act in the right direction, not how well they work at full length.
- `pose_opt` alone (random initialisation, 300 steps) moved the poses but did not reduce
  the rotation error; whether it converges in a full run is untested.
- `pose_precond` did not improve on plain `pose_opt` in the smoke run; no tuning was done.
- `blur_weight` showed no PSNR gain in the smoke run (15.5 vs 15.6).
- Exposure learning rate (5e-3) and all loss weights are untuned first guesses.

## Step 5: external adapters (2026-11-17)

Works (each verified by a 300-iteration run through the runner, same evaluator)
- `splatfacto_w` (env `r3dgs-sfw`), `dn_splatter` (env `r3dgs-dn`), `bad_gaussians`
  (env `r3dgs-bad`): train, export to the common layout, evaluated, row in the table.
- BAD-Gaussians: refined (mid-exposure) poses exported, test poses aligned.
- `bad_gaussians` with `exposure: scalar`: our exposure term on top of BAD-Gaussians;
  learned gains correlate 0.97 with the injected exposure changes.
- `envs/setup_external.sh <method>` recreates each environment; versions pinned in `envs/`.
- A run whose environment is missing fails with a message naming the setup command.

Assumed / not verified
- Only smoke-length runs. Nothing is known about how these methods perform at full length
  on this data, and their hyper-parameters are the authors' defaults.
- `envs/setup_external.sh` was written from the commands used interactively; it has not
  been re-run from scratch.
- Old Nerfstudio versions (1.0.3, 1.1.3) run on PyTorch 2.13 with dependencies newer than
  they declare. Training and export work; other Nerfstudio tools were not tried.
- Incident: an unlimited parallel gsplat compile exhausted memory and stopped WSL. Fixed
  by `MAX_JOBS=2` (see `envs/README.md`).

## Step 6: example matrices (2026-11-17)

Works
- `configs/matrices/stage0_builtin.yaml` (68 runs), `stage1_single.yaml` (185),
  `stage2_joint.yaml` (90) expand and validate; tests check their structure.
- Runner additions: `variants` (with/without depth), `validate`, `--smoke`.
- README with usage, flags, result columns and extension points.

Assumed / not done
- No stage matrix has been run at full length (no campaign, as instructed).
- Stage 2 uses placeholder winners.

Test status after step 6: 129 tests (113 fast in about 30 s, 16 GPU), all passing in 12 minutes.

## After the build order (2026-11-17)

- Alignment made robust for straight-line trajectories; `pose_offset` diagnostic degradation;
  end-to-end test of the test-pose alignment (12.1 dB unaligned, 22.38 dB aligned, 22.39 dB reference).
- Evaluator tests on hand-made run directories; checks on the converted real sequence
  (frame count, split, intrinsics, depth reprojection).
- Smoke slices of the stage matrices: Stage 0 `jitter_s2` (4 runs) and Stage 2 `all3_s2` (18 runs) all completed.
- `SUMMARY.md`, `README.md`, `envs/README.md` written.
- 146 tests (130 fast, 16 GPU), all passing in 10 minutes.

## WP2 v2 protocol, test-time pose score, new corrections (2026-12-07)

Works
- `robust3dgs/wp2/` (train, evaluate, plan, check; see its README): WP4 methods on WP2 v2's own
  condition folders with WP2's ns-train options, seeds and evaluation.
  - Parsed config of `fixed` / `so3` equals WP2's saved `config.yml` field by field (fr1 and fr3);
    a smoke run's saved config differs only in `max_num_iterations`.
  - Evaluator on WP2's own `fr1_clean_k0_fixed` / `_so3` checkpoints reproduces WP2's stored
    per-view val metrics (max |diff| 2e-6 dB PSNR, 2e-7 SSIM, 1e-6 LPIPS) and exported poses bitwise.
  - Added score type `tto` (decision 73): fr1 val fixed 24.73 dB, so3 26.80 dB (WP2 aligned: 22.38 / 19.32).
  - Test split refused unless `--split test --allow-test` (written to `sealed/`).
- New switches: `pose_time_offset`, `pose_spline_knots` (+ `pose_spline_prior`), exposure `linear`
  (decisions 74-76); flag table moved to `robust3dgs/methods/cli.py`, shared by both runners.
- `configs/wp2/methods.yaml`: 16 methods (controls `fixed`, `so3`; pose, shared-pose, depth, exposure, blur).
- Smoke run of all 16 methods on fr1 WP2 conditions (2000 iterations, TTO 20 steps): all train, slim
  and evaluate. Learned values point the right way: `exp_linear` gain spread 0.408 EV for injected
  0.406 EV; time offset -5.3 ms on clean data after 2000 steps (warm-up 1000; full-length clean SO3xR3
  analysis gave -10.5 ms).
- Modules used on the cluster import under Python 3.8; nothing is installed into WP2's env
  (`NERFSTUDIO_METHOD_CONFIGS`).
- 159 fast tests pass (29 new: `tests/test_methods_shared_pose.py`, `tests/test_wp2.py`; the WP2
  checks need `R3DGS_WP2_ROOT`).

Assumed / not done
- No full-length (30 000 step) WP4 run yet; smoke numbers say nothing about which method is better.
- Not yet run in WP2's cluster env (torch 2.1.2, Python 3.8): the torch-dependent method modules are
  only syntax-checked for 3.8.
- Learning rates of the new parameters, knot count, prior and exposure-regulariser weights are first guesses.
- PPISP, rolling-shutter / velocity-based blur (Seiskari et al. 2024) not implemented.
- Added (2026-12-08): score type `local` (decision 79), held-out exposure interpolation for `local` / `tto`
  (decision 80), diagnostic `exp_oracle` (decision 81), `--score-types` subset option, method
  `so3_exp_linear` (SO3xR3 + linear exposure gain), method `so3_depth_exp_linear` (adds the depth loss; local
  3-seed check: no gain over `so3_exp_linear`, not planned for va). 7 new tests (`tests/test_wp2_local_score.py`);
  full suite 182 passed.
- Added (2026-12-11): `so3hi` / `so3hi_exp_linear` (pose learning rate 1e-3, decision 82); motion-blur model
  (`robust3dgs/methods/blur.py`, flags `blur_model`, `blur_samples`, `blur_init_ms`, `blur_start`, `blur_linear`,
  `blur_lr`, `blur_frame_lr`; method `so3hi_exp_blur`; decision 83). 9 new tests (`tests/test_methods_blur.py`).
- The modules used on the cluster now run (CPU, rasteriser replaced by a stub) with the cluster's exact versions:
  Python 3.8.20, torch 2.1.2, nerfstudio 1.1.5, gsplat 1.4.0. The real GPU path there is still untested.
- Score type `localw` (decision 84), flag `pose_trans_penalty` (Nerfstudio's `trans_l2_penalty`; explored, not used).
