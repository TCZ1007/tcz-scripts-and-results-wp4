# D — Evaluation protocols for novel-view quality and trajectories (pose-refining NeRF/3DGS, RGB-D and 3DGS SLAM): catalogue, effect sizes, what can be converted, and the TUM ground-truth floor

Conventions used in these notes:
- **These notes extend, and do not repeat, [C_gauge_and_evaluation.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/C_gauge_and_evaluation.md>)** ("C" below). Facts already collected there are only referenced:
  - the per-paper TTO protocols of 14 radiance-field papers;
  - NoPe-NeRF Table 8, and the TTO-scored ablations of CamP, Nerfstudio and GS on the Move;
  - SplaTAM's ScanNet++ novel-view protocol and the SLAM&Render train-vs-test numbers;
  - gauge handling, nerfstudio issues #2891 / #2863, gsplat's `pose_noise` harness, and NerfBaselines P1 / P2.
- **TUM ground-truth quotes** were collected earlier in [D_derivation_and_simulation.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3D 线对齐修正相机平移/D_derivation_and_simulation.md>). Here the Sturm et al. paper was re-read in full (local pdftotext of the PDF), and the time-synchronisation, calibration and metric-definition passages were added.
- **Protocol labels used below.** A held-out (test) view is scored after it gets a pose in one of these ways:
  - **[given]** rendered at the pose supplied with the data, with no alignment and no TTO. When the given pose is the motion-capture pose, this is the project's strict protocol.
  - **[co-reg]** test poses come from the same SfM / estimator run as the training poses (e.g. COLMAP registers all images), then rendered as given.
  - **[GT-align-test]** the training cameras are aligned to ground truth by Umeyama / Procrustes (SE(3) or Sim(3)), and the same transform places the ground-truth test cameras; no TTO. This is Rethinking's [Sim3-test], NoPe-NeRF's "Sim(3) + no opt.", and (rigid, centres only) the project's predecessor work package WP2.
  - **[TTO]** the test pose is optimised photometrically against the frozen scene, starting from some initial pose.
  - **[nbr]** the test pose is taken from, or corrected with, neighbouring training frames (NoPe-NeRF / CF-3DGS initialisation; the project's "localw").
  - **[tracked]** rendered at the pose a SLAM tracker estimated from that frame's own image.
  - **[train-view]** a training view is rendered.
- **Derived** = my arithmetic on cited numbers. **[project data]** = the project's own numbers, taken from the task brief or the [background report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>), not literature. Pixel conversions use f ≈ 540 px, as in the background report. "Preprint" marks arXiv-only papers.

---

## 1. Which evaluation protocols does each paper family use (alignment before ATE, TTO before PSNR, rendering at given poses, training-view vs held-out PSNR)?

### Takeaway
**Six levels of novel-view protocol coexist** (the paper families in the table below map onto them). Roughly from lenient to strict:
1. training-view PSNR;
2. non-keyframes rendered at tracked poses;
3. TTO, started from a neighbouring or GT-aligned pose;
4. GT alignment of the training cameras, then no TTO;
5. rendering at co-registered test poses;
6. rendering at externally measured poses (robot kinematics, device tracking, motion capture) with no alignment at all.

**Trajectories** are almost always scored by ATE after a least-squares alignment: rigid for RGB-D, similarity for monocular, 4-DoF for visual-inertial.

**The project's own toolchains evaluate at [given] poses by default.** This holds for nerfstudio's splatfacto and nerfacto and for gsplat. **The project's strict protocol is the strictest family.** Outside the project, only robot-pose NVS (an industrial-robot study) and AutoCOLMAP's "Dataset poses / Raw" column were found to use it.

### Cited Findings

**Novel-view protocols by family**

| Family | How the held-out view is posed / which views are scored | Examples and sources |
|---|---|---|
| A. Pose-free and pose-refining NeRF / 3DGS papers | [TTO]. Initialised either from a GT Sim(3) / Procrustes alignment (BARF, NeRF--, SPARF) or from the nearest learned training pose (NoPe-NeRF, CF-3DGS). 12 of the 14 papers checked score held-out views only after TTO. | C §1 |
| A′. Controlled 3DGS pose-noise study (preprint) | [GT-align-test]: "Test cameras are never optimized"; a Sim(3) fitted between predicted and reference training cameras places the reference test cameras. | Rethinking, via [A notes](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/A_joint_optimization.md>) — [Rethinking](https://arxiv.org/html/2611.38785) |
| B. Feed-forward pose-free models (sparse views) | Two protocols "present in literature" (Charge, preprint, Dec 2025). (1) Umeyama: "we align the target cameras to the models prediction", fitting a GT-to-predicted transform on the source views. (2) The AnySplat protocol: "we run the model again on the set of both source and target views to then use the predicted target cameras to render Gaussians predicted from source views". NoPoSplat instead uses evaluation-time pose alignment (EPA), i.e. TTO (C). | [Charge](https://arxiv.org/html/2512.13639); NoPoSplat in C |
| C. Toolchain defaults | [given]. In nerfacto v1.1.5, `self.camera_optimizer.apply_to_raybundle(ray_bundle)` is called only under `if self.training:`, so evaluation rays get no pose correction. Splatfacto v1.1.5 and gsplat's `simple_trainer.py` also render evaluation cameras at their given poses (C). | [nerfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/nerfacto.py); splatfacto / gsplat in C |
| C′. Research papers built on these toolchains | Nerfstudio paper, Table 2: [TTO] of evaluation poses, then appearance fitted on half of the image (C). AutoCOLMAP (preprint, 15 Dec 2026): main Tables 1–2 are "without test-time pose alignment". The "Raw" setting renders "at the test poses of each pose source". TTO appears only in App. A3.1 ("optimize the pose of every test view to best match its image"), scored "after optimizing the pose of each test view for 500 steps against the frozen scene". Every 8th frame is held out. | [AutoCOLMAP](https://arxiv.org/html/2612.25372); Nerfstudio in C |
| D. GS and neural SLAM (rendering) | Three variants (B / C notes): training views or keyframes (SplaTAM on Replica, Gaussian-SLAM, Splat-SLAM, LoopSplat); [tracked] non-keyframes, every 5th frame (MonoGS, Loopy-SLAM, GLORIE-SLAM); and ScanNet++ second-capture "novel" views at GT poses expressed relative to the first SLAM frame (SplaTAM). GauS-SLAM reports the same novel / train split (Table 7), but its text does not say how the novel views are posed. | [GauS-SLAM](https://arxiv.org/html/2505.01934v1); [SplaTAM](https://arxiv.org/html/2312.02126) |
| D′. NICE-SLAM-style Replica protocol (geometry, no images) | No image metric at all. Tracking: "we use ATE RMSE [46]" (the TUM benchmark). Depth L1: "the L1 loss on 1000 randomly-sampled depth maps from both reconstructed and ground truth meshes". Accuracy / completion / completion ratio (< 5 cm) follow iMAP, removing "unseen regions that are not inside any camera's viewing frustum". | [NICE-SLAM](https://ar5iv.labs.arxiv.org/html/2112.12130) |
| E. Benchmarks with independent test trajectories | SLAM&Render: motion-capture GT and separately recorded test trajectories (C). Oxford Spires: "one in every ten images" of the input trajectory is the in-sequence test set, and the out-of-sequence images come from other sequences with "very different view directions". Poses come from merging the sequences with COLMAP. No TTO or alignment before the metrics is mentioned. All methods train 5000 iterations. | [Oxford Spires](https://arxiv.org/html/2411.10546v2); SLAM&Render in C |
| F. Robot-pose NVS | Industrial-robot Nerfacto study (preprint). Poses are computed "directly from the known robot poses and the calibrated hand–eye pose", or by COLMAP. Evaluation images are "not part of the set of training images". It does not explicitly say how test poses are handled at render time. | [Industrial robot NeRF](https://arxiv.org/html/2405.04345) |
| Project | **Strict:** [given] at the mocap poses, neutral exposure. **First formal round ("localw"):** each held-out view registered with the pose corrections of about 5 neighbouring training frames, plus interpolated exposure. **WP2:** one rigid Umeyama fit on camera centres, between the model's training cameras and the GT training poses. | brief; [background report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>) |

**Trajectory protocols**
- **TUM benchmark definitions (Sturm et al., IROS 2012, §VII).** P₁…Pₙ is the estimated trajectory and Q₁…Qₙ the ground truth.
  - **ATE.** "As both trajectories can be specified in arbitrary coordinate frames, they first need to be aligned. This can be achieved in closed form using the method of Horn, which finds the rigid-body transformation S corresponding to the least-squares solution that maps the estimated trajectory P1:n onto the ground truth trajectory Q1:n". Then F_i := Q_i⁻¹ S P_i, and ATE is the RMSE of trans(F_i) over all time indices.
  - **RPE.** E_i := (Q_i⁻¹ Q_{i+Δ})⁻¹ (P_i⁻¹ P_{i+Δ}), and RPE is the RMSE of trans(E_i). Δ = 1 "gives the drift per frame"; "Δ = 30 gives the drift per second on a sequence recorded at 30 Hz". For SLAM "it therefore makes sense to average over all possible time intervals Δ". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **TUM reference scripts.** — [TUM tools](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/tools)
  - `evaluate_ate.py`: defaults `--offset 0.0`, `--scale 1.0`, `--max_difference 0.02` (s). Alignment is "using singular value decomposition". By default it prints only the RMSE of the absolute translational error, in metres.
  - `evaluate_rpe.py`: by default compares all pose pairs, downsampled to `--max_pairs 10000`. `--fixed_delta` with `--delta 1.0` and `--delta_unit s` gives drift per second. By default it prints only the **mean** translational error.
- **Zhang & Scaramuzza, IROS 2018 tutorial.**
  - **Alignment type follows the unobservable degrees of freedom.** "for a monocular setup, parameters that are different by a similarity transformation are equivalent"; for stereo, rigid-body transformations; for visual-inertial, "4 DoF yaw-only rigid body transformations".
  - **Method.** Umeyama "has become the de-facto standard". It is "usually sufficient to calculate the trajectory alignment transformation using only the translational components".
  - **Which states to align on.** There is no gold standard between "1) using all the estimated states; 2) using only the first one or several initial states". The former "tends to give a lower error"; the latter "gives an intuitive error distribution that the estimation error increases over time". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)
- **What RGB-D SLAM papers actually report** (B notes, [B_alternating_tracking_mapping.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/B_alternating_tracking_mapping.md>)):
  - SplaTAM: Horn, rotation + translation, no scale. The code returns the **mean** per-frame error and labels it "ATE RMSE".
  - MonoGS: "Keyframe ATE RMSE"; RGB-D without scale.
  - BAD SLAM: SE(3) Umeyama, then RMSE.
  - Most others: not stated.
- **rpg_trajectory_evaluation** offers `sim3` / `se3` / `posyaw` / `none` and `align_num_frames`; the default is `sim3` on all poses (C).

### Inferences
- **What each protocol absorbs.** This is my classification from the mechanisms above:

  | Protocol | Overfitting to training views | Per-view pose error of the test view | Global gauge (6–7 DoF) | Image-vs-reference pose inconsistency (calibration, sync, rolling shutter) |
  |---|---|---|---|---|
  | [train-view] | absorbed | absorbed (pose fitted to the image during training) | absorbed | absorbed |
  | [tracked] non-keyframes | not absorbed | absorbed (the tracker fitted it) | absorbed | absorbed |
  | [TTO] | not absorbed | absorbed (within the basin) | absorbed | absorbed |
  | [nbr] / localw | not absorbed | partly absorbed (only the locally smooth part) | absorbed | partly absorbed |
  | [GT-align-test] | not absorbed | not absorbed | absorbed (using GT training poses) | not absorbed |
  | GT-free re-anchoring to the method's own inputs | not absorbed | not absorbed | absorbed (method side, no GT) | not absorbed |
  | [co-reg] | not absorbed | not absorbed, but test poses come from the same estimator as the training poses | n/a (one frame) | absorbed by construction |
  | [given] at external poses (strict) | not absorbed | not absorbed | not absorbed | not absorbed |

- **Where WP2 sits.** WP2's rigid Umeyama on centres is [GT-align-test] without scale: more lenient than strict, much stricter than TTO. It is the analogue of NoPe-NeRF's "Sim(3) + no opt." and Rethinking's [Sim3-test].
- **Positions-only alignment means different things for trajectory metrics and for rendering.** For trajectory metrics, a positions-only fit is "usually sufficient" (Zhang). For rendering, it can leave a rotation offset that matters in pixels: 1° ≈ 9.4 px at f ≈ 540 px (derived). This is why CamP dropped Procrustes, which "only takes into account the camera positions" (C).
- **A "[given]" number is only as strict as its pose source.** With [co-reg] poses (COLMAP on Mip-NeRF 360), the test pose is already the image-consistent one. With external poses (robot kinematics, ARKit, mocap), it is not. The same label therefore covers very different difficulty (§2 quantifies this).

### Gaps
- The ScanNet++ NVS benchmark protocol (how DSLR test views are chosen and posed) was not verified; only the abstract was read ([ScanNet++](https://arxiv.org/abs/2308.11417)).
- SLAM&Render does not state which poses (mocap, robot kinematics or SLAM) train and render its NVS baselines ([SLAM&Render](https://arxiv.org/html/2504.13713v4)).
- GauS-SLAM does not describe its novel-view protocol. Its SplaTAM and Point-SLAM rows equal SplaTAM's own table, so they were probably copied ([GauS-SLAM](https://arxiv.org/html/2505.01934v1)).
- The industrial-robot paper does not say explicitly that test views are rendered at the given poses without TTO. It is implied by its "rotated and shifted" observation ([Industrial robot NeRF](https://arxiv.org/html/2405.04345)).

---

## 2. How much does each protocol choice change the numbers (dB, cm)?

### Takeaway
**The direction of each effect is consistent across every source found:**
- TTO started from the given pose never lowered PSNR (40 of 40 cells in AutoCOLMAP);
- training views or keyframes always score above novel or non-keyframe views, by 2.5–6.3 dB (ScanNet++ second-loop views for SplaTAM, GauS-SLAM, Point-SLAM and 3DGS; GLORIE-SLAM on TUM);
- views from an independent off-trajectory test set score below held-out frames of the training trajectory, by 0.5–4.7 dB (Oxford Spires 0.5–3.6; SLAM&Render 3.2–4.7).

**The size of the TTO effect depends on the capture and on where the test pose comes from.** TTO adds:

| Capture and test-pose source | TTO gain |
|---|---|
| Standard SfM-posed benchmark scenes, well-registered pose sources | +0.04 to +0.24 dB (up to +1.03 for the weakest COLMAP configuration) |
| Handheld device videos (ARKitScenes, ScanNet++ iPhone, MuSHRoom iPhone), any pose source | +0.40 to +1.87 dB; the devices' own tracked poses gain +0.42 to +1.87 |
| Pose-free models, TTO started from neighbouring training poses (vs GT-aligned rendering without TTO) | +15 to +21 dB |

For feed-forward models, target-view alignment beats Umeyama by 1.2–4.4 dB.

**For trajectories, the alignment set matters.** Aligning on the first state instead of all states raised ATE by 57% (0.28 → 0.44 m) in the one controlled example found. In project data, SE(3) alignment shrinks centre RMSE by a factor of 1.02 (input-anchored B3) to 1.8 (free-gauge NF).

### Cited Findings

**2.1 Test-time pose optimisation / test-view alignment**

AutoCOLMAP [preprint], Table A8: PSNR (dB), Raw → Opt. Opt. = "after optimizing the pose of each test view for 500 steps against the frozen scene" (3DGS). Raw = rendering "at the test poses of each pose source".

| Dataset | Dataset poses | COLMAP-3DGS | COLMAP-Doc | COLMAP-TPE | AutoCOLMAP |
|---|---|---|---|---|---|
| ARKitScenes (device poses: "ARKit's on-device camera poses") | 21.97 → 23.84 (+1.87) | 13.85 → 14.73 (+0.88) | 22.37 → 23.61 (+1.24) | 12.75 → 14.28 (+1.53) | 24.61 → 25.62 (+1.01) |
| ScanNet++ (iPhone) | 22.68 → 24.40 (+1.72) | 2.59 → 3.12 (+0.53) | 25.67 → 26.55 (+0.88) | 9.57 → 10.52 (+0.95) | 26.17 → 26.85 (+0.68) |
| MuSHRoom (iPhone) | 23.02 → 23.44 (+0.42) | 14.90 → 15.39 (+0.49) | 20.32 → 21.10 (+0.78) | 11.84 → 13.02 (+1.18) | 23.59 → 23.99 (+0.40) |
| Mip-NeRF 360 | 27.52 → 27.59 (+0.07) | 26.50 → 26.66 (+0.16) | 27.55 → 27.61 (+0.06) | 25.25 → 25.49 (+0.24) | 27.81 → 27.89 (+0.08) |
| LLFF | 26.93 → 27.14 (+0.21) | 26.66 → 26.86 (+0.20) | 26.79 → 26.91 (+0.12) | 25.27 → 25.71 (+0.44) | 26.79 → 27.03 (+0.24) |
| Tanks & Temples | 23.42 → 23.52 (+0.10) | 10.79 → 10.83 (+0.04) | 23.49 → 23.61 (+0.12) | 16.68 → 17.36 (+0.68) | 23.34 → 23.49 (+0.15) |
| Deep Blending | 29.53 → 29.77 (+0.24) | 15.04 → 15.15 (+0.11) | 29.46 → 29.65 (+0.19) | 22.61 → 23.64 (+1.03) | 29.92 → 30.09 (+0.17) |
| Replica (synthetic) | 40.97 → 41.02 (+0.05) | 24.57 → 24.85 (+0.28) | 40.53 → 40.91 (+0.38) | 35.80 → 36.83 (+1.03) | 40.66 → 40.92 (+0.26) |

- **Authors' statement:** "Test-time pose optimization raises the PSNR of every method, and AutoCOLMAP remains the best on five of the eight datasets and within 0.12 dB of the best on the other three." — [AutoCOLMAP](https://arxiv.org/html/2612.25372)
- **Scoring rule:** scenes with fewer than five registered images are "scored as PSNR 0", so the low COLMAP-3DGS and COLMAP-TPE rows mix in registration failures. The paper does not say whether ScanNet++ and MuSHRoom "Dataset poses" come from ARKit; it says for handheld captures "the poses correspond to the device trajectories". — [AutoCOLMAP](https://arxiv.org/html/2612.25372)
- **Derived observations:**
  - Every Opt. − Raw is positive, from +0.04 to +1.87 dB.
  - For the dataset's own poses, the gain is +1.87 / +1.72 dB on the two handheld-device datasets (ARKitScenes / ScanNet++), +0.42 on MuSHRoom, +0.07 to +0.24 on the four SfM-posed benchmarks, and +0.05 on synthetic Replica.
  - On ARKitScenes, TTO reverses the order of Dataset poses and COLMAP-Doc: Raw 21.97 < 22.37; Opt. 23.84 > 23.61.

**Other side-by-side or cross-protocol numbers**

| Comparison | Numbers | Source |
|---|---|---|
| NoPe-NeRF Table 8, ScanNet 0079_00: neighbour + TTO vs GT Sim(3) without TTO | +15.23 to +20.65 dB. TTO from identity scored NoPe-NeRF at 13.38 dB, *below* its no-TTO 17.24 dB. | C §1 |
| Robust GS | raw 14.82 → TTO 25.85 dB (+11.03) | C; [Robust GS](https://arxiv.org/html/2404.04211) |
| CF-3DGS on Tanks & Temples, same method under three protocols | 31.28 dB in its own [TTO] evaluation; 16.42 dB under Rethinking's [GT-align-test]; 17.40 dB in TrackGS's [TTO] re-run | [A notes](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/A_joint_optimization.md>) |
| Charge [preprint] Table 5: NVS (Umeyama on source views) → NVS† (target views used for alignment) | AnySplat 12.15 → 13.34 (Sparse-3), 13.27 → 15.95 (Sparse-6), 16.30 → 19.52 (Sparse-9), 18.74 → 23.12 (Dense); WorldMirror 17.54 → 20.94, 18.97 → 21.86, 19.57 → 22.84, 20.10 → 24.44. Derived: +1.19 to +4.38 dB PSNR, +0.034 to +0.053 SSIM, −0.038 to −0.058 LPIPS. The authors say Umeyama "performs significantly worse", attributing it to "a pose-shape ambiguity in the predicted geometries". | [Charge](https://arxiv.org/html/2512.13639) |
| "Aligning Misaligned Benchmarks", Flash3D on RE10K | TTO-only 14.52 vs image-matching alignment 22.04 dB (+7.52) | C §1 |
| NerfBaselines, appearance analogue (P1 half-image vs P2 full-image fit) | +1.40 to +3.86 dB | C §1 |

**[project data]** — [background report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>)

*NF − Frozen PSNR difference (dB) under three ways of placing the held-out view*

| Protocol | Clean | Rotation L5 | Translation L5 |
|---|---|---|---|
| localw | +1.09 | +7.74 | +8.19 |
| GT-free rigid re-anchor | −2.23 / −1.96 | +1.16 / +2.31 | +2.97 / +1.85 |
| Strict (fr1 / fr3) | −4.63 / −4.45 | +0.04 / +1.38 | +0.06 / +0.87 |

- **Decomposition of the localw gain:** registration of the held-out view contributed +3.70 to +5.99 dB; exposure interpolation contributed +0.45 to +1.08 dB.
- **TTO moves even accurate models off the mocap poses.** In the first pilot, TTO on validation views moved the reference poses by a median 0.44° / 0.65 cm (fr1), even for frozen-camera models.

**2.2 Rendering at fixed poses from different pose sources (no TTO)**
- **Industrial-robot study, Table 2** (PSNR, COLMAP poses / robot-kinematics-plus-hand-eye poses, datasets 1–6):
  - Nerfacto without pose refinement: 31.3, 31.0, 32.1, 29.0, 26.1, 37.8 (COLMAP) / 31.3, 30.1, 31.3, 26.6, 33.3, 37.1 (robot).
  - Nerfacto-big without pose refinement: 30.1, 29.1, 32.2, 25.6, 21.3, 21.6 / 29.9, 28.9, 31.1, 24.9, 24.8, 21.2.
  - With pose refinement, the variant "renders images that are rotated and shifted in relation to the reference image … We therefore argue that the pose refinement is responsible for the degradation." — [Industrial robot NeRF](https://arxiv.org/html/2405.04345)
  - Derived, robot − COLMAP (Nerfacto): 0, −0.9, −0.8, −2.4, +7.2, −0.7 dB.
  - Derived, robot − COLMAP (Nerfacto-big): −0.2, −0.2, −1.1, −0.7, +3.5, −0.4 dB.
  - Derived, effect of switching pose refinement on (Nerfacto): −3.8 to −9.0 dB in 11 of 12 cells, and +1.2 dB once (COLMAP, dataset 5).
- **AutoCOLMAP, Raw column (derived from the table above).**
  - On device-captured data, the dataset's own poses score below the best COLMAP poses: −2.64 (ARKitScenes), −3.49 (ScanNet++), −0.57 dB (MuSHRoom).
  - On SfM-posed benchmarks the gap is within ±0.4 dB (Mip-NeRF 360 −0.29, LLFF +0.14, T&T +0.08, Deep Blending −0.39). — [AutoCOLMAP](https://arxiv.org/html/2612.25372)

**2.3 Training views vs held-out views vs off-trajectory views**

| Source | Lenient set | Strict set | Difference |
|---|---|---|---|
| SplaTAM, ScanNet++ (C) | training 27.98 | novel (second loop) 24.41 | −3.57 dB; depth L1 1.28 → 2.07 cm |
| 3DGS with GT poses, ScanNet++ (SplaTAM S.2, C) | 30.78 | 24.45 | −6.33 dB |
| Post-SplaTAM 3DGS (C) | 27.67 | 25.14 | −2.53 dB |
| Point-SLAM, ScanNet++ | 14.46 | 11.91 | −2.55 dB |
| GauS-SLAM, ScanNet++ S1 / S2 / avg. | 29.21 / 30.07 / 29.64 | 25.48 / 25.76 / 25.62 | −3.73 / −4.31 / −4.02 dB; depth L1 0.57 → 1.69 cm |
| GLORIE-SLAM, TUM (B notes) | keyframes 20.99 | every 5th frame incl. non-keyframes 17.65 | −3.34 dB |
| SLAM&Render (C) | held-out frames of the training trajectory | independent test trajectory | −3.22 to −4.74 dB |
| Oxford Spires, Observatory Quarter: Nerfacto / Nerfacto-big / Splatfacto / Splatfacto-big | in-sequence (every 10th image) 23.40 / 20.66 / 22.76 / 23.54 | out-of-sequence 21.25 / 19.38 / 19.47 / 20.26 | −2.15 / −1.28 / −3.29 / −3.28 dB |
| Oxford Spires, Blenheim Palace (same order) | 18.42 / 17.93 / 19.34 / 19.77 | 17.09 / 17.09 / 16.02 / 16.20 | −1.33 / −0.84 / −3.32 / −3.57 dB |
| Oxford Spires, Keble College (same order) | 21.10 / 19.71 / 20.47 / 21.36 | 20.29 / 18.15 / 19.92 / 20.86 | −0.81 / −1.56 / −0.55 / −0.50 dB |

Sources: [GauS-SLAM Table 7](https://arxiv.org/html/2505.01934v1); [Oxford Spires Table 5](https://arxiv.org/html/2411.10546v2); [SplaTAM](https://arxiv.org/html/2312.02126); [GLORIE-SLAM](https://arxiv.org/html/2403.19549); [SLAM&Render](https://arxiv.org/html/2504.13713v4).

- **Oxford Spires' own reading:** methods "tend to overfit to the training poses/images and do not generalise well to out-of-sequence poses". The quality "falls significantly", partly through overfitted view-dependent colour, which they call "a limitation of the state-of-the-art radiance fields method which is under-explored in the literature". — [Oxford Spires](https://arxiv.org/html/2411.10546v2)
- **The same method on the "same" benchmark can differ by 6.6 dB across papers.** Gaussian-SLAM lists SplaTAM at 17.82 dB on ScanNet++ novel views; SplaTAM's own paper gives 24.41 dB (C §2).

**2.4 Trajectory alignment**
- **Zhang & Scaramuzza, Table III** (VINS-Mono on EuRoC Machine Hall 01, yaw-only rigid alignment, using the first Q states):

  | States used | 1 | 1–452 | 1–904 | 1–1355 | 1–1807 (all) |
  |---|---|---|---|---|---|
  | ATE_pos (m) | 0.4383 | 0.4134 | 0.3515 | 0.3180 | 0.2795 |
  | ATE_rot (deg) | 2.4919 | 2.7427 | 2.7902 | 2.8365 | 2.4935 |

  - The authors call the difference between first-state and all-state alignment "quite large (≈150%)". They conclude that "one needs to be consistent in which states are used for trajectory alignment" and that this "should always be presented together with the evaluation results".
  - Rotation ATE shows no trend, because "The rotation components are not used in computing the alignment transformation". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)
  - Derived: 0.4383 / 0.2795 = 1.57, i.e. +57% (the paper's "≈150%" reads as the ratio).
- **[project data]** — [background report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>); C §5:
  - NF, fr1 Clean: unaligned centre RMSE 1.97–2.07 cm vs SE(3)-aligned 1.12–1.13 cm.
  - NF, fr3 Clean: SE(3)-aligned 1.63–1.72 cm vs Sim(3)-aligned 0.72–0.77 cm (fitted scale 0.9925–0.9930).
  - Centre RMSE (cm), unaligned / SE(3) / Sim(3), k3 Mixed:

    | Trajectory | fr1 | fr3 |
    |---|---|---|
    | B3 | 1.96 / 1.92 / 1.78 | 1.36 / 1.34 / 1.32 |
    | Robust | 2.41 / 2.33 / 2.33 | 1.83 / 1.81 / 1.81 |

**2.5 How sensitive each image metric is to misregistration**
- **View Synthesis with Sculpted Neural Points (ICLR 2023), App. A.1, Table 6.** On NeRF-Synthetic, "where the ground-truth camera poses are perfect", the authors "apply a tiny noise ∼N(0, 0.01I) in the tangent space to the camera rotation".
  - NeRF: 31.01 → 24.21 dB, SSIM 0.947 → 0.887, LPIPS 0.081 → 0.089.
  - Their method: 27.47 → 22.70 dB, 0.939 → 0.876, 0.067 → 0.088.
  - The unperturbed NPBG baseline: 24.56 / 0.923 / 0.109.
  - "PSNR and SSIM, especially PSNR, can drop significantly in the presence of such pixel shifts … In contrast, LPIPS is relatively more robust."
  - In Fig. 6, a 1-pixel shift of an image scores PSNR 7.17 / SSIM 0.095 / LPIPS 0.242. An intensity-greyed copy, visually worse, scores 7.54 / 0.237 / 0.401.
  - The checkmark row of Table 6 was lost in text extraction. The with/without-noise assignment follows the text: noise makes NeRF and their method fall "even lower than the NPBG baseline". — [Sculpted Neural Points](https://arxiv.org/abs/2205.05869)
- **NerfBaselines:** SSIM and LPIPS are "more robust to the change of the protocol" (C §1).

### Inferences
- **The TTO gap measures how far the test pose is from the image-consistent pose. It depends on the capture and the pose source more than on the method.**
  - On standard SfM-posed scenes, well-registered test poses leave about 0.1–0.2 dB for TTO to recover.
  - On handheld device video, every pose source leaves 0.4–1.5 dB, probably through blur and rolling shutter (my reading; the paper does not discuss it). On two of the three such datasets, the device's own tracked poses leave the most (≈ 1.7–1.9 dB).
  - Mocap-posed, rolling-shutter Kinect frames should fall in the handheld-video regime or above it: the project's TTO moved frozen-model poses by 0.44° / 0.65 cm, ≈ 4.1 px + ≈ 2.3 px at 1.5 m (derived, f ≈ 540 px).
- **The effects are not additive and should not be summed into a correction.** Training-view inflation, TTO and off-trajectory loss partly measure the same thing: the mismatch between a view and the model's training distribution.
- **Protocol changes reorder close methods.** On ARKitScenes, TTO flips two pose sources 0.4 dB apart. NoPe-NeRF Table 8 reorders methods separated by less than about 2 dB. Rankings within ~0.5 dB under one protocol should not be carried over to another.
- **PSNR is the metric most affected by misregistration, LPIPS the least** (Sculpted Neural Points; Charge, where LPIPS moves 0.04–0.06 while PSNR moves 1.2–4.4 dB; NerfBaselines). Protocol-robust comparisons should lead with LPIPS and report PSNR beside it.

### Gaps
- **No re-evaluation was found of GS-SLAM methods on held-out TUM views rendered at mocap poses.** The C gap stands: there is no external strict-protocol number on fr1/desk or fr3/long_office_household.
- **AutoCOLMAP leaves protocol details open.** It does not state the TTO optimiser, learning rate or loss. It does not say where the ScanNet++ and MuSHRoom "Dataset poses" come from, nor how different pose sources are put in a common frame for the Raw column. It is a preprint.
- **Sculpted Neural Points' noise cannot be converted to pixels.** The paper does not state which cameras (training, test or all) were perturbed.
- **No paper reports PSNR per cm or per degree of test-pose error on real indoor RGB-D data.** The project's ≈ 1.3 dB/cm has no external counterpart.
- **No TUM RGB-D SLAM paper was found that reports both aligned and unaligned ATE for the same runs.**

---

## 3. Which benchmarks or papers evaluate maps in place, in the robot's own frame without alignment, and what are the arguments for and against?

### Takeaway
**In-place evaluation exists but is rare.** Examples are:
- robot-kinematics-posed NVS (the industrial-robot study);
- AutoCOLMAP's Raw evaluation with the dataset's device poses;
- the default evaluation of nerfstudio and gsplat;
- SplaTAM-style first-frame anchoring of GT test poses;
- on the trajectory side, first-state alignment (Zhang & Scaramuzza).

**Arguments for alignment** concern arbitrary reference frames, unobservable degrees of freedom, absolute errors depending on when they occur, and pose-shape ambiguity.

**Arguments for in-place scoring** come from use: a robot consumes map and poses in the frame it supplies. Alignment and TTO steps are described by their own authors as "solely for evaluation purposes". And pose refinement that looks harmless after alignment shows up as "rotated and shifted" renders at the robot's poses.

### Cited Findings

**In-place evaluations found**
- **Industrial-robot NeRF (preprint).** Training poses are computed "directly from the known robot poses and the calibrated hand–eye pose". Evaluation images are "not part of the set of training images". Pose refinement then "renders images that are rotated and shifted in relation to the reference image". Numbers are in §2.2. — [Industrial robot NeRF](https://arxiv.org/html/2405.04345)
- **AutoCOLMAP (preprint).** "Dataset poses are the poses provided with each dataset"; for handheld captures "the poses correspond to the device trajectories" (ARKitScenes: "ARKit's on-device camera poses"). The main tables render at those poses "without test-time pose alignment". Unregistered test views are "rendered from a pose interpolated between the registered views". — [AutoCOLMAP](https://arxiv.org/html/2612.25372)
- **nerfstudio nerfacto and splatfacto v1.1.5, gsplat.** Evaluation renders at the given camera poses; camera-optimizer corrections are training-only. gsplat's `pose_noise` option perturbs training cameras only, so its evaluation is strict by construction. — [nerfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/nerfacto.py); C §3–§4
- **SplaTAM, ScanNet++.** "we use the ground-truth pose of the novel view to align it with the origin of the SLAM map, i.e., the first SLAM frame". This is a first-frame anchor with no TTO. — C §2; [SplaTAM](https://arxiv.org/html/2312.02126)
- **SLAM&Render (benchmark).** Motion-capture GT and a robot manipulator; NVS is scored on "the independently recorded test trajectory of each setup". Calibration (Table 4):
  - hand-eye calibration (Shiu & Ahmad, > 200 chessboard images): mean reprojection error 0.36 px, 2.38 mm, 0.33°;
  - motion-capture "3D error mean" 0.40 mm;
  - robot repeatability ±0.1 mm.

  Mocap time alignment is done by cross-correlating its angular velocity with the IMU gyroscope ("The maximum at zero offset confirms correct alignment"), with no numeric accuracy. Which poses train and render the NVS baselines is not stated. — [SLAM&Render](https://arxiv.org/html/2504.13713v4)
- **First-state trajectory alignment (the robotics convention of anchoring at the start).** Aligning on "only the first one or several initial states … gives an intuitive error distribution that the estimation error increases over time". It is also how Zhang & Scaramuzza compute relative errors: each sub-trajectory is aligned "using the first state". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)

**Arguments for aligning (against unaligned absolute scoring)**
- **Arbitrary frames (Sturm).** "As both trajectories can be specified in arbitrary coordinate frames, they first need to be aligned". The reference frame "does not have to be the same for both sequences, i.e., the estimated sequence might start in the origin, while the ground truth sequence is an absolute coordinate frame which was defined during calibration". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Unobservable DoF (Zhang).** Estimates that differ by the sensor set-up's unobservable transformation are "equivalent", so "it is the 'distance' between the two corresponding equivalent parameter subspaces that should be used to quantify the estimation error". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)
- **Timing sensitivity of absolute errors.**
  - Zhang: "ATE is sensitive to the time when the error occurs. For example, a rotation estimation error tends to give a larger ATE when it happens at the beginning of the trajectory". Relative error, "as analyzed in Burgard et al. and Kümmerle et al., is less sensitive to the specific time the estimation error occurs".
  - Sturm: comparing start and end point (Δ = n) is "a common (but poor) choice … misleading as it penalizes rotational errors in the beginning of a trajectory more than towards the end". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf); [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Free gauge in pose refinement.** GS on the Move notes the problem's "seven undetermined degrees of freedom" and a prior that "leaves room for small perturbations", so it optimises evaluation poses. The nerfstudio PR author: most PSNR error is "caused by just 'misaligned' evaluation images" (C §3–§4).
- **Pose-shape ambiguity in feed-forward models.** Umeyama alignment of target cameras "performs significantly worse than using target views for alignment" because of "a pose-shape ambiguity in the predicted geometries". — [Charge](https://arxiv.org/html/2512.13639)

**Arguments for in-place (or against TTO-style alignment)**
- **Trajectory accuracy ≠ map usefulness (Sturm).** "a good trajectory does not necessarily imply a good map, as for example even a small error in the map could prevent the robot from working in the environment". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Alignment is not part of deployment.** NoPoSplat: EPA "is solely for evaluation purposes and is not required" in applications. "Aligning Misaligned": target-pose TTO is "inherently … ill-posed", leaving methods "evaluated at an arbitrary local optimum". NoPe-NeRF Table 8: TTO rankings change with the initialisation (C §1, §5).
- **In-place scoring exposes what aligned scoring hides.** The industrial-robot study sees refinement-induced "rotated and shifted" renders only because it scores at the robot's poses. — [Industrial robot NeRF](https://arxiv.org/html/2405.04345)

### Inferences
- **When unaligned scoring is well-defined, and what it is.** It is well-defined when the method's inputs already live in the reference frame: robot kinematics, device tracking, or, as in the project, motion capture plus injected noise. Then the frame is not arbitrary, and an unaligned score measures what the robot would actually receive. It is ill-defined for pose-free methods, which need some anchor (C §1).
- **It charges input-anchored and free-gauge methods very differently.** For methods that keep the input's frame, unaligned ≈ SE(3)-aligned (project B3: 1.96 vs 1.92 cm), so strict trajectory scoring costs them almost nothing. For free-gauge photometric refiners, the same step costs up to a factor of 1.8 (project NF fr1: 1.97–2.07 vs 1.12–1.13 cm). This is the trajectory-side counterpart of the strict-vs-localw flip in project PSNR.
- **First-frame anchoring is "in place" with one GT pose.** It removes the arbitrary frame but charges all drift (C §2), so it lies between strict and whole-trajectory alignment. For the project, whose inputs already carry the mocap frame, it adds nothing over [given].
- **A defensible reporting pattern**, consistent with the arguments on both sides:
  - strict [given] numbers first (deployment view);
  - a gauge-removed variant beside them (GT-free re-anchoring of the method to its own inputs, or [GT-align-test]), so readers can separate gauge from shape;
  - TTO numbers, if shown, labelled as a third, lenient protocol;
  - for trajectories, both unaligned and SE(3)-aligned RMSE (plus Sim(3) as a scale check).

### Gaps
- **No TUM-based NVS paper or benchmark was found that renders held-out views at mocap poses without alignment.** The industrial-robot study and AutoCOLMAP are the only non-project NVS evaluations found at externally measured poses, and neither uses TUM.
- **No study was found that compares first-frame-anchored and whole-trajectory-aligned novel-view PSNR for the same models.**
- **Kümmerle et al. 2009 and Burgard et al. 2009 were not read directly.** Their arguments are cited through Sturm et al. and Zhang & Scaramuzza.

---

## 4. Metric definitions (ATE RMSE, RPE), and why an aligned ATE cannot be converted exactly into an unaligned camera-centre error; any empirical relation or bound

### Takeaway
**ATE is the RMSE of translational residuals after the least-squares alignment** (Sturm: rigid; Sim(3) for monocular). Because alignment removes 6 (or 7) gauge degrees of freedom by construction, ATE is an exact **lower bound** on the unaligned (or first-frame-anchored) centre RMSE over the same frames. It gives **no upper bound** and **no conversion factor**: the removed part depends on how the method fixes its frame, on trajectory geometry, and on when errors occur.

**Observed ratios:** unaligned / SE(3) = 1.02 (B3) to 1.8 (NF) in project data; first-state / all-state alignment = 1.57 in Zhang & Scaramuzza.

**RPE needs no global alignment and measures drift over Δ.** Sturm et al. report RPE ≥ ATE and strong correlation between the two.

**The safe direction is project → literature.** Compute aligned ATE, TTO PSNR or training-view PSNR on the project's own outputs. Literature numbers can only be turned into bounds on strict numbers, never into estimates.

### Cited Findings
- **Definitions (Sturm et al. 2012, §VII).**
  - ATE: F_i := Q_i⁻¹ S P_i, with S the Horn least-squares rigid-body transform; RMSE(F) = (1/n Σ‖trans(F_i)‖²)^½.
  - RPE: E_i := (Q_i⁻¹ Q_{i+Δ})⁻¹ (P_i⁻¹ P_{i+Δ}), with RMSE over the translational components. For SLAM it is averaged over all Δ, approximated "from a fixed number of relative pose samples".
  - Statistics: "some researchers prefer to evaluate the mean error instead of the root mean squared error which gives less influence to outliers … also possible to compute the median".
  - Rotation in RPE: "If desired, additionally the rotational error can be evaluated, but usually we found the comparison by translational errors to be sufficient (as rotational errors show up as translational errors when the camera is moved)". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **ATE–RPE relation (Sturm et al.).** "the RPE is always slightly larger than the ATE (or equal if there is no rotational error)". "Nevertheless the two metrics are strongly correlated: In all our experiments we never encountered a substantial difference between the situations in which RPE and ATE were used. In fact, often the relative order remained the same". The paper's Fig. 7b plots RPE against ATE for RGB-D SLAM trajectories, on log axes from 10⁻² to 10¹ m. — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **ATE_rot and the alignment target (Zhang & Scaramuzza).** ATE_rot = RMSE of the rotation angles of ΔR_i after alignment; ATE_pos = RMSE of ‖Δp_i‖. "since the trajectory alignment aims to minimize the least squares position error (13), the more states that are used, the smaller the position ATE is likely to be. The rotation components are not used in computing the alignment transformation". Geiger et al. (KITTI) "further extended the relative error as a function of sub-trajectory length and velocity". — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)
- **Defaults in the reference scripts.** `evaluate_ate.py` prints RMSE in metres, aligns by SVD with `--scale 1.0`, and associates by timestamp within `--max_difference 0.02` s. `evaluate_rpe.py` prints the **mean** translational error by default, with Δ = 1 s in fixed-delta mode. — [TUM tools](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/tools)
- **Reporting deviations in GS-SLAM** (B notes):
  - SplaTAM's "ATE RMSE" is the mean per-frame error;
  - MonoGS reports keyframes only;
  - most papers do not state their alignment.
- **Effect of the alignment set:** first-state vs all-state alignment changes ATE_pos by +57% (§2.4). — [Zhang & Scaramuzza 2018](https://rpg.ifi.uzh.ch/docs/IROS18_Zhang.pdf)

### Inferences
- **Exact inequalities** (derived from the least-squares definition; same frames, same association, RMSE):
  - ATE_Sim(3) ≤ ATE_SE(3) ≤ the RMSE under *any* rigid placement, including the identity (unaligned) and first-frame anchoring. A minimum over a family is never larger than its value at one member of that family.
  - Mean ≤ RMSE. A SplaTAM-style "ATE RMSE" (a mean) therefore understates the RMSE of the same trajectory.
  - Nothing bounds the unaligned error from above in terms of ATE. A trajectory with zero ATE can have any unaligned error: a pure gauge offset.
- **What exactly is removed.**
  - Translation-only alignment: unaligned² = centred² + ‖mean offset‖² holds exactly (parallel-axis identity).
  - With rotation: the removed part also contains a lever-arm term, the rotation offset about the centroid times the spread of the camera positions. The gap therefore grows with trajectory extent. Example: fr3/long_office_household spans 5.12 m × 4.89 m, so cameras about 2.5 m from the centroid move ≈ 0.44 cm under a 0.1° rotation offset (derived).
  - Which part is "gauge" depends on the method's anchoring: fixed first frame, soft prior, free gauge, or inputs that already carry the frame. That is why one method can have ratio 1.02 and another 1.8 on the same sequence (project data, §2.4).
- **Rotation has no literature counterpart on TUM.** Sturm's ATE contains no rotation. The project's unaligned rotation RMS has no TUM counterpart in the SLAM papers checked. The nearest metric is Zhang & Scaramuzza's ATE_rot after position alignment, and the TUM reference's 0.34–0.5° orientation accuracy (§5) bounds what any such number can show.
- **Conversion recipe (project → literature), the only direction that yields comparable numbers:**
  1. Run `evaluate_ate.py` defaults (rigid Horn, no scale, RMSE, 20 ms association) on the project's evaluated frames. Report SE(3)-aligned ATE next to the unaligned RMSE, and Sim(3) as a sensitivity check.
  2. Report RPE at Δ = 1 s if drift is the topic.
  3. State the differences that remain:
     - the frame subsets differ (the project subsamples frames; see the frame budgets in [A_robot_datasets.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/机器人数据集可行性/A_robot_datasets.md>)), while literature uses all frames or keyframes;
     - RMSE vs mean;
     - online SLAM from images alone vs offline correction of noisy mocap poses, which keep the reference frame and low-frequency content unless drift is injected.
- **Illustration of the recipe (not a like-for-like comparison).**
  - B3's SE(3)-aligned centre RMSE on k3 Mixed is 1.92 / 1.34 cm (fr1 / fr3; project data). The best published aligned ATEs on fr1/desk / fr3/office are about 1.5–1.7 / 1.0–1.7 cm (ORB-SLAM2, MonoGS, RTG-SLAM, Splat-SLAM, BAD SLAM; B notes). So B3 is in the same band.
  - The tasks differ, so this shows only that the two numbers are of the same order. It does not rank them.
- **PSNR: ordering-only bounds, no conversion.**
  - Empirically, TTO started from the given pose ≥ the given-pose score (40/40 AutoCOLMAP cells). Training-view or tracked-view scores ≥ held-out scores (every case in §2.3). So **a literature number measured under a lenient protocol is, for that method, an upper bound on its strict-protocol score; a project strict number is a lower bound on what the project would score leniently.** A head-to-head claim is only safe in one direction: a strict project number at or above a lenient literature number.
  - The typical gaps from §2 are orders of magnitude, not corrections:
    - +0.04 to +0.24 dB for TTO on well-registered SfM benchmark scenes;
    - +0.4 to +1.9 dB for TTO on handheld device video;
    - +2.5 to +6.3 dB training or keyframe views vs novel or non-keyframe views;
    - +0.5 to +4.7 dB held-out frames of the training trajectory vs an independent off-trajectory test set.

    They overlap and should not be summed.
  - The robust alternative is to re-score the project's models under the literature protocol. Examples: 500-step TTO from the mocap test pose with the scene frozen, as in AutoCOLMAP; training-view PSNR; non-keyframe PSNR at the project's corrected poses.

### Gaps
- **No published empirical relation or bound between aligned ATE and unaligned centre error for RGB-D SLAM on TUM**, beyond the least-squares inequality above.
- **Salas et al. (2015), "Trajectory alignment and evaluation in SLAM: Horn's method vs alignment on the manifold", was not read.** It is cited by Zhang & Scaramuzza as the basis for position-only alignment.
- **The exact form of Sturm's Fig. 7b** (how far RPE exceeds ATE) could not be read from the text extraction.

---

## 5. How good is the TUM RGB-D ground truth (motion-capture accuracy, RGB / depth / mocap synchronisation), and below what level are differences unmeasurable?

### Takeaway
**The authors' own validation sets the floor at about 1 cm and 0.5°.** TUM motion-capture poses are accurate to under 1 mm and 0.5° frame-to-frame and under 10 mm and 0.5° absolute, with expected orientation errors of 0.34° (fr1 set-up) and 0.49° (fr2 set-up). No figure is given for fr3.

**Timing is only approximately corrected.** Motion capture led the colour images by "approximately 20 ms"; this was corrected in the data, but no uncertainty is stated. Depth frames arrive about 20 ms after colour, and their timestamps are left uncorrected. The colour camera has a rolling shutter and auto exposure.

**In image and timing terms:** the orientation floor alone is 3–5 px at f ≈ 540 px. Each 10 ms of residual timing error is 4.1 mm / 0.23° on fr1/desk and 2.5 mm / 0.10° on fr3/long_office_household at mean speed.

**Consequence:** unaligned pose differences below roughly 0.5 cm / 0.3–0.5° cannot be certified as accuracy differences against this reference. The floor also falls unevenly on methods: image-driven methods pay for the reference's disagreement with the images, while methods anchored to the noisy mocap input do not.

### Cited Findings
- **Set-up.** Kinect colour and depth at 640×480, 30 Hz; ground truth from an 8-camera motion-capture system (MotionAnalysis Raptor-E) at 100 Hz. The Kinect was "carefully calibrated and time-synchronized" to it (earlier notes, [C_first_principles_and_classical.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3DGS trust region 可行性/C_first_principles_and_classical.md>)). — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Motion-capture calibration (§VI-A).** A 2 m rod with markers at both ends gave "a standard deviation of 1.96 mm in the length of the stick over the entire motion capture area of 7 × 7" [m]. The unit and multiplication sign were garbled in the text extraction. The authors conclude the position estimates are "highly accurate, Euclidean and stable over time". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Marker model and orientation (§VI-C).**
  - "We measured the average error between the point observations and the model to 0.60 mm in the office ("fr1") and 0.86 mm in the industrial hall ("fr2"). Given these noise values, we expect an error in the estimated orientations of around 0.34 deg and 0.49 deg, respectively."
  - Reconstructed 3D models "will have an error 30 mm and 43 mm, respectively in 5 m distance from the camera". The pose estimates "cannot directly be used to generate (or evaluate) highly accurate 3D models of the scene".
  - On the other hand, "for evaluating the trajectory accuracy of visual SLAM systems, an absolute sub-millimeter and sub-degree accuracy is high enough to evaluate current (and potentially future) state-of-the-art methods" (2012 statement). — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Mocap-to-optical-frame (hand-eye) calibration (§VI-C).**
  - Validated by comparing checkerboard corners seen in RGB with those predicted by motion capture: "an average error of 3.25 mm for the "fr1" Kinect and of 4.03 mm for the "fr2" Kinect", attributed "mostly to (zero-mean) noise of the checkerboard detector".
  - Conclusion: "the relative error on a frame-to-frame basis in the ground truth data is lower than 1 mm and 0.5 deg measured in the optical center of the Kinect. Furthermore, the absolute error over the whole motion capture area is lower than 10 mm and 0.5 deg". The dataset is valid "as long as these systems have (RPE and ATE) errors significantly above these values". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Time synchronisation (§VI-D).**
  - The mocap-to-colour delay was found by evaluating the calibration residuals "for different time delays" (Fig. 5b; time-offset axis −100 to +100 ms): "the poses from the motion capture system were approximately 20 ms earlier than the color images of the Kinect. We corrected for this delay already in our dataset".
  - Depth: "the depth images arrive on average around 20 ms later than the color images. However, we decided to keep the unmodified time stamps", and users associate frames with `associate.py`, whose default `--max_difference` is 0.02 s ([TUM tools](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/tools)).
  - Rolling shutter: "the Kinect uses a rolling shutter for the color camera which can lead to image distortions when the camera is moved quickly. As the Kinect automatically chooses the exposure time … the strength of this effect can vary significantly". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Depth (§VI-B).** A per-sensor depth scale correction "already" applied to the data. Residual depth noise is "around 1 cm until 2 m distance and around 5 cm in 4 m distance". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- **Sequence speeds.**

  | Sequence | Duration | Length | Mean translational velocity | Mean angular velocity | Extent |
  |---|---|---|---|---|---|
  | fr1/desk | 23.40 s | 9.263 m | 0.413 m/s | 23.327 deg/s | – |
  | fr3/long_office_household | 87.09 s | 21.455 m | 0.249 m/s | 10.188 deg/s | 5.12 m × 4.89 m × 0.54 m |

  — [TUM download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
- **Independent evidence that the floor is reached on TUM.**
  - DVO: per-frame drift is hard to assess because "the noise of the motion capture system has the same level of magnitude" (earlier notes) — [Kerl et al. ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf).
  - BAD SLAM, synthetic re-renderings of TUM scenes, average ATE (cm), clean → asynchronous RGB-D → rolling shutter → both:

    | System | Clean | Async | Rolling shutter | Both |
    |---|---|---|---|---|
    | BAD SLAM | 0.15 | 0.40 | 0.99 | 1.01 |
    | ORB-SLAM2 | 0.47 | 0.60 | 3.25 | 3.49 |
    | DVO-SLAM | 0.32 | 2.33 | 5.10 | 4.94 |

    Kinect v1 readout takes ≈ 26.1 ms (colour) and ≈ 30.5 ms (depth) (earlier notes, [B_lines_edges_in_rgbd_slam.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3D 线对齐修正相机平移/B_lines_edges_in_rgbd_slam.md>)). — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **A modern mocap-based NVS benchmark has a similar orientation floor.** SLAM&Render's hand-eye calibration is 2.38 mm / 0.33° (mean). — [SLAM&Render](https://arxiv.org/html/2504.13713v4)
- **[project data]** — [background report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>):
  - image-based poses run 13–17 ms earlier than the mocap poses;
  - image-plus-depth geometry is shorter than mocap by about 1.5% (fr1) and 0.4% (fr3);
  - TTO moves the mocap validation poses by a median 0.44° / 0.65 cm (fr1), even for frozen-camera models;
  - photometrically optimal poses sit about 0.5–1 cm from the mocap reference.

### Inferences
- **Image-space size of the floor** (derived, f ≈ 540 px):
  - 0.34° → 3.2 px; 0.49–0.5° → 4.6–4.7 px;
  - a 1 cm lateral offset at 1.5 m depth → 3.6 px.

  The TUM reference therefore cannot certify per-view registration better than a few pixels, which is the regime where PSNR is most sensitive (§2.5).
- **Timing floor at mean speed** (derived; instantaneous speeds vary):
  - per 10 ms: 4.1 mm and 0.23° (fr1/desk); 2.5 mm and 0.10° (fr3);
  - the project's 13–17 ms offset: 0.54–0.70 cm and 0.30–0.40° (fr1); 0.32–0.42 cm and 0.13–0.17° (fr3);
  - associating 30 Hz frames with nearest 100 Hz mocap samples adds at most 5 ms (≤ 2.1 mm / 0.12° on fr1).
  - Possible sources of a residual offset of the project's size: imperfection of the 20 ms correction (no uncertainty stated), and rolling-shutter / exposure timing (half of a 26.1 ms readout ≈ 13 ms). This is unverified.
- **Not all of the floor is gauge.** A constant hand-eye error is a fixed offset in the *camera* frame. Its effect in the world frame rotates with the camera, so a global SE(3) alignment cannot remove it in general. Calibration and timing errors therefore stay in aligned ATE too. Only their mean, world-fixed part is absorbed.
- **The floor is not common-mode.** Methods that return poses close to the input (mocap plus noise) inherit the reference's convention and are not charged for it. Image-driven methods converge to image-consistent poses and are charged the 0.5–1 cm and 0.3–0.5° difference (project data). Under the strict protocol, paired differences below roughly 0.5 cm or 0.3–0.5° between an input-anchored and an image-driven method are not interpretable as accuracy differences. With the project's own ≈ 1.3 dB/cm sensitivity, 0.5 cm corresponds to ≈ 0.65 dB (derived from project data).
- **For literature comparisons**, the best SLAM ATEs on these sequences are now 1.0–1.7 cm (B notes). That is only 1.0–1.7 times the stated 10 mm absolute bound, short of the "significantly above these values" margin the authors asked for. Differences of a few millimetres between published systems on fr1/desk or fr3/office are below what the reference can certify.

### Gaps
- **No accuracy figures are given for the fr3 set-up.** The paper reports the fr1 office and fr2 hall set-ups only, and the download page has no fr3-specific calibration notes.
- **The uncertainty of the "approximately 20 ms" mocap delay is not stated**, and there is no per-sequence synchronisation validation.
- **Timestamp convention not documented.** It is not stated whether colour timestamps refer to the start of exposure, the start of readout or the arrival time.
- **The DVO quote** is carried over from earlier notes and was not re-fetched in this session.
