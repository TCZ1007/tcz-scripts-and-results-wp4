# D. Neural mapping (NeRF / 3DGS / neural SLAM) under noisy camera poses: how jitter and drift are tested, parameterised, corrected and evaluated

## Q1. Pose refinement in NeRF / 3DGS with noisy initial poses: which perturbations are tested, and do smoothness priors or trajectory parameterisations separate jitter from drift?

### Takeaway
Standard NeRF/3DGS pose-refinement benchmarks test one of two things. The first is independent random per-camera perturbations of ground-truth poses (BARF-style se(3) Gaussian noise, SPARF's "15%" noise, L2G-NeRF, CamP, Look Gauss No Pose). This noise is jitter-like, with no temporal structure. The second is no poses, identity poses or foundation-model/SfM initial poses (LLFF, NoPe-NeRF, CF-3DGS, InstantSplat, 3R-GS). Only Continuous Pose (CVPR 2024) and an event-aided drone NeRF (IEEE TRO 2026, see Q5) deliberately inject temporally correlated errors that look like drift. I found no paper that injects jitter and drift together or scores them separately. Parameterisations range from independent per-frame SE(3) deltas, to networks shared across frames (PoRF, 3R-GS), to continuous functions of time (Continuous Pose) and explicit second-difference smoothness penalties (SmallGS). These choices push corrections toward smooth or toward per-frame components, but none splits the pose error explicitly into a high-frequency part (jitter) and a low-frequency part (drift).

### Cited Findings

**Independent per-camera random noise (jitter-like benchmarks)**
- BARF (ICCV 2021) perturbs the ground-truth poses of the 8 synthetic NeRF objects with additive noise in se(3), "δp ∼ N(0, 0.15 I)". That is a standard deviation of 14.9° in rotation and 0.26 in translation, and no temporal structure is described. LLFF is initialised at identity. Mean results, naive full positional encoding vs BARF, on synthetic scenes: rotation error 6.167° vs 0.193°, translation (×100) 11.303 vs 0.756, PSNR 22.12 vs 27.50 dB (NeRF with true poses: 29.40). On LLFF from identity: 84.509° vs 0.573°, PSNR 11.03 vs 23.97 (NeRF with SfM poses: 22.56). — [BARF, ar5iv 2104.06405](https://ar5iv.labs.arxiv.org/html/2104.06405)
- SPARF (CVPR 2023, sparse views): "for each scene, we synthetically perturb the ground-truth camera poses with 15% of additive gaussian noise". This gives average initial errors of 15° rotation and 70 translation (×100) on DTU. LLFF is initialised at identity, and Replica starts from COLMAP+PDC-Net poses (0.39°, 3.01). The constraints are a multi-view correspondence loss (Huber, matches with confidence > 0.95) and a depth-consistency loss at virtual poses. On DTU with 3 views and noisy initial poses (rotation °, translation ×100, PSNR): BARF 10.33 / 51.5 / 10.71, SCNeRF 3.44 / 16.4 / 12.04, SPARF 1.81 / 5.0 / 17.74. On one DTU scene SPARF tolerates about 20° rotation and up to 45% translation noise. — [SPARF, ar5iv 2211.11738](https://ar5iv.labs.arxiv.org/html/2211.11738)
- L2G-NeRF (CVPR 2023) draws rotation noise r ~ N(0, n_r I) in so(3) and translation noise t ~ N(0, n_t I) with scene-dependent scales (e.g. Chair n_r = 0.01, n_t = 0.4; Ship n_r = 0.09, n_t = 0.7). It applies them by right multiplication, unlike BARF's left multiplication, and initialises LLFF at identity. The method works local-to-global: a per-pixel warp field is followed by a differentiable per-frame Procrustes (SVD) fit, tied together by a soft penalty. Synthetic means (rotation °, translation ×100, PSNR): BARF 7.02 / 29.84 / 20.51, L2G-NeRF 0.15 / 0.61 / 28.62 (reference NeRF 29.42). On LLFF: BARF 0.55 / 0.33 / 24.23, L2G 0.46 / 0.32 / 24.54. BARF's numbers here differ from the BARF paper because the perturbation protocol differs. — [L2G-NeRF, ar5iv 2211.11505](https://ar5iv.labs.arxiv.org/html/2211.11505)
- CamP (Park et al., 2023), "Perturbed-360" setting: look-at point and camera position are perturbed with N(0, 0.005), focal length is scaled by exp(N(0, log 1.02)), and a dolly-zoom-like factor exp(N(0, log 1.05)) is applied. "Perturbed-Synthetic" is much stronger: N(0, 0.1), focal exp(N(0, log 1.2)), dolly exp(N(0, log 1.1)). The fix is preconditioning. Σ = JᵀJ is computed from the Jacobian of projected scene points with respect to the camera parameters, and the ZCA whitening P⁻¹ = Σ^(−1/2) is computed once at initialisation to decorrelate the parameters and equalise their effect. CamP notes that "focal length is in pixel units, while translation is in world units". On perturbed-360 with FocalPose+Intrinsics: PSNR 27.60 → 28.14, rotation error 0.508° → 0.426°, position error 0.026 → 0.016. — [CamP, ar5iv 2308.10902](https://ar5iv.labs.arxiv.org/html/2308.10902)
- Look Gauss, No Pose (RWTH Aachen, arXiv 2024), 3DGS with SE(3) tangent-space pose gradients written into the CUDA rasteriser. The tested errors are: per-axis uniform rotation noise in [−15°, 15°] with translation offsets in [−0.15, 0.15] (LLFF pose estimation); identity initialisation (LLFF joint reconstruction); "gaussian noise in the tangent space with a standard deviation of 0.05" (Replica); and on Tanks and Temples, initial trajectories chained from relative poses between neighbouring frames. Drift is not analysed. LLFF joint results: PSNR 25.19, rotation 1.529, translation 0.314, against BARF's 23.09 / 1.580 / 0.721. — [Look Gauss, No Pose, arXiv 2410.08743](https://arxiv.org/html/2410.08743v1)
- InstantSplat initialises from MASt3R and jointly optimises Gaussians and poses with a photometric "Gaussian Bundle Adjustment". It tests noise only on the COLMAP+3DGS baseline, where "±1° Noise on Rotation" raises LPIPS from 0.2122 to 0.5265. It does not analyse drift or noise robustness for its own method. — [InstantSplat, arXiv 2403.20309](https://arxiv.org/html/2403.20309)

**No poses or sequential pipelines (where drift arises inside the method)**
- NoPe-NeRF (CVPR 2023) takes no poses: images, intrinsics and DPT monocular depth, with poses starting from random initialisation. Two relative-pose losses act between consecutive frames. One is a point-cloud (Chamfer) loss on undistorted depth, motivated as "Penalising incorrect relative poses between frames can help to regularise the joint optimisation". The other is a surface-based photometric loss. ATE after Sim(3) alignment: ScanNet 0.030 vs BARF 0.117, NeRFmm 0.224, SC-NeRF 0.098; Tanks and Temples 0.006 vs 0.078 / 0.123 / 0.129. — [NoPe-NeRF, ar5iv 2212.07388](https://ar5iv.labs.arxiv.org/html/2212.07388)
- CF-3DGS (CVPR 2024) builds a local 3DGS per frame from monocular depth and learns an SE(3) transform to the next frame. It chains these relative poses ("we can infer the relative pose between the first frame and any frame at timestep t") and progressively grows a global 3DGS. The paper says "these relative poses could be noisy" but does not explicitly discuss accumulated drift. On Tanks and Temples: PSNR 31.28 vs NoPe-NeRF 26.34 and BARF 23.42; ATE 0.004 vs 0.006 and 0.078. — [CF-3DGS, arXiv 2312.07504](https://arxiv.org/html/2312.07504)
- Reliability-Regulated Trajectory Optimization (arXiv 2609.30865, Sep 2026, preprint): "progressive camera pose tracking remains fundamentally vulnerable to error compounding". The paper also says that joint updates allow "geometry-pose degeneracy", where Gaussians deform to absorb tracking error. Its fix freezes the 3DGS and refines a sliding window of 5 poses with the anchor fixed, adding a cycle-consistency-weighted relative-pose consistency term (λ = 0.1). There is no separate smoothness penalty. The paper mentions "physically implausible motion jitter" but reports only ATE and RPE. On Tanks and Temples: ATE 0.010 vs CF-3DGS 0.024, PSNR 24.84 vs 21.93. — [arXiv 2609.30865](https://arxiv.org/html/2609.30865v1)
- CrossFit-GS (arXiv 2610.28190, Oct 2026, preprint) names a "self-explanation shortcut": "optimizing a camera pose against a scene representation trained on that very same observation". To avoid it, frames are split by index parity into two folds, each with its own Gaussian submap, and each frame's pose is refined against the frozen submap of the opposite fold. A pose is committed only if the loss on held-out (checkerboard-masked) pixels improves. The global map is then retrained from scratch. Jitter and drift are not separated. On Tanks and Temples: ATE 0.010 (CF-3DGS 0.024, TrackGS 0.014), PSNR 26.246 vs 21.931. — [CrossFit-GS, arXiv 2610.28190](https://arxiv.org/html/2610.28190)

**Parameterisations that share information across frames (global, low-rank-like or continuous in time)**
- PoRF (ICLR 2024): an MLP predicts the pose residuals instead of free per-frame parameters, which the authors call "more robust than the conventional pose parameter optimisation due to parameter sharing that leverages global information over the entire sequence". An epipolar loss reuses COLMAP correspondences. On DTU it cuts the rotation error of COLMAP poses by 78% (Chamfer 3.48 mm → 0.85 mm). On MobileBrick ARKit poses, F1 goes from 69.18 to 75.67, above the dataset's GT poses at 75.14. — [PoRF, arXiv 2310.07449](https://arxiv.org/abs/2310.07449)
- 3R-GS (arXiv 2504.04294, 2025) gives each camera an embedding z_i and uses a globally shared MLP, ΔT_i = R_MLP(z_i), with a zero-mean initialisation. Rationale: "directly optimizing individual camera poses treats them as independent, which can distort originally correct local relative poses". Its motivation also describes cameras that "collectively deviate from the ground truth with a shared rotation and translation error", a global, drift-like mode, but this is not isolated experimentally. Initial poses come from MASt3R-SfM and no synthetic perturbation is used. The ablation reports "local geometric constraints provide minimal benefit compared to our global approach". — [3R-GS, arXiv 2504.04294](https://arxiv.org/html/2504.04294v1)
  - A search-result snippet attributes to arXiv 2611.38785 (Nov 2026) the finding that 3R-GS raises rotation error relative to its BA input in 14 of 21 scenes. I could not verify that passage, because the abstract page does not mention it. — [arXiv 2611.38785](https://arxiv.org/abs/2611.38785)
- Fast 3D Foundation Model Initialized Gaussian Splatting (arXiv 2607.03209, Jul 2026) uses the same embedding plus shared-MLP refiner and motivates it with: "even if relative poses are accurate, the entire camera set may be shifted or rotated away from the true configuration". It does not ablate shared vs per-camera refinement. — [arXiv 2607.03209](https://arxiv.org/html/2607.03209)
- Continuous Pose (Ma, Paudel, Chhatkuli, Van Gool, CVPR 2024) models pose as "a continuous function that maps the time t∈ℝ to the pose in SE(3)". It uses an 8-layer MLP with sinusoidal time embedding that outputs a translation and a unit quaternion, and an optional low-DOF "intrinsic motion" prior with an ℓ1 sparsity penalty. There is no explicit smoothness term; continuity comes from the network. Perturbations are temporally correlated: a subset of frames is perturbed and the rest interpolated (SLERP for rotation). The authors call this "closer to the real-world scenario", where "the error of pose estimation increases with time due to drift and error accumulation". The main setting is 55° rotation and 110% translation. In the noise sweep at 40% translation, BARF reaches TE 127.3 and PSNR 7.39 while Continuous Pose reaches 0.200 and 28.25. At 90° rotation, BARF has RE 12.103 and PSNR 10.40, against 0.061 and 28.03. The method fails at 120°. On LLFF without initialisation: rotation error 18.44 (BARF) vs 0.446, PSNR 17.50 vs 19.58. — [Continuous Pose, arXiv 2311.17119](https://arxiv.org/html/2311.17119v3); [CVF page](https://openaccess.thecvf.com/content/CVPR2024/html/Ma_Continuous_Pose_for_Monocular_Cameras_in_Neural_Implicit_Representation_CVPR_2024_paper.html)
- "Coarsely posed" 3DGS: A Constrained Optimization Approach for Gaussian Splatting from Coarsely-posed Images and Noisy Lidar Point Clouds (NUS and dConstruct Robotics, arXiv 2504.09129, 2025). Each camera pose is factored as device pose(t) composed with a shared camera-to-device extrinsic, which cuts the degrees of freedom from about 60k to about 15k (4 cameras, 2,500 device poses). The four constraints are:
  - sensitivity-based preconditioning with (JᵀJ)^(−1/2);
  - log-barrier bounds: extrinsic rotation ±0.625° / ±2.5°, translation ±0.125 m / ±0.5 m, intrinsics ±2%;
  - a soft epipolar (Sampson) loss on LoFTR matches between nearby frames;
  - a reprojection regulariser.
  — [arXiv 2504.09129](https://arxiv.org/html/2504.09129v1)

**Explicit smoothness or relative-pose priors aimed at jitter**
- SmallGS (Cambridge, arXiv 2504.17810, 2025) adds L_smooth = λ_c Σ ‖(x_{i+1} − x_i) − (x_i − x_{i−1})‖ on camera positions, a second-difference (acceleration) penalty whose weight is ramped from 0 to 1. Its stated purpose is to "remove jittering artifacts". It is evaluated on 46 TUM RGB-D dynamic sequences of 30 frames each: ATE 0.00263 vs DROID-SLAM 0.00268 and MonST3R 0.00294, and velocity error Δv 0.0230 vs 0.0263 and 0.0258. — [SmallGS, arXiv 2504.17810](https://arxiv.org/html/2504.17810)
- JOGS (arXiv 2510.26117) alternates between updating Gaussians with fixed poses and refining poses with a "3D optical flow" (LK3D) step on reprojection errors between Gaussians and pixels. It is not tied to frame order and is evaluated on LLFF and Shiny. This summary is from the abstract and search snippet only. — [JOGS, arXiv 2510.26117](https://arxiv.org/html/2510.26117v2)

**Evidence that joint pose-map optimisation can hurt already accurate cameras**
- Rethinking 3DGS for Degraded Inputs in the Era of Foundation Models (arXiv 2611.38785, Nov 2026): once inputs are improved with foundation models, the task-specific advantage shrinks in 338 of 394 matched comparisons. "On improved inputs, this gain turns negative on average for unknown camera poses and poor exposure", and "Early rendering errors can drive pose or exposure updates that disturb already accurate cameras or restored images." — [arXiv 2611.38785](https://arxiv.org/abs/2611.38785)

### Inferences
- The i.i.d. per-camera noise used in almost every NeRF/3DGS benchmark matches the project's "jitter". Path-growing drift is essentially untested there, apart from Continuous Pose's interpolated, temporally correlated perturbations and the event-drone paper in Q5.
- Parameterisation implicitly sets the frequency band of the correction. Shared-MLP (PoRF, 3R-GS) and continuous-time (Continuous Pose) models favour smooth or global corrections, which suits drift and the "whole camera set shifted" error. Free per-frame SE(3) deltas can follow jitter but, per 3R-GS, "can distort originally correct local relative poses". A smoothness penalty (SmallGS) removes jitter but cannot remove smooth drift, which has near-zero second differences.
- Several sources (Reliability-Regulated, CrossFit-GS, Rethinking 3DGS) show that when poses and map are optimised together, the map can absorb pose error. Any correction validated on the same frames it was fitted to therefore risks looking better than it is. CrossFit-GS's rule, accept a pose only if held-out pixels improve, is a published precedent for choosing between candidate corrections by validation error. It is applied per frame, not between error models such as jitter, drift or combined.
- Chaining relative poses compounds error (CF-3DGS chaining; "error compounding" in 2609.30865). A jitter correction that rebuilds or smooths poses from relative RGB-D poses would therefore leave a random-walk residual, which is exactly what a drift detector sees. This explains the project's observation that the post-jitter residual "looks like drift", but no paper tests it directly.

### Gaps
- BARF and SPARF do not state explicitly that their noise is drawn independently per frame. It is implied by the noise model but not written.
- I found no NeRF/3DGS paper that adds a low-frequency (drift) and a high-frequency (jitter) component to the same input trajectory, and none with a two-band parameterisation (smooth + per-frame residual) evaluated on such data.
- JOGS, LongSplat ([arXiv 2508.14041](https://arxiv.org/html/2508.14041v1)) and the 3R-GS critique were seen only at abstract or snippet level.
- The 2026 arXiv items (2607.03209, 2609.30865, 2610.28190, 2611.38785) are preprints with no confirmed venue. The fetch summaries flagged table inconsistencies in 2607.03209, where the train and validation columns are identical.
- Numbers were extracted with a page-summarising fetch tool, so spot-check any number before quoting it in the final report.

## Q2. Neural SLAM with loop closure: how is drift corrected, how is local consistency kept, and what accuracy is reported on TUM RGB-D fr1/desk and fr3/office?

### Takeaway
Neural SLAM corrects drift in one of three ways:
- **Factor-graph back-end with global correction.** Loop closure plus global BA, after which the map is re-updated or deformed (GO-SLAM, GLORIE-SLAM, Splat-SLAM, or Photo-SLAM through ORB-SLAM3).
- **Submap or keyframe-anchored pose graph optimisation (PGO).** Gaussians or neural points move rigidly with the corrected submap or keyframe (Loopy-SLAM, LoopSplat, GLC-SLAM, 2DGS-SLAM).
- **No global correction at all** (SplaTAM, MonoGS, Gaussian-SLAM; CG-SLAM's abstract mentions none).

Local consistency comes from frame-to-model tracking against an active submap or keyframe window. Some systems also run a final map refinement, which changes Gaussians but not poses. On TUM RGB-D (ATE RMSE, cm, fr1/desk / fr2/xyz / fr3/office), the best loop-closing RGB-D neural systems reach about 1.5 to 2.1 on fr1/desk and 1.3 to 3.5 on fr3/office: GO-SLAM 1.50 / 0.60 / 1.30, 2DGS-SLAM 1.84 / 1.16 / 1.97, GLC-SLAM 1.85 / 1.30 / 3.53, LoopSplat 2.08 / 1.58 / 3.22. Classical ORB-SLAM2 (1.6 / 0.4 / 1.0) remains as good or better. In all of these papers the "errors" are the system's own tracking errors; none injects jitter or drift.

### Cited Findings

**Drift-correction mechanisms**
- **LoopSplat (3DV 2025).**
  - Submaps are 3DGS maps; a new one starts when displacement exceeds 0.5 m or rotation exceeds 50°.
  - Loop candidates come from NetVLAD descriptors and are kept only if the overlap ratio r > 0.2.
  - The relative pose comes from 3DGS registration: the target map is frozen and keyframe poses are optimised with colour plus depth loss over the top-2 viewpoints, then fused by weighted rotation averaging.
  - PGO uses a robust line process (Choi et al.), and Gaussian means and covariances are moved by each submap's rigid correction.
  - After the run, submaps are merged, a TSDF mesh initialises a global map, and colour refinement runs for 30K iterations.
  - Online vs offline loop closure, average ATE: TUM 3.33 vs 12.54 cm, ScanNet 8.39 vs 15.27, Replica 0.26 for both.
  — [LoopSplat, arXiv 2408.10154](https://arxiv.org/html/2408.10154)
- **Splat-SLAM (monocular RGB).**
  - DSPO local BA alternates dense BA with a monocular-depth term.
  - Loops are detected from mean optical flow, and online global BA runs every 20 keyframes.
  - Each Gaussian is tied to the keyframe that added it. When that keyframe's pose ω→ω′ and depth D→D′ change, the Gaussian is deformed: μ′ = (1 + ΔD/(ω⁻¹μ)_z)·ω′ω⁻¹μ, with matching updates to rotation and scale. Gaussians without valid depth are only moved rigidly.
  - The final refinement runs 26,000 iterations on TUM and ScanNet.
  — [Splat-SLAM, arXiv 2405.16544](https://arxiv.org/html/2405.16544)
- **GLC-SLAM.** NetVLAD global and local keyframe databases detect loops, with an overlap-ratio geometric check. PGO over keyframe poses is solved with Levenberg-Marquardt. Each Gaussian moves with its anchor keyframe (μ′ = T′T⁻¹μ, r′ = R′R⁻¹r), followed by refinement iterations with densification and pruning disabled. — [GLC-SLAM, arXiv 2409.10982](https://arxiv.org/html/2409.10982)
- **2DGS-SLAM (Zhong, Pan, Jin, Popović, Behley, Stachniss, arXiv 2506.00970, 2025).** MASt3R handles loop detection and relocalisation, and PGO follows. Each splat stores its anchor keyframe and moves by that keyframe's increment ΔT_i = T_i^o T_i^{-1} (μ′ = ΔTμ, R′ = ΔR R). Active and inactive maps keep "recently observed" and "historical" structure apart until correction. The paper states: "Since pose drift in long-term camera tracking is inevitable, SLAM systems need to incorporate loop closures." — [2DGS-SLAM, arXiv 2506.00970](https://arxiv.org/html/2506.00970v1)
- **Loopy-SLAM (Liso, Sandström, Yugay, Van Gool, Oswald, 2024).** Point-based neural submaps, with loops found by global place recognition. "Robust pose graph optimization is used to rigidly align the local submaps", and the point-based representation avoids having to store and re-integrate the full input history as grid-based methods must. — [Loopy-SLAM, arXiv 2402.09944](https://arxiv.org/abs/2402.09944)
- **GO-SLAM (ICCV 2023).** "Efficient loop closing and online full bundle adjustment" over the full history, and the implicit surface is updated "on-the-fly to ensure global consistency". The abstract gives no algorithmic detail. — [GO-SLAM, arXiv 2309.02436](https://arxiv.org/abs/2309.02436)
- **GLORIE-SLAM (monocular).** A neural point cloud that adapts to keyframe pose and depth updates "without needing costly backpropagation". A DSPO layer jointly optimises keyframe pose, depth and the scale of the monocular depth, alongside loop closure and online global BA. — [GLORIE-SLAM, arXiv 2403.19549](https://arxiv.org/abs/2403.19549)
- **Robust Gaussian Splatting SLAM by Leveraging Loop Closure (rotating multi-RGB-D rig).** Each Gaussian has an anchor frame and is marked historical or novel. Loops are detected by rendering the two classes at the same viewpoint. A lightweight PGO is followed by a Gaussian update and a photometric plus geometric BA. — [arXiv 2409.20111](https://arxiv.org/abs/2409.20111)
- **Survey (Tosi et al.).**
  - CP-SLAM uses "loop detection and sub-map alignment techniques to mitigate pose drift".
  - MIPS-Fusion detects loops "via covisibility thresholds, which does not allow for the correction of large drifts".
  - NGEL-SLAM uses global BA in loop closing, and PLGSLAM a local-to-global BA.
  - NICE-SLAM "does not incorporate loop closures".
  — [How NeRFs and 3DGS are Reshaping SLAM, arXiv 2402.13255](https://arxiv.org/html/2402.13255v2)

**Methods without loop closure, and how they keep local consistency**
- **MonoGS (CVPR 2024).** No loop closure. It keeps a keyframe window of 8 on TUM (10 on Replica), selects keyframes by covisibility (IoU and overlap coefficient), adds two random past keyframes during mapping against forgetting, and uses an isotropic scale regulariser. Its limitations state: "For larger real-world scenes, the trajectory drift is inevitable." — [MonoGS, arXiv 2312.06741](https://arxiv.org/html/2312.06741)
- **SplaTAM (CVPR 2024).** The first pose is set to identity, there is no loop closure, and drift is not discussed. — [SplaTAM, arXiv 2312.02126](https://arxiv.org/html/2312.02126)
- **CG-SLAM.** An uncertainty-aware 3DGS field; the abstract mentions only tracking and mapping, with no loop closure or global BA. — [CG-SLAM, arXiv 2403.16095](https://arxiv.org/abs/2403.16095)
- **LoopSplat on coupled 3DGS SLAM without loop closure.** These methods "lack strategies for achieving global consistency", which "leads to an accumulation of pose errors and distorted maps". — [LoopSplat](https://arxiv.org/html/2408.10154)

**TUM RGB-D accuracy, ATE RMSE in cm (fr3/office is TUM's freiburg3_long_office_household; [TUM benchmark](https://cvg.cit.tum.de/data/datasets/rgbd-dataset))**

| Method | Input | Loop closure / global optimisation | fr1/desk | fr2/xyz | fr3/office | Source table |
|---|---|---|---|---|---|---|
| ORB-SLAM2 (classical) | RGB-D | ✓ | 1.6 | 0.4 | 1.0 | [LoopSplat](https://arxiv.org/html/2408.10154), [SplaTAM](https://arxiv.org/html/2312.02126) |
| BAD-SLAM (classical) | RGB-D | ✓ | 1.7 | 1.1 | 1.7 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| BundleFusion (classical) | RGB-D | ✓ | 1.6 | 1.1 | 2.2 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| GO-SLAM | RGB-D | ✓ | 1.50 | 0.60 | 1.30 | [LoopSplat](https://arxiv.org/html/2408.10154), [Splat-SLAM S10](https://arxiv.org/html/2405.16544) |
| Photo-SLAM (ORB-SLAM3 tracker, decoupled) | RGB-D | ✓ | 2.60 | 0.35 | 1.00 | [LoopSplat](https://arxiv.org/html/2408.10154), [GLC-SLAM](https://arxiv.org/html/2409.10982) |
| 2DGS-SLAM | RGB-D | ✓ | 1.84 | 1.16 | 1.97 | [2DGS-SLAM T.III](https://arxiv.org/html/2506.00970v1) |
| GLC-SLAM | RGB-D | ✓ | 1.85 | 1.30 | 3.53 | [GLC-SLAM T.II](https://arxiv.org/html/2409.10982) |
| LoopSplat | RGB-D | ✓ | 2.08 | 1.58 | 3.22 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| Loopy-SLAM | RGB-D | ✓ | 3.79 | 1.62 | 3.41 | [LoopSplat](https://arxiv.org/html/2408.10154), [2DGS-SLAM](https://arxiv.org/html/2506.00970v1) |
| MIPS-Fusion | RGB-D | ✓ (covisibility) | 3.0 | 1.4 | 4.6 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| MonoGS | RGB-D | ✗ | 1.50 (own paper); 1.59 in LoopSplat and 2DGS-SLAM tables; 1.4 in Splat-SLAM | 1.44 | 1.49 | [MonoGS T.1](https://arxiv.org/html/2312.06741) |
| ESLAM | RGB-D | ✗ | 2.47 | 1.11 | 2.42 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| Co-SLAM | RGB-D | ✗ (global BA over keyframe rays, per survey) | 2.40 | 1.70 | 2.40 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| Gaussian-SLAM | RGB-D | ✗ | 2.73 | 1.39 | 5.31 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| SplaTAM | RGB-D | ✗ | 3.35 | 1.24 | 5.16 | [SplaTAM](https://arxiv.org/html/2312.02126) |
| Point-SLAM | RGB-D | ✗ | 4.34 | 1.31 | 3.48 | [SplaTAM](https://arxiv.org/html/2312.02126) |
| NICE-SLAM | RGB-D | ✗ | 4.26 | 6.19 | 3.87 | [LoopSplat](https://arxiv.org/html/2408.10154) |
| ORB-SLAM2 | RGB | ✓ | 1.90 | 0.60 | 2.40 | [MonoGS T.1](https://arxiv.org/html/2312.06741) |
| DROID-SLAM | RGB | ✓ | 1.80 | 0.50 | 2.80 | [MonoGS T.1](https://arxiv.org/html/2312.06741) |
| GO-SLAM | RGB | ✓ | 1.6 | 0.6 | 1.5 | [Splat-SLAM S10](https://arxiv.org/html/2405.16544) |
| Photo-SLAM | RGB | ✓ | 1.5 | 1.0 | 1.3 | [Splat-SLAM S10](https://arxiv.org/html/2405.16544) |
| GLORIE-SLAM / Splat-SLAM (identical) | RGB | ✓ | 1.6 | 0.2 | 1.4 | [Splat-SLAM S10](https://arxiv.org/html/2405.16544) |
| MonoGS | RGB | ✗ | 3.78 (own); 3.8 (Splat-SLAM rerun) | 4.60 (own); 5.2 | 3.50 (own); 2.9 | [MonoGS](https://arxiv.org/html/2312.06741), [Splat-SLAM](https://arxiv.org/html/2405.16544) |

- **Longer TUM sequences** (2DGS-SLAM Table III, ATE cm, fr1/desk2 and fr1/room):
  - 2DGS-SLAM 2.76 and 5.98; LoopSplat 3.54 and 6.24; Loopy-SLAM 3.38 and 7.03.
  - MonoGS 7.03 and 8.55; SplaTAM 6.54 and 11.13; ORB-SLAM2 2.2 and 4.7.
  - The authors say they are "on par" on the small sequences and better on room and desk2.
  — [2DGS-SLAM](https://arxiv.org/html/2506.00970v1)
- **Baselines can differ between papers.** ElasticFusion is listed as 2.53 / 1.17 / 2.52 (fr1/desk / fr2/xyz / fr3/office) by LoopSplat and SplaTAM, but as 2.0 / 1.1 / 1.7 by 2DGS-SLAM. — [SplaTAM](https://arxiv.org/html/2312.02126); [2DGS-SLAM](https://arxiv.org/html/2506.00970v1)

**Evaluation protocol in these papers**
- **ATE.** LoopSplat reports ATE RMSE "following Sturm et al." without describing the alignment in the excerpt. — [LoopSplat](https://arxiv.org/html/2408.10154) The survey states that "alignment is required" and that ATE "focuses solely on the translation component". — [Survey](https://arxiv.org/html/2402.13255v2) Splat-SLAM fills in the full trajectory "by first linear interpolation between keyframes" plus an optical-flow refinement before computing ATE. — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **Rendering.** LoopSplat renders the input training views at the estimated poses and warns this "may yield too optimistic results". It evaluates held-out novel views only on ScanNet++. — [LoopSplat](https://arxiv.org/html/2408.10154) GLC-SLAM and 2DGS-SLAM also compare against input training views. — [GLC-SLAM](https://arxiv.org/html/2409.10982); [2DGS-SLAM](https://arxiv.org/html/2506.00970v1) Splat-SLAM evaluates "on the rendered keyframe images against the sensor images", and notes that MonoGS by default neither evaluates on mapped keyframes nor uses exposure compensation. — [Splat-SLAM](https://arxiv.org/html/2405.16544) MonoGS: "on every fifth frame, rendering metrics are computed. We exclude the keyframes (training views)." — [MonoGS](https://arxiv.org/html/2312.06741)

### Inferences
- In SLAM terms, the project's split maps onto "local (tracking, local BA) vs global (loop closure, PGO)". SLAM systems run them in a fixed order, local continuously and global when loops are found, and never measure the two error types separately because neither is injected.
- PGO-based map correction is rigid per submap or per anchor keyframe, and Splat-SLAM's is pose- plus depth-aware. It cannot remove high-frequency per-frame error inside a submap. That is left to the quality of tracking and to final map refinement, which in LoopSplat and Splat-SLAM optimises Gaussians, not poses.
- LoopSplat's online vs offline loop-closure gap (TUM 3.33 vs 12.54 cm) suggests that correcting drift late, after much of the trajectory has been estimated against a drifted map, is far worse than correcting it continuously. The paper's exact definition of "offline" should be checked before relying on this.
- For RGB-D sequences of the fr1/desk and fr3/office size, the best loop-closing neural systems and classical ORB-SLAM2 or BAD-SLAM sit in the same 1 to 3.5 cm ATE range. A classical RGB-D back-end for pose correction is therefore not behind the neural state of the art on these sequences.

### Gaps
- I did not retrieve CG-SLAM's TUM numbers or verify Photo-SLAM's own numbers; the Photo-SLAM numbers above are as quoted by other papers.
- The loop-closure column of the GLC-SLAM table was not machine-readable.
- GO-SLAM, Loopy-SLAM and GLORIE-SLAM were read at abstract level only. Map-deformation details for GLORIE-SLAM are inferred from Splat-SLAM, which reuses its tracking.
- Whether each paper aligns trajectories with SE(3) or Sim(3) for TUM ATE was not verified paper by paper.
- No SLAM paper reports how much ATE comes from high-frequency vs low-frequency error.

## Q3. Mapping from external, imperfect poses: methods that refine given poses during 3DGS / NeRF mapping, continuous-time or spline trajectories that regularise jitter, and drift-aware components

### Takeaway
Papers that start from external poses (ARKit, VIO, a LiDAR-IMU SLAM rig, MASt3R or DUSt3R) refine them in one of several ways:
- per-frame SE(3) deltas (InstantSplat, Look Gauss, TRIPS/ADOP-style camera optimisation);
- shared residual fields (PoRF, 3R-GS);
- rig-structured, bounded, preconditioned updates with epipolar constraints ("coarsely posed" 3DGS);
- continuous-time residuals or splines (Continuous Pose, the event-drone NeRF in TRO 2026, BAD-Gaussians and CRiM-GS within the exposure time, Gaussian-LIC2 and TRGS-SLAM B-splines in SLAM).

Drift-aware components appear mainly where refined poses are fed back into a global pose graph (ReefMapGS) or refined against frozen maps in windows (Reliability-Regulated, CrossFit-GS). Continuous-time representations limit high-frequency pose content by construction. No paper quantifies separately how much jitter is suppressed and how much drift is removed.

### Cited Findings

**Refining given (external) poses**
- ARKit poses:
  - CamP: nine scenes captured with an iPhone 13 Pro through the NeRF Capture app, with ARKit poses. PSNR goes from 21.12 (no camera optimisation) to 25.74 (optimised) and 25.97 (CamP). — [CamP](https://ar5iv.labs.arxiv.org/html/2308.10902)
  - PoRF: ARKit poses on MobileBrick, F1 from 69.18 to 75.67 (GT poses: 75.14). — [PoRF](https://arxiv.org/abs/2310.07449)
- LiDAR-IMU SLAM rig ("coarsely posed" 3DGS):
  - The paper attributes the pose inaccuracy to SLAM sensor noise, LiDAR odometry drift and asynchronous capture, with time offsets "often up to 50 ms".
  - Its only synthetic perturbation is per-pose Gaussian noise (0.3° and 0.6°) on GarageWorld.
  - PSNR on Cafeteria / Office / Laboratory / Town:
    - direct reconstruction with the noisy SLAM poses: 19.23 / 17.49 / 18.35 / 16.12;
    - plain pose optimisation: 26.89 / 23.96 / 26.11 / 20.18;
    - the method: 29.05 / 26.07 / 28.64 / 24.52;
    - CF-3DGS 15.44 and MonoGS 8.27 on Cafeteria; InstantSplat 19.86 on Cafeteria.
  - Pose quality is judged only through novel-view synthesis, because COLMAP outputs "are prone to failures, sometimes catastrophic".
  — [arXiv 2504.09129](https://arxiv.org/html/2504.09129v1)
- VIO:
  - Gaussian Splatting on the Move uses VIO-estimated velocities to model motion blur and rolling shutter, and "camera poses are further optimized in the reconstruction process". — [arXiv 2403.13327](https://arxiv.org/abs/2403.13327)
  - Event-aided drone NeRF (Zou, Cannici, Scaramuzza, IEEE TRO 2026): the initial trajectory comes from UltimateSLAM (event-based VIO). A learned residual ΔT(t), an 8-layer MLP of a frequency-encoded timestamp, gives T_ref(t) = ΔT(t)·T_init(t), refined jointly with the radiance field. The abstract notes that high speed induces "significant drift and noise in pose estimates". — [arXiv 2602.21101](https://arxiv.org/html/2602.21101v2)
- InstantSplat starts from MASt3R poses and refines them with photometric "Gaussian Bundle Adjustment". — [InstantSplat](https://arxiv.org/html/2403.20309)
- TRIPS (Eurographics 2024) is end-to-end differentiable on the ADOP pipeline, and point positions, descriptors "as well as camera parameters are optimized via gradient descent". This is at search-snippet level. — [TRIPS, arXiv 2401.06003](https://arxiv.org/abs/2401.06003)
- RoMo-GS (arXiv 2610.24605, robot mapping) jointly optimises camera poses, velocities and Gaussians, and reportedly finds pose refinement gains marginal. This is at search-snippet level and unverified. — [RoMo-GS](https://arxiv.org/abs/2610.24605)

**Continuous-time and spline trajectory parameterisations**
- Continuous Pose models pose as an MLP of t. The authors state that querying poses at measurement time "protect[s] our approach against error injection due to any form of accumulation", and that "simply integrating IMU information leads to large drift and noise over time". On TUM-RGBD vSLAM (on top of NICE-SLAM, over the paper's own sequence set, with baseline numbers taken from another paper), average ATE is 13.28 (NICE-SLAM), 4.70 (continuous pose) and 2.48 (with intrinsic motion). — [Continuous Pose](https://arxiv.org/html/2311.17119v3)
- BAD-Gaussians interpolates virtual camera poses within the exposure from SE(3) trajectory control knots, linearly or with a cubic B-spline. — [BAD-Gaussians, arXiv 2403.11831](https://arxiv.org/pdf/2403.11831)
- CRiM-GS uses neural ODEs for continuous camera trajectories during exposure, with rigid-body transformations and an adaptive distortion-aware transform for rolling shutter (abstract level). — [CRiM-GS, arXiv 2407.03923](https://arxiv.org/abs/2407.03923)
- Gaussian-LIC2 uses two non-uniform cumulative B-splines for rotation and translation in LiDAR-inertial-camera Gaussian splatting SLAM (snippet level). — [arXiv 2507.04004](https://arxiv.org/pdf/2507.04004)
- TRGS-SLAM uses a B-spline trajectory tightly fused with an IMU to handle blur and rolling shutter in thermal 3DGS SLAM (snippet level). — [arXiv 2603.20443](https://arxiv.org/html/2603.20443)
- Casual3DHDR uses a continuous-time SE(3) trajectory for video, jointly with exposure times (snippet level). — [arXiv 2504.17728](https://arxiv.org/html/2504.17728v3)

**Drift-aware components in mapping pipelines**
- ReefMapGS (arXiv 2604.11992, Apr 2026) interleaves local tracking of new images with 3DGS optimisation. The refined poses are fed back into a pose graph built from acoustic, inertial, pressure and visual data, which is "globally optimized over the whole trajectory", for AUV surveys up to 700 m. This is from the abstract; the factor details were not read. — [ReefMapGS](https://arxiv.org/abs/2604.11992)
- GOFusion (arXiv 2610.25261, Oct 2026) builds Gaussian-occupancy submaps from "pose estimates and local occupancy maps obtained via visual-inertial SLAM" and "enables pose corrections to maintain both geometric and visual consistency" (abstract). — [GOFusion](https://arxiv.org/abs/2610.25261)
- Reliability-Regulated (frozen-map sliding-window refinement) and CrossFit-GS (out-of-fold frozen-map refinement) target cumulative drift in progressive pipelines (see Q1). — [2609.30865](https://arxiv.org/html/2609.30865v1); [2610.28190](https://arxiv.org/html/2610.28190)

### Inferences
- A spline or continuous-time trajectory acts as a low-pass filter. Pose content faster than the knot spacing, or than the network's frequency encoding, cannot be represented, so jitter is averaged out while smooth corrections remain possible. Whether a smooth correction removes drift depends on having absolute constraints such as loop closures, GNSS or other absolute measurements. Relative photometric constraints alone leave smooth drift largely unobservable. None of the cited papers states this trade-off quantitatively.
- The "coarsely posed" paper's log-barrier bounds and rig factorisation are the closest published counterpart to limiting the amplitude of per-frame corrections, so that a jitter correction cannot silently absorb drift or vice versa.
- ReefMapGS (local map-based refinement, then a global pose graph with absolute factors, iterated) is the closest published design to "fix local or jitter errors, then fix drift globally". It does not report a jitter-vs-drift breakdown.

### Gaps
- BAD-Gaussians, CRiM-GS, TRIPS, Gaussian-LIC2, TRGS-SLAM, Casual3DHDR, RoMo-GS and GOFusion were checked only at abstract or snippet level.
- I did not verify USB-NeRF, a rolling-shutter NeRF with a continuous-time spline over the whole sequence.
- I found no paper that maps from motion-capture or robot-odometry poses with deliberately degraded (jitter and/or drift) inputs and evaluates against held-out reference poses.

## Q4. Evaluation protocols: rendering at reference poses without alignment, after rigid alignment, or after test-time pose optimisation, and what this means for comparing jitter and drift correction

### Takeaway
Three protocols dominate.
1. **Test-time pose optimisation (pose-refinement and pose-free NVS papers).** The scene is frozen and each test view's pose is optimised photometrically, explicitly "to factor out the pose error". Pose accuracy is reported separately after Procrustes or Umeyama Sim(3) alignment. Users include BARF, SPARF, L2G-NeRF, CamP, NoPe-NeRF, CF-3DGS, InstantSplat, 3R-GS, Look Gauss, the coarsely-posed 3DGS paper and the event-drone NeRF.
2. **Training views or keyframes rendered at the system's own estimated poses (neural SLAM).** LoopSplat itself calls this "too optimistic".
3. **Held-out views at ground-truth poses expressed in the map frame by first-frame anchoring.** SplaTAM does this on ScanNet++.

Rendering held-out views at reference poses with no alignment and no test-time optimisation, as the project does, is rare. Continuous Pose disables test-time optimisation but still uses Procrustes alignment for its pose metrics. A 2026 preprint argues that test-time pose optimisation is ill-posed and can lead to "inaccurate conclusions".

### Cited Findings
- BARF runs test-time photometric optimisation on synthetic test views to "factor out the pose error". On LLFF, test views are moved into the learned frame by the Procrustes transform, and the paper notes there is no systematic way to pick corresponding held-out views otherwise. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- NoPe-NeRF's appendix compares protocols: BARF (identity init + test-time optimisation), NeRFmm (Sim(3) + optimisation), SC-NeRF (Sim(3) alignment, no optimisation), and NoPe-NeRF's own "Neighbour + opt", initialised from adjacent training poses. Pose metrics use "Sim(3) with 7 degrees of freedom". — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- CF-3DGS freezes the 3DGS and initialises each test pose from the closest learned training pose before optimising it, applying the same procedure to baselines. — [CF-3DGS](https://arxiv.org/html/2312.07504)
- CamP uses test-time optimisation (Adam, learning rate 0.001, 100 steps) and omits BARF's Procrustes step because it uses only camera positions and breaks when focal length changes. — [CamP](https://ar5iv.labs.arxiv.org/html/2308.10902)
- Test-time optimisation in other papers:
  - SPARF: test views are moved into the optimised frame, then test-time optimised. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
  - L2G-NeRF follows BARF and iNeRF. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)
  - InstantSplat runs 500 iterations. — [InstantSplat](https://arxiv.org/html/2403.20309)
  - 3R-GS: "we perform test-time rendering optimization to obtain optimal test poses". — [3R-GS](https://arxiv.org/html/2504.04294v1)
  - Look Gauss uses up to 200 steps. — [Look Gauss](https://arxiv.org/html/2410.08743v1)
  - The 2607.03209 paper uses 100 iterations, but it is unclear whether its reported PSNR uses them. — [2607.03209](https://arxiv.org/html/2607.03209)
- The coarsely-posed 3DGS paper freezes 3DGS at test time and refines poses and exposure, following InstantSplat. Rendering is evaluated at the refined poses, not at GT poses. — [arXiv 2504.09129](https://arxiv.org/html/2504.09129v1)
- The event-drone NeRF first aligns GT poses to the learned trajectory with Procrustes on training views, then registers test poses photometrically (the BAD-NeRF protocol). — [arXiv 2602.21101](https://arxiv.org/html/2602.21101v2)
- Continuous Pose: "we disable the test-time photometric optimization for better comparison of camera pose registration performance". — [Continuous Pose](https://arxiv.org/html/2311.17119v3)
- Reliability-Regulated and CrossFit-GS hold out every 8th frame but do not say how test-view poses are obtained. Both use Sim(3) Umeyama only for trajectory metrics. — [2609.30865](https://arxiv.org/html/2609.30865v1); [2610.28190](https://arxiv.org/html/2610.28190)
- SplaTAM sets the first pose to identity. For ScanNet++ novel views from "a second capture loop", it uses "the ground-truth pose of the novel view to align it with the origin of the SLAM map". No test-time optimisation is mentioned. — [SplaTAM](https://arxiv.org/html/2312.02126)
- LoopSplat compares renders with training views and calls this possibly "too optimistic". Its held-out novel-view results on ScanNet++ come after 10K global refinement iterations. — [LoopSplat](https://arxiv.org/html/2408.10154) MonoGS excludes keyframes but evaluates frames of the input sequence. — [MonoGS](https://arxiv.org/html/2312.06741)
- Aligning Misaligned Benchmarks for Single-View NVS (Tseng et al., Oct 2026, preprint) critiques test-time optimisation:
  - It is "ill-posed due to the complexity of the optimization landscape of camera poses vs render accuracy", so methods are "evaluated at an arbitrary local optimum".
  - It "can leave residual misalignment ... leading to large quantitative error".
  - Their proposed protocol initialises with RANSAC-PnP, then refines and masks to co-visible regions. Under it, Flash3D on RealEstate10K goes from 14.52 to 22.04 dB PSNR, and its average over all datasets from 13.17 to 18.21.
  — [arXiv 2610.38349](https://arxiv.org/html/2610.38349v1)

### Inferences
- **Test-time optimisation hides most drift.** Each test view's rigid misregistration, which is what drift causes locally, is optimised away. Only the map's internal inconsistency survives into PSNR: ghosting or blur from jitter, and seams where drifted passes overlap. Drift correction therefore earns little PSNR credit under this protocol, while jitter correction still does.
- **Reference poses with no alignment penalise drift directly.** Any misregistration of a held-out view relative to the reference costs PSNR, and so does a global gauge offset of the whole camera set (the "entire camera set may be shifted or rotated" mode named in 3R-GS and 2607.03209). Rankings of jitter vs drift corrections can therefore flip between protocols. Published PSNR gains from pose-refinement papers do not transfer to a no-alignment protocol.
- **Rigid (Sim(3) or SE(3)) alignment sits in between.** It removes the global offset but not trajectory-varying drift, so it partially hides drift.
- **First-frame anchoring is the closest published practice to the project's protocol.** SplaTAM's ScanNet++ held-out evaluation expresses ground truth in the SLAM origin without best-fit alignment, so accumulated drift shows up in the held-out renders.
- **Exposure handling at evaluation time also differs.** It is refined at test time in the coarsely-posed paper, and missing from MonoGS's default evaluation per Splat-SLAM. This is a further confounder when comparing numbers across papers.

### Gaps
- I found no study that evaluates the same maps under all three protocols (no alignment, rigid alignment, test-time optimisation) with injected jitter vs drift.
- Whether SplaTAM applies any test-time refinement on ScanNet++ is not stated in the text read.

## Q5. Are there explicit experiments with combined jitter and drift in the neural mapping literature, and what did they find?

### Takeaway
I found no NeRF, 3DGS or neural-SLAM paper from 2021 to 2026 that injects per-frame jitter and path-growing drift together, reports separate metrics for each, or shows a method correcting each alone and both together. The evidence falls into four groups:
1. **Single-type injections.** Jitter-like i.i.d. noise (BARF, SPARF, L2G-NeRF, CamP, Look Gauss, coarsely-posed GarageWorld), drift-like temporally correlated noise (Continuous Pose), and distance-proportional drift (event-drone TRO 2026).
2. **Real inputs that mix both error types unseparated.** ARKit, VIO, a LiDAR-IMU rig, MASt3R.
3. **Systems that structurally handle both without isolating them.** Local tracking or BA plus loop closure or PGO in neural SLAM; ReefMapGS; frozen-map window or out-of-fold refinement.
4. **Jitter-only smoothness priors.** SmallGS.

### Cited Findings
- **Event-drone NeRF (drift only).**
  - Drift is injected by "first selecting six uniformly spaced points along each trajectory and sampling at each point a random 6 DoF perturbation", then they "linearly interpolate the sampled perturbations to all intermediate poses".
  - Four levels: 2 cm / 0.2°, 4 cm / 0.4°, 8 cm / 0.8° and 12 cm / 1.2° of accumulated error per metre.
  - No separate per-frame jitter is injected.
  - ATE at level 1: 14.86 cm input, 4.45 cm after frame-only refinement, 0.45 cm with events. At level 4: 67.69, 18.22 and 7.47 cm.
  - PSNR with events is 29.88 / 29.78 / 29.05 / 26.49 dB across levels 1 to 4, against Ev-DeblurNeRF's 14.82 / 13.08 / 11.64 / 11.35.
  — [arXiv 2602.21101](https://arxiv.org/html/2602.21101v2)
- **Continuous Pose (drift-like correlated noise only).** The perturbation is designed to mimic how error "increases with time due to drift and error accumulation". There is no added i.i.d. jitter, and drift is not measured separately from overall accuracy. — [Continuous Pose](https://arxiv.org/html/2311.17119v3)
- **Reliability-Regulated.** It names both "error compounding" and "motion jitter" but reports only aggregate ATE and RPE. — [2609.30865](https://arxiv.org/html/2609.30865v1) CrossFit-GS also does not separate frame-level jitter from cumulative drift. — [2610.28190](https://arxiv.org/html/2610.28190)
- **Look Gauss** chains relative poses to initialise video trajectories but does not analyse the resulting drift. — [Look Gauss](https://arxiv.org/html/2410.08743v1)
- **Coarsely-posed 3DGS.** The real SLAM-rig poses mix sensor noise, LiDAR odometry drift and time offsets up to 50 ms, but the only controlled perturbation is per-pose Gaussian noise (0.3° / 0.6°). At 0.3°, PSNR is 25.12 for the method vs 23.17 for 3DGS without refinement; the clean 3DGS reference is 25.43. — [arXiv 2504.09129](https://arxiv.org/html/2504.09129v1)
- **SmallGS** targets jitter only with a second-difference penalty ("remove jittering artifacts"). — [SmallGS](https://arxiv.org/html/2504.17810)
- **ReefMapGS** combines local refinement with global PGO on real AUV data and gives no jitter/drift breakdown in its abstract. — [ReefMapGS](https://arxiv.org/abs/2604.11992)
- **Other single-type or robustness studies, seen only at snippet level:**
  - "Implicit Object Mapping With Noisy Data" adds pose noise in NeRF training and reportedly tolerates about 2 cm translation noise without clear quality loss. — [arXiv 2204.10516](https://arxiv.org/abs/2204.10516v1)
  - EF-3DGS perturbs COLMAP poses with parameterised Gaussian noise. — [arXiv 2410.15392](https://arxiv.org/pdf/2410.15392)
  - A SLAM robustness benchmark perturbs sensor poses and motion and reports that NeRF- and GS-based SLAM lose accuracy or tracking. — [From Perfect to Noisy World Simulation](https://www.researchgate.net/publication/381669146_From_Perfect_to_Noisy_World_Simulation_Customizable_Embodied_Multi-modal_Perturbations_for_SLAM_Robustness_Benchmarking)

### Inferences
- Testing jitter alone, drift alone and the combination on the same sequences, with a no-alignment held-out protocol, appears to be a gap in this literature. A negative result for the combined case (the jitter-correction residual is mis-read as drift) is not contradicted by any published experiment.
- The literature's tools that touch the combined case are:
  - SLAM-style sequencing: local estimation first, then loop-closure PGO with absolute constraints.
  - Two-band parameterisation: a smooth or continuous-time global term (Continuous Pose, event-drone residual MLP, shared-MLP refiners) plus bounded per-frame terms (the coarsely-posed log-barrier).
  - Validation-gated acceptance of corrections on held-out pixels (CrossFit-GS).
  
  None has been validated on injected jitter plus drift, so any such use in the project is exploratory.
- Drift-injection protocols in the literature use sparse random 6-DoF perturbations interpolated along the trajectory, with magnitudes scaled per metre (event-drone) or SLERP-interpolated perturbed keyframes (Continuous Pose). Jitter is i.i.d. per frame (BARF's N(0, 0.15 I) in se(3) is the de-facto standard). A combined protocol would be their sum, but I found no paper that uses it.

### Gaps
- No combined jitter plus drift experiment was found despite targeted searches (NeRF and 3DGS pose-noise robustness, SLAM-pose perturbation, robot-odometry mapping). It cannot be ruled out that such an experiment exists in a supplementary section or a non-indexed workshop paper.
- Snippet-level items (2204.10516, EF-3DGS, the SLAM perturbation benchmark) were not opened, so their perturbation types (jitter vs drift) are unverified.
