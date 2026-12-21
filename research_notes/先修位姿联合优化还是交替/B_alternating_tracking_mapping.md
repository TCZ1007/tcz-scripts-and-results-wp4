# B — Alternating pose / map optimisation: freeze the map to update poses, freeze the poses to update the map (RGB-D Gaussian-splatting and neural SLAM, and offline "train → refine poses against the frozen model → rebuild" schemes)

Conventions used in these notes:
- **[code]** marks behaviour verified in the official repository (raw source or config file), not only in the paper.
- **[pdf]** marks text extracted with `pdftotext` from the public PDF linked in the bullet (the WebFetch summariser could not read these PDFs).
- Numbers are copied from the cited table or page. Units are as reported; "×100" means the paper scales translation errors by 100.
- Everything under "Inferences" is my reasoning, not a claim made by a source. Project numbers come from the task brief or from the earlier project report `reports/3DGS trust region 可行性.md`.
- Not re-collected here (see `research_notes/3DGS trust region 可行性/B_pose_map_joint_and_slam.md`):
  - SplaTAM's silhouette ablation (0.27 → 115.80 cm) and its TUM config (tracking 200 iterations, mapping 30, camera learning rate 0 in mapping, Gaussian learning rates 0 in tracking);
  - Gaussian-SLAM's fr1/desk mask ablation (12.77 cm / 22.96 dB → 2.50 cm / 24.32 dB);
  - Splat-SLAM's consistency filter, BundleFusion's re-integration;
  - the Tosi et al. survey ATE table and LoopSplat's Table 4;
  - GLORIE-SLAM keyframe vs non-keyframe PSNR (20.99 vs 17.65 dB);
  - SPARF, BARF, UP-NeRF, CF-3DGS, InstantSplat, JOGS and Robust-GS details.
  They are only referred to below.
- "fr3/office" in SLAM tables is assumed to be `freiburg3_long_office_household`, as in the earlier notes. None of the fetched papers spells this out.

---

## 1. What do SplaTAM, Gaussian-SLAM, MonoGS (RGB-D), Photo-SLAM, GS-ICP SLAM, Splat-SLAM, GLORIE-SLAM, RTG-SLAM, CG-SLAM, LoopSplat and iMAP, NICE-SLAM, Co-SLAM, ESLAM and Point-SLAM freeze during tracking and mapping? Does mapping also refine keyframe poses, how many iterations do they run, and how is the gauge anchored?

### Takeaway
Every system examined alternates, in one of two forms.

**Coupled photometric systems.** These track by optimising only the current pose against a frozen map:
- Iterations per frame on TUM: 200 for SplaTAM, Gaussian-SLAM, LoopSplat, NICE-SLAM, ESLAM and Point-SLAM; 100 for MonoGS; 25 for CG-SLAM; 10 for Co-SLAM; about 6 for iMAP.
- Tracking usually starts from a constant-velocity guess.
- Mapping then either keeps all poses frozen (SplaTAM, Gaussian-SLAM, LoopSplat, Point-SLAM, GS-ICP SLAM, Splat-SLAM) or jointly refines a small keyframe window. Window sizes: iMAP 5, CG-SLAM 4 + current + recent, MonoGS 8 on TUM, NICE-SLAM 10, ESLAM 20. Co-SLAM refines all keyframes.

**Decoupled systems.** These take poses from a geometric or learned tracker and never refine them photometrically:
- Trackers: ORB-SLAM3 in Photo-SLAM, G-ICP in GS-ICP SLAM, ICP plus an ORB-style backend in RTG-SLAM, DROID dense BA in Splat-SLAM and GLORIE-SLAM.
- They re-anchor or deform the map when poses change.
- They finish with a long map-only refinement at frozen poses: 26,000 iterations in MonoGS and Splat-SLAM (TUM), 30,000 in LoopSplat.

**Gauge.** It is anchored by fixing the first (key)frame:
- NICE-SLAM, Co-SLAM, SplaTAM and apparently Gaussian-SLAM take frame 0 (Gaussian-SLAM: frames 0–1) from the dataset's ground-truth pose.
- MonoGS and Co-SLAM exclude the first keyframe from pose updates; ESLAM fixes the first-frame pose.

**Removing pose refinement from mapping hurts ATE.**
- ESLAM: 7.38 → 11.27 cm (ScanNet) and 0.63 → 4.85 cm (Replica).
- Co-SLAM: 8.75 → 9.72 cm (ScanNet).

### Cited Findings

**Summary table.** Iterations are TUM settings unless noted. Details and sources are in the bullets that follow.

| System | Tracking: optimised (frozen) | Tracking iterations | Mapping: optimised (frozen) | Mapping iterations | Poses refined in mapping? | Gauge |
|---|---|---|---|---|---|---|
| SplaTAM | current pose (Gaussians, learning rate 0) [code] | 200 | Gaussians (camera learning rate 0) [code] | 30 | No | frame 0 takes the dataset (GT) pose: `first_frame_w2c = inv(pose)`, also used as frame 0's estimate in evaluation [code] |
| Gaussian-SLAM | current pose; constant-speed init (map frozen) | 200 [code] | Gaussians of the active submap over its keyframes | 100 per frame; new submap every 50 frames [code] | No sign in code | frames 0 and 1 take the dataset pose, apparently GT [code] |
| LoopSplat | as Gaussian-SLAM | 200 | current submap | 100 | No. After PGO, rigid submap transform; final 30K-iteration colour refinement | not stated |
| MonoGS (RGB-D) | current pose + affine exposure (Gaussians frozen) | 100, early stop at 10⁻⁴ | Gaussians + poses of the 8-keyframe window + 2 random past keyframes | 150 | Yes, windowed joint | uid-0 keyframe excluded from pose updates [code]; colour refinement 26,000 iterations, poses fixed [code] |
| Photo-SLAM | ORB motion-only BA (LM, Huber); Gaussian map not used | – | Gaussians (SGD); poses from ORB-SLAM3 local BA / loop closure | not stated | Geometric BA only | not stated |
| GS-ICP SLAM | G-ICP of frame Gaussians against map Gaussians | not stated | Gaussians (L1 + D-SSIM + depth L1) | "varies depending on the tracking speed" | No mention | not stated |
| RTG-SLAM | frame-to-model point-to-plane ICP on rendered depth/normal + ORB-SLAM2-like backend | not stated | "unstable" Gaussians, window of 4 keyframes | 50 per window | Not stated (backend graph optimisation) | not stated |
| Splat-SLAM | DROID dense BA (local window); loop closure; global BA every 20 keyframes | – | Gaussians + per-keyframe exposure | 60; final 26,000 on TUM | No. Map deformed with keyframes | not stated |
| GLORIE-SLAM | DROID-style dense BA + mono-depth layer | – | neural points with tracker poses | – | No (deformation) | not stated |
| CG-SLAM | current pose; colour + geometric loss, λ = {1.0, 0.6} on TUM | 25 for real-world data (15 on Replica) | scene + extrinsics in a sliding window (k = 4 co-visible + current + recent) | 40–50 | Yes | not stated |
| iMAP | latest-frame pose against a locked network copy; 200 px | 6 (timing table) | MLP + poses of a W = 5 keyframe set | 10 (10–20 per frame) | Yes | first frame "fix[es] the world coordinate frame" |
| NICE-SLAM | current pose; 5,000 px; constant-speed init [code] | 200 [code] | grids + K = 10 keyframe poses (local BA, paper) | 60; 1,500 on first frame [code] | Yes | frame 0 = GT pose [code] |
| Co-SLAM | current pose; 1,024 px; constant-speed init | 10 [code] | scene + all keyframe poses (global BA, 2,048 rays from all keyframes) | 20 every 5 frames; 1,000 on first frame [code] | Yes, global | frame 0 from `batch['c2w']` (GT per docstring); first keyframe excluded from BA [code] |
| ESLAM | current pose; Adam | 200 | feature planes + decoders + poses of W = 20 frames | 60 (5,000 rays) every 4 frames | Yes | first-frame pose fixed |
| Point-SLAM | current pose (map fixed) | 200 (5,000 px) [code] | neural points | 150; 500 on first frame; window 10 [code] | No | not verified |
| BAD SLAM (classical reference) | direct photometric + geometric odometry against last keyframe | – | alternating BA over all keyframes: surfels, then keyframe poses (GN), then intrinsics | until no keyframe moves; +25 iterations offline | Yes, alternating | not stated |

**SplaTAM**
- **Evaluation code [code]:**
  - `align()` is a closed-form Horn alignment with rotation and translation, without scale.
  - `evaluate_ate()` returns `trans_error.mean()`, the mean per-frame translational error, which the code labels "ATE RMSE".
  - `eval()` renders frame 0 and every `eval_every`-th frame of the training trajectory with the estimated poses.
  - The camera is built from `first_frame_w2c = torch.linalg.inv(pose)`, frame 0's dataset (GT) pose. The ATE loop also uses `first_frame_w2c` as frame 0's estimated pose, so frame 0 anchors the gauge. — [SplaTAM eval_helpers.py](https://raw.githubusercontent.com/spla-tam/SplaTAM/main/utils/eval_helpers.py)
- **Iteration counts and learning rates:** see the earlier notes (`B_pose_map_joint_and_slam.md`, §2) and the [SplaTAM TUM config](https://raw.githubusercontent.com/spla-tam/SplaTAM/main/configs/tum/splatam.py).

**Gaussian-SLAM [code]**
- **Tracking:** 200 iterations; camera learning rates rotation 0.002 and translation 0.01; `odometry_type: const_speed`. The alternatives `gt` and `odometer` exist, with the odometer method `hybrid` or `point_to_plane`.
- **Mapping:** 100 iterations with `map_every: 1`; a new submap every 50 frames with a motion heuristic; alpha threshold 0.6. — [Gaussian-SLAM TUM config](https://raw.githubusercontent.com/VladimirYugay/Gaussian-SLAM/main/configs/TUM_RGBD/tum_rgbd.yaml)
- **Pose source:** frames 0 and 1 skip tracking: `if frame_id in [0, 1]: estimated_c2w = self.dataset[frame_id][-1]`. Later frames are tracked from the poses of frames 0, `frame_id-2` and `frame_id-1`.
- **No pose write-back from the mapper and no post-sequence refinement** in `gaussian_slam.py`. — [Gaussian-SLAM gaussian_slam.py](https://raw.githubusercontent.com/VladimirYugay/Gaussian-SLAM/main/src/entities/gaussian_slam.py)

**LoopSplat**
- **Iterations (Table B.1):** tracking / mapping 60 / 100 (Replica), 200 / 100 (TUM-RGBD), 200 / 100 (ScanNet), 300 / 500 (ScanNet++).
- **After PGO:** poses and Gaussian means and covariances get a rigid submap correction, with no Gaussian re-optimisation at that point.
- **Final refinement:** at submap merging, Gaussian centres are initialised from the TSDF-fusion mesh, and "We perform color refinement on the global map for 30K iterations." — [LoopSplat](https://arxiv.org/html/2408.10154)

**MonoGS (RGB-D)**
- **Tracking:** "In tracking only the current camera pose is optimised, without updates to the map representation," together with affine brightness parameters. 100 iterations per frame, with early termination when the pose update is below 10⁻⁴.
- **Mapping:** keyframe poses in the window 𝒲ₖ (|𝒲ₖ| = 8 on TUM, 10 on Replica) are optimised jointly with the Gaussians, plus two random past keyframes; 150 iterations (single-process). — [MonoGS](https://arxiv.org/html/2312.06741)
- **TUM config [code]:** `tracking_itr_num` 100, `mapping_itr_num` 150, `window_size` 8, `pose_window` 3, `kf_interval` 5, `kf_translation` 0.08, `kf_overlap` 0.9, `alpha` 0.9, camera learning rates rotation 0.003 and translation 0.001, initialisation 1,050 iterations. — [MonoGS TUM config](https://raw.githubusercontent.com/muskie82/MonoGS/main/configs/rgbd/tum/base_config.yaml)
- **Backend [code]:**
  - The first keyframe is skipped in both the pose-parameter list and `update_pose` (`if viewpoint.uid == 0: continue`).
  - `color_refinement()` runs `iteration_total = 26000` and steps only the Gaussian optimiser; no pose update. — [MonoGS slam_backend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_backend.py)

**Photo-SLAM**
- **Localisation:** motion-only BA (LM with Huber cost) on ORB matches.
- **Geometry thread:** local BA over keyframes and covisible points; keyframes outside the local set keep fixed poses. Loop closure corrects keyframes and primitives by a similarity transform.
- **Not described:** any photometric pose refinement, and mapping iteration counts. — [Photo-SLAM](https://arxiv.org/html/2311.16728)

**GS-ICP SLAM**
- G-ICP aligns current-frame Gaussians to map Gaussians, "a coupled approach that shares a single map during tracking and mapping processes."
- Mapping optimises Gaussian parameters with L1, D-SSIM and depth L1. Pose refinement in mapping is not mentioned.
- Map-optimisation iterations "varies depending on the tracking speed."
- In the best keyframe configuration, every 10th frame is also added as a mapping-only keyframe. — [GS-ICP SLAM](https://arxiv.org/html/2403.12550)

**RTG-SLAM**
- **Tracking:** frame-to-model ICP. Depth and normal maps are rendered from the previous frame's Gaussians, and the point-to-plane error is minimised with multi-level ICP. A back-end thread "similar to ORB-SLAM2" keeps 3D landmarks for graph optimisation.
- **Mapping:** 50 iterations per window (window of 4 keyframes on TUM); a new keyframe when rotation exceeds 30° or translation exceeds 0.3 m.
- **Global optimisation:** keeps Gaussian positions fixed, uses 0.1× learning rates and the top 40% colour-error pixels, and runs 10× the number of keyframes after scanning.
- **Backend ablation (Table 16, ATE cm):** without backend 5.39 (fr1/desk) / 1.63 (fr2/xyz) vs 1.66 / 0.38 with it. The paper says the backend matters more on TUM "because the ICP may be performed on the Gaussians still under optimization." — [RTG-SLAM](https://arxiv.org/html/2404.19706)

**Splat-SLAM**
- **Tracking:** DBA over a sliding window; loop edges when mean flow < 25 and frame gap > 20; "online global BA every 20 keyframes."
- **Mapping:** 60 iterations, optimising Gaussians and per-keyframe exposure only.
- **Final refinement:** after the last global BA and map deformation, β = 26,000 iterations on TUM-RGBD and ScanNet (2,000 on Replica). Each iteration uses one random frame, with no pruning or densification. — [Splat-SLAM](https://arxiv.org/html/2405.16544)

**GLORIE-SLAM.** Mapping uses tracker poses and optimises only features and decoder. Points are re-anchored ("deformed") to new keyframe poses before each mapping phase (details in the earlier notes). — [GLORIE-SLAM](https://arxiv.org/html/2403.19549)

**CG-SLAM**
- **Tracking:** ℒ = λ₁ℒcolor + λ₂ℒgeo with λ = {1.0, 0.6} on TUM and ScanNet, "Given the fixed scene representation"; 15 iterations on Replica, 25 "for challenging real-world scenes."
- **Mapping:** sliding BA "jointly optimize[s] camera extrinsics and scene representation in this window" (k = 4 co-visible keyframes + current + recent); 40–50 iterations on TUM and ScanNet. — [CG-SLAM](https://arxiv.org/html/2403.16095)

**iMAP**
- **Tracking:** "continuously optimises the pose of the latest frame with respect to the fixed scene network" (locked copy); 200 pixels; Table 4 times "tracking (6 iterations)."
- **Mapping:** "jointly optimises the network and the camera poses of selected keyframes," with W = 5 (3 keyframes sampled by loss, plus the last keyframe and the live frame) and "mapping (10 iterations)" (10–20 per frame).
- **Gauge:** "The first frame is always selected to initialise the network and fix the world coordinate frame."
- **Interplay:** "The tracked pose initialisation is refined in the mapping process for selected keyframes." — [iMAP](https://ar5iv.labs.arxiv.org/html/2103.12352)

**NICE-SLAM [code]**
- **TUM config:** tracking 200 iterations, 5,000 pixels, learning rate 0.01, `const_speed_assumption: True`; mapping 60 iterations (1,500 on the first frame), `keyframe_every` 50, `mapping_window_size` 10. — [NICE-SLAM TUM config](https://raw.githubusercontent.com/cvg/nice-slam/master/configs/TUM_RGBD/tum.yaml)
- **Tracker code:** `if idx == 0 or self.gt_camera: c2w = gt_c2w`, so frame 0 takes the GT pose. The constant-speed guess is `delta@pre_c2w`.
- **Outlier mask:** the 10×-median mask is applied only when `handle_dynamic` is on; otherwise only `gt_depth > 0`. — [NICE-SLAM Tracker.py](https://raw.githubusercontent.com/cvg/nice-slam/master/src/Tracker.py)
- **Local BA (paper):** refines K = 10 keyframe poses on TUM (earlier notes).

**Co-SLAM**
- **Tracking:** constant-speed init T_t = T_{t−1}T_{t−2}⁻¹T_{t−1}; 1,024 pixels; 10 iterations.
- **Global BA:** "jointly optimize[s] the scene representation θ and all camera poses {ξt}" with 2,048 rays sampled from all keyframes.
  - **Alternating step:** θ is optimised for k_m steps, then poses are updated "using the accumulated gradient on camera parameters."
- **Ablation (ScanNet, mean ATE cm, Table 6 and Supp. Table 8):**

  | Variant | ATE (cm) | Std |
  |---|---|---|
  | w/o BA | 16.81 | – |
  | Local BA, 10 keyframes | 9.69 | – |
  | Global BA, 10 random keyframes | 9.54 | – |
  | Global BA, all keyframes | 8.75 | 0.33 |
  | Global BA without pose optimisation (GBA‡) | 9.72 | – |

  — [Co-SLAM](https://arxiv.org/html/2304.14377)
- **TUM config [code]:** tracking 10 iterations; mapping 20 iterations with `map_every` 5 and `keyframe_every` 5; `first_iters` 1,000; pose learning rates 0.01 (tracking) and 0.001 (mapping). — [Co-SLAM TUM config](https://raw.githubusercontent.com/HengyiWang/Co-SLAM/main/configs/Tum/tum.yaml)
- **Gauge [code]:** `poses_fixed = ... poses[:1]`; only `poses[1:]` go to the pose optimiser; frame 0 comes from `batch['c2w'][0]`. Pose steps are taken every `pose_accum_step` iterations. — [Co-SLAM coslam.py](https://raw.githubusercontent.com/HengyiWang/Co-SLAM/main/coslam.py)

**ESLAM**
- **Tracking:** camera parameters only, Adam, "No second-order optimizers or manifold operations"; 200 iterations on TUM. Pixels are excluded if their depth error exceeds 10× the batch median.
- **Mapping:** "we jointly optimize the feature planes, MLP decoders, and camera poses of the W selected frames." W = 20 (current frame, previous two keyframes, 17 random keyframes); every 4 frames; 60 iterations and 5,000 rays on TUM.
- **Gauge:** for the first frame "we fix the camera pose."
- **Ablation (Table 3 h):** without pose optimisation in mapping, ATE goes 7.38 → 11.27 cm (ScanNet) and 0.63 → 4.85 cm (Replica). — [ESLAM](https://arxiv.org/html/2211.11704v2)

**Point-SLAM [code]:** tracking 200 iterations with 5,000 pixels; mapping 150 iterations (500 on the first frame, `geo_iter_first` 200), 10,000 pixels, `mapping_window_size` 10. — [Point-SLAM TUM config](https://raw.githubusercontent.com/eriksandstroem/Point-SLAM/main/configs/TUM_RGBD/tum.yaml). The map is fixed during tracking and there is no BA (earlier notes).

**BAD SLAM (classical dense RGB-D BA; [pdf])**
- **Why alternate:** "Jointly optimizing all parameters using a second-order method such as Gauss-Newton thus quickly becomes slow, even when using the Schur complement. We thus use alternating optimization, which can still perform competitively for strongly connected problems."
- **Algorithm 1, per iteration:**
  1. update surfel normals;
  2. optimise surfel positions and descriptors (independent 2×2 systems);
  3. optimise all keyframe poses with Gauss-Newton;
  4. optionally optimise intrinsics;
  5. stop "if no keyframe moved";
  6. merge and delete surfels for moved keyframes.
- **Why surfel updates are interleaved:** "Changing keyframe poses can otherwise result in scene parts not being covered by surfels."
- **Front end and keyframes:** "standard direct photometric and geometric image alignment"; every 10th frame is a keyframe. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)

### Inferences
- **Two ways the work is split.**
  - *Coupled systems:* the pose step is the expensive, masked step (100–200 iterations per frame, few pixels, silhouette or α masks, constant-velocity prior). The map step is cheaper per call and unmasked. Pose refinement inside mapping is limited to a small window (4–20 keyframes), except in Co-SLAM (all keyframes, with the first fixed).
  - *Decoupled systems:* the Gaussian map is never used to move poses, except through rendered depth for ICP in RTG-SLAM and GS-ICP SLAM. The map is re-anchored rigidly or by deformation when poses change. A long frozen-pose refinement (26–30K iterations) comes at the end.
  - The project's current pipeline (geometric pose graph → frozen-camera splatfacto) is the decoupled pattern.
- **No system leaves every pose free without an anchor.** Every system that refines poses in mapping keeps a reference frame fixed: the first keyframe excluded (MonoGS, Co-SLAM), the first pose fixed (ESLAM), or the first frame defining the world (iMAP). Several also take frame 0 from ground truth (NICE-SLAM, Co-SLAM, SplaTAM, and Gaussian-SLAM for two frames).
  - nerfstudio's camera optimiser has no fixed camera, only a weak penalty (earlier report), unlike all systems listed.
  - The frame-0-from-GT convention is not available under the project's no-GT protocol. It also means SLAM maps start in the reference gauge, which matters when rendering at reference poses.
- **Joint refinement in mapping is a 1.1–7.7× ATE factor in neural SLAM.** ESLAM 4.85 / 0.63 ≈ 7.7× on Replica; Co-SLAM 9.72 / 8.75 ≈ 1.1×; NICE-SLAM 37.74 / 9.63 ≈ 3.9× (earlier notes).
  - These are online, incremental settings where tracking drift accumulates. In an offline setting with independent per-frame jitter, the closest analogue is an all-keyframe BA with one fixed frame (Co-SLAM style).

### Gaps
- **Iteration counts not found:** Photo-SLAM mapping, GS-ICP tracking (G-ICP), RTG-SLAM ICP, and GLORIE-SLAM.
- **Gauge not stated:** Splat-SLAM, GLORIE-SLAM, CG-SLAM, RTG-SLAM, GS-ICP SLAM, Photo-SLAM and BAD SLAM do not say how they anchor the gauge in the text read.
- **Not verified in code:** Point-SLAM's and ESLAM's first-frame handling, and whether NICE-SLAM's TUM run actually enables the BA flag. Only the paper statement was seen; the BA flags are not in the TUM config file.
- **Gaussian-SLAM's `dataset[frame_id][-1]`** is very likely the GT pose, but the dataset class was not read.

---

## 2. Tracking accuracy (ATE RMSE and its alignment) and rendering quality (PSNR, and on which views) on TUM fr1/desk and fr3/office

### Takeaway
**ATE.** The lowest fr1/desk / fr3/office ATEs come from geometric or learned trackers with BA or loop closure, plus MonoGS's windowed joint BA:

| System | fr1/desk (cm) | fr3/office (cm) | Note |
|---|---|---|---|
| ORB-SLAM2 | 1.6 | 1.0 | |
| MonoGS RGB-D | 1.50 | 1.49 | |
| Splat-SLAM / GLORIE | 1.6 | 1.4 | RGB-only |
| RTG-SLAM | 1.66 | 1.13 | |
| BAD SLAM | 1.7 | 1.7 | |
| LoopSplat | 2.08 | 3.22 | photometric frame-to-model |
| Gaussian-SLAM | 2.6 | 4.6 | photometric frame-to-model |
| SplaTAM | 3.35 | 5.16 | photometric frame-to-model |

**Alignment.** Where stated, RGB-D alignment is rigid:
- SplaTAM: Horn alignment, and the reported value is a mean, not an RMS [code];
- MonoGS: no scale, keyframes only;
- BAD SLAM: SE(3) Umeyama, RMSE.

Most other papers do not say.

**PSNR.** Almost always measured on training views or keyframes at the estimated poses:

| System | fr1/desk (dB) | fr3/office (dB) | Views |
|---|---|---|---|
| Splat-SLAM | 25.61 | 26.05 | keyframes |
| Gaussian-SLAM | 24.01 | 26.13 | training views |
| SplaTAM | 22.00 | 21.90 | training views |
| LoopSplat | 22.03 | 23.47 | training views |
| Photo-SLAM | 20.87 | 22.74 | not stated |

**Exceptions:**
- MonoGS renders every 5th non-keyframe; its TUM mean is 21.89 dB without SH and 24.37 dB with SH.
- MonoGS's offline "ORB+GS" baseline (ORB-SLAM poses + 3DGS) scores 25.12 / 25.44 dB on the same TUM mean, about 3.2 dB above MonoGS itself.

**Discrepancies.** Cross-paper numbers for the same method differ by up to an order of magnitude. Photo-SLAM's re-runs give NICE-SLAM 19.3 cm on fr1/desk, against 2.7 cm in NICE-SLAM's own paper.

### Cited Findings

**ATE RMSE (cm) on TUM, as reported (fr1/desk / fr2/xyz / fr3/office)**

| Method | Own paper | Other papers' tables |
|---|---|---|
| SplaTAM | 3.35 / 1.24 / 5.16 (earlier notes) | 3.3 / 1.3 / 5.1 (GS-ICP); 3.33 / 1.55 / 5.28 (RTG); 3.4 / 1.2 / 5.2 (Splat-SLAM) |
| Gaussian-SLAM | 2.6 / 1.3 / 4.6 (earlier notes) | 2.73 / 1.39 / 5.31 (LoopSplat) |
| LoopSplat | 2.08 / 1.58 / 3.22; 5-sequence average 3.33 | – |
| MonoGS RGB-D | 1.50 / 1.44 / 1.49 | 1.59 / 1.44 / 1.49 (LoopSplat); 1.4 / 1.4 / 1.5 (Splat-SLAM) |
| Photo-SLAM (RGB-D) | 2.603 / 0.346 / 1.001 (mean of 5 runs) | 2.6 / 0.3 / 1.0 (GS-ICP); 1.5 / 1.0 / 1.3 (Splat-SLAM) |
| GS-ICP SLAM | 2.7 / 1.8 / 2.7 (limited to 30 FPS) | – |
| RTG-SLAM | 1.66 / 0.38 / 1.13 | – |
| Splat-SLAM / GLORIE-SLAM (RGB-only) | 1.6 / 0.2 / 1.4 | – |
| CG-SLAM | 2.43 / 1.20 / 2.45 | – |
| iMAP | 4.9 / 2.0 / 5.8 | 4.90 / 2.05 / 5.80 (ESLAM) |
| NICE-SLAM | 2.7 / 1.8 / 3.0 (best of 5; earlier notes) | 4.26 / 6.19 / 3.87 (MonoGS); 2.85 / 2.39 / 3.02 (ESLAM); 2.8 / 2.1 / 7.2 (GS-ICP); 4.30 / 31.73 / 3.87 (RTG); 19.317 / 36.103 / 25.309 (Photo-SLAM) |
| Co-SLAM | 2.7 / 1.9 / 2.6 ("Ours"); 2.4 / 1.7 / 2.4 (Ours†, 20 tracking iterations) | 2.92 / 1.75 / 3.55 (RTG); 3.094 / 31.347 / 25.374 (Photo-SLAM) |
| ESLAM | 2.47 / 1.11 / 2.42 | 2.49 / 1.11 / 2.74 (RTG); 3.359 / 31.448 / 25.808 (Photo-SLAM) |
| Point-SLAM | 4.34 / 1.31 / 3.48 | 2.56 / 1.20 / 3.37 (RTG); 2.7 / 1.3 / 3.9 (GS-ICP) |
| BAD SLAM | 1.7 / 1.1 / 1.7 | – |
| BAD SLAM, fixed intrinsics | 3.6 / 1.2 / 2.5 | – |
| ORB-SLAM2 | – | 1.6 / 0.4 / 1.0 (BAD SLAM table) |
| ORB-SLAM3 | – | 1.724 / 0.385 / 1.698 (Photo-SLAM) |
| BundleFusion | – | 1.6 / 1.1 / 2.2 (BAD SLAM table) |
| ElasticFusion | – | 2.0 / 1.1 / 1.7 (BAD SLAM table); 2.53 / 1.17 / 2.52 (RTG) |
| DVO SLAM | – | 2.1 / 1.8 / 3.5 (BAD SLAM table) |

Sources: [GS-ICP SLAM](https://arxiv.org/html/2403.12550); [RTG-SLAM](https://arxiv.org/html/2404.19706); [Splat-SLAM](https://arxiv.org/html/2405.16544); [LoopSplat](https://arxiv.org/html/2408.10154); [MonoGS](https://arxiv.org/html/2312.06741); [Photo-SLAM](https://arxiv.org/html/2311.16728); [CG-SLAM](https://arxiv.org/html/2403.16095); [iMAP](https://ar5iv.labs.arxiv.org/html/2103.12352); [ESLAM](https://arxiv.org/html/2211.11704v2); [Co-SLAM](https://arxiv.org/html/2304.14377); [BAD SLAM [pdf]](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf).

- **DROID-SLAM in Photo-SLAM's RGB-D table:** 91.985 / 41.833 / 160.141 cm. These re-run values are far from other papers. They are treated as failed runs here; the paper gives no explanation. — [Photo-SLAM](https://arxiv.org/html/2311.16728)
- **BAD SLAM on fixed intrinsics:** its results "without intrinsics and depth deformation optimization are clearly worse" — 3.6 vs 1.7 cm on fr1/desk and 2.5 vs 1.7 cm on fr3/office. The authors conclude that "the depth camera's inaccurate (internal) calibration affects SLAM methods and should be calibrated." [pdf] — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **DVO-SLAM's own ATE table (m):** fr1/desk 0.021 vs RGB-D SLAM 0.023, MRSMap 0.043, KinFu 0.057; fr3/office 0.035 for DVO-SLAM (the other entries in that row are not legible in the extracted text). [pdf] — [Kerl et al. IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)

**How ATE is aligned**

| Method | Alignment and statistic |
|---|---|
| SplaTAM | Horn, rotation + translation, no scale; reports the mean of per-frame errors over all frames, labelled "ATE RMSE" [code] — [eval_helpers.py](https://raw.githubusercontent.com/spla-tam/SplaTAM/main/utils/eval_helpers.py) |
| MonoGS | RGB-D "without scale adjustment"; monocular with scale alignment; "Keyframe ATE RMSE" — [MonoGS](https://arxiv.org/html/2312.06741) |
| BAD SLAM | "aligning the estimated trajectory to the ground truth with a transformation in SE(3) … applying the Umeyama method," then the RMSE of translational differences — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| Co-SLAM | rigid transformation (stated for ScanNet only) — [Co-SLAM](https://arxiv.org/html/2304.14377) |
| Photo-SLAM | evo package, alignment unstated — [Photo-SLAM](https://arxiv.org/html/2311.16728) |
| GS-ICP, RTG, CG-SLAM, ESLAM, iMAP, LoopSplat, Splat-SLAM | not stated in the text read |

**Rendering on TUM, and which views**

| System | fr1/desk | fr2/xyz | fr3/office | Views evaluated |
|---|---|---|---|---|
| Splat-SLAM | 25.61 | 29.53 | 26.05 | keyframes vs sensor images; avg over 5 sequences 25.85 |
| GLORIE-SLAM* | 20.26 | 25.62 | 21.21 | keyframes |
| Gaussian-SLAM | 24.01 | 25.02 | 26.13 | training views; submaps, not a global map |
| SplaTAM | 22.00 | 24.50 | 21.90 | training views |
| LoopSplat | 22.03 (SSIM 0.849, LPIPS 0.307) | 22.68 | 23.47 (SSIM 0.879, LPIPS 0.253) | training views; average 22.72 |
| Photo-SLAM | 20.870 (SSIM 0.743, LPIPS 0.239) | 22.094 | 22.744 (SSIM 0.780, LPIPS 0.154) | frames not specified; mean of 5 runs |
| Photo-SLAM (Splat-SLAM's table) | 20.97 | 21.07 | 19.59 | keyframes |

Sources: [Splat-SLAM](https://arxiv.org/html/2405.16544); [LoopSplat](https://arxiv.org/html/2408.10154); [Photo-SLAM](https://arxiv.org/html/2311.16728).

- **LoopSplat caveat:** training-view evaluation "may yield too optimistic results." — [LoopSplat](https://arxiv.org/html/2408.10154)
- **Other rows of LoopSplat Table E.2 (fr1/desk / fr3/office PSNR):** NICE-SLAM 13.83 / 12.89, ESLAM 11.29 / 17.02, Point-SLAM 13.87 / 18.43. Photo-SLAM's re-runs instead give ESLAM 17.497 / 19.113 and Co-SLAM 16.419 / 17.863. — [LoopSplat](https://arxiv.org/html/2408.10154); [Photo-SLAM](https://arxiv.org/html/2311.16728)
- **GS-ICP SLAM** reports only TUM averages and does not say which frames are rendered:

  | Method | PSNR | SSIM | LPIPS | FPS |
  |---|---|---|---|---|
  | GS-ICP, limited to 30 FPS | 20.72 | 0.768 | 0.218 | 29.99 |
  | GS-ICP, unlimited | 19.62 | 0.750 | 0.240 | 73.92 |
  | SplaTAM* | 23.46 | 0.906 | 0.156 | 0.32 |
  | Photo-SLAM | 21.90 | 0.763 | 0.187 | – |
  | Point-SLAM* | 21.40 | – | – | – |
  | NICE-SLAM* | 14.10 | – | – | – |

  — [GS-ICP SLAM](https://arxiv.org/html/2403.12550)
- **MonoGS:**
  - Protocol: "on every fifth frame, rendering metrics are computed. We exclude the keyframes (training views)."
  - Table 15, TUM RGB-D mean only: MonoGS 21.89 dB (w/o SH) and 24.37 dB (w/ SH); Point-SLAM 21.39; ORB+GS 25.12 (w/o SH) and 25.44 (w/ SH).
  - ORB+GS is defined as: "We have run RGB-D ORB-SLAM to recover the poses and train 3DGS with the poses and sensor depth of the keyframes, equivalent to performing offline splatting."
  - On Replica the order reverses: MonoGS 38.94 vs ORB+GS 37.11.
  - The text says "we find no significant difference across the rendering metrics." — [MonoGS](https://arxiv.org/html/2312.06741)
- **RTG-SLAM** reports no TUM rendering, only Replica training views and ScanNet++ test views. — [RTG-SLAM](https://arxiv.org/html/2404.19706)

### Inferences
- **No fetched paper matches the project's protocol.** None renders held-out frames at the reference (mocap) poses without alignment.
  - The closest is MonoGS's non-keyframe evaluation, but it renders at the tracker's estimated poses. A global gauge offset or a consistent per-frame bias between map and trajectory therefore costs nothing there.
  - SplaTAM's evaluation does the same: estimated poses on training-trajectory frames [code].
  - SLAM PSNR numbers therefore cannot be compared with the project's validation PSNR.
- **Decoupled geometric poses with offline 3DGS can beat coupled photometric SLAM on TUM rendering.** MonoGS's own TUM table shows ORB-SLAM poses + offline 3DGS at 25.12 dB vs 21.89 dB for MonoGS, both without SH and on the same 5th-frame non-keyframe protocol. This is the closest published analogue of the project's "Robust then Frozen-camera mapping" design.
- **The project's 1.5–2.6 cm is mid-table.** It sits between photometric frame-to-model GS SLAM (2.1–5.3 cm on fr1/desk and fr3/office) and the best calibrated or BA systems (1.0–1.7 cm). It is close to BAD SLAM with fixed factory intrinsics (3.6 / 2.5 cm). This is a cross-protocol comparison: aligned ATE vs the project's distance to the reference, and full sequences vs 186–215 subsampled training frames. Treat it as indicative only.

### Gaps
- **MonoGS RGB-D** per-sequence TUM PSNR was not found; Table 15 gives TUM means only.
- **No held-out-view TUM rendering at GT poses** was found for any system.
- **ATE alignment and statistic are unstated** for most systems: RMSE vs mean, SE(3) vs Sim(3), all frames vs keyframes. Only SplaTAM's code was checked, and it reports a mean.
- **Photo-SLAM's PSNR frames** and **GS-ICP SLAM's rendered frames** are unspecified.

---

## 3. Sensitivity to poor initialisation: convergence basins of photometric (and photometric + depth) pose refinement against a trained model; injected-noise experiments; does a map built with wrong poses lock in the errors, or can repeated alternation recover?

### Takeaway
**Basin studies refine poses against a map trained with accurate poses.** Under that condition, render-and-compare converges from fairly large errors on synthetic or object-centric data:
- iNeRF: 90.5% success from 10–20° and 65.5% from 20–40° (iComMa's re-run).
- iComMa: 100% from both ranges.
- MonoGS 3DGS: 79–82% success from 0.2–1.2 m translation offsets on Replica.

Convergence is weaker on real forward-facing data:
- iNeRF on LLFF: 55% of poses below 5° rotation error and 39% below 5 cm.
- Photometric-only refinement fails 38% of the time from 30–50° (iComMa ablation).
- BAD SLAM states that direct alignment's "convergence region is small."

**SLAM tracking stays far inside the basin.** TUM per-frame motion at 30 Hz is about 1.4 cm / 0.78° (fr1/desk) and 0.8 cm / 0.34° (fr3). SplaTAM still degrades without constant-velocity initialisation (0.27 → 2.95 cm on Replica).

**Joint optimisation from scratch recovers from about 15° noise only in easy, dense settings.** BARF recovers from 14.9° on synthetic data with coarse-to-fine, while naive positional encoding is left at 6.17° and −5.4 dB. BARF fails at 15° with 3 DTU views.

**There is direct evidence of "lock-in":**
- **ProbProj analysis:** with misaligned splats, centre gradients decay exponentially while amplitude gradients persist.
- **SPARF:** early pose exploration leaves "blurry surfaces," so poses are frozen and the networks retrained.
- **UP-NeRF:** the NeRF "tries to fit the scene" instead of the pose.
- **MonoGS:** wrong initial geometry breaks tracking.
- **RTG-SLAM:** ICP against Gaussians still under optimisation needs a backend.
- **LoopSplat:** applying loop closure only at the end gives 12.54 cm, vs 3.33 cm online.

**Recovery comes from re-anchoring or retraining, not from simply continuing:**
- GLORIE-SLAM's deformation: +5.4 dB;
- NoPe-NeRF retrained from scratch with fixed poses: +0.02 / +0.39 dB on average.

### Cited Findings

**Basin of render-and-compare pose refinement against a fixed, well-trained model**

| Study | Model and data | Initial perturbation | Success criterion | Result |
|---|---|---|---|---|
| iNeRF (IROS 2021) | NeRF, synthetic | rotation uniform in [−40°, 40°] about a random axis; translation [−0.2, 0.2] m per axis; 5 inits per image | < 5°, < 5 cm | 71% (rot) / 73% (trans) at batch 1,024 |
| iNeRF | NeRF, LLFF | same rotation; translation [−0.1, 0.1] m | < 5°, < 5 cm | 55% / 39% at batch 1,024; "more than 70%" below both thresholds at batch 2,048 |
| iComMa (re-running iNeRF) | synthetic; iNeRF on NeRF, iComMa on 3DGS | ±[10°, 20°] / ±[20°, 40°] | < 5°, < 0.05 | iNeRF 90.5% / 65.5% (12.66 s / 23.33 s); iComMa 100% / 100% (1.13 s / 1.57 s) |
| iComMa, Fig. 3 | 3DGS, synthetic | ±[0°, 20°] | 5° / 1° | iNeRF ≈ 80% at 5°, ≈ 30% at 1° |
| iComMa ablation | 3DGS, synthetic / 360° | ±[30°, 50°] | 5°, 0.05 | failure rate: full 0.090 / 0.095; photometric only ("w/o Matching") 0.380 / 0.385; matching only ("w/o Comparing") 0.140 / 0.145 |
| MonoGS basin test | Replica; 9 training views in a 0.5 m square, 30k iterations | translation-only offsets at radii 0.2–1.2 m; 67 test views per sequence | within 1 cm after 1,000 iterations | 3DGS 0.79 (RGB) / 0.82 (RGB-D); hash-grid SDF 0.14; MLP SDF 0.33 |
| Look Gauss, No Pose | 3DGS, LLFF | ±15° per axis, ±0.15 world units | Rot@5, Pos@0.05 | theirs 0.987 / 0.955; piNeRF single hypothesis 0.680 / 0.656; multi-hypothesis 0.808 / 0.760 |
| GS-CPR (ICLR 2025) | Cambridge (ShopFacade perturbation test); NeFeS uses a neural feature field, GS-CPR a 3DGS | rotation / translation jitter | – | NeFeS (render-and-compare with features) helps only for rotation < 35° and translation < 4 m; GS-CPR (MASt3R matching, one shot): 50° → 7°, 55° → 26°, 60° → 83° average error |

Sources: [iNeRF](https://ar5iv.labs.arxiv.org/html/2012.05877); [iComMa](https://arxiv.org/html/2312.09031); [MonoGS](https://arxiv.org/html/2312.06741); [Look Gauss, No Pose](https://arxiv.org/html/2410.08743v1); [GS-CPR](https://arxiv.org/html/2408.11085v4).

- **iNeRF on its loss landscape:** the loss is non-convex over SE(3), and interest-point sampling is "prone to local minima." For tracking, fewer than 10 iterations suffice to converge. — [iNeRF](https://ar5iv.labs.arxiv.org/html/2012.05877)
- **iComMa on large errors:** in "significant angular deviations, generating precise gradient information through local appearance comparisons is difficult." — [iComMa](https://arxiv.org/html/2312.09031)
- **MonoGS's explanation of its basin:** "anisotropic Gaussians form a smooth gradient in 3D space, increasing the convergence basin," as opposed to hashing and positional encoding, "which can lead to signal conflict." This is the authors' explanation and is not separately tested. — [MonoGS](https://arxiv.org/html/2312.06741)
- **GS-CPR 7-Scenes averages (median cm / °):**

  | Starting estimate | Initial | + NeFeS50 | + GS-CPR |
  |---|---|---|---|
  | DFNet | 6 / 1.93 | 2.4 / 0.79 | 1.1 / 0.34 |
  | ACE | 1.1 / 0.34 | – | 0.8 / 0.25 |

  Per query, NeFeS50 takes 10 s and GS-CPR about 0.18 s. — [GS-CPR](https://arxiv.org/html/2408.11085v4)
- **BAD SLAM [pdf]:**
  - "as a general limitation of direct image alignment and thus direct BA, the convergence region is small."
  - "a pose graph optimization step upon a loop detection pushes old keyframes out of their convergence region" is "conceivable" (not observed).
  - Suggested remedy: "couple direct BA with a well-converging but inaccurate method. This way, it could stay close to the solution of the other method and is thus likely to converge, while acting as a refinement." — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **TUM motion statistics:**
  - fr1/desk: 23.40 s, 9.263 m, average 0.413 m/s and 23.327°/s.
  - fr3/long_office_household: 87.09 s, 21.455 m, 0.249 m/s and 10.188°/s, trajectory 5.12 × 4.89 × 0.54 m. — [TUM RGB-D download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)

**How far joint (map + pose) optimisation from scratch can start**
- **BARF, synthetic:**
  - Noise: δp ∼ 𝒩(0, 0.15 I), which "corresponds to a standard deviation of 14.9°" in rotation and 0.26 in translation.
  - Results (mean over 8 scenes):

    | Variant | Rotation error | Translation (×100) | PSNR |
    |---|---|---|---|
    | BARF | 0.193° | 0.756 | 27.50 dB |
    | Naive full positional encoding | 6.167° | 11.303 | 22.12 dB |
    | Reference NeRF with GT poses | – | – | 29.40 dB |

  - BARF "can widen the basin of attraction"; naive encoding is "sensitive to initialization." — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **SPARF, DTU with 3 views:**
  - "15% of additive gaussian noise" gives about 15° initial rotation error.
  - BARF ends at 10.33°, translation 51.5 (×100) and 10.71 dB: "BARF, RegBARF, and DistBARF completely fail to register the poses." — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **SplaTAM, Replica Room 0:** without velocity propagation (initialising from the previous pose), ATE 0.27 → 2.95 cm and PSNR 32.81 → 25.40 dB (earlier notes). — [SplaTAM](https://arxiv.org/html/2312.02126)

**Injected-noise experiments that train the map from the noisy poses**
- **Look Gauss, No Pose, Replica:**
  - Setup: "we perturb the poses by sampling gaussian noise in the tangent space with a standard deviation of 0.05," followed by joint optimisation.
  - Result: mean PSNR 34.335, RPE_t 1.274, RPE_r 0.283, ATE 0.051.
  - Missing: units, initial error and baselines are not reported. Pose metrics use Procrustes alignment, and test poses are optimised for up to 200 steps.
  - The paper also states "the Gaussian Splatting algorithm is extremely sensitive to inaccurate camera poses, deteriorating even with very small distortions," without numbers. — [Look Gauss, No Pose](https://arxiv.org/html/2410.08743v1)
- **ProbProj [preprint, Dec 2026]:**
  - Setup: rotation-only perturbation of 20 frames of a pretrained Garden scene, σ = 0.1 per axis, sampled independently per frame (units not stated).
  - Results: only stride-perturbation PSNR gains of 0.03–0.81 dB over LiteGS; there is no noise sweep. — [ProbProj](https://arxiv.org/html/2612.18122v2)

**Evidence that a map built with wrong poses locks the error in**
- **ProbProj, mechanism (1D analysis plus a Garden yaw-sweep diagnostic):**
  - "the center gradient decays exponentially while the amplitude gradient remains nonzero." Optimisation can then shrink a misplaced splat's amplitude without moving it.
  - When a splat is far from its structure, "its center can receive little useful alignment signal."
  - "persistently misregistered observations may then distort the shared reconstruction."
  - The authors note the 1D example "does not prove vanishing of every primitive gradient." — [ProbProj](https://arxiv.org/html/2612.18122v2)
- **SPARF:** "due to the exploration of the pose space at the early stages of training, the learned scene tends to showcase blurry surfaces. As a result, in the second training stage, we freeze the pose estimates and train both the coarse and fine networks." — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **MonoGS (monocular):** without pruning, randomly initialised Gaussians risk "incorrect initial geometry for other views." ATE is 78.2 / 4.5 / 57.0 cm (average 46.6) vs 3.96 cm with pruning. — [MonoGS](https://arxiv.org/html/2312.06741)
- **RTG-SLAM:** ICP "may be performed on the Gaussians still under optimization." Without the backend, ATE is 5.39 vs 1.66 cm (fr1/desk) and 1.63 vs 0.38 cm (fr2/xyz). — [RTG-SLAM](https://arxiv.org/html/2404.19706)
- **LoopSplat (Table E.4):** loop closure and PGO applied once after the input ends (offline) give TUM ATE 12.54 cm, vs 3.33 cm when applied online. — [LoopSplat](https://arxiv.org/html/2408.10154)
- **Zhou & Koltun (SIGGRAPH 2014) [pdf]:**
  - Colour maps fused with imprecise RGB-D poses "suffer from blurring, ghosting, and other visual artifacts."
  - Listed causes: imprecise poses "estimated from the same noisy data," depth and colour shutters that "are not perfectly synchronized," and optical distortion. — [Zhou & Koltun](https://www.cs.princeton.edu/courses/archive/fall16/cos526/papers/zhou14.pdf)
- **Already in the earlier notes:**
  - UP-NeRF: the model "tries to fit the scene by optimizing NeRF, rather than pursuing accurate pose optimization."
  - GLORIE-SLAM: re-anchoring the map after pose updates raises PSNR from 25.52 to 30.89.
  - Splat-SLAM on ScanNet: 27.95 → 29.58.

**Evidence that re-anchoring, retraining or alternation recovers**
- **NoPe-NeRF "Ours-r":** "we fix the optimised poses and train a NeRF model from scratch."
  - ScanNet mean 31.86 → 31.88 dB. Per scene, 0079_00 rises +0.65 dB (32.47 → 33.12), but 0418_00 drops −0.84 dB (31.33 → 30.49).
  - Tanks and Temples mean 26.34 → 26.73 dB, with Church +1.57 dB (25.17 → 26.74).
  - Pose errors for Ours-r are not reported. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **iNeRF self-supervision:**
  - Procedure: train NeRF on a labelled subset, estimate the remaining poses with iNeRF, and retrain from scratch. The authors say this can reduce labelled images by 25% "while maintaining reconstruction quality."
  - Low-label failure: with only 10% labelled, PSNR is 15.64 vs 18.5.
  - The per-condition table values (24.94, 24.64, 24.18, 23.89, 21.85) could not be mapped reliably to conditions from the extraction. — [iNeRF](https://ar5iv.labs.arxiv.org/html/2012.05877)
- **Zhou & Koltun (alternation over map colours and all poses, [pdf]):** pose-only alternating optimisation lowers the normalised photometric residual over 200 iterations:

  | Model | Initial | After 200 iterations |
  |---|---|---|
  | Figure 1 model | 0.081 | 0.049 |
  | Fig. 2 row 1 | 0.092 | 0.041 |
  | Fig. 2 row 2 | 0.055 | 0.032 |
  | Fig. 2 row 3 | 0.062 | 0.035 |
  | Fig. 2 row 4 | 0.095 | 0.072 |

  — [Zhou & Koltun](https://www.cs.princeton.edu/courses/archive/fall16/cos526/papers/zhou14.pdf)

### Inferences
- **All basin numbers above assume a map trained with accurate poses.** In the project the map is trained from the perturbed poses themselves.
  - With zero-mean, per-frame independent jitter, the first map is a blurred average centred near the truth. The earlier report puts the misregistration at 40–70 px under Rotation L5.
  - Refining against such a map has a wide but biased basin, like BARF's low-pass phase. The shift is far larger than a Gaussian's footprint, which is exactly the regime where ProbProj predicts amplitude-only updates and duplicated or faded Gaussians, i.e. lock-in.
  - This is consistent with the project's NF failures recorded in the earlier report.
- **Scale of the jitter relative to tracking initialisation:**
  - The project's L5 rotation jitter (7.34° RMS on fr1, 4.44° on fr3) is about 9× (fr1) and about 13× (fr3) the per-frame rotation SLAM trackers start from (0.78° on fr1/desk, 0.34° on fr3).
  - Translation L5 (7.46 / 12.6 cm) is about 5× and 15× the per-frame motion (1.4 / 0.8 cm).
  - These levels sit inside iNeRF's and iComMa's synthetic basins (≤ 20°), but at the edge of real-data success rates (iNeRF on LLFF: 39–55%).
- **After geometric correction, the residual is within the basin.** The project's residual (about 1.5–2.6 cm, 0.7–1.2°, about 6–11 px; earlier report) is of the order of one or two TUM frame-to-frame motions, well inside every basin listed.
  - "Freeze the map → refine poses photometrically, starting from the geometric solution" therefore matches BAD SLAM's recommendation to couple direct BA with "a well-converging but inaccurate method."
  - The open question is not convergence but bias. The map trained on the 1.5–2.6 cm poses already encodes their errors as blur. Per-frame-independent residuals are averaged out by the map, so refinement can pull each view toward the consensus. Errors that are consistent across views stay locked in, because the map reproduces them. Examples are scale or yaw drift and calibration or rolling-shutter bias.
- **The project's drift conditions are a structural case of lock-in.** A map built from smoothly drifted poses is self-consistent, so photometric refinement against it has no gradient that undoes the drift. Only global constraints (loop closures, absolute priors) or the evaluation's reference poses can see it.
  - LoopSplat's offline-versus-online gap (12.54 vs 3.33 cm) shows that even geometric loop closure applied late recovers far less than closure applied while mapping.

### Gaps
- **No basin study against a model trained from the same noisy poses.** None of the basin studies trains its model from the same noisy poses (the project's case), and none uses TUM RGB-D with photometric + depth refinement against 3DGS.
  - GSplatLoc (depth-only refinement against 3DGS on Replica and TUM) initialises from "the previous frame's ground-truth pose" and reports no basin. — [GSplatLoc](https://arxiv.org/html/2412.20056v2)
- **No sweep of photometric pose optimisation inside a gsplat or nerfstudio pipeline.** Neither ProbProj nor Look Gauss gives success rate or PSNR versus initial noise; Look Gauss's units are unstated.
- **No experiment measures how much of a blurred first map's error a second round removes** for per-frame-independent jitter, as opposed to sparse-view or SfM-free settings.

---

## 4. Offline iterative schemes (train → freeze the map → refine every camera → retrain, possibly repeated): which papers do this, what does each round gain, when does it fail — and how does alternation compare with joint optimisation?

### Takeaway
**Multi-round loops are rare.** I found no NeRF or 3DGS paper that runs several rounds of "retrain → freeze → refine all cameras → retrain" and reports the gain per round. The one-round versions show small or inconsistent gains:
- NoPe-NeRF "Ours-r": +0.02 dB (ScanNet) and +0.39 dB (Tanks and Temples) on average, with one scene at −0.84 dB.
- iNeRF self-labelling helps only when enough frames are labelled.
- SPARF and JOGS instead freeze poses after a warm-up.

**The classical alternation evidence is solid.**
- **Zhou & Koltun's colour-map optimisation** (closed-form map update ↔ independent 6-DoF Gauss-Newton step per image) reaches the same residual as joint Gauss-Newton after 50–200 iterations at about 25–40× lower cost per iteration.
  - Pose-only correction leaves residual error that needs a non-rigid per-image correction.
- **BAD SLAM's alternating surfel/pose BA** performs "very similar" to, and in real time slightly better than, a PCG solve of the full Gauss-Newton system.
- **Triggs et al.** explain the catch: alternation (resection–intersection) converges only linearly. It is "competitive" for strongly connected problems, but in a weakly connected strip it "fails to converge even after 3000 iterations."

**Map-only finishing at frozen poses.** In the SLAM literature, the standard final "rebuild" step after poses are settled is a long map-only optimisation:
- MonoGS: 26,000 iterations;
- Splat-SLAM: 26,000 on TUM;
- LoopSplat: 30,000 from a TSDF-mesh initialisation.

### Cited Findings

**One-round "refine then retrain" in NeRF / 3DGS**
- **NoPe-NeRF Ours-r** (fix the optimised poses, retrain from scratch):

  | Dataset | Ours (PSNR / SSIM / LPIPS) | Ours-r | Notable scene changes |
  |---|---|---|---|
  | ScanNet mean | 31.86 / 0.83 / 0.38 | 31.88 / 0.83 / 0.38 | 0418_00: 31.33 → 30.49 (LPIPS 0.34 → 0.40) |
  | Tanks and Temples mean | 26.34 / 0.74 / 0.39 | 26.73 / 0.75 / 0.37 | Church: 25.17 → 26.74 |

  Test poses are optimised against the frozen NeRF, starting from the nearest training pose ("Neighbour + opt"). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **iNeRF:** "Train NeRF on Fern with 25%, 50%, or 100% of training images," then estimate the remaining poses with iNeRF and retrain from scratch. Models using iNeRF poses "perform better." With 10% labels, PSNR drops from 18.5 to 15.64. — [iNeRF](https://ar5iv.labs.arxiv.org/html/2012.05877)
- **Freeze-after-warm-up schedules (earlier notes):**
  - SPARF: joint for the first 30% of iterations, then poses frozen.
  - JOGS: pose steps with Gaussians frozen every 100 iterations, only in the first 15,000; initialisation only 25.39 → full schedule 25.96 dB; no simultaneous-vs-alternating ablation.
  - CF-3DGS: Gaussians frozen during each pose step. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738); [JOGS](https://arxiv.org/html/2510.26117v2); [CF-3DGS](https://arxiv.org/html/2312.07504)

**"Rebuild at frozen poses" finishing steps in SLAM**
- **MonoGS:** `color_refinement()`: 26,000 iterations, Gaussian optimiser only [code]. — [MonoGS slam_backend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_backend.py)
- **Splat-SLAM:** after the final global BA and map deformation, 26,000 refinement iterations on TUM, one random frame per iteration, no densification or pruning. — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **LoopSplat:** "color refinement on the global map for 30K iterations," with Gaussians re-initialised from the TSDF-fused mesh and estimated poses. — [LoopSplat](https://arxiv.org/html/2408.10154)
- **MonoGS ORB+GS** (geometric poses, then offline 3DGS training): TUM mean 25.12 vs 21.89 dB for MonoGS. — [MonoGS](https://arxiv.org/html/2312.06741)

**Classical offline alternation on RGB-D data: Zhou & Koltun 2014 [pdf]**
- **Scheme:**
  - "alternate between optimizing C and optimizing T. When C is optimized T is kept fixed and vice versa."
  - With T fixed, C has a closed form (the mean of the projected intensities).
  - With C fixed, the objective "decomposes into independent objectives for each Ti" (6-variable Gauss-Newton steps, parallel).
  - "Thus the algorithm is guaranteed to converge."
- **Key frames:** the least blurry frame in each (1, 5) s window.
- **Table 1, Gauss-Newton (joint) vs alternation, normalised residual at initial / 10 / 50 / 200 iterations:**

  | Model | Gauss-Newton | s per iteration | Alternation | s per iteration |
  |---|---|---|---|---|
  | Figure 1 | 0.081 / 0.064 / 0.050 / 0.049 | 18.30 | 0.081 / 0.068 / 0.050 / 0.049 | 0.64 |
  | Fig. 2 row 1 | 0.092 / 0.046 / 0.041 / 0.041 | 26.73 | 0.092 / 0.054 / 0.042 / 0.041 | 0.66 |
  | Fig. 2 row 2 | 0.055 / 0.039 / 0.033 / 0.033 | 39.34 | 0.055 / 0.040 / 0.033 / 0.032 | 1.02 |
  | Fig. 2 row 3 | 0.062 / 0.045 / 0.036 / 0.035 | 33.83 | 0.062 / 0.048 / 0.036 / 0.035 | 0.79 |
  | Fig. 2 row 4 | 0.095 / 0.089 / 0.079 / 0.068 | 16.07 | 0.095 / 0.090 / 0.081 / 0.072 | 0.59 |

  "Alternating optimization achieves similar accuracy but is substantially faster."
- **Table 2, final error (and time) by variant:**

  | Model | Initial | Camera pose only | Non-rigid correction only | Both |
  |---|---|---|---|---|
  | Figure 1 (536,872 points, 33 key frames) | 0.081 | 0.049 (128 s) | 0.064 (209 s) | 0.045 (296 s) |
  | Fig. 2 row 1 | 0.092 | 0.041 | 0.050 | 0.037 |
  | Fig. 2 row 2 | 0.055 | 0.033 | 0.041 | 0.030 |
  | Fig. 2 row 3 | 0.062 | 0.035 | 0.050 | 0.033 |
  | Fig. 2 row 4 | 0.095 | 0.072 | 0.080 | 0.061 |

  Joint pose + non-rigid "improves on optimizing either of the two components alone." — [Zhou & Koltun](https://www.cs.princeton.edu/courses/archive/fall16/cos526/papers/zhou14.pdf)
- **Implementation:** Open3D implements this with a rigid optimiser that optimises camera poses "to get a sharp color map." — [Open3D color map optimization](https://www.open3d.org/docs/latest/tutorial/pipelines/color_map_optimization.html)

**Classical dense RGB-D BA: BAD SLAM [pdf]**
- **Alternation vs joint solver:** a PCG solver on the full Gauss-Newton update "performs very similar, but slightly worse than the alternating optimization. Since individual iterations take longer, more BA iterations are skipped in this variant."
- **Offline variant:** never skipping BA iterations and running "25 BA iterations after dataset playback finished … performs slightly better than the real-time settings."
- **Keyframe frequency:** "selecting keyframes more frequently always performs better." — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)

**Theory and experiments on alternation: Triggs, McLauchlan, Hartley & Fitzgibbon, "Bundle Adjustment — A Modern Synthesis" [pdf]**
- **Definition (§6, "Alternation"):** "partition the variables into groups and cycle through the groups optimizing over each in turn, with the other groups held fixed. This is most appropriate when the subproblems are significantly easier to optimize than the full one." Resection–intersection is "natural and often-rediscovered."
- **Step size:** "alternation methods always tend to underestimate the size of the Newton step because they fail to account for the cost-reducing effects of including the back-substitution terms." "None of these alternations are very effective for traditional large-scale problems, although §7.4 below shows that they can sometimes compete for smaller highly connected ones."
- **Convergence rate (§7.2):** "near the minimum, convergence is linear and for large problems often extremely slow … The iteration may either zigzag or converge slowly and monotonically."
- **Experiments (§7.4):**
  - In the strongly convergent "spherical cloud," "All of the methods converge quite rapidly. Resection-intersection is a competitive method for larger problems owing to its low cost per iteration."
  - In the weakly connected "strip," "Resection-intersection is slower even than dense Cholesky decomposition ignoring all sparsity. For 16 or more images it fails to converge even after 3000 iterations."
- **Historical note:** "Because some of the inter-variable couplings are ignored, corrections propagate very slowly across the network (typically one step per iteration)." Glossary: "Alternation of resection and intersection is a naïve and often-rediscovered bundle method." — [Triggs et al. 2000](https://ais-lab.di.unimi.it/Teaching/SIA/Old/IntelligentSystems_2003_2004/Documents/Vision/02_TriggsMcLauchRichard_Bundle%20Adjustment%20-%20A%20Modern%20Synthesis.pdf)

**Joint refinement inside neural SLAM mapping, compared with frozen poses** (also in §1)
- **ESLAM:** removing pose optimisation in mapping gives 7.38 → 11.27 cm (ScanNet) and 0.63 → 4.85 cm (Replica). — [ESLAM](https://arxiv.org/html/2211.11704v2)
- **Co-SLAM:** global BA over all keyframes 8.75 cm vs 9.72 cm with poses frozen (GBA‡), 9.69 cm with local BA over 10 keyframes, 16.81 cm without BA (ScanNet). Its BA itself alternates: k_m map steps, then a pose step with the accumulated gradient. — [Co-SLAM](https://arxiv.org/html/2304.14377)

### Inferences
- **Each alternation round is expensive here, so warm-starting matters.**
  - In Zhou & Koltun's alternation, 22–75% of the 200-iteration residual reduction came within 10 alternations, and 61–98% within 50, across the five models. In the Figure 1 model, 0.081 → 0.068 at 10 iterations is 41% of the reduction to 0.049; row 1's 0.092 → 0.054 is 75%; row 4's 0.095 → 0.090 is 22%, and 0.081 at 50 iterations is 61%.
  - There the map update is a closed-form average. In the project it is a full splatfacto training run (about 0.136 GPU-h per run; earlier report).
  - A few full retrain rounds would therefore buy only the first, coarse part of the alternation's convergence.
  - A cheaper variant is to interleave pose steps with frozen Gaussians inside a single training run (JOGS-style) or to warm-start the map between rounds. The NoPe-NeRF and LoopSplat evidence suggests a final from-scratch (re)build at the settled poses is worth doing once.
- **Triggs' conditioning argument suggests alternation is viable here.** A desk or office sequence of 186–215 frames whose views mostly overlap one scene is closer to his "highly connected" regime than to the "strip." Alternation is then not expected to stall, unlike long thin trajectories. This is my inference from problem geometry; the project's covisibility graph was not measured.
- **Rigid per-camera refinement cannot remove every error source on TUM.**
  - Zhou & Koltun's pose-only residuals plateau (0.049 vs 0.045 with non-rigid correction), and BAD SLAM needs intrinsics and depth-distortion optimisation (3.6 → 1.7 cm on fr1/desk).
  - Rolling shutter, RGB-D asynchrony and depth distortion are non-rigid per frame. Photometric refinement against a frozen map will partly absorb them into biased camera poses, which helps training-view fit but not rendering at the mocap reference poses.
  - A refinement round should therefore be judged on held-out reference-pose PSNR and on the camera-centre error, not on training loss.
- **Failure cases to plan for:**
  - linear or zig-zag convergence (Triggs);
  - keyframes pushed out of the direct-alignment basin by a large global correction (BAD SLAM);
  - a from-scratch retrain that loses on some scenes (NoPe-NeRF 0418_00: −0.84 dB);
  - too few well-posed frames for the first model (iNeRF, 10% labels);
  - consistent errors that survive alternation (§3).

### Gaps
- **No multi-round study with per-round gains.** I found no paper reporting PSNR or pose error after each of several "retrain → refine all cameras → retrain" rounds for NeRF or 3DGS.
- **No head-to-head in GS SLAM.** No GS-SLAM paper compares alternating and simultaneous pose–map updates directly; JOGS, Co-SLAM and BAD SLAM do not isolate this either.
- **Not obtained:** the iNeRF self-labelling table (mapping of values to conditions), and the SPARF ablation of its two-stage schedule.

---

## 5. Geometric (ICP / depth-residual) vs photometric pose estimation for RGB-D: which is more robust and more accurate?

### Takeaway
**Classical dense RGB-D alignment (DVO): photometric alignment is the most accurate when texture is rich.** On structure + texture scenes, RGB-only drift was 0.017–0.018 m/s, against 0.068–0.086 depth-only and 0.039–0.041 combined. Depth or ICP alignment wins without texture (0.048 vs 0.196 m/s). The combination generalises best and also stabilises auto-exposure jumps.

**Pure frame-to-model ICP fails on fast fr1 motion.** KinFu: 5.7 cm on fr1/desk, 42.0 cm on fr1/desk2, 91.3 cm on fr1/360.

**BAD SLAM: geometric residuals matter most, but both together are best.** Photometric-only BA residuals are "much worse," and photometric + geometric beats depth-only.

**In GS SLAM on TUM, geometric trackers are both faster and more accurate than photometric frame-to-model tracking:**
- GS-ICP SLAM: 2.7 / 2.7 cm at 30 FPS, vs SplaTAM 3.3 / 5.1 cm at 0.32 FPS (fr1/desk / fr3/office).
- RTG-SLAM (ICP + backend): 1.66 / 1.13 cm, vs SplaTAM 3.33 / 5.28 cm.
- But RTG-SLAM's ICP alone gives 5.39 cm on fr1/desk, and BAD SLAM with factory intrinsics gives 3.6 cm.

**Rendering:**
- Photometric coupled SLAM gets higher training-view PSNR (SplaTAM 23.46 vs GS-ICP 20.72 dB in GS-ICP's table).
- Decoupled geometric poses with offline 3DGS beat MonoGS by 3.2 dB in MonoGS's own TUM table.

### Cited Findings
- **DVO-SLAM Table I [pdf]** — RMSE of translational drift (m/s) by scene content:

  | Structure | Texture | Distance | RGB | Depth | RGB + Depth |
  |---|---|---|---|---|---|
  | – | x | near | 0.0591 | 0.2438 | 0.0275 |
  | – | x | far | 0.1620 | 0.2870 | 0.0730 |
  | x | – | near | 0.1962 | 0.0481 | 0.0207 |
  | x | – | far | 0.1021 | 0.0840 | 0.0388 |
  | x | x | near | 0.0176 | 0.0677 | 0.0407 |
  | x | x | far | 0.0170 | 0.0855 | 0.0390 |

  "The combined variant outperforms both methods on these datasets. However, the combined RGB and depth odometry performs slightly worse than the RGB-only odometry on the datasets with structure and texture. Nevertheless, it shows a better generalization … The depth term also helps to stabilize the estimate in case of sudden intensity changes due to auto-exposure." — [Kerl et al. IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- **DVO-SLAM Tables II–III [pdf]:**
  - fr1/desk drift (RGB+D): 0.036 frame-to-frame, 0.030 frame-to-keyframe, 0.024 m/s with pose-graph optimisation.
  - ATE (m), DVO-SLAM vs RGB-D SLAM vs MRSMap vs KinFu:

    | Sequence | DVO-SLAM | RGB-D SLAM | MRSMap | KinFu |
    |---|---|---|---|---|
    | fr1/desk | 0.021 | 0.023 | 0.043 | 0.057 |
    | fr1/desk2 | 0.046 | 0.043 | 0.049 | 0.420 |
    | fr1/room | 0.053 | 0.084 | 0.069 | 0.313 |
    | fr1/360 | 0.083 | 0.079 | 0.069 | 0.913 |

  - Average ATE RMSE over the fr1 sequences: frame-to-frame 0.19 m vs frame-to-keyframe with pose-graph optimisation 0.07 m. — [Kerl et al. IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- **BAD SLAM [pdf]:**
  - "the geometric residuals r_geom strongly help, since the results for using photometric residuals r_photo only are much worse … using both types of residuals ('Default') performs better than using only depth residuals."
  - The front end uses "intensity gradients rather than pixel intensities" for illumination robustness.
  - On synthetic renderings of TUM scenes, BAD SLAM's own average ATE rises from 0.15 cm (clean) to 0.40 (asynchronous RGB-D), 0.99 (rolling shutter) and 1.01 cm (both). The remaining rows of that table could not be assigned reliably from the extracted layout.
  - Kinect v1 shutter times used: about 30.5 ms (depth) and 26.1 ms (colour). — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **GS-ICP SLAM vs photometric GS SLAM (TUM):**
  - ATE (fr1/desk / fr2/xyz / fr3/office): 2.7 / 1.8 / 2.7 cm at 29.99 FPS vs SplaTAM* 3.3 / 1.3 / 5.1 cm at 0.32 FPS; unlimited GS-ICP runs at 73.92 FPS.
  - The authors attribute part of their TUM quality limit to depth: "many parts of the depth images suffer from information loss." — [GS-ICP SLAM](https://arxiv.org/html/2403.12550)
- **RTG-SLAM (ICP + ORB-style backend) vs photometric systems**, ATE cm (fr1/desk / fr2/xyz / fr3/office):

  | System | fr1/desk | fr2/xyz | fr3/office |
  |---|---|---|---|
  | RTG-SLAM | 1.66 | 0.38 | 1.13 |
  | SplaTAM | 3.33 | 1.55 | 5.28 |
  | Point-SLAM | 2.56 | 1.20 | 3.37 |
  | ESLAM | 2.49 | 1.11 | 2.74 |
  | Co-SLAM | 2.92 | 1.75 | 3.55 |
  | RTG-SLAM without backend | 5.39 | 1.63 | – |
  | ElasticFusion (ICP + RGB) | 2.53 | 1.17 | 2.52 |
  | ElasticFusion without backend | 2.93 | 1.32 | – |

  — [RTG-SLAM](https://arxiv.org/html/2404.19706)
- **Photo-SLAM** (ORB features; photometric map never used for pose): 2.603 / 0.346 / 1.001 cm and PSNR 20.870 / 22.094 / 22.744 dB. — [Photo-SLAM](https://arxiv.org/html/2311.16728)
- **MonoGS, tracking with and without depth (earlier notes):** without the depth term in RGB-D tracking, ATE is 2.39 / 0.62 / 4.98 cm vs 1.50 / 1.44 / 1.49 cm.
- **MonoGS basin test:** adding depth raises the 3DGS success rate only from 0.79 to 0.82. — [MonoGS](https://arxiv.org/html/2312.06741)
- **GSplatLoc** (depth-only refinement against a pre-built 3DGS, initialised from the previous frame's GT pose):
  - TUM average ATE 0.810 cm vs RTG-SLAM's ICP 0.576 cm in their Table 3; worst on fr3/office (1.197 cm).
  - The paper is internally inconsistent: for example, "8.0982 cm" vs 0.80982 cm, and it claims to "consistently outperform" despite Table 3. — [GSplatLoc](https://arxiv.org/html/2412.20056v2)
- **Survey verdict (earlier notes):** methods using "external trackers such as ORB3 and DROID, along with global BA and loop closure, perform best." — [Tosi et al. survey](https://arxiv.org/html/2402.13255)

### Inferences
- **The project's pose correction follows the literature's best-performing pattern on TUM.** It uses SIFT plus depth relative poses and a pose graph, i.e. geometric/feature correction before mapping with frozen cameras. Its remaining 1.5–2.6 cm resembles systems without photometric or calibration refinement (BAD SLAM with fixed intrinsics: 3.6 / 2.5 cm; RTG without backend: 5.39 cm on fr1/desk), not the 1.0–1.7 cm of calibrated or BA systems.
- **What the classical RGB-D results point to.** The two ingredients that took classical systems from about 2–3.6 cm to about 1–1.7 cm on fr1/desk are:
  - a photometric (gradient) term added to the geometric residuals (DVO combined, BAD SLAM default);
  - refinement of intrinsics and depth distortion (BAD SLAM).
- **Starting photometric refinement from the geometric solution.** Starting from the geometric solution (inside the basin, §3) is the configuration BAD SLAM recommends. TUM fr1/desk and fr3/office are structure + texture scenes, where DVO found RGB alignment the most accurate. This supports a photometric refinement stage, ideally combined with depth, to close part of the gap.
- **Expected size of a pose-only gain.** BAD SLAM's synthetic experiment shows rolling shutter plus asynchrony alone add about 0.9 cm of average ATE even to a full BA system (0.15 → 1.01 cm). A pose-only refinement on fr1 may therefore stall around the 1 cm level unless those effects are modelled. fr3 is less affected, because its motion is slower: 0.249 vs 0.413 m/s and 10.2 vs 23.3°/s.

### Gaps
- **No head-to-head on one map.** No paper compares ICP and photometric refinement of the same frames against the same trained Gaussian map, under injected noise on TUM. Comparisons are across whole systems, each with its own map, backend and keyframing.
- **RTG-SLAM's ICP iteration counts** and **GS-ICP SLAM's G-ICP convergence settings** were not found in the text read.
- **BAD SLAM's Figure 5 ablation** (photometric-only, geometric-only, default, PCG, offline) is a cumulative plot; no numeric ATE values per variant could be extracted.
