# fr1 "image ≠ mocap" floor diagnosis (post-hoc, 2026-12-21)

Scripts behind `research_notes/误差地板诊断/A_fr1_scale_floor.md`. Diagnostic only: they read ground-truth poses and the
raw TUM fr1/desk archive; no project data, packages or methods were changed. They were run from a scratch folder:
`fd_common.py` expects the raw fr1 sequence under `<this folder>/raw/rgbd_dataset_freiburg1_desk` (downloaded from the
TUM benchmark site, not committed) and writes into `<this folder>/out/`. Text outputs (logs and JSON, no npz) are kept in
`../../outputs/floor_diag/`. Order: s0 (verify WP2 preparation) → s1/s2 (scale variants) → s2b (hand-eye) →
s3/s3b (colour–depth registration and timing) → s4 (image–mocap time offset) → s5/s5b (floor decomposition).
