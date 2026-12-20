# WP2 Replica: four degradations of the training inputs of 3DGS on two Replica scenes, side by side with WP2 v2 (TUM)

This workspace holds WP2 Replica of the VAMR project (degradation-aware 3DGS for robotic mapping). It re-runs a reduced
WP2 v2 protocol on two synthetic Replica scenes (`room0`, `office0`, NICE-SLAM rendering, 1200×680)
to see whether effects seen in WP2 v2 on TUM RGB-D (fr1/desk, fr3/long_office_household) still appear where the poses
are exact, the depth is rendered ground truth and the images have no blur or exposure changes. Four single degradations
of the training frames — pose jitter (`pose_rot`, `pose_trans`), motion blur (`blur`) and exposure changes
(`exposure`) — at fr3's absolute levels, with fixed training poses (`fixed`) and, for the two pose kinds, a matched
pose-optimisation arm (`SO3xR3`, `so3`). Validation views decided everything during the runs; the test views stayed
sealed until the run set was locked. A later fine round (plan revision V2, decision O16) added 15 small
levels for the `fixed` arm, with its own lock and test opening ([docs/results.md §11](docs/results.md#11-fine-round-plan-revision-v2)).

It is an analysis study of a fixed 3DGS baseline, not a new method: no tuning, no ablations, no invented claims, and no
difference between Replica and TUM is attributed to a single TUM property (Replica and TUM differ in many ways at the
same time). A repeat k = noise draw k + training seed k, paired with clean reference k. All times are CET.

| Item | Value |
|---|---|
| Implementation | nerfstudio **v1.1.5** (commit `6b60855003011b2ca23c2fe3f8e2ca6314c69924`, unmodified) `splatfacto` defaults, 30,000 steps; gsplat **1.4.0** |
| Arms | `fixed` (camera optimizer off), `so3` (camera optimizer `SO3xR3`); nothing else differs |
| Scenes and split | `room0`, `office0`: every 10th of 2000 frames = 200 frames, train/val/test **150 / 25 / 25** per scene |
| Degradations | 4 kinds × 6 levels (= fr3's coarse levels, element-wise) × 2 repeats per scene; `so3` pairs for the 2 pose kinds; no densify round in this coarse protocol. Fine round (plan revision V2): 15 new small levels across the 4 kinds, `fixed` arm only, 2 repeats per scene |
| Runs | **164** runs (20 clean references, 96 `fixed` coarse, 48 `so3` pairs), all on va, all first attempts ok; 2 excluded smoke attempts |
| Fine-round runs | **62** runs (60 fine, 2 clean control runs), all on va, all first attempts ok; 226 study runs in all |
| Host | va (RTX 4090, GPUs 6 and 7 only); tool only for the data (its GPU is unusable) |
| Conda env | `nerfstudio_wp2` (WP2 v2's env, used read-only) |
| Our code | `scripts/` (63 files, current deployed list sha256 `c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`; history in [docs/environment.md §4](docs/environment.md#4-code-and-its-deployment-record)) |

## 1. Main results in a few lines

Numbers from [docs/results.md](docs/results.md) (validation, `fixed` arm unless stated; the test split, scored with the
validation thresholds unchanged, mostly agrees and the exceptions are listed there). The items put Replica and v2
numbers side by side; which v2 effects appear on Replica and which do not is stated table by table in
[docs/results.md §7](docs/results.md#7-replica-vs-tum-plan-12).

- **Clean baseline (Q4).** Clean validation PSNR room0 38.668 dB, office0 44.781 dB,
  against fr3 23.379 dB and fr1 22.375 dB in v2. At the smallest `pose_rot` level the
  Replica ΔPSNR is 0.415 dB (room0) and 0.200 dB (office0); fr3's is
  -0.083 dB.
- **Pose kinds (Q1).** The PSNR −1 dB crossing (b) of `pose_rot` is at 0.0169° (room0) and
  0.0238° (office0), of `pose_trans` at 0.0785 cm and 0.106 cm; v2: fr3 0.291° /
  0.746 cm, fr1 0.488° / 0.638 cm. On fr3's coarse grid the (a) onset lies at or below the smallest level in most
  Replica `fixed` cells ([docs/discussion.md §2](docs/discussion.md#2-limitations)); the fine round below adds smaller levels.
- **`so3` clean references (Q1).** With exact input poses, pose optimisation still moves the training cameras: ATE
  after optimisation 0.296 cm (room0), 0.146 cm (office0), against 0.589 cm (fr3) and
  0.888 cm (fr1); `so3` − `fixed` clean validation PSNR -6.027 dB (room0), -3.185 dB (office0),
  -1.488 dB (fr3), -3.157 dB (fr1).
- **Blur and exposure (Q2).** Blur crosses 1 dB at 0.00649 s (room0) and 0.00808 s (office0) on a
  nominal 30 Hz time base (an assumption: Replica has no time stamps); on fr3 and fr1 1 dB is not exceeded up to the
  largest level. Exposure crosses at 0.037 EV and 0.0354 EV, against 0.368 EV (fr3) and
  0.464 EV (fr1).
- **Depth criterion (Q3).** Where (c) is observed on Replica (`fixed`), its onset lies at a higher level than the (a)
  onset and above the (b) crossing; Replica depth is the rendered depth of the mesh.
- **Fine round (plan revision V2, [docs/results.md §11](docs/results.md#11-fine-round-plan-revision-v2)).** Decided by the
  user on 2026-12-07, after the coarse validation and test results had been seen. A fixed rule gave
  15 new levels below the smallest coarse level and between the lower coarse levels (`fixed` arm only, two repeats, both
  scenes): 60 runs plus 2 clean control runs, all ok at the first attempt. They were
  scored with the coarse calibration and q_low unchanged, on the merged grid. Validation is primary; the test split had
  been opened before these levels were chosen, so its columns are secondary. On the merged validation grid every `fixed`
  (a) cell has an onset interval (aligned score): `pose_rot` (0.00308, 0.00638]° (room0) and
  (0.00638, 0.0132]° (office0), `pose_trans` (0.018, 0.0372] cm and
  (0.018, 0.0769] · mixed 0.0372 cm, `blur` (0.00101, 0.00139] s and (0.00101, 0.00259] · mixed 0.00139, 0.0019 s
  (nominal 30 Hz time base, an assumption), `exposure` (0.00507, 0.017] · mixed 0.0093 EV and
  (0.0093, 0.017] EV. The merged collapse is at or below the coarse collapse in every `fixed` cell and the
  (c) depth onset is unchanged. At the smallest new exposure level, 0.00276 EV, 147–149 of
  150 training frames are byte-identical to the clean frames, so those runs are close to clean input.

What these numbers do not say, every limitation and both plan revisions: [docs/discussion.md](docs/discussion.md).

## 2. Documents

| Document | Contents |
|---|---|
| [docs/data.md](docs/data.md) | Source, licence and citation; archive and integrity chain (data route = plan revision V1, accepted by the user on 2026-12-07, decision O15); TUM-format adapter (depth re-encoding, JPEG → PNG, nominal 30 Hz time stamps); frames, split and hashes; normalisation; initial point cloud; the four degradations and their levels, including the fine round's levels (plan revision V2); building and checking a condition |
| [docs/environment.md](docs/environment.md) | va GPUs 6/7, the shared env and its locks (O11), nerfstudio/gsplat versions, per-slot JIT cache, tool's role, code deployment record |
| [docs/training.md](docs/training.md) | Arms, seeds, command and run record, s04 smoke and timing with the budget gate, the campaign and its runs, excluded attempts, time; the fine round (control gate, runs, time) |
| [docs/evaluation.md](docs/evaluation.md) | Held-out views and metrics, aligned/unaligned score, calibration, criteria (a)(b)(c), vote rule, onset/collapse, reports, test sealing and the lock chain, number checks; merged-grid scoring and the fine round's own lock chain |
| [docs/results.md](docs/results.md) | All results: run set, locks, calibration, onset/collapse/(b)/(c) per scene and split, per-level tables, T1–T6 side by side with v2, limitations, files, figures; §11 of results.md: the fine round (plan revision V2) |
| [docs/discussion.md](docs/discussion.md) | What the criteria measure, limitations, revisions and decisions, relation to WP2 v2, what the results do not say |

The frozen plan, the decision log, the audit and the Chinese results live in the project repository
(`wp2-replica/refine-logs/`: `EXPERIMENT_PLAN.md`, `DECISIONS.md`, `EXPERIMENT_AUDIT.md`, `EXPERIMENT_RESULTS.md`), not in
this workspace.

## 3. Workspace layout

```
wp2replica/
├── README.md              this file
├── docs/                  data, environment, training, evaluation, results, discussion; figures/; timing.json
├── scripts/               our code (deployed code set), tests/ (offline tests, negative controls, campaign simulation)
├── tools_s04/ … tools_s06/  step helpers kept outside the deployed code set (driver, env locks, exclusion, lock/open)
├── tools_s09/             repro_ws.sh: builds the reproduction folder of Section 4
├── data/<scene>/          split, views, locks, prepare.json, norm, levels, frames/, raw_tum/, conditions/<name>/
├── data/raw/Replica/      extracted sources (read-only; never synced)
├── outputs/<scene>/runs/<run_id>/a<N>/   run_meta.json, status.json, eval/, slim.ckpt, sealed/ (never read before the lock)
├── outputs/<scene>/report_{val,val_frozen,test}/   report tables
├── outputs/               calibration/, manifest/, manifest.lock.json, val_frozen.json, test_opened/, campaign/, queue/
└── logs/{env,data,train}/ environment facts and locks, data and check logs, training logs
```

Small files are mirrored to the project repository (`wp2-replica/remote-mirror/va/`, `sealed/` excluded); checkpoints,
renders and condition images stay on va.

## 4. Reproducing the CPU checks

Everything below runs on va's CPU (GPU hidden), in a **new folder `repro_s09/`** that works as a separate workspace: it
lies inside this workspace folder, but nothing outside `repro_s09/` is written, and `sealed/` is never read. The links
into `outputs/<scene>/runs/` also reach the `sealed/` folders of the runs: do not open them. Training and evaluation
need a GPU and are not part of it (the command is in [docs/training.md §3](docs/training.md#3-command-and-what-a-run-records)).

```bash
ssh va
cd /mnt/public/users/va/vamr/wp2replica
bash tools_s09/repro_ws.sh /mnt/public/users/va/vamr/wp2replica/repro_s09     # copy of scripts/ + read-only links; prints READY
cd /mnt/public/users/va/vamr/wp2replica/repro_s09
```

`repro_ws.sh` copies `scripts/`, compares the sha256 list of the copy (every file, sorted, `sha256sum` lines) with the
current deployment record: the chain `logs/env/code_deployed.json` (s05, list `be712f39f5bfb305b697069904745dc9116a57b4b98ed1c2784c9c57f81e9495`) →
`logs/env/s13_deploy_v2.json` (plan revision V2 code, `91ccf9d6c17dafc85a0404f52ca1a824363011b9a8f5d96f3b0f9c39a3bf1ae7`) → `logs/env/s15b/deploy_t24.json` (test t24,
`c84f112a20e424698db4429df4c74ca1fbc3cb3d631200306b9b03231fdfd08b`); the copy must equal the last one. It links the frozen scene
files (including the raw `traj.txt` of each scene and `cam_params.json`, which a condition build hashes) and the coarse
run records, not the 62 fine-round runs (the coarse report script refuses while fine-round runs of a scene are
present; symbolic links under `data/` and `outputs/`; read-only by convention only, the targets are writable, so never
write through them) and creates empty `logs/`. Then, from the new workspace (each command logs to
`logs/data/<tag>_<time>.log` and exits non-zero on failure; times inside the logs written on va are CST = CET + 7 h):

1. **Offline tests** (synthetic inputs, known answers and negative controls of the perturbations, the adapter, scoring,
   alignment, metrics, queue):

   ```bash
   bash scripts/run_cpu.sh repro_testA scripts/tests/test_offline.py --out logs/data/testA.json
   bash scripts/run_cpu.sh repro_testB scripts/tests/test_offline_b.py --out logs/data/testB.json
   ```

   In the source workspace the last runs gave test A 26/26 and test B 33/33
   (`logs/data/tests/test_offline_20261206_005201.json`, `logs/data/tests/test_offline_b_20261206_005511.json`); after the change of test t24 (s15b) test B gave
   33/33 (`logs/data/tests/s15b_test_offline_b.json`). In `repro_s09/` test A has one expected failure:
   `t26_lock_manifest_single_runlist` reads WP2 v2's fr3 `levels.json` through the folder above the workspace
   (`<parent>/wp2v2/...`), and the parent of `repro_s09/` is `wp2replica/` itself, so the file is not found; test B
   should pass in full. Report any other failure with its message. Test B runs for one to a few minutes; start it in
   `tmux` with a log.
2. **Rebuild one condition and check it** (here `pose_rot` 0.0132° on room0, k = 0), into the group `repro`:

   ```bash
   bash scripts/run_cpu.sh repro_make scripts/s03_60_make_condition.py room0 --comp pose_rot=0.0132 --k 0 --group repro
   bash scripts/run_cpu.sh repro_check scripts/s03_70_check_condition.py data/room0/repro/room0_pose_rot_0p0132deg_k0 --out logs/data/check_repro.json
   ```

   The first prints the input hash for seeds (0, 0); it must equal the `fixed` run's recorded input hash
   (`outputs/room0/runs/room0_pose_rot_0p0132deg_k0_fixed/a1/run_meta.json`, key `input_hash`), and every sha256 in the
   new `CONDITION_MANIFEST.json` (`files_sha256`: the condition's own files; `referenced_clean_files_sha256`: the clean
   images and depths it uses) must equal the production condition's
   (`data/room0/conditions/room0_pose_rot_0p0132deg_k0/CONDITION_MANIFEST.json`). The check must exit 0.
3. **Re-score one scene from the run files** with the deployed scoring code. The new workspace's `outputs/` links the
   run records (`outputs/<scene>/runs/`), the calibration, `rules.json`, `val_frozen.json`, the excluded attempts and the
   run lists read-only; the report script writes only `outputs/<scene>/report_val/` of the new workspace:

   ```bash
   bash scripts/run_cpu.sh repro_report_room0 scripts/s04_60_report.py --scene room0 --split val --ws "$PWD"
   for f in levels.csv onset_collapse.csv onset_collapse.md per_view.csv trajectory.csv summary.md; do
     cmp outputs/room0/report_val/$f /mnt/public/users/va/vamr/wp2replica/outputs/room0/report_val_frozen/$f && echo "SAME $f"
   done
   ```

   Expected: every table byte-identical to the frozen validation report (onset, collapse, (b), (c) and votes of every
   cell are in `onset_collapse.csv`, the per-level q, verdicts and ΔPSNR in `levels.csv`). The rules:
   [docs/evaluation.md](docs/evaluation.md#4-criteria-and-votes). Do not run the report script with `--split test` or
   without `--ws` (it would write into the source workspace); never open `sealed/`. The fine round's merged-grid tables
   (`outputs/<scene>/report_val_v2/`, `outputs/<scene>/report_test_v2/`) are not part of this check; they are re-derived independently by the project
   repository's `scripts/results_check.py` (check R11).

## 5. Status

- Done (all GPU work on va): data via the recorded route (s03), code with offline
  tests and reviews (s03), smoke and timing (s04), the campaign (164 runs, 2026-12-05 20:09:16 to
  2026-12-06 18:03:52 CET), manifest lock, test opening and results (s06), figures (s07), audit (s08), these delivery
  documents and a zero-context CPU reproduction check (s09); plan revision V1 accepted by the user on 2026-12-07
  (decision O15); the fine round of plan revision V2 (s12–s15a: rule and levels, 62 runs
  2026-12-07 14:19:03 to 2026-12-07 21:15:37 CET, its own freeze, lock and test opening, results §11); the audit of
  the fine round and the re-reviews of A11/A12 (s15b, partly: see Open).
- Open: the s15b audit stopped at the reviewer's usage limit: six re-reviews (V-A10 and five items whose scope changed)
  are still to be sent, A11 is FAIL after its third re-review (its later fixes pass the checks but are not reviewed) and
  needs the user's decision, and V-A10 is FAIL at its first re-review with changes applied. These concern check scripts and
  wording; none changes a number.

## 6. Revisions and errata

| # | Date | Where | Change |
|---|---|---|---|
| 1 | 2026-12-06 | docs/data.md §2, docs/discussion.md §3 | The data route (tool's copy of the archive, relayed sources, va re-prepare) replaced the frozen plan's own download on va before any training: plan revision V1, recorded after the audit (O13); accepted by the user on 2026-12-07 (decision O15). No number changed. |
| 2 | 2026-12-07 | README §4, `tools_s09/repro_ws.sh`, docs/evaluation.md §4–§5, docs/discussion.md §3 | Zero-context reproduction check (s09): the condition build needs the raw `traj.txt` and `cam_params.json` (the helper now links them; the check added the two links by hand); test A's expected t26 failure in `repro_s09/` explained; test B duration and the CST time stamps of the logs stated; (b) interpolates on the mean realised strength of a level's repeats; the frozen `val_frozen_sha256` is null. No number changed. |
| 3 | 2026-12-07 | docs/results.md §11, docs/data.md §9, docs/training.md §7, docs/evaluation.md §8, docs/discussion.md §2–§3 | Plan revision V2 (decision O16), decided after the coarse validation and test results had been seen: a fine round on small levels by a fixed rule, `fixed` arm only (62 runs), scored on the merged grid with the coarse calibration and q_low; own freeze, lock and test opening; test secondary. The coarse sections of the results are unchanged. |
| 4 | 2026-12-08 | README §4, `tools_s09/repro_ws.sh`, docs/environment.md §4 | The reproduction helper compares the code copy with the current deployment record (V2 code, then the s15b change of test t24) and links only the coarse run folders; the wording "no densify round" now says "in the coarse protocol"; V1 marked as accepted. No number changed. |
