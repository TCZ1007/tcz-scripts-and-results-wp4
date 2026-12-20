# WP4 formal results (local PSNR)

224 finished runs, repeats k = 0,1.

## Winner per degradation and level

Cell = winner and its gain over fixed in dB; plain = the methods are tied, the simplest is shown; * = see notes.

| kind | L1 | L2 | L3 | L4 | L5 | L6 |
|---|---|---|---|---|---|---|
| pose_rot | – | – | so3hi +1.81 | **so3hi+exp +5.72** | **so3hi+exp +8.03** | – |
| pose_trans | – | – | so3 +1.32 | so3 +4.10 | **so3hi+exp +8.39** | – |
| drift_scale | – | – | **so3hi+exp +0.80*** | so3 +0.54 | – | – |
| drift_yaw | – | – | so3 +0.53* | **so3hi+exp +1.15*** | – | – |
| blur | – | – | – | – | **so3hi+exp +0.79** | so3hi+exp +0.73 |
| exposure | – | – | – | **so3hi+exp +1.62** | **so3hi+exp +3.95** | – |
| noise | – | – | – | – | **so3hi+exp +1.23** | – |
| stride | – | **so3hi+exp +1.24** | – | – | – | – |

clean: so3 +0.61

## Notes

- drift_scale L3: map better, trajectory worse (ATE +1.68 cm)
- drift_yaw L3: map better, trajectory worse (ATE +0.74 cm)
- drift_yaw L4: map better, trajectory worse (ATE +0.54 cm)

Ties, missing methods and seed counts per cell: winners.csv.

## Gain over fixed / loss from own clean (dB)

Collapse = first level whose loss from clean exceeds 1 dB.

| kind | method | L1 | L2 | L3 | L4 | L5 | L6 | collapse |
|---|---|---|---|---|---|---|---|---|
| pose_rot | fixed | +0.00 / – | +0.00 / – | +0.00 / 1.19 | +0.00 / 4.97 | +0.00 / 9.61 | +0.00 / – | L3 |
| pose_rot | so3 | – | – | +1.73 / 0.07 | +5.44 / 0.14 | +3.04 / 7.18 | – | L5 |
| pose_rot | so3hi | – | – | +1.81 / -0.16 | +5.41 / 0.02 | +7.58 / 2.49 | – | L5 |
| pose_rot | so3hi+exp | – | – | +1.99 / 0.00 | +5.72 / 0.06 | +8.03 / 2.38 | – | L5 |
| pose_trans | fixed | +0.00 / – | +0.00 / – | +0.00 / 0.72 | +0.00 / 3.62 | +0.00 / 8.23 | +0.00 / – | L4 |
| pose_trans | so3 | – | – | +1.32 / 0.01 | +4.10 / 0.14 | +5.22 / 3.63 | – | L5 |
| pose_trans | so3hi | – | – | +1.33 / -0.15 | +4.22 / -0.14 | +7.96 / 0.73 | – | – |
| pose_trans | so3hi+exp | – | – | +1.51 / 0.02 | +4.31 / 0.11 | +8.39 / 0.65 | – | – |
| drift_scale | fixed | +0.00 / – | +0.00 / – | +0.00 / -0.02 | +0.00 / -0.06 | +0.00 / – | +0.00 / – | – |
| drift_scale | so3 | – | – | +0.59 / 0.00 | +0.54 / 0.02 | – | – | – |
| drift_scale | so3hi+exp | – | – | +0.80 / -0.01 | +0.73 / 0.01 | – | – | – |
| drift_yaw | fixed | +0.00 / – | +0.00 / – | +0.00 / -0.03 | +0.00 / 0.39 | +0.00 / – | +0.00 / – | – |
| drift_yaw | so3 | – | – | +0.53 / 0.06 | +0.92 / 0.08 | – | – | – |
| drift_yaw | so3hi+exp | – | – | +0.70 / 0.08 | +1.15 / 0.04 | – | – | – |
| blur | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / -0.24 | +0.00 / -0.22 | – |
| blur | so3hi+exp | – | – | – | – | +0.79 / -0.23 | +0.73 / -0.15 | – |
| blur | so3hi+exp+blur | – | – | – | – | +0.52 / -0.41 | +0.70 / -0.58 | – |
| exposure | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / 0.83 | +0.00 / 3.36 | +0.00 / – | L5 |
| exposure | exp | – | – | – | +1.04 / 0.07 | +3.48 / 0.16 | – | – |
| exposure | so3hi+exp | – | – | – | +1.62 / 0.01 | +3.95 / 0.22 | – | – |
| noise | fixed | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / 2.87 | +0.00 / – | L5 |
| noise | so3hi+exp | – | – | – | – | +1.23 / 2.45 | – | L5 |
| stride | fixed | +0.00 / – | +0.00 / 1.98 | +0.00 / – | +0.00 / – | +0.00 / – | +0.00 / – | L2 |
| stride | so3hi+exp | – | +1.24 / 1.54 | – | – | – | – | L2 |

## Critical point per method (first level more than 1 dB below the method's own clean, local PSNR)

Interval between tested levels (window only); per-level loss in dB.  WP2 = its own interval for fixed / so3 (aligned PSNR, all 6 levels, fr1 / fr3; from $WP2_ARCHIVE/outputs/<scene>/report_val_frozen/levels.csv).  Blur: PSNR does not drop, judge it by the LPIPS tables.

| kind | method | loss per level | critical point | WP2 fixed | WP2 so3 |
|---|---|---|---|---|---|
| pose_rot | fixed | L3 1.19, L4 4.97, L5 9.61 | <= L3 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3 | L3 0.07, L4 0.14, L5 7.18 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3hi | L3 -0.16, L4 0.02, L5 2.49 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_rot | so3hi+exp | L3 0.00, L4 0.06, L5 2.38 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | fixed | L3 0.72, L4 3.62, L5 8.23 | L3-L4 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3 | L3 0.01, L4 0.14, L5 3.63 | L4-L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3hi | L3 -0.15, L4 -0.14, L5 0.73 | > L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| pose_trans | so3hi+exp | L3 0.02, L4 0.11, L5 0.65 | > L5 | L3-L4 / L3-L4 | L4-L5 / L4-L5 |
| drift_scale | fixed | L3 -0.02, L4 -0.06 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_scale | so3 | L3 0.00, L4 0.02 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_scale | so3hi+exp | L3 -0.01, L4 0.01 | > L4 | L3-L4 / L3-L4 | L3-L4 / L3-L4 |
| drift_yaw | fixed | L3 -0.03, L4 0.39 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| drift_yaw | so3 | L3 0.06, L4 0.08 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| drift_yaw | so3hi+exp | L3 0.08, L4 0.04 | > L4 | L3-L4 / L3-L4 | L3-L4 / L4-L5 |
| blur | fixed | L5 -0.24, L6 -0.22 | > L6 | > L6 / > L6 | – / – |
| blur | so3hi+exp | L5 -0.23, L6 -0.15 | > L6 | > L6 / > L6 | – / – |
| blur | so3hi+exp+blur | L5 -0.41, L6 -0.58 | > L6 | > L6 / > L6 | – / – |
| exposure | fixed | L4 0.83, L5 3.36 | L4-L5 | L4-L5 / L4-L5 | – / – |
| exposure | exp | L4 0.07, L5 0.16 | > L5 | L4-L5 / L4-L5 | – / – |
| exposure | so3hi+exp | L4 0.01, L5 0.22 | > L5 | L4-L5 / L4-L5 | – / – |
| noise | fixed | L5 2.87 | <= L5 | L4-L5 / L4-L5 | – / – |
| noise | so3hi+exp | L5 2.45 | <= L5 | L4-L5 / L4-L5 | – / – |
| stride | fixed | L2 1.98 | <= L2 | L1-L2 / <= L1 | – / – |
| stride | so3hi+exp | L2 1.54 | <= L2 | L1-L2 / <= L1 | – / – |

## Cost per method (clean runs trained here; fixed / so3 = the stage-A retrains)

| method | runs | training min | peak GPU memory GiB | Gaussians (M) | parameters per frame |
|---|---|---|---|---|---|
| fixed | 2 | 8.9 | 0.91 | 0.24 | 0 |
| exp | 4 | 9.1 | 0.91 | 0.24 | 1 |
| so3 | 2 | 9.5 | 0.92 | 0.23 | 6 |
| so3hi | 4 | 9.0 | 0.90 | 0.20 | 6 |
| so3hi+exp | 4 | 9.2 | 0.90 | 0.19 | 7 |
| so3hi+exp+blur | 4 | 17.9 | 1.13 | 0.21 | 7 + 6, + 1 global |

## Side effects (clean and untargeted kinds; must not be below -0.1 dB)

none

## Motion-blur model: with it minus without it

| kind | level | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean |  | -0.46 | +0.000 | -0.38 |
| blur | L5 | -0.28 | -0.015 | +0.08 |
| blur | L6 | -0.03 | -0.037 | +0.62 |

## Pose learning rate: so3hi (1e-3) minus WP2's so3 (1e-4)

| kind | level | local PSNR | 95% | ATE so3 -> so3hi (cm) |
|---|---|---|---|---|
| clean |  | -0.15 | [-0.54, 0.01] | 0.74 -> 1.41 |
| pose_rot | L3 | +0.09 | [-0.00, 0.24] | 0.74 -> 1.44 |
| pose_rot | L4 | -0.04 | [-0.21, 0.08] | 0.99 -> 1.60 |
| pose_rot | L5 | +4.54 | [4.10, 4.98] | 3.91 -> 5.11 |
| pose_trans | L3 | +0.01 | [-0.04, 0.06] | 0.74 -> 1.38 |
| pose_trans | L4 | +0.12 | [-0.03, 0.41] | 0.81 -> 1.49 |
| pose_trans | L5 | +2.74 | [2.11, 3.37] | 5.67 -> 3.22 |

## Interaction of pose and exposure correction (dB, > 0 = more than additive)

- clean L0: +0.06

## Blur, sharpest third of the held-out images only (difference to fixed)

| level | method | local PSNR | local LPIPS | tto PSNR |
|---|---|---|---|---|
| clean | exp | +0.37 | -0.010 | +0.42 |
| clean | so3 | +1.10 | -0.041 | +2.03 |
| clean | so3hi | +0.70 | -0.028 | +1.85 |
| clean | so3hi+exp | +1.28 | -0.039 | +2.35 |
| clean | so3hi+exp+blur | +0.94 | -0.041 | +2.07 |
| blur L5 | so3hi+exp | +1.17 | -0.035 | +2.01 |
| blur L5 | so3hi+exp+blur | +1.07 | -0.052 | +2.24 |
| blur L6 | so3hi+exp | +1.03 | -0.031 | +1.60 |
| blur L6 | so3hi+exp+blur | +1.21 | -0.067 | +2.27 |
