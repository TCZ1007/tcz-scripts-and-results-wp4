# Project brief: degradation-aware 3DGS robustness framework

Read this file fully before writing any code. It is the context for a university
group project (VAMR, "Degradation-Aware 3D Gaussian Splatting for Robotic
Mapping"). This repository covers the experiment framework, with the focus on
WP4 (robustness improvement).

## 1. Goal

Study how 3D Gaussian Splatting (Nerfstudio's Splatfacto) fails under three
disturbances, and find a lightweight correction that handles all three:

- **Pose errors**: per-frame jitter and accumulated drift
- **Exposure changes**: per-image brightness variation
- **Motion blur**

The repository must make it cheap to (a) generate degraded data, (b) train any
method or combination of corrections on it, (c) evaluate every run the same way,
and (d) collect all results in one table.

Nothing below is final. Every item tagged **[DEFAULT]** is a placeholder choice
that the group or supervisor may change, so it must live in configuration, never
hard-coded.

## 2. Design: one framework, two kinds of methods

Build ONE config-driven framework, not several.

**Modular corrections** are small, independent switches on a single custom
Splatfacto subclass (registered as its own Nerfstudio method). Any subset can be
enabled together, so a "combination" is just a set of flags:

| Switch | What it does |
| --- | --- |
| `pose_opt` | Nerfstudio camera optimizer on/off (off, SO3xR3, ...) |
| `pose_precond` | CamP-style preconditioning of the pose parameters |
| `pose_prior` | Regulariser pulling refined poses toward their initial values |
| `exposure` | none / bilateral grid (built in) / per-image scalar gain / per-image affine RGB |
| `exposure_reg` | Penalty on the mean exposure offset so brightness cannot drift |
| `depth_loss` | Sensor-depth loss with weight and warm-up schedule (0 = off) |
| `depth_init` | Initialise Gaussians from back-projected sensor depth instead of SfM/random |
| `blur_weight` | Down-weight blurred frames (per-frame sharpness score) in the loss |

**External methods** (BAD-Gaussians, Splatfacto-W, DN-Splatter, anything added
later) are wrapped by thin adapters. An adapter declares: its environment, the
command to train, and how to export renders, depth and refined poses in the
common output format. External methods may need their own Python environment;
the runner must support a per-method environment.

Both kinds write the same output layout, so one evaluator scores everything.

## 3. Repository layout (suggested)

```
configs/        experiment matrices (YAML): dataset, degradation, severity, method, flags, seed
degrade/        degradation generators + registry
methods/        custom Splatfacto subclass + correction modules
adapters/       wrappers for external methods
evaluate/       metrics, pose alignment, cost logging
runner/         expands a matrix into runs, launches them, skips finished ones, resumes
results/        one row per run (CSV/Parquet) + per-run artefacts
envs/           environment files, one per environment, exact versions pinned
tests/          tiny smoke tests that run in minutes
```

## 4. Defaults to implement now

**Environment [DEFAULT]**: WSL2 Ubuntu, conda. Latest stable Nerfstudio and
gsplat. The GPU is an RTX 5070 Ti laptop card (50-series), which is expected to
need a recent PyTorch built for CUDA 12.8 or newer; Nerfstudio's documented
install pins an older PyTorch and will probably fail. Resolve this at install
time, then pin the exact working versions in `envs/`. Do not build anything on
top until one plain Splatfacto run completes end to end.

**Dataset [DEFAULT]**: TUM RGB-D `freiburg3_long_office_household`. Subsample to
roughly 250 frames (every ~10th). Hold out every 8th selected frame as the test
set. Verify the intrinsics/distortion for this sequence from the TUM site rather
than assuming. Write a converter from TUM format (rgb, depth, groundtruth
trajectory, timestamp association) to Nerfstudio format including depth paths.
Dataset choice and subsampling are config values.

**Baseline**: uncorrected Splatfacto, every switch in section 2 off. Confirm
that the pose optimizer and bilateral grid are actually off in this config.

**Degradations [DEFAULT]**, each with a seed and 4 severity levels, applied to
TRAINING frames only (test images and test poses always stay clean):

- Pose jitter: independent per-frame perturbation sampled on se(3). Rotation
  sigma 0.25 / 0.5 / 1 / 2 degrees, translation sigma 0.5 / 1 / 2 / 4 cm.
- Pose drift: random walk (accumulated small increments) scaled to reach a
  chosen end-of-sequence error, e.g. 2 / 5 / 10 / 20 cm with matching rotation.
- Exposure: per-image gain of 2^d EV, d uniform in [-s, s], s = 0.5 / 1 / 1.5 / 2,
  applied in approximately linear intensity (undo gamma, scale, redo, clip).
- Motion blur: average N neighbouring frames from the full 30 Hz stream around
  each selected frame, N = 3 / 5 / 9 / 13. Keep a kernel-based alternative
  behind the same interface.

Degradations must compose (e.g. jitter + exposure + blur) in a defined order.
Each generated dataset is written to disk with a manifest recording type,
severity, seed and the exact perturbation applied to every frame.

**Evaluation**, identical for every run:

- Image quality on clean held-out views at ground-truth poses: PSNR, SSIM, LPIPS
- Geometry: rendered depth vs sensor depth on valid pixels (L1 and RMSE)
- Poses: error of refined training poses vs ground truth (ATE, rotation error)
- Cost: training time, peak GPU memory, final Gaussian count
- If a run refined its training poses, the scene may have shifted. Estimate the
  rigid/similarity alignment between refined and ground-truth TRAINING poses and
  apply it to the test poses before rendering. Never optimise test poses.

## 5. Experiment stages the framework must be able to express

- **Stage 0**: built-in options (`pose_opt`, bilateral grid), alone and together.
- **Stage 1**: methods compared within each single disturbance.
- **Stage 2**: combinations compared under joint disturbances (pose+exposure,
  pose+blur, all three). Target combination: pose winner + exposure winner +
  blur down-weighting, with and without depth loss. Alternative: BAD-Gaussians
  plus an exposure term.
- Depth is undecided: every experiment must be runnable both with depth
  (init and/or loss) and without it, by flag.

No full experiment campaign yet. The current aim is the framework plus smoke
tests (a few hundred iterations on a handful of frames).

## 6. Build order

1. Environment + one plain Splatfacto run on the converted TUM sequence.
2. Runner + evaluator + results table, with the baseline only.
3. Degradation generators with manifests and composition.
4. Custom Splatfacto subclass with switches, one at a time, each with a smoke test:
   pose_opt, exposure (scalar), depth_loss, blur_weight, pose_precond, the rest.
5. External adapters: DN-Splatter, BAD-Gaussians, Splatfacto-W.
6. Example matrices for Stage 0, 1 and 2.

After each step: run the smoke tests, commit, and note in a CHANGELOG what
works and what is assumed.

## 7. References

- Kerbl et al., 3D Gaussian Splatting (2023)
- Tancik et al., Nerfstudio (2023); Splatfacto docs
- Sturm et al., TUM RGB-D benchmark (2012)
- Park et al., CamP: Camera Preconditioning for NeRF (2023)
- Deutsch et al., PPISP (2026), github.com/nv-tlabs/ppisp
- Turkulainen et al., DN-Splatter (2024), github.com/maturk/dn-splatter
- Zhao et al., BAD-Gaussians (2024), github.com/WU-CVGL/BAD-Gaussians
- Xu et al., Splatfacto-W (2024), github.com/KevinXu02/splatfacto-w
- Darmon et al., Robust Gaussian Splatting (2024) (no public code found)
- Kulhanek et al., WildGaussians (2024)
