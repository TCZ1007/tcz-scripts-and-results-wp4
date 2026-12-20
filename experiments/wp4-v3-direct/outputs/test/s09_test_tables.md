# s09 test tables (test，只报告；判定以验证集为准)

Generated 2026-12-17T20:49:16+0100 by `scripts/s09_summary.py` from the s09 test tables (copies of the val table scripts with only the split changed) and the val tables (read only); sources with sha256 in `s09_test_tables.json`. Test scored once (DECISIONS S4) after the lock outputs/test/test_lock.json; nothing chosen or changed after test. Experiment 1: historical models, poses read back through the old (clean-derived) norm.json metric conversion, GT not used to estimate U/T/R/S; their test scores were already seen in v2, so the exp-1 test rows are a re-evaluation, not blind (E9). Public TUM test views are reused (:390). Neutral exposure (E8).

Full test tables: `s09_exp1_tables.md`, `s09_s06_tables.md`, `s09_s07_tables.md`, `s09_s07b_tables.md` (same layout as the val tables).

## 1. Val vs test: every comparison 成立 on val

Consistent = both test scene medians have the val sign. Centre RMSE (training cameras) does not depend on the split: its test value equals val by construction.

| Experiment | Comparison | Condition | Metric | Val verdict | Val medians fr1 / fr3 | Test medians fr1 / fr3 | Test verdict (report only) | Consistent |
|---|---|---|---|---|---|---|---|---|
| s06 | robust-nf | Clean | psnr | 成立 (minuend better) | +1.476 / +1.926 | +0.842 / +2.310 | 成立 (minuend better) | yes |
| s06 | robust-nf | Rotation L5 | psnr | 成立 (minuend better) | +3.528 / +2.437 | +3.383 / +3.025 | 成立 (minuend better) | yes |
| s06 | robust-nf | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -3.723 / -3.508 | -3.723 / -3.508 | 成立 (minuend better) | yes |
| s06 | robust-nf | Translation L5 | psnr | 成立 (minuend better) | +2.255 / +2.100 | +1.702 / +2.295 | 成立 (minuend better) | yes |
| s06 | robust-nf | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -0.667 / -2.938 | -0.667 / -2.938 | 成立 (minuend better) | yes |
| s06 | robust-nf | Mixed | psnr | 成立 (minuend better) | +2.167 / +2.362 | +1.588 / +2.796 | 成立 (minuend better) | yes |
| s06 | robust-frozen | Clean | psnr | 成立 (minuend worse) | -3.142 / -2.588 | -3.376 / -2.148 | 成立 (minuend worse) | yes |
| s06 | robust-frozen | Clean | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +2.412 / +1.826 | +2.412 / +1.826 | 成立 (minuend worse) | yes |
| s06 | robust-frozen | Rotation L5 | psnr | 成立 (minuend better) | +3.570 / +4.053 | +3.627 / +4.411 | 成立 (minuend better) | yes |
| s06 | robust-frozen | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +2.476 / +1.882 | +2.476 / +1.882 | 成立 (minuend worse) | yes |
| s06 | robust-frozen | Translation L5 | psnr | 成立 (minuend better) | +2.317 / +2.968 | +1.957 / +3.419 | 成立 (minuend better) | yes |
| s06 | robust-frozen | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -4.844 / -9.711 | -4.844 / -9.711 | 成立 (minuend better) | yes |
| s06 | robust-frozen | Mixed | psnr | 成立 (minuend better) | +0.899 / +1.865 | +0.828 / +2.436 | 成立 (minuend better) | yes |
| s06 | robust-frozen | Mixed | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -0.531 / -1.077 | -0.531 / -1.077 | 成立 (minuend better) | yes |
| s06 | nf-frozen | Clean | psnr | 成立 (minuend worse) | -4.626 / -4.447 | -4.250 / -4.458 | 成立 (minuend worse) | yes |
| s06 | nf-frozen | Clean | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +2.039 / +2.329 | +2.039 / +2.329 | 成立 (minuend worse) | yes |
| s06 | nf-frozen | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +6.193 / +5.390 | +6.193 / +5.390 | 成立 (minuend worse) | yes |
| s06 | nf-frozen | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -4.361 / -6.773 | -4.361 / -6.773 | 成立 (minuend better) | yes |
| s07 | cl-cf | Clean | psnr | 成立 (minuend better) | +0.409 / +0.526 | +0.368 / +0.724 | 成立 (minuend better) | yes |
| s07 | cl-cf | Rotation L5 | psnr | 成立 (minuend better) | +0.409 / +0.335 | +0.328 / +0.201 | 方向一致但在噪声内 (minuend better) | yes |
| s07 | cl-(cf∘S) | Clean | centre_1on_cm (split-indep.) | 成立 (minuend better) | -1.230 / -0.302 | -1.230 / -0.302 | 成立 (minuend better) | yes |
| s07 | cl-(cf∘S) | Clean | centre_all_cm (split-indep.) | 成立 (minuend better) | -1.227 / -0.301 | -1.227 / -0.301 | 成立 (minuend better) | yes |
| s07 | cl-(cf∘S) | Rotation L5 | centre_1on_cm (split-indep.) | 成立 (minuend better) | -3.925 / -0.308 | -3.925 / -0.308 | 成立 (minuend better) | yes |
| s07 | cl-(cf∘S) | Rotation L5 | centre_all_cm (split-indep.) | 成立 (minuend better) | -3.916 / -0.307 | -3.916 / -0.307 | 成立 (minuend better) | yes |
| s07b | NF∘T − Robust | Clean | psnr | 成立 (minuend better) | +0.762 / +0.455 | +0.779 / +0.116 | 方向一致但在噪声内 (minuend better) | yes |
| s07b | NF∘T − Robust | Rotation L5 | psnr | 成立 (minuend worse) | -2.490 / -1.527 | -2.293 / -2.004 | 成立 (minuend worse) | yes |
| s07b | NF∘T − Robust | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +2.793 / +2.905 | +2.793 / +2.905 | 成立 (minuend worse) | yes |
| s07b | NF∘R − Robust | Clean | psnr | 成立 (minuend better) | +0.897 / +0.616 | +0.845 / +0.242 | 方向一致但在噪声内 (minuend better) | yes |
| s07b | NF∘R − Robust | Rotation L5 | psnr | 成立 (minuend worse) | -2.413 / -1.507 | -2.424 / -1.971 | 成立 (minuend worse) | yes |
| s07b | NF∘R − Robust | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +2.782 / +2.822 | +2.782 / +2.822 | 成立 (minuend worse) | yes |
| s07b | NF∘R − NF | Clean | psnr | 成立 (minuend better) | +2.422 / +2.488 | +1.760 / +2.535 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Clean | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -0.918 / -0.664 | -0.918 / -0.664 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Rotation L5 | psnr | 成立 (minuend better) | +1.115 / +0.930 | +0.963 / +1.054 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.203 / -0.709 | -1.203 / -0.709 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.240 / -1.273 | -1.240 / -1.273 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Mixed | psnr | 成立 (minuend better) | +2.983 / +2.609 | +2.282 / +2.719 | 成立 (minuend better) | yes |
| s07b | NF∘R − NF | Mixed | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.153 / -1.012 | -1.153 / -1.012 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Clean | psnr | 成立 (minuend better) | +2.261 / +2.384 | +1.659 / +2.440 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Clean | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -0.877 / -0.634 | -0.877 / -0.634 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Rotation L5 | psnr | 成立 (minuend better) | +1.039 / +0.910 | +1.090 / +1.021 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.104 / -0.665 | -1.104 / -0.665 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Translation L5 | psnr | 成立 (minuend better) | +2.809 / +1.236 | +2.455 / +1.345 | 不稳定 (fr1 成立, fr3 不稳定) | yes |
| s07b | NF∘T − NF | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.165 / -1.161 | -1.165 / -1.161 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Mixed | psnr | 成立 (minuend better) | +2.736 / +2.403 | +2.177 / +2.452 | 成立 (minuend better) | yes |
| s07b | NF∘T − NF | Mixed | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -1.116 / -0.878 | -1.116 / -0.878 | 成立 (minuend better) | yes |
| s07b | NF∘R − Frozen | Clean | psnr | 成立 (minuend worse) | -2.231 / -1.959 | -2.496 / -1.923 | 成立 (minuend worse) | yes |
| s07b | NF∘R − Frozen | Clean | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +1.132 / +1.653 | +1.132 / +1.653 | 成立 (minuend worse) | yes |
| s07b | NF∘R − Frozen | Rotation L5 | psnr | 成立 (minuend better) | +1.157 / +2.308 | +1.203 / +2.610 | 成立 (minuend better) | yes |
| s07b | NF∘R − Frozen | Rotation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend worse) | +5.251 / +4.704 | +5.251 / +4.704 | 成立 (minuend worse) | yes |
| s07b | NF∘R − Frozen | Translation L5 | psnr | 成立 (minuend better) | +2.972 / +1.851 | +2.661 / +2.405 | 成立 (minuend better) | yes |
| s07b | NF∘R − Frozen | Translation L5 | centre_rmse_cm (split-indep.) | 成立 (minuend better) | -5.601 / -7.605 | -5.601 / -7.605 | 成立 (minuend better) | yes |
| s07b | NF∘R − Frozen | Mixed | psnr | 成立 (minuend better) | +2.071 / +1.958 | +1.605 / +2.330 | 成立 (minuend better) | yes |

52 of 52 rows consistent; image metric (PSNR) rows: 26 of 26.

## 2. Main experiment 3a (s06), PSNR (U): test verdict words (test，只报告；判定以验证集为准)

| Comparison | Condition | Val medians fr1 / fr3 (dB) | Val verdict | Test pairs fr1 (k3,k4,k5) | Test pairs fr3 | Test medians fr1 / fr3 (dB) | Test verdict |
|---|---|---|---|---|---|---|---|
| robust-nf | Clean | +1.476 / +1.926 | 成立 (minuend better) | +0.787, +0.915, +0.842 | +2.213, +2.324, +2.310 | +0.842 / +2.310 | 成立 (minuend better) |
| robust-nf | Rotation L5 | +3.528 / +2.437 | 成立 (minuend better) | +4.425, +3.383, +2.701 | +1.563, +3.025, +3.818 | +3.383 / +3.025 | 成立 (minuend better) |
| robust-nf | Translation L5 | +2.255 / +2.100 | 成立 (minuend better) | +1.702, +2.580, +1.033 | +1.856, +2.496, +2.295 | +1.702 / +2.295 | 成立 (minuend better) |
| robust-nf | Mixed | +2.167 / +2.362 | 成立 (minuend better) | +1.588, +1.782, +0.706 | +1.877, +2.880, +2.796 | +1.588 / +2.796 | 成立 (minuend better) |
| robust-frozen | Clean | -3.142 / -2.588 | 成立 (minuend worse) | -3.376, -3.336, -3.415 | -2.378, -2.032, -2.148 | -3.376 / -2.148 | 成立 (minuend worse) |
| robust-frozen | Rotation L5 | +3.570 / +4.053 | 成立 (minuend better) | +3.995, +3.627, +3.022 | +4.411, +4.581, +4.394 | +3.627 / +4.411 | 成立 (minuend better) |
| robust-frozen | Translation L5 | +2.317 / +2.968 | 成立 (minuend better) | +1.957, +2.276, +1.506 | +4.010, +3.415, +3.419 | +1.957 / +3.419 | 成立 (minuend better) |
| robust-frozen | Mixed | +0.899 / +1.865 | 成立 (minuend better) | +0.912, +0.828, +0.449 | +2.436, +2.490, +2.210 | +0.828 / +2.436 | 成立 (minuend better) |
| nf-frozen | Clean | -4.626 / -4.447 | 成立 (minuend worse) | -4.162, -4.250, -4.257 | -4.591, -4.355, -4.458 | -4.250 / -4.458 | 成立 (minuend worse) |
| nf-frozen | Rotation L5 | +0.041 / +1.377 | 不稳定 (fr1 不稳定, fr3 成立) | -0.430, +0.244, +0.320 | +2.848, +1.556, +0.576 | +0.244 / +1.556 | 不稳定 (fr1 不稳定, fr3 成立) |
| nf-frozen | Translation L5 | +0.062 / +0.868 | 不稳定 (fr1 不稳定, fr3 成立) | +0.255, -0.304, +0.472 | +2.154, +0.918, +1.124 | +0.255 / +1.124 | 不稳定 (fr1 不稳定, fr3 成立) |
| nf-frozen | Mixed | -0.911 / -0.623 | 不稳定 (fr1 成立, fr3 不稳定) | -0.676, -0.954, -0.257 | +0.558, -0.389, -0.586 | -0.676 / -0.389 | 不稳定 (fr1 成立, fr3 不稳定) |
| robust_origpc-robust | Mixed | -0.008 / -0.036 | 不稳定 (fr1 方向一致但在噪声内, fr3 不稳定) | -0.008, +0.005, -0.008 | -0.021, +0.067, -0.015 | -0.008 / -0.015 | 不稳定 (fr1 不稳定, fr3 不稳定) |
| robust_nf-robust | Mixed | -0.072 / -2.113 | 不稳定 (fr1 不稳定, fr3 成立) | -0.188, +0.001, +0.232 | -2.199, -2.404, -2.330 | +0.001 / -2.330 | 不稳定 (fr1 不稳定, fr3 成立) |

Clean 保持 on test (report only): robust-nf: no; robust-frozen: no; nf-frozen: no.

## 3. Experiment 2 (s07), PSNR: test verdict words

| Comparison | Condition | Val medians fr1 / fr3 | Val verdict | Test medians fr1 / fr3 | Test verdict |
|---|---|---|---|---|---|
| cl-cf | Clean | +0.409 / +0.526 | 成立 (minuend better) | +0.368 / +0.724 | 成立 (minuend better) |
| cl-cf | Rotation L5 | +0.409 / +0.335 | 成立 (minuend better) | +0.328 / +0.201 | 方向一致但在噪声内 (minuend better) |
| cl-cf | Translation L5 | +0.339 / +0.177 | 不稳定 (fr1 成立, fr3 不稳定) | +0.319 / +0.163 | 方向一致但在噪声内 (minuend better) |
| cl-cf | Mixed | +0.211 / +0.383 | 方向一致但在噪声内 (minuend better) | +0.211 / +0.372 | 方向一致但在噪声内 (minuend better) |
| cl-(cf∘S) | Clean | +1.853 / -0.917 | 不稳定 (fr1 成立, fr3 成立) | +2.195 / -0.330 | 不稳定 (fr1 成立, fr3 成立) |
| cl-(cf∘S) | Rotation L5 | +1.559 / -0.607 | 不稳定 (fr1 成立, fr3 成立) | +1.700 / -0.745 | 不稳定 (fr1 成立, fr3 成立) |
| cl-(cf∘S) | Translation L5 | +0.829 / -0.353 | 不稳定 (fr1 成立, fr3 成立) | +1.255 / -0.161 | 不稳定 (fr1 成立, fr3 方向一致但在噪声内) |
| cl-(cf∘S) | Mixed | +1.451 / -1.040 | 不稳定 (fr1 成立, fr3 成立) | +1.853 / -0.785 | 不稳定 (fr1 成立, fr3 成立) |
| cf-nf | Rotation L5 | +0.082 / -0.188 | 不稳定 (fr1 不稳定, fr3 不稳定) | -0.034 / +0.149 | 不稳定 (fr1 不稳定, fr3 不稳定) |
| cf-nf | Translation L5 | -0.178 / +0.027 | 不稳定 (fr1 不稳定, fr3 不稳定) | -0.176 / +0.032 | 不稳定 (fr1 不稳定, fr3 不稳定) |
| cf-nf | Mixed | +0.030 / -0.060 | 不稳定 (fr1 不稳定, fr3 不稳定) | -0.000 / -0.032 | 不稳定 (fr1 不稳定, fr3 不稳定) |
| robust_ks-robust | Mixed | +0.013 / +0.020 | 不稳定 (fr1 不稳定, fr3 不稳定) | -0.162 / +0.145 | 不稳定 (fr1 方向一致但在噪声内, fr3 方向一致但在噪声内) |

## 4. 补充分析 O12 (s07b), PSNR: test verdict words

| Comparison | Condition | Val medians fr1 / fr3 | Val verdict | Test medians fr1 / fr3 | Test verdict |
|---|---|---|---|---|---|
| NF∘T − Robust | Clean | +0.762 / +0.455 | 成立 (minuend better) | +0.779 / +0.116 | 方向一致但在噪声内 (minuend better) |
| NF∘T − Robust | Rotation L5 | -2.490 / -1.527 | 成立 (minuend worse) | -2.293 / -2.004 | 成立 (minuend worse) |
| NF∘T − Robust | Translation L5 | +0.766 / -0.858 | 不稳定 (fr1 不稳定, fr3 成立) | +0.792 / -1.151 | 不稳定 (fr1 不稳定, fr3 成立) |
| NF∘T − Robust | Mixed | +0.594 / -0.113 | 不稳定 (fr1 成立, fr3 不稳定) | +0.589 / -0.428 | 不稳定 (fr1 成立, fr3 成立) |
| NF∘R − Robust | Clean | +0.897 / +0.616 | 成立 (minuend better) | +0.845 / +0.242 | 方向一致但在噪声内 (minuend better) |
| NF∘R − Robust | Rotation L5 | -2.413 / -1.507 | 成立 (minuend worse) | -2.424 / -1.971 | 成立 (minuend worse) |
| NF∘R − Robust | Translation L5 | +0.655 / -0.737 | 不稳定 (fr1 成立, fr3 不稳定) | +0.599 / -1.009 | 不稳定 (fr1 成立, fr3 不稳定) |
| NF∘R − Robust | Mixed | +0.914 / +0.093 | 不稳定 (fr1 成立, fr3 不稳定) | +0.694 / -0.161 | 不稳定 (fr1 成立, fr3 不稳定) |
| NF∘R − NF | Clean | +2.422 / +2.488 | 成立 (minuend better) | +1.760 / +2.535 | 成立 (minuend better) |
| NF∘R − NF | Rotation L5 | +1.115 / +0.930 | 成立 (minuend better) | +0.963 / +1.054 | 成立 (minuend better) |
| NF∘R − NF | Translation L5 | +3.085 / +1.357 | 不稳定 (fr1 成立, fr3 不稳定) | +2.505 / +1.487 | 不稳定 (fr1 成立, fr3 不稳定) |
| NF∘R − NF | Mixed | +2.983 / +2.609 | 成立 (minuend better) | +2.282 / +2.719 | 成立 (minuend better) |
| NF∘T − NF | Clean | +2.261 / +2.384 | 成立 (minuend better) | +1.659 / +2.440 | 成立 (minuend better) |
| NF∘T − NF | Rotation L5 | +1.039 / +0.910 | 成立 (minuend better) | +1.090 / +1.021 | 成立 (minuend better) |
| NF∘T − NF | Translation L5 | +2.809 / +1.236 | 成立 (minuend better) | +2.455 / +1.345 | 不稳定 (fr1 成立, fr3 不稳定) |
| NF∘T − NF | Mixed | +2.736 / +2.403 | 成立 (minuend better) | +2.177 / +2.452 | 成立 (minuend better) |
| Robust∘R − Robust | Clean | -1.258 / -0.036 | 方向一致但在噪声内 (minuend worse) | -1.131 / -0.035 | 方向一致但在噪声内 (minuend worse) |
| Robust∘R − Robust | Rotation L5 | -0.687 / +0.029 | 不稳定 (fr1 成立, fr3 不稳定) | -0.723 / +0.050 | 不稳定 (fr1 成立, fr3 不稳定) |
| Robust∘R − Robust | Translation L5 | -1.206 / -0.053 | 方向一致但在噪声内 (minuend worse) | -1.095 / -0.030 | 不稳定 (fr1 成立, fr3 不稳定) |
| Robust∘R − Robust | Mixed | -1.061 / -0.026 | 方向一致但在噪声内 (minuend worse) | -1.115 / -0.008 | 不稳定 (fr1 成立, fr3 不稳定) |
| NF∘R − Frozen | Clean | -2.231 / -1.959 | 成立 (minuend worse) | -2.496 / -1.923 | 成立 (minuend worse) |
| NF∘R − Frozen | Rotation L5 | +1.157 / +2.308 | 成立 (minuend better) | +1.203 / +2.610 | 成立 (minuend better) |
| NF∘R − Frozen | Translation L5 | +2.972 / +1.851 | 成立 (minuend better) | +2.661 / +2.405 | 成立 (minuend better) |
| NF∘R − Frozen | Mixed | +2.071 / +1.958 | 成立 (minuend better) | +1.605 / +2.330 | 成立 (minuend better) |

## 5. Experiment 1 (historical models; re-evaluation, not blind, E9): G1 inputs on val and test (H, medians over k1, k2; dB)

G1 was decided on val (`outputs/exp1/g1.json`, true); the test columns are report only.

| Condition | val fr1 T−U / R−U | val fr3 T−U / R−U | rule met (val) | test fr1 T−U / R−U | test fr3 T−U / R−U | rule met (test, report) |
|---|---|---|---|---|---|---|
| Clean | +2.042 / +2.154 | +1.992 / +2.106 | yes | +1.459 / +1.520 | +2.047 / +2.184 | yes |
| Rotation L5 | +0.492 / +0.389 | +1.574 / +1.564 | yes | +0.535 / +0.427 | +1.518 / +1.515 | yes |
| Translation L5 | +2.967 / +3.620 | +0.650 / +0.383 | yes | +2.586 / +3.014 | +0.417 / +0.138 | yes |

Experiment-1 scene medians on test (dB; historical model, re-evaluation):

| Method | Condition | fr1 T−U | fr1 R−U | fr1 S−U | fr1 R−T | fr1 R−P00 | fr3 T−U | fr3 R−U | fr3 S−U | fr3 R−T | fr3 R−P00 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H | Clean | +1.46 | +1.52 | -1.99 | +0.06 | +0.01 | +2.05 | +2.18 | +0.65 | +0.14 | +0.00 |
| H | Rotation L5 | +0.53 | +0.43 | -2.81 | -0.11 | -0.01 | +1.52 | +1.51 | -2.34 | -0.00 | +0.06 |
| H | Translation L5 | +2.59 | +3.01 | -3.40 | +0.43 | -0.31 | +0.42 | +0.14 | -3.00 | -0.28 | -0.26 |
| H | Scale L4 | +0.31 | +0.02 | -0.28 | -0.30 | -1.98 | +0.50 | +0.66 | +0.03 | +0.16 | -0.62 |
| H | Yaw L4 | +0.92 | +0.98 | -1.41 | +0.06 | -0.96 | +0.37 | +0.33 | +0.43 | -0.04 | -1.96 |
| H | Exposure L5 | +1.66 | +1.67 | -1.86 | +0.01 | -0.00 | +1.88 | +1.99 | +0.90 | +0.11 | -0.02 |
| HE | Clean | +1.52 | +1.53 | -1.82 | +0.01 | +0.00 | +2.31 | +2.45 | +0.91 | +0.14 | -0.00 |
| HE | Rotation L5 | +0.55 | +0.48 | -2.89 | -0.08 | -0.02 | +1.38 | +1.37 | -2.50 | -0.02 | +0.04 |
| HE | Translation L5 | +2.58 | +3.07 | -3.35 | +0.49 | -0.31 | +0.62 | +0.41 | -2.97 | -0.21 | -0.28 |
| HE | Scale L4 | +0.31 | +0.03 | -0.34 | -0.27 | -2.01 | +0.52 | +0.68 | +0.09 | +0.16 | -0.54 |
| HE | Yaw L4 | +1.01 | +1.07 | -1.16 | +0.06 | -1.10 | +0.42 | +0.36 | +0.43 | -0.05 | -1.89 |
| HE | Exposure L5 | +1.71 | +1.77 | -1.75 | +0.06 | +0.00 | +1.82 | +1.93 | +0.61 | +0.11 | -0.00 |
| fixed | Clean | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |
| fixed | Rotation L5 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -0.00 |
| fixed | Translation L5 | +0.00 | +0.00 | +0.00 | +0.00 | +0.01 | +0.00 | +0.00 | +0.00 | +0.00 | -0.04 |
| fixed | Scale L4 | +0.00 | +0.00 | +0.00 | +0.00 | -1.52 | +0.00 | +0.00 | +0.00 | +0.00 | -1.21 |
| fixed | Yaw L4 | +0.00 | +0.00 | +0.00 | +0.00 | -0.94 | +0.00 | +0.00 | +0.00 | +0.00 | -2.64 |
| fixed | Exposure L5 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |

## 6. R0 (s05; nf k1, new protocol; report only)

| Run | test U PSNR | test P00 PSNR | test U SSIM | test U LPIPS | val U PSNR | val P00 PSNR |
|---|---|---|---|---|---|---|
| fr1_clean_k1_nf_r0 | 16.577 | 17.950 | 0.6191 | 0.2292 | 16.574 | 18.499 |
| fr1_pose_trans_7p46cm_k1_nf_r0 | 14.119 | 17.714 | 0.5428 | 0.3346 | 13.972 | 18.195 |
| fr3_clean_k1_nf_r0 | 18.016 | 20.296 | 0.6452 | 0.2254 | 17.573 | 19.761 |
| fr3_pose_trans_12p6cm_k1_nf_r0 | 16.473 | 17.199 | 0.5999 | 0.2996 | 16.236 | 17.099 |

## 7. Spot checks (table number vs the raw test score files; tolerance 1e-9)

| Number | Table | Recomputed | abs diff |
|---|---|---|---|
| exp1 fr1_pose_trans_7p46cm_k1_H R−U (dB, test) | 3.148723999659 | 3.148723999659 | 0.0e+00 |
| s06 robust−nf fr1 Mixed k3 PSNR (dB, test) | 1.587983369827 | 1.587983369827 | 0.0e+00 |
| O12 NF∘R − Robust fr3 Clean k4 PSNR (dB, test) | 0.241970300674 | 0.241970300674 | 0.0e+00 |
| s07 cl−cf fr1 Rotation L5 k5 PSNR (dB, test) | 0.345037751728 | 0.345037751728 | 0.0e+00 |
