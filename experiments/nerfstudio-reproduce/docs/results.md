# Results

All numbers come from real runs on this host. Each table names its raw files; paths are relative to
`/home/ryan/ws/vamr/nerfstudio/` unless they start with `/` (the 3dgs workspace is `/home/ryan/ws/vamr/3dgs/`).
The same small files are mirrored in the project repository under `nerfstudio-reproduce/remote-mirror/` (and
`3dgs-reproduce/remote-mirror/` for E0). Derived numbers (differences, counts, correlations) were computed by
`nerfstudio-reproduce/scripts/analyze_results.py` and are listed in `nerfstudio-reproduce/refine-logs/EXPERIMENT_RESULTS.md`. Those two files are in the project
repository on the workstation, not on this host.
How the metrics are computed: [evaluation.md](evaluation.md). Commands and parameters: [training.md](training.md).

**Common conditions.** nerfstudio v1.1.5 (`6b60855`, unmodified) + gsplat 1.4.0 · env `nerfstudio@37fe5e5f` ·
official `tandt_db` *truck*, 251 images at 979×546 · 219 train / 32 test, the same 32 test views as E0 in every
run (checked) · nerfstudio default seed 42 · RTX 4060 Ti 16 GB. **Each configuration was run once**; N0b is the
only repeat.

| Run | Role here |
|---|---|
| E0 (`E0_truck_default`, 3dgs workspace) | Reference: official 3DGS `54c035f`, defaults, 30k iterations, seed 0 |
| **N0** (`N0_truck_default`) | **Main result**: splatfacto, defaults, 30k steps |
| N0b (`N0b_truck_rerun`) | One rerun of N0, same command and seed |
| N2 (`N2_truck_camopt`) | N0 + `camera-optimizer.mode SO3xR3` |
| M0_smoke, M0a, E0_gt_sensitivity | Pipeline checks / the E0 row of the sensitivity table; M0 numbers are not results |

## 1. Summary

- **PSNR: on par, direction not determined.** N0 − E0 = −0.0091 dB on the main protocol. That is smaller than
  the one same-seed rerun difference on each side (N0b − N0 = −0.0365 dB; E0b − E0 = −0.0528 dB), and it becomes
  +0.0155 dB when both are scored against the libjpeg-turbo GT.
- **SSIM and LPIPS-VGG: N0 slightly worse, consistently.** −0.00591 and +0.01415 on the main protocol; the same
  sign under the turbo GT, for N0b, and in 28/32 views. No cause is assigned (§9, [discussion.md](discussion.md)).
- **Per view the two implementations differ more than the averages suggest.** Per-view PSNR differences have a
  spread of 0.526 dB across views and cancel out in the mean; the pattern repeats in the rerun.
- **Cost: N0 uses fewer Gaussians (572,691 vs 2,050,685), less training time and less memory.** The time and
  memory figures are not directly comparable in size (different in-training evaluation and timers); the
  Gaussian count is.
- **N2 (camera optimization) scores lower on all 32 views (−0.6459 dB)**, but its test cameras use the original
  COLMAP poses without test-time alignment, so this is not read as a worse reconstruction.

## 2. Main result (unified evaluation, E0 GT)

**Table 1.** Same 32 views, same 979×546 resolution, same GT pixels (byte copy of E0's GT PNGs), official
`metrics.py` (LPIPS-VGG), renders as lossless PNG.
Sources: `outputs/N0_truck_default/unified/results.json`, `outputs/N0b_truck_rerun/unified/results.json`,
`outputs/E0_gt_sensitivity/e0_gt/results.json` (equal to E0's published
`/home/ryan/ws/vamr/3dgs/outputs/E0_truck_default/results.json`), and
`/home/ryan/ws/vamr/3dgs/outputs/E0b_truck_curves/results.json`.

| | PSNR ↑ | SSIM ↑ | LPIPS-VGG ↓ |
|---|---|---|---|
| E0 (official 3DGS) | 25.4392 | 0.88076 | 0.14329 |
| **N0 (splatfacto)** | **25.4301** | **0.87485** | **0.15744** |
| N0 − E0 | −0.0091 dB | −0.00591 | +0.01415 |
| *N0b (one rerun of N0 with the same seed)* | *25.3936* | *0.87497* | *0.15768* |
| *N0b − N0 (one same-seed rerun difference)* | *−0.0365 dB* | *+0.00012* | *+0.00024* |
| *For reference: E0b − E0 (official 3DGS, one rerun; E0b `results.json` 25.3864 / 0.88065 / 0.14299)* | *−0.0528 dB* | *−0.00011* | *−0.00030* |

- N0b − N0 and E0b − E0 are **the difference of one same-seed rerun** each, not a variance or a standard
  deviation. One rerun per side cannot estimate the run-to-run spread.
- E0b differs from E0 only by extra in-training evaluations (`--test_iterations`); see the 3dgs workspace docs.
- N0 − E0 is the combined result of several system differences that were not isolated
  ([discussion.md §1](discussion.md#1-differences-from-official-3dgs)).

## 3. GT decoder sensitivity (2×2)

**Table 2.** Official `metrics.py`, LPIPS-VGG; PSNR / SSIM / LPIPS. Why there are two GTs: [evaluation.md §3](evaluation.md#3-which-gt-pixels-decision-d3).
Sources: `outputs/E0_gt_sensitivity/{e0_gt,turbo_gt}/results.json`,
`outputs/N0_truck_default/{unified,unified_gt_turbo}/results.json`.

| | E0 GT (IJG libjpeg 9; main table) | turbo GT (libjpeg-turbo; nerfstudio env decode) | turbo − E0 GT |
|---|---|---|---|
| E0 | 25.4392 / 0.88076 / 0.14329 | 25.4672 / 0.88427 / 0.14118 | +0.0280 / +0.00351 / −0.00211 |
| N0 | 25.4301 / 0.87485 / 0.15744 | 25.4826 / 0.87952 / 0.15381 | +0.0526 / +0.00467 / −0.00362 |
| **N0 − E0** | **−0.0091 / −0.00591 / +0.01415** | **+0.0155 / −0.00476 / +0.01263** | — |

| Metric | N0 − E0 (E0 GT) | N0 − E0 (turbo GT) | Same sign? |
|---|---|---|---|
| PSNR | −0.0091 dB | +0.0155 dB | **No** (sign flips) |
| SSIM | −0.00591 | −0.00476 | Yes (N0 lower under both) |
| LPIPS-VGG | +0.01415 | +0.01263 | Yes (N0 higher, i.e. worse, under both) |

- For reference, N0b − E0 is −0.0456 / −0.00579 / +0.01439 under E0 GT and −0.0208 / −0.00462 / +0.01287 under
  turbo GT; with N0b the PSNR sign does not flip.
- The GT swap moves N0's PSNR more than E0's (+0.0526 vs +0.0280 dB). N0 trained on turbo-decoded images; a
  "decoder match between training and evaluation" reading fits this, but it was **not tested**.
- The two GTs differ in 32/32 views, 61.5% of pixels on average, mean |Δ| 0.665 levels, max 42 levels
  (`logs/train/N0_truck_default/summary.json`, `turbo_vs_e0_gt_pixels`).

## 4. Per-view comparison

**Table 3.** N0 vs E0, E0 GT; the same PNG index is the same view. Δ = N0 − E0; "better" = higher PSNR/SSIM or
lower LPIPS. Sources: `per_view.json` next to each `results.json` of §2; view names
`logs/train/N0_truck_default/names.txt`.

| Metric | Mean Δ | Median Δ | SD of Δ across views | Min Δ (view) | Max Δ (view) | N0 better / worse |
|---|---|---|---|---|---|---|
| PSNR | −0.009 dB | −0.026 dB | 0.526 dB | −0.852 (000001) | +1.536 (000049) | 15 / 17 |
| SSIM | −0.0059 | −0.0060 | 0.0056 | −0.0131 (000017) | +0.0120 (000121) | 4 / 28 |
| LPIPS | +0.0142 | +0.0172 | 0.0117 | −0.0078 (000081) | +0.0355 (000145) | 4 / 28 |

The same summary for other pairs (SD = spread across the 32 views of the per-view differences, not run-to-run variance):

| Pair | PSNR mean Δ / SD / better·worse | SSIM better·worse | LPIPS better·worse | Mean per-view \|Δ\| PSNR / SSIM / LPIPS |
|---|---|---|---|---|
| N0 − E0 (E0 GT) | −0.009 / 0.526 / 15·17 | 4·28 | 4·28 | 0.409 / 0.0070 / 0.0152 |
| N0 − E0 (turbo GT) | +0.015 / 0.527 / 16·16 | 5·27 | 4·28 | — |
| N0b − E0 (E0 GT) | −0.046 / 0.525 / 14·18 | 4·28 | 4·28 | — |
| N0b − N0 (E0 GT) | −0.036 / 0.155 / 11·21 | 20·12 | 12·20 | 0.119 / 0.0011 / 0.0015 |

Per view, N0 − E0 and N0b − E0 have the same sign in PSNR 29/32, SSIM 32/32, LPIPS 30/32 views.
Per-view Pearson r: PSNR(N0, E0) 0.906, SSIM 0.965, LPIPS 0.886; for comparison PSNR(N0b, N0) 0.992.

Reading: the average PSNR difference is near zero because positive and negative per-view differences cancel
(mean |Δ| 0.409 dB per view, against 0.119 dB between N0b and N0); the per-view pattern repeats in the rerun.
An average within the rerun difference therefore does not mean the renders are interchangeable.

![Per-view PSNR](figures/fig2_per_view_psnr_n0_vs_e0.png)

**Figure 2.** Per-view PSNR of splatfacto vs official 3DGS on the 32 test views (official `metrics.py`, E0 GT;
one point per view). Filled: N0; open: N0b (one same-seed rerun). Dashed: y = x. Circled: the three views of
Figure 1. Mean N0 − E0 = −0.009 dB, N0 higher on 15 and lower on 17 views.

![Views](figures/fig1_views_gt_e0_n0.png)

**Figure 1.** Three of the 32 test views, chosen by the per-view PSNR difference N0 − E0: the largest
(000049.jpg = render 00006.png, +1.536 dB), the one closest to the median of the 32 differences (000089.jpg =
00011.png, −0.003 dB; median −0.026 dB; 000089 and 000209 at −0.050 dB are equally close, the lower render index
was taken) and the smallest (000001.jpg = 00000.png, −0.852 dB). Columns: GT (E0's GT PNG), E0 render, N0 render,
and per-pixel |render − GT| averaged over RGB (one colour scale for all error panels, capped at the 99.5th
percentile of their pixels, 0.263). The views are chosen by the result, so they show extremes, not typical
behaviour.

<details><summary>Full per-view table (32 views)</summary>

| # | View | E0 PSNR | N0 PSNR | Δ | E0 SSIM | N0 SSIM | Δ | E0 LPIPS | N0 LPIPS | Δ | N0b−N0 PSNR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 00000 | 000001.jpg | 26.716 | 25.864 | -0.852 | 0.9156 | 0.9036 | -0.0120 | 0.1085 | 0.1278 | +0.0193 | +0.171 |
| 00001 | 000009.jpg | 26.130 | 25.993 | -0.136 | 0.9071 | 0.9022 | -0.0049 | 0.1088 | 0.1269 | +0.0181 | -0.238 |
| 00002 | 000017.jpg | 25.564 | 24.899 | -0.665 | 0.8777 | 0.8646 | -0.0131 | 0.0996 | 0.1231 | +0.0235 | +0.013 |
| 00003 | 000025.jpg | 25.647 | 25.976 | +0.329 | 0.8649 | 0.8596 | -0.0053 | 0.1430 | 0.1742 | +0.0312 | -0.107 |
| 00004 | 000033.jpg | 25.917 | 25.697 | -0.219 | 0.8767 | 0.8639 | -0.0128 | 0.1281 | 0.1517 | +0.0237 | -0.015 |
| 00005 | 000041.jpg | 26.272 | 25.932 | -0.340 | 0.8768 | 0.8729 | -0.0039 | 0.1208 | 0.1379 | +0.0171 | -0.034 |
| 00006 | 000049.jpg | 24.942 | 26.477 | +1.536 | 0.8927 | 0.8900 | -0.0027 | 0.1332 | 0.1416 | +0.0084 | -0.109 |
| 00007 | 000057.jpg | 24.367 | 24.590 | +0.223 | 0.8485 | 0.8477 | -0.0008 | 0.1422 | 0.1557 | +0.0135 | -0.091 |
| 00008 | 000065.jpg | 24.245 | 24.322 | +0.077 | 0.8700 | 0.8682 | -0.0018 | 0.1573 | 0.1571 | -0.0003 | +0.130 |
| 00009 | 000073.jpg | 27.711 | 27.335 | -0.376 | 0.9160 | 0.9103 | -0.0057 | 0.1548 | 0.1560 | +0.0012 | -0.344 |
| 00010 | 000081.jpg | 26.012 | 26.015 | +0.003 | 0.8768 | 0.8731 | -0.0037 | 0.1858 | 0.1780 | -0.0078 | +0.024 |
| 00011 | 000089.jpg | 25.313 | 25.311 | -0.003 | 0.8888 | 0.8840 | -0.0048 | 0.1251 | 0.1300 | +0.0049 | -0.000 |
| 00012 | 000097.jpg | 25.393 | 24.979 | -0.414 | 0.8978 | 0.8898 | -0.0081 | 0.1113 | 0.1285 | +0.0173 | -0.044 |
| 00013 | 000105.jpg | 26.260 | 26.397 | +0.137 | 0.9078 | 0.9054 | -0.0024 | 0.1248 | 0.1299 | +0.0051 | -0.280 |
| 00014 | 000113.jpg | 24.609 | 25.094 | +0.485 | 0.8772 | 0.8783 | +0.0011 | 0.1362 | 0.1390 | +0.0028 | +0.031 |
| 00015 | 000121.jpg | 23.306 | 23.993 | +0.687 | 0.8414 | 0.8534 | +0.0120 | 0.1669 | 0.1634 | -0.0035 | -0.027 |
| 00016 | 000129.jpg | 25.431 | 25.790 | +0.359 | 0.8614 | 0.8644 | +0.0030 | 0.1647 | 0.1602 | -0.0046 | -0.010 |
| 00017 | 000137.jpg | 25.080 | 24.464 | -0.616 | 0.8703 | 0.8583 | -0.0120 | 0.1238 | 0.1510 | +0.0272 | -0.099 |
| 00018 | 000145.jpg | 25.600 | 26.243 | +0.643 | 0.8475 | 0.8394 | -0.0081 | 0.1264 | 0.1619 | +0.0355 | -0.207 |
| 00019 | 000153.jpg | 23.501 | 23.760 | +0.259 | 0.8700 | 0.8590 | -0.0110 | 0.1757 | 0.2007 | +0.0250 | -0.079 |
| 00020 | 000161.jpg | 26.793 | 26.088 | -0.704 | 0.8939 | 0.8821 | -0.0118 | 0.1974 | 0.2004 | +0.0031 | -0.008 |
| 00021 | 000169.jpg | 25.321 | 25.126 | -0.195 | 0.8724 | 0.8705 | -0.0019 | 0.1395 | 0.1648 | +0.0253 | -0.045 |
| 00022 | 000177.jpg | 26.934 | 26.708 | -0.225 | 0.8939 | 0.8835 | -0.0105 | 0.1407 | 0.1646 | +0.0238 | +0.099 |
| 00023 | 000185.jpg | 27.327 | 27.665 | +0.338 | 0.9020 | 0.8909 | -0.0111 | 0.1643 | 0.1865 | +0.0222 | -0.051 |
| 00024 | 000193.jpg | 26.742 | 27.034 | +0.292 | 0.8973 | 0.8874 | -0.0099 | 0.1858 | 0.2107 | +0.0249 | +0.136 |
| 00025 | 000201.jpg | 26.358 | 25.771 | -0.587 | 0.8986 | 0.8949 | -0.0037 | 0.1355 | 0.1442 | +0.0087 | -0.057 |
| 00026 | 000209.jpg | 25.266 | 25.216 | -0.050 | 0.8878 | 0.8747 | -0.0131 | 0.1121 | 0.1394 | +0.0273 | +0.278 |
| 00027 | 000217.jpg | 22.011 | 21.432 | -0.579 | 0.8256 | 0.8163 | -0.0094 | 0.1672 | 0.1924 | +0.0252 | +0.151 |
| 00028 | 000225.jpg | 24.644 | 24.765 | +0.121 | 0.8781 | 0.8717 | -0.0064 | 0.1318 | 0.1507 | +0.0188 | -0.286 |
| 00029 | 000233.jpg | 24.111 | 23.991 | -0.120 | 0.8648 | 0.8580 | -0.0068 | 0.1633 | 0.1729 | +0.0097 | -0.357 |
| 00030 | 000241.jpg | 24.843 | 25.744 | +0.901 | 0.8891 | 0.8905 | +0.0015 | 0.1427 | 0.1466 | +0.0039 | +0.106 |
| 00031 | 000249.jpg | 25.690 | 25.089 | -0.601 | 0.8958 | 0.8868 | -0.0089 | 0.1678 | 0.1701 | +0.0023 | +0.184 |

Per-run spread across views (min–max, sample SD with ddof=1): PSNR E0 22.01–27.71 / 1.218; N0 21.43–27.67 / 1.203 (E0's SD corrected 2026-11-19, see the README errata). SSIM E0 0.826–0.916; N0 0.816–0.910. LPIPS E0 0.100–0.197; N0 0.123–0.211.

</details>

## 5. Time, memory and Gaussian count

**Table 4.** Sources: `logs/train/<run>/summary.json` (from `stages.tsv`, `vram.csv`, `gaussians.csv`,
`outputs/<run>/_wrap/train_torch_mem.json`, `ns_eval.json`); E0: `/home/ryan/ws/vamr/3dgs/logs/train/E0_truck_default/summary.json`
and, for E0's summed `iter_time`, the 3dgs project's progress log. nvidia-smi sampled every 500 ms in every run
(idle baseline 91 MiB); torch peak = `max_memory_allocated/reserved` of the training process.
The last column says whether a row can be compared between E0 and N0.

| Item | E0 | N0 | N0b | N2 | Directly comparable? |
|---|---|---|---|---|---|
| Training-time evaluation | 2 (7k, 30k; test and train subsets, `test_evals_from_log` in E0 `summary.json`) | 29 full-test-set (every 1000 steps) + 299 single-image (every 100 steps) | same as N0 | same as N0 | — (this is why the next rows differ in scope) |
| Training saves | 7k, 30k | every 2000 steps (only the latest kept) | same as N0 | same as N0 | — |
| Training wall (s) | 2583.41 (43.1 min) | 906.48 | 909.4 | 960.3 | **No**: the evaluation and save counts differ (E0 also has less evaluation). N vs N: yes |
| Training loop, TB `Train Total` (s) | — | 897.1 | 899.9 | 950.9 | E0 has no counterpart |
| Summed per-step time (s) | 1588 (official `iter_time`, forward + backward only) | 739.5 (`ITER_TRAIN_TIME` with per-step times recovered) | 741.7 | 806.8 | **No**: the two timers cover different code ranges (E0 excludes densification and the optimizer step; what nerfstudio's timer covers was not checked line by line here). N vs N: yes |
| nvidia-smi training peak (MiB) | 8005 (≈iter 13200) | 2121 (≈step 10500) | 2215 (≈step 8800) | 2551 (≈step 100) | Same sampling method, but the 500 ms sampling **misses short spikes**: in N0/N0b, the transient around step 100 was not captured (torch reserved > nvidia-smi peak); N2 did capture it. Evaluation counts also differ |
| torch max_allocated, training (MiB) | 5377.2 | 2190.2 | 2190.2 | 2199.4 | Not limited by sampling; when E0's peak occurred was not recorded; for N0/N0b it occurred by step ~110 (TB `GPU Memory`) |
| torch max_reserved, training (MiB) | 7188.0 | 2220.0 | 2218.0 | 2240.0 | Same as above |
| Final Gaussian count | 2,050,685 | 572,691 | 574,103 | 567,224 | **Yes** (both are counts from the final checkpoint); the densification/culling defaults differ ([discussion.md §1](discussion.md#1-differences-from-official-3dgs)) |
| Official `metrics.py` wall (s) | 39.29 | 39.59 | — | — | Yes (same script, same 32 views) |
| Rendering stage (s) | 93.81 (official `render.py`: loading + 219 train + 32 test views) | 23.67 (our export script, stage wall: loading + 32 test views) | — | — | **No** (different scripts) |
| ns-eval fps | — | 83.5 | 83.3 | 85.5 | E0 has no counterpart |

Summary of what can be said: N0 ends with 27.9% of E0's Gaussians (directly comparable). Every N-series
memory reading is ≤ 2551 MiB against ≥ 5377 MiB for E0, and N0's training wall time (906.48 s) is below E0's
(2583.41 s) although N0 includes more in-training evaluation. So "less time, less memory" holds in direction;
exact ratios are not given. No cause is assigned: the number of Gaussians is one possibility, but densification
defaults, implementation and the resolution schedule were not isolated.

![Training curves](figures/fig3_n0_loss_gaussians.png)

**Figure 3.** N0 training curves from TensorBoard (every 10 steps): training loss (log scale; light = raw, dark =
centred moving mean over 500 steps, display only) and number of Gaussians. Dotted: training-resolution steps of
the defaults (`num_downscales=2`, `resolution_schedule=3000`); dashed: `stop_split_at=15000`. The large drops in
the Gaussian count happen at refinement steps and are consistent with the configured culling schedule; the cause
of each event was not logged. Final count 572,691. Source: `logs/train/N0_truck_default/{loss,gaussians}.csv`, `config.yml`.

![VRAM](figures/fig4_vram_n0_n0b_n2.png)

**Figure 4.** Whole-card GPU memory during the training stage of N0, N0b and N2 (nvidia-smi, 500 ms; time from the
start of the training stage). Dashed: torch `max_memory_reserved` of the training process (a single value; when it
occurred is not recorded). Dotted: idle baseline (91 MiB). ▼: highest sample. In N0 and N0b the reserved maximum
is above every sample, so the sampling missed a transient; N2 has an observed 2551 MiB sample at 15.5 s. These
peaks include nerfstudio's in-training evaluations and are not directly comparable with E0 (8005 MiB).
Source: `logs/train/<run>/{vram.csv,stages.tsv,summary.json}`.

## 6. Same-seed rerun (N0b)

N0b is N0 again: same command, same seed (42), `config.yml` identical apart from name, path and timestamp.
Sources: `logs/train/{N0_truck_default,N0b_truck_rerun}/summary.json`, `outputs/*/unified*/results.json`.

| | N0 | N0b | N0b − N0 |
|---|---|---|---|
| Unified, E0 GT: PSNR / SSIM / LPIPS-VGG | 25.4301 / 0.87485 / 0.15744 | 25.3936 / 0.87497 / 0.15768 | −0.0365 dB / +0.00012 / +0.00024 |
| Unified, turbo GT | 25.4826 / 0.87952 / 0.15381 | 25.4464 / 0.87966 / 0.15405 | −0.0363 / +0.00014 / +0.00023 |
| ns-eval PSNR / SSIM / LPIPS(Alex) | 25.4846 / 0.87901 / 0.10515 | 25.4483 / 0.87918 / 0.10521 | −0.0363 / +0.00017 / +0.00006 |
| Training wall / TB Train Total / summed per-step time (s) | 906.5 / 897.1 / 739.5 | 909.4 / 899.9 / 741.7 | +2.9 / +2.9 / +2.2 |
| nvidia-smi training peak (MiB) | 2121 | 2215 | +94 |
| torch max_allocated / max_reserved, training (MiB) | 2190.2 / 2220.0 | 2190.2 / 2218.0 | 0 / −2 |
| Final Gaussian count | 572,691 | 574,103 | +1,412 (+0.25%) |

- The two runs are not bit-identical: training with the same seed is not bit-reproducible on this GPU (the source
  of the non-determinism was not investigated).
- This is **one same-seed rerun difference**, not a variance estimate. For the official side, E0b − E0 is
  −0.0528 dB and +0.54% Gaussians.
- Per view (E0 GT), N0b − N0 has a mean |Δ| PSNR of 0.119 dB and per-view correlation r = 0.992.

## 7. Camera optimization (N2) — test poses not aligned

**Limitation, stated first.** N2 optimizes the training camera poses (SO3xR3). The test cameras are always
rendered with the original COLMAP poses, and **there is no test-time pose alignment**. If the optimization moves
the training poses (and with them the frame the scene is reconstructed in), the test poses may no longer match
that frame. N2's test metrics therefore mix reconstruction quality with a possible train/test pose mismatch, and
this run cannot separate the two. **The drop below is not read as a worse reconstruction** (not tested).

**Table 5.** Sources: `outputs/N2_truck_camopt/{unified,unified_gt_turbo}/results.json`,
`logs/train/N2_truck_camopt/{summary.json,ns_eval.json}`, and the N0/N0b files of §6.

| | N0 | N0b | N2 | N2 − N0 |
|---|---|---|---|---|
| Unified, E0 GT: PSNR / SSIM / LPIPS-VGG | 25.4301 / 0.87485 / 0.15744 | 25.3936 / 0.87497 / 0.15768 | 24.7842 / 0.85438 / 0.16428 | −0.6459 dB / −0.02047 / +0.00684 |
| Unified, turbo GT | 25.4826 / 0.87952 / 0.15381 | 25.4464 / 0.87966 / 0.15405 | 24.8307 / 0.85891 / 0.16067 | −0.6520 / −0.02060 / +0.00686 |
| ns-eval PSNR / SSIM / LPIPS(Alex) / fps | 25.4846 / 0.87901 / 0.10515 / 83.5 | 25.4483 / 0.87918 / 0.10521 / 83.3 | 24.8324 / 0.85801 / 0.11006 / 85.5 | −0.6522 / −0.02100 / +0.00491 / +2.0 |
| Training wall / TB Train Total / summed per-step time (s) | 906.5 / 897.1 / 739.5 | 909.4 / 899.9 / 741.7 | 960.3 / 950.9 / 806.8 | +53.9 / +53.9 / +67.3 |
| nvidia-smi training peak; torch alloc / reserved (MiB) | 2121; 2190.2 / 2220.0 | 2215; 2190.2 / 2218.0 | 2551; 2199.4 / 2240.0 | +430; +9.2 / +20 |
| Final Gaussian count | 572,691 | 574,103 | 567,224 | −5,467 (−0.95%) |

- Per view (E0 GT, N2 − N0): PSNR mean −0.646 dB, median −0.678, from −1.284 (000185) to −0.010 (000025);
  **N2 lower in 32/32 views**; SSIM lower in 32/32; LPIPS worse in 30/32 (better in 000145, −0.0008, and 000153,
  −0.0003). Per-view r(N2, N0) for PSNR 0.956. The full N2 per-view table is in
  `nerfstudio-reproduce/refine-logs/EXPERIMENT_RESULTS.md` (Table 5).
- The PSNR drop is about 17.7× the N0b − N0 rerun difference.
- What N2 shows: under the default evaluation, turning on SO3xR3 lowers the test metrics on all 32 views. What it
  does not show: that camera optimization makes the reconstruction worse.

**Pose correction** at the final checkpoint, 219 training cameras. Source: the field `raw_se3_6d` (219 × 6,
the stored tangents) of `outputs/N2_truck_camopt/pose_adjustment_per_cam.json` (`scripts/50_export_pose_per_cam.py`).
**The `summary` and `rotation_deg` fields of that file hold the superseded rotation values** (see the correction
below); the rotation row here is computed from `raw_se3_6d` by `nerfstudio-reproduce/figures/gen_fig5_pose.py`
(project repository); no script on this host computes it. To recompute: rotation (deg) = degrees(‖raw_se3_6d[i, 3:6]‖)
in float64, translation (COLMAP units) = ‖raw_se3_6d[i, 0:3]‖ / 0.19107.

| | min | mean | median | max |
|---|---|---|---|---|
| Rotation \|ω\| (deg) | 0.0057 | 0.0306 | 0.0271 | 0.1236 |
| Translation (COLMAP units) | 2.45e-4 | 2.03e-3 | 1.92e-3 | 5.96e-3 |

- Rotation is |ω| of the stored so(3) tangent (`exp_map_SO3xR3` tangent = [t, ω]), computed in float64 from the
  stored float32 values. Translation is |t| divided by the dataparser scale 0.19107 (back to COLMAP units).
- **Correction (2026-11-19).** The rotation statistics written by the collector at run time
  (`logs/train/N2_truck_camopt/run_meta.json`, `camera_pose_adjustment`: min 0.0, mean 0.0257, median 0.0280,
  max 0.1219 degrees) came from `acos((trace − 1)/2)` in float32, which near cos = 1 takes only a few discrete
  values (11 distinct over 219 cameras, 68 exactly 0). They are superseded by the row above. Translation is
  unaffected. `collect_run.py` was not changed; a future camera-optimization run would repeat this.
- COLMAP units have no metric scale; the translations were not compared with the scene size.

![Pose correction](figures/fig5_n2_pose_correction.png)

**Figure 5.** N2: per-training-camera pose correction at the final checkpoint (n = 219). Left: rotation |ω| in
degrees; right: translation |t| in COLMAP units. Solid / dashed: mean / median. Test views are rendered with the
original COLMAP poses (no test-time alignment), so this figure does not explain the N2 test-metric drop.

## 8. Appendix: nerfstudio's own `ns-eval`

Separate from everything above and never mixed with it. PSNR from torchmetrics on float images, SSIM from
`pytorch_msssim`, LPIPS with **AlexNet** (not comparable with LPIPS-VGG); GT = libjpeg-turbo decode.
Source: `logs/train/<run>/ns_eval.json`; check 13 from `summary.json` (`psnr_unified_turbo_minus_ns_eval_dB`).

| | PSNR | SSIM | LPIPS(Alex) | fps | Check 13: turbo-GT unified PSNR − ns-eval PSNR |
|---|---|---|---|---|---|
| N0 | 25.4846 | 0.87901 | 0.10515 | 83.5 | −0.0020 dB |
| N0b | 25.4483 | 0.87918 | 0.10521 | 83.3 | −0.0020 dB |
| N2 | 24.8324 | 0.85801 | 0.11006 | 85.5 | −0.0017 dB |

## 9. What is and is not concluded

Supported by these runs:
- On *truck*, under the same protocol, splatfacto's PSNR matches official 3DGS within one same-seed rerun
  difference; the sign depends on the GT decoder.
- splatfacto's SSIM (−0.006) and LPIPS-VGG (+0.014) are slightly worse, consistently across GT choice, the rerun
  and 28/32 views.
- splatfacto uses 28% of the Gaussians and clearly less training time and memory.

Not concluded:
- That N0 is higher or lower than E0 in PSNR.
- What makes N0's SSIM/LPIPS lower: the implementation (gsplat vs the official rasterizer), a default parameter,
  the D2 intrinsics, the training-input JPEG decode, the evaluation background or the seed. All differ at once and
  none was isolated.
- No variance or confidence interval is estimated (one rerun per side).
- Exact time or memory ratios between the implementations.
- Not shown: that camera optimization makes the reconstruction worse.

## 10. Verification

- Every run passed all 19 checks ([evaluation.md §6](evaluation.md#6-the-run-checks)); the E0-GT recomputation
  equals E0's published `results.json` exactly.
- `analyze_results.py` asserts that each `per_view.json` mean equals its `results.json` (< 1e-5, 8 directories),
  that the split file, E0's test list and every `names.txt` are identical in order, and re-derives the GT byte
  identity from the 32-view sha256 manifest.
- The experiment audit and the deterministic number check: [evaluation.md §7](evaluation.md#7-independent-re-checking).
  The numbers in these documents were checked the same way (`nerfstudio-reproduce/refine-logs/DOCS_CHECK.json`).
