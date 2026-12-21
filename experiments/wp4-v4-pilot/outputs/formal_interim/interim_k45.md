# Interim k4/k5 scores (FROZEN_RULES section 11; 2 seeds, interim, no verdicts)

Validation views, N score (neutral exposure, given reference poses). Δ = arm − reference, per seed; mean per scene. Pending = not trained or not scored yet.

## B3 - X

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +3.99 | +4.10 | **+4.04** | +5.29 | +4.72 | **+5.01** |
| trans | +3.04 | +2.16 | **+2.60** | +3.35 | +2.94 | **+3.14** |
| mixed | +1.15 | +1.11 | **+1.13** | +2.73 | +2.96 | **+2.85** |

## B3 - Robust

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | -0.04 | +0.29 | **+0.12** | +0.39 | -0.31 | **+0.04** |
| trans | +0.36 | +0.02 | **+0.19** | +0.18 | -0.19 | **-0.01** |
| mixed | +0.21 | +0.12 | **+0.17** | +0.38 | +0.26 | **+0.32** |

## Robust - X

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +4.03 | +3.81 | **+3.92** | +4.90 | +5.03 | **+4.97** |
| trans | +2.68 | +2.14 | **+2.41** | +3.17 | +3.13 | **+3.15** |
| mixed | +0.95 | +0.99 | **+0.97** | +2.35 | +2.70 | **+2.53** |

## Frozen - X

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| clean | -1.67 | -1.69 | **-1.68** | -1.73 | -1.77 | **-1.75** |
| exposure | +0.28 | +0.82 | **+0.55** | +1.87 | +1.64 | **+1.75** |

## X - X@clean (degradation loss)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | -9.90 | -9.92 | **-9.91** | -8.83 | -8.96 | **-8.89** |
| trans | -7.02 | -7.11 | **-7.07** | -8.01 | -8.67 | **-8.34** |
| mixed | -5.44 | -5.77 | **-5.61** | -6.18 | -6.69 | **-6.44** |
| exposure | -2.04 | -2.45 | **-2.25** | -4.27 | -3.46 | **-3.87** |
| scale | -5.46 | -5.42 | **-5.44** | -5.91 | -6.01 | **-5.96** |
| yaw | -3.65 | -3.59 | **-3.62** | -5.25 | -5.32 | **-5.28** |
| blur | +0.16 | +0.07 | **+0.11** | +0.18 | +0.07 | **+0.13** |

## E1 - X

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| clean | -0.31 | -0.36 | **-0.34** | -0.88 | -1.02 | **-0.95** |
| exposure | -0.03 | -0.03 | **-0.03** | -0.23 | -0.84 | **-0.54** |
| scale | -0.12 | -0.13 | **-0.13** | +0.13 | +0.22 | **+0.17** |
| yaw | +3.36 | +3.29 | **+3.33** | +4.06 | +4.30 | **+4.18** |
| blur | -0.07 | +0.01 | **-0.03** | -0.83 | -0.89 | **-0.86** |

## E1-dz - X

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| clean | +0.00 | +0.00 | **+0.00** | +0.00 | +0.00 | **+0.00** |
| exposure | +0.00 | +0.00 | **+0.00** | +0.00 | +0.00 | **+0.00** |
| scale | +0.00 | +0.00 | **+0.00** | +0.00 | +0.00 | **+0.00** |
| yaw | +3.36 | +3.29 | **+3.33** | +4.06 | +4.30 | **+4.18** |
| blur | +0.00 | +0.00 | **+0.00** | +0.00 | +0.00 | **+0.00** |

## Robust - X on Clean (section 12)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| clean | -3.99 | -4.01 | **-4.00** | -3.12 | -3.06 | **-3.09** |

## B3 - Robust on Clean (section 12; B3 = X there)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| clean | +3.99 | +4.01 | **+4.00** | +3.12 | +3.06 | **+3.09** |

## B3s - B3 (section 16, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +0.08 | -0.09 | **-0.00** | -0.97 | +0.02 | **-0.48** |
| trans | +0.18 | +1.14 | **+0.66** | +0.65 | +1.22 | **+0.94** |
| mixed | +1.19 | +1.31 | **+1.25** | +0.05 | -0.03 | **+0.01** |

## B3s - X (section 16, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +4.08 | +4.01 | **+4.04** | +4.32 | +4.74 | **+4.53** |
| trans | +3.21 | +3.30 | **+3.26** | +4.00 | +4.16 | **+4.08** |
| mixed | +2.34 | +2.42 | **+2.38** | +2.78 | +2.94 | **+2.86** |

## B3s - Robust (section 16, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +0.05 | +0.20 | **+0.12** | -0.58 | -0.29 | **-0.44** |
| trans | +0.53 | +1.15 | **+0.84** | +0.83 | +1.03 | **+0.93** |
| mixed | +1.40 | +1.43 | **+1.42** | +0.43 | +0.24 | **+0.33** |

## B3h - B3 (section 17, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +0.00 | +0.00 | **+0.00** | +0.00 | +0.00 | **+0.00** |
| trans | +0.18 | +1.14 | **+0.66** | +0.65 | +1.22 | **+0.94** |
| mixed | +1.19 | +1.31 | **+1.25** | +0.05 | -0.03 | **+0.01** |

## B3h - X (section 17, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +3.99 | +4.10 | **+4.04** | +5.29 | +4.72 | **+5.01** |
| trans | +3.21 | +3.30 | **+3.26** | +4.00 | +4.16 | **+4.08** |
| mixed | +2.34 | +2.42 | **+2.38** | +2.78 | +2.94 | **+2.86** |

## E1q - B3h on pure jitter (section 20, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | -0.30 | -1.11 | **-0.70** | -0.23 | +0.00 | **-0.12** |
| trans | +0.00 | +0.00 | **+0.00** | -0.26 | +0.27 | **+0.01** |
| mixed | +0.00 | +0.00 | **+0.00** | -1.25 | +0.00 | **-0.62** |

## E1q - X on pure jitter (section 20, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| rot | +3.69 | +2.99 | **+3.34** | +5.06 | +4.72 | **+4.89** |
| trans | +3.21 | +3.30 | **+3.26** | +3.74 | +4.43 | **+4.09** |
| mixed | +2.34 | +2.42 | **+2.38** | +1.53 | +2.94 | **+2.24** |

## X - X@clean on drift_trans (degradation loss, section 18.5)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| dtrans | -5.68 | -5.79 | **-5.74** | -6.21 | -6.66 | **-6.43** |

## E1-dz - X on drift_trans (current pipeline, section 18.5)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| dtrans | +0.42 | +0.77 | **+0.60** | +0.00 | -0.36 | **-0.18** |

## E1t - X on drift_trans (C1g, section 18.5, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| dtrans | +0.54 | +0.88 | **+0.71** | +0.55 | +2.53 | **+1.54** |

## E1t - E1-dz on drift_trans (section 18.5, post-hoc)

| condition | fr1 k4 | fr1 k5 | fr1 mean | fr3 k4 | fr3 k5 | fr3 mean |
|---|---|---|---|---|---|---|
| dtrans | +0.12 | +0.11 | **+0.12** | +0.55 | +2.89 | **+1.72** |

## Frozen: extra exposure scores (reported only; never decide)

| run | N | I | S | I−inj |
|---|---|---|---|---|
| fr1_clean_k4_frozen | 20.70 | 22.57 | 22.55 | 22.57 |
| fr1_exposure_1p27ev_k4_frozen | 20.61 | 17.58 | 20.61 | 22.46 |
| fr3_clean_k4_frozen | 21.67 | 23.71 | 23.72 | 23.71 |
| fr3_exposure_1p19ev_k4_frozen | 21.00 | 19.47 | 21.00 | 23.12 |
| fr1_clean_k5_frozen | 20.70 | 22.55 | 22.53 | 22.55 |
| fr1_exposure_1p27ev_k5_frozen | 20.76 | 17.53 | 21.18 | 22.49 |
| fr3_clean_k5_frozen | 21.71 | 23.61 | 23.62 | 23.61 |
| fr3_exposure_1p19ev_k5_frozen | 21.66 | 18.45 | 21.66 | 23.50 |

## E1-dz choices (|omega| from the E1 solves; threshold 0.5 deg)

- fr1_clean_k4_e1: |omega| = 0.184 deg -> X (input kept)
- fr1_exposure_1p27ev_k4_e1: |omega| = 0.135 deg -> X (input kept)
- fr1_drift_scale_1p62pct_k4_e1: |omega| = 0.236 deg -> X (input kept)
- fr1_drift_yaw_0p165degpm_k4_e1: |omega| = 1.349 deg -> E1
- fr1_blur_0p032s_k4_e1: |omega| = 0.072 deg -> X (input kept)
- fr3_clean_k4_e1: |omega| = 0.310 deg -> X (input kept)
- fr3_exposure_1p19ev_k4_e1: |omega| = 0.309 deg -> X (input kept)
- fr3_drift_scale_1p15pct_k4_e1: |omega| = 0.305 deg -> X (input kept)
- fr3_drift_yaw_0p0981degpm_k4_e1: |omega| = 2.437 deg -> E1
- fr3_blur_0p0321s_k4_e1: |omega| = 0.314 deg -> X (input kept)
- fr1_clean_k5_e1: |omega| = 0.186 deg -> X (input kept)
- fr1_exposure_1p27ev_k5_e1: |omega| = 0.099 deg -> X (input kept)
- fr1_drift_scale_1p62pct_k5_e1: |omega| = 0.237 deg -> X (input kept)
- fr1_drift_yaw_0p165degpm_k5_e1: |omega| = 1.347 deg -> E1
- fr1_blur_0p032s_k5_e1: |omega| = 0.076 deg -> X (input kept)
- fr3_clean_k5_e1: |omega| = 0.311 deg -> X (input kept)
- fr3_exposure_1p19ev_k5_e1: |omega| = 0.300 deg -> X (input kept)
- fr3_drift_scale_1p15pct_k5_e1: |omega| = 0.308 deg -> X (input kept)
- fr3_drift_yaw_0p0981degpm_k5_e1: |omega| = 2.440 deg -> E1
- fr3_blur_0p0321s_k5_e1: |omega| = 0.312 deg -> X (input kept)
