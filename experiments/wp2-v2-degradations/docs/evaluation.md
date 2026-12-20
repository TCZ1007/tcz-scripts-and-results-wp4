# Evaluation: metrics, alignment, criteria (a)(b)(c), votes, interaction and the sealed test split

How each run was scored. Index of all documents: [../README.md](../README.md); inputs: [data.md](data.md); training:
[training.md](training.md); numbers: [results.md](results.md). The rules were frozen in the plan (§5–§7) before any
WP2 v2 data existed; the scoring code is `scripts/v2_score.py` with `s04_50_calibrate.py`, `s04_60_report.py` and
`s04_62_verify.py`.

## 1. Held-out views and metrics

- One evaluation process per run (`scripts/s04_30_evaluate.py`) loads `slim.ckpt` in eval mode and renders **every**
  validation and test view; validation results go to the run folder (`eval/val_metrics.json`), test results and the 3
  test representative renders only into `sealed/` (Section 7). `ns-eval` is never run (it uses the test split).
- PSNR, SSIM and LPIPS per view are splatfacto's own implementation (`model.get_image_metrics_and_images`:
  torchmetrics PSNR with data range 1, `pytorch_msssim` SSIM with window 11 and σ 1.5, torchmetrics LPIPS with
  AlexNet), on float renders without 8-bit quantisation. WP1 and the pilot used the official 3DGS `metrics.py` on PNG
  renders (LPIPS-VGG); their numbers are references only, not comparable digit by digit.
- Depth: ground truth = the held-out frame's clean depth PNG / 5000 (fr1: undistorted); prediction = splatfacto's
  expected z-depth / s (metres). Reference pixels = ground truth finite and > 0; supported pixels = reference pixels
  with a finite prediction and accumulation ≥ 0.5. MAE, RMSE (m) and AbsRel on supported pixels; coverage = supported
  / reference pixels. A view without supported pixels gives NaN (counted, never 0). No 0.1–5 m range limit (unlike WP1).
- Non-finite values: SSIM counts as −1 and the view fails (a); PSNR counts as 0 dB; LPIPS as 1; all counted.

## 2. Aligned and unaligned score (pose kinds)

- **Unaligned**: held-out views rendered from the clean poses given by the dataparser (nerfstudio's default; the
  `SO3xR3` offsets act only on training cameras).
- **Aligned**: P = the training cameras the model actually used (`fixed`: the input poses; `so3`: the optimised poses
  exported with nerfstudio's `collect_camera_poses`, matched to frames by file name), Q = the clean training poses.
  A = `align_se3(P, Q)`: rigid (no scale) Umeyama on the centres when they are not collinear, otherwise a rotation
  from the orientations. The held-out view is rendered at A⁻¹ · c2w_gt (ground-truth camera moved into the map frame).
  A uses training cameras only, never held-out information.
- **Primary score** = aligned for the four pose kinds in both arms; for the other kinds and the `fixed` clean references
  P = Q bitwise, so A = I and aligned = unaligned (computed once). `so3` clean references have A ≠ I and use the aligned
  score. Both scores are reported; scheduling (densify, joint axes) used only the primary score.
- ATE (translation, cm; rotation, °) of the training cameras after A, and RPE of consecutive training frames, before
  optimisation (input poses) and after (`so3` optimised poses; for `fixed` after = before): `trajectory.csv`.

## 3. Calibration from 5 clean references (validation, locked before the first perturbed run was scored)

Per (scene, arm) the 5 clean references (seeds 0–4, all on va) give, per validation view v, SSIM_c(v), PSNR_c(v),
MAE_c(v), cov_c(v). For each of the five 4-reference sets 𝒞_c (all references except c):

- pass_c(v) = [SSIM_x(v) ≥ min over 𝒞_c of SSIM(v)]; q_c(x) = mean over views; q(x) = mean of the five q_c(x).
- Clean leave-one-out q_LOO(c) = q_c(c); **q_min** = min_c q_LOO(c); band w = max(range of q_LOO, 1/|V|).
- m_c = mean SSIM of reference c; m_range = max − min; **c_poor** = min_c m_c − m_range (absolute SSIM).
- Depth (c): the same with MAE ≤ max and coverage ≥ min over 𝒞_c; qd_min likewise.

`outputs/calibration/calibration.json` (all tables, thresholds, `rules.json` sha256, script sha256) and
`calibration.lock.json` were written on 2026-12-03 03:00:08 CET, after the 20 va clean references passed the clean
checks and before any perturbed run was scored; calibration sha256 `8fcd717c29cb05deb76247a8edaf10756e5a380177b547b88f609e46b6012191`. Values per scene and
arm: [results.md §3](results.md#3-calibration-validation-primary-score). tool's 10 cross-host references never enter
the calibration.

Clean checks (plan §8.3, every clean reference): median RGB shift (phase correlation) ≤ 3 px, median predicted/ground
truth depth ratio on supported pixels in [0.95, 1.05], mean PSNR ≥ 15 dB, mean depth coverage ≥ 0.5
(`outputs/check_clean/`). All passed.

## 4. Criteria and votes

| | Criterion | Role |
|---|---|---|
| (a) | SSIM view retention: a repeat is **stable** if q(x) ≥ q_min, otherwise **degraded**; **poor** if degraded and its mean SSIM ≤ c_poor and q(x) ≤ q_low + w (q_low = lowest q of that (scene, arm, kind, score) in the final validation run set) | the only criterion that scheduled runs |
| (b) | PSNR −1 dB: ΔPSNR(ℓ) = mean clean PSNR − mean PSNR of the level's repeats; ℓ_tol = largest tested level with it and every smaller level ≤ 1 dB; crossing = log-linear interpolation of the realised strength between ℓ_tol and the next level | reported only (the pilot's tolerance definition) |
| (c) | depth retention: per view MAE no higher and coverage no lower than the 4 references | reported only |

Level verdict from n repeats with nS stable, nD degraded, nP poor (lead of two):
**reproducibly stable** ⇔ nS − nD ≥ 2; **reproducibly degraded** ⇔ nD − nS ≥ 2; otherwise **mixed** (not reproducible
with n repeats); **reproducibly poor** ⇔ nP − (n − nP) ≥ 2. With 2 repeats a 1–1 split is mixed; with 3, 2–1 is mixed;
with 4, 3–1 is reproducible and 2–2 is mixed.

**Onset** = (ℓ_S, ℓ_D]: ℓ_D = smallest reproducibly degraded level, ℓ_S = largest reproducibly stable level below it,
reported with the realised range of both ends and the mixed levels in between; "≤ ℓ_D" if no stable level lies
below. **Collapse** = the smallest level that is reproducibly poor together with the next tested level; only the
strongest level poor → "strongest level poor (only)". Onset and collapse hold only for the tested levels and repeats.

**What (a) measures for the pose kinds (decision O15).** The 5 clean references have identical inputs and differ only
by seeds, so the per-view SSIM band is narrow. Any change of the training poses re-orders the per-view SSIM and can put
views below the band while the mean SSIM does not move. For the pose kinds the (a) onset is therefore reported as
"the onset of a detectable change of the reconstruction" and loss of image quality is read from (b). The criterion,
its calibration and the densify rule were not changed ([discussion.md §1](discussion.md#1-what-criterion-a-measures-o15)).

**Exact ties.** q and q_min are fractions of views, so q can equal q_min exactly. The scoring code compares floats; in
one validation cell the sum lands one unit in the last place below q_min and the repeat is classed degraded instead of
stable; no level verdict changes (decision S11-4, [results.md §9](results.md#9-infrastructure-facts)).

## 5. fr1 joint degradations (interaction)

Three pairs: (`pose_rot`, `blur`), (`pose_trans`, `blur`), (`exposure`, `noise`). Axis levels per kind = (last
reproducibly stable, first reproducibly degraded) coarse level of the `fixed` primary score (fallbacks frozen in plan
§7.4), chosen by `scripts/plan_joint.py` after the fr1 coarse grid (`outputs/fr1/joint_axes.json`). Application order
stride → blur → exposure → noise → pose; each kind uses its own random stream.

Δ_X,k = mean clean SSIM (seed k) − mean SSIM of X (seed k); I_k = Δ_AB,k − (Δ_A,k + Δ_B,k). A cell shows an interaction
only if both quartets (k = 0, 1) are complete (the clean run's seed = k, else rejected) and |I_0|, |I_1| > m_range
(fr1 `fixed` clean SSIM range) with the same sign; otherwise "no interaction detected". The rule was fixed on
validation and applied unchanged on test.

## 6. Reports

`scripts/s04_60_report.py --scene <s> --split val|test` writes `outputs/<scene>/report_<split>/`: `levels.csv` (per level:
requested and realised strength, n, q per repeat, verdicts, ΔSSIM/ΔPSNR/ΔLPIPS, (b), (c), coverage, both scores),
`per_view.csv`, `onset_collapse.{csv,md}` (with the densify stop case), `trajectory.csv`, `interaction.csv` (fr1),
`summary.md`, `scores_<split>.json` (thresholds used + calibration sha256; checked by `s04_62_verify.py scores` before
the tables are written). The validation tables were frozen as `report_val_frozen/` (identical to `report_val/`).

## 7. Test sealing and the lock chain

1. During every run the evaluator wrote test metrics and test renders only into `<run>/a<N>/sealed/` and recorded their
   sha256 in the run record; no scripted pre-lock read of `sealed/` was detected (static scan `scripts/s04_80_scan_sealed.py`, 0 findings
   on both hosts before the lock; the scan cannot exclude a manual read), and the sync to the project repository excludes `sealed/`.
2. After the campaign: `val_frozen.json` (q_low per cell, final validation tables, interaction table sha256), sha256
   `a626979b3b79508e468d1f4076cf356bd6620eed0efad6636c749ee39ec56131`.
3. `manifest.lock.json` (every run: id, attempt, status, validation-metric and sealed-file sha256; calibration and
   `val_frozen.json` sha256): written 2026-12-04 16:34:17 CET.
4. `test_opened.json` (time, manifest-lock sha256, calibration sha256): 2026-12-04 16:34:27 CET; `open_test.py` copied
   the sealed metrics to `outputs/test_opened/` after checking each against the manifest hash.
5. Test scoring with the **validation thresholds unchanged** (q_min, w, c_poor, q_low, qd_min, m_range); only the
   per-view references (lowest clean SSIM, highest clean MAE, lowest clean coverage) come from the test metrics of
   the same 5 clean references.

Checks T1–T6 (`logs/data/s11_test_checks.json`, all PASS): lock earlier than opening (nanosecond times and file
times), opening earlier than every test result file, test thresholds = validation calibration, calibration sha256 =
lock, every opened copy = the manifest's sha256. Test renders stay in `sealed/`, so the render figures are validation
only.

## 8. Independent checks of the numbers

In the project repository (local, stdlib only): `scripts/s11_results_lib.py` re-implements the scoring with exact
fractions and recomputes every run, level and cell of both splits; `scripts/results_check.py` checks every number of
`docs/results.md` and its Chinese version against it and against the report files (`refine-logs/RESULTS_CHECK.json`);
`scripts/figure_asserts.py` checks every plotted point and caption number; `scripts/docs_check.py` checks the numbers
and links of these delivery documents. Each has negative controls that must fail.
