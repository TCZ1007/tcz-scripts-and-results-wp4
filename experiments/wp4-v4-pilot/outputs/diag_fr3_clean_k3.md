# diag fr3 fr3_clean k3

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 185 | 0.445 (0.916) | 1.11 (2.49) |
| kabsch | 3 | 176 | 0.653 (1.208) | 1.71 (2.97) |
| kabsch | 10 | 61 | 1.081 (2.371) | 3.06 (7.83) |
| reproj | 1 | 185 | 0.303 (0.740) | 0.63 (1.47) |
| reproj | 3 | 176 | 0.386 (0.870) | 0.86 (2.04) |
| reproj | 10 | 61 | 0.720 (1.404) | 1.59 (4.99) |
| reproj_all | 1 | 185 | 0.297 (0.640) | 0.58 (1.29) |
| reproj_all | 3 | 176 | 0.396 (0.873) | 0.89 (2.11) |
| reproj_all | 10 | 61 | 0.693 (1.376) | 1.66 (4.71) |
| essential | 1 | 179 | 0.728 (1.932) | - |
| essential | 3 | 176 | 0.843 (2.713) | - |
| essential | 10 | 64 | 1.908 (33.630) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 176 | 0.823 | 0.858 | 0.876 | 0.45 |
| kabsch | 10 | 61 | 1.732 | 1.641 | 1.411 | 0.64 |
| reproj | 3 | 176 | 0.644 | 0.817 | 0.660 | 0.38 |
| reproj | 10 | 61 | 1.403 | 1.081 | 1.187 | 0.76 |
| reproj_all | 3 | 176 | 0.658 | 0.807 | 0.613 | 0.42 |
| reproj_all | 10 | 61 | 1.202 | 1.052 | 0.911 | 0.75 |
| essential | 3 | 165 | 2.509 | 2.120 | 2.591 | 0.56 |
| essential | 10 | 45 | 21.894 | 20.890 | 4.065 | 1.06 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 1.81 | 0.76 | 1.42 / 0.62 | 0.316 | 1.15 | 0.58 |
| Y_reproj | 1.50 | 0.65 | 0.89 / 0.47 | 0.218 | 1.00 | 0.53 |
| Y_reproj_all | 1.39 | 0.61 | 0.86 / 0.46 | 0.195 | 1.02 | 0.54 |
| Y_stored | 1.81 | 0.76 | 1.42 / 0.62 | 0.316 | 1.15 | 0.58 |
| NF_final | 2.33 | 0.46 | 0.62 / 0.35 | 0.319 | -0.25 | 0.03 |

## E. placement error by depth: Y_stored (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.2 | 6 % | 6.1 | 11.5 |
| 0.50-0.75 | 4.2 % | 7.5 | 10 % | 6.5 | 8.5 |
| 0.75-1.00 | 10.1 % | 4.3 | 27 % | 6.0 | 5.8 |
| 1.00-1.25 | 13.5 % | 3.6 | 38 % | 6.1 | 5.9 |
| 1.25-1.50 | 14.8 % | 3.4 | 39 % | 5.1 | 5.0 |
| 1.50-2.00 | 28.4 % | 3.6 | 37 % | 4.7 | 4.4 |
| 2.00-2.50 | 17.0 % | 3.6 | 36 % | 4.6 | 3.6 |
| 2.50-3.00 | 6.9 % | 3.7 | 32 % | 4.6 | 2.9 |
| 3.00-4.00 | 3.5 % | 4.7 | 23 % | 5.9 | 2.2 |
| 4.00-5.00 | 1.7 % | 5.5 | 14 % | 6.0 | 1.3 |

### F. selection rules: Y_stored (base rate 34 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 34 % | 33 % | 3.7 / 3.8 | 1 % |
| far_2m | 29 % | 32 % | 34 % | 3.8 / 3.7 | 6 % |
| far_3m | 5 % | 20 % | 35 % | 4.9 / 3.7 | 33 % |
| near_feature_depth_30pct | 75 % | 36 % | 27 % | 3.6 / 4.5 | 66 % |
| depth_consistent_half_votes | 93 % | 34 % | 31 % | 3.7 / 4.0 | 29 % |

## E. placement error by depth: Y_kabsch (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.2 | 6 % | 6.1 | 11.5 |
| 0.50-0.75 | 4.2 % | 7.5 | 10 % | 6.5 | 8.5 |
| 0.75-1.00 | 10.1 % | 4.3 | 27 % | 6.0 | 5.8 |
| 1.00-1.25 | 13.5 % | 3.6 | 38 % | 6.1 | 5.9 |
| 1.25-1.50 | 14.8 % | 3.4 | 39 % | 5.1 | 5.0 |
| 1.50-2.00 | 28.4 % | 3.6 | 37 % | 4.7 | 4.4 |
| 2.00-2.50 | 17.0 % | 3.6 | 36 % | 4.6 | 3.6 |
| 2.50-3.00 | 6.9 % | 3.7 | 32 % | 4.6 | 2.9 |
| 3.00-4.00 | 3.5 % | 4.7 | 23 % | 5.9 | 2.2 |
| 4.00-5.00 | 1.7 % | 5.5 | 14 % | 6.0 | 1.3 |

### F. selection rules: Y_kabsch (base rate 34 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 34 % | 33 % | 3.7 / 3.8 | 1 % |
| far_2m | 29 % | 32 % | 34 % | 3.8 / 3.7 | 6 % |
| far_3m | 5 % | 20 % | 35 % | 4.9 / 3.7 | 33 % |
| near_feature_depth_30pct | 75 % | 36 % | 27 % | 3.6 / 4.5 | 66 % |
| depth_consistent_half_votes | 93 % | 34 % | 31 % | 3.7 / 4.0 | 29 % |

## E. placement error by depth: Y_reproj (median 3.5 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 6.0 | 16 % | 7.0 | 9.0 |
| 0.50-0.75 | 4.2 % | 3.6 | 42 % | 5.7 | 6.9 |
| 0.75-1.00 | 10.1 % | 3.0 | 50 % | 5.4 | 6.1 |
| 1.00-1.25 | 13.5 % | 3.3 | 45 % | 5.0 | 5.3 |
| 1.25-1.50 | 14.8 % | 3.5 | 37 % | 4.7 | 4.2 |
| 1.50-2.00 | 28.4 % | 3.7 | 33 % | 4.3 | 3.5 |
| 2.00-2.50 | 17.0 % | 3.4 | 40 % | 4.4 | 3.1 |
| 2.50-3.00 | 6.9 % | 3.2 | 46 % | 4.7 | 2.6 |
| 3.00-4.00 | 3.5 % | 4.0 | 36 % | 5.3 | 1.8 |
| 4.00-5.00 | 1.7 % | 3.8 | 40 % | 4.5 | 1.2 |

### F. selection rules: Y_reproj (base rate 40 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 37 % | 43 % | 3.6 / 3.3 | 1 % |
| far_2m | 29 % | 41 % | 39 % | 3.4 / 3.5 | 6 % |
| far_3m | 5 % | 37 % | 40 % | 4.0 / 3.5 | 33 % |
| near_feature_depth_30pct | 75 % | 41 % | 35 % | 3.4 / 4.0 | 66 % |
| depth_consistent_half_votes | 93 % | 40 % | 38 % | 3.5 / 3.6 | 29 % |

## E. placement error by depth: Y_reproj_all (median 3.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.3 | 16 % | 6.5 | 8.2 |
| 0.50-0.75 | 4.2 % | 4.1 | 33 % | 5.7 | 6.3 |
| 0.75-1.00 | 10.1 % | 3.1 | 48 % | 4.9 | 5.6 |
| 1.00-1.25 | 13.5 % | 3.2 | 47 % | 4.6 | 5.1 |
| 1.25-1.50 | 14.8 % | 3.2 | 44 % | 4.3 | 4.0 |
| 1.50-2.00 | 28.4 % | 3.4 | 39 % | 3.9 | 3.1 |
| 2.00-2.50 | 17.0 % | 3.1 | 46 % | 4.0 | 2.7 |
| 2.50-3.00 | 6.9 % | 3.1 | 48 % | 4.4 | 2.3 |
| 3.00-4.00 | 3.5 % | 3.8 | 34 % | 5.1 | 1.7 |
| 4.00-5.00 | 1.7 % | 3.8 | 33 % | 4.4 | 1.0 |

### F. selection rules: Y_reproj_all (base rate 43 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 42 % | 45 % | 3.3 / 3.2 | 1 % |
| far_2m | 29 % | 45 % | 43 % | 3.2 / 3.3 | 6 % |
| far_3m | 5 % | 34 % | 44 % | 3.8 / 3.3 | 33 % |
| near_feature_depth_30pct | 75 % | 45 % | 38 % | 3.2 / 3.6 | 66 % |
| depth_consistent_half_votes | 93 % | 43 % | 41 % | 3.3 / 3.4 | 30 % |

## E. placement error by depth: NF_final (median 6.1 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.2 | 1 % | 3.4 | 3.1 |
| 0.50-0.75 | 4.2 % | 10.4 | 2 % | 3.3 | 9.6 |
| 0.75-1.00 | 10.1 % | 8.6 | 2 % | 3.6 | 7.1 |
| 1.00-1.25 | 13.5 % | 7.6 | 4 % | 3.7 | 5.7 |
| 1.25-1.50 | 14.8 % | 6.7 | 7 % | 4.2 | 4.3 |
| 1.50-2.00 | 28.4 % | 5.4 | 13 % | 4.1 | 3.3 |
| 2.00-2.50 | 17.0 % | 4.9 | 18 % | 4.0 | 2.6 |
| 2.50-3.00 | 6.9 % | 5.0 | 16 % | 3.9 | 2.2 |
| 3.00-4.00 | 3.5 % | 5.3 | 17 % | 4.3 | 2.1 |
| 4.00-5.00 | 1.7 % | 5.7 | 11 % | 4.2 | 2.2 |

### F. selection rules: NF_final (base rate 10 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 15 % | 4 % | 5.2 / 7.8 | 1 % |
| far_2m | 29 % | 17 % | 8 % | 5.0 / 6.7 | 7 % |
| far_3m | 5 % | 15 % | 10 % | 5.5 / 6.1 | 34 % |
| near_feature_depth_30pct | 75 % | 10 % | 11 % | 6.1 / 6.0 | 66 % |
| depth_consistent_half_votes | 93 % | 10 % | 12 % | 6.1 / 5.6 | 28 % |
