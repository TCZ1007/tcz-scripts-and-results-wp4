# WP4 formal results (local PSNR)

116 finished runs, repeats k = 0.

## Winner per degradation and level

Cell = winner and its gain over fixed in dB; plain = the methods are tied, the simplest is shown; * = see notes.

| kind | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---|---|---|---|---|---|
| pose_rot | – | – | so3hi +1.72 | **so3hi+exp +5.75** | **so3hi+exp +8.25** | – |
| pose_trans | – | – | **so3hi+exp +1.55** | so3hi +4.21 | **so3hi+exp +8.27** | – |
| drift_scale | – | – | so3 +0.66* | **so3hi+exp +0.73*** | – | – |
| drift_yaw | – | – | **so3hi+exp +0.76*** | **so3hi+exp +1.22*** | – | – |
| blur | – | – | – | – | **so3hi+exp +0.78** | so3hi+exp +0.73 |
| exposure | – | – | – | **so3hi+exp +1.70** | **so3hi+exp +4.05** | – |
| noise | – | – | – | – | **so3hi+exp +1.23** | – |
| stride | – | **so3hi+exp +1.24** | – | – | – | – |

clean: so3 +0.59

## Notes

- drift_scale L3: map better, trajectory worse (ATE +0.57 cm)
- drift_scale L4: map better, trajectory worse (ATE +1.53 cm)
- drift_yaw L3: map better, trajectory worse (ATE +1.28 cm)
- drift_yaw L4: map better, trajectory worse (ATE +0.52 cm)

Ties, missing methods and seed counts per cell: winners.csv.

## Gain over fixed / loss from own clean (dB)

Collapse = first level whose loss from clean exceeds 1 dB.

| kind | method | L1 | L2 | L3 | L4 | L5 | L6 | collapse |
|---|---|---|---|---|---|---|---|---|
| pose_rot | fixed | +0.00 / – | +0.00 / – | +0.00 / 1.15 | +0.00 / 5.04 | +0.00 / 9.79 | +0.00 / – | L3 |
| pose_rot | so3 | – | – | +1.57 / 0.17 | +5.51 / 0.11 | +3.07 / 7.31 | – | L5 |
| pose_rot | so3hi | – | – | +1.72 / -0.03 | +5.39 / 0.20 | +7.70 / 2.64 | – | L5 |
| pose_rot | so3hi+exp | – | – | +1.91 / 0.02 | +5.75 / 0.06 | +8.25 / 2.32 | – | L5 |
| pose_trans | fixed | +0.00 / – | +0.00 / – | +0.00 / 0.79 | +0.00 / 3.63 | +0.00 / 8.20 | +0.00 / – | L4 |
| pose_trans | so3 | – | – | +1.31 / 0.06 | +3.95 / 0.27 | +5.21 / 3.58 | – | L5 |
| pose_trans | so3hi | – | – | +1.33 / 0.01 | +4.21 / -0.03 | +7.76 / 0.99 | – | – |
| pose_trans | so3hi+exp | – | – | +1.55 / 0.02 | +4.37 / 0.03 | +8.27 / 0.70 | – | – |
| drift_scale | fixed | +0.00 / – | +0.00 / – | +0.00 / 0.08 | +0.00 / -0.04 | +0.00 / – | +0.00 / – | – |
| drift_scale | so3 | – | – | +0.66 / 0.01 | +0.49 / 0.06 | – | – | – |
| drift_scale | so3hi+exp | – | – | +0.85 / 0.01 | +0.73 / 0.01 | – | – | – |
| drift_yaw | fixed | +0.00 / – | +0.00 / – | +0.00 / 0.02 | +0.00 / 0.48 | +0.00 / – | +0.00 / – | – |
| drift_yaw | so3 | – | – | +0.48 / 0.13 | +0.96 / 0.11 | – | – | – |
| drift_yaw | so3hi+exp | – | – | +0.76 / 0.03 | +1.22 / 0.04 | – | – | – |
| blur | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / -0.21 | +0.00 / -0.18 | – |
| blur | so3hi+exp | – | – | – | – | +0.78 / -0.21 | +0.73 / -0.14 | – |
| blur | so3hi+exp+blur | – | – | – | – | +0.51 / -0.42 | +0.74 / -0.61 | – |
| exposure | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / 0.95 | +0.00 / 3.57 | +0.00 / – | L5 |
| exposure | exp | – | – | – | +1.20 / -0.01 | +3.59 / 0.21 | – | – |
| exposure | so3hi+exp | – | – | – | +1.70 / 0.03 | +4.05 / 0.29 | – | – |
| noise | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / 2.92 | +0.00 / – | L5 |
| noise | so3hi+exp | – | – | – | – | +1.23 / 2.47 | – | L5 |
| stride | fixed | +0.00 / – | +0.00 / 2.03 | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | L2 |
| stride | so3hi+exp | – | +1.24 / 1.57 | – | – | – | – | L2 |

## Critical point per method (first level more than 1 dB below the method's own clean, local PSNR)

Interval between tested levels (window only); per-level loss in dB.  WP2 = its own interval for fixed / so3 (aligned PSNR, all 6 levels, fr1 / fr3; from $WP2_ARCHIVE/outputs/<scene>/report_val_frozen/levels.csv).  Blur: PSNR does not drop, judge it by the LPIPS tables.

| kind | method | loss per level | critical point | WP2 fixed | WP2 so3 |
|---|---|---|---|---|---|
| pose_rot | fixed | L3 1.15, L4 5.04, L5 9.79 | <= L3 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3 | L3 0.17, L4 0.11, L5 7.31 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3hi | L3 -0.03, L4 0.20, L5 2.64 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3hi+exp | L3 0.02, L4 0.06, L5 2.32 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | fixed | L3 0.79, L4 3.63, L5 8.20 | L3-L4 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3 | L3 0.06, L4 0.27, L5 3.58 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3hi | L3 0.01, L4 -0.03, L5 0.99 | > L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3hi+exp | L3 0.02, L4 0.03, L5 0.70 | > L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| drift_scale | fixed | L3 0.08, L4 -0.04 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_scale | so3 | L3 0.01, L4 0.06 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_scale | so3hi+exp | L3 0.01, L4 0.01 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_yaw | fixed | L3 0.02, L4 0.48 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| drift_yaw | so3 | L3 0.13, L4 0.11 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| drift_yaw | so3hi+exp | L3 0.03, L4 0.04 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| blur | fixed | L5 -0.21, L6 -0.18 | > L6 | > L6 / > L6 | – / – |
| blur | so3hi+exp | L5 -0.21, L6 -0.14 | > L6 | > L6 / > L6 | – / – |
| blur | so3hi+exp+blur | L5 -0.42, L6 -0.61 | > L6 | > L6 / > L6 | – / – |
| exposure | fixed | L4 0.95, L5 3.57 | L4-L5 | L4-L5 / L4-L5 | – / – |
| exposure | exp | L4 -0.01, L5 0.21 | > L5 | L4-L5 / L4-L5 | – / – |
| exposure | so3hi+exp | L4 0.03, L5 0.29 | > L5 | L4-L5 / L4-L5 | – / – |
| noise | fixed | L5 2.92 | <= L5 | L4-L5 / L4-L5 | – / – |
| noise | so3hi+exp | L5 2.47 | <= L5 | L4-L5 / L4-L5 | – / – |
| stride | fixed | L2 2.03 | <= L2 | L1-L2 / <= L1 | – / – |
| stride | so3hi+exp | L2 1.57 | <= L2 | L1-L2 / <= L1 | – / – |

## Cost per method (clean runs trained here; fixed / so3 = the stage-A retrains)

| method | runs | training min | peak GPU memory GiB | Gaussians (M) | parameters per frame |
|---|---|---|---|---|---|
| fixed | 2 | 8.9 | 0.91 | 0.24 | 0 |
| exp | 2 | 9.1 | 0.91 | 0.24 | 1 |
| so3 | 2 | 9.5 | 0.92 | 0.23 | 6 |
| so3hi | 2 | 9.1 | 0.90 | 0.20 | 6 |
| so3hi+exp | 2 | 9.2 | 0.91 | 0.20 | 7 |
| so3hi+exp+blur | 2 | 17.9 | 1.13 | 0.21 | 7 + 6, + 1 global |

## Side effects (clean and untargeted kinds; must not be below -0.1 dB)

none

## Motion-blur model: with it minus without it

| kind | level | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean |  | -0.47 | +0.000 | -0.41 |
| blur | L5 | -0.27 | -0.016 | +0.07 |
| blur | L6 | +0.00 | -0.038 | +0.66 |

## Pose learning rate: so3hi (1e-3) minus WP2's so3 (1e-4)

| kind | level | local PSNR | 95% | ATE so3 -> so3hi (cm) |
|---|---|---|---|---|
| clean |  | -0.04 | [-0.09, 0.00] | 0.74 -> 1.39 |
| pose_rot | L3 | +0.16 | [0.01, 0.35] | 0.75 -> 1.38 |
| pose_rot | L4 | -0.12 | [-0.36, 0.07] | 1.01 -> 1.63 |
| pose_rot | L5 | +4.63 | [4.12, 5.17] | 3.84 -> 4.94 |
| pose_trans | L3 | +0.01 | [-0.06, 0.11] | 0.74 -> 1.37 |
| pose_trans | L4 | +0.26 | [0.02, 0.69] | 0.79 -> 1.45 |
| pose_trans | L5 | +2.55 | [1.80, 3.31] | 5.67 -> 3.16 |

## Interaction of pose and exposure correction (dB, > 0 = more than additive)

- clean L0: -0.00

## Blur, sharpest third of the held-out images only (difference to fixed)

| level | method | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean | exp | +0.18 | -0.005 | +0.27 |
| clean | so3 | +0.92 | -0.037 | +1.88 |
| clean | so3hi | +0.87 | -0.029 | +1.73 |
| clean | so3hi+exp | +1.12 | -0.034 | +2.22 |
| clean | so3hi+exp+blur | +0.77 | -0.037 | +1.95 |
| blur L5 | so3hi+exp | +1.20 | -0.034 | +2.02 |
| blur L5 | so3hi+exp+blur | +1.11 | -0.052 | +2.27 |
| blur L6 | so3hi+exp | +1.03 | -0.030 | +1.59 |
| blur L6 | so3hi+exp+blur | +1.27 | -0.068 | +2.38 |
