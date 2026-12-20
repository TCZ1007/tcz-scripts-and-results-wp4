# diag fr3 fr3_clean k5

Kabsch edges reproduce the stored edges_solve.npz: True

## A. edge error against the reference, median (p90)

| estimator | gap | n | rotation (deg) | translation (cm) |
|---|---|---|---|---|
| kabsch | 1 | 185 | 0.437 (0.924) | 1.13 (2.49) |
| kabsch | 3 | 176 | 0.621 (1.265) | 1.66 (3.14) |
| kabsch | 10 | 63 | 0.997 (2.308) | 3.00 (7.11) |
| reproj | 1 | 185 | 0.308 (0.744) | 0.65 (1.42) |
| reproj | 3 | 176 | 0.386 (0.844) | 0.85 (2.06) |
| reproj | 10 | 63 | 0.752 (1.399) | 1.59 (5.15) |
| reproj_all | 1 | 185 | 0.299 (0.650) | 0.58 (1.30) |
| reproj_all | 3 | 176 | 0.396 (0.861) | 0.90 (2.11) |
| reproj_all | 10 | 63 | 0.724 (1.375) | 1.75 (4.63) |
| essential | 1 | 179 | 0.728 (1.932) | - |
| essential | 3 | 176 | 0.843 (2.713) | - |
| essential | 10 | 64 | 1.908 (33.630) | - |

## B. loop consistency (no reference): chain of gap-1 edges vs the direct edge, rotation RMS (deg)

| estimator | gap | cycles | cycle | direct vs ref | chain vs ref | ratio |
|---|---|---|---|---|---|---|
| kabsch | 3 | 176 | 0.834 | 0.876 | 0.879 | 0.45 |
| kabsch | 10 | 63 | 1.535 | 1.419 | 1.379 | 0.60 |
| reproj | 3 | 176 | 0.659 | 0.831 | 0.667 | 0.38 |
| reproj | 10 | 63 | 1.375 | 1.061 | 1.187 | 0.75 |
| reproj_all | 3 | 176 | 0.675 | 0.821 | 0.621 | 0.43 |
| reproj_all | 10 | 63 | 1.179 | 1.036 | 0.923 | 0.72 |
| essential | 3 | 165 | 2.509 | 2.120 | 2.591 | 0.56 |
| essential | 10 | 45 | 21.894 | 20.890 | 4.065 | 1.06 |

ratio near 1: estimator errors independent; near 0: the error against the reference is common to both paths.

## C/D. trajectories against the reference

| poses | centre RMSE (cm) | rot RMS (deg) | RPE1 (cm / deg) | mean cam-frame rot (deg) | pivot depth (m) | pivot explains |
|---|---|---|---|---|---|---|
| Y_kabsch | 1.83 | 0.77 | 1.46 / 0.62 | 0.307 | 1.18 | 0.61 |
| Y_reproj | 1.52 | 0.65 | 0.89 / 0.46 | 0.236 | 1.00 | 0.54 |
| Y_reproj_all | 1.41 | 0.61 | 0.86 / 0.45 | 0.212 | 1.02 | 0.55 |
| Y_stored | 1.83 | 0.77 | 1.46 / 0.62 | 0.307 | 1.18 | 0.61 |
| NF_final | 2.24 | 0.45 | 0.62 / 0.34 | 0.322 | -0.32 | 0.06 |

## E. placement error by depth: Y_stored (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.9 | 4 % | 4.5 | 14.3 |
| 0.50-0.75 | 4.2 % | 8.0 | 9 % | 6.5 | 9.3 |
| 0.75-1.00 | 10.1 % | 4.4 | 27 % | 5.9 | 5.7 |
| 1.00-1.25 | 13.5 % | 3.5 | 40 % | 6.0 | 5.9 |
| 1.25-1.50 | 14.8 % | 3.3 | 43 % | 5.1 | 5.1 |
| 1.50-2.00 | 28.4 % | 3.4 | 39 % | 4.8 | 4.3 |
| 2.00-2.50 | 17.0 % | 3.6 | 37 % | 5.0 | 3.7 |
| 2.50-3.00 | 6.9 % | 3.7 | 34 % | 5.0 | 3.1 |
| 3.00-4.00 | 3.5 % | 4.9 | 23 % | 6.0 | 2.1 |
| 4.00-5.00 | 1.7 % | 5.6 | 13 % | 6.3 | 1.3 |

### F. selection rules: Y_stored (base rate 36 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 36 % | 35 % | 3.6 / 3.8 | 1 % |
| far_2m | 29 % | 33 % | 37 % | 3.8 / 3.6 | 6 % |
| far_3m | 5 % | 20 % | 36 % | 5.1 / 3.6 | 33 % |
| near_feature_depth_30pct | 75 % | 38 % | 28 % | 3.5 / 4.6 | 66 % |
| depth_consistent_half_votes | 93 % | 36 % | 32 % | 3.7 / 4.1 | 29 % |

## E. placement error by depth: Y_kabsch (median 3.7 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.9 | 4 % | 4.5 | 14.3 |
| 0.50-0.75 | 4.2 % | 8.0 | 9 % | 6.5 | 9.3 |
| 0.75-1.00 | 10.1 % | 4.4 | 27 % | 5.9 | 5.7 |
| 1.00-1.25 | 13.5 % | 3.5 | 40 % | 6.0 | 5.9 |
| 1.25-1.50 | 14.8 % | 3.3 | 43 % | 5.1 | 5.1 |
| 1.50-2.00 | 28.4 % | 3.4 | 39 % | 4.8 | 4.3 |
| 2.00-2.50 | 17.0 % | 3.6 | 37 % | 5.0 | 3.7 |
| 2.50-3.00 | 6.9 % | 3.7 | 34 % | 5.0 | 3.1 |
| 3.00-4.00 | 3.5 % | 4.9 | 23 % | 6.0 | 2.1 |
| 4.00-5.00 | 1.7 % | 5.6 | 13 % | 6.3 | 1.3 |

### F. selection rules: Y_kabsch (base rate 36 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 36 % | 35 % | 3.6 / 3.8 | 1 % |
| far_2m | 29 % | 33 % | 37 % | 3.8 / 3.6 | 6 % |
| far_3m | 5 % | 20 % | 36 % | 5.1 / 3.6 | 33 % |
| near_feature_depth_30pct | 75 % | 38 % | 28 % | 3.5 / 4.6 | 66 % |
| depth_consistent_half_votes | 93 % | 36 % | 32 % | 3.7 / 4.1 | 29 % |

## E. placement error by depth: Y_reproj (median 3.5 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 6.0 | 16 % | 6.2 | 9.0 |
| 0.50-0.75 | 4.2 % | 3.7 | 40 % | 5.8 | 6.8 |
| 0.75-1.00 | 10.1 % | 3.0 | 51 % | 5.3 | 6.3 |
| 1.00-1.25 | 13.5 % | 3.2 | 45 % | 5.1 | 5.4 |
| 1.25-1.50 | 14.8 % | 3.5 | 37 % | 4.8 | 4.4 |
| 1.50-2.00 | 28.4 % | 3.8 | 32 % | 4.4 | 3.6 |
| 2.00-2.50 | 17.0 % | 3.6 | 37 % | 4.4 | 3.1 |
| 2.50-3.00 | 6.9 % | 3.3 | 43 % | 4.9 | 2.7 |
| 3.00-4.00 | 3.5 % | 4.1 | 32 % | 5.5 | 1.9 |
| 4.00-5.00 | 1.7 % | 3.9 | 37 % | 4.6 | 1.2 |

### F. selection rules: Y_reproj (base rate 39 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 35 % | 43 % | 3.7 / 3.3 | 1 % |
| far_2m | 29 % | 38 % | 39 % | 3.5 / 3.5 | 6 % |
| far_3m | 5 % | 34 % | 39 % | 4.1 / 3.5 | 33 % |
| near_feature_depth_30pct | 75 % | 40 % | 34 % | 3.4 / 4.0 | 66 % |
| depth_consistent_half_votes | 93 % | 39 % | 36 % | 3.5 / 3.7 | 30 % |

## E. placement error by depth: Y_reproj_all (median 3.3 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 5.2 | 16 % | 5.9 | 8.6 |
| 0.50-0.75 | 4.2 % | 4.3 | 31 % | 5.7 | 6.4 |
| 0.75-1.00 | 10.1 % | 3.1 | 48 % | 4.8 | 5.6 |
| 1.00-1.25 | 13.5 % | 3.1 | 48 % | 4.6 | 5.1 |
| 1.25-1.50 | 14.8 % | 3.3 | 43 % | 4.4 | 4.1 |
| 1.50-2.00 | 28.4 % | 3.5 | 37 % | 4.0 | 3.2 |
| 2.00-2.50 | 17.0 % | 3.3 | 43 % | 4.1 | 2.7 |
| 2.50-3.00 | 6.9 % | 3.2 | 44 % | 4.5 | 2.4 |
| 3.00-4.00 | 3.5 % | 3.9 | 32 % | 5.2 | 1.8 |
| 4.00-5.00 | 1.7 % | 3.9 | 33 % | 4.6 | 1.0 |

### F. selection rules: Y_reproj_all (base rate 41 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 39 % | 45 % | 3.4 / 3.2 | 1 % |
| far_2m | 29 % | 41 % | 42 % | 3.4 / 3.3 | 6 % |
| far_3m | 5 % | 32 % | 42 % | 3.9 / 3.3 | 33 % |
| near_feature_depth_30pct | 75 % | 43 % | 37 % | 3.3 / 3.7 | 66 % |
| depth_consistent_half_votes | 93 % | 42 % | 39 % | 3.3 / 3.5 | 30 % |

## E. placement error by depth: NF_final (median 6.1 px)

| depth (m) | share | median px | below threshold | rot only px | trans only px |
|---|---|---|---|---|---|
| 0.10-0.50 | 0.0 % | 7.2 | 0 % | 4.1 | 4.8 |
| 0.50-0.75 | 4.2 % | 9.7 | 1 % | 3.2 | 8.7 |
| 0.75-1.00 | 10.1 % | 7.9 | 1 % | 3.6 | 6.4 |
| 1.00-1.25 | 13.5 % | 7.4 | 4 % | 3.7 | 5.3 |
| 1.25-1.50 | 14.8 % | 6.6 | 6 % | 4.0 | 4.1 |
| 1.50-2.00 | 28.4 % | 5.4 | 12 % | 4.0 | 3.2 |
| 2.00-2.50 | 17.0 % | 4.9 | 16 % | 3.9 | 2.6 |
| 2.50-3.00 | 6.9 % | 5.1 | 14 % | 3.9 | 2.3 |
| 3.00-4.00 | 3.5 % | 5.5 | 13 % | 4.3 | 2.1 |
| 4.00-5.00 | 1.7 % | 5.8 | 9 % | 4.3 | 2.1 |

### F. selection rules: NF_final (base rate 9 % below threshold)

| rule | kept | good among kept | good among dropped | median px kept / dropped | surface never kept |
|---|---|---|---|---|---|
| far_1.5m | 57 % | 13 % | 3 % | 5.2 / 7.4 | 1 % |
| far_2m | 29 % | 15 % | 7 % | 5.1 / 6.6 | 7 % |
| far_3m | 5 % | 12 % | 9 % | 5.6 / 6.1 | 34 % |
| near_feature_depth_30pct | 75 % | 9 % | 9 % | 6.1 / 6.1 | 66 % |
| depth_consistent_half_votes | 93 % | 9 % | 10 % | 6.1 / 5.6 | 28 % |
