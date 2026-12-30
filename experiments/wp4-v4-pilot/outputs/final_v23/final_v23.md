# Final experiment (rules section 23), validation, 2026-12-30T20:03:35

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
| show4 | -0.07 / +1.48 / +1.67 | +2.01 / +1.93 / -0.14 | +1.48 / +1.93 | maintained, k6 ok |
| dsc3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| dsc4 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| dsc5 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix3+dsc3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4+dsc4 | +0.18 / -0.02 / +0.20 | +0.24 / +1.06 / +1.48 | +0.18 / +1.06 | maintained, k6 ok |
| mix5+dsc5 | +3.26 / +0.50 / +0.36 | +5.44 / +3.34 / +4.33 | +0.50 / +4.33 | holds, k6 ok |
| mix3+exp3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4+exp4 | +1.98 / +1.86 / +2.23 | +2.04 / +1.92 / +2.73 | +1.98 / +2.04 | holds, k6 ok |
| mix3+blur3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| mix4+blur4 | +2.03 / +1.94 / +2.26 | +2.23 / +2.15 / +2.86 | +2.03 / +2.23 | holds, k6 ok |
| yaw3+exp3 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | maintained, k6 ok |
| yaw4+exp4 | -0.07 / +0.26 / -0.04 | +0.12 / +1.00 / +0.11 | -0.04 / +0.12 | maintained, k6 ok |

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
| rot3: B - A (H+Depth+E) | +4.52 / +4.71 / +4.68 | +5.31 / +5.66 / +5.56 | +4.68 / +5.56 | holds, k6 ok |
| rot4: B - A (H+Depth+E) | +2.82 / +2.64 / +2.12 | +3.86 / +3.92 / +4.20 | +2.64 / +3.92 | holds, k6 ok |
| trans3: B - A (H+Depth+E) | +4.75 / +4.83 / +5.16 | +5.73 / +5.59 / +5.26 | +4.83 / +5.59 | holds, k6 ok |
| trans4: B - A (H+Depth+E) | +3.45 / +3.67 / +3.20 | +4.49 / +4.16 / +3.05 | +3.45 / +4.16 | holds, k6 ok |
| mix3: B - A (H+Depth+E) | +4.11 / +4.43 / +4.74 | +5.32 / +5.12 / +4.98 | +4.43 / +5.12 | holds, k6 ok |
| mix4: B - A (H+Depth+E) | +2.99 / +2.08 / +3.59 | +4.23 / +4.56 / +3.54 | +2.99 / +4.23 | holds, k6 ok |
| rot3: B - A | +4.99 / +4.62 / +5.66 | +4.85 / +4.39 / +4.84 | +4.99 / +4.84 | holds, k6 ok |
| rot4: B - A | +3.36 / +3.19 / +2.84 | +3.34 / +3.12 / +4.18 | +3.19 / +3.34 | holds, k6 ok |
| trans3: B - A | +5.23 / +5.70 / +5.95 | +4.89 / +4.74 / +4.54 | +5.70 / +4.74 | holds, k6 ok |
| trans4: B - A | +3.93 / +4.08 / +4.03 | +2.91 / +3.46 / +2.10 | +4.03 / +2.91 | holds, k6 ok |
| mix3: B - A | +4.58 / +4.58 / +5.04 | +3.76 / +3.87 / +4.00 | +4.58 / +3.87 | holds, k6 ok |
| mix4: B - A | +3.56 / +2.79 / +3.95 | +3.44 / +2.84 / +3.24 | +3.56 / +3.24 | holds, k6 ok |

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
| rot3: A+D - A | +0.73 / +0.21 / +0.21 | -0.64 / -1.38 / -0.76 | +0.21 / -0.76 | report only |
| rot3: H+Depth+E - H+E | +0.48 / +0.57 / +0.56 | -0.36 / -0.68 / -0.95 | +0.56 / -0.68 | report only |
| rot3: H+E - H | -0.01 / -0.67 / +0.43 | -0.10 / -0.59 / +0.23 | -0.01 / -0.10 | report only |
| rot3: H+Depth+E - H+Depth | -0.26 / -0.30 / +0.78 | +0.18 / +0.11 / +0.04 | -0.26 / +0.11 | report only |
| rot4: A+D - A | +0.62 / +0.33 / +0.50 | -0.70 / -1.11 / -0.77 | +0.50 / -0.77 | report only |
| rot4: H+Depth+E - H+E | +0.81 / +0.50 / +0.85 | -0.44 / -0.57 / -0.78 | +0.81 / -0.57 | report only |
| rot4: H+E - H | -0.26 / +0.05 / -0.14 | -0.08 / -0.23 / +0.76 | -0.14 / -0.08 | report only |
| rot4: H+Depth+E - H+Depth | -0.08 / +0.22 / +0.22 | +0.19 / +0.31 / +0.75 | +0.22 / +0.31 | report only |
| trans3: A+D - A | +0.66 / +0.66 / +0.51 | -0.55 / -0.69 / -0.81 | +0.66 / -0.69 | report only |
| trans3: H+Depth+E - H+E | +0.58 / +0.66 / +0.76 | -0.95 / -0.89 / -1.15 | +0.66 / -0.95 | report only |
| trans3: H+E - H | -0.09 / +0.21 / +0.03 | +0.11 / +0.04 / +0.43 | +0.03 / +0.11 | report only |
| trans3: H+Depth+E - H+Depth | -0.17 / +0.21 / +0.28 | -0.29 / -0.17 / +0.09 | +0.21 / -0.17 | report only |
| trans4: A+D - A | +0.51 / +0.68 / +0.85 | -1.05 / -1.07 / -0.94 | +0.68 / -1.05 | report only |
| trans4: H+Depth+E - H+E | +0.88 / +0.45 / +0.71 | -0.94 / -0.84 / -0.57 | +0.71 / -0.84 | report only |
| trans4: H+E - H | -0.40 / -0.04 / +0.11 | -0.64 / +0.14 / -0.38 | -0.04 / -0.38 | report only |
| trans4: H+Depth+E - H+Depth | -0.02 / -0.27 / -0.03 | -0.52 / +0.37 / -0.01 | -0.03 / -0.01 | report only |
| mix3: A+D - A | +0.79 / +0.47 / +0.30 | -1.16 / -1.12 / -1.04 | +0.47 / -1.12 | report only |
| mix3: H+Depth+E - H+E | +0.54 / +0.41 / +0.12 | -1.01 / -1.36 / -1.10 | +0.41 / -1.10 | report only |
| mix3: H+E - H | -0.07 / -0.26 / +0.17 | -0.55 / +0.10 / +0.13 | -0.07 / +0.10 | report only |
| mix3: H+Depth+E - H+Depth | -0.33 / -0.32 / -0.01 | -0.40 / -0.14 / +0.06 | -0.32 / -0.14 | report only |
| mix4: A+D - A | +0.88 / +1.00 / +0.58 | -0.87 / -1.26 / -0.65 | +0.88 / -0.87 | report only |
| mix4: H+Depth+E - H+E | +0.83 / +0.79 / +0.56 | -1.07 / -0.67 / -0.84 | +0.79 / -0.84 | report only |
| mix4: H+E - H | -0.26 / -0.08 / -0.20 | +0.27 / -1.05 / +0.54 | -0.20 / +0.27 | report only |
| mix4: H+Depth+E - H+Depth | -0.31 / -0.29 / -0.22 | +0.07 / -0.46 / +0.35 | -0.29 / +0.07 | report only |
| clean: L+Depth+E - H+Depth+E | +2.39 / +3.02 / +2.59 | +4.74 / +4.19 / +4.35 | +2.59 / +4.35 | report only |
| clean: S+Depth+E - H+Depth+E | +1.60 / +2.48 / +1.82 | +2.64 / +2.00 / +2.41 | +1.82 / +2.41 | report only |
| clean: D+Depth+E - H+Depth+E | -0.58 / +0.37 / -0.22 | -0.15 / +0.21 / +0.36 | -0.22 / +0.21 | report only |
| rot5: L+Depth+E - H+Depth+E | +1.44 / +1.40 / +1.58 | +2.46 / +2.58 / +3.16 | +1.44 / +2.58 | report only |
| rot5: S+Depth+E - H+Depth+E | +2.91 / +3.45 / +2.94 | +2.12 / +1.67 / +2.15 | +2.94 / +2.12 | report only |
| rot5: D+Depth+E - H+Depth+E | -0.02 / +0.19 / +0.13 | +0.06 / -0.11 / -0.08 | +0.13 / -0.08 | report only |
| trans5: L+Depth+E - H+Depth+E | +3.71 / +3.09 / +4.05 | +3.13 / +2.37 / +1.22 | +3.71 / +2.37 | report only |
| trans5: S+Depth+E - H+Depth+E | +2.94 / +2.74 / +2.05 | +1.74 / +1.74 / +1.56 | +2.74 / +1.74 | report only |
| trans5: D+Depth+E - H+Depth+E | +0.03 / -0.06 / +0.10 | +0.03 / -0.03 / -0.06 | +0.03 / -0.03 | report only |
| mix5: L+Depth+E - H+Depth+E | +1.00 / +0.43 / +1.66 | +1.77 / +1.28 / +0.06 | +1.00 / +1.28 | report only |
| mix5: S+Depth+E - H+Depth+E | +2.48 / +2.23 / +3.23 | +1.41 / +1.42 / +1.27 | +2.48 / +1.41 | report only |
| mix5: D+Depth+E - H+Depth+E | -0.11 / -0.03 / +0.04 | +0.06 / -0.25 / -0.06 | -0.03 / -0.06 | report only |

## 9 Method A under drift (23.46)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| yaw3: B - L+Depth+E | +2.08 / – / – | – / – / – | +2.08 / – | pending |
| yaw3: L+Depth+E - Frozen | -2.08 / – / – | – / – / – | -2.08 / – | pending |
| yaw3: B - H+Depth+E | +4.79 / +4.52 / +4.63 | +5.31 / +4.96 / +4.83 | +4.63 / +4.96 | holds, k6 ok |
| yaw3: H+Depth+E - Frozen | -4.79 / -4.52 / -4.63 | -5.31 / -4.96 / -4.83 | -4.63 / -4.96 | holds in reverse, k6 ok |
| yaw3: L+Depth+E - H+Depth+E | +2.71 / – / – | – / – / – | +2.71 / – | report only |
| yaw4: B - H+Depth+E | +3.41 / +2.69 / +2.73 | +2.96 / +2.77 / +2.86 | +2.73 / +2.86 | holds, k6 ok |
| yaw4: H+Depth+E - Frozen | -3.17 / -2.79 / -2.57 | -1.84 / -1.55 / -1.75 | -2.79 / -1.75 | holds in reverse, k6 ok |
| yaw5: B - L+Depth+E | +9.15 / – / – | – / – / – | +9.15 / – | pending |
| yaw5: L+Depth+E - Frozen | -1.02 / – / – | – / – / – | -1.02 / – | pending |
| yaw5: B - H+Depth+E | +9.15 / +9.08 / +9.13 | +8.17 / +8.13 / +8.10 | +9.13 / +8.13 | holds, k6 ok |
| yaw5: H+Depth+E - Frozen | -1.01 / -1.00 / -1.00 | -0.32 / -0.29 / -0.33 | -1.00 / -0.32 | holds in reverse, k6 ok |
| yaw5: L+Depth+E - H+Depth+E | -0.00 / – / – | – / – / – | -0.00 / – | report only |
| dtr3: B - L+Depth+E | +1.35 / – / – | – / – / – | +1.35 / – | pending |
| dtr3: L+Depth+E - Frozen | -1.35 / – / – | – / – / – | -1.35 / – | pending |
| dtr3: B - H+Depth+E | +3.95 / +3.53 / +5.07 | +3.92 / +4.98 / +3.27 | +3.95 / +3.92 | holds, k6 ok |
| dtr3: H+Depth+E - Frozen | -3.95 / -3.53 / -5.07 | -3.92 / -4.98 / -3.27 | -3.95 / -3.92 | holds in reverse, k6 ok |
| dtr3: L+Depth+E - H+Depth+E | +2.60 / – / – | – / – / – | +2.60 / – | report only |
| dtr4: B - H+Depth+E | -0.09 / +2.14 / +5.29 | +0.67 / +4.78 / +0.24 | +2.14 / +0.67 | maintained, k6 ok |
| dtr4: H+Depth+E - Frozen | +0.09 / -0.52 / -3.28 | +1.33 / -1.67 / +1.35 | -0.52 / +1.33 | undecided, k6 NOT ok |
| dtr5: B - H+Depth+E | +6.07 / +6.72 / +6.22 | +4.92 / +7.10 / +4.84 | +6.22 / +4.92 | holds, k6 ok |
| dtr5: H+Depth+E - Frozen | -0.42 / -0.41 / -1.50 | +0.35 / -0.65 / +0.11 | -0.42 / +0.11 | undecided, k6 NOT ok |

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
| clean: Robust - Robust plain | +0.08 / +0.08 / +0.08 | +0.08 / +0.05 / +0.09 | +0.08 / +0.08 | report only |
| rot5: B - B plain | +0.04 / +0.03 / +0.02 | +0.01 / +0.03 / +0.01 | +0.03 / +0.01 | report only |
| rot5: Robust - Robust plain | +0.07 / +0.05 / +0.05 | +0.05 / +0.02 / -0.03 | +0.05 / +0.02 | report only |
| trans5: B - B plain | +0.10 / +0.09 / +0.11 | +0.11 / +0.03 / +0.20 | +0.10 / +0.11 | report only |
| trans5: Robust - Robust plain | +0.08 / +0.04 / +0.05 | +0.01 / +0.03 / +0.06 | +0.05 / +0.03 | report only |
| mix5: B - B plain | +0.07 / +0.03 / +0.03 | +0.05 / +0.01 / +0.10 | +0.03 / +0.05 | report only |
| mix5: Robust - Robust plain | +0.06 / +0.02 / +0.06 | +0.00 / +0.02 / +0.04 | +0.06 / +0.02 | report only |
| exp5: B - B plain | +0.78 / +1.15 / +1.37 | +2.69 / +1.87 / +1.52 | +1.15 / +1.87 | report only |

## 5 blur

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| blur6 Frozen - clean Frozen | +0.13 / +0.12 / +0.15 | +0.06 / +0.15 / +0.16 | +0.13 / +0.15 | report only |

## 7 analysis arm (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| rot5: e1hqs - B | +0.17 / -0.85 / -0.73 | -1.13 / -2.02 / -2.23 | -0.73 / -2.02 | report only |
| trans5: e1hqs - B | +0.00 / +0.00 / +0.00 | -0.15 / +0.29 / -1.62 | +0.00 / -0.15 | report only |
| mix5: e1hqs - B | -0.14 / -0.68 / -1.16 | -0.93 / +0.11 / +0.94 | -0.68 / +0.11 | report only |
| mix5+exp5: e1hqs - B | -0.34 / -0.65 / -0.70 | -1.51 / -0.68 / +0.63 | -0.65 / -0.68 | report only |
| mix5+blur6: e1hqs - B | -0.42 / -0.54 / -0.78 | -0.80 / -0.06 / +0.66 | -0.54 / -0.06 | report only |
| rot5+trans3: e1hqs - B | +0.16 / -0.77 / -0.83 | -2.10 / -2.24 / -2.82 | -0.77 / -2.24 | report only |
| rot3+trans5: e1hqs - B | +0.00 / +0.00 / +0.00 | -0.40 / -0.00 / -1.49 | +0.00 / -0.40 | report only |
| rot3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| rot4: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| trans3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| trans4: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| mix3: e1hqs - B | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| mix4: e1hqs - B | +0.00 / +0.00 / -0.70 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |

## 7 B3s vs B3 (report)

| comparison | fr1 k4 / k5 / k6 | fr3 k4 / k5 / k6 | median fr1 / fr3 | verdict |
|---|---|---|---|---|
| rot3: B - B3 | +0.00 / +3.04 / +0.00 | +0.00 / +0.00 / +0.00 | +0.00 / +0.00 | report only |
| rot4: B - B3 | +1.31 / +1.35 / +1.46 | +0.31 / +0.83 / +0.61 | +1.35 / +0.61 | report only |
| rot5: B - B3 | +0.06 / -0.09 / -0.19 | -1.04 / -0.01 / -0.39 | -0.09 / -0.39 | report only |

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
| rot5: B - B plain | +0.02 / -0.02 | report only | +0.03 / +0.01 | report only |
| trans5: B - B plain | +0.09 / +0.04 | report only | +0.10 / +0.11 | report only |
| mix5: B - B plain | +0.03 / +0.02 | report only | +0.03 / +0.05 | report only |
| rot5: e1hqs - B | -0.73 / -1.97 | report only | -0.73 / -2.02 | report only |
| trans5: e1hqs - B | +0.00 / -0.08 | report only | +0.00 / -0.15 | report only |
| mix5: e1hqs - B | -0.67 / +0.14 | report only | -0.68 / +0.11 | report only |
| rot5: B - B3 | -0.09 / -0.40 | report only | -0.09 / -0.39 | report only |

## 6 no-amplification test (L5)

| combination | pose gain diff (median fr1 / fr3) | exposure gain diff | trajectory diff cm / deg | verdict |
|---|---|---|---|---|
| mix5+exp5 | +0.07 / +0.20 | -0.43 / -0.61 | +0.00 cm, +0.03 deg / +0.05 cm, +0.03 deg | amplified |
| mix5+blur6 | +0.02 / -0.04 | n/a | +0.23 cm, +0.19 deg / +0.08 cm, +0.02 deg | amplified |
| yaw5+exp5 | -1.09 / -2.26 | -0.97 / -1.55 | -0.03 cm, -0.00 deg / +0.53 cm, +0.09 deg | amplified |
| yaw5+blur6 | -0.14 / +0.01 | n/a | -0.05 cm, +0.04 deg / +0.07 cm, +0.01 deg | not amplified |
| yaw5+exp5 (form of the drift known) | -1.03 / -1.10 | -0.97 / -1.55 | -0.05 cm, -0.03 deg / -0.02 cm, -0.01 deg | report only: amplified |
| yaw5+blur6 (form of the drift known) | +0.02 / +0.15 | n/a | -0.09 cm, -0.07 deg / +0.01 cm, +0.00 deg | report only: not amplified |
| mix3+exp3 | +0.00 / +0.00 | n/a | +0.00 cm, +0.00 deg / +0.00 cm, +0.00 deg | report only (23.18 follow-up) |
| mix4+exp4 | -0.08 / -0.12 | n/a | -0.01 cm, -0.02 deg / -0.02 cm, -0.00 deg | report only (23.18 follow-up) |
| mix3+blur3 | +0.00 / +0.00 | n/a | +0.00 cm, +0.00 deg / +0.00 cm, +0.00 deg | report only (23.18 follow-up) |
| mix4+blur4 | -0.03 / +0.00 | n/a | -0.02 cm, -0.01 deg / +0.00 cm, -0.03 deg | report only (23.18 follow-up) |
| yaw3+exp3 | +0.00 / +0.00 | n/a | +0.00 cm, +0.00 deg / +0.00 cm, +0.00 deg | report only (23.18 follow-up) |
| yaw4+exp4 | -0.20 / -1.00 | n/a | +0.11 cm, +0.06 deg / +0.50 cm, +0.13 deg | report only (23.18 follow-up) |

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
| clean | nfD_depth_e | fr1 | 4 | 16.97 | P | 16.28 | 0.619 | 0.228 | 56.2 | 2.24 | 0.77 | 1.07 |
| clean | nfD_depth_e | fr1 | 5 | 17.35 | P | 16.61 | 0.632 | 0.220 | 55.2 | 2.23 | 0.75 | 1.11 |
| clean | nfD_depth_e | fr1 | 6 | 17.17 | P | 16.46 | 0.625 | 0.222 | 55.3 | 2.22 | 0.75 | 1.07 |
| clean | nfD_depth_e | fr3 | 4 | 16.70 | P | 16.18 | 0.600 | 0.276 | 103.8 | 2.61 | 0.53 | 1.66 |
| clean | nfD_depth_e | fr3 | 5 | 17.56 | P | 16.89 | 0.619 | 0.245 | 91.2 | 2.52 | 0.47 | 1.82 |
| clean | nfD_depth_e | fr3 | 6 | 17.57 | P | 16.91 | 0.618 | 0.243 | 90.9 | 2.51 | 0.46 | 1.87 |
| clean | nfL_depth_e | fr1 | 4 | 19.95 | P | 18.78 | 0.701 | 0.169 | 40.1 | 0.86 | 0.56 | 0.79 |
| clean | nfL_depth_e | fr1 | 5 | 19.99 | P | 18.83 | 0.702 | 0.169 | 40.2 | 0.86 | 0.56 | 0.79 |
| clean | nfL_depth_e | fr1 | 6 | 19.97 | P | 18.81 | 0.701 | 0.168 | 40.0 | 0.86 | 0.56 | 0.79 |
| clean | nfL_depth_e | fr3 | 4 | 21.58 | P | 20.15 | 0.741 | 0.173 | 59.8 | 0.58 | 0.28 | 0.55 |
| clean | nfL_depth_e | fr3 | 5 | 21.54 | P | 20.14 | 0.739 | 0.174 | 59.8 | 0.57 | 0.28 | 0.55 |
| clean | nfL_depth_e | fr3 | 6 | 21.56 | P | 20.15 | 0.741 | 0.174 | 59.7 | 0.57 | 0.29 | 0.55 |
| clean | nfS_depth_e | fr1 | 4 | 19.15 | P | 18.20 | 0.677 | 0.184 | 41.8 | 0.67 | 0.74 | 0.62 |
| clean | nfS_depth_e | fr1 | 5 | 19.45 | P | 18.44 | 0.688 | 0.181 | 41.5 | 0.65 | 0.72 | 0.62 |
| clean | nfS_depth_e | fr1 | 6 | 19.21 | P | 18.25 | 0.678 | 0.182 | 41.5 | 0.66 | 0.72 | 0.61 |
| clean | nfS_depth_e | fr3 | 4 | 19.49 | P | 18.55 | 0.672 | 0.200 | 68.6 | 0.47 | 0.45 | 0.45 |
| clean | nfS_depth_e | fr3 | 5 | 19.35 | P | 18.43 | 0.667 | 0.203 | 70.1 | 0.47 | 0.47 | 0.45 |
| clean | nfS_depth_e | fr3 | 6 | 19.62 | P | 18.66 | 0.676 | 0.198 | 68.2 | 0.47 | 0.44 | 0.45 |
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
| clean | robust_plain | fr1 | 6 | 18.39 | N | 18.39 | 0.654 | 0.230 | 78.3 | 2.41 | 1.30 | 2.32 |
| clean | robust_plain | fr3 | 4 | 20.29 | N | 20.29 | 0.695 | 0.221 | 212.0 | 1.85 | 0.77 | 1.85 |
| clean | robust_plain | fr3 | 5 | 20.42 | N | 20.42 | 0.698 | 0.219 | 201.5 | 1.83 | 0.77 | 1.82 |
| clean | robust_plain | fr3 | 6 | 20.25 | N | 20.25 | 0.694 | 0.222 | 196.5 | 1.89 | 0.79 | 1.89 |
| rot5 | b3 | fr1 | 4 | 16.53 | P | 15.90 | 0.597 | 0.272 | 82.7 | 2.01 | 1.61 | 1.85 |
| rot5 | b3 | fr1 | 5 | 16.61 | P | 15.95 | 0.589 | 0.266 | 80.1 | 1.97 | 1.55 | 1.92 |
| rot5 | b3 | fr1 | 6 | 16.68 | P | 16.09 | 0.595 | 0.267 | 80.6 | 1.88 | 1.45 | 1.88 |
| rot5 | b3 | fr3 | 4 | 19.94 | P | 18.91 | 0.688 | 0.218 | 179.0 | 1.50 | 0.79 | 1.48 |
| rot5 | b3 | fr3 | 5 | 19.30 | P | 18.47 | 0.664 | 0.222 | 190.1 | 1.44 | 0.78 | 1.44 |
| rot5 | b3 | fr3 | 6 | 20.08 | P | 18.94 | 0.688 | 0.218 | 169.1 | 1.48 | 0.76 | 1.46 |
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
| rot5 | e1hqs | fr1 | 4 | 16.76 | P | 16.10 | 0.619 | 0.342 | 99.9 | 0.50 | 1.55 | 0.28 |
| rot5 | e1hqs | fr1 | 5 | 15.67 | P | 15.17 | 0.581 | 0.367 | 112.2 | 1.05 | 1.45 | 0.37 |
| rot5 | e1hqs | fr1 | 6 | 15.76 | P | 15.26 | 0.578 | 0.343 | 101.3 | 0.65 | 1.58 | 0.32 |
| rot5 | e1hqs | fr3 | 4 | 17.77 | P | 17.06 | 0.618 | 0.280 | 198.5 | 1.29 | 0.88 | 0.43 |
| rot5 | e1hqs | fr3 | 5 | 17.27 | P | 16.62 | 0.603 | 0.281 | 200.0 | 1.28 | 0.89 | 0.38 |
| rot5 | e1hqs | fr3 | 6 | 17.46 | P | 16.83 | 0.614 | 0.285 | 212.2 | 1.55 | 0.92 | 0.47 |
| rot5 | e1s | fr1 | 4 | 16.59 | P | 15.94 | 0.610 | 0.347 | 109.1 | 0.00 | 1.51 | 0.00 |
| rot5 | e1s | fr1 | 5 | 16.51 | P | 15.90 | 0.602 | 0.349 | 95.4 | 0.00 | 1.44 | 0.00 |
| rot5 | e1s | fr1 | 6 | 16.50 | P | 15.89 | 0.601 | 0.328 | 96.9 | 0.00 | 1.40 | 0.00 |
| rot5 | e1s | fr3 | 4 | 18.91 | P | 18.03 | 0.647 | 0.249 | 188.8 | 0.00 | 0.75 | 0.00 |
| rot5 | e1s | fr3 | 5 | 19.29 | P | 18.34 | 0.660 | 0.241 | 193.4 | 0.00 | 0.72 | 0.00 |
| rot5 | e1s | fr3 | 6 | 19.68 | P | 18.68 | 0.676 | 0.241 | 188.6 | 0.00 | 0.73 | 0.00 |
| rot5 | e1s_plain | fr1 | 4 | 16.55 | N | 16.55 | 0.609 | 0.353 | 107.8 | 0.00 | 1.51 | 0.00 |
| rot5 | e1s_plain | fr1 | 5 | 16.48 | N | 16.48 | 0.602 | 0.355 | 97.2 | 0.00 | 1.44 | 0.00 |
| rot5 | e1s_plain | fr1 | 6 | 16.48 | N | 16.48 | 0.599 | 0.333 | 101.6 | 0.00 | 1.40 | 0.00 |
| rot5 | e1s_plain | fr3 | 4 | 18.90 | N | 18.90 | 0.647 | 0.253 | 199.5 | 0.00 | 0.75 | 0.00 |
| rot5 | e1s_plain | fr3 | 5 | 19.26 | N | 19.26 | 0.659 | 0.247 | 217.8 | 0.00 | 0.72 | 0.00 |
| rot5 | e1s_plain | fr3 | 6 | 19.67 | N | 19.67 | 0.674 | 0.245 | 202.2 | 0.00 | 0.73 | 0.00 |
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
| rot5 | nfD_depth_e | fr1 | 4 | 14.22 | P | 13.68 | 0.549 | 0.365 | 96.4 | 5.95 | 2.34 | 3.68 |
| rot5 | nfD_depth_e | fr1 | 5 | 14.86 | P | 14.28 | 0.573 | 0.336 | 84.5 | 5.71 | 2.28 | 3.72 |
| rot5 | nfD_depth_e | fr1 | 6 | 15.48 | P | 14.85 | 0.586 | 0.309 | 77.5 | 5.32 | 2.09 | 3.47 |
| rot5 | nfD_depth_e | fr3 | 4 | 15.55 | P | 15.12 | 0.571 | 0.352 | 147.7 | 6.03 | 1.35 | 4.66 |
| rot5 | nfD_depth_e | fr3 | 5 | 15.34 | P | 14.93 | 0.562 | 0.354 | 151.1 | 5.71 | 1.33 | 4.47 |
| rot5 | nfD_depth_e | fr3 | 6 | 15.66 | P | 15.24 | 0.572 | 0.348 | 140.4 | 5.54 | 1.15 | 4.20 |
| rot5 | nfL_depth_e | fr1 | 4 | 15.69 | P | 15.00 | 0.596 | 0.429 | 66.8 | 4.06 | 5.39 | 3.97 |
| rot5 | nfL_depth_e | fr1 | 5 | 16.07 | P | 15.36 | 0.612 | 0.435 | 69.7 | 3.96 | 5.95 | 3.89 |
| rot5 | nfL_depth_e | fr1 | 6 | 16.93 | P | 16.19 | 0.631 | 0.397 | 58.1 | 4.11 | 5.50 | 4.04 |
| rot5 | nfL_depth_e | fr3 | 4 | 17.95 | P | 17.31 | 0.628 | 0.323 | 102.3 | 5.04 | 2.95 | 5.01 |
| rot5 | nfL_depth_e | fr3 | 5 | 18.04 | P | 17.36 | 0.624 | 0.314 | 102.2 | 5.34 | 2.86 | 5.29 |
| rot5 | nfL_depth_e | fr3 | 6 | 18.90 | P | 18.08 | 0.651 | 0.291 | 86.7 | 4.90 | 2.57 | 4.89 |
| rot5 | nfS_depth_e | fr1 | 4 | 17.15 | P | 16.34 | 0.618 | 0.244 | 50.9 | 1.26 | 1.45 | 1.08 |
| rot5 | nfS_depth_e | fr1 | 5 | 18.11 | P | 17.31 | 0.661 | 0.215 | 46.3 | 1.22 | 1.46 | 1.07 |
| rot5 | nfS_depth_e | fr1 | 6 | 18.29 | P | 17.44 | 0.653 | 0.209 | 44.8 | 1.20 | 1.00 | 1.05 |
| rot5 | nfS_depth_e | fr3 | 4 | 17.61 | P | 16.98 | 0.615 | 0.245 | 88.1 | 1.02 | 0.78 | 0.93 |
| rot5 | nfS_depth_e | fr3 | 5 | 17.13 | P | 16.56 | 0.606 | 0.257 | 94.2 | 0.99 | 0.81 | 0.88 |
| rot5 | nfS_depth_e | fr3 | 6 | 17.89 | P | 17.20 | 0.624 | 0.239 | 82.0 | 0.89 | 0.71 | 0.82 |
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
| rot5 | robust_plain | fr1 | 6 | 16.95 | N | 16.95 | 0.610 | 0.283 | 86.1 | 2.45 | 1.52 | 2.37 |
| rot5 | robust_plain | fr3 | 4 | 19.48 | N | 19.48 | 0.669 | 0.235 | 193.4 | 1.95 | 0.89 | 1.94 |
| rot5 | robust_plain | fr3 | 5 | 19.56 | N | 19.56 | 0.676 | 0.240 | 205.1 | 1.88 | 0.90 | 1.88 |
| rot5 | robust_plain | fr3 | 6 | 19.83 | N | 19.83 | 0.680 | 0.241 | 209.8 | 1.90 | 0.90 | 1.89 |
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
| trans5 | e1hqs | fr3 | 4 | 19.35 | P | 18.29 | 0.673 | 0.258 | 185.7 | 2.21 | 0.09 | 1.64 |
| trans5 | e1hqs | fr3 | 5 | 19.30 | P | 18.43 | 0.672 | 0.266 | 187.2 | 2.25 | 0.06 | 1.78 |
| trans5 | e1hqs | fr3 | 6 | 16.67 | P | 16.16 | 0.593 | 0.327 | 201.9 | 3.45 | 0.17 | 1.83 |
| trans5 | e1s | fr1 | 4 | 18.67 | P | 17.84 | 0.669 | 0.302 | 103.3 | 1.85 | 0.01 | 1.82 |
| trans5 | e1s | fr1 | 5 | 18.67 | P | 17.85 | 0.668 | 0.304 | 96.8 | 1.86 | 0.00 | 1.63 |
| trans5 | e1s | fr1 | 6 | 17.94 | P | 17.11 | 0.653 | 0.316 | 106.1 | 1.89 | 0.01 | 1.78 |
| trans5 | e1s | fr3 | 4 | 19.50 | P | 18.50 | 0.675 | 0.253 | 192.8 | 2.08 | 0.01 | 1.67 |
| trans5 | e1s | fr3 | 5 | 19.00 | P | 18.28 | 0.663 | 0.275 | 199.9 | 2.56 | 0.01 | 2.06 |
| trans5 | e1s | fr3 | 6 | 18.29 | P | 17.61 | 0.644 | 0.285 | 207.7 | 2.64 | 0.01 | 1.84 |
| trans5 | e1s_plain | fr1 | 4 | 18.57 | N | 18.57 | 0.667 | 0.308 | 107.5 | 1.85 | 0.01 | 1.82 |
| trans5 | e1s_plain | fr1 | 5 | 18.58 | N | 18.58 | 0.665 | 0.312 | 104.1 | 1.86 | 0.00 | 1.63 |
| trans5 | e1s_plain | fr1 | 6 | 17.83 | N | 17.83 | 0.650 | 0.326 | 113.7 | 1.89 | 0.01 | 1.78 |
| trans5 | e1s_plain | fr3 | 4 | 19.39 | N | 19.39 | 0.672 | 0.258 | 205.0 | 2.08 | 0.01 | 1.67 |
| trans5 | e1s_plain | fr3 | 5 | 18.97 | N | 18.97 | 0.662 | 0.280 | 207.8 | 2.56 | 0.01 | 2.06 |
| trans5 | e1s_plain | fr3 | 6 | 18.09 | N | 18.09 | 0.639 | 0.297 | 235.0 | 2.64 | 0.01 | 1.84 |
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
| trans5 | nfD_depth_e | fr1 | 4 | 15.66 | P | 15.05 | 0.582 | 0.279 | 71.1 | 3.54 | 1.10 | 1.82 |
| trans5 | nfD_depth_e | fr1 | 5 | 15.74 | P | 15.16 | 0.586 | 0.278 | 64.1 | 2.99 | 1.09 | 1.77 |
| trans5 | nfD_depth_e | fr1 | 6 | 15.16 | P | 14.60 | 0.570 | 0.300 | 76.9 | 4.04 | 1.12 | 2.00 |
| trans5 | nfD_depth_e | fr3 | 4 | 15.78 | P | 15.32 | 0.575 | 0.337 | 141.5 | 5.81 | 0.84 | 4.29 |
| trans5 | nfD_depth_e | fr3 | 5 | 15.42 | P | 15.00 | 0.565 | 0.351 | 153.9 | 6.30 | 0.93 | 4.48 |
| trans5 | nfD_depth_e | fr3 | 6 | 16.76 | P | 16.23 | 0.603 | 0.287 | 103.4 | 5.35 | 0.85 | 4.55 |
| trans5 | nfL_depth_e | fr1 | 4 | 19.34 | P | 18.24 | 0.689 | 0.224 | 44.4 | 3.49 | 1.34 | 3.44 |
| trans5 | nfL_depth_e | fr1 | 5 | 18.89 | P | 17.88 | 0.674 | 0.234 | 43.7 | 3.73 | 1.32 | 3.68 |
| trans5 | nfL_depth_e | fr1 | 6 | 19.10 | P | 18.05 | 0.684 | 0.223 | 45.5 | 3.75 | 1.34 | 3.65 |
| trans5 | nfL_depth_e | fr3 | 4 | 18.88 | P | 17.95 | 0.656 | 0.261 | 81.5 | 4.78 | 1.03 | 4.58 |
| trans5 | nfL_depth_e | fr3 | 5 | 17.82 | P | 17.15 | 0.622 | 0.296 | 97.1 | 5.99 | 1.02 | 5.72 |
| trans5 | nfL_depth_e | fr3 | 6 | 18.04 | P | 17.36 | 0.639 | 0.285 | 85.5 | 5.96 | 0.99 | 5.65 |
| trans5 | nfS_depth_e | fr1 | 4 | 18.56 | P | 17.61 | 0.668 | 0.275 | 47.1 | 4.90 | 2.82 | 4.88 |
| trans5 | nfS_depth_e | fr1 | 5 | 18.54 | P | 17.64 | 0.669 | 0.276 | 45.3 | 5.13 | 2.69 | 5.09 |
| trans5 | nfS_depth_e | fr1 | 6 | 17.11 | P | 16.38 | 0.627 | 0.299 | 53.5 | 5.23 | 2.92 | 5.16 |
| trans5 | nfS_depth_e | fr3 | 4 | 17.49 | P | 16.82 | 0.615 | 0.328 | 104.1 | 7.28 | 2.53 | 7.15 |
| trans5 | nfS_depth_e | fr3 | 5 | 17.19 | P | 16.63 | 0.607 | 0.335 | 111.0 | 7.87 | 2.63 | 7.65 |
| trans5 | nfS_depth_e | fr3 | 6 | 18.38 | P | 17.65 | 0.645 | 0.304 | 81.8 | 7.66 | 2.57 | 7.42 |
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
| trans5 | robust_plain | fr1 | 6 | 17.28 | N | 17.28 | 0.627 | 0.267 | 78.9 | 2.56 | 1.31 | 2.41 |
| trans5 | robust_plain | fr3 | 4 | 18.57 | N | 18.57 | 0.645 | 0.257 | 207.8 | 2.59 | 0.83 | 2.28 |
| trans5 | robust_plain | fr3 | 5 | 17.94 | N | 17.94 | 0.628 | 0.270 | 217.1 | 2.85 | 0.80 | 2.37 |
| trans5 | robust_plain | fr3 | 6 | 18.68 | N | 18.68 | 0.652 | 0.248 | 199.0 | 3.03 | 0.87 | 2.33 |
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
| mix5 | e1hqs | fr1 | 4 | 16.01 | P | 15.39 | 0.591 | 0.320 | 93.1 | 2.07 | 1.74 | 1.92 |
| mix5 | e1hqs | fr1 | 5 | 15.55 | P | 15.04 | 0.570 | 0.361 | 102.1 | 2.24 | 1.48 | 1.66 |
| mix5 | e1hqs | fr1 | 6 | 15.07 | P | 14.65 | 0.546 | 0.315 | 88.1 | 2.05 | 1.84 | 1.70 |
| mix5 | e1hqs | fr3 | 4 | 17.25 | P | 16.61 | 0.605 | 0.285 | 200.3 | 3.07 | 0.89 | 1.91 |
| mix5 | e1hqs | fr3 | 5 | 17.30 | P | 16.64 | 0.609 | 0.277 | 212.0 | 2.44 | 0.94 | 1.92 |
| mix5 | e1hqs | fr3 | 6 | 18.53 | P | 17.87 | 0.648 | 0.258 | 197.6 | 3.09 | 0.92 | 1.95 |
| mix5 | e1s | fr1 | 4 | 16.15 | P | 15.51 | 0.591 | 0.307 | 97.0 | 1.96 | 1.62 | 1.88 |
| mix5 | e1s | fr1 | 5 | 16.23 | P | 15.63 | 0.589 | 0.335 | 111.2 | 1.92 | 1.50 | 1.67 |
| mix5 | e1s | fr1 | 6 | 16.22 | P | 15.70 | 0.585 | 0.302 | 85.4 | 1.94 | 1.44 | 1.84 |
| mix5 | e1s | fr3 | 4 | 18.18 | P | 17.41 | 0.630 | 0.263 | 193.9 | 2.27 | 0.85 | 1.87 |
| mix5 | e1s | fr3 | 5 | 17.19 | P | 16.59 | 0.603 | 0.283 | 197.2 | 2.62 | 0.89 | 2.14 |
| mix5 | e1s | fr3 | 6 | 17.58 | P | 17.02 | 0.619 | 0.278 | 210.9 | 2.83 | 0.83 | 2.10 |
| mix5 | e1s_plain | fr1 | 4 | 16.08 | N | 16.08 | 0.589 | 0.312 | 95.7 | 1.96 | 1.62 | 1.88 |
| mix5 | e1s_plain | fr1 | 5 | 16.19 | N | 16.19 | 0.588 | 0.342 | 102.8 | 1.92 | 1.50 | 1.67 |
| mix5 | e1s_plain | fr1 | 6 | 16.19 | N | 16.19 | 0.584 | 0.307 | 89.5 | 1.94 | 1.44 | 1.84 |
| mix5 | e1s_plain | fr3 | 4 | 18.12 | N | 18.12 | 0.629 | 0.266 | 205.4 | 2.27 | 0.85 | 1.87 |
| mix5 | e1s_plain | fr3 | 5 | 17.18 | N | 17.18 | 0.603 | 0.288 | 216.7 | 2.62 | 0.89 | 2.14 |
| mix5 | e1s_plain | fr3 | 6 | 17.48 | N | 17.48 | 0.615 | 0.289 | 235.3 | 2.83 | 0.83 | 2.10 |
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
| mix5 | nfD_depth_e | fr1 | 4 | 13.83 | P | 13.30 | 0.541 | 0.388 | 106.8 | 6.81 | 2.44 | 4.28 |
| mix5 | nfD_depth_e | fr1 | 5 | 14.58 | P | 14.01 | 0.567 | 0.354 | 86.7 | 6.11 | 2.65 | 4.32 |
| mix5 | nfD_depth_e | fr1 | 6 | 14.19 | P | 13.68 | 0.554 | 0.373 | 97.0 | 6.75 | 2.76 | 4.27 |
| mix5 | nfD_depth_e | fr3 | 4 | 14.76 | P | 14.41 | 0.554 | 0.409 | 185.8 | 8.13 | 1.68 | 6.26 |
| mix5 | nfD_depth_e | fr3 | 5 | 14.66 | P | 14.31 | 0.548 | 0.413 | 197.7 | 8.91 | 1.66 | 6.44 |
| mix5 | nfD_depth_e | fr3 | 6 | 16.07 | P | 15.58 | 0.585 | 0.343 | 143.4 | 7.43 | 1.44 | 6.43 |
| mix5 | nfL_depth_e | fr1 | 4 | 14.94 | P | 14.24 | 0.590 | 0.490 | 75.2 | 6.41 | 5.72 | 6.35 |
| mix5 | nfL_depth_e | fr1 | 5 | 15.04 | P | 14.45 | 0.591 | 0.499 | 79.2 | 6.69 | 6.23 | 6.65 |
| mix5 | nfL_depth_e | fr1 | 6 | 15.80 | P | 15.18 | 0.602 | 0.474 | 69.2 | 6.51 | 5.87 | 6.43 |
| mix5 | nfL_depth_e | fr3 | 4 | 16.47 | P | 16.06 | 0.590 | 0.425 | 148.8 | 8.76 | 3.49 | 8.61 |
| mix5 | nfL_depth_e | fr3 | 5 | 16.19 | P | 15.78 | 0.579 | 0.450 | 161.6 | 9.61 | 3.49 | 9.36 |
| mix5 | nfL_depth_e | fr3 | 6 | 16.19 | P | 15.74 | 0.581 | 0.457 | 173.6 | 9.15 | 3.22 | 8.95 |
| mix5 | nfS_depth_e | fr1 | 4 | 16.42 | P | 15.71 | 0.603 | 0.332 | 60.4 | 5.24 | 3.13 | 5.16 |
| mix5 | nfS_depth_e | fr1 | 5 | 16.83 | P | 16.16 | 0.625 | 0.318 | 53.8 | 5.43 | 3.17 | 5.40 |
| mix5 | nfS_depth_e | fr1 | 6 | 17.37 | P | 16.59 | 0.641 | 0.301 | 55.6 | 5.57 | 3.36 | 5.46 |
| mix5 | nfS_depth_e | fr3 | 4 | 16.11 | P | 15.65 | 0.581 | 0.379 | 131.7 | 7.83 | 2.82 | 7.67 |
| mix5 | nfS_depth_e | fr3 | 5 | 16.33 | P | 15.87 | 0.584 | 0.372 | 130.9 | 8.29 | 2.82 | 8.02 |
| mix5 | nfS_depth_e | fr3 | 6 | 17.40 | P | 16.83 | 0.619 | 0.342 | 95.7 | 8.03 | 2.77 | 7.82 |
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
| mix5 | robust_plain | fr1 | 4 | 16.26 | N | 16.26 | 0.594 | 0.302 | 87.5 | 2.56 | 1.64 | 2.41 |
| mix5 | robust_plain | fr1 | 5 | 15.82 | N | 15.82 | 0.581 | 0.313 | 95.1 | 2.67 | 1.70 | 2.40 |
| mix5 | robust_plain | fr1 | 6 | 16.21 | N | 16.21 | 0.588 | 0.313 | 94.4 | 2.62 | 1.54 | 2.47 |
| mix5 | robust_plain | fr3 | 4 | 17.98 | N | 17.98 | 0.626 | 0.278 | 213.9 | 2.69 | 0.96 | 2.36 |
| mix5 | robust_plain | fr3 | 5 | 17.27 | N | 17.27 | 0.604 | 0.293 | 211.0 | 2.92 | 0.95 | 2.43 |
| mix5 | robust_plain | fr3 | 6 | 17.95 | N | 17.95 | 0.626 | 0.274 | 195.8 | 3.07 | 0.97 | 2.40 |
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
| yaw4 | nf_depth_e | fr1 | 4 | 15.70 | P | 15.14 | 0.575 | 0.271 | 61.4 | 2.36 | 1.20 | 1.23 |
| yaw4 | nf_depth_e | fr1 | 5 | 16.14 | P | 15.55 | 0.589 | 0.256 | 58.1 | 2.27 | 1.17 | 1.25 |
| yaw4 | nf_depth_e | fr1 | 6 | 16.27 | P | 15.67 | 0.590 | 0.249 | 56.8 | 2.23 | 1.16 | 1.24 |
| yaw4 | nf_depth_e | fr3 | 4 | 16.37 | P | 15.86 | 0.588 | 0.299 | 115.7 | 5.25 | 1.30 | 2.95 |
| yaw4 | nf_depth_e | fr3 | 5 | 16.61 | P | 16.06 | 0.594 | 0.293 | 113.3 | 5.23 | 1.29 | 2.88 |
| yaw4 | nf_depth_e | fr3 | 6 | 16.49 | P | 15.96 | 0.593 | 0.296 | 114.1 | 5.21 | 1.28 | 2.86 |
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
| yaw5 | nfL_depth_e | fr1 | 4 | 12.62 | P | 12.36 | 0.490 | 0.432 | 90.4 | 5.60 | 3.78 | 2.94 |
| yaw5 | nf_depth_e | fr1 | 4 | 12.62 | P | 12.33 | 0.494 | 0.437 | 94.9 | 5.14 | 3.61 | 2.13 |
| yaw5 | nf_depth_e | fr1 | 5 | 12.68 | P | 12.38 | 0.497 | 0.436 | 95.5 | 5.13 | 3.60 | 2.12 |
| yaw5 | nf_depth_e | fr1 | 6 | 12.61 | P | 12.33 | 0.493 | 0.437 | 93.7 | 5.03 | 3.59 | 2.10 |
| yaw5 | nf_depth_e | fr3 | 4 | 13.41 | P | 13.13 | 0.509 | 0.488 | 218.1 | 19.70 | 5.06 | 8.56 |
| yaw5 | nf_depth_e | fr3 | 5 | 13.46 | P | 13.17 | 0.511 | 0.483 | 214.1 | 19.65 | 5.05 | 8.60 |
| yaw5 | nf_depth_e | fr3 | 6 | 13.45 | P | 13.15 | 0.510 | 0.484 | 217.0 | 19.70 | 5.05 | 8.57 |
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
| dtr4 | nf_depth_e | fr1 | 4 | 16.82 | P | 16.14 | 0.617 | 0.240 | 52.4 | 2.49 | 0.80 | 1.12 |
| dtr4 | nf_depth_e | fr1 | 5 | 16.15 | P | 15.53 | 0.600 | 0.261 | 64.0 | 3.27 | 0.85 | 1.12 |
| dtr4 | nf_depth_e | fr1 | 6 | 15.22 | P | 14.68 | 0.568 | 0.289 | 76.9 | 4.02 | 0.81 | 1.22 |
| dtr4 | nf_depth_e | fr3 | 4 | 18.59 | P | 17.84 | 0.651 | 0.225 | 70.5 | 2.94 | 0.53 | 2.17 |
| dtr4 | nf_depth_e | fr3 | 5 | 15.16 | P | 14.74 | 0.550 | 0.352 | 141.0 | 4.44 | 0.53 | 2.01 |
| dtr4 | nf_depth_e | fr3 | 6 | 18.79 | P | 17.97 | 0.656 | 0.218 | 64.0 | 2.26 | 0.51 | 1.39 |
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
| dtr5 | nf_depth_e | fr1 | 4 | 11.69 | P | 11.46 | 0.471 | 0.481 | 93.2 | 7.27 | 0.94 | 2.65 |
| dtr5 | nf_depth_e | fr1 | 5 | 11.93 | P | 11.59 | 0.492 | 0.464 | 112.0 | 8.55 | 1.17 | 1.67 |
| dtr5 | nf_depth_e | fr1 | 6 | 12.07 | P | 11.66 | 0.488 | 0.463 | 161.4 | 10.35 | 0.86 | 1.68 |
| dtr5 | nf_depth_e | fr3 | 4 | 13.32 | P | 12.96 | 0.510 | 0.484 | 201.6 | 10.40 | 0.82 | 5.56 |
| dtr5 | nf_depth_e | fr3 | 5 | 12.26 | P | 12.06 | 0.479 | 0.569 | 309.6 | 13.68 | 0.84 | 4.41 |
| dtr5 | nf_depth_e | fr3 | 6 | 13.47 | P | 13.12 | 0.512 | 0.473 | 204.3 | 9.97 | 0.83 | 3.10 |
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
| exp5 | robust_plain | fr1 | 4 | 17.72 | N | 17.72 | 0.657 | 0.262 | 77.2 | 2.49 | 1.27 | 2.43 |
| exp5 | robust_plain | fr1 | 5 | 17.57 | N | 17.57 | 0.657 | 0.261 | 87.9 | 2.34 | 1.20 | 2.29 |
| exp5 | robust_plain | fr1 | 6 | 17.02 | N | 17.02 | 0.658 | 0.266 | 92.5 | 2.45 | 1.28 | 2.36 |
| exp5 | robust_plain | fr3 | 4 | 17.87 | N | 17.87 | 0.678 | 0.260 | 218.1 | 1.97 | 0.72 | 1.97 |
| exp5 | robust_plain | fr3 | 5 | 18.32 | N | 18.32 | 0.683 | 0.264 | 243.5 | 1.84 | 0.72 | 1.84 |
| exp5 | robust_plain | fr3 | 6 | 19.07 | N | 19.07 | 0.690 | 0.249 | 203.2 | 2.09 | 0.86 | 2.08 |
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
| mix5+exp5 | e1hqs | fr1 | 4 | 15.33 | P | 15.26 | 0.581 | 0.336 | 96.4 | 2.17 | 1.81 | 1.95 |
| mix5+exp5 | e1hqs | fr1 | 5 | 14.93 | P | 14.86 | 0.553 | 0.341 | 92.7 | 2.36 | 1.64 | 1.71 |
| mix5+exp5 | e1hqs | fr1 | 6 | 14.75 | P | 14.74 | 0.551 | 0.315 | 78.1 | 2.10 | 1.85 | 1.70 |
| mix5+exp5 | e1hqs | fr3 | 4 | 16.09 | P | 15.88 | 0.579 | 0.325 | 221.4 | 3.71 | 1.05 | 2.11 |
| mix5+exp5 | e1hqs | fr3 | 5 | 15.83 | P | 15.75 | 0.576 | 0.333 | 231.3 | 3.19 | 1.12 | 2.18 |
| mix5+exp5 | e1hqs | fr3 | 6 | 17.76 | P | 17.45 | 0.632 | 0.269 | 193.6 | 3.18 | 0.93 | 2.06 |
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
| mix5+blur6 | e1hqs | fr1 | 4 | 15.96 | P | 15.40 | 0.591 | 0.369 | 99.3 | 2.44 | 2.01 | 2.21 |
| mix5+blur6 | e1hqs | fr1 | 5 | 15.61 | P | 15.14 | 0.573 | 0.387 | 103.7 | 2.70 | 1.72 | 1.89 |
| mix5+blur6 | e1hqs | fr1 | 6 | 15.81 | P | 15.34 | 0.573 | 0.352 | 83.4 | 2.20 | 1.90 | 1.95 |
| mix5+blur6 | e1hqs | fr3 | 4 | 17.33 | P | 16.68 | 0.609 | 0.322 | 204.2 | 3.47 | 0.97 | 2.27 |
| mix5+blur6 | e1hqs | fr3 | 5 | 17.18 | P | 16.64 | 0.609 | 0.319 | 218.2 | 2.68 | 1.00 | 2.04 |
| mix5+blur6 | e1hqs | fr3 | 6 | 18.58 | P | 17.89 | 0.650 | 0.280 | 187.9 | 3.07 | 0.97 | 2.03 |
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
| rot5+trans3 | e1hqs | fr1 | 4 | 16.74 | P | 16.08 | 0.620 | 0.348 | 106.8 | 0.63 | 1.56 | 0.49 |
| rot5+trans3 | e1hqs | fr1 | 5 | 15.73 | P | 15.22 | 0.583 | 0.372 | 111.5 | 1.12 | 1.45 | 0.55 |
| rot5+trans3 | e1hqs | fr1 | 6 | 15.64 | P | 15.14 | 0.577 | 0.356 | 107.4 | 0.76 | 1.61 | 0.51 |
| rot5+trans3 | e1hqs | fr3 | 4 | 16.81 | P | 16.21 | 0.595 | 0.321 | 257.7 | 1.74 | 0.91 | 0.77 |
| rot5+trans3 | e1hqs | fr3 | 5 | 16.95 | P | 16.36 | 0.595 | 0.305 | 213.0 | 1.61 | 0.92 | 0.78 |
| rot5+trans3 | e1hqs | fr3 | 6 | 17.07 | P | 16.46 | 0.606 | 0.320 | 221.3 | 1.96 | 0.97 | 0.80 |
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
| rot3+trans5 | e1hqs | fr3 | 4 | 19.06 | P | 18.06 | 0.665 | 0.282 | 206.2 | 2.31 | 0.27 | 1.64 |
| rot3+trans5 | e1hqs | fr3 | 5 | 18.98 | P | 18.09 | 0.660 | 0.288 | 262.8 | 2.25 | 0.24 | 1.77 |
| rot3+trans5 | e1hqs | fr3 | 6 | 16.81 | P | 16.25 | 0.598 | 0.337 | 240.5 | 3.37 | 0.26 | 1.83 |
| rot3+trans5 | frozen | fr1 | 4 | 15.49 | P | 14.85 | 0.590 | 0.482 | 158.8 | 7.18 | 0.42 | 7.18 |
| rot3+trans5 | frozen | fr1 | 5 | 15.40 | P | 14.83 | 0.590 | 0.483 | 148.0 | 7.45 | 0.45 | 7.39 |
| rot3+trans5 | frozen | fr1 | 6 | 14.94 | P | 14.40 | 0.575 | 0.494 | 170.7 | 7.62 | 0.43 | 7.60 |
| rot3+trans5 | frozen | fr3 | 4 | 15.45 | P | 15.14 | 0.552 | 0.548 | 445.4 | 11.69 | 0.25 | 11.62 |
| rot3+trans5 | frozen | fr3 | 5 | 14.98 | P | 14.78 | 0.539 | 0.571 | 526.6 | 12.56 | 0.24 | 12.45 |
| rot3+trans5 | frozen | fr3 | 6 | 15.11 | P | 14.82 | 0.538 | 0.562 | 562.4 | 12.21 | 0.23 | 12.04 |
| rot3 | b3 | fr1 | 4 | 21.66 | P | 20.04 | 0.749 | 0.244 | 91.1 | 0.00 | 0.42 | 0.00 |
| rot3 | b3 | fr1 | 5 | 18.57 | P | 17.65 | 0.652 | 0.209 | 68.1 | 1.91 | 1.20 | 1.88 |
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
| rot3 | nf | fr1 | 4 | 16.67 | P | 16.02 | 0.607 | 0.239 | 86.6 | 2.06 | 0.80 | 1.14 |
| rot3 | nf | fr1 | 5 | 16.99 | P | 16.29 | 0.620 | 0.232 | 85.1 | 2.01 | 0.79 | 1.12 |
| rot3 | nf | fr1 | 6 | 16.18 | P | 15.58 | 0.594 | 0.254 | 88.5 | 2.15 | 0.81 | 1.12 |
| rot3 | nf | fr3 | 4 | 18.00 | P | 17.34 | 0.634 | 0.237 | 185.1 | 2.19 | 0.45 | 1.61 |
| rot3 | nf | fr3 | 5 | 18.47 | P | 17.67 | 0.647 | 0.229 | 181.3 | 2.34 | 0.43 | 1.81 |
| rot3 | nf | fr3 | 6 | 18.01 | P | 17.34 | 0.635 | 0.239 | 181.0 | 2.20 | 0.45 | 1.58 |
| rot3 | nf_depth | fr1 | 4 | 17.40 | P | 16.65 | 0.635 | 0.218 | 54.9 | 2.35 | 0.79 | 1.18 |
| rot3 | nf_depth | fr1 | 5 | 17.20 | P | 16.47 | 0.629 | 0.223 | 55.4 | 2.33 | 0.81 | 1.15 |
| rot3 | nf_depth | fr1 | 6 | 16.39 | P | 15.77 | 0.600 | 0.245 | 59.7 | 2.43 | 0.83 | 1.14 |
| rot3 | nf_depth | fr3 | 4 | 17.36 | P | 16.74 | 0.615 | 0.253 | 92.7 | 2.43 | 0.50 | 1.68 |
| rot3 | nf_depth | fr3 | 5 | 17.08 | P | 16.49 | 0.606 | 0.261 | 95.8 | 2.56 | 0.50 | 1.81 |
| rot3 | nf_depth | fr3 | 6 | 17.24 | P | 16.63 | 0.613 | 0.257 | 95.6 | 2.43 | 0.50 | 1.64 |
| rot3 | nf_depth_e | fr1 | 4 | 17.14 | P | 16.42 | 0.625 | 0.223 | 55.7 | 2.36 | 0.80 | 1.17 |
| rot3 | nf_depth_e | fr1 | 5 | 16.89 | P | 16.21 | 0.618 | 0.231 | 57.0 | 2.37 | 0.82 | 1.16 |
| rot3 | nf_depth_e | fr1 | 6 | 17.17 | P | 16.46 | 0.625 | 0.224 | 55.8 | 2.31 | 0.81 | 1.15 |
| rot3 | nf_depth_e | fr3 | 4 | 17.54 | P | 16.90 | 0.621 | 0.247 | 93.1 | 2.35 | 0.50 | 1.70 |
| rot3 | nf_depth_e | fr3 | 5 | 17.19 | P | 16.59 | 0.611 | 0.261 | 94.1 | 2.57 | 0.49 | 1.70 |
| rot3 | nf_depth_e | fr3 | 6 | 17.29 | P | 16.69 | 0.614 | 0.257 | 95.5 | 2.49 | 0.50 | 1.73 |
| rot3 | nf_e | fr1 | 4 | 16.66 | P | 16.00 | 0.607 | 0.239 | 85.2 | 2.05 | 0.80 | 1.15 |
| rot3 | nf_e | fr1 | 5 | 16.32 | P | 15.71 | 0.598 | 0.252 | 90.2 | 2.10 | 0.82 | 1.16 |
| rot3 | nf_e | fr1 | 6 | 16.61 | P | 15.97 | 0.605 | 0.240 | 86.6 | 2.03 | 0.80 | 1.16 |
| rot3 | nf_e | fr3 | 4 | 17.90 | P | 17.24 | 0.631 | 0.240 | 181.7 | 2.26 | 0.46 | 1.67 |
| rot3 | nf_e | fr3 | 5 | 17.88 | P | 17.23 | 0.630 | 0.242 | 185.0 | 2.34 | 0.46 | 1.72 |
| rot3 | nf_e | fr3 | 6 | 18.23 | P | 17.51 | 0.639 | 0.231 | 177.4 | 2.23 | 0.44 | 1.67 |
| rot4 | b3 | fr1 | 4 | 18.38 | P | 17.50 | 0.648 | 0.211 | 69.4 | 1.89 | 1.23 | 1.84 |
| rot4 | b3 | fr1 | 5 | 18.21 | P | 17.34 | 0.638 | 0.217 | 78.3 | 1.92 | 1.24 | 1.88 |
| rot4 | b3 | fr1 | 6 | 18.30 | P | 17.43 | 0.644 | 0.211 | 74.3 | 1.85 | 1.20 | 1.84 |
| rot4 | b3 | fr3 | 4 | 20.63 | P | 19.48 | 0.705 | 0.200 | 171.4 | 1.43 | 0.64 | 1.43 |
| rot4 | b3 | fr3 | 5 | 20.38 | P | 19.19 | 0.695 | 0.199 | 170.6 | 1.41 | 0.63 | 1.41 |
| rot4 | b3 | fr3 | 6 | 20.88 | P | 19.59 | 0.714 | 0.198 | 176.5 | 1.42 | 0.62 | 1.41 |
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
| rot4 | nf | fr1 | 4 | 16.33 | P | 15.68 | 0.599 | 0.251 | 92.1 | 2.46 | 0.82 | 1.27 |
| rot4 | nf | fr1 | 5 | 16.37 | P | 15.73 | 0.604 | 0.251 | 93.2 | 2.34 | 0.86 | 1.19 |
| rot4 | nf | fr1 | 6 | 16.91 | P | 16.21 | 0.619 | 0.234 | 87.8 | 2.18 | 0.83 | 1.16 |
| rot4 | nf | fr3 | 4 | 17.60 | P | 16.96 | 0.621 | 0.250 | 182.1 | 2.53 | 0.52 | 1.82 |
| rot4 | nf | fr3 | 5 | 18.09 | P | 17.37 | 0.632 | 0.236 | 188.1 | 2.55 | 0.48 | 2.10 |
| rot4 | nf | fr3 | 6 | 17.31 | P | 16.74 | 0.615 | 0.262 | 191.6 | 2.51 | 0.51 | 1.64 |
| rot4 | nf_depth | fr1 | 4 | 16.95 | P | 16.23 | 0.622 | 0.231 | 58.5 | 2.69 | 0.83 | 1.32 |
| rot4 | nf_depth | fr1 | 5 | 16.71 | P | 16.02 | 0.615 | 0.238 | 59.5 | 2.67 | 0.87 | 1.23 |
| rot4 | nf_depth | fr1 | 6 | 17.41 | P | 16.64 | 0.635 | 0.219 | 54.8 | 2.44 | 0.81 | 1.21 |
| rot4 | nf_depth | fr3 | 4 | 16.90 | P | 16.34 | 0.604 | 0.271 | 106.6 | 2.73 | 0.58 | 1.89 |
| rot4 | nf_depth | fr3 | 5 | 16.98 | P | 16.39 | 0.603 | 0.265 | 100.9 | 2.76 | 0.56 | 1.98 |
| rot4 | nf_depth | fr3 | 6 | 16.55 | P | 16.03 | 0.595 | 0.285 | 107.3 | 2.83 | 0.57 | 1.76 |
| rot4 | nf_depth_e | fr1 | 4 | 16.88 | P | 16.16 | 0.620 | 0.232 | 58.6 | 2.72 | 0.82 | 1.29 |
| rot4 | nf_depth_e | fr1 | 5 | 16.92 | P | 16.22 | 0.622 | 0.232 | 58.3 | 2.63 | 0.87 | 1.26 |
| rot4 | nf_depth_e | fr1 | 6 | 17.63 | P | 16.82 | 0.643 | 0.213 | 53.6 | 2.44 | 0.81 | 1.22 |
| rot4 | nf_depth_e | fr3 | 4 | 17.08 | P | 16.49 | 0.608 | 0.264 | 99.6 | 2.63 | 0.58 | 1.90 |
| rot4 | nf_depth_e | fr3 | 5 | 17.29 | P | 16.67 | 0.611 | 0.257 | 95.8 | 2.72 | 0.53 | 2.06 |
| rot4 | nf_depth_e | fr3 | 6 | 17.30 | P | 16.69 | 0.613 | 0.255 | 94.6 | 2.65 | 0.52 | 1.94 |
| rot4 | nf_e | fr1 | 4 | 16.07 | P | 15.46 | 0.591 | 0.259 | 94.2 | 2.47 | 0.83 | 1.28 |
| rot4 | nf_e | fr1 | 5 | 16.42 | P | 15.79 | 0.605 | 0.249 | 93.5 | 2.31 | 0.87 | 1.20 |
| rot4 | nf_e | fr1 | 6 | 16.78 | P | 16.09 | 0.615 | 0.238 | 88.7 | 2.21 | 0.84 | 1.17 |
| rot4 | nf_e | fr3 | 4 | 17.52 | P | 16.91 | 0.620 | 0.250 | 193.5 | 2.42 | 0.52 | 1.75 |
| rot4 | nf_e | fr3 | 5 | 17.86 | P | 17.20 | 0.628 | 0.243 | 194.6 | 2.51 | 0.48 | 1.91 |
| rot4 | nf_e | fr3 | 6 | 18.08 | P | 17.40 | 0.636 | 0.239 | 187.7 | 2.30 | 0.47 | 1.65 |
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
| trans3 | nf | fr1 | 4 | 16.92 | P | 16.22 | 0.616 | 0.232 | 84.9 | 2.01 | 0.78 | 1.14 |
| trans3 | nf | fr1 | 5 | 16.47 | P | 15.85 | 0.601 | 0.246 | 87.6 | 1.98 | 0.81 | 1.13 |
| trans3 | nf | fr1 | 6 | 16.29 | P | 15.67 | 0.595 | 0.250 | 89.2 | 2.06 | 0.81 | 1.13 |
| trans3 | nf | fr3 | 4 | 17.98 | P | 17.30 | 0.631 | 0.237 | 181.3 | 2.27 | 0.44 | 1.73 |
| trans3 | nf | fr3 | 5 | 17.77 | P | 17.11 | 0.626 | 0.242 | 184.2 | 2.38 | 0.45 | 1.68 |
| trans3 | nf | fr3 | 6 | 18.36 | P | 17.63 | 0.642 | 0.230 | 182.4 | 2.17 | 0.44 | 1.61 |
| trans3 | nf_depth | fr1 | 4 | 17.58 | P | 16.80 | 0.641 | 0.212 | 53.5 | 2.32 | 0.78 | 1.21 |
| trans3 | nf_depth | fr1 | 5 | 17.13 | P | 16.42 | 0.625 | 0.225 | 54.8 | 2.23 | 0.81 | 1.16 |
| trans3 | nf_depth | fr1 | 6 | 16.79 | P | 16.12 | 0.614 | 0.231 | 57.8 | 2.43 | 0.82 | 1.18 |
| trans3 | nf_depth | fr3 | 4 | 17.42 | P | 16.80 | 0.617 | 0.251 | 92.6 | 2.43 | 0.50 | 1.78 |
| trans3 | nf_depth | fr3 | 5 | 17.08 | P | 16.48 | 0.608 | 0.262 | 97.3 | 2.57 | 0.51 | 1.77 |
| trans3 | nf_depth | fr3 | 6 | 17.55 | P | 16.81 | 0.620 | 0.250 | 106.9 | 2.46 | 0.50 | 1.72 |
| trans3 | nf_depth_e | fr1 | 4 | 17.41 | P | 16.64 | 0.636 | 0.217 | 54.6 | 2.36 | 0.79 | 1.19 |
| trans3 | nf_depth_e | fr1 | 5 | 17.35 | P | 16.60 | 0.633 | 0.220 | 54.9 | 2.28 | 0.79 | 1.15 |
| trans3 | nf_depth_e | fr1 | 6 | 17.08 | P | 16.38 | 0.622 | 0.225 | 56.2 | 2.31 | 0.80 | 1.15 |
| trans3 | nf_depth_e | fr3 | 4 | 17.13 | P | 16.54 | 0.608 | 0.259 | 95.2 | 2.50 | 0.50 | 1.77 |
| trans3 | nf_depth_e | fr3 | 5 | 16.91 | P | 16.35 | 0.605 | 0.269 | 99.9 | 2.58 | 0.53 | 1.66 |
| trans3 | nf_depth_e | fr3 | 6 | 17.64 | P | 16.99 | 0.622 | 0.245 | 91.9 | 2.47 | 0.49 | 1.80 |
| trans3 | nf_e | fr1 | 4 | 16.83 | P | 16.14 | 0.614 | 0.235 | 85.7 | 2.05 | 0.78 | 1.14 |
| trans3 | nf_e | fr1 | 5 | 16.68 | P | 16.03 | 0.607 | 0.240 | 86.7 | 1.96 | 0.80 | 1.11 |
| trans3 | nf_e | fr1 | 6 | 16.32 | P | 15.69 | 0.597 | 0.250 | 88.8 | 2.13 | 0.80 | 1.11 |
| trans3 | nf_e | fr3 | 4 | 18.08 | P | 17.43 | 0.636 | 0.235 | 182.4 | 2.39 | 0.44 | 1.81 |
| trans3 | nf_e | fr3 | 5 | 17.81 | P | 17.16 | 0.627 | 0.242 | 182.0 | 2.28 | 0.45 | 1.60 |
| trans3 | nf_e | fr3 | 6 | 18.79 | P | 18.00 | 0.655 | 0.219 | 172.4 | 2.18 | 0.43 | 1.77 |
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
| trans4 | nf | fr1 | 4 | 16.67 | P | 16.00 | 0.609 | 0.238 | 87.2 | 2.15 | 0.80 | 1.16 |
| trans4 | nf | fr1 | 5 | 16.60 | P | 15.95 | 0.606 | 0.242 | 86.1 | 2.08 | 0.81 | 1.13 |
| trans4 | nf | fr1 | 6 | 16.26 | P | 15.65 | 0.593 | 0.252 | 89.4 | 2.20 | 0.80 | 1.17 |
| trans4 | nf | fr3 | 4 | 18.63 | P | 17.86 | 0.651 | 0.227 | 185.2 | 2.48 | 0.41 | 1.90 |
| trans4 | nf | fr3 | 5 | 18.13 | P | 17.42 | 0.635 | 0.237 | 180.5 | 2.62 | 0.46 | 1.92 |
| trans4 | nf | fr3 | 6 | 19.17 | P | 18.33 | 0.667 | 0.217 | 178.0 | 2.33 | 0.45 | 1.95 |
| trans4 | nf_depth | fr1 | 4 | 17.18 | P | 16.45 | 0.628 | 0.222 | 55.9 | 2.40 | 0.81 | 1.21 |
| trans4 | nf_depth | fr1 | 5 | 17.29 | P | 16.55 | 0.632 | 0.220 | 54.7 | 2.29 | 0.80 | 1.21 |
| trans4 | nf_depth | fr1 | 6 | 17.11 | P | 16.39 | 0.624 | 0.226 | 56.7 | 2.41 | 0.80 | 1.21 |
| trans4 | nf_depth | fr3 | 4 | 17.57 | P | 16.92 | 0.620 | 0.248 | 90.3 | 2.62 | 0.47 | 1.88 |
| trans4 | nf_depth | fr3 | 5 | 17.06 | P | 16.47 | 0.607 | 0.264 | 98.8 | 2.85 | 0.52 | 1.98 |
| trans4 | nf_depth | fr3 | 6 | 18.23 | P | 17.49 | 0.635 | 0.236 | 86.8 | 2.47 | 0.50 | 1.87 |
| trans4 | nf_depth_e | fr1 | 4 | 17.15 | P | 16.43 | 0.627 | 0.223 | 56.1 | 2.41 | 0.82 | 1.20 |
| trans4 | nf_depth_e | fr1 | 5 | 17.02 | P | 16.32 | 0.621 | 0.228 | 55.8 | 2.26 | 0.81 | 1.16 |
| trans4 | nf_depth_e | fr1 | 6 | 17.08 | P | 16.37 | 0.621 | 0.226 | 56.5 | 2.36 | 0.80 | 1.17 |
| trans4 | nf_depth_e | fr3 | 4 | 17.06 | P | 16.47 | 0.607 | 0.264 | 97.5 | 2.73 | 0.50 | 1.84 |
| trans4 | nf_depth_e | fr3 | 5 | 17.43 | P | 16.79 | 0.617 | 0.253 | 94.3 | 2.89 | 0.50 | 2.04 |
| trans4 | nf_depth_e | fr3 | 6 | 18.23 | P | 17.50 | 0.637 | 0.236 | 83.7 | 2.44 | 0.50 | 1.90 |
| trans4 | nf_e | fr1 | 4 | 16.27 | P | 15.67 | 0.594 | 0.251 | 90.0 | 2.19 | 0.83 | 1.14 |
| trans4 | nf_e | fr1 | 5 | 16.57 | P | 15.92 | 0.605 | 0.244 | 87.0 | 1.98 | 0.80 | 1.12 |
| trans4 | nf_e | fr1 | 6 | 16.37 | P | 15.75 | 0.597 | 0.248 | 87.2 | 2.12 | 0.80 | 1.15 |
| trans4 | nf_e | fr3 | 4 | 17.99 | P | 17.29 | 0.635 | 0.242 | 205.7 | 2.50 | 0.43 | 1.80 |
| trans4 | nf_e | fr3 | 5 | 18.27 | P | 17.66 | 0.642 | 0.237 | 207.2 | 2.63 | 0.46 | 2.03 |
| trans4 | nf_e | fr3 | 6 | 18.80 | P | 18.03 | 0.658 | 0.226 | 179.3 | 2.32 | 0.45 | 1.86 |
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
| mix3 | nf | fr1 | 4 | 16.86 | P | 16.18 | 0.612 | 0.233 | 84.3 | 2.02 | 0.78 | 1.15 |
| mix3 | nf | fr1 | 5 | 16.73 | P | 16.08 | 0.610 | 0.239 | 87.1 | 1.94 | 0.79 | 1.12 |
| mix3 | nf | fr1 | 6 | 16.59 | P | 15.95 | 0.602 | 0.241 | 86.5 | 2.00 | 0.80 | 1.13 |
| mix3 | nf | fr3 | 4 | 18.62 | P | 17.82 | 0.650 | 0.222 | 176.0 | 2.21 | 0.43 | 1.79 |
| mix3 | nf | fr3 | 5 | 18.55 | P | 17.72 | 0.648 | 0.225 | 178.2 | 2.24 | 0.43 | 1.81 |
| mix3 | nf | fr3 | 6 | 18.44 | P | 17.70 | 0.646 | 0.230 | 178.1 | 2.23 | 0.46 | 1.70 |
| mix3 | nf_depth | fr1 | 4 | 17.65 | P | 16.88 | 0.643 | 0.212 | 53.3 | 2.26 | 0.78 | 1.19 |
| mix3 | nf_depth | fr1 | 5 | 17.20 | P | 16.49 | 0.625 | 0.225 | 55.4 | 2.23 | 0.80 | 1.15 |
| mix3 | nf_depth | fr1 | 6 | 16.89 | P | 16.21 | 0.614 | 0.231 | 56.9 | 2.31 | 0.80 | 1.13 |
| mix3 | nf_depth | fr3 | 4 | 17.46 | P | 16.83 | 0.618 | 0.250 | 93.2 | 2.52 | 0.50 | 1.84 |
| mix3 | nf_depth | fr3 | 5 | 17.43 | P | 16.80 | 0.616 | 0.250 | 92.6 | 2.41 | 0.49 | 1.73 |
| mix3 | nf_depth | fr3 | 6 | 17.41 | P | 16.80 | 0.617 | 0.253 | 91.7 | 2.50 | 0.49 | 1.79 |
| mix3 | nf_depth_e | fr1 | 4 | 17.33 | P | 16.58 | 0.632 | 0.219 | 55.1 | 2.35 | 0.79 | 1.17 |
| mix3 | nf_depth_e | fr1 | 5 | 16.88 | P | 16.21 | 0.617 | 0.233 | 57.2 | 2.34 | 0.81 | 1.15 |
| mix3 | nf_depth_e | fr1 | 6 | 16.88 | P | 16.21 | 0.614 | 0.232 | 56.8 | 2.29 | 0.81 | 1.13 |
| mix3 | nf_depth_e | fr3 | 4 | 17.05 | P | 16.48 | 0.607 | 0.261 | 97.7 | 2.44 | 0.51 | 1.64 |
| mix3 | nf_depth_e | fr3 | 5 | 17.30 | P | 16.67 | 0.610 | 0.253 | 94.9 | 2.63 | 0.50 | 1.94 |
| mix3 | nf_depth_e | fr3 | 6 | 17.47 | P | 16.84 | 0.618 | 0.250 | 90.3 | 2.41 | 0.49 | 1.68 |
| mix3 | nf_e | fr1 | 4 | 16.79 | P | 16.12 | 0.612 | 0.236 | 85.6 | 2.03 | 0.78 | 1.15 |
| mix3 | nf_e | fr1 | 5 | 16.47 | P | 15.85 | 0.603 | 0.249 | 88.2 | 2.02 | 0.81 | 1.13 |
| mix3 | nf_e | fr1 | 6 | 16.76 | P | 16.10 | 0.608 | 0.237 | 85.1 | 1.96 | 0.79 | 1.11 |
| mix3 | nf_e | fr3 | 4 | 18.06 | P | 17.38 | 0.634 | 0.236 | 193.3 | 2.23 | 0.45 | 1.69 |
| mix3 | nf_e | fr3 | 5 | 18.65 | P | 17.89 | 0.651 | 0.223 | 184.3 | 2.38 | 0.43 | 1.89 |
| mix3 | nf_e | fr3 | 6 | 18.57 | P | 17.79 | 0.649 | 0.229 | 191.9 | 2.18 | 0.45 | 1.71 |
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
| mix4 | e1hqs | fr1 | 6 | 19.45 | P | 18.46 | 0.686 | 0.233 | 79.7 | 1.19 | 0.90 | 1.13 |
| mix4 | e1hqs | fr3 | 4 | 21.01 | P | 19.69 | 0.718 | 0.213 | 185.9 | 1.07 | 0.50 | 1.03 |
| mix4 | e1hqs | fr3 | 5 | 20.77 | P | 19.62 | 0.711 | 0.214 | 181.7 | 1.14 | 0.47 | 1.08 |
| mix4 | e1hqs | fr3 | 6 | 21.48 | P | 20.30 | 0.738 | 0.203 | 166.1 | 1.21 | 0.46 | 1.13 |
| mix4 | frozen | fr1 | 4 | 17.84 | P | 16.94 | 0.643 | 0.395 | 121.3 | 1.68 | 1.73 | 1.67 |
| mix4 | frozen | fr1 | 5 | 17.51 | P | 16.69 | 0.633 | 0.411 | 119.3 | 1.74 | 1.84 | 1.72 |
| mix4 | frozen | fr1 | 6 | 17.76 | P | 16.93 | 0.641 | 0.408 | 113.8 | 1.78 | 1.75 | 1.77 |
| mix4 | frozen | fr3 | 4 | 18.75 | P | 18.08 | 0.638 | 0.369 | 268.9 | 2.72 | 1.06 | 2.70 |
| mix4 | frozen | fr3 | 5 | 18.79 | P | 18.04 | 0.641 | 0.368 | 250.1 | 2.92 | 1.05 | 2.89 |
| mix4 | frozen | fr3 | 6 | 18.63 | P | 17.85 | 0.637 | 0.377 | 274.7 | 2.84 | 0.99 | 2.80 |
| mix4 | nf | fr1 | 4 | 16.34 | P | 15.69 | 0.598 | 0.252 | 93.5 | 2.49 | 0.84 | 1.32 |
| mix4 | nf | fr1 | 5 | 16.63 | P | 15.97 | 0.612 | 0.244 | 90.8 | 2.19 | 0.86 | 1.19 |
| mix4 | nf | fr1 | 6 | 16.20 | P | 15.57 | 0.596 | 0.258 | 93.6 | 2.42 | 0.86 | 1.22 |
| mix4 | nf | fr3 | 4 | 17.57 | P | 16.93 | 0.620 | 0.256 | 202.1 | 2.79 | 0.52 | 1.97 |
| mix4 | nf | fr3 | 5 | 17.93 | P | 17.25 | 0.630 | 0.241 | 188.2 | 2.98 | 0.52 | 2.31 |
| mix4 | nf | fr3 | 6 | 18.24 | P | 17.52 | 0.640 | 0.240 | 192.3 | 2.49 | 0.49 | 1.88 |
| mix4 | nf_depth | fr1 | 4 | 17.22 | P | 16.44 | 0.632 | 0.226 | 57.4 | 2.70 | 0.82 | 1.39 |
| mix4 | nf_depth | fr1 | 5 | 17.63 | P | 16.84 | 0.645 | 0.215 | 53.7 | 2.38 | 0.85 | 1.28 |
| mix4 | nf_depth | fr1 | 6 | 16.78 | P | 16.08 | 0.615 | 0.235 | 59.1 | 2.66 | 0.84 | 1.24 |
| mix4 | nf_depth | fr3 | 4 | 16.70 | P | 16.16 | 0.599 | 0.282 | 106.3 | 3.13 | 0.59 | 2.11 |
| mix4 | nf_depth | fr3 | 5 | 16.67 | P | 16.12 | 0.595 | 0.279 | 106.9 | 3.35 | 0.59 | 2.40 |
| mix4 | nf_depth | fr3 | 6 | 17.59 | P | 16.92 | 0.620 | 0.253 | 92.2 | 2.93 | 0.54 | 2.21 |
| mix4 | nf_depth_e | fr1 | 4 | 16.91 | P | 16.19 | 0.620 | 0.234 | 59.7 | 2.76 | 0.85 | 1.36 |
| mix4 | nf_depth_e | fr1 | 5 | 17.34 | P | 16.59 | 0.636 | 0.222 | 55.0 | 2.44 | 0.87 | 1.29 |
| mix4 | nf_depth_e | fr1 | 6 | 16.56 | P | 15.89 | 0.608 | 0.242 | 59.7 | 2.71 | 0.83 | 1.23 |
| mix4 | nf_depth_e | fr3 | 4 | 16.78 | P | 16.22 | 0.599 | 0.275 | 105.1 | 3.09 | 0.59 | 2.16 |
| mix4 | nf_depth_e | fr3 | 5 | 16.21 | P | 15.72 | 0.585 | 0.298 | 115.5 | 3.24 | 0.62 | 2.08 |
| mix4 | nf_depth_e | fr3 | 6 | 17.94 | P | 17.25 | 0.631 | 0.242 | 87.0 | 2.74 | 0.54 | 2.22 |
| mix4 | nf_e | fr1 | 4 | 16.08 | P | 15.46 | 0.589 | 0.259 | 93.4 | 2.53 | 0.85 | 1.33 |
| mix4 | nf_e | fr1 | 5 | 16.56 | P | 15.90 | 0.609 | 0.246 | 92.2 | 2.17 | 0.86 | 1.21 |
| mix4 | nf_e | fr1 | 6 | 16.00 | P | 15.40 | 0.591 | 0.266 | 93.9 | 2.43 | 0.85 | 1.21 |
| mix4 | nf_e | fr3 | 4 | 17.84 | P | 17.20 | 0.627 | 0.244 | 198.8 | 2.70 | 0.51 | 2.03 |
| mix4 | nf_e | fr3 | 5 | 16.89 | P | 16.38 | 0.603 | 0.273 | 205.1 | 3.04 | 0.56 | 2.10 |
| mix4 | nf_e | fr3 | 6 | 18.78 | P | 18.03 | 0.658 | 0.227 | 178.0 | 2.74 | 0.46 | 2.29 |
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
| yaw3 | nfL_depth_e | fr1 | 4 | 19.63 | P | 18.50 | 0.686 | 0.173 | 40.3 | 0.88 | 0.60 | 0.83 |
| yaw3 | nf_depth_e | fr1 | 4 | 16.92 | P | 16.24 | 0.616 | 0.229 | 56.0 | 2.25 | 0.84 | 1.16 |
| yaw3 | nf_depth_e | fr1 | 5 | 17.22 | P | 16.50 | 0.628 | 0.223 | 55.8 | 2.32 | 0.83 | 1.20 |
| yaw3 | nf_depth_e | fr1 | 6 | 17.04 | P | 16.33 | 0.620 | 0.225 | 55.4 | 2.27 | 0.84 | 1.17 |
| yaw3 | nf_depth_e | fr3 | 4 | 17.05 | P | 16.49 | 0.605 | 0.262 | 99.9 | 2.79 | 0.60 | 1.95 |
| yaw3 | nf_depth_e | fr3 | 5 | 17.54 | P | 16.89 | 0.617 | 0.249 | 92.5 | 2.74 | 0.58 | 2.01 |
| yaw3 | nf_depth_e | fr3 | 6 | 17.64 | P | 17.00 | 0.621 | 0.246 | 93.6 | 2.72 | 0.58 | 2.01 |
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
| dtr3 | nfL_depth_e | fr1 | 4 | 19.83 | P | 18.71 | 0.694 | 0.172 | 40.8 | 0.95 | 0.56 | 0.83 |
| dtr3 | nf_depth_e | fr1 | 4 | 17.23 | P | 16.52 | 0.629 | 0.223 | 54.9 | 2.22 | 0.84 | 1.10 |
| dtr3 | nf_depth_e | fr1 | 5 | 17.33 | P | 16.58 | 0.634 | 0.223 | 56.3 | 2.45 | 0.81 | 1.17 |
| dtr3 | nf_depth_e | fr1 | 6 | 16.85 | P | 16.16 | 0.618 | 0.232 | 59.0 | 2.65 | 0.79 | 1.17 |
| dtr3 | nf_depth_e | fr3 | 4 | 17.88 | P | 17.17 | 0.628 | 0.239 | 86.8 | 2.31 | 0.52 | 1.79 |
| dtr3 | nf_depth_e | fr3 | 5 | 16.63 | P | 16.09 | 0.592 | 0.277 | 104.4 | 2.83 | 0.51 | 1.81 |
| dtr3 | nf_depth_e | fr3 | 6 | 18.59 | P | 17.76 | 0.647 | 0.222 | 78.8 | 2.21 | 0.47 | 1.82 |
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
| show4 | b6 | fr1 | 4 | 16.01 | P | 15.55 | 0.591 | 0.327 | 86.1 | 2.20 | 0.82 | 1.48 |
| show4 | b6 | fr1 | 5 | 17.40 | P | 16.79 | 0.630 | 0.239 | 70.7 | 1.66 | 0.89 | 1.05 |
| show4 | b6 | fr1 | 6 | 18.68 | P | 17.86 | 0.674 | 0.212 | 71.2 | 1.32 | 0.87 | 1.03 |
| show4 | b6 | fr3 | 4 | 19.34 | P | 18.76 | 0.675 | 0.223 | 172.5 | 1.89 | 0.46 | 1.25 |
| show4 | b6 | fr3 | 5 | 18.90 | P | 18.48 | 0.665 | 0.223 | 172.6 | 1.64 | 0.43 | 1.22 |
| show4 | b6 | fr3 | 6 | 16.75 | P | 16.27 | 0.597 | 0.316 | 205.9 | 3.62 | 0.45 | 1.87 |
| show4 | frozen | fr1 | 4 | 16.08 | P | 15.57 | 0.608 | 0.437 | 115.5 | 2.57 | 1.73 | 1.99 |
| show4 | frozen | fr1 | 5 | 15.92 | P | 15.38 | 0.605 | 0.447 | 126.7 | 2.57 | 1.84 | 2.00 |
| show4 | frozen | fr1 | 6 | 17.01 | P | 16.30 | 0.628 | 0.422 | 128.6 | 2.66 | 1.75 | 1.98 |
| show4 | frozen | fr3 | 4 | 17.33 | P | 17.01 | 0.613 | 0.408 | 267.1 | 4.10 | 1.06 | 3.33 |
| show4 | frozen | fr3 | 5 | 16.97 | P | 16.63 | 0.609 | 0.424 | 312.2 | 4.33 | 1.05 | 3.38 |
| show4 | frozen | fr3 | 6 | 16.88 | P | 16.39 | 0.602 | 0.424 | 274.1 | 4.53 | 0.99 | 3.32 |
| mix3+exp3 | b6 | fr1 | 4 | 21.36 | P | 19.89 | 0.744 | 0.255 | 87.0 | 0.39 | 0.42 | 0.39 |
| mix4+exp4 | b6 | fr1 | 4 | 19.72 | P | 18.69 | 0.701 | 0.240 | 82.0 | 1.10 | 0.81 | 1.10 |
| mix3+blur3 | b6 | fr1 | 4 | 21.48 | P | 19.93 | 0.745 | 0.258 | 88.3 | 0.39 | 0.42 | 0.39 |
| mix4+blur4 | b6 | fr1 | 4 | 19.93 | P | 18.70 | 0.702 | 0.246 | 87.9 | 1.09 | 0.82 | 1.09 |
| yaw3+exp3 | b6 | fr1 | 4 | 21.64 | P | 20.14 | 0.757 | 0.196 | 79.2 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | b6 | fr1 | 4 | 18.72 | P | 17.85 | 0.657 | 0.221 | 76.8 | 1.26 | 0.74 | 0.26 |
| dsc3 | b6 | fr1 | 4 | 21.00 | P | 19.58 | 0.733 | 0.201 | 78.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | b6 | fr1 | 4 | 16.99 | P | 16.24 | 0.611 | 0.287 | 77.8 | 2.25 | 0.01 | 1.41 |
| dsc5 | b6 | fr1 | 4 | 12.42 | P | 12.10 | 0.491 | 0.489 | 143.3 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | b6 | fr1 | 4 | 20.66 | P | 19.27 | 0.722 | 0.260 | 88.1 | 0.63 | 0.42 | 0.50 |
| mix4+dsc4 | b6 | fr1 | 4 | 16.53 | P | 15.86 | 0.604 | 0.326 | 92.8 | 2.39 | 0.82 | 1.66 |
| mix5+dsc5 | b6 | fr1 | 4 | 14.47 | P | 14.06 | 0.533 | 0.330 | 81.9 | 3.14 | 1.56 | 1.56 |
| mix3+exp3 | b6 | fr1 | 5 | 21.22 | P | 19.79 | 0.738 | 0.262 | 87.1 | 0.41 | 0.45 | 0.40 |
| mix4+exp4 | b6 | fr1 | 5 | 19.25 | P | 18.35 | 0.681 | 0.260 | 82.2 | 1.04 | 0.80 | 1.01 |
| mix3+blur3 | b6 | fr1 | 5 | 21.36 | P | 19.80 | 0.740 | 0.265 | 86.7 | 0.41 | 0.45 | 0.40 |
| mix4+blur4 | b6 | fr1 | 5 | 19.49 | P | 18.38 | 0.684 | 0.268 | 87.8 | 1.02 | 0.81 | 0.99 |
| yaw3+exp3 | b6 | fr1 | 5 | 21.64 | P | 20.18 | 0.759 | 0.196 | 83.2 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | b6 | fr1 | 5 | 19.05 | P | 18.12 | 0.666 | 0.219 | 76.6 | 1.11 | 0.71 | 0.26 |
| dsc3 | b6 | fr1 | 5 | 21.07 | P | 19.66 | 0.736 | 0.200 | 75.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | b6 | fr1 | 5 | 17.04 | P | 16.29 | 0.614 | 0.286 | 82.7 | 2.25 | 0.01 | 1.41 |
| dsc5 | b6 | fr1 | 5 | 12.44 | P | 12.12 | 0.494 | 0.489 | 137.5 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | b6 | fr1 | 5 | 20.41 | P | 19.10 | 0.714 | 0.268 | 89.5 | 0.65 | 0.45 | 0.52 |
| mix4+dsc4 | b6 | fr1 | 5 | 16.17 | P | 15.58 | 0.592 | 0.338 | 84.1 | 2.42 | 0.82 | 1.66 |
| mix5+dsc5 | b6 | fr1 | 5 | 11.68 | P | 11.46 | 0.479 | 0.539 | 159.3 | 9.65 | 1.52 | 5.60 |
| mix3+exp3 | b6 | fr1 | 6 | 21.56 | P | 20.05 | 0.748 | 0.255 | 90.5 | 0.41 | 0.43 | 0.41 |
| mix4+exp4 | b6 | fr1 | 6 | 19.81 | P | 18.93 | 0.704 | 0.224 | 75.6 | 1.14 | 0.82 | 1.13 |
| mix3+blur3 | b6 | fr1 | 6 | 21.67 | P | 20.08 | 0.748 | 0.258 | 84.3 | 0.41 | 0.43 | 0.41 |
| mix4+blur4 | b6 | fr1 | 6 | 20.09 | P | 18.96 | 0.708 | 0.233 | 86.9 | 1.11 | 0.80 | 1.10 |
| yaw3+exp3 | b6 | fr1 | 6 | 21.57 | P | 20.11 | 0.758 | 0.197 | 80.9 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | b6 | fr1 | 6 | 18.48 | P | 17.71 | 0.653 | 0.224 | 72.6 | 1.20 | 0.77 | 0.28 |
| dsc3 | b6 | fr1 | 6 | 20.95 | P | 19.55 | 0.733 | 0.202 | 78.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | b6 | fr1 | 6 | 16.97 | P | 16.23 | 0.612 | 0.288 | 85.7 | 2.25 | 0.01 | 1.41 |
| dsc5 | b6 | fr1 | 6 | 12.44 | P | 12.12 | 0.492 | 0.490 | 137.8 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | b6 | fr1 | 6 | 20.66 | P | 19.37 | 0.721 | 0.263 | 82.3 | 0.67 | 0.43 | 0.52 |
| mix4+dsc4 | b6 | fr1 | 6 | 16.41 | P | 15.76 | 0.598 | 0.324 | 91.6 | 2.47 | 0.81 | 1.67 |
| mix5+dsc5 | b6 | fr1 | 6 | 11.71 | P | 11.50 | 0.477 | 0.527 | 141.6 | 9.87 | 1.43 | 5.67 |
| mix3+exp3 | b6 | fr3 | 4 | 22.33 | P | 20.90 | 0.758 | 0.228 | 183.7 | 0.63 | 0.25 | 0.63 |
| mix4+exp4 | b6 | fr3 | 4 | 20.65 | P | 19.65 | 0.714 | 0.215 | 178.3 | 1.08 | 0.50 | 1.04 |
| mix3+blur3 | b6 | fr3 | 4 | 22.41 | P | 20.85 | 0.759 | 0.232 | 180.7 | 0.63 | 0.25 | 0.63 |
| mix4+blur4 | b6 | fr3 | 4 | 21.01 | P | 19.67 | 0.716 | 0.222 | 169.5 | 1.07 | 0.49 | 1.04 |
| yaw3+exp3 | b6 | fr3 | 4 | 22.36 | P | 20.89 | 0.768 | 0.191 | 170.9 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | b6 | fr3 | 4 | 18.19 | P | 17.64 | 0.641 | 0.264 | 229.0 | 2.54 | 0.62 | 0.50 |
| dsc3 | b6 | fr3 | 4 | 21.79 | P | 20.49 | 0.746 | 0.197 | 187.3 | 0.81 | 0.01 | 0.54 |
| dsc4 | b6 | fr3 | 4 | 17.56 | P | 16.92 | 0.623 | 0.296 | 190.1 | 3.58 | 0.01 | 2.38 |
| dsc5 | b6 | fr3 | 4 | 13.33 | P | 13.03 | 0.503 | 0.517 | 335.7 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | b6 | fr3 | 4 | 21.46 | P | 20.29 | 0.731 | 0.237 | 188.2 | 1.02 | 0.25 | 0.84 |
| mix4+dsc4 | b6 | fr3 | 4 | 17.48 | P | 16.87 | 0.620 | 0.295 | 188.2 | 3.55 | 0.50 | 2.48 |
| mix5+dsc5 | b6 | fr3 | 4 | 18.04 | P | 17.37 | 0.628 | 0.231 | 184.6 | 1.86 | 0.77 | 1.65 |
| mix3+exp3 | b6 | fr3 | 5 | 22.35 | P | 20.83 | 0.759 | 0.228 | 180.8 | 0.68 | 0.24 | 0.67 |
| mix4+exp4 | b6 | fr3 | 5 | 20.48 | P | 19.72 | 0.708 | 0.214 | 181.3 | 1.10 | 0.45 | 1.02 |
| mix3+blur3 | b6 | fr3 | 5 | 22.46 | P | 20.85 | 0.759 | 0.234 | 201.7 | 0.68 | 0.24 | 0.67 |
| mix4+blur4 | b6 | fr3 | 5 | 20.95 | P | 19.75 | 0.716 | 0.221 | 175.2 | 1.11 | 0.44 | 1.04 |
| yaw3+exp3 | b6 | fr3 | 5 | 22.43 | P | 21.04 | 0.770 | 0.191 | 179.1 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | b6 | fr3 | 5 | 18.92 | P | 18.46 | 0.666 | 0.231 | 173.7 | 2.05 | 0.50 | 0.42 |
| dsc3 | b6 | fr3 | 5 | 21.43 | P | 20.15 | 0.742 | 0.207 | 262.6 | 0.81 | 0.01 | 0.54 |
| dsc4 | b6 | fr3 | 5 | 17.55 | P | 16.94 | 0.623 | 0.296 | 199.9 | 3.58 | 0.01 | 2.38 |
| dsc5 | b6 | fr3 | 5 | 13.32 | P | 13.03 | 0.503 | 0.517 | 336.1 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | b6 | fr3 | 5 | 21.18 | P | 20.00 | 0.729 | 0.249 | 237.8 | 1.01 | 0.24 | 0.85 |
| mix4+dsc4 | b6 | fr3 | 5 | 18.32 | P | 17.56 | 0.642 | 0.238 | 170.6 | 2.19 | 0.42 | 1.19 |
| mix5+dsc5 | b6 | fr3 | 5 | 16.09 | P | 15.56 | 0.570 | 0.312 | 200.2 | 3.24 | 0.80 | 1.68 |
| mix3+exp3 | b6 | fr3 | 6 | 22.35 | P | 20.93 | 0.758 | 0.232 | 197.6 | 0.66 | 0.23 | 0.65 |
| mix4+exp4 | b6 | fr3 | 6 | 21.26 | P | 20.23 | 0.735 | 0.205 | 177.0 | 1.19 | 0.46 | 1.11 |
| mix3+blur3 | b6 | fr3 | 6 | 22.48 | P | 20.89 | 0.761 | 0.232 | 190.4 | 0.66 | 0.23 | 0.65 |
| mix4+blur4 | b6 | fr3 | 6 | 21.49 | P | 20.23 | 0.737 | 0.211 | 201.4 | 1.23 | 0.44 | 1.14 |
| yaw3+exp3 | b6 | fr3 | 6 | 22.31 | P | 20.87 | 0.769 | 0.193 | 174.1 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | b6 | fr3 | 6 | 18.31 | P | 17.65 | 0.642 | 0.257 | 174.3 | 2.67 | 0.65 | 0.55 |
| dsc3 | b6 | fr3 | 6 | 21.84 | P | 20.55 | 0.748 | 0.196 | 184.9 | 0.81 | 0.01 | 0.54 |
| dsc4 | b6 | fr3 | 6 | 17.58 | P | 16.97 | 0.624 | 0.296 | 191.0 | 3.58 | 0.01 | 2.38 |
| dsc5 | b6 | fr3 | 6 | 13.31 | P | 13.02 | 0.502 | 0.518 | 357.4 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | b6 | fr3 | 6 | 21.62 | P | 20.32 | 0.736 | 0.237 | 205.8 | 1.04 | 0.23 | 0.85 |
| mix4+dsc4 | b6 | fr3 | 6 | 18.71 | P | 18.02 | 0.657 | 0.233 | 177.7 | 2.15 | 0.42 | 1.20 |
| mix5+dsc5 | b6 | fr3 | 6 | 17.30 | P | 16.79 | 0.613 | 0.255 | 183.8 | 3.69 | 0.77 | 1.83 |
| mix3+exp3 | e1h | fr1 | 4 | 21.36 | P | 19.89 | 0.744 | 0.255 | 87.0 | 0.39 | 0.42 | 0.39 |
| mix4+exp4 | e1h | fr1 | 4 | 19.72 | P | 18.69 | 0.701 | 0.240 | 82.0 | 1.10 | 0.81 | 1.10 |
| mix3+blur3 | e1h | fr1 | 4 | 21.48 | P | 19.93 | 0.745 | 0.258 | 88.3 | 0.39 | 0.42 | 0.39 |
| mix4+blur4 | e1h | fr1 | 4 | 19.93 | P | 18.70 | 0.702 | 0.246 | 87.9 | 1.09 | 0.82 | 1.09 |
| mix3+exp3 | e1h | fr1 | 5 | 21.22 | P | 19.79 | 0.738 | 0.262 | 87.1 | 0.41 | 0.45 | 0.40 |
| mix4+exp4 | e1h | fr1 | 5 | 19.25 | P | 18.35 | 0.681 | 0.260 | 82.2 | 1.04 | 0.80 | 1.01 |
| mix3+blur3 | e1h | fr1 | 5 | 21.36 | P | 19.80 | 0.740 | 0.265 | 86.7 | 0.41 | 0.45 | 0.40 |
| mix4+blur4 | e1h | fr1 | 5 | 19.49 | P | 18.38 | 0.684 | 0.268 | 87.8 | 1.02 | 0.81 | 0.99 |
| mix3+exp3 | e1h | fr1 | 6 | 21.56 | P | 20.05 | 0.748 | 0.255 | 90.5 | 0.41 | 0.43 | 0.41 |
| mix4+exp4 | e1h | fr1 | 6 | 19.81 | P | 18.93 | 0.704 | 0.224 | 75.6 | 1.14 | 0.82 | 1.13 |
| mix3+blur3 | e1h | fr1 | 6 | 21.67 | P | 20.08 | 0.748 | 0.258 | 84.3 | 0.41 | 0.43 | 0.41 |
| mix4+blur4 | e1h | fr1 | 6 | 20.09 | P | 18.96 | 0.708 | 0.233 | 86.9 | 1.11 | 0.80 | 1.10 |
| mix3+exp3 | e1h | fr3 | 4 | 22.33 | P | 20.90 | 0.758 | 0.228 | 183.7 | 0.63 | 0.25 | 0.63 |
| mix4+exp4 | e1h | fr3 | 4 | 20.65 | P | 19.65 | 0.714 | 0.215 | 178.3 | 1.08 | 0.50 | 1.04 |
| mix3+blur3 | e1h | fr3 | 4 | 22.41 | P | 20.85 | 0.759 | 0.232 | 180.7 | 0.63 | 0.25 | 0.63 |
| mix4+blur4 | e1h | fr3 | 4 | 21.01 | P | 19.67 | 0.716 | 0.222 | 169.5 | 1.07 | 0.49 | 1.04 |
| mix3+exp3 | e1h | fr3 | 5 | 22.35 | P | 20.83 | 0.759 | 0.228 | 180.8 | 0.68 | 0.24 | 0.67 |
| mix4+exp4 | e1h | fr3 | 5 | 20.48 | P | 19.72 | 0.708 | 0.214 | 181.3 | 1.10 | 0.45 | 1.02 |
| mix3+blur3 | e1h | fr3 | 5 | 22.46 | P | 20.85 | 0.759 | 0.234 | 201.7 | 0.68 | 0.24 | 0.67 |
| mix4+blur4 | e1h | fr3 | 5 | 20.95 | P | 19.75 | 0.716 | 0.221 | 175.2 | 1.11 | 0.44 | 1.04 |
| mix3+exp3 | e1h | fr3 | 6 | 22.35 | P | 20.93 | 0.758 | 0.232 | 197.6 | 0.66 | 0.23 | 0.65 |
| mix4+exp4 | e1h | fr3 | 6 | 21.26 | P | 20.23 | 0.735 | 0.205 | 177.0 | 1.19 | 0.46 | 1.11 |
| mix3+blur3 | e1h | fr3 | 6 | 22.48 | P | 20.89 | 0.761 | 0.232 | 190.4 | 0.66 | 0.23 | 0.65 |
| mix4+blur4 | e1h | fr3 | 6 | 21.49 | P | 20.23 | 0.737 | 0.211 | 201.4 | 1.23 | 0.44 | 1.14 |
| mix3+exp3 | frozen | fr1 | 4 | 21.36 | P | 19.89 | 0.744 | 0.255 | 87.0 | 0.39 | 0.42 | 0.39 |
| mix4+exp4 | frozen | fr1 | 4 | 17.74 | P | 16.97 | 0.641 | 0.394 | 123.9 | 1.68 | 1.73 | 1.67 |
| mix3+blur3 | frozen | fr1 | 4 | 21.48 | P | 19.93 | 0.745 | 0.258 | 88.3 | 0.39 | 0.42 | 0.39 |
| mix4+blur4 | frozen | fr1 | 4 | 17.91 | P | 17.01 | 0.646 | 0.399 | 121.4 | 1.68 | 1.73 | 1.67 |
| yaw3+exp3 | frozen | fr1 | 4 | 21.64 | P | 20.14 | 0.757 | 0.196 | 79.2 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | frozen | fr1 | 4 | 18.79 | P | 17.93 | 0.676 | 0.247 | 83.9 | 1.39 | 0.95 | 0.73 |
| dsc3 | frozen | fr1 | 4 | 21.00 | P | 19.58 | 0.733 | 0.201 | 78.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | frozen | fr1 | 4 | 16.99 | P | 16.24 | 0.611 | 0.287 | 77.8 | 2.25 | 0.01 | 1.41 |
| dsc5 | frozen | fr1 | 4 | 12.42 | P | 12.10 | 0.491 | 0.489 | 143.3 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | frozen | fr1 | 4 | 20.66 | P | 19.27 | 0.722 | 0.260 | 88.1 | 0.63 | 0.42 | 0.50 |
| mix4+dsc4 | frozen | fr1 | 4 | 16.35 | P | 15.68 | 0.614 | 0.425 | 115.9 | 2.77 | 1.73 | 2.17 |
| mix5+dsc5 | frozen | fr1 | 4 | 11.21 | P | 10.93 | 0.456 | 0.636 | 454.7 | 12.16 | 7.04 | 9.45 |
| mix3+exp3 | frozen | fr1 | 5 | 21.22 | P | 19.79 | 0.738 | 0.262 | 87.1 | 0.41 | 0.45 | 0.40 |
| mix4+exp4 | frozen | fr1 | 5 | 17.39 | P | 16.70 | 0.631 | 0.411 | 122.5 | 1.74 | 1.84 | 1.72 |
| mix3+blur3 | frozen | fr1 | 5 | 21.36 | P | 19.80 | 0.740 | 0.265 | 86.7 | 0.41 | 0.45 | 0.40 |
| mix4+blur4 | frozen | fr1 | 5 | 17.54 | P | 16.73 | 0.634 | 0.416 | 118.8 | 1.74 | 1.84 | 1.72 |
| yaw3+exp3 | frozen | fr1 | 5 | 21.64 | P | 20.18 | 0.759 | 0.196 | 83.2 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | frozen | fr1 | 5 | 18.79 | P | 17.97 | 0.678 | 0.246 | 89.1 | 1.39 | 0.95 | 0.73 |
| dsc3 | frozen | fr1 | 5 | 21.07 | P | 19.66 | 0.736 | 0.200 | 75.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | frozen | fr1 | 5 | 17.04 | P | 16.29 | 0.614 | 0.286 | 82.7 | 2.25 | 0.01 | 1.41 |
| dsc5 | frozen | fr1 | 5 | 12.44 | P | 12.12 | 0.494 | 0.489 | 137.5 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | frozen | fr1 | 5 | 20.41 | P | 19.10 | 0.714 | 0.268 | 89.5 | 0.65 | 0.45 | 0.52 |
| mix4+dsc4 | frozen | fr1 | 5 | 16.20 | P | 15.59 | 0.612 | 0.441 | 120.9 | 2.86 | 1.84 | 2.24 |
| mix5+dsc5 | frozen | fr1 | 5 | 11.18 | P | 10.76 | 0.453 | 0.646 | 543.0 | 12.54 | 7.50 | 9.77 |
| mix3+exp3 | frozen | fr1 | 6 | 21.56 | P | 20.05 | 0.748 | 0.255 | 90.5 | 0.41 | 0.43 | 0.41 |
| mix4+exp4 | frozen | fr1 | 6 | 17.58 | P | 16.92 | 0.639 | 0.406 | 115.3 | 1.78 | 1.75 | 1.77 |
| mix3+blur3 | frozen | fr1 | 6 | 21.67 | P | 20.08 | 0.748 | 0.258 | 84.3 | 0.41 | 0.43 | 0.41 |
| mix4+blur4 | frozen | fr1 | 6 | 17.83 | P | 17.00 | 0.643 | 0.411 | 112.9 | 1.78 | 1.75 | 1.77 |
| yaw3+exp3 | frozen | fr1 | 6 | 21.57 | P | 20.11 | 0.758 | 0.197 | 80.9 | 0.33 | 0.23 | 0.18 |
| yaw4+exp4 | frozen | fr1 | 6 | 18.52 | P | 17.83 | 0.674 | 0.248 | 88.9 | 1.39 | 0.95 | 0.73 |
| dsc3 | frozen | fr1 | 6 | 20.95 | P | 19.55 | 0.733 | 0.202 | 78.3 | 0.51 | 0.01 | 0.32 |
| dsc4 | frozen | fr1 | 6 | 16.97 | P | 16.23 | 0.612 | 0.288 | 85.7 | 2.25 | 0.01 | 1.41 |
| dsc5 | frozen | fr1 | 6 | 12.44 | P | 12.12 | 0.492 | 0.490 | 137.8 | 10.00 | 0.01 | 6.28 |
| mix3+dsc3 | frozen | fr1 | 6 | 20.66 | P | 19.37 | 0.721 | 0.263 | 82.3 | 0.67 | 0.43 | 0.52 |
| mix4+dsc4 | frozen | fr1 | 6 | 16.21 | P | 15.61 | 0.610 | 0.439 | 119.1 | 2.91 | 1.75 | 2.27 |
| mix5+dsc5 | frozen | fr1 | 6 | 11.35 | P | 11.00 | 0.463 | 0.639 | 489.5 | 12.76 | 7.13 | 9.88 |
| mix3+exp3 | frozen | fr3 | 4 | 22.33 | P | 20.90 | 0.758 | 0.228 | 183.7 | 0.63 | 0.25 | 0.63 |
| mix4+exp4 | frozen | fr3 | 4 | 18.61 | P | 18.03 | 0.640 | 0.367 | 258.9 | 2.72 | 1.06 | 2.70 |
| mix3+blur3 | frozen | fr3 | 4 | 22.41 | P | 20.85 | 0.759 | 0.232 | 180.7 | 0.63 | 0.25 | 0.63 |
| mix4+blur4 | frozen | fr3 | 4 | 18.78 | P | 17.92 | 0.641 | 0.373 | 261.3 | 2.72 | 1.06 | 2.70 |
| yaw3+exp3 | frozen | fr3 | 4 | 22.36 | P | 20.89 | 0.768 | 0.191 | 170.9 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | frozen | fr3 | 4 | 18.07 | P | 17.58 | 0.648 | 0.268 | 190.5 | 4.82 | 1.27 | 2.44 |
| dsc3 | frozen | fr3 | 4 | 21.79 | P | 20.49 | 0.746 | 0.197 | 187.3 | 0.81 | 0.01 | 0.54 |
| dsc4 | frozen | fr3 | 4 | 17.56 | P | 16.92 | 0.623 | 0.296 | 190.1 | 3.58 | 0.01 | 2.38 |
| dsc5 | frozen | fr3 | 4 | 13.33 | P | 13.03 | 0.503 | 0.517 | 335.7 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | frozen | fr3 | 4 | 21.46 | P | 20.29 | 0.731 | 0.237 | 188.2 | 1.02 | 0.25 | 0.84 |
| mix4+dsc4 | frozen | fr3 | 4 | 17.24 | P | 16.74 | 0.607 | 0.409 | 272.4 | 4.45 | 1.06 | 3.66 |
| mix5+dsc5 | frozen | fr3 | 4 | 12.60 | P | 12.40 | 0.474 | 0.670 | 871.2 | 19.52 | 4.52 | 15.94 |
| mix3+exp3 | frozen | fr3 | 5 | 22.35 | P | 20.83 | 0.759 | 0.228 | 180.8 | 0.68 | 0.24 | 0.67 |
| mix4+exp4 | frozen | fr3 | 5 | 18.56 | P | 18.08 | 0.639 | 0.371 | 256.8 | 2.92 | 1.05 | 2.89 |
| mix3+blur3 | frozen | fr3 | 5 | 22.46 | P | 20.85 | 0.759 | 0.234 | 201.7 | 0.68 | 0.24 | 0.67 |
| mix4+blur4 | frozen | fr3 | 5 | 18.80 | P | 18.08 | 0.642 | 0.376 | 254.0 | 2.92 | 1.05 | 2.89 |
| yaw3+exp3 | frozen | fr3 | 5 | 22.43 | P | 21.04 | 0.770 | 0.191 | 179.1 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | frozen | fr3 | 5 | 17.92 | P | 17.51 | 0.647 | 0.269 | 191.5 | 4.82 | 1.27 | 2.44 |
| dsc3 | frozen | fr3 | 5 | 21.43 | P | 20.15 | 0.742 | 0.207 | 262.6 | 0.81 | 0.01 | 0.54 |
| dsc4 | frozen | fr3 | 5 | 17.55 | P | 16.94 | 0.623 | 0.296 | 199.9 | 3.58 | 0.01 | 2.38 |
| dsc5 | frozen | fr3 | 5 | 13.32 | P | 13.03 | 0.503 | 0.517 | 336.1 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | frozen | fr3 | 5 | 21.18 | P | 20.00 | 0.729 | 0.249 | 237.8 | 1.01 | 0.24 | 0.85 |
| mix4+dsc4 | frozen | fr3 | 5 | 17.26 | P | 16.73 | 0.610 | 0.410 | 256.5 | 4.44 | 1.05 | 3.70 |
| mix5+dsc5 | frozen | fr3 | 5 | 12.75 | P | 12.52 | 0.474 | 0.688 | 928.3 | 19.45 | 4.47 | 16.12 |
| mix3+exp3 | frozen | fr3 | 6 | 22.35 | P | 20.93 | 0.758 | 0.232 | 197.6 | 0.66 | 0.23 | 0.65 |
| mix4+exp4 | frozen | fr3 | 6 | 18.53 | P | 17.95 | 0.636 | 0.375 | 279.5 | 2.84 | 0.99 | 2.80 |
| mix3+blur3 | frozen | fr3 | 6 | 22.48 | P | 20.89 | 0.761 | 0.232 | 190.4 | 0.66 | 0.23 | 0.65 |
| mix4+blur4 | frozen | fr3 | 6 | 18.63 | P | 17.99 | 0.638 | 0.383 | 291.5 | 2.84 | 0.99 | 2.80 |
| yaw3+exp3 | frozen | fr3 | 6 | 22.31 | P | 20.87 | 0.769 | 0.193 | 174.1 | 1.16 | 0.31 | 0.59 |
| yaw4+exp4 | frozen | fr3 | 6 | 18.20 | P | 17.58 | 0.651 | 0.265 | 185.0 | 4.82 | 1.27 | 2.44 |
| dsc3 | frozen | fr3 | 6 | 21.84 | P | 20.55 | 0.748 | 0.196 | 184.9 | 0.81 | 0.01 | 0.54 |
| dsc4 | frozen | fr3 | 6 | 17.58 | P | 16.97 | 0.624 | 0.296 | 191.0 | 3.58 | 0.01 | 2.38 |
| dsc5 | frozen | fr3 | 6 | 13.31 | P | 13.02 | 0.502 | 0.518 | 357.4 | 15.88 | 0.01 | 10.54 |
| mix3+dsc3 | frozen | fr3 | 6 | 21.62 | P | 20.32 | 0.736 | 0.237 | 205.8 | 1.04 | 0.23 | 0.85 |
| mix4+dsc4 | frozen | fr3 | 6 | 17.23 | P | 16.63 | 0.607 | 0.416 | 292.5 | 4.55 | 0.99 | 3.72 |
| mix5+dsc5 | frozen | fr3 | 6 | 12.96 | P | 12.75 | 0.469 | 0.673 | 872.9 | 19.92 | 4.22 | 16.20 |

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
| yaw4 | b6 | fr1 | 4 | 19.10 | 25.81 | 0.855 | 0.162 | 0.71 / 1.16 |
| yaw4 | b6 | fr1 | 5 | 18.83 | 25.43 | 0.853 | 0.164 | 0.64 / 1.19 |
| yaw4 | b6 | fr1 | 6 | 19.00 | 25.77 | 0.855 | 0.162 | 0.69 / 1.08 |
| yaw4 | b6 | fr3 | 4 | 19.32 | 25.96 | 0.855 | 0.170 | 0.58 / 2.18 |
| yaw4 | b6 | fr3 | 5 | 19.37 | 25.98 | 0.856 | 0.170 | 0.56 / 2.10 |
| yaw4 | b6 | fr3 | 6 | 19.35 | 25.98 | 0.857 | 0.169 | 0.55 / 2.12 |
| dtr4 | frozen | fr1 | 4 | 16.73 | 24.26 | 0.819 | 0.200 | 0.44 / 1.83 |
| dtr4 | frozen | fr1 | 5 | 16.66 | 23.99 | 0.816 | 0.202 | 0.47 / 1.95 |
| dtr4 | frozen | fr1 | 6 | 18.49 | 24.40 | 0.826 | 0.191 | 0.40 / 2.00 |
| dtr4 | frozen | fr3 | 4 | 17.27 | 23.93 | 0.806 | 0.210 | 0.31 / 2.84 |
| dtr4 | frozen | fr3 | 5 | 16.83 | 24.06 | 0.814 | 0.207 | 0.25 / 3.57 |
| dtr4 | frozen | fr3 | 6 | 17.44 | 24.18 | 0.814 | 0.209 | 0.28 / 3.23 |
| dtr4 | b6 | fr1 | 4 | 16.73 | 24.26 | 0.819 | 0.200 | 0.44 / 1.83 |
| dtr4 | b6 | fr1 | 5 | 18.29 | 25.12 | 0.837 | 0.181 | 0.44 / 1.42 |
| dtr4 | b6 | fr1 | 6 | 20.50 | 25.38 | 0.844 | 0.174 | 0.38 / 1.08 |
| dtr4 | b6 | fr3 | 4 | 19.26 | 25.36 | 0.841 | 0.180 | 0.25 / 1.50 |
| dtr4 | b6 | fr3 | 5 | 19.94 | 25.90 | 0.855 | 0.171 | 0.24 / 1.36 |
| dtr4 | b6 | fr3 | 6 | 19.03 | 25.60 | 0.849 | 0.175 | 0.26 / 2.12 |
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
| clean | nf_depth | fr1 | 4 | 17.00 | 27.30 | 0.884 | 0.128 | 0.63 / 2.31 |
| clean | nf_depth | fr1 | 5 | 17.12 | 27.26 | 0.884 | 0.129 | 0.60 / 2.21 |
| clean | nf_depth | fr1 | 6 | 16.95 | 27.35 | 0.885 | 0.127 | 0.61 / 2.28 |
| clean | nf_depth | fr3 | 4 | 17.08 | 27.12 | 0.884 | 0.154 | 0.50 / 2.37 |
| clean | nf_depth | fr3 | 5 | 17.19 | 27.14 | 0.884 | 0.154 | 0.49 / 2.32 |
| clean | nf_depth | fr3 | 6 | 17.72 | 27.08 | 0.884 | 0.155 | 0.46 / 2.19 |
| clean | nf_depth_e | fr1 | 4 | 17.55 | 27.32 | 0.885 | 0.128 | 0.61 / 2.19 |
| clean | nf_depth_e | fr1 | 5 | 16.97 | 27.25 | 0.884 | 0.129 | 0.64 / 2.29 |
| clean | nf_depth_e | fr1 | 6 | 17.39 | 27.31 | 0.885 | 0.127 | 0.59 / 2.16 |
| clean | nf_depth_e | fr3 | 4 | 16.84 | 27.11 | 0.884 | 0.154 | 0.53 / 2.40 |
| clean | nf_depth_e | fr3 | 5 | 17.34 | 27.13 | 0.884 | 0.154 | 0.50 / 2.34 |
| clean | nf_depth_e | fr3 | 6 | 17.21 | 27.09 | 0.884 | 0.154 | 0.47 / 2.28 |
| rot5 | nf | fr1 | 4 | 13.00 | 22.82 | 0.791 | 0.235 | 1.64 / 5.18 |
| rot5 | nf | fr1 | 5 | 13.25 | 22.47 | 0.787 | 0.245 | 1.71 / 5.30 |
| rot5 | nf | fr1 | 6 | 13.80 | 24.52 | 0.829 | 0.198 | 1.23 / 4.30 |
| rot5 | nf | fr3 | 4 | 16.49 | 23.94 | 0.818 | 0.219 | 1.04 / 4.29 |
| rot5 | nf | fr3 | 5 | 15.06 | 23.94 | 0.825 | 0.213 | 1.11 / 3.76 |
| rot5 | nf | fr3 | 6 | 16.16 | 24.94 | 0.843 | 0.193 | 0.81 / 4.03 |
| rot5 | nf_depth | fr1 | 4 | 14.22 | 25.61 | 0.859 | 0.167 | 1.28 / 5.20 |
| rot5 | nf_depth | fr1 | 5 | 14.66 | 25.77 | 0.858 | 0.169 | 1.10 / 5.09 |
| rot5 | nf_depth | fr1 | 6 | 15.05 | 25.90 | 0.859 | 0.166 | 0.79 / 4.45 |
| rot5 | nf_depth | fr3 | 4 | 15.61 | 26.25 | 0.867 | 0.171 | 0.94 / 5.31 |
| rot5 | nf_depth | fr3 | 5 | 15.00 | 26.41 | 0.870 | 0.169 | 0.99 / 5.36 |
| rot5 | nf_depth | fr3 | 6 | 15.54 | 26.47 | 0.871 | 0.167 | 0.73 / 4.92 |
| rot5 | nf_depth_e | fr1 | 4 | 14.24 | 25.65 | 0.859 | 0.167 | 1.29 / 5.20 |
| rot5 | nf_depth_e | fr1 | 5 | 14.67 | 25.81 | 0.858 | 0.169 | 1.12 / 5.10 |
| rot5 | nf_depth_e | fr1 | 6 | 15.35 | 25.95 | 0.859 | 0.166 | 0.80 / 4.32 |
| rot5 | nf_depth_e | fr3 | 4 | 15.48 | 26.27 | 0.867 | 0.171 | 0.93 / 5.38 |
| rot5 | nf_depth_e | fr3 | 5 | 15.46 | 26.49 | 0.871 | 0.168 | 0.94 / 5.25 |
| rot5 | nf_depth_e | fr3 | 6 | 15.74 | 26.48 | 0.871 | 0.167 | 0.74 / 4.91 |
| trans5 | nf | fr1 | 4 | 14.77 | 26.73 | 0.876 | 0.143 | 0.82 / 3.37 |
| trans5 | nf | fr1 | 5 | 15.47 | 26.87 | 0.877 | 0.143 | 0.84 / 2.51 |
| trans5 | nf | fr1 | 6 | 14.09 | 26.73 | 0.876 | 0.142 | 0.74 / 3.78 |
| trans5 | nf | fr3 | 4 | 16.07 | 25.68 | 0.860 | 0.175 | 0.64 / 5.11 |
| trans5 | nf | fr3 | 5 | 15.81 | 25.17 | 0.846 | 0.186 | 0.75 / 5.44 |
| trans5 | nf | fr3 | 6 | 16.00 | 25.47 | 0.849 | 0.186 | 0.61 / 4.98 |
| trans5 | nf_depth | fr1 | 4 | 15.54 | 26.95 | 0.880 | 0.138 | 0.76 / 3.67 |
| trans5 | nf_depth | fr1 | 5 | 16.35 | 27.03 | 0.880 | 0.138 | 0.70 / 2.72 |
| trans5 | nf_depth | fr1 | 6 | 14.65 | 27.00 | 0.880 | 0.137 | 0.75 / 3.97 |
| trans5 | nf_depth | fr3 | 4 | 15.77 | 26.75 | 0.878 | 0.161 | 0.77 / 5.67 |
| trans5 | nf_depth | fr3 | 5 | 15.61 | 26.80 | 0.878 | 0.161 | 0.75 / 5.72 |
| trans5 | nf_depth | fr3 | 6 | 16.94 | 26.76 | 0.877 | 0.161 | 0.76 / 4.85 |
| trans5 | nf_depth_e | fr1 | 4 | 15.63 | 26.96 | 0.880 | 0.138 | 0.79 / 3.61 |
| trans5 | nf_depth_e | fr1 | 5 | 15.80 | 27.03 | 0.880 | 0.139 | 0.78 / 2.74 |
| trans5 | nf_depth_e | fr1 | 6 | 15.05 | 26.97 | 0.880 | 0.137 | 0.76 / 3.97 |
| trans5 | nf_depth_e | fr3 | 4 | 15.74 | 26.74 | 0.877 | 0.161 | 0.74 / 5.63 |
| trans5 | nf_depth_e | fr3 | 5 | 15.45 | 26.78 | 0.878 | 0.161 | 0.80 / 5.78 |
| trans5 | nf_depth_e | fr3 | 6 | 16.82 | 26.73 | 0.876 | 0.163 | 0.72 / 4.70 |
| mix5 | nf | fr1 | 4 | 12.66 | 22.24 | 0.778 | 0.248 | 1.60 / 5.06 |
| mix5 | nf | fr1 | 5 | 12.98 | 21.58 | 0.760 | 0.269 | 1.79 / 5.18 |
| mix5 | nf | fr1 | 6 | 13.45 | 23.81 | 0.813 | 0.217 | 1.31 / 5.51 |
| mix5 | nf | fr3 | 4 | 14.24 | 22.30 | 0.772 | 0.265 | 1.40 / 5.66 |
| mix5 | nf | fr3 | 5 | 13.33 | 21.27 | 0.756 | 0.301 | 1.60 / 6.62 |
| mix5 | nf | fr3 | 6 | 14.40 | 21.85 | 0.760 | 0.287 | 1.12 / 6.33 |
| mix5 | nf_depth | fr1 | 4 | 13.67 | 25.36 | 0.852 | 0.176 | 1.21 / 5.99 |
| mix5 | nf_depth | fr1 | 5 | 14.65 | 25.43 | 0.850 | 0.179 | 1.26 / 4.95 |
| mix5 | nf_depth | fr1 | 6 | 13.99 | 25.44 | 0.850 | 0.177 | 0.99 / 5.97 |
| mix5 | nf_depth | fr3 | 4 | 14.60 | 25.80 | 0.858 | 0.180 | 1.19 / 7.19 |
| mix5 | nf_depth | fr3 | 5 | 14.42 | 25.83 | 0.858 | 0.180 | 1.08 / 8.07 |
| mix5 | nf_depth | fr3 | 6 | 15.94 | 26.10 | 0.861 | 0.177 | 1.02 / 6.58 |
| mix5 | nf_depth_e | fr1 | 4 | 13.94 | 25.37 | 0.852 | 0.177 | 1.20 / 5.68 |
| mix5 | nf_depth_e | fr1 | 5 | 14.61 | 25.55 | 0.852 | 0.176 | 1.19 / 4.90 |
| mix5 | nf_depth_e | fr1 | 6 | 14.14 | 25.48 | 0.851 | 0.175 | 0.99 / 5.88 |
| mix5 | nf_depth_e | fr3 | 4 | 14.70 | 25.73 | 0.857 | 0.182 | 1.20 / 7.18 |
| mix5 | nf_depth_e | fr3 | 5 | 14.91 | 25.96 | 0.861 | 0.177 | 1.05 / 8.02 |
| mix5 | nf_depth_e | fr3 | 6 | 16.12 | 26.03 | 0.860 | 0.178 | 0.96 / 6.42 |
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
| yaw4 | ext | +4.94 / +1.93 | +1.59 / -0.86 | 6 |
| dtr4 | ext | +5.29 / +1.01 | +0.36 / -1.39 | 6 |
| clean | nf | +5.96 / +5.51 | -2.25 / -1.33 | 6 |
| clean | nf_depth | +5.58 / +6.39 | -2.25 / -1.41 | 6 |
| clean | nf_depth_e | +5.17 / +6.41 | -2.23 / -1.40 | 6 |
| rot5 | nf | +3.27 / +3.53 | -0.56 / +0.76 | 6 |
| rot5 | nf_depth | +1.85 / +4.14 | -3.35 / -1.62 | 6 |
| rot5 | nf_depth_e | +1.85 / +3.83 | -3.39 / -1.70 | 6 |
| trans5 | nf | +3.85 / +3.20 | -4.67 / -1.69 | 6 |
| trans5 | nf_depth | +3.12 / +3.39 | -4.89 / -2.98 | 6 |
| trans5 | nf_depth_e | +2.89 / +3.55 | -4.90 / -2.95 | 6 |
| mix5 | nf | +3.25 / +3.86 | +1.43 / +2.95 | 6 |
| mix5 | nf_depth | +2.23 / +2.77 | -0.97 / -0.91 | 6 |
| mix5 | nf_depth_e | +2.08 / +2.28 | -0.97 / -1.03 | 6 |
| yaw4 | e1h | -3.26 / -3.29 | +0.73 / +0.29 | 6 |
| dtr4 | e1h | +0.00 / +1.99 | +0.47 / +1.43 | 6 |
| clean | frozen | +0.00 / +0.00 | +0.00 / +0.00 | 6 |
| rot5 | frozen | +3.69 / +4.64 | +7.82 / +8.39 | 6 |
| trans5 | frozen | +3.23 / +4.16 | +5.59 / +7.02 | 6 |
| mix5 | frozen | +4.44 / +4.35 | +10.09 / +9.07 | 6 |
| yaw4 | frozen | +0.16 / +1.12 | +1.25 / +0.90 | 6 |
| dtr4 | frozen | +1.63 / +1.99 | +0.97 / +1.43 | 6 |

## Wall time per stage (median, s; Intel Core Ultra 9 275HX, RTX 5070 Ti Laptop; CPU stages often ran in parallel with training)

| stage | median s | n |
|---|---|---|
| P (metering + GP, val render) | 4.7 | 958 |
| TTO (all val views, 300 steps) | 161.7 | 185 |
| back end (b3) | 0.0 | 56 |
| back end (b3s) | 0.0 | 32 |
| back end (b6) | 306.5 | 138 |
| back end (e1) | 178.4 | 32 |
| back end (e1h) | 255.8 | 258 |
| back end (e1hqs) | 265.0 | 120 |
| back end (e1q) | 226.4 | 36 |
| back end (e1qs) | 467.7 | 82 |
| back end (e1s) | 208.0 | 140 |
| back end (e1t) | 172.4 | 36 |
| external ORB-SLAM3 run (fr1) | 27.4 | 3 |
| external ORB-SLAM3 run (fr3) | 111.6 | 3 |
| gap edges (matching + RANSAC) | 37.2 | 930 |
| loop match cache build | 58.3 | 34 |
| match cache build | 12.2 | 34 |
| solve total (b3) | 31.2 | 56 |
| solve total (b3s) | 141.4 | 32 |
| solve total (b6) | 357.2 | 138 |
| solve total (e1) | 223.6 | 32 |
| solve total (e1h) | 306.7 | 258 |
| solve total (e1hqs) | 317.4 | 120 |
| solve total (e1q) | 270.0 | 36 |
| solve total (e1qs) | 559.6 | 82 |
| solve total (e1s) | 272.2 | 140 |
| solve total (e1t) | 225.3 | 36 |
| solve total (ext) | 16.3 | 36 |
| solve total (robust) | 35.2 | 36 |
| training (b3) | 509.5 | 13 |
| training (b3_plain) | 408.4 | 14 |
| training (b3s_plain) | 492.4 | 12 |
| training (b6) | 460.3 | 83 |
| training (e1_plain) | 931.7 | 25 |
| training (e1h) | 442.3 | 78 |
| training (e1hqs) | 480.7 | 37 |
| training (e1q_plain) | 476.8 | 6 |
| training (e1s) | 445.3 | 42 |
| training (e1s_plain) | 413.6 | 10 |
| training (e1t_plain) | 484.8 | 4 |
| training (ext) | 491.9 | 36 |
| training (frozen) | 496.8 | 274 |
| training (frozen_depth) | 499.4 | 24 |
| training (nf) | 588.4 | 60 |
| training (nfD_depth_e) | 687.0 | 24 |
| training (nfL_depth_e) | 738.3 | 27 |
| training (nfS_depth_e) | 696.1 | 24 |
| training (nf_depth) | 619.5 | 60 |
| training (nf_depth_e) | 754.0 | 96 |
| training (nf_e) | 635.5 | 60 |
| training (plain) | 407.1 | 78 |
| training (robust) | 459.5 | 24 |
| training (robust_plain) | 411.4 | 36 |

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
