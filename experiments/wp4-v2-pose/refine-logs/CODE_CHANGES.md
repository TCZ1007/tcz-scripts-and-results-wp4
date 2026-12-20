# WP4 v2 code changes (s02)

Bundle `code/wp4v2_bundle_20261214/` (tool `wp4v2/code/wp4v2_bundle_20261214/`), built from round 1's
`wp4_bundle_20261212` (`../wp4-correction/code/wp4_bundle_20261212/`, MANIFEST sha256 `6ff6dba6…eae2d`). Version
file `CODE_VERSION.txt`, file list `MANIFEST.sha256`. A byte copy of round 1's bundle (from its verified tarball) is on
tool at `wp4v2/code/wp4_bundle_r1/` (smoke T002 = round-1 H, and the equivalence test). Plan sections refer to
`EXPERIMENT_PLAN.md` (§) and `DECISIONS.md` (ids).

## 1. Round-1 files that were changed (additions only: `diff` shows 0 removed lines in all five)

| File | Diff summary | Reason | Plan |
|---|---|---|---|
| `robust3dgs/methods/camera.py` (+52 lines) | config fields `split_groups: bool = False`, `dof: str = "both"`; `setup()` returns the new `SplitPoseCameraOptimizer` only when `split_groups`, otherwise the round-1 target unchanged; new class `SplitPoseCameraOptimizer(RobustCameraOptimizer)`: SO3xR3 only (refuses precondition / time offset / spline / prior), replaces the stock `[N,6]` parameter by `pose_trans`, `pose_rot` `[N,3]` (a closed DOF part is a zero buffer, saved, not optimised), property `pose_adjustment = cat([t, r])` so the stock forward, `apply_to_camera`, regulariser `1e-2·mean‖t‖ + 1e-3·mean‖r‖` and metrics are reused, param groups `camera_opt_rot` / `camera_opt_trans` (open parts only) | E2: two pose groups with their own lr, DOF runs open one group only (closed group zero, not in the optimizer) | §2.2, §3.2; E2-1, E2-5, E2-7 |
| `robust3dgs/methods/config.py` (+12) | import of the new scheduler config; two optimizer entries `camera_opt_rot`, `camera_opt_trans` = round 1's `camera_opt` entry for H (Adam lr 1e-3, eps 1e-15; warm-up 1000 from 0, lr_final 5e-7, max_steps 30000) with the new scheduler class | groups need a config entry (Nerfstudio refuses a group without one); unused when `split_groups` is off | E2-2 |
| `robust3dgs/methods/cli.py` (+53) | new flags `pose_split`, `pose_dof`, `pose_rot_lr`, `pose_trans_lr`, `pose_damp`, `epipolar`, `epi_lambda` (all off / None by default); `check_v2_flags` (refuses inconsistent sets, e.g. `pose_lr` with `pose_split`); `v2_cli_args(f, progress_steps)` = the ns-train options of the v2 flags (`split-groups`, `dof`, per group `lr`, `lr-final = 5e-4·lr₀`, D: `damp`, `progress-steps`); returns `[]` when `pose_split` is off, and `model_cli_args` is unchanged, so round-1 methods give byte-identical commands (test_v2_config_equiv) | methods H/L/S/D/DOF/E as flag sets | §2.2; E2-1…E2-3 |
| `robust3dgs/methods/data.py` (+17) | datamanager config field `epipolar: bool = False`; when on, the training cameras as given (input poses, scene frame, float64), their file names, the shared K (checked) and the dataparser scale go into the dataset metadata under `r3dgs_epipolar` | the term needs the input poses and names of the model's camera order; no clean pose is used | §3.3; E3-8 |
| `robust3dgs/methods/model.py` (+78) | model config fields `epipolar`, `epipolar_weight` (λ), `epipolar_cache`, `epipolar_seed` (k), `epipolar_w_start/end` (3000/9000), `v2_record_dir`, `v2_max_iters`, `v2_snapshots`, `v2_lr_log_every`; `populate_modules` builds the `EpipolarTerm` from the metadata (only if `epipolar`); `get_loss_dict` adds `epipolar = λ·w(t)·L_E` (λ·w = 0: evaluated under `no_grad`, logged, never added; w = 0 from step 9000: not evaluated) and keeps the loss values of record steps; `epipolar_pose` = refined c2w of i and j exactly as `apply_to_camera`; `get_training_callbacks` adds the v2 recorder when `v2_record_dir` is set | E3 training-time term, E2 records (lr log, exports, snapshots) | §3.2, §3.3; E2-4, E2-7, E2-8, E3-7…E3-12 |

All new fields have class defaults, so round-1 `config.yml` files (re-scores of E1) load unchanged; with every new switch
off the parsed `TrainerConfig` equals round 1's item by item on every round-1 key, the extra keys (the two unused
optimizer entries, the new fields) are only additions and all off, the param groups have the same names and shapes and
the ns-train options are identical (test_v2_config_equiv, run against the round-1 copy). The serialized config is
therefore not byte-identical (Codex A1, MINOR, accepted as this wording).

**v2 H vs round-1 H.** v2 H uses the split groups (so that H, L, S, D share one code path, lr log and exports, as the
plan requires for pairing) and is therefore not the identical code path; it is equivalent because both groups get round
1's camera_opt optimizer and schedule and Adam acts element-wise: test_v2_camera checks forward / `apply_to_camera` /
regulariser / metrics equality and 300 Adam steps under the real schedule (max |Δ| ≤ 1e-7, equal Adam step counters).
The only round-1 config item that differs in v2 H is the lr of the stock `camera_opt` entry, which no group uses any more
(1e-4 default instead of 1e-3). K2 (s03) checks the equivalence on the GPU against the round-1 bundle (T002 vs T003).

## 2. New files

| File | Content | Plan |
|---|---|---|
| `robust3dgs/methods/schedulers.py` | `PoseExponentialDecaySchedulerConfig` = Nerfstudio's exponential decay + D multiplier `m_D(step / progress_steps)`; with `damp` off it returns the stock scheduler (same code) | E2-3 |
| `robust3dgs/v2/schedule.py` | closed forms (lr of every group, `lr_final_of`, `m_D`, w(t)), record points (exports 0/10/30/60/100 %, snapshots 0/10/30/60 %, lr-log steps), `STRATEGIES` H/L/S/D | §3.2, §3.3; E2-1…E2-4, E2-7, E3-12 |
| `robust3dgs/v2/geometry.py` | F_ji from OpenGL c2w (→ OpenCV by column flip), symmetric residual with the 1e-12 line skip, Huber, pair loss with the 1 mm baseline skip; ATE (round 1's SE(3) alignment), rotation error mean/RMS, RPE lag 1/10, Sim(3) scale diagnostic, measured perturbation, common-support depth | §3.3 E3-8, E3-9; §5 |
| `robust3dgs/v2/epipolar.py` | `EpipolarTerm`: cache ↔ model camera order by file name, partners in both directions, own `PCG64(SeedSequence([20261214, k]))`, 4×4 stratified draw of 32 inliers, per-call stats and time | E3-7…E3-10 |
| `robust3dgs/v2/matches.py` | SIFT match cache: identity key (ordered names + PNG sha256 + K + w×h + parameters), gaps 1/3/10, mutual ratio 0.75, F-RANSAC (1.5 px, 0.999, 10000, `cv2.setRNGSeed(20261214 + pair)`), filters (≥ 32 inliers, ≥ 4 cells each, cheirality ≥ 0.5, median parallax ≥ 0.5°), counts and the >10 % rule statistics, `index.json` (built / reused, times), 20-pair inspection images + check JSON | E3-1…E3-6 |
| `robust3dgs/v2/record.py` | training-time recorder: `lr_log.tsv` (lr of every group at the steps of E2-4, read as the lr used in that iteration), `loss_log.tsv`, `epi_log.tsv` (every 100 steps), camera exports (`cameras/step-N.npz` incl. raw pose parameters), snapshots (curve runs), `image_order.npy`, `final_state.json` (Adam step counters, 10-frame train-camera check, epipolar stats) | E2-4, E2-7, E2-8, E1-7, E3-9 |
| `robust3dgs/v2/train.py` | one v2 run: round 1's `train_command` + v2 options; E methods resolve the cache by key and λ from `lambda.json` (`--lambda` only for smokes); slim checkpoint, metric camera exports, `cost.json` (wall time, Gaussians, cache build time, term time share), record completeness check, `run_meta.json` (code version, env versions, input hashes) | §2, §4, §6 cost |
| `robust3dgs/v2/score.py` | four-cell scorer P00/P01/P10/P11 (global/localw pose × neutral/interpolated exposure), per view cameras / neighbours / weights / gains (`<split>_exp1_cameras.npz/json`), 10-frame train-camera check vs the exported P_used, exposure-interpolation consistency, depth identity, no-exposure identity, recompute check vs stored round-1/WP2 metrics, §5 trajectory and depth metrics (own and common support, coverage); `--exports` scores the camera exports (all 5 required); `--view-figure` E1-10; summary written last; val by default, test only with `--allow-test` | §3.1 E1-1…E1-9; §5 |
| `robust3dgs/v2/calib_lambda.py` | λ calibration on the frozen 300-step state (replays and checks the run's own image order, 32 valid steps, `λ = 0.1·median(g_base)/median(g_E)`, stops on a median < 1e-12 or non-finite; i+j diagnostic); `freeze` writes `lambda.json` once. Written only; s03 runs it | E3-11 |
| `robust3dgs/v2/checks.py` | lr-log closed-form check (rel 1e-6; S ratio 10; D multiplier; closed group absent), smoke K1, K2/K3 (pose parameters, final loss, lr trace, Adam counters vs a same-config rerun), R0/R0b | §4.1 K1–K3, R0; §4.2 R0b |
| `robust3dgs/v2/selection.py` | §3.4 rules 1–2 on fr1 k0 → `candidate.json` with every intermediate value and the tie rule (cost to whole seconds, then M, then L,S,D,HE,LE,SE,DE) | §3.4; R4, R5, D24…D26 |
| `robust3dgs/v2/confirm.py` | §3.5 verdict on the 4 scene × seed pairs, paired differences vs H and fixed, rule-4 claims with common-support depth, cost label (> 20 %) | §3.5; R3, D17, D27, D28 |
| `robust3dgs/v2/e1_checks.py` | scorer checks of all re-scores + negative controls on clean (fixed: 6 pairs; exp_linear: P10−P00, P11−P01; so3hi: P01−P00, P11−P10; run mean ≤ 0.02 dB) | E1-4, E1-5, D7 |
| `robust3dgs/v2/plan.py` | tracker → plan rows (action, segment, method, run folders, re-score sources and stored metrics from the reuse inventory) and the count check against the tracker | §4, §7 |
| `configs/wp4v2/methods.yaml` | fixed, H, L, S, D, HE, LE, SE, DE (λ from file), DOFrot, DOFtrans as flag sets | §2.2; E2-1, B1 |
| `formal_v2/queue.py`, `env.sh`, `start.sh` | queue on tool: `plan`, `dry-run` (counts vs tracker), `preflight`, `prepare` (links to WP2's conditions, never writes in WP2), `run --until s03|s04|s05|s06|test` (one retry with identical configuration, loud `FAIL:` + exit 3 at every blocking check: s03 pre-runs, K2, K3, R0, missing λ, E1 checks, selection, verdict), `status`; `PYTHONDONTWRITEBYTECODE=1`, `TORCH_EXTENSIONS_DIR=$OUT/.torch_extensions/gpu0`; test segment records the hashes of `candidate.json` / `verdict.json` first | §4, §7; R1, R2 |
| `formal_v2/make_k2.py` | k2 folders with WP2's `s03_60_make_condition.py` (as round 1 called it); validation first by rebuilding the scene's rot L5 k0 and comparing the printed `input_hash` with WP2's run_meta; each k2 folder built twice (scratch + workspace), equal hash or only `sparse_pc.ply` different | C3, D21 |
| `formal_v2/EXPERIMENT_TRACKER.md` | copy of `refine-logs/EXPERIMENT_TRACKER.md` (the queue's input) | §7 |
| `tests/test_v2_*.py`, `tests/v2_dump_config.py` | offline tests (stdlib `unittest`: the env has no pytest and nothing is installed) | s02 brief |

## 3. Implementation choices (within the plan, recorded here)

- D progress `p = step / run length` (`progress_steps` = the run's `max_iters`): 30000 for real runs; a 200-step smoke
  goes through the whole multiplier curve (T008 checks it).
- `lr_final = 5e-4·lr₀` written to 6 significant digits (H 5e-7 = round 1's value, L 5e-8).
- λ·w = 0 path (HE_lambda0 smoke, K3): the term is evaluated under `no_grad` and counted, never added to the loss.
- Smokes with E use `--lambda 1` (provisional, only to exercise the path; plan §4.1), the λ-0 smoke `--lambda 0`.
- lr log: every 100 steps in 30000-step runs, every step in shorter runs, plus the fixed steps of E2-4.
- E-term time share = summed forward time of the term / training wall time (in `cost.json`).
- R0b (reported, not blocking) is checked after s05, when the v2 re-scores of round-1 H on the same cells exist.
- make_k2 validates each scene on its own rot L5 k0 (C3 names fr1's; fr3 is checked the same way, stricter).
- The round-1 `formal/` folder is kept byte-identical in the bundle (reference only; v2 uses `formal_v2/`).

## 4. Changes from the Codex review (`code_review/`, 6 chunks, all PASS after re-review)

- Run folders are never deleted: a folder without `slim.ckpt` whose training finished (`train_exit == 0` or final full
  checkpoint) stops the wrapper for recovery by hand; an interrupted attempt is renamed `<run>.interrupted_<t>`; the
  queue's retry renames `<run>.failed_<t>` (B1).
- `cost.json`: `match_cache_reuse_s` per run (key + sha256 check), `eval_wall_s` added by the scorer for v2 runs (B2).
- Record completeness (`record_problems`, failed record = failed run) also checks the train-camera check, pose Adam
  counters = max_iters, epipolar statistics finite, TSVs non-ragged, lr-log and epi-log step sets exact, image order
  without gaps (B3); the final 10-frame check compares with the written final export (B4).
- Scorer: E1-7 check = training-path c2w vs exported `P_used` (10 frames in exported order, also without a camera
  optimizer) (D1); E1-10 `--view-figure` (median P11−P01 view, lower middle, ties → lower index: four renders, four depth
  error maps) on the E1 re-score of `fr1_pose_rot_7p34deg_k0_so3hi_exp_linear` (D2); `exports_complete` gated (D3);
  `train_cameras_equal_input` gated (D5); output files split-prefixed (`val_exp1_cameras.*`, `val_depth_P00.npz`) (D6);
  `<split>_summary.json` written last and atomically, so its presence marks a complete score.
- `e1_checks`: 56 distinct rows, all scores readable and passing, exactly the 12 clean controls (D4).
- Queue: **user gate** -- s05 starts only if `$OUT/gate_s04_approved.json` exists (written by the orchestrator by hand
  after the user's decision; content free, e.g. decision + date) (E1); test resume re-verifies candidate/verdict sha256 and
  the model list against `pre_test_hashes.json` (E5) and accepts an earlier test score only if valid (E6); OUT/WS may not
  lie in `/home/ryan/ws/vamr/wp4`, `/data/vamr/wp4`, WP2 or the archive (E7); verbose dry-run writes nothing (E8); the
  E1-10 row counts as done only with all 10 figure files.
- make_k2: `ok = (no differing file and equal hashes) or differing files == [sparse_pc.ply]` (WP2's input hash covers the
  ply, so the C3 exception implies different hashes) (E2). K2/K3 need the full lr trace 0…n−1 of both runs (E3); K1
  compares exact export/snapshot names (E4).
- Tests: 52 → 61 (selection end to end on a constructed tree, E1 completeness, K2 trace, median view, queue commands /
  guards / test-summary validation / k2 rule / E1-10 completion, explicit schedule values).

## 5. s03 fix: bundle `wp4v2_bundle_20261214b` (2026-12-14)

First s03 start (23:49 CET, tool) stopped in preflight: `FAIL v2 code imports` — `torch/fx/passes/infra/pass_manager.py`
`from queue import Queue` → `ImportError ... (…/formal_v2/queue.py)`. Every job is started with cwd `formal_v2`
(`call()`: `python -m <mod>`, preflight: `python -c`), so `formal_v2/queue.py` shadowed the stdlib `queue` module; no job
could import torch. Code bug; nothing had run (no GPU job, nothing written but `outputs/start.log` and an empty `prep/`).

| File (new bundle) | Change |
|---|---|
| `formal_v2/queue.py` → `formal_v2/wp4v2_queue.py` | renamed; usage docstring and the "no plan" message name the new file; code unchanged |
| `formal_v2/start.sh` | `python queue.py …` → `python wp4v2_queue.py …` (6 calls) |
| `formal_v2/env.sh` | default `REPO` → `…/wp4v2_bundle_20261214b/Towards_Robuster_3DGS` |
| `Towards_Robuster_3DGS/tests/test_v2_queue.py` | queue path; new `NoStdlibShadowing`: no module/package name in `formal_v2/` or the repo root equals a stdlib module; a subprocess with cwd `formal_v2` imports the stdlib `queue` |
| `CODE_VERSION.txt` | version note |

MANIFEST `a119cc1c…a463` (124 files; file list differs from `40f1f986…3b50` only by the rename). Tool: 63/63 tests OK,
dry-run counts MATCH, preflight PASSED, read-only dirs unchanged (`logs/env/s03_tests.txt`, `s03_install.txt`). Codex
targeted review PASS, no findings ([code_review/s03_fix.md](code_review/s03_fix.md)). The old bundle
`wp4v2_bundle_20261214` stays on tool unchanged and unused. Every s03 row runs on the new bundle (none had run before).
Deploy scripts: `scripts/s03_deploy.sh`, `s03_remote_install.sh`, `s03_remote_tests.sh`; launcher `scripts/s03_start.sh`.

## 6. s03 fix 2: bundle `wp4v2_bundle_20261214c` (2026-12-15)

Attempt b (bundle b) ran T001–T015 ok, then T016 (λ calibration) failed twice (00:09, 00:10 CET) in
`calib_lambda.calibrate` → `model(cam)` → `splatfacto.py:621-623` `self.strategy.step_pre_backward(..., self.optimizers,
...)`: `AttributeError: 'RobustSplatfactoModel' object has no attribute 'optimizers'`. Splatfacto sets `self.optimizers`
only in its Trainer callback `step_cb`; calibration loads the frozen 300-step state without a Trainer. gsplat 1.4.0
`DefaultStrategy.step_pre_backward` (`strategy/default.py:138-150`) does not use the argument (assert `means2d` in info,
`retain_grad()`). Code bug.

| File (new bundle) | Change |
|---|---|
| `Towards_Robuster_3DGS/robust3dgs/v2/calib_lambda.py` | after `model.train(); model.step = SNAP_STEP`: `if not hasattr(model, "optimizers"): model.optimizers = {}` + comment (no optimizer step is taken in calibration) |
| `formal_v2/env.sh` | default `REPO` → `…/wp4v2_bundle_20261214c/Towards_Robuster_3DGS` |
| `CODE_VERSION.txt` | version note |

MANIFEST `9676be58…0d21` (124 files). Tool: 63/63 tests, dry-run MATCH, preflight PASSED, read-only dirs unchanged
(`logs/env/s03_tests.txt`, overwrites the bundle-b test log of 23:52; `s03_install.txt` holds both installs). Codex
targeted review PASS, no findings ([code_review/s03_fix2.md](code_review/s03_fix2.md)). Debug pass with bundle c on the
attempt-b outputs (`outputs/_s03_attempt_b/_debug_c/`, counted nowhere): calibration exit 0, K2 PASS, K3 PASS, RS
re-score exit 0 with checks PASS. Attempt-b outputs moved to `outputs/_s03_attempt_b/` (nothing deleted); every s03 row
and check rerun on bundle c from 00:13:51 CET (`scripts/s03_restart.sh b wp4v2_bundle_20261214c`). No GPU code path of
training or scoring changed (calibration only), but the plan's rule (§4.1) reruns everything.

## 7. s03 change 3: bundle `wp4v2_bundle_20261214d` — K2/K3 acceptance file (plan §4.1 revision V1, 2026-12-15)

Not a bug fix: implements the user's decision "A吧" (relayed by the orchestrator) to accept the noise-limited K2/K3 gate
after the data (attempt c K3 FAIL, rerun K2 FAIL; 11 smokes in 3 noise clusters). Plan: `EXPERIMENT_PLAN.md` §4.1
"Revision V1 (after data)", `DECISIONS.md` row V1.

| File | Change |
|---|---|
| `Towards_Robuster_3DGS/robust3dgs/v2/checks.py` | constants `TB_GLOB`, `CKPT_GLOB` (now used by `tb_scalars`, `full_ckpt`; same patterns as before); new `k23_input_files(run_dir)` = run_meta.json + all full checkpoints + all event files (raises if a kind is missing) |
| `formal_v2/wp4v2_queue.py` | `K23_ACCEPT_FILE = "gate_s03_k23_accepted.json"`; `k23_inputs` (sha256 of the K2/K3 inputs of the 4 smoke runs, keys relative to OUT); `k23_check_values`, `k23_acceptance` (affirmative decision with user words and date; accepted K2/K3 values = the ones just computed; exact path set and sha256); `check()` deletes its old result file first; s03 gate: K2 and K3 always both computed, a failure passes only with a valid acceptance (`checks/K23_acceptance.json` records it; otherwise `FAIL` exit 3); R0 unchanged after it; new commands `k23-inputs`, `gate-check --segment s03` (gate only, refuses unfinished rows, runs nothing) |
| `formal_v2/env.sh` | default `REPO` → `…/wp4v2_bundle_20261214d/Towards_Robuster_3DGS` |
| `Towards_Robuster_3DGS/tests/test_v2_queue.py` | `K23Acceptance` (absent, valid, changed input, extra input, missing kind, missing keys, rejection, free-form decision, stale value, NaN, non-boolean pass, missing current result; gate with mocked check: stop without file, pass with file, R0 still required, passing K2/K3 need no file); `test_check_removes_stale_result` |
| `CODE_VERSION.txt` | version note |

MANIFEST `7a0e2c5a…3652` (124 files). Tool: 66/66 tests, dry-run MATCH, preflight PASSED, read-only dirs unchanged.
Codex targeted review: FAIL, FAIL, then PASS ([code_review/s03_change3.md](code_review/s03_change3.md)). No training,
scoring or calibration code changed; no s03 row is rerun (they are complete); the gate is rechecked with `gate-check`.

## 8. s06 fix: bundle `wp4v2_bundle_20261214e` — k2 build comparison ignores the manifest's build time (2026-12-15)

Bug found in s06 (T117, first start 08:56): `make_k2.py` builds each k2 folder twice and compared **every** file (only
`sparse_pc.ply` excepted). WP2's `build_condition` writes the build time into `CONDITION_MANIFEST.json` (top-level keys
`created`, `wall_s`), so two builds never match. Real case `fr1_pose_rot_7p34deg_k2`: input_hash a = b
(`ab365b2c…565b`), all other files byte-identical, manifest different only in `created` (08:57:19 / 08:57:30) and
`wall_s` (10.85 / 10.68). Plan C3 / round 1 (`formal/formal.py:321-340`) compare by input_hash. Approved by the
orchestrator as a code bug (s06, 09:10; `orchestration/s06_progress.md`).

| File | Change |
|---|---|
| `formal_v2/make_k2.py` | `MANIFEST_BUILD_KEYS = ("created", "wall_s")`; `manifest_without_build_keys(path)`: reads the raw bytes (UTF-8, no newline mapping), requires strict JSON (NaN/Infinity rejected, no trailing text, object at top level), scans the top-level members (`json.decoder.scanstring`, `raw_decode`) and replaces only the **values** of top-level members named exactly `created` / `wall_s` with `null`; the rest must be byte-identical (keys as spelled, order, whitespace, escapes, number literals; nested members of the same name untouched). `different_files(a, b)` = files differing by sha256 or present in one build only, minus the manifest when the masked texts are equal; it also returns the ignored build-key values (written to `k2_<scene>.json` as `manifest_build_keys_ignored`). `k2_ok` unchanged (ply-only exception unchanged); input hashes must still be equal |
| `Towards_Robuster_3DGS/tests/test_v2_queue.py` | `MakeK2.test_manifest_build_keys`: pass when only `created`/`wall_s` differ (any values), and for identical builds; fail for another top-level key, an extra key, a nested `wall_s`, a number literal (2 vs 2.0), string vs number, key order, duplicate keys, NaN, whitespace, CRLF vs LF, escape spelling in a value or key, trailing text, non-JSON, missing manifest, another file (`pert.npz`, `transforms.json`, `rgb/…`), an extra file, ply + manifest key; ply-only still accepted; `import shutil` |
| `CODE_VERSION.txt` | version note |

Unchanged: every other file, byte for byte — training, scoring, queue (`wp4v2_queue.py`), rules, `env.sh`. Because
`env.sh` is unchanged, its default `REPO` stays `…/wp4v2_bundle_20261214d/Towards_Robuster_3DGS`: s06 jobs import the
training/scoring code from bundle d (byte-identical to e's copy) and their `run_meta.json` records bundle d; the queue and
`make_k2.py` run from bundle e's `formal_v2`. MANIFEST `8a24d2f8…ce6f` (124 files; diff against d: 3 lines =
`CODE_VERSION.txt`, `tests/test_v2_queue.py`, `formal_v2/make_k2.py`; tool `logs/env/s06_manifest_diff_d_e.txt`). Tool:
67/67 tests, dry-run MATCH, preflight PASSED, read-only dirs unchanged (`logs/env/s06_tests.txt`). Codex targeted review:
FAIL, FAIL, FAIL, then PASS ([code_review/s06_fix.md](code_review/s06_fix.md)). No s03–s05 row is affected (make_k2 is
used only in s06).
