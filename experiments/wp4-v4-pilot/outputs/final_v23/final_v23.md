# Final experiment (rules section 23), validation, 2026-12-22T17:03:07

PSNR deltas in dB; P for gain configurations, N for plain ones. Verdicts only where all 3 seeds exist in both scenes (holds / holds in reverse / maintained / undecided; 'k6 ok' = k6 confirms the direction).


## 1 B vs Frozen

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| rot5 | +3.78 / +3.67 / +3.68 | +4.61 / +4.49 / +5.47 | +3.68 / +4.61 | holds, k6 ok |
| trans5 | +3.22 / +3.23 / +3.01 | +4.09 / +4.16 / +3.10 | +3.22 / +4.09 | holds, k6 ok |
| mix5 | +3.77 / +4.63 / +4.44 | +4.32 / +3.75 / +4.50 | +4.44 / +4.32 | holds, k6 ok |
| yaw4 | +3.39 / +3.37 / +3.41 | +4.45 / +4.35 / +4.38 | +3.39 / +4.38 | holds, k6 ok |
| yaw5 | +8.53 / +8.50 / +8.54 | +8.39 / +8.18 / +8.29 | +8.53 / +8.29 | holds, k6 ok |
| dtr4 | +0.57 / +0.90 / +2.29 | +0.57 / +2.56 / +0.14 | +0.90 / +0.57 | holds, k6 ok |
| dtr5 | +0.22 / +0.67 / +3.13 | +0.09 / +2.03 / -0.03 | +0.67 / +0.09 | maintained, k6 ok |
| exp5 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| blur6 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |

## 4 exposure

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| exp5: Frozen (gain, P) - plain (N) | +0.78 / +1.15 / – | +2.69 / +1.87 / – | +0.97 / +2.28 | pending |
| clean: Frozen (gain, P) - plain (N) | +0.20 / +0.17 / – | +0.25 / +0.10 / – | +0.18 / +0.18 | pending |

## 4 exposure (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - B plain | +0.20 / +0.17 / – | +0.25 / +0.10 / – | +0.18 / +0.18 | report only |
| rot5: B - B plain | +0.02 / +0.03 / – | -0.02 / -0.03 / – | +0.02 / -0.02 | report only |
| trans5: B - B plain | +0.09 / +0.08 / – | +0.04 / +0.03 / – | +0.08 / +0.04 | report only |
| exp5: B - B plain | +0.78 / +1.15 / – | +2.69 / +1.87 / – | +0.97 / +2.28 | report only |

## 5 blur

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| blur6 Frozen - clean Frozen | +0.13 / +0.12 / +0.15 | +0.06 / +0.15 / +0.16 | +0.13 / +0.15 | report only |

## 7 analysis arm (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| trans5: e1qs - B | +0.00 / – / – | – / – / – | +0.00 / – | report only |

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
| clean | e1s | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | – | – | – |
| clean | e1s | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | – | – | – |
| clean | e1s | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | – | – | – |
| clean | e1s | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | – | – | – |
| clean | e1s | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | – | – | – |
| clean | e1s | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | – | – | – |
| clean | e1s_plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | – | – | – |
| clean | e1s_plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | – | – | – |
| clean | e1s_plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | – | – | – |
| clean | e1s_plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | – | – | – |
| clean | frozen | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | – | – | – |
| clean | frozen | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | – | – | – |
| clean | frozen | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | – | – | – |
| clean | frozen | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | – | – | – |
| clean | frozen | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | – | – | – |
| clean | frozen | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | – | – | – |
| clean | plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | – | – | – |
| clean | plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | – | – | – |
| clean | plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | – | – | – |
| clean | plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | – | – | – |
| clean | robust_plain | fr1 | 4 | 18.38 | N | 18.38 | 0.654 | 0.231 | 78.6 | – | – | – |
| clean | robust_plain | fr1 | 5 | 18.38 | N | 18.38 | 0.655 | 0.234 | 77.7 | – | – | – |
| clean | robust_plain | fr3 | 4 | 20.29 | N | 20.29 | 0.695 | 0.221 | 212.0 | – | – | – |
| clean | robust_plain | fr3 | 5 | 20.42 | N | 20.42 | 0.698 | 0.219 | 201.5 | – | – | – |
| rot5 | e1s | fr1 | 4 | 16.57 | P | 15.94 | 0.610 | 0.348 | 109.1 | – | – | – |
| rot5 | e1s | fr1 | 5 | 16.51 | P | 15.90 | 0.602 | 0.350 | 95.4 | – | – | – |
| rot5 | e1s | fr1 | 6 | 16.49 | P | 15.89 | 0.601 | 0.328 | 96.9 | – | – | – |
| rot5 | e1s | fr3 | 4 | 18.88 | P | 18.03 | 0.647 | 0.250 | 188.8 | – | – | – |
| rot5 | e1s | fr3 | 5 | 19.24 | P | 18.34 | 0.660 | 0.241 | 193.4 | – | – | – |
| rot5 | e1s | fr3 | 6 | 19.67 | P | 18.68 | 0.676 | 0.241 | 188.6 | – | – | – |
| rot5 | e1s_plain | fr1 | 4 | 16.55 | N | 16.55 | 0.609 | 0.353 | 107.8 | – | – | – |
| rot5 | e1s_plain | fr1 | 5 | 16.48 | N | 16.48 | 0.602 | 0.355 | 97.2 | – | – | – |
| rot5 | e1s_plain | fr3 | 4 | 18.90 | N | 18.90 | 0.647 | 0.253 | 199.5 | – | – | – |
| rot5 | e1s_plain | fr3 | 5 | 19.26 | N | 19.26 | 0.659 | 0.247 | 217.8 | – | – | – |
| rot5 | frozen | fr1 | 4 | 12.79 | P | 12.30 | 0.507 | 0.584 | 415.1 | – | – | – |
| rot5 | frozen | fr1 | 5 | 12.84 | P | 12.30 | 0.500 | 0.584 | 432.6 | – | – | – |
| rot5 | frozen | fr1 | 6 | 12.81 | P | 12.30 | 0.514 | 0.600 | 426.3 | – | – | – |
| rot5 | frozen | fr3 | 4 | 14.26 | P | 14.15 | 0.518 | 0.602 | 802.9 | – | – | – |
| rot5 | frozen | fr3 | 5 | 14.74 | P | 14.56 | 0.533 | 0.592 | 727.4 | – | – | – |
| rot5 | frozen | fr3 | 6 | 14.20 | P | 13.96 | 0.515 | 0.609 | 855.8 | – | – | – |
| rot5 | plain | fr1 | 4 | 12.47 | N | 12.47 | 0.502 | 0.602 | 471.8 | – | – | – |
| rot5 | plain | fr1 | 5 | 12.47 | N | 12.47 | 0.490 | 0.607 | 500.7 | – | – | – |
| rot5 | plain | fr3 | 4 | 14.58 | N | 14.58 | 0.538 | 0.603 | 786.7 | – | – | – |
| rot5 | plain | fr3 | 5 | 14.52 | N | 14.52 | 0.527 | 0.606 | 791.9 | – | – | – |
| rot5 | robust_plain | fr1 | 4 | 16.50 | N | 16.50 | 0.599 | 0.290 | 86.2 | – | – | – |
| rot5 | robust_plain | fr1 | 5 | 16.28 | N | 16.28 | 0.592 | 0.293 | 88.0 | – | – | – |
| rot5 | robust_plain | fr3 | 4 | 19.48 | N | 19.48 | 0.669 | 0.235 | 193.4 | – | – | – |
| rot5 | robust_plain | fr3 | 5 | 19.56 | N | 19.56 | 0.676 | 0.240 | 205.1 | – | – | – |
| trans5 | e1qs | fr1 | 4 | 18.65 | P | 17.84 | 0.669 | 0.303 | 103.3 | – | – | – |
| trans5 | e1s | fr1 | 4 | 18.65 | P | 17.84 | 0.669 | 0.303 | 103.3 | – | – | – |
| trans5 | e1s | fr1 | 5 | 18.66 | P | 17.85 | 0.668 | 0.305 | 96.8 | – | – | – |
| trans5 | e1s | fr1 | 6 | 17.95 | P | 17.11 | 0.653 | 0.316 | 106.1 | – | – | – |
| trans5 | e1s | fr3 | 4 | 19.43 | P | 18.50 | 0.674 | 0.253 | 192.8 | – | – | – |
| trans5 | e1s | fr3 | 5 | 19.00 | P | 18.28 | 0.663 | 0.275 | 199.9 | – | – | – |
| trans5 | e1s | fr3 | 6 | 18.26 | P | 17.61 | 0.644 | 0.285 | 207.7 | – | – | – |
| trans5 | e1s_plain | fr1 | 4 | 18.57 | N | 18.57 | 0.667 | 0.308 | 107.5 | – | – | – |
| trans5 | e1s_plain | fr1 | 5 | 18.58 | N | 18.58 | 0.665 | 0.312 | 104.1 | – | – | – |
| trans5 | e1s_plain | fr3 | 4 | 19.39 | N | 19.39 | 0.672 | 0.258 | 205.0 | – | – | – |
| trans5 | e1s_plain | fr3 | 5 | 18.97 | N | 18.97 | 0.662 | 0.280 | 207.8 | – | – | – |
| trans5 | frozen | fr1 | 4 | 15.43 | P | 14.82 | 0.588 | 0.481 | 153.3 | – | – | – |
| trans5 | frozen | fr1 | 5 | 15.42 | P | 14.85 | 0.591 | 0.483 | 151.8 | – | – | – |
| trans5 | frozen | fr1 | 6 | 14.94 | P | 14.39 | 0.576 | 0.493 | 168.7 | – | – | – |
| trans5 | frozen | fr3 | 4 | 15.34 | P | 15.17 | 0.554 | 0.561 | 526.1 | – | – | – |
| trans5 | frozen | fr3 | 5 | 14.84 | P | 14.63 | 0.535 | 0.567 | 527.3 | – | – | – |
| trans5 | frozen | fr3 | 6 | 15.16 | P | 14.90 | 0.545 | 0.558 | 534.7 | – | – | – |
| trans5 | plain | fr1 | 4 | 15.35 | N | 15.35 | 0.586 | 0.492 | 172.4 | – | – | – |
| trans5 | plain | fr1 | 5 | 15.28 | N | 15.28 | 0.586 | 0.494 | 166.9 | – | – | – |
| trans5 | plain | fr3 | 4 | 15.40 | N | 15.40 | 0.550 | 0.554 | 451.1 | – | – | – |
| trans5 | plain | fr3 | 5 | 14.81 | N | 14.81 | 0.537 | 0.578 | 555.0 | – | – | – |
| trans5 | robust_plain | fr1 | 4 | 18.03 | N | 18.03 | 0.649 | 0.240 | 80.0 | – | – | – |
| trans5 | robust_plain | fr1 | 5 | 17.42 | N | 17.42 | 0.628 | 0.260 | 75.3 | – | – | – |
| trans5 | robust_plain | fr3 | 4 | 18.57 | N | 18.57 | 0.645 | 0.257 | 207.8 | – | – | – |
| trans5 | robust_plain | fr3 | 5 | 17.94 | N | 17.94 | 0.628 | 0.270 | 217.1 | – | – | – |
| mix5 | e1s | fr1 | 4 | 16.13 | P | 15.51 | 0.591 | 0.308 | 97.0 | – | – | – |
| mix5 | e1s | fr1 | 5 | 16.22 | P | 15.63 | 0.589 | 0.336 | 111.2 | – | – | – |
| mix5 | e1s | fr1 | 6 | 16.22 | P | 15.70 | 0.585 | 0.302 | 85.4 | – | – | – |
| mix5 | e1s | fr3 | 4 | 18.14 | P | 17.41 | 0.630 | 0.263 | 193.9 | – | – | – |
| mix5 | e1s | fr3 | 5 | 17.16 | P | 16.59 | 0.603 | 0.283 | 197.2 | – | – | – |
| mix5 | e1s | fr3 | 6 | 17.57 | P | 17.02 | 0.619 | 0.278 | 210.9 | – | – | – |
| mix5 | frozen | fr1 | 4 | 12.36 | P | 11.91 | 0.490 | 0.590 | 411.2 | – | – | – |
| mix5 | frozen | fr1 | 5 | 11.59 | P | 11.21 | 0.465 | 0.624 | 513.6 | – | – | – |
| mix5 | frozen | fr1 | 6 | 11.78 | P | 11.45 | 0.477 | 0.624 | 470.9 | – | – | – |
| mix5 | frozen | fr3 | 4 | 13.83 | P | 13.67 | 0.507 | 0.622 | 793.1 | – | – | – |
| mix5 | frozen | fr3 | 5 | 13.41 | P | 13.34 | 0.486 | 0.644 | 883.3 | – | – | – |
| mix5 | frozen | fr3 | 6 | 13.07 | P | 12.93 | 0.475 | 0.662 | 981.4 | – | – | – |
| yaw4 | e1s | fr1 | 4 | 22.25 | P | 20.51 | 0.777 | 0.192 | 79.4 | – | – | – |
| yaw4 | e1s | fr1 | 5 | 22.30 | P | 20.56 | 0.779 | 0.192 | 76.7 | – | – | – |
| yaw4 | e1s | fr1 | 6 | 22.25 | P | 20.51 | 0.777 | 0.191 | 89.3 | – | – | – |
| yaw4 | e1s | fr3 | 4 | 22.65 | P | 21.00 | 0.776 | 0.190 | 172.3 | – | – | – |
| yaw4 | e1s | fr3 | 5 | 22.51 | P | 20.84 | 0.773 | 0.192 | 184.3 | – | – | – |
| yaw4 | e1s | fr3 | 6 | 22.61 | P | 21.05 | 0.775 | 0.189 | 174.1 | – | – | – |
| yaw4 | frozen | fr1 | 4 | 18.87 | P | 17.87 | 0.677 | 0.245 | 85.3 | – | – | – |
| yaw4 | frozen | fr1 | 5 | 18.93 | P | 17.92 | 0.679 | 0.244 | 82.8 | – | – | – |
| yaw4 | frozen | fr1 | 6 | 18.84 | P | 17.85 | 0.677 | 0.245 | 86.3 | – | – | – |
| yaw4 | frozen | fr3 | 4 | 18.20 | P | 17.57 | 0.648 | 0.268 | 194.1 | – | – | – |
| yaw4 | frozen | fr3 | 5 | 18.16 | P | 17.50 | 0.648 | 0.268 | 187.9 | – | – | – |
| yaw4 | frozen | fr3 | 6 | 18.23 | P | 17.56 | 0.650 | 0.268 | 209.9 | – | – | – |
| yaw5 | e1s | fr1 | 4 | 22.17 | P | 20.55 | 0.778 | 0.190 | 74.4 | – | – | – |
| yaw5 | e1s | fr1 | 5 | 22.18 | P | 20.58 | 0.779 | 0.191 | 82.6 | – | – | – |
| yaw5 | e1s | fr1 | 6 | 22.16 | P | 20.56 | 0.778 | 0.191 | 82.4 | – | – | – |
| yaw5 | e1s | fr3 | 4 | 22.12 | P | 20.75 | 0.765 | 0.194 | 168.6 | – | – | – |
| yaw5 | e1s | fr3 | 5 | 21.93 | P | 20.71 | 0.761 | 0.195 | 184.3 | – | – | – |
| yaw5 | e1s | fr3 | 6 | 22.07 | P | 20.73 | 0.764 | 0.195 | 185.5 | – | – | – |
| yaw5 | frozen | fr1 | 4 | 13.64 | P | 13.31 | 0.528 | 0.433 | 134.7 | – | – | – |
| yaw5 | frozen | fr1 | 5 | 13.68 | P | 13.34 | 0.529 | 0.433 | 127.2 | – | – | – |
| yaw5 | frozen | fr1 | 6 | 13.62 | P | 13.28 | 0.528 | 0.433 | 131.9 | – | – | – |
| yaw5 | frozen | fr3 | 4 | 13.73 | P | 13.43 | 0.522 | 0.484 | 302.7 | – | – | – |
| yaw5 | frozen | fr3 | 5 | 13.75 | P | 13.45 | 0.523 | 0.483 | 302.5 | – | – | – |
| yaw5 | frozen | fr3 | 6 | 13.78 | P | 13.48 | 0.525 | 0.482 | 286.8 | – | – | – |
| dtr4 | e1s | fr1 | 4 | 17.30 | P | 16.60 | 0.625 | 0.268 | 82.4 | – | – | – |
| dtr4 | e1s | fr1 | 5 | 17.56 | P | 16.79 | 0.631 | 0.269 | 87.9 | – | – | – |
| dtr4 | e1s | fr1 | 6 | 20.79 | P | 19.36 | 0.728 | 0.210 | 83.8 | – | – | – |
| dtr4 | e1s | fr3 | 4 | 17.84 | P | 17.26 | 0.633 | 0.287 | 178.1 | – | – | – |
| dtr4 | e1s | fr3 | 5 | 19.39 | P | 18.70 | 0.676 | 0.254 | 218.3 | – | – | – |
| dtr4 | e1s | fr3 | 6 | 17.59 | P | 17.01 | 0.619 | 0.295 | 189.9 | – | – | – |
| dtr4 | frozen | fr1 | 4 | 16.73 | P | 16.07 | 0.605 | 0.290 | 83.9 | – | – | – |
| dtr4 | frozen | fr1 | 5 | 16.66 | P | 15.92 | 0.605 | 0.307 | 91.6 | – | – | – |
| dtr4 | frozen | fr1 | 6 | 18.49 | P | 17.47 | 0.670 | 0.248 | 99.3 | – | – | – |
| dtr4 | frozen | fr3 | 4 | 17.27 | P | 16.74 | 0.621 | 0.303 | 187.5 | – | – | – |
| dtr4 | frozen | fr3 | 5 | 16.83 | P | 16.27 | 0.606 | 0.317 | 231.7 | – | – | – |
| dtr4 | frozen | fr3 | 6 | 17.44 | P | 16.81 | 0.615 | 0.298 | 205.5 | – | – | – |
| dtr5 | e1s | fr1 | 4 | 12.32 | P | 12.04 | 0.499 | 0.504 | 145.5 | – | – | – |
| dtr5 | e1s | fr1 | 5 | 13.01 | P | 12.59 | 0.519 | 0.487 | 145.0 | – | – | – |
| dtr5 | e1s | fr1 | 6 | 16.69 | P | 15.88 | 0.605 | 0.323 | 124.4 | – | – | – |
| dtr5 | e1s | fr3 | 4 | 13.07 | P | 12.80 | 0.505 | 0.549 | 335.7 | – | – | – |
| dtr5 | e1s | fr3 | 5 | 14.93 | P | 14.67 | 0.555 | 0.463 | 340.2 | – | – | – |
| dtr5 | e1s | fr3 | 6 | 13.33 | P | 13.06 | 0.499 | 0.550 | 340.2 | – | – | – |
| dtr5 | frozen | fr1 | 4 | 12.10 | P | 11.81 | 0.487 | 0.529 | 158.4 | – | – | – |
| dtr5 | frozen | fr1 | 5 | 12.34 | P | 11.86 | 0.501 | 0.523 | 174.9 | – | – | – |
| dtr5 | frozen | fr1 | 6 | 13.56 | P | 12.99 | 0.538 | 0.451 | 185.4 | – | – | – |
| dtr5 | frozen | fr3 | 4 | 12.98 | P | 12.72 | 0.500 | 0.571 | 416.6 | – | – | – |
| dtr5 | frozen | fr3 | 5 | 12.91 | P | 12.75 | 0.504 | 0.562 | 405.9 | – | – | – |
| dtr5 | frozen | fr3 | 6 | 13.35 | P | 13.07 | 0.502 | 0.555 | 323.4 | – | – | – |
| exp5 | e1s | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | – | – | – |
| exp5 | e1s | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | – | – | – |
| exp5 | e1s | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | – | – | – |
| exp5 | e1s | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | – | – | – |
| exp5 | e1s | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | – | – | – |
| exp5 | e1s | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | – | – | – |
| exp5 | e1s_plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | – | – | – |
| exp5 | e1s_plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | – | – | – |
| exp5 | e1s_plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | – | – | – |
| exp5 | e1s_plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | – | – | – |
| exp5 | frozen | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | – | – | – |
| exp5 | frozen | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | – | – | – |
| exp5 | frozen | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | – | – | – |
| exp5 | frozen | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | – | – | – |
| exp5 | frozen | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | – | – | – |
| exp5 | frozen | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | – | – | – |
| exp5 | plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | – | – | – |
| exp5 | plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | – | – | – |
| exp5 | plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | – | – | – |
| exp5 | plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | – | – | – |
| blur6 | e1s | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | – | – | – |
| blur6 | e1s | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | – | – | – |
| blur6 | e1s | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | – | – | – |
| blur6 | e1s | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | – | – | – |
| blur6 | e1s | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | – | – | – |
| blur6 | e1s | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | – | – | – |
| blur6 | frozen | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | – | – | – |
| blur6 | frozen | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | – | – | – |
| blur6 | frozen | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | – | – | – |
| blur6 | frozen | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | – | – | – |
| blur6 | frozen | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | – | – | – |
| blur6 | frozen | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | – | – | – |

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
| P (metering + GP, val render) | 6.0 | 102 |
| back end (b3) | 0.0 | 42 |
| back end (b3s) | 0.0 | 32 |
| back end (e1) | 178.4 | 32 |
| back end (e1q) | 226.4 | 36 |
| back end (e1qs) | 469.6 | 61 |
| back end (e1s) | 208.0 | 140 |
| back end (e1t) | 172.4 | 36 |
| external ORB-SLAM3 run (fr1) | 27.4 | 3 |
| external ORB-SLAM3 run (fr3) | 111.6 | 3 |
| gap edges (matching + RANSAC) | 34.6 | 379 |
| loop match cache build | 46.8 | 12 |
| match cache build | 9.6 | 12 |
| solve total (b3) | 28.6 | 42 |
| solve total (b3s) | 141.4 | 32 |
| solve total (e1) | 223.6 | 32 |
| solve total (e1q) | 270.0 | 36 |
| solve total (e1qs) | 560.6 | 61 |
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
| training (frozen) | 450.9 | 64 |
| training (nf) | 861.7 | 1 |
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
