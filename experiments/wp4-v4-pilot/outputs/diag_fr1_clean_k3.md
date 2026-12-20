# diag fr1 fr1_clean k3

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 212 | 0.587 (1.359) | 1.14 (2.77) |
| kabsch | 3 | 208 | 0.916 (1.876) | 1.84 (3.78) |
| kabsch | 10 | 141 | 1.315 (2.802) | 2.34 (5.37) |
| reproj | 1 | 212 | 0.524 (1.215) | 0.71 (1.98) |
| reproj | 3 | 208 | 0.778 (1.565) | 1.04 (2.61) |
| reproj | 10 | 141 | 1.164 (2.264) | 1.93 (3.77) |
| reproj_all | 1 | 212 | 0.533 (1.232) | 0.73 (1.95) |
| reproj_all | 3 | 208 | 0.767 (1.535) | 1.09 (2.71) |
| reproj_all | 10 | 141 | 1.159 (2.378) | 1.92 (3.80) |
| essential | 1 | 156 | 0.866 (1.688) | - |
| essential | 3 | 203 | 1.117 (2.926) | - |
| essential | 10 | 140 | 1.787 (7.172) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 205 | 0.817 | 1.233 | 1.229 | 0.22 |
| kabsch | 10 | 137 | 1.814 | 1.929 | 2.015 | 0.42 |
| reproj | 3 | 205 | 0.379 | 1.032 | 1.009 | 0.07 |
| reproj | 10 | 137 | 1.824 | 2.048 | 1.535 | 0.51 |
| reproj_all | 3 | 205 | 0.347 | 1.043 | 1.019 | 0.06 |
| reproj_all | 10 | 137 | 1.774 | 2.062 | 1.475 | 0.49 |
| essential | 3 | 109 | 2.418 | 1.917 | 1.900 | 0.80 |
| essential | 10 | 18 | 10.786 | 11.417 | 2.506 | 0.85 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 2.41 | 1.30 | 1.93 / 0.93 | 0.550 | 0.71 | 0.65 |
| Y_reproj | 1.90 | 1.21 | 1.37 / 0.82 | 0.464 | 0.72 | 0.75 |
| Y_reproj_all | 1.90 | 1.19 | 1.39 / 0.84 | 0.473 | 0.72 | 0.74 |
| Y_stored | 2.41 | 1.30 | 1.93 / 0.93 | 0.550 | 0.71 | 0.65 |
| NF_final | 1.97 | 0.79 | 0.98 / 0.65 | 0.287 | 0.22 | 0.05 |

## E. placement error by depth: Y_stored (median 6.2 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.8 | 23 % | 6.6 | 7.8 |
| 0.50-0.75 | 21.3 % | 5.6 | 14 % | 8.2 | 7.6 |
| 0.75-1.00 | 25.4 % | 6.7 | 19 % | 10.7 | 9.0 |
| 1.00-1.25 | 20.4 % | 5.8 | 22 % | 9.9 | 7.2 |
| 1.25-1.50 | 12.0 % | 5.6 | 24 % | 9.8 | 6.2 |
| 1.50-2.00 | 10.1 % | 6.5 | 14 % | 9.7 | 5.5 |
| 2.00-2.50 | 4.2 % | 8.1 | 7 % | 11.0 | 4.6 |
| 2.50-3.00 | 2.9 % | 8.8 | 6 % | 11.1 | 3.5 |
| 3.00-4.00 | 2.2 % | 7.3 | 9 % | 9.5 | 2.6 |
| 4.00-5.00 | 0.0 % | 12.9 | 0 % | 15.0 | 2.4 |

### F. selection rules: Y_stored (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 11 % | 19 % | 7.2 / 5.9 | 8 % |
| far_2m | 9 % | 7 % | 19 % | 7.9 / 5.9 | 22 % |
| far_3m | 2 % | 9 % | 18 % | 7.3 / 6.1 | 69 % |
| near_feature_depth_30pct | 75 % | 20 % | 11 % | 5.8 / 7.3 | 78 % |
| depth_consistent_half_votes | 95 % | 18 % | 10 % | 6.1 / 7.9 | 18 % |

## E. placement error by depth: Y_kabsch (median 6.2 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.8 | 23 % | 6.6 | 7.8 |
| 0.50-0.75 | 21.3 % | 5.6 | 14 % | 8.2 | 7.6 |
| 0.75-1.00 | 25.4 % | 6.7 | 19 % | 10.7 | 9.0 |
| 1.00-1.25 | 20.4 % | 5.8 | 22 % | 9.9 | 7.2 |
| 1.25-1.50 | 12.0 % | 5.6 | 24 % | 9.8 | 6.2 |
| 1.50-2.00 | 10.1 % | 6.5 | 14 % | 9.7 | 5.5 |
| 2.00-2.50 | 4.2 % | 8.1 | 7 % | 11.0 | 4.6 |
| 2.50-3.00 | 2.9 % | 8.8 | 6 % | 11.1 | 3.5 |
| 3.00-4.00 | 2.2 % | 7.3 | 9 % | 9.5 | 2.6 |
| 4.00-5.00 | 0.0 % | 12.9 | 0 % | 15.0 | 2.4 |

### F. selection rules: Y_kabsch (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 11 % | 19 % | 7.2 / 5.9 | 8 % |
| far_2m | 9 % | 7 % | 19 % | 7.9 / 5.9 | 22 % |
| far_3m | 2 % | 9 % | 18 % | 7.3 / 6.1 | 69 % |
| near_feature_depth_30pct | 75 % | 20 % | 11 % | 5.8 / 7.3 | 78 % |
| depth_consistent_half_votes | 95 % | 18 % | 10 % | 6.1 / 7.9 | 18 % |

## E. placement error by depth: Y_reproj (median 5.4 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.3 | 6 % | 8.2 | 10.4 |
| 0.50-0.75 | 21.3 % | 4.9 | 20 % | 8.7 | 6.6 |
| 0.75-1.00 | 25.4 % | 5.2 | 23 % | 10.6 | 7.5 |
| 1.00-1.25 | 20.4 % | 5.2 | 22 % | 9.6 | 6.3 |
| 1.25-1.50 | 12.0 % | 5.5 | 22 % | 9.1 | 5.4 |
| 1.50-2.00 | 10.1 % | 5.8 | 20 % | 8.6 | 4.3 |
| 2.00-2.50 | 4.2 % | 7.8 | 8 % | 9.8 | 4.0 |
| 2.50-3.00 | 2.9 % | 7.2 | 8 % | 9.3 | 3.1 |
| 3.00-4.00 | 2.2 % | 6.5 | 8 % | 8.3 | 1.8 |
| 4.00-5.00 | 0.0 % | 10.0 | 0 % | 11.3 | 1.8 |

### F. selection rules: Y_reproj (base rate 20 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 14 % | 22 % | 6.5 / 5.2 | 8 % |
| far_2m | 9 % | 8 % | 21 % | 7.2 / 5.2 | 23 % |
| far_3m | 2 % | 8 % | 20 % | 6.5 / 5.3 | 71 % |
| near_feature_depth_30pct | 75 % | 23 % | 12 % | 5.0 / 6.6 | 77 % |
| depth_consistent_half_votes | 94 % | 21 % | 11 % | 5.3 / 6.9 | 19 % |

## E. placement error by depth: Y_reproj_all (median 5.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.2 | 5 % | 8.1 | 10.5 |
| 0.50-0.75 | 21.3 % | 4.9 | 20 % | 8.5 | 7.1 |
| 0.75-1.00 | 25.4 % | 5.3 | 22 % | 10.4 | 7.4 |
| 1.00-1.25 | 20.4 % | 5.2 | 22 % | 9.4 | 6.4 |
| 1.25-1.50 | 12.0 % | 5.3 | 22 % | 8.9 | 5.4 |
| 1.50-2.00 | 10.1 % | 5.7 | 21 % | 8.4 | 4.4 |
| 2.00-2.50 | 4.2 % | 7.4 | 8 % | 9.6 | 4.2 |
| 2.50-3.00 | 2.9 % | 7.0 | 6 % | 9.2 | 3.2 |
| 3.00-4.00 | 2.2 % | 6.4 | 10 % | 8.2 | 1.9 |
| 4.00-5.00 | 0.0 % | 9.5 | 1 % | 10.7 | 1.9 |

### F. selection rules: Y_reproj_all (base rate 20 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 15 % | 21 % | 6.3 / 5.1 | 8 % |
| far_2m | 9 % | 8 % | 21 % | 7.0 / 5.2 | 23 % |
| far_3m | 2 % | 10 % | 20 % | 6.4 / 5.3 | 71 % |
| near_feature_depth_30pct | 75 % | 23 % | 12 % | 5.0 / 6.5 | 77 % |
| depth_consistent_half_votes | 94 % | 21 % | 11 % | 5.3 / 6.8 | 19 % |

## E. placement error by depth: NF_final (median 7.8 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.9 | 14 % | 4.4 | 6.2 |
| 0.50-0.75 | 21.3 % | 11.0 | 1 % | 4.8 | 8.1 |
| 0.75-1.00 | 25.4 % | 9.0 | 10 % | 5.4 | 7.3 |
| 1.00-1.25 | 20.4 % | 6.9 | 14 % | 5.5 | 5.8 |
| 1.25-1.50 | 12.0 % | 6.2 | 15 % | 5.2 | 4.7 |
| 1.50-2.00 | 10.1 % | 6.2 | 12 % | 5.6 | 3.9 |
| 2.00-2.50 | 4.2 % | 6.4 | 12 % | 7.3 | 3.8 |
| 2.50-3.00 | 2.9 % | 6.4 | 10 % | 7.4 | 3.4 |
| 3.00-4.00 | 2.2 % | 6.5 | 11 % | 6.6 | 1.8 |
| 4.00-5.00 | 0.0 % | 4.9 | 7 % | 5.4 | 1.3 |

### F. selection rules: NF_final (base rate 10 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 12 % | 10 % | 6.3 / 8.2 | 8 % |
| far_2m | 9 % | 11 % | 10 % | 6.4 / 8.0 | 23 % |
| far_3m | 2 % | 11 % | 10 % | 6.5 / 7.9 | 71 % |
| near_feature_depth_30pct | 75 % | 10 % | 10 % | 8.1 / 6.8 | 78 % |
| depth_consistent_half_votes | 94 % | 10 % | 13 % | 7.9 / 6.7 | 18 % |
