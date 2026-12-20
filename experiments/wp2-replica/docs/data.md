# Data: source, integrity, the TUM-format adapter, split, normalisation and the four degradations

Where the images, depths and poses come from and how every training input of a run was built. Index of all documents:
[../README.md](../README.md); environment: [environment.md](environment.md); training: [training.md](training.md);
scoring: [evaluation.md](evaluation.md). The rules were frozen in the plan (`refine-logs/EXPERIMENT_PLAN.md` §2, §4 of
the project repository) before any Replica training run existed. All times are CET.

## 1. Source, licence and citation

Replica (Straub et al. 2019, *The Replica Dataset*), the rendered sequences distributed with NICE-SLAM (Zhu et al. 2022),
which follow the rendering setup of iMAP (Sucar et al. 2021). Scenes `room0` and `office0`. The Replica data may be
used for non-commercial research only; cite the three works above when using these results.

Per scene the archive holds 2000 frames (`results/frame%06d.jpg`: RGB, JPEG, 8 bit,
1200×680; `results/depth%06d.png`: uint16 depth), `traj.txt` (2000 rows of 16 values,
row-major 4×4 camera-to-world, OpenCV convention: x right, y down, z forward, metres) and the shared `cam_params.json`
(fx = fy = 600, cx = 599.5, cy = 339.5, depth scale 6553.5: depth in m = value ÷
6553.5, z-depth). The pose convention and the depth scale were established on the data before the plan
was frozen (s01: OpenCV reprojection residuals far below the OpenGL alternative; the depth-scale sweep is minimal at
multiplier 1.0).

## 2. Archive and integrity chain (plan revision V1, accepted by the user)

The frozen plan required va to download the archive itself, to match its sha256 and its extraction manifest with
tool's, and to generate all data only from that download. va's own download did not finish (its ingress was throttled
and a partial download was lost), so before any condition or training existed the data route was changed (decisions
O8, O9): sources from **tool's verified copy**, relayed to va and prepared again there. The change is recorded as plan
revision **V1** (plan §17, decision O13); the user accepted it retrospectively on 2026-12-07 (decision O15). Evidence index:
`refine-logs/audit/s08_A2_provenance_index.json` (project repository; all links true: true).

| Link | Evidence |
|---|---|
| Archive | tool's `Replica.zip`, sha256 `dc18265e213f8281444b768eed76f627bde8c3b925654934f84f78a87990a548` (download log, re-checked in s03), read-only |
| Archive test | `unzip -t` of every entry without error: 32035 entries |
| Extraction (tool, s01) | `room0`, `office0`, `cam_params.json`, two meshes: 8005 files; manifest (C-sorted sha256 list) sha256 `2e72325d788c66fc9abb928534a035c43c3ddd0c8c22df0c89be497b69f4d7e1` |
| Relay | only the 803 source files the preparation uses; on va each equals the s01 manifest in sha256 and size (`logs/data/s03_sources_verify.json`); relay package identical on both ends |
| Preparation | prepared twice on tool (identical), then again on va with byte-identical scripts: frames, `raw_tum/` and JSON equal to tool's (`logs/data/s03_prepared_compare.json`) |

The extraction script did not run `sha256sum -c` on the archive itself; the archive sha256 was computed by the download
script before the extraction and re-checked later on the same read-only file (recorded, not repeated).

## 3. TUM-format adapter (`scripts/s03_10_prepare_replica.py`)

Replica is converted once into the TUM layout that the reviewed WP2 v2 code reads, so the v2 code runs unchanged:

- **Images**: the JPEG is decoded once (Pillow 10.4.0) and stored as PNG; the PNG read by OpenCV and by Pillow
  equals that decode for every frame (room0 true, office0 true). The clean
  images therefore contain the JPEG artefacts of the source.
- **Depth**: re-encoded to the TUM unit 5000 = 1 m: d16 = rint(raw ÷ 6553.5 × 5000), 0 stays 0; largest
  re-encoding error 0.100 mm (room0) and 0.100 mm (office0). Pixels deeper than 5 m:
  2.80 % of the non-zero depth pixels in room0, 0.00 % in office0 (recorded only; the
  point cloud uses 0.1–5.0 m, Section 5; evaluation has no range limit).
- **Time stamps**: Replica has none. Frame n gets τ_n = `"%.6f" % (n / 30)` for RGB, depth and pose alike, a **nominal
  30 Hz time base: an assumption** (plan §4.3, decision O6). It matters only for `blur`, whose levels are exposure
  times in seconds on this time base.
- **Poses**: `traj.txt` row n → `raw_tum/groundtruth.txt` at τ_n (quaternion + translation; round trip exact within
  1e-12).

## 4. Frames and split (frozen and hashed before any degradation existed)

Every 10th raw frame (n = 0, 10, …), i = n ÷ 10; validation i % 8 = 4, test i % 8 = 0, training the rest:

| Scene | Frames | Train | Val | Test | `split.lock.json` sha256 |
|---|---|---|---|---|---|
| room0 | 200 | 150 | 25 | 25 | `6320f3aecfd4e9ce9d02f8f4aa0ee9e1b0c092af73be28ef52b2f6698dba17c8` |
| office0 | 200 | 150 | 25 | 25 | `024b06c56d3d492f3d63c5f4175cba17c0d33aa37baeeae786abad0b3de4e729` |

Representative views (V-near / V-mid / V-far, frame index i; render figures and record only): room0 validation
172 / 76 / 36, test 176 / 64 / 16; office0 validation 68 / 156 / 132, test 72 / 160 / 128.
Data checks R01–R09 (`scripts/s03_30_check_replica.py`, `data/<scene>/check_data_va.json`) all passed: archive and
sources, frame count and pose validity, pose convention, image and depth decoding, split, clean point cloud, valid-depth
fraction, depth scale, adapter invariants through the inherited readers.

## 5. Normalisation and initial point cloud

One fixed transform per scene from the clean training cameras only (nerfstudio's `auto_orient_and_center_poses`,
method `up`, centre `poses`; scale s = 1 / max |translation|), stored in `norm.json` and passed to the dataparser
(`--orientation-method none --center-method none --auto-scale-poses False --scale-factor s`): s = 0.6293124621993521
(room0), 0.7189915374624181 (office0). Every condition of a scene uses the same transform.

Initial point cloud per condition, from its own training frames, its own input poses and its own training-image colours
with the clean depth: every 4th pixel, depth 0.1–5.0 m, 2 cm voxels, at most 300,000 points (WP1's parameters,
`scripts/tum_lib.py`, byte-identical to WP2 v2's copy). Built twice and compared byte by byte.

## 6. The four degradations

Only training frames are changed (their pose or their image). Validation and test frames keep their clean RGB, depth
and pose in every condition. Depth is never degraded. Definitions as in WP2 v2 (j = training frame in time order):

| κ | Requested level ℓ (unit) | Definition | Realised level (x axis) |
|---|---|---|---|
| `pose_rot` | RMS rotation angle (°) | r_j = (ℓ/√3) z_j, z_j ~ N(0, I₃); R'_j = R_j Exp([r_j]×) (camera frame), centre unchanged | RMS of angle(R_jᵀR'_j) |
| `pose_trans` | RMS translation (cm) | C'_j = C_j + (ℓ/√3) z_j (world frame), rotation unchanged | RMS of ‖C'_j − C_j‖ |
| `blur` | exposure time τ (s, nominal 30 Hz time base: assumption) | average of the clean linear-light image warped to sample poses of the interpolated trajectory across τ (clean depth, forward warp) | τ (deterministic) |
| `exposure` | log₂ gain spread σ_EV (EV) | per frame gain 2^(ℓ z_j) in linear light, clipped, sRGB re-encoded | population SD of the gains (EV) |

- Random numbers as in v2 (`PCG64(SeedSequence(...))` per scene, kind and k); the same draws are used at every level of a
  (scene, kind, k), so repeat k differs between levels only by ℓ. `blur` uses no random numbers; its repeats differ only
  by the training seed.
- The blur model ignores occlusion and depth changes along the exposure. Every `blur` condition stayed inside the
  trajectory (no time clamping).
- Every condition stores `pert.npz` and `pert_stats.json` (requested and realised level, ATE/RPE of the input poses, mean
  reprojection shift, blur sample counts), all hashed in `CONDITION_MANIFEST.json`.

## 7. Levels (fr3's coarse levels, frozen before any training)

The levels are **fr3's six coarse levels of WP2 v2, element-wise equal** (plan §4.2), so Replica and fr3 are compared
at the same absolute strength (fr1 has its own levels in v2):

| κ | Levels (unit of Section 6) | Equal to fr3 |
|---|---|---|
| `pose_rot` | 0.0132, 0.0563, 0.241, 1.04, 4.44, 19 | true |
| `pose_trans` | 0.0372, 0.159, 0.683, 2.93, 12.6, 53.8 | true |
| `blur` | 0.00139, 0.00259, 0.00486, 0.00913, 0.0171, 0.0321 | true |
| `exposure` | 0.0093, 0.0312, 0.105, 0.354, 1.19, 4 | true |

`levels.lock.json` sha256: room0 `901d72b6dbf8ba96506101cc39427df0b410bbc24538e935b7ac9ed2a2e10005`, office0 `dc4c202dee8519bb2f4adc04a6f95f67d9da6adda96c4c638e885488542a6139`. The v2
start probe was run on Replica and recorded only (plan §4.4); it changes no level. The coarse protocol had no densify
round; the levels of the later fine round (plan revision V2) are in Section 9.

## 8. Building and checking a condition

`scripts/s03_60_make_condition.py <scene> --comp <kind>=<level> --k <k>` builds one condition into
`data/<scene>/conditions/<name>/` (the clean condition: `--clean`; `--group <g>` writes to `data/<scene>/<g>/<name>/`
instead, as in the reproduction of the README). It refuses to overwrite and prints the input hash.
`scripts/s03_70_check_condition.py <dir>` checks it (exit 0 only if every item passes):

| Item | What it checks |
|---|---|
| FILES, ID | every file matches the manifest sha256, no extra file, read-only; name = components and k |
| P01 | held-out frames identical to the clean condition and to an independent recomputation of the transform |
| P02 | training frames change only in the declared quantity |
| P03 | regenerated from (scene, kind, level, k): draws and poses bitwise, every training image pixel-identical, point cloud byte-identical |
| P05 | realised level recomputed from the files = `pert_stats.json` = the definition |
| N1 | nerfstudio's dataparser on this condition: scale = s bitwise, held-out cameras = clean |
| PLY | point count and sha256 = manifest; built twice identical |

Every condition used by a run was checked on va (`logs/data/cond_checks/va/`); the run record stores the check record's
sha256 and the condition manifest's sha256. The input hash of a run is the sha256 of the training inputs
(`transforms.json`, `sparse_pc.ply`, every training image and depth file), the arm and both seeds; paired `fixed`/`so3`
runs share the same condition directory and input files.

How to rebuild one condition in a separate workspace and compare it: [../README.md §4](../README.md#4-reproducing-the-cpu-checks).

## 9. Fine-round levels and conditions (plan revision V2)

The user decided the fine round on 2026-12-07 (decision O16), after the coarse validation and test results had been
seen. Plan revision V2 (`refine-logs/EXPERIMENT_PLAN_V2.md` of the project repository) set the rule before any new run
(plan revision V2 §3.2): per kind, two half-steps below the smallest coarse level and the geometric midpoints between
coarse levels up to the upper end of the coarse interval that holds the larger validation (b) crossing of the two
scenes; the same levels for both
scenes; `fixed` arm only; two repeats (k = 0, 1). The coarse levels are reused, not re-run. The levels were written and
locked on va at 2026-12-07 13:08:12 CET (`data/<scene>/levels_v2.json`; lock sha256 room0
`f9a138e8717bf0037dfff90892a8a7a3b13180ca906a62401190984849080627`, office0 `ef156c2536a0090912d2320f5ae44b342cfde8a505bb2ce7aa75dcb8d04ceaa9`), before the first fine-round run.

| κ | New levels (unit of Section 6) | Merged grid (coarse + new) |
|---|---|---|
| `pose_rot` | 0.00308, 0.00638, 0.0273 | 0.00308, 0.00638, 0.0132, 0.0273, 0.0563, 0.241, 1.04, 4.44, 19 |
| `pose_trans` | 0.00868, 0.018, 0.0769 | 0.00868, 0.018, 0.0372, 0.0769, 0.159, 0.683, 2.93, 12.6, 53.8 |
| `blur` | 0.000741, 0.00101, 0.0019, 0.00355, 0.00666 | 0.000741, 0.00101, 0.00139, 0.0019, 0.00259, 0.00355, 0.00486, 0.00666, 0.00913, 0.0171, 0.0321 |
| `exposure` | 0.00276, 0.00507, 0.017, 0.0572 | 0.00276, 0.00507, 0.0093, 0.017, 0.0312, 0.0572, 0.105, 0.354, 1.19, 4 |

- 50 new conditions, built with the same generator and checked with the same checks as the coarse
  ones (Section 8); `blur` uses no random numbers, so one `blur` condition serves both repeats of a level. The V2 selftest
  (`logs/data/s13_selftest_v2.json`, ok: true) checks identity, check record, requested level, no
  blur time clamping and distinct input hashes, and rebuilds one condition per kind byte-identically.
- At the smallest new exposure level, 0.00276 EV, 147–149 of 150 training
  frames are byte-identical to the clean frames ([results.md §11.6](results.md#116-smallest-exposure-level)).
- `blur` levels are exposure times on the nominal 30 Hz time base (an assumption, Section 3).
