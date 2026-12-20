# Data: scenes, split, normalisation and the eight degradations

How the inputs of every WP2 v2 run were built. Index of all documents: [../README.md](../README.md). Training and the
campaign: [training.md](training.md); scoring: [evaluation.md](evaluation.md); numbers: [results.md](results.md).
Paths are relative to the workspace root (va `/mnt/public/users/va/vamr/wp2v2`, tool `/home/ryan/ws/vamr/wp2v2`; the
data are byte-identical on both hosts). The rules quoted here were frozen before any WP2 v2 data existed (project
repository `wp2-v2-degradations/refine-logs/EXPERIMENT_PLAN.md`, "the plan", §2 and §4); this document describes what
was built from them.

## 1. Two scenes

| | fr3/long_office_household | fr1/desk |
|---|---|---|
| Sequence | `rgbd_dataset_freiburg3_long_office_household` | `rgbd_dataset_freiburg1_desk` |
| Raw data | WP1's raw download, read-only (`wp1/data/tum/`) | TUM archive `rgbd_dataset_freiburg1_desk.tgz`, 344,011,403 B, sha256 `e983d6830916e66dc4a46a71368046b149b283de87769690e7aa4e0b9483530c`, extracted to `data/fr1_desk/raw/` |
| Raw tree digest | `bd0f1de4b9a4ec00a71959bd84a69fc6faa382decef6bba3464f41c45a49a1b8` (= WP1's `DATA_MANIFEST.json`) | `62714a80e7c35671f75e28adf04c4925f55bf018d355a3abcf8d9694a84f3836` |
| Ground-truth duration | 87.09 s | 23.40 s |
| RGB / depth / ground-truth rows | 2585 / 2509 / 8710 | 613 / 595 / 2335 |
| Associated frames (rgb→depth, rgb→groundtruth, \|Δt\| < 0.02 s, greedy one-to-one, WP1 rule) | 2486 | 573 |
| Frames used | WP1's 249 frames (every 10th associated frame, WP1 `CONVERT_MANIFEST.json`) | every 2nd associated frame: 287 |
| Image size | 640×480 | 639×479 (after undistortion, Section 3) |
| Intrinsics fx, fy, cx, cy (px) | 535.4, 539.2, 320.1, 247.6 (no distortion) | 546.75, 543.09, 320.08, 251.85 (new camera matrix) |
| Poses | associated motion-capture row (no interpolation), OpenCV camera-to-world, TUM world frame, metres | same |

Each scene folder `data/<scene>/` holds `split.json` (frame table: index i, split, file names, time stamps, Δt,
camera-to-world pose), `SPLIT_v2.txt` (readable list), `views.json` (representative views), `split.lock.json`,
`norm.json`, `levels.json`, `levels.lock.json`, `check_data.json` and the selected frames under `frames/` (fr1: the
undistorted images; `undist.json`). The data checks D01–D08 (archive / tree digest, association counts, undistortion
map, point-cloud overlap (record only), sizes and units, split, point cloud built twice, valid-depth fraction) all
pass on both scenes (`check_data.json`).

## 2. Split (frozen and hashed before any degradation existed)

| Scene | Rule (i = time index of the selected frames) | train | val | test |
|---|---|---|---|---|
| fr3 | val: i % 8 == 4, test: i % 8 == 0, train: rest | 186 | 31 | 32 |
| fr1 | val: i % 8 == 0, test: i % 8 == 4, train: rest | 215 | 36 | 36 |

- fr3's test views are WP1's 32 test views (checked: `test_equals_wp1_test`); fr3's validation views are taken from
  WP1's training frames, so WP2 v2 trains on 186 frames, not WP1's 217. WP1 B0 is a reference only.
- Validation views decide everything during the campaign; test views stayed sealed until the manifest lock
  ([evaluation.md §7](evaluation.md#7-test-sealing-and-the-lock-chain)).
- `split.lock.json` holds the sha256 of `split.json`, `SPLIT_v2.txt` and `views.json` and of every script; every later
  script re-checks it. sha256 of `split.json`: fr3 `3742a477b9c701218a5759530686d1289909a4dad3789170da66a33e4eb81127`,
  fr1 `6fcbbbce943e1098e9900c70111775fd56255405591d818226599ca37da55485`.
- Representative views (`views.json`, from clean ground-truth depth only): per split the view with the smallest,
  the largest and the middle median depth (V-near, V-far, V-mid). Their renders are saved for every run (test renders
  only inside `sealed/`).

## 3. fr1 undistortion

The fr1 images are distorted; fr3's are not. Calibration from the TUM file-formats page (row "Freiburg 1 RGB",
stored with the page's sha256 in `undist.json`): K = (517.3, 516.5, 318.6, 255.3), D = (0.2624, −0.9531, −0.0054,
0.0026, 1.1633) read in OpenCV order (k1, k2, p1, p2, k3).

- `cv2.getOptimalNewCameraMatrix(K, D, (640, 480), alpha=0)` gives the new matrix and the valid region;
  `cv2.initUndistortRectifyMap(..., CV_32FC1)`; RGB with `INTER_LINEAR`, depth with `INTER_NEAREST` (no interpolation
  across depth edges), border constant 0; cropped to the valid region: output 639×479, intrinsics in the table of
  Section 1.
- Depth values are not rescaled (5000 = 1 m). Assumption (recorded in `undist.json`): TUM's fr1 depth is registered to
  the raw colour pixel grid, so the same map is applied. The TUM page itself recommends not undistorting the
  pre-registered depth images ([discussion.md §2](discussion.md#2-limitations-of-the-data-and-the-degradations)).
- Undistorted once on tool, locked with the sha256 of every file, copied byte-identically to va (va never
  undistorts). Check D03 compares the map with an independent implementation of the distortion formula at 1000 grid
  points (tolerance 0.01 px; a wrong coefficient order must fail).

## 4. Normalisation (one fixed transform per scene)

Computed once per scene from the **clean training cameras only** with nerfstudio's own
`auto_orient_and_center_poses(method="up", center_method="poses")` (OpenCV → OpenGL by `diag(1, −1, −1, 1)`, float32)
and s = 1 / max |t'| of the oriented training centres (`norm.json`):

| Scene | s (`scale_repr`) | max \|t'\| |
|---|---|---|
| fr3 | 0.37338231640317704 | 2.6782 |
| fr1 | 0.7716238155816608 | 1.2960 |

Every condition writes `transform_matrix = T · c2w_gl` for all frames (train, val, test) and multiplies its point
cloud by T; training then runs with `--orientation-method none --center-method none --auto-scale-poses False
--scale-factor s`, so every condition, both arms and both held-out splits share the same (T, s). Metric depth =
rendered depth / s. Check N1 instantiates nerfstudio's dataparser on every condition (`dataparser_scale` = s bitwise,
held-out cameras within 1e-6 of clean); its negative control computes the transform from all frames and must change.

## 5. Initial point cloud

Per condition, from its own kept training frames, its own input poses and its own training-image colours (after an
image degradation) with the clean registered depth: every 4th pixel, depth 0.1–5.0 m, 2 cm voxels, at most 300,000
points (`numpy.random.default_rng(0)` above that), multiplied by T (WP1's parameters, `tum_lib.py` copied from the
pilot). Built twice and compared byte by byte; a zero-strength degradation reproduces the clean `sparse_pc.ply`
bit for bit.

## 6. The eight degradations

Only training frames are changed (their pose, their image, or whether they are kept). Validation and test frames keep
their clean RGB, depth and pose in every condition, also for the drift kinds. Depth is never degraded.

| κ | Requested level ℓ (unit) | Definition (j = training frame in time order) | Realised level ℓ̂ (x axis) |
|---|---|---|---|
| `pose_rot` | RMS rotation angle (°) | r_j = (ℓ/√3) z_j, z_j ~ N(0, I₃); R'_j = R_j Exp([r_j]×) (camera frame), centre unchanged | RMS of angle(R_jᵀR'_j) |
| `pose_trans` | RMS translation (cm) | C'_j = C_j + (ℓ/√3) z_j (world frame), rotation unchanged | RMS of ‖C'_j − C_j‖ |
| `drift_scale` | scale error (%) | C'_j = C_0 + (1 + ℓ/100)(C_j − C_0), anchored at the first training frame | 100 (c − 1), c = Umeyama similarity scale clean → input |
| `drift_yaw` | yaw per metre (°/m) | yaw ψ_j = ℓ · (path length to frame j), signed, not wrapped, about the mean "up" axis; positions re-integrated | least-squares slope of the recovered yaw over path length |
| `blur` | exposure time τ (s) | average of the clean linear-light image warped to M sample poses of the interpolated motion-capture trajectory across τ (clean depth, forward warp) | τ (deterministic) |
| `exposure` | log₂ gain spread σ_EV (EV) | per frame gain 2^(ℓ z_j) in linear light, clipped, sRGB re-encoded | population SD of the gains (EV) |
| `noise` | noise SD (8-bit DN) | I' = clip(rint(I + ℓ z), 0, 255), per pixel and channel | SD of (I' − I) over all training frames |
| `stride` | keep interval s | keep training positions p ≡ k (mod s) | s |

- Random numbers: `PCG64(SeedSequence(entropy=20261202, spawn_key=(scene_id, kind_id, k[, j])))`; the same z is used
  at every level of a (scene, kind, k) (common random numbers), so repeat k differs between levels only by ℓ.
- Deterministic kinds: `drift_scale`, `drift_yaw` and `blur` use no random numbers; their repeats differ only by the
  training seed. A `stride` repeat k keeps a different frame offset.
- Levels are rounded to three significant digits before generation; run and condition names carry the rounded level
  (`fr1_pose_rot_0p107deg_k0`: `p` = decimal point).
- Every condition stores `pert.npz` (draws, per-frame changes, clean and input poses) and `pert_stats.json` (requested
  and realised level, ATE/RPE of the input poses, mean reprojection shift, clipping fractions, blur sample counts,
  kept frame ids), all hashed in `CONDITION_MANIFEST.json`.
- The blur model ignores occlusion and depth changes along the exposure ("forward flow" approximation); fr1's original
  images already contain real motion blur and auto exposure.

## 7. Levels (frozen in `levels.json` / `levels.lock.json` before any training)

Start ℓ0 = smallest value of a quarter-octave ladder whose effect on 8 probe frames reaches the resolvable threshold
(image kinds: RMS image change ≥ 0.5 DN; geometric kinds: mean reprojection shift ≥ 0.5 / ḡ px, ḡ = mean brightness
gradient of the probe frames). Ceiling = the runbook's configured ceiling (rotation 30°, translation 100 cm, scale
50 %, yaw 90°/m, blur one source-frame interval, exposure 4 EV, noise 127.5 DN), lowered for the geometric kinds to the
last value whose probe-frame shift stays ≤ W/4. Six coarse levels grow by a constant factor r from ℓ0 to the ceiling
(option A, decision O1); `stride` uses {2, 4, 8, 16, 32, 64}.

| | fr3 | fr1 |
|---|---|---|
| ḡ (DN/px) / geometric threshold (px) | 5.28 / 0.0947 | 5.39 / 0.0928 |
| Probe positions in the training list | 0, 26, 53, 79, 106, 132, 159, 185 | 0, 31, 61, 92, 122, 153, 183, 214 |
| Blur ceiling (median raw RGB frame interval, s) | 0.03215 | 0.03208 |

Coarse levels (unit of Section 6) and factor r:

| κ | fr3 levels | r | fr1 levels | r |
|---|---|---|---|---|
| `pose_rot` | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19 | 4.29 | 0.0263, 0.107, 0.439, 1.8, 7.34, 30 | 4.09 |
| `pose_trans` | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | 4.29 | 0.0221, 0.0947, 0.406, 1.74, 7.46, 32 | 4.29 |
| `drift_scale` | 0.0132, 0.0583, 0.259, 1.15, 5.1, 22.6 | 4.44 | 0.0186, 0.0825, 0.366, 1.62, 7.21, 32 | 4.44 |
| `drift_yaw` | 0.00139, 0.00572, 0.0237, 0.0981, 0.406, 1.68 | 4.14 | 0.00233, 0.00962, 0.0398, 0.165, 0.683, 2.82 | 4.14 |
| `blur` | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | 1.88 | 0.00117, 0.00226, 0.00438, 0.00851, 0.0165, 0.032 | 1.94 |
| `exposure` | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4 | 3.36 | 0.0132, 0.0412, 0.129, 0.406, 1.27, 4 | 3.14 |
| `noise` | 0.5, 1.51, 4.59, 13.9, 42.1, 127 | 3.03 | 0.5, 1.51, 4.59, 13.9, 42.1, 127 | 3.03 |
| `stride` | 2, 4, 8, 16, 32, 64 | — | 2, 4, 8, 16, 32, 64 | — |

sha256 of `levels.json`: fr3 `9d5cf4acdf6266e99fc86afae207fbc5183eb52dfdc9469869319e9c8c62ffb4`, fr1 `d7a33faf7353e02d451389a52139ec926af887547ffea78e529e794526ae7bdc`. The densify
round added midpoint levels by a frozen rule ([training.md §4](training.md#4-the-campaign)); every level used is listed
in the result tables with its realised range ([results.md §4](results.md#4-onset-collapse-psnr-tolerance-and-depth-per-scene)).
Two facts worth knowing when reading the x axes: the realised noise SD at the top level is lower than requested
(clipping); the top `pose_rot` level on fr1 moves points far more on all training frames than on the 8 probe frames
(decision O4, recorded before training).

## 8. Building and checking a condition

`scripts/s03_60_make_condition.py <scene> --comp <kind>=<level> --k <k>` builds one condition into
`data/<scene>/conditions/<name>/` (joint conditions: two `--comp`; the clean condition: `--clean`; `--group <g>`
writes to `data/<scene>/<g>/<name>/` instead, as in the reproduction of the README). It refuses to
overwrite and prints the input hash. `scripts/s03_70_check_condition.py <dir>` checks it (exit 0 only if every item
passes):

| Item | What it checks |
|---|---|
| FILES, ID | every file matches the manifest sha256, no extra file, read-only; name = components and k |
| P01 | held-out frames identical to the clean condition and to an independent recomputation of T · c2w |
| P02 | training frames change only in the declared quantity |
| P03 | regenerated from (scene, kinds, levels, k): draws and poses bitwise, every training image pixel-identical, point cloud byte-identical |
| P05 | realised level recomputed from the files = `pert_stats.json` = the definition |
| N1 | nerfstudio's dataparser on this condition: scale = s bitwise, held-out cameras = clean within 1e-6 |
| PLY | point count and sha256 = manifest; built twice identical |

Every condition used by a run was checked on the host that trained it (`logs/data/cond_checks/<host>/`); the run
record stores the check record's sha256 and the condition manifest's sha256. Conditions were generated on the training
host; the cross-host determinism check of s05 found the generated files of both hosts byte-identical (2542 files,
`logs/env/crosshost_determinism.json`). The input hash of a run is the sha256 of the training inputs (`transforms.json`,
`sparse_pc.ply`, every training image and depth file), the arm and both seeds; paired `fixed`/`so3` runs share the same
condition directory and input files.

How to rebuild one condition in a separate workspace and compare it: [../README.md §4](../README.md#4-reproducing-the-cpu-checks).
