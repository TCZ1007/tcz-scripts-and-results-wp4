# C — Global optimisation after loop closure in RGB-D / Gaussian-splatting SLAM, and offline alternatives with pose priors

Notes compiled 2026-12-20. Conventions used below:

- **ATE** = absolute trajectory error RMSE in cm unless stated. Published TUM ATE is computed *after* rigid alignment of the estimate to ground truth (BAD SLAM states "SE(3) ATE RMSE"; monocular systems use Sim(3)). It therefore never measures absolute placement in a given frame, which is what this project's strict protocol measures.
- **Status tags**: [PR] = peer-reviewed venue, [pre] = arXiv preprint / blog. Venues marked with † are from my background knowledge and were not re-verified on the fetched page.
- Several numbers were read from `pdftotext` extractions of the original PDFs (ORB-SLAM2, BundleFusion, DVO-SLAM, ElasticFusion, BAD SLAM, RTAB-Map, Photo-SLAM, MonoGS, DROID-SLAM, SplaTAM, nerfstudio, Choi 2015). Where the layout was garbled I say so.
- One source I fetched by mistake (arXiv 2311.09525, not Loopy-SLAM) is not used.

---

## 1. Classic RGB-D systems: what loop closure changes, and ATE on fr1/desk and fr3/long_office_household

### Takeaway
On these two sequences every complete classic system lands between 1.0 and 3.5 cm ATE, and the gain attributable to loop closure / global optimisation is small (roughly 0.2–1.2 cm) because both are short, single-room trajectories; the big gains appear on long sequences (fr1/room, fr1 average 19 cm → 7 cm in DVO-SLAM). Bundle adjustment after the pose graph (ORB-SLAM2) is what separates 1.0–1.6 cm from the 1.7–2.9 cm of pose-graph-only systems.

### Cited Findings

**What each system does after a loop is found**

- **ORB-SLAM2** [PR, IEEE T-RO 2017†]: loop closing is two steps, detection/validation and then correction by optimising a pose graph (the essential graph). For stereo/RGB-D "the stereo/depth information makes scale observable", so validation and pose-graph optimisation use rigid-body transforms instead of similarities. A full BA over all keyframes and points then runs in a separate thread, with the origin keyframe fixed to remove gauge freedom. Keyframes and points created while full BA was running are corrected by propagating the correction of updated keyframes through the spanning tree; non-updated points move with their reference keyframe. — [ORB-SLAM2](https://arxiv.org/abs/1610.06475)
- ORB-SLAM2 timing on fr3/office (CPU only, single loop of 225 keyframes): loop fusion ≈ 298 ms, essential-graph optimisation ≈ 282 ms, full BA ≈ 1.64 s. These are read from a layout-garbled extraction of Table IV, so treat them as approximate. The paper notes "these sequences contain one single loop" and that the system runs in real time on standard CPUs without a GPU. — [ORB-SLAM2](https://arxiv.org/abs/1610.06475)
- ORB-SLAM2 reports that freiburg2 depth maps "have a 4% scale bias, probably coming from miscalibration", which the authors compensated in their runs. — [ORB-SLAM2](https://arxiv.org/abs/1610.06475)
- **BundleFusion** [PR, ACM TOG 2017†]: no explicit loop detector. Every frame's SIFT keypoints are matched against all previous frames and the whole trajectory is re-optimised continuously, so loop closure is "handled implicitly and continuously". Optimisation is hierarchical: chunks of 11 consecutive frames (1 frame overlap) are aligned locally, then chunk keyframes are aligned globally, each with sparse SIFT terms plus dense photometric/geometric terms. Matches are filtered (reprojection error > 0.075 m invalidates; condition-number check on the Kabsch fit; dense verification). When a pose changes, the frame is de-integrated from the TSDF at the old pose and re-integrated at the new one. Runs at 30 Hz on two GPUs (GTX Titan X + Titan Black). — [BundleFusion](https://arxiv.org/abs/1604.01093)
- **ElasticFusion** [PR, RSS 2015]: no pose graph. The surfel map is deformed non-rigidly with a sparse deformation graph. Local loop closures register the active model portion to the inactive portion every frame; global loop closures come from a randomised fern database and bootstrap the same deformation. A global closure is rejected if the constraint cost is too small or the deformation cost after optimisation is too large. — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf)
- **BAD SLAM** [PR, CVPR 2019]: every 10th frame is a keyframe. Loops are found with bag-of-words on binary features, the relative pose is refined by direct alignment and checked for consistency against neighbouring keyframes, then "a pose graph optimization step" gives an initial correction, "followed by applying our BA strategy" (alternating direct RGB-D BA over surfels, keyframe poses, and optionally intrinsics and a depth-deformation model). The authors warn that direct BA has a small convergence region, so a pose-graph step could in principle push keyframes out of it. Hardware: i7-6700K + GTX 1080. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- BAD SLAM offline variant: never skipping BA iterations and running 25 extra BA iterations after playback "performs slightly better than the real-time settings". — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **DVO-SLAM** [PR, IROS 2013]: keyframe pose graph optimised with g2o. Loop candidates are searched metrically in a sphere around the keyframe position and validated with an entropy-ratio test at coarse then fine resolution. Edges are weighted by their covariance, so the correction is distributed over the loop. CPU only (i7-2600): ≈ 32 ms per frame tracking, ≈ 135 ms per map update. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- **RTAB-Map** [PR, J. Field Robotics 2019†; arXiv copy]: integrates TORO, g2o and GTSAM; GTSAM is the default. A new loop is rejected if, after optimisation, any link's transform changed by more than `RGBD/OptimizeMaxError` (default 1) times its translational variance, "keeping the optimized graph as if no loop closure happened". Global maps are re-assembled from per-node local maps after each optimisation. — [RTAB-Map](https://arxiv.org/abs/2403.06341)
- **Choi, Zhou, Koltun "Robust reconstruction of indoor scenes"** [PR, CVPR 2015] (the basis of Open3D's pipeline): fragments are registered pairwise geometrically, and a pose graph is optimised jointly with a line process on loop edges. Loop closures with l < 0.25 are pruned and the graph is re-optimised. On augmented ICL-NUIM this raised loop-closure precision "from below 20% to 97.7%" with recall falling by only 1.4%. — [Choi et al. 2015](https://openaccess.thecvf.com/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)
- **Open3D reconstruction system** (documentation): fragments are built from RGB-D odometry plus keyframe loop edges inside the fragment (ORB + 5-point RANSAC initialisation for non-adjacent frames). Fragment pairs are registered with FPFH + RANSAC or FGR (loop case) or ICP from the odometry (adjacent case). Odometry edges are `uncertain=False`, loop edges `uncertain=True`, and Levenberg–Marquardt global optimisation with line-process weights prunes false loop edges before a second optimisation. The sample log shows the optimisation itself taking about 0.003 s. — [Open3D register fragments](https://www.open3d.org/docs/release/tutorial/reconstruction_system/register_fragments.html); [Open3D make fragments](https://www.open3d.org/docs/release/tutorial/reconstruction_system/make_fragments.html)

**ATE table (cm), as reported by each original paper unless noted**

| System | LC / global opt. | fr1/desk | fr3/office | fr2/xyz | Source |
|---|---|---|---|---|---|
| ORB-SLAM2 (RGB-D) | pose graph + full BA | 1.6 | 1.0 | 0.4 | [ORB-SLAM2](https://arxiv.org/abs/1610.06475) |
| BundleFusion, full | global sparse + dense | 1.6 | 2.2 | 1.1 | [BundleFusion](https://arxiv.org/abs/1604.01093) |
| BundleFusion, sparse only (s) | global sparse | 1.9 | 2.9 | 1.4 | same |
| BundleFusion, sparse + local dense (sd) | global sparse | 1.7 | 2.8 | 1.4 | same |
| BAD SLAM, default | PGO + direct BA | 1.7 | 1.7 | 1.1 | [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| BAD SLAM, fixed intrinsics / no depth deformation | PGO + direct BA | 3.6 | 2.5 | 1.2 | same |
| ElasticFusion, full | deformation graph | 2.0 | 1.7 | 1.1 | [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf) |
| ElasticFusion, frame-to-model only | none | 2.2 | 2.5 | 1.4 | same |
| DVO-SLAM | keyframe pose graph | 2.1 | 3.5 | – | [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) |
| Kintinuous | pose graph + deformation | 3.7 | 3.0 | 2.9 | as cited in [ORB-SLAM2](https://arxiv.org/abs/1610.06475) |
| RGB-D SLAM | pose graph | 2.3 | 3.2 | 0.8 | as cited in [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf) |
| VoxelHashing | none | 2.3 | 2.3 | 2.2 | as cited in [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| Redwood (Choi 2015, geometry only, offline) | line-process PGO | 2.7 | 3.0 | 9.1 | as run in [BundleFusion](https://arxiv.org/abs/1604.01093) |
| RTAB-Map, F2M odometry | pose graph | 2.9 | 2.1 | 0.5 | [RTAB-Map](https://arxiv.org/abs/2403.06341) |
| RTAB-Map, F2F odometry | pose graph | 7.2 | 2.6 | 0.5 | same |
| RTAB-Map with ORB-SLAM2 odometry (its own loop closing disabled) | pose graph, no global BA | 1.9 | 1.7 | 0.4 | same |

- The "LC / global opt." entries for Kintinuous, RGB-D SLAM and VoxelHashing are from my background knowledge, not from the cited tables.
- The BundleFusion TUM table was layout-shifted in extraction; I matched rows by the unambiguous "Ours" rows and by the same values appearing in the BAD SLAM and RTAB-Map tables. — [BundleFusion](https://arxiv.org/abs/1604.01093); [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- RTAB-Map's TUM numbers are "presented with the map scaled to minimize the error against the ground truth", because depth values in some TUM sequences "can be slightly off, causing also a scale problem". — [RTAB-Map](https://arxiv.org/abs/2403.06341)

**With / without loop closure or global optimisation**

- DVO-SLAM: average ATE over fr1 sequences (excluding fr1/floor) is 0.19 m for frame-to-frame tracking and 0.07 m for frame-to-keyframe tracking with pose-graph optimisation. In relative (drift) terms keyframes alone give 16 % and pose-graph optimisation 20 %; the authors say "the main benefit of pose graph optimization lies in the correction of the long term drift". — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- DVO-SLAM also reports that high drift on fr1/floor and fr1/plant (validation) "stem from incorrect loop closures". — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- ElasticFusion: of fr1/desk, fr2/xyz, fr3/office, fr3/nst, "Only on fr3/nst does a global loop closure occur"; there, local loops alone give 2.2 cm, global loops alone 2.3 cm, both 1.6 cm, none 2.7 cm. The fr1/desk and fr3/office gains (2.2 → 2.0, 2.5 → 1.7) come from local model-to-model closures only. — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf)
- RTAB-Map explains its gap to the original ORB-SLAM2 (1.9 vs 1.6 on fr1/desk, 1.7 vs 1.0 on fr3/office): in ORB-SLAM2 "a global bundle adjustment is done after a loop closure", which gives "better optimization than only optimizing the links between the graph's nodes". — [RTAB-Map](https://arxiv.org/abs/2403.06341)
- BAD SLAM on TUM: "the feature-based ORB-SLAM2 outperforms all direct methods", attributed to rolling shutter, asynchronous RGB and depth, and depth distortion of the Kinect. Optimising intrinsics and depth deformation "strongly improves our results on these datasets" (3.6 → 1.7 cm on fr1/desk). — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- Redwood/Choi is offline and slow at scale: 2.3–13.2 hours per sequence on BundleFusion's 3.5k–8.5k-frame scans, and it fails on fr3/nst (192.9 cm) because a textured flat wall cannot be registered geometrically. — [BundleFusion](https://arxiv.org/abs/1604.01093)

**Numbers that differ between papers for the same system**

- ElasticFusion: 2.0 / 1.7 / 1.1 (fr1/desk, fr3/office, fr2/xyz) in the original paper vs 2.53 / 2.52 / 1.17 in the Loopy-SLAM, LoopSplat and RTG-SLAM tables. — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf); [LoopSplat](https://arxiv.org/abs/2408.10154); [RTG-SLAM](https://arxiv.org/abs/2404.19706)
- DVO-SLAM fr1/room: 5.3 in the original vs 4.3 in ORB-SLAM2's table. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf); [ORB-SLAM2](https://arxiv.org/abs/1610.06475)
- ORB-SLAM3 RGB-D re-runs: 1.7 / 1.7 / 0.4 (fr1/desk, fr3/office, fr2/xyz) in Photo-SLAM and GS-ICP SLAM tables, i.e. worse on fr3/office than ORB-SLAM2's published 1.0. — [Photo-SLAM](https://arxiv.org/abs/2311.16728); [GS-ICP SLAM](https://arxiv.org/abs/2403.12550)

### Inferences
- (Inference) The project's "Robust" result of 1.8–2.4 cm on zero-mean noise is already inside the published band for complete SLAM systems on these two sequences (1.0–3.5 cm, after alignment). A loop-closure stage cannot be expected to buy more than about 1 cm of *shape* accuracy here; its value is in removing accumulated drift.
- (Inference) The published evidence that depth gives metric scale to the pose graph (ORB-SLAM2 using SE(3) rather than Sim(3)) means a depth-based relative-pose graph should be able to observe a 1.15–1.62 % scale drift in the input poses, provided the weak prior to the input poses does not dominate. The caveat is that Kinect depth itself carries scale/distortion bias (4 % reported for freiburg2; depth deformation mattering in BAD SLAM).
- (Inference) CPU cost is not the obstacle: ORB-SLAM2's full BA over a 225-keyframe loop takes under 2 s on a CPU, DVO-SLAM's map update 135 ms, and the Open3D line-process optimisation milliseconds. With ~200 frames, loop-edge estimation (feature matching + RANSAC) will dominate.
- (Inference) False loop edges are a real risk even at this scale (DVO-SLAM's fr1/floor failure). The three published safeguards are a line process with pruning (Choi/Open3D), reject-if-graph-error-grows (RTAB-Map), and geometric consistency against neighbouring keyframes (BAD SLAM).

### Gaps
- No paper found reports fr1/desk or fr3/office ATE for ORB-SLAM2 or BundleFusion with loop closing switched off; only ElasticFusion, DVO-SLAM (fr1 average) and RTAB-Map (indirectly) give such ablations.
- Choi et al. 2015 report running times only in supplementary material, which I did not retrieve; their paper has no TUM numbers of its own (the Redwood TUM numbers come from BundleFusion's re-run).
- I did not verify the TUM dataset's per-camera depth scale factors for freiburg1 and freiburg3.

---

## 2. Gaussian-splatting and neural SLAM with loop closure or global BA

### Takeaway
Loop detection is by NetVLAD (LoopSplat, GLC-SLAM, LightSplat), bag-of-words (Loopy-SLAM, Photo-SLAM/D4GS via ORB-SLAM3) or optical-flow proximity (GO-SLAM, GLORIE-SLAM, Splat-SLAM, HI-SLAM2); the map is corrected either by rigidly moving submaps or by re-anchoring each Gaussian to the keyframe that created it, followed by a short re-optimisation. On fr1/desk and fr3/office the coupled 3DGS systems with loop closure (2.0–3.8 cm and 3.2–3.5 cm) are still no better than ORB-SLAM2 (1.6 / 1.0), and published loop ablations show large ATE gains on long sequences but modest PSNR gains.

### Cited Findings

**Mechanisms**

| System | Status | Loop detection | Loop edge | Global optimisation | Map correction |
|---|---|---|---|---|---|
| Loopy-SLAM | [PR, CVPR 2024†] | DBoW3 on global keyframes, dynamic score threshold | FPFH + RANSAC global registration, then ICP, on TSDF-fused submap points (≈ 12 s per registration on a laptop CPU) | Levenberg–Marquardt pose graph with line process (Choi et al.), two stages, prune l < 0.1 on TUM | Rigid correction of submap point clouds and frame poses; no re-integration; feature refinement at end |
| LoopSplat | [PR, 3DV 2025†] | NetVLAD, submap self- vs cross-similarity, overlap ratio > 0.2 | 3DGS registration: localise top-2 keyframes of one submap in the other by rendering loss, weighted rotation averaging (1.36 s per edge on GPU) | Per-submap pose corrections, robust line-process PGO after each loop | Rigid: μ ← Rμ + t, Σ ← RΣRᵀ per submap; SH omitted |
| GO-SLAM | [PR, ICCV 2023†] | Mean rigid-flow co-visibility; three consecutive low-flow candidates | DROID-style dense correspondence edges | Loop BA on local window + full BA over all keyframes in a back-end thread | Retrain hash-grid on keyframes with largest pose change |
| GLORIE-SLAM | [pre, 2024] | Mean optical flow < 25 and time gap > 20 | DROID-style | Online global BA every 20 keyframes | Re-anchor neural points by updated pose and depth |
| Splat-SLAM | [PR, CVPR 2025 workshop] | Same flow criterion | DROID-style | Global BA every 20 keyframes and at end | Each Gaussian tied to its creating keyframe; moved by pose change and proxy-depth change; rigid only if no depth |
| Photo-SLAM | [PR, CVPR 2024†] | ORB-SLAM3 | ORB-SLAM3 | ORB-SLAM3 | "correct local keyframes and hyper primitives by similarity transformation" |
| GLC-SLAM | [pre, 2024] | NetVLAD, global (per submap) and local (fixed 0.8), overlap check | Relative pose between loop nodes | Keyframe pose graph, Levenberg–Marquardt | Keyframe-anchored: Gaussian moved by T′T⁻¹, then refinement without densification |
| Zhu et al. "Robust GS SLAM by leveraging loop closure" | [pre, 2024] | Gaussian timestamps: ratio of "history" to "novel" Gaussians in view > 0.8, SSIM check | Rendering history Gaussians into current frame | Light pose graph + binned BA | μ* = T_opt · T_orig⁻¹ · μ; covariances not updated |
| HI-SLAM2 | [pre; v3 Feb 2026] | Flow distance, orientation difference, index gap | Reprojection edges | Online Sim(3) pose-graph BA; offline full BA; then joint pose + Gaussian refinement | Keyframe-anchored update incl. Sim(3) scale |
| LightSplat | [pre, Sep 2026] | NetVLAD cross- vs self-similarity | LightGlue + PnP, then render residual check, fall back to rotation averaging (≈ 0.5 s) | Per-submap drift corrections | Rigid per submap; SH not re-optimised |
| D4GS (monocular) | [pre, Oct–Nov 2026] | ORB-SLAM3 bag-of-words | ORB-SLAM3 | ORB-SLAM3 global BA in background | Rigid transform of each keyframe's Gaussians |
| gtsam-splatfactors | [pre, blog, Aug 2026] | DINOv2 appearance matching | PnP with depth, `BetweenFactorPose3` with Cauchy kernel | iSAM2 | Alternating: graph updates poses, then Gaussians refined |

Sources: [Loopy-SLAM](https://arxiv.org/abs/2402.09944); [LoopSplat](https://arxiv.org/abs/2408.10154); [GO-SLAM](https://arxiv.org/abs/2309.02436); [GLORIE-SLAM](https://arxiv.org/abs/2403.19549); [Splat-SLAM](https://arxiv.org/abs/2405.16544); [Photo-SLAM](https://arxiv.org/abs/2311.16728); [GLC-SLAM](https://arxiv.org/abs/2409.10982); [Zhu et al.](https://arxiv.org/abs/2409.20111); [HI-SLAM2](https://arxiv.org/abs/2411.17982); [LightSplat](https://arxiv.org/abs/2609.07274); [D4GS](https://arxiv.org/abs/2610.36853); [GTSAM blog](https://gtsam.org/2026/08/04/gaussian-splatting-slam.html)

- MonoGS, SplaTAM, Gaussian-SLAM, GS-ICP SLAM, RTG-SLAM and CG-SLAM have no loop closure. MonoGS says its baselines "do not perform loop closure"; Gaussian-SLAM lists loop closure and BA as future work because drift is inevitable in frame-to-model tracking; CG-SLAM uses a sliding-window BA to "ease" cumulative error; RTG-SLAM has an ORB-SLAM2-like landmark back end but does not mention loop closure. — [MonoGS](https://arxiv.org/abs/2312.06741); [Gaussian-SLAM](https://arxiv.org/abs/2312.10070); [CG-SLAM](https://arxiv.org/abs/2403.16095); [RTG-SLAM](https://arxiv.org/abs/2404.19706); [GS-ICP SLAM](https://arxiv.org/abs/2403.12550)

**TUM ATE (cm), RGB-D input unless marked mono, each from the system's own paper**

| System | LC | fr1/desk | fr3/office | fr2/xyz | Source |
|---|---|---|---|---|---|
| GO-SLAM (RGB-D) | yes | 1.5 | 1.3 | 0.6 | [GO-SLAM](https://arxiv.org/abs/2309.02436) |
| Photo-SLAM (RGB-D, ORB-SLAM3 tracking) | yes | 2.60 | 1.00 | 0.35 | [Photo-SLAM](https://arxiv.org/abs/2311.16728) (garbled table; matches the citation in [LoopSplat](https://arxiv.org/abs/2408.10154)) |
| Loopy-SLAM | yes | 3.79 | 3.41 | 1.62 | [Loopy-SLAM](https://arxiv.org/abs/2402.09944) |
| LoopSplat | yes | 2.08 | 3.22 | 1.58 | [LoopSplat](https://arxiv.org/abs/2408.10154) |
| GLC-SLAM | yes | 1.85 | 3.53 | 1.30 | [GLC-SLAM](https://arxiv.org/abs/2409.10982) |
| LightSplat | yes | 2.02 | 3.54 | 1.91 | [LightSplat](https://arxiv.org/abs/2609.07274) |
| Splat-SLAM / GLORIE-SLAM (mono) | yes | 1.6 | 1.4 | 0.2 | [Splat-SLAM](https://arxiv.org/abs/2405.16544) |
| MonoGS (RGB-D) | no | 1.50 | 1.49 | 1.44 | [MonoGS](https://arxiv.org/abs/2312.06741) |
| RTG-SLAM | no (ORB back end) | 1.66 | 1.13 | 0.38 | [RTG-SLAM](https://arxiv.org/abs/2404.19706) |
| CG-SLAM | no | 2.43 | 2.45 | 1.20 | [CG-SLAM](https://arxiv.org/abs/2403.16095) |
| GS-ICP SLAM | no | 2.7 | 2.7 | 1.8 | [GS-ICP SLAM](https://arxiv.org/abs/2403.12550) |
| Gaussian-SLAM | no | 2.6 | 4.6 | 1.3 | [Gaussian-SLAM](https://arxiv.org/abs/2312.10070) |
| SplaTAM | no | 3.35 | 5.16 | 1.24 | as cited in [LoopSplat](https://arxiv.org/abs/2408.10154) |
| Point-SLAM | no | 4.34 | 3.48 | 1.31 | as cited in [Loopy-SLAM](https://arxiv.org/abs/2402.09944) |

Disagreements for the same system: LoopSplat fr1/desk 2.08 (own) vs 2.26 (LightSplat's table); Photo-SLAM fr1/desk 2.60 (own, RGB-D) vs 1.90 (LightSplat's table); MonoGS RGB-D fr1/desk 1.50 (own) vs 1.59 (LoopSplat) vs 1.4 (Splat-SLAM); MonoGS mono 3.78 / 4.60 / 3.50 (own) vs 4.2 / 4.8 / 4.4 (GLORIE-SLAM) vs 3.8 / 5.2 / 2.9 (Splat-SLAM); Gaussian-SLAM 2.6 / 4.6 (own) vs 2.73 / 5.31 (LoopSplat); GS-ICP 2.7 / 2.7 (own) vs 2.84 / 2.49 (LightSplat); NICE-SLAM fr1/desk 2.7 (GO-SLAM's table) vs 4.26 (Loopy-SLAM's table). — sources as in the table plus [GLORIE-SLAM](https://arxiv.org/abs/2403.19549)

**Loop-module ablations (ATE; cm unless stated)**

| System | Data | Without | With | Rendering effect | Source |
|---|---|---|---|---|---|
| LightSplat | TUM fr1/desk | 6.54 | 2.70 (LC), 2.02 (LC + map refine) | PSNR 18.6 → 20.9 → 21.7 | [LightSplat](https://arxiv.org/abs/2609.07274) |
| gtsam-splatfactors | TUM fr1/desk | 18.9 | 11.3 | not reported | [GTSAM blog](https://gtsam.org/2026/08/04/gaussian-splatting-slam.html) |
| Loopy-SLAM vs Point-SLAM (same mapper, no LC) | TUM 5-seq avg | 8.92 | 3.85 | – | [Loopy-SLAM](https://arxiv.org/abs/2402.09944) |
| same | fr1/desk; fr3/office; fr1/room | 4.34; 3.48; 30.92 | 3.79; 3.41; 7.03 | – | same |
| Loopy-SLAM | Replica avg | 0.69 | 0.29 | – | same |
| LoopSplat vs Gaussian-SLAM | TUM fr1/desk; fr3/office; 5-seq avg | 2.73; 5.31; 6.08 | 2.08; 3.22; 3.33 | TUM avg PSNR 22.72 (global map) | [LoopSplat](https://arxiv.org/abs/2408.10154) |
| GO-SLAM | ScanNet, 8 scenes | 11.59 | 8.83 (LC), 7.11 (full BA), 7.02 (both) | FPS 30 → 10 | [GO-SLAM](https://arxiv.org/abs/2309.02436) |
| D4GS (mono) | TUM 5-seq avg | 6.62 | 5.97 | PSNR 22.95 → 23.36 | [D4GS](https://arxiv.org/abs/2610.36853) |
| MASt3R-SLAM (mono, calibrated) | TUM fr1, 9 seq, metres | 0.064 | 0.030 | – | [MASt3R-SLAM](https://arxiv.org/abs/2412.12392) |
| DROID-VO vs DROID-SLAM (mono) | fr1/desk; fr2/xyz; fr3/office | 5.20; 10.7; 7.30 | 1.80; 0.50; 2.80 | – | [MonoGS](https://arxiv.org/abs/2312.06741) Table 1 (garbled; column assignment checked against the Avg column) |
| HI-SLAM2 (mono) | Replica avg | 0.42 (tracking) | 0.33 (online PGBA), 0.32 (offline full BA), 0.26 (joint pose + map refinement) | PSNR 37.25 → 38.71 from joint refinement | [HI-SLAM2](https://arxiv.org/abs/2411.17982) |
| Zhu et al. | synthetic room3n1 | 0.568 | 0.285 (PGO only), 0.253 (PGO + Gaussian update) | PSNR 36.31 → 36.01 (PGO only) → 39.57 (with Gaussian update) | [Zhu et al.](https://arxiv.org/abs/2409.20111) |

- Three rows above are cross-system comparisons, not same-code ablations: Loopy-SLAM vs Point-SLAM (the paper states tracking and mapping are the same as Point-SLAM), LoopSplat vs Gaussian-SLAM (that LoopSplat builds on Gaussian-SLAM's submap front end is from my background knowledge, not the fetched page), and DROID-VO vs DROID-SLAM (MonoGS defines DROID-VO as "DROID-SLAM without loop closure and global bundle adjustment"). — [Loopy-SLAM](https://arxiv.org/abs/2402.09944); [MonoGS](https://arxiv.org/abs/2312.06741)
- Map correction matters more for rendering than the pose correction itself. Splat-SLAM's deformation raises ScanNet PSNR from 27.95 to 29.58; GLORIE-SLAM's raises Replica PSNR from 25.52 to 30.89; Zhu et al. note PGO alone gives small or negative rendering change until Gaussians are updated. — [Splat-SLAM](https://arxiv.org/abs/2405.16544); [GLORIE-SLAM](https://arxiv.org/abs/2403.19549); [Zhu et al.](https://arxiv.org/abs/2409.20111)
- Online vs offline loop closure in LoopSplat: closing loops only at the end gives TUM average ATE 12.54 cm versus 3.33 cm online (ScanNet 15.27 vs 8.39). — [LoopSplat](https://arxiv.org/abs/2408.10154)
- LoopSplat replaced by FPFH + ICP registration: Replica ATE 0.40 vs 0.26 cm, 12.0 s vs 1.36 s per edge. — [LoopSplat](https://arxiv.org/abs/2408.10154)

**Rendering on TUM (training/keyframe views, not held-out)**

- LoopSplat: fr1/desk 22.03 dB PSNR / 0.849 SSIM / 0.307 LPIPS; fr3/office 23.47 / 0.879 / 0.253; TUM average 22.72 vs SplaTAM 22.80. — [LoopSplat](https://arxiv.org/abs/2408.10154)
- Photo-SLAM (RGB-D): fr1/desk 20.87 dB, fr3/office 22.74 dB. — [Photo-SLAM](https://arxiv.org/abs/2311.16728)
- Splat-SLAM (mono): fr1/desk 25.61 dB, fr3/office 26.05 dB; Gaussian-SLAM (per-submap evaluation): 24.01, 26.13; SplaTAM: 22.00, 21.90. — [Splat-SLAM](https://arxiv.org/abs/2405.16544); [Gaussian-SLAM](https://arxiv.org/abs/2312.10070)
- GPU cost: LoopSplat 7.0 GiB peak, Splat-SLAM 17.57 GiB at 1.24 FPS, GO-SLAM 15.6–18 GB at 8 FPS. — [LoopSplat](https://arxiv.org/abs/2408.10154); [Splat-SLAM](https://arxiv.org/abs/2405.16544); [GO-SLAM](https://arxiv.org/abs/2309.02436)
- A survey of NeRF/3DGS SLAM notes that camera drift errors accumulate as more frames are processed and can make the reconstruction inconsistent. — [Tosi et al. survey](https://arxiv.org/html/2402.13255v2)

### Inferences
- (Inference) Because this project trains with frozen cameras *after* correcting the trajectory, the "how to move the Gaussians after the pose graph changes" problem does not arise; the relevant lesson from these systems is only the loop-edge and robust-PGO design.
- (Inference) The best-matching recipe for an RGB-D, CPU-only, ~200-frame offline problem is the Loopy-SLAM / LoopSplat back end without their GPU registration: appearance retrieval for candidates, a geometric relative pose from features plus depth, and a line-process (or Cauchy) pose graph. LightSplat's move from rendering-based registration to LightGlue + PnP, and the GTSAM blog's PnP-with-depth edges, point the same way.
- (Inference) LoopSplat's "offline is much worse than online" result (12.54 vs 3.33 cm) applies to systems whose tracker depends on the drifting map; it does not transfer to a pipeline whose relative poses are computed independently of the map.
- (Inference) Coupled 3DGS SLAM with loop closure does not beat ORB-SLAM2 on fr1/desk or fr3/office, so importing a full 3DGS-SLAM system would not improve trajectory accuracy over a feature + depth pose graph with BA.

### Gaps
- No Gaussian-splatting paper found reports an fr3/office ablation with the loop module on and off inside the same system; the only same-system TUM ablations are LightSplat on fr1/desk, the GTSAM blog on fr1 sequences, and D4GS as a five-sequence average.
- LightSplat, D4GS, the GTSAM blog post, CrossFit-GS and the 2026 preprints cited later postdate my training data; I report only what the fetched pages state and could not cross-check them against independent sources.
- Venue status of GLC-SLAM, HI-SLAM2, VGGT-SLAM and Gaussian-SLAM was not stated on the fetched pages.

---

## 3. Offline SfM-style alternatives when all frames are available

### Takeaway
I found no published COLMAP or GLOMAP ATE for fr1/desk or fr3/office, so their accuracy on this project's data would have to be measured. Learned global-BA systems reach 1.5–1.8 cm on fr1/desk from RGB alone but need a GPU and output a free (often up-to-scale) gauge; every such pipeline must be re-anchored to the given poses, and COLMAP's own prior support is position-only.

### Cited Findings
- **COLMAP with known poses**: build a model folder with `cameras.txt`, `images.txt`, empty `points3D.txt`, run feature extraction and matching, then `colmap point_triangulator`; the FAQ section does not mention running BA afterwards. — [COLMAP FAQ](https://colmap.github.io/faq.html)
- **COLMAP position priors**: `colmap mapper --Mapper.use_prior_position 1` (`pose_prior_mapper` is a deprecated alias); standard deviations `--Mapper.prior_position_stddev_x/_y/_z` default to 1.0 m and can override stored covariances with `--Mapper.overwrite_prior_position_covariance 1`; the same exists for `bundle_adjuster` (`--BundleAdjustment.use_prior_position 1`). With at least 3 valid priors the output is aligned to the prior frame. — [COLMAP FAQ](https://colmap.github.io/faq.html)
- The option registry lists only position-prior options, including `Mapper.use_robust_loss_on_prior_position` and `Mapper.prior_position_loss_scale`; no option refers to rotation or full-pose priors. Sequential matching has `SequentialMatching.loop_detection` with vocabulary-tree parameters. — [COLMAP option_manager.cc](https://raw.githubusercontent.com/colmap/colmap/main/src/colmap/controllers/option_manager.cc)
- **Re-anchoring a free-gauge model**: `colmap model_aligner` estimates a 3D similarity from camera-centre correspondences with RANSAC and an `--alignment_max_error` threshold; reference positions come from the database priors or a text file. — [COLMAP FAQ](https://colmap.github.io/faq.html)
- The COLMAP FAQ does not discuss RGB-D or depth input. — [COLMAP FAQ](https://colmap.github.io/faq.html)
- **GLOMAP** [PR, ECCV 2024†]: rotation averaging, then one global positioning step for cameras and points, then global BA. On ETH3D SLAM it reaches AUC@0.1 m 57.0 vs COLMAP 47.6 and recall@0.1 m 66.4 % vs 57.9 %, in 133.5 s vs 1115.4 s on average (hardware not stated). It can collapse on symmetric structures. The paper does not discuss pose priors or metric scale. — [GLOMAP](https://arxiv.org/abs/2407.20219)
- A global mapper now ships inside COLMAP (`GlobalMapper.*` options, including GPU options for global positioning and BA). — [COLMAP option_manager.cc](https://raw.githubusercontent.com/colmap/colmap/main/src/colmap/controllers/option_manager.cc)
- **DROID-SLAM** [PR, NeurIPS 2021†]: front end does local BA, back end "performs global bundle adjustment over the entire history of keyframes". Monocular TUM fr1: desk 1.8 cm, desk2 4.2, room 4.9, nine-sequence average 3.8. Real time needs two RTX 3090s; "All results on TUM-RGBD can be produced on a single 1080Ti". For RGB-D it still treats depth as a variable because sensor depth is noisy. — [DROID-SLAM](https://arxiv.org/abs/2108.10869)
- **GO-SLAM** (DROID-based with loop closing + full BA): RGB-D fr1/desk 1.5, fr3/office 1.3; monocular fr1/desk 1.6, fr1 nine-sequence average 3.5. — [GO-SLAM](https://arxiv.org/abs/2309.02436)
- **MASt3R-SLAM** [PR, CVPR 2025†]: ASMK retrieval for loops, second-order global optimisation in Sim(3) with the first pose fixed. Calibrated monocular fr1/desk 1.6 cm, nine-sequence average 3.0 cm (6.4 cm without loop closure); uncalibrated 3.5 and 6.0. About 15 FPS on an RTX 4090. Evaluation uses scaled alignment, so results are up to scale. — [MASt3R-SLAM](https://arxiv.org/abs/2412.12392)
- **VGGT-SLAM** [pre, 2025]: SALAD retrieval, factor graph on SL(4); uncalibrated fr1/desk 2.5 cm, average 5.3 cm; reconstruction is in general off by a 15-DOF projective transform; VGGT is limited to about 60 frames on a 24 GB GPU. — [VGGT-SLAM](https://arxiv.org/abs/2505.12549)
- **BAD SLAM offline** and **BundleFusion** are the depth-aware BA options (see Section 1): 1.7 / 1.7 and 1.6 / 2.2 on fr1/desk / fr3/office, both GPU. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf); [BundleFusion](https://arxiv.org/abs/1604.01093)
- **Reference CPU cost of prior-seeded classical BA** [pre, Aug 2026]: on 18 MobileBrick object scenes, COLMAP triangulation + BA from ARKit priors takes a median 53 s on a 16-core CPU with matching excluded, and improves the prior from 0.46° / 1.90 mm to 0.218° / 1.50 mm; prior-free GLOMAP gives 0.61° / 2.96 mm and feed-forward VGGT 1.51° / 6.97 mm. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- The same study finds the opposite on 15 ScanNet++ rooms: triangulate-then-BA *degrades* the ARKit prior in all 15 (0.55° → 0.74°), because structure is triangulated from the prior before optimisation and the prior's error is baked in. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- How the COLMAP prior-position mapper behaves: it builds a prior-independent reconstruction and registers it onto the prior positions. Its shape error is constant (0.209° for priors perturbed from 1° to 32°), and its absolute error grows only because the anchor worsens, at "about a seventh of the prior error" for i.i.d. per-frame perturbations. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)

### Inferences
- (Inference) For i.i.d. (zero-mean) prior noise, registering a prior-independent reconstruction onto the priors averages the noise down (the reported one-seventh factor), which is the same mechanism as a zero-mean correction constraint. For smooth drift there is nothing to average: a single Sim(3)/SE(3) fit to drifted positions inherits the mean drift and leaves the non-rigid part as a residual between the corrected trajectory and the given poses.
- (Inference) COLMAP offers no rotation prior and no depth term, so on Kinect data it would discard two things this project has: metric depth and a usable orientation prior. Scale would come only from the alignment to the prior positions, which under a 1.15–1.62 % scale drift is itself biased.
- (Inference) The learned systems' 1.5–1.8 cm on fr1/desk is not better than the project's current 1.8–2.4 cm by a margin that would justify a GPU dependency and a Sim(3) re-anchoring step.
- (Inference) A robust position prior (`use_robust_loss_on_prior_position`) or a RANSAC alignment (`alignment_max_error`) handles outlier priors, not drifting ones: drift is a coherent error, so no subset of the priors is "inlier" to the true frame.

### Gaps
- No source found gives COLMAP or GLOMAP ATE on fr1/desk or fr3/long_office_household. A December 2026 preprint (LoopMap, arXiv 2612.10865) has a TUM column in a SLAM table, but the extraction did not let me assign numbers to methods, so I report none.
- No published CPU runtime for COLMAP on a ~200-frame 640×480 sequence was found; the 53 s figure above is for a different dataset and excludes matching.
- I found no TUM RGB-D results for MASt3R-SfM or plain VGGT.
- DROID-SLAM does not report RGB-D-mode TUM numbers in its paper (its TUM table is monocular).

---

## 4. Using given noisy poses as priors rather than discarding them

### Takeaway
Joint pose refinement during radiance-field training (nerfstudio, CamP, Robust Gaussian Splatting, BARF) is evaluated almost only on i.i.d. per-camera perturbations or on SfM/ARKit poses, and always with test-time pose optimisation that hides absolute-frame error. The one study found that looks at real drift (ARKit on LaMAR) reports that in-place refinement only partly removes translational drift, that a pose prior at nominal weight pins the solution to the drifted trajectory, and that recovering the metric anchor needs localisation, not refinement.

### Cited Findings
- **CamP** [PR, SIGGRAPH Asia 2023†]: on 9 casually captured iPhone scenes with ARKit poses, PSNR is 21.12 without camera optimisation and 25.50–25.97 with it. Synthetic tests perturb each camera independently (position and look-at noise N(0, 0.005) on 360 scenes, N(0, 0.1) on synthetic objects, plus focal perturbations): perturbed-360 PSNR 18.50 without optimisation, 25.13 SCNeRF, 26.57 with CamP. The method recovers the scene "up to a similarity transform"; drift is not discussed. — [CamP](https://arxiv.org/abs/2308.10902)
- **BARF** [PR, ICCV 2021†]: perturbs each pose with additive noise N(0, 0.15 I) (about 14.9° and 0.26 translation units), and recovers to 0.193° on Blender; LLFF poses start from identity. — [BARF](https://arxiv.org/abs/2104.06405)
- **Robust Gaussian Splatting** [pre, 2024]: per-image pose refinement folded into a motion-blur model, assuming "a good first guess of the poses from SfM". On ScanNet++ iPhone data pose optimisation adds 0.79 dB (23.08 → 23.87). It notes that reconstructed world frames can drift, "known as gauge freedom in the SfM literature". — [Robust Gaussian Splatting](https://arxiv.org/abs/2404.04211)
- **nerfstudio** [PR, SIGGRAPH 2023]: supports poses from Polycam, Record3D and similar mobile apps; because of its pose-optimisation and appearance modules, its ablation protocol optimises the evaluation camera poses at test time. — [nerfstudio](https://arxiv.org/abs/2302.04264)
- **Real AR drift, measured** [pre, Aug 2026]: across 178 chunks of ARKit odometry on LaMAR, drift is "rotationally small and mostly translational": median 0.31° / 2.8 cm over 10 s and 0.53° / 17 cm over 60 s; a five-minute single-anchor session reaches 3.5° and 2.8 m. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- **Does refinement remove it?** Partly: on 60 s chunks translation error on the drifted chunk falls from 27.7 cm to 18.6 cm, rotation is unchanged (0.60° → 0.59°), and chunks already at the observability floor get slightly worse (4–6 cm → 6–8 cm). — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- The same paper states that along-trajectory metric drift is weakly observable to epipolar residuals when the gauge is anchored to the drifted trajectory; that the orientation prior at nominal weight "pins the solve to a drifted prior"; that dropping it helps where drift is large but destabilises an aliased corridor capture; and that "localization rather than refinement" is needed to recover the metric anchor. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- Its synthetic perturbations are i.i.d. per frame (1°/5 mm doubling to 64°/320 mm) and "do not model drift or bias"; it also reports that smooth, correlated errors are easier to escape than independent ones within its basin experiments, and that classical BA collapses beyond about 1–2° of prior error. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- **CrossFit-GS** [pre, Oct 2026] argues that refining a pose against a map trained on the same frame "creates a self-explanation shortcut": "Spatially flexible Gaussians can deform to accommodate these registration offsets", giving low training error with inaccurate trajectories. Its remedy is out-of-fold refinement against a submap that never saw the frame, then retraining a global 3DGS on frozen poses. — [CrossFit-GS](https://arxiv.org/abs/2610.28190)
- RTAB-Map's guard and Choi's line process (Section 1) are the pose-graph analogues of a robust prior: both down-weight or reject constraints that disagree with the rest of the graph. — [RTAB-Map](https://arxiv.org/abs/2403.06341); [Choi et al. 2015](https://openaccess.thecvf.com/content_cvpr_2015/papers/Choi_Robust_Reconstruction_of_2015_CVPR_paper.pdf)

### Inferences
- (Inference) The project's observation that a pose graph with a weak prior to the input poses removes zero-mean noise but not drift matches the mechanism described for ARKit priors: sequential relative-pose edges (1, 3, 10 frames apart) constrain only local shape, so a slow drift is consistent with every edge, and the prior then holds the solution on the drifted trajectory. Only constraints that span the drift (loop edges between temporally distant frames viewing the same place) make it observable.
- (Inference) After loop closure the prior should not be a per-frame pull toward the given pose, because that term fights the loop edges in proportion to the drift. The options consistent with the literature are a gauge-only anchor (fix one frame as ORB-SLAM2 and MASt3R-SLAM do, or a single rigid alignment to the priors) or a prior with a robust or strongly reduced weight.
- (Inference) No retrieved study isolates jitter versus drift as prior-noise types for NeRF/3DGS pose refinement. The indirect evidence is that i.i.d. noise is removed well by every method, and real drift only partially.
- (Inference) CrossFit-GS's self-explanation argument supports the project's choice to correct poses geometrically and train with frozen cameras rather than letting the Gaussians absorb pose error.

### Gaps
- No controlled jitter-versus-drift study for nerfstudio, splatfacto, CamP or Robust Gaussian Splatting was found; two targeted searches returned none.
- I did not retrieve nerfstudio's documentation on the splatfacto camera optimiser or any ARKit-specific COLMAP workflow guide, so nothing is claimed about them.
- The Kyriazis preprint is a single-author 2026 arXiv paper; its LaMAR drift results are the only quantitative evidence here on real drifting priors and are not independently confirmed.

---

## 5. Evaluating held-out views after trajectory correction, and what a fair target is when the input is biased

### Takeaway
No retrieved SLAM-for-NVS paper renders held-out views at externally given, uncorrected poses without alignment: they evaluate on training keyframes, on non-keyframes whose poses the system itself estimated, on ground-truth poses mapped into the SLAM frame through the first frame, or with test-time pose optimisation. Under this project's strict protocol a drift-corrected map is therefore penalised for disagreeing with drifted held-out poses, which the literature treats as a gauge problem to be scored separately from reconstruction quality.

### Cited Findings
- **Training / keyframe views**: LoopSplat compares renders with the input training views and calls this possibly "overly optimistic"; Splat-SLAM and HI-SLAM2 evaluate on keyframes; GLC-SLAM on training views. — [LoopSplat](https://arxiv.org/abs/2408.10154); [Splat-SLAM](https://arxiv.org/abs/2405.16544); [HI-SLAM2](https://arxiv.org/abs/2411.17982); [GLC-SLAM](https://arxiv.org/abs/2409.10982)
- **Non-keyframes at system-estimated poses**: MonoGS computes rendering metrics on every fifth frame and excludes keyframes; Loopy-SLAM renders every fifth frame along the estimated trajectory; GLORIE-SLAM also reports every-5-frames results, with full-trajectory poses obtained "by interpolating between keyframes and refining with optical flow", and finds them very close to keyframe results. — [MonoGS](https://arxiv.org/abs/2312.06741); [Loopy-SLAM](https://arxiv.org/abs/2402.09944); [GLORIE-SLAM](https://arxiv.org/abs/2403.19549)
- **Held-out views at ground-truth poses mapped into the SLAM frame**: SplaTAM's ScanNet++ benchmark states "we use the ground-truth pose of the novel view to align it with the origin of the SLAM map, i.e., the first SLAM frame"; it reports 24.41 dB on novel views vs 27.98 dB on training views. Gaussian-SLAM and LoopSplat use the same ScanNet++ held-out views (LoopSplat 21.30 dB vs Gaussian-SLAM 21.27 dB after 10K refinement iterations). — [SplaTAM](https://arxiv.org/abs/2312.02126); [Gaussian-SLAM](https://arxiv.org/abs/2312.10070); [LoopSplat](https://arxiv.org/abs/2408.10154)
- **Alignment plus test-time optimisation**: BARF transforms test views into the optimised frame with the Procrustes transform and then runs test-time photometric optimisation "to factor out the pose error that may contaminate the view synthesis quality". — [BARF](https://arxiv.org/abs/2104.06405)
- CamP follows BARF's test-time optimisation but omits the Procrustes step because it only accounts for camera positions. — [CamP](https://arxiv.org/abs/2308.10902)
- Robust Gaussian Splatting aligns test poses and colour at test time; its Figure 3 shows a test view going from 14.82 dB raw to 25.85 dB after adaptation. — [Robust Gaussian Splatting](https://arxiv.org/abs/2404.04211)
- **Scoring without alignment**: Kyriazis argues Sim(3) alignment "forgives the gauge and metric scale" that a metric prior supplies and that downstream content depends on, and so reports pose error both ways. Example at a 16° / 80 mm prior: annealed re-triangulation scores 0.25° under Sim(3) but 16.04° / 297 mm with no alignment, while the prior-anchored solutions are 2.2° / 11–12 mm unaligned. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- Its NVS protocol is close to this project's: 3DGS with fixed poses, every 8th frame held out, no test-time optimisation; mean PSNR 16.55 (ARKit prior), 17.48 (refined), 17.71 (COLMAP BA), 18.29 (ground-truth poses). Two identically configured trainings differ by 0.39 dB, so differences under about 0.4 dB carry no signal. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- One scene there shows the hazard directly: a wrong, twisted solution renders better (18.35 dB) than the returned prior (14.69 dB), which the author says does not make the twist correct. — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)
- CrossFit-GS and D4GS hold out views (every 8th frame in CrossFit-GS) and report trajectory error after Sim(3) Umeyama alignment. — [CrossFit-GS](https://arxiv.org/abs/2610.28190); [D4GS](https://arxiv.org/abs/2610.36853)
- ORB-SLAM2 transfers a global correction to frames that were not in the optimisation by propagating the keyframe correction through the spanning tree, with points following their reference keyframe. — [ORB-SLAM2](https://arxiv.org/abs/1610.06475)
- A test-time gain of 11 dB (Robust GS) and SplaTAM's 3.6 dB train-to-novel gap show how strongly the pose-handling choice at evaluation moves reported PSNR. — [Robust Gaussian Splatting](https://arxiv.org/abs/2404.04211); [SplaTAM](https://arxiv.org/abs/2312.02126)

### Inferences
- (Inference) With zero-mean input noise the strict protocol is well posed: held-out given poses are unbiased, so a trajectory closer to the truth gives a map closer to where held-out views look. With drifting input the held-out poses carry the same smooth bias as their training neighbours, so a globally corrected map and the held-out poses disagree by roughly the local drift, and the strict score drops even though the reconstruction is more accurate.
- (Inference) The literature offers three defensible targets, and they should be reported side by side rather than one chosen silently:
  1. **Strict, given frame**: render at given poses, no alignment. This measures agreement with the input frame, and rewards *not* correcting drift.
  2. **Correction transfer**: apply to each held-out pose the correction its neighbouring training frames received (interpolate the per-frame SE(3) correction in time). This is the offline equivalent of ORB-SLAM2's spanning-tree propagation and GLORIE-SLAM's keyframe interpolation, uses no ground truth and no image from the held-out view, and measures map quality in the corrected frame.
  3. **Test-time pose optimisation** (BARF / CamP / nerfstudio / Robust GS): the most forgiving, uses the held-out image, and hides absolute-frame error entirely.
- (Inference) If the strict protocol must be kept, the only way to gain from loop closure under drift is to keep the *shape* correction while re-expressing the result in the given frame, for example a rigid or similarity alignment of the corrected trajectory back to the given poses. This removes the mean offset but not the drift residual, so the improvement is bounded by how non-rigid the drift is over the sequence.
- (Inference) The 0.4 dB training-noise floor reported for fixed-pose 3DGS on held-out views is a useful threshold for this project's 8-minute trainings: PSNR differences between pose-correction variants below that should not be read as real without repeated seeds.
- (Inference) Held-out PSNR alone cannot certify a trajectory correction, as the "twisted solution renders better" case shows; a ground-truth-free geometric check (loop-edge residuals before and after, or reprojection consistency) should accompany it.

### Gaps
- No paper found evaluates NVS at given, drifted held-out poses without alignment, so there is no published number for how much strict-protocol PSNR a drift correction costs or gains.
- Gaussian-SLAM's and LoopSplat's pages do not state how held-out ScanNet++ poses are brought into the SLAM frame; I assume, but could not confirm, that they follow SplaTAM's first-frame anchoring.
- I found no paper that interpolates a pose-graph correction onto held-out views for NVS evaluation; target 2 above is my construction from ORB-SLAM2's and GLORIE-SLAM's mechanisms.
