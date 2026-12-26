# Final experiment (rules section 23), validation, 2026-12-26T10:40:45

PSNR deltas in dB; P for gain configurations, N for plain ones. Verdicts only where all 3 seeds exist in both scenes (holds / holds in reverse / maintained / undecided; 'k6 ok' = k6 confirms the direction). B = b6 (not told the form of the drift, rule 23.42); e1h = Method B before that, with a constant-rate model of the drift (rule 23.25), the same without drift; e1s = the same corrections with the fixed limits, trained on 1a only.


## 1 B vs Frozen

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| rot5 | +3.80 / +3.68 / +3.69 | +4.64 / +4.55 / +5.49 | +3.69 / +4.64 | holds, k6 ok |
| trans5 | +3.23 / +3.24 / +3.00 | +4.16 / +4.16 / +3.13 | +3.23 / +4.16 | holds, k6 ok |
| mix5 | +3.79 / +4.63 / +4.44 | +4.35 / +3.78 / +4.52 | +4.44 / +4.35 | holds, k6 ok |
| yaw4 | +0.24 / -0.10 / +0.16 | +1.12 / +1.22 / +1.11 | +0.16 / +1.12 | maintained, k6 ok |
| yaw5 | +8.14 / +8.08 / +8.13 | +7.84 / +7.84 / +7.77 | +8.13 / +7.84 | holds, k6 ok |
| dtr4 | +0.00 / +1.63 / +2.01 | +1.99 / +3.11 / +1.59 | +1.63 / +1.99 | maintained, k6 ok |
| dtr5 | +5.65 / +6.32 / +4.72 | +5.27 / +6.45 / +4.96 | +5.65 / +5.27 | holds, k6 ok |
| exp5 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| blur6 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix5+exp5 | +3.86 / +5.14 / +3.97 | +4.92 / +3.40 / +4.72 | +3.97 / +4.72 | holds, k6 ok |
| mix5+blur6 | +4.03 / +4.34 / +4.46 | +4.52 / +3.74 / +4.37 | +4.34 / +4.37 | holds, k6 ok |
| yaw5+exp5 | +7.25 / +6.98 / +6.99 | +5.15 / +6.37 / +5.51 | +6.99 / +5.51 | holds, k6 ok |
| yaw5+blur6 | +7.99 / +8.00 / +7.98 | +7.93 / +7.85 / +7.60 | +7.99 / +7.85 | holds, k6 ok |
| mix5+yaw5 | +4.11 / +3.87 / +3.60 | +4.61 / +4.51 / +7.31 | +3.87 / +4.61 | holds, k6 ok |
| mix5+dtr5 | +1.47 / +1.35 / +5.04 | +1.82 / +3.10 / +0.54 | +1.47 / +1.82 | holds, k6 ok |
| rot5+trans3 | +3.80 / +3.88 / +3.15 | +4.00 / +4.54 / +5.48 | +3.80 / +4.54 | holds, k6 ok |
| rot3+trans5 | +3.06 / +3.23 / +2.97 | +4.01 / +4.01 / +3.20 | +3.06 / +4.01 | holds, k6 ok |
| rot3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| rot4 | +1.55 / +1.52 / +1.35 | +1.18 / +1.69 / +1.70 | +1.52 / +1.69 | holds, k6 ok |
| trans3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| trans4 | +0.66 / +0.82 / +0.35 | +1.47 / +1.98 / +1.31 | +0.66 / +1.47 | holds, k6 ok |
| mix3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4 | +2.06 / +1.92 / +2.39 | +2.25 / +1.98 / +2.85 | +2.06 / +2.25 | holds, k6 ok |
| exp3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| exp4 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| yaw3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| dtr3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix3+yaw3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4+yaw4 | +0.55 / +0.03 / +0.79 | +2.87 / +3.35 / +2.01 | +0.55 / +2.87 | holds, k6 ok |
| mix3+dtr3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4+dtr4 | -0.10 / +1.38 / +1.66 | +2.14 / +1.95 / -0.14 | +1.38 / +1.95 | maintained, k6 ok |

## 1 form of the drift known (report, 23.42)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| yaw4: form known - Frozen | +3.40 / +3.38 / +3.42 | +4.48 / +4.37 / +4.40 | +3.40 / +4.40 | report only |
| yaw4: B - form known | -3.16 / -3.48 / -3.26 | -3.36 / -3.15 / -3.29 | -3.26 / -3.29 | report only |
| yaw5: form known - Frozen | +8.70 / +8.66 / +8.71 | +8.58 / +8.50 / +8.47 | +8.70 / +8.50 | report only |
| yaw5: B - form known | -0.56 / -0.58 / -0.58 | -0.74 / -0.66 / -0.70 | -0.58 / -0.70 | report only |
| dtr4: form known - Frozen | +0.00 / +0.89 / +2.29 | +0.00 / +0.00 / +0.00 | +0.89 / +0.00 | report only |
| dtr4: B - form known | +0.00 / +0.74 / -0.28 | +1.99 / +3.11 / +1.59 | +0.00 / +1.99 | report only |
| dtr5: form known - Frozen | +0.21 / +0.67 / +3.14 | +0.09 / +2.08 / -0.01 | +0.67 / +0.09 | report only |
| dtr5: B - form known | +5.44 / +5.65 / +1.58 | +5.18 / +4.37 / +4.97 | +5.44 / +4.97 | report only |
| yaw5+exp5: form known - Frozen | +7.72 / +7.63 / +7.33 | +7.49 / +7.31 / +7.82 | +7.63 / +7.49 | report only |
| yaw5+exp5: B - form known | -0.47 / -0.64 / -0.34 | -2.34 / -0.94 / -2.31 | -0.47 / -2.31 | report only |
| yaw5+blur6: form known - Frozen | +8.71 / +8.73 / +8.73 | +8.73 / +8.65 / +8.65 | +8.73 / +8.65 | report only |
| yaw5+blur6: B - form known | -0.72 / -0.72 / -0.74 | -0.81 / -0.81 / -1.05 | -0.72 / -0.81 | report only |
| mix5+yaw5: form known - Frozen | +1.78 / +2.11 / +1.11 | +0.97 / +0.99 / +1.28 | +1.78 / +0.99 | report only |
| mix5+yaw5: B - form known | +2.33 / +1.76 / +2.49 | +3.63 / +3.52 / +6.03 | +2.33 / +3.63 | report only |
| mix5+dtr5: form known - Frozen | +0.21 / +0.75 / +3.00 | +0.42 / -0.49 / +0.70 | +0.75 / +0.42 | report only |
| mix5+dtr5: B - form known | +1.26 / +0.59 / +2.04 | +1.40 / +3.59 / -0.17 | +1.26 / +1.40 | report only |

## 1 fixed limits (report, 23.25)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: fixed limits - Frozen | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| clean: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| rot5: fixed limits - Frozen | +3.80 / +3.68 / +3.69 | +4.64 / +4.55 / +5.49 | +3.69 / +4.64 | report only |
| rot5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| trans5: fixed limits - Frozen | +3.23 / +3.24 / +3.00 | +4.16 / +4.16 / +3.13 | +3.23 / +4.16 | report only |
| trans5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| mix5: fixed limits - Frozen | +3.79 / +4.63 / +4.44 | +4.35 / +3.78 / +4.52 | +4.44 / +4.35 | report only |
| mix5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| yaw4: fixed limits - Frozen | +3.40 / +3.38 / +3.42 | +4.48 / +4.37 / +4.40 | +3.40 / +4.40 | report only |
| yaw4: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| yaw5: fixed limits - Frozen | +8.70 / +8.66 / +8.71 | +8.58 / +8.50 / +8.47 | +8.70 / +8.50 | report only |
| yaw5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| dtr4: fixed limits - Frozen | +0.56 / +0.89 / +2.29 | +0.56 / +2.57 / +0.14 | +0.89 / +0.56 | report only |
| dtr4: left-out loops - fixed limits | -0.56 / +0.00 / +0.00 | -0.56 / -2.57 / -0.14 | +0.00 / -0.56 | report only |
| dtr5: fixed limits - Frozen | +0.21 / +0.67 / +3.14 | +0.09 / +2.08 / -0.01 | +0.67 / +0.09 | report only |
| dtr5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| exp5: fixed limits - Frozen | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| exp5: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| blur6: fixed limits - Frozen | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| blur6: left-out loops - fixed limits | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - nf | +6.05 / +5.66 / +5.96 | +5.82 / +5.51 / +5.39 | +5.96 / +5.51 | holds, k6 ok |
| clean: B - nf_depth | +5.58 / +5.44 / +5.61 | +6.58 / +6.39 / +5.91 | +5.58 / +6.39 | holds, k6 ok |
| clean: B - robust | +4.11 / +4.10 / +4.09 | +3.29 / +3.11 / +3.28 | +4.10 / +3.28 | holds, k6 ok |

## 3 depth loss

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: A+D - A | +0.48 / +0.22 / +0.35 | -0.76 / -0.88 / -0.52 | +0.35 / -0.76 | undecided, k6 ok |
| clean: A+D - Frozen+D | -5.62 / -5.50 / -5.66 | -6.63 / -6.50 / -5.97 | -5.62 / -6.50 | holds in reverse, k6 ok |
| clean: Frozen+D - Frozen | +0.04 / +0.06 / +0.05 | +0.05 / +0.11 / +0.06 | +0.05 / +0.06 | maintained, k6 ok |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| rot5: B - nf | +3.59 / +3.27 / +2.70 | +2.41 / +4.24 / +3.53 | +3.27 / +3.53 | holds, k6 ok |
| rot5: B - nf_depth | +2.37 / +1.85 / +1.44 | +3.29 / +4.29 / +4.14 | +1.85 / +4.14 | holds, k6 ok |
| rot5: B - robust | +0.02 / +0.19 / -0.50 | -0.63 / -0.28 / -0.12 | +0.02 / -0.28 | undecided, k6 NOT ok |

## 3 depth loss

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| rot5: A+D - A | +1.22 / +1.41 / +1.25 | -0.88 / -0.06 / -0.62 | +1.25 / -0.62 | undecided, k6 ok |
| rot5: A+D - Frozen+D | +0.65 / +1.00 / +1.12 | -0.27 / -0.93 / -0.33 | +1.00 / -0.33 | undecided, k6 ok |
| rot5: Frozen+D - Frozen | +0.78 / +0.82 / +1.12 | +1.61 / +1.19 / +1.67 | +0.82 / +1.61 | holds, k6 ok |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| trans5: B - nf | +3.89 / +3.20 / +3.85 | +3.43 / +3.20 / +2.29 | +3.85 / +3.20 | holds, k6 ok |
| trans5: B - nf_depth | +3.12 / +2.32 / +3.29 | +3.73 / +3.39 / +1.35 | +3.12 / +3.39 | holds, k6 ok |
| trans5: B - robust | +0.55 / +1.21 / +0.61 | +0.92 / +1.03 / -0.45 | +0.61 / +0.92 | maintained, k6 NOT ok |

## 3 depth loss

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| trans5: A+D - A | +0.77 / +0.88 / +0.56 | -0.31 / -0.19 / +0.94 | +0.77 / -0.19 | maintained, k6 ok |
| trans5: A+D - Frozen+D | -0.13 / +0.69 / -0.58 | -0.29 / -0.06 / +0.97 | -0.13 / -0.06 | maintained, k6 NOT ok |
| trans5: Frozen+D - Frozen | +0.24 / +0.23 / +0.30 | +0.71 / +0.83 / +0.82 | +0.24 / +0.82 | maintained, k6 ok |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| mix5: B - nf | +3.49 / +3.25 / +2.78 | +3.94 / +3.86 / +3.18 | +3.25 / +3.86 | holds, k6 ok |
| mix5: B - nf_depth | +2.47 / +1.57 / +2.23 | +3.58 / +2.77 / +1.64 | +2.23 / +2.77 | holds, k6 ok |
| mix5: B - robust | -0.17 / +0.38 / -0.04 | +0.19 / -0.09 / -0.40 | -0.04 / -0.09 | maintained, k6 NOT ok |

## 3 depth loss

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| mix5: A+D - A | +1.01 / +1.68 / +0.55 | +0.36 / +1.09 / +1.54 | +1.01 / +1.09 | holds, k6 ok |
| mix5: A+D - Frozen+D | +0.51 / +1.67 / +0.79 | -0.26 / -0.46 / +0.98 | +0.79 / -0.26 | undecided, k6 NOT ok |
| mix5: Frozen+D - Frozen | +0.81 / +1.39 / +1.42 | +1.03 / +1.47 / +1.90 | +1.39 / +1.47 | holds, k6 ok |

## 2 B vs other pose methods

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - external | +9.61 / +9.14 / +9.33 | +4.34 / +4.13 / +4.55 | +9.33 / +4.34 | holds, k6 ok |
| rot5: B - external | +3.59 / +3.09 / +3.28 | -0.63 / -0.14 / +0.62 | +3.28 / -0.14 | maintained, k6 ok |
| trans5: B - external | +5.36 / +5.72 / +3.74 | +2.37 / +0.69 / -2.17 | +5.36 / +0.69 | maintained, k6 NOT ok |
| mix5: B - external | +2.83 / +3.28 / +1.99 | +1.04 / -1.13 / -2.85 | +2.83 / -1.13 | undecided, k6 ok |
| yaw4: B - external | +5.32 / +4.94 / +4.87 | +1.80 / +1.93 / +2.06 | +4.94 / +1.93 | holds, k6 ok |
| dtr4: B - external | +4.43 / +5.29 / +8.22 | +0.76 / +3.57 / +1.01 | +5.29 / +1.01 | holds, k6 ok |
| clean: B - A (H+Depth+E) | +5.02 / +5.59 / +5.17 | +6.82 / +6.24 / +6.41 | +5.17 / +6.41 | holds, k6 ok |
| rot5: B - A (H+Depth+E) | +2.35 / +1.85 / +1.15 | +3.42 / +3.83 / +3.94 | +1.85 / +3.83 | holds, k6 ok |
| trans5: B - A (H+Depth+E) | +3.04 / +2.87 / +2.89 | +3.76 / +3.55 / +1.47 | +2.89 / +3.55 | holds, k6 ok |
| mix5: B - A (H+Depth+E) | +2.21 / +1.62 / +2.08 | +3.48 / +2.28 / +1.46 | +2.08 / +2.28 | holds, k6 ok |

## 8 Method A variants (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: H+Depth+E - H+E | +0.75 / +0.65 / +0.57 | -0.45 / -0.96 / -1.08 | +0.65 / -0.96 | report only |
| clean: H+E - H | +0.29 / -0.57 / +0.22 | -0.55 / +0.24 / +0.05 | +0.22 / +0.05 | report only |
| clean: H+Depth+E - H+Depth | +0.56 / -0.15 / +0.44 | -0.24 / +0.15 / -0.51 | +0.44 / -0.24 | report only |
| rot5: H+Depth+E - H+E | +1.31 / +1.37 / +1.51 | -0.32 / +0.01 / -0.24 | +1.37 / -0.24 | report only |
| rot5: H+E - H | -0.07 / +0.05 / +0.04 | -0.69 / +0.40 / -0.18 | +0.04 / -0.18 | report only |
| rot5: H+Depth+E - H+Depth | +0.03 / +0.00 / +0.30 | -0.13 / +0.46 / +0.20 | +0.03 / +0.20 | report only |
| trans5: H+Depth+E - H+E | +0.86 / +0.43 / +0.53 | -0.47 / -0.04 / +0.56 | +0.53 / -0.04 | report only |
| trans5: H+E - H | -0.01 / -0.10 / +0.44 | +0.14 / -0.32 / +0.26 | -0.01 / +0.14 | report only |
| trans5: H+Depth+E - H+Depth | +0.08 / -0.55 / +0.40 | -0.02 / -0.16 / -0.12 | +0.08 / -0.12 | report only |
| mix5: H+Depth+E - H+E | +1.40 / +1.37 / +0.39 | +0.90 / +1.03 / +1.38 | +1.37 / +1.03 | report only |
| mix5: H+E - H | -0.12 / +0.26 / +0.31 | -0.44 / +0.54 / +0.35 | +0.26 / +0.35 | report only |
| mix5: H+Depth+E - H+Depth | +0.27 / -0.04 / +0.15 | +0.10 / +0.49 / +0.18 | +0.15 / +0.18 | report only |

## 4 exposure

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| exp3: Frozen (gain, P) - plain (N) | +0.20 / +0.29 / +0.25 | +0.23 / +0.07 / +0.11 | +0.25 / +0.11 | maintained, k6 ok |
| exp4: Frozen (gain, P) - plain (N) | +0.41 / +0.52 / +0.58 | +0.67 / +0.19 / +0.46 | +0.52 / +0.46 | holds, k6 ok |
| exp5: Frozen (gain, P) - plain (N) | +0.78 / +1.15 / +1.37 | +2.69 / +1.87 / +1.52 | +1.15 / +1.87 | holds, k6 ok |
| clean: Frozen (gain, P) - plain (N) | +0.20 / +0.17 / +0.20 | +0.25 / +0.10 / +0.18 | +0.20 / +0.18 | maintained, k6 ok |

## 4 exposure (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| clean: B - B plain | +0.20 / +0.17 / +0.20 | +0.25 / +0.10 / +0.18 | +0.20 / +0.18 | report only |
| clean: Robust - Robust plain | +0.08 / +0.08 / – | +0.08 / +0.05 / – | +0.08 / +0.07 | report only |
| rot5: B - B plain | +0.04 / +0.03 / – | +0.01 / +0.03 / – | +0.04 / +0.02 | report only |
| rot5: Robust - Robust plain | +0.07 / +0.05 / – | +0.05 / +0.02 / – | +0.06 / +0.03 | report only |
| trans5: B - B plain | +0.10 / +0.09 / – | +0.11 / +0.03 / – | +0.10 / +0.07 | report only |
| trans5: Robust - Robust plain | +0.08 / +0.04 / – | +0.01 / +0.03 / – | +0.06 / +0.02 | report only |
| exp5: B - B plain | +0.78 / +1.15 / +1.37 | +2.69 / +1.87 / +1.52 | +1.15 / +1.87 | report only |

## 5 blur

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| blur6 Frozen - clean Frozen | +0.13 / +0.12 / +0.15 | +0.06 / +0.15 / +0.16 | +0.13 / +0.15 | report only |

## 7 analysis arm (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| trans5: e1hqs - B | +0.00 / +0.00 / +0.00 | – / – / – | +0.00 / – | report only |
| rot3+trans5: e1hqs - B | +0.00 / +0.00 / +0.00 | – / – / – | +0.00 / – | report only |
| rot3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| rot4: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| trans3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| trans4: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| mix3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| mix4: e1hqs - B | +0.00 / +0.00 / – | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |

## 7 B3s vs B3 (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| rot3: B - B3 | +0.00 / – / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |

## P before and after the metering fix (rule 23.19, post hoc)

Before the fix the training views of Y-package runs (B, analysis arm, B3, Robust, external) and of Method A were metered at the input poses X instead of the poses the model was trained with. Verdicts above use the fixed P.

| comparison | median before fr1 / fr3 | verdict before | median after fr1 / fr3 | verdict after |
|---|---|---|---|---|
| rot5 | +3.68 / +4.61 | holds, k6 ok | +3.69 / +4.64 | holds, k6 ok |
| trans5 | +3.22 / +4.09 | holds, k6 ok | +3.23 / +4.16 | holds, k6 ok |
| mix5 | +4.44 / +4.32 | holds, k6 ok | +4.44 / +4.35 | holds, k6 ok |
| yaw4: form known - Frozen | +3.39 / +4.38 | report only | +3.40 / +4.40 | report only |
| yaw4: B - form known | -3.25 / -3.27 | report only | -3.26 / -3.29 | report only |
| yaw5: form known - Frozen | +8.53 / +8.29 | report only | +8.70 / +8.50 | report only |
| yaw5: B - form known | -0.42 / -0.52 | report only | -0.58 / -0.70 | report only |
| dtr4: form known - Frozen | +0.90 / +0.00 | report only | +0.89 / +0.00 | report only |
| dtr4: B - form known | +0.00 / +1.99 | report only | +0.00 / +1.99 | report only |
| dtr5: form known - Frozen | +0.67 / +0.09 | report only | +0.67 / +0.09 | report only |
| dtr5: B - form known | +5.43 / +4.99 | report only | +5.44 / +4.97 | report only |
| rot5: fixed limits - Frozen | +3.68 / +4.61 | report only | +3.69 / +4.64 | report only |
| trans5: fixed limits - Frozen | +3.22 / +4.09 | report only | +3.23 / +4.16 | report only |
| mix5: fixed limits - Frozen | +4.44 / +4.32 | report only | +4.44 / +4.35 | report only |
| yaw4: fixed limits - Frozen | +3.39 / +4.38 | report only | +3.40 / +4.40 | report only |
| yaw5: fixed limits - Frozen | +8.53 / +8.29 | report only | +8.70 / +8.50 | report only |
| dtr4: fixed limits - Frozen | +0.90 / +0.57 | report only | +0.89 / +0.56 | report only |
| dtr4: left-out loops - fixed limits | +0.00 / -0.57 | report only | +0.00 / -0.56 | report only |
| dtr5: fixed limits - Frozen | +0.67 / +0.09 | report only | +0.67 / +0.09 | report only |
| clean: B - nf | +5.96 / +5.51 | holds, k6 ok | +5.96 / +5.51 | holds, k6 ok |
| clean: A+D - A | +0.35 / -0.76 | undecided, k6 ok | +0.35 / -0.76 | undecided, k6 ok |
| rot5: B - nf | +3.26 / +3.51 | holds, k6 ok | +3.27 / +3.53 | holds, k6 ok |
| rot5: B - nf_depth | +1.85 / +4.13 | holds, k6 ok | +1.85 / +4.14 | holds, k6 ok |
| rot5: B - robust | -0.00 / -0.34 | undecided, k6 NOT ok | +0.02 / -0.28 | undecided, k6 NOT ok |
| trans5: B - nf | +3.86 / +3.19 | holds, k6 ok | +3.85 / +3.20 | holds, k6 ok |
| trans5: B - nf_depth | +3.11 / +3.39 | holds, k6 ok | +3.12 / +3.39 | holds, k6 ok |
| trans5: B - robust | +0.62 / +0.85 | maintained, k6 NOT ok | +0.61 / +0.92 | maintained, k6 NOT ok |
| mix5: B - nf | +3.25 / +3.83 | holds, k6 ok | +3.25 / +3.86 | holds, k6 ok |
| mix5: B - nf_depth | +2.23 / +2.74 | holds, k6 ok | +2.23 / +2.77 | holds, k6 ok |
| mix5: B - robust | -0.04 / -0.12 | maintained, k6 NOT ok | -0.04 / -0.09 | maintained, k6 NOT ok |
| clean: B - external | +9.34 / +4.34 | holds, k6 ok | +9.33 / +4.34 | holds, k6 ok |
| rot5: B - external | +3.29 / -0.14 | maintained, k6 ok | +3.28 / -0.14 | maintained, k6 ok |
| trans5: B - external | +5.36 / +0.69 | maintained, k6 NOT ok | +5.36 / +0.69 | maintained, k6 NOT ok |
| mix5: B - external | +2.83 / -1.10 | undecided, k6 ok | +2.83 / -1.13 | undecided, k6 ok |
| yaw4: B - external | +4.93 / +1.93 | holds, k6 ok | +4.94 / +1.93 | holds, k6 ok |
| dtr4: B - external | +5.27 / +1.03 | holds, k6 ok | +5.29 / +1.01 | holds, k6 ok |
| rot5: B - A (H+Depth+E) | +1.84 / +3.78 | holds, k6 ok | +1.85 / +3.83 | holds, k6 ok |
| trans5: B - A (H+Depth+E) | +2.90 / +3.55 | holds, k6 ok | +2.89 / +3.55 | holds, k6 ok |
| mix5: B - A (H+Depth+E) | +2.08 / +2.25 | holds, k6 ok | +2.08 / +2.28 | holds, k6 ok |
| clean: H+E - H | +0.22 / +0.05 | report only | +0.22 / +0.05 | report only |
| rot5: B - B plain | +0.02 / -0.02 | report only | +0.04 / +0.02 | report only |
| trans5: B - B plain | +0.08 / +0.04 | report only | +0.10 / +0.07 | report only |

## 6 no-amplification test (L5)

| combination | pose gain diff (median fr1 / fr3) | exposure gain diff | trajectory diff cm / deg | verdict |
|---|---|---|---|---|
| mix5+exp5 | +0.07 / +0.20 | -0.43 / -0.61 | +0.00 cm, +0.03 deg / +0.05 cm, +0.03 deg | amplified |
| mix5+blur6 | +0.02 / -0.04 | n/a | +0.23 cm, +0.19 deg / +0.08 cm, +0.02 deg | amplified |
| yaw5+exp5 | -1.09 / -2.26 | -0.97 / -1.55 | -0.03 cm, -0.00 deg / +0.53 cm, +0.09 deg | amplified |
| yaw5+blur6 | -0.14 / +0.01 | n/a | -0.05 cm, +0.04 deg / +0.07 cm, +0.01 deg | not amplified |
| yaw5+exp5 (form of the drift known) | -1.03 / -1.10 | -0.97 / -1.55 | -0.05 cm, -0.03 deg / -0.02 cm, -0.01 deg | report only: amplified |
| yaw5+blur6 (form of the drift known) | +0.02 / +0.15 | n/a | -0.09 cm, -0.07 deg / +0.01 cm, +0.00 deg | report only: not amplified |
| mix3+exp3 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| mix4+exp4 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| mix3+blur3 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| mix4+blur4 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| yaw3+exp3 | – / – | n/a | – cm, – deg / – cm, – deg | pending |
| yaw4+exp4 | – / – | n/a | – cm, – deg / – cm, – deg | pending |

## Per-run metrics

| condition | config | scene | k | PSNR | score | N | SSIM | LPIPS | depth MAE mm | centre RMSE cm | rot RMS deg | ATE SE(3) cm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clean | b6 | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | 0.00 | 0.01 | 0.00 |
| clean | b6 | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | 0.00 | 0.01 | 0.00 |
| clean | b6 | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | 0.00 | 0.01 | 0.00 |
| clean | b6 | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | 0.00 | 0.01 | 0.00 |
| clean | b6 | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | 0.00 | 0.01 | 0.00 |
| clean | b6 | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | 0.00 | 0.01 | 0.00 |
| clean | e1h | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr1 | 4 | 22.57 | P | 20.70 | 0.786 | 0.190 | 81.1 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr1 | 5 | 22.56 | P | 20.70 | 0.787 | 0.191 | 81.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr1 | 6 | 22.56 | P | 20.69 | 0.785 | 0.190 | 89.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 4 | 23.66 | P | 21.67 | 0.802 | 0.183 | 166.9 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 5 | 23.58 | P | 21.71 | 0.801 | 0.186 | 181.7 | 0.00 | 0.01 | 0.00 |
| clean | e1s | fr3 | 6 | 23.62 | P | 21.78 | 0.802 | 0.183 | 174.8 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr1 | 6 | 22.35 | N | 22.35 | 0.783 | 0.197 | 81.5 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | 0.00 | 0.01 | 0.00 |
| clean | e1s_plain | fr3 | 6 | 23.44 | N | 23.44 | 0.800 | 0.186 | 184.4 | 0.00 | 0.01 | 0.00 |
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
| clean | frozen_depth | fr1 | 4 | 22.61 | P | 20.72 | 0.786 | 0.189 | 40.7 | 0.00 | 0.01 | 0.00 |
| clean | frozen_depth | fr1 | 5 | 22.62 | P | 20.74 | 0.788 | 0.191 | 40.5 | 0.00 | 0.01 | 0.00 |
| clean | frozen_depth | fr1 | 6 | 22.61 | P | 20.72 | 0.786 | 0.191 | 40.6 | 0.00 | 0.01 | 0.00 |
| clean | frozen_depth | fr3 | 4 | 23.71 | P | 21.70 | 0.805 | 0.182 | 57.0 | 0.00 | 0.01 | 0.00 |
| clean | frozen_depth | fr3 | 5 | 23.69 | P | 21.69 | 0.805 | 0.181 | 57.7 | 0.00 | 0.01 | 0.00 |
| clean | frozen_depth | fr3 | 6 | 23.68 | P | 21.71 | 0.805 | 0.180 | 58.9 | 0.00 | 0.01 | 0.00 |
| clean | nf | fr1 | 4 | 16.52 | P | 15.89 | 0.601 | 0.243 | 87.4 | 2.02 | 0.80 | 1.13 |
| clean | nf | fr1 | 5 | 16.90 | P | 16.21 | 0.617 | 0.233 | 84.7 | 2.01 | 0.79 | 1.12 |
| clean | nf | fr1 | 6 | 16.59 | P | 15.96 | 0.604 | 0.240 | 85.9 | 1.99 | 0.80 | 1.12 |
| clean | nf | fr3 | 4 | 17.84 | P | 17.21 | 0.628 | 0.241 | 177.1 | 2.27 | 0.44 | 1.69 |
| clean | nf | fr3 | 5 | 18.07 | P | 17.40 | 0.636 | 0.237 | 191.8 | 2.23 | 0.44 | 1.64 |
| clean | nf | fr3 | 6 | 18.24 | P | 17.54 | 0.638 | 0.233 | 175.8 | 2.32 | 0.43 | 1.68 |
| clean | nf_depth | fr1 | 4 | 17.00 | P | 16.30 | 0.619 | 0.227 | 56.5 | 2.36 | 0.81 | 1.18 |
| clean | nf_depth | fr1 | 5 | 17.12 | P | 16.41 | 0.624 | 0.226 | 55.7 | 2.27 | 0.81 | 1.15 |
| clean | nf_depth | fr1 | 6 | 16.95 | P | 16.26 | 0.617 | 0.228 | 56.5 | 2.31 | 0.82 | 1.14 |
| clean | nf_depth | fr3 | 4 | 17.08 | P | 16.50 | 0.608 | 0.261 | 97.1 | 2.57 | 0.50 | 1.77 |
| clean | nf_depth | fr3 | 5 | 17.19 | P | 16.59 | 0.611 | 0.258 | 96.2 | 2.47 | 0.51 | 1.70 |
| clean | nf_depth | fr3 | 6 | 17.72 | P | 17.05 | 0.624 | 0.243 | 88.5 | 2.42 | 0.47 | 1.77 |
| clean | nf_depth_e | fr1 | 4 | 17.55 | P | 16.78 | 0.640 | 0.214 | 53.6 | 2.28 | 0.80 | 1.18 |
| clean | nf_depth_e | fr1 | 5 | 16.97 | P | 16.29 | 0.619 | 0.230 | 57.1 | 2.34 | 0.82 | 1.17 |
| clean | nf_depth_e | fr1 | 6 | 17.39 | P | 16.64 | 0.633 | 0.217 | 54.3 | 2.24 | 0.80 | 1.16 |
| clean | nf_depth_e | fr3 | 4 | 16.84 | P | 16.30 | 0.603 | 0.270 | 99.9 | 2.53 | 0.53 | 1.67 |
| clean | nf_depth_e | fr3 | 5 | 17.34 | P | 16.72 | 0.613 | 0.253 | 95.2 | 2.50 | 0.50 | 1.75 |
| clean | nf_depth_e | fr3 | 6 | 17.21 | P | 16.61 | 0.610 | 0.256 | 95.0 | 2.50 | 0.50 | 1.74 |
| clean | nf_e | fr1 | 4 | 16.81 | P | 16.14 | 0.611 | 0.235 | 85.7 | 1.98 | 0.80 | 1.13 |
| clean | nf_e | fr1 | 5 | 16.33 | P | 15.72 | 0.596 | 0.250 | 88.2 | 2.07 | 0.82 | 1.15 |
| clean | nf_e | fr1 | 6 | 16.82 | P | 16.15 | 0.612 | 0.235 | 84.9 | 1.98 | 0.80 | 1.11 |
| clean | nf_e | fr3 | 4 | 17.29 | P | 16.70 | 0.616 | 0.257 | 183.6 | 2.29 | 0.48 | 1.53 |
| clean | nf_e | fr3 | 5 | 18.31 | P | 17.56 | 0.642 | 0.232 | 191.7 | 2.19 | 0.44 | 1.65 |
| clean | nf_e | fr3 | 6 | 18.29 | P | 17.57 | 0.641 | 0.233 | 201.0 | 2.09 | 0.44 | 1.56 |
| clean | plain | fr1 | 4 | 22.37 | N | 22.37 | 0.783 | 0.196 | 83.9 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr1 | 5 | 22.39 | N | 22.39 | 0.785 | 0.197 | 84.2 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr1 | 6 | 22.35 | N | 22.35 | 0.783 | 0.197 | 81.5 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr3 | 4 | 23.41 | N | 23.41 | 0.800 | 0.189 | 211.4 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr3 | 5 | 23.48 | N | 23.48 | 0.800 | 0.187 | 178.1 | 0.00 | 0.01 | 0.00 |
| clean | plain | fr3 | 6 | 23.44 | N | 23.44 | 0.800 | 0.186 | 184.4 | 0.00 | 0.01 | 0.00 |
| clean | robust | fr1 | 4 | 18.46 | P | 17.54 | 0.655 | 0.225 | 72.5 | 2.39 | 1.29 | 2.31 |
| clean | robust | fr1 | 5 | 18.46 | P | 17.55 | 0.657 | 0.228 | 73.8 | 2.44 | 1.32 | 2.34 |
| clean | robust | fr1 | 6 | 18.47 | P | 17.55 | 0.656 | 0.226 | 73.6 | 2.41 | 1.30 | 2.32 |
| clean | robust | fr3 | 4 | 20.37 | P | 19.29 | 0.697 | 0.215 | 168.1 | 1.85 | 0.77 | 1.85 |
| clean | robust | fr3 | 5 | 20.47 | P | 19.31 | 0.699 | 0.214 | 190.8 | 1.83 | 0.77 | 1.82 |
| clean | robust | fr3 | 6 | 20.34 | P | 19.16 | 0.695 | 0.218 | 181.5 | 1.89 | 0.79 | 1.89 |
| clean | robust_plain | fr1 | 4 | 18.38 | N | 18.38 | 0.654 | 0.231 | 78.6 | 2.39 | 1.29 | 2.31 |
| clean | robust_plain | fr1 | 5 | 18.38 | N | 18.38 | 0.655 | 0.234 | 77.7 | 2.44 | 1.32 | 2.34 |
| clean | robust_plain | fr3 | 4 | 20.29 | N | 20.29 | 0.695 | 0.221 | 212.0 | 1.85 | 0.77 | 1.85 |
| clean | robust_plain | fr3 | 5 | 20.42 | N | 20.42 | 0.698 | 0.219 | 201.5 | 1.83 | 0.77 | 1.82 |
| rot5 | b6 | fr1 | 4 | 16.59 | P | 15.94 | 0.610 | 0.347 | 109.1 | 0.00 | 1.51 | 0.00 |
| rot5 | b6 | fr1 | 5 | 16.51 | P | 15.90 | 0.602 | 0.349 | 95.4 | 0.00 | 1.44 | 0.00 |
| rot5 | b6 | fr1 | 6 | 16.50 | P | 15.89 | 0.601 | 0.328 | 96.9 | 0.00 | 1.40 | 0.00 |
| rot5 | b6 | fr3 | 4 | 18.91 | P | 18.03 | 0.647 | 0.249 | 188.8 | 0.00 | 0.75 | 0.00 |
| rot5 | b6 | fr3 | 5 | 19.29 | P | 18.34 | 0.660 | 0.241 | 193.4 | 0.00 | 0.72 | 0.00 |
| rot5 | b6 | fr3 | 6 | 19.68 | P | 18.68 | 0.676 | 0.241 | 188.6 | 0.00 | 0.73 | 0.00 |
| rot5 | e1h | fr1 | 4 | 16.59 | P | 15.94 | 0.610 | 0.347 | 109.1 | 0.00 | 1.51 | 0.00 |
| rot5 | e1h | fr1 | 5 | 16.51 | P | 15.90 | 0.602 | 0.349 | 95.4 | 0.00 | 1.44 | 0.00 |
| rot5 | e1h | fr1 | 6 | 16.50 | P | 15.89 | 0.601 | 0.328 | 96.9 | 0.00 | 1.40 | 0.00 |
| rot5 | e1h | fr3 | 4 | 18.91 | P | 18.03 | 0.647 | 0.249 | 188.8 | 0.00 | 0.75 | 0.00 |
| rot5 | e1h | fr3 | 5 | 19.29 | P | 18.34 | 0.660 | 0.241 | 193.4 | 0.00 | 0.72 | 0.00 |
| rot5 | e1h | fr3 | 6 | 19.68 | P | 18.68 | 0.676 | 0.241 | 188.6 | 0.00 | 0.73 | 0.00 |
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
| rot5 | frozen_depth | fr1 | 4 | 13.57 | P | 13.03 | 0.550 | 0.584 | 92.7 | 0.00 | 7.04 | 0.00 |
| rot5 | frozen_depth | fr1 | 5 | 13.66 | P | 13.08 | 0.549 | 0.589 | 101.4 | 0.00 | 7.50 | 0.00 |
| rot5 | frozen_depth | fr1 | 6 | 13.93 | P | 13.39 | 0.557 | 0.583 | 87.7 | 0.00 | 7.13 | 0.00 |
| rot5 | frozen_depth | fr3 | 4 | 15.88 | P | 15.51 | 0.576 | 0.549 | 185.4 | 0.00 | 4.52 | 0.00 |
| rot5 | frozen_depth | fr3 | 5 | 15.93 | P | 15.52 | 0.575 | 0.554 | 182.4 | 0.00 | 4.47 | 0.00 |
| rot5 | frozen_depth | fr3 | 6 | 15.87 | P | 15.47 | 0.572 | 0.557 | 209.5 | 0.00 | 4.22 | 0.00 |
| rot5 | nf | fr1 | 4 | 13.00 | P | 12.58 | 0.517 | 0.453 | 285.8 | 6.74 | 2.84 | 5.60 |
| rot5 | nf | fr1 | 5 | 13.25 | P | 12.80 | 0.525 | 0.443 | 265.6 | 5.90 | 2.78 | 4.69 |
| rot5 | nf | fr1 | 6 | 13.80 | P | 13.31 | 0.536 | 0.393 | 182.5 | 5.33 | 2.30 | 3.66 |
| rot5 | nf | fr3 | 4 | 16.49 | P | 16.12 | 0.589 | 0.351 | 328.2 | 5.28 | 1.58 | 4.53 |
| rot5 | nf | fr3 | 5 | 15.06 | P | 14.77 | 0.550 | 0.405 | 350.0 | 5.42 | 1.50 | 4.63 |
| rot5 | nf | fr3 | 6 | 16.16 | P | 15.81 | 0.585 | 0.341 | 293.6 | 4.71 | 1.19 | 3.69 |
| rot5 | nf_depth | fr1 | 4 | 14.22 | P | 13.68 | 0.549 | 0.357 | 94.8 | 5.76 | 2.09 | 3.33 |
| rot5 | nf_depth | fr1 | 5 | 14.66 | P | 14.10 | 0.565 | 0.337 | 86.6 | 5.59 | 2.10 | 3.24 |
| rot5 | nf_depth | fr1 | 6 | 15.05 | P | 14.47 | 0.573 | 0.318 | 81.5 | 5.17 | 1.86 | 3.01 |
| rot5 | nf_depth | fr3 | 4 | 15.61 | P | 15.19 | 0.571 | 0.345 | 146.5 | 5.82 | 1.22 | 4.48 |
| rot5 | nf_depth | fr3 | 5 | 15.00 | P | 14.60 | 0.553 | 0.371 | 155.7 | 5.68 | 1.22 | 4.24 |
| rot5 | nf_depth | fr3 | 6 | 15.54 | P | 15.12 | 0.571 | 0.348 | 143.8 | 5.33 | 1.04 | 3.89 |
| rot5 | nf_depth_e | fr1 | 4 | 14.24 | P | 13.71 | 0.550 | 0.356 | 94.5 | 5.79 | 2.04 | 3.38 |
| rot5 | nf_depth_e | fr1 | 5 | 14.67 | P | 14.10 | 0.565 | 0.335 | 87.0 | 5.61 | 2.08 | 3.30 |
| rot5 | nf_depth_e | fr1 | 6 | 15.35 | P | 14.74 | 0.581 | 0.307 | 78.4 | 4.97 | 1.84 | 2.92 |
| rot5 | nf_depth_e | fr3 | 4 | 15.48 | P | 15.07 | 0.569 | 0.353 | 147.1 | 5.74 | 1.20 | 4.25 |
| rot5 | nf_depth_e | fr3 | 5 | 15.46 | P | 15.03 | 0.565 | 0.348 | 146.6 | 5.51 | 1.19 | 4.29 |
| rot5 | nf_depth_e | fr3 | 6 | 15.74 | P | 15.30 | 0.574 | 0.340 | 138.1 | 5.34 | 1.01 | 3.99 |
| rot5 | nf_e | fr1 | 4 | 12.93 | P | 12.51 | 0.514 | 0.453 | 252.9 | 6.56 | 2.69 | 5.27 |
| rot5 | nf_e | fr1 | 5 | 13.30 | P | 12.85 | 0.526 | 0.433 | 237.1 | 5.77 | 2.66 | 4.35 |
| rot5 | nf_e | fr1 | 6 | 13.84 | P | 13.35 | 0.536 | 0.392 | 181.0 | 5.14 | 2.27 | 3.55 |
| rot5 | nf_e | fr3 | 4 | 15.80 | P | 15.46 | 0.572 | 0.386 | 410.7 | 5.79 | 1.74 | 5.18 |
| rot5 | nf_e | fr3 | 5 | 15.45 | P | 15.20 | 0.562 | 0.365 | 302.4 | 5.10 | 1.36 | 4.11 |
| rot5 | nf_e | fr3 | 6 | 15.98 | P | 15.60 | 0.580 | 0.352 | 323.8 | 4.94 | 1.17 | 4.01 |
| rot5 | plain | fr1 | 4 | 12.47 | N | 12.47 | 0.502 | 0.602 | 471.8 | 0.00 | 7.04 | 0.00 |
| rot5 | plain | fr1 | 5 | 12.47 | N | 12.47 | 0.490 | 0.607 | 500.7 | 0.00 | 7.50 | 0.00 |
| rot5 | plain | fr1 | 6 | 12.88 | N | 12.88 | 0.511 | 0.598 | 415.6 | 0.00 | 7.13 | 0.00 |
| rot5 | plain | fr3 | 4 | 14.58 | N | 14.58 | 0.538 | 0.603 | 786.7 | 0.00 | 4.52 | 0.00 |
| rot5 | plain | fr3 | 5 | 14.52 | N | 14.52 | 0.527 | 0.606 | 791.9 | 0.00 | 4.47 | 0.00 |
| rot5 | plain | fr3 | 6 | 14.87 | N | 14.87 | 0.535 | 0.593 | 721.6 | 0.00 | 4.22 | 0.00 |
| rot5 | robust | fr1 | 4 | 16.57 | P | 15.93 | 0.601 | 0.284 | 90.4 | 2.50 | 1.61 | 2.29 |
| rot5 | robust | fr1 | 5 | 16.33 | P | 15.71 | 0.593 | 0.289 | 92.8 | 2.48 | 1.67 | 2.36 |
| rot5 | robust | fr1 | 6 | 17.00 | P | 16.34 | 0.612 | 0.277 | 82.2 | 2.45 | 1.52 | 2.37 |
| rot5 | robust | fr3 | 4 | 19.53 | P | 18.59 | 0.670 | 0.231 | 184.4 | 1.95 | 0.89 | 1.94 |
| rot5 | robust | fr3 | 5 | 19.57 | P | 18.49 | 0.676 | 0.237 | 190.5 | 1.88 | 0.90 | 1.88 |
| rot5 | robust | fr3 | 6 | 19.80 | P | 18.72 | 0.681 | 0.237 | 194.2 | 1.90 | 0.90 | 1.89 |
| rot5 | robust_plain | fr1 | 4 | 16.50 | N | 16.50 | 0.599 | 0.290 | 86.2 | 2.50 | 1.61 | 2.29 |
| rot5 | robust_plain | fr1 | 5 | 16.28 | N | 16.28 | 0.592 | 0.293 | 88.0 | 2.48 | 1.67 | 2.36 |
| rot5 | robust_plain | fr3 | 4 | 19.48 | N | 19.48 | 0.669 | 0.235 | 193.4 | 1.95 | 0.89 | 1.94 |
| rot5 | robust_plain | fr3 | 5 | 19.56 | N | 19.56 | 0.676 | 0.240 | 205.1 | 1.88 | 0.90 | 1.88 |
| trans5 | b6 | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | b6 | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | b6 | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
| trans5 | b6 | fr3 | 4 | 19.50 | P | 18.50 | 0.675 | 0.253 | 192.8 | 2.08 | 0.01 | 1.67 |
| trans5 | b6 | fr3 | 5 | 19.00 | P | 18.28 | 0.663 | 0.275 | 199.9 | 2.56 | 0.01 | 2.06 |
| trans5 | b6 | fr3 | 6 | 18.29 | P | 17.61 | 0.644 | 0.285 | 207.7 | 2.64 | 0.01 | 1.84 |
| trans5 | e1h | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | e1h | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | e1h | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
| trans5 | e1h | fr3 | 4 | 19.50 | P | 18.50 | 0.675 | 0.253 | 192.8 | 2.08 | 0.01 | 1.67 |
| trans5 | e1h | fr3 | 5 | 19.00 | P | 18.28 | 0.663 | 0.275 | 199.9 | 2.56 | 0.01 | 2.06 |
| trans5 | e1h | fr3 | 6 | 18.29 | P | 17.61 | 0.644 | 0.285 | 207.7 | 2.64 | 0.01 | 1.84 |
| trans5 | e1hqs | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | e1hqs | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | e1hqs | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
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
| trans5 | frozen_depth | fr1 | 4 | 15.67 | P | 15.02 | 0.598 | 0.483 | 62.8 | 7.18 | 0.01 | 7.18 |
| trans5 | frozen_depth | fr1 | 5 | 15.66 | P | 15.04 | 0.601 | 0.483 | 64.2 | 7.45 | 0.01 | 7.39 |
| trans5 | frozen_depth | fr1 | 6 | 15.23 | P | 14.65 | 0.589 | 0.496 | 67.3 | 7.62 | 0.01 | 7.60 |
| trans5 | frozen_depth | fr3 | 4 | 16.06 | P | 15.63 | 0.577 | 0.527 | 157.0 | 11.69 | 0.01 | 11.62 |
| trans5 | frozen_depth | fr3 | 5 | 15.68 | P | 15.31 | 0.566 | 0.540 | 166.4 | 12.56 | 0.01 | 12.45 |
| trans5 | frozen_depth | fr3 | 6 | 15.98 | P | 15.48 | 0.575 | 0.524 | 157.3 | 12.21 | 0.01 | 12.04 |
| trans5 | nf | fr1 | 4 | 14.77 | P | 14.24 | 0.552 | 0.317 | 114.8 | 3.40 | 1.10 | 1.60 |
| trans5 | nf | fr1 | 5 | 15.47 | P | 14.90 | 0.574 | 0.288 | 103.4 | 2.62 | 1.05 | 1.53 |
| trans5 | nf | fr1 | 6 | 14.09 | P | 13.61 | 0.538 | 0.353 | 124.4 | 3.87 | 1.11 | 1.63 |
| trans5 | nf | fr3 | 4 | 16.07 | P | 15.64 | 0.584 | 0.335 | 268.2 | 5.49 | 0.80 | 4.08 |
| trans5 | nf | fr3 | 5 | 15.81 | P | 15.44 | 0.573 | 0.347 | 274.8 | 5.96 | 0.94 | 4.29 |
| trans5 | nf | fr3 | 6 | 16.00 | P | 15.62 | 0.580 | 0.333 | 251.5 | 5.54 | 0.86 | 4.69 |
| trans5 | nf_depth | fr1 | 4 | 15.54 | P | 14.94 | 0.580 | 0.280 | 72.6 | 3.62 | 1.04 | 1.66 |
| trans5 | nf_depth | fr1 | 5 | 16.35 | P | 15.71 | 0.605 | 0.251 | 59.0 | 2.86 | 0.98 | 1.59 |
| trans5 | nf_depth | fr1 | 6 | 14.65 | P | 14.14 | 0.553 | 0.321 | 81.4 | 3.98 | 1.07 | 1.73 |
| trans5 | nf_depth | fr3 | 4 | 15.77 | P | 15.31 | 0.574 | 0.336 | 141.0 | 5.73 | 0.77 | 4.17 |
| trans5 | nf_depth | fr3 | 5 | 15.61 | P | 15.16 | 0.569 | 0.337 | 146.5 | 6.11 | 0.82 | 4.34 |
| trans5 | nf_depth | fr3 | 6 | 16.94 | P | 16.39 | 0.605 | 0.283 | 105.0 | 5.19 | 0.82 | 4.44 |
| trans5 | nf_depth_e | fr1 | 4 | 15.63 | P | 15.02 | 0.581 | 0.277 | 71.8 | 3.58 | 1.04 | 1.69 |
| trans5 | nf_depth_e | fr1 | 5 | 15.80 | P | 15.22 | 0.587 | 0.271 | 63.0 | 2.86 | 1.02 | 1.56 |
| trans5 | nf_depth_e | fr1 | 6 | 15.05 | P | 14.51 | 0.566 | 0.300 | 76.8 | 3.95 | 1.04 | 1.82 |
| trans5 | nf_depth_e | fr3 | 4 | 15.74 | P | 15.29 | 0.574 | 0.337 | 142.5 | 5.78 | 0.78 | 4.27 |
| trans5 | nf_depth_e | fr3 | 5 | 15.45 | P | 15.02 | 0.566 | 0.350 | 150.0 | 6.04 | 0.85 | 4.17 |
| trans5 | nf_depth_e | fr3 | 6 | 16.82 | P | 16.30 | 0.604 | 0.289 | 106.5 | 5.10 | 0.79 | 4.26 |
| trans5 | nf_e | fr1 | 4 | 14.76 | P | 14.24 | 0.552 | 0.317 | 114.6 | 3.39 | 1.11 | 1.62 |
| trans5 | nf_e | fr1 | 5 | 15.37 | P | 14.82 | 0.572 | 0.291 | 103.4 | 2.65 | 1.08 | 1.54 |
| trans5 | nf_e | fr1 | 6 | 14.53 | P | 14.01 | 0.550 | 0.329 | 117.4 | 3.90 | 1.08 | 1.68 |
| trans5 | nf_e | fr3 | 4 | 16.21 | P | 15.77 | 0.585 | 0.324 | 237.4 | 5.32 | 0.78 | 3.98 |
| trans5 | nf_e | fr3 | 5 | 15.49 | P | 15.18 | 0.563 | 0.366 | 280.0 | 5.89 | 0.90 | 4.16 |
| trans5 | nf_e | fr3 | 6 | 16.26 | P | 15.86 | 0.592 | 0.323 | 277.9 | 5.26 | 0.93 | 4.53 |
| trans5 | plain | fr1 | 4 | 15.35 | N | 15.35 | 0.586 | 0.492 | 172.4 | 7.18 | 0.01 | 7.18 |
| trans5 | plain | fr1 | 5 | 15.28 | N | 15.28 | 0.586 | 0.494 | 166.9 | 7.45 | 0.01 | 7.39 |
| trans5 | plain | fr1 | 6 | 14.91 | N | 14.91 | 0.574 | 0.500 | 181.4 | 7.62 | 0.01 | 7.60 |
| trans5 | plain | fr3 | 4 | 15.40 | N | 15.40 | 0.550 | 0.554 | 451.1 | 11.69 | 0.01 | 11.62 |
| trans5 | plain | fr3 | 5 | 14.81 | N | 14.81 | 0.537 | 0.578 | 555.0 | 12.56 | 0.01 | 12.45 |
| trans5 | plain | fr3 | 6 | 15.02 | N | 15.02 | 0.540 | 0.563 | 532.9 | 12.21 | 0.01 | 12.04 |
| trans5 | robust | fr1 | 4 | 18.12 | P | 17.29 | 0.651 | 0.236 | 80.8 | 2.43 | 1.30 | 2.39 |
| trans5 | robust | fr1 | 5 | 17.46 | P | 16.76 | 0.630 | 0.256 | 78.6 | 2.60 | 1.32 | 2.40 |
| trans5 | robust | fr1 | 6 | 17.33 | P | 16.65 | 0.629 | 0.261 | 77.6 | 2.56 | 1.31 | 2.41 |
| trans5 | robust | fr3 | 4 | 18.58 | P | 17.79 | 0.646 | 0.251 | 193.7 | 2.59 | 0.83 | 2.28 |
| trans5 | robust | fr3 | 5 | 17.97 | P | 17.45 | 0.628 | 0.267 | 199.0 | 2.85 | 0.80 | 2.37 |
| trans5 | robust | fr3 | 6 | 18.74 | P | 17.98 | 0.654 | 0.245 | 179.7 | 3.03 | 0.87 | 2.33 |
| trans5 | robust_plain | fr1 | 4 | 18.03 | N | 18.03 | 0.649 | 0.240 | 80.0 | 2.43 | 1.30 | 2.39 |
| trans5 | robust_plain | fr1 | 5 | 17.42 | N | 17.42 | 0.628 | 0.260 | 75.3 | 2.60 | 1.32 | 2.40 |
| trans5 | robust_plain | fr3 | 4 | 18.57 | N | 18.57 | 0.645 | 0.257 | 207.8 | 2.59 | 0.83 | 2.28 |
| trans5 | robust_plain | fr3 | 5 | 17.94 | N | 17.94 | 0.628 | 0.270 | 217.1 | 2.85 | 0.80 | 2.37 |
| mix5 | b6 | fr1 | 4 | 16.15 | P | 15.51 | 0.591 | 0.307 | 97.0 | 1.96 | 1.62 | 1.88 |
| mix5 | b6 | fr1 | 5 | 16.23 | P | 15.63 | 0.589 | 0.335 | 111.2 | 1.92 | 1.50 | 1.67 |
| mix5 | b6 | fr1 | 6 | 16.22 | P | 15.70 | 0.585 | 0.302 | 85.4 | 1.94 | 1.44 | 1.84 |
| mix5 | b6 | fr3 | 4 | 18.18 | P | 17.41 | 0.630 | 0.263 | 193.9 | 2.27 | 0.85 | 1.87 |
| mix5 | b6 | fr3 | 5 | 17.19 | P | 16.59 | 0.603 | 0.283 | 197.2 | 2.62 | 0.89 | 2.14 |
| mix5 | b6 | fr3 | 6 | 17.58 | P | 17.02 | 0.619 | 0.278 | 210.9 | 2.83 | 0.83 | 2.10 |
| mix5 | e1h | fr1 | 4 | 16.15 | P | 15.51 | 0.591 | 0.307 | 97.0 | 1.96 | 1.62 | 1.88 |
| mix5 | e1h | fr1 | 5 | 16.23 | P | 15.63 | 0.589 | 0.335 | 111.2 | 1.92 | 1.50 | 1.67 |
| mix5 | e1h | fr1 | 6 | 16.22 | P | 15.70 | 0.585 | 0.302 | 85.4 | 1.94 | 1.44 | 1.84 |
| mix5 | e1h | fr3 | 4 | 18.18 | P | 17.41 | 0.630 | 0.263 | 193.9 | 2.27 | 0.85 | 1.87 |
| mix5 | e1h | fr3 | 5 | 17.19 | P | 16.59 | 0.603 | 0.283 | 197.2 | 2.62 | 0.89 | 2.14 |
| mix5 | e1h | fr3 | 6 | 17.58 | P | 17.02 | 0.619 | 0.278 | 210.9 | 2.83 | 0.83 | 2.10 |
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
| mix5 | frozen_depth | fr1 | 4 | 13.17 | P | 12.59 | 0.535 | 0.586 | 103.5 | 7.18 | 7.04 | 7.18 |
| mix5 | frozen_depth | fr1 | 5 | 12.98 | P | 12.49 | 0.526 | 0.595 | 119.2 | 7.45 | 7.50 | 7.39 |
| mix5 | frozen_depth | fr1 | 6 | 13.20 | P | 12.71 | 0.535 | 0.594 | 107.4 | 7.62 | 7.13 | 7.60 |
| mix5 | frozen_depth | fr3 | 4 | 14.86 | P | 14.57 | 0.543 | 0.597 | 250.1 | 11.69 | 4.52 | 11.62 |
| mix5 | frozen_depth | fr3 | 5 | 14.88 | P | 14.62 | 0.542 | 0.604 | 242.7 | 12.56 | 4.47 | 12.45 |
| mix5 | frozen_depth | fr3 | 6 | 14.97 | P | 14.66 | 0.546 | 0.606 | 269.1 | 12.21 | 4.22 | 12.04 |
| mix5 | nf | fr1 | 4 | 12.66 | P | 12.23 | 0.507 | 0.482 | 318.9 | 6.89 | 3.27 | 5.62 |
| mix5 | nf | fr1 | 5 | 12.98 | P | 12.55 | 0.516 | 0.464 | 334.8 | 6.65 | 3.69 | 5.68 |
| mix5 | nf | fr1 | 6 | 13.45 | P | 12.96 | 0.532 | 0.426 | 218.0 | 7.03 | 2.88 | 5.08 |
| mix5 | nf | fr3 | 4 | 14.24 | P | 14.12 | 0.531 | 0.478 | 509.1 | 8.93 | 2.18 | 8.19 |
| mix5 | nf | fr3 | 5 | 13.33 | P | 13.23 | 0.513 | 0.560 | 675.7 | 9.18 | 2.42 | 8.20 |
| mix5 | nf | fr3 | 6 | 14.40 | P | 14.13 | 0.534 | 0.483 | 555.0 | 9.47 | 2.13 | 9.16 |
| mix5 | nf_depth | fr1 | 4 | 13.67 | P | 13.16 | 0.534 | 0.391 | 110.3 | 6.65 | 2.25 | 3.72 |
| mix5 | nf_depth | fr1 | 5 | 14.65 | P | 14.08 | 0.567 | 0.340 | 86.0 | 5.86 | 2.45 | 3.94 |
| mix5 | nf_depth | fr1 | 6 | 13.99 | P | 13.48 | 0.547 | 0.377 | 101.7 | 6.68 | 2.50 | 3.73 |
| mix5 | nf_depth | fr3 | 4 | 14.60 | P | 14.25 | 0.548 | 0.416 | 190.8 | 8.72 | 1.61 | 7.04 |
| mix5 | nf_depth | fr3 | 5 | 14.42 | P | 14.07 | 0.541 | 0.424 | 202.3 | 8.71 | 1.56 | 6.14 |
| mix5 | nf_depth | fr3 | 6 | 15.94 | P | 15.50 | 0.580 | 0.345 | 143.6 | 7.17 | 1.30 | 6.04 |
| mix5 | nf_depth_e | fr1 | 4 | 13.94 | P | 13.41 | 0.541 | 0.376 | 103.7 | 6.37 | 2.21 | 3.77 |
| mix5 | nf_depth_e | fr1 | 5 | 14.61 | P | 14.06 | 0.567 | 0.342 | 85.4 | 5.84 | 2.39 | 3.88 |
| mix5 | nf_depth_e | fr1 | 6 | 14.14 | P | 13.63 | 0.551 | 0.369 | 97.3 | 6.47 | 2.18 | 3.59 |
| mix5 | nf_depth_e | fr3 | 4 | 14.70 | P | 14.35 | 0.551 | 0.413 | 187.7 | 8.78 | 1.58 | 7.16 |
| mix5 | nf_depth_e | fr3 | 5 | 14.91 | P | 14.52 | 0.553 | 0.395 | 183.6 | 8.52 | 1.44 | 6.18 |
| mix5 | nf_depth_e | fr3 | 6 | 16.12 | P | 15.65 | 0.585 | 0.335 | 138.2 | 7.08 | 1.26 | 6.13 |
| mix5 | nf_e | fr1 | 4 | 12.54 | P | 12.09 | 0.505 | 0.486 | 322.5 | 7.06 | 3.25 | 5.79 |
| mix5 | nf_e | fr1 | 5 | 13.24 | P | 12.80 | 0.522 | 0.448 | 300.2 | 6.73 | 3.50 | 5.89 |
| mix5 | nf_e | fr1 | 6 | 13.75 | P | 13.25 | 0.537 | 0.408 | 210.1 | 6.19 | 2.70 | 4.21 |
| mix5 | nf_e | fr3 | 4 | 13.80 | P | 13.73 | 0.523 | 0.503 | 563.7 | 9.03 | 2.26 | 8.30 |
| mix5 | nf_e | fr3 | 5 | 13.88 | P | 13.77 | 0.522 | 0.499 | 530.3 | 8.88 | 2.07 | 7.61 |
| mix5 | nf_e | fr3 | 6 | 14.75 | P | 14.44 | 0.547 | 0.457 | 526.0 | 7.95 | 1.91 | 7.46 |
| mix5 | plain | fr1 | 4 | 12.07 | N | 12.07 | 0.479 | 0.602 | 483.1 | 7.18 | 7.04 | 7.18 |
| mix5 | plain | fr1 | 5 | 11.46 | N | 11.46 | 0.467 | 0.638 | 542.7 | 7.45 | 7.50 | 7.39 |
| mix5 | plain | fr1 | 6 | 12.01 | N | 12.01 | 0.483 | 0.630 | 455.4 | 7.62 | 7.13 | 7.60 |
| mix5 | plain | fr3 | 4 | 13.54 | N | 13.54 | 0.497 | 0.642 | 813.8 | 11.69 | 4.52 | 11.62 |
| mix5 | plain | fr3 | 5 | 13.34 | N | 13.34 | 0.489 | 0.651 | 913.6 | 12.56 | 4.47 | 12.45 |
| mix5 | plain | fr3 | 6 | 13.53 | N | 13.53 | 0.494 | 0.647 | 900.9 | 12.21 | 4.22 | 12.04 |
| mix5 | robust | fr1 | 4 | 16.32 | P | 15.69 | 0.596 | 0.298 | 86.2 | 2.56 | 1.64 | 2.41 |
| mix5 | robust | fr1 | 5 | 15.84 | P | 15.31 | 0.582 | 0.308 | 90.5 | 2.67 | 1.70 | 2.40 |
| mix5 | robust | fr1 | 6 | 16.27 | P | 15.74 | 0.589 | 0.307 | 82.8 | 2.62 | 1.54 | 2.47 |
| mix5 | robust | fr3 | 4 | 17.98 | P | 17.28 | 0.626 | 0.277 | 207.5 | 2.69 | 0.96 | 2.36 |
| mix5 | robust | fr3 | 5 | 17.28 | P | 16.77 | 0.604 | 0.292 | 235.5 | 2.92 | 0.95 | 2.43 |
| mix5 | robust | fr3 | 6 | 17.98 | P | 17.38 | 0.627 | 0.274 | 213.5 | 3.07 | 0.97 | 2.40 |
| yaw4 | b6 | fr1 | 4 | 19.10 | P | 18.03 | 0.664 | 0.217 | 77.0 | 1.06 | 0.68 | 0.26 |
| yaw4 | b6 | fr1 | 5 | 18.83 | P | 17.69 | 0.661 | 0.234 | 84.9 | 1.06 | 0.69 | 0.26 |
| yaw4 | b6 | fr1 | 6 | 19.00 | P | 17.95 | 0.663 | 0.219 | 70.5 | 1.08 | 0.70 | 0.27 |
| yaw4 | b6 | fr3 | 4 | 19.32 | P | 18.41 | 0.669 | 0.231 | 169.8 | 2.04 | 0.49 | 0.40 |
| yaw4 | b6 | fr3 | 5 | 19.37 | P | 18.47 | 0.670 | 0.230 | 173.6 | 2.00 | 0.48 | 0.39 |
| yaw4 | b6 | fr3 | 6 | 19.35 | P | 18.45 | 0.669 | 0.229 | 172.5 | 2.01 | 0.48 | 0.40 |
| yaw4 | e1h | fr1 | 4 | 22.26 | P | 20.51 | 0.777 | 0.192 | 79.4 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1h | fr1 | 5 | 22.31 | P | 20.56 | 0.779 | 0.192 | 76.7 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1h | fr1 | 6 | 22.26 | P | 20.51 | 0.777 | 0.191 | 89.3 | 0.18 | 0.11 | 0.09 |
| yaw4 | e1h | fr3 | 4 | 22.68 | P | 21.00 | 0.776 | 0.190 | 172.3 | 0.66 | 0.18 | 0.35 |
| yaw4 | e1h | fr3 | 5 | 22.53 | P | 20.84 | 0.773 | 0.192 | 184.3 | 0.66 | 0.18 | 0.35 |
| yaw4 | e1h | fr3 | 6 | 22.64 | P | 21.05 | 0.775 | 0.189 | 174.1 | 0.66 | 0.18 | 0.34 |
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
| yaw5 | b6 | fr1 | 4 | 21.78 | P | 20.18 | 0.762 | 0.193 | 78.5 | 0.22 | 0.10 | 0.12 |
| yaw5 | b6 | fr1 | 5 | 21.76 | P | 20.17 | 0.764 | 0.193 | 75.9 | 0.22 | 0.10 | 0.12 |
| yaw5 | b6 | fr1 | 6 | 21.74 | P | 20.15 | 0.763 | 0.193 | 76.9 | 0.23 | 0.10 | 0.12 |
| yaw5 | b6 | fr3 | 4 | 21.57 | P | 20.25 | 0.741 | 0.199 | 171.3 | 1.00 | 0.22 | 0.20 |
| yaw5 | b6 | fr3 | 5 | 21.59 | P | 20.32 | 0.742 | 0.199 | 179.1 | 1.00 | 0.22 | 0.20 |
| yaw5 | b6 | fr3 | 6 | 21.55 | P | 20.30 | 0.740 | 0.198 | 173.0 | 1.01 | 0.22 | 0.20 |
| yaw5 | e1h | fr1 | 4 | 22.33 | P | 20.55 | 0.779 | 0.190 | 74.4 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1h | fr1 | 5 | 22.34 | P | 20.58 | 0.780 | 0.191 | 82.6 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1h | fr1 | 6 | 22.33 | P | 20.56 | 0.779 | 0.191 | 82.4 | 0.22 | 0.11 | 0.09 |
| yaw5 | e1h | fr3 | 4 | 22.31 | P | 20.75 | 0.765 | 0.193 | 168.6 | 0.67 | 0.17 | 0.33 |
| yaw5 | e1h | fr3 | 5 | 22.25 | P | 20.71 | 0.763 | 0.194 | 184.3 | 0.67 | 0.17 | 0.33 |
| yaw5 | e1h | fr3 | 6 | 22.25 | P | 20.73 | 0.764 | 0.195 | 185.5 | 0.66 | 0.17 | 0.33 |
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
| dtr4 | b6 | fr1 | 4 | 16.73 | P | 16.07 | 0.605 | 0.290 | 83.9 | 1.98 | 0.01 | 1.12 |
| dtr4 | b6 | fr1 | 5 | 18.29 | P | 17.41 | 0.653 | 0.250 | 86.9 | 1.26 | 0.01 | 0.58 |
| dtr4 | b6 | fr1 | 6 | 20.50 | P | 19.15 | 0.722 | 0.207 | 83.2 | 0.74 | 0.01 | 0.48 |
| dtr4 | b6 | fr3 | 4 | 19.26 | P | 18.36 | 0.667 | 0.235 | 171.9 | 1.60 | 0.01 | 1.13 |
| dtr4 | b6 | fr3 | 5 | 19.94 | P | 19.03 | 0.689 | 0.218 | 176.0 | 1.53 | 0.01 | 0.94 |
| dtr4 | b6 | fr3 | 6 | 19.03 | P | 18.20 | 0.667 | 0.245 | 193.9 | 2.13 | 0.01 | 1.36 |
| dtr4 | e1h | fr1 | 4 | 16.73 | P | 16.07 | 0.605 | 0.290 | 83.9 | 1.98 | 0.01 | 1.12 |
| dtr4 | e1h | fr1 | 5 | 17.56 | P | 16.79 | 0.631 | 0.269 | 87.9 | 1.65 | 0.06 | 0.72 |
| dtr4 | e1h | fr1 | 6 | 20.79 | P | 19.36 | 0.728 | 0.210 | 83.8 | 0.66 | 0.11 | 0.36 |
| dtr4 | e1h | fr3 | 4 | 17.27 | P | 16.74 | 0.621 | 0.303 | 187.5 | 3.25 | 0.01 | 2.08 |
| dtr4 | e1h | fr3 | 5 | 16.83 | P | 16.27 | 0.606 | 0.317 | 231.7 | 3.25 | 0.01 | 1.63 |
| dtr4 | e1h | fr3 | 6 | 17.44 | P | 16.81 | 0.615 | 0.298 | 205.5 | 3.25 | 0.01 | 1.74 |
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
| dtr5 | b6 | fr1 | 4 | 17.75 | P | 16.95 | 0.636 | 0.254 | 81.5 | 1.63 | 0.01 | 0.98 |
| dtr5 | b6 | fr1 | 5 | 18.65 | P | 17.73 | 0.664 | 0.231 | 76.4 | 1.27 | 0.01 | 0.92 |
| dtr5 | b6 | fr1 | 6 | 18.29 | P | 17.35 | 0.658 | 0.235 | 73.3 | 1.38 | 0.01 | 1.02 |
| dtr5 | b6 | fr3 | 4 | 18.25 | P | 17.48 | 0.636 | 0.255 | 176.3 | 2.62 | 0.01 | 1.75 |
| dtr5 | b6 | fr3 | 5 | 19.36 | P | 18.54 | 0.674 | 0.233 | 189.8 | 2.05 | 0.01 | 1.42 |
| dtr5 | b6 | fr3 | 6 | 18.31 | P | 17.49 | 0.641 | 0.256 | 194.8 | 2.66 | 0.01 | 1.86 |
| dtr5 | e1h | fr1 | 4 | 12.31 | P | 12.04 | 0.499 | 0.504 | 145.5 | 8.17 | 0.20 | 4.56 |
| dtr5 | e1h | fr1 | 5 | 13.00 | P | 12.59 | 0.519 | 0.487 | 145.0 | 6.69 | 0.10 | 2.89 |
| dtr5 | e1h | fr1 | 6 | 16.70 | P | 15.88 | 0.604 | 0.323 | 124.4 | 2.94 | 0.34 | 1.41 |
| dtr5 | e1h | fr3 | 4 | 13.07 | P | 12.80 | 0.505 | 0.549 | 335.7 | 13.38 | 0.01 | 8.36 |
| dtr5 | e1h | fr3 | 5 | 14.99 | P | 14.67 | 0.556 | 0.463 | 340.2 | 8.39 | 0.41 | 4.95 |
| dtr5 | e1h | fr3 | 6 | 13.35 | P | 13.06 | 0.500 | 0.550 | 340.2 | 13.65 | 0.64 | 6.58 |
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
| exp5 | b6 | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | b6 | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | b6 | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | b6 | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | b6 | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | b6 | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | e1h | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr1 | 6 | 19.25 | N | 19.25 | 0.757 | 0.246 | 103.1 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | 0.00 | 0.01 | 0.00 |
| exp5 | e1s_plain | fr3 | 6 | 21.04 | N | 21.04 | 0.781 | 0.221 | 201.2 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 4 | 21.11 | P | 20.61 | 0.776 | 0.198 | 81.2 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 5 | 21.09 | P | 20.76 | 0.776 | 0.199 | 82.0 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr1 | 6 | 20.62 | P | 20.35 | 0.772 | 0.203 | 79.4 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 4 | 21.82 | P | 21.00 | 0.788 | 0.198 | 230.2 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 5 | 21.89 | P | 21.66 | 0.793 | 0.188 | 168.5 | 0.00 | 0.01 | 0.00 |
| exp5 | frozen | fr3 | 6 | 22.56 | P | 21.41 | 0.798 | 0.185 | 173.0 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr1 | 4 | 20.33 | N | 20.33 | 0.764 | 0.238 | 89.4 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr1 | 5 | 19.94 | N | 19.94 | 0.757 | 0.241 | 95.6 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr1 | 6 | 19.25 | N | 19.25 | 0.757 | 0.246 | 103.1 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr3 | 4 | 19.13 | N | 19.13 | 0.764 | 0.235 | 221.3 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr3 | 5 | 20.02 | N | 20.02 | 0.768 | 0.237 | 197.4 | 0.00 | 0.01 | 0.00 |
| exp5 | plain | fr3 | 6 | 21.04 | N | 21.04 | 0.781 | 0.221 | 201.2 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | 0.00 | 0.01 | 0.00 |
| blur6 | b6 | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr1 | 4 | 22.70 | P | 20.83 | 0.782 | 0.232 | 77.0 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr1 | 5 | 22.68 | P | 20.82 | 0.782 | 0.235 | 72.6 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr1 | 6 | 22.71 | P | 20.83 | 0.782 | 0.232 | 81.1 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr3 | 4 | 23.72 | P | 21.74 | 0.803 | 0.214 | 185.1 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr3 | 5 | 23.73 | P | 21.75 | 0.803 | 0.214 | 197.5 | 0.00 | 0.01 | 0.00 |
| blur6 | e1h | fr3 | 6 | 23.79 | P | 21.84 | 0.804 | 0.212 | 177.7 | 0.00 | 0.01 | 0.00 |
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
| mix5+exp5 | b6 | fr1 | 4 | 15.67 | P | 15.56 | 0.586 | 0.316 | 87.5 | 1.99 | 1.64 | 1.90 |
| mix5+exp5 | b6 | fr1 | 5 | 15.58 | P | 15.47 | 0.573 | 0.312 | 97.1 | 1.93 | 1.61 | 1.68 |
| mix5+exp5 | b6 | fr1 | 6 | 15.44 | P | 15.45 | 0.577 | 0.312 | 81.9 | 1.93 | 1.43 | 1.83 |
| mix5+exp5 | b6 | fr3 | 4 | 17.59 | P | 17.26 | 0.624 | 0.271 | 206.3 | 2.32 | 0.89 | 1.94 |
| mix5+exp5 | b6 | fr3 | 5 | 16.51 | P | 16.39 | 0.595 | 0.314 | 230.1 | 2.79 | 0.96 | 2.32 |
| mix5+exp5 | b6 | fr3 | 6 | 17.13 | P | 16.81 | 0.610 | 0.283 | 195.0 | 2.87 | 0.84 | 2.15 |
| mix5+exp5 | e1h | fr1 | 4 | 15.67 | P | 15.56 | 0.586 | 0.316 | 87.5 | 1.99 | 1.64 | 1.90 |
| mix5+exp5 | e1h | fr1 | 5 | 15.58 | P | 15.47 | 0.573 | 0.312 | 97.1 | 1.93 | 1.61 | 1.68 |
| mix5+exp5 | e1h | fr1 | 6 | 15.44 | P | 15.45 | 0.577 | 0.312 | 81.9 | 1.93 | 1.43 | 1.83 |
| mix5+exp5 | e1h | fr3 | 4 | 17.59 | P | 17.26 | 0.624 | 0.271 | 206.3 | 2.32 | 0.89 | 1.94 |
| mix5+exp5 | e1h | fr3 | 5 | 16.51 | P | 16.39 | 0.595 | 0.314 | 230.1 | 2.79 | 0.96 | 2.32 |
| mix5+exp5 | e1h | fr3 | 6 | 17.13 | P | 16.81 | 0.610 | 0.283 | 195.0 | 2.87 | 0.84 | 2.15 |
| mix5+exp5 | frozen | fr1 | 4 | 11.81 | P | 11.66 | 0.469 | 0.616 | 487.5 | 7.18 | 7.04 | 7.18 |
| mix5+exp5 | frozen | fr1 | 5 | 10.44 | P | 10.25 | 0.418 | 0.667 | 661.7 | 7.45 | 7.50 | 7.39 |
| mix5+exp5 | frozen | fr1 | 6 | 11.48 | P | 11.24 | 0.467 | 0.629 | 516.9 | 7.62 | 7.13 | 7.60 |
| mix5+exp5 | frozen | fr3 | 4 | 12.67 | P | 12.67 | 0.473 | 0.670 | 1070.0 | 11.69 | 4.52 | 11.62 |
| mix5+exp5 | frozen | fr3 | 5 | 13.11 | P | 13.21 | 0.472 | 0.651 | 891.7 | 12.56 | 4.47 | 12.45 |
| mix5+exp5 | frozen | fr3 | 6 | 12.41 | P | 12.43 | 0.466 | 0.683 | 1138.5 | 12.21 | 4.22 | 12.04 |
| mix5+exp5 | plain | fr1 | 4 | 11.22 | N | 11.22 | 0.471 | 0.655 | 592.2 | 7.18 | 7.04 | 7.18 |
| mix5+exp5 | plain | fr1 | 5 | 9.72 | N | 9.72 | 0.411 | 0.708 | 778.9 | 7.45 | 7.50 | 7.39 |
| mix5+exp5 | plain | fr1 | 6 | 10.88 | N | 10.88 | 0.457 | 0.675 | 622.2 | 7.62 | 7.13 | 7.60 |
| mix5+exp5 | plain | fr3 | 4 | 11.81 | N | 11.81 | 0.467 | 0.699 | 1178.9 | 11.69 | 4.52 | 11.62 |
| mix5+exp5 | plain | fr3 | 5 | 11.78 | N | 11.78 | 0.461 | 0.699 | 1138.0 | 12.56 | 4.47 | 12.45 |
| mix5+exp5 | plain | fr3 | 6 | 11.50 | N | 11.50 | 0.461 | 0.734 | 1298.4 | 12.21 | 4.22 | 12.04 |
| mix5+blur6 | b6 | fr1 | 4 | 16.38 | P | 15.77 | 0.599 | 0.347 | 101.1 | 2.24 | 1.80 | 2.16 |
| mix5+blur6 | b6 | fr1 | 5 | 16.15 | P | 15.60 | 0.586 | 0.361 | 99.6 | 2.11 | 1.76 | 1.87 |
| mix5+blur6 | b6 | fr1 | 6 | 16.59 | P | 16.02 | 0.603 | 0.347 | 94.1 | 2.17 | 1.59 | 2.08 |
| mix5+blur6 | b6 | fr3 | 4 | 18.13 | P | 17.42 | 0.631 | 0.303 | 209.9 | 2.52 | 0.87 | 2.15 |
| mix5+blur6 | b6 | fr3 | 5 | 17.24 | P | 16.71 | 0.606 | 0.323 | 210.2 | 2.70 | 0.91 | 2.22 |
| mix5+blur6 | b6 | fr3 | 6 | 17.93 | P | 17.35 | 0.627 | 0.292 | 212.1 | 2.86 | 0.87 | 2.14 |
| mix5+blur6 | e1h | fr1 | 4 | 16.38 | P | 15.77 | 0.599 | 0.347 | 101.1 | 2.24 | 1.80 | 2.16 |
| mix5+blur6 | e1h | fr1 | 5 | 16.15 | P | 15.60 | 0.586 | 0.361 | 99.6 | 2.11 | 1.76 | 1.87 |
| mix5+blur6 | e1h | fr1 | 6 | 16.59 | P | 16.02 | 0.603 | 0.347 | 94.1 | 2.17 | 1.59 | 2.08 |
| mix5+blur6 | e1h | fr3 | 4 | 18.13 | P | 17.42 | 0.631 | 0.303 | 209.9 | 2.52 | 0.87 | 2.15 |
| mix5+blur6 | e1h | fr3 | 5 | 17.24 | P | 16.71 | 0.606 | 0.323 | 210.2 | 2.70 | 0.91 | 2.22 |
| mix5+blur6 | e1h | fr3 | 6 | 17.93 | P | 17.35 | 0.627 | 0.292 | 212.1 | 2.86 | 0.87 | 2.14 |
| mix5+blur6 | frozen | fr1 | 4 | 12.35 | P | 11.95 | 0.501 | 0.607 | 446.3 | 7.18 | 7.04 | 7.18 |
| mix5+blur6 | frozen | fr1 | 5 | 11.82 | P | 11.36 | 0.478 | 0.638 | 545.1 | 7.45 | 7.50 | 7.39 |
| mix5+blur6 | frozen | fr1 | 6 | 12.13 | P | 11.65 | 0.499 | 0.631 | 469.9 | 7.62 | 7.13 | 7.60 |
| mix5+blur6 | frozen | fr3 | 4 | 13.61 | P | 13.50 | 0.506 | 0.645 | 790.6 | 11.69 | 4.52 | 11.62 |
| mix5+blur6 | frozen | fr3 | 5 | 13.50 | P | 13.42 | 0.498 | 0.655 | 843.8 | 12.56 | 4.47 | 12.45 |
| mix5+blur6 | frozen | fr3 | 6 | 13.56 | P | 13.30 | 0.500 | 0.660 | 902.0 | 12.21 | 4.22 | 12.04 |
| yaw5+exp5 | b6 | fr1 | 4 | 20.56 | P | 20.19 | 0.759 | 0.200 | 79.4 | 0.18 | 0.07 | 0.10 |
| yaw5+exp5 | b6 | fr1 | 5 | 20.41 | P | 20.18 | 0.751 | 0.203 | 83.1 | 0.23 | 0.09 | 0.11 |
| yaw5+exp5 | b6 | fr1 | 6 | 20.12 | P | 19.96 | 0.750 | 0.207 | 83.1 | 0.19 | 0.10 | 0.10 |
| yaw5+exp5 | b6 | fr3 | 4 | 18.82 | P | 18.37 | 0.669 | 0.231 | 180.4 | 2.27 | 0.62 | 0.87 |
| yaw5+exp5 | b6 | fr3 | 5 | 19.92 | P | 19.84 | 0.720 | 0.209 | 182.6 | 1.16 | 0.25 | 0.19 |
| yaw5+exp5 | b6 | fr3 | 6 | 19.23 | P | 18.68 | 0.675 | 0.222 | 179.2 | 1.54 | 0.31 | 0.62 |
| yaw5+exp5 | e1h | fr1 | 4 | 21.03 | P | 20.56 | 0.773 | 0.199 | 80.4 | 0.17 | 0.08 | 0.07 |
| yaw5+exp5 | e1h | fr1 | 5 | 21.05 | P | 20.72 | 0.774 | 0.199 | 81.7 | 0.15 | 0.06 | 0.05 |
| yaw5+exp5 | e1h | fr1 | 6 | 20.46 | P | 20.24 | 0.766 | 0.205 | 79.3 | 0.20 | 0.11 | 0.09 |
| yaw5+exp5 | e1h | fr3 | 4 | 21.15 | P | 20.54 | 0.758 | 0.197 | 214.2 | 0.67 | 0.17 | 0.33 |
| yaw5+exp5 | e1h | fr3 | 5 | 20.85 | P | 20.68 | 0.755 | 0.199 | 182.1 | 0.65 | 0.16 | 0.32 |
| yaw5+exp5 | e1h | fr3 | 6 | 21.53 | P | 20.63 | 0.763 | 0.194 | 178.6 | 0.61 | 0.15 | 0.30 |
| yaw5+exp5 | frozen | fr1 | 4 | 13.31 | P | 13.31 | 0.525 | 0.439 | 130.3 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | frozen | fr1 | 5 | 13.43 | P | 13.38 | 0.526 | 0.436 | 132.3 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | frozen | fr1 | 6 | 13.13 | P | 13.20 | 0.521 | 0.441 | 133.5 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | frozen | fr3 | 4 | 13.66 | P | 13.55 | 0.522 | 0.483 | 289.1 | 20.19 | 5.25 | 10.15 |
| yaw5+exp5 | frozen | fr3 | 5 | 13.55 | P | 13.47 | 0.521 | 0.485 | 302.0 | 20.19 | 5.25 | 10.15 |
| yaw5+exp5 | frozen | fr3 | 6 | 13.71 | P | 13.54 | 0.522 | 0.483 | 293.1 | 20.19 | 5.25 | 10.15 |
| yaw5+exp5 | plain | fr1 | 4 | 13.33 | N | 13.33 | 0.530 | 0.461 | 142.2 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | plain | fr1 | 5 | 13.24 | N | 13.24 | 0.530 | 0.460 | 150.8 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | plain | fr1 | 6 | 13.01 | N | 13.01 | 0.527 | 0.461 | 149.1 | 5.72 | 3.94 | 3.03 |
| yaw5+exp5 | plain | fr3 | 4 | 13.28 | N | 13.28 | 0.513 | 0.511 | 336.9 | 20.19 | 5.25 | 10.15 |
| yaw5+exp5 | plain | fr3 | 5 | 13.22 | N | 13.22 | 0.512 | 0.511 | 352.2 | 20.19 | 5.25 | 10.15 |
| yaw5+exp5 | plain | fr3 | 6 | 13.53 | N | 13.53 | 0.518 | 0.503 | 339.6 | 20.19 | 5.25 | 10.15 |
| yaw5+blur6 | b6 | fr1 | 4 | 21.93 | P | 20.30 | 0.759 | 0.236 | 80.8 | 0.18 | 0.14 | 0.08 |
| yaw5+blur6 | b6 | fr1 | 5 | 21.92 | P | 20.30 | 0.759 | 0.239 | 77.7 | 0.18 | 0.14 | 0.08 |
| yaw5+blur6 | b6 | fr1 | 6 | 21.90 | P | 20.29 | 0.760 | 0.235 | 77.6 | 0.17 | 0.14 | 0.08 |
| yaw5+blur6 | b6 | fr3 | 4 | 21.73 | P | 20.39 | 0.744 | 0.228 | 177.2 | 1.05 | 0.23 | 0.21 |
| yaw5+blur6 | b6 | fr3 | 5 | 21.71 | P | 20.46 | 0.743 | 0.226 | 169.7 | 1.07 | 0.23 | 0.21 |
| yaw5+blur6 | b6 | fr3 | 6 | 21.50 | P | 20.20 | 0.737 | 0.229 | 175.1 | 1.15 | 0.25 | 0.23 |
| yaw5+blur6 | e1h | fr1 | 4 | 22.65 | P | 20.78 | 0.780 | 0.232 | 80.2 | 0.13 | 0.04 | 0.04 |
| yaw5+blur6 | e1h | fr1 | 5 | 22.64 | P | 20.79 | 0.780 | 0.235 | 77.3 | 0.13 | 0.05 | 0.04 |
| yaw5+blur6 | e1h | fr1 | 6 | 22.65 | P | 20.77 | 0.781 | 0.231 | 76.7 | 0.13 | 0.05 | 0.04 |
| yaw5+blur6 | e1h | fr3 | 4 | 22.54 | P | 20.98 | 0.770 | 0.221 | 180.0 | 0.68 | 0.17 | 0.34 |
| yaw5+blur6 | e1h | fr3 | 5 | 22.52 | P | 20.99 | 0.768 | 0.222 | 177.9 | 0.67 | 0.17 | 0.33 |
| yaw5+blur6 | e1h | fr3 | 6 | 22.54 | P | 20.96 | 0.770 | 0.219 | 165.3 | 0.68 | 0.17 | 0.34 |
| yaw5+blur6 | frozen | fr1 | 4 | 13.94 | P | 13.59 | 0.542 | 0.455 | 132.4 | 5.72 | 3.94 | 3.03 |
| yaw5+blur6 | frozen | fr1 | 5 | 13.92 | P | 13.57 | 0.543 | 0.454 | 128.7 | 5.72 | 3.94 | 3.03 |
| yaw5+blur6 | frozen | fr1 | 6 | 13.92 | P | 13.56 | 0.542 | 0.455 | 129.3 | 5.72 | 3.94 | 3.03 |
| yaw5+blur6 | frozen | fr3 | 4 | 13.81 | P | 13.48 | 0.530 | 0.500 | 299.3 | 20.19 | 5.25 | 10.15 |
| yaw5+blur6 | frozen | fr3 | 5 | 13.86 | P | 13.55 | 0.531 | 0.499 | 354.6 | 20.19 | 5.25 | 10.15 |
| yaw5+blur6 | frozen | fr3 | 6 | 13.89 | P | 13.59 | 0.532 | 0.499 | 289.9 | 20.19 | 5.25 | 10.15 |
| mix5+yaw5 | b6 | fr1 | 4 | 16.08 | P | 15.48 | 0.585 | 0.260 | 80.5 | 1.80 | 1.56 | 1.60 |
| mix5+yaw5 | b6 | fr1 | 5 | 15.06 | P | 14.60 | 0.546 | 0.299 | 83.9 | 1.61 | 1.57 | 1.52 |
| mix5+yaw5 | b6 | fr1 | 6 | 14.83 | P | 14.43 | 0.533 | 0.313 | 82.8 | 2.11 | 2.04 | 1.55 |
| mix5+yaw5 | b6 | fr3 | 4 | 17.49 | P | 16.93 | 0.610 | 0.252 | 187.9 | 1.90 | 0.77 | 1.55 |
| mix5+yaw5 | b6 | fr3 | 5 | 17.17 | P | 16.66 | 0.600 | 0.262 | 197.0 | 2.23 | 0.88 | 1.45 |
| mix5+yaw5 | b6 | fr3 | 6 | 19.57 | P | 18.79 | 0.678 | 0.211 | 175.6 | 3.06 | 1.02 | 1.63 |
| mix5+yaw5 | e1h | fr1 | 4 | 13.75 | P | 13.41 | 0.533 | 0.421 | 121.2 | 5.94 | 3.72 | 3.73 |
| mix5+yaw5 | e1h | fr1 | 5 | 13.30 | P | 13.01 | 0.530 | 0.487 | 139.6 | 5.92 | 4.10 | 3.62 |
| mix5+yaw5 | e1h | fr1 | 6 | 12.34 | P | 12.13 | 0.485 | 0.481 | 133.2 | 5.93 | 4.15 | 3.24 |
| mix5+yaw5 | e1h | fr3 | 4 | 13.86 | P | 13.57 | 0.521 | 0.473 | 292.0 | 19.89 | 5.18 | 9.76 |
| mix5+yaw5 | e1h | fr3 | 5 | 13.65 | P | 13.38 | 0.511 | 0.483 | 325.1 | 20.48 | 5.54 | 9.95 |
| mix5+yaw5 | e1h | fr3 | 6 | 13.54 | P | 13.23 | 0.513 | 0.497 | 310.4 | 20.03 | 5.01 | 9.40 |
| mix5+yaw5 | frozen | fr1 | 4 | 11.97 | P | 11.58 | 0.478 | 0.609 | 425.6 | 9.28 | 7.75 | 7.87 |
| mix5+yaw5 | frozen | fr1 | 5 | 11.19 | P | 10.82 | 0.454 | 0.641 | 526.5 | 9.35 | 8.39 | 8.05 |
| mix5+yaw5 | frozen | fr1 | 6 | 11.23 | P | 10.90 | 0.464 | 0.639 | 541.0 | 9.44 | 8.14 | 8.04 |
| mix5+yaw5 | frozen | fr3 | 4 | 12.88 | P | 12.62 | 0.480 | 0.663 | 900.8 | 22.82 | 7.02 | 14.96 |
| mix5+yaw5 | frozen | fr3 | 5 | 12.66 | P | 12.56 | 0.471 | 0.671 | 982.0 | 24.07 | 6.98 | 15.92 |
| mix5+yaw5 | frozen | fr3 | 6 | 12.25 | P | 12.08 | 0.461 | 0.705 | 1096.6 | 23.14 | 6.60 | 15.09 |
| mix5+dtr5 | b6 | fr1 | 4 | 12.56 | P | 12.31 | 0.492 | 0.432 | 115.6 | 4.66 | 1.63 | 2.18 |
| mix5+dtr5 | b6 | fr1 | 5 | 12.63 | P | 12.37 | 0.494 | 0.431 | 98.0 | 5.34 | 1.80 | 1.92 |
| mix5+dtr5 | b6 | fr1 | 6 | 16.80 | P | 16.09 | 0.612 | 0.235 | 68.6 | 2.72 | 1.52 | 1.52 |
| mix5+dtr5 | b6 | fr3 | 4 | 14.72 | P | 14.36 | 0.544 | 0.379 | 226.5 | 6.77 | 0.86 | 2.16 |
| mix5+dtr5 | b6 | fr3 | 5 | 15.99 | P | 15.54 | 0.574 | 0.325 | 270.3 | 3.39 | 0.80 | 1.39 |
| mix5+dtr5 | b6 | fr3 | 6 | 12.40 | P | 12.07 | 0.474 | 0.555 | 391.6 | 13.81 | 0.93 | 3.12 |
| mix5+dtr5 | e1h | fr1 | 4 | 11.30 | P | 11.10 | 0.466 | 0.548 | 169.4 | 8.01 | 1.55 | 4.09 |
| mix5+dtr5 | e1h | fr1 | 5 | 12.04 | P | 11.70 | 0.488 | 0.522 | 157.3 | 7.89 | 1.56 | 4.14 |
| mix5+dtr5 | e1h | fr1 | 6 | 14.75 | P | 14.10 | 0.573 | 0.390 | 143.1 | 8.35 | 1.56 | 3.68 |
| mix5+dtr5 | e1h | fr3 | 4 | 13.32 | P | 13.01 | 0.506 | 0.527 | 334.5 | 12.48 | 1.02 | 7.48 |
| mix5+dtr5 | e1h | fr3 | 5 | 12.40 | P | 12.29 | 0.484 | 0.567 | 401.6 | 13.22 | 0.99 | 6.85 |
| mix5+dtr5 | e1h | fr3 | 6 | 12.57 | P | 12.27 | 0.474 | 0.573 | 350.2 | 14.20 | 0.93 | 5.75 |
| mix5+dtr5 | frozen | fr1 | 4 | 11.09 | P | 10.88 | 0.440 | 0.632 | 493.6 | 10.95 | 7.04 | 8.49 |
| mix5+dtr5 | frozen | fr1 | 5 | 11.29 | P | 10.88 | 0.451 | 0.632 | 464.3 | 10.92 | 7.50 | 8.56 |
| mix5+dtr5 | frozen | fr1 | 6 | 11.75 | P | 11.24 | 0.475 | 0.619 | 517.6 | 11.32 | 7.13 | 8.46 |
| mix5+dtr5 | frozen | fr3 | 4 | 12.90 | P | 12.72 | 0.470 | 0.660 | 759.5 | 17.35 | 4.52 | 14.19 |
| mix5+dtr5 | frozen | fr3 | 5 | 12.89 | P | 12.76 | 0.481 | 0.669 | 939.7 | 18.35 | 4.47 | 14.45 |
| mix5+dtr5 | frozen | fr3 | 6 | 11.87 | P | 11.59 | 0.436 | 0.696 | 1045.5 | 19.20 | 4.22 | 14.15 |
| rot5+trans3 | b6 | fr1 | 4 | 16.58 | P | 15.93 | 0.612 | 0.352 | 95.7 | 0.39 | 1.52 | 0.39 |
| rot5+trans3 | b6 | fr1 | 5 | 16.50 | P | 15.86 | 0.603 | 0.355 | 99.2 | 0.40 | 1.45 | 0.40 |
| rot5+trans3 | b6 | fr1 | 6 | 16.47 | P | 15.87 | 0.601 | 0.339 | 97.4 | 0.41 | 1.40 | 0.41 |
| rot5+trans3 | b6 | fr3 | 4 | 18.91 | P | 18.13 | 0.649 | 0.264 | 195.7 | 0.63 | 0.76 | 0.63 |
| rot5+trans3 | b6 | fr3 | 5 | 19.19 | P | 18.32 | 0.658 | 0.258 | 197.1 | 0.68 | 0.71 | 0.67 |
| rot5+trans3 | b6 | fr3 | 6 | 19.89 | P | 18.86 | 0.680 | 0.266 | 195.8 | 0.66 | 0.77 | 0.65 |
| rot5+trans3 | e1h | fr1 | 4 | 16.58 | P | 15.93 | 0.612 | 0.352 | 95.7 | 0.39 | 1.52 | 0.39 |
| rot5+trans3 | e1h | fr1 | 5 | 16.50 | P | 15.86 | 0.603 | 0.355 | 99.2 | 0.40 | 1.45 | 0.40 |
| rot5+trans3 | e1h | fr1 | 6 | 16.47 | P | 15.87 | 0.601 | 0.339 | 97.4 | 0.41 | 1.40 | 0.41 |
| rot5+trans3 | e1h | fr3 | 4 | 18.91 | P | 18.13 | 0.649 | 0.264 | 195.7 | 0.63 | 0.76 | 0.63 |
| rot5+trans3 | e1h | fr3 | 5 | 19.19 | P | 18.32 | 0.658 | 0.258 | 197.1 | 0.68 | 0.71 | 0.67 |
| rot5+trans3 | e1h | fr3 | 6 | 19.89 | P | 18.86 | 0.680 | 0.266 | 195.8 | 0.66 | 0.77 | 0.65 |
| rot5+trans3 | frozen | fr1 | 4 | 12.78 | P | 12.30 | 0.506 | 0.584 | 430.5 | 0.39 | 7.04 | 0.39 |
| rot5+trans3 | frozen | fr1 | 5 | 12.62 | P | 12.19 | 0.492 | 0.593 | 454.6 | 0.41 | 7.50 | 0.40 |
| rot5+trans3 | frozen | fr1 | 6 | 13.32 | P | 12.83 | 0.524 | 0.579 | 332.3 | 0.41 | 7.13 | 0.41 |
| rot5+trans3 | frozen | fr3 | 4 | 14.91 | P | 14.72 | 0.539 | 0.582 | 655.4 | 0.63 | 4.52 | 0.63 |
| rot5+trans3 | frozen | fr3 | 5 | 14.65 | P | 14.53 | 0.532 | 0.590 | 716.5 | 0.68 | 4.47 | 0.67 |
| rot5+trans3 | frozen | fr3 | 6 | 14.40 | P | 14.22 | 0.520 | 0.608 | 841.6 | 0.66 | 4.22 | 0.65 |
| rot3+trans5 | b6 | fr1 | 4 | 18.54 | P | 17.70 | 0.664 | 0.322 | 100.6 | 1.86 | 0.42 | 1.83 |
| rot3+trans5 | b6 | fr1 | 5 | 18.63 | P | 17.79 | 0.666 | 0.324 | 96.9 | 1.87 | 0.45 | 1.63 |
| rot3+trans5 | b6 | fr1 | 6 | 17.91 | P | 17.05 | 0.653 | 0.340 | 109.8 | 1.90 | 0.43 | 1.78 |
| rot3+trans5 | b6 | fr3 | 4 | 19.46 | P | 18.45 | 0.672 | 0.271 | 199.2 | 2.07 | 0.25 | 1.66 |
| rot3+trans5 | b6 | fr3 | 5 | 18.98 | P | 18.26 | 0.661 | 0.289 | 212.9 | 2.56 | 0.24 | 2.06 |
| rot3+trans5 | b6 | fr3 | 6 | 18.31 | P | 17.63 | 0.642 | 0.298 | 199.7 | 2.64 | 0.23 | 1.85 |
| rot3+trans5 | e1h | fr1 | 4 | 18.54 | P | 17.70 | 0.664 | 0.322 | 100.6 | 1.86 | 0.42 | 1.83 |
| rot3+trans5 | e1h | fr1 | 5 | 18.63 | P | 17.79 | 0.666 | 0.324 | 96.9 | 1.87 | 0.45 | 1.63 |
| rot3+trans5 | e1h | fr1 | 6 | 17.91 | P | 17.05 | 0.653 | 0.340 | 109.8 | 1.90 | 0.43 | 1.78 |
| rot3+trans5 | e1h | fr3 | 4 | 19.46 | P | 18.45 | 0.672 | 0.271 | 199.2 | 2.07 | 0.25 | 1.66 |
| rot3+trans5 | e1h | fr3 | 5 | 18.98 | P | 18.26 | 0.661 | 0.289 | 212.9 | 2.56 | 0.24 | 2.06 |
| rot3+trans5 | e1h | fr3 | 6 | 18.31 | P | 17.63 | 0.642 | 0.298 | 199.7 | 2.64 | 0.23 | 1.85 |
| rot3+trans5 | e1hqs | fr1 | 4 | 18.54 | P | 17.70 | 0.664 | 0.322 | 100.6 | 1.86 | 0.42 | 1.83 |
| rot3+trans5 | e1hqs | fr1 | 5 | 18.63 | P | 17.79 | 0.666 | 0.324 | 96.9 | 1.87 | 0.45 | 1.63 |
| rot3+trans5 | e1hqs | fr1 | 6 | 17.91 | P | 17.05 | 0.653 | 0.340 | 109.8 | 1.90 | 0.43 | 1.78 |
| rot3+trans5 | frozen | fr1 | 4 | 15.49 | P | 14.85 | 0.590 | 0.482 | 158.8 | 7.18 | 0.42 | 7.18 |
| rot3+trans5 | frozen | fr1 | 5 | 15.40 | P | 14.83 | 0.590 | 0.483 | 148.0 | 7.45 | 0.45 | 7.39 |
| rot3+trans5 | frozen | fr1 | 6 | 14.94 | P | 14.40 | 0.575 | 0.494 | 170.7 | 7.62 | 0.43 | 7.60 |
| rot3+trans5 | frozen | fr3 | 4 | 15.45 | P | 15.14 | 0.552 | 0.548 | 445.4 | 11.69 | 0.25 | 11.62 |
| rot3+trans5 | frozen | fr3 | 5 | 14.98 | P | 14.78 | 0.539 | 0.571 | 526.6 | 12.56 | 0.24 | 12.45 |
| rot3+trans5 | frozen | fr3 | 6 | 15.11 | P | 14.82 | 0.538 | 0.562 | 562.4 | 12.21 | 0.23 | 12.04 |
| rot3 | b3 | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | b3 | fr1 | 6 | 21.85 | P | 20.19 | 0.757 | 0.244 | 86.1 | 0.00 | 0.43 | 0.00 |
| rot3 | b3 | fr3 | 4 | 22.85 | P | 21.16 | 0.774 | 0.215 | 185.7 | 0.00 | 0.25 | 0.00 |
| rot3 | b3 | fr3 | 5 | 22.86 | P | 21.12 | 0.774 | 0.213 | 185.4 | 0.00 | 0.24 | 0.00 |
| rot3 | b3 | fr3 | 6 | 22.84 | P | 21.14 | 0.773 | 0.213 | 198.8 | 0.00 | 0.23 | 0.00 |
| rot3 | b6 | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | b6 | fr1 | 5 | 21.60 | P | 19.97 | 0.749 | 0.250 | 84.3 | 0.00 | 0.45 | 0.00 |
| rot3 | b6 | fr1 | 6 | 21.85 | P | 20.19 | 0.757 | 0.244 | 86.1 | 0.00 | 0.43 | 0.00 |
| rot3 | b6 | fr3 | 4 | 22.85 | P | 21.16 | 0.774 | 0.215 | 185.7 | 0.00 | 0.25 | 0.00 |
| rot3 | b6 | fr3 | 5 | 22.86 | P | 21.12 | 0.774 | 0.213 | 185.4 | 0.00 | 0.24 | 0.00 |
| rot3 | b6 | fr3 | 6 | 22.84 | P | 21.14 | 0.773 | 0.213 | 198.8 | 0.00 | 0.23 | 0.00 |
| rot3 | e1h | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | e1h | fr1 | 5 | 21.60 | P | 19.97 | 0.749 | 0.250 | 84.3 | 0.00 | 0.45 | 0.00 |
| rot3 | e1h | fr1 | 6 | 21.85 | P | 20.19 | 0.757 | 0.244 | 86.1 | 0.00 | 0.43 | 0.00 |
| rot3 | e1h | fr3 | 4 | 22.85 | P | 21.16 | 0.774 | 0.215 | 185.7 | 0.00 | 0.25 | 0.00 |
| rot3 | e1h | fr3 | 5 | 22.86 | P | 21.12 | 0.774 | 0.213 | 185.4 | 0.00 | 0.24 | 0.00 |
| rot3 | e1h | fr3 | 6 | 22.84 | P | 21.14 | 0.773 | 0.213 | 198.8 | 0.00 | 0.23 | 0.00 |
| rot3 | e1hqs | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | e1hqs | fr1 | 5 | 21.60 | P | 19.97 | 0.749 | 0.250 | 84.3 | 0.00 | 0.45 | 0.00 |
| rot3 | e1hqs | fr1 | 6 | 21.85 | P | 20.19 | 0.757 | 0.244 | 86.1 | 0.00 | 0.43 | 0.00 |
| rot3 | e1hqs | fr3 | 4 | 22.85 | P | 21.16 | 0.774 | 0.215 | 185.7 | 0.00 | 0.25 | 0.00 |
| rot3 | e1hqs | fr3 | 5 | 22.86 | P | 21.12 | 0.774 | 0.213 | 185.4 | 0.00 | 0.24 | 0.00 |
| rot3 | e1hqs | fr3 | 6 | 22.84 | P | 21.14 | 0.773 | 0.213 | 198.8 | 0.00 | 0.23 | 0.00 |
| rot3 | frozen | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | frozen | fr1 | 5 | 21.60 | P | 19.97 | 0.749 | 0.250 | 84.3 | 0.00 | 0.45 | 0.00 |
| rot3 | frozen | fr1 | 6 | 21.85 | P | 20.19 | 0.757 | 0.244 | 86.1 | 0.00 | 0.43 | 0.00 |
| rot3 | frozen | fr3 | 4 | 22.85 | P | 21.16 | 0.774 | 0.215 | 185.7 | 0.00 | 0.25 | 0.00 |
| rot3 | frozen | fr3 | 5 | 22.86 | P | 21.12 | 0.774 | 0.213 | 185.4 | 0.00 | 0.24 | 0.00 |
| rot3 | frozen | fr3 | 6 | 22.84 | P | 21.14 | 0.773 | 0.213 | 198.8 | 0.00 | 0.23 | 0.00 |
| rot4 | b6 | fr1 | 4 | 19.69 | P | 18.54 | 0.698 | 0.267 | 91.1 | 0.00 | 0.81 | 0.00 |
| rot4 | b6 | fr1 | 5 | 19.56 | P | 18.40 | 0.685 | 0.272 | 90.8 | 0.00 | 0.81 | 0.00 |
| rot4 | b6 | fr1 | 6 | 19.75 | P | 18.62 | 0.693 | 0.262 | 89.4 | 0.00 | 0.81 | 0.00 |
| rot4 | b6 | fr3 | 4 | 20.94 | P | 19.60 | 0.716 | 0.220 | 172.2 | 0.00 | 0.52 | 0.00 |
| rot4 | b6 | fr3 | 5 | 21.21 | P | 19.90 | 0.725 | 0.215 | 178.7 | 0.00 | 0.49 | 0.00 |
| rot4 | b6 | fr3 | 6 | 21.49 | P | 20.11 | 0.731 | 0.233 | 185.7 | 0.00 | 0.49 | 0.00 |
| rot4 | e1h | fr1 | 4 | 19.69 | P | 18.54 | 0.698 | 0.267 | 91.1 | 0.00 | 0.81 | 0.00 |
| rot4 | e1h | fr1 | 5 | 19.56 | P | 18.40 | 0.685 | 0.272 | 90.8 | 0.00 | 0.81 | 0.00 |
| rot4 | e1h | fr1 | 6 | 19.75 | P | 18.62 | 0.693 | 0.262 | 89.4 | 0.00 | 0.81 | 0.00 |
| rot4 | e1h | fr3 | 4 | 20.94 | P | 19.60 | 0.716 | 0.220 | 172.2 | 0.00 | 0.52 | 0.00 |
| rot4 | e1h | fr3 | 5 | 21.21 | P | 19.90 | 0.725 | 0.215 | 178.7 | 0.00 | 0.49 | 0.00 |
| rot4 | e1h | fr3 | 6 | 21.49 | P | 20.11 | 0.731 | 0.233 | 185.7 | 0.00 | 0.49 | 0.00 |
| rot4 | e1hqs | fr1 | 4 | 19.69 | P | 18.54 | 0.698 | 0.267 | 91.1 | 0.00 | 0.81 | 0.00 |
| rot4 | e1hqs | fr1 | 5 | 19.56 | P | 18.40 | 0.685 | 0.272 | 90.8 | 0.00 | 0.81 | 0.00 |
| rot4 | e1hqs | fr1 | 6 | 19.75 | P | 18.62 | 0.693 | 0.262 | 89.4 | 0.00 | 0.81 | 0.00 |
| rot4 | e1hqs | fr3 | 4 | 20.94 | P | 19.60 | 0.716 | 0.220 | 172.2 | 0.00 | 0.52 | 0.00 |
| rot4 | e1hqs | fr3 | 5 | 21.21 | P | 19.90 | 0.725 | 0.215 | 178.7 | 0.00 | 0.49 | 0.00 |
| rot4 | e1hqs | fr3 | 6 | 21.49 | P | 20.11 | 0.731 | 0.233 | 185.7 | 0.00 | 0.49 | 0.00 |
| rot4 | frozen | fr1 | 4 | 18.14 | P | 17.24 | 0.646 | 0.380 | 114.0 | 0.00 | 1.73 | 0.00 |
| rot4 | frozen | fr1 | 5 | 18.04 | P | 17.14 | 0.646 | 0.394 | 114.3 | 0.00 | 1.84 | 0.00 |
| rot4 | frozen | fr1 | 6 | 18.40 | P | 17.48 | 0.654 | 0.383 | 114.9 | 0.00 | 1.75 | 0.00 |
| rot4 | frozen | fr3 | 4 | 19.76 | P | 18.94 | 0.668 | 0.333 | 242.4 | 0.00 | 1.06 | 0.00 |
| rot4 | frozen | fr3 | 5 | 19.52 | P | 18.67 | 0.664 | 0.341 | 269.1 | 0.00 | 1.05 | 0.00 |
| rot4 | frozen | fr3 | 6 | 19.80 | P | 18.87 | 0.667 | 0.329 | 244.4 | 0.00 | 0.99 | 0.00 |
| trans3 | b6 | fr1 | 4 | 22.15 | P | 20.41 | 0.771 | 0.218 | 81.0 | 0.39 | 0.01 | 0.39 |
| trans3 | b6 | fr1 | 5 | 22.17 | P | 20.46 | 0.773 | 0.211 | 85.1 | 0.41 | 0.01 | 0.40 |
| trans3 | b6 | fr1 | 6 | 22.24 | P | 20.49 | 0.774 | 0.218 | 87.8 | 0.41 | 0.01 | 0.41 |
| trans3 | b6 | fr3 | 4 | 22.86 | P | 21.28 | 0.775 | 0.212 | 177.5 | 0.63 | 0.01 | 0.63 |
| trans3 | b6 | fr3 | 5 | 22.50 | P | 20.95 | 0.770 | 0.220 | 197.2 | 0.68 | 0.01 | 0.67 |
| trans3 | b6 | fr3 | 6 | 22.90 | P | 21.16 | 0.777 | 0.208 | 174.2 | 0.66 | 0.01 | 0.65 |
| trans3 | e1h | fr1 | 4 | 22.15 | P | 20.41 | 0.771 | 0.218 | 81.0 | 0.39 | 0.01 | 0.39 |
| trans3 | e1h | fr1 | 5 | 22.17 | P | 20.46 | 0.773 | 0.211 | 85.1 | 0.41 | 0.01 | 0.40 |
| trans3 | e1h | fr1 | 6 | 22.24 | P | 20.49 | 0.774 | 0.218 | 87.8 | 0.41 | 0.01 | 0.41 |
| trans3 | e1h | fr3 | 4 | 22.86 | P | 21.28 | 0.775 | 0.212 | 177.5 | 0.63 | 0.01 | 0.63 |
| trans3 | e1h | fr3 | 5 | 22.50 | P | 20.95 | 0.770 | 0.220 | 197.2 | 0.68 | 0.01 | 0.67 |
| trans3 | e1h | fr3 | 6 | 22.90 | P | 21.16 | 0.777 | 0.208 | 174.2 | 0.66 | 0.01 | 0.65 |
| trans3 | e1hqs | fr1 | 4 | 22.15 | P | 20.41 | 0.771 | 0.218 | 81.0 | 0.39 | 0.01 | 0.39 |
| trans3 | e1hqs | fr1 | 5 | 22.17 | P | 20.46 | 0.773 | 0.211 | 85.1 | 0.41 | 0.01 | 0.40 |
| trans3 | e1hqs | fr1 | 6 | 22.24 | P | 20.49 | 0.774 | 0.218 | 87.8 | 0.41 | 0.01 | 0.41 |
| trans3 | e1hqs | fr3 | 4 | 22.86 | P | 21.28 | 0.775 | 0.212 | 177.5 | 0.63 | 0.01 | 0.63 |
| trans3 | e1hqs | fr3 | 5 | 22.50 | P | 20.95 | 0.770 | 0.220 | 197.2 | 0.68 | 0.01 | 0.67 |
| trans3 | e1hqs | fr3 | 6 | 22.90 | P | 21.16 | 0.777 | 0.208 | 174.2 | 0.66 | 0.01 | 0.65 |
| trans3 | frozen | fr1 | 4 | 22.15 | P | 20.41 | 0.771 | 0.218 | 81.0 | 0.39 | 0.01 | 0.39 |
| trans3 | frozen | fr1 | 5 | 22.17 | P | 20.46 | 0.773 | 0.211 | 85.1 | 0.41 | 0.01 | 0.40 |
| trans3 | frozen | fr1 | 6 | 22.24 | P | 20.49 | 0.774 | 0.218 | 87.8 | 0.41 | 0.01 | 0.41 |
| trans3 | frozen | fr3 | 4 | 22.86 | P | 21.28 | 0.775 | 0.212 | 177.5 | 0.63 | 0.01 | 0.63 |
| trans3 | frozen | fr3 | 5 | 22.50 | P | 20.95 | 0.770 | 0.220 | 197.2 | 0.68 | 0.01 | 0.67 |
| trans3 | frozen | fr3 | 6 | 22.90 | P | 21.16 | 0.777 | 0.208 | 174.2 | 0.66 | 0.01 | 0.65 |
| trans4 | b6 | fr1 | 4 | 20.60 | P | 19.34 | 0.721 | 0.265 | 96.0 | 1.12 | 0.00 | 1.11 |
| trans4 | b6 | fr1 | 5 | 20.69 | P | 19.41 | 0.725 | 0.259 | 94.6 | 1.03 | 0.01 | 1.00 |
| trans4 | b6 | fr1 | 6 | 20.28 | P | 19.11 | 0.712 | 0.261 | 98.4 | 1.12 | 0.01 | 1.11 |
| trans4 | b6 | fr3 | 4 | 21.54 | P | 20.12 | 0.738 | 0.233 | 212.8 | 1.11 | 0.01 | 1.07 |
| trans4 | b6 | fr3 | 5 | 21.59 | P | 20.28 | 0.738 | 0.234 | 188.8 | 1.19 | 0.01 | 1.12 |
| trans4 | b6 | fr3 | 6 | 21.27 | P | 20.05 | 0.726 | 0.226 | 178.0 | 1.20 | 0.01 | 1.12 |
| trans4 | e1h | fr1 | 4 | 20.60 | P | 19.34 | 0.721 | 0.265 | 96.0 | 1.12 | 0.00 | 1.11 |
| trans4 | e1h | fr1 | 5 | 20.69 | P | 19.41 | 0.725 | 0.259 | 94.6 | 1.03 | 0.01 | 1.00 |
| trans4 | e1h | fr1 | 6 | 20.28 | P | 19.11 | 0.712 | 0.261 | 98.4 | 1.12 | 0.01 | 1.11 |
| trans4 | e1h | fr3 | 4 | 21.54 | P | 20.12 | 0.738 | 0.233 | 212.8 | 1.11 | 0.01 | 1.07 |
| trans4 | e1h | fr3 | 5 | 21.59 | P | 20.28 | 0.738 | 0.234 | 188.8 | 1.19 | 0.01 | 1.12 |
| trans4 | e1h | fr3 | 6 | 21.27 | P | 20.05 | 0.726 | 0.226 | 178.0 | 1.20 | 0.01 | 1.12 |
| trans4 | e1hqs | fr1 | 4 | 20.60 | P | 19.34 | 0.721 | 0.265 | 96.0 | 1.12 | 0.00 | 1.11 |
| trans4 | e1hqs | fr1 | 5 | 20.69 | P | 19.41 | 0.725 | 0.259 | 94.6 | 1.03 | 0.01 | 1.00 |
| trans4 | e1hqs | fr1 | 6 | 20.28 | P | 19.11 | 0.712 | 0.261 | 98.4 | 1.12 | 0.01 | 1.11 |
| trans4 | e1hqs | fr3 | 4 | 21.54 | P | 20.12 | 0.738 | 0.233 | 212.8 | 1.11 | 0.01 | 1.07 |
| trans4 | e1hqs | fr3 | 5 | 21.59 | P | 20.28 | 0.738 | 0.234 | 188.8 | 1.19 | 0.01 | 1.12 |
| trans4 | e1hqs | fr3 | 6 | 21.27 | P | 20.05 | 0.726 | 0.226 | 178.0 | 1.20 | 0.01 | 1.12 |
| trans4 | frozen | fr1 | 4 | 19.94 | P | 18.73 | 0.698 | 0.322 | 101.5 | 1.68 | 0.01 | 1.67 |
| trans4 | frozen | fr1 | 5 | 19.87 | P | 18.68 | 0.698 | 0.313 | 95.4 | 1.74 | 0.01 | 1.72 |
| trans4 | frozen | fr1 | 6 | 19.93 | P | 18.74 | 0.695 | 0.320 | 94.4 | 1.78 | 0.01 | 1.77 |
| trans4 | frozen | fr3 | 4 | 20.07 | P | 19.05 | 0.679 | 0.316 | 221.5 | 2.72 | 0.01 | 2.70 |
| trans4 | frozen | fr3 | 5 | 19.61 | P | 18.68 | 0.671 | 0.334 | 216.3 | 2.92 | 0.01 | 2.89 |
| trans4 | frozen | fr3 | 6 | 19.96 | P | 18.98 | 0.681 | 0.315 | 225.9 | 2.84 | 0.01 | 2.80 |
| mix3 | b6 | fr1 | 4 | 21.44 | P | 19.90 | 0.744 | 0.255 | 80.8 | 0.39 | 0.42 | 0.39 |
| mix3 | b6 | fr1 | 5 | 21.32 | P | 19.77 | 0.739 | 0.261 | 84.2 | 0.41 | 0.45 | 0.40 |
| mix3 | b6 | fr1 | 6 | 21.62 | P | 20.04 | 0.747 | 0.255 | 89.5 | 0.41 | 0.43 | 0.41 |
| mix3 | b6 | fr3 | 4 | 22.37 | P | 20.85 | 0.758 | 0.227 | 181.2 | 0.63 | 0.25 | 0.63 |
| mix3 | b6 | fr3 | 5 | 22.42 | P | 20.88 | 0.758 | 0.229 | 201.9 | 0.68 | 0.24 | 0.67 |
| mix3 | b6 | fr3 | 6 | 22.45 | P | 20.86 | 0.760 | 0.228 | 190.5 | 0.66 | 0.23 | 0.65 |
| mix3 | e1h | fr1 | 4 | 21.44 | P | 19.90 | 0.744 | 0.255 | 80.8 | 0.39 | 0.42 | 0.39 |
| mix3 | e1h | fr1 | 5 | 21.32 | P | 19.77 | 0.739 | 0.261 | 84.2 | 0.41 | 0.45 | 0.40 |
| mix3 | e1h | fr1 | 6 | 21.62 | P | 20.04 | 0.747 | 0.255 | 89.5 | 0.41 | 0.43 | 0.41 |
| mix3 | e1h | fr3 | 4 | 22.37 | P | 20.85 | 0.758 | 0.227 | 181.2 | 0.63 | 0.25 | 0.63 |
| mix3 | e1h | fr3 | 5 | 22.42 | P | 20.88 | 0.758 | 0.229 | 201.9 | 0.68 | 0.24 | 0.67 |
| mix3 | e1h | fr3 | 6 | 22.45 | P | 20.86 | 0.760 | 0.228 | 190.5 | 0.66 | 0.23 | 0.65 |
| mix3 | e1hqs | fr1 | 4 | 21.44 | P | 19.90 | 0.744 | 0.255 | 80.8 | 0.39 | 0.42 | 0.39 |
| mix3 | e1hqs | fr1 | 5 | 21.32 | P | 19.77 | 0.739 | 0.261 | 84.2 | 0.41 | 0.45 | 0.40 |
| mix3 | e1hqs | fr1 | 6 | 21.62 | P | 20.04 | 0.747 | 0.255 | 89.5 | 0.41 | 0.43 | 0.41 |
| mix3 | e1hqs | fr3 | 4 | 22.37 | P | 20.85 | 0.758 | 0.227 | 181.2 | 0.63 | 0.25 | 0.63 |
| mix3 | e1hqs | fr3 | 5 | 22.42 | P | 20.88 | 0.758 | 0.229 | 201.9 | 0.68 | 0.24 | 0.67 |
| mix3 | e1hqs | fr3 | 6 | 22.45 | P | 20.86 | 0.760 | 0.228 | 190.5 | 0.66 | 0.23 | 0.65 |
| mix3 | frozen | fr1 | 4 | 21.44 | P | 19.90 | 0.744 | 0.255 | 80.8 | 0.39 | 0.42 | 0.39 |
| mix3 | frozen | fr1 | 5 | 21.32 | P | 19.77 | 0.739 | 0.261 | 84.2 | 0.41 | 0.45 | 0.40 |
| mix3 | frozen | fr1 | 6 | 21.62 | P | 20.04 | 0.747 | 0.255 | 89.5 | 0.41 | 0.43 | 0.41 |
| mix3 | frozen | fr3 | 4 | 22.37 | P | 20.85 | 0.758 | 0.227 | 181.2 | 0.63 | 0.25 | 0.63 |
| mix3 | frozen | fr3 | 5 | 22.42 | P | 20.88 | 0.758 | 0.229 | 201.9 | 0.68 | 0.24 | 0.67 |
| mix3 | frozen | fr3 | 6 | 22.45 | P | 20.86 | 0.760 | 0.228 | 190.5 | 0.66 | 0.23 | 0.65 |
| mix4 | b6 | fr1 | 4 | 19.90 | P | 18.67 | 0.701 | 0.239 | 82.9 | 1.13 | 0.82 | 1.12 |
| mix4 | b6 | fr1 | 5 | 19.43 | P | 18.33 | 0.682 | 0.256 | 83.9 | 1.04 | 0.82 | 1.02 |
| mix4 | b6 | fr1 | 6 | 20.15 | P | 19.01 | 0.709 | 0.223 | 81.0 | 1.13 | 0.82 | 1.12 |
| mix4 | b6 | fr3 | 4 | 21.01 | P | 19.69 | 0.718 | 0.213 | 185.9 | 1.07 | 0.50 | 1.03 |
| mix4 | b6 | fr3 | 5 | 20.77 | P | 19.62 | 0.711 | 0.214 | 181.7 | 1.14 | 0.47 | 1.08 |
| mix4 | b6 | fr3 | 6 | 21.48 | P | 20.30 | 0.738 | 0.203 | 166.1 | 1.21 | 0.46 | 1.13 |
| mix4 | e1h | fr1 | 4 | 19.90 | P | 18.67 | 0.701 | 0.239 | 82.9 | 1.13 | 0.82 | 1.12 |
| mix4 | e1h | fr1 | 5 | 19.43 | P | 18.33 | 0.682 | 0.256 | 83.9 | 1.04 | 0.82 | 1.02 |
| mix4 | e1h | fr1 | 6 | 20.15 | P | 19.01 | 0.709 | 0.223 | 81.0 | 1.13 | 0.82 | 1.12 |
| mix4 | e1h | fr3 | 4 | 21.01 | P | 19.69 | 0.718 | 0.213 | 185.9 | 1.07 | 0.50 | 1.03 |
| mix4 | e1h | fr3 | 5 | 20.77 | P | 19.62 | 0.711 | 0.214 | 181.7 | 1.14 | 0.47 | 1.08 |
| mix4 | e1h | fr3 | 6 | 21.48 | P | 20.30 | 0.738 | 0.203 | 166.1 | 1.21 | 0.46 | 1.13 |
| mix4 | e1hqs | fr1 | 4 | 19.90 | P | 18.67 | 0.701 | 0.239 | 82.9 | 1.13 | 0.82 | 1.12 |
| mix4 | e1hqs | fr1 | 5 | 19.43 | P | 18.33 | 0.682 | 0.256 | 83.9 | 1.04 | 0.82 | 1.02 |
| mix4 | e1hqs | fr3 | 4 | 21.01 | P | 19.69 | 0.718 | 0.213 | 185.9 | 1.07 | 0.50 | 1.03 |
| mix4 | e1hqs | fr3 | 5 | 20.77 | P | 19.62 | 0.711 | 0.214 | 181.7 | 1.14 | 0.47 | 1.08 |
| mix4 | e1hqs | fr3 | 6 | 21.48 | P | 20.30 | 0.738 | 0.203 | 166.1 | 1.21 | 0.46 | 1.13 |
| mix4 | frozen | fr1 | 4 | 17.84 | P | 16.94 | 0.643 | 0.395 | 121.3 | 1.68 | 1.73 | 1.67 |
| mix4 | frozen | fr1 | 5 | 17.51 | P | 16.69 | 0.633 | 0.411 | 119.3 | 1.74 | 1.84 | 1.72 |
| mix4 | frozen | fr1 | 6 | 17.76 | P | 16.93 | 0.641 | 0.408 | 113.8 | 1.78 | 1.75 | 1.77 |
| mix4 | frozen | fr3 | 4 | 18.75 | P | 18.08 | 0.638 | 0.369 | 268.9 | 2.72 | 1.06 | 2.70 |
| mix4 | frozen | fr3 | 5 | 18.79 | P | 18.04 | 0.641 | 0.368 | 250.1 | 2.92 | 1.05 | 2.89 |
| mix4 | frozen | fr3 | 6 | 18.63 | P | 17.85 | 0.637 | 0.377 | 274.7 | 2.84 | 0.99 | 2.80 |
| exp3 | b6 | fr1 | 4 | 22.47 | P | 20.69 | 0.785 | 0.191 | 81.4 | 0.00 | 0.01 | 0.00 |
| exp3 | b6 | fr1 | 5 | 22.49 | P | 20.75 | 0.787 | 0.190 | 83.1 | 0.00 | 0.01 | 0.00 |
| exp3 | b6 | fr1 | 6 | 22.45 | P | 20.69 | 0.785 | 0.191 | 84.5 | 0.00 | 0.01 | 0.00 |
| exp3 | b6 | fr3 | 4 | 23.61 | P | 21.70 | 0.802 | 0.183 | 167.8 | 0.00 | 0.01 | 0.00 |
| exp3 | b6 | fr3 | 5 | 23.49 | P | 21.76 | 0.801 | 0.185 | 184.1 | 0.00 | 0.01 | 0.00 |
| exp3 | b6 | fr3 | 6 | 23.52 | P | 21.65 | 0.802 | 0.184 | 195.1 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr1 | 4 | 22.47 | P | 20.69 | 0.785 | 0.191 | 81.4 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr1 | 5 | 22.49 | P | 20.75 | 0.787 | 0.190 | 83.1 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr1 | 6 | 22.45 | P | 20.69 | 0.785 | 0.191 | 84.5 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr3 | 4 | 23.61 | P | 21.70 | 0.802 | 0.183 | 167.8 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr3 | 5 | 23.49 | P | 21.76 | 0.801 | 0.185 | 184.1 | 0.00 | 0.01 | 0.00 |
| exp3 | e1h | fr3 | 6 | 23.52 | P | 21.65 | 0.802 | 0.184 | 195.1 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr1 | 4 | 22.47 | P | 20.69 | 0.785 | 0.191 | 81.4 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr1 | 5 | 22.49 | P | 20.75 | 0.787 | 0.190 | 83.1 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr1 | 6 | 22.45 | P | 20.69 | 0.785 | 0.191 | 84.5 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr3 | 4 | 23.61 | P | 21.70 | 0.802 | 0.183 | 167.8 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr3 | 5 | 23.49 | P | 21.76 | 0.801 | 0.185 | 184.1 | 0.00 | 0.01 | 0.00 |
| exp3 | frozen | fr3 | 6 | 23.52 | P | 21.65 | 0.802 | 0.184 | 195.1 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr1 | 4 | 22.27 | N | 22.27 | 0.782 | 0.196 | 82.5 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr1 | 5 | 22.20 | N | 22.20 | 0.783 | 0.198 | 82.3 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr1 | 6 | 22.20 | N | 22.20 | 0.783 | 0.197 | 85.1 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr3 | 4 | 23.37 | N | 23.37 | 0.799 | 0.190 | 178.3 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr3 | 5 | 23.42 | N | 23.42 | 0.800 | 0.187 | 182.1 | 0.00 | 0.01 | 0.00 |
| exp3 | plain | fr3 | 6 | 23.42 | N | 23.42 | 0.801 | 0.187 | 171.1 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr1 | 4 | 22.27 | P | 20.67 | 0.784 | 0.191 | 79.9 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr1 | 5 | 22.25 | P | 20.73 | 0.785 | 0.192 | 78.1 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr1 | 6 | 22.09 | P | 20.63 | 0.783 | 0.193 | 87.4 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr3 | 4 | 23.12 | P | 21.63 | 0.800 | 0.185 | 172.8 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr3 | 5 | 22.82 | P | 21.67 | 0.799 | 0.186 | 169.0 | 0.00 | 0.01 | 0.00 |
| exp4 | b6 | fr3 | 6 | 23.37 | P | 21.68 | 0.802 | 0.183 | 157.5 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr1 | 4 | 22.27 | P | 20.67 | 0.784 | 0.191 | 79.9 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr1 | 5 | 22.25 | P | 20.73 | 0.785 | 0.192 | 78.1 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr1 | 6 | 22.09 | P | 20.63 | 0.783 | 0.193 | 87.4 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr3 | 4 | 23.12 | P | 21.63 | 0.800 | 0.185 | 172.8 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr3 | 5 | 22.82 | P | 21.67 | 0.799 | 0.186 | 169.0 | 0.00 | 0.01 | 0.00 |
| exp4 | e1h | fr3 | 6 | 23.37 | P | 21.68 | 0.802 | 0.183 | 157.5 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr1 | 4 | 22.27 | P | 20.67 | 0.784 | 0.191 | 79.9 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr1 | 5 | 22.25 | P | 20.73 | 0.785 | 0.192 | 78.1 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr1 | 6 | 22.09 | P | 20.63 | 0.783 | 0.193 | 87.4 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr3 | 4 | 23.12 | P | 21.63 | 0.800 | 0.185 | 172.8 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr3 | 5 | 22.82 | P | 21.67 | 0.799 | 0.186 | 169.0 | 0.00 | 0.01 | 0.00 |
| exp4 | frozen | fr3 | 6 | 23.37 | P | 21.68 | 0.802 | 0.183 | 157.5 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr1 | 4 | 21.86 | N | 21.86 | 0.779 | 0.204 | 84.4 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr1 | 5 | 21.74 | N | 21.74 | 0.780 | 0.206 | 85.1 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr1 | 6 | 21.50 | N | 21.50 | 0.779 | 0.202 | 90.3 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr3 | 4 | 22.46 | N | 22.46 | 0.793 | 0.198 | 185.4 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr3 | 5 | 22.63 | N | 22.63 | 0.793 | 0.201 | 220.9 | 0.00 | 0.01 | 0.00 |
| exp4 | plain | fr3 | 6 | 22.90 | N | 22.90 | 0.798 | 0.192 | 184.3 | 0.00 | 0.01 | 0.00 |
| yaw3 | b6 | fr1 | 4 | 21.71 | P | 20.14 | 0.758 | 0.195 | 77.5 | 0.33 | 0.23 | 0.18 |
| yaw3 | b6 | fr1 | 5 | 21.74 | P | 20.18 | 0.760 | 0.196 | 78.8 | 0.33 | 0.23 | 0.18 |
| yaw3 | b6 | fr1 | 6 | 21.67 | P | 20.12 | 0.758 | 0.196 | 82.3 | 0.33 | 0.23 | 0.18 |
| yaw3 | b6 | fr3 | 4 | 22.36 | P | 20.80 | 0.768 | 0.191 | 166.8 | 1.16 | 0.31 | 0.59 |
| yaw3 | b6 | fr3 | 5 | 22.50 | P | 20.96 | 0.769 | 0.190 | 176.8 | 1.16 | 0.31 | 0.59 |
| yaw3 | b6 | fr3 | 6 | 22.47 | P | 20.97 | 0.770 | 0.190 | 164.6 | 1.16 | 0.31 | 0.59 |
| yaw3 | frozen | fr1 | 4 | 21.71 | P | 20.14 | 0.758 | 0.195 | 77.5 | 0.33 | 0.23 | 0.18 |
| yaw3 | frozen | fr1 | 5 | 21.74 | P | 20.18 | 0.760 | 0.196 | 78.8 | 0.33 | 0.23 | 0.18 |
| yaw3 | frozen | fr1 | 6 | 21.67 | P | 20.12 | 0.758 | 0.196 | 82.3 | 0.33 | 0.23 | 0.18 |
| yaw3 | frozen | fr3 | 4 | 22.36 | P | 20.80 | 0.768 | 0.191 | 166.8 | 1.16 | 0.31 | 0.59 |
| yaw3 | frozen | fr3 | 5 | 22.50 | P | 20.96 | 0.769 | 0.190 | 176.8 | 1.16 | 0.31 | 0.59 |
| yaw3 | frozen | fr3 | 6 | 22.47 | P | 20.97 | 0.770 | 0.190 | 164.6 | 1.16 | 0.31 | 0.59 |
| dtr3 | b6 | fr1 | 4 | 21.18 | P | 19.74 | 0.744 | 0.201 | 81.0 | 0.46 | 0.01 | 0.26 |
| dtr3 | b6 | fr1 | 5 | 20.86 | P | 19.48 | 0.731 | 0.206 | 82.0 | 0.46 | 0.01 | 0.25 |
| dtr3 | b6 | fr1 | 6 | 21.92 | P | 20.27 | 0.771 | 0.195 | 84.2 | 0.46 | 0.01 | 0.19 |
| dtr3 | b6 | fr3 | 4 | 21.80 | P | 20.62 | 0.750 | 0.199 | 176.6 | 0.76 | 0.01 | 0.49 |
| dtr3 | b6 | fr3 | 5 | 21.61 | P | 20.23 | 0.739 | 0.204 | 184.5 | 0.76 | 0.01 | 0.38 |
| dtr3 | b6 | fr3 | 6 | 21.86 | P | 20.51 | 0.750 | 0.196 | 159.0 | 0.76 | 0.01 | 0.41 |
| dtr3 | frozen | fr1 | 4 | 21.18 | P | 19.74 | 0.744 | 0.201 | 81.0 | 0.46 | 0.01 | 0.26 |
| dtr3 | frozen | fr1 | 5 | 20.86 | P | 19.48 | 0.731 | 0.206 | 82.0 | 0.46 | 0.01 | 0.25 |
| dtr3 | frozen | fr1 | 6 | 21.92 | P | 20.27 | 0.771 | 0.195 | 84.2 | 0.46 | 0.01 | 0.19 |
| dtr3 | frozen | fr3 | 4 | 21.80 | P | 20.62 | 0.750 | 0.199 | 176.6 | 0.76 | 0.01 | 0.49 |
| dtr3 | frozen | fr3 | 5 | 21.61 | P | 20.23 | 0.739 | 0.204 | 184.5 | 0.76 | 0.01 | 0.38 |
| dtr3 | frozen | fr3 | 6 | 21.86 | P | 20.51 | 0.750 | 0.196 | 159.0 | 0.76 | 0.01 | 0.41 |
| mix3+yaw3 | b6 | fr1 | 4 | 21.27 | P | 19.77 | 0.738 | 0.256 | 86.1 | 0.52 | 0.46 | 0.43 |
| mix3+yaw3 | b6 | fr1 | 5 | 20.83 | P | 19.43 | 0.726 | 0.264 | 90.4 | 0.52 | 0.50 | 0.44 |
| mix3+yaw3 | b6 | fr1 | 6 | 21.13 | P | 19.71 | 0.736 | 0.258 | 85.7 | 0.53 | 0.48 | 0.44 |
| mix3+yaw3 | b6 | fr3 | 4 | 21.76 | P | 20.46 | 0.741 | 0.234 | 216.5 | 1.30 | 0.40 | 0.84 |
| mix3+yaw3 | b6 | fr3 | 5 | 21.86 | P | 20.47 | 0.744 | 0.232 | 181.4 | 1.36 | 0.40 | 0.89 |
| mix3+yaw3 | b6 | fr3 | 6 | 21.95 | P | 20.52 | 0.744 | 0.233 | 200.6 | 1.31 | 0.38 | 0.84 |
| mix3+yaw3 | frozen | fr1 | 4 | 21.27 | P | 19.77 | 0.738 | 0.256 | 86.1 | 0.52 | 0.46 | 0.43 |
| mix3+yaw3 | frozen | fr1 | 5 | 20.83 | P | 19.43 | 0.726 | 0.264 | 90.4 | 0.52 | 0.50 | 0.44 |
| mix3+yaw3 | frozen | fr1 | 6 | 21.13 | P | 19.71 | 0.736 | 0.258 | 85.7 | 0.53 | 0.48 | 0.44 |
| mix3+yaw3 | frozen | fr3 | 4 | 21.76 | P | 20.46 | 0.741 | 0.234 | 216.5 | 1.30 | 0.40 | 0.84 |
| mix3+yaw3 | frozen | fr3 | 5 | 21.86 | P | 20.47 | 0.744 | 0.232 | 181.4 | 1.36 | 0.40 | 0.89 |
| mix3+yaw3 | frozen | fr3 | 6 | 21.95 | P | 20.52 | 0.744 | 0.233 | 200.6 | 1.31 | 0.38 | 0.84 |
| mix4+yaw4 | b6 | fr1 | 4 | 17.95 | P | 17.13 | 0.637 | 0.214 | 75.1 | 1.28 | 1.00 | 0.96 |
| mix4+yaw4 | b6 | fr1 | 5 | 16.74 | P | 16.10 | 0.593 | 0.242 | 72.2 | 1.20 | 1.10 | 0.94 |
| mix4+yaw4 | b6 | fr1 | 6 | 17.47 | P | 16.77 | 0.634 | 0.286 | 89.7 | 1.74 | 1.28 | 1.29 |
| mix4+yaw4 | b6 | fr3 | 4 | 20.61 | P | 19.44 | 0.707 | 0.200 | 165.5 | 1.34 | 0.49 | 1.14 |
| mix4+yaw4 | b6 | fr3 | 5 | 20.99 | P | 19.77 | 0.722 | 0.195 | 165.8 | 1.33 | 0.49 | 1.15 |
| mix4+yaw4 | b6 | fr3 | 6 | 19.78 | P | 18.81 | 0.687 | 0.211 | 167.6 | 2.02 | 0.57 | 1.16 |
| mix4+yaw4 | frozen | fr1 | 4 | 17.40 | P | 16.60 | 0.635 | 0.405 | 113.8 | 2.20 | 1.89 | 1.85 |
| mix4+yaw4 | frozen | fr1 | 5 | 16.71 | P | 16.04 | 0.620 | 0.425 | 120.4 | 2.21 | 2.05 | 1.89 |
| mix4+yaw4 | frozen | fr1 | 6 | 16.68 | P | 16.03 | 0.622 | 0.425 | 120.7 | 2.23 | 1.99 | 1.88 |
| mix4+yaw4 | frozen | fr3 | 4 | 17.74 | P | 17.15 | 0.620 | 0.391 | 257.5 | 5.42 | 1.67 | 3.53 |
| mix4+yaw4 | frozen | fr3 | 5 | 17.64 | P | 17.08 | 0.621 | 0.401 | 319.7 | 5.71 | 1.67 | 3.76 |
| mix4+yaw4 | frozen | fr3 | 6 | 17.77 | P | 17.12 | 0.620 | 0.396 | 273.4 | 5.49 | 1.58 | 3.56 |
| mix3+dtr3 | b6 | fr1 | 4 | 20.47 | P | 19.17 | 0.717 | 0.263 | 92.7 | 0.60 | 0.42 | 0.46 |
| mix3+dtr3 | b6 | fr1 | 5 | 20.35 | P | 19.04 | 0.714 | 0.269 | 89.5 | 0.60 | 0.45 | 0.47 |
| mix3+dtr3 | b6 | fr1 | 6 | 21.34 | P | 19.80 | 0.741 | 0.258 | 91.6 | 0.62 | 0.43 | 0.46 |
| mix3+dtr3 | b6 | fr3 | 4 | 21.38 | P | 20.17 | 0.731 | 0.244 | 219.4 | 0.96 | 0.25 | 0.78 |
| mix3+dtr3 | b6 | fr3 | 5 | 21.37 | P | 20.04 | 0.729 | 0.241 | 194.2 | 1.01 | 0.24 | 0.79 |
| mix3+dtr3 | b6 | fr3 | 6 | 21.32 | P | 20.04 | 0.729 | 0.237 | 180.0 | 1.06 | 0.23 | 0.77 |
| mix3+dtr3 | frozen | fr1 | 4 | 20.47 | P | 19.17 | 0.717 | 0.263 | 92.7 | 0.60 | 0.42 | 0.46 |
| mix3+dtr3 | frozen | fr1 | 5 | 20.35 | P | 19.04 | 0.714 | 0.269 | 89.5 | 0.60 | 0.45 | 0.47 |
| mix3+dtr3 | frozen | fr1 | 6 | 21.34 | P | 19.80 | 0.741 | 0.258 | 91.6 | 0.62 | 0.43 | 0.46 |
| mix3+dtr3 | frozen | fr3 | 4 | 21.38 | P | 20.17 | 0.731 | 0.244 | 219.4 | 0.96 | 0.25 | 0.78 |
| mix3+dtr3 | frozen | fr3 | 5 | 21.37 | P | 20.04 | 0.729 | 0.241 | 194.2 | 1.01 | 0.24 | 0.79 |
| mix3+dtr3 | frozen | fr3 | 6 | 21.32 | P | 20.04 | 0.729 | 0.237 | 180.0 | 1.06 | 0.23 | 0.77 |
| mix4+dtr4 | b6 | fr1 | 4 | 15.98 | P | 15.44 | 0.588 | 0.321 | 97.5 | 2.21 | 0.82 | 1.50 |
| mix4+dtr4 | b6 | fr1 | 5 | 17.30 | P | 16.61 | 0.623 | 0.232 | 73.5 | 1.63 | 0.88 | 1.03 |
| mix4+dtr4 | b6 | fr1 | 6 | 18.85 | P | 17.81 | 0.672 | 0.201 | 69.2 | 1.22 | 0.86 | 0.98 |
| mix4+dtr4 | b6 | fr3 | 4 | 19.44 | P | 18.65 | 0.672 | 0.219 | 178.7 | 1.81 | 0.45 | 1.26 |
| mix4+dtr4 | b6 | fr3 | 5 | 19.05 | P | 18.28 | 0.661 | 0.221 | 169.1 | 1.72 | 0.42 | 1.28 |
| mix4+dtr4 | b6 | fr3 | 6 | 16.71 | P | 16.17 | 0.593 | 0.310 | 195.1 | 3.63 | 0.48 | 1.89 |
| mix4+dtr4 | frozen | fr1 | 4 | 16.08 | P | 15.48 | 0.607 | 0.434 | 118.5 | 2.57 | 1.73 | 1.99 |
| mix4+dtr4 | frozen | fr1 | 5 | 15.92 | P | 15.29 | 0.605 | 0.445 | 121.3 | 2.57 | 1.84 | 2.00 |
| mix4+dtr4 | frozen | fr1 | 6 | 17.19 | P | 16.32 | 0.628 | 0.415 | 125.5 | 2.66 | 1.75 | 1.98 |
| mix4+dtr4 | frozen | fr3 | 4 | 17.30 | P | 16.79 | 0.609 | 0.408 | 286.3 | 4.10 | 1.06 | 3.33 |
| mix4+dtr4 | frozen | fr3 | 5 | 17.10 | P | 16.56 | 0.610 | 0.416 | 294.7 | 4.33 | 1.05 | 3.38 |
| mix4+dtr4 | frozen | fr3 | 6 | 16.86 | P | 16.33 | 0.598 | 0.421 | 269.0 | 4.53 | 0.99 | 3.32 |

## Sanity check of the depth error (23.21)

Runs with a depth MAE above 1.5 m: none

## Jitter decisions (B: left-out loops, rule 23.25; jitter below about L3.6 is not corrected on purpose)

258 cells, decision = injected jitter in 191; the others:

- fr1_blur_0p00438s__pose_rot_0p439deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.41, trans 2.88; loops agree better by 21.2 % rot, 8.7 % trans)
- fr1_blur_0p00438s__pose_rot_0p439deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.33, trans 2.69; loops agree better by 22.1 % rot, 9.3 % trans)
- fr1_blur_0p00438s__pose_rot_0p439deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.14, trans 2.80; loops agree better by 19.7 % rot, 10.4 % trans)
- fr1_exposure_0p129ev__pose_rot_0p439deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.19, trans 2.69; loops agree better by 19.0 % rot, 9.8 % trans)
- fr1_exposure_0p129ev__pose_rot_0p439deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.14, trans 2.51; loops agree better by 18.9 % rot, 8.1 % trans)
- fr1_exposure_0p129ev__pose_rot_0p439deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.38, trans 2.91; loops agree better by 18.7 % rot, 9.7 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_trans_0p461cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.99, trans 2.57; loops agree better by 22.4 % rot, 9.8 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_trans_0p461cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.13, trans 2.49; loops agree better by 20.7 % rot, 8.1 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_trans_0p461cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.90, trans 2.86; loops agree better by 19.6 % rot, 8.5 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_yaw_0p0398degpm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.99, trans 2.60; loops agree better by 22.4 % rot, 10.1 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_yaw_0p0398degpm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.13, trans 2.51; loops agree better by 20.7 % rot, 8.6 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm__drift_yaw_0p0398degpm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.90, trans 2.88; loops agree better by 19.7 % rot, 8.7 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.99, trans 2.60; loops agree better by 19.9 % rot, 9.9 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 4.13, trans 2.51; loops agree better by 21.6 % rot, 8.6 % trans)
- fr1_pose_rot_0p439deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.90, trans 2.88; loops agree better by 18.9 % rot, 9.0 % trans)
- fr1_pose_rot_0p439deg__pose_trans_1p74cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.99, trans 6.45; loops agree better by 19.6 % rot, 43.1 % trans)
- fr1_pose_rot_0p439deg__pose_trans_1p74cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 4.13, trans 6.69; loops agree better by 21.4 % rot, 43.0 % trans)
- fr1_pose_rot_0p439deg__pose_trans_1p74cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.90, trans 7.40; loops agree better by 18.8 % rot, 46.2 % trans)
- fr1_pose_rot_0p439deg__pose_trans_7p46cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.99, trans 25.97; loops agree better by 19.9 % rot, 82.3 % trans)
- fr1_pose_rot_0p439deg__pose_trans_7p46cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 4.13, trans 26.88; loops agree better by 21.2 % rot, 83.6 % trans)
- fr1_pose_rot_0p439deg__pose_trans_7p46cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 3.90, trans 29.18; loops agree better by 18.5 % rot, 85.0 % trans)
- fr1_pose_rot_0p439deg_k4: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 3.99, trans 2.04; loops agree better by 19.8 % rot, 6.2 % trans)
- fr1_pose_rot_0p439deg_k5: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 4.13, trans 2.08; loops agree better by 21.7 % rot, 6.9 % trans)
- fr1_pose_rot_0p439deg_k6: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 3.90, trans 2.20; loops agree better by 18.9 % rot, 4.9 % trans)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.18, trans 2.56; loops agree better by 65.2 % rot, 9.4 % trans)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.52, trans 2.52; loops agree better by 66.7 % rot, 9.0 % trans)
- fr1_pose_rot_1p8deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 11.46, trans 2.87; loops agree better by 64.1 % rot, 9.3 % trans)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 43.40, trans 2.79; loops agree better by 91.8 % rot, 12.4 % trans)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 45.56, trans 2.59; loops agree better by 91.7 % rot, 9.7 % trans)
- fr1_pose_rot_7p34deg__pose_trans_0p406cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 44.77, trans 3.11; loops agree better by 91.9 % rot, 10.1 % trans)
- fr1_pose_trans_0p406cm_k4: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.61, trans 2.62; loops agree better by 8.8 % rot, 9.8 % trans)
- fr1_pose_trans_0p406cm_k5: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.70, trans 2.49; loops agree better by 8.3 % rot, 7.8 % trans)
- fr1_pose_trans_0p406cm_k6: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.65, trans 2.84; loops agree better by 9.9 % rot, 8.7 % trans)
- fr3_blur_0p00486s__pose_rot_0p241deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.67, trans 2.22; loops agree better by 11.9 % rot, 10.3 % trans)
- fr3_blur_0p00486s__pose_rot_0p241deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.70, trans 2.39; loops agree better by 12.2 % rot, 14.1 % trans)
- fr3_blur_0p00486s__pose_rot_0p241deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.64, trans 2.47; loops agree better by 9.9 % rot, 14.2 % trans)
- fr3_drift_trans_13p6cm_k4: injected {'rot': False, 'trans': False}, detected {'rot': False, 'trans': True} (ratio rot 1.88, trans 5.79; loops agree better by 5.4 % rot, 34.8 % trans)
- fr3_exposure_0p105ev__pose_rot_0p241deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.71, trans 2.36; loops agree better by 11.3 % rot, 12.0 % trans)
- fr3_exposure_0p105ev__pose_rot_0p241deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 3.01, trans 2.61; loops agree better by 11.8 % rot, 13.6 % trans)
- fr3_exposure_0p105ev__pose_rot_0p241deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.45, trans 2.71; loops agree better by 10.2 % rot, 14.3 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_trans_0p762cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.85, trans 2.52; loops agree better by 12.0 % rot, 12.7 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_trans_0p762cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.95, trans 2.79; loops agree better by 12.4 % rot, 16.1 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_trans_0p762cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.51, trans 2.85; loops agree better by 9.8 % rot, 14.6 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_yaw_0p0237degpm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.86, trans 2.45; loops agree better by 12.2 % rot, 11.0 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_yaw_0p0237degpm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.95, trans 2.74; loops agree better by 12.2 % rot, 14.5 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm__drift_yaw_0p0237degpm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.50, trans 2.76; loops agree better by 9.4 % rot, 14.0 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.85, trans 2.45; loops agree better by 12.0 % rot, 11.0 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.95, trans 2.74; loops agree better by 12.1 % rot, 14.6 % trans)
- fr3_pose_rot_0p241deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 2.51, trans 2.76; loops agree better by 9.3 % rot, 14.1 % trans)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.85, trans 38.36; loops agree better by 11.3 % rot, 90.2 % trans)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.95, trans 39.87; loops agree better by 10.9 % rot, 90.7 % trans)
- fr3_pose_rot_0p241deg__pose_trans_12p6cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.51, trans 41.39; loops agree better by 9.7 % rot, 90.0 % trans)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.85, trans 9.02; loops agree better by 11.7 % rot, 61.1 % trans)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.95, trans 9.40; loops agree better by 11.6 % rot, 60.2 % trans)
- fr3_pose_rot_0p241deg__pose_trans_2p93cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': False, 'trans': True} (ratio rot 2.51, trans 9.76; loops agree better by 9.3 % rot, 59.8 % trans)
- fr3_pose_rot_0p241deg_k4: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 2.85, trans 1.48; loops agree better by 11.9 % rot, 3.2 % trans)
- fr3_pose_rot_0p241deg_k5: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 2.95, trans 1.51; loops agree better by 12.6 % rot, 3.5 % trans)
- fr3_pose_rot_0p241deg_k6: injected {'rot': True, 'trans': False}, detected {'rot': False, 'trans': False} (ratio rot 2.51, trans 1.49; loops agree better by 9.0 % rot, 3.2 % trans)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 9.36, trans 2.41; loops agree better by 57.0 % rot, 11.1 % trans)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 8.89, trans 2.76; loops agree better by 56.8 % rot, 14.2 % trans)
- fr3_pose_rot_1p04deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 7.57, trans 2.76; loops agree better by 52.7 % rot, 12.7 % trans)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k4: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 37.16, trans 2.84; loops agree better by 91.0 % rot, 14.1 % trans)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k5: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 35.61, trans 3.16; loops agree better by 92.4 % rot, 18.4 % trans)
- fr3_pose_rot_4p44deg__pose_trans_0p683cm_k6: injected {'rot': True, 'trans': True}, detected {'rot': True, 'trans': False} (ratio rot 31.62, trans 2.95; loops agree better by 89.3 % rot, 14.0 % trans)
- fr3_pose_trans_0p683cm_k4: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 1.88, trans 2.50; loops agree better by 3.7 % rot, 10.8 % trans)
- fr3_pose_trans_0p683cm_k5: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 1.87, trans 2.74; loops agree better by 5.3 % rot, 15.7 % trans)
- fr3_pose_trans_0p683cm_k6: injected {'rot': False, 'trans': True}, detected {'rot': False, 'trans': False} (ratio rot 1.81, trans 2.81; loops agree better by 4.3 % rot, 14.8 % trans)

## Jitter decisions (fixed limits, e1s solves of phase 1)

132 cells, decision = injected jitter in 109; the others:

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

## Literature protocol: test-time pose optimisation (report only)

| condition | config | scene | k | PSNR before | PSNR after | SSIM after | LPIPS after | median change deg / cm |
|---|---|---|---|---|---|---|---|---|
| clean | frozen | fr1 | 4 | 22.57 | 25.09 | 0.839 | 0.178 | 0.39 / 0.68 |
| clean | frozen | fr1 | 5 | 22.56 | 25.02 | 0.839 | 0.179 | 0.42 / 0.68 |
| clean | frozen | fr1 | 6 | 22.56 | 25.04 | 0.839 | 0.179 | 0.44 / 0.66 |
| clean | frozen | fr3 | 4 | 23.66 | 25.71 | 0.850 | 0.173 | 0.24 / 0.48 |
| clean | frozen | fr3 | 5 | 23.58 | 25.68 | 0.849 | 0.176 | 0.24 / 0.44 |
| clean | frozen | fr3 | 6 | 23.62 | 25.75 | 0.850 | 0.173 | 0.28 / 0.48 |
| clean | b6 | fr1 | 4 | 22.57 | 25.09 | 0.839 | 0.178 | 0.39 / 0.68 |
| clean | b6 | fr1 | 5 | 22.56 | 25.02 | 0.839 | 0.179 | 0.42 / 0.68 |
| clean | b6 | fr1 | 6 | 22.56 | 25.04 | 0.839 | 0.179 | 0.44 / 0.66 |
| clean | b6 | fr3 | 4 | 23.66 | 25.71 | 0.850 | 0.173 | 0.24 / 0.48 |
| clean | b6 | fr3 | 5 | 23.58 | 25.68 | 0.849 | 0.176 | 0.24 / 0.44 |
| clean | b6 | fr3 | 6 | 23.62 | 25.75 | 0.850 | 0.173 | 0.28 / 0.48 |
| rot5 | frozen | fr1 | 4 | 12.79 | 14.69 | 0.563 | 0.523 | 3.70 / 4.16 |
| rot5 | frozen | fr1 | 5 | 12.84 | 14.43 | 0.556 | 0.533 | 3.70 / 4.33 |
| rot5 | frozen | fr1 | 6 | 12.81 | 14.48 | 0.564 | 0.542 | 3.51 / 3.96 |
| rot5 | frozen | fr3 | 4 | 14.26 | 15.93 | 0.570 | 0.535 | 3.00 / 5.18 |
| rot5 | frozen | fr3 | 5 | 14.74 | 16.40 | 0.592 | 0.515 | 3.38 / 7.06 |
| rot5 | frozen | fr3 | 6 | 14.20 | 16.62 | 0.589 | 0.510 | 2.90 / 6.40 |
| rot5 | b6 | fr1 | 4 | 16.59 | 22.26 | 0.768 | 0.271 | 1.23 / 0.90 |
| rot5 | b6 | fr1 | 5 | 16.51 | 22.25 | 0.766 | 0.270 | 1.29 / 0.86 |
| rot5 | b6 | fr1 | 6 | 16.50 | 23.19 | 0.790 | 0.238 | 1.06 / 0.89 |
| rot5 | b6 | fr3 | 4 | 18.91 | 24.69 | 0.824 | 0.197 | 0.59 / 0.55 |
| rot5 | b6 | fr3 | 5 | 19.29 | 24.79 | 0.826 | 0.195 | 0.53 / 0.57 |
| rot5 | b6 | fr3 | 6 | 19.68 | 24.62 | 0.821 | 0.200 | 0.57 / 0.58 |
| trans5 | frozen | fr1 | 4 | 15.43 | 16.46 | 0.619 | 0.460 | 1.04 / 3.88 |
| trans5 | frozen | fr1 | 5 | 15.42 | 16.58 | 0.621 | 0.459 | 1.20 / 4.50 |
| trans5 | frozen | fr1 | 6 | 14.94 | 16.16 | 0.611 | 0.468 | 1.38 / 5.25 |
| trans5 | frozen | fr3 | 4 | 15.34 | 16.59 | 0.599 | 0.514 | 1.09 / 5.18 |
| trans5 | frozen | fr3 | 5 | 14.84 | 16.76 | 0.598 | 0.495 | 1.61 / 6.69 |
| trans5 | frozen | fr3 | 6 | 15.16 | 16.76 | 0.595 | 0.502 | 1.26 / 7.96 |
| trans5 | b6 | fr1 | 4 | 18.67 | 22.05 | 0.759 | 0.270 | 0.55 / 1.37 |
| trans5 | b6 | fr1 | 5 | 18.67 | 22.09 | 0.762 | 0.271 | 0.48 / 1.72 |
| trans5 | b6 | fr1 | 6 | 17.94 | 22.28 | 0.766 | 0.261 | 0.58 / 1.82 |
| trans5 | b6 | fr3 | 4 | 19.50 | 23.96 | 0.806 | 0.211 | 0.25 / 1.74 |
| trans5 | b6 | fr3 | 5 | 19.00 | 23.56 | 0.797 | 0.224 | 0.24 / 2.55 |
| trans5 | b6 | fr3 | 6 | 18.29 | 23.78 | 0.800 | 0.217 | 0.27 / 2.18 |
| mix5 | frozen | fr1 | 4 | 12.36 | 14.31 | 0.555 | 0.529 | 3.71 / 5.83 |
| mix5 | frozen | fr1 | 5 | 11.59 | 13.77 | 0.537 | 0.555 | 4.40 / 6.14 |
| mix5 | frozen | fr1 | 6 | 11.78 | 13.77 | 0.549 | 0.554 | 4.90 / 5.74 |
| mix5 | frozen | fr3 | 4 | 13.83 | 15.86 | 0.575 | 0.536 | 3.48 / 9.12 |
| mix5 | frozen | fr3 | 5 | 13.41 | 15.85 | 0.576 | 0.519 | 3.78 / 9.32 |
| mix5 | frozen | fr3 | 6 | 13.07 | 15.85 | 0.568 | 0.540 | 3.88 / 9.14 |
| mix5 | b6 | fr1 | 4 | 16.15 | 24.40 | 0.826 | 0.199 | 1.42 / 1.59 |
| mix5 | b6 | fr1 | 5 | 16.23 | 23.01 | 0.787 | 0.243 | 1.24 / 1.83 |
| mix5 | b6 | fr1 | 6 | 16.22 | 24.61 | 0.835 | 0.182 | 1.18 / 1.85 |
| mix5 | b6 | fr3 | 4 | 18.18 | 25.03 | 0.837 | 0.184 | 0.74 / 1.89 |
| mix5 | b6 | fr3 | 5 | 17.19 | 24.93 | 0.839 | 0.182 | 0.95 / 2.48 |
| mix5 | b6 | fr3 | 6 | 17.58 | 24.80 | 0.831 | 0.194 | 0.70 / 2.46 |
| yaw4 | frozen | fr1 | 4 | 18.87 | 24.49 | 0.831 | 0.186 | 0.90 / 1.31 |
| yaw4 | frozen | fr1 | 5 | 18.93 | 24.55 | 0.831 | 0.187 | 0.90 / 1.30 |
| yaw4 | frozen | fr1 | 6 | 18.84 | 24.52 | 0.831 | 0.187 | 0.93 / 1.36 |
| yaw4 | frozen | fr3 | 4 | 18.20 | 25.07 | 0.838 | 0.183 | 1.21 / 4.54 |
| yaw4 | frozen | fr3 | 5 | 18.16 | 25.01 | 0.838 | 0.184 | 1.16 / 4.18 |
| yaw4 | frozen | fr3 | 6 | 18.23 | 25.07 | 0.838 | 0.184 | 1.20 / 4.54 |
| dtr4 | frozen | fr1 | 4 | 16.73 | 24.26 | 0.819 | 0.200 | 0.44 / 1.83 |
| dtr4 | frozen | fr1 | 5 | 16.66 | 23.99 | 0.816 | 0.202 | 0.47 / 1.95 |
| dtr4 | frozen | fr1 | 6 | 18.49 | 24.40 | 0.826 | 0.191 | 0.40 / 2.00 |
| dtr4 | frozen | fr3 | 4 | 17.27 | 23.93 | 0.806 | 0.210 | 0.31 / 2.84 |
| dtr4 | frozen | fr3 | 5 | 16.83 | 24.06 | 0.814 | 0.207 | 0.25 / 3.57 |
| dtr4 | frozen | fr3 | 6 | 17.44 | 24.18 | 0.814 | 0.209 | 0.28 / 3.23 |
| dtr4 | b6 | fr1 | 4 | 16.73 | 24.26 | 0.819 | 0.200 | 0.44 / 1.83 |
| clean | ext | fr1 | 4 | 12.96 | 23.96 | 0.802 | 0.208 | 1.82 / 1.21 |
| clean | ext | fr1 | 5 | 13.42 | 26.49 | 0.872 | 0.141 | 1.64 / 1.38 |
| clean | ext | fr1 | 6 | 13.22 | 24.10 | 0.806 | 0.204 | 1.66 / 1.18 |
| clean | ext | fr3 | 4 | 19.32 | 26.54 | 0.875 | 0.150 | 0.56 / 0.92 |
| clean | ext | fr3 | 5 | 19.45 | 26.95 | 0.879 | 0.149 | 0.53 / 0.76 |
| clean | ext | fr3 | 6 | 19.07 | 26.84 | 0.879 | 0.149 | 0.60 / 0.80 |
| rot5 | ext | fr1 | 4 | 13.00 | 24.04 | 0.802 | 0.208 | 1.82 / 1.22 |
| rot5 | ext | fr1 | 5 | 13.42 | 26.52 | 0.872 | 0.142 | 1.64 / 1.38 |
| rot5 | ext | fr1 | 6 | 13.22 | 24.10 | 0.806 | 0.204 | 1.67 / 1.17 |
| rot5 | ext | fr3 | 4 | 19.53 | 26.91 | 0.878 | 0.149 | 0.59 / 0.91 |
| rot5 | ext | fr3 | 5 | 19.44 | 26.93 | 0.879 | 0.148 | 0.55 / 0.77 |
| rot5 | ext | fr3 | 6 | 19.06 | 26.85 | 0.880 | 0.148 | 0.60 / 0.79 |
| trans5 | ext | fr1 | 4 | 13.31 | 23.97 | 0.802 | 0.208 | 1.76 / 1.27 |
| trans5 | ext | fr1 | 5 | 12.94 | 26.48 | 0.872 | 0.141 | 1.97 / 1.49 |
| trans5 | ext | fr1 | 6 | 14.20 | 24.12 | 0.806 | 0.204 | 1.48 / 1.48 |
| trans5 | ext | fr3 | 4 | 17.13 | 26.65 | 0.875 | 0.150 | 0.66 / 1.54 |
| trans5 | ext | fr3 | 5 | 18.32 | 26.79 | 0.878 | 0.149 | 0.63 / 1.95 |
| trans5 | ext | fr3 | 6 | 20.46 | 26.94 | 0.880 | 0.148 | 0.71 / 2.33 |
| mix5 | ext | fr1 | 4 | 13.31 | 23.97 | 0.802 | 0.208 | 1.76 / 1.29 |
| mix5 | ext | fr1 | 5 | 12.94 | 26.46 | 0.872 | 0.141 | 1.97 / 1.49 |
| mix5 | ext | fr1 | 6 | 14.23 | 24.20 | 0.807 | 0.203 | 1.50 / 1.47 |
| mix5 | ext | fr3 | 4 | 17.13 | 26.88 | 0.878 | 0.148 | 0.65 / 1.55 |
| mix5 | ext | fr3 | 5 | 18.32 | 26.85 | 0.879 | 0.148 | 0.62 / 1.95 |
| mix5 | ext | fr3 | 6 | 20.43 | 26.90 | 0.879 | 0.149 | 0.71 / 2.30 |
| yaw4 | ext | fr1 | 4 | 13.78 | 24.01 | 0.801 | 0.209 | 1.78 / 1.68 |
| yaw4 | ext | fr1 | 5 | 13.88 | 26.48 | 0.872 | 0.141 | 1.56 / 1.81 |
| yaw4 | ext | fr1 | 6 | 14.13 | 24.17 | 0.807 | 0.203 | 1.77 / 1.56 |
| yaw4 | ext | fr3 | 4 | 17.52 | 26.82 | 0.878 | 0.149 | 1.18 / 3.34 |
| yaw4 | ext | fr3 | 5 | 17.44 | 26.93 | 0.880 | 0.149 | 1.23 / 3.54 |
| yaw4 | ext | fr3 | 6 | 17.28 | 26.70 | 0.877 | 0.149 | 1.23 / 3.54 |
| dtr4 | ext | fr1 | 4 | 12.30 | 23.91 | 0.801 | 0.209 | 1.81 / 2.10 |
| dtr4 | ext | fr1 | 5 | 13.00 | 26.40 | 0.872 | 0.141 | 1.89 / 2.13 |
| dtr4 | ext | fr1 | 6 | 12.28 | 24.02 | 0.806 | 0.204 | 2.26 / 2.18 |
| dtr4 | ext | fr3 | 4 | 18.50 | 26.87 | 0.879 | 0.149 | 0.59 / 2.72 |
| dtr4 | ext | fr3 | 5 | 16.37 | 26.90 | 0.879 | 0.147 | 0.70 / 2.95 |
| dtr4 | ext | fr3 | 6 | 18.01 | 26.99 | 0.880 | 0.147 | 0.66 / 2.97 |
| clean | nf | fr1 | 4 | 16.52 | 27.26 | 0.884 | 0.128 | 0.71 / 2.05 |
| clean | nf | fr1 | 5 | 16.90 | 27.31 | 0.884 | 0.129 | 0.68 / 2.04 |
| clean | nf | fr1 | 6 | 16.59 | 27.28 | 0.884 | 0.128 | 0.70 / 1.99 |
| clean | nf | fr3 | 4 | 17.84 | 27.05 | 0.881 | 0.156 | 0.48 / 2.12 |
| clean | nf | fr3 | 5 | 18.07 | 26.95 | 0.881 | 0.157 | 0.46 / 2.09 |
| clean | nf | fr3 | 6 | 18.24 | 27.09 | 0.882 | 0.155 | 0.43 / 2.08 |
| rot5 | nf | fr1 | 4 | 13.00 | 22.82 | 0.791 | 0.235 | 1.64 / 5.18 |
| rot5 | nf | fr1 | 5 | 13.25 | 22.47 | 0.787 | 0.245 | 1.71 / 5.30 |
| rot5 | nf | fr1 | 6 | 13.80 | 24.52 | 0.829 | 0.198 | 1.23 / 4.30 |
| rot5 | nf | fr3 | 4 | 16.49 | 23.94 | 0.818 | 0.219 | 1.04 / 4.29 |
| rot5 | nf | fr3 | 5 | 15.06 | 23.94 | 0.825 | 0.213 | 1.11 / 3.76 |
| rot5 | nf | fr3 | 6 | 16.16 | 24.94 | 0.843 | 0.193 | 0.81 / 4.03 |
| trans5 | nf | fr1 | 4 | 14.77 | 26.73 | 0.876 | 0.143 | 0.82 / 3.37 |
| trans5 | nf | fr1 | 5 | 15.47 | 26.87 | 0.877 | 0.143 | 0.84 / 2.51 |
| trans5 | nf | fr1 | 6 | 14.09 | 26.73 | 0.876 | 0.142 | 0.74 / 3.78 |
| trans5 | nf | fr3 | 4 | 16.07 | 25.68 | 0.860 | 0.175 | 0.64 / 5.11 |
| trans5 | nf | fr3 | 5 | 15.81 | 25.17 | 0.846 | 0.186 | 0.75 / 5.44 |
| trans5 | nf | fr3 | 6 | 16.00 | 25.47 | 0.849 | 0.186 | 0.61 / 4.98 |
| mix5 | nf | fr1 | 4 | 12.66 | 22.24 | 0.778 | 0.248 | 1.60 / 5.06 |
| mix5 | nf | fr1 | 5 | 12.98 | 21.58 | 0.760 | 0.269 | 1.79 / 5.18 |
| mix5 | nf | fr1 | 6 | 13.45 | 23.81 | 0.813 | 0.217 | 1.31 / 5.51 |
| mix5 | nf | fr3 | 4 | 14.24 | 22.30 | 0.772 | 0.265 | 1.40 / 5.66 |
| mix5 | nf | fr3 | 5 | 13.33 | 21.27 | 0.756 | 0.301 | 1.60 / 6.62 |
| mix5 | nf | fr3 | 6 | 14.40 | 21.85 | 0.760 | 0.287 | 1.12 / 6.33 |
| yaw4 | e1h | fr1 | 4 | 22.26 | 25.07 | 0.839 | 0.179 | 0.42 / 0.63 |
| yaw4 | e1h | fr1 | 5 | 22.31 | 25.11 | 0.840 | 0.179 | 0.44 / 0.66 |
| yaw4 | e1h | fr1 | 6 | 22.26 | 25.03 | 0.839 | 0.179 | 0.49 / 0.69 |
| yaw4 | e1h | fr3 | 4 | 22.68 | 25.68 | 0.849 | 0.175 | 0.24 / 0.79 |
| yaw4 | e1h | fr3 | 5 | 22.53 | 25.53 | 0.849 | 0.175 | 0.30 / 0.86 |
| yaw4 | e1h | fr3 | 6 | 22.64 | 25.69 | 0.851 | 0.173 | 0.25 / 0.74 |
| dtr4 | e1h | fr1 | 4 | 16.73 | 24.26 | 0.819 | 0.200 | 0.44 / 1.83 |
| dtr4 | e1h | fr1 | 5 | 17.56 | 24.65 | 0.828 | 0.190 | 0.43 / 1.62 |
| dtr4 | e1h | fr1 | 6 | 20.79 | 24.87 | 0.834 | 0.185 | 0.43 / 0.99 |
| dtr4 | e1h | fr3 | 4 | 17.27 | 23.93 | 0.806 | 0.210 | 0.31 / 2.84 |
| dtr4 | e1h | fr3 | 5 | 16.83 | 24.06 | 0.814 | 0.207 | 0.25 / 3.57 |
| dtr4 | e1h | fr3 | 6 | 17.44 | 24.18 | 0.814 | 0.209 | 0.28 / 3.23 |

## TTO: B minus each method, before and after (23.20, report only; median over seeds)

| condition | B minus | before fr1 / fr3 | after fr1 / fr3 | pairs |
|---|---|---|---|---|
| clean | ext | +9.33 / +4.34 | +0.93 / -1.09 | 6 |
| rot5 | ext | +3.28 / -0.14 | -1.77 / -2.21 | 6 |
| trans5 | ext | +5.36 / +0.69 | -1.92 / -3.16 | 6 |
| mix5 | ext | +2.83 / -1.13 | +0.42 / -1.92 | 6 |
| dtr4 | ext | +4.43 / – | +0.36 / – | 1 |
| clean | nf | +5.96 / +5.51 | -2.25 / -1.33 | 6 |
| rot5 | nf | +3.27 / +3.53 | -0.56 / +0.76 | 6 |
| trans5 | nf | +3.85 / +3.20 | -4.67 / -1.69 | 6 |
| mix5 | nf | +3.25 / +3.86 | +1.43 / +2.95 | 6 |
| dtr4 | e1h | +0.00 / – | +0.00 / – | 1 |
| clean | frozen | +0.00 / +0.00 | +0.00 / +0.00 | 6 |
| rot5 | frozen | +3.69 / +4.64 | +7.82 / +8.39 | 6 |
| trans5 | frozen | +3.23 / +4.16 | +5.59 / +7.02 | 6 |
| mix5 | frozen | +4.44 / +4.35 | +10.09 / +9.07 | 6 |
| dtr4 | frozen | +0.00 / – | +0.00 / – | 1 |

## Wall time per stage (median, s; Intel Core Ultra 9 275HX, RTX 5070 Ti Laptop; CPU stages often ran in parallel with training)

| stage | median s | n |
|---|---|---|
| P (metering + GP, val render) | 4.5 | 539 |
| TTO (all val views, 300 steps) | 170.9 | 126 |
| back end (b3) | 0.0 | 56 |
| back end (b3s) | 0.0 | 32 |
| back end (b6) | 306.5 | 102 |
| back end (e1) | 178.4 | 32 |
| back end (e1h) | 255.8 | 258 |
| back end (e1hqs) | 265.0 | 120 |
| back end (e1q) | 226.4 | 36 |
| back end (e1qs) | 467.7 | 82 |
| back end (e1s) | 208.0 | 140 |
| back end (e1t) | 172.4 | 36 |
| external ORB-SLAM3 run (fr1) | 27.4 | 3 |
| external ORB-SLAM3 run (fr3) | 111.6 | 3 |
| gap edges (matching + RANSAC) | 37.4 | 894 |
| loop match cache build | 58.3 | 34 |
| match cache build | 12.2 | 34 |
| solve total (b3) | 31.2 | 56 |
| solve total (b3s) | 141.4 | 32 |
| solve total (b6) | 357.2 | 102 |
| solve total (e1) | 223.6 | 32 |
| solve total (e1h) | 306.7 | 258 |
| solve total (e1hqs) | 317.4 | 120 |
| solve total (e1q) | 270.0 | 36 |
| solve total (e1qs) | 559.6 | 82 |
| solve total (e1s) | 272.2 | 140 |
| solve total (e1t) | 225.3 | 36 |
| solve total (ext) | 16.3 | 36 |
| solve total (robust) | 35.2 | 36 |
| training (b3_plain) | 408.4 | 14 |
| training (b3s_plain) | 492.4 | 12 |
| training (b6) | 457.4 | 59 |
| training (e1_plain) | 931.7 | 25 |
| training (e1h) | 440.1 | 66 |
| training (e1q_plain) | 476.8 | 6 |
| training (e1s) | 445.3 | 42 |
| training (e1t_plain) | 484.8 | 4 |
| training (ext) | 491.9 | 36 |
| training (frozen) | 513.6 | 197 |
| training (frozen_depth) | 499.4 | 24 |
| training (nf) | 523.9 | 24 |
| training (nf_depth) | 694.0 | 24 |
| training (nf_depth_e) | 1178.7 | 24 |
| training (nf_e) | 633.3 | 24 |
| training (plain) | 407.1 | 78 |
| training (robust) | 459.5 | 24 |
| training (robust_plain) | 416.6 | 18 |

## Staggered jitter 3 x 3 (trajectory level, B's solves)

| rot level | trans level | scene | k | ratio rot / trans | detected rot / trans | centre RMSE cm | rot RMS deg |
|---|---|---|---|---|---|---|---|
| L3 | L3 | fr1 | 4 | 3.99 / 2.60 | False / False | 0.39 | 0.42 |
| L3 | L3 | fr1 | 5 | 4.13 / 2.51 | False / False | 0.41 | 0.45 |
| L3 | L3 | fr1 | 6 | 3.90 / 2.88 | False / False | 0.41 | 0.43 |
| L3 | L3 | fr3 | 4 | 2.85 / 2.45 | False / False | 0.63 | 0.25 |
| L3 | L3 | fr3 | 5 | 2.95 / 2.74 | False / False | 0.68 | 0.24 |
| L3 | L3 | fr3 | 6 | 2.51 / 2.76 | False / False | 0.66 | 0.23 |
| L3 | L4 | fr1 | 4 | 3.99 / 6.45 | False / True | 1.12 | 0.42 |
| L3 | L4 | fr1 | 5 | 4.13 / 6.69 | False / True | 1.03 | 0.45 |
| L3 | L4 | fr1 | 6 | 3.90 / 7.40 | False / True | 1.12 | 0.43 |
| L3 | L4 | fr3 | 4 | 2.85 / 9.02 | False / True | 1.11 | 0.25 |
| L3 | L4 | fr3 | 5 | 2.95 / 9.40 | False / True | 1.19 | 0.24 |
| L3 | L4 | fr3 | 6 | 2.51 / 9.76 | False / True | 1.20 | 0.23 |
| L3 | L5 | fr1 | 4 | 3.99 / 25.97 | False / True | 1.86 | 0.42 |
| L3 | L5 | fr1 | 5 | 4.13 / 26.88 | False / True | 1.87 | 0.45 |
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
| L4 | L4 | fr1 | 4 | 11.18 / 6.43 | True / True | 1.13 | 0.82 |
| L4 | L4 | fr1 | 5 | 11.52 / 6.59 | True / True | 1.04 | 0.82 |
| L4 | L4 | fr1 | 6 | 11.46 / 7.37 | True / True | 1.13 | 0.82 |
| L4 | L4 | fr3 | 4 | 9.36 / 9.00 | True / True | 1.07 | 0.50 |
| L4 | L4 | fr3 | 5 | 8.89 / 9.37 | True / True | 1.14 | 0.47 |
| L4 | L4 | fr3 | 6 | 7.57 / 9.72 | True / True | 1.21 | 0.46 |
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
