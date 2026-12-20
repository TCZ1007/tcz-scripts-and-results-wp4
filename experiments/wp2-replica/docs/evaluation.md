# Evaluation: metrics, alignment, criteria (a)(b)(c), votes and the sealed test split

How each run was scored. Index of all documents: [../README.md](../README.md); inputs: [data.md](data.md); training:
[training.md](training.md); numbers: [results.md](results.md). The rules are WP2 v2's, frozen in the plan (§5–§6, by
inheritance) before any Replica run existed; the scoring code is `scripts/v2_score.py` with `s04_50_calibrate.py`,
`s04_60_report.py` and `s04_62_verify.py`. All times are CET.

## 1. Held-out views and metrics

- One evaluation process per run (`scripts/s04_30_evaluate.py`) loads `slim.ckpt` in eval mode and renders **every**
  validation and test view (25 + 25 per scene); validation results go to the run folder
  (`eval/val_metrics.json`), test results and the test representative renders only into `sealed/` (Section 6).
- PSNR, SSIM and LPIPS per view are splatfacto's own implementation (torchmetrics PSNR with data range 1,
  `pytorch_msssim` SSIM with window 11 and σ 1.5, torchmetrics LPIPS with AlexNet), on float renders.
- Depth: ground truth = the held-out frame's clean depth PNG / 5000 (the rendered Replica depth after the adapter's
  re-encoding); prediction = splatfacto's expected z-depth / s (metres). Supported pixels = ground truth finite and > 0,
  finite prediction and accumulation ≥ 0.5. MAE, RMSE (m) and AbsRel on supported pixels; coverage = supported /
  reference pixels. No depth range limit.
- Non-finite values: SSIM counts as −1 and the view fails (a); PSNR counts as 0 dB; LPIPS as 1; all counted.

## 2. Aligned and unaligned score (pose kinds)

- **Unaligned**: held-out views rendered from the clean poses (nerfstudio's default; the `SO3xR3` offsets act only on
  training cameras).
- **Aligned**: P = the training cameras the model actually used (`fixed`: the input poses; `so3`: the optimised poses),
  Q = the clean training poses, A = rigid (no scale) alignment of P to Q; the held-out view is rendered at A⁻¹ · c2w_gt.
  A uses training cameras only, never held-out information.
- **Primary score** = aligned. For `blur`, `exposure` and the `fixed` clean references P = Q bitwise, so A = I and the two
  scores are equal. Both scores are reported.
- ATE (translation, cm; rotation, °) of the training cameras after A, and RPE of consecutive training frames, before
  optimisation (input poses) and after (`so3` optimised poses; for `fixed` after = before): `trajectory.csv`.

## 3. Calibration from 5 clean references (validation, locked before the first perturbed run was scored)

Per (scene, arm) the 5 clean references (seeds 0–4) give, per validation view v, SSIM_c(v), PSNR_c(v), MAE_c(v), cov_c(v).
For each of the five 4-reference sets 𝒞_c (all references except c):

- pass_c(v) = [SSIM_x(v) ≥ min over 𝒞_c of SSIM(v)]; q_c(x) = mean over views; q(x) = mean of the five q_c(x).
- Clean leave-one-out q_LOO(c) = q_c(c); **q_min** = min_c q_LOO(c); band w = max(range of q_LOO, 1/|V|).
- m_c = mean SSIM of reference c; m_range = max − min; **c_poor** = min_c m_c − m_range (absolute SSIM).
- Depth (c): the same with MAE ≤ max and coverage ≥ min over 𝒞_c; qd_min likewise.

`outputs/calibration/calibration.json` was written at 2026-12-05 22:48:56 CET and locked at 2026-12-05 22:48:57 CET, after the
20 clean references passed the clean checks and before any perturbed run was scored; sha256 `a44663905f00706c64a89340e1c2926a5a5da685c52d91086611d39020892675`.
Values per scene and arm: [results.md §3](results.md#3-calibration-validation-primary-score).

Clean checks (every clean reference): median RGB shift ≤ 3 px, median predicted/ground-truth depth ratio on supported
pixels in [0.95, 1.05], mean PSNR ≥ 15 dB, mean depth coverage ≥ 0.5 (`outputs/check_clean/`). All passed.

One calibration property is reported as it fell out (decision S06-2): for room0 `so3` with the unaligned score, one clean
reference has leave-one-out retention 0, so q_min = 0.000 and (a) cannot mark any run of that cell
as degraded; the primary (aligned) score is not affected, and (b) and (c) of that cell are reported as usual.

## 4. Criteria and votes

| | Criterion | Role |
|---|---|---|
| (a) | SSIM view retention: a repeat is **stable** if q(x) ≥ q_min, otherwise **degraded**; **poor** if degraded and its mean SSIM ≤ c_poor and q(x) ≤ q_low + w (q_low = lowest q of that (scene, arm, kind, score) in the final validation run set) | onset and collapse |
| (b) | PSNR −1 dB: ΔPSNR(ℓ) = mean clean PSNR − mean PSNR of the level's repeats; ℓ_tol = largest tested level with it and every smaller level ≤ 1 dB; crossing = log-linear interpolation, on the mean realised strength of each level's repeats, between ℓ_tol and the next level | reported |
| (c) | depth retention: per view MAE no higher and coverage no lower than the 4 references | reported |

Level verdict from n repeats with nS stable, nD degraded, nP poor (lead of two): **reproducibly stable** ⇔ nS − nD ≥ 2;
**reproducibly degraded** ⇔ nD − nS ≥ 2; otherwise **mixed**; **reproducibly poor** ⇔ nP − (n − nP) ≥ 2. With the 2
repeats used here a 1–1 split is mixed.

**Onset** = (ℓ_S, ℓ_D]: ℓ_D = smallest reproducibly degraded level, ℓ_S = largest reproducibly stable level below it; "≤ ℓ_D"
if no stable level lies below. **Collapse** = the smallest level that is reproducibly poor together with the next tested
level. Onset and collapse hold only for the tested levels and repeats.

**What (a) measures for the pose kinds** (WP2 v2 decision O15, kept unchanged). The 5 clean references have identical
inputs and differ only by seeds, so the per-view SSIM band is narrow; any change of the training poses can put views
below it while the mean SSIM barely moves. For the pose kinds the (a) onset is the onset of a **detectable change**, and
the loss of image quality is read from (b), ΔSSIM and ΔPSNR, reported next to it.

## 5. Reports

`scripts/s04_60_report.py --scene <s> --split val|test` writes `outputs/<scene>/report_<split>/`: `levels.csv` (per level:
requested and realised strength, n, q per repeat, verdicts, ΔSSIM/ΔPSNR/ΔLPIPS, (b), (c), coverage, both scores),
`per_view.csv`, `onset_collapse.{csv,md}`, `trajectory.csv`, `summary.md`, `scores_<split>.json` (thresholds used +
calibration sha256). The validation tables were frozen as `report_val_frozen/`; a fresh validation report differs from
the frozen `scores_val.json` only in `val_frozen_sha256`, which is null in the frozen copy (decision S06-1).

## 6. Test sealing and the lock chain

1. During every run the evaluator wrote test metrics and test renders only into `<run>/a<N>/sealed/` and recorded their
   sha256 in the run record; the static scan for reads of `sealed/` found 0 findings before the lock
   (`logs/data/s06_scan_sealed_prelock_*.log`; the scan cannot exclude a manual read), and the sync to the project
   repository excludes `sealed/`.
2. `val_frozen.json` (q_low per cell, final validation tables): 2026-12-06 18:19:55 CET, sha256 `fb9c27b1011dd326b8f873ca1ef9e426bbcb44716b1a28e0fdd6e87944f256df`.
3. `manifest.lock.json` (168 rows: id, attempt, status, validation-metric and sealed-file sha256;
   calibration and `val_frozen.json` sha256): 2026-12-06 18:21:04 CET, sha256 `fafdaa2cc90f5b5f5800a8dbe7f02fdbbbf172f9eac3a4a5dece8d154a161907`.
4. `test_opened.json`: 2026-12-06 18:21:07 CET, sha256 `2e0c26eda8fbda8279bfe21d02a418ac727331e0111d1830f2cb11faaf8289c2`; `open_test.py` copied the sealed metrics
   to `outputs/test_opened/` after checking each against the manifest hash (168 copies).
5. Test scoring with the **validation thresholds unchanged** (q_min, w, c_poor, q_low, qd_min); only the per-view
   references come from the test metrics of the same 5 clean references.

Checks T1–T6 (`logs/data/s06_test_checks.json`, all PASS): lock earlier than opening, opening earlier than every test
result file, test thresholds = validation calibration, calibration sha256 = lock, every opened copy = the manifest's
sha256. `scores_test.json` records the calibration and `val_frozen.json` sha256 but not the manifest or opening hashes;
its link to the opening is the time order and the copy hashes above. Test renders stay in `sealed/`, so the render
figures are validation only.

## 7. Independent checks of the numbers

In the project repository (local, stdlib only, except the figure checks): `scripts/s06_results_lib.py` re-implements
the scoring with exact fractions and recomputes every run, level and cell of both splits; `scripts/results_check.py`
checks every number of `docs/results.md` and its Chinese version against it and against the report files;
`scripts/figure_asserts.py` checks every plotted point and caption number; `scripts/docs_check.py` checks the numbers and
links of these delivery documents. Each has negative controls that must fail. The audit of these checks: A12 passed its
re-review in s15b; A11 is FAIL after its third re-review (its later fixes pass the checks but are not reviewed; the user
decides), and six further re-reviews of s15b wait for the reviewer's usage limit.

## 8. The fine round: merged grid and its own lock chain (plan revision V2)

- **Scoring.** Every fine-round run is scored with the locked calibration and the coarse q_low unchanged. Onset, collapse,
  (b) and (c) are recomputed with the rules of Section 4 on the merged grid (coarse + new levels) and written to
  `outputs/<scene>/report_val_v2/` and `outputs/<scene>/report_test_v2/` (`scripts/s13_50_report_v2.py`); the coarse
  report folders are not written. Collapse uses adjacency on the merged grid: a merged collapse is the same rule on a
  different grid, not a refinement of the coarse value. The control runs are not scored.
- **Lock chain.**
  1. `outputs/val_frozen_v2.json` (frozen merged validation tables): 2026-12-07 21:29:39 CET, sha256 `26f5d6f1bf15342cd6ea61ead9921520c2c2d0e42927e857933dc1a214f5f982`.
  2. `outputs/manifest_v2.lock.json` (the 62 fine-round runs with their sealed-file sha256; own sealed scan:
     0 findings): 2026-12-07 21:29:45 CET, sha256 `78ccbdc4c78b05d91c24ec5f5488e63c71491075cd8996e6252eb325dc93acef`.
  3. `outputs/test_opened_v2.json`: 2026-12-07 21:29:47 CET, sha256 `d1c8aa2112a0f343bf5d97b53907a5bf64f20a3dfd03cc1fe1b02252e431b483`; 62 copies of the
     sealed test metrics in `outputs/test_opened_v2/`, each equal to the lock's sha256.
- On va's network file system the file times come from the file server, which runs behind the host clock; the order is
  therefore checked within each clock (file times among files, recorded host times among records; decision S15-1).
- **Test.** Scored with the validation thresholds unchanged. The coarse test split had been opened before these levels
  were chosen, so the fine-round test columns are secondary; validation is primary.
