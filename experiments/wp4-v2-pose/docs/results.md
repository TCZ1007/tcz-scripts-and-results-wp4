# WP4 round 2 — pose refinement: results

Validation results of WP4 round 2 (tool `wp4v2`), written in s07 (2026-12-15, CET). Plan: `refine-logs/EXPERIMENT_PLAN.md`
(frozen 2026-12-14, revision V1). Source: `WP4_V2/WP4_Pose_Refinement_Experiments.md`. Every table below is computed
from the run files in `wp4v2/outputs/` by `scripts/results_check.py` (local copy in `wp4-v2-pose/scripts/`), which also
checks every number in this text (`refine-logs/RESULTS_CHECK.json`). The figures (step s08) stand at the end of the sections they belong to;
their values and captions are computed from the same run files by `scripts/make_figures.py` and checked by `scripts/figure_asserts.py` (`refine-logs/FIGURE_ASSERTS.json`).

Methods: `fixed` = no pose or exposure correction; `H` = round 1's `so3hi_exp_linear` (SO3xR3, rotation and translation
lr 1e-3, linear exposure); `L` = both pose lr 1e-4; `S` = rotation 1e-3, translation 1e-4; `D` = H with its pose lr
decayed by a factor 10 between 20 % and 50 % of training; `X`E = X plus the single-pair symmetric epipolar loss;
`DOFrot` / `DOFtrans` = only the rotation / only the translation group is learned. Scores: P00 = global pose (one SE(3)
from the training trajectory), neutral exposure; P01 = global pose, interpolated exposure; P10 = local registration
(`localw`), neutral exposure; P11 = local registration, interpolated exposure. ATE = centre RMSE after SE(3) alignment
(cm); rot mean = mean rotation error after the same alignment (°).

**Section map** (brief items → sections): item 1 (Q1) → §2; item 2 (Q2) → §3; item 3 (Q3) → §4; item 4 (Q4) → §5;
item 5 (test) → §6; item 6 (reproduction and noise) → §7; item 7 (cost) → §8; item 8 (deviations and events) → §9;
item 9 (limitations) → §10. Files: §11.

## 0. Summary

- **Q1 (where H's image gain comes from).** For the 24 round-1 H models, most of the gain of P11 over P00 comes from
  local registration of the val view: P11 − P01 (registration measured with interpolated exposure, so it also holds
  the interaction) is +3.70 to +5.99 dB (mean of both scenes per condition), the exposure
  part P01 − P00 only +0.45 to +1.08 dB, and the interaction is positive in every condition and scene (+0.60 to +1.47 dB). Under the global
  pose with exposure (P01), H is below `fixed` on Clean (−2.70 dB), Scale L4 (−0.52 dB) and Yaw L4 (−1.21 dB); it stays
  above `fixed` on Rotation L5 (+1.86 dB) and Translation L5 (+3.44 dB). The exposure part is not counted as pose gain.
  All 12 negative controls and all recompute checks pass.
- **Q2 (wrong translation for a rotation error).** Yes in the one tested case (fr1 k0 Rotation L5, one seed), whose input centres are exact: H moves
  the centres by 6.05 cm on average and ends at ATE 5.68 cm. Learning only translation (DOFtrans) moves them by 9.45 cm and
  raises P11 to 15.76 dB without touching the rotation; learning only rotation (DOFrot) reaches P11 20.00 dB with rot mean
  2.32° (H: 19.88 dB, 2.74°). S keeps the centres much closer (ATE 1.39 cm) but loses the translation recovery on Translation L5
  (ATE 5.62 cm against H's 1.73 cm).
- **Q3 (single-pair epipolar term).** In the fr1 k0 screening (one seed), on Rotation L5 the term lowers ATE for H (−0.621 cm) and D (−0.743 cm) and raises P11
  (+0.700 / +1.022 dB); it does nothing comparable for L and S, and on the other four conditions it changes ATE by less than
  0.06 cm. λ = 1.41052e-4 (frozen before any E run). For the pairs that take part (baseline above the 1 mm skip) the term is scale-invariant by
  construction (unit test), so it cannot recover true scale.
- **Q4 (usable for mapping).** Screening selected candidate = HE (the only method passing rule 1; D and DE fail it on
  Translation L5 ATE, +0.231 and +0.222 cm). Cross-scene confirmation: **not confirmed** — HE does not lower the Rotation L5
  ATE by 0.2 cm in fr1 k2 (−0.023 cm) and fr3 k1 (+0.010 cm). Cost +9.0 % (fr1) and +8.8 % (fr3), not a high-cost control.
  Under rule 5 this round ends with a negative result: no method passes cross-scene confirmation, and there is no
  re-selection on test.
- Test (172 models) was opened once, after all val decisions; it changes no conclusion (§6).

## 1. Runs and setup

All runs on tool (one RTX 4060 Ti), bundle `wp4v2_bundle_20261214d` for training and scoring from s04 on (MANIFEST `7a0e2c5a…3729`;
the s03 v2 pre-runs, R0 included, used bundle `…c` (smoke T002 used the round-1 bundle on purpose); c differs from d
in the gate/check code, the queue, `env.sh`, a test and `CODE_VERSION.txt`, not in training, scoring or calibration code; bundle `…e` only for
the queue and the k2 folders, §9), env `nerfstudio_wp2` used read-only (write checks, §9), 30000 steps, seeds k0 (screening),
k1 and k2 (confirmation). Conditions (WP2 v2 folders, plan §2.1): Clean, Rotation L5 (7.34° fr1 / 4.44° fr3), Translation
L5 (7.46 / 12.6 cm), Scale L4 (1.62 / 1.15 %), Yaw L4 (0.165 / 0.0981 °/m), Exposure L5 (1.27 / 1.19 EV); the first five
are the core five. Val views: fr1 36, fr3 31; test views: fr1 36, fr3 32. Training frames: fr1 215, fr3 186.

- Screening (fr1 k0): 44 trainings — H, L, S, D, HE, LE, SE, DE × core five (40) and DOFrot, DOFtrans × Rotation L5,
  Translation L5 (4).
- Experiment 1: 56 re-scores, no training — 24 round-1 H models, 24 WP2 `fixed` models, 8 negative-control models.
- Confirmation (fr1 and fr3, k1 and k2): 72 trainings — fixed, H and HE × 6 conditions; no pairing runs (HE's non-E
  version is H).
- Test: the 172 non-smoke models above, scored once (§6).

All 116 trainings and 56 re-scores ended `ok` (`formal_log.tsv`); one preparation step (T117, the first k2 build) failed
once and was rerun (§9). GPU time: s03 ≈ 0.75 h, s04 ≈ 1.45 h, s05 ≈ 6.19 h, s06 ≈ 11.49 h, test ≈ 0.48 h, total ≈ 20.4 h
of the updated budget ≤ 23.7 h (frozen plan ≤ 32.7 h). Sources: the step reports (`orchestration/s03_report.md` to
`s06_report.md`, queue spans in `formal_log.tsv`; s06 includes the lost first attempt of T211) and, for test, the sum of
`wall_s` over the `test_record.json` files (`orchestration/s06t_report.md`). The updated budget is the s03 estimate
(`orchestration/s03_report.md`), not a measurement.

## 2. Q1 — scoring decomposition (experiment 1)

Q1 asks how much of H's image gain depends on local registration or exposure compensation. The 24 round-1 H models
(2 scenes × 6 conditions × k0, k1) and the 24 WP2 `fixed` models of the same cells are scored with the four cells on every
val view. Tables give the run mean per model; the differences are computed per view, averaged per run, then over seeds
(equal weight) and scenes. No interval is given: val views are correlated video frames, not independent repeats.

<!-- check:e1_h -->
| ID | Scene | Condition | Seed | P00 | P01 | P10 | P11 | ATE (cm) |
|---|---|---|---|---|---|---|---|---|
| T017 | fr1 | Clean | k0 | 18.21 | 19.18 | 21.49 | 23.61 | 1.16 |
| T062 | fr1 | Clean | k1 | 18.51 | 19.56 | 21.48 | 23.59 | 1.13 |
| T063 | fr1 | Rotation L5 | k0 | 13.14 | 13.55 | 18.43 | 19.61 | 5.38 |
| T064 | fr1 | Rotation L5 | k1 | 12.79 | 13.31 | 18.66 | 19.91 | 6.03 |
| T065 | fr1 | Translation L5 | k0 | 18.36 | 19.49 | 21.38 | 23.46 | 1.70 |
| T066 | fr1 | Translation L5 | k1 | 18.12 | 19.09 | 21.41 | 23.47 | 1.60 |
| T067 | fr1 | Scale L4 | k0 | 17.46 | 18.30 | 21.50 | 23.65 | 1.66 |
| T068 | fr1 | Scale L4 | k1 | 17.15 | 17.92 | 21.52 | 23.61 | 1.72 |
| T069 | fr1 | Yaw L4 | k0 | 17.45 | 18.30 | 21.50 | 23.62 | 1.25 |
| T070 | fr1 | Yaw L4 | k1 | 17.78 | 18.69 | 21.48 | 23.58 | 1.27 |
| T071 | fr1 | Exposure L5 | k0 | 18.00 | 19.05 | 21.25 | 23.49 | 1.09 |
| T072 | fr1 | Exposure L5 | k1 | 18.04 | 19.06 | 21.32 | 23.52 | 1.14 |
| T073 | fr3 | Clean | k0 | 19.66 | 20.82 | 22.21 | 24.26 | 1.70 |
| T074 | fr3 | Clean | k1 | 19.75 | 20.91 | 22.17 | 24.17 | 1.64 |
| T075 | fr3 | Rotation L5 | k0 | 17.21 | 17.73 | 21.72 | 22.96 | 4.13 |
| T076 | fr3 | Rotation L5 | k1 | 16.11 | 16.45 | 21.50 | 22.51 | 4.26 |
| T077 | fr3 | Translation L5 | k0 | 17.71 | 18.27 | 21.74 | 23.11 | 3.67 |
| T078 | fr3 | Translation L5 | k1 | 16.73 | 17.20 | 21.96 | 23.26 | 4.33 |
| T079 | fr3 | Scale L4 | k0 | 17.27 | 17.91 | 22.11 | 24.23 | 3.91 |
| T080 | fr3 | Scale L4 | k1 | 17.31 | 17.98 | 22.01 | 24.14 | 3.86 |
| T081 | fr3 | Yaw L4 | k0 | 18.68 | 19.73 | 21.99 | 24.15 | 2.90 |
| T082 | fr3 | Yaw L4 | k1 | 18.74 | 19.67 | 22.03 | 24.08 | 2.86 |
| T083 | fr3 | Exposure L5 | k0 | 19.96 | 21.02 | 22.36 | 23.83 | 1.66 |
| T084 | fr3 | Exposure L5 | k1 | 19.77 | 20.85 | 22.08 | 23.95 | 1.68 |

<!-- check:e1_fixed -->
| ID | Scene | Condition | Seed | P00 = P01 | P10 = P11 | P10 − P00 | ATE (cm) |
|---|---|---|---|---|---|---|---|
| T085 | fr1 | Clean | k0 | 22.38 | 22.38 | +0.00 | 0.00 |
| T086 | fr1 | Clean | k1 | 22.36 | 22.36 | +0.00 | 0.00 |
| T087 | fr1 | Rotation L5 | k0 | 12.42 | 12.37 | -0.04 | 0.00 |
| T088 | fr1 | Rotation L5 | k1 | 12.66 | 12.85 | +0.19 | 0.00 |
| T089 | fr1 | Translation L5 | k0 | 15.11 | 15.16 | +0.05 | 7.81 |
| T090 | fr1 | Translation L5 | k1 | 15.31 | 15.30 | -0.01 | 7.55 |
| T091 | fr1 | Scale L4 | k0 | 18.21 | 22.35 | +4.13 | 1.41 |
| T092 | fr1 | Scale L4 | k1 | 18.25 | 22.36 | +4.11 | 1.41 |
| T093 | fr1 | Yaw L4 | k0 | 19.42 | 21.90 | +2.48 | 0.73 |
| T094 | fr1 | Yaw L4 | k1 | 19.35 | 21.92 | +2.58 | 0.73 |
| T095 | fr1 | Exposure L5 | k0 | 19.99 | 19.99 | +0.00 | 0.00 |
| T096 | fr1 | Exposure L5 | k1 | 19.82 | 19.82 | -0.00 | 0.00 |
| T097 | fr3 | Clean | k0 | 23.36 | 23.36 | +0.00 | 0.00 |
| T098 | fr3 | Clean | k1 | 23.18 | 23.18 | +0.00 | 0.00 |
| T099 | fr3 | Rotation L5 | k0 | 14.41 | 14.55 | +0.14 | 0.00 |
| T100 | fr3 | Rotation L5 | k1 | 14.10 | 14.25 | +0.15 | 0.00 |
| T101 | fr3 | Translation L5 | k0 | 14.96 | 15.03 | +0.07 | 12.42 |
| T102 | fr3 | Translation L5 | k1 | 14.89 | 15.05 | +0.16 | 12.29 |
| T103 | fr3 | Scale L4 | k0 | 18.85 | 23.51 | +4.66 | 2.38 |
| T104 | fr3 | Scale L4 | k1 | 18.86 | 23.37 | +4.52 | 2.38 |
| T105 | fr3 | Yaw L4 | k0 | 21.19 | 22.89 | +1.69 | 2.44 |
| T106 | fr3 | Yaw L4 | k1 | 21.28 | 23.03 | +1.75 | 2.44 |
| T107 | fr3 | Exposure L5 | k0 | 18.63 | 18.63 | +0.00 | 0.00 |
| T108 | fr3 | Exposure L5 | k1 | 19.40 | 19.40 | +0.00 | 0.00 |

`fixed` has no exposure model, so P01 = P00 and P11 = P10 (identities checked). Its P10 − P00 is not zero on Scale L4 and
Yaw L4 (+4.35 / +2.12 dB, both scenes): there the input poses carry a smooth global distortion that local registration
undoes even without any learned pose.

<!-- check:e1_diff -->
| Condition | Scene | P01 − P00 (exposure, global pose) | P11 − P01 (registration, with exposure) | P10 − P00 (registration, neutral) | Interaction | (P11 − P01)_H − (P11 − P01)_fixed | fixed P10 − P00 | H P01 − fixed P00 | H P11 − fixed P11 |
|---|---|---|---|---|---|---|---|---|---|
| Clean | fr1 | +1.01 | +4.23 | +3.12 | +1.11 | +4.23 | +0.00 | -3.00 | +1.23 |
| Clean | fr3 | +1.16 | +3.35 | +2.48 | +0.87 | +3.35 | +0.00 | -2.41 | +0.94 |
| Clean | both | +1.08 | +3.79 | +2.80 | +0.99 | +3.79 | +0.00 | -2.70 | +1.09 |
| Rotation L5 | fr1 | +0.46 | +6.33 | +5.58 | +0.75 | +6.26 | +0.07 | +0.89 | +7.15 |
| Rotation L5 | fr3 | +0.43 | +5.64 | +4.95 | +0.69 | +5.50 | +0.14 | +2.83 | +8.33 |
| Rotation L5 | both | +0.45 | +5.99 | +5.27 | +0.72 | +5.88 | +0.11 | +1.86 | +7.74 |
| Translation L5 | fr1 | +1.05 | +4.17 | +3.16 | +1.02 | +4.15 | +0.02 | +4.08 | +8.23 |
| Translation L5 | fr3 | +0.51 | +5.45 | +4.62 | +0.83 | +5.34 | +0.11 | +2.81 | +8.15 |
| Translation L5 | both | +0.78 | +4.81 | +3.89 | +0.92 | +4.75 | +0.07 | +3.44 | +8.19 |
| Scale L4 | fr1 | +0.81 | +5.52 | +4.21 | +1.31 | +1.40 | +4.12 | -0.12 | +1.28 |
| Scale L4 | fr3 | +0.65 | +6.24 | +4.77 | +1.47 | +1.65 | +4.59 | -0.91 | +0.74 |
| Scale L4 | both | +0.73 | +5.88 | +4.49 | +1.39 | +1.53 | +4.35 | -0.52 | +1.01 |
| Yaw L4 | fr1 | +0.88 | +5.10 | +3.87 | +1.23 | +2.57 | +2.53 | -0.88 | +1.69 |
| Yaw L4 | fr3 | +0.99 | +4.42 | +3.30 | +1.12 | +2.69 | +1.72 | -1.54 | +1.16 |
| Yaw L4 | both | +0.94 | +4.76 | +3.59 | +1.17 | +2.63 | +2.12 | -1.21 | +1.42 |
| Exposure L5 | fr1 | +1.04 | +4.45 | +3.27 | +1.18 | +4.45 | +0.00 | -0.85 | +3.60 |
| Exposure L5 | fr3 | +1.07 | +2.95 | +2.36 | +0.60 | +2.95 | +0.00 | +1.92 | +4.88 |
| Exposure L5 | both | +1.05 | +3.70 | +2.81 | +0.89 | +3.70 | +0.00 | +0.54 | +4.24 |

- **Local registration is the larger part.** P11 − P01 is between +3.70 (Exposure L5) and +5.99 dB (Rotation L5); P10 − P00
  (registration with neutral exposure) between +2.80 and +5.27 dB.
- **Exposure is the smaller part.** P01 − P00 is between +0.45 (Rotation L5) and +1.08 dB (Clean). This part comes from
  the learned exposure gains and is not counted as pose gain. The split is ordered: P11 − P01 is measured with
  interpolated exposure and so also holds the positive interaction below; P10 − P00 is the registration part with
  neutral exposure.
- **The two interact.** The interaction P11 − P10 − P01 + P00 is positive in every condition and scene (+0.60 to
  +1.47 dB; two-scene means +0.72 to +1.39 dB): exposure compensation helps more once the view is locally registered.
- **Against `fixed`.** Under local registration with exposure H is above `fixed` in every condition (H P11 − fixed P11
  +1.01 to +8.19 dB). Under the global pose with exposure it is below `fixed` on Clean (−2.70 dB), Scale L4 (−0.52 dB) and
  Yaw L4 (−1.21 dB) and above on Rotation L5 (+1.86 dB) and Translation L5 (+3.44 dB); on Exposure L5 the scenes differ
  (fr1 −0.85, fr3 +1.92 dB). On Scale L4 and Yaw L4 the registration gain of H beyond `fixed`
  ((P11 − P01)_H − (P11 − P01)_fixed) is +1.53 and +2.63 dB, much less than H's own P11 − P01, because `fixed` gains
  +4.35 / +2.12 dB from local registration alone.

Where local and global get closer (source :72), the table says which of the two moved, relative to Clean of the same
scene (seed means):

<!-- check:e1_gap -->
| Scene | Condition | ΔP01 vs clean | ΔP11 vs clean | gap P11 − P01, clean | gap P11 − P01, condition | local vs global | moved more |
|---|---|---|---|---|---|---|---|
| fr1 | Rotation L5 | -5.94 | -3.84 | 4.23 | 6.33 | apart | global P01 |
| fr1 | Translation L5 | -0.08 | -0.14 | 4.23 | 4.17 | closer | local P11 |
| fr1 | Scale L4 | -1.26 | +0.03 | 4.23 | 5.52 | apart | global P01 |
| fr1 | Yaw L4 | -0.87 | +0.00 | 4.23 | 5.10 | apart | global P01 |
| fr1 | Exposure L5 | -0.31 | -0.09 | 4.23 | 4.45 | apart | global P01 |
| fr3 | Rotation L5 | -3.77 | -1.48 | 3.35 | 5.64 | apart | global P01 |
| fr3 | Translation L5 | -3.13 | -1.03 | 3.35 | 5.45 | apart | global P01 |
| fr3 | Scale L4 | -2.92 | -0.03 | 3.35 | 6.24 | apart | global P01 |
| fr3 | Yaw L4 | -1.16 | -0.10 | 3.35 | 4.42 | apart | global P01 |
| fr3 | Exposure L5 | +0.07 | -0.32 | 3.35 | 2.95 | closer | local P11 |

The gap P11 − P01 narrows only in fr1 Translation L5 and fr3 Exposure L5, and in both cases the local score P11 moved
more (it fell more than P01). In the other eight cells the gap widens, and the global score P01 is the one that moved more.

Negative controls (clean, k0 and k1, both scenes; run mean, tolerance 0.02 dB) and scorer checks over all 56 models:

<!-- check:e1_controls -->
| ID | Scene | Seed | Model (clean) | Pairs checked | max abs Δ (dB) | ≤ 0.02 dB |
|---|---|---|---|---|---|---|
| T085 | fr1 | k0 | fixed(WP2) | P01-P00, P10-P00, P11-P00, P10-P01, P11-P01, P11-P10 | 2.2e-05 | pass |
| T086 | fr1 | k1 | fixed(WP2) | P01-P00, P10-P00, P11-P00, P10-P01, P11-P01, P11-P10 | 1.6e-05 | pass |
| T097 | fr3 | k0 | fixed(WP2) | P01-P00, P10-P00, P11-P00, P10-P01, P11-P01, P11-P10 | 9.4e-06 | pass |
| T098 | fr3 | k1 | fixed(WP2) | P01-P00, P10-P00, P11-P00, P10-P01, P11-P01, P11-P10 | 8.8e-06 | pass |
| T109 | fr1 | k0 | exp_linear(r1) | P10-P00, P11-P01 | 1.3e-05 | pass |
| T111 | fr1 | k1 | exp_linear(r1) | P10-P00, P11-P01 | 1.4e-05 | pass |
| T113 | fr3 | k0 | exp_linear(r1) | P10-P00, P11-P01 | 3.1e-06 | pass |
| T115 | fr3 | k1 | exp_linear(r1) | P10-P00, P11-P01 | 1.2e-05 | pass |
| T110 | fr1 | k0 | so3hi(r1) | P01-P00, P11-P10 | 0.0e+00 | pass |
| T112 | fr1 | k1 | so3hi(r1) | P01-P00, P11-P10 | 0.0e+00 | pass |
| T114 | fr3 | k0 | so3hi(r1) | P01-P00, P11-P10 | 0.0e+00 | pass |
| T116 | fr3 | k1 | so3hi(r1) | P01-P00, P11-P10 | 0.0e+00 | pass |

<!-- check:e1_checks -->
| Check | Max over the 56 models | Tolerance |
|---|---|---|
| E1-4 max abs(P00 − aligned, round 1) | 0 dB | 0.02 dB |
| E1-4 max abs(P11 − localw, round 1; aligned where localw is not stored) | 4.9e-04 dB | 0.02 dB |
| E1-5 depth, exposure switch at a fixed pose | 0 m | 1e-6 m |
| E1-7 train cameras, rotation entries | 9.3e-08 | 1e-5 |
| E1-7 train cameras, centre (scene units) | 1.2e-07 | 1e-5 |

All controls pass (largest 2.2e-05 dB); the recompute of the round-1 scores is within 4.9e-04 dB. `e1_checks.json`:
pass. Sources: E1-4 from each model's `eval_v2/val_record.json` `checks.recompute` (= `e1_checks.json`; the eight WP2
`fixed` models of Clean and Exposure L5 have no stored `localw` and are compared with `aligned`, E1-4); E1-5 from `e1_checks.json`; E1-7 from
`checks.train_camera_check` of the same records (training frames, not val images). Note for reading E1 with E2: the v2 retraining of H on fr1 Rotation L5 k0 differs from round-1 H beyond the R0
tolerance (§7, R0b), so E1's statements are about round-1 H.

<!-- fig:fig_e1_cells -->
![fig_e1_cells](figures/fig_e1_cells.png)

**Figure 1 (`fig_e1_cells`).** Experiment 1 on the 24 round-1 H models and the 24 WP2 `fixed` models (2 scenes × 6 conditions, seeds k0 and k1; val, run means). (a, b) The four cells of H per condition (large marker: seed mean; small open markers: k0 and k1) and `fixed` P00 (= P01, solid dash) and P11 (= P10, dashed), both seed means of k0 and k1. (c) H's P11 − P00 split into the exposure part P01 − P00 (lower bar) and the local-registration part P11 − P01 (upper bar; measured with interpolated exposure, so it also holds the interaction), seed means per scene (fr3 hatched); the registration part is the larger one in every condition and scene. (d) H against `fixed`: under the global pose with exposure (H P01 − fixed P00) H is below `fixed` on Clean, Scale L4 and Yaw L4 in both scenes; under local registration (H P11 − fixed P11) it is above in every cell; triangles show the registration gain of H beyond `fixed`. (e) The 12 negative controls (clean condition; largest |Δ| of each control, log axis; open triangle = exactly 0) against the tolerance ≤ 0.02 dB; all pass, and the recompute check of the 56 models stays within 4.9e-04 dB.
<!-- /fig -->

## 3. Q2 — rotation/translation learning rates and DOF diagnostics (experiment 2)

Q2 asks whether, with a rotation-only input error, the optimiser compensates with wrong translation. Runs: H, L, S, D ×
core five and DOFrot, DOFtrans × Rotation L5, Translation L5, all fr1 k0 (one seed: values per run, no interval). Each
training exports its cameras at 0/10/30/60/100 % of training; the 12 curve runs also score model snapshots there.

<!-- check:e2_img -->
| ID | Condition | Method | P01 PSNR | P01 SSIM | P01 LPIPS | P11 PSNR | P11 SSIM | P11 LPIPS |
|---|---|---|---|---|---|---|---|---|
| T018 | Clean | H | 19.308 | 0.6806 | 0.1822 | 23.629 | 0.8151 | 0.1428 |
| T029 | Clean | L | 19.308 | 0.6694 | 0.1808 | 23.597 | 0.8144 | 0.1391 |
| T034 | Clean | S | 19.224 | 0.6764 | 0.1832 | 23.559 | 0.8140 | 0.1417 |
| T037 | Clean | D | 19.296 | 0.6790 | 0.1813 | 23.610 | 0.8147 | 0.1419 |
| T019 | Rotation L5 | H | 13.425 | 0.5189 | 0.4404 | 19.878 | 0.7056 | 0.2757 |
| T030 | Rotation L5 | L | 13.386 | 0.5197 | 0.5341 | 14.525 | 0.5468 | 0.4984 |
| T021 | Rotation L5 | S | 14.083 | 0.5326 | 0.3978 | 19.706 | 0.6971 | 0.2707 |
| T038 | Rotation L5 | D | 13.132 | 0.5180 | 0.4677 | 19.092 | 0.6893 | 0.3189 |
| T023 | Translation L5 | H | 19.343 | 0.6841 | 0.1929 | 23.431 | 0.8105 | 0.1568 |
| T031 | Translation L5 | L | 17.970 | 0.6449 | 0.2552 | 20.360 | 0.7241 | 0.2291 |
| T025 | Translation L5 | S | 18.666 | 0.6670 | 0.2831 | 20.762 | 0.7368 | 0.2555 |
| T039 | Translation L5 | D | 19.148 | 0.6794 | 0.2001 | 23.329 | 0.8073 | 0.1626 |
| T027 | Scale L4 | H | 17.956 | 0.6448 | 0.2064 | 23.663 | 0.8162 | 0.1420 |
| T032 | Scale L4 | L | 16.792 | 0.5959 | 0.2279 | 23.640 | 0.8152 | 0.1387 |
| T035 | Scale L4 | S | 18.747 | 0.6727 | 0.1941 | 23.603 | 0.8147 | 0.1415 |
| T040 | Scale L4 | D | 18.049 | 0.6495 | 0.2043 | 23.631 | 0.8156 | 0.1416 |
| T028 | Yaw L4 | H | 18.420 | 0.6502 | 0.1951 | 23.596 | 0.8149 | 0.1433 |
| T033 | Yaw L4 | L | 17.686 | 0.6193 | 0.2074 | 23.589 | 0.8139 | 0.1400 |
| T036 | Yaw L4 | S | 18.329 | 0.6453 | 0.1959 | 23.509 | 0.8132 | 0.1426 |
| T041 | Yaw L4 | D | 18.587 | 0.6540 | 0.1925 | 23.610 | 0.8146 | 0.1426 |

<!-- check:e2_traj -->
| ID | Condition | Method | ATE (cm) | rot mean (°) | rot RMS (°) | RPE1 t (cm) | RPE1 r (°) | RPE10 t (cm) | RPE10 r (°) | depth MAE (m) | MAE common vs H (m, this / H) | coverage | train (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T018 | Clean | H | 1.157 | 0.678 | 0.774 | 0.99 | 0.65 | 1.57 | 1.00 | 0.0690 | — | 1.0000 | 558.6 |
| T029 | Clean | L | 0.782 | 0.596 | 0.662 | 0.72 | 0.50 | 1.16 | 0.76 | 0.0655 | 0.0655 / 0.0690 | 1.0000 | 574.8 |
| T034 | Clean | S | 0.604 | 0.659 | 0.732 | 0.57 | 0.48 | 0.98 | 0.87 | 0.0707 | 0.0707 / 0.0690 | 1.0000 | 567.0 |
| T037 | Clean | D | 1.059 | 0.646 | 0.729 | 0.87 | 0.59 | 1.45 | 0.91 | 0.0685 | 0.0685 / 0.0690 | 1.0000 | 551.4 |
| T019 | Rotation L5 | H | 5.677 | 2.740 | 3.328 | 6.38 | 4.08 | 7.62 | 4.38 | 0.2996 | — | 1.0000 | 587.3 |
| T030 | Rotation L5 | L | 2.944 | 5.811 | 6.490 | 4.18 | 9.08 | 5.88 | 9.10 | 0.4220 | 0.4220 / 0.2996 | 1.0000 | 584.0 |
| T021 | Rotation L5 | S | 1.388 | 2.324 | 2.914 | 1.72 | 3.26 | 3.07 | 3.82 | 0.2732 | 0.2732 / 0.2996 | 1.0000 | 600.7 |
| T038 | Rotation L5 | D | 6.250 | 3.060 | 3.723 | 7.08 | 4.66 | 8.68 | 4.95 | 0.3967 | 0.3967 / 0.2996 | 1.0000 | 730.3 |
| T023 | Translation L5 | H | 1.727 | 0.996 | 1.146 | 1.74 | 1.14 | 2.44 | 1.52 | 0.0739 | — | 1.0000 | 558.7 |
| T031 | Translation L5 | L | 4.470 | 1.324 | 1.472 | 6.15 | 1.83 | 6.45 | 1.93 | 0.0882 | 0.0882 / 0.0739 | 1.0000 | 547.2 |
| T025 | Translation L5 | S | 5.622 | 2.613 | 3.141 | 7.75 | 4.15 | 8.18 | 4.43 | 0.1022 | 0.1022 / 0.0739 | 1.0000 | 558.4 |
| T039 | Translation L5 | D | 1.957 | 1.082 | 1.253 | 2.19 | 1.37 | 2.81 | 1.68 | 0.0751 | 0.0751 / 0.0739 | 1.0000 | 553.1 |
| T027 | Scale L4 | H | 1.707 | 0.689 | 0.783 | 1.00 | 0.65 | 1.58 | 0.99 | 0.0627 | — | 1.0000 | 548.4 |
| T032 | Scale L4 | L | 1.484 | 0.595 | 0.661 | 0.73 | 0.50 | 1.26 | 0.76 | 0.0672 | 0.0672 / 0.0627 | 1.0000 | 572.8 |
| T035 | Scale L4 | S | 1.444 | 0.658 | 0.729 | 0.57 | 0.48 | 1.12 | 0.87 | 0.0642 | 0.0642 / 0.0627 | 1.0000 | 562.7 |
| T040 | Scale L4 | D | 1.661 | 0.651 | 0.735 | 0.89 | 0.59 | 1.50 | 0.92 | 0.0636 | 0.0636 / 0.0627 | 1.0000 | 552.7 |
| T028 | Yaw L4 | H | 1.257 | 0.816 | 0.881 | 0.99 | 0.65 | 1.59 | 0.98 | 0.0690 | — | 1.0000 | 546.0 |
| T033 | Yaw L4 | L | 1.021 | 0.844 | 0.896 | 0.73 | 0.50 | 1.23 | 0.75 | 0.0679 | 0.0679 / 0.0690 | 1.0000 | 579.3 |
| T036 | Yaw L4 | S | 0.833 | 0.742 | 0.802 | 0.57 | 0.48 | 1.04 | 0.88 | 0.0711 | 0.0711 / 0.0690 | 1.0000 | 569.0 |
| T041 | Yaw L4 | D | 1.173 | 0.786 | 0.846 | 0.87 | 0.59 | 1.48 | 0.90 | 0.0682 | 0.0682 / 0.0690 | 1.0000 | 551.6 |

"MAE common vs H" is the depth MAE on the per-view intersection of both models' valid support (this run / H), from
`logs/env/s07_common_depth.json` (s07, CPU, the bundle's `common_support_depth`). Coverage is 1.0000 in every run.
"train (s)" is `train_wall_s` from the run's `cost.json`.

DOF diagnostics, with `fixed` (WP2 model of the same cell, re-scored in E1) for the map-learning reference. "centre
movement" is the mean per-frame distance between the used and the input camera centre:

<!-- check:e2_dof -->
| ID | Condition | Method | P01 PSNR | P11 PSNR | ATE (cm) | rot mean (°) | centre movement, mean (cm) | MAE common vs fixed (m, this / fixed) |
|---|---|---|---|---|---|---|---|---|
| T087 | Rotation L5 | fixed | 12.416 | 12.374 | 0.00 | 6.82 | — | — |
| T019 | Rotation L5 | H | 13.425 | 19.878 | 5.68 | 2.74 | 6.05 | 0.2995 / 0.4604 |
| T021 | Rotation L5 | S | 14.083 | 19.706 | 1.39 | 2.32 | 1.29 | 0.2732 / 0.4604 |
| T058 | Rotation L5 | DOFrot | 14.372 | 19.997 | 0.00 | 2.32 | 0.00 | 0.2426 / 0.4604 |
| T059 | Rotation L5 | DOFtrans | 13.190 | 15.757 | 9.88 | 6.90 | 9.45 | 0.4385 / 0.4604 |
| T089 | Translation L5 | fixed | 15.107 | 15.158 | 7.81 | 0.49 | — | — |
| T023 | Translation L5 | H | 19.343 | 23.431 | 1.73 | 1.00 | 7.20 | 0.0739 / 0.1592 |
| T025 | Translation L5 | S | 18.666 | 20.762 | 5.62 | 2.61 | 2.66 | 0.1022 / 0.1592 |
| T060 | Translation L5 | DOFrot | 17.990 | 19.074 | 7.81 | 3.30 | 0.00 | 0.1170 / 0.1592 |
| T061 | Translation L5 | DOFtrans | 16.078 | 23.381 | 1.09 | 0.94 | 7.70 | 0.0703 / 0.1592 |

- **Input.** Rotation L5 has exact centres (ATE 0.00 cm) and rot mean 6.82°; Translation L5 has ATE 7.81 cm and rot mean
  0.49° (step-0 exports).
- **H on Rotation L5 adds wrong translation.** H moves the centres by 6.05 cm on average and ends at ATE 5.68 cm while
  reducing rot mean to 2.74°.
- **Translation alone compensates part of the image error.** DOFtrans cannot change the orientations (rot mean stays
  6.90°), moves the centres by 9.45 cm (ATE 9.88 cm) and still lifts P11 to 15.757 dB, against 12.374 dB for `fixed`,
  which learns its map with the input cameras. By the reading rule of plan §3.2 this supports a role for letting the
  cameras move; the maps are trained jointly with their cameras (and DOFtrans also learns exposure), so the
  difference cannot be split cleanly into a camera part and a map part (one seed).
- **Rotation alone comes close to H in this run.** DOFrot reaches P11 19.997 dB (H 19.878 dB) with rot mean 2.32° (H 2.74°) and a
  common-support depth MAE of 0.2426 m (H 0.2995 m). Its zero centre movement is by construction, not evidence.
- **S keeps the centres much closer but loses translation recovery.** S on Rotation L5: ATE 1.39 cm, rot mean 2.32°, P11 19.706 dB.
  On Translation L5, S ends at ATE 5.62 cm and P11 20.762 dB against H's 1.73 cm and 23.431 dB: S sacrifices true translation
  recovery (reading rule). L is too slow on both (Rotation L5 P11 14.525 dB, rot mean 5.81°; Translation L5 ATE 4.47 cm). D
  is close to H on four conditions and worse on Rotation L5 in this run (ATE 6.25 cm, P11 19.092 dB).
- **On Translation L5, rotation compensates instead.** DOFrot cannot move the centres (ATE stays 7.81 cm) and raises rot
  mean from 0.49° to 3.30°; DOFtrans reaches ATE 1.09 cm and P11 23.381 dB, close to H.

Answer to Q2: yes for the one tested case (fr1 k0 Rotation L5, one seed). With this rotation-only input error, H's joint update moves the centres by several centimetres, and a
translation-only update alone can raise the image score by moving centres away from their correct positions.

Curves at 0/10/30/60/100 % of training (snapshot scores; 100 % = final scoring) and camera exports:

<!-- check:e2_curve_img -->
| ID | Condition | Method | P01 PSNR 0/10/30/60/100 % | P11 PSNR 0/10/30/60/100 % |
|---|---|---|---|---|
| T019 | Rotation L5 | H | 9.91 / 14.03 / 13.61 / 13.46 / 13.43 | 9.87 / 15.92 / 18.81 / 19.67 / 19.88 |
| T021 | Rotation L5 | S | 9.91 / 13.92 / 14.04 / 14.06 / 14.08 | 9.87 / 16.24 / 18.74 / 19.46 / 19.71 |
| T030 | Rotation L5 | L | 9.91 / 13.19 / 13.44 / 13.40 / 13.39 | 9.87 / 13.47 / 14.30 / 14.47 / 14.52 |
| T038 | Rotation L5 | D | 9.91 / 13.84 / 13.32 / 13.13 / 13.13 | 9.87 / 15.70 / 18.60 / 19.01 / 19.09 |
| T058 | Rotation L5 | DOFrot | 9.91 / 14.00 / 14.31 / 14.34 / 14.37 | 9.87 / 16.18 / 19.01 / 19.68 / 20.00 |
| T059 | Rotation L5 | DOFtrans | 9.91 / 13.59 / 13.27 / 13.23 / 13.19 | 9.87 / 15.28 / 15.71 / 15.79 / 15.76 |
| T023 | Translation L5 | H | 11.01 / 18.04 / 19.60 / 19.33 / 19.34 | 10.91 / 18.22 / 22.32 / 23.25 / 23.43 |
| T025 | Translation L5 | S | 11.01 / 18.12 / 18.59 / 18.64 / 18.67 | 10.91 / 18.64 / 20.31 / 20.64 / 20.76 |
| T031 | Translation L5 | L | 11.01 / 16.94 / 18.00 / 17.98 / 17.97 | 10.91 / 17.32 / 19.79 / 20.26 / 20.36 |
| T039 | Translation L5 | D | 11.01 / 17.85 / 19.12 / 19.14 / 19.15 | 10.91 / 18.04 / 22.60 / 23.17 / 23.33 |
| T060 | Translation L5 | DOFrot | 11.01 / 17.77 / 18.06 / 17.99 / 17.99 | 10.91 / 18.13 / 18.95 / 19.03 / 19.07 |
| T061 | Translation L5 | DOFtrans | 11.01 / 16.43 / 16.07 / 16.05 / 16.08 | 10.91 / 19.74 / 22.66 / 23.20 / 23.38 |

<!-- check:e2_curve_traj -->
| ID | Condition | Method | ATE (cm) 0/10/30/60/100 % | rot mean (°) 0/10/30/60/100 % | centre movement mean (cm) 0/10/30/60/100 % |
|---|---|---|---|---|---|
| T019 | Rotation L5 | H | 0.00 / 6.42 / 6.01 / 5.76 / 5.68 | 6.82 / 3.93 / 3.03 / 2.81 / 2.74 | 0.00 / 6.43 / 6.33 / 6.12 / 6.05 |
| T021 | Rotation L5 | S | 0.00 / 1.27 / 1.38 / 1.39 / 1.39 | 6.82 / 3.11 / 2.44 / 2.34 / 2.32 | 0.00 / 1.21 / 1.29 / 1.29 / 1.29 |
| T030 | Rotation L5 | L | 0.00 / 1.91 / 2.75 / 2.92 / 2.94 | 6.82 / 6.24 / 5.91 / 5.82 / 5.81 | 0.00 / 1.81 / 2.48 / 2.62 / 2.63 |
| T038 | Rotation L5 | D | 0.00 / 6.32 / 6.33 / 6.26 / 6.25 | 6.82 / 3.93 / 3.16 / 3.07 / 3.06 | 0.00 / 6.31 / 6.33 / 6.25 / 6.24 |
| T058 | Rotation L5 | DOFrot | 0.00 / 0.00 / 0.00 / 0.00 / 0.00 | 6.82 / 3.05 / 2.40 / 2.33 / 2.32 | 0.00 / 0.00 / 0.00 / 0.00 / 0.00 |
| T059 | Rotation L5 | DOFtrans | 0.00 / 9.16 / 9.81 / 9.87 / 9.88 | 6.82 / 6.90 / 6.90 / 6.90 / 6.90 | 0.00 / 8.78 / 9.39 / 9.45 / 9.45 |
| T023 | Translation L5 | H | 7.81 / 3.22 / 2.22 / 1.84 / 1.73 | 0.49 / 1.50 / 1.16 / 1.03 / 1.00 | 0.00 / 5.76 / 6.72 / 7.07 / 7.20 |
| T025 | Translation L5 | S | 7.81 / 6.55 / 5.87 / 5.65 / 5.62 | 0.49 / 2.86 / 2.70 / 2.63 / 2.61 | 0.00 / 1.42 / 2.31 / 2.62 / 2.66 |
| T031 | Translation L5 | L | 7.81 / 6.00 / 4.78 / 4.50 / 4.47 | 0.49 / 1.09 / 1.31 / 1.32 / 1.32 | 0.00 / 2.37 / 3.67 / 3.99 / 4.03 |
| T039 | Translation L5 | D | 7.81 / 3.30 / 2.20 / 1.98 / 1.96 | 0.49 / 1.47 / 1.17 / 1.09 / 1.08 | 0.00 / 5.70 / 6.67 / 6.87 / 6.89 |
| T060 | Translation L5 | DOFrot | 7.81 / 7.81 / 7.81 / 7.81 / 7.81 | 0.49 / 3.29 / 3.30 / 3.30 / 3.30 | 0.00 / 0.00 / 0.00 / 0.00 / 0.00 |
| T061 | Translation L5 | DOFtrans | 7.81 / 1.68 / 1.16 / 1.10 / 1.09 | 0.49 / 0.97 / 0.96 / 0.95 / 0.94 | 0.00 / 7.68 / 7.71 / 7.70 / 7.70 |

H, D and DOFtrans on Rotation L5 move the centres almost fully within the first 10 % (H 6.43 cm, DOFtrans 8.78 cm); their
P01 peaks at 10 % (H 14.03 dB) and then falls slightly, while P11 of H and D keeps rising. On Translation L5, H's ATE falls from 7.81
to 3.22 cm in the first 10 % and to 1.73 cm at the end.

<!-- fig:fig_e2_lr -->
![fig_e2_lr](figures/fig_e2_lr.png)

**Figure 2 (`fig_e2_lr`).** Experiment 2, fr1 k0 (one seed, values per run). (a–c) P11 PSNR, ATE and mean rotation error of H, L, S and D on the core five. (d, e) DOF diagnostics on Rotation L5 and Translation L5: P11, ATE, mean rotation error and mean camera-centre movement (used minus input centre, final cameras) of `fixed`, H, S, DOFrot and DOFtrans; dotted = the input error; the P11 axis of (a) starts at 13 dB and the P11 bars of (d, e) at 10 dB; `fixed` learns no pose (movement n/a) and gives the map-learning reference. On Rotation L5 the input centres are exact, yet H moves them by 6.05 cm; DOFtrans moves them by 9.45 cm and lifts P11 above `fixed` without changing the orientations; DOFrot does not move the centres by construction.
<!-- /fig -->

<!-- fig:fig_e2_curves -->
![fig_e2_curves](figures/fig_e2_curves.png)

**Figure 3 (`fig_e2_curves`).** The 12 curve runs of experiment 2 (fr1 k0): P01 and P11 PSNR of the model snapshots and ATE, mean rotation error and mean camera-centre movement of the camera exports at 0/10/30/60/100 % of training (100 % = final scoring; the five points equally spaced on x), Rotation L5 (top) and Translation L5 (bottom); same y scale per column; the PSNR axes start at 9 dB. On Rotation L5, H, S, D and DOFtrans move the centres almost fully within the first 10 %; on Translation L5, H's ATE falls from 7.81 to 1.73 cm.
<!-- /fig -->

## 4. Q3 — single-pair epipolar loss (experiment 3)

Q3 asks whether a single-pair symmetric epipolar term makes orientation and position more accurate while keeping image
quality. X and X+E share everything except the term (same folder, seed, point cloud, steps, learning rates, bundle and
image order).

**λ.** v2 H on fr1 k0 Rotation L5, trained to 300 steps (1 %) and frozen; over the next 32 valid steps, median ‖∇L_base‖
= 0.77015 and median ‖∇L_E‖ = 546.006 over camera i's 6 pose parameters, so λ = 0.1 · 0.77015 / 546.006 = 1.41052e-4
(diagnostic over both cameras: 768.98). λ was written to `DECISIONS.md` (E3-11) and `outputs/lambda.json` before any E
run and used unchanged in all 44 E runs. w(t) = 1 until step 3000, then linear to 0 at step 9000 (30 %).

**Match caches.** SIFT pairs at gaps 1, 3, 10, filtered by F-RANSAC (≥ 32 inliers), 4×4 cell coverage, cheirality and
parallax; images only. The five core fr1 conditions share one cache, as do the rotation and translation folders of k1 and
k2 (same RGB); each exposure folder has its own.

<!-- check:e3_cache -->
| Key | Scene | Conditions | Frames | Candidate pairs | Kept (gap 1 / 3 / 10) | Rejected: few matches / inliers / coverage / cheirality / parallax | Frames without partner | First build (s) | Inspection ok |
|---|---|---|---|---|---|---|---|---|---|
| `9bae4992` | fr1 | 9 | 215 | 631 | 373 (113 / 183 / 77) | 4 / 137 / 0 / 111 / 6 | 3 (1.4 %) | 9.35 | 20 / 20 |
| `17ea6b40` | fr1 | 1 | 215 | 631 | 307 (100 / 155 / 52) | 14 / 185 / 0 / 118 / 7 | 7 (3.3 %) | 9.15 | 20 / 20 |
| `0cd54ed0` | fr1 | 1 | 215 | 631 | 317 (109 / 161 / 47) | 8 / 184 / 0 / 120 / 2 | 8 (3.7 %) | 8.97 | 20 / 20 |
| `78fa2b86` | fr3 | 7 | 186 | 544 | 354 (166 / 157 / 31) | 7 / 163 / 0 / 18 / 2 | 1 (0.5 %) | 9.78 | 20 / 20 |
| `d480a511` | fr3 | 1 | 186 | 544 | 331 (160 / 144 / 27) | 12 / 181 / 1 / 18 / 1 | 3 (1.6 %) | 9.29 | 20 / 20 |
| `da8dc88d` | fr3 | 1 | 186 | 544 | 328 (158 / 143 / 27) | 14 / 184 / 0 / 17 / 1 | 4 (2.2 %) | 9.07 | 20 / 20 |

Frames without a partner stay below 10 % everywhere (largest 3.7 %), so the investigation rule (D10) was not triggered;
these frames use the base loss only. All 20 inspected pairs per key are ok.

**Term statistics** (every E run, screening and confirmation; residual r in px, means over 100 steps from `epi_log.tsv`):

<!-- check:e3_epi -->
| ID | Scene | Seed | Condition | Method | steps with term | steps without partner | skip rate | mean r, steps 0–99 (px) | mean r, steps 8900–8999 (px) | term time share |
|---|---|---|---|---|---|---|---|---|---|---|
| T042 | fr1 | k0 | Clean | HE | 8875 | 125 | 1.39 % | 2.9 | 2.6 | 2.8 % |
| T045 | fr1 | k0 | Clean | LE | 8875 | 125 | 1.39 % | 2.8 | 1.4 | 2.7 % |
| T050 | fr1 | k0 | Clean | SE | 8875 | 125 | 1.39 % | 2.8 | 1.7 | 2.7 % |
| T053 | fr1 | k0 | Clean | DE | 8875 | 125 | 1.39 % | 2.9 | 1.8 | 2.8 % |
| T020 | fr1 | k0 | Rotation L5 | HE | 8875 | 125 | 1.39 % | 55.1 | 6.6 | 2.7 % |
| T046 | fr1 | k0 | Rotation L5 | LE | 8875 | 125 | 1.39 % | 55.2 | 32.0 | 2.1 % |
| T022 | fr1 | k0 | Rotation L5 | SE | 8875 | 125 | 1.39 % | 55.2 | 5.3 | 2.2 % |
| T054 | fr1 | k0 | Rotation L5 | DE | 8875 | 125 | 1.39 % | 55.1 | 6.0 | 2.6 % |
| T024 | fr1 | k0 | Translation L5 | HE | 8875 | 125 | 1.39 % | 23.9 | 2.9 | 2.7 % |
| T047 | fr1 | k0 | Translation L5 | LE | 8875 | 125 | 1.39 % | 23.9 | 8.4 | 2.9 % |
| T026 | fr1 | k0 | Translation L5 | SE | 8875 | 125 | 1.39 % | 23.9 | 7.5 | 2.8 % |
| T055 | fr1 | k0 | Translation L5 | DE | 8875 | 125 | 1.39 % | 23.9 | 2.5 | 2.8 % |
| T043 | fr1 | k0 | Scale L4 | HE | 8875 | 125 | 1.39 % | 2.9 | 2.5 | 2.9 % |
| T048 | fr1 | k0 | Scale L4 | LE | 8875 | 125 | 1.39 % | 2.8 | 1.4 | 2.7 % |
| T051 | fr1 | k0 | Scale L4 | SE | 8875 | 125 | 1.39 % | 2.8 | 1.8 | 2.7 % |
| T056 | fr1 | k0 | Scale L4 | DE | 8875 | 125 | 1.39 % | 2.9 | 1.7 | 2.8 % |
| T044 | fr1 | k0 | Yaw L4 | HE | 8875 | 125 | 1.39 % | 2.9 | 2.5 | 2.8 % |
| T049 | fr1 | k0 | Yaw L4 | LE | 8875 | 125 | 1.39 % | 2.8 | 1.4 | 2.7 % |
| T052 | fr1 | k0 | Yaw L4 | SE | 8875 | 125 | 1.39 % | 2.8 | 1.8 | 2.7 % |
| T057 | fr1 | k0 | Yaw L4 | DE | 8875 | 125 | 1.39 % | 2.9 | 1.8 | 2.8 % |
| T123 | fr1 | k1 | Clean | HE | 8874 | 126 | 1.40 % | 2.9 | 2.6 | 2.7 % |
| T131 | fr1 | k1 | Rotation L5 | HE | 8874 | 126 | 1.40 % | 50.0 | 6.6 | 2.7 % |
| T139 | fr1 | k1 | Translation L5 | HE | 8874 | 126 | 1.40 % | 22.2 | 3.1 | 2.7 % |
| T147 | fr1 | k1 | Scale L4 | HE | 8874 | 126 | 1.40 % | 2.9 | 2.4 | 2.8 % |
| T155 | fr1 | k1 | Yaw L4 | HE | 8874 | 126 | 1.40 % | 3.0 | 2.6 | 2.8 % |
| T163 | fr1 | k1 | Exposure L5 | HE | 8707 | 293 | 3.26 % | 3.1 | 2.4 | 2.8 % |
| T127 | fr1 | k2 | Clean | HE | 8874 | 126 | 1.40 % | 2.7 | 2.3 | 2.8 % |
| T135 | fr1 | k2 | Rotation L5 | HE | 8874 | 126 | 1.40 % | 50.6 | 4.5 | 2.7 % |
| T143 | fr1 | k2 | Translation L5 | HE | 8874 | 126 | 1.40 % | 27.1 | 2.7 | 2.8 % |
| T151 | fr1 | k2 | Scale L4 | HE | 8874 | 126 | 1.40 % | 2.7 | 2.3 | 2.7 % |
| T159 | fr1 | k2 | Yaw L4 | HE | 8874 | 126 | 1.40 % | 2.7 | 2.3 | 2.7 % |
| T167 | fr1 | k2 | Exposure L5 | HE | 8666 | 334 | 3.71 % | 2.6 | 2.4 | 2.8 % |
| T171 | fr3 | k1 | Clean | HE | 8951 | 49 | 0.54 % | 1.8 | 2.4 | 2.9 % |
| T179 | fr3 | k1 | Rotation L5 | HE | 8951 | 49 | 0.54 % | 35.1 | 3.4 | 2.9 % |
| T187 | fr3 | k1 | Translation L5 | HE | 8951 | 49 | 0.54 % | 23.0 | 2.7 | 2.9 % |
| T195 | fr3 | k1 | Scale L4 | HE | 8951 | 49 | 0.54 % | 1.9 | 2.3 | 2.9 % |
| T203 | fr3 | k1 | Yaw L4 | HE | 8951 | 49 | 0.54 % | 1.9 | 2.2 | 2.9 % |
| T211 | fr3 | k1 | Exposure L5 | HE | 8855 | 145 | 1.61 % | 2.0 | 2.1 | 2.8 % |
| T175 | fr3 | k2 | Clean | HE | 8951 | 49 | 0.54 % | 1.9 | 2.3 | 2.9 % |
| T183 | fr3 | k2 | Rotation L5 | HE | 8951 | 49 | 0.54 % | 31.8 | 3.5 | 2.9 % |
| T191 | fr3 | k2 | Translation L5 | HE | 8951 | 49 | 0.54 % | 23.3 | 2.6 | 2.9 % |
| T199 | fr3 | k2 | Scale L4 | HE | 8951 | 49 | 0.54 % | 1.9 | 2.4 | 2.9 % |
| T207 | fr3 | k2 | Yaw L4 | HE | 8951 | 49 | 0.54 % | 1.9 | 2.3 | 2.8 % |
| T215 | fr3 | k2 | Exposure L5 | HE | 8808 | 192 | 2.13 % | 1.8 | 2.5 | 2.9 % |

The term ran on every step before 9000 that had a partner (no skipped pairs or points). On Rotation L5 the mean residual
falls from 55.1 px to 6.6 px (HE, screening); LE keeps 32.0 px. Its time share is 2.1–2.9 % of training.

**Paired differences X+E − X** (fr1 k0; ΔMAE common = MAE difference on the common support of the pair):

<!-- check:e3_pairs -->
| Condition | Pair | ΔP01 PSNR (dB) | ΔP11 PSNR (dB) | ΔATE (cm) | Δrot mean (°) | ΔMAE common (m) | Δcoverage (pp) |
|---|---|---|---|---|---|---|---|
| Clean | HE − H | +0.341 | +0.005 | -0.055 | -0.015 | -0.0028 | +0.00 |
| Clean | LE − L | -0.007 | +0.010 | +0.001 | +0.001 | +0.0025 | +0.00 |
| Clean | SE − S | +0.100 | +0.020 | -0.006 | -0.017 | -0.0008 | +0.00 |
| Clean | DE − D | +0.460 | -0.004 | -0.038 | -0.021 | -0.0037 | +0.00 |
| Rotation L5 | HE − H | +0.549 | +0.700 | -0.621 | -0.172 | -0.0539 | +0.00 |
| Rotation L5 | LE − L | -0.354 | -0.434 | +0.037 | -0.041 | +0.0946 | -0.00 |
| Rotation L5 | SE − S | -0.010 | +0.145 | -0.029 | -0.261 | +0.0260 | +0.00 |
| Rotation L5 | DE − D | +0.551 | +1.022 | -0.743 | -0.300 | -0.1248 | +0.00 |
| Translation L5 | HE − H | +0.078 | -0.013 | -0.016 | +0.018 | +0.0004 | +0.00 |
| Translation L5 | LE − L | -0.031 | +0.036 | -0.033 | +0.012 | +0.0036 | -0.00 |
| Translation L5 | SE − S | +0.049 | +0.028 | -0.015 | -0.005 | +0.0035 | +0.00 |
| Translation L5 | DE − D | -0.103 | +0.036 | -0.008 | +0.010 | -0.0001 | +0.00 |
| Scale L4 | HE − H | +0.430 | -0.024 | -0.002 | +0.005 | -0.0006 | +0.00 |
| Scale L4 | LE − L | +0.004 | -0.026 | -0.003 | -0.001 | +0.0001 | -0.00 |
| Scale L4 | SE − S | -0.176 | +0.012 | -0.002 | -0.004 | +0.0004 | +0.00 |
| Scale L4 | DE − D | +0.339 | +0.005 | -0.051 | +0.011 | +0.0001 | +0.00 |
| Yaw L4 | HE − H | +0.141 | +0.022 | -0.012 | -0.003 | -0.0005 | +0.00 |
| Yaw L4 | LE − L | +0.014 | -0.016 | +0.003 | -0.003 | +0.0011 | +0.00 |
| Yaw L4 | SE − S | +0.042 | +0.015 | +0.006 | -0.008 | +0.0009 | -0.00 |
| Yaw L4 | DE − D | -0.070 | -0.023 | +0.026 | +0.005 | +0.0010 | -0.00 |

<!-- check:e3_dd -->
| Condition | ΔΔP11 (dB) | ΔΔATE (cm) | ΔΔrot mean (°) |
|---|---|---|---|
| Clean | +0.015 | +0.049 | -0.002 |
| Rotation L5 | -0.555 | +0.592 | -0.089 |
| Translation L5 | +0.041 | +0.002 | -0.023 |
| Scale L4 | +0.036 | +0.000 | -0.010 |
| Yaw L4 | -0.007 | +0.018 | -0.006 |

- Rotation L5 is the only condition where the term changes ATE by more than 0.2 cm: HE − H −0.621 cm and DE − D −0.743 cm,
  with P11 +0.700 and +1.022 dB and lower common-support depth MAE (−0.0539 / −0.1248 m). For L the term lowers P11 in this run
  (P11 −0.434 dB, ATE +0.037 cm); for S it is small (ATE −0.029 cm, P11 +0.145 dB), so (SE − S) − (HE − H) is +0.592 cm in
  ATE.
- On Clean, Translation L5, Scale L4 and Yaw L4, |ΔATE| < 0.06 cm and |ΔP11| ≤ 0.036 dB for every strategy.
- Rule 5 asks, where the epipolar error falls but ATE does not change, to check short baselines, match bias and scale. On
  Translation L5 the residual of HE falls from 23.9 to 2.9 px while ATE changes by −0.016 cm. The only checks this round
  has are the parallax filter (≥ 0.5°), the 20-pair inspection and the scale invariance below; the data do not separate
  the three causes.

**Rebound after the term ends** (camera exports at 30 % and 100 %):

<!-- check:e3_rebound -->
| Condition | X | ATE X, 30 % → 100 % (cm) | ATE X+E, 30 % → 100 % (cm) | rot X, 30 % → 100 % (°) | rot X+E, 30 % → 100 % (°) |
|---|---|---|---|---|---|
| Clean | H | 1.07 → 1.16 | 1.01 → 1.10 | 0.62 → 0.68 | 0.61 → 0.66 |
| Clean | L | 0.69 → 0.78 | 0.69 → 0.78 | 0.55 → 0.60 | 0.55 → 0.60 |
| Clean | S | 0.53 → 0.60 | 0.52 → 0.60 | 0.63 → 0.66 | 0.61 → 0.64 |
| Clean | D | 1.02 → 1.06 | 0.98 → 1.02 | 0.61 → 0.65 | 0.59 → 0.62 |
| Rotation L5 | H | 6.01 → 5.68 | 5.53 → 5.06 | 3.03 → 2.74 | 2.89 → 2.57 |
| Rotation L5 | L | 2.75 → 2.94 | 2.79 → 2.98 | 5.91 → 5.81 | 5.86 → 5.77 |
| Rotation L5 | S | 1.38 → 1.39 | 1.38 → 1.36 | 2.44 → 2.32 | 2.14 → 2.06 |
| Rotation L5 | D | 6.33 → 6.25 | 5.66 → 5.51 | 3.16 → 3.06 | 2.89 → 2.76 |
| Translation L5 | H | 2.22 → 1.73 | 2.21 → 1.71 | 1.16 → 1.00 | 1.18 → 1.01 |
| Translation L5 | L | 4.78 → 4.47 | 4.74 → 4.44 | 1.31 → 1.32 | 1.32 → 1.34 |
| Translation L5 | S | 5.87 → 5.62 | 5.86 → 5.61 | 2.70 → 2.61 | 2.70 → 2.61 |
| Translation L5 | D | 2.20 → 1.96 | 2.19 → 1.95 | 1.17 → 1.08 | 1.17 → 1.09 |
| Scale L4 | H | 1.67 → 1.71 | 1.67 → 1.71 | 0.64 → 0.69 | 0.64 → 0.69 |
| Scale L4 | L | 1.46 → 1.48 | 1.46 → 1.48 | 0.55 → 0.60 | 0.55 → 0.59 |
| Scale L4 | S | 1.43 → 1.44 | 1.43 → 1.44 | 0.63 → 0.66 | 0.63 → 0.65 |
| Scale L4 | D | 1.64 → 1.66 | 1.59 → 1.61 | 0.62 → 0.65 | 0.63 → 0.66 |
| Yaw L4 | H | 1.22 → 1.26 | 1.20 → 1.24 | 0.80 → 0.82 | 0.79 → 0.81 |
| Yaw L4 | L | 0.98 → 1.02 | 0.99 → 1.02 | 0.83 → 0.84 | 0.82 → 0.84 |
| Yaw L4 | S | 0.81 → 0.83 | 0.82 → 0.84 | 0.73 → 0.74 | 0.72 → 0.73 |
| Yaw L4 | D | 1.16 → 1.17 | 1.19 → 1.20 | 0.77 → 0.79 | 0.78 → 0.79 |

<!-- check:e3_rebound_conf -->
| Scene | Seed | Condition | ATE H, 30 % → 100 % (cm) | ATE HE, 30 % → 100 % (cm) | rot H, 30 % → 100 % (°) | rot HE, 30 % → 100 % (°) |
|---|---|---|---|---|---|---|
| fr1 | k1 | Clean | 1.01 → 1.11 | 1.03 → 1.13 | 0.60 → 0.66 | 0.61 → 0.67 |
| fr1 | k1 | Rotation L5 | 6.07 → 5.84 | 5.85 → 5.52 | 3.30 → 3.07 | 3.00 → 2.72 |
| fr1 | k1 | Translation L5 | 2.08 → 1.60 | 2.06 → 1.59 | 1.11 → 0.94 | 1.11 → 0.96 |
| fr1 | k1 | Scale L4 | 1.61 → 1.65 | 1.67 → 1.70 | 0.63 → 0.69 | 0.62 → 0.68 |
| fr1 | k1 | Yaw L4 | 1.23 → 1.27 | 1.23 → 1.28 | 0.79 → 0.81 | 0.77 → 0.79 |
| fr1 | k1 | Exposure L5 | 1.06 → 1.12 | 1.07 → 1.13 | 0.63 → 0.68 | 0.66 → 0.70 |
| fr1 | k2 | Clean | 1.02 → 1.12 | 1.04 → 1.13 | 0.62 → 0.68 | 0.62 → 0.69 |
| fr1 | k2 | Rotation L5 | 5.06 → 4.60 | 5.04 → 4.58 | 2.74 → 2.48 | 2.60 → 2.33 |
| fr1 | k2 | Translation L5 | 2.16 → 1.72 | 2.15 → 1.72 | 1.18 → 1.00 | 1.17 → 0.99 |
| fr1 | k2 | Scale L4 | 1.65 → 1.69 | 1.62 → 1.65 | 0.63 → 0.69 | 0.63 → 0.70 |
| fr1 | k2 | Yaw L4 | 1.21 → 1.25 | 1.20 → 1.24 | 0.78 → 0.81 | 0.75 → 0.78 |
| fr1 | k2 | Exposure L5 | 1.03 → 1.12 | 1.02 → 1.11 | 0.64 → 0.70 | 0.62 → 0.67 |
| fr3 | k1 | Clean | 1.78 → 1.63 | 1.90 → 1.74 | 0.43 → 0.42 | 0.42 → 0.41 |
| fr3 | k1 | Rotation L5 | 5.07 → 4.27 | 5.05 → 4.28 | 1.65 → 1.40 | 1.67 → 1.42 |
| fr3 | k1 | Translation L5 | 5.02 → 4.65 | 4.81 → 4.29 | 1.11 → 0.93 | 0.98 → 0.80 |
| fr3 | k1 | Scale L4 | 4.05 → 3.96 | 4.13 → 4.02 | 0.45 → 0.44 | 0.48 → 0.45 |
| fr3 | k1 | Yaw L4 | 3.12 → 2.84 | 3.20 → 2.90 | 0.60 → 0.54 | 0.59 → 0.54 |
| fr3 | k1 | Exposure L5 | 1.94 → 1.74 | 1.76 → 1.53 | 0.46 → 0.44 | 0.43 → 0.41 |
| fr3 | k2 | Clean | 1.96 → 1.81 | 1.81 → 1.67 | 0.45 → 0.42 | 0.42 → 0.42 |
| fr3 | k2 | Rotation L5 | 5.78 → 5.07 | 5.25 → 4.51 | 1.64 → 1.39 | 1.62 → 1.35 |
| fr3 | k2 | Translation L5 | 4.80 → 4.24 | 4.61 → 4.04 | 1.04 → 0.85 | 1.03 → 0.82 |
| fr3 | k2 | Scale L4 | 3.97 → 3.91 | 4.07 → 4.00 | 0.48 → 0.45 | 0.43 → 0.42 |
| fr3 | k2 | Yaw L4 | 3.17 → 2.91 | 3.23 → 2.95 | 0.61 → 0.54 | 0.60 → 0.54 |
| fr3 | k2 | Exposure L5 | 2.25 → 2.31 | 1.89 → 1.71 | 0.49 → 0.46 | 0.43 → 0.40 |

After the term stops at 30 %, HE's Rotation L5 ATE keeps falling (screening 5.53 → 5.06 cm); no E run shows a rebound that
its X pair does not show in ATE. On Clean, Scale L4 and Yaw L4 of fr1, ATE rises slightly between 30 % and 100 % in X and X+E alike.

**Scale negative control.** The unit test `test_scale_negative_control` (centres scaled about frame 0 by 0.98, 1.00, 1.02,
rotations and matches fixed) gives identical residuals within 1e-9 px; it passed in every test run of the bundle
(`logs/env/s06_tests.txt`, 67/67). For every pair that takes part (baseline above the 1 mm skip of the pair loss) the term therefore cannot see the
scale of the trajectory, and it does not recover true scale. On Scale L4 HE − H changes ATE by −0.002 cm, and the Sim(3) scale factor of H and HE is 0.9853 and 0.9856.

Answer to Q3: in screening (one seed) the term gives a large joint change (ATE change of more than 0.2 cm, with lower
rotation error and higher P11) only on Rotation L5 and only for H and D. S moves all three in the same direction there,
but its ATE changes by only −0.029 cm; elsewhere the term changes ATE by less than 0.06 cm. §5 shows that HE's
Rotation L5 gain is not reproduced in all four (scene, seed) pairs of the confirmation.

<!-- fig:fig_e3_pairs -->
![fig_e3_pairs](figures/fig_e3_pairs.png)

**Figure 4 (`fig_e3_pairs`).** Experiment 3, paired differences X+E − X on fr1 k0 for X ∈ {H, L, S, D} (one seed). (a) ΔP11, (b) ΔATE (grey band ±0.2 cm), (c) Δ mean rotation error, (d) Δ depth MAE on the common support of the pair. Only on Rotation L5 and only for H and D does the term change ATE by more than 0.2 cm (HE − H −0.621 cm, DE − D −0.743 cm); on the other four conditions |ΔATE| < 0.06 cm for every strategy. (e, f) (SE − S) − (HE − H) for ATE and P11. Bottom line: the scale negative control and the Sim(3) scale factors (the term cannot recover true scale).
<!-- /fig -->

<!-- fig:fig_e3_epipolar -->
![fig_e3_epipolar](figures/fig_e3_epipolar.png)

**Figure 5 (`fig_e3_epipolar`).** Epipolar figure of experiment 3 (plan §3.3, DECISIONS E3-14): fr1 Rotation L5 k0, HE run; the kept gap-3 pair (107, 110) of its match cache (i closest to n_train/2; pair (108, 111) is equally close and the smaller i is taken), 8 of its 75 inliers chosen by the term's grid rule with seed 0. (a, b) The two training frames with the 8 points and their epipolar lines under the input cameras (dotted), the 30 % export (dashed) and the final cameras (solid). (c) Symmetric residual r per point (log axis): mean 44.76 px under the input cameras, 2.40 px at 30 % and 1.64 px at the end. (d) Absolute depth error of training view i rendered by the final model under its final camera (equal to the step-30000 export), against the sensor depth, on pixels with depth and accumulation ≥ 0.5: median 0.062 m on 83.6 % of the pixels; the colour scale is clipped at 0.5 m.
<!-- /fig -->

## 5. Q4 — selection and cross-scene confirmation

**Screening rules** (plan §3.4, frozen §5.3 values; reference H, fr1 k0). Rule 1 (protect): ΔP11 ≥ −0.2 dB on each core
condition (≥ −0.1 dB on Clean), ΔATE Translation L5 ≤ +0.2 cm, Δcoverage ≥ −1 pp on each core condition.

<!-- check:sel_rule1 -->
| Method | ΔP11 clean | ΔP11 rot | ΔP11 trans | ΔP11 scale | ΔP11 yaw | ΔATE Translation L5 (cm) | min Δcoverage (pp) | failing items | rule 1 |
|---|---|---|---|---|---|---|---|---|---|
| L | -0.032 | -5.353 | -3.071 | -0.023 | -0.007 | +2.743 | -0.00 | p11_rot, p11_trans, ate_trans | fail |
| S | -0.070 | -0.171 | -2.670 | -0.060 | -0.087 | +3.896 | -0.00 | p11_trans, ate_trans | fail |
| D | -0.019 | -0.785 | -0.102 | -0.032 | +0.014 | +0.231 | +0.00 | p11_rot, ate_trans | fail |
| HE | +0.005 | +0.700 | -0.013 | -0.024 | +0.022 | -0.016 | +0.00 | — | pass |
| LE | -0.022 | -5.787 | -3.035 | -0.050 | -0.023 | +2.710 | -0.00 | p11_rot, p11_trans, ate_trans | fail |
| SE | -0.050 | -0.026 | -2.642 | -0.048 | -0.072 | +3.881 | -0.00 | p11_trans, ate_trans | fail |
| DE | -0.023 | +0.237 | -0.066 | -0.027 | -0.008 | +0.222 | -0.00 | ate_trans | fail |

Only HE passes rule 1. D fails on Rotation L5 P11 (−0.785 dB) and Translation L5 ATE (+0.231 cm); DE fails only on
Translation L5 ATE (+0.222 cm), narrowly. L, LE, S and SE fail on Translation L5 image and trajectory.

Rule 2 (wrong translation first): ATE_RotL5 ≤ ATE_RotL5(H) − 0.2 cm and rot mean_RotL5 ≤ H's; then M = mean(ATE_RotL5,
ATE_YawL4) and cost (first build of the fr1 cache for E methods + mean training time over the core five).

<!-- check:sel_rule2 -->
| Method | ATE Rotation L5 (cm) | H − 0.2 | ATE ok | rot mean Rotation L5 (°) | H | rot ok | M (cm) | cost (s) |
|---|---|---|---|---|---|---|---|---|
| HE | 5.056 | 5.477 | yes | 2.569 | 2.740 | yes | 3.150 | 604.7 |

candidate = HE (`outputs/candidate.json`, sha256 `f667c7e9…a0bc`; recomputed here from the run files with the same
result).

**Confirmation verdict** (plan §3.5, rule 3): in each of the 4 (scene, seed) pairs, HE − H must satisfy ΔATE Rotation L5
≤ −0.2 cm, ΔATE Translation L5 ≤ +0.2 cm and ΔP11 Exposure L5 ≥ −0.2 dB.

<!-- check:conf_verdict -->
| (scene, seed) | ΔATE Rotation L5 (cm; ≤ −0.2) | ΔATE Translation L5 (cm; ≤ +0.2) | ΔP11 Exposure L5 (dB; ≥ −0.2) | pair |
|---|---|---|---|---|
| fr1 k1 | -0.314 ok | -0.008 ok | -0.012 ok | pass |
| fr1 k2 | -0.023 fail | +0.007 ok | +0.001 ok | fail |
| fr3 k1 | +0.010 fail | -0.357 ok | -0.013 ok | fail |
| fr3 k2 | -0.557 ok | -0.196 ok | +0.497 ok | pass |

Verdict: **not confirmed** (`outputs/verdict.json`, sha256 `20cd1217…815d`). The failing pairs are fr1 k2 (ΔATE Rotation L5
−0.023 cm) and fr3 k1 (+0.010 cm); fr1 k1 (−0.314 cm) and fr3 k2 (−0.557 cm) pass. The Translation L5 and Exposure L5 rules
pass in all four pairs. The screening gain of HE on Rotation L5 (−0.621 cm) is not reproduced in all four (scene, seed) pairs: it fails in
fr1 k2 and fr3 k1.

<!-- check:conf_cost -->
| Scene | First cache build (s) | Mean HE train (s) | Mean H train (s) | Extra cost | high-cost (> +20 %) |
|---|---|---|---|---|---|
| fr1 | 9.35 | 596.0 | 555.3 | +9.0 % | no |
| fr3 | 9.78 | 582.4 | 544.4 | +8.8 % | no |

Cost (D27): +9.0 % in fr1 and +8.8 % in fr3, so HE is not a high-cost control.

**Rule 4, against `fixed`** (conditions with a translation error in the input, D28: Translation L5, Scale L4, Yaw L4).
The claim "improves the input trajectory and the map" needs ATE(HE) < ATE(fixed), common-support depth MAE(HE) ≤ fixed's
and coverage(HE) ≥ fixed's:

<!-- check:conf_rule4 -->
| (scene, seed) | Condition | ATE HE / fixed (cm) | MAE common HE / fixed (m) | coverage HE / fixed | improves trajectory and map |
|---|---|---|---|---|---|
| fr1 k1 | Translation L5 | 1.592 / 7.546 | 0.0766 / 0.1605 | 1.0000 / 1.0000 | yes |
| fr1 k1 | Scale L4 | 1.698 / 1.410 | 0.0638 / 0.0832 | 1.0000 / 0.9999 | no |
| fr1 k1 | Yaw L4 | 1.277 / 0.733 | 0.0701 / 0.0900 | 1.0000 / 1.0000 | no |
| fr1 k2 | Translation L5 | 1.722 / 7.651 | 0.0769 / 0.1661 | 1.0000 / 1.0000 | yes |
| fr1 k2 | Scale L4 | 1.654 / 1.410 | 0.0649 / 0.0825 | 1.0000 / 0.9999 | no |
| fr1 k2 | Yaw L4 | 1.239 / 0.733 | 0.0677 / 0.0865 | 1.0000 / 1.0000 | no |
| fr3 k1 | Translation L5 | 4.294 / 12.291 | 0.2174 / 0.5947 | 1.0000 / 1.0000 | yes |
| fr3 k1 | Scale L4 | 4.024 / 2.377 | 0.1772 / 0.1949 | 1.0000 / 1.0000 | no |
| fr3 k1 | Yaw L4 | 2.904 / 2.439 | 0.1636 / 0.1816 | 1.0000 / 1.0000 | no |
| fr3 k2 | Translation L5 | 4.040 / 12.562 | 0.2228 / 0.5188 | 1.0000 / 1.0000 | yes |
| fr3 k2 | Scale L4 | 3.999 / 2.377 | 0.1677 / 0.1780 | 1.0000 / 1.0000 | no |
| fr3 k2 | Yaw L4 | 2.951 / 2.439 | 0.1755 / 0.1999 | 1.0000 / 1.0000 | no |

The claim holds for Translation L5 in all 4 pairs. For Scale L4 and Yaw L4 it does not hold in any pair: HE's ATE is
higher than `fixed`'s (e.g. fr1 k1 Scale L4 1.698 against 1.410 cm), although its depth MAE is lower. For Rotation L5
(centres correct in the input), rule 4 asks how well the centres were kept and the orientation recovered:

<!-- check:conf_rotl5 -->
| (scene, seed) | rot mean input (°) | rot mean H (°) | rot mean HE (°) | ATE input (cm) | ATE H (cm) | ATE HE (cm) | centre movement H (cm) | centre movement HE (cm) |
|---|---|---|---|---|---|---|---|---|
| fr1 k1 | 6.92 | 3.07 | 2.72 | 0.00 | 5.84 | 5.52 | 6.01 | 5.88 |
| fr1 k2 | 6.64 | 2.48 | 2.33 | 0.00 | 4.60 | 4.58 | 5.02 | 5.03 |
| fr3 k1 | 4.11 | 1.40 | 1.42 | 0.00 | 4.27 | 4.28 | 4.97 | 4.99 |
| fr3 k2 | 4.22 | 1.39 | 1.35 | 0.00 | 5.07 | 4.51 | 5.22 | 4.95 |

HE ends at ATE 4.28 to 5.52 cm although the input centres are exact (H 4.27 to 5.84 cm) and reduces rot mean from
6.92° / 6.64° (fr1) and 4.11° / 4.22° (fr3) to between 1.35° and 2.72°.

Sources of the two rule-4 tables: ATE and coverage from `<run>/eval_v2/val_summary.json`; common-support MAE from
`checks/s06_common_depth.json` (equal to `verdict.json` `claims_rule4`); input and final rot mean, ATE and centre
movement from the camera exports in `<run>/eval_v2/val_record.json` (`trajectory_exports`). The training times of the
cost rule are read by the bundle from `run_meta.json` (top-level `train_wall_s`, also stored as `cost.train_wall_s`), equal to
`cost.json` `train_wall_s` in all 116 trainings (`scripts/results_check.py` checks this).

**All paired differences** (HE − H on every cell; HE − fixed for P11 and ATE; the common-support ΔMAE from
`checks/s06_common_depth.json`, entries `HE_vs_H`):

<!-- check:conf_pairs -->
| (scene, seed) | Condition | HE − H ΔP01 (dB) | HE − H ΔP11 (dB) | HE − H ΔATE (cm) | HE − H Δrot mean (°) | HE − H ΔMAE common (m) | HE − fixed ΔP11 (dB) | HE − fixed ΔATE (cm) |
|---|---|---|---|---|---|---|---|---|
| fr1 k1 | Clean | -0.130 | +0.010 | +0.023 | +0.011 | +0.0007 | +1.213 | +1.129 |
| fr1 k1 | Rotation L5 | +0.360 | +0.517 | -0.314 | -0.354 | -0.0291 | +7.358 | +5.523 |
| fr1 k1 | Translation L5 | -0.215 | +0.008 | -0.008 | +0.019 | +0.0007 | +8.148 | -5.953 |
| fr1 k1 | Scale L4 | -0.139 | +0.008 | +0.050 | -0.009 | +0.0007 | +1.244 | +0.288 |
| fr1 k1 | Yaw L4 | +0.040 | +0.006 | +0.009 | -0.018 | +0.0003 | +1.660 | +0.544 |
| fr1 k1 | Exposure L5 | -0.081 | -0.012 | +0.010 | +0.020 | +0.0012 | +3.693 | +1.130 |
| fr1 k2 | Clean | -0.121 | -0.002 | +0.006 | +0.007 | -0.0003 | +1.243 | +1.126 |
| fr1 k2 | Rotation L5 | +0.026 | +0.308 | -0.023 | -0.152 | -0.0020 | +8.465 | +4.581 |
| fr1 k2 | Translation L5 | +0.011 | -0.000 | +0.007 | -0.009 | -0.0005 | +8.238 | -5.928 |
| fr1 k2 | Scale L4 | +0.203 | -0.006 | -0.033 | +0.002 | +0.0011 | +1.224 | +0.243 |
| fr1 k2 | Yaw L4 | +0.295 | +0.024 | -0.011 | -0.027 | -0.0030 | +1.695 | +0.506 |
| fr1 k2 | Exposure L5 | +0.215 | +0.001 | -0.007 | -0.024 | -0.0008 | +2.842 | +1.110 |
| fr3 k1 | Clean | -0.017 | +0.002 | +0.117 | -0.003 | -0.0067 | +0.757 | +1.743 |
| fr3 k1 | Rotation L5 | -0.116 | +0.114 | +0.010 | +0.016 | +0.0025 | +8.503 | +4.284 |
| fr3 k1 | Translation L5 | +0.520 | +0.239 | -0.357 | -0.127 | -0.0547 | +8.458 | -7.998 |
| fr3 k1 | Scale L4 | +0.071 | +0.256 | +0.068 | +0.012 | -0.0160 | +0.715 | +1.647 |
| fr3 k1 | Yaw L4 | -0.095 | -0.002 | +0.060 | -0.002 | +0.0116 | +1.091 | +0.464 |
| fr3 k1 | Exposure L5 | +0.245 | -0.013 | -0.208 | -0.029 | +0.0132 | +5.053 | +1.534 |
| fr3 k2 | Clean | -0.012 | +0.013 | -0.134 | -0.003 | +0.0020 | +0.736 | +1.673 |
| fr3 k2 | Rotation L5 | +0.347 | +0.551 | -0.557 | -0.035 | -0.0453 | +7.988 | +4.510 |
| fr3 k2 | Translation L5 | +0.396 | +0.450 | -0.196 | -0.026 | -0.0487 | +7.979 | -8.522 |
| fr3 k2 | Scale L4 | -0.069 | +0.079 | +0.088 | -0.028 | -0.0069 | +0.777 | +1.621 |
| fr3 k2 | Yaw L4 | +0.024 | -0.040 | +0.040 | +0.000 | +0.0162 | +1.265 | +0.512 |
| fr3 k2 | Exposure L5 | +0.387 | +0.497 | -0.607 | -0.065 | -0.0189 | +4.310 | +1.706 |

<!-- check:conf_means -->
| Condition | mean HE − H ΔP11 (dB) | mean ΔATE (cm) | mean Δrot mean (°) |
|---|---|---|---|
| Clean | +0.006 | +0.003 | +0.003 |
| Rotation L5 | +0.372 | -0.221 | -0.131 |
| Translation L5 | +0.174 | -0.139 | -0.036 |
| Scale L4 | +0.084 | +0.044 | -0.006 |
| Yaw L4 | -0.003 | +0.024 | -0.012 |
| Exposure L5 | +0.118 | -0.203 | -0.024 |

Rule 5 also asks for the trade-off where the image score rises but depth gets worse: e.g. fr3 k1 Rotation L5, HE − H ΔP11
+0.114 dB (one pair) with ΔMAE common +0.0025 m. The exposure cells are reported as they are; their HE − H differences (e.g. fr3 k2
+0.497 dB) are not counted as pose gain.

[RULE5] **Negative result (rule 5).** HE was the only screening candidate, and it is not confirmed. No method of this round passes cross-scene confirmation, so no pose-refinement strategy is selected for mapping. The test scores of §6 were opened after this verdict and are not used for any choice: no re-selection on test.

<!-- fig:fig_selection -->
![fig_selection](figures/fig_selection.png)

**Figure 6 (`fig_selection`).** Screening selection (plan §3.4, frozen rules; fr1 k0, reference H). (a) Rule 1 for the seven methods, one cell per item with its value: ΔP11 against H on each core condition (limit −0.2 dB, Clean −0.1 dB), ΔATE on Translation L5 (limit +0.2 cm) and the smallest Δcoverage over the core five (limit −1 pp); filled green = item passes, hatched with red bold value = item fails. Only HE passes rule 1; the six others all fail the Translation L5 ATE item, D and DE only narrowly (+0.231 and +0.222 cm; D also fails Rotation L5 P11). (b, c) Rule 2 for HE on Rotation L5: ATE below H − 0.2 cm (dashed) and mean rotation error not above H's (dashed); candidate = HE.
<!-- /fig -->

<!-- fig:fig_confirm -->
![fig_confirm](figures/fig_confirm.png)

**Figure 7 (`fig_confirm`).** Cross-scene confirmation (plan §3.5, rule 3): HE − H in each of the 4 (scene, seed) pairs for the three rules, with the rule limits (dashed). (a) ΔATE on Rotation L5 (≤ −0.2 cm), with the screening value of fr1 k0 (−0.621 cm, open diamond) and a grey band of ± the R0b difference between two H trainings of the same cell (0.293 cm); (b) ΔATE on Translation L5 (≤ +0.2 cm); (c) ΔP11 on Exposure L5 (≥ −0.2 dB). Hatched red = rule not met: fr1 k2 (−0.023 cm) and fr3 k1 (+0.010 cm) on Rotation L5, so the verdict is not confirmed; the Translation L5 and Exposure L5 rules are met in all four pairs.
<!-- /fig -->

## 6. Test (report only)

[TEST-ONCE] Test was scored once, after the last val decision: `outputs/test/pre_test_hashes.json` was written at 20:48:49 CET on 2026-12-15 (candidate `f667c7e9…`, verdict `20cd1217…`) before the first test score, and the decision files were unchanged afterwards.

All 172 models (screening 44, E1 56, confirmation 72), four cells on every test view (fr1 36, fr3 32), first attempt.
Trajectories are training-camera properties and equal the val values; only image scores are listed. No number in this
section enters a decision, a threshold or a selection.

Screening, P11 PSNR on test (fr1 k0):

<!-- check:test_scr -->
| Method | Clean | Rotation L5 | Translation L5 | Scale L4 | Yaw L4 |
|---|---|---|---|---|---|
| H | 23.31 | 19.79 | 23.19 | 23.35 | 23.31 |
| L | 23.35 | 14.40 | 19.95 | 23.39 | 23.35 |
| S | 23.34 | 19.78 | 20.15 | 23.37 | 23.36 |
| D | 23.31 | 19.27 | 23.06 | 23.35 | 23.33 |
| HE | 23.34 | 20.55 | 23.15 | 23.35 | 23.31 |
| LE | 23.34 | 14.04 | 19.92 | 23.37 | 23.35 |
| SE | 23.34 | 20.21 | 20.20 | 23.37 | 23.36 |
| DE | 23.33 | 20.25 | 23.11 | 23.36 | 23.31 |
| DOFrot | — | 19.94 | 18.65 | — | — |
| DOFtrans | — | 15.81 | 23.12 | — | — |

Experiment 1, round-1 H models, test means over seeds then scenes:

<!-- check:test_e1 -->
| Condition | P00 | P01 | P10 | P11 | P01 − P00 | P11 − P01 | P10 − P00 |
|---|---|---|---|---|---|---|---|
| Clean | 19.05 | 20.10 | 21.90 | 23.82 | +1.06 | +3.72 | +2.85 |
| Rotation L5 | 14.97 | 15.39 | 20.10 | 21.26 | +0.42 | +5.88 | +5.13 |
| Translation L5 | 17.57 | 18.32 | 21.52 | 23.18 | +0.76 | +4.86 | +3.95 |
| Scale L4 | 17.16 | 17.85 | 21.88 | 23.82 | +0.70 | +5.97 | +4.72 |
| Yaw L4 | 18.08 | 19.00 | 21.84 | 23.76 | +0.92 | +4.76 | +3.76 |
| Exposure L5 | 18.92 | 19.88 | 21.75 | 23.56 | +0.96 | +3.68 | +2.84 |

Confirmation, HE − H P11 on test per (scene, seed):

<!-- check:test_conf -->
| (scene, seed) | HE − H ΔP11 Clean | HE − H ΔP11 Rotation L5 | HE − H ΔP11 Translation L5 | HE − H ΔP11 Scale L4 | HE − H ΔP11 Yaw L4 | HE − H ΔP11 Exposure L5 |
|---|---|---|---|---|---|---|
| fr1 k1 | -0.015 | +0.563 | -0.005 | -0.028 | -0.000 | -0.015 |
| fr1 k2 | -0.009 | +0.436 | -0.016 | +0.006 | +0.015 | +0.014 |
| fr3 k1 | -0.010 | -0.177 | +0.573 | -0.655 | -0.086 | +0.123 |
| fr3 k2 | +0.063 | +0.101 | +0.324 | +0.031 | -0.108 | +0.276 |

## 7. Reproduction and noise

R0 and R0b compare the v2 retraining of H (fr1 k0) with the round-1 H model of the same cell, both scored by the v2 scorer
(tolerances 0.20 dB, 0.2 cm, 1 pp):

<!-- check:rep_r0 -->
| Comparison (v2 H − round-1 H re-scored) | ΔP11 (dB; ≤ 0.20) | ΔATE (cm; ≤ 0.2) | Δcoverage (pp; ≤ 1) | within tolerance |
|---|---|---|---|---|
| R0 fr1 Clean (T018 vs T017) | +0.018 | -0.002 | +0.000 | yes |
| R0b fr1 Rotation L5 (T019 vs T063) | +0.263 | +0.293 | +0.003 | no |
| R0b fr1 Translation L5 (T023 vs T065) | -0.025 | +0.028 | +0.000 | yes |
| R0b fr1 Scale L4 (T027 vs T067) | +0.017 | +0.049 | +0.000 | yes |
| R0b fr1 Yaw L4 (T028 vs T069) | -0.020 | +0.008 | +0.000 | yes |

- R0 (Clean) passes.
- [R0B] R0b Rotation L5 is outside tolerance: ΔP11 +0.263 dB, ΔATE +0.293 cm (report only; R0b on Translation L5, Scale L4 and Yaw L4 is within).

Confirmation k1 reproduction: v2 `fixed` / H k1 against the WP2 `fixed` / round-1 H k1 model of the same cell (P11
tolerance 0.20 dB fr1, 0.35 dB fr3; report only):

<!-- check:rep_k1 -->
| Scene | Condition | Method | ΔP11 (dB) | ΔATE (cm) | Δcoverage (pp) | P11 tolerance (dB) | within |
|---|---|---|---|---|---|---|---|
| fr1 | Clean | H | -0.018 | -0.021 | +0.00 | 0.20 | yes |
| fr1 | Clean | fixed | +0.009 | +0.000 | -0.00 | 0.20 | yes |
| fr1 | Scale L4 | H | -0.003 | -0.068 | -0.00 | 0.20 | yes |
| fr1 | Scale L4 | fixed | +0.016 | +0.000 | +0.00 | 0.20 | yes |
| fr1 | Yaw L4 | H | -0.010 | -0.001 | +0.00 | 0.20 | yes |
| fr1 | Yaw L4 | fixed | -0.004 | +0.000 | -0.00 | 0.20 | yes |
| fr1 | Exposure L5 | H | +0.010 | -0.015 | +0.00 | 0.20 | yes |
| fr1 | Exposure L5 | fixed | +0.006 | +0.000 | +0.01 | 0.20 | yes |
| fr1 | Rotation L5 | H | -0.179 | -0.197 | -0.00 | 0.20 | yes |
| fr1 | Rotation L5 | fixed | +0.037 | +0.000 | +0.00 | 0.20 | yes |
| fr1 | Translation L5 | H | -0.041 | -0.004 | +0.00 | 0.20 | yes |
| fr1 | Translation L5 | fixed | -0.015 | +0.000 | +0.00 | 0.20 | yes |
| fr3 | Clean | H | +0.042 | -0.011 | +0.00 | 0.35 | yes |
| fr3 | Clean | fixed | +0.275 | +0.000 | +0.00 | 0.35 | yes |
| fr3 | Scale L4 | H | -0.297 | +0.093 | +0.00 | 0.35 | yes |
| fr3 | Scale L4 | fixed | +0.010 | +0.000 | +0.00 | 0.35 | yes |
| fr3 | Yaw L4 | H | +0.033 | -0.015 | +0.00 | 0.35 | yes |
| fr3 | Yaw L4 | fixed | -0.006 | +0.000 | +0.00 | 0.35 | yes |
| fr3 | Exposure L5 | H | +0.083 | +0.058 | +0.00 | 0.35 | yes |
| fr3 | Exposure L5 | fixed | -0.429 | +0.000 | +0.00 | 0.35 | no |
| fr3 | Rotation L5 | H | -0.008 | +0.009 | +0.00 | 0.35 | yes |
| fr3 | Rotation L5 | fixed | -0.140 | +0.000 | +0.00 | 0.35 | yes |
| fr3 | Translation L5 | H | -0.283 | +0.320 | +0.00 | 0.35 | no |
| fr3 | Translation L5 | fixed | -0.290 | +0.000 | +0.00 | 0.35 | yes |

22 of 24 are within tolerance; outside are fr3 H Translation L5 (ΔATE +0.320 cm) and fr3 `fixed` Exposure L5 (ΔP11
−0.429 dB).

Smoke checks K2/K3 (s03): identical code paths are not bitwise reproducible on this GPU. The 11 H-configuration smokes form
three clusters, and the accepted rerun values are K2 1.296e-3 against 3.943e-4 (fail) and K3 2.465e-3 against 7.000e-3
(pass); both were judged GPU non-determinism and accepted under revision V1 (§9).

[HE-NOISE] HE's screening gain on Rotation L5 (ΔATE −0.621 cm against H) is only about 2.1 times the difference between two H trainings of the same cell (R0b +0.293 cm); with one seed in screening this is close to the one observed same-cell H–H difference.

## 8. Cost

Screening (fr1 k0; train and val-scoring wall time, peak reserved VRAM, final Gaussian count):

<!-- check:cost_scr -->
| Method | Runs | Train s, mean (min–max) | Val scoring s, mean | Peak VRAM reserved (MB) | Gaussians, mean | Gaussians, min–max |
|---|---|---|---|---|---|---|
| H | 5 | 559.8 (546.0–587.3) | 10.1 | 1530 | 201k | 189k–231k |
| L | 5 | 571.6 (547.2–584.0) | 10.1 | 1416 | 219k | 192k–243k |
| S | 5 | 571.6 (558.4–600.7) | 10.1 | 1522 | 211k | 186k–237k |
| D | 5 | 587.8 (551.4–730.3) | 10.1 | 1932 | 259k | 194k–507k |
| HE | 5 | 595.4 (587.4–613.2) | 10.1 | 1482 | 197k | 189k–205k |
| LE | 5 | 645.5 (585.2–794.1) | 10.2 | 2078 | 281k | 190k–554k |
| SE | 5 | 626.6 (594.9–725.9) | 10.1 | 1606 | 244k | 186k–403k |
| DE | 5 | 596.0 (588.7–617.0) | 10.1 | 1444 | 202k | 192k–226k |
| DOFrot | 2 | 559.7 (536.2–583.1) | 10.2 | 1506 | 204k | 182k–225k |
| DOFtrans | 2 | 585.1 (565.6–604.6) | 10.2 | 1556 | 250k | 210k–290k |

Training time of X+E relative to X (same cell):

<!-- check:cost_epair -->
| Pair | Clean | Rotation L5 | Translation L5 | Scale L4 | Yaw L4 |
|---|---|---|---|---|---|
| HE / H | +5.2 % | +4.4 % | +5.8 % | +8.1 % | +8.5 % |
| LE / L | +7.2 % | +36.0 % | +6.9 % | +7.0 % | +6.9 % |
| SE / S | +6.7 % | +20.8 % | +6.5 % | +6.6 % | +6.7 % |
| DE / D | +7.6 % | -15.5 % | +6.4 % | +6.9 % | +7.1 % |

The E term adds +4.4 to +8.5 % for HE and a median of +6.9 % over the 20 pairs. The outliers are on Rotation L5, where the
pair has different Gaussian counts: LE (+36.0 %, up to 554k Gaussians) and SE (+20.8 %) are slower, DE is faster (−15.5 %)
because D itself grew to 507k Gaussians. The term's own share of training time is 2.1–2.9 % (§4).

Confirmation (12 runs per scene and method):

<!-- check:cost_conf -->
| Scene | Method | Runs | Train s, mean (min–max) | Peak VRAM reserved (MB) | Gaussians, mean |
|---|---|---|---|---|---|
| fr1 | fixed | 12 | 516.0 (458.5–570.7) | 1530 | 226k |
| fr1 | H | 12 | 555.3 (542.1–575.6) | 1562 | 192k |
| fr1 | HE | 12 | 596.0 (575.6–614.7) | 1546 | 192k |
| fr3 | fixed | 12 | 523.2 (481.3–566.9) | 1274 | 244k |
| fr3 | H | 12 | 544.4 (529.7–553.6) | 1270 | 182k |
| fr3 | HE | 12 | 582.4 (566.5–593.9) | 1286 | 177k |

Match caches (CPU, first build): 8.97 to 9.78 s per key (§4); the fr1 shared cache is 9.35 s and enters the screening
cost of every E method. Scoring: 10.0–10.5 s per model on test; E1 re-scores 9.9 to 10.2 s each.

<!-- fig:fig_cost -->
![fig_cost](figures/fig_cost.png)

**Figure 8 (`fig_cost`).** Cost. (a–c) Screening (fr1 k0; number of runs in brackets): training time (mean, min–max), peak reserved VRAM (largest run) and final Gaussian count (mean, min–max); X+E hatched. (d) Training time of X+E relative to X per condition; median +6.9 %. The Rotation L5 outliers follow the Gaussian count (LE and SE slower, DE faster than D). (e) Confirmation cost rule: mean training time of H and of HE plus the first match-cache build (dark top; a few seconds, drawn in minutes like the bars), 12 runs each, against H × 1.2 (dashed): +9.0 % in fr1 and +8.8 % in fr3, so HE is not a high-cost control.
<!-- /fig -->

## 9. Deviations and events

Each item names where the evidence is.

- [V1] Revision V1 (after data, 2026-12-15): the s03 gate accepts the noise-limited K2/K3 smoke checks via `outputs/gate_s03_k23_accepted.json`, bound to the sha256 of the 12 input files of T002–T005; user decision "A吧". Evidence: plan §4.1, `DECISIONS.md` row V1, `orchestration/s03_report.md`.
- [ORDER] The s05 and s06 queue order follows the tracker order, not the order written in plan §4.3 / §4.5; every run is independent (own folder, seed and config), so no result is expected to depend on the order; with GPU non-determinism (§7) another order could still move single numbers by run-to-run amounts. Evidence: `formal_log.tsv`, `orchestration/s05_report.md`, `orchestration/s06_report.md`.
- [BUNDLE-E] The s06 queue and k2 folders used bundle `wp4v2_bundle_20261214e`, which differs from d only in `formal_v2/make_k2.py` (it compared the build keys `created` and `wall_s`; this made T117 fail once), its test and `CODE_VERSION.txt` (hence also `MANIFEST.sha256`); its `env.sh` still points to bundle d, so the s04–s06 trainings with their scorings, the 55 E1 re-scores of s05 (T062–T116) and the test scoring ran the bundle d code. The s03 v2 pre-runs (the v2 smokes, λ calibration T016, the RS re-score T017, R0 T018, with their val scoring) ran on bundle c (T018's `run_meta.json` names it; smoke T002 used the round-1 bundle on purpose); c differs from d in the gate/check code, the queue, `env.sh`, a test and `CODE_VERSION.txt`, not in training, scoring or calibration code (`CODE_CHANGES.md` §7). The per-step manifest checks verify d in s04–s05 and e (= d plus these files) in s06 and the test step. Score records name the scorer module, not the bundle. Evidence: `CODE_CHANGES.md` §8, `formal_log.tsv` rows T117.
- [POWER] A power cut at about 19:57 CET on 2026-12-15 interrupted T211 (fr3 k1 Exposure L5 HE); its partial run was moved to `outputs/prep/s06_set_aside/` and T211 was rerun once at 20:01:28 and ended ok. Evidence: `orchestration/s06_report.md`, `formal_log.tsv`, the last write of the interrupted attempt (`outputs/prep/s06_set_aside/fr3_exposure_1p19ev_k1_HE.poweroff_20261215_200116/train.log`, mtime 19:57:32 CET) and `logs/env/s06_reboot_check.txt`.
- [HASH-NULL] `condition_input_hash` is null in the `run_meta.json` of all 116 v2 trainings; the sha256 of the condition manifest is recorded instead. This loses the WP2-style single join key to the condition folder; the manifest and file hashes still pin the training inputs. Evidence: `orchestration/s04_report.md`, `<run>/run_meta.json`.
- [CACHE-TIME] The fr1 shared cache's first build time is 9.35 s in `match_cache/index.json` and `meta.json` (used here and in `candidate.json`), while the s03 report gave 9.25 s. Evidence: `match_cache/index.json`, `match_cache/<fr1 key>/meta.json`, `candidate.json`, `orchestration/s03_report.md`.
- [LAMBDA-HASH] The sha256 of `lambda.json` (and `e1_checks.json`, the K2/K3 input-hash list `checks/k23_inputs.json`, `plan.tsv`, the expected model list and the pre-test snapshot) is in the separate `outputs/test/pre_test_extra_hashes.json`, written at 20:48:36 CET, before the first test score; it is not in `pre_test_hashes.json`. Evidence: `orchestration/s06t_report.md`.
- [COST-JSON] Test scoring added `eval_wall_s["sealed_v2:test"]` to the `cost.json` of the 116 v2 trainings; no other field changed. Evidence: `orchestration/s06t_report.md`.
- [DRIVER] Every v2 run records driver 580.196.07 (from s04 on, also after the restart that followed the power cut); the root CLAUDE.md lists 580.178.04. Evidence: `<run>/run_meta.json` `versions.gpu_driver`, `orchestration/s06_report.md`.
- [S03-ATTEMPTS] s03 needed three attempts and four bundles before the final table: bundle `…20261214` failed at the first start (`formal_v2/queue.py` shadowed the stdlib), bundle `…b` failed in the λ calibration (attempt b, kept in `outputs/_s03_attempt_b/`), the s03 table was then rerun on bundle `…c` (attempt c, with K2/K3 smokes T003–T005 rerun after K3 failed), and bundle `…d` only changed the gate for V1. Evidence: `orchestration/s03_report.md`, `CODE_CHANGES.md` §5–§7.
- [S06T-POST] The first post-check of the test step failed because the two files rewritten by the queue's gate re-run (`checks/K23_acceptance.json`, `time` field only, and `logs/checks.log`, appended) were not yet in its list; with those two allowed (written before `pre_test_hashes.json`) it passes. Evidence: `checks/s06t_post_run1.json`, `checks/s06t_post.json`, `orchestration/s06t_report.md`.
- [WRITECHECK] Per-step write checks exist for s00, s03, s05 (from the s02 marker, so it covers s04), s06, the test step, s07 and s08; s01, s02 and s04 have no check of their own, and there are short unchecked intervals between one step's check and the next step's marker. A whole-period check in s09 (`logs/env/s09_fullcheck.txt`) finds no file newer than s00's start in `wp4`, `wp2v2`, `/data/vamr-va`, the env or nerfstudio. It is based on modification times.
- [D1–D28] The plan's interpretations and deviations D1–D28 (plan §8) apply unchanged; among them H ≡ round-1 `so3hi_exp_linear` with its defaults (D1), H retrained for screening (D5), no view bootstrap (D8), pair filter numbers (D9), all confirmation cells trained new (D14), the cost rule (D26, D27) and the conditions with translation error (D28).

## 10. Limitations

- [LIM-SCENE] Screening used one scene (fr1); the selected method failed in fr1 k2 and fr3 k1 and met the confirmation rules in fr1 k1 and fr3 k2, so it is not confirmed (§5).
- [LIM-SEED] Screening used one seed (k0): no interval, and differences near 0.2 cm are of the same order as the run-to-run spread (§7).
- [LIM-CONF] Confirmation has two seeds per (scene, condition); the verdict is per pair, not a statistical test.
- [LIM-NOISE] GPU non-determinism: same-seed reruns differ (K2/K3, R0b and the k1 reproduction, §7) by amounts comparable with the 0.2 cm and 0.2 dB thresholds of the rules.
- [LIM-VAL] Every decision used validation only; test was opened once at the end and is report only.
- Val views are correlated video frames; per-view numbers are not independent repeats.
- E1's statements are about round-1 H models; v2 H differs from them on fr1 Rotation L5 beyond tolerance (§7).

## 11. Files

- Run files: tool `wp4v2/outputs/` (mirror `wp4-v2-pose/remote-mirror/outputs/`): `<scene>/runs/<cond>_k<k>_<method>/`
  (`eval_v2/val_summary.json`, `eval_v2/val_record.json`, `eval_v2_snap/`, `sealed_v2/`, `cost.json`, `run_meta.json`,
  `v2rec/epi_log.tsv`), E1 re-scores `e1/<scene>/<cond>_k<k>_<method>/`, `candidate.json`, `verdict.json`,
  `e1_checks.json`, `lambda.json`, `match_cache/`, `checks/`, `test/`, `plan.tsv`, `formal_log.tsv`. In `plan.tsv` the
  candidate's confirmation rows are written `…_CAND`; they resolve to the `…_HE` run folders (`candidate.json`).
- s07 computation: `wp4v2/logs/env/s07_common_depth.json` (`scripts/s07_depth.py`).
- Earlier summaries: `refine-logs/s04_interim_table.md`, `s05_tables.md`, `s06_tables.md`, `s06t_test_tables.md`.
- Check: `scripts/results_check.py` → `refine-logs/RESULTS_CHECK.json`, `RESULTS_CHECK_negative.json`.
- Chinese version: `wp4-v2-pose/refine-logs/EXPERIMENT_RESULTS.md` (same numbers).
