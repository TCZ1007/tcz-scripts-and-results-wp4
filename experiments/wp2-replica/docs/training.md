# Training: arms, seeds, command, smoke and timing, the campaign and its cost

How every run was trained and how the 164 runs came about. Index of all documents:
[../README.md](../README.md); inputs: [data.md](data.md); environment: [environment.md](environment.md); scoring:
[evaluation.md](evaluation.md). All times are CET.

## 1. Model and the two arms

Nerfstudio 1.1.5 `splatfacto` with its defaults, 30,000 steps, trained from scratch on each condition, RGB loss only
(depth is used for the point cloud and for evaluation, never as a loss). The two arms differ in one setting:

| Arm | `--pipeline.model.camera-optimizer.mode` | Used for |
|---|---|---|
| `fixed` | `off` (the default, written out) | every kind, both scenes |
| `so3` | `SO3xR3` (other camera-optimizer settings at their defaults) | `pose_rot` and `pose_trans`, every level, k = 0, 1, both scenes, plus 5 clean references per scene |

A `so3` run uses exactly the condition directory (same files) and the seeds of its `fixed` partner. The two
`config.yml` may differ only in the experiment name, the output folder and the camera-optimizer mode. The `so3` arm is a
matched comparison prescribed by the plan, not a tuned method.

## 2. Seeds and repeats

Repeat k (and clean reference k) uses `--machine.seed k` **and** `--pipeline.datamanager.train-cameras-sampling-seed k`
(as in WP2 v2: `machine.seed` alone does not change the order of the training cameras). A repeat k of a degraded
condition uses noise draw k ([data.md §6](data.md#6-the-four-degradations)) and is paired with clean reference k. Same
seeds do not make two GPU runs bitwise identical; the pairing removes only the seed-dependent part of the training
variation, and the spread of the 5 clean references shows the rest. Repeats: k = 0, 1 at every level; clean references
k = 0–4. The coarse protocol had no densify round (no third or fourth repeat); the later fine round (Section 7) added
levels, not repeats.

## 3. Command and what a run records

The wrapper `scripts/s04_10_run.sh` runs the stages `pre` (checks, records), `train`, `slim`, `eval`, `drop_full`. The
training command of one run, as recorded in its `run_meta.json` (`argv`):

```
ns-train splatfacto --vis tensorboard --output-dir outputs/room0/runs/room0_pose_rot_0p0132deg_k0_fixed/a1/ns --experiment-name room0_pose_rot_0p0132deg_k0_fixed --timestamp run --machine.seed 0 --pipeline.datamanager.train-cameras-sampling-seed 0 --pipeline.model.camera-optimizer.mode off nerfstudio-data --data data/room0/conditions/room0_pose_rot_0p0132deg_k0 --orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.6293124621993521
```

- The argument list is checked against a whitelist before training (`scripts/s04_62_verify.py argv`) and `config.yml`
  after it (`config`): only the experiment name, output folder, data path, arm and seeds may differ from the reference
  configuration (`outputs/reference/env_trainer_config_clean_s0.yml`, set in s04).
- After training, only `{step, pipeline}` of the last checkpoint is kept as `slim.ckpt`; the evaluation loads
  `slim.ckpt`, then the full checkpoint is deleted.
- `run_meta.json` records the run spec, host, slot, `CUDA_VISIBLE_DEVICES`, physical GPU and UUID, JIT record, condition
  directory and manifest sha256, requested and realised levels, input hash with its file list, both seeds, the command,
  the sha256 of every script, nerfstudio HEAD and `git status`, env lock sha256, stage times and exit codes, and the
  post-run checks (13 for a `fixed` run, e.g. cache hit, config whitelist and seeds, input hash
  and condition unchanged, nerfstudio clean, VRAM sampled on the physical GPU, slim present and full checkpoint deleted,
  evaluation ok, sealed files present); `status.json` gives ok / failure category / failed checks / training wall time.
  A run counts only if every post-run check is true.
- Run folders: `outputs/<scene>/runs/<run_id>/a<attempt>/` (`a1` for every study run).

## 4. Smoke, timing and the budget gate (s04)

Two smoke runs (room0 clean, seed 0, `fixed` and `so3`) and two timing runs, all on va. The first smoke attempts
(`a1`) were refused at the `pre` stage because the env lock files were missing (no training, no GPU use; decision O11);
after the lock files were written the smoke runs passed as `a2`. The two timing runs ran at the same time on GPU 6
(`fixed`) and GPU 7 (`so3`); from the start of training to the end of the evaluation they took **778.3 s**
(`fixed`) and **894.6 s** (`so3`) (`docs/timing.json`).

The frozen budget gate projected the campaign as P = (106 × t_fixed + 58 × t_so3) / 2 / 3600 h = **18.66 h**
(two slots, always busy) and would have stopped for the user above 50 h. It was not reached; no run was cut. The four s04
runs enter no result table (roles `smoke_va`, `timing_va`).

## 5. The campaign (s05)

One continuous campaign on the two va slots `va_gpu6` and `va_gpu7`, from **2026-12-05 20:09:16** to
**2026-12-06 18:03:52** CET (**21.91 h**; a first start at 2026-12-05 20:07:05 stopped before
any claim: the code-deployment record was missing, decision S05-1).

- **Queue.** A dynamic pull queue with the state on va (`outputs/campaign/state.json`): each free slot takes the next
  eligible run in a fixed priority (clean references > coarse grid > `so3` pairs, then run id).
- **Order by frozen rules.** The 20 clean references ran first; after they passed the clean checks, the calibration was
  locked (2026-12-05 22:48:57 CET) and the coarse `fixed` runs were queued; when a pose-kind `fixed` run succeeded, its
  `so3` pair was queued. Every step is in `outputs/campaign/progress.txt` (times there are CST = CET + 7 h) and
  `outputs/decisions.jsonl`.
- **Outcome.** 164 of 164 runs ok, every one at its first attempt (164 attempts in total);
  no failure, no retry, no stop.

| Group | Content | Runs |
|---|---|---|
| clean references | 5 `fixed` + 5 `so3` per scene | 20 |
| coarse grid | 2 scenes × 4 kinds × 6 levels × k = 0, 1 (`fixed`) | 96 |
| `so3` pairs | 2 scenes × 2 pose kinds × 6 levels × k = 0, 1 | 48 |
| total | | **164** |

By slot: `va_gpu6` 82, `va_gpu7` 82. The manifest lock has 168 rows: the
164 study runs plus the 4 smoke and timing runs of s04, which enter no table.

### Excluded attempts

2 attempts are excluded and used nowhere (files kept, listed in `outputs/excluded_attempts.json`): the
two smoke attempts `a1` of s04 (room0_clean_k0_fixed__smoke_va a1, room0_clean_k0_so3__smoke_va a1), refused at the `pre` stage because the env lock files were missing (no
training, no GPU use; decisions O11, S04-3). No campaign attempt was excluded.

## 6. Time and cost

The campaign took 21.91 h against the projected 18.66 h (ratio 1.17).
va is shared with other users, so wall times depend on their load; the timing runs were measured on GPUs 6 and 7 at the
same time, as in the campaign. Training wall time, peak VRAM and final Gaussian count per run are in the run records
(`status.json`, `run_meta.json`); they are not compared with WP2 v2 (different GPUs, resolution and load).

## 7. The fine round (plan revision V2, s14)

The levels: [data.md §9](data.md#9-fine-round-levels-and-conditions-plan-revision-v2). The 2 clean control
runs (`<scene>_clean_k0_fixed__ctl_v2`, one per scene, the same input and settings as `<scene>_clean_k0_fixed`) ran first.
The control gate (plan revision V2 §4.3; `outputs/ctl_check_v2.json`, sha256 `a05154240b23cb10afe349a273b425ce576d46fbaee2bb64399c1928add8d4fc`, written
2026-12-07 14:33:57 CET) compared their validation PSNR and SSIM with the coarse reference and passed in both scenes
([results.md §11.3](results.md#113-run-set-control-runs-and-locks)). Then the 60 fine runs (`fixed`, k = 0, 1)
ran on the same two slots with the same wrapper, checks and seeding as the coarse runs; no coarse run was re-run.

- **Outcome.** 62 of 62 runs ok, 62 at the first attempt, 0 failed; by
  slot `va_gpu6` 31, `va_gpu7` 31.
- **Time.** Control runs 0.25 h and fine runs 6.69 h of queue time, 6.94 h in all, from
  2026-12-07 14:19:03 to 2026-12-07 21:15:37 CET (driver status `logs/data/s14_driver_20261207_211621.status`, times there CST).
- The control runs enter no result table; the fine runs enter only the merged-grid tables of [results.md §11](results.md#11-fine-round-plan-revision-v2).
