# diag fr1 fr1_clean k5

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 212 | 0.579 (1.447) | 1.14 (2.87) |
| kabsch | 3 | 208 | 0.899 (1.802) | 1.78 (3.90) |
| kabsch | 10 | 141 | 1.306 (2.726) | 2.40 (5.16) |
| reproj | 1 | 212 | 0.524 (1.215) | 0.71 (1.99) |
| reproj | 3 | 208 | 0.772 (1.520) | 1.04 (2.60) |
| reproj | 10 | 141 | 1.172 (2.264) | 1.80 (3.81) |
| reproj_all | 1 | 212 | 0.535 (1.232) | 0.73 (1.95) |
| reproj_all | 3 | 208 | 0.764 (1.535) | 1.09 (2.62) |
| reproj_all | 10 | 141 | 1.159 (2.360) | 1.91 (3.82) |
| essential | 1 | 156 | 0.866 (1.688) | - |
| essential | 3 | 203 | 1.117 (2.926) | - |
| essential | 10 | 140 | 1.787 (7.172) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 205 | 0.852 | 1.255 | 1.233 | 0.23 |
| kabsch | 10 | 137 | 1.743 | 1.790 | 2.038 | 0.41 |
| reproj | 3 | 205 | 0.388 | 1.036 | 1.001 | 0.07 |
| reproj | 10 | 137 | 1.764 | 1.973 | 1.528 | 0.50 |
| reproj_all | 3 | 205 | 0.351 | 1.039 | 1.016 | 0.06 |
| reproj_all | 10 | 137 | 1.710 | 1.987 | 1.476 | 0.48 |
| essential | 3 | 109 | 2.418 | 1.917 | 1.900 | 0.80 |
| essential | 10 | 18 | 10.786 | 11.417 | 2.506 | 0.85 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 2.44 | 1.32 | 1.92 / 0.92 | 0.579 | 0.71 | 0.65 |
| Y_reproj | 1.92 | 1.21 | 1.36 / 0.82 | 0.477 | 0.72 | 0.75 |
| Y_reproj_all | 1.91 | 1.19 | 1.38 / 0.83 | 0.482 | 0.73 | 0.73 |
| Y_stored | 2.44 | 1.32 | 1.92 / 0.92 | 0.579 | 0.71 | 0.65 |
| NF_final | 2.04 | 0.80 | 0.98 / 0.64 | 0.316 | 0.23 | 0.05 |

## E. placement error by depth: Y_stored (median 6.2 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.7 | 26 % | 6.2 | 6.8 |
| 0.50-0.75 | 21.3 % | 5.6 | 14 % | 8.0 | 7.2 |
| 0.75-1.00 | 25.4 % | 6.6 | 18 % | 10.7 | 8.9 |
| 1.00-1.25 | 20.4 % | 5.7 | 21 % | 10.0 | 7.2 |
| 1.25-1.50 | 12.0 % | 5.6 | 23 % | 9.8 | 6.1 |
| 1.50-2.00 | 10.1 % | 6.5 | 13 % | 9.7 | 5.3 |
| 2.00-2.50 | 4.2 % | 8.1 | 6 % | 11.1 | 4.5 |
| 2.50-3.00 | 2.9 % | 9.4 | 5 % | 11.7 | 3.7 |
| 3.00-4.00 | 2.2 % | 7.5 | 4 % | 10.0 | 2.6 |
| 4.00-5.00 | 0.0 % | 12.5 | 0 % | 14.5 | 1.9 |

### F. selection rules: Y_stored (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 9 % | 19 % | 7.3 / 5.9 | 8 % |
| far_2m | 9 % | 5 % | 18 % | 8.3 / 5.9 | 22 % |
| far_3m | 2 % | 4 % | 17 % | 7.6 / 6.1 | 69 % |
| near_feature_depth_30pct | 75 % | 19 % | 10 % | 5.8 / 7.3 | 78 % |
| depth_consistent_half_votes | 95 % | 17 % | 9 % | 6.1 / 8.0 | 18 % |

## E. placement error by depth: Y_kabsch (median 6.2 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 4.7 | 26 % | 6.2 | 6.8 |
| 0.50-0.75 | 21.3 % | 5.6 | 14 % | 8.0 | 7.2 |
| 0.75-1.00 | 25.4 % | 6.6 | 18 % | 10.7 | 8.9 |
| 1.00-1.25 | 20.4 % | 5.7 | 21 % | 10.0 | 7.2 |
| 1.25-1.50 | 12.0 % | 5.6 | 23 % | 9.8 | 6.1 |
| 1.50-2.00 | 10.1 % | 6.5 | 13 % | 9.7 | 5.3 |
| 2.00-2.50 | 4.2 % | 8.1 | 6 % | 11.1 | 4.5 |
| 2.50-3.00 | 2.9 % | 9.4 | 5 % | 11.7 | 3.7 |
| 3.00-4.00 | 2.2 % | 7.5 | 4 % | 10.0 | 2.6 |
| 4.00-5.00 | 0.0 % | 12.5 | 0 % | 14.5 | 1.9 |

### F. selection rules: Y_kabsch (base rate 17 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 9 % | 19 % | 7.3 / 5.9 | 8 % |
| far_2m | 9 % | 5 % | 18 % | 8.3 / 5.9 | 22 % |
| far_3m | 2 % | 4 % | 17 % | 7.6 / 6.1 | 69 % |
| near_feature_depth_30pct | 75 % | 19 % | 10 % | 5.8 / 7.3 | 78 % |
| depth_consistent_half_votes | 95 % | 17 % | 9 % | 6.1 / 8.0 | 18 % |

## E. placement error by depth: Y_reproj (median 5.4 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.4 | 5 % | 8.5 | 10.9 |
| 0.50-0.75 | 21.3 % | 4.9 | 20 % | 8.8 | 6.9 |
| 0.75-1.00 | 25.4 % | 5.2 | 22 % | 10.6 | 7.5 |
| 1.00-1.25 | 20.4 % | 5.2 | 21 % | 9.6 | 6.4 |
| 1.25-1.50 | 12.0 % | 5.5 | 21 % | 9.2 | 5.6 |
| 1.50-2.00 | 10.1 % | 5.9 | 20 % | 8.7 | 4.5 |
| 2.00-2.50 | 4.2 % | 7.8 | 7 % | 9.9 | 4.2 |
| 2.50-3.00 | 2.9 % | 7.2 | 7 % | 9.6 | 3.3 |
| 3.00-4.00 | 2.2 % | 6.7 | 9 % | 8.5 | 1.9 |
| 4.00-5.00 | 0.0 % | 10.2 | 1 % | 11.7 | 1.9 |

### F. selection rules: Y_reproj (base rate 19 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 14 % | 21 % | 6.6 / 5.2 | 8 % |
| far_2m | 9 % | 7 % | 21 % | 7.3 / 5.2 | 23 % |
| far_3m | 2 % | 9 % | 20 % | 6.7 / 5.4 | 71 % |
| near_feature_depth_30pct | 75 % | 22 % | 11 % | 5.1 / 6.7 | 77 % |
| depth_consistent_half_votes | 94 % | 20 % | 10 % | 5.3 / 7.0 | 19 % |

## E. placement error by depth: Y_reproj_all (median 5.4 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 5.3 | 4 % | 8.3 | 11.0 |
| 0.50-0.75 | 21.3 % | 4.9 | 20 % | 8.6 | 7.2 |
| 0.75-1.00 | 25.4 % | 5.3 | 22 % | 10.4 | 7.5 |
| 1.00-1.25 | 20.4 % | 5.2 | 22 % | 9.5 | 6.4 |
| 1.25-1.50 | 12.0 % | 5.4 | 22 % | 9.0 | 5.5 |
| 1.50-2.00 | 10.1 % | 5.7 | 22 % | 8.5 | 4.5 |
| 2.00-2.50 | 4.2 % | 7.4 | 8 % | 9.6 | 4.4 |
| 2.50-3.00 | 2.9 % | 7.0 | 5 % | 9.4 | 3.4 |
| 3.00-4.00 | 2.2 % | 6.5 | 9 % | 8.4 | 1.9 |
| 4.00-5.00 | 0.0 % | 9.4 | 1 % | 10.7 | 2.0 |

### F. selection rules: Y_reproj_all (base rate 20 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 15 % | 21 % | 6.4 / 5.2 | 8 % |
| far_2m | 9 % | 7 % | 21 % | 7.0 / 5.2 | 23 % |
| far_3m | 2 % | 9 % | 20 % | 6.6 / 5.3 | 71 % |
| near_feature_depth_30pct | 75 % | 22 % | 12 % | 5.0 / 6.6 | 77 % |
| depth_consistent_half_votes | 94 % | 20 % | 10 % | 5.3 / 6.8 | 19 % |

## E. placement error by depth: NF_final (median 8.0 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 1.4 % | 7.1 | 10 % | 4.5 | 7.7 |
| 0.50-0.75 | 21.3 % | 11.1 | 2 % | 4.7 | 8.1 |
| 0.75-1.00 | 25.4 % | 9.1 | 10 % | 5.5 | 7.1 |
| 1.00-1.25 | 20.4 % | 7.3 | 14 % | 5.5 | 5.9 |
| 1.25-1.50 | 12.0 % | 6.4 | 16 % | 5.2 | 4.7 |
| 1.50-2.00 | 10.1 % | 6.5 | 11 % | 5.6 | 4.0 |
| 2.00-2.50 | 4.2 % | 6.7 | 10 % | 7.4 | 3.9 |
| 2.50-3.00 | 2.9 % | 6.5 | 9 % | 7.2 | 3.5 |
| 3.00-4.00 | 2.2 % | 6.8 | 7 % | 6.8 | 1.9 |
| 4.00-5.00 | 0.0 % | 5.3 | 7 % | 5.2 | 1.4 |

### F. selection rules: NF_final (base rate 10 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 20 % | 10 % | 10 % | 6.6 / 8.5 | 8 % |
| far_2m | 9 % | 9 % | 10 % | 6.6 / 8.2 | 23 % |
| far_3m | 2 % | 7 % | 10 % | 6.8 / 8.1 | 72 % |
| near_feature_depth_30pct | 75 % | 10 % | 9 % | 8.4 / 6.9 | 77 % |
| depth_consistent_half_votes | 94 % | 10 % | 13 % | 8.1 / 6.8 | 19 % |
