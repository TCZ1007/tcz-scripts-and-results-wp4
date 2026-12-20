# diag fr3 fr3_clean k4

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 185 | 0.442 (0.905) | 1.11 (2.48) |
| kabsch | 3 | 176 | 0.643 (1.265) | 1.69 (3.20) |
| kabsch | 10 | 62 | 0.962 (2.311) | 2.79 (7.20) |
| reproj | 1 | 185 | 0.308 (0.740) | 0.63 (1.47) |
| reproj | 3 | 176 | 0.386 (0.869) | 0.85 (2.03) |
| reproj | 10 | 62 | 0.751 (1.400) | 1.55 (5.23) |
| reproj_all | 1 | 185 | 0.295 (0.640) | 0.58 (1.29) |
| reproj_all | 3 | 176 | 0.404 (0.861) | 0.89 (2.11) |
| reproj_all | 10 | 62 | 0.710 (1.389) | 1.68 (4.67) |
| essential | 1 | 179 | 0.728 (1.932) | - |
| essential | 3 | 176 | 0.843 (2.713) | - |
| essential | 10 | 64 | 1.908 (33.630) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 176 | 0.828 | 0.887 | 0.878 | 0.44 |
| kabsch | 10 | 62 | 1.667 | 1.593 | 1.366 | 0.63 |
| reproj | 3 | 176 | 0.657 | 0.832 | 0.664 | 0.38 |
| reproj | 10 | 62 | 1.389 | 1.068 | 1.168 | 0.77 |
| reproj_all | 3 | 176 | 0.673 | 0.820 | 0.623 | 0.43 |
| reproj_all | 10 | 62 | 1.191 | 1.051 | 0.918 | 0.73 |
| essential | 3 | 165 | 2.509 | 2.120 | 2.591 | 0.56 |
| essential | 10 | 45 | 21.894 | 20.890 | 4.065 | 1.06 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 1.85 | 0.77 | 1.46 / 0.61 | 0.332 | 1.19 | 0.59 |
| Y_reproj | 1.53 | 0.65 | 0.89 / 0.46 | 0.232 | 1.01 | 0.55 |
| Y_reproj_all | 1.43 | 0.62 | 0.87 / 0.46 | 0.208 | 1.03 | 0.56 |
| Y_stored | 1.85 | 0.77 | 1.46 / 0.61 | 0.332 | 1.19 | 0.59 |
| NF_final | 2.39 | 0.45 | 0.62 / 0.35 | 0.322 | -0.32 | 0.05 |

## E. placement error by depth: Y_stored (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 6.6 | 23 % | 6.4 | 12.8 |
| 0.50-0.75 | 4.2 % | 8.5 | 9 % | 6.6 | 9.5 |
| 0.75-1.00 | 10.1 % | 4.6 | 26 % | 6.1 | 6.0 |
| 1.00-1.25 | 13.5 % | 3.6 | 38 % | 6.1 | 6.0 |
| 1.25-1.50 | 14.8 % | 3.4 | 42 % | 5.2 | 5.0 |
| 1.50-2.00 | 28.4 % | 3.5 | 39 % | 4.9 | 4.4 |
| 2.00-2.50 | 17.0 % | 3.5 | 39 % | 4.8 | 3.7 |
| 2.50-3.00 | 6.9 % | 3.7 | 34 % | 4.8 | 3.0 |
| 3.00-4.00 | 3.5 % | 4.7 | 24 % | 5.7 | 2.2 |
| 4.00-5.00 | 1.7 % | 5.6 | 12 % | 6.0 | 1.4 |

### F. selection rules: Y_stored (base rate 35 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 37 % | 34 % | 3.6 / 3.9 | 1 % |
| far_2m | 29 % | 34 % | 36 % | 3.7 / 3.7 | 6 % |
| far_3m | 5 % | 20 % | 36 % | 5.0 / 3.7 | 33 % |
| near_feature_depth_30pct | 75 % | 38 % | 28 % | 3.5 / 4.5 | 66 % |
| depth_consistent_half_votes | 93 % | 36 % | 31 % | 3.7 / 4.0 | 30 % |

## E. placement error by depth: Y_kabsch (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 6.6 | 23 % | 6.4 | 12.8 |
| 0.50-0.75 | 4.2 % | 8.5 | 9 % | 6.6 | 9.5 |
| 0.75-1.00 | 10.1 % | 4.6 | 26 % | 6.1 | 6.0 |
| 1.00-1.25 | 13.5 % | 3.6 | 38 % | 6.1 | 6.0 |
| 1.25-1.50 | 14.8 % | 3.4 | 42 % | 5.2 | 5.0 |
| 1.50-2.00 | 28.4 % | 3.5 | 39 % | 4.9 | 4.4 |
| 2.00-2.50 | 17.0 % | 3.5 | 39 % | 4.8 | 3.7 |
| 2.50-3.00 | 6.9 % | 3.7 | 34 % | 4.8 | 3.0 |
| 3.00-4.00 | 3.5 % | 4.7 | 24 % | 5.7 | 2.2 |
| 4.00-5.00 | 1.7 % | 5.6 | 12 % | 6.0 | 1.4 |

### F. selection rules: Y_kabsch (base rate 35 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 37 % | 34 % | 3.6 / 3.9 | 1 % |
| far_2m | 29 % | 34 % | 36 % | 3.7 / 3.7 | 6 % |
| far_3m | 5 % | 20 % | 36 % | 5.0 / 3.7 | 33 % |
| near_feature_depth_30pct | 75 % | 38 % | 28 % | 3.5 / 4.5 | 66 % |
| depth_consistent_half_votes | 93 % | 36 % | 31 % | 3.7 / 4.0 | 30 % |

## E. placement error by depth: Y_reproj (median 3.5 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 6.2 | 16 % | 6.9 | 9.2 |
| 0.50-0.75 | 4.2 % | 3.7 | 41 % | 5.8 | 6.8 |
| 0.75-1.00 | 10.1 % | 2.9 | 51 % | 5.5 | 6.3 |
| 1.00-1.25 | 13.5 % | 3.2 | 45 % | 5.2 | 5.5 |
| 1.25-1.50 | 14.8 % | 3.5 | 37 % | 4.9 | 4.4 |
| 1.50-2.00 | 28.4 % | 3.7 | 33 % | 4.4 | 3.6 |
| 2.00-2.50 | 17.0 % | 3.5 | 39 % | 4.5 | 3.1 |
| 2.50-3.00 | 6.9 % | 3.3 | 43 % | 5.0 | 2.7 |
| 3.00-4.00 | 3.5 % | 4.2 | 32 % | 5.7 | 1.9 |
| 4.00-5.00 | 1.7 % | 3.9 | 36 % | 4.7 | 1.2 |

### F. selection rules: Y_reproj (base rate 39 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 36 % | 43 % | 3.6 / 3.3 | 1 % |
| far_2m | 29 % | 39 % | 39 % | 3.5 / 3.5 | 6 % |
| far_3m | 5 % | 33 % | 39 % | 4.1 / 3.5 | 33 % |
| near_feature_depth_30pct | 75 % | 40 % | 34 % | 3.4 / 4.0 | 66 % |
| depth_consistent_half_votes | 93 % | 39 % | 36 % | 3.5 / 3.7 | 30 % |

## E. placement error by depth: Y_reproj_all (median 3.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.5 | 16 % | 6.3 | 8.6 |
| 0.50-0.75 | 4.2 % | 4.3 | 30 % | 5.7 | 6.3 |
| 0.75-1.00 | 10.1 % | 3.1 | 48 % | 4.9 | 5.6 |
| 1.00-1.25 | 13.5 % | 3.1 | 47 % | 4.7 | 5.1 |
| 1.25-1.50 | 14.8 % | 3.3 | 43 % | 4.5 | 4.1 |
| 1.50-2.00 | 28.4 % | 3.4 | 37 % | 4.0 | 3.2 |
| 2.00-2.50 | 17.0 % | 3.2 | 44 % | 4.2 | 2.8 |
| 2.50-3.00 | 6.9 % | 3.2 | 45 % | 4.6 | 2.5 |
| 3.00-4.00 | 3.5 % | 4.0 | 31 % | 5.4 | 1.8 |
| 4.00-5.00 | 1.7 % | 4.0 | 32 % | 4.6 | 1.0 |

### F. selection rules: Y_reproj_all (base rate 42 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 40 % | 44 % | 3.4 / 3.3 | 1 % |
| far_2m | 29 % | 42 % | 42 % | 3.3 / 3.3 | 6 % |
| far_3m | 5 % | 31 % | 42 % | 4.0 / 3.3 | 33 % |
| near_feature_depth_30pct | 75 % | 43 % | 37 % | 3.3 / 3.7 | 66 % |
| depth_consistent_half_votes | 93 % | 42 % | 39 % | 3.3 / 3.5 | 30 % |

## E. placement error by depth: NF_final (median 6.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 9.6 | 0 % | 3.7 | 6.3 |
| 0.50-0.75 | 4.2 % | 10.4 | 1 % | 3.7 | 9.3 |
| 0.75-1.00 | 10.1 % | 8.8 | 2 % | 3.4 | 7.0 |
| 1.00-1.25 | 13.5 % | 7.8 | 4 % | 3.6 | 5.6 |
| 1.25-1.50 | 14.8 % | 6.9 | 6 % | 4.1 | 4.4 |
| 1.50-2.00 | 28.4 % | 5.5 | 12 % | 4.1 | 3.4 |
| 2.00-2.50 | 17.0 % | 4.9 | 16 % | 3.9 | 2.8 |
| 2.50-3.00 | 6.9 % | 5.2 | 13 % | 3.8 | 2.6 |
| 3.00-4.00 | 3.5 % | 5.4 | 13 % | 4.3 | 2.3 |
| 4.00-5.00 | 1.7 % | 5.8 | 8 % | 4.3 | 2.2 |

### F. selection rules: NF_final (base rate 9 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 13 % | 4 % | 5.3 / 8.0 | 1 % |
| far_2m | 29 % | 14 % | 7 % | 5.1 / 6.9 | 7 % |
| far_3m | 5 % | 12 % | 9 % | 5.5 / 6.3 | 34 % |
| near_feature_depth_30pct | 75 % | 10 % | 9 % | 6.3 / 6.2 | 66 % |
| depth_consistent_half_votes | 93 % | 9 % | 10 % | 6.3 / 5.7 | 28 % |
