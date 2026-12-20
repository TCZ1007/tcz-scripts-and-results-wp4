# WP2 v2: eight controlled degradations of the training inputs of 3DGS on two TUM RGB-D scenes

This workspace holds WP2 v2 of the VAMR project (degradation-aware 3DGS for robotic mapping). It measures how much
corruption of the training observations a Nerfstudio 1.1.5 `splatfacto` map tolerates on two TUM RGB-D scenes
(fr1/desk and fr3/long_office_household): eight single degradations of the training frames — pose jitter (`pose_rot`,
`pose_trans`), pose drift (`drift_scale`, `drift_yaw`), motion blur (`blur`), exposure changes (`exposure`), image
noise (`noise`) and frame dropping (`stride`) — at increasing strength, with fixed training poses (`fixed`) and, for
the four pose kinds, a matched pose-optimisation arm (`SO3xR3`, `so3`), plus joint degradations on fr1. Validation
views decided everything during the runs; the test views stayed sealed until the run set was locked.

It is an analysis study of a fixed 3DGS baseline, not a new method: no tuning, no ablations, no invented claims. A
repeat k = noise draw k + training seed k, paired with clean reference k. All times are CET.

| Item | Value |
|---|---|
| Implementation | nerfstudio **v1.1.5** (commit `6b60855`, unmodified) `splatfacto` defaults, 30,000 steps; gsplat **1.4.0** |
| Arms | `fixed` (camera optimizer off), `so3` (camera optimizer `SO3xR3`); nothing else differs |
| Scenes and split | fr3: 249 frames, train/val/test **186 / 31 / 32**; fr1: 287 frames, **215 / 36 / 36** (undistorted, 639×479) |
| Degradations | 8 kinds × 6 coarse levels × 2 repeats per scene, one densify round; `so3` pairs for 4 pose kinds; fr1 joint pairs 3 × 2 × 2 × 2 |
| Runs | **406** counted runs (288 on va, 118 on tool), all with every post-run check true; 4 excluded attempts |
| Hosts | va (RTX 4090, GPUs 6 and 7 only) and tool (RTX 4060 Ti 16 GB) |
| Conda env | `nerfstudio_wp2` (identical lock on both hosts) |
| Our code | `scripts/` (byte-identical on both hosts) |

## 1. Main results in a few lines

Numbers from [docs/results.md](docs/results.md) (validation; the test split, scored with the validation thresholds
unchanged, mostly agrees and differs in a few cells listed there).

- **Criterion (a)** (SSIM view retention against 5 clean references) reacts already to very small pose changes: for
  the `fixed` pose kinds its onset lies at or near the smallest level (fr1 `pose_rot` ≤ 0.107°, `pose_trans`
  ≤ 0.0947 cm; fr3 `pose_rot` (0.0132, 0.0563]°, `pose_trans` (0.0769, 0.683] cm). For these kinds it marks a
  detectable change of the reconstruction; the loss of image quality is read from **(b)**, the PSNR −1 dB point: fr1
  `pose_rot` 0.488°, `pose_trans` 0.638 cm; fr3 `pose_rot` 0.291°, `pose_trans` 0.746 cm (decision O15).
- **Collapse** (two adjacent reproducibly poor levels) of the `fixed` arm, e.g. fr1 `pose_rot` 1.8°, `pose_trans`
  1.74 cm, `noise` 13.9 DN, `stride` 4; `blur` has no collapse and stays below a 1 dB PSNR loss up to one source-frame
  interval on both scenes. `stride` is degraded at its smallest level 2 on both scenes.
- **`so3` vs `fixed`** (level results, [docs/results.md §6](docs/results.md#6-pose-optimisation-so3-versus-fixed-poses)): with pose optimisation the first reproducibly degraded level of (a) is larger for all four pose
  kinds on both scenes and both splits; on fr1 validation the `so3` PSNR loss stays below 1 dB up to 1.8° and 1.74 cm,
  where `fixed` loses 4.478 dB and 2.562 dB. The `so3` clean references are themselves lower (validation PSNR fr1
  19.217 vs 22.375 dB), and every `so3` difference is against them.
- **fr1 joint degradations**: no interaction detected in any of the 12 cells (validation and test); the cells cover
  only weak pose errors.

What these numbers do not say, and every limitation: [docs/discussion.md](docs/discussion.md).

## 2. Documents

| Document | Contents |
|---|---|
| [docs/data.md](docs/data.md) | The two scenes, association and frame selection, split and hashes, fr1 undistortion, normalisation, initial point cloud, definitions and units of the eight degradations, start and ceiling rule, all levels, building and checking a condition |
| [docs/environment.md](docs/environment.md) | Hosts and GPUs (va GPUs 6/7 only), env locks, nerfstudio/gsplat versions, per-slot JIT cache, thread setting on va (O14), the tool driver event (O16) |
| [docs/training.md](docs/training.md) | Arms, seeds, command and run record, the campaign (queue, tool tail rule, cross-host check, automatic advancing), runs per step and host, excluded attempts, count correction, time and cost |
| [docs/evaluation.md](docs/evaluation.md) | Metric implementation, aligned/unaligned score, calibration, criteria (a)(b)(c), vote rule, onset/collapse, interaction rule, reports, test sealing and the lock chain, number checks |
| [docs/results.md](docs/results.md) | All results: run set, locks, calibration, onset/collapse/(b)/(c) per scene and split, criterion (a) for pose kinds, `so3` vs `fixed`, fr1 interaction, cost, infrastructure facts, figures |
| [docs/discussion.md](docs/discussion.md) | What (a) measures (O15), limitations, `so3` and joint caveats, execution facts and revisions, runbook differences, relation to the pilot |

The frozen plan, the decision log, the audit and the Chinese results live in the project repository
(`wp2-v2-degradations/refine-logs/`: `EXPERIMENT_PLAN.md`, `DECISIONS.md`, `EXPERIMENT_AUDIT.md`,
`EXPERIMENT_RESULTS.md`), not in this workspace.

## 3. Workspace layout

```
wp2v2/
├── README.md              this file
├── docs/                  data, environment, training, evaluation, results, discussion; figures/
├── scripts/               our code (frozen code set), tests/ (offline tests and negative controls)
├── tools_s05/, tools_s11/ step helpers kept outside the frozen code set (campaign start, s11 tools)
├── tools_s14/             repro_ws.sh: builds the reproduction folder of Section 4
├── data/<scene>/          split, views, locks, norm, levels, frames/, conditions/<name>/ (fr1: raw/, undist.json)
├── outputs/<scene>/runs/<run_id>/a<N>/   run_meta.json, status.json, eval/, slim.ckpt, sealed/ (never read before the lock)
├── outputs/<scene>/report_{val,val_frozen,test}/   report tables
├── outputs/               calibration/, manifest/, manifest.lock.json, val_frozen.json, test_opened/, campaign/, queue/
└── logs/{env,data,train}/ environment facts and locks, data and check logs, training logs
```

Small files are mirrored to the project repository (`wp2-v2-degradations/remote-mirror/{va,tool}/`, `sealed/`
excluded); checkpoints, renders and condition images stay on the hosts.

## 4. Reproducing the CPU checks

Everything below runs on va's CPU (GPU hidden), in a **new folder `repro_s14/`** that works as a separate
workspace: it lies inside this workspace folder, but nothing outside `repro_s14/` is written, and `sealed/` is never
read. The links into `outputs/<scene>/runs/` also reach the `sealed/` folders of the runs: do not open them. Training and evaluation need a GPU and are not part of it (the commands are in
[docs/training.md §3](docs/training.md#3-command-and-what-a-run-records)).

```bash
ssh va
cd /mnt/public/users/va/vamr/wp2v2
bash tools_s14/repro_ws.sh /mnt/public/users/va/vamr/wp2v2/repro_s14     # copy of scripts/ + read-only links; prints READY
cd /mnt/public/users/va/vamr/wp2v2/repro_s14
```

`repro_ws.sh` copies `scripts/`, compares the sha256 list of the copy with `logs/env/code_deployed.json` (list sha256
`5091f7ad1a2874d5238cff1b74432733f0cd94cd2dfa1a4eefd445772702cf65`), links the frozen scene files and the run records (symbolic links under `data/` and `outputs/`; read-only by
convention only, the targets are writable, so never write through them) and creates empty `logs/`. Then,
from the new workspace (each command logs to `logs/data/<tag>_<time>.log` and exits non-zero on failure):

1. **Offline tests** (synthetic inputs, known answers and negative controls of the perturbations, scoring, densify,
   joint, alignment, metrics, queue):

   ```bash
   bash scripts/run_cpu.sh repro_testA scripts/tests/test_offline.py --out logs/data/testA.json
   bash scripts/run_cpu.sh repro_testB scripts/tests/test_offline_b.py --out logs/data/testB.json
   ```

   Expected: test A 24/24 PASS, exit 0. Test B 38/39 PASS, exit 1: the one failure is `t24_queue_locks_and_disk_gates`,
   which needs the real workspace path (it raises "unknown workspace … (not a tool/va wp2v2 workspace)" in a copy).
   In the source workspaces its last runs were tool 39/39 and va 38/39; on va t24 failed at the step that takes the
   host lock, which the campaign's queue runner was holding at that time (`logs/data/tests/test_offline_b_*.json`).
   Test B runs for several minutes; start it in `tmux` with a log.
2. **Rebuild one condition and check it** (here `pose_rot` 0.107° on fr1, k = 0), into the group `repro`:

   ```bash
   bash scripts/run_cpu.sh repro_make scripts/s03_60_make_condition.py fr1 --comp pose_rot=0.107 --k 0 --group repro
   bash scripts/run_cpu.sh repro_check scripts/s03_70_check_condition.py data/fr1_desk/repro/fr1_pose_rot_0p107deg_k0 --out logs/data/check_repro.json
   ```

   The first prints the input hash for seeds (0, 0); it must equal the `fixed` run's recorded input hash
   (`outputs/fr1/runs/fr1_pose_rot_0p107deg_k0_fixed/a1/run_meta.json`, key `input_hash`), and every sha256 in
   the new `CONDITION_MANIFEST.json` (`files_sha256`: the condition's own files `pert.npz`, `pert_stats.json`,
   `sparse_pc.ply`, `transforms.json`; `referenced_clean_files_sha256`: the clean images and depths it uses) must
   equal the production condition's
   (`data/fr1_desk/conditions/fr1_pose_rot_0p107deg_k0/CONDITION_MANIFEST.json`). The check must exit 0.
   fr3 conditions of the `blur` kind read WP1's raw trajectory relative to the workspace's parent folder, so rebuild
   fr1 or a non-blur fr3 condition in a separate workspace.
3. **Re-score one scene from the run files** with the frozen scoring code. The new workspace's `outputs/` links the
   run records (`outputs/<scene>/runs/`), the calibration, `rules.json`, `val_frozen.json`, the excluded attempts and
   the run lists read-only; the report script writes only `outputs/<scene>/report_val/` of the new workspace:

   ```bash
   bash scripts/run_cpu.sh repro_report_fr3 scripts/s04_60_report.py --scene fr3 --split val --ws "$PWD"
   for f in levels.csv onset_collapse.csv onset_collapse.md per_view.csv trajectory.csv summary.md; do
     cmp outputs/fr3/report_val/$f /mnt/public/users/va/vamr/wp2v2/outputs/fr3/report_val_frozen/$f && echo "SAME $f"
   done
   ```

   Expected: every table byte-identical to the frozen validation report (onset, collapse, (b), (c) and votes of every
   cell are in `onset_collapse.csv`, the per-level q, verdicts and ΔPSNR in `levels.csv`). `scores_val.json` differs in
   one key only: `val_frozen_sha256` is null in the frozen file (written before `val_frozen.json` existed) and set in a
   re-run. The rules: [docs/evaluation.md](docs/evaluation.md#4-criteria-and-votes). Do not run the report script with
   `--split test` or without `--ws` (it would write into the source workspace); never open `sealed/`.

## 5. Status

- Done (2026-12-02 to 2026-12-05): data and levels (s03), code with offline tests and reviews (s03, s04), smoke and
  timing (s05), the GPU campaign s06–s10 (406 counted runs, 2026-12-03 01:04:27 to 2026-12-04 13:05:52 CET), manifest lock,
  test opening and results (s11), figures (s12), audit (s13: WARN, 21 of 22 items PASS, A7 WARN = the O16 requeue was
  not a rule frozen in advance; see [docs/discussion.md §4](docs/discussion.md#4-execution-facts-and-revisions)), these delivery documents and a zero-context CPU
  reproduction check (s14).
- tool's GPU is unusable until a reboot after the O16 driver upgrade (left to the user); no further GPU work is
  planned.

## 6. Revisions and errata

| # | Date | Where | Change |
|---|---|---|---|
| 1 | 2026-12-04 | docs/results.md §1, docs/training.md §4 | Count correction: 406 counted runs (va 288, tool 118), not the 405 / 117 of the campaign report (S11-1, O17). |
| 2 | 2026-12-06 | README §3–§4, docs/data.md §8 | Zero-context reproduction check (s14): wording fixed before release (layout lists `tools_s*/`; `repro_s14/` lies inside the workspace folder; links are read-only by convention and reach `sealed/`; expected test counts and the t24 host-lock note; manifest keys; `--group`). No number changed. |
