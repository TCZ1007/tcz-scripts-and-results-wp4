# B3 prior screen (sections 14 / 14.1, post-hoc, CPU only)

Centre RMSE (cm) / rotation RMS (deg) against the reference, unaligned. V0 = current B3 (bitwise reproduced: True; jitter tests reproduced: True). Run time 97 s.

| cell | X | V0 | V1 | V2 | V3 | V3 sigma (cm / deg) | V0s (diag) | V1h (diag) |
|---|---|---|---|---|---|---|---|---|
| fr1 rot k4 | 0.00 / 7.04 | 2.01 / 1.61 | 0.00 / 1.45 | 0.04 / 1.76 | 0.00 / 1.51 | 0.10 / 6.097 | 2.00 / 1.60 | 0.00 / 1.45 |
| fr1 trans k4 | 7.18 / 0.00 | 1.98 / 1.19 | 1.97 / 0.00 | 2.38 / 0.02 | 1.85 / 0.00 | 12.72 / 0.050 | 1.98 / 1.19 | 1.97 / 0.00 |
| fr1 mixed k4 | 2.89 / 1.92 | 1.91 / 1.25 | 1.91 / 1.25 | 1.94 / 1.22 | 1.44 / 0.87 | 6.98 / 3.461 | 1.91 / 1.25 | 1.91 / 1.25 |
| fr1 rot k5 | 0.00 / 7.50 | 1.97 / 1.55 | 0.00 / 1.50 | 0.03 / 1.63 | 0.00 / 1.44 | 0.10 / 6.228 | 1.96 / 1.54 | 0.00 / 1.50 |
| fr1 trans k5 | 7.45 / 0.00 | 2.16 / 1.18 | 2.18 / 0.00 | 2.40 / 0.02 | 1.86 / 0.00 | 8.72 / 0.050 | 2.16 / 1.18 | 2.18 / 0.00 |
| fr1 mixed k5 | 3.00 / 2.04 | 1.97 / 1.25 | 1.97 / 1.25 | 2.00 / 1.31 | 1.33 / 0.86 | 5.34 / 3.471 | 1.97 / 1.25 | 1.97 / 1.25 |
| fr3 rot k4 | 0.00 / 4.52 | 1.50 / 0.79 | 0.00 / 0.75 | 0.02 / 1.38 | 0.00 / 0.75 | 0.10 / 10.000 | 1.50 / 0.79 | 0.00 / 0.75 |
| fr3 trans k4 | 11.69 / 0.00 | 2.19 / 0.69 | 2.08 / 0.00 | 2.90 / 0.00 | 2.08 / 0.00 | 20.00 / 0.050 | 2.18 / 0.69 | 2.08 / 0.00 |
| fr3 mixed k4 | 2.78 / 2.04 | 1.48 / 0.68 | 1.48 / 0.68 | 2.01 / 1.25 | 1.09 / 0.62 | 6.55 / 7.440 | 1.48 / 0.68 | 1.48 / 0.68 |
| fr3 rot k5 | 0.00 / 4.47 | 1.44 / 0.78 | 0.00 / 0.72 | 0.03 / 1.31 | 0.00 / 0.72 | 0.10 / 10.000 | 1.44 / 0.78 | 0.00 / 0.72 |
| fr3 trans k5 | 12.56 / 0.00 | 2.61 / 0.71 | 2.42 / 0.00 | 3.29 / 0.00 | 2.56 / 0.00 | 14.03 / 0.050 | 2.58 / 0.71 | 2.46 / 0.00 |
| fr3 mixed k5 | 2.99 / 2.01 | 1.51 / 0.67 | 1.51 / 0.67 | 2.16 / 1.25 | 1.17 / 0.61 | 6.72 / 7.100 | 1.51 / 0.67 | 1.51 / 0.67 |

End states: V0:converged, V0s:converged, V1:converged, V1h:converged, V2:converged, V3:converged

## Gate (section 14)

- V1: improved on ['rot', 'trans']; passing (others not worse by > 0.1): ['rot', 'trans'] -> **PASS**
- V2: improved on ['rot', 'trans']; passing (others not worse by > 0.1): none -> **no**
  - worse: fr1_pose_rot_7p34deg_k4 V2 rotation: deg +0.15
  - worse: fr1_pose_trans_7p46cm_k4 V2 centre: cm +0.40
  - worse: fr1_pose_trans_7p46cm_k5 V2 centre: cm +0.24
  - worse: fr3_pose_rot_4p44deg_k4 V2 rotation: deg +0.59
  - worse: fr3_pose_trans_12p6cm_k4 V2 centre: cm +0.71
  - worse: fr3_pose_rot_2deg__pose_trans_3cm_k4 V2 centre: cm +0.54
  - worse: fr3_pose_rot_2deg__pose_trans_3cm_k4 V2 rotation: deg +0.58
  - worse: fr3_pose_rot_4p44deg_k5 V2 rotation: deg +0.53
  - worse: fr3_pose_trans_12p6cm_k5 V2 centre: cm +0.68
  - worse: fr3_pose_rot_2deg__pose_trans_3cm_k5 V2 centre: cm +0.65
  - worse: fr3_pose_rot_2deg__pose_trans_3cm_k5 V2 rotation: deg +0.58
- V3: improved on ['rot', 'trans', 'mixed']; passing (others not worse by > 0.1): ['rot', 'trans', 'mixed'] -> **PASS**

## V3 grid: SURE estimate vs actual (scoring side, diagnostic)

| cell | grid (c, r) | sigma cm / deg | objective | SURE centre cm / rot deg | actual centre cm / rot deg | end |
|---|---|---|---|---|---|---|
| fr1 rot k4 | None, 0 | 0.10 / 4.064 | 0.037 | 0.71 / 1.36 | 0.00 / 1.76 | converged |
| fr1 rot k4 | None, 1 **(chosen)** | 0.10 / 6.097 | 0.027 | 0.71 / 1.16 | 0.00 / 1.51 | converged |
| fr1 rot k4 | None, 2 | 0.10 / 8.129 | 0.028 | 0.71 / 1.18 | 0.00 / 1.44 | converged |
| fr1 rot k4 | None, 3 | 0.10 / 10.000 | 0.032 | 0.71 / 1.25 | 0.00 / 1.45 | converged |
| fr1 rot k4 | None, 4 | 0.10 / 10.000 | 0.032 | 0.71 / 1.25 | 0.00 / 1.45 | converged |
| fr1 rot k4 | None, 5 | 0.10 / 10.000 | 0.032 | 0.71 / 1.25 | 0.00 / 1.45 | converged |
| fr1 trans k4 | 0, None | 4.24 / 0.050 | 0.085 | 2.15 / 0.42 | 2.38 / 0.00 | converged |
| fr1 trans k4 | 1, None | 6.36 / 0.050 | 0.033 | 1.34 / 0.42 | 1.95 / 0.00 | converged |
| fr1 trans k4 | 2, None | 8.48 / 0.050 | 0.015 | 0.91 / 0.42 | 1.85 / 0.00 | converged |
| fr1 trans k4 | 3, None **(chosen)** | 12.72 / 0.050 | 0.005 | 0.54 / 0.42 | 1.85 / 0.00 | converged |
| fr1 trans k4 | 4, None | 16.96 / 0.050 | 0.006 | 0.58 / 0.42 | 1.91 / 0.00 | converged |
| fr1 trans k4 | 5, None | 20.00 / 0.050 | 0.010 | 0.72 / 0.42 | 1.97 / 0.00 | converged |
| fr1 mixed k4 | 0, 0 | 1.74 / 1.154 | 0.798 | 1.98 / 1.22 | 1.94 / 1.22 | converged |
| fr1 mixed k4 | 0, 1 | 1.74 / 1.730 | 0.633 | 1.97 / 0.91 | 1.93 / 0.96 | converged |
| fr1 mixed k4 | 0, 2 | 1.74 / 2.307 | 0.571 | 1.97 / 0.76 | 1.93 / 0.87 | converged |
| fr1 mixed k4 | 0, 3 | 1.74 / 3.461 | 0.555 | 1.97 / 0.72 | 1.92 / 0.88 | converged |
| fr1 mixed k4 | 0, 4 | 1.74 / 4.615 | 0.577 | 1.97 / 0.78 | 1.92 / 0.95 | converged |
| fr1 mixed k4 | 0, 5 | 1.74 / 6.922 | 0.645 | 1.97 / 0.94 | 1.92 / 1.12 | converged |
| fr1 mixed k4 | 1, 0 | 2.62 / 1.154 | 0.615 | 1.50 / 1.22 | 1.55 / 1.21 | converged |
| fr1 mixed k4 | 1, 1 | 2.62 / 1.730 | 0.452 | 1.49 / 0.91 | 1.55 / 0.96 | converged |
| fr1 mixed k4 | 1, 2 | 2.62 / 2.307 | 0.391 | 1.50 / 0.76 | 1.55 / 0.87 | converged |
| fr1 mixed k4 | 1, 3 | 2.62 / 3.461 | 0.373 | 1.50 / 0.72 | 1.54 / 0.88 | converged |
| fr1 mixed k4 | 1, 4 | 2.62 / 4.615 | 0.396 | 1.50 / 0.78 | 1.54 / 0.95 | converged |
| fr1 mixed k4 | 1, 5 | 2.62 / 6.922 | 0.462 | 1.50 / 0.93 | 1.54 / 1.11 | converged |
| fr1 mixed k4 | 2, 0 | 3.49 / 1.154 | 0.535 | 1.23 / 1.22 | 1.39 / 1.21 | converged |
| fr1 mixed k4 | 2, 1 | 3.49 / 1.730 | 0.372 | 1.23 / 0.91 | 1.39 / 0.96 | converged |
| fr1 mixed k4 | 2, 2 | 3.49 / 2.307 | 0.310 | 1.22 / 0.76 | 1.39 / 0.87 | converged |
| fr1 mixed k4 | 2, 3 | 3.49 / 3.461 | 0.292 | 1.22 / 0.71 | 1.39 / 0.87 | converged |
| fr1 mixed k4 | 2, 4 | 3.49 / 4.615 | 0.314 | 1.23 / 0.77 | 1.38 / 0.95 | converged |
| fr1 mixed k4 | 2, 5 | 3.49 / 6.922 | 0.378 | 1.23 / 0.92 | 1.38 / 1.10 | converged |
| fr1 mixed k4 | 3, 0 | 5.23 / 1.154 | 0.489 | 1.04 / 1.22 | 1.37 / 1.21 | converged |
| fr1 mixed k4 | 3, 1 | 5.23 / 1.730 | 0.325 | 1.04 / 0.91 | 1.37 / 0.96 | converged |
| fr1 mixed k4 | 3, 2 | 5.23 / 2.307 | 0.263 | 1.03 / 0.76 | 1.37 / 0.87 | converged |
| fr1 mixed k4 | 3, 3 | 5.23 / 3.461 | 0.244 | 1.03 / 0.71 | 1.36 / 0.87 | converged |
| fr1 mixed k4 | 3, 4 | 5.23 / 4.615 | 0.265 | 1.03 / 0.77 | 1.36 / 0.94 | converged |
| fr1 mixed k4 | 3, 5 | 5.23 / 6.922 | 0.327 | 1.03 / 0.92 | 1.36 / 1.09 | converged |
| fr1 mixed k4 | 4, 0 | 6.98 / 1.154 | 0.488 | 1.04 / 1.22 | 1.45 / 1.21 | converged |
| fr1 mixed k4 | 4, 1 | 6.98 / 1.730 | 0.324 | 1.03 / 0.91 | 1.45 / 0.96 | converged |
| fr1 mixed k4 | 4, 2 | 6.98 / 2.307 | 0.262 | 1.03 / 0.76 | 1.44 / 0.87 | converged |
| fr1 mixed k4 | 4, 3 **(chosen)** | 6.98 / 3.461 | 0.244 | 1.03 / 0.71 | 1.44 / 0.87 | converged |
| fr1 mixed k4 | 4, 4 | 6.98 / 4.615 | 0.264 | 1.03 / 0.77 | 1.43 / 0.94 | converged |
| fr1 mixed k4 | 4, 5 | 6.98 / 6.922 | 0.325 | 1.03 / 0.91 | 1.43 / 1.09 | converged |
| fr1 mixed k4 | 5, 0 | 10.47 / 1.154 | 0.516 | 1.15 / 1.22 | 1.61 / 1.21 | converged |
| fr1 mixed k4 | 5, 1 | 10.47 / 1.730 | 0.352 | 1.15 / 0.91 | 1.61 / 0.96 | converged |
| fr1 mixed k4 | 5, 2 | 10.47 / 2.307 | 0.290 | 1.14 / 0.76 | 1.60 / 0.87 | converged |
| fr1 mixed k4 | 5, 3 | 10.47 / 3.461 | 0.271 | 1.14 / 0.72 | 1.60 / 0.87 | converged |
| fr1 mixed k4 | 5, 4 | 10.47 / 4.615 | 0.292 | 1.14 / 0.77 | 1.59 / 0.94 | converged |
| fr1 mixed k4 | 5, 5 | 10.47 / 6.922 | 0.351 | 1.14 / 0.91 | 1.59 / 1.08 | converged |
| fr1 rot k5 | None, 0 | 0.10 / 4.152 | 0.108 | 0.68 / 2.36 | 0.00 / 1.63 | converged |
| fr1 rot k5 | None, 1 **(chosen)** | 0.10 / 6.228 | 0.107 | 0.68 / 2.35 | 0.00 / 1.44 | converged |
| fr1 rot k5 | None, 2 | 0.10 / 8.304 | 0.109 | 0.68 / 2.37 | 0.00 / 1.46 | converged |
| fr1 rot k5 | None, 3 | 0.10 / 10.000 | 0.111 | 0.68 / 2.39 | 0.00 / 1.50 | converged |
| fr1 rot k5 | None, 4 | 0.10 / 10.000 | 0.111 | 0.68 / 2.39 | 0.00 / 1.50 | converged |
| fr1 rot k5 | None, 5 | 0.10 / 10.000 | 0.111 | 0.68 / 2.39 | 0.00 / 1.50 | converged |
| fr1 trans k5 | 0, None | 4.36 / 0.050 | 0.087 | 2.23 / 0.43 | 2.40 / 0.00 | converged |
| fr1 trans k5 | 1, None | 6.54 / 0.050 | 0.051 | 1.70 / 0.43 | 1.94 / 0.00 | converged |
| fr1 trans k5 | 2, None **(chosen)** | 8.72 / 0.050 | 0.044 | 1.59 / 0.43 | 1.86 / 0.00 | converged |
| fr1 trans k5 | 3, None | 13.08 / 0.050 | 0.048 | 1.65 / 0.43 | 1.95 / 0.00 | converged |
| fr1 trans k5 | 4, None | 17.45 / 0.050 | 0.055 | 1.77 / 0.43 | 2.09 / 0.00 | converged |
| fr1 trans k5 | 5, None | 20.00 / 0.050 | 0.059 | 1.84 / 0.43 | 2.18 / 0.00 | converged |
| fr1 mixed k5 | 0, 0 | 1.78 / 1.157 | 0.799 | 2.00 / 1.24 | 2.00 / 1.31 | converged |
| fr1 mixed k5 | 0, 1 | 1.78 / 1.736 | 0.650 | 1.99 / 0.97 | 1.98 / 1.01 | converged |
| fr1 mixed k5 | 0, 2 | 1.78 / 2.314 | 0.602 | 1.99 / 0.86 | 1.97 / 0.89 | converged |
| fr1 mixed k5 | 0, 3 | 1.78 / 3.471 | 0.599 | 1.99 / 0.85 | 1.97 / 0.87 | converged |
| fr1 mixed k5 | 0, 4 | 1.78 / 4.628 | 0.628 | 1.99 / 0.92 | 1.97 / 0.94 | converged |
| fr1 mixed k5 | 0, 5 | 1.78 / 6.943 | 0.700 | 1.99 / 1.06 | 1.97 / 1.11 | converged |
| fr1 mixed k5 | 1, 0 | 2.67 / 1.157 | 0.624 | 1.52 / 1.23 | 1.57 / 1.30 | converged |
| fr1 mixed k5 | 1, 1 | 2.67 / 1.736 | 0.479 | 1.52 / 0.97 | 1.56 / 1.01 | converged |
| fr1 mixed k5 | 1, 2 | 2.67 / 2.314 | 0.431 | 1.53 / 0.86 | 1.56 / 0.88 | converged |
| fr1 mixed k5 | 1, 3 | 2.67 / 3.471 | 0.430 | 1.53 / 0.86 | 1.55 / 0.87 | converged |
| fr1 mixed k5 | 1, 4 | 2.67 / 4.628 | 0.460 | 1.53 / 0.92 | 1.55 / 0.94 | converged |
| fr1 mixed k5 | 1, 5 | 2.67 / 6.943 | 0.532 | 1.53 / 1.07 | 1.55 / 1.11 | converged |
| fr1 mixed k5 | 2, 0 | 3.56 / 1.157 | 0.555 | 1.29 / 1.24 | 1.38 / 1.29 | converged |
| fr1 mixed k5 | 2, 1 | 3.56 / 1.736 | 0.411 | 1.29 / 0.97 | 1.37 / 1.00 | converged |
| fr1 mixed k5 | 2, 2 | 3.56 / 2.314 | 0.364 | 1.30 / 0.87 | 1.37 / 0.88 | converged |
| fr1 mixed k5 | 2, 3 | 3.56 / 3.471 | 0.364 | 1.30 / 0.86 | 1.37 / 0.86 | converged |
| fr1 mixed k5 | 2, 4 | 3.56 / 4.628 | 0.394 | 1.31 / 0.93 | 1.37 / 0.93 | converged |
| fr1 mixed k5 | 2, 5 | 3.56 / 6.943 | 0.464 | 1.31 / 1.07 | 1.36 / 1.10 | converged |
| fr1 mixed k5 | 3, 0 | 5.34 / 1.157 | 0.533 | 1.20 / 1.24 | 1.33 / 1.29 | converged |
| fr1 mixed k5 | 3, 1 | 5.34 / 1.736 | 0.390 | 1.21 / 0.97 | 1.33 / 1.00 | converged |
| fr1 mixed k5 | 3, 2 | 5.34 / 2.314 | 0.344 | 1.22 / 0.87 | 1.33 / 0.88 | converged |
| fr1 mixed k5 | 3, 3 **(chosen)** | 5.34 / 3.471 | 0.344 | 1.22 / 0.87 | 1.33 / 0.86 | converged |
| fr1 mixed k5 | 3, 4 | 5.34 / 4.628 | 0.373 | 1.22 / 0.93 | 1.32 / 0.93 | converged |
| fr1 mixed k5 | 3, 5 | 5.34 / 6.943 | 0.440 | 1.23 / 1.06 | 1.32 / 1.08 | converged |
| fr1 mixed k5 | 4, 0 | 7.11 / 1.157 | 0.555 | 1.29 / 1.24 | 1.42 / 1.29 | converged |
| fr1 mixed k5 | 4, 1 | 7.11 / 1.736 | 0.412 | 1.30 / 0.97 | 1.42 / 1.00 | converged |
| fr1 mixed k5 | 4, 2 | 7.11 / 2.314 | 0.367 | 1.30 / 0.87 | 1.42 / 0.88 | converged |
| fr1 mixed k5 | 4, 3 | 7.11 / 3.471 | 0.365 | 1.30 / 0.87 | 1.41 / 0.86 | converged |
| fr1 mixed k5 | 4, 4 | 7.11 / 4.628 | 0.394 | 1.30 / 0.93 | 1.41 / 0.93 | converged |
| fr1 mixed k5 | 4, 5 | 7.11 / 6.943 | 0.459 | 1.30 / 1.06 | 1.40 / 1.08 | converged |
| fr1 mixed k5 | 5, 0 | 10.67 / 1.157 | 0.615 | 1.49 / 1.24 | 1.62 / 1.29 | converged |
| fr1 mixed k5 | 5, 1 | 10.67 / 1.736 | 0.472 | 1.50 / 0.97 | 1.62 / 1.00 | converged |
| fr1 mixed k5 | 5, 2 | 10.67 / 2.314 | 0.425 | 1.50 / 0.87 | 1.61 / 0.88 | converged |
| fr1 mixed k5 | 5, 3 | 10.67 / 3.471 | 0.422 | 1.49 / 0.87 | 1.60 / 0.86 | converged |
| fr1 mixed k5 | 5, 4 | 10.67 / 4.628 | 0.450 | 1.49 / 0.93 | 1.60 / 0.93 | converged |
| fr1 mixed k5 | 5, 5 | 10.67 / 6.943 | 0.514 | 1.49 / 1.06 | 1.59 / 1.08 | converged |
| fr3 rot k4 | None, 0 | 0.10 / 2.685 | 0.060 | 0.61 / 1.14 | 0.00 / 1.38 | converged |
| fr3 rot k4 | None, 1 | 0.10 / 4.027 | 0.008 | 0.61 / 0.41 | 0.00 / 0.97 | converged |
| fr3 rot k4 | None, 2 | 0.10 / 5.369 | -0.011 | 0.61 / 0.00 | 0.00 / 0.82 | converged |
| fr3 rot k4 | None, 3 | 0.10 / 8.054 | -0.026 | 0.61 / 0.00 | 0.00 / 0.75 | converged |
| fr3 rot k4 | None, 4 | 0.10 / 10.000 | -0.031 | 0.61 / 0.00 | 0.00 / 0.75 | converged |
| fr3 rot k4 | None, 5 **(chosen)** | 0.10 / 10.000 | -0.031 | 0.61 / 0.00 | 0.00 / 0.75 | converged |
| fr3 trans k4 | 0, None | 6.82 / 0.050 | 0.040 | 2.35 / 0.23 | 2.90 / 0.00 | converged |
| fr3 trans k4 | 1, None | 10.23 / 0.050 | 0.019 | 1.63 / 0.23 | 2.40 / 0.00 | converged |
| fr3 trans k4 | 2, None | 13.64 / 0.050 | 0.013 | 1.33 / 0.23 | 2.20 / 0.00 | converged |
| fr3 trans k4 | 3, None | 20.00 / 0.050 | 0.011 | 1.21 / 0.23 | 2.08 / 0.00 | converged |
| fr3 trans k4 | 4, None | 20.00 / 0.050 | 0.011 | 1.21 / 0.23 | 2.08 / 0.00 | converged |
| fr3 trans k4 | 5, None **(chosen)** | 20.00 / 0.050 | 0.011 | 1.21 / 0.23 | 2.08 / 0.00 | converged |
| fr3 mixed k4 | 0, 0 | 1.64 / 1.240 | 0.840 | 2.01 / 1.25 | 2.01 / 1.25 | converged |
| fr3 mixed k4 | 0, 1 | 1.64 / 1.860 | 0.659 | 2.00 / 0.86 | 2.00 / 0.93 | converged |
| fr3 mixed k4 | 0, 2 | 1.64 / 2.480 | 0.580 | 2.00 / 0.61 | 2.00 / 0.76 | converged |
| fr3 mixed k4 | 0, 3 | 1.64 / 3.720 | 0.527 | 2.01 / 0.35 | 2.01 / 0.66 | converged |
| fr3 mixed k4 | 0, 4 | 1.64 / 4.960 | 0.516 | 2.01 / 0.26 | 2.01 / 0.67 | converged |
| fr3 mixed k4 | 0, 5 | 1.64 / 7.440 | 0.524 | 2.01 / 0.32 | 2.01 / 0.74 | converged |
| fr3 mixed k4 | 1, 0 | 2.46 / 1.240 | 0.640 | 1.55 / 1.25 | 1.59 / 1.25 | converged |
| fr3 mixed k4 | 1, 1 | 2.46 / 1.860 | 0.459 | 1.55 / 0.86 | 1.59 / 0.92 | converged |
| fr3 mixed k4 | 1, 2 | 2.46 / 2.480 | 0.378 | 1.55 / 0.60 | 1.59 / 0.76 | converged |
| fr3 mixed k4 | 1, 3 | 2.46 / 3.720 | 0.322 | 1.55 / 0.32 | 1.59 / 0.64 | converged |
| fr3 mixed k4 | 1, 4 | 2.46 / 4.960 | 0.309 | 1.56 / 0.19 | 1.60 / 0.64 | converged |
| fr3 mixed k4 | 1, 5 | 2.46 / 7.440 | 0.312 | 1.56 / 0.21 | 1.60 / 0.70 | converged |
| fr3 mixed k4 | 2, 0 | 3.28 / 1.240 | 0.540 | 1.27 / 1.25 | 1.34 / 1.24 | converged |
| fr3 mixed k4 | 2, 1 | 3.28 / 1.860 | 0.357 | 1.26 / 0.86 | 1.34 / 0.92 | converged |
| fr3 mixed k4 | 2, 2 | 3.28 / 2.480 | 0.274 | 1.25 / 0.60 | 1.34 / 0.75 | converged |
| fr3 mixed k4 | 2, 3 | 3.28 / 3.720 | 0.215 | 1.25 / 0.30 | 1.34 / 0.63 | converged |
| fr3 mixed k4 | 2, 4 | 3.28 / 4.960 | 0.199 | 1.26 / 0.12 | 1.34 / 0.62 | converged |
| fr3 mixed k4 | 2, 5 | 3.28 / 7.440 | 0.198 | 1.26 / 0.06 | 1.34 / 0.67 | converged |
| fr3 mixed k4 | 3, 0 | 4.91 / 1.240 | 0.476 | 1.04 / 1.26 | 1.16 / 1.25 | converged |
| fr3 mixed k4 | 3, 1 | 4.91 / 1.860 | 0.287 | 1.01 / 0.86 | 1.14 / 0.93 | converged |
| fr3 mixed k4 | 3, 2 | 4.91 / 2.480 | 0.201 | 0.99 / 0.60 | 1.13 / 0.75 | converged |
| fr3 mixed k4 | 3, 3 | 4.91 / 3.720 | 0.136 | 0.98 / 0.28 | 1.13 / 0.63 | converged |
| fr3 mixed k4 | 3, 4 | 4.91 / 4.960 | 0.117 | 0.98 / 0.00 | 1.13 / 0.61 | converged |
| fr3 mixed k4 | 3, 5 | 4.91 / 7.440 | 0.110 | 0.98 / 0.00 | 1.13 / 0.64 | converged |
| fr3 mixed k4 | 4, 0 | 6.55 / 1.240 | 0.472 | 1.02 / 1.26 | 1.15 / 1.25 | converged |
| fr3 mixed k4 | 4, 1 | 6.55 / 1.860 | 0.279 | 0.97 / 0.86 | 1.12 / 0.93 | converged |
| fr3 mixed k4 | 4, 2 | 6.55 / 2.480 | 0.190 | 0.95 / 0.60 | 1.11 / 0.76 | converged |
| fr3 mixed k4 | 4, 3 | 6.55 / 3.720 | 0.122 | 0.93 / 0.27 | 1.09 / 0.63 | converged |
| fr3 mixed k4 | 4, 4 | 6.55 / 4.960 | 0.101 | 0.92 / 0.00 | 1.09 / 0.60 | converged |
| fr3 mixed k4 | 4, 5 **(chosen)** | 6.55 / 7.440 | 0.091 | 0.92 / 0.00 | 1.09 / 0.62 | converged |
| fr3 mixed k4 | 5, 0 | 9.83 / 1.240 | 0.497 | 1.11 / 1.26 | 1.23 / 1.25 | converged |
| fr3 mixed k4 | 5, 1 | 9.83 / 1.860 | 0.301 | 1.06 / 0.87 | 1.19 / 0.93 | converged |
| fr3 mixed k4 | 5, 2 | 9.83 / 2.480 | 0.209 | 1.02 / 0.60 | 1.17 / 0.76 | converged |
| fr3 mixed k4 | 5, 3 | 9.83 / 3.720 | 0.138 | 0.99 / 0.27 | 1.15 / 0.63 | converged |
| fr3 mixed k4 | 5, 4 | 9.83 / 4.960 | 0.116 | 0.98 / 0.00 | 1.15 / 0.60 | converged |
| fr3 mixed k4 | 5, 5 | 9.83 / 7.440 | 0.105 | 0.98 / 0.00 | 1.15 / 0.62 | converged |
| fr3 rot k5 | None, 0 | 0.10 / 2.615 | 0.099 | 0.74 / 1.43 | 0.00 / 1.31 | converged |
| fr3 rot k5 | None, 1 | 0.10 / 3.923 | 0.048 | 0.74 / 0.99 | 0.00 / 0.92 | converged |
| fr3 rot k5 | None, 2 | 0.10 / 5.231 | 0.029 | 0.74 / 0.77 | 0.00 / 0.79 | converged |
| fr3 rot k5 | None, 3 | 0.10 / 7.846 | 0.014 | 0.74 / 0.54 | 0.00 / 0.72 | converged |
| fr3 rot k5 | None, 4 | 0.10 / 10.000 | 0.009 | 0.74 / 0.44 | 0.00 / 0.72 | converged |
| fr3 rot k5 | None, 5 **(chosen)** | 0.10 / 10.000 | 0.009 | 0.74 / 0.44 | 0.00 / 0.72 | converged |
| fr3 trans k5 | 0, None | 7.02 / 0.050 | 0.095 | 3.74 / 0.24 | 3.29 / 0.00 | converged |
| fr3 trans k5 | 1, None | 10.53 / 0.050 | 0.087 | 3.59 / 0.24 | 2.78 / 0.00 | converged |
| fr3 trans k5 | 2, None **(chosen)** | 14.03 / 0.050 | 0.087 | 3.58 / 0.24 | 2.56 / 0.00 | converged |
| fr3 trans k5 | 3, None | 20.00 / 0.050 | 0.090 | 3.64 / 0.24 | 2.42 / 0.00 | converged |
| fr3 trans k5 | 4, None | 20.00 / 0.050 | 0.090 | 3.64 / 0.24 | 2.42 / 0.00 | converged |
| fr3 trans k5 | 5, None | 20.00 / 0.050 | 0.090 | 3.64 / 0.24 | 2.42 / 0.00 | converged |
| fr3 mixed k5 | 0, 0 | 1.68 / 1.183 | 0.877 | 2.04 / 1.27 | 2.16 / 1.25 | converged |
| fr3 mixed k5 | 0, 1 | 1.68 / 1.775 | 0.707 | 2.04 / 0.95 | 2.14 / 0.91 | converged |
| fr3 mixed k5 | 0, 2 | 1.68 / 2.367 | 0.634 | 2.04 / 0.77 | 2.14 / 0.74 | converged |
| fr3 mixed k5 | 0, 3 | 1.68 / 3.550 | 0.586 | 2.05 / 0.62 | 2.14 / 0.62 | converged |
| fr3 mixed k5 | 0, 4 | 1.68 / 4.733 | 0.576 | 2.05 / 0.58 | 2.14 / 0.61 | converged |
| fr3 mixed k5 | 0, 5 | 1.68 / 7.100 | 0.580 | 2.05 / 0.59 | 2.14 / 0.66 | converged |
| fr3 mixed k5 | 1, 0 | 2.52 / 1.183 | 0.695 | 1.63 / 1.27 | 1.70 / 1.24 | converged |
| fr3 mixed k5 | 1, 1 | 2.52 / 1.775 | 0.525 | 1.62 / 0.95 | 1.69 / 0.90 | converged |
| fr3 mixed k5 | 1, 2 | 2.52 / 2.367 | 0.451 | 1.62 / 0.76 | 1.69 / 0.73 | converged |
| fr3 mixed k5 | 1, 3 | 2.52 / 3.550 | 0.401 | 1.63 / 0.61 | 1.69 / 0.61 | converged |
| fr3 mixed k5 | 1, 4 | 2.52 / 4.733 | 0.390 | 1.63 / 0.56 | 1.69 / 0.60 | converged |
| fr3 mixed k5 | 1, 5 | 2.52 / 7.100 | 0.392 | 1.64 / 0.56 | 1.69 / 0.64 | converged |
| fr3 mixed k5 | 2, 0 | 3.36 / 1.183 | 0.616 | 1.40 / 1.27 | 1.44 / 1.23 | converged |
| fr3 mixed k5 | 2, 1 | 3.36 / 1.775 | 0.444 | 1.39 / 0.95 | 1.43 / 0.90 | converged |
| fr3 mixed k5 | 2, 2 | 3.36 / 2.367 | 0.368 | 1.39 / 0.76 | 1.42 / 0.73 | converged |
| fr3 mixed k5 | 2, 3 | 3.36 / 3.550 | 0.316 | 1.40 / 0.60 | 1.42 / 0.60 | converged |
| fr3 mixed k5 | 2, 4 | 3.36 / 4.733 | 0.304 | 1.40 / 0.55 | 1.42 / 0.59 | converged |
| fr3 mixed k5 | 2, 5 | 3.36 / 7.100 | 0.305 | 1.41 / 0.55 | 1.42 / 0.63 | converged |
| fr3 mixed k5 | 3, 0 | 5.04 / 1.183 | 0.579 | 1.28 / 1.27 | 1.25 / 1.23 | converged |
| fr3 mixed k5 | 3, 1 | 5.04 / 1.775 | 0.403 | 1.26 / 0.95 | 1.23 / 0.91 | converged |
| fr3 mixed k5 | 3, 2 | 5.04 / 2.367 | 0.324 | 1.25 / 0.76 | 1.21 / 0.73 | converged |
| fr3 mixed k5 | 3, 3 | 5.04 / 3.550 | 0.269 | 1.25 / 0.60 | 1.20 / 0.60 | converged |
| fr3 mixed k5 | 3, 4 | 5.04 / 4.733 | 0.256 | 1.25 / 0.55 | 1.20 / 0.58 | converged |
| fr3 mixed k5 | 3, 5 | 5.04 / 7.100 | 0.255 | 1.26 / 0.54 | 1.20 / 0.61 | converged |
| fr3 mixed k5 | 4, 0 | 6.72 / 1.183 | 0.588 | 1.31 / 1.27 | 1.24 / 1.24 | converged |
| fr3 mixed k5 | 4, 1 | 6.72 / 1.775 | 0.409 | 1.28 / 0.95 | 1.21 / 0.91 | converged |
| fr3 mixed k5 | 4, 2 | 6.72 / 2.367 | 0.328 | 1.27 / 0.76 | 1.19 / 0.73 | converged |
| fr3 mixed k5 | 4, 3 | 6.72 / 3.550 | 0.272 | 1.26 / 0.60 | 1.17 / 0.60 | converged |
| fr3 mixed k5 | 4, 4 | 6.72 / 4.733 | 0.258 | 1.26 / 0.55 | 1.17 / 0.58 | converged |
| fr3 mixed k5 | 4, 5 **(chosen)** | 6.72 / 7.100 | 0.256 | 1.26 / 0.53 | 1.17 / 0.61 | converged |
| fr3 mixed k5 | 5, 0 | 10.08 / 1.183 | 0.626 | 1.42 / 1.28 | 1.31 / 1.24 | converged |
| fr3 mixed k5 | 5, 1 | 10.08 / 1.775 | 0.443 | 1.38 / 0.95 | 1.27 / 0.91 | converged |
| fr3 mixed k5 | 5, 2 | 10.08 / 2.367 | 0.359 | 1.36 / 0.77 | 1.25 / 0.73 | converged |
| fr3 mixed k5 | 5, 3 | 10.08 / 3.550 | 0.301 | 1.34 / 0.61 | 1.23 / 0.60 | converged |
| fr3 mixed k5 | 5, 4 | 10.08 / 4.733 | 0.286 | 1.34 / 0.55 | 1.22 / 0.58 | converged |
| fr3 mixed k5 | 5, 5 | 10.08 / 7.100 | 0.284 | 1.35 / 0.54 | 1.22 / 0.61 | converged |
