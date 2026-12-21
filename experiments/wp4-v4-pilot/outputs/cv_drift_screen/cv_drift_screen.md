# Section 22 screen: B3s, then the drift check confirmed by loop cross-validation (k4 / k5, post-hoc)

Centre RMSE (cm) / rotation RMS (deg), unaligned, against the reference. F = final method (B3s on jitter, C1g without jitter); Q1' = B3s then C1g without the check; Q2 = with the check.

| scene | k | cell | kind | loops | C1g branch | cv mean / se | check | X | F | Q1' | Q2 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fr1 | 4 | rot | no-harm | 2752 | rotation only (E1-dz) | +4.470 / 2.912 | accept | - | 0.00 / 1.51 | 0.50 / 1.55 | 0.50 / 1.55 |
| fr1 | 4 | trans | no-harm | 2752 | input | - | reject | - | 1.85 / 0.00 | 1.85 / 0.00 | 1.85 / 0.00 |
| fr1 | 4 | mixed | no-harm | 2752 | input | - | reject | - | 1.44 / 0.87 | 1.44 / 0.87 | 1.44 / 0.87 |
| fr1 | 4 | mixed+yaw | combo | 2752 | rotation only (E1-dz) | +39.569 / 16.825 | accept | 3.23 / 2.06 | 1.98 / 1.18 | 1.48 / 0.92 | 1.48 / 0.92 |
| fr1 | 4 | mixed+dtrans | combo | 2752 | rotation only (E1-dz) | +9.892 / 5.644 | accept | 3.48 / 1.92 | 2.32 / 0.87 | 2.34 / 1.00 | 2.34 / 1.00 |
| fr3 | 4 | rot | no-harm | 985 | joint (w, v) | +3.516 / 1.931 | accept | - | 0.00 / 0.75 | 1.29 / 0.88 | 1.29 / 0.88 |
| fr3 | 4 | trans | no-harm | 985 | joint (w, v) | +1.779 / 2.260 | reject | - | 2.08 / 0.00 | 2.21 / 0.09 | 2.08 / 0.00 |
| fr3 | 4 | mixed | no-harm | 985 | joint (w, v) | +1.115 / 0.433 | accept | - | 1.09 / 0.62 | 1.72 / 0.68 | 1.72 / 0.68 |
| fr3 | 4 | mixed+yaw | combo | 985 | rotation only (E1-dz) | +147.930 / 54.567 | accept | 5.46 / 2.43 | 4.83 / 1.39 | 1.15 / 0.64 | 1.15 / 0.64 |
| fr3 | 4 | mixed+dtrans | combo | 985 | joint (w, v) | +18.292 / 7.208 | accept | 4.14 / 2.04 | 3.16 / 0.63 | 2.17 / 0.71 | 2.17 / 0.71 |
| fr1 | 5 | rot | no-harm | 2740 | joint (w, v) | +17.820 / 9.582 | accept | - | 0.00 / 1.44 | 1.05 / 1.45 | 1.05 / 1.45 |
| fr1 | 5 | trans | no-harm | 2740 | input | - | reject | - | 1.86 / 0.00 | 1.86 / 0.00 | 1.86 / 0.00 |
| fr1 | 5 | mixed | no-harm | 2740 | input | - | reject | - | 1.33 / 0.86 | 1.33 / 0.86 | 1.33 / 0.86 |
| fr1 | 5 | mixed+yaw | combo | 2740 | rotation only (E1-dz) | +42.779 / 15.477 | accept | 3.29 / 2.23 | 1.87 / 1.27 | 1.34 / 0.86 | 1.34 / 0.86 |
| fr1 | 5 | mixed+dtrans | combo | 2740 | joint (w, v) | +33.678 / 14.257 | accept | 3.51 / 2.04 | 2.22 / 0.86 | 1.81 / 0.88 | 1.81 / 0.88 |
| fr3 | 5 | rot | no-harm | 978 | joint (w, v) | +2.917 / 1.852 | accept | - | 0.00 / 0.72 | 1.28 / 0.89 | 1.28 / 0.89 |
| fr3 | 5 | trans | no-harm | 978 | joint (w, v) | +12.049 / 6.163 | accept | - | 2.56 / 0.00 | 2.25 / 0.06 | 2.25 / 0.06 |
| fr3 | 5 | mixed | no-harm | 978 | input | - | reject | - | 1.17 / 0.61 | 1.17 / 0.61 | 1.17 / 0.61 |
| fr3 | 5 | mixed+yaw | combo | 978 | rotation only (E1-dz) | +151.975 / 55.867 | accept | 5.75 / 2.41 | 5.04 / 1.48 | 1.29 / 0.65 | 1.29 / 0.65 |
| fr3 | 5 | mixed+dtrans | combo | 978 | joint (w, v) | +21.960 / 8.396 | accept | 4.38 / 2.01 | 3.37 / 0.63 | 2.19 / 0.77 | 2.19 / 0.77 |

No-harm: FAIL fr1 k4 rot: +0.50 cm / +0.04 deg; fr3 k4 rot: +1.28 cm / +0.13 deg; fr3 k4 mixed: +0.63 cm / +0.05 deg; fr1 k5 rot: +1.05 cm / +0.01 deg; fr3 k5 rot: +1.28 cm / +0.17 deg
mixed+yaw: F - Q2 centre = +0.50, +3.68, +0.53, +3.76 cm
mixed+dtrans: F - Q2 centre = -0.03, +0.98, +0.41, +1.18 cm

**Section 22: not passed, stop (limitation)**
