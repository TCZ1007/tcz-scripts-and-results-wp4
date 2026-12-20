# WP2 Replica results: four degradations on two Replica scenes, side by side with WP2 v2 (TUM)

Generated in s06 from the run records and report tables of the va workspace `wp2replica/` (validation and test; frozen plan
`refine-logs/EXPERIMENT_PLAN.md`). This is an analysis study on a fixed 3DGS baseline (Nerfstudio 1.1.5 `splatfacto`
defaults), not a new method: the tables report measurements only, without mechanisms. A repeat k is noise draw k plus
training seed k. Every number below comes from a run, report or lock file (`scripts/results_check.py` traces them).

Question of this sub-experiment (REQUIREMENTS §2): do effects seen in WP2 v2 on TUM fr1/fr3 still appear on Replica,
where the poses are exact, the depth is rendered ground truth and the images have no blur or exposure changes? The
answer is given only as "appears / does not appear on Replica". Replica and TUM differ in many ways at the same time
(Section 8), so no difference is attributed to a single TUM property.

Data: Replica (Straub et al. 2019, *The Replica Dataset*), the NICE-SLAM rendering (Zhu et al. 2022, based on the iMAP
rendering setup, Sucar et al. 2021) of `room0` and `office0` at 1200×680; non-commercial research use only. Every 10th of
2000 frames: 150 training, 25 validation, 25 test views per scene.

Delivery documents (s09): [../README.md](../README.md) (overview, reproduction), [data.md](data.md),
[environment.md](environment.md), [training.md](training.md), [evaluation.md](evaluation.md),
[discussion.md](discussion.md) (limitations, revisions, what the results do not say).

Score names: (a) = SSIM view retention against the 5 clean references (onset = first reproducibly degraded level,
collapse = first of two adjacent reproducibly poor levels); (b) = PSNR −1 dB tolerance (ℓ_tol = last level within 1 dB,
crossing interpolated on the measured strength); (c) = depth agreement with the rendered depth. For the pose kinds (a)
marks the onset of a detectable change (DECISIONS v2 O15); the image-quality loss is read from (b), ΔSSIM and ΔPSNR,
which are reported next to it. The primary score is the aligned score (plan §5).

## 1. Run set

| scene | clean refs | coarse fixed | so3 pairs | planned | final ok | ok at attempt 1 | failures |
|---|---|---|---|---|---|---|---|
| room0 | 10 | 48 | 24 | 82 | 82 | 82 | 0 |
| office0 | 10 | 48 | 24 | 82 | 82 | 82 | 0 |
| total | 20 | 96 | 48 | 164 | 164 | 164 | 0 |

All 164 planned runs (`outputs/queue/runlist_s05.json`) have a final successful attempt; 164 of them
succeeded at their first attempt; there are 0 failures and no excluded attempt in the campaign (the two
excluded attempts in `outputs/excluded_attempts.json` are s04 smoke attempts). The manifest has 168 rows:
the 164 study runs plus the 4 s04 smoke and timing runs, which are not part of any result table.

## 2. Freeze, lock and opening of the test split

| file | sha256 | time (CET) |
|---|---|---|
| `outputs/calibration/calibration.json` | `a44663905f00706c64a89340e1c2926a5a5da685c52d91086611d39020892675` | 2026-12-05 22:48:56 |
| `outputs/calibration/calibration.lock.json` | `da9669d83ba44e04e2086cabcc6aed1242f14c8ad44f4c83d32c2e66a8bf3fc9` | 2026-12-05 22:48:57 |
| `outputs/rules.json` | `7d3717b84ddf07d62f340dc22c1a3601ea93644ddac309a80ced94e3afbdd3e1` | — |
| `outputs/val_frozen.json` | `fb9c27b1011dd326b8f873ca1ef9e426bbcb44716b1a28e0fdd6e87944f256df` | 2026-12-06 18:19:55 |
| `outputs/manifest.lock.json` | `fafdaa2cc90f5b5f5800a8dbe7f02fdbbbf172f9eac3a4a5dece8d154a161907` | 2026-12-06 18:21:04 |
| `outputs/test_opened.json` | `2e0c26eda8fbda8279bfe21d02a418ac727331e0111d1830f2cb11faaf8289c2` | 2026-12-06 18:21:07 |

Order: calibration locked (2026-12-05 22:48:57 CET) before the first perturbed run was scored; validation frozen
(2026-12-06 18:19:55); manifest locked (2026-12-06 18:21:04); test opened (2026-12-06 18:21:07); every test result file is
later than `test_opened.json` by file modification time (the ordering that `logs/data/s06_test_checks.json` T2 checks). The static scan for reads of `sealed/` found 0 findings before the lock. The test split
is scored with the validation thresholds unchanged: the threshold sets in both `scores_test.json` files equal the
validation calibration (sha256 of `calibration.json` a44663905f00…, = the `calibration_sha256` value recorded in `calibration.lock.json`); 168
opened test copies match the sealed sha256 values recorded in the manifest (`logs/data/s06_test_checks.json`, checks
T1–T6 pass). `scores_test.json` records the sha256 of `calibration.json` and `val_frozen.json` but not that of
`manifest.lock.json` or `test_opened.json`; its link to the opening is the checked time order and the copies' sha256 (T2, T6),
not a hash inside the score file (`refine-logs/audit/s08_A4_s06_driver_change.md`).

## 3. Calibration (validation; primary score)

| scene | arm | q_min | w | c_poor | m_range | val clean SSIM | val clean PSNR (dB) | val clean LPIPS | test clean SSIM | test clean PSNR (dB) | test clean LPIPS |
|---|---|---|---|---|---|---|---|---|---|---|---|
| room0 | fixed | 0.560 | 0.320 | 0.9751 | 0.0002 | 0.9754 | 38.668 | 0.0338 | 0.9747 | 38.560 | 0.0354 |
| room0 | so3 | 0.320 | 0.680 | 0.9229 | 0.0090 | 0.9371 | 32.641 | 0.0415 | 0.9367 | 32.924 | 0.0430 |
| office0 | fixed | 0.640 | 0.360 | 0.9874 | 0.0001 | 0.9876 | 44.781 | 0.0276 | 0.9872 | 44.462 | 0.0263 |
| office0 | so3 | 0.600 | 0.320 | 0.9803 | 0.0005 | 0.9811 | 41.596 | 0.0301 | 0.9811 | 41.660 | 0.0286 |

Source: `outputs/calibration/calibration.json` (validation), test columns from `outputs/<scene>/report_test/per_view.csv`
(the 5 clean references). q_min and w are the calibration band of (a) (plan §6.2): q_min is the smallest leave-one-out
retention of the 5 clean references. On the unaligned score of room0 `so3` (a secondary score), q_min =
0.000 (1 clean reference with leave-one-out retention 0), so
q ≥ q_min holds for every run and (a) marks no run of that cell as degraded (DECISIONS S06-2); (b) and (c) of that cell
are not affected.

## 4. Onset, collapse, PSNR tolerance and depth per scene

Cells: "≤ x" = degraded already at the smallest level x; "(a, b]" = last stable level a, first degraded level b;
"mixed" = levels inside the interval whose two repeats disagree; collapse = level; (b) = crossing (ℓ_tol); val ‖ test.
Units: `pose_rot` ° (RMS rotation angle), `pose_trans` cm (RMS translation), `blur` s (exposure time), `exposure` EV
(log₂ gain spread). **Blur levels are exposure times on a nominal 30 Hz time base: this is an assumption (Replica has no
time stamps, plan §4.3).**

### 4.1 room0

| arm | κ | score | unit | (a) onset val ‖ test | (a) collapse val ‖ test | (b) PSNR −1 dB val ‖ test | (c) depth onset val ‖ test |
|---|---|---|---|---|---|---|---|
| fixed | pose_rot | aligned | ° | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0132 | 0.0169 (ℓ_tol 0.0132) ‖ 0.0168 (ℓ_tol 0.0132) | (0.0563, 0.241] ‖ (0.0563, 0.241] |
| fixed | pose_rot | unaligned | ° | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0132 | 0.0169 (ℓ_tol 0.0132) ‖ 0.0168 (ℓ_tol 0.0132) | (0.0563, 0.241] ‖ (0.0563, 0.241] |
| fixed | pose_trans | aligned | cm | ≤ 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.0785 (ℓ_tol 0.0372) ‖ 0.0795 (ℓ_tol 0.0372) | (0.683, 2.93] ‖ (0.683, 2.93] |
| fixed | pose_trans | unaligned | cm | ≤ 0.159 · mixed 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.1 (ℓ_tol 0.0372) ‖ 0.0989 (ℓ_tol 0.0372) | (0.683, 2.93] ‖ (0.683, 2.93] |
| fixed | blur | aligned | s | ≤ 0.00139 ‖ ≤ 0.00139 | 0.00259 ‖ 0.00259 | 0.00649 (ℓ_tol 0.00486) ‖ 0.00641 (ℓ_tol 0.00486) | not observed up to 0.0321 ‖ not observed up to 0.0321 |
| fixed | exposure | aligned | EV | ≤ 0.0312 · mixed 0.0093 ‖ (0.0093, 0.0312] | 0.0312 ‖ 0.0312 | 0.037 (ℓ_tol 0.0312) ‖ 0.0356 (ℓ_tol 0.0312) | (0.105, 0.354] ‖ (0.105, 0.354] |
| so3 | pose_rot | aligned | ° | (0.241, 1.04] ‖ (0.241, 1.04] | 1.04 ‖ 1.04 | 0.383 (ℓ_tol 0.241) ‖ 0.37 (ℓ_tol 0.241) | (0.241, 4.44] ‖ (0.241, 1.04] |
| so3 | pose_rot | unaligned | ° | not observed up to 19 ‖ not observed up to 19 | not observed ‖ not observed | 0.361 (ℓ_tol 0.241) ‖ 0.338 (ℓ_tol 0.241) | (0.241, 1.04] ‖ (0.241, 1.04] |
| so3 | pose_trans | aligned | cm | (0.683, 2.93] ‖ (0.683, 2.93] | 2.93 ‖ 2.93 | 0.91 (ℓ_tol 0.683) ‖ 0.886 (ℓ_tol 0.683) | (2.93, 12.6] ‖ (2.93, 12.6] |
| so3 | pose_trans | unaligned | cm | not observed up to 53.8 ‖ not observed up to 53.8 | not observed ‖ not observed | 3.35 (ℓ_tol 2.93) ‖ 3.21 (ℓ_tol 2.93) | (2.93, 12.6] ‖ (2.93, 12.6] |

### 4.2 office0

| arm | κ | score | unit | (a) onset val ‖ test | (a) collapse val ‖ test | (b) PSNR −1 dB val ‖ test | (c) depth onset val ‖ test |
|---|---|---|---|---|---|---|---|
| fixed | pose_rot | aligned | ° | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0563 | 0.0238 (ℓ_tol 0.0132) ‖ 0.0259 (ℓ_tol 0.0132) | (0.0563, 0.241] ‖ (0.0563, 0.241] |
| fixed | pose_rot | unaligned | ° | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0563 | 0.0238 (ℓ_tol 0.0132) ‖ 0.0259 (ℓ_tol 0.0132) | (0.0563, 0.241] ‖ (0.0563, 0.241] |
| fixed | pose_trans | aligned | cm | ≤ 0.159 · mixed 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.106 (ℓ_tol 0.0372) ‖ 0.114 (ℓ_tol 0.0372) | (0.159, 2.93] ‖ (0.159, 2.93] |
| fixed | pose_trans | unaligned | cm | ≤ 0.159 · mixed 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.112 (ℓ_tol 0.0372) ‖ 0.119 (ℓ_tol 0.0372) | (0.159, 2.93] ‖ (0.159, 2.93] |
| fixed | blur | aligned | s | ≤ 0.00259 · mixed 0.00139 ‖ ≤ 0.00259 · mixed 0.00139 | 0.00486 ‖ 0.00486 | 0.00808 (ℓ_tol 0.00486) ‖ 0.00931 (ℓ_tol 0.00913) | (0.00913, 0.0321] ‖ not observed up to 0.0321 |
| fixed | exposure | aligned | EV | (0.0093, 0.0312] ‖ (0.0093, 0.0312] | 0.0312 ‖ 0.0312 | 0.0354 (ℓ_tol 0.0312) ‖ 0.0396 (ℓ_tol 0.0312) | (0.105, 0.354] ‖ (0.105, 0.354] |
| so3 | pose_rot | aligned | ° | (0.241, 1.04] ‖ (0.241, 1.04] | 1.04 ‖ 1.04 | 0.439 (ℓ_tol 0.241) ‖ 0.409 (ℓ_tol 0.241) | (0.241, 1.04] ‖ (0.241, 1.04] |
| so3 | pose_rot | unaligned | ° | (0.241, 1.04] ‖ (0.241, 1.04] | 1.04 ‖ 1.04 | 0.415 (ℓ_tol 0.241) ‖ 0.382 (ℓ_tol 0.241) | (0.241, 1.04] ‖ (0.241, 1.04] |
| so3 | pose_trans | aligned | cm | (0.683, 2.93] ‖ (0.683, 2.93] | 12.6 ‖ 12.6 | 2.56 (ℓ_tol 0.683) ‖ 2.66 (ℓ_tol 0.683) | (0.683, 2.93] ‖ (0.683, 2.93] |
| so3 | pose_trans | unaligned | cm | (0.683, 2.93] ‖ (0.683, 2.93] | 12.6 ‖ 12.6 | 2.77 (ℓ_tol 0.683) ‖ 2.44 (ℓ_tol 0.683) | (0.683, 2.93] ‖ (0.683, 2.93] |

## 5. Per-level results (primary score)

ΔSSIM, ΔPSNR = clean mean − perturbed mean of the same arm and split (positive = loss). Measured ℓ̂ = realized strength
over the repeats. Auxiliary axis (derived quantity): mean reprojection displacement d̄ over all training frames (pose
kinds) or mean blur displacement (blur), in px; exposure has none. Blur: nominal 30 Hz time base (assumption).

### 5.1 room0

| arm | κ | level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |
|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 0.0132 | 0.0125–0.0129 | 0.129 | 0/2/2 degraded | 0/2/2 degraded | 0.0012 | 0.415 ‖ 0.424 | stable ‖ stable |
| fixed | pose_rot | 0.0563 | 0.0533–0.0549 | 0.55 | 0/2/2 degraded | 0/2/2 degraded | 0.0158 | 3.395 ‖ 3.411 | stable ‖ stable |
| fixed | pose_rot | 0.241 | 0.228–0.235 | 2.36 | 0/2/2 degraded | 0/2/2 degraded | 0.1879 | 11.641 ‖ 11.483 | degraded ‖ degraded |
| fixed | pose_rot | 1.04 | 0.984–1.01 | 10.2 | 0/2/2 degraded | 0/2/2 degraded | 0.2910 | 16.220 ‖ 16.173 | degraded ‖ degraded |
| fixed | pose_rot | 4.44 | 4.2–4.33 | 43.5 | 0/2/2 degraded | 0/2/2 degraded | 0.3478 | 20.373 ‖ 20.236 | degraded ‖ degraded |
| fixed | pose_rot | 19 | 18–18.5 | 200 | 0/2/2 degraded | 0/2/2 degraded | 0.4096 | 24.851 ‖ 24.636 | degraded ‖ degraded |
| fixed | pose_trans | 0.0372 | 0.0352–0.036 | 0.0651 | 0/2/0 degraded | 0/2/0 degraded | 0.0004 | 0.135 ‖ 0.143 | stable ‖ stable |
| fixed | pose_trans | 0.159 | 0.15–0.154 | 0.278 | 0/2/2 degraded | 0/2/2 degraded | 0.0059 | 1.723 ‖ 1.693 | stable ‖ stable |
| fixed | pose_trans | 0.683 | 0.645–0.662 | 1.19 | 0/2/2 degraded | 0/2/2 degraded | 0.0732 | 8.270 ‖ 8.050 | stable ‖ stable |
| fixed | pose_trans | 2.93 | 2.77–2.84 | 5.12 | 0/2/2 degraded | 0/2/2 degraded | 0.2494 | 14.610 ‖ 14.302 | degraded ‖ degraded |
| fixed | pose_trans | 12.6 | 11.9–12.2 | 22 | 0/2/2 degraded | 0/2/2 degraded | 0.3337 | 19.123 ‖ 18.908 | degraded ‖ degraded |
| fixed | pose_trans | 53.8 | 50.8–52.1 | 95 | 0/2/2 degraded | 0/2/2 degraded | 0.3884 | 22.826 ‖ 22.702 | degraded ‖ degraded |
| fixed | blur | 0.00139 | 0.00139–0.00139 | 0.193 | 0/2/1 degraded | 0/2/0 degraded | 0.0003 | 0.039 ‖ 0.071 | stable ‖ stable |
| fixed | blur | 0.00259 | 0.00259–0.00259 | 0.36 | 0/2/2 degraded | 0/2/2 degraded | 0.0009 | 0.164 ‖ 0.211 | stable ‖ stable |
| fixed | blur | 0.00486 | 0.00486–0.00486 | 0.676 | 0/2/2 degraded | 0/2/2 degraded | 0.0026 | 0.547 ‖ 0.547 | stable ‖ stable |
| fixed | blur | 0.00913 | 0.00913–0.00913 | 1.27 | 0/2/2 degraded | 0/2/2 degraded | 0.0072 | 1.537 ‖ 1.579 | stable ‖ stable |
| fixed | blur | 0.0171 | 0.0171–0.0171 | 2.37 | 0/2/2 degraded | 0/2/2 degraded | 0.0199 | 3.490 ‖ 3.504 | stable ‖ stable |
| fixed | blur | 0.0321 | 0.0321–0.0321 | 4.45 | 0/2/2 degraded | 0/2/2 degraded | 0.0552 | 6.419 ‖ 6.401 | stable ‖ stable |
| fixed | exposure | 0.0093 | 0.00766–0.00907 | — | 1/1/0 mixed | 2/0/0 stable | 0.0001 | 0.066 ‖ 0.094 | stable ‖ stable |
| fixed | exposure | 0.0312 | 0.0257–0.0304 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0008 | 0.499 ‖ 0.569 | stable ‖ stable |
| fixed | exposure | 0.105 | 0.0865–0.102 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0034 | 2.689 ‖ 2.760 | stable ‖ stable |
| fixed | exposure | 0.354 | 0.292–0.345 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0142 | 8.783 ‖ 8.992 | degraded ‖ degraded |
| fixed | exposure | 1.19 | 0.98–1.16 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0683 | 17.792 ‖ 18.191 | degraded ‖ degraded |
| fixed | exposure | 4 | 3.3–3.9 | — | 0/2/2 degraded | 0/2/2 degraded | 0.3007 | 26.489 ‖ 26.653 | degraded ‖ degraded |
| so3 | pose_rot | 0.0132 | 0.0125–0.0129 | 0.129 | 2/0/0 stable | 2/0/0 stable | 0.0006 | 0.076 ‖ 0.092 | stable ‖ stable |
| so3 | pose_rot | 0.0563 | 0.0533–0.0549 | 0.55 | 2/0/0 stable | 2/0/0 stable | -0.0058 | -0.407 ‖ -0.363 | stable ‖ stable |
| so3 | pose_rot | 0.241 | 0.228–0.235 | 2.36 | 2/0/0 stable | 2/0/0 stable | -0.0102 | -0.618 ‖ -0.486 | stable ‖ stable |
| so3 | pose_rot | 1.04 | 0.984–1.01 | 10.2 | 0/2/2 degraded | 0/2/2 degraded | 0.0544 | 4.077 ‖ 4.158 | mixed ‖ degraded |
| so3 | pose_rot | 4.44 | 4.2–4.33 | 43.5 | 0/2/2 degraded | 0/2/2 degraded | 0.2887 | 12.136 ‖ 12.247 | degraded ‖ degraded |
| so3 | pose_rot | 19 | 18–18.5 | 200 | 0/2/2 degraded | 0/2/2 degraded | 0.3671 | 18.638 ‖ 18.919 | degraded ‖ degraded |
| so3 | pose_trans | 0.0372 | 0.0352–0.036 | 0.0651 | 2/0/0 stable | 2/0/0 stable | -0.0003 | -0.009 ‖ 0.013 | stable ‖ stable |
| so3 | pose_trans | 0.159 | 0.15–0.154 | 0.278 | 2/0/0 stable | 2/0/0 stable | -0.0005 | 0.036 ‖ 0.045 | stable ‖ stable |
| so3 | pose_trans | 0.683 | 0.645–0.662 | 1.19 | 2/0/0 stable | 2/0/0 stable | -0.0024 | -0.010 ‖ 0.088 | stable ‖ stable |
| so3 | pose_trans | 2.93 | 2.77–2.84 | 5.12 | 0/2/2 degraded | 0/2/2 degraded | 0.0698 | 4.431 ‖ 4.452 | stable ‖ stable |
| so3 | pose_trans | 12.6 | 11.9–12.2 | 22 | 0/2/2 degraded | 0/2/2 degraded | 0.2957 | 11.875 ‖ 12.054 | degraded ‖ degraded |
| so3 | pose_trans | 53.8 | 50.8–52.1 | 95 | 0/2/2 degraded | 0/2/2 degraded | 0.3475 | 16.411 ‖ 16.697 | degraded ‖ degraded |

### 5.2 office0

| arm | κ | level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |
|---|---|---|---|---|---|---|---|---|---|
| fixed | pose_rot | 0.0132 | 0.0133–0.0136 | 0.133 | 0/2/2 degraded | 0/2/1 degraded | 0.0003 | 0.200 ‖ 0.087 | stable ‖ stable |
| fixed | pose_rot | 0.0563 | 0.0565–0.0578 | 0.568 | 0/2/2 degraded | 0/2/2 degraded | 0.0041 | 2.226 ‖ 2.096 | stable ‖ stable |
| fixed | pose_rot | 0.241 | 0.242–0.248 | 2.43 | 0/2/2 degraded | 0/2/2 degraded | 0.0391 | 8.652 ‖ 8.640 | degraded ‖ degraded |
| fixed | pose_rot | 1.04 | 1.04–1.07 | 10.5 | 0/2/2 degraded | 0/2/2 degraded | 0.1125 | 15.635 ‖ 15.566 | degraded ‖ degraded |
| fixed | pose_rot | 4.44 | 4.46–4.56 | 45 | 0/2/2 degraded | 0/2/2 degraded | 0.1602 | 21.004 ‖ 20.812 | degraded ‖ degraded |
| fixed | pose_rot | 19 | 19.1–19.5 | 209 | 0/2/2 degraded | 0/2/2 degraded | 0.2482 | 26.069 ‖ 25.865 | degraded ‖ degraded |
| fixed | pose_trans | 0.0372 | 0.0377–0.0379 | 0.0915 | 1/1/0 mixed | 0/2/0 degraded | 0.0001 | 0.077 ‖ -0.027 | stable ‖ stable |
| fixed | pose_trans | 0.159 | 0.161–0.162 | 0.391 | 0/2/2 degraded | 0/2/2 degraded | 0.0019 | 1.376 ‖ 1.329 | stable ‖ stable |
| fixed | pose_trans | 0.683 | 0.692–0.696 | 1.68 | 0/2/2 degraded | 0/2/2 degraded | 0.0222 | 7.053 ‖ 7.175 | mixed ‖ mixed |
| fixed | pose_trans | 2.93 | 2.97–2.99 | 7.21 | 0/2/2 degraded | 0/2/2 degraded | 0.0936 | 14.371 ‖ 14.505 | degraded ‖ degraded |
| fixed | pose_trans | 12.6 | 12.8–12.8 | 31 | 0/2/2 degraded | 0/2/2 degraded | 0.1497 | 19.990 ‖ 19.844 | degraded ‖ degraded |
| fixed | pose_trans | 53.8 | 54.5–54.8 | 137 | 0/2/2 degraded | 0/2/2 degraded | 0.2352 | 24.929 ‖ 24.921 | degraded ‖ degraded |
| fixed | blur | 0.00139 | 0.00139–0.00139 | 0.269 | 1/1/0 mixed | 1/1/0 mixed | 0.0001 | 0.030 ‖ -0.072 | stable ‖ stable |
| fixed | blur | 0.00259 | 0.00259–0.00259 | 0.502 | 0/2/1 degraded | 0/2/0 degraded | 0.0003 | 0.155 ‖ -0.007 | stable ‖ stable |
| fixed | blur | 0.00486 | 0.00486–0.00486 | 0.941 | 0/2/2 degraded | 0/2/2 degraded | 0.0009 | 0.442 ‖ 0.272 | stable ‖ stable |
| fixed | blur | 0.00913 | 0.00913–0.00913 | 1.77 | 0/2/2 degraded | 0/2/2 degraded | 0.0024 | 1.133 ‖ 0.956 | stable ‖ stable |
| fixed | blur | 0.0171 | 0.0171–0.0171 | 3.3 | 0/2/2 degraded | 0/2/2 degraded | 0.0063 | 2.527 ‖ 2.346 | mixed ‖ stable |
| fixed | blur | 0.0321 | 0.0321–0.0321 | 6.18 | 0/2/2 degraded | 0/2/2 degraded | 0.0162 | 4.843 ‖ 4.712 | degraded ‖ mixed |
| fixed | exposure | 0.0093 | 0.00914–0.00927 | — | 2/0/0 stable | 2/0/0 stable | 0.0000 | 0.003 ‖ -0.091 | stable ‖ stable |
| fixed | exposure | 0.0312 | 0.0307–0.0311 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0004 | 0.716 ‖ 0.491 | stable ‖ stable |
| fixed | exposure | 0.105 | 0.103–0.105 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0017 | 3.234 ‖ 2.985 | stable ‖ stable |
| fixed | exposure | 0.354 | 0.348–0.353 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0078 | 9.696 ‖ 9.134 | degraded ‖ degraded |
| fixed | exposure | 1.19 | 1.17–1.19 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0487 | 18.701 ‖ 17.758 | degraded ‖ degraded |
| fixed | exposure | 4 | 3.93–3.99 | — | 0/2/2 degraded | 0/2/2 degraded | 0.2851 | 28.823 ‖ 28.485 | degraded ‖ degraded |
| so3 | pose_rot | 0.0132 | 0.0133–0.0136 | 0.133 | 2/0/0 stable | 2/0/0 stable | -0.0001 | -0.056 ‖ -0.058 | stable ‖ stable |
| so3 | pose_rot | 0.0563 | 0.0565–0.0578 | 0.568 | 2/0/0 stable | 2/0/0 stable | -0.0007 | -0.249 ‖ -0.235 | stable ‖ stable |
| so3 | pose_rot | 0.241 | 0.242–0.248 | 2.43 | 2/0/0 stable | 2/0/0 stable | -0.0023 | -0.714 ‖ -0.447 | stable ‖ stable |
| so3 | pose_rot | 1.04 | 1.04–1.07 | 10.5 | 0/2/2 degraded | 0/2/2 degraded | 0.0152 | 3.583 ‖ 3.668 | degraded ‖ degraded |
| so3 | pose_rot | 4.44 | 4.46–4.56 | 45 | 0/2/2 degraded | 0/2/2 degraded | 0.1213 | 13.694 ‖ 13.774 | degraded ‖ degraded |
| so3 | pose_rot | 19 | 19.1–19.5 | 209 | 0/2/2 degraded | 0/2/2 degraded | 0.2383 | 22.860 ‖ 22.628 | degraded ‖ degraded |
| so3 | pose_trans | 0.0372 | 0.0377–0.0379 | 0.0915 | 2/0/0 stable | 2/0/0 stable | -0.0002 | -0.139 ‖ 0.015 | stable ‖ stable |
| so3 | pose_trans | 0.159 | 0.161–0.162 | 0.391 | 2/0/0 stable | 2/0/0 stable | -0.0002 | -0.028 ‖ -0.001 | stable ‖ stable |
| so3 | pose_trans | 0.683 | 0.692–0.696 | 1.68 | 2/0/0 stable | 2/0/0 stable | -0.0020 | -0.591 ‖ -0.452 | stable ‖ stable |
| so3 | pose_trans | 2.93 | 2.97–2.99 | 7.21 | 0/2/1 degraded | 0/2/1 degraded | 0.0039 | 1.185 ‖ 1.122 | degraded ‖ degraded |
| so3 | pose_trans | 12.6 | 12.8–12.8 | 31 | 0/2/2 degraded | 0/2/2 degraded | 0.1008 | 12.459 ‖ 12.779 | degraded ‖ degraded |
| so3 | pose_trans | 53.8 | 54.5–54.8 | 137 | 0/2/2 degraded | 0/2/2 degraded | 0.2202 | 21.280 ‖ 21.502 | degraded ‖ degraded |

## 6. Smallest level (criterion (a), O15)

| scene | κ | smallest level | Replica probe start ℓ0 (record only) | val q per repeat | val (a) | val ΔSSIM | val ΔPSNR (dB) | test (a) | test ΔPSNR (dB) |
|---|---|---|---|---|---|---|---|---|---|
| room0 | pose_rot | 0.0132 | 0.00929 | 0.000, 0.000 | degraded 0/2/2 | 0.0012 | 0.415 | degraded 0/2/2 | 0.424 |
| room0 | pose_trans | 0.0372 | 0.0526 | 0.408, 0.400 | degraded 0/2/0 | 0.0004 | 0.135 | degraded 0/2/0 | 0.143 |
| room0 | blur | 0.00139 | 0.00195 | 0.416, 0.272 | degraded 0/2/1 | 0.0003 | 0.039 | degraded 0/2/0 | 0.071 |
| room0 | exposure | 0.0093 | 0.00781 | 0.480, 0.808 | mixed 1/1/0 | 0.0001 | 0.066 | stable 2/0/0 | 0.094 |
| office0 | pose_rot | 0.0132 | 0.0372 | 0.152, 0.192 | degraded 0/2/2 | 0.0003 | 0.200 | degraded 0/2/1 | 0.087 |
| office0 | pose_trans | 0.0372 | 0.0884 | 0.488, 0.648 | mixed 1/1/0 | 0.0001 | 0.077 | degraded 0/2/0 | -0.027 |
| office0 | blur | 0.00139 | 0.00465 | 0.576, 0.856 | mixed 1/1/0 | 0.0001 | 0.030 | mixed 1/1/0 | -0.072 |
| office0 | exposure | 0.0093 | 0.0156 | 0.840, 0.888 | stable 2/0/0 | 0.0000 | 0.003 | stable 2/0/0 | -0.091 |

The Replica probe start ℓ0 is recorded only (plan §4.4) and does not change any level. Blur: nominal 30 Hz time base
(assumption).

## 7. Replica vs TUM (plan §12)

Tables T1–T6 are generated by `scripts/s06_compare_v2.py`. The v2 numbers are read from the WP2 v2 report tables (after the
v2 s13 audit; the files and their sha256 are listed under each table). Everything below is a description of the
tables, with two repeats per Replica level and one sampling of each condition.

### 7.1 T1 — clean baselines (Q4)

| scene | arm | val PSNR (dB) mean (min–max) | val SSIM mean (min–max) | val LPIPS mean (min–max) | test PSNR (dB) mean | q_min | w | c_poor |
|---|---|---|---|---|---|---|---|---|
| room0 | fixed | 38.668 (38.624–38.687) | 0.9754 (0.9753–0.9754) | 0.0338 (0.0337–0.0339) | 38.560 | 0.560 | 0.320 | 0.9751 |
| room0 | so3 | 32.641 (32.269–32.952) | 0.9371 (0.9320–0.9410) | 0.0415 (0.0411–0.0422) | 32.924 | 0.320 | 0.680 | 0.9229 |
| office0 | fixed | 44.781 (44.667–44.866) | 0.9876 (0.9876–0.9877) | 0.0276 (0.0272–0.0280) | 44.462 | 0.640 | 0.360 | 0.9874 |
| office0 | so3 | 41.596 (41.513–41.706) | 0.9811 (0.9808–0.9813) | 0.0301 (0.0299–0.0304) | 41.660 | 0.600 | 0.320 | 0.9803 |
| fr3 | fixed | 23.379 (23.178–23.510) | 0.7988 (0.7958–0.8006) | 0.1894 (0.1859–0.1959) | 23.382 | 0.742 | 0.129 | 0.7910 |
| fr3 | so3 | 21.891 (21.690–21.987) | 0.7526 (0.7493–0.7543) | 0.1761 (0.1733–0.1831) | 22.586 | 0.613 | 0.290 | 0.7443 |
| fr1 | fixed | 22.375 (22.356–22.386) | 0.7835 (0.7828–0.7844) | 0.1957 (0.1947–0.1968) | 21.868 | 0.778 | 0.083 | 0.7813 |
| fr1 | so3 | 19.217 (19.149–19.323) | 0.6667 (0.6644–0.6701) | 0.1848 (0.1836–0.1860) | 18.852 | 0.556 | 0.417 | 0.6588 |

Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr1_desk/split.json` 6fcbbbce943e…, `data/fr3_long_office_household/split.json` 3742a477b9c7…, `outputs/calibration/calibration.json` 8fcd717c29cb…, `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/per_view.csv` a351e012e96d…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/per_view.csv` ff0cd5f57794…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/per_view.csv` dfed58435edb…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/per_view.csv` a8e8c0bad03f…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

Validation PSNR of the `fixed` clean references: room0 38.668 dB, office0
44.781 dB, fr3 23.379 dB, fr1 22.375 dB.

### 7.2 T2 — same levels, `fixed` arm (Q1, Q2, Q4)

| κ | level | room0 ΔPSNR (dB) | room0 ΔSSIM | room0 (a) | room0 (c) | office0 ΔPSNR (dB) | office0 ΔSSIM | office0 (a) | office0 (c) | fr3 ΔPSNR (dB) | fr3 ΔSSIM | fr3 (a) | fr3 (c) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pose_rot | 0.0132 | 0.415 ‖ 0.424 | 0.0012 ‖ 0.0011 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.200 ‖ 0.087 | 0.0003 ‖ 0.0002 | degraded 0/2/2 ‖ degraded 0/2/1 | stable ‖ stable | -0.083 ‖ 0.034 | -0.0011 ‖ 0.0001 | stable 3/0/0 ‖ mixed 2/1/0 | stable ‖ stable |
| pose_rot | 0.0563 | 3.395 ‖ 3.411 | 0.0158 ‖ 0.0157 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 2.226 ‖ 2.096 | 0.0041 ‖ 0.0039 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.015 ‖ 0.066 | 0.0008 ‖ 0.0018 | degraded 0/3/0 ‖ degraded 0/3/0 | stable ‖ stable |
| pose_rot | 0.241 | 11.641 ‖ 11.483 | 0.1879 ‖ 0.1790 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 8.652 ‖ 8.640 | 0.0391 ‖ 0.0391 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 0.642 ‖ 0.686 | 0.0259 ‖ 0.0260 | degraded 0/2/0 ‖ degraded 0/2/0 | stable ‖ stable |
| pose_rot | 1.04 | 16.220 ‖ 16.173 | 0.2910 ‖ 0.2872 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 15.635 ‖ 15.566 | 0.1125 ‖ 0.1132 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 3.961 ‖ 3.967 | 0.1405 ‖ 0.1393 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_rot | 4.44 | 20.373 ‖ 20.236 | 0.3478 ‖ 0.3400 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 21.004 ‖ 20.812 | 0.1602 ‖ 0.1615 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 9.122 ‖ 8.946 | 0.2795 ‖ 0.2739 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_rot | 19 | 24.851 ‖ 24.636 | 0.4096 ‖ 0.4030 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 26.069 ‖ 25.865 | 0.2482 ‖ 0.2502 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 13.013 ‖ 13.071 | 0.4182 ‖ 0.4206 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 0.0372 | 0.135 ‖ 0.143 | 0.0004 ‖ 0.0004 | degraded 0/2/0 ‖ degraded 0/2/0 | stable ‖ stable | 0.077 ‖ -0.027 | 0.0001 ‖ 0.0000 | mixed 1/1/0 ‖ degraded 0/2/0 | stable ‖ stable | 0.038 ‖ 0.016 | -0.0006 ‖ 0.0001 | stable 3/0/0 ‖ stable 3/0/0 | stable ‖ stable |
| pose_trans | 0.159 | 1.723 ‖ 1.693 | 0.0059 ‖ 0.0058 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 1.376 ‖ 1.329 | 0.0019 ‖ 0.0021 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | -0.009 ‖ 0.063 | 0.0008 ‖ 0.0016 | mixed 1/2/0 ‖ degraded 0/3/0 | stable ‖ stable |
| pose_trans | 0.683 | 8.270 ‖ 8.050 | 0.0732 ‖ 0.0737 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 7.053 ‖ 7.175 | 0.0222 ‖ 0.0245 | degraded 0/2/2 ‖ degraded 0/2/2 | mixed ‖ mixed | 0.796 ‖ 0.751 | 0.0268 ‖ 0.0287 | degraded 0/2/0 ‖ degraded 0/2/0 | stable ‖ stable |
| pose_trans | 2.93 | 14.610 ‖ 14.302 | 0.2494 ‖ 0.2368 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 14.371 ‖ 14.505 | 0.0936 ‖ 0.0989 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 3.647 ‖ 3.574 | 0.1293 ‖ 0.1254 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 12.6 | 19.123 ‖ 18.908 | 0.3337 ‖ 0.3280 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 19.990 ‖ 19.844 | 0.1497 ‖ 0.1534 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 8.453 ‖ 8.413 | 0.2607 ‖ 0.2613 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 53.8 | 22.826 ‖ 22.702 | 0.3884 ‖ 0.3810 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 24.929 ‖ 24.921 | 0.2352 ‖ 0.2367 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 13.185 ‖ 13.053 | 0.3941 ‖ 0.3960 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| blur | 0.00139 | 0.039 ‖ 0.071 | 0.0003 ‖ 0.0004 | degraded 0/2/1 ‖ degraded 0/2/0 | stable ‖ stable | 0.030 ‖ -0.072 | 0.0001 ‖ 0.0000 | mixed 1/1/0 ‖ mixed 1/1/0 | stable ‖ stable | -0.042 ‖ 0.028 | -0.0009 ‖ 0.0007 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.00259 | 0.164 ‖ 0.211 | 0.0009 ‖ 0.0011 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.155 ‖ -0.007 | 0.0003 ‖ 0.0002 | degraded 0/2/1 ‖ degraded 0/2/0 | stable ‖ stable | 0.070 ‖ 0.146 | 0.0006 ‖ 0.0015 | stable 2/0/0 ‖ mixed 1/1/0 | stable ‖ stable |
| blur | 0.00486 | 0.547 ‖ 0.547 | 0.0026 ‖ 0.0028 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.442 ‖ 0.272 | 0.0009 ‖ 0.0008 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.147 ‖ 0.272 | 0.0004 ‖ 0.0050 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.00913 | 1.537 ‖ 1.579 | 0.0072 ‖ 0.0076 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 1.133 ‖ 0.956 | 0.0024 ‖ 0.0025 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | -0.149 ‖ 0.032 | -0.0025 ‖ 0.0002 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.0171 | 3.490 ‖ 3.504 | 0.0199 ‖ 0.0205 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 2.527 ‖ 2.346 | 0.0063 ‖ 0.0068 | degraded 0/2/2 ‖ degraded 0/2/2 | mixed ‖ stable | -0.193 ‖ -0.107 | -0.0026 ‖ -0.0010 | stable 3/0/0 ‖ mixed 1/2/0 | stable ‖ stable |
| blur | 0.0321 | 6.419 ‖ 6.401 | 0.0552 ‖ 0.0548 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 4.843 ‖ 4.712 | 0.0162 ‖ 0.0176 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ mixed | -0.219 ‖ -0.026 | -0.0020 ‖ 0.0001 | degraded 0/3/0 ‖ degraded 0/3/0 | stable ‖ stable |
| exposure | 0.0093 | 0.066 ‖ 0.094 | 0.0001 ‖ 0.0001 | mixed 1/1/0 ‖ stable 2/0/0 | stable ‖ stable | 0.003 ‖ -0.091 | 0.0000 ‖ -0.0001 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable | -0.005 ‖ 0.065 | -0.0007 ‖ 0.0000 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| exposure | 0.0312 | 0.499 ‖ 0.569 | 0.0008 ‖ 0.0009 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.716 ‖ 0.491 | 0.0004 ‖ 0.0003 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.097 ‖ 0.160 | 0.0010 ‖ 0.0024 | stable 3/0/0 ‖ mixed 2/1/0 | stable ‖ stable |
| exposure | 0.105 | 2.689 ‖ 2.760 | 0.0034 ‖ 0.0036 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 3.234 ‖ 2.985 | 0.0017 ‖ 0.0016 | degraded 0/2/2 ‖ degraded 0/2/2 | stable ‖ stable | 0.079 ‖ 0.045 | 0.0000 ‖ -0.0002 | stable 3/1/0 ‖ mixed 2/2/0 | stable ‖ stable |
| exposure | 0.354 | 8.783 ‖ 8.992 | 0.0142 ‖ 0.0149 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 9.696 ‖ 9.134 | 0.0078 ‖ 0.0079 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 0.882 ‖ 0.632 | 0.0057 ‖ 0.0043 | degraded 0/3/0 ‖ degraded 0/3/0 | stable ‖ stable |
| exposure | 1.19 | 17.792 ‖ 18.191 | 0.0683 ‖ 0.0756 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 18.701 ‖ 17.758 | 0.0487 ‖ 0.0434 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 4.365 ‖ 3.824 | 0.0535 ‖ 0.0422 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| exposure | 4 | 26.489 ‖ 26.653 | 0.3007 ‖ 0.3081 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 28.823 ‖ 28.485 | 0.2851 ‖ 0.2828 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded | 11.056 ‖ 11.047 | 0.2373 ‖ 0.2355 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |

ΔPSNR, ΔSSIM = clean mean − perturbed mean of the same arm and split (positive = loss); (a) = verdict nS/nD/nP; (c) = depth verdict; primary (aligned) score.
Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.
v2 level rows may contain more than 2 repeats (densify round): the counts nS/nD/nP show n.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr3_long_office_household/levels.json` 9d5cf4acdf62…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

| κ | fr1 level | ΔPSNR (dB) | ΔSSIM | (a) | (c) |
|---|---|---|---|---|---|
| pose_rot | 0.0263 | 0.024 ‖ 0.002 | 0.0002 ‖ 0.0001 | mixed 2/2/0 ‖ stable 3/1/0 | stable ‖ stable |
| pose_rot | 0.107 | 0.029 ‖ 0.037 | 0.0014 ‖ 0.0024 | degraded 0/3/0 ‖ degraded 0/3/0 | stable ‖ stable |
| pose_rot | 0.439 | 0.769 ‖ 0.744 | 0.0348 ‖ 0.0335 | degraded 0/2/0 ‖ degraded 0/2/0 | degraded ‖ degraded |
| pose_rot | 1.8 | 4.478 ‖ 4.052 | 0.1419 ‖ 0.1323 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_rot | 7.34 | 9.836 ‖ 9.259 | 0.2897 ‖ 0.2771 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_rot | 30 | 14.587 ‖ 13.848 | 0.4758 ‖ 0.4509 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 0.0221 | 0.006 ‖ 0.001 | -0.0001 ‖ 0.0001 | mixed 2/2/0 ‖ stable 3/1/0 | stable ‖ stable |
| pose_trans | 0.0947 | 0.025 ‖ 0.023 | 0.0011 ‖ 0.0010 | degraded 0/3/0 ‖ mixed 1/2/0 | mixed ‖ stable |
| pose_trans | 0.406 | 0.364 ‖ 0.358 | 0.0138 ‖ 0.0141 | degraded 0/2/0 ‖ degraded 0/2/0 | stable ‖ stable |
| pose_trans | 1.74 | 2.562 ‖ 2.491 | 0.0876 ‖ 0.0867 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 7.46 | 7.164 ‖ 6.703 | 0.1991 ‖ 0.1902 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| pose_trans | 32 | 13.681 ‖ 13.325 | 0.4310 ‖ 0.4075 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |
| blur | 0.00117 | 0.027 ‖ -0.019 | 0.0004 ‖ -0.0007 | mixed 1/1/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.00226 | -0.016 ‖ -0.050 | -0.0001 ‖ -0.0011 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.00438 | -0.035 ‖ -0.063 | -0.0005 ‖ -0.0015 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.00851 | -0.096 ‖ -0.125 | -0.0015 ‖ -0.0024 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| blur | 0.0165 | -0.172 ‖ -0.163 | -0.0022 ‖ -0.0027 | stable 3/0/0 ‖ stable 3/0/0 | stable ‖ stable |
| blur | 0.032 | -0.127 ‖ -0.176 | 0.0044 ‖ 0.0030 | degraded 0/3/2 ‖ degraded 0/3/2 | stable ‖ stable |
| exposure | 0.0132 | 0.015 ‖ -0.022 | 0.0001 ‖ -0.0005 | stable 2/0/0 ‖ stable 2/0/0 | stable ‖ stable |
| exposure | 0.0412 | 0.039 ‖ 0.012 | 0.0004 ‖ 0.0002 | stable 3/0/0 ‖ stable 3/0/0 | stable ‖ stable |
| exposure | 0.129 | 0.146 ‖ 0.069 | 0.0009 ‖ 0.0004 | stable 3/1/0 ‖ stable 3/1/0 | stable ‖ stable |
| exposure | 0.406 | 0.690 ‖ 0.492 | 0.0049 ‖ 0.0032 | degraded 0/3/0 ‖ degraded 0/3/0 | mixed ‖ mixed |
| exposure | 1.27 | 2.472 ‖ 2.014 | 0.0260 ‖ 0.0207 | degraded 0/2/0 ‖ degraded 0/2/0 | degraded ‖ degraded |
| exposure | 4 | 6.941 ‖ 6.135 | 0.1319 ‖ 0.1151 | degraded 0/2/2 ‖ degraded 0/2/2 | degraded ‖ degraded |

ΔPSNR, ΔSSIM = clean mean − perturbed mean of the same arm and split (positive = loss); (a) = verdict nS/nD/nP; (c) = depth verdict; primary (aligned) score.
Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.
v2 level rows may contain more than 2 repeats (densify round): the counts nS/nD/nP show n.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr1_desk/levels.json` d7a33faf7353…, `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

- At the smallest `pose_rot` level 0.0132° the room0 and office0 validation cells are reproducibly degraded with
  ΔPSNR 0.415 / 0.200 dB; the fr3 cell is stable
  with ΔPSNR -0.083 dB. In the separate fr1 table the smallest `pose_rot` and
  `pose_trans` validation cells are mixed.
- From the second level on, the (a) verdict of every Replica `fixed` cell of the four kinds is reproducibly degraded on
  validation and test.
- In every row of the room0 / office0 / fr3 same-level table, the fr3 validation ΔPSNR is below both Replica validation
  values.
- Blur: the (a) verdict of every Replica level from 0.00259 s on is degraded on both scenes (nominal 30 Hz time base, assumption); on fr3 the
  ΔPSNR stays below 1 dB up to 0.0321 s.

### 7.3 T3 — PSNR −1 dB tolerance (b)

| scene | κ | arm | ℓ_tol val ‖ test | 1 dB crossing val ‖ test | aux. axis at the val crossing, px (derived) |
|---|---|---|---|---|---|
| room0 | pose_rot | fixed | 0.0132 ‖ 0.0132 | 0.0169 ‖ 0.0168 | 0.172 |
| room0 | pose_trans | fixed | 0.0372 ‖ 0.0372 | 0.0785 ‖ 0.0795 | 0.144 |
| room0 | blur | fixed | 0.00486 ‖ 0.00486 | 0.00649 ‖ 0.00641 | 0.902 |
| room0 | exposure | fixed | 0.0312 ‖ 0.0312 | 0.037 ‖ 0.0356 | — |
| room0 | pose_rot | so3 | 0.241 ‖ 0.241 | 0.383 ‖ 0.37 | 3.9 |
| room0 | pose_trans | so3 | 0.683 ‖ 0.683 | 0.91 ‖ 0.886 | 1.66 |
| office0 | pose_rot | fixed | 0.0132 ‖ 0.0132 | 0.0238 ‖ 0.0259 | 0.236 |
| office0 | pose_trans | fixed | 0.0372 ‖ 0.0372 | 0.106 ‖ 0.114 | 0.257 |
| office0 | blur | fixed | 0.00486 ‖ 0.00913 | 0.00808 ‖ 0.00931 | 1.56 |
| office0 | exposure | fixed | 0.0312 ‖ 0.0312 | 0.0354 ‖ 0.0396 | — |
| office0 | pose_rot | so3 | 0.241 ‖ 0.241 | 0.439 ‖ 0.409 | 4.36 |
| office0 | pose_trans | so3 | 0.683 ‖ 0.683 | 2.56 ‖ 2.66 | 6.19 |
| fr3 | pose_rot | fixed | 0.241 ‖ 0.241 | 0.291 ‖ 0.286 | 2.17 |
| fr3 | pose_trans | fixed | 0.683 ‖ 0.683 | 0.746 ‖ 0.765 | 2.09 |
| fr3 | blur | fixed | 0.0321 ‖ 0.0321 | not observed ‖ not observed | — |
| fr3 | exposure | fixed | 0.354 ‖ 0.354 | 0.368 ‖ 0.407 | — |
| fr3 | pose_rot | so3 | 1.04 ‖ 1.04 | 1.33 ‖ 1.29 | 9.9 |
| fr3 | pose_trans | so3 | 2.93 ‖ 2.93 | 3.91 ‖ 3.54 | 11 |
| fr1 | pose_rot | fixed | 0.439 ‖ 0.439 | 0.488 ‖ 0.499 | 3.82 |
| fr1 | pose_trans | fixed | 0.406 ‖ 0.406 | 0.638 ‖ 0.649 | 2.69 |
| fr1 | blur | fixed | 0.032 ‖ 0.032 | not observed ‖ not observed | — |
| fr1 | exposure | fixed | 0.406 ‖ 0.406 | 0.464 ‖ 0.558 | — |
| fr1 | pose_rot | so3 | 1.8 ‖ 1.8 | 2.42 ‖ 2.46 | 19 |
| fr1 | pose_trans | so3 | 1.74 ‖ 1.74 | 7.52 ‖ 7.08 | 31.8 |

Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…, 32 run records `outputs/<scene>/runs/*/a*/run_meta.json` (list digest, full value 9a6ca0dbfaa3c8e7db4db39365d5cbcf602613c56f34dded218a6b7b19dbe63b = sha256 of the path-sorted lines `wp2-v2-degradations/remote-mirror/va/<path> <sha256>`, each ending in a newline; per-file values in the manifest)
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

- `pose_rot` crossing (validation, `fixed`): room0 0.0169°, office0
  0.0238°, fr3 0.291°, fr1 0.488°;
  `pose_trans`: 0.0785, 0.106,
  0.746, 0.638 cm.
- Blur (Q2; nominal 30 Hz time base, assumption): the 1 dB crossing is at 0.00649 s (room0) and
  0.00808 s (office0); on fr3 and fr1 1 dB is not exceeded up to 0.0321 s
  and 0.032 s. The v2 observation "blur stays within 1 dB up to the ceiling" does not appear on
  Replica.
- Exposure (Q2): crossing 0.037 EV (room0), 0.0354 EV (office0),
  0.368 EV (fr3), 0.464 EV (fr1).
- `so3` crossings on Replica (validation): 0.383° (room0) and 0.439°
  (office0) for `pose_rot`, 0.91 cm and 2.56 cm for
  `pose_trans`; each is relative to the `so3` clean references.
- The derived auxiliary axis at the crossing (px) puts the pose kinds of different scenes on one pixel scale; it is
  derived from the condition records, not a measured threshold.

### 7.4 T4 — (a) onset and collapse

| scene | κ | arm | (a) onset val ‖ test | (a) collapse val ‖ test | val votes per level (nS/nD/nP) |
|---|---|---|---|---|---|
| room0 | pose_rot | fixed | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0132 | 0.0132: 0/2/2; 0.0563: 0/2/2; 0.241: 0/2/2; 1.04: 0/2/2; 4.44: 0/2/2; 19: 0/2/2 |
| room0 | pose_trans | fixed | ≤ 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.0372: 0/2/0; 0.159: 0/2/2; 0.683: 0/2/2; 2.93: 0/2/2; 12.6: 0/2/2; 53.8: 0/2/2 |
| room0 | blur | fixed | ≤ 0.00139 ‖ ≤ 0.00139 | 0.00259 ‖ 0.00259 | 0.00139: 0/2/1; 0.00259: 0/2/2; 0.00486: 0/2/2; 0.00913: 0/2/2; 0.0171: 0/2/2; 0.0321: 0/2/2 |
| room0 | exposure | fixed | ≤ 0.0312 · mixed 0.0093 ‖ (0.0093, 0.0312] | 0.0312 ‖ 0.0312 | 0.0093: 1/1/0; 0.0312: 0/2/2; 0.105: 0/2/2; 0.354: 0/2/2; 1.19: 0/2/2; 4: 0/2/2 |
| room0 | pose_rot | so3 | (0.241, 1.04] ‖ (0.241, 1.04] | 1.04 ‖ 1.04 | 0.0132: 2/0/0; 0.0563: 2/0/0; 0.241: 2/0/0; 1.04: 0/2/2; 4.44: 0/2/2; 19: 0/2/2 |
| room0 | pose_trans | so3 | (0.683, 2.93] ‖ (0.683, 2.93] | 2.93 ‖ 2.93 | 0.0372: 2/0/0; 0.159: 2/0/0; 0.683: 2/0/0; 2.93: 0/2/2; 12.6: 0/2/2; 53.8: 0/2/2 |
| office0 | pose_rot | fixed | ≤ 0.0132 ‖ ≤ 0.0132 | 0.0132 ‖ 0.0563 | 0.0132: 0/2/2; 0.0563: 0/2/2; 0.241: 0/2/2; 1.04: 0/2/2; 4.44: 0/2/2; 19: 0/2/2 |
| office0 | pose_trans | fixed | ≤ 0.159 · mixed 0.0372 ‖ ≤ 0.0372 | 0.159 ‖ 0.159 | 0.0372: 1/1/0; 0.159: 0/2/2; 0.683: 0/2/2; 2.93: 0/2/2; 12.6: 0/2/2; 53.8: 0/2/2 |
| office0 | blur | fixed | ≤ 0.00259 · mixed 0.00139 ‖ ≤ 0.00259 · mixed 0.00139 | 0.00486 ‖ 0.00486 | 0.00139: 1/1/0; 0.00259: 0/2/1; 0.00486: 0/2/2; 0.00913: 0/2/2; 0.0171: 0/2/2; 0.0321: 0/2/2 |
| office0 | exposure | fixed | (0.0093, 0.0312] ‖ (0.0093, 0.0312] | 0.0312 ‖ 0.0312 | 0.0093: 2/0/0; 0.0312: 0/2/2; 0.105: 0/2/2; 0.354: 0/2/2; 1.19: 0/2/2; 4: 0/2/2 |
| office0 | pose_rot | so3 | (0.241, 1.04] ‖ (0.241, 1.04] | 1.04 ‖ 1.04 | 0.0132: 2/0/0; 0.0563: 2/0/0; 0.241: 2/0/0; 1.04: 0/2/2; 4.44: 0/2/2; 19: 0/2/2 |
| office0 | pose_trans | so3 | (0.683, 2.93] ‖ (0.683, 2.93] | 12.6 ‖ 12.6 | 0.0372: 2/0/0; 0.159: 2/0/0; 0.683: 2/0/0; 2.93: 0/2/1; 12.6: 0/2/2; 53.8: 0/2/2 |
| fr3 | pose_rot | fixed | (0.0132, 0.0563] · mixed 0.0273 ‖ ≤ 0.0563 · mixed 0.0132, 0.0273 | 1.04 ‖ 1.04 | 0.0132: 3/0/0; 0.0273: 2/1/0; 0.0563: 0/3/0; 0.241: 0/2/0; 1.04: 0/2/2; 4.44: 0/2/2; 19: 0/2/2 |
| fr3 | pose_trans | fixed | (0.0769, 0.683] · mixed 0.159 ‖ (0.0769, 0.159] | 2.93 ‖ 2.93 | 0.0372: 3/0/0; 0.0769: 3/0/0; 0.159: 1/2/0; 0.683: 0/2/0; 2.93: 0/2/2; 12.6: 0/2/2; 53.8: 0/2/2 |
| fr3 | blur | fixed | (0.0171, 0.0321] · mixed 0.0234 ‖ (0.00913, 0.0234] · mixed 0.0171 | not observed ‖ not observed | 0.00139: 2/0/0; 0.00259: 2/0/0; 0.00486: 2/0/0; 0.00913: 2/0/0; 0.0171: 3/0/0; 0.0234: 2/1/0; 0.0321: 0/3/0 |
| fr3 | exposure | fixed | (0.105, 0.354] ‖ (0.0093, 0.354] · mixed 0.0312, 0.105 | 1.19 ‖ 1.19 | 0.0093: 2/0/0; 0.0312: 3/0/0; 0.105: 3/1/0; 0.354: 0/3/0; 1.19: 0/2/2; 4: 0/2/2 |
| fr3 | pose_rot | so3 | (0.0563, 0.241] ‖ (0.0563, 4.44] · mixed 0.241, 1.04 | 4.44 ‖ 4.44 | 0.0132: 2/0/0; 0.0563: 2/0/0; 0.241: 0/2/0; 1.04: 1/1/0; 4.44: 0/2/2; 19: 0/2/2 |
| fr3 | pose_trans | so3 | (0.683, 12.6] · mixed 2.93 ‖ (0.683, 12.6] · mixed 2.93 | 12.6 ‖ 12.6 | 0.0372: 2/0/0; 0.159: 2/0/0; 0.683: 2/0/0; 2.93: 1/1/0; 12.6: 0/2/2; 53.8: 0/2/2 |
| fr1 | pose_rot | fixed | ≤ 0.107 · mixed 0.0263 ‖ (0.0263, 0.107] | 1.8 ‖ 1.8 | 0.0263: 2/2/0; 0.107: 0/3/0; 0.439: 0/2/0; 1.8: 0/2/2; 7.34: 0/2/2; 30: 0/2/2 |
| fr1 | pose_trans | fixed | ≤ 0.0947 · mixed 0.0221 ‖ (0.0221, 0.406] · mixed 0.0947 | 1.74 ‖ 1.74 | 0.0221: 2/2/0; 0.0947: 0/3/0; 0.406: 0/2/0; 1.74: 0/2/2; 7.46: 0/2/2; 32: 0/2/2 |
| fr1 | blur | fixed | (0.0165, 0.023] ‖ (0.0165, 0.023] | not observed ‖ not observed | 0.00117: 1/1/0; 0.00226: 2/0/0; 0.00438: 2/0/0; 0.00851: 2/0/0; 0.0165: 3/0/0; 0.023: 0/3/0; 0.032: 0/3/2 |
| fr1 | exposure | fixed | (0.129, 0.406] ‖ (0.129, 0.406] | 4 poor (strongest level only) ‖ 4 poor (strongest level only) | 0.0132: 2/0/0; 0.0412: 3/0/0; 0.129: 3/1/0; 0.406: 0/3/0; 1.27: 0/2/0; 4: 0/2/2 |
| fr1 | pose_rot | so3 | (1.8, 7.34] ‖ (0.439, 7.34] · mixed 1.8 | 7.34 ‖ 7.34 | 0.0263: 2/0/0; 0.107: 2/0/0; 0.439: 2/0/0; 1.8: 2/0/0; 7.34: 0/2/2; 30: 0/2/2 |
| fr1 | pose_trans | so3 | (0.406, 7.46] · mixed 1.74 ‖ (0.0947, 32] · mixed 0.406, 1.74, 7.46 | 32 poor (strongest level only) ‖ 32 poor (strongest level only) | 0.0221: 2/0/0; 0.0947: 2/0/0; 0.406: 2/0/0; 1.74: 1/1/1; 7.46: 0/2/1; 32: 0/2/2 |

Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.
v2 level rows may contain more than 2 repeats (densify round): the counts nS/nD/nP show n.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

### 7.5 T5 — pose optimisation (Q1)

| scene | so3 clean input ATE (cm, °) max | so3 clean ATE after (cm) mean (min–max) | so3 clean ATE after (°) mean (min–max) | so3 − fixed clean PSNR (dB) val ‖ test | so3 − fixed clean SSIM val ‖ test |
|---|---|---|---|---|---|
| room0 | 0.000, 0.000 | 0.296 (0.290–0.304) | 0.019 (0.018–0.021) | -6.027 ‖ -5.636 | -0.0383 ‖ -0.0380 |
| office0 | 0.000, 0.000 | 0.146 (0.141–0.151) | 0.026 (0.024–0.027) | -3.185 ‖ -2.803 | -0.0066 ‖ -0.0060 |
| fr3 | 0.000, 0.000 | 0.589 (0.587–0.595) | 0.297 (0.295–0.299) | -1.488 ‖ -0.797 | -0.0462 ‖ -0.0211 |
| fr1 | 0.000, 0.000 | 0.888 (0.886–0.890) | 0.713 (0.707–0.718) | -3.157 ‖ -3.017 | -0.1168 ‖ -0.1112 |

Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr1_desk/split.json` 6fcbbbce943e…, `data/fr3_long_office_household/split.json` 3742a477b9c7…, `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/per_view.csv` a351e012e96d…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/per_view.csv` ff0cd5f57794…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/per_view.csv` dfed58435edb…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/per_view.csv` a8e8c0bad03f…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

| scene | κ | level | fixed ΔPSNR (dB) val ‖ test | so3 ΔPSNR (dB) val ‖ test | so3 − fixed ΔPSNR (dB) val ‖ test | so3 ATE before → after (cm) | so3 ATE before → after (°) |
|---|---|---|---|---|---|---|---|
| room0 | pose_rot | 0.0132 | 0.415 ‖ 0.424 | 0.076 ‖ 0.092 | -0.339 ‖ -0.332 | 0.000 → 0.293 | 0.013 → 0.020 |
| room0 | pose_rot | 0.0563 | 3.395 ‖ 3.411 | -0.407 ‖ -0.363 | -3.802 ‖ -3.774 | 0.000 → 0.291 | 0.054 → 0.018 |
| room0 | pose_rot | 0.241 | 11.641 ‖ 11.483 | -0.618 ‖ -0.486 | -12.259 ‖ -11.969 | 0.000 → 0.270 | 0.232 → 0.028 |
| room0 | pose_rot | 1.04 | 16.220 ‖ 16.173 | 4.077 ‖ 4.158 | -12.142 ‖ -12.015 | 0.000 → 0.461 | 1.000 → 0.114 |
| room0 | pose_rot | 4.44 | 20.373 ‖ 20.236 | 12.136 ‖ 12.247 | -8.237 ‖ -7.988 | 0.000 → 4.698 | 4.267 → 2.077 |
| room0 | pose_rot | 19 | 24.851 ‖ 24.636 | 18.638 ‖ 18.919 | -6.213 ‖ -5.718 | 0.000 → 1.842 | 18.261 → 17.623 |
| room0 | pose_trans | 0.0372 | 0.135 ‖ 0.143 | -0.009 ‖ 0.013 | -0.143 ‖ -0.131 | 0.035 → 0.292 | 0.002 → 0.019 |
| room0 | pose_trans | 0.159 | 1.723 ‖ 1.693 | 0.036 ‖ 0.045 | -1.688 ‖ -1.647 | 0.151 → 0.289 | 0.008 → 0.020 |
| room0 | pose_trans | 0.683 | 8.270 ‖ 8.050 | -0.010 ‖ 0.088 | -8.280 ‖ -7.962 | 0.648 → 0.247 | 0.034 → 0.028 |
| room0 | pose_trans | 2.93 | 14.610 ‖ 14.302 | 4.431 ‖ 4.452 | -10.180 ‖ -9.850 | 2.781 → 0.352 | 0.148 → 0.106 |
| room0 | pose_trans | 12.6 | 19.123 ‖ 18.908 | 11.875 ‖ 12.054 | -7.248 ‖ -6.854 | 11.962 → 6.198 | 0.632 → 1.008 |
| room0 | pose_trans | 53.8 | 22.826 ‖ 22.702 | 16.411 ‖ 16.697 | -6.415 ‖ -6.005 | 51.081 → 49.875 | 2.641 → 3.014 |
| office0 | pose_rot | 0.0132 | 0.200 ‖ 0.087 | -0.056 ‖ -0.058 | -0.256 ‖ -0.145 | 0.000 → 0.146 | 0.013 → 0.025 |
| office0 | pose_rot | 0.0563 | 2.226 ‖ 2.096 | -0.249 ‖ -0.235 | -2.476 ‖ -2.331 | 0.000 → 0.144 | 0.057 → 0.024 |
| office0 | pose_rot | 0.241 | 8.652 ‖ 8.640 | -0.714 ‖ -0.447 | -9.366 ‖ -9.087 | 0.000 → 0.143 | 0.245 → 0.031 |
| office0 | pose_rot | 1.04 | 15.635 ‖ 15.566 | 3.583 ‖ 3.668 | -12.052 ‖ -11.898 | 0.000 → 0.374 | 1.056 → 0.122 |
| office0 | pose_rot | 4.44 | 21.004 ‖ 20.812 | 13.694 ‖ 13.774 | -7.310 ‖ -7.038 | 0.000 → 4.387 | 4.510 → 1.992 |
| office0 | pose_rot | 19 | 26.069 ‖ 25.865 | 22.860 ‖ 22.628 | -3.210 ‖ -3.237 | 0.000 → 2.270 | 19.300 → 18.642 |
| office0 | pose_trans | 0.0372 | 0.077 ‖ -0.027 | -0.139 ‖ 0.015 | -0.216 ‖ 0.041 | 0.038 → 0.143 | 0.001 → 0.026 |
| office0 | pose_trans | 0.159 | 1.376 ‖ 1.329 | -0.028 ‖ -0.001 | -1.404 ‖ -1.330 | 0.161 → 0.155 | 0.006 → 0.025 |
| office0 | pose_trans | 0.683 | 7.053 ‖ 7.175 | -0.591 ‖ -0.452 | -7.644 ‖ -7.627 | 0.693 → 0.173 | 0.025 → 0.033 |
| office0 | pose_trans | 2.93 | 14.371 ‖ 14.505 | 1.185 ‖ 1.122 | -13.186 ‖ -13.383 | 2.971 → 0.478 | 0.106 → 0.117 |
| office0 | pose_trans | 12.6 | 19.990 ‖ 19.844 | 12.459 ‖ 12.779 | -7.530 ‖ -7.065 | 12.775 → 7.311 | 0.451 → 1.290 |
| office0 | pose_trans | 53.8 | 24.929 ‖ 24.921 | 21.280 ‖ 21.502 | -3.649 ‖ -3.419 | 54.550 → 54.232 | 1.884 → 2.164 |
| fr3 | pose_rot | 0.0132 | -0.083 ‖ 0.034 | -0.027 ‖ 0.031 | 0.057 ‖ -0.003 | 0.000 → 0.586 | 0.014 → 0.296 |
| fr3 | pose_rot | 0.0563 | 0.015 ‖ 0.066 | -0.035 ‖ -0.051 | -0.050 ‖ -0.117 | 0.000 → 0.587 | 0.058 → 0.296 |
| fr3 | pose_rot | 0.241 | 0.642 ‖ 0.686 | 0.140 ‖ 0.014 | -0.502 ‖ -0.672 | 0.000 → 0.598 | 0.249 → 0.299 |
| fr3 | pose_rot | 1.04 | 3.961 ‖ 3.967 | 0.235 ‖ 0.268 | -3.725 ‖ -3.699 | 0.000 → 0.786 | 1.073 → 0.376 |
| fr3 | pose_rot | 4.44 | 9.122 ‖ 8.946 | 5.502 ‖ 6.064 | -3.620 ‖ -2.882 | 0.000 → 4.593 | 4.582 → 3.249 |
| fr3 | pose_rot | 19 | 13.013 ‖ 13.071 | 11.524 ‖ 12.355 | -1.489 ‖ -0.716 | 0.000 → 3.070 | 19.609 → 19.543 |
| fr3 | pose_trans | 0.0372 | 0.038 ‖ 0.016 | 0.017 ‖ -0.001 | -0.021 ‖ -0.017 | 0.036 → 0.589 | 0.001 → 0.295 |
| fr3 | pose_trans | 0.159 | -0.009 ‖ 0.063 | 0.007 ‖ -0.006 | 0.016 ‖ -0.069 | 0.156 → 0.592 | 0.003 → 0.295 |
| fr3 | pose_trans | 0.683 | 0.796 ‖ 0.751 | -0.054 ‖ 0.005 | -0.850 ‖ -0.745 | 0.670 → 0.597 | 0.013 → 0.295 |
| fr3 | pose_trans | 2.93 | 3.647 ‖ 3.574 | -0.005 ‖ 0.256 | -3.652 ‖ -3.318 | 2.873 → 0.688 | 0.057 → 0.308 |
| fr3 | pose_trans | 12.6 | 8.453 ‖ 8.413 | 4.802 ‖ 5.549 | -3.650 ‖ -2.865 | 12.353 → 7.758 | 0.244 → 0.995 |
| fr3 | pose_trans | 53.8 | 13.185 ‖ 13.053 | 11.667 ‖ 12.380 | -1.518 ‖ -0.673 | 52.748 → 53.147 | 1.031 → 1.180 |
| fr1 | pose_rot | 0.0263 | 0.024 ‖ 0.002 | -0.028 ‖ -0.027 | -0.052 ‖ -0.029 | 0.000 → 0.885 | 0.027 → 0.711 |
| fr1 | pose_rot | 0.107 | 0.029 ‖ 0.037 | -0.022 ‖ -0.017 | -0.051 ‖ -0.054 | 0.000 → 0.888 | 0.109 → 0.712 |
| fr1 | pose_rot | 0.439 | 0.769 ‖ 0.744 | -0.027 ‖ -0.047 | -0.796 ‖ -0.791 | 0.000 → 0.887 | 0.447 → 0.713 |
| fr1 | pose_rot | 1.8 | 4.478 ‖ 4.052 | -0.239 ‖ -0.224 | -4.716 ‖ -4.275 | 0.000 → 1.190 | 1.834 → 0.841 |
| fr1 | pose_rot | 7.34 | 9.836 ‖ 9.259 | 6.022 ‖ 5.641 | -3.814 ‖ -3.618 | 0.000 → 3.232 | 7.477 → 6.332 |
| fr1 | pose_rot | 30 | 14.587 ‖ 13.848 | 11.394 ‖ 10.939 | -3.192 ‖ -2.910 | 0.000 → 1.988 | 30.559 → 30.536 |
| fr1 | pose_trans | 0.0221 | 0.006 ‖ 0.001 | -0.039 ‖ -0.034 | -0.045 ‖ -0.035 | 0.023 → 0.884 | 0.001 → 0.709 |
| fr1 | pose_trans | 0.0947 | 0.025 ‖ 0.023 | 0.007 ‖ -0.004 | -0.018 ‖ -0.027 | 0.097 → 0.887 | 0.004 → 0.715 |
| fr1 | pose_trans | 0.406 | 0.364 ‖ 0.358 | 0.061 ‖ 0.035 | -0.303 ‖ -0.323 | 0.418 → 0.891 | 0.017 → 0.723 |
| fr1 | pose_trans | 1.74 | 2.562 ‖ 2.491 | 0.256 ‖ 0.101 | -2.306 ‖ -2.390 | 1.791 → 0.926 | 0.071 → 0.754 |
| fr1 | pose_trans | 7.46 | 7.164 ‖ 6.703 | 1.012 ‖ 1.055 | -6.152 ‖ -5.648 | 7.677 → 3.588 | 0.306 → 1.423 |
| fr1 | pose_trans | 32 | 13.681 ‖ 13.325 | 10.583 ‖ 10.482 | -3.098 ‖ -2.843 | 32.929 → 33.065 | 1.310 → 1.433 |

so3 − fixed ΔPSNR is computed before rounding (it can differ by 0.001 from the difference of the two printed values).

v2 level rows may contain more than 2 repeats (densify round): the counts nS/nD/nP show n.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr1_desk/levels.json` d7a33faf7353…, `data/fr1_desk/split.json` 6fcbbbce943e…, `data/fr3_long_office_household/levels.json` 9d5cf4acdf62…, `data/fr3_long_office_household/split.json` 3742a477b9c7…, `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/per_view.csv` a351e012e96d…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/per_view.csv` ff0cd5f57794…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/per_view.csv` dfed58435edb…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/per_view.csv` a8e8c0bad03f…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

- For the `so3` clean references the ATE after optimisation is 0.296 cm (room0),
  0.146 cm (office0), 0.589 cm (fr3) and 0.888 cm
  (fr1); their input ATE is 0 in all four scenes (T5a, first column).
- `so3` − `fixed` clean validation PSNR: -6.027 dB (room0),
  -3.185 dB (office0), -1.488 dB (fr3),
  -3.157 dB (fr1). A lower `so3` clean baseline, seen on fr1 and fr3 in v2, appears on
  Replica too.
- `so3` ΔPSNR is relative to the `so3` clean references, `fixed` ΔPSNR to the `fixed` ones. The `so3 − fixed ΔPSNR`
  column reports paired differences of switching pose optimisation on for the same inputs; they are not properties of a
  method.

### 7.6 T6 — depth criterion (c) (Q3)

| scene | arm | κ | (c) onset val ‖ test | (c) vs (a) val ‖ test | (c) vs (b) val ‖ test | depth coverage clean → strongest level (val) |
|---|---|---|---|---|---|---|
| room0 | fixed | pose_rot | (0.0563, 0.241] ‖ (0.0563, 0.241] | higher ‖ higher | higher ‖ higher | 1.0000 → 1.0000 |
| room0 | fixed | pose_trans | (0.683, 2.93] ‖ (0.683, 2.93] | higher ‖ higher | higher ‖ higher | 1.0000 → 1.0000 |
| room0 | fixed | blur | not observed up to 0.0321 ‖ not observed up to 0.0321 | (c) not observed ‖ (c) not observed | (c) not observed ‖ (c) not observed | 1.0000 → 1.0000 |
| room0 | fixed | exposure | (0.105, 0.354] ‖ (0.105, 0.354] | higher ‖ higher | higher ‖ higher | 1.0000 → 1.0000 |
| room0 | so3 | pose_rot | (0.241, 4.44] ‖ (0.241, 1.04] | higher ‖ same level | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| room0 | so3 | pose_trans | (2.93, 12.6] ‖ (2.93, 12.6] | higher ‖ higher | higher ‖ higher | 1.0000 → 1.0000 |
| office0 | fixed | pose_rot | (0.0563, 0.241] ‖ (0.0563, 0.241] | higher ‖ higher | higher ‖ higher | 0.9999 → 1.0000 |
| office0 | fixed | pose_trans | (0.159, 2.93] ‖ (0.159, 2.93] | higher ‖ higher | higher ‖ higher | 0.9999 → 1.0000 |
| office0 | fixed | blur | (0.00913, 0.0321] ‖ not observed up to 0.0321 | higher ‖ (c) not observed | higher ‖ (c) not observed | 0.9999 → 0.9999 |
| office0 | fixed | exposure | (0.105, 0.354] ‖ (0.105, 0.354] | higher ‖ higher | higher ‖ higher | 0.9999 → 1.0000 |
| office0 | so3 | pose_rot | (0.241, 1.04] ‖ (0.241, 1.04] | same level ‖ same level | brackets the crossing ‖ brackets the crossing | 0.9999 → 1.0000 |
| office0 | so3 | pose_trans | (0.683, 2.93] ‖ (0.683, 2.93] | same level ‖ same level | brackets the crossing ‖ brackets the crossing | 0.9999 → 1.0000 |
| fr3 | fixed | pose_rot | (0.241, 1.04] ‖ (0.241, 1.04] | higher ‖ higher | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr3 | fixed | pose_trans | (0.683, 2.93] ‖ (0.683, 2.93] | higher ‖ higher | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr3 | fixed | blur | not observed up to 0.0321 ‖ not observed up to 0.0321 | (c) not observed ‖ (c) not observed | (c) not observed ‖ (c) not observed | 1.0000 → 1.0000 |
| fr3 | fixed | exposure | (0.354, 1.19] ‖ (0.354, 1.19] | higher ‖ higher | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr3 | so3 | pose_rot | (1.04, 4.44] ‖ (1.04, 4.44] | higher ‖ same level | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr3 | so3 | pose_trans | (2.93, 12.6] ‖ (2.93, 12.6] | same level ‖ same level | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr1 | fixed | pose_rot | (0.107, 0.439] ‖ (0.107, 0.439] | higher ‖ higher | lower ‖ lower | 1.0000 → 1.0000 |
| fr1 | fixed | pose_trans | (0.406, 1.74] ‖ (0.406, 1.74] | higher ‖ higher | brackets the crossing ‖ brackets the crossing | 1.0000 → 1.0000 |
| fr1 | fixed | blur | not observed up to 0.032 ‖ not observed up to 0.032 | (c) not observed ‖ (c) not observed | (c) not observed ‖ (c) not observed | 1.0000 → 1.0000 |
| fr1 | fixed | exposure | (0.129, 1.27] ‖ (0.129, 1.27] | higher ‖ higher | brackets the crossing ‖ brackets the crossing | 1.0000 → 0.9999 |
| fr1 | so3 | pose_rot | (0.439, 1.8] ‖ (0.107, 1.8] | lower ‖ lower | lower ‖ lower | 1.0000 → 1.0000 |
| fr1 | so3 | pose_trans | (1.74, 7.46] ‖ (1.74, 7.46] | same level ‖ lower | lower ‖ brackets the crossing | 1.0000 → 1.0000 |

Blur levels are exposure times on a nominal 30 Hz time base (an assumption: Replica has no time stamps, plan §4.3); fr3/fr1 use real time stamps.
Replica: the s06 report tables listed in Section 9. v2 source files (WP2 v2 va workspace, read-only; sha256 prefixes, full values in `refine-logs/s06_v2_sources.sha256`): `data/fr1_desk/split.json` 6fcbbbce943e…, `data/fr3_long_office_household/split.json` 3742a477b9c7…, `outputs/fr1/report_test/levels.csv` 0b4a60a5844c…, `outputs/fr1/report_test/onset_collapse.csv` 48604cc34a77…, `outputs/fr1/report_test/scores_test.json` 54933787309c…, `outputs/fr1/report_test/trajectory.csv` e2dd27fca3ad…, `outputs/fr1/report_val_frozen/levels.csv` 3f8f53122398…, `outputs/fr1/report_val_frozen/onset_collapse.csv` a70d48dbf783…, `outputs/fr1/report_val_frozen/per_view.csv` ff0cd5f57794…, `outputs/fr1/report_val_frozen/scores_val.json` 25e061f859ac…, `outputs/fr1/report_val_frozen/trajectory.csv` e2dd27fca3ad…, `outputs/fr3/report_test/levels.csv` fd1457898068…, `outputs/fr3/report_test/onset_collapse.csv` b620fb34c076…, `outputs/fr3/report_test/scores_test.json` e29048613aa5…, `outputs/fr3/report_test/trajectory.csv` 048a4c4ae65e…, `outputs/fr3/report_val_frozen/levels.csv` d4e6cf973d97…, `outputs/fr3/report_val_frozen/onset_collapse.csv` 7614752d2c68…, `outputs/fr3/report_val_frozen/per_view.csv` a8e8c0bad03f…, `outputs/fr3/report_val_frozen/scores_val.json` 16d67d72418a…, `outputs/fr3/report_val_frozen/trajectory.csv` 048a4c4ae65e…
Replica and TUM differ at the same time in: synthetic rendering vs real Kinect capture; scene content; camera trajectory; resolution 1200×680 vs 640×480; 150 vs 186 (fr3) / 215 (fr1) training frames; JPEG vs PNG source images; rendered ground-truth depth vs Kinect depth; nominal 30 Hz time base (assumed) vs real time stamps. A difference between the columns is not attributed to any single one of these.

- On Replica, for the `fixed` arm, the depth onset (c) lies at a higher level than the (a) onset and above the (b)
  crossing for every kind where (c) is observed; for blur (c) is observed only on office0 validation.
- On fr3 the `fixed` (c) interval brackets the (b) crossing for `pose_rot`, `pose_trans` and `exposure`; on fr1 it
  brackets it for `pose_trans` and `exposure` and lies below it for `pose_rot`.
- Replica depth is the rendered depth of the mesh (not a sensor), so (c) measures agreement with the rendered geometry.
  The mean depth coverage is close to 1 for all four scenes at the clean and the strongest level (T6, last column).

## 8. Limitations and inferences not made

- The data route differs from the frozen plan: instead of va's own download of the archive, the sources were extracted from
  tool's copy (same archive sha256, `unzip -t` without error) and relayed to va with sha256 checks, and va re-prepared them
  (O8/O9). This was a post-freeze, pre-training plan revision (plan §17, revision V1, recorded in O13); the user
  accepted it retrospectively on 2026-12-07 (decision O15). It changes no level, run, threshold or score.
- Replica and TUM differ at the same time in synthetic rendering vs real capture, scene content, trajectory, resolution
  (1200×680 vs 640×480), training frames (150 vs 186 / 215), JPEG vs PNG source images, depth source (rendered vs
  Kinect) and time base. The tables say whether an effect appears on Replica; they do not attribute any difference to
  one of these.
- Blur levels in seconds rely on the nominal 30 Hz time base (assumption, plan §4.3); the blur displacement in px is
  given as a derived auxiliary axis.
- Two repeats per level (k = 0, 1), one sampling of each condition, no densify round in the coarse protocol of these
  sections: onset intervals have the resolution of the coarse grid (fr3's factor per kind); counts and min–max only, no
  confidence intervals, no significance tests, no ranking of kinds (different units). A fine round on small levels by a
  fixed rule followed later (plan revision V2, decision O16; Section 11).
- The Replica "clean" images are JPEG renderings (lossy); the clean references include the compression artefacts.
- Results hold for every 10th frame (200 frames, 150 training frames) of these two scenes.
- (a) for the pose kinds marks a detectable change (O15); the image-quality loss is read from (b), ΔSSIM and ΔPSNR.
- `so3 − fixed` comparisons are paired differences of switching pose optimisation on for the same inputs; no mechanism
  is inferred.
- The room0 `so3` unaligned cell of (a) cannot mark a degraded run (q_min = 0.000,
  Section 3); the primary score of the pose kinds is the aligned score.
- v2 level rows can hold more than 2 repeats (v2 densify round); the counts in T2 and T4 show n.

## 9. Files

| file | sha256 |
|---|---|
| `outputs/calibration/calibration.json` | `a44663905f00706c…` |
| `outputs/calibration/calibration.lock.json` | `da9669d83ba44e04…` |
| `outputs/rules.json` | `7d3717b84ddf07d6…` |
| `outputs/val_frozen.json` | `fb9c27b1011dd326…` |
| `outputs/manifest.lock.json` | `fafdaa2cc90f5b5f…` |
| `outputs/manifest/runs.csv` | `947aa2ce3a8d51fa…` |
| `outputs/manifest/runs.json` | `3651a676b2c63cc4…` |
| `outputs/test_opened.json` | `2e0c26eda8fbda82…` |
| `outputs/decisions.jsonl` | `6d27fc3bc017282b…` |
| `outputs/queue/runlist_s05.json` | `8f32b93104810749…` |
| `outputs/room0/report_val_frozen/summary.md` | `cc692cc33cad0fa1…` |
| `outputs/room0/report_val_frozen/onset_collapse.md` | `d5f1a36cc1d05a24…` |
| `outputs/room0/report_val_frozen/onset_collapse.csv` | `83ca55378e092600…` |
| `outputs/room0/report_val_frozen/levels.csv` | `89ad18fc3d8c36cf…` |
| `outputs/room0/report_val_frozen/per_view.csv` | `4273c4c3f33f9c54…` |
| `outputs/room0/report_val_frozen/trajectory.csv` | `11ba6fa3c63831ae…` |
| `outputs/room0/report_test/summary.md` | `bc74ef69258b0cbd…` |
| `outputs/room0/report_test/onset_collapse.md` | `5a1beea1f66a0aa2…` |
| `outputs/room0/report_test/onset_collapse.csv` | `98bb9bf2e05a4266…` |
| `outputs/room0/report_test/levels.csv` | `bfe0e78efde1593d…` |
| `outputs/room0/report_test/per_view.csv` | `de3634eeeb628f6e…` |
| `outputs/room0/report_test/trajectory.csv` | `11ba6fa3c63831ae…` |
| `outputs/office0/report_val_frozen/summary.md` | `ee0dcee9b6b7df37…` |
| `outputs/office0/report_val_frozen/onset_collapse.md` | `64d5da44f30c6489…` |
| `outputs/office0/report_val_frozen/onset_collapse.csv` | `f818e0830aa84e52…` |
| `outputs/office0/report_val_frozen/levels.csv` | `a13bc2c5478148e4…` |
| `outputs/office0/report_val_frozen/per_view.csv` | `e0f5c454202966bb…` |
| `outputs/office0/report_val_frozen/trajectory.csv` | `730fe12bafa92d26…` |
| `outputs/office0/report_test/summary.md` | `835b348061889e32…` |
| `outputs/office0/report_test/onset_collapse.md` | `9b3c7d67d01ffeca…` |
| `outputs/office0/report_test/onset_collapse.csv` | `201622e85bf9200f…` |
| `outputs/office0/report_test/levels.csv` | `021d1ecc8d059611…` |
| `outputs/office0/report_test/per_view.csv` | `e2f78ccb387e8d45…` |
| `outputs/office0/report_test/trajectory.csv` | `730fe12bafa92d26…` |
| `data/room0/split.json` | `cd35c39d2b7598c8…` |
| `data/room0/views.json` | `826bdb191e94fa54…` |
| `data/room0/split.lock.json` | `6320f3aecfd4e9ce…` |
| `data/room0/prepare.json` | `be52714d63c62ccd…` |
| `data/room0/norm.json` | `119289bfd312cb25…` |
| `data/room0/levels.json` | `801010069a190d60…` |
| `data/room0/levels.lock.json` | `901d72b6dbf8ba96…` |
| `data/office0/split.json` | `2b50734de6fdb0ec…` |
| `data/office0/views.json` | `e7d6ad9bab48ed04…` |
| `data/office0/split.lock.json` | `024b06c56d3d492f…` |
| `data/office0/prepare.json` | `2ba5ec769695581e…` |
| `data/office0/norm.json` | `7e6e9f824ccfd561…` |
| `data/office0/levels.json` | `348f887f7ef6309e…` |
| `data/office0/levels.lock.json` | `dc4c202dee8519bb…` |

- Frozen validation tables: `outputs/<scene>/report_val_frozen/` (identical tables in `report_val/`; `scores_val.json`
  differs only by the `val_frozen_sha256` key, which is empty in the frozen copy written before `val_frozen.json`).
- Test tables: `outputs/<scene>/report_test/`; opened test metrics: `outputs/test_opened/`.
- `failures.csv`: none written (no failures).
- Checks: `logs/env/s05_post_checks.json`, `logs/data/s06_test_checks.json`; local `refine-logs/RESULTS_CHECK.json`
  (number trace, independent rescoring, negative controls in `refine-logs/RESULTS_CHECK_negative.json`).

## 10. Figures

**Criterion curves** ([fig_curve_room0_val_fixed.png](figures/fig_curve_room0_val_fixed.png), [fig_curve_room0_val_so3.png](figures/fig_curve_room0_val_so3.png), [fig_curve_room0_test_fixed.png](figures/fig_curve_room0_test_fixed.png), [fig_curve_room0_test_so3.png](figures/fig_curve_room0_test_so3.png), [fig_curve_office0_val_fixed.png](figures/fig_curve_office0_val_fixed.png), [fig_curve_office0_val_so3.png](figures/fig_curve_office0_val_so3.png), [fig_curve_office0_test_fixed.png](figures/fig_curve_office0_test_fixed.png), [fig_curve_office0_test_so3.png](figures/fig_curve_office0_test_so3.png)). Rows = kinds, columns = (a) SSIM view retention q, (b) PSNR loss ΔPSNR, (c) depth view retention qd, against the realized strength (log axis; one marker per repeat, n = 2 per level; per split 48 / 24 repeats for room0 fixed / so3 and 48 / 24 for office0). Diamonds: the 5 clean references, leave-one-out against the other 4. Dashed lines: validation q_min (room0 0.56 / 0.32, office0 0.64 / 0.6 for fixed / so3) and qd_min (room0 0.52 / 0.68, office0 0.48 / 0.64), used unchanged on test; 1 dB line and its interpolated crossing in (b). The top axis of (b) gives the derived auxiliary axis (level means of d̄ for the pose kinds, mean blur displacement for blur, px). Blur: nominal 30 Hz time base (assumption).

**Verdict maps** ([fig_scores_room0_val.png](figures/fig_scores_room0_val.png), [fig_scores_room0_test.png](figures/fig_scores_room0_test.png), [fig_scores_office0_val.png](figures/fig_scores_office0_val.png), [fig_scores_office0_test.png](figures/fig_scores_office0_test.png)). One cell per (arm, kind, level), 36 cells per scene and split: colour = (a) verdict of the 2 repeats (hatched = reproducibly poor), text = level and nS/nD/nP; outlines mark ℓ_S (dashed), ℓ_D (solid) and the collapse ℓ_P (dotted), primary (aligned) score. Blur: nominal 30 Hz time base (assumption).

**`so3` trajectories** ([fig_trajectory_room0.png](figures/fig_trajectory_room0.png), [fig_trajectory_office0.png](figures/fig_trajectory_office0.png)). ATE and RPE (translation, rotation) of the input poses (open) and of the SO3xR3-optimised poses (filled) per `so3` run, log axis; values below 0.0001 are drawn at 0.0001. The clean references have input ATE 0 and an ATE after optimisation of 0.296 cm (room0) and 0.146 cm (office0), mean of 5.

**Replica vs TUM** ([fig_vs_tum_fixed_val.png](figures/fig_vs_tum_fixed_val.png), [fig_vs_tum_fixed_test.png](figures/fig_vs_tum_fixed_test.png), [fig_vs_tum_so3_val.png](figures/fig_vs_tum_so3_val.png), [fig_vs_tum_so3_test.png](figures/fig_vs_tum_so3_test.png)). ΔPSNR per level (level mean of the realized strength on x, symlog y) for Replica room0, office0 and TUM fr3 on the same levels, fr3 also with the levels that v2 added in its densify round where it has them (named in the panel title) (left), and fr1 on its own levels (right); marker = (a) verdict. The v2 numbers come from the WP2 v2 report tables (16 v2 files, sha256 printed under each figure and listed in `refine-logs/s06_v2_sources.sha256`); v2 level rows may hold more than 2 repeats. Blur: nominal 30 Hz time base on Replica (assumption). Replica and TUM differ in many ways at the same time (Section 8); no difference is attributed to one of them.

**Validation renders** ([fig_renders_room0_val_fixed_pose_rot.png](figures/fig_renders_room0_val_fixed_pose_rot.png), [fig_renders_room0_val_fixed_pose_trans.png](figures/fig_renders_room0_val_fixed_pose_trans.png), [fig_renders_room0_val_fixed_blur.png](figures/fig_renders_room0_val_fixed_blur.png), [fig_renders_room0_val_fixed_exposure.png](figures/fig_renders_room0_val_fixed_exposure.png), [fig_renders_room0_val_so3_pose_rot.png](figures/fig_renders_room0_val_so3_pose_rot.png), [fig_renders_room0_val_so3_pose_trans.png](figures/fig_renders_room0_val_so3_pose_trans.png), [fig_renders_office0_val_fixed_pose_rot.png](figures/fig_renders_office0_val_fixed_pose_rot.png), [fig_renders_office0_val_fixed_pose_trans.png](figures/fig_renders_office0_val_fixed_pose_trans.png), [fig_renders_office0_val_fixed_blur.png](figures/fig_renders_office0_val_fixed_blur.png), [fig_renders_office0_val_fixed_exposure.png](figures/fig_renders_office0_val_fixed_exposure.png), [fig_renders_office0_val_so3_pose_rot.png](figures/fig_renders_office0_val_so3_pose_rot.png), [fig_renders_office0_val_so3_pose_trans.png](figures/fig_renders_office0_val_so3_pose_trans.png); 12 figures, 37 runs). Representative views V-near / V-mid / V-far: GT, the clean reference (k0), the last stable, first degraded and collapse levels of the validation (a) verdict, and the strongest level (DECISIONS S07-1); RGB rows and |depth error| rows (0–0.5 m, GT depth 0–5 m). Test renders stay in `sealed/` and are not shown. Blur: nominal 30 Hz time base (assumption).

## 11. Fine round (plan revision V2)

This section was added after the sections above and changes none of them: every coarse table, verdict and number above stays
as it was, and the tables here are new tables next to them. Plan: `refine-logs/EXPERIMENT_PLAN_V2.md` (plan revision V2;
DECISIONS O16, O17). **Blur levels are exposure times on a nominal 30 Hz time base: this is an assumption (Replica has no
time stamps, plan §4.3).**

### 11.1 Timing and basis

- The round was decided by the user on 2026-12-07, after the coarse validation and test results above had been
  seen (coarse test opened 2026-12-06 18:21:07 CET). Reason recorded in plan revision V2 §1: on the coarse grid most
  `fixed` onsets of (a) were at or below the smallest level (Section 4).
- The new levels follow a fixed rule written before any new run (plan revision V2 §3.2): two half-steps below the
  smallest coarse level and the geometric midpoints up to the upper coarse endpoint of the interval containing the
  larger validation (b) crossing; the same levels for both scenes; `fixed` arm only; two repeats per level (k = 0, 1) as before.
- Calibration and q_low are reused unchanged (`calibration.json` a44663905f00…, `val_frozen.json`): the new runs are
  only scored with them. Onset, collapse, (b) and (c) are recomputed with the same rules on the merged grid (coarse +
  new levels) and written to new folders `report_val_v2/` and `report_test_v2/`.
- Stop reason of the merged tables: "V2 fine round by a fixed rule (O16); no further levels". The statement "no densify
  round" in Section 8 describes the sections above.
- **The test split was opened before this round's levels were chosen.** The test columns of this section are secondary;
  validation is primary.

### 11.2 New levels

| κ | unit | coarse levels (fr3, Sections 4–5) | new levels (V2) | merged grid |
|---|---|---|---|---|
| pose_rot | ° | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19 | 0.00308, 0.00638, 0.0273 | 0.00308, 0.00638, 0.0132, 0.0273, 0.0563, 0.241, 1.04, 4.44, 19 |
| pose_trans | cm | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | 0.00868, 0.018, 0.0769 | 0.00868, 0.018, 0.0372, 0.0769, 0.159, 0.683, 2.93, 12.6, 53.8 |
| blur | s | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | 0.000741, 0.00101, 0.0019, 0.00355, 0.00666 | 0.000741, 0.00101, 0.00139, 0.0019, 0.00259, 0.00355, 0.00486, 0.00666, 0.00913, 0.0171, 0.0321 |
| exposure | EV | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4 | 0.00276, 0.00507, 0.017, 0.0572 | 0.00276, 0.00507, 0.0093, 0.017, 0.0312, 0.0572, 0.105, 0.354, 1.19, 4 |

### 11.3 Run set, control runs and locks

60 fine runs (15 new levels × two repeats × two scenes) and 2
clean control runs, 62 in all; 62 finished ok, 62 of them at the first
attempt, 0 failed.

| scene | fine runs planned | final ok | ok at attempt 1 | failures | control runs ok / planned |
|---|---|---|---|---|---|
| room0 | 30 | 30 | 30 | 0 | 1 / 1 |
| office0 | 30 | 30 | 30 | 0 | 1 / 1 |
| total | 60 | 60 | 60 | 0 | 2 / 2 |

The control runs repeat `<scene>_clean_k0_fixed` with the same input and settings before the fine runs (plan revision V2
§4.3: |ΔPSNR| ≤ max(0.1 dB, range of the five clean references), |ΔSSIM| ≤ max(0.0005, range); validation, primary
score). The control runs are not scored in any table of this section.

| scene | control run | reference run | val PSNR control (dB) | val PSNR reference (dB) | ΔPSNR (dB) | PSNR tolerance (dB) | val SSIM control | val SSIM reference | ΔSSIM | SSIM tolerance | gate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| room0 | `room0_clean_k0_fixed__ctl_v2` | `room0_clean_k0_fixed` | 38.661 | 38.667 | -0.006 | 0.100 | 0.9753 | 0.9754 | -0.000043 | 0.0005 | ok |
| office0 | `office0_clean_k0_fixed__ctl_v2` | `office0_clean_k0_fixed` | 44.826 | 44.783 | +0.043 | 0.199 | 0.9876 | 0.9876 | +0.000049 | 0.0005 | ok |

Order of the records (plan revision V2 §6): control gate, validation tables frozen, lock, test opened. The sealed-store
scan before the lock found 0 findings; 62 test metric copies were extracted
after the opening, each with the sha256 of the lock.

| file | sha256 | time (CET) |
|---|---|---|
| `outputs/ctl_check_v2.json` | `a05154240b23cb10afe349a273b425ce576d46fbaee2bb64399c1928add8d4fc` | 2026-12-07 14:33:57 |
| `outputs/val_frozen_v2.json` | `26f5d6f1bf15342cd6ea61ead9921520c2c2d0e42927e857933dc1a214f5f982` | 2026-12-07 21:29:39 |
| `outputs/manifest_v2.lock.json` | `78ccbdc4c78b05d91c24ec5f5488e63c71491075cd8996e6252eb325dc93acef` | 2026-12-07 21:29:45 |
| `outputs/test_opened_v2.json` | `d1c8aa2112a0f343bf5d97b53907a5bf64f20a3dfd03cc1fe1b02252e431b483` | 2026-12-07 21:29:47 |

### 11.4 Onset, collapse, PSNR tolerance and depth: coarse grid → merged grid

Cells as in Section 4 (val ‖ test there; here one scene and one split per table): the left value is the coarse cell of Section 4, the
right value the merged-grid cell. Collapse uses adjacency on the merged grid: a merged collapse level is the result of
the same rule on a finer grid, not a refinement of the coarse value (for example, a new level between two coarse poor
levels that is not poor makes them non-adjacent). The `so3` rows of the merged tables are identical to the coarse rows
(no new `so3` runs) and are not repeated.

#### 11.4.1 room0, validation (primary)

| κ | score | (a) onset coarse → merged | (a) collapse coarse → merged | (b) PSNR −1 dB coarse → merged | (c) depth onset coarse → merged |
|---|---|---|---|---|---|
| pose_rot | aligned | ≤ 0.0132 → (0.00308, 0.00638] | 0.0132 → 0.0132 | 0.0169 (ℓ_tol 0.0132) → 0.0215 (ℓ_tol 0.0132) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_rot | unaligned | ≤ 0.0132 → (0.00308, 0.00638] | 0.0132 → 0.0132 | 0.0169 (ℓ_tol 0.0132) → 0.0215 (ℓ_tol 0.0132) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_trans | aligned | ≤ 0.0372 → (0.018, 0.0372] | 0.159 → 0.0769 | 0.0785 (ℓ_tol 0.0372) → 0.0977 (ℓ_tol 0.0769) | (0.683, 2.93] → (0.683, 2.93] |
| pose_trans | unaligned | ≤ 0.159 · mixed 0.0372 → (0.018, 0.0769] · mixed 0.0372 | 0.159 → 0.0769 | 0.1 (ℓ_tol 0.0372) → 0.115 (ℓ_tol 0.0769) | (0.683, 2.93] → (0.683, 2.93] |
| blur | aligned | ≤ 0.00139 → (0.00101, 0.00139] | 0.00259 → 0.0019 | 0.00649 (ℓ_tol 0.00486) → 0.00689 (ℓ_tol 0.00666) | not observed up to 0.0321 → not observed up to 0.0321 |
| exposure | aligned | ≤ 0.0312 · mixed 0.0093 → (0.00507, 0.017] · mixed 0.0093 | 0.0312 → 0.0312 | 0.037 (ℓ_tol 0.0312) → 0.0432 (ℓ_tol 0.0312) | (0.105, 0.354] → (0.105, 0.354] |

#### 11.4.2 office0, validation (primary)

| κ | score | (a) onset coarse → merged | (a) collapse coarse → merged | (b) PSNR −1 dB coarse → merged | (c) depth onset coarse → merged |
|---|---|---|---|---|---|
| pose_rot | aligned | ≤ 0.0132 → (0.00638, 0.0132] | 0.0132 → 0.0132 | 0.0238 (ℓ_tol 0.0132) → 0.0316 (ℓ_tol 0.0273) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_rot | unaligned | ≤ 0.0132 → (0.00638, 0.0132] | 0.0132 → 0.0132 | 0.0238 (ℓ_tol 0.0132) → 0.0317 (ℓ_tol 0.0273) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_trans | aligned | ≤ 0.159 · mixed 0.0372 → (0.018, 0.0769] · mixed 0.0372 | 0.159 → 0.0769 | 0.106 (ℓ_tol 0.0372) → 0.12 (ℓ_tol 0.0769) | (0.159, 2.93] → (0.159, 2.93] |
| pose_trans | unaligned | ≤ 0.159 · mixed 0.0372 → (0.018, 0.0769] · mixed 0.0372 | 0.159 → 0.0769 | 0.112 (ℓ_tol 0.0372) → 0.124 (ℓ_tol 0.0769) | (0.159, 2.93] → (0.159, 2.93] |
| blur | aligned | ≤ 0.00259 · mixed 0.00139 → (0.00101, 0.00259] · mixed 0.00139, 0.0019 | 0.00486 → 0.00355 | 0.00808 (ℓ_tol 0.00486) → 0.00826 (ℓ_tol 0.00666) | (0.00913, 0.0321] → (0.00913, 0.0321] |
| exposure | aligned | (0.0093, 0.0312] → (0.0093, 0.017] | 0.0312 → 0.0312 | 0.0354 (ℓ_tol 0.0312) → 0.0377 (ℓ_tol 0.0312) | (0.105, 0.354] → (0.105, 0.354] |

#### 11.4.3 room0, test (secondary; test opened before this round's levels were chosen)

| κ | score | (a) onset coarse → merged | (a) collapse coarse → merged | (b) PSNR −1 dB coarse → merged | (c) depth onset coarse → merged |
|---|---|---|---|---|---|
| pose_rot | aligned | ≤ 0.0132 → (0.00308, 0.00638] | 0.0132 → 0.0132 | 0.0168 (ℓ_tol 0.0132) → 0.0212 (ℓ_tol 0.0132) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_rot | unaligned | ≤ 0.0132 → (0.00308, 0.00638] | 0.0132 → 0.0132 | 0.0168 (ℓ_tol 0.0132) → 0.0212 (ℓ_tol 0.0132) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_trans | aligned | ≤ 0.0372 → (0.018, 0.0372] | 0.159 → 0.0769 | 0.0795 (ℓ_tol 0.0372) → 0.0998 (ℓ_tol 0.0769) | (0.683, 2.93] → (0.683, 2.93] |
| pose_trans | unaligned | ≤ 0.0372 → (0.018, 0.0372] | 0.159 → 0.0769 | 0.0989 (ℓ_tol 0.0372) → 0.115 (ℓ_tol 0.0769) | (0.683, 2.93] → (0.683, 2.93] |
| blur | aligned | ≤ 0.00139 → (0.00101, 0.00139] | 0.00259 → 0.00259 | 0.00641 (ℓ_tol 0.00486) → 0.00685 (ℓ_tol 0.00666) | not observed up to 0.0321 → not observed up to 0.0321 |
| exposure | aligned | (0.0093, 0.0312] → (0.0093, 0.017] | 0.0312 → 0.0312 | 0.0356 (ℓ_tol 0.0312) → 0.0404 (ℓ_tol 0.0312) | (0.105, 0.354] → (0.105, 0.354] |

#### 11.4.4 office0, test (secondary; test opened before this round's levels were chosen)

| κ | score | (a) onset coarse → merged | (a) collapse coarse → merged | (b) PSNR −1 dB coarse → merged | (c) depth onset coarse → merged |
|---|---|---|---|---|---|
| pose_rot | aligned | ≤ 0.0132 → (0.00308, 0.0132] · mixed 0.00638 | 0.0563 → 0.0273 | 0.0259 (ℓ_tol 0.0132) → 0.0348 (ℓ_tol 0.0273) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_rot | unaligned | ≤ 0.0132 → (0.00308, 0.0132] · mixed 0.00638 | 0.0563 → 0.0273 | 0.0259 (ℓ_tol 0.0132) → 0.0348 (ℓ_tol 0.0273) | (0.0563, 0.241] → (0.0563, 0.241] |
| pose_trans | aligned | ≤ 0.0372 → (0.018, 0.0372] | 0.159 → 0.0769 | 0.114 (ℓ_tol 0.0372) → 0.126 (ℓ_tol 0.0769) | (0.159, 2.93] → (0.159, 2.93] |
| pose_trans | unaligned | ≤ 0.0372 → (0.018, 0.0372] | 0.159 → 0.0769 | 0.119 (ℓ_tol 0.0372) → 0.13 (ℓ_tol 0.0769) | (0.159, 2.93] → (0.159, 2.93] |
| blur | aligned | ≤ 0.00259 · mixed 0.00139 → (0.00101, 0.00259] · mixed 0.00139, 0.0019 | 0.00486 → 0.00355 | 0.00931 (ℓ_tol 0.00913) → 0.00931 (ℓ_tol 0.00913) | not observed up to 0.0321 → not observed up to 0.0321 |
| exposure | aligned | (0.0093, 0.0312] → (0.0093, 0.0312] · mixed 0.017 | 0.0312 → 0.0312 | 0.0396 (ℓ_tol 0.0312) → 0.0442 (ℓ_tol 0.0312) | (0.105, 0.354] → (0.105, 0.354] |

#### 11.4.5 Descriptive statements

Each statement below is checked on the tables:

- On validation, every `fixed` cell of both scenes has an onset interval on the merged grid; no cell keeps an onset at or
  below the smallest tested level.
- In every `fixed` cell of both scenes and both splits, the merged collapse level is at or below the coarse collapse
  level (same rule on a different grid, see above), and the (c) depth onset equals the coarse one.

### 11.5 Per-level results at the new levels (primary score)

Only the new levels; the coarse levels are in Section 5 (their merged-grid rows are the same runs and values). Columns as in
Section 5, units as in the new-levels table above. Validation is primary, test secondary; two repeats per level, one
sampling. The auxiliary axis (px, derived) is not a column of `levels.csv`: it is the mean over the two repeats of
`pert_stats.components.<κ>.d_bar_px_all_train` (pose kinds) or `pert_stats.components.blur.mean_blur_px_mean_over_frames`
(blur) in `outputs/<scene>/runs/<run>/a<attempt>/run_meta.json`; exposure has none.

#### 11.5.1 room0

| κ | new level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |
|---|---|---|---|---|---|---|---|---|
| pose_rot | 0.00308 | 0.00291–0.00301 | 0.0301 | 2/0/0 stable | 2/0/0 stable | 0.0001 | 0.064 ‖ 0.040 | stable ‖ stable |
| pose_rot | 0.00638 | 0.00604–0.00623 | 0.0624 | 0/2/0 degraded | 0/2/0 degraded | 0.0003 | 0.122 ‖ 0.130 | stable ‖ stable |
| pose_rot | 0.0273 | 0.0258–0.0266 | 0.267 | 0/2/2 degraded | 0/2/2 degraded | 0.0040 | 1.217 ‖ 1.242 | stable ‖ stable |
| pose_trans | 0.00868 | 0.0082–0.00841 | 0.0152 | 2/0/0 stable | 2/0/0 stable | -0.0000 | 0.001 ‖ 0.003 | stable ‖ stable |
| pose_trans | 0.018 | 0.017–0.0174 | 0.0315 | 2/0/0 stable | 2/0/0 stable | 0.0000 | 0.024 ‖ 0.034 | stable ‖ stable |
| pose_trans | 0.0769 | 0.0727–0.0745 | 0.135 | 0/2/2 degraded | 0/2/2 degraded | 0.0015 | 0.539 ‖ 0.501 | stable ‖ stable |
| blur | 0.000741 | 0.000741–0.000741 | 0.103 | 2/0/0 stable | 2/0/0 stable | 0.0001 | -0.010 ‖ 0.014 | stable ‖ stable |
| blur | 0.00101 | 0.00101–0.00101 | 0.14 | 2/0/0 stable | 2/0/0 stable | 0.0001 | 0.007 ‖ 0.026 | stable ‖ mixed |
| blur | 0.0019 | 0.0019–0.0019 | 0.264 | 0/2/2 degraded | 0/2/0 degraded | 0.0005 | 0.089 ‖ 0.079 | stable ‖ stable |
| blur | 0.00355 | 0.00355–0.00355 | 0.494 | 0/2/2 degraded | 0/2/2 degraded | 0.0016 | 0.301 ‖ 0.304 | stable ‖ stable |
| blur | 0.00666 | 0.00666–0.00666 | 0.926 | 0/2/2 degraded | 0/2/2 degraded | 0.0044 | 0.936 ‖ 0.943 | stable ‖ stable |
| exposure | 0.00276 | 0.00227–0.00269 | — | 2/0/0 stable | 2/0/0 stable | -0.0000 | -0.004 ‖ 0.012 | stable ‖ stable |
| exposure | 0.00507 | 0.00418–0.00494 | — | 2/0/0 stable | 2/0/0 stable | 0.0000 | 0.008 ‖ 0.036 | stable ‖ stable |
| exposure | 0.017 | 0.014–0.0166 | — | 0/2/1 degraded | 0/2/1 degraded | 0.0003 | 0.232 ‖ 0.278 | stable ‖ stable |
| exposure | 0.0572 | 0.0471–0.0558 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0016 | 1.201 ‖ 1.285 | stable ‖ stable |

#### 11.5.2 office0

| κ | new level | measured ℓ̂ (min–max) | aux. axis px (derived) | (a) val nS/nD/nP | (a) test nS/nD/nP | ΔSSIM val | ΔPSNR (dB) val ‖ test | (c) val ‖ test |
|---|---|---|---|---|---|---|---|---|
| pose_rot | 0.00308 | 0.00309–0.00316 | 0.0311 | 2/0/0 stable | 2/0/0 stable | 0.0000 | -0.005 ‖ -0.144 | stable ‖ stable |
| pose_rot | 0.00638 | 0.00641–0.00655 | 0.0644 | 2/0/0 stable | 1/1/0 mixed | 0.0001 | 0.060 ‖ 0.065 | stable ‖ stable |
| pose_rot | 0.0273 | 0.0274–0.028 | 0.275 | 0/2/2 degraded | 0/2/2 degraded | 0.0011 | 0.726 ‖ 0.502 | stable ‖ stable |
| pose_trans | 0.00868 | 0.0088–0.00885 | 0.0214 | 2/0/0 stable | 2/0/0 stable | 0.0000 | -0.048 ‖ -0.139 | stable ‖ stable |
| pose_trans | 0.018 | 0.0182–0.0184 | 0.0443 | 2/0/0 stable | 2/0/0 stable | 0.0000 | -0.023 ‖ -0.125 | stable ‖ stable |
| pose_trans | 0.0769 | 0.0779–0.0784 | 0.189 | 0/2/2 degraded | 0/2/2 degraded | 0.0005 | 0.470 ‖ 0.374 | stable ‖ stable |
| blur | 0.000741 | 0.000741–0.000741 | 0.144 | 2/0/0 stable | 2/0/0 stable | 0.0000 | -0.030 ‖ -0.136 | stable ‖ stable |
| blur | 0.00101 | 0.00101–0.00101 | 0.196 | 2/0/0 stable | 2/0/0 stable | 0.0001 | -0.026 ‖ -0.164 | stable ‖ stable |
| blur | 0.0019 | 0.0019–0.0019 | 0.368 | 1/1/0 mixed | 1/1/0 mixed | 0.0002 | 0.055 ‖ -0.090 | stable ‖ stable |
| blur | 0.00355 | 0.00355–0.00355 | 0.687 | 0/2/2 degraded | 0/2/2 degraded | 0.0005 | 0.237 ‖ 0.164 | stable ‖ stable |
| blur | 0.00666 | 0.00666–0.00666 | 1.29 | 0/2/2 degraded | 0/2/2 degraded | 0.0015 | 0.711 ‖ 0.534 | stable ‖ stable |
| exposure | 0.00276 | 0.00271–0.00275 | — | 2/0/0 stable | 2/0/0 stable | -0.0000 | -0.070 ‖ -0.151 | stable ‖ stable |
| exposure | 0.00507 | 0.00498–0.00505 | — | 2/0/0 stable | 2/0/0 stable | -0.0000 | -0.057 ‖ -0.144 | stable ‖ stable |
| exposure | 0.017 | 0.0167–0.0169 | — | 0/2/0 degraded | 1/1/0 mixed | 0.0002 | 0.280 ‖ 0.130 | stable ‖ stable |
| exposure | 0.0572 | 0.0562–0.057 | — | 0/2/2 degraded | 0/2/2 degraded | 0.0008 | 1.578 ‖ 1.352 | stable ‖ stable |

### 11.6 Smallest exposure level

At 0.00276 EV, in each of the 4 conditions, 147–149 of 150 training frames are byte-identical
to the clean frames (V2 selftest, `logs/data/s13_selftest_v2.json`). The runs at this level are therefore close to clean
input. Their input hashes still differ from the clean runs, so they were trained and scored as planned.

| scene | k | condition | training frames identical to clean | training frames |
|---|---|---|---|---|
| room0 | 0 | `room0_exposure_0p00276ev_k0` | 149 | 150 |
| room0 | 1 | `room0_exposure_0p00276ev_k1` | 149 | 150 |
| office0 | 0 | `office0_exposure_0p00276ev_k0` | 147 | 150 |
| office0 | 1 | `office0_exposure_0p00276ev_k1` | 149 | 150 |

### 11.7 Replica vs TUM

WP2 v2 (TUM) has no level below fr3's smallest level for these kinds (its densify rule has no branch below the smallest
level, plan revision V2 §1). The merged-grid onsets of this section therefore have no TUM counterpart; the side-by-side
comparison stays on the shared coarse levels (Section 7). Replica and TUM differ in several properties at the same time
(Section 8); no difference is attributed to a single TUM property.

### 11.8 Limitations of this round

- Two repeats per level (k = 0, 1), one sampling of each condition: onset intervals have the resolution of the coarse
  grid plus one V2 densification (half-step √r up to the upper coarse endpoint of the interval containing the larger
  validation (b) crossing, the coarse step r above it); counts and min–max only, no confidence intervals, no significance tests,
  no ranking of kinds (different units), no extrapolation beyond the tested levels.
- The levels were chosen after the coarse test results were visible; the test columns are secondary.
- Blur levels in seconds rely on the nominal 30 Hz time base (assumption, plan §4.3).
- The smallest exposure level is close to clean input (see "Smallest exposure level" above).
- (a) for the pose kinds marks a detectable change (O15); the image-quality loss is read from (b), ΔSSIM and ΔPSNR.

### 11.9 Figures

- [fig_fine_curve_room0_val.png](figures/fig_fine_curve_room0_val.png) — room0, validation, `fixed` arm, merged grid: rows = kinds, columns = (a) SSIM view retention q (dashed line q_min = 0.56), (b) ΔPSNR with the 1 dB line and the interpolated crossing, (c) depth view retention qd (dashed line qd_min = 0.52). One marker per repeat at its measured strength; the 30 repeats at the new levels have a black edge and a larger size, the coarse repeats are drawn as in Section 10. Blur: exposure time on a nominal 30 Hz time base (assumption).
- [fig_fine_curve_office0_val.png](figures/fig_fine_curve_office0_val.png) — office0, validation, `fixed` arm, merged grid: rows = kinds, columns = (a) SSIM view retention q (dashed line q_min = 0.64), (b) ΔPSNR with the 1 dB line and the interpolated crossing, (c) depth view retention qd (dashed line qd_min = 0.48). One marker per repeat at its measured strength; the 30 repeats at the new levels have a black edge and a larger size, the coarse repeats are drawn as in Section 10. Blur: exposure time on a nominal 30 Hz time base (assumption).
- [fig_fine_scores_room0_val.png](figures/fig_fine_scores_room0_val.png) — room0, validation, `fixed` arm: (a) verdict per merged-grid level (39 cells, 15 of them at new levels, marked "V2" with a black corner triangle) with nS/nD/nP and the merged-grid onset interval and collapse outlines. Blur: nominal 30 Hz time base (assumption).
- [fig_fine_scores_office0_val.png](figures/fig_fine_scores_office0_val.png) — office0, validation, `fixed` arm: (a) verdict per merged-grid level (39 cells, 15 of them at new levels, marked "V2" with a black corner triangle) with nS/nD/nP and the merged-grid onset interval and collapse outlines. Blur: nominal 30 Hz time base (assumption).

### 11.10 Files

| file | sha256 |
|---|---|
| `outputs/ctl_check_v2.json` | `a05154240b23cb10…` |
| `outputs/val_frozen_v2.json` | `26f5d6f1bf15342c…` |
| `outputs/manifest_v2.lock.json` | `78ccbdc4c78b05d9…` |
| `outputs/test_opened_v2.json` | `d1c8aa2112a0f343…` |
| `outputs/decisions.jsonl` | `cf8b1bbb56fea7e7…` |
| `outputs/queue/runlist_s14.json` | `b38a544541aba59e…` |
| `outputs/queue/runlist_s14_ctl.json` | `e5c9bea2a3a8abda…` |
| `data/room0/levels_v2.json` | `f0db8795fcf145af…` |
| `data/room0/levels_v2.lock.json` | `f9a138e8717bf003…` |
| `data/office0/levels_v2.json` | `26e35deab8822896…` |
| `data/office0/levels_v2.lock.json` | `ef156c2536a00909…` |
| `outputs/room0/report_val_v2/summary.md` | `15d1172b445b668a…` |
| `outputs/room0/report_val_v2/onset_collapse.md` | `4dadcde555352fcf…` |
| `outputs/room0/report_val_v2/onset_collapse.csv` | `7d932af74fb416b1…` |
| `outputs/room0/report_val_v2/levels.csv` | `2f62222be35d88f7…` |
| `outputs/room0/report_val_v2/per_view.csv` | `81acea2767eef21b…` |
| `outputs/room0/report_val_v2/trajectory.csv` | `e10ecacf1de110d8…` |
| `outputs/room0/report_test_v2/summary.md` | `02f81e19c932f5cf…` |
| `outputs/room0/report_test_v2/onset_collapse.md` | `850c3f011e7c44fa…` |
| `outputs/room0/report_test_v2/onset_collapse.csv` | `95b9199f32e2db8e…` |
| `outputs/room0/report_test_v2/levels.csv` | `287782370f6d8cea…` |
| `outputs/room0/report_test_v2/per_view.csv` | `b521f666a568f81e…` |
| `outputs/room0/report_test_v2/trajectory.csv` | `e10ecacf1de110d8…` |
| `outputs/office0/report_val_v2/summary.md` | `5d4e5abb8b59ac89…` |
| `outputs/office0/report_val_v2/onset_collapse.md` | `04d6bbce811f50ab…` |
| `outputs/office0/report_val_v2/onset_collapse.csv` | `98f0af3b13a8f5a0…` |
| `outputs/office0/report_val_v2/levels.csv` | `c7fec4ba42ed7cd6…` |
| `outputs/office0/report_val_v2/per_view.csv` | `9edaf6cfca5a564c…` |
| `outputs/office0/report_val_v2/trajectory.csv` | `73c21cbf624e9687…` |
| `outputs/office0/report_test_v2/summary.md` | `c78b9d3f2ad7ade0…` |
| `outputs/office0/report_test_v2/onset_collapse.md` | `05611b1e26b864bc…` |
| `outputs/office0/report_test_v2/onset_collapse.csv` | `934b2d7589d25fe6…` |
| `outputs/office0/report_test_v2/levels.csv` | `543df268dc7a2c7e…` |
| `outputs/office0/report_test_v2/per_view.csv` | `87e846e506d3e48a…` |
| `outputs/office0/report_test_v2/trajectory.csv` | `73c21cbf624e9687…` |

- Merged-grid tables: `outputs/<scene>/report_val_v2/` (frozen by `val_frozen_v2.json`) and `outputs/<scene>/report_test_v2/`;
  opened test metrics: `outputs/test_opened_v2/`. `outputs/decisions.jsonl` is listed here with the fine-round entries
  appended; Section 9 lists its coarse part.
- Checks: local `refine-logs/RESULTS_CHECK.json` (R11) and `refine-logs/FIGURE_ASSERTS_FINE.json`.
