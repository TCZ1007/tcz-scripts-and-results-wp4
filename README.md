# VAMR: how 3D Gaussian Splatting reacts to mobile-sensing errors

[中文说明](README.zh.md)

This repository holds the code, the frozen plans, the per-run result records, the result documents and three websites
of the VAMR project. VAMR studies how 3D Gaussian Splatting (3DGS) reacts to the errors of mobile sensing on RGB-D
sequences (camera-pose jitter and drift, exposure changes, motion blur, image noise, dropped frames) and tests one
lightweight correction:

- **WP1** baseline reconstruction on a calibrated RGB-D sequence (TUM RGB-D), fixed train/test split, rendering and
  depth metrics;
- **WP2** controlled degradations of the training frames at increasing strength;
- **WP3** failure analysis (PSNR, SSIM, LPIPS, depth error, trajectory error, artifacts), inside the WP2 result documents;
- **WP4** one lightweight correction and its cost, in four rounds: round 1 tests per-frame pose correction with a
  higher learning rate plus a per-frame linear exposure gain; round 2 takes its pose part apart and tries better pose
  refinement; round 3 renders at the given test pose with no alignment and compares geometric correction before mapping
  with photometric joint optimisation; round 4 makes the geometric correction leave accurate inputs untouched and adds
  drift correction with loop closures and an exposure prediction for held-out views.

Every number in the documents comes from a real run, and every table names the file it was computed from. The
English documents are authoritative; the Chinese pages of the technical site are translations.

## Start here

| If you want to … | open |
|---|---|
| read everything in a browser (EN / ZH) | [`sites/technical-site/index.html`](sites/technical-site/index.html) (open the file directly) |
| get the short, plain-language story | [`sites/report-site/index.html`](sites/report-site/index.html) |
| follow WP4's first three rounds as one story (Chinese) | [`sites/wp4-report-site/index.html`](sites/wp4-report-site/index.html) |
| see the current WP4 results (final experiment, still running) | [`final_v23.md`](experiments/wp4-v4-pilot/outputs/final_v23/final_v23.md), with the records of every run beside it |
| see or redraw the figures of the WP4 report section | [`report_wp4/`](report_wp4/README.md) |
| read one experiment | its `README.md` and `docs/results.md` (table below) |
| re-check numbers without a GPU | [Reproducing without a GPU](#reproducing-without-a-gpu) |
| re-run the training | [Reproducing the GPU runs](#reproducing-the-gpu-runs) |

## Experiments

| Folder | What it answers | Implementation | Runs |
|---|---|---|---|
| [`experiments/3dgs-reproduce`](experiments/3dgs-reproduce/README.md) | Does the unmodified official 3DGS run and reproduce on our GPU? (Tanks&Temples *truck*) | graphdeco-inria 3DGS, commit `54c035f` | `E0_truck_default` (+ curves rerun) |
| [`experiments/nerfstudio-reproduce`](experiments/nerfstudio-reproduce/README.md) | How does nerfstudio `splatfacto` compare with official 3DGS under one protocol? | nerfstudio v1.1.5 + gsplat 1.4.0 | `N0`, `N0b`, `N2` |
| [`experiments/wp1-tum-baseline`](experiments/wp1-tum-baseline/README.md) | WP1: RGB-only and RGB + sensor-depth baselines on TUM fr3/long_office_household, fixed split | nerfstudio v1.1.5 + plugin `splatfacto-depth-wp1` | `B0_A`, `B0b_A`, `B1_A` |
| [`experiments/wp2-pose-jitter`](experiments/wp2-pose-jitter/README.md) | WP2 pilot: per-frame training-pose jitter (rotation only, translation only) on the WP1 baseline | nerfstudio v1.1.5 | 43 |
| [`experiments/wp2-v2-degradations`](experiments/wp2-v2-degradations/README.md) | WP2/WP3 main study: 8 degradations × 6 levels × 2 repeats on fr1/desk and fr3/long_office_household, fixed poses vs pose optimisation, joint degradations | nerfstudio v1.1.5 (`6b60855`, unmodified) | 406 counted |
| [`experiments/wp2-replica`](experiments/wp2-replica/README.md) | Do the WP2 effects also appear on synthetic Replica scenes (`room0`, `office0`) with exact poses? | same as WP2 v2 | 164 + 62 (fine round) |
| [`experiments/wp4-correction`](experiments/wp4-correction/README.md) | WP4 round 1: does one lightweight correction reduce the WP2 losses, without side effects, and at what cost? | WP2 v2 env + WP4 code bundle | 240 |
| [`experiments/wp4-v2-pose`](experiments/wp4-v2-pose/README.md) | WP4 round 2: where does round 1's image gain come from, and does a better pose refinement (separate rotation / translation learning rates, epipolar loss) help mapping? | WP2 v2 env + WP4 v2 code bundle | 116 trainings + 56 re-scores |
| [`experiments/wp4-v3-direct`](experiments/wp4-v3-direct/README.md) | WP4 round 3: rendered at the given test pose with no alignment, is geometric correction before mapping (`Robust`) better than photometric joint optimisation? | WP2 v2 env + WP4 v3 code bundle | 84 + 48 trainings, 72 re-scored models |
| [`experiments/wp4-v4-pilot`](experiments/wp4-v4-pilot/README.md) | WP4 round 4: a jitter test, a component-aware pose graph prior, drift correction with loop closures and a rendered exposure prediction. The final experiment (3 seeds, levels L3 to L5, isolated and combined degradations, ORB-SLAM3 as the external comparison, Method A variants with depth and epipolar losses) has been running since 2026-12-22; since 2026-12-25 the drift correction no longer knows the form of the drift, 71 runs are trained again; overview in `FINAL_EXPERIMENT_OVERVIEW.md` (Chinese) | WP4 v4 code bundles | pilot runs (seeds k3 to k5); final experiment about 880 to 900 trainings, 294 scored by 2026-12-24: Frozen and Method B at the strongest levels, ORB-SLAM3, Method A without and with the depth and epipolar losses, and fixed poses with the depth loss |

## Results at a glance

All numbers below are copied from the experiment documents (they are the numbers of the technical site's home
page, whose build checks that each of them appears in an experiment document).

**Official 3DGS vs nerfstudio on *truck*** (same 32 test views, official `metrics.py`, LPIPS-VGG):

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | Final Gaussians | Training peak memory |
|---|---|---|---|---|---|
| E0, official 3DGS | 25.4392 | 0.88076 | 0.14329 | 2,050,685 | 8005 MiB |
| N0, nerfstudio splatfacto | 25.4301 | 0.87485 | 0.15744 | 572,691 | 2121 MiB |

The 3DGS paper reports 25.187 / 0.879 / 0.148 on *truck*.

**WP1 on TUM RGB-D fr3/long_office_household** (32 test views of split A; depth L1 against the sensor depth, metres):

| Run | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ | Depth L1 (m) ↓ |
|---|---|---|---|---|
| B0, RGB only | 23.349 | 0.7980 | 0.2415 | 0.1258 |
| B0b, B0 again (same seed) | 23.309 | 0.7984 | 0.2411 | 0.1230 |
| B1, RGB + sensor-depth L1 | 23.316 | 0.7999 | 0.2404 | 0.0441 |

**WP2 v2** (validation): the PSNR −1 dB point of the `fixed` arm lies at fr1 `pose_rot` 0.488°, `pose_trans`
0.638 cm and fr3 `pose_rot` 0.291°, `pose_trans` 0.746 cm. With pose optimisation (`so3`) the fr1 PSNR loss stays
below 1 dB up to 1.8° and 1.74 cm, where `fixed` loses 4.478 dB and 2.562 dB (against lower `so3` clean references,
19.217 vs 22.375 dB). `blur` has no collapse on either scene. No interaction in any of the 12 fr1 joint cells.

**WP2 on Replica** (validation): clean PSNR room0 38.668 dB and office0 44.781 dB; the −1 dB point of `pose_rot` is
0.0169° (room0) and 0.0238° (office0), far below the TUM values.

**WP4 round 1** (validation, localw PSNR): the main method `so3hi_exp_linear` is the clear winner in 12 of 17 cells
and the best-scoring method in all 17. Gain over `fixed`: clean +1.09 dB, `pose_rot` L5 +7.74 dB, `pose_trans` L5
+8.19 dB, `exposure` L5 +4.24 dB; no side effect beyond 0.1 dB; 10.5 min per training against 10.3 min for `fixed`.

**WP4 round 2** (validation): most of round 1's image gain comes from registering the held-out view locally
(+3.70 to +5.99 dB); the exposure part is only +0.45 to +1.08 dB, and with one global pose plus exposure `H` is below
`fixed` on Clean (−2.70 dB). For a pure rotation error `H` moves the exact input camera centres by 6.05 cm (ATE
5.68 cm). The frozen rules select `HE` (`H` plus a single-pair epipolar loss); cross-scene confirmation: **not
confirmed**, cost +9.0 % (fr1) and +8.8 % (fr3). Negative result: no pose-refinement strategy is selected for mapping.

**WP4 round 3** (validation, rendered at the given test pose): `Robust` (a pose graph solved before mapping, then frozen
cameras) beats `NF` in all four conditions (+1.476 to +3.528 dB) and beats `Frozen` on Rotation L5, Translation L5 and
Mixed (+0.899 to +4.053 dB), but loses to `Frozen` on Clean (−3.142 / −2.588 dB). Once `NF` gets a GT-free whole-map
transform, `Robust` stays better only on Rotation L5. Locking a correct first frame is a coordinate fix only (e.g.
Clean +0.409 / +0.526 dB). Test, scored once: all 52 comparisons that hold on validation keep their sign.

**WP4 round 4, changes of 2026-12-25** (decided after the validation scores below, before any test score). The drift correction described below fits a constant drift rate, which is the form of the simulated
yaw drift. The new Method B is not given this form: it reads from the recording how the error of the input poses grows along the path and weights the input accordingly in one pose graph with the image measurements.
On 20 recordings that had no part in its development all four criteria fixed beforehand hold. It returns the same poses as before wherever there is no drift; the 71 runs with drift are trained again, and until then the
drift numbers below are those of the old version. Estimated by rendering, the gain on translation drift rises to about +1.6 / +1.8 dB at L4 and +5.7 / +5.3 dB at L5, while the gain on yaw drift L4 falls to about +0.1 / +1.0 dB
(L5 stays at about +8 dB). ORB-SLAM3 is now placed in the given coordinates by a neutral rule, every given pose weighted by its estimated reliability; the old rule held it down by up to 8 dB under drift.

**WP4 round 4** (validation, interim: the part of the final experiment scored by 2026-12-23, seeds k4, k5 and the unseen k6,
PSNR with the rendered exposure prediction, medians fr1 / fr3): the final method (Method B) computes a correction and keeps it only if loop
closures that the correction did not use agree clearly better afterwards; otherwise the input poses are returned unchanged.
Per-frame jitter is corrected with a pose graph on RGB-D edges whose prior keeps clean components at the input (B3s),
drift with a rotation drift and a constant translation drift rate fitted to loop closures (C1g). Against the uncorrected
map it gains rotation jitter L5 +3.69 / +4.64 dB, translation jitter L5 +3.23 / +4.16 dB, mixed jitter L5 +4.44 /
+4.35 dB, yaw drift L4 +3.40 / +4.40 dB and L5 +8.70 / +8.50 dB; every one holds with k6 in the same direction. Translation
drift gains only +0.89 / 0.00 dB at L4 and +0.67 / +0.09 dB at L5 (maintained). The remaining
gap to Clean is 3.9 to 6.3 dB for L5 jitter, 0.2 to 1.4 dB for yaw drift and 5 to 10 dB for translation drift, which
is a random walk that the constant-rate drift model does not capture. On Clean, exposure and blur the method returns
the input unchanged (exactly 0 dB). Until 2026-12-23 the decision used fixed limits set on these two scenes. They did not
carry over: on 18 further TUM recordings (trajectories only, criteria fixed before each download) exact poses came back
unchanged on only nine. The decision by left-out loop closures was tested once on the nine of them that had no part in its
design and returned exact poses unchanged on nine of nine (seven have loops to check with), with strong jitter reduced in
63 of 63 runs. The switch was made after the validation scores of phase 1a had been seen and before any test score; it
changes only translation drift L4 (+0.89 / +0.56 dB before). A per-frame exposure gain with the rendered prediction adds +0.97 / +2.28 dB on
exposure L5 (k4, k5), and blur L6 costs nothing (+0.13 / +0.15 dB against Clean).

Method B against the other ways to obtain the poses, at the given test poses and without alignment:

| Method B minus … (dB, fr1 / fr3) | Clean | Rotation L5 | Translation L5 | Mixed L5 |
|---|---|---|---|---|
| Method A (H), joint optimisation | +5.96 / +5.51 | +3.27 / +3.53 | +3.85 / +3.20 | +3.25 / +3.86 |
| Method A with the depth loss | +5.58 / +6.39 | +1.85 / +4.14 | +3.12 / +3.39 | +2.23 / +2.77 |
| Method A with the depth and the epipolar loss | +5.17 / +6.41 | +1.85 / +3.83 | +2.89 / +3.55 | +2.08 / +2.28 |
| ORB-SLAM3 (external, uses all frames of the video except the evaluation views) | +9.33 / +4.34 | +3.28 / −0.14 | +5.36 / +0.69 | +2.83 / −1.13 |

With the neutral placement the row of ORB-SLAM3 reads +7.0 / +4.2, +2.9 / −0.2, +3.0 / +0.7 and +0.9 / −1.0 dB.

All comparisons with Method A hold in both scenes and all three seeds. ORB-SLAM3 is level with Method B on fr3 under jitter and
worse on fr1, where it loses the camera in two of three runs. These scores ask whether the map lies at the right place. When the
pose of every evaluation view is optimised first (report only), Method A scores higher than Method B in 5 of the 8 cases of this
table (for example +2.25 / +1.33 dB on Clean) and ORB-SLAM3 in 6 of 8: their maps are sharp but displaced.
The combinations, the levels L3 and L4 and the ablations follow; the test set is scored once at the end.

Limits and caveats of each result are in the experiment's `docs/results.md` and `docs/discussion.md`.

## Repository layout

```
pub-vamr/
├── README.md, README.zh.md
├── experiments/<name>/          one folder per sub-experiment (layout below)
├── report_wp4/                  figures of the WP4 report section, their scripts and the renderings they show
├── reports/, research_notes/    literature studies behind the decisions of WP4 round 4, and their notes (Chinese)
└── sites/
    ├── technical-site/          bilingual site with every document and figure: index.html + assets/ (built), build.py, src/ (ZH translations, home page)
    ├── report-site/             one-page plain-language progress report (EN/ZH): index.html, dist/artifact.html (CSS/JS inlined), build.py, src/, assets/
    └── wp4-report-site/         one hand-written Chinese page telling WP4's three rounds as one story (index.html, KaTeX)
```

Each experiment folder is a filtered copy of the workspace the runs were made in, with the same relative paths, so
the paths in its documents and scripts still match:

```
experiments/<name>/
├── README.md                overview, documents, quick start, status
├── docs/                    result documents (results.md, evaluation.md, data.md, environment.md, training.md, discussion.md) + figures/
├── scripts/, code/          the code that ran (WP4 rounds: versioned code bundles in code/, each with a MANIFEST.sha256): environment setup, data preparation, degradations, run wrapper, evaluation, reports, offline tests
├── data/                    splits, view lists, normalisation, levels, locks, per-condition manifests and statistics
├── outputs/                 per-run records (run_meta.json, status.json, eval/*.json, nerfstudio config.yml), report tables (CSV/JSON/MD), calibration, manifests
├── logs/env/                environment locks (conda explicit, pip freeze), JIT records, deployed-code hashes
├── logs/data/, logs/train/  data checks, offline-test results; per-run summaries, loss / VRAM / Gaussian-count CSVs
├── refine-logs/             the frozen experiment plan, the decision log (DECISIONS.md, where it exists), the final integrity audit; WP4 rounds 2/3 also the plan as given, code changes and step tables
└── analysis/                our local scripts that produced the result tables and figures from the records above
```

**Left out** (too large or not needed to check the results; they stay on the GPU hosts): trained checkpoints and
point clouds, rendered test/validation images (except those in figures), TensorBoard event files, raw training/console logs and per-iteration
timing CSVs, the raw datasets and the generated degraded images / perturbed `transforms.json` of each condition (both
are rebuilt by the scripts; every condition keeps its `CONDITION_MANIFEST.json` with the sha256 of every file), and
internal working notes (progress logs, orchestration reports, review threads).

## Reproducing without a GPU

These checks use only the files in this repository. Items 1 to 4 and 6 were last run on 2026-12-20 and item 5 on 2026-12-24 against
this copy; every output listed as "identical" was compared byte for byte with the stored file.

Environment: Python ≥ 3.8 with `numpy` and `pyyaml` (re-scoring), plus `matplotlib` (figures).

```bash
python3 -m venv .venv && .venv/bin/pip install numpy pyyaml matplotlib
export PYTHONDONTWRITEBYTECODE=1
```

Work on a copy if you do not want new files in the repository (the scripts write next to the stored outputs).

1. **Re-score WP2 v2 from the per-run records** (fr3, validation): the frozen scoring code reads every run's
   `eval/` records and writes `outputs/fr3/report_val/`. `levels.csv`, `onset_collapse.csv`, `onset_collapse.md`,
   `per_view.csv`, `trajectory.csv` and `summary.md` are identical to `outputs/fr3/report_val_frozen/`
   (`scores_val.json` differs in one key only, `val_frozen_sha256`, null in the frozen file; see the experiment
   README §4).

   ```bash
   cd experiments/wp2-v2-degradations
   rm -rf outputs/fr3/report_val
   ../../.venv/bin/python scripts/s04_60_report.py --scene fr3 --split val --ws "$PWD"
   for f in levels.csv onset_collapse.csv onset_collapse.md per_view.csv trajectory.csv summary.md; do
     cmp outputs/fr3/report_val/$f outputs/fr3/report_val_frozen/$f && echo "SAME $f"; done
   ```

2. **Re-score WP2 on Replica** (room0, merged coarse + fine grid, test split): all seven files identical to the
   stored `outputs/room0/report_test_v2/`.

   ```bash
   cd experiments/wp2-replica
   mv outputs/room0/report_test_v2 outputs/room0/report_test_v2_stored
   ../../.venv/bin/python scripts/s13_50_report_v2.py --scene room0 --split test --ws "$PWD"
   for f in $(ls outputs/room0/report_test_v2_stored); do
     cmp outputs/room0/report_test_v2/$f outputs/room0/report_test_v2_stored/$f && echo "SAME $f"; done
   ```

3. **Re-run the WP4 analysis** (224 runs, 17 cells): `cells.csv`, `winners.csv` and `report.md` identical to
   `outputs/report_v2_localw/`. It needs the WP2 v2 data folder (split files) in place of the original WP2 workspace:

   ```bash
   cd experiments/wp4-correction/code/wp4_bundle_20261212/formal
   E=$(cd ../../../.. && pwd)    # = experiments/
   OUT=$E/wp4-correction/outputs WP2=$E/wp2-v2-degradations WP2_ARCHIVE=$E/wp2-v2-degradations \
   REPO=$E/wp4-correction/code/wp4_bundle_20261212/Towards_Robuster_3DGS \
     $E/../.venv/bin/python analyze.py --out /tmp/wp4_report --score localw --seeds 0,1
   for f in cells.csv winners.csv report.md; do cmp /tmp/wp4_report/$f $E/wp4-correction/outputs/report_v2_localw/$f && echo "SAME $f"; done
   ```

4. **Regenerate the result tables and figures** from the records (`analysis/`):

   | Experiment | Command (from `experiments/`) | Checked result |
   |---|---|---|
   | WP1 | `python3 wp1-tum-baseline/analysis/results_tables.py` | prints the tables of `docs/results.md` |
   | nerfstudio | `python3 nerfstudio-reproduce/analysis/analyze_results.py nerfstudio-reproduce` | recomputes the comparison with official 3DGS |
   | WP2 pilot | `python3 wp2-pose-jitter/analysis/results_tables.py` | prints the tables of `docs/results.md` |
   | WP2 v2 | `python wp2-v2-degradations/analysis/s11_results_tables.py`; `python wp2-v2-degradations/analysis/s12_figures.py` | 16 figures written to `figures/`, all identical to `docs/figures/` |
   | Replica | `python wp2-replica/analysis/s06_results_tables.py`, `s06_compare_v2.py`, `s15_fine_tables.py`; `s07_figures.py`, `s15_fine_figures.py` | 22 figures, all identical to `docs/figures/` |
   | WP4 round 1 | `python wp4-correction/analysis/s06_tables.py`; `python wp4-correction/analysis/make_figures.py` | 13 figures, all identical to `docs/figures/` |
   | WP4 round 2 | `python wp4-v2-pose/analysis/make_figures.py` | 8 figures, all identical to `docs/figures/` |
   | WP4 round 3 | `python wp4-v3-direct/analysis/make_figures.py` | 9 figures, all identical to `docs/figures/` |

   The render-grid figures of WP2 v2 and Replica (`fig_renders_*`) need rendered views from the trained checkpoints,
   which are not in this repository; their figure scripts skip them when the render cache is missing. The WP4 rounds 2
   and 3 keep the few render crops and depth maps their figures use in `docs/figures/renders/`.

   The WP4 code bundles can be checked against their manifests:
   `for b in experiments/wp4-*/code/*/; do (cd "$b" && sha256sum -c --quiet MANIFEST.sha256 && echo "OK $b"); done`
   (7 bundles, all OK).

5. **Recompute the result table and the figures of WP4 round 4** (final experiment, state of the last scoring). The first script
   recomputes PSNR, SSIM, LPIPS, depth error and trajectory errors of every entry of `final_v23.json` from the records of the runs
   and compares them; the other two draw the figures of the report section again (also needs `pillow`):

   ```bash
   python experiments/wp4-v4-pilot/code/checks/check_collected_v23.py
   python report_wp4/figures/make_results.py
   python report_wp4/figures/make_wp4_pipeline.py
   ```

6. **Rebuild the two built websites** (number and link checks included; the WP4 story page has no build step):

   ```bash
   cd sites/technical-site && python3 -m venv .venv && .venv/bin/pip install markdown-it-py && .venv/bin/python build.py
   cd ../report-site && python3 build.py     # standard library only
   ```

## Reproducing the GPU runs

Each experiment README has a quick start and `docs/environment.md` / `docs/training.md` give the full procedure.
In short:

1. **Hardware.** All tool runs used one NVIDIA RTX 4060 Ti 16 GB (Ubuntu 22.04, driver 580); WP2 v2 and Replica also
   used two RTX 4090 GPUs of a second host. Peak training memory of one `splatfacto` run is a few GB; official 3DGS
   needs about 8 GB on *truck*.
2. **Environment.** Conda env per implementation, CUDA toolkit inside the env. The exact package sets are in
   `logs/env/` (`*conda_explicit*.txt`: `conda create --name <env> --file <file>`; `*pip_freeze*.txt`). Setup scripts:
   `experiments/3dgs-reproduce/scripts/01_setup_env.sh`, `experiments/nerfstudio-reproduce/scripts/01_setup_env.sh`,
   `experiments/wp1-tum-baseline/scripts/01_clone_env.sh` (+ `16_install_plugin_t8.sh` for the depth plugin).
   nerfstudio is v1.1.5, commit `6b60855`, unmodified.
3. **Data.** Not included; downloaded and sha256-checked by the scripts: Tanks&Temples `tandt_db`
   (`3dgs-reproduce/scripts/10_get_data.sh`), TUM RGB-D (`wp1-tum-baseline/scripts/05_get_tum.sh`; WP2 v2 prepares
   fr1/desk and fr3 with `s03_*` scripts), Replica from the NICE-SLAM release
   (`wp2-replica/scripts/s00_download_replica*.sh`). The splits used everywhere are stored as files
   (`outputs/SPLIT_*.txt`, `data/<scene>/split.json`, `SPLIT_v2.txt`).
4. **Runs.** Degraded conditions are rebuilt deterministically (`s03_60_make_condition.py`; the README of WP2 v2 §4
   shows how to check a rebuilt condition against its stored manifest), then trained and evaluated with the run
   wrapper (`s04_10_run.sh`, queue `s04_70_queue.py`). WP4 round 1: `code/wp4_bundle_20261212/formal/start.sh`
   (stages and commands in its `README.md`); round 2: `code/wp4v2_bundle_20261214d/formal_v2/start.sh`; round 3: the
   queue scripts `scripts/s0*_queue.sh` with bundle `code/wp4v3_bundle_20261216d` (usage in its `CODE_VERSION.txt`).
   All WP4 rounds reuse the WP2 v2 environment and conditions.

**Host-specific paths.** The scripts were written for our two hosts and contain their workspace paths. Change them
(usually one variable at the top of a script or `env.sh`) before running elsewhere:

| Experiment | Workspace on the GPU host |
|---|---|
| 3dgs-reproduce, nerfstudio-reproduce, wp1-tum-baseline, wp2-pose-jitter, wp4-correction, wp4-v2-pose, wp4-v3-direct | `/home/ryan/ws/vamr/{3dgs,nerfstudio,wp1,wp2,wp4,wp4v2,wp4v3}` (host `tool`) |
| wp2-v2-degradations | `/home/ryan/ws/vamr/wp2v2` (`tool`) and `/mnt/public/users/va/vamr/wp2v2` (`va`) |
| wp2-replica | `/mnt/public/users/va/vamr/wp2replica` (`va`) |

Run records keep the host names, GPU ids and absolute paths of the original runs; they are part of the provenance
(their sha256 values are locked in the manifests), so they were not edited.

## Third-party code and data

- 3DGS: [graphdeco-inria/gaussian-splatting](https://github.com/graphdeco-inria/gaussian-splatting) (its own licence,
  non-commercial research use). nerfstudio and gsplat: Apache-2.0. None of their files is included or modified here.
- TUM RGB-D benchmark (Sturm et al., IROS 2012, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)), Tanks and
  Temples, and Replica (Straub et al. 2019, as rendered by NICE-SLAM) are used under their own terms. The datasets are not
  included, only derived metadata (splits, view lists, hashes, statistics), the depth images of the training frames that the
  pose graph of WP4 round 4 reads (TUM; those of fr1/desk are undistorted), and single images inside figures.
