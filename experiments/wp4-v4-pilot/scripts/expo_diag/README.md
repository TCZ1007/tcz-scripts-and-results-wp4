# Exposure diagnostics (post-hoc, 2026-12-21)

Scripts behind the 【本报告实测】 numbers of `reports/曝光修正手段与评测.md`. They read only the already-scored
pilot runs (seed k3; per-view val records copied to `../../outputs/expo_diag/`), the WP2 `pert.npz` / `pert_stats.json`
of the k3 conditions, and brightness statistics of clean TUM frames, k3 perturbed training frames and (for the
metering feasibility estimate only) k3 val ground-truth frames. No k4/k5 data, no training, no rendering.
`expo_brightness.py` runs inside WSL with the `r3dgs-sfw` env; the others run on the copied records.
