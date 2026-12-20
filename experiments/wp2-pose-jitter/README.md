# WP2 pilot: per-frame training-pose jitter on the WP1 baseline

First WP2 experiment (2026-12-01). It perturbs only the poses of the 217 training frames of the WP1 RGB-only
baseline B0 (TUM RGB-D `fr3/long_office_household`, split A, nerfstudio 1.1.5 `splatfacto`, gsplat 1.4.0, 30,000
iterations, seed 42) with zero-mean Gaussian noise, rotation only or translation only, at increasing RMS level ℓ.
The 32 test views are rendered from their clean poses. It is an analysis study, not a new method. The broader
follow-up with eight degradation kinds, two scenes and pose optimisation is
[`../wp2-v2-degradations`](../wp2-v2-degradations/README.md).

All definitions, levels and decision rules were frozen in [refine-logs/EXPERIMENT_PLAN.md](refine-logs/EXPERIMENT_PLAN.md)
before any WP2 data existed; decisions taken during the run are in [refine-logs/DECISIONS.md](refine-logs/DECISIONS.md).
The full results are in **[docs/results.md](docs/results.md)**.

## Main results (from docs/results.md)

- **E0 = B0.** The zero-perturbation run E0 reproduces WP1's B0 within the frozen tolerances (PSNR −0.021 dB against
  0.15 dB), so every Δ is taken against E0.
- **Tolerated error** (largest level with mean ΔPSNR ≤ 1 dB at it and every smaller level): rotation ℓ_tol = 0.25°
  (a coarse level with one draw; interpolated 1-dB crossing 0.323°), translation ℓ_tol = 0.5 cm (three draws;
  crossing 0.831 cm).
- **Shape of the decline**: rotation has an abrupt-drop interval 1°–2° by the frozen rule (2.601 dB/octave); translation
  declines smoothly within the tested range. Mean ΔPSNR grows from 0.234 dB at 0.125° to 8.541 dB at 4°, and from
  0.455 dB at 0.5 cm to 8.604 dB at 16 cm.
- **Cost**: 43 runs, 26,277 s = 7.30 h of queue time on one RTX 4060 Ti 16 GB.

## Layout

| Path | Contents |
|---|---|
| `docs/results.md`, `docs/figures/` | results document and its 5 figures |
| `scripts/` | our code: environment clone and checks (`01`–`05`), condition generation and checks (`10_make_condition.py`, `11_check_condition.py`, `wp2_noise.py`), run wrapper (`20_run_ns.sh`), evaluation (`30_render_test.py`, `40_depth_metrics.py`, `50_fixed_views.py`), queue (`60_queue.sh`), summaries (`80`–`85`), figures (`90_figures.py`), offline tests (`tests/`, `70_offline_tests.sh`) |
| `data/conditions/<run>/` | per-condition manifests and noise statistics (the perturbed `transforms.json` are rebuilt by `10_make_condition.py`) |
| `logs/train/<run>/` | per-run `summary.json` (the source of every number), loss / VRAM / Gaussian-count CSVs, depth metrics, fixed-view metrics; queue files, `init_pairs.json`, `queue_walltimes.json` |
| `outputs/<run>/` | nerfstudio config and dataparser transforms, unified-evaluation records |
| `logs/env/` | locks of the conda env `nerfstudio_wp2` (a clone of the nerfstudio env) |
| `analysis/` | `results_tables.py` (+ `wp2_results_lib.py`): prints every table of `docs/results.md` from `logs/train/` (`python3 analysis/results_tables.py`, standard library only) |

Host workspace of the original runs: `/home/ryan/ws/vamr/wp2` (the scripts use this path). The WP1 data and split it
reads are in [`../wp1-tum-baseline`](../wp1-tum-baseline/README.md).
