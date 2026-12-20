# Training: arms, seeds, commands, the campaign and its cost

How every run was trained and how the 406 counted runs came about. Index of all documents: [../README.md](../README.md);
inputs: [data.md](data.md); environment: [environment.md](environment.md); scoring: [evaluation.md](evaluation.md).
All times are CET.

## 1. Model and the two arms

Nerfstudio 1.1.5 `splatfacto` with its defaults, 30,000 steps, trained from scratch on each condition, RGB loss only
(depth is used for the point cloud and for evaluation, never as a loss). The two arms differ in one setting:

| Arm | `--pipeline.model.camera-optimizer.mode` | Used for |
|---|---|---|
| `fixed` | `off` (the default, written out) | every kind, both scenes |
| `so3` | `SO3xR3` (other camera-optimizer settings at their defaults) | the four pose kinds, coarse levels, k = 0, 1, both scenes, plus 5 clean references per scene |

A `so3` run uses exactly the condition directory (same files, same input hash) and the seeds of its `fixed` partner,
on the same host (va). The check `pair_only_arm_differs` requires that the two `config.yml` differ only in
`experiment_name`, `output_dir` and `pipeline.model.camera_optimizer.mode`. The `so3` arm is a matched comparison
prescribed by the plan (cost data for WP4), not a tuned method.

## 2. Seeds and repeats

Repeat k (and clean reference k) uses `--machine.seed k` **and** `--pipeline.datamanager.train-cameras-sampling-seed k`
(decision S02-4: `machine.seed` alone does not change the order of the training cameras). A repeat k of a degraded
condition uses noise draw k of Section 6 of [data.md](data.md#6-the-eight-degradations) and is paired with clean
reference k. Same seeds do not make two GPU runs bitwise identical (WP1's same-seed rerun differed by −0.04 dB); the
pairing removes only the seed-dependent part of the training variation, and the spread of the 5 clean references
shows the rest. Repeats: coarse grid k = 0, 1; densify k = 2 (and 3); clean references k = 0–4.

## 3. Command and what a run records

The wrapper `scripts/s04_10_run.sh` runs the stages `pre` (checks, records), `train`, `ns_restore` (va only, after
decision O14), `slim`, `eval`, `drop_full`. The training command of one run, as recorded in its `run_meta.json`
(`argv`):

```
ns-train splatfacto --vis tensorboard --output-dir outputs/fr1/runs/fr1_pose_rot_0p107deg_k0_fixed/a1/ns \
  --experiment-name fr1_pose_rot_0p107deg_k0_fixed --timestamp run \
  --machine.seed 0 --pipeline.datamanager.train-cameras-sampling-seed 0 \
  --pipeline.model.camera-optimizer.mode off \
  nerfstudio-data --data data/fr1_desk/conditions/fr1_pose_rot_0p107deg_k0 \
  --orientation-method none --center-method none --auto-scale-poses False --scale-factor 0.7716238155816608
```

- The argument list is checked against a whitelist before training (`scripts/s04_62_verify.py argv`) and
  `config.yml` after it (`config`): only the experiment name, output folder, data path, arm and seeds may differ from
  the reference configuration (`outputs/reference/env_trainer_config_clean_s0.yml`).
- After training, only `{step, pipeline}` of the last checkpoint is kept as `slim.ckpt` (sha256 in `checkpoints.json`
  and in `outputs/manifest/checkpoints.json`), the evaluation loads `slim.ckpt`, then the full checkpoint is deleted.
- `run_meta.json` records the run spec, host, slot, `CUDA_VISIBLE_DEVICES`, physical GPU and UUID, JIT record,
  condition directory and manifest sha256, realised levels, input hash with its file list, both seeds, the command,
  the sha256 of every script, nerfstudio HEAD and `git status` before and after, env lock sha256, thread/output
  settings, stage times and exit codes, peak VRAM (physical GPU), final Gaussian count, `so3` camera-optimizer
  statistics, the trajectory errors, and the post-run checks; `status.json` gives ok / failure category / failed checks /
  training wall time. A run counts only if every post-run check is true (13–15 checks depending on arm and role, e.g. cache hit, config whitelist
  and seeds, input hash and condition unchanged, nerfstudio clean, VRAM sampled on the physical GPU, slim present and
  full checkpoint deleted, evaluation ok, sealed files present).
- Run folders: `outputs/<scene>/runs/<run_id>/a<attempt>/` (`a1` unless a run was repeated).

## 4. The campaign

GPU stages s06–s10 ran as one continuous campaign (plan revision V1, decision O5) from 2026-12-03 01:04:27 to
2026-12-04 13:05:52 CET (36.0 h) on three slots: `va_gpu6`, `va_gpu7` and `tool_gpu0`.

- **Queue.** A dynamic pull queue with the state on va (`outputs/campaign/state.json`): each free slot takes the next
  run it is eligible for, in a fixed priority (clean references > coarse grid > densify / `so3` pairs > joint, then
  run id). tool claims over ssh. Eligibility: calibration references, every `so3` run and the `fixed` partner of every
  `so3` run only on va; tool only after the cross-host check of that scene passed.
- **tool tail rule.** tool takes a run only if the remaining va-eligible work × t_va / 2 ≥ t_tool, so a stage never
  waits for tool's slower last run.
- **Cross-host check.** tool's 5 `fixed` clean references per scene ran in parallel with va's calibration references and
  were scored with va's locked calibration (plan §8.2): fr1 PASS at 2026-12-03 09:12:51, fr3 PASS at 2026-12-03 10:31:47 (after
  two earlier interruptions of tool, decisions S05-2 and S05-7, listed in [discussion.md](discussion.md#4-execution-facts-and-revisions)).
- **Automatic advancing by frozen rules.** Calibration locked as soon as va's 20 clean references passed their clean
  checks (2026-12-03 03:00:08), then the 192 coarse runs were queued; when the coarse grid of one (scene, kind) was complete, the
  frozen densify rule ran for it and its runs were queued; when a pose-kind `fixed` coarse run succeeded, its `so3`
  pair was queued; when the fr1 kinds of the joint axes were complete, the joint rule queued the 24 joint runs
  (2026-12-03 15:56:45). Every advance wrote its inputs and outputs to `outputs/decisions.jsonl` and
  `outputs/campaign/progress.txt` (times in that file are CST).
- **Densify round** (plan §7.2, fixed arm, primary score, at most 6 runs per kind): case A1 (bracketed onset: midpoint
  ×3 and a third repeat at both ends), A3 (mixed levels between: third and fourth repeats), B0/B1 (degraded at the
  smallest level / no stable level below: third repeats and repeats of mixed levels). 30 densify runs on fr1 and 34 on
  fr3; the case of each kind is the "densify stop" column of the result tables.
- **Stops.** A check failure stops the queue (plan §8.5). It happened once (O9, a record-completeness flake); the code
  changes S05-4 to S05-9 were deployed in planned drains (no run active, copy verified by sha256 on both hosts).

### Runs per step

| Step | Content | Runs | va | tool |
|---|---|---|---|---|
| s06 | clean references: 5 `fixed` + 5 `so3` per scene on va (calibration), 5 `fixed` per scene on tool (cross-host) | 30 | 20 | 10 |
| s07 | coarse grid: 2 scenes × 8 kinds × 6 levels × k = 0, 1 (`fixed`) | 192 | 136 | 56 |
| s08 | densify round (`fixed`) | 64 | 12 | 52 |
| s09 | `so3` pairs: 2 scenes × 4 pose kinds × 6 levels × k = 0, 1 | 96 | 96 | 0 |
| s10 | fr1 joint: 3 pairs × 2 × 2 levels × k = 0, 1 (`fixed`) | 24 | 24 | 0 |
| total | | **406** | **288** | **118** |

By arm and host: va `fixed` 182, va `so3` 106, tool `fixed` 118. The
406 counted runs are 396 study runs and 10 cross-host clean references
(`__xhost`, used only for the cross-host check). The manifest lock has 413 rows: the counted runs
plus the 7 smoke and timing runs of s05, which enter no table.

**Count correction.** The campaign report (s06) counted 405 runs and 117 on tool. `fr3_clean_k0_fixed__xhost` has a
successful attempt on tool, but a later duplicate claim of the same run was recorded as "skip" in the campaign state and
replaced its entry there. The run counts once: 406 runs, 288 on va, 118 on tool (decisions S11-1, O17).

### Excluded attempts

Four attempts are excluded and used nowhere (files kept, listed in `outputs/excluded_attempts.json`); both runs use
their attempt 3:

| Attempt | Reason | Decision |
|---|---|---|
| `fr1_drift_yaw_2p82degpm_k1_fixed` a1 | record-completeness only: the final TensorBoard scalar "Train Total" was not flushed (training reached step 29999, exit 0, evaluation fine) | O9, S05-5 |
| `fr1_drift_yaw_2p82degpm_k1_fixed` a2 | deployment race: its last stage imported a half-written script while a code copy ran | O10, S05-6 |
| `fr3_pose_trans_0p0372cm_k2_fixed` a1, a2 | tool's NVIDIA user-space libraries were upgraded under the run (evaluation failed at CUDA initialisation; the next attempt failed at its pre-stage) | O16 |

Same seed and same inputs in every repeat attempt (plan §8.5 does not change seeds).

## 5. Time and cost

Measured in s05 per run (pre to drop_full, `docs/timing.json`): va `fixed` 512.0 s, va `so3`
621.4 s, tool `fixed` 537.8 s, giving a projection of 22.6 h on three slots
(33.7 h on va alone). The plan had assumed 16.8 h (idealised: three slots always busy). The campaign took 36.0 h.
Reasons: daytime load of other users on va (O14), tool absent for two periods (link speed, then an ssh failure:
S05-2, S05-7), drains for the code changes S05-4 to S05-9, and the stop for O16. No run was cut.

Training wall time, peak VRAM and final Gaussian count per host are in
[results.md §8](results.md#8-cost-per-host-not-a-performance-measure). The hosts are listed separately and are not
compared: different GPUs, and va wall times depend on the other tenants' load (O14). The `so3` − `fixed` time
difference on va reflects when the partners ran, not a property of pose optimisation.
