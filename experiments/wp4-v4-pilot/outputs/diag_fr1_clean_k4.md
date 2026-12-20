# diag fr1 fr1_clean k4

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 212 | 0.579 (1.359) | 1.10 (2.79) |
| kabsch | 3 | 208 | 0.930 (1.904) | 1.85 (3.81) |
| kabsch | 10 | 141 | 1.329 (2.939) | 2.36 (5.45) |
| reproj | 1 | 212 | 0.524 (1.200) | 0.71 (1.88) |
| reproj | 3 | 208 | 0.782 (1.565) | 1.04 (2.60) |
| reproj | 10 | 141 | 1.164 (2.264) | 1.80 (3.69) |
| reproj_all | 1 | 212 | 0.533 (1.221) | 0.73 (1.94) |
| reproj_all | 3 | 208 | 0.771 (1.537) | 1.09 (2.71) |
| reproj_all | 10 | 141 | 1.150 (2.378) | 1.91 (3.81) |
| essential | 1 | 156 | 0.866 (1.688) | - |
| essential | 3 | 203 | 1.117 (2.926) | - |
| essential | 10 | 140 | 1.787 (7.172) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 205 | 0.857 | 1.246 | 1.196 | 0.25 |
| kabsch | 10 | 137 | 1.833 | 1.947 | 1.954 | 0.44 |
| reproj | 3 | 205 | 0.424 | 1.034 | 0.987 | 0.09 |
| reproj | 10 | 137 | 1.847 | 2.046 | 1.549 | 0.52 |
| reproj_all | 3 | 205 | 0.378 | 1.039 | 0.998 | 0.07 |
| reproj_all | 10 | 137 | 1.779 | 2.062 | 1.472 | 0.49 |
| essential | 3 | 109 | 2.418 | 1.917 | 1.900 | 0.80 |
| essential | 10 | 18 | 10.786 | 11.417 | 2.506 | 0.85 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 2.39 | 1.29 | 1.94 / 0.93 | 0.555 | 0.71 | 0.66 |
| Y_reproj | 1.88 | 1.20 | 1.36 / 0.82 | 0.458 | 0.72 | 0.75 |
| Y_reproj_all | 1.87 | 1.18 | 1.38 / 0.83 | 0.464 | 0.72 | 0.74 |
| Y_stored | 2.39 | 1.29 | 1.94 / 0.93 | 0.555 | 0.71 | 0.66 |
| NF_final | 2.07 | 0.81 | 0.99 / 0.65 | 0.321 | 0.22 | 0.05 |

## E. placement error by depth: Y_stored (median 6.1 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.5 | 26 % | 5.8 | 6.5 |
| 0.50-0.75 | 21.3 % | 5.5 | 15 % | 7.6 | 6.9 |
| 0.75-1.00 | 25.4 % | 6.5 | 19 % | 10.7 | 8.8 |
| 1.00-1.25 | 20.4 % | 5.7 | 22 % | 10.0 | 7.1 |
| 1.25-1.50 | 12.0 % | 5.6 | 22 % | 9.8 | 5.8 |
| 1.50-2.00 | 10.1 % | 6.5 | 13 % | 9.5 | 4.8 |
| 2.00-2.50 | 4.2 % | 8.0 | 7 % | 10.8 | 4.0 |
| 2.50-3.00 | 2.9 % | 9.0 | 6 % | 11.2 | 3.4 |
| 3.00-4.00 | 2.2 % | 7.2 | 10 % | 9.5 | 2.3 |
| 4.00-5.00 | 0.0 % | 12.2 | 0 % | 13.7 | 1.9 |

### F. selection rules: Y_stored (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 10 % | 19 % | 7.2 / 5.8 | 8 % |
| far_2m | 9 % | 8 % | 18 % | 8.1 / 5.9 | 22 % |
| far_3m | 2 % | 10 % | 17 % | 7.2 / 6.0 | 69 % |
| near_feature_depth_30pct | 75 % | 19 % | 11 % | 5.7 / 7.2 | 78 % |
| depth_consistent_half_votes | 95 % | 18 % | 10 % | 6.0 / 7.9 | 18 % |

## E. placement error by depth: Y_kabsch (median 6.1 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.5 | 26 % | 5.8 | 6.5 |
| 0.50-0.75 | 21.3 % | 5.5 | 15 % | 7.6 | 6.9 |
| 0.75-1.00 | 25.4 % | 6.5 | 19 % | 10.7 | 8.8 |
| 1.00-1.25 | 20.4 % | 5.7 | 22 % | 10.0 | 7.1 |
| 1.25-1.50 | 12.0 % | 5.6 | 22 % | 9.8 | 5.8 |
| 1.50-2.00 | 10.1 % | 6.5 | 13 % | 9.5 | 4.8 |
| 2.00-2.50 | 4.2 % | 8.0 | 7 % | 10.8 | 4.0 |
| 2.50-3.00 | 2.9 % | 9.0 | 6 % | 11.2 | 3.4 |
| 3.00-4.00 | 2.2 % | 7.2 | 10 % | 9.5 | 2.3 |
| 4.00-5.00 | 0.0 % | 12.2 | 0 % | 13.7 | 1.9 |

### F. selection rules: Y_kabsch (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 10 % | 19 % | 7.2 / 5.8 | 8 % |
| far_2m | 9 % | 8 % | 18 % | 8.1 / 5.9 | 22 % |
| far_3m | 2 % | 10 % | 17 % | 7.2 / 6.0 | 69 % |
| near_feature_depth_30pct | 75 % | 19 % | 11 % | 5.7 / 7.2 | 78 % |
| depth_consistent_half_votes | 95 % | 18 % | 10 % | 6.0 / 7.9 | 18 % |

## E. placement error by depth: Y_reproj (median 5.4 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.3 | 5 % | 8.3 | 10.5 |
| 0.50-0.75 | 21.3 % | 5.0 | 19 % | 8.7 | 6.5 |
| 0.75-1.00 | 25.4 % | 5.2 | 23 % | 10.4 | 7.2 |
| 1.00-1.25 | 20.4 % | 5.2 | 23 % | 9.4 | 6.1 |
| 1.25-1.50 | 12.0 % | 5.5 | 22 % | 8.9 | 5.3 |
| 1.50-2.00 | 10.1 % | 5.8 | 20 % | 8.5 | 4.2 |
| 2.00-2.50 | 4.2 % | 7.6 | 7 % | 9.8 | 4.0 |
| 2.50-3.00 | 2.9 % | 7.2 | 8 % | 9.3 | 3.1 |
| 3.00-4.00 | 2.2 % | 6.4 | 8 % | 8.2 | 1.9 |
| 4.00-5.00 | 0.0 % | 10.2 | 0 % | 11.6 | 1.8 |

### F. selection rules: Y_reproj (base rate 20 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 14 % | 21 % | 6.5 / 5.2 | 8 % |
| far_2m | 9 % | 8 % | 21 % | 7.1 / 5.2 | 23 % |
| far_3m | 2 % | 8 % | 20 % | 6.5 / 5.3 | 71 % |
| near_feature_depth_30pct | 75 % | 23 % | 12 % | 5.0 / 6.6 | 77 % |
| depth_consistent_half_votes | 94 % | 20 % | 11 % | 5.3 / 6.9 | 19 % |

## E. placement error by depth: Y_reproj_all (median 5.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.2 | 4 % | 8.1 | 10.6 |
| 0.50-0.75 | 21.3 % | 5.0 | 19 % | 8.4 | 6.9 |
| 0.75-1.00 | 25.4 % | 5.3 | 22 % | 10.2 | 7.1 |
| 1.00-1.25 | 20.4 % | 5.2 | 23 % | 9.3 | 6.2 |
| 1.25-1.50 | 12.0 % | 5.3 | 23 % | 8.7 | 5.3 |
| 1.50-2.00 | 10.1 % | 5.6 | 21 % | 8.2 | 4.3 |
| 2.00-2.50 | 4.2 % | 7.3 | 9 % | 9.4 | 4.1 |
| 2.50-3.00 | 2.9 % | 6.9 | 6 % | 9.1 | 3.2 |
| 3.00-4.00 | 2.2 % | 6.3 | 11 % | 8.1 | 1.9 |
| 4.00-5.00 | 0.0 % | 9.5 | 1 % | 10.8 | 1.8 |

### F. selection rules: Y_reproj_all (base rate 20 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 15 % | 21 % | 6.3 / 5.1 | 8 % |
| far_2m | 9 % | 8 % | 21 % | 6.9 / 5.2 | 23 % |
| far_3m | 2 % | 11 % | 20 % | 6.3 / 5.3 | 71 % |
| near_feature_depth_30pct | 75 % | 23 % | 12 % | 5.0 / 6.5 | 77 % |
| depth_consistent_half_votes | 94 % | 21 % | 11 % | 5.2 / 6.8 | 19 % |

## E. placement error by depth: NF_final (median 8.1 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 6.9 | 10 % | 4.3 | 6.8 |
| 0.50-0.75 | 21.3 % | 11.5 | 1 % | 5.1 | 8.3 |
| 0.75-1.00 | 25.4 % | 9.3 | 10 % | 5.7 | 7.3 |
| 1.00-1.25 | 20.4 % | 7.2 | 13 % | 5.6 | 6.0 |
| 1.25-1.50 | 12.0 % | 6.3 | 13 % | 5.3 | 4.9 |
| 1.50-2.00 | 10.1 % | 6.3 | 12 % | 5.6 | 4.1 |
| 2.00-2.50 | 4.2 % | 6.7 | 11 % | 7.4 | 3.9 |
| 2.50-3.00 | 2.9 % | 6.4 | 10 % | 7.2 | 3.6 |
| 3.00-4.00 | 2.2 % | 6.5 | 10 % | 6.4 | 2.0 |
| 4.00-5.00 | 0.0 % | 5.3 | 19 % | 4.7 | 1.4 |

### F. selection rules: NF_final (base rate 9 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 11 % | 9 % | 6.5 / 8.6 | 8 % |
| far_2m | 9 % | 11 % | 9 % | 6.6 / 8.2 | 23 % |
| far_3m | 2 % | 10 % | 9 % | 6.5 / 8.1 | 71 % |
| near_feature_depth_30pct | 75 % | 10 % | 9 % | 8.4 / 6.9 | 77 % |
| depth_consistent_half_votes | 94 % | 9 % | 12 % | 8.2 / 6.9 | 19 % |
