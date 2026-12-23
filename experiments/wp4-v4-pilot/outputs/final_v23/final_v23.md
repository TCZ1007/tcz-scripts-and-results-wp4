# Final experiment (rules section 23), validation, 2026-12-23T10:31:28

PSNR deltas in dB; P for gain configurations, N for plain ones. Verdicts only where all 3 seeds exist in both scenes (holds / holds in reverse / maintained / undecided; 'k6 ok' = k6 confirms the direction).


## 1 B vs Frozen

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| rot5 | +3.80 / +3.68 / +3.69 | +4.64 / +4.55 / +5.49 | +3.69 / +4.64 | holds, k6 ok |
| trans5 | +3.23 / +3.24 / +3.00 | +4.16 / +4.16 / +3.13 | +3.23 / +4.16 | holds, k6 ok |
| mix5 | +3.79 / +4.63 / +4.44 | +4.35 / +3.78 / +4.52 | +4.44 / +4.35 | holds, k6 ok |
| yaw4 | +3.40 / +3.38 / +3.42 | +4.48 / +4.37 / +4.40 | +3.40 / +4.40 | holds, k6 ok |
| yaw5 | +8.70 / +8.66 / +8.71 | +8.58 / +8.50 / +8.47 | +8.70 / +8.50 | holds, k6 ok |
| dtr4 | +0.56 / +0.89 / +2.29 | +0.56 / +2.57 / +0.14 | +0.89 / +0.56 | holds, k6 ok |
| dtr5 | +0.21 / +0.67 / +3.14 | +0.09 / +2.08 / -0.01 | +0.67 / +0.09 | maintained, k6 ok |
| exp5 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| blur6 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - nf | +6.05 / +5.66 / +5.96 | +5.82 / +5.51 / +5.39 | +5.96 / +5.51 | holds, k6 ok |
| rot5: B - nf | +3.59 / +3.27 / +2.70 | +2.41 / +4.24 / +3.53 | +3.27 / +3.53 | holds, k6 ok |
| trans5: B - nf | +3.89 / +3.20 / +3.85 | +3.43 / +3.20 / +2.29 | +3.85 / +3.20 | holds, k6 ok |
| mix5: B - nf | +3.49 / +3.25 / +2.78 | +3.94 / +3.86 / +3.18 | +3.25 / +3.86 | holds, k6 ok |
| clean: B - external | +9.61 / +9.14 / +9.33 | +4.34 / +4.13 / +4.55 | +9.33 / +4.34 | holds, k6 ok |
| rot5: B - external | +3.59 / +3.09 / +3.28 | -0.63 / -0.14 / +0.62 | +3.28 / -0.14 | maintained, k6 ok |
| trans5: B - external | +5.36 / +5.72 / +3.74 | +2.37 / +0.69 / -2.17 | +5.36 / +0.69 | maintained, k6 NOT ok |
| mix5: B - external | +2.83 / +3.28 / +1.99 | +1.04 / -1.13 / -2.85 | +2.83 / -1.13 | undecided, k6 ok |
| yaw4: B - external | +8.48 / +8.42 / +8.13 | +5.16 / +5.08 / +5.35 | +8.42 / +5.16 | holds, k6 ok |
| dtr4: B - external | +5.00 / +4.56 / +8.51 | -0.66 / +3.03 / -0.43 | +5.00 / -0.43 | undecided, k6 NOT ok |

## 4 exposure

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| exp5: Frozen (gain, P) - plain (N) | +0.78 / +1.15 / – | +2.69 / +1.87 / – | +0.97 / +2.28 | pending |
| clean: Frozen (gain, P) - plain (N) | +0.20 / +0.17 / – | +0.25 / +0.10 / – | +0.18 / +0.18 | pending |

## 4 exposure (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - B plain | +0.20 / +0.17 / – | +0.25 / +0.10 / – | +0.18 / +0.18 | report only |
| rot5: B - B plain | +0.04 / +0.03 / – | +0.01 / +0.03 / – | +0.04 / +0.02 | report only |
| trans5: B - B plain | +0.10 / +0.09 / – | +0.11 / +0.03 / – | +0.10 / +0.07 | report only |
| exp5: B - B plain | +0.78 / +1.15 / – | +2.69 / +1.87 / – | +0.97 / +2.28 | report only |

## 5 blur

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| blur6 Frozen - clean Frozen | +0.13 / +0.12 / +0.15 | +0.06 / +0.15 / +0.16 | +0.13 / +0.15 | report only |

## 7 analysis arm (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| trans5: e1qs - B | +0.00 / +0.00 / +0.00 | – / – / – | +0.00 / – | report only |

## P before and after the metering fix (rule 23.19, post hoc)

Before the fix the training views of Y-package runs (B, analysis arm, B3, Robust, external) and of Method A were metered at the input poses X instead of the poses the model was trained with. Verdicts above use the fixed P.

| comparison | median before fr1 / fr3 | verdict before | median after fr1 / fr3 | verdict after |
|---|---|---|---|---|
| rot5 | +3.68 / +4.61 | holds, k6 ok | +3.69 / +4.64 | holds, k6 ok |
| trans5 | +3.22 / +4.09 | holds, k6 ok | +3.23 / +4.16 | holds, k6 ok |
| mix5 | +4.44 / +4.32 | holds, k6 ok | +4.44 / +4.35 | holds, k6 ok |
| yaw4 | +3.39 / +4.38 | holds, k6 ok | +3.40 / +4.40 | holds, k6 ok |
| yaw5 | +8.53 / +8.29 | holds, k6 ok | +8.70 / +8.50 | holds, k6 ok |
| dtr4 | +0.90 / +0.57 | holds, k6 ok | +0.89 / +0.56 | holds, k6 ok |
| dtr5 | +0.67 / +0.09 | maintained, k6 ok | +0.67 / +0.09 | maintained, k6 ok |
| clean: B - nf | +5.96 / +5.51 | holds, k6 ok | +5.96 / +5.51 | holds, k6 ok |
| rot5: B - nf | +3.26 / +3.51 | holds, k6 ok | +3.27 / +3.53 | holds, k6 ok |
| trans5: B - nf | +3.86 / +3.19 | holds, k6 ok | +3.85 / +3.20 | holds, k6 ok |
| mix5: B - nf | +3.25 / +3.83 | holds, k6 ok | +3.25 / +3.86 | holds, k6 ok |
| clean: B - external | +9.34 / +4.34 | holds, k6 ok | +9.33 / +4.34 | holds, k6 ok |
| rot5: B - external | +3.29 / -0.14 | maintained, k6 ok | +3.28 / -0.14 | maintained, k6 ok |
| trans5: B - external | +5.36 / +0.69 | maintained, k6 NOT ok | +5.36 / +0.69 | maintained, k6 NOT ok |
| mix5: B - external | +2.83 / -1.10 | undecided, k6 ok | +2.83 / -1.13 | undecided, k6 ok |
| yaw4: B - external | +8.40 / +5.13 | holds, k6 ok | +8.42 / +5.16 | holds, k6 ok |
| dtr4: B - external | +5.00 / -0.41 | undecided, k6 NOT ok | +5.00 / -0.43 | undecided, k6 NOT ok |
| rot5: B - B plain | +0.02 / -0.02 | report only | +0.04 / +0.02 | report only |
| trans5: B - B plain | +0.08 / +0.04 | report only | +0.10 / +0.07 | report only |

## 6 no-amplification test (L5)

| combination | pose gain diff (median fr1 / fr3) | exposure gain diff | trajectory diff cm / deg | verdict |
|---|---|---|---|---|
| mix5+exp5 | – / – | – / – | – cm, – deg / – cm, – deg | pending |
| mix5+blur6 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| yaw5+exp5 | – / – | – / – | – cm, – deg / – cm, – deg | pending |
| yaw5+blur6 | – / – | n/a | – cm, – deg / – cm, – deg | pending |

## Per-run metrics

| condition | config | scene | k | PSNR | score | N | SSIM | LPIPS | depth MAE mm | centre RMSE cm | rot RMS deg | ATE SE(3) cm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clean | e1s | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | 0.00 | 0.01 | 0.00 |
| clean | ext | fr1 | 4 | 12.96 | P | 12.73 | 0.482 | 0.424 | 107.8 | 12.48 | 8.62 | 10.82 |
| clean | ext | fr1 | 5 | 13.42 | P | 13.10 | 0.507 | 0.383 | 92.2 | 1.97 | 1.90 | 1.97 |
| clean | ext | fr1 | 6 | 13.22 | P | 12.96 | 0.487 | 0.408 | 106.8 | 12.03 | 8.53 | 10.50 |
| clean | ext | fr3 | 4 | 19.32 | P | 18.15 | 0.671 | 0.205 | 179.5 | 1.24 | 0.62 | 1.24 |
| clean | ext | fr3 | 5 | 19.45 | P | 18.54 | 0.667 | 0.199 | 179.5 | 1.04 | 0.60 | 1.04 |
| clean | ext | fr3 | 6 | 19.07 | P | 18.21 | 0.655 | 0.206 | 177.9 | 1.00 | 0.65 | 1.00 |
| clean | frozen | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | 0.00 | 0.01 | 0.00 |
| clean | frozen | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | 0.00 | 0.01 | 0.00 |
| clean | frozen | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | 0.00 | 0.01 | 0.00 |
| clean | frozen | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | 0.00 | 0.01 | 0.00 |
| clean | frozen | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | 0.00 | 0.01 | 0.00 |
| clean | frozen | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | 0.00 | 0.01 | 0.00 |
| clean | nf | fr1 | 4 | 16.52 | P | 15.89 | 0.601 | 0.243 | 87.4 | 2.02 | 0.80 | 1.13 |
| clean | nf | fr1 | 5 | 16.90 | P | 16.21 | 0.617 | 0.233 | 84.7 | 2.01 | 0.79 | 1.12 |
| clean | nf | fr1 | 6 | 16.59 | P | 15.96 | 0.604 | 0.240 | 85.9 | 1.99 | 0.80 | 1.12 |
| clean | nf | fr3 | 4 | 17.84 | P | 17.21 | 0.628 | 0.241 | 177.1 | 2.27 | 0.44 | 1.69 |
| clean | nf | fr3 | 5 | 18.07 | P | 17.40 | 0.636 | 0.237 | 191.8 | 2.23 | 0.44 | 1.64 |
| clean | nf | fr3 | 6 | 18.24 | P | 17.54 | 0.638 | 0.233 | 175.8 | 2.32 | 0.43 | 1.68 |
| clean | plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | 0.00 | 0.01 | 0.00 |
| clean | robust_plain | fr1 | 4 | 18.38 | N | 18.38 | 0.654 | 0.231 | 78.6 | 2.39 | 1.29 | 2.31 |
| clean | robust_plain | fr1 | 5 | 18.38 | N | 18.38 | 0.655 | 0.234 | 77.7 | 2.44 | 1.32 | 2.34 |
| clean | robust_plain | fr3 | 4 | 20.29 | N | 20.29 | 0.695 | 0.221 | 212.0 | 1.85 | 0.77 | 1.85 |
| clean | robust_plain | fr3 | 5 | 20.42 | N | 20.42 | 0.698 | 0.219 | 201.5 | 1.83 | 0.77 | 1.82 |
| rot5 | e1s | fr1 | 4 | 16.59 | P | 15.94 | 0.610 | 0.347 | 109.1 | 0.00 | 1.51 | 0.00 |
| rot5 | e1s | fr1 | 5 | 16.51 | P | 15.90 | 0.602 | 0.349 | 95.4 | 0.00 | 1.44 | 0.00 |
| rot5 | e1s | fr1 | 6 | 16.50 | P | 15.89 | 0.601 | 0.328 | 96.9 | 0.00 | 1.40 | 0.00 |
| rot5 | e1s | fr3 | 4 | 18.91 | P | 18.03 | 0.647 | 0.249 | 188.8 | 0.00 | 0.75 | 0.00 |
| rot5 | e1s | fr3 | 5 | 19.29 | P | 18.34 | 0.660 | 0.241 | 193.4 | 0.00 | 0.72 | 0.00 |
| rot5 | e1s | fr3 | 6 | 19.68 | P | 18.68 | 0.676 | 0.241 | 188.6 | 0.00 | 0.73 | 0.00 |
| rot5 | e1s_plain | fr1 | 4 | 16.55 | N | 16.55 | 0.609 | 0.353 | 107.8 | 0.00 | 1.51 | 0.00 |
| rot5 | e1s_plain | fr1 | 5 | 16.48 | N | 16.48 | 0.602 | 0.355 | 97.2 | 0.00 | 1.44 | 0.00 |
| rot5 | e1s_plain | fr3 | 4 | 18.90 | N | 18.90 | 0.647 | 0.253 | 199.5 | 0.00 | 0.75 | 0.00 |
| rot5 | e1s_plain | fr3 | 5 | 19.26 | N | 19.26 | 0.659 | 0.247 | 217.8 | 0.00 | 0.72 | 0.00 |
| rot5 | ext | fr1 | 4 | 13.00 | P | 12.76 | 0.482 | 0.424 | 117.6 | 12.48 | 8.62 | 10.82 |
| rot5 | ext | fr1 | 5 | 13.42 | P | 13.11 | 0.507 | 0.383 | 89.1 | 1.97 | 1.90 | 1.97 |
| rot5 | ext | fr1 | 6 | 13.22 | P | 12.97 | 0.487 | 0.408 | 112.7 | 12.03 | 8.53 | 10.50 |
| rot5 | ext | fr3 | 4 | 19.53 | P | 18.62 | 0.672 | 0.198 | 173.5 | 1.24 | 0.62 | 1.24 |
| rot5 | ext | fr3 | 5 | 19.44 | P | 18.48 | 0.667 | 0.199 | 169.9 | 1.04 | 0.60 | 1.04 |
| rot5 | ext | fr3 | 6 | 19.06 | P | 18.21 | 0.656 | 0.205 | 178.0 | 1.00 | 0.65 | 1.00 |
| rot5 | frozen | fr1 | 4 | 12.79 | P | 12.30 | 0.507 | 0.584 | 415.1 | 0.00 | 7.04 | 0.00 |
| rot5 | frozen | fr1 | 5 | 12.84 | P | 12.30 | 0.500 | 0.584 | 432.6 | 0.00 | 7.50 | 0.00 |
| rot5 | frozen | fr1 | 6 | 12.81 | P | 12.30 | 0.514 | 0.600 | 426.3 | 0.00 | 7.13 | 0.00 |
| rot5 | frozen | fr3 | 4 | 14.26 | P | 14.15 | 0.518 | 0.602 | 802.9 | 0.00 | 4.52 | 0.00 |
| rot5 | frozen | fr3 | 5 | 14.74 | P | 14.56 | 0.533 | 0.592 | 727.4 | 0.00 | 4.47 | 0.00 |
| rot5 | frozen | fr3 | 6 | 14.20 | P | 13.96 | 0.515 | 0.609 | 855.8 | 0.00 | 4.22 | 0.00 |
| rot5 | nf | fr1 | 4 | 13.00 | P | 12.58 | 0.517 | 0.453 | 285.8 | 6.74 | 2.84 | 5.60 |
| rot5 | nf | fr1 | 5 | 13.25 | P | 12.80 | 0.525 | 0.443 | 265.6 | 5.90 | 2.78 | 4.69 |
| rot5 | nf | fr1 | 6 | 13.80 | P | 13.31 | 0.536 | 0.393 | 182.5 | 5.33 | 2.30 | 3.66 |
| rot5 | nf | fr3 | 4 | 16.49 | P | 16.12 | 0.589 | 0.351 | 328.2 | 5.28 | 1.58 | 4.53 |
| rot5 | nf | fr3 | 5 | 15.06 | P | 14.77 | 0.550 | 0.405 | 350.0 | 5.42 | 1.50 | 4.63 |
| rot5 | nf | fr3 | 6 | 16.16 | P | 15.81 | 0.585 | 0.341 | 293.6 | 4.71 | 1.19 | 3.69 |
| rot5 | plain | fr1 | 4 | 12.47 | N | 12.47 | 0.502 | 0.602 | 471.8 | 0.00 | 7.04 | 0.00 |
| rot5 | plain | fr1 | 5 | 12.47 | N | 12.47 | 0.490 | 0.607 | 500.7 | 0.00 | 7.50 | 0.00 |
| rot5 | plain | fr3 | 4 | 14.58 | N | 14.58 | 0.538 | 0.603 | 786.7 | 0.00 | 4.52 | 0.00 |
| rot5 | plain | fr3 | 5 | 14.52 | N | 14.52 | 0.527 | 0.606 | 791.9 | 0.00 | 4.47 | 0.00 |
| rot5 | robust_plain | fr1 | 4 | 16.50 | N | 16.50 | 0.599 | 0.290 | 86.2 | 2.50 | 1.61 | 2.29 |
| rot5 | robust_plain | fr1 | 5 | 16.28 | N | 16.28 | 0.592 | 0.293 | 88.0 | 2.48 | 1.67 | 2.36 |
| rot5 | robust_plain | fr3 | 4 | 19.48 | N | 19.48 | 0.669 | 0.235 | 193.4 | 1.95 | 0.89 | 1.94 |
| rot5 | robust_plain | fr3 | 5 | 19.56 | N | 19.56 | 0.676 | 0.240 | 205.1 | 1.88 | 0.90 | 1.88 |
| trans5 | e1qs | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | e1qs | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | e1qs | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
| trans5 | e1s | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | e1s | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | e1s | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
| trans5 | e1s | fr3 | 4 | 19.50 | P | 18.50 | 0.675 | 0.253 | 192.8 | 2.08 | 0.01 | 1.67 |
| trans5 | e1s | fr3 | 5 | 19.00 | P | 18.28 | 0.663 | 0.275 | 199.9 | 2.56 | 0.01 | 2.06 |
| trans5 | e1s | fr3 | 6 | 18.29 | P | 17.61 | 0.644 | 0.285 | 207.7 | 2.64 | 0.01 | 1.84 |
| trans5 | e1s_plain | fr1 | 4 | 18.57 | N | 18.57 | 0.667 | 0.308 | 107.5 | 1.85 | 0.01 | 1.82 |
| trans5 | e1s_plain | fr1 | 5 | 18.58 | N | 18.58 | 0.665 | 0.312 | 104.1 | 1.86 | 0.00 | 1.63 |
| trans5 | e1s_plain | fr3 | 4 | 19.39 | N | 19.39 | 0.672 | 0.258 | 205.0 | 2.08 | 0.01 | 1.67 |
| trans5 | e1s_plain | fr3 | 5 | 18.97 | N | 18.97 | 0.662 | 0.280 | 207.8 | 2.56 | 0.01 | 2.06 |
| trans5 | ext | fr1 | 4 | 13.31 | P | 13.05 | 0.490 | 0.405 | 111.6 | 12.24 | 8.54 | 10.82 |
| trans5 | ext | fr1 | 5 | 12.94 | P | 12.67 | 0.494 | 0.413 | 97.6 | 2.17 | 2.14 | 1.97 |
| trans5 | ext | fr1 | 6 | 14.20 | P | 13.88 | 0.513 | 0.366 | 101.8 | 11.75 | 8.46 | 10.50 |
| trans5 | ext | fr3 | 4 | 17.13 | P | 16.53 | 0.595 | 0.258 | 192.1 | 1.76 | 0.68 | 1.24 |
| trans5 | ext | fr3 | 5 | 18.32 | P | 17.59 | 0.635 | 0.230 | 186.6 | 1.96 | 0.66 | 1.04 |
| trans5 | ext | fr3 | 6 | 20.46 | P | 19.32 | 0.707 | 0.189 | 156.9 | 2.28 | 0.76 | 1.00 |
| trans5 | frozen | fr1 | 4 | 15.43 | P | 14.82 | 0.588 | 0.481 | 153.3 | 7.18 | 0.01 | 7.18 |
| trans5 | frozen | fr1 | 5 | 15.42 | P | 14.85 | 0.591 | 0.483 | 151.8 | 7.45 | 0.01 | 7.39 |
| trans5 | frozen | fr1 | 6 | 14.94 | P | 14.39 | 0.576 | 0.493 | 168.7 | 7.62 | 0.01 | 7.60 |
| trans5 | frozen | fr3 | 4 | 15.34 | P | 15.17 | 0.554 | 0.561 | 526.1 | 11.69 | 0.01 | 11.62 |
| trans5 | frozen | fr3 | 5 | 14.84 | P | 14.63 | 0.535 | 0.567 | 527.3 | 12.56 | 0.01 | 12.45 |
| trans5 | frozen | fr3 | 6 | 15.16 | P | 14.90 | 0.545 | 0.558 | 534.7 | 12.21 | 0.01 | 12.04 |
| trans5 | nf | fr1 | 4 | 14.77 | P | 14.24 | 0.552 | 0.317 | 114.8 | 3.40 | 1.10 | 1.60 |
| trans5 | nf | fr1 | 5 | 15.47 | P | 14.90 | 0.574 | 0.288 | 103.4 | 2.62 | 1.05 | 1.53 |
| trans5 | nf | fr1 | 6 | 14.09 | P | 13.61 | 0.538 | 0.353 | 124.4 | 3.87 | 1.11 | 1.63 |
| trans5 | nf | fr3 | 4 | 16.07 | P | 15.64 | 0.584 | 0.335 | 268.2 | 5.49 | 0.80 | 4.08 |
| trans5 | nf | fr3 | 5 | 15.81 | P | 15.44 | 0.573 | 0.347 | 274.8 | 5.96 | 0.94 | 4.29 |
| trans5 | nf | fr3 | 6 | 16.00 | P | 15.62 | 0.580 | 0.333 | 251.5 | 5.54 | 0.86 | 4.69 |
| trans5 | plain | fr1 | 4 | 15.35 | N | 15.35 | 0.586 | 0.492 | 172.4 | 7.18 | 0.01 | 7.18 |
| trans5 | plain | fr1 | 5 | 15.28 | N | 15.28 | 0.586 | 0.494 | 166.9 | 7.45 | 0.01 | 7.39 |
| trans5 | plain | fr3 | 4 | 15.40 | N | 15.40 | 0.550 | 0.554 | 451.1 | 11.69 | 0.01 | 11.62 |
| trans5 | plain | fr3 | 5 | 14.81 | N | 14.81 | 0.537 | 0.578 | 555.0 | 12.56 | 0.01 | 12.45 |
| trans5 | robust_plain | fr1 | 4 | 18.03 | N | 18.03 | 0.649 | 0.240 | 80.0 | 2.43 | 1.30 | 2.39 |
| trans5 | robust_plain | fr1 | 5 | 17.42 | N | 17.42 | 0.628 | 0.260 | 75.3 | 2.60 | 1.32 | 2.40 |
| trans5 | robust_plain | fr3 | 4 | 18.57 | N | 18.57 | 0.645 | 0.257 | 207.8 | 2.59 | 0.83 | 2.28 |
| trans5 | robust_plain | fr3 | 5 | 17.94 | N | 17.94 | 0.628 | 0.270 | 217.1 | 2.85 | 0.80 | 2.37 |
| mix5 | e1s | fr1 | 4 | 16.15 | P | 15.51 | 0.591 | 0.307 | 97.0 | 1.96 | 1.62 | 1.88 |
| mix5 | e1s | fr1 | 5 | 16.23 | P | 15.63 | 0.589 | 0.335 | 111.2 | 1.92 | 1.50 | 1.67 |
| mix5 | e1s | fr1 | 6 | 16.22 | P | 15.70 | 0.585 | 0.302 | 85.4 | 1.94 | 1.44 | 1.84 |
| mix5 | e1s | fr3 | 4 | 18.18 | P | 17.41 | 0.630 | 0.263 | 193.9 | 2.27 | 0.85 | 1.87 |
| mix5 | e1s | fr3 | 5 | 17.19 | P | 16.59 | 0.603 | 0.283 | 197.2 | 2.62 | 0.89 | 2.14 |
| mix5 | e1s | fr3 | 6 | 17.58 | P | 17.02 | 0.619 | 0.278 | 210.9 | 2.83 | 0.83 | 2.10 |
| mix5 | ext | fr1 | 4 | 13.31 | P | 13.05 | 0.491 | 0.405 | 105.4 | 12.24 | 8.54 | 10.82 |
| mix5 | ext | fr1 | 5 | 12.94 | P | 12.67 | 0.494 | 0.413 | 101.4 | 2.17 | 2.14 | 1.97 |
| mix5 | ext | fr1 | 6 | 14.23 | P | 13.90 | 0.513 | 0.365 | 92.3 | 11.75 | 8.46 | 10.50 |
| mix5 | ext | fr3 | 4 | 17.13 | P | 16.52 | 0.595 | 0.257 | 182.5 | 1.76 | 0.68 | 1.24 |
| mix5 | ext | fr3 | 5 | 18.32 | P | 17.63 | 0.635 | 0.230 | 190.6 | 1.96 | 0.66 | 1.04 |
| mix5 | ext | fr3 | 6 | 20.43 | P | 19.30 | 0.706 | 0.190 | 167.2 | 2.28 | 0.76 | 1.00 |
| mix5 | frozen | fr1 | 4 | 12.36 | P | 11.91 | 0.490 | 0.590 | 411.2 | 7.18 | 7.04 | 7.18 |
| mix5 | frozen | fr1 | 5 | 11.59 | P | 11.21 | 0.465 | 0.624 | 513.6 | 7.45 | 7.50 | 7.39 |
| mix5 | frozen | fr1 | 6 | 11.78 | P | 11.45 | 0.477 | 0.624 | 470.9 | 7.62 | 7.13 | 7.60 |
| mix5 | frozen | fr3 | 4 | 13.83 | P | 13.67 | 0.507 | 0.622 | 793.1 | 11.69 | 4.52 | 11.62 |
| mix5 | frozen | fr3 | 5 | 13.41 | P | 13.34 | 0.486 | 0.644 | 883.3 | 12.56 | 4.47 | 12.45 |
| mix5 | frozen | fr3 | 6 | 13.07 | P | 12.93 | 0.475 | 0.662 | 981.4 | 12.21 | 4.22 | 12.04 |
| mix5 | nf | fr1 | 4 | 12.66 | P | 12.23 | 0.507 | 0.482 | 318.9 | 6.89 | 3.27 | 5.62 |
| mix5 | nf | fr1 | 5 | 12.98 | P | 12.55 | 0.516 | 0.464 | 334.8 | 6.65 | 3.69 | 5.68 |
| mix5 | nf | fr1 | 6 | 13.45 | P | 12.96 | 0.532 | 0.426 | 218.0 | 7.03 | 2.88 | 5.08 |
| mix5 | nf | fr3 | 4 | 14.24 | P | 14.12 | 0.531 | 0.478 | 509.1 | 8.93 | 2.18 | 8.19 |
| mix5 | nf | fr3 | 5 | 13.33 | P | 13.23 | 0.513 | 0.560 | 675.7 | 9.18 | 2.42 | 8.20 |
| mix5 | nf | fr3 | 6 | 14.40 | P | 14.13 | 0.534 | 0.483 | 555.0 | 9.47 | 2.13 | 9.16 |
| yaw4 | e1s | fr1 | 4 | 22.26 | P | 20.51 | 0.777 | 0.192 | 79.4 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1s | fr1 | 5 | 22.31 | P | 20.56 | 0.779 | 0.192 | 76.7 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1s | fr1 | 6 | 22.26 | P | 20.51 | 0.777 | 0.191 | 89.3 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1s | fr3 | 4 | 22.68 | P | 21.00 | 0.776 | 0.190 | 172.3 | 0.66 | 0.18 | 0.35 |
| yaw4 | e1s | fr3 | 5 | 22.53 | P | 20.84 | 0.773 | 0.192 | 184.3 | 0.66 | 0.18 | 0.35 |
| yaw4 | e1s | fr3 | 6 | 22.64 | P | 21.05 | 0.775 | 0.189 | 174.1 | 0.66 | 0.18 | 0.34 |
| yaw4 | ext | fr1 | 4 | 13.78 | P | 13.50 | 0.495 | 0.391 | 110.2 | 12.67 | 8.86 | 10.82 |
| yaw4 | ext | fr1 | 5 | 13.88 | P | 13.56 | 0.517 | 0.363 | 86.8 | 2.29 | 1.90 | 1.97 |
| yaw4 | ext | fr1 | 6 | 14.13 | P | 13.81 | 0.507 | 0.380 | 113.0 | 12.19 | 8.79 | 10.50 |
| yaw4 | ext | fr3 | 4 | 17.52 | P | 16.88 | 0.616 | 0.254 | 185.7 | 4.34 | 1.24 | 1.24 |
| yaw4 | ext | fr3 | 5 | 17.44 | P | 16.79 | 0.614 | 0.256 | 184.1 | 4.28 | 1.24 | 1.04 |
| yaw4 | ext | fr3 | 6 | 17.28 | P | 16.65 | 0.608 | 0.261 | 190.1 | 4.27 | 1.26 | 1.00 |
| yaw4 | frozen | fr1 | 4 | 18.87 | P | 17.87 | 0.677 | 0.245 | 85.3 | 1.39 | 0.95 | 0.73 |
| yaw4 | frozen | fr1 | 5 | 18.93 | P | 17.92 | 0.679 | 0.244 | 82.8 | 1.39 | 0.95 | 0.73 |
| yaw4 | frozen | fr1 | 6 | 18.84 | P | 17.85 | 0.677 | 0.245 | 86.3 | 1.39 | 0.95 | 0.73 |
| yaw4 | frozen | fr3 | 4 | 18.20 | P | 17.57 | 0.648 | 0.268 | 194.1 | 4.82 | 1.27 | 2.44 |
| yaw4 | frozen | fr3 | 5 | 18.16 | P | 17.50 | 0.648 | 0.268 | 187.9 | 4.82 | 1.27 | 2.44 |
| yaw4 | frozen | fr3 | 6 | 18.23 | P | 17.56 | 0.650 | 0.268 | 209.9 | 4.82 | 1.27 | 2.44 |
| yaw5 | e1s | fr1 | 4 | 22.33 | P | 20.55 | 0.779 | 0.190 | 74.4 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1s | fr1 | 5 | 22.34 | P | 20.58 | 0.780 | 0.191 | 82.6 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1s | fr1 | 6 | 22.33 | P | 20.56 | 0.779 | 0.191 | 82.4 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1s | fr3 | 4 | 22.31 | P | 20.75 | 0.765 | 0.193 | 168.6 | 0.67 | 0.17 | 0.33 |
| yaw5 | e1s | fr3 | 5 | 22.25 | P | 20.71 | 0.763 | 0.194 | 184.3 | 0.67 | 0.17 | 0.33 |
| yaw5 | e1s | fr3 | 6 | 22.25 | P | 20.73 | 0.764 | 0.195 | 185.5 | 0.66 | 0.17 | 0.33 |
| yaw5 | frozen | fr1 | 4 | 13.64 | P | 13.31 | 0.528 | 0.433 | 134.7 | 5.72 | 3.94 | 3.03 |
| yaw5 | frozen | fr1 | 5 | 13.68 | P | 13.34 | 0.529 | 0.433 | 127.2 | 5.72 | 3.94 | 3.03 |
| yaw5 | frozen | fr1 | 6 | 13.62 | P | 13.28 | 0.528 | 0.433 | 131.9 | 5.72 | 3.94 | 3.03 |
| yaw5 | frozen | fr3 | 4 | 13.73 | P | 13.43 | 0.522 | 0.484 | 302.7 | 20.19 | 5.25 | 10.15 |
| yaw5 | frozen | fr3 | 5 | 13.75 | P | 13.45 | 0.523 | 0.483 | 302.5 | 20.19 | 5.25 | 10.15 |
| yaw5 | frozen | fr3 | 6 | 13.78 | P | 13.48 | 0.525 | 0.482 | 286.8 | 20.19 | 5.25 | 10.15 |
| dtr4 | e1s | fr1 | 4 | 17.30 | P | 16.60 | 0.625 | 0.268 | 82.4 | 1.96 | 0.08 | 1.12 |
| dtr4 | e1s | fr1 | 5 | 17.56 | P | 16.79 | 0.631 | 0.269 | 87.9 | 1.65 | 0.06 | 0.72 |
| dtr4 | e1s | fr1 | 6 | 20.79 | P | 19.36 | 0.728 | 0.210 | 83.8 | 0.66 | 0.11 | 0.36 |
| dtr4 | e1s | fr3 | 4 | 17.83 | P | 17.26 | 0.633 | 0.287 | 178.1 | 2.54 | 0.31 | 1.59 |
| dtr4 | e1s | fr3 | 5 | 19.40 | P | 18.70 | 0.676 | 0.254 | 218.3 | 2.01 | 0.23 | 1.18 |
| dtr4 | e1s | fr3 | 6 | 17.59 | P | 17.01 | 0.619 | 0.295 | 189.9 | 3.27 | 0.20 | 1.64 |
| dtr4 | ext | fr1 | 4 | 12.30 | P | 12.10 | 0.466 | 0.466 | 134.9 | 12.95 | 8.70 | 10.82 |
| dtr4 | ext | fr1 | 5 | 13.00 | P | 12.66 | 0.495 | 0.406 | 94.5 | 2.58 | 2.04 | 1.97 |
| dtr4 | ext | fr1 | 6 | 12.28 | P | 12.06 | 0.468 | 0.459 | 114.9 | 12.50 | 8.65 | 10.50 |
| dtr4 | ext | fr3 | 4 | 18.50 | P | 17.82 | 0.652 | 0.221 | 164.9 | 2.79 | 0.61 | 1.24 |
| dtr4 | ext | fr3 | 5 | 16.37 | P | 15.89 | 0.582 | 0.288 | 206.0 | 3.00 | 0.71 | 1.04 |
| dtr4 | ext | fr3 | 6 | 18.01 | P | 17.34 | 0.627 | 0.235 | 166.4 | 2.92 | 0.73 | 1.00 |
| dtr4 | frozen | fr1 | 4 | 16.73 | P | 16.07 | 0.605 | 0.290 | 83.9 | 1.98 | 0.01 | 1.12 |
| dtr4 | frozen | fr1 | 5 | 16.66 | P | 15.92 | 0.605 | 0.307 | 91.6 | 1.98 | 0.01 | 1.06 |
| dtr4 | frozen | fr1 | 6 | 18.49 | P | 17.47 | 0.670 | 0.248 | 99.3 | 1.98 | 0.01 | 0.83 |
| dtr4 | frozen | fr3 | 4 | 17.27 | P | 16.74 | 0.621 | 0.303 | 187.5 | 3.25 | 0.01 | 2.08 |
| dtr4 | frozen | fr3 | 5 | 16.83 | P | 16.27 | 0.606 | 0.317 | 231.7 | 3.25 | 0.01 | 1.63 |
| dtr4 | frozen | fr3 | 6 | 17.44 | P | 16.81 | 0.615 | 0.298 | 205.5 | 3.25 | 0.01 | 1.74 |
| dtr5 | e1s | fr1 | 4 | 12.31 | P | 12.04 | 0.499 | 0.504 | 145.5 | 8.17 | 0.20 | 4.56 |
| dtr5 | e1s | fr1 | 5 | 13.00 | P | 12.59 | 0.519 | 0.487 | 145.0 | 6.69 | 0.10 | 2.89 |
| dtr5 | e1s | fr1 | 6 | 16.70 | P | 15.88 | 0.604 | 0.323 | 124.4 | 2.94 | 0.34 | 1.41 |
| dtr5 | e1s | fr3 | 4 | 13.07 | P | 12.80 | 0.505 | 0.549 | 335.7 | 13.38 | 0.01 | 8.36 |
| dtr5 | e1s | fr3 | 5 | 14.99 | P | 14.67 | 0.556 | 0.463 | 340.2 | 8.39 | 0.41 | 4.95 |
| dtr5 | e1s | fr3 | 6 | 13.35 | P | 13.06 | 0.500 | 0.550 | 340.2 | 13.65 | 0.64 | 6.58 |
| dtr5 | frozen | fr1 | 4 | 12.10 | P | 11.81 | 0.487 | 0.529 | 158.4 | 8.37 | 0.01 | 4.74 |
| dtr5 | frozen | fr1 | 5 | 12.34 | P | 11.86 | 0.501 | 0.523 | 174.9 | 8.37 | 0.01 | 4.46 |
| dtr5 | frozen | fr1 | 6 | 13.56 | P | 12.99 | 0.538 | 0.451 | 185.4 | 8.37 | 0.01 | 3.51 |
| dtr5 | frozen | fr3 | 4 | 12.98 | P | 12.72 | 0.500 | 0.571 | 416.6 | 13.60 | 0.01 | 8.70 |
| dtr5 | frozen | fr3 | 5 | 12.91 | P | 12.75 | 0.504 | 0.562 | 405.9 | 13.60 | 0.01 | 6.81 |
| dtr5 | frozen | fr3 | 6 | 13.35 | P | 13.07 | 0.502 | 0.555 | 323.4 | 13.60 | 0.01 | 7.27 |
| exp5 | e1s | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | 0.00 | 0.01 | 0.00 |
| blur6 | e1s | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | 0.00 | 0.01 | 0.00 |
| blur6 | frozen | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | 0.00 | 0.01 | 0.00 |

## Sanity check of the depth error (23.21)

Runs with a depth MAE above 1.5 m: none

## Jitter decisions (e1s solves)

132 cells, 109 correct; wrong cells:

- fr1_pose_rot_0p439deg__pose_trans_1p74cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.99, trans 6.45)
- fr1_pose_rot_0p439deg__pose_trans_1p74cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.90, trans 7.40)
- fr1_pose_rot_0p439deg__pose_trans_7p46cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.99, trans 25.97)
- fr1_pose_rot_0p439deg__pose_trans_7p46cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.90, trans 29.18)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.18, trans 2.56)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.52, trans 2.52)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.46, trans 2.87)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 43.40, trans 2.79)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 45.56, trans 2.59)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 44.77, trans 3.11)
- fr3_drift_trans_13p6cm_k4: injected {'rot': False, 'trans': False}, detected {'rot': False, 'trans': True} (ratio rot 1.88, trans 5.79)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.85, trans 38.36)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.95, trans 39.87)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.51, trans 41.39)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.85, trans 9.02)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.95, trans 9.40)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.51, trans 9.76)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 9.36, trans 2.41)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 8.89, trans 2.76)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 7.57, trans 2.76)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 37.16, trans 2.84)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 35.61, trans 3.16)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 31.62, trans 2.95)

## Wall time per stage (median, s; Intel Core Ultra 9 275HX, RTX 5070 Ti Laptop; CPU stages often ran in parallel with training)

| stage | median s | n |
|---|---|---|
| P (metering + GP, val render) | 4.7 | 162 |
| back end (b3) | 0.0 | 44 |
| back end (b3s) | 0.0 | 32 |
| back end (e1) | 178.4 | 32 |
| back end (e1q) | 226.4 | 36 |
| back end (e1qs) | 467.7 | 82 |
| back end (e1s) | 208.0 | 140 |
| back end (e1t) | 172.4 | 36 |
| external ORB-SLAM3 run (fr1) | 27.4 | 3 |
| external ORB-SLAM3 run (fr3) | 111.6 | 3 |
| gap edges (matching + RANSAC) | 34.8 | 402 |
| loop match cache build | 46.8 | 12 |
| match cache build | 9.6 | 12 |
| solve total (b3) | 29.1 | 44 |
| solve total (b3s) | 141.4 | 32 |
| solve total (e1) | 223.6 | 32 |
| solve total (e1q) | 270.0 | 36 |
| solve total (e1qs) | 559.6 | 82 |
| solve total (e1s) | 272.2 | 140 |
| solve total (e1t) | 225.3 | 36 |
| solve total (ext) | 16.3 | 36 |
| solve total (robust) | 35.2 | 36 |
| training (b3_plain) | 408.4 | 14 |
| training (b3s_plain) | 492.4 | 12 |
| training (e1_plain) | 931.7 | 25 |
| training (e1q_plain) | 476.8 | 6 |
| training (e1s) | 445.3 | 42 |
| training (e1t_plain) | 484.8 | 4 |
| training (ext) | 491.9 | 36 |
| training (frozen) | 451.4 | 65 |
| training (nf) | 523.9 | 24 |
| training (plain) | 403.5 | 40 |
| training (robust_plain) | 416.6 | 18 |

## Staggered jitter 3 x 3 (trajectory level, e1s solves)

| rot level | trans level | scene | k | ratio rot / trans | detected rot / trans | centre RMSE cm | rot RMS deg |
|---|---|---|---|---|---|---|---|
| L3 | L4 | fr1 | 4 | 3.99 / 6.45 | False / True | 1.12 | 0.42 |
| L3 | L4 | fr1 | 5 | 4.13 / 6.69 | True / True | 1.04 | 0.44 |
| L3 | L4 | fr1 | 6 | 3.90 / 7.40 | False / True | 1.12 | 0.43 |
| L3 | L4 | fr3 | 4 | 2.85 / 9.02 | False / True | 1.11 | 0.25 |
| L3 | L4 | fr3 | 5 | 2.95 / 9.40 | False / True | 1.19 | 0.24 |
| L3 | L4 | fr3 | 6 | 2.51 / 9.76 | False / True | 1.20 | 0.23 |
| L3 | L5 | fr1 | 4 | 3.99 / 25.97 | False / True | 1.86 | 0.42 |
| L3 | L5 | fr1 | 5 | 4.13 / 26.88 | True / True | 1.97 | 0.44 |
| L3 | L5 | fr1 | 6 | 3.90 / 29.18 | False / True | 1.90 | 0.43 |
| L3 | L5 | fr3 | 4 | 2.85 / 38.36 | False / True | 2.07 | 0.25 |
| L3 | L5 | fr3 | 5 | 2.95 / 39.87 | False / True | 2.56 | 0.24 |
| L3 | L5 | fr3 | 6 | 2.51 / 41.39 | False / True | 2.64 | 0.23 |
| L4 | L3 | fr1 | 4 | 11.18 / 2.56 | True / False | 0.39 | 0.81 |
| L4 | L3 | fr1 | 5 | 11.52 / 2.52 | True / False | 0.40 | 0.82 |
| L4 | L3 | fr1 | 6 | 11.46 / 2.87 | True / False | 0.41 | 0.81 |
| L4 | L3 | fr3 | 4 | 9.36 / 2.41 | True / False | 0.63 | 0.52 |
| L4 | L3 | fr3 | 5 | 8.89 / 2.76 | True / False | 0.68 | 0.49 |
| L4 | L3 | fr3 | 6 | 7.57 / 2.76 | True / False | 0.66 | 0.50 |
| L4 | L5 | fr1 | 4 | 11.18 / 25.99 | True / True | 1.94 | 0.83 |
| L4 | L5 | fr1 | 5 | 11.52 / 26.81 | True / True | 1.89 | 0.83 |
| L4 | L5 | fr1 | 6 | 11.46 / 29.22 | True / True | 1.91 | 0.82 |
| L4 | L5 | fr3 | 4 | 9.36 / 38.41 | True / True | 2.08 | 0.51 |
| L4 | L5 | fr3 | 5 | 8.89 / 39.76 | True / True | 2.45 | 0.48 |
| L4 | L5 | fr3 | 6 | 7.57 / 41.41 | True / True | 2.66 | 0.47 |
| L5 | L3 | fr1 | 4 | 43.40 / 2.79 | True / False | 0.39 | 1.52 |
| L5 | L3 | fr1 | 5 | 45.56 / 2.59 | True / False | 0.40 | 1.45 |
| L5 | L3 | fr1 | 6 | 44.77 / 3.11 | True / False | 0.41 | 1.40 |
| L5 | L3 | fr3 | 4 | 37.16 / 2.84 | True / False | 0.63 | 0.76 |
| L5 | L3 | fr3 | 5 | 35.61 / 3.16 | True / False | 0.68 | 0.71 |
| L5 | L3 | fr3 | 6 | 31.62 / 2.95 | True / False | 0.66 | 0.77 |
| L5 | L4 | fr1 | 4 | 43.40 / 6.77 | True / True | 1.16 | 1.52 |
| L5 | L4 | fr1 | 5 | 45.56 / 6.53 | True / True | 1.04 | 1.52 |
| L5 | L4 | fr1 | 6 | 44.77 / 7.48 | True / True | 1.13 | 1.41 |
| L5 | L4 | fr3 | 4 | 37.16 / 8.98 | True / True | 1.09 | 0.74 |
| L5 | L4 | fr3 | 5 | 35.61 / 9.86 | True / True | 1.17 | 0.76 |
| L5 | L4 | fr3 | 6 | 31.62 / 10.00 | True / True | 1.17 | 0.75 |
| L5 | L5 | fr1 | 4 | 43.40 / 25.97 | True / True | 1.96 | 1.62 |
| L5 | L5 | fr1 | 5 | 45.56 / 26.99 | True / True | 1.92 | 1.50 |
| L5 | L5 | fr1 | 6 | 44.77 / 29.24 | True / True | 1.94 | 1.44 |
| L5 | L5 | fr3 | 4 | 37.16 / 38.21 | True / True | 2.27 | 0.85 |
| L5 | L5 | fr3 | 5 | 35.61 / 40.24 | True / True | 2.62 | 0.89 |
| L5 | L5 | fr3 | 6 | 31.62 / 41.51 | True / True | 2.83 | 0.83 |
