# Summary

State of the repository after working through the build order in `PROJECT_BRIEF.md`
(2026-11-16 to 2026-11-17, unattended). Details are in `README.md` (how to use),
`DECISIONS.md` (70 numbered choices with reasons), `CHANGELOG.md` (per step: works /
assumed) and `BLOCKED.md`.

## Where things stand

All six steps of the build order are done and nothing is blocked. The framework runs
end to end for the custom method, stock Splatfacto and three external methods, and
every part has tests. **No experiment has been run at full length**: every number in
this repository comes from 200 to 300 iteration runs on 24 frames (plus one
3000-iteration run in step 1). They show that things work and act in the right
direction, not how well any method performs.

| Step | Status | Evidence |
| --- | --- | --- |
| 1. Environment + plain Splatfacto run | done | 3000 iterations on 250 frames in 70 s: PSNR 18.62, SSIM 0.619, LPIPS 0.400 |
| 2. Runner + evaluator + results table | done | evaluator matches Nerfstudio's own evaluation (PSNR 18.620 vs 18.621) |
| 3. Degradations with manifests and composition | done | test frames verified byte-identical; poses reproducible from the manifest |
| 4. Custom Splatfacto subclass, 8 switches | done | one GPU smoke test per switch; all-off equals stock (15.630 vs 15.631 dB) |
| 5. External adapters | done | Splatfacto-W, DN-Splatter, BAD-Gaussians each train, export and evaluate |
| 6. Example matrices for Stage 0, 1, 2 | done | 68 + 185 + 90 runs validate; slices of Stage 0 and Stage 2 smoke-run |

Tests: 146 in total (130 fast in about 30 s, 16 on the GPU), all passing in 10 minutes at the final commit (`scripts/check.sh`).

## Versions

Main environment `r3dgs` (all pins in `envs/`):

| Component | Version |
| --- | --- |
| OS / GPU | WSL2 Ubuntu 26.04, RTX 5070 Ti Laptop (sm_120), driver CUDA 13.5 |
| conda | Miniforge, conda 26.9.4 |
| Python | 3.11.18 |
| PyTorch / torchvision | 2.13.0+cu129 / 0.28.0+cu129 |
| CUDA toolkit / compiler | 12.9 (nvcc 12.9.86) / gcc 14.4.0, both from conda-forge |
| Nerfstudio | 1.1.5 |
| gsplat | 1.5.3 (overrides Nerfstudio's pin of 1.4.0), compiled locally |
| numpy | 1.26.4 |

External environments are clones of it with other Nerfstudio/gsplat versions:
`r3dgs-sfw` (1.1.5 / 1.4.0), `r3dgs-dn` (1.1.3 / 1.0.0), `r3dgs-bad` (1.0.3 / 0.1.11).

## What the smoke runs showed

300 iterations, 24 frames (21 train, 3 test). Direction only.

| Switch | Observation |
| --- | --- |
| `depth_init` | PSNR 15.6 to 22.4 dB, depth L1 0.68 to 0.13 m |
| `depth_loss` (0.2) | depth L1 0.68 to 0.18 m, PSNR unchanged |
| `pose_opt` + `depth_init`, jitter severity 3 | ATE 3.14 to 2.18 cm, rotation error 1.82 to 0.74 degrees |
| `pose_opt` alone, jitter severity 3 | ATE 3.14 to 2.46 cm, but rotation error rose from 1.82 to 2.40 degrees |
| `pose_prior` (1.0) | pose corrections shrink from 2.1 cm to 0.1 cm |
| `pose_precond` | runs; no improvement over plain `pose_opt` (ATE 2.79 vs 2.46 cm) |
| `exposure` scalar / affine | learned gains correlate 0.97 with the injected ones; PSNR 14.8 to 15.0 (scalar), 13.6 (affine) |
| `blur_weight` (0.8), half the frames blurred | sharpness score separates blurred frames; PSNR unchanged (15.5 vs 15.6) |
| Test-pose alignment | 30 cm / 10 degree common offset: 12.1 dB unaligned, 22.38 dB aligned, 22.39 dB without offset |

In the Stage 2 slice (jitter + exposure + blur at severity 2, 18 method variants) all
runs completed. The only clear effect at this length was depth: every `@depth` variant
reached about 19.6 to 19.9 dB against about 15.2 dB for `@rgb`. Differences between
correction combinations were within 0.3 dB, which is not meaningful at 300 iterations.

## Decisions that most need your review

These change what the experiments mean. Numbers refer to `DECISIONS.md`.

1. **Baseline initialisation (16, 50).** There are no SfM points, so the baseline
   starts from random Gaussians. Depth initialisation is far better. Decide whether
   "the baseline" is random-init or depth-init; the stage matrices currently run both
   (`@rgb` and `@depth`).
2. **Pose jitter sigma is per axis (32).** Severity 3 ("1 degree, 2 cm") gives about
   3.3 cm RMSE and 1.7 degrees mean error in 3D. Set `sigma_mode: magnitude` if the
   numbers in the brief were meant as total magnitude.
3. **Drift model (33).** A tangent-space random walk scaled to the exact end error,
   with rotation at 0.5 degrees per cm. It is not a simulated odometry chain.
4. **Blur (36, 51, 52, 67).** Averaging 9 or 13 frames of a 30 Hz stream gives
   multi-exposure ghosting rather than a streak. `blur_weight` can only help when some
   frames are sharper than others, so the matrices test it with half the frames blurred
   (`fraction: 0.5`), which is a change to the brief's blur definition.
5. **Exposure (46, 48).** Any per-image exposure model reconstructs the scene at the
   mean training exposure. If the injected offsets do not average to zero, test renders
   are globally off in brightness; `cc_psnr` was added to show this separately.
6. **gsplat 1.5.3 instead of Nerfstudio's pinned 1.4.0 (5).** Chosen because the brief
   asks for the latest gsplat. Works for Splatfacto; broke Splatfacto-W, which uses 1.4.0.
7. **Alignment is Sim(3) by default (21).** Use `eval.alignment: se3` if scale must not
   be absorbed.
8. **Stage 2 "winners" are placeholders (66)**, and all stage matrices use 30000
   iterations with one seed (65). Stage 1 at that length is roughly a day of GPU time.
9. **Cost comparisons (59, 25).** DN-Splatter starts from 500000 Gaussians (its
   default) against 50000, and training time includes start-up and image caching.

## Not verified

- Anything at full training length, on the 250-frame sequence, or with more than one seed.
- Whether `pose_opt` converges without depth initialisation, and whether `pose_precond`
  or `blur_weight` help at all. All loss weights and learning rates are first guesses.
- `envs/setup_external.sh` and `envs/setup_r3dgs.sh` were written from the commands used
  interactively and have not been re-run from scratch on a clean machine.
- External methods run on a much newer PyTorch than they were written for, with
  dependencies installed past their declared ranges. Training and export work; their
  other tools were not tried. Their hyper-parameters are the authors' defaults.
- `ns-eval` / `ns-render` from the command line do not work in these environments
  (PyTorch's safe checkpoint loading); use the runner's export instead.
- The frame-averaging blur and exposure change assume an sRGB camera response.
- PPISP, WildGaussians and Robust Gaussian Splatting from the reference list are not wrapped.

## Things done outside the project folder

- Miniforge installed at `~/miniforge3` with four environments (about 16 GB each).
- PyTorch and gsplat caches in `~/.cache/torch*` (default locations).
- Nothing was ever written under `/mnt`. The originally suggested output folder there was
  listed once at the very start, before the instruction to stay out of `/mnt`.
- Local git commits use the name "ztiancheng" and the account e-mail; nothing was pushed.

## Incidents

- **WSL shut down once** while gsplat 1.4.0 was compiling with 10 parallel jobs (about
  3 GB each on a 15 GB machine). No work was lost. `MAX_JOBS=2` is now set in every
  environment; the rebuild peaked at 6.9 GB. Any new environment needs the same setting.
- A commit in step 2 briefly contained a failing test because the test result was not
  checked before committing; it was amended, and `scripts/check.sh` now gates commits.

## Suggested next steps

1. Decide items 1 to 4 above, then edit `configs/degradations.yaml` and the stage matrices.
2. `python -m robust3dgs.runner run configs/matrices/stage0_builtin.yaml --smoke` to see
   a whole stage in miniature, then run it for real (about 68 runs).
3. Tune `pose_lr` / warm-up and the exposure learning rate on one degraded sequence
   before starting Stage 1.
