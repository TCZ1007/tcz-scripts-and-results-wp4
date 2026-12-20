# Degradation-aware 3DGS robustness framework

Experiment framework for studying how 3D Gaussian Splatting (Nerfstudio's Splatfacto)
fails under pose errors, exposure changes and motion blur, and which lightweight
corrections help. It generates degraded data, trains any method or combination of
corrections on it, evaluates every run the same way and collects one results table.

Context and goals: `PROJECT_BRIEF.md`. Choices made and why: `DECISIONS.md`.
What works and what is assumed: `CHANGELOG.md`. Open problems: `BLOCKED.md`.

**Comparing with WP2 v2:** use `robust3dgs/wp2/` (see `robust3dgs/wp2/README.md`), which runs
the methods on WP2's own inputs with WP2's settings and evaluation. The matrix runner below
uses its own data and degradations and is not comparable with WP2.

## Quick start

```bash
bash envs/setup_r3dgs.sh                 # once: main conda env "r3dgs" (see envs/README.md)
conda activate r3dgs

# data: download TUM fr3/long_office_household into data/raw/tum/, then convert
python -m robust3dgs.data.tum configs/datasets/tum_fr3_office.yaml        # 250 frames
python -m robust3dgs.data.tum configs/datasets/tum_fr3_office_tiny.yaml   # 24 frames, for smoke tests

# run an experiment matrix (skips finished runs, resumes failed ones)
python -m robust3dgs.runner run configs/matrices/smoke_baseline.yaml
cat results/smoke_baseline/results.csv

# tests
scripts/check.sh -m "not gpu"            # about 20 s
scripts/check.sh                         # plus GPU smoke tests, about 8 minutes
```

## How it fits together

```
configs/datasets/*.yaml      dataset choice, subsampling, split, intrinsics
configs/degradations.yaml    severity tables and composition order
configs/matrices/*.yaml      experiment matrices
        |
        v
runner  -- expands a matrix into runs; for each run:
   1. data     convert the dataset if needed, build the degraded copy (cached, with manifest)
   2. train    adapter.train_commands()   in the method's conda env
   3. export   adapter.export_commands()  -> common output layout
   4. eval     one evaluator for every method -> metrics.json
        |
        v
results/<matrix>/results.csv           one row per run
results/<matrix>/runs/<run_id>/        per-run artefacts
```

| Folder | Content |
| --- | --- |
| `robust3dgs/data/` | TUM RGB-D to Nerfstudio converter |
| `robust3dgs/degrade/` | degradation operators, registry, manifests |
| `robust3dgs/methods/` | `robust-splatfacto`: Splatfacto subclass with switches |
| `robust3dgs/adapters/` | one adapter per method, shared Nerfstudio train/export scripts |
| `robust3dgs/evaluate/` | metrics, pose alignment, evaluator |
| `robust3dgs/runner/` | matrix expansion, execution, results table |
| `configs/`, `envs/`, `tests/` | configuration, environment recipes with pinned versions, tests |
| `data/`, `outputs/`, `results/`, `third_party/` | generated; not in git |

## Experiment matrices

```yaml
name: example
results_dir: results/example
datasets: [configs/datasets/tum_fr3_office.yaml]
degradations:
  - {name: clean, ops: []}
  - {name: jitter_s2+exposure_s2, ops: [{type: pose_jitter, severity: 2}, {type: exposure, severity: 2}]}
data_seeds: [0]              # seed of the degradation
methods:
  - {name: baseline, adapter: robust_splatfacto}
  - {name: pose+exp, adapter: robust_splatfacto, flags: {pose_opt: SO3xR3, exposure: scalar}}
seeds: [0]                   # training seed
train: {max_iterations: 30000}
variants:                    # optional: run every method with and without depth
  - {name: rgb, flags: {}, adapters: [robust_splatfacto]}
  - {name: depth, flags: {depth_init: true, depth_loss: 0.2}, adapters: [robust_splatfacto]}
groups: []                   # optional: further blocks overriding any of the lists above
```

Runs are the product datasets x degradations x data_seeds x methods x seeds.

```bash
python -m robust3dgs.runner validate <matrix>          # build every command, run nothing
python -m robust3dgs.runner run <matrix> --smoke       # same matrix: tiny dataset, 200 iterations
python -m robust3dgs.runner run <matrix> --only jitter # subset by run id
python -m robust3dgs.runner list <matrix>              # status of every run
python -m robust3dgs.runner collect results/<matrix>   # rebuild results.csv
python -m robust3dgs.runner adapters                   # methods and their flags
```

Shipped matrices: `stage0_builtin` (68 runs), `stage1_single` (185), `stage2_joint` (90),
and four `smoke_*` matrices used by the tests. The stage matrices have not been run at
full length; see `SUMMARY.md`.

## Degradations

Defined in `configs/degradations.yaml`, applied to training frames only (test images and
test poses are never touched), composable, each with a seed and four severities.

| Type | What it does | Severity 1 / 2 / 3 / 4 |
| --- | --- | --- |
| `pose_jitter` | independent per-frame se(3) perturbation | 0.25 / 0.5 / 1 / 2 degrees and 0.5 / 1 / 2 / 4 cm (per axis) |
| `pose_drift` | random walk reaching a set end-of-sequence error | 2 / 5 / 10 / 20 cm and 1 / 2.5 / 5 / 10 degrees |
| `exposure` | per-image gain of 2^d EV in linear intensity, d uniform in [-s, s] | s = 0.5 / 1 / 1.5 / 2 |
| `motion_blur` | average of N neighbouring frames of the 30 Hz stream (`mode: kernel` for a line kernel; `fraction` to blur only some frames) | N = 3 / 5 / 9 / 13 |

```bash
python -m robust3dgs.degrade data/processed/tum_fr3_office \
    --ops '[{"type":"pose_jitter","severity":2},{"type":"exposure","severity":2}]' --seed 0
```

Each degraded dataset has a `manifest.json` with the resolved parameters, the seed and
the exact perturbation of every frame.

## Methods

`python -m robust3dgs.runner adapters` lists all of them with their flags.

| Adapter | Method | Conda env |
| --- | --- | --- |
| `robust_splatfacto` | custom Splatfacto subclass, all corrections as flags | `r3dgs` |
| `splatfacto` | stock Nerfstudio Splatfacto (built-in pose optimizer, bilateral grid) | `r3dgs` |
| `splatfacto_w` | Splatfacto-W (light variant) | `r3dgs-sfw` |
| `dn_splatter` | DN-Splatter | `r3dgs-dn` |
| `bad_gaussians` | BAD-Gaussians | `r3dgs-bad` |
| `dummy` | fake method without GPU, for tests | none |

Flags of `robust_splatfacto` (all off by default, any subset can be combined):

| Flag | Values | Effect |
| --- | --- | --- |
| `pose_opt` | `off`, `SO3xR3`, `SE3` | Nerfstudio camera optimizer (`pose_lr`, `pose_lr_warmup_steps` to tune) |
| `pose_precond` | bool | CamP-style preconditioning of the pose parameters |
| `pose_prior` | weight | pulls refined poses toward their initial values |
| `exposure` | `none`, `bilateral_grid`, `scalar`, `affine`, `linear` | per-image exposure model (`linear`: gain in linear light) |
| `exposure_reg` | weight | penalty on the mean exposure offset |
| `depth_loss` | weight | sensor-depth L1 loss (`depth_loss_start`, `depth_loss_warmup`) |
| `depth_init` | bool | initialise Gaussians from back-projected sensor depth |
| `blur_weight` | 0 to 1 | down-weight frames that are less sharp than their neighbours |
| `pose_time_offset` | bool | one learnable time offset for all frames (poses move along the trajectory) |
| `pose_spline_knots` | 0 or >= 2 | smooth low-frequency pose correction over time (`pose_spline_prior`) |

External environments: `bash envs/setup_external.sh splatfacto_w|dn_splatter|bad_gaussians`.

## Evaluation and results table

Identical for every run, computed from the common output layout
(`robust3dgs/layout.py`) and the clean dataset:

| Column | Meaning |
| --- | --- |
| `psnr`, `ssim`, `lpips` | clean held-out views at ground-truth poses |
| `cc_psnr` | PSNR after a per-image affine colour fit (ignores a global brightness offset) |
| `depth_l1`, `depth_rmse` | rendered vs sensor depth on valid pixels, metres |
| `pose_ate_cm`, `pose_rot_deg` | error of the final training poses after alignment |
| `init_pose_ate_cm`, `init_pose_rot_deg` | the same for the poses the method was given |
| `train_time_s`, `peak_gpu_mem_mb`, `num_gaussians` | cost |
| `poses_refined`, `test_poses_aligned` | whether poses were optimised and test poses aligned accordingly |
| `switch_*` | what was really on, read back from the saved training config |

If a method refined its training poses, the similarity transform between ground-truth
and refined training poses is estimated and applied to the test poses before rendering.
Test poses are never optimised.

## Extending

- **New degradation**: subclass `Degradation` in `robust3dgs/degrade/ops.py` with
  `sample` (draw all randomness, return one record per training frame) and `apply_pose`
  or `apply_image`; decorate with `@register`; add a severity table and a position in
  `order` in `configs/degradations.yaml`.
- **New switch**: add a field to the model, camera-optimizer or datamanager config in
  `robust3dgs/methods/`, a flag in `robust3dgs/adapters/robust_splatfacto.py`, and a
  smoke test.
- **New external method**: subclass `MethodAdapter` (`robust3dgs/adapters/base.py`),
  declare its conda env, return the train command and an export command that writes the
  common layout. For Nerfstudio-based methods `ns_train_command` and `ns_export_command`
  do both. `robust3dgs/adapters/dummy.py` is the smallest complete example.
- **New dataset**: write a converter that produces `transforms.json` (with
  `train_filenames` / `test_filenames` and depth paths) plus `frames_meta.json`, and
  register its `type` in `robust3dgs/data/__init__.py`.

## Hardware note

gsplat compiles CUDA code the first time it is used in an environment. Each compile job
needs about 3 GB of RAM. `MAX_JOBS=2` is set in every environment; with the default of
10 jobs a 16 GB WSL machine runs out of memory and WSL shuts down.
