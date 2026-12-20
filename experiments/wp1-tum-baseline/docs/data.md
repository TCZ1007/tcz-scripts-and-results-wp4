# Data: TUM RGB-D sequence, conversion, split and initial point cloud

What WP1 trains and evaluates on, how it was obtained and converted, and which files WP2–WP4 must reuse
unchanged. Evaluation is in [evaluation.md](evaluation.md). Paths are relative to `/home/ryan/ws/vamr/wp1`
unless they start with `/`. Plan: `EXPERIMENT_PLAN.md` (local `wp1-tum-baseline/refine-logs/`); the constants
quoted here are the plan §3 values frozen on 2026-11-24, implemented in `scripts/tum_lib.py`.

## 1. Sequence and download

| | |
|---|---|
| Sequence | `rgbd_dataset_freiburg3_long_office_household` (TUM RGB-D, Freiburg 3) |
| Sensor | Asus Xtion (official sequence description); RGB and depth 640×480 at 30 Hz, motion-capture ground truth at 100 Hz |
| Source | `https://cvg.cit.tum.de/rgbd/dataset/freiburg3/rgbd_dataset_freiburg3_long_office_household.tgz` (HTTP 302 to `webshare.cvg.cit.tum.de`) |
| Archive | 1,483,556,251 bytes (= `Content-Length` of the HEAD request), sha256 `c7cd8e1afb87c80e5744a356214819b110fa09b4744fa4ba0cc2382f9ba59e9c`, downloaded 2026-11-24 |
| Extracted | `data/tum/rgbd_dataset_freiburg3_long_office_household/`: 5098 files, 2585 RGB PNGs, 2509 depth PNGs, 8710 ground-truth poses |
| Duration | RGB 87.140 s, depth 87.140 s, ground truth 87.089 s (official page: 87.09 s) |

The official site publishes **no checksums**, so every sha256 here is a first-download fingerprint, not a check
against the source. `scripts/05_get_tum.sh` downloads (resumable), checks the size against the frozen value,
runs `gzip -t` and `tar -tzf` (every member must lie under the sequence directory, no `..`), extracts into a new
empty directory and calls `scripts/05_data_manifest.py`, which writes `data/tum/DATA_MANIFEST.json`:

- the sha256 of every file and a **tree digest** `bd0f1de4b9a4ec00a71959bd84a69fc6faa382decef6bba3464f41c45a49a1b8`
  (sha256 over the lines `relpath\0file_sha256\n`, sorted; the same algorithm as the truck manifest);
- the archive size and sha256, the stream counts and time ranges, URL and date;
- the intrinsics source: the URL `https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats` and the
  original sentences extracted from that page at download time (the "Freiburg 3 RGB" row
  `535.4 | 539.2 | 320.1 | 247.6 | 0 | 0 | 0 | 0 | 0`, "both the color and IR images of the Freiburg 3
  sequences have already been undistorted", "a pixel value of 5000 in the depth image corresponds to a distance
  of 1 meter", and the statement that depth is reprojected into the colour camera, 1:1 pixel correspondence).

Afterwards the raw tree and the archive are made read-only (`chmod -R a-w`) and the manifest gets mode 444. Every
run recomputes the tree digest before and after (run check C04) and every M-data check run recomputes it too
(D01). The raw tree must not contain symlinks.

## 2. Formats and intrinsics

- RGB: 8-bit PNG, three channels. Depth: 16-bit PNG, **5000 = 1 m**, 0 = no measurement, already registered to
  the colour camera (pixel (u, v) of the depth image belongs to pixel (u, v) of the RGB image).
- Ground truth: `timestamp tx ty tz qx qy qz qw`, the pose of the colour camera's optical centre in the
  motion-capture world frame, i.e. camera-to-world with OpenCV camera axes (x right, y down, z forward).
- Intrinsics (frozen): **fx 535.4, fy 539.2, cx 320.1, cy 247.6, 640×480, no distortion** — the fr3 calibration
  from the official page. The page also suggests a "ROS default" set (525, 525, 319.5, 239.5); it is not used
  (depth is registered to the colour image, so the colour intrinsics also back-project depth) and appears only as
  a recorded sensitivity number in D04 (§8).
- **Pixel-centre convention (known, not corrected).** The TUM calibration follows OpenCV (pixel centres at
  integer coordinates); nerfstudio and COLMAP put pixel centres at +0.5. `cx`/`cy` are written exactly as the
  frozen values, so the effective principal point is off by 0.5 px (about 0.05°, about 2 mm at 2 m). Our own
  back-projection (D04, the initial point cloud) uses the OpenCV convention.

## 3. Association

`scripts/10_tum_to_ns.py` associates the streams with the rule of the TUM tool `associate.py` (offset 0):
all pairs with |Δt| < 0.02 s, sorted by |Δt| (ties: smaller index first), taken one-to-one. First RGB ↔ depth,
then the RGB frames that have depth ↔ ground truth. Poses are the nearest ground-truth sample; nothing is
interpolated.

| | |
|---|---|
| Associated frames N | 2486 (96.2 % of 2585 RGB frames; gate 2000 ≤ N ≤ 3009) |
| Dropped | 97 RGB frames without depth, 2 without ground truth |
| \|Δt\| RGB ↔ depth (all associated) | median 0.03 ms, max 8.2 ms, none above 10 ms |
| \|Δt\| RGB ↔ ground truth (all associated) | median 2.8 ms, max 9.1 ms, none above 10 ms |
| Ground-truth speed (whole stream) | translation median 0.26 m/s, p95 0.41 m/s, max 2.52 m/s; rotation median 0.27 rad/s, max 2.77 rad/s |
| Pose time-error bound | max \|Δt\| × max speed = 2.3 cm, 0.025 rad (a loose upper bound: the maximum speed is a short peak) |

D02 re-runs the association independently from the raw text files and requires the selected (RGB, depth, ground
truth) timestamp triples, the counts and the paths in `transforms.json` to be identical to the conversion.

## 4. Down-sampling and split

- **Down-sampling**: every 10th associated frame, starting at frame 0 (30 Hz → about 3 Hz): **249 frames**
  (gate: 200–300).
- **Split A** (the only split used so far): selected index *i* (0-based) with `i % 8 == 0` is a test frame,
  the rest are training frames: **217 train / 32 test**. `val_filenames` = `test_filenames` (no model
  selection; nerfstudio only needs all three lists).
- **Split file**: `outputs/SPLIT_fr3_long_office_household_A.txt` (mode 444, sha256
  `8355617a52b41f31b956ef0bc0784e02541cc74117fbcd70cdcf703d97ae8d1d`). `#` header lines give the sequence,
  step, Δt limits, rule and counts; then one line per frame in time order: `split<TAB>rgb_timestamp<TAB>file_path`,
  e.g. `test	1341847980.786856	rgb/1341847980.786856.png`.
- nerfstudio takes the split from the three lists in `transforms.json` (`nerfstudio_dataparser.py:194-203`);
  its default `eval_mode="fraction"` is therefore never used. nerfstudio sorts frames by file path; the
  timestamps have a fixed width, so path order = time order (checked in D06). Every run compares the train and
  test lists nerfstudio actually used with the split file, name by name and in order (C03).
- **Split B** (defined, not generated): the contiguous block `[round(0.45·249), round(0.55·249))` = selected
  indices 112–136 as test, with its own training-frame point cloud (`scripts/10_tum_to_ns.py --split B`
  would add `transforms_B.json`, `init_points_B.ply` and `SPLIT_..._B.txt`). Results on A and B would be
  reported separately.

## 5. Poses and the nerfstudio dataset

- Conversion: `c2w_gl = c2w_cv @ diag(1, -1, -1, 1)` (OpenCV → nerfstudio/OpenGL camera axes, same world
  frame), written row-major as `transform_matrix`.
- Derived dataset `data/tum_ns/fr3_long_office_household_s10/` (directory and files read-only): two symlinks
  `rgb → data/tum/<sequence>/rgb` and `depth → data/tum/<sequence>/depth` (absolute targets), and
  `transforms.json`: top level `camera_model: PINHOLE`, `fl_x fl_y cx cy w h` (§2), no distortion keys,
  `ply_file_path: init_points_A.ply`, the three split lists; per frame `file_path` (`rgb/<ts>.png`),
  `depth_file_path` (the **associated** depth frame, `depth/<ts>.png`) and `transform_matrix`.
- Every training command uses the dataparser arguments
  `nerfstudio-data --data data/tum_ns/fr3_long_office_household_s10 --depth-unit-scale-factor 0.0002 --downscale-factor 1`
  (`scripts/20_run_ns.sh`, identical to `collect_run.DP_ARGS`; an offline test compares the two). nerfstudio's
  default depth unit is 1e-3 (millimetres, `nerfstudio_dataparser.py:74`), which would make TUM depth 5× too
  large; `2e-4` = 1/5000.
- `orientation_method=up`, `center_method=poses`, `auto_scale_poses=True` are kept at their defaults. The
  resulting map from the TUM world (metres) to nerfstudio scene coordinates is
  `scene = scale · (T · world)` with, for split A (`outputs/<run>/<method>/run/dataparser_transforms.json` (`<method>` is `splatfacto` for M0, B0, B0b and
  `splatfacto-depth-wp1` for B1),
  identical for every run):

  ```
  T (3×4) = [[ 0.99112135, -0.00567858,  0.13283914,  0.38151515],
             [-0.00567858,  0.99636811,  0.08496073, -0.51881504],
             [-0.13283914, -0.08496073,  0.98748946, -1.48518491]]
  scale   = 0.3719864320820986
  ```

  Depth in metres = scene depth / scale. Because `scale = 1 / max |t|` over all camera positions, **a change of
  the poses can change the scale** (WP2: pose noise also changes scene units, and with it the effective strength of
  the B1 depth loss; WP2 must either fix the scale or report this).

## 6. Initial point cloud

`init_points_A.ply` (sha256 `e9cc4756347b38edf68f5c1a1e50bfa1eeddc6364c49b00949c4a4ce2e42a831`), built by
`10_tum_to_ns.py` from the **217 training frames only**:

- every 4th pixel in both directions, depth in **0.1–5.0 m** (inclusive), back-projected with the frozen
  intrinsics and the ground-truth poses into the TUM world frame (metres): 3,305,926 points;
- voxel filter 0.02 m written in numpy for bit-level reproducibility (key `floor(xyz / 0.02)`, voxels in
  `np.unique` order, mean position, mean colour rounded half up): 389,778 points;
- more than 300,000 → `numpy.random.default_rng(0).choice(..., replace=False)`, indices sorted: **300,000
  points**;
- binary little-endian PLY, `x y z` float32 and `red green blue` uint8.

It is built twice; both sha256 values are identical (D07). Its bounding box (−6.91, −4.25, −0.19) – (3.61, 4.76,
1.68) m lies inside the ground-truth trajectory's box expanded by 5 m. nerfstudio loads it with open3d and
applies the same `T` and `scale` (`_load_3D_points`); M0a measured 0 colour levels of difference to the file
(open3d's `(colors*255).astype(uint8)` could lose one level; it did not) and ≤ 3.7e-7 scene units position
difference to our own transform. C18 checks for every run that the PLY's source frames are exactly the training
frames.

## 7. Files WP2–WP4 must reuse

| File | sha256 | Role |
|---|---|---|
| `data/tum/DATA_MANIFEST.json` | — (tree digest `bd0f1de4…`) | raw data identity |
| `outputs/SPLIT_fr3_long_office_household_A.txt` | `8355617a…` | the split |
| `data/tum_ns/fr3_long_office_household_s10/transforms.json` | `eee05843…` | cameras, poses, lists |
| `data/tum_ns/fr3_long_office_household_s10/init_points_A.ply` | `e9cc4756…` | initial point cloud |
| `data/tum_ns/fr3_long_office_household_s10/frames_index.csv` | `0beb445e…` | per frame: timestamps, Δt, split, Laplacian variance, depth validity (recorded only; nothing is filtered on it) |
| `data/tum_ns/fr3_long_office_household_s10/CONVERT_MANIFEST.json` | — | all constants, counts, Δt statistics, the sha256 values above, the source-PNG sha256 of every selected frame, the PLY source frames, the symlink targets |

Every run checks these hashes and the symlink targets before and after (C04). A degraded variant for WP2 must
be a new derived directory with its own manifest; the files above are never edited.

## 8. M-data checks (D01–D08) and what they showed

`scripts/11_check_tum_conversion.py` (report `logs/data/11_check_tum_conversion_<timestamp>.json`, never
overwritten). Final run 2026-11-28 (`..._20261128_135115.json`): **ALL PASS**.

| ID | Check | Result |
|---|---|---|
| D01 | archive size/sha/`gzip -t`/`tar -tzf` re-run, members = manifest, duration 87.09 ± 0.5 s, read-only tree and manifest, tree digest | PASS |
| D02 | association: ≥ 95 % of RGB, gate on N, strictly increasing, independent re-association | PASS |
| D03 | pose conversion: known-answer tests, round trips, all 8710 ground-truth rotations orthonormal (max defect 2.0e-15), written poses = ground truth (max error 0.0) | PASS |
| D04 | back-projection consistency, **record only since plan revision R1** (below) | executed |
| D05 | `transforms.json` intrinsics exactly the frozen values; all RGB 640×480×3 uint8 and depth 640×480 uint16, read identically by PIL and cv2 (opencv-python 5.1.0); source evidence present | PASS |
| D06 | split: disjoint, complete, 32 = ceil(249/8) test frames, split file = `transforms.json` lists, val = test, PLY sources ∩ test = ∅, path order = time order | PASS |
| D07 | PLY: two identical builds, ≤ 300,000 points, uint8 colours, bounding box | PASS |
| D08 | depth validity: mean valid fraction (GT > 0 and in range) 0.795 (min 0.627; gate ≥ 0.5); GT = 0 on 16.6 % of pixels, out of range 3.9 %, beyond 4 m 5.3 % | PASS |

**D04 (record only).** For three deterministically chosen ordered frame pairs (largest camera distance within
1–3 m, viewing angle 20–60°, ≥ 30 % overlap) the frames are back-projected with their poses and the
nearest-neighbour distance from frame *i*'s points to frame *j*'s cloud is measured. The pairs chosen were
9→169 and 169→9 (3.000 m, 45.0°) and 169→217 (2.999 m, 53.2°).

| measurement | median (cm) | p90 (cm) |
|---|---|---|
| all points of *i* in the view of *j* (original plan §4) | 3.24 / 3.29 / 3.51 | 49.7 / 40.1 / 64.6 |
| only points not occluded in *j* (point depth ≤ *j*'s measured depth + 5 cm) | 1.49 / 1.45 / 1.17 | 4.87 / 3.23 / 3.26 |
| same, pose of *j* rotated by 5° (negative control n3) | 5.91 / 1.79 / 1.62 | 16.6 / 6.2 / 5.4 |

The original gate (median ≤ 2 cm and p90 ≤ 5 cm, frozen before any data was seen) failed. The cause is mostly
occlusion: with 3 m baselines about half of *i*'s points in *j*'s frustum are hidden in *j*. Two negative
controls (OpenGL matrices used as OpenCV; depth factor 1/1000) produce **no correspondences at all** on these
pairs, so the plan's rule "median ≥ 0.10 m" is undefined for them; on synthetic data the occlusion-aware
measurement does not reliably detect the 5° control either. **Plan revision R1 (2026-11-28, made after seeing
these numbers)** therefore keeps D04 as a recorded measurement and requires only that it ran. Pose convention and
depth units are guarded instead by D03 (above), the M0a depth-unit check with its deliberate 1e-3 negative control
([evaluation.md §6](evaluation.md#6-checks-before-training-m0a)) and the per-run unit check C16.

**Limitation**: no check directly shows that two back-projected frames coincide within 2 cm; the occlusion-aware
numbers (median 1.2–1.5 cm, p90 up to 4.87 cm, only 1.3 mm below the 5 cm line) are supporting evidence only.
With this sequence and this pair rule the check has no reliable power for pose errors of about 5°. With the ROS
default intrinsics the original measurement gives medians 3.55 / 3.47 / 3.56 cm (recorded only).

## 9. Reproducing

```
conda activate nerfstudio_wp1; cd /home/ryan/ws/vamr/wp1
scripts/05_get_tum.sh                                   # in tmux; refuses if the sequence exists
python scripts/10_tum_to_ns.py --split A </dev/null     # refuses to overwrite; gates on N
scripts/14_recheck.sh mdata                             # D01-D08 only (does not convert again)
scripts/14_recheck.sh m0a                               # nerfstudio dataparser check (evaluation.md §6)
```

Offline tests: `python scripts/tests/test_offline.py </dev/null` (CPU; association against a literal
`associate.py` re-implementation, voxel/PLY determinism, D04 machinery on a ray-cast synthetic room, depth-metric
known answers, plugin tests).

## 10. Limitations

- Sensor depth (Xtion) is not ground-truth geometry: there is no mesh, so depth numbers measure agreement with the
  sensor (structured-light noise grows with distance; 16.6 % of pixels have no depth).
- Poses are nearest-neighbour samples (bound in §3); motion-capture ground truth has its own error.
- The scene is a static office; down-sampling to 3 Hz keeps 249 of 2486 frames.
- D04 is record only (§8); the 0.5 px principal-point convention difference is not corrected (§2).
