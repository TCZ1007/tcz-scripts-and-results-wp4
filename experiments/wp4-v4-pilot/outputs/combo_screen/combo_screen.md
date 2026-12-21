# Section 19 screen: jitter branch, then the drift check (k4 / k5, trajectory only, post-hoc)

Centre RMSE (cm) / rotation RMS (deg), unaligned, against the reference.

| scene | k | cell | kind | branch after the jitter branch | X | e1t | Q1 |
|---|---|---|---|---|---|---|---|
| fr1 | 4 | rot | no-harm | rotation only (E1-dz) | - | 2.01 / 1.61 | 2.19 / 1.74 |
| fr1 | 4 | trans | no-harm | input | - | 1.85 / 0.00 | 1.85 / 0.00 |
| fr1 | 4 | mixed | no-harm | input | - | 1.44 / 0.87 | 1.44 / 0.87 |
| fr1 | 4 | mixed+yaw | combo | rotation only (E1-dz) | 3.23 / 2.06 | 1.98 / 1.18 | 1.48 / 0.92 |
| fr1 | 4 | mixed+dtrans | combo | rotation only (E1-dz) | 3.48 / 1.92 | 2.32 / 0.87 | 2.34 / 1.00 |
| fr1 | 4 | mixed+scale | combo | rotation only (E1-dz) | 3.61 / 1.92 | 2.46 / 0.87 | 2.43 / 0.94 |
| fr3 | 4 | rot | no-harm | rotation only (E1-dz) | - | 1.50 / 0.79 | 1.82 / 0.81 |
| fr3 | 4 | trans | no-harm | joint (w, v) | - | 2.08 / 0.00 | 2.21 / 0.09 |
| fr3 | 4 | mixed | no-harm | joint (w, v) | - | 1.09 / 0.62 | 1.72 / 0.68 |
| fr3 | 4 | mixed+yaw | combo | rotation only (E1-dz) | 5.46 / 2.43 | 4.83 / 1.39 | 1.15 / 0.64 |
| fr3 | 4 | mixed+dtrans | combo | joint (w, v) | 4.14 / 2.04 | 3.16 / 0.63 | 2.17 / 0.71 |
| fr3 | 4 | mixed+scale | combo | joint (w, v) | 4.49 / 2.04 | 3.55 / 0.63 | 3.14 / 0.70 |
| fr1 | 5 | rot | no-harm | joint (w, v) | - | 1.97 / 1.55 | 2.47 / 1.69 |
| fr1 | 5 | trans | no-harm | input | - | 1.86 / 0.00 | 1.86 / 0.00 |
| fr1 | 5 | mixed | no-harm | input | - | 1.33 / 0.86 | 1.33 / 0.86 |
| fr1 | 5 | mixed+yaw | combo | rotation only (E1-dz) | 3.29 / 2.23 | 1.87 / 1.27 | 1.34 / 0.86 |
| fr1 | 5 | mixed+dtrans | combo | joint (w, v) | 3.51 / 2.04 | 2.22 / 0.86 | 1.81 / 0.88 |
| fr1 | 5 | mixed+scale | combo | input | 3.77 / 2.04 | 2.49 / 0.86 | 2.49 / 0.86 |
| fr3 | 5 | rot | no-harm | input | - | 1.44 / 0.78 | 1.44 / 0.78 |
| fr3 | 5 | trans | no-harm | joint (w, v) | - | 2.56 / 0.00 | 2.25 / 0.06 |
| fr3 | 5 | mixed | no-harm | input | - | 1.17 / 0.61 | 1.17 / 0.61 |
| fr3 | 5 | mixed+yaw | combo | rotation only (E1-dz) | 5.75 / 2.41 | 5.04 / 1.48 | 1.29 / 0.65 |
| fr3 | 5 | mixed+dtrans | combo | joint (w, v) | 4.38 / 2.01 | 3.37 / 0.63 | 2.19 / 0.77 |
| fr3 | 5 | mixed+scale | combo | input | 4.48 / 2.01 | 3.41 / 0.61 | 3.41 / 0.61 |

No-harm: FAIL fr1 k4 rot: +0.19 cm / +0.13 deg; fr3 k4 rot: +0.32 cm / +0.02 deg; fr3 k4 trans: +0.13 cm / +0.09 deg; fr3 k4 mixed: +0.63 cm / +0.05 deg; fr1 k5 rot: +0.50 cm / +0.14 deg
mixed+yaw: e1t - Q1 centre = +0.50, +3.68, +0.53, +3.76 cm
mixed+dtrans: e1t - Q1 centre = -0.03, +0.98, +0.41, +1.18 cm

**Section 19: not passed, e1t kept**
