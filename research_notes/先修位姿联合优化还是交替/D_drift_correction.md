# D — Correcting smooth trajectory drift (scale drift, yaw drift) for dense RGB-D / 3DGS mapping: joint photometric optimisation vs loop closure, map updates after correction, and TUM depth-scale bias

Notes compiled 2026-12-21. Scope: only what notes B and C of `research_notes/位姿图加回环处理漂移/` do not already cover. "(C §2)" etc. point to those notes; their numbers are not repeated except as short comparison anchors inside Inferences. Labels: **[PR]** peer-reviewed (venue marked † is from memory, not re-verified on the fetched page), **[pre]** preprint, **[DOC]** official documentation / source code, **[PROJ]** this project's own files, read locally. Everything under "Inferences" is my own reasoning or my own arithmetic, not a claim from a source. ATE alignment protocol is given wherever the source states it, otherwise "not stated". Several PDFs (LDSO, VINS-Mono, Sturm 2012, Quenzel 2017) were read from `pdftotext` extractions; two-column tables were checked against the surrounding text.

---

## 1. Does photometric / joint pose–map optimisation or windowed BA remove low-frequency drift without loop closures?

### Takeaway
Windowed BA, photometric or feature-based, does not remove low-frequency drift. Drift lives in directions the window cannot observe, as DSO/LDSO and VINS-Mono both state explicitly, and loop constraints are what remove it: on KITTI 00, Sim(3)-aligned ATE went from 126.7 m (DSO) to 9.3 m (LDSO). Joint optimisation over *all* keyframes against one shared map helps beyond local BA, but only modestly. On ScanNet, Co-SLAM gets 16.81 cm with no BA, 9.69 cm with local BA and 8.75 cm with all-keyframe BA. Render-based refinement of all visible keyframes cut ATE by 36–53 % in VINGS-Mono's large scenes, but those rows do not say whether loop closure was on. No source tests refinement on injected smooth drift. One structural point matters for this project: a uniform scale about the first frame is a gauge direction for any RGB-only photometric objective (my inference, below).

### Cited Findings
- **Windowed photometric BA drifts by construction.** "without loop closing, both indirect and direct VO suffers from the accumulated drift in the unobservable degrees-of-freedom, which are global translation, rotation and scale in the monocular case." About DSO's window: "the co-visible information is never used outside the local window, as old or redundant keyframes and points are marginalized out. Although the windowed optimization becomes computationally light-weight and more accurate using the marginalization prior, the estimation will inevitably drift." **[PR, IROS 2018†]** — [LDSO, Gao et al.](https://arxiv.org/abs/1808.01111)
- LDSO on global photometric BA: "Ideally global bundle adjustment using photometric error should be used … However, in that case all the images would need to be saved … it is still impractical to perform global photometric bundle adjustment for the amount of points selected by DSO." It uses a Sim(3) pose graph instead. The graph fuses loop constraints with the co-visibility graph of relative poses taken from DSO's window. — [LDSO](https://arxiv.org/abs/1808.01111)
- **KITTI ATE (m, "computed by performing Sim(3) alignment to the groundtruth")**, monocular, DSO → LDSO (ORB-SLAM2): 00: 126.7 → 9.322 (8.27); 05: 49.85 → 5.1 (7.91); 07: 27.99 → 2.96 (3.44); 08: 120.17 → 129.02 (46.81); 10: 16.32 → 17.36 (6.61). The paper's reading is "on sequences with loops (seq. 00, 05, 07), LDSO improves the performance of DSO a lot." Other sequences also changed, without explanation in the text: 01: 165.03 → 11.68; 02: 138.7 → 31.98; 06: 113.57 → 13.55; 09: 74.29 → 21.64. — [LDSO, Table I](https://arxiv.org/abs/1808.01111)
- **Sliding-window VIO drifts in x, y, z and yaw.** "Our sliding window and marginalization scheme bound the computation complexity, but it also introduces accumulated drifts for the system. To be more specific, drifts occur in global 3D position (x, y, z) and the rotation around the gravity direction (yaw)." Also: "Direct methods require a good initial guess due to their small region of attraction." **[PR, T-RO 2018†]** — [VINS-Mono, Qin, Li, Shen](https://arxiv.org/abs/1708.03852)
- **Local vs global joint BA in neural RGB-D SLAM without loop closure (Co-SLAM, ScanNet, 6 scenes, ATE RMSE cm ± std; every variant samples 2048 rays per iteration):** no BA (pure tracking) 16.81 ± 1.69; local BA over the 10 latest keyframes 9.69 ± 1.38; "GBA-10" over 10 random keyframes drawn from all 9.54 ± 0.67; global BA over all keyframes 8.75 ± 0.33. "Sampling rays from all keyframes (GBA) is the best overall strategy." Each keyframe keeps about 5 % of its pixels, and the default uses "5% of pixels from every 5th frame for global bundle adjustment." Limitations section: "Incorporating loop closure could lead to further improvements." **[PR, CVPR 2023†]** — [Co-SLAM](https://ar5iv.labs.arxiv.org/html/2304.14377)
- Co-SLAM TUM ATE (cm; alignment not stated), fr1/desk, fr2/xyz, fr3/office: Co-SLAM 2.7 / 1.9 / 2.6; slower variant Co-SLAM† 2.4 / 1.7 / 2.4. The paper says "Co-SLAM still cannot outperform classic SLAM methods" (ORB-SLAM2 1.6 / 0.4 / 1.0 and BAD-SLAM 1.7 / 1.1 / 1.7 in the same table). — [Co-SLAM](https://ar5iv.labs.arxiv.org/html/2304.14377)
- **Render-based refinement of all visible keyframes (VINGS-Mono, ATE in m):** no pose refinement / current frame only / all visible keyframes. ScanNet-0106: 0.25 / 0.19 / 0.16. Copyroom: 0.83 / 0.64 / 0.39. Campus: 1.83 / 1.19 / 1.03. The method "enables rendering a frame while simultaneously optimizing the poses of all visible keyframes" by minimising the rendering loss. The fetched text does not say whether loop closure is enabled in these rows, or which alignment is used beyond "evo". **[pre, Jan 2025]** — [VINGS-Mono](https://arxiv.org/abs/2501.08286)
- PIN-SLAM on Replica (RGB-D, ATE cm): full 0.24; "w/o BA" 0.40; "w/o color" 0.35. The fetched text does not define what "BA" is in the RGB-D variant. **[PR, T-RO 2024†]** — [PIN-SLAM](https://arxiv.org/abs/2401.09101)
- **A final photometric refinement can raise PSNR while geometry worsens.** Splat-SLAM's final refinement samples random single frames, disables pruning and densification, and does not mention pose updates. On Replica, 2K → 26K iterations gives PSNR 36.77 → 38.95 dB, depth L1 2.36 → 2.59 cm and accuracy 2.46 → 3.02 cm. The authors keep 2K "since this provides the best trade-off between rendering and geometric accuracy." — [Splat-SLAM](https://arxiv.org/abs/2405.16544)
- **nerfstudio 1.1.5 camera optimiser (what "joint optimisation in splatfacto" would mean in this project):**
  - Splatfacto's default is `CameraOptimizerConfig(mode="off")`. Modes are "SO3xR3" or "SE3", each with one 6-vector per camera, initialised at zero. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py); [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py) **[DOC]**
  - The regulariser is `pose_adjustment[:, :3].norm(dim=-1).mean() * trans_l2_penalty + pose_adjustment[:, 3:].norm(dim=-1).mean() * rot_l2_penalty`, with defaults 1e-2 and 1e-3. This is an unsquared per-camera norm, a pull of each camera toward its input pose. — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py)
  - In `get_outputs` the correction is applied only `if self.training`. Otherwise the model renders at `camera.camera_to_worlds`, so eval/test views are never adjusted. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
  - Optimiser and schedule: splatfacto `camera_opt` uses Adam (lr 1e-4, eps 1e-15) with exponential decay to 5e-7 over 30,000 steps, 1,000 warm-up steps and pre-warm-up lr 0; `max_num_iterations=30000`. Nerfacto, by contrast, defaults to SO3xR3 with lr 1e-3. — [method_configs.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/configs/method_configs.py)
- Already in C, not repeated here: the GO-SLAM ScanNet LC / full-BA ablation, the HI-SLAM2 PGBA → full BA → joint refinement sequence, DROID-VO vs DROID-SLAM, Kyriazis 2026 on real ARKit drift (refinement only partly removes it) and CrossFit-GS ("self-explanation"). — (C §2, §4)

### Inferences
- **Why windows cannot fix drift.** A smooth drift is consistent with every relative constraint inside a window (B §3(b): a linear drift is a fixed point of relative edges). It is removed only by constraints that span it, such as revisits or loops, or by an absolute reference. The published ablations follow this split:
  - loop-structured sequences gain a lot from loops (LDSO 00/05/07; GO-SLAM in C; PIN-SLAM in §2);
  - all-keyframe joint optimisation without explicit loops gains about 10 % over local BA (Co-SLAM 9.69 → 8.75 cm) and stays above loop-closing systems on comparable data. C §2 has GO-SLAM at 7.0 cm with LC + full BA on ScanNet, but on 8 scenes rather than Co-SLAM's 6, so the comparison is indicative only.
- **Why all-keyframe BA helps at all.** When all frames share one map, a revisiting frame's rendering loss is computed against Gaussians or voxels placed by earlier frames. That acts as an implicit loop constraint, but only inside the photometric convergence basin, and the map can absorb the inconsistency instead (CrossFit-GS, C §4). Offline splatfacto with the camera optimiser on is structurally this case. Expect a partial effect on yaw drift at revisits, not a removal.
- **Uniform scale is invisible to RGB-only photometric optimisation.** WP2's Scale-Ln is a uniform scaling of all camera positions about frame 0 with rotations unchanged (report: "绕第一帧的整体缩放"), so the drifted camera set is an exact similarity transform of the true one. With an RGB-only loss, scaling scene and cameras together leaves every render unchanged. The photometric objective therefore has zero gradient along this direction (the monocular Sim(3) gauge in LDSO's wording), and neither camera refinement nor loops can correct it. Only metric depth observes it, and then only as accurately as the depth scale itself (§3–§4).
- **Yaw-per-metre drift is non-rigid and large at revisits.** Rotation grows with path length, so the drift is visible at revisits and invisible locally. Using the path lengths cited in the project report (TUM: fr1/desk 9.263 m, fr3/long_office_household 21.455 m), the first-to-last-frame yaw is 0.165 °/m × 9.263 m ≈ 1.5° (fr1) and 0.098 °/m × 21.455 m ≈ 2.1° (fr3). At fx ≈ 547 / 535 px that is about 15 / 20 px of rotational misregistration, plus a translational part that grows with distance from frame 0. This is well beyond the few-pixel basin VINS-Mono attributes to direct methods, so pure photometric refinement from the drifted start is unlikely to close it without coarse-to-fine or feature constraints.
- **The splatfacto camera optimiser has two properties that interact badly with drift under this project's protocol:**
  1. Its regulariser pulls every camera toward its *drifted* input, a per-camera prior. By B §3(d) the output's mean then stays near the input's mean, keeping the mean drift offset.
  2. Eval cameras are never adjusted. Any common-mode pose change learned during training appears directly as misalignment at the reference-pose evaluation.

  Turning it on is a joint-optimisation experiment whose outcome under drift is not predicted by any source found.
- **Ordering used in the literature.** Systems that do both (HI-SLAM2 in C; LDSO; VINS-Mono) apply geometric drift correction first (PGO / global BA with loops) and joint photometric refinement last, for small residuals. Splat-SLAM's 2K vs 26K result is a reminder to judge any photometric step by trajectory and geometry error, not by PSNR alone.

### Gaps
- No source found injects smooth synthetic drift (scale or yaw) into input poses and measures whether NeRF/3DGS camera refinement removes it. C §4 reported the same gap, and it still holds after these searches.
- Co-SLAM's BA ablation is on ScanNet only, not TUM. VINGS-Mono's rows do not state the loop-closure setting or alignment. PIN-SLAM's "w/o BA" is undefined in what I read. A TUM fr1 loop-closure ablation in VGGT-GS SLAM was mentioned in a search snippet, but only the abstract was readable, so no number is reported. — [VGGT-GS SLAM abstract](https://arxiv.org/abs/2609.19628)

---

## 2. Loop-closing Gaussian / neural SLAM: drift detection, correction and map update (additions to C §2)

### Takeaway
The newer systems follow the same pattern as C §2. Loops are found by retrieval (MASt3R + ASMK, neural-point descriptors, BoW) or by proximity, then verified geometrically. The trajectory is corrected by a pose graph: SE(3), Sim(3), or 4-DoF when gravity is known. The map is then updated by moving each element with "its" keyframe, which may be the creating keyframe, the closest-observing keyframe, the frame at mid-life or the highest-contribution keyframe. Optionally the move is depth-aware (Splat-SLAM), and it is followed by a short refinement (100 iterations in VINGS-Mono; refinement without densification in GLC-SLAM) or none at all (PIN-SLAM). Rendering gains come mostly from the map update rather than the pose correction: Splat-SLAM, Replica office0, 37.86 → 41.20 dB. New RGB-D entries reach 1.8–2.0 cm on TUM fr1/desk and fr3/office, no better than C's table.

### Cited Findings
- **PIN-SLAM (neural points, LiDAR and RGB-D):**
  - Detection: local loops by a distance criterion (‖t_t − t_ti‖ < d_loop); global loops by frame descriptors, a polar bird's-eye-view map of averaged neural-point features compared by cosine distance against d_mc = 0.3.
  - Verification: scan-to-map registration against the local map at the loop frame.
  - Pose graph: frame nodes with odometry and loop edges, "taking the current poses as the initial guess and using constant information matrices". Loop detection pauses for 20 frames after each optimisation.
  - Map update: no retraining or re-integration. Each neural point is moved, position and orientation, with the pose correction of its associated frame, the frame at the mean of the point's creation and last-update timesteps. The decoder uses relative coordinates, so SDF predictions are invariant to local rigid motion. The voxel hash is then rebuilt (on collision the more stable point is kept), and the training sample pool is transformed too.
  - "The elastic PIN map can deform with the corrected pose and eliminate duplicated neural points representing the same place."
  - Loop ablation (LiDAR, ATE m; PIN-LO = loop correction off): KITTI sequences with loops, average 3.2 → 1.0 (00: 5.6 → 0.8; 02: 9.3 → 2.1; 05: 1.7 → 0.3); MulRAN 31.10 → 4.51; Newer College 1.13 → 0.17; IPB-Car 33.04 → 29.12. KITTI 00 map memory 137.3 → 102.1 MB.

  — [PIN-SLAM](https://arxiv.org/abs/2401.09101)
- **2DGS-SLAM (RGB-D, 2D Gaussian surfels):**
  - Detection: MASt3R encoder features with ASMK retrieval. Gates: similarity s_r = 0.025, mean confidence c_s = 3.0, overlap δ_o = 0.5.
  - Loop edge: the relative pose is "scale-corrected against observed depth", then refined by tracking on the active map.
  - Pose graph: keyframe vertices and adjacent relative-pose edges, optimised with GTSAM Levenberg–Marquardt, capped at 50 iterations.
  - Map update: per Gaussian, using "the updated pose of its associating keyframe" (the closest-observing keyframe). A final 26,000-iteration refinement over all keyframes runs for evaluation.
  - TUM ATE (cm; alignment not stated): desk 1.84, desk2 2.76, room 5.98, xyz 1.16, office 1.97, average 2.74. No TUM PSNR.
  - No same-system loop ablation. On the authors' own robot dataset, average ATE is 23.5 (Point-SLAM), 13.6 (MonoGS) and 59.0 (SplaTAM) without loop closure, versus 11.6 (LoopSplat) and 5.0 (2DGS-SLAM) with it; Loopy-SLAM failed on one sequence. Methods without loop closure "suffer from severe pose drift".

  **[pre, Jun 2025]** — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
- **GLC-SLAM, details not in C:** rotations are updated with r′ = R′R⁻¹r alongside μ′ = T′T⁻¹μ. "We disable pruning and densification of the 3D Gaussians and simply perform a set of optimization iterations" (count not given). Its loop ablation exists only on Replica room0. The four rows give ATE 0.29 / 0.26 / 0.27 / 0.20 cm, but the configuration checkmarks were lost in extraction, so rows cannot be assigned. The text states "the absence of loop closure significantly degrades tracking accuracy". — [GLC-SLAM](https://arxiv.org/abs/2409.10982)
- **Splat-SLAM deformation, details not in C:**
  - Each Gaussian's mean is projected into its keyframe's old pose to find a pixel, then shifted along the optical axis by D′(u,v) − D(u,v), the change in proxy depth. Rotation and scale are updated with the same depth factor.
  - "For Gaussians which project into pixels with missing depth or outside the viewing frustum, we only rigidly deform them."
  - Deformation runs before each mapping phase and after the final global BA. Global BA runs every 20 keyframes.
  - Replica office0, 2K refinement: PSNR 37.86 dB without deformation vs 41.20 dB with it; depth L1 2.60 vs 2.40 cm. The extraction flagged ambiguous row labels.
  - TUM ATE (cm), fr1/desk, fr2/xyz, fr3/office: full trajectory 1.65 / 0.22 / 1.44; keyframes only 1.92 / 0.23 / 1.41. Monocular; alignment protocol not stated.

  — [Splat-SLAM](https://arxiv.org/abs/2405.16544)
- **VINGS-Mono map update:**
  - Pairing: "Each Gaussian selects the pose corresponding to its highest score as the matched pose."
  - Correction: historical keyframe poses are optimised in a pose graph with loop constraints; each keyframe's scale is taken from the ratio of translation norms before and after.
  - Gaussian update: centres and rotations are transformed, then the map is retrained for 100 iterations on historical keyframes and pruned by contribution score.
  - Rationale: "Directly retraining the Gaussian Map with corrected poses may not converge effectively."
  - No loop-closure on/off ablation is reported.

  — [VINGS-Mono](https://arxiv.org/abs/2501.08286)
- **Non-Gaussian references for the correction step:**
  - LDSO uses BoW on corner-biased DSO points. Sim(3) loop constraints come from pose-only BA plus point-cloud alignment, fused with the window's co-visibility graph. — [LDSO](https://arxiv.org/abs/1808.01111)
  - VINS-Mono uses DBoW2, feature-level relocalisation, a 4-DoF pose graph with Huber on loop edges only, and keyframe downsampling that keeps every keyframe with a loop. — [VINS-Mono](https://arxiv.org/abs/1708.03852)
- VGGT-GS SLAM (abstract only) uses "Gaussian-native alignment (GNA) for camera-anchored scale refinement between sequential submaps and verification of loop-closure candidates", inside "submap differentiable bundle adjustment that jointly refines camera poses and a 3D Gaussian map". **[pre, Sep 2026]** — [VGGT-GS SLAM](https://arxiv.org/abs/2609.19628)

### Inferences
- **Taxonomy of map updates after a correction,** combining C §2 and the above:
  1. Rigid per submap: LoopSplat, Loopy-SLAM, LightSplat.
  2. Rigid per Gaussian, anchored to a keyframe: GLC-SLAM (creating keyframe), 2DGS-SLAM (closest-observing keyframe), VINGS-Mono (highest-contribution keyframe), Photo-SLAM / HI-SLAM2 (Sim(3)).
  3. Depth-aware non-rigid: Splat-SLAM, GLORIE-SLAM.
  4. Elastic neural points: PIN-SLAM.
  5. De-integrate and re-integrate: BundleFusion.
  6. Partial retraining: GO-SLAM; VINGS-Mono's 100 iterations.

  The reported PSNR gains come from steps 2–6, not from the pose-graph step (Splat-SLAM +3.3 dB on office0; Zhu et al. in C).
- **What transfers to this project.** The project corrects poses and then trains from scratch with frozen cameras, so it never has to move an existing map; VINGS-Mono's warning supports that choice over retraining a drift-trained map. Two ideas transfer directly:
  - 2DGS-SLAM's depth-scale-corrected loop edges: give loop edges their metric scale from observed depth, which is what the project's SIFT + depth edges already do.
  - Evaluating the map update separately from the trajectory correction.
- **If a pre-trained map were ever reused** (for example, to train once on uncorrected poses and correct afterwards), the literature default is "move Gaussians with their keyframe, then 100–2,000 iterations without densification". It is not a full retrain.

### Gaps
- None of the new systems (2DGS-SLAM, GLC-SLAM, VINGS-Mono, PIN-SLAM RGB-D) reports a same-system TUM loop on/off ablation. C §2's gap stands: LightSplat on fr1/desk is still the only such ablation.
- NGM-SLAM (coarse-to-fine submap correction plus a global BA loss) and FeatureSLAM (an offline pass that updates all Gaussians after the final pose graph) surfaced only as search snippets and were not read.
- No source gives the runtime of the Gaussian-update step itself, apart from VINGS-Mono's pairing (§5).

---

## 3. Scale drift with RGB-D: observability, Sim(3) vs SE(3), and rotation-only (4-DoF) drift models

### Takeaway
With usable depth, metric scale is observed in every frame, so RGB-D systems use SE(3) graphs and scale does not drift (B §4). What remains is a constant depth-scale *bias*, and that has the same form as WP2's injected Scale-Ln, a uniform scaling about frame 0. Scale becomes weak only where depth is far or missing: ORB-SLAM2's "far" points beyond 40 × baseline, about 3 m with the TUM configs. Sim(3) graphs are for edges without metric scale (monocular, LDSO). The standard rotation-restricted drift model is VINS-Mono's 4-DoF graph (x, y, z, yaw), justified by the gravity-observability of roll and pitch. Several systems use depth to fix only the *global* scale of otherwise scale-free geometry: 2DGS-SLAM's loop edges, and Quenzel's rescaling of a visual-only BA to the mean depth ratio.

### Cited Findings
- ORB-SLAM2: "A stereo keypoint is classified as close if its associated depth is less than 40 times the stereo/RGB-D baseline"; "far points provide accurate rotation information but weaker scale and translation information". **[PR, T-RO 2017†]** — [ORB-SLAM2](https://ar5iv.labs.arxiv.org/html/1610.06475)
- ORB-SLAM2's TUM configs set `Camera.bf: 40.0` and `ThDepth: 40.0` for TUM1/2/3. **[DOC]** — [TUM1.yaml](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM1.yaml); [TUM3.yaml](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM3.yaml)
- LDSO: inertial sensors or a stereo setup "make additional degrees of freedom observable (global scale, roll and pitch)". VINS-Mono's loop closure, by contrast, runs "pose graph optimization in 4 degrees-of-freedom". — [LDSO](https://arxiv.org/abs/1808.01111)
- **VINS-Mono's 4-DoF graph:**
  - "for monocular VINS, thanks to the addition of IMU, drift only occurs in 4 DOF, which is the 3D translation, and the rotation around the gravity direction (yaw angle). Therefore, in this paper, we choose to optimize the pose graph with loop constraints in the minimum 4 DOF setting."
  - "we ignore estimating the drift-free roll and pitch states, and only perform 4-DOF pose graph optimization". Roll and pitch are taken from the VIO.
  - A sequential edge "only contains relative position … and yaw angle", with values taken from VIO. Loop edges are 4-DoF.
  - Huber is applied to loop edges only: "we do not use any robust norms for sequential edges, as these edges are extracted from VIO, which already contain sufficient outlier rejection mechanisms."
  - In a 264 m handheld AR walk "inside and outside the room" (VINS-Mobile vs Tango), the method "returns to the start point" and "The drift in total trajectory is eliminated due to the 4-DOF pose graph optimization." With loop closure disabled on a MAV flying a figure-eight four times (61.97 m), final drift was 0.18 m.

  — [VINS-Mono](https://arxiv.org/abs/1708.03852)
- **Depth supplying only the global scale:**
  - 2DGS-SLAM: MASt3R loop relative poses are "scale-corrected against observed depth". — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
  - Quenzel et al. Because "biased depth images may skew the trajectory and map point estimates", they first run a visual-only global BA. "After GBA, the absolute scale may have changed. Hence, we rescale the whole map s.t. the mean ratio of the triangulated and the corresponding measured distance are equal to one." Per-pixel depth correction factors are then estimated against the visual triangulation. "If we would incorporate depth measurements, the error induced by the deformation will be distributed between map, poses and depth calibration." **[PR, IROS 2017]** — [Quenzel et al. 2017](https://www.ais.uni-bonn.de/papers/IROS_2017_Quenzel.pdf)
- **Range dependence of Kinect depth:**
  - TUM measured residual depth noise of "around 1 cm until 2 m distance and around 5 cm in 4 m distance". — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
  - PrimeSense-type sensors "typically have significant depth distortion beyond two or three meters". — [Teichman et al., CLAMS, RSS 2013](https://cs.stanford.edu/people/teichman/rss2013.html)

### Inferences
- **ORB-SLAM2's close/far threshold on TUM.** Using ORB-SLAM2's rule (depth < 40 × baseline, baseline = bf / fx), the TUM configs give 40 × 40 / 517.3 ≈ 3.1 m (fr1) and 40 × 40 / 535.4 ≈ 3.0 m (fr3). This is my calculation; I did not check the code line that converts ThDepth. In desk-scale scenes most depth is under 3 m, so frame-to-frame scale is well observed and random-walk scale drift should be small. The dominant RGB-D scale error is the constant calibration factor (§4).
- **Scale correction is bounded by the depth-scale accuracy.** WP2's Scale-Ln and a depth-scale bias are the same transform, a uniform scaling. So a depth-referenced scale fit returns the trajectory to the *depth's* scale, not to mocap's, and the best-case residual equals the depth bias whatever drift was injected. With the project's measured disagreements (fr1 ≈ 1.5 %, fr3 ≈ 0.4 %) and L4 drift of 1.62 % / 1.15 %:
  - fr1: best-case residual ≈ 1.5 %, an improvement of only ≈ 7 %;
  - fr3: best-case residual ≈ 0.4 %, an improvement of ≈ 65 %;
  - Clean input: the same fit moves the trajectory by the bias itself. The observed 2.3 cm shift on clean fr1 is this effect.

  A defensible gate is to apply a scale correction only when |ŝ − 1| clearly exceeds the depth-scale uncertainty of that scene. On fr1 that rules out correcting L4 scale.
- **A rotation-only drift fit is the drift-model counterpart of VINS-Mono's 4-DoF graph.** VINS-Mono restricts the degrees of freedom because gravity makes roll and pitch observable. In this project the restriction is justified by the *injected* model (yaw about the vertical), not by a sensor. On real handheld RGB-D data without an IMU, roll and pitch also drift (B §1: drift DoF equal the gauge DoF), so the yaw-only model should be described as a prior matched to the benchmark's degradation, not as a physical observability fact.
- **The cost of the yaw-only fit on clean inputs** (0.17 / 0.69 cm shift) is the false-positive price of estimating a drift parameter that is truly zero. As in B §3(e), a significance test on the fitted yaw rate, or shrinking it toward zero, is the standard way to make the fit return zero on clean input.
- **A Sim(3) graph for RGB-D only makes sense if the depth scale is distrusted.** Then scale becomes a gauge and has to come from an external reference. Under this project's protocol (reference poses only at evaluation) the only external scale is the input itself, so Sim(3) does not help.

### Gaps
- No paper found uses a Sim(3) graph in RGB-D SLAM specifically to absorb a depth-scale bias, and none measures scale *drift* (as opposed to bias) of RGB-D odometry on TUM.
- No source discusses yaw-only drift models for camera-only (no-IMU) RGB-D systems. The 4-DoF literature is all visual-inertial.

---

## 4. TUM RGB-D depth-scale and calibration issues (especially Freiburg 1) and how SLAM papers handle them

### Takeaway
TUM found that raw Kinect depth values "do not exactly match the real depth … but have slightly different scale", where the reference depth came from a checkerboard seen by the *calibrated RGB camera*. It then pre-scaled fr1 by 1.035 and fr2 by 1.031 (fr3: 1.000). Even so:
- ORB-SLAM2 reports a 4 % scale bias on fr2 and its TUM2 config divides by 5208 instead of 5000;
- RTAB-Map scales its maps to ground truth, and BAD SLAM optimises intrinsics and depth deformation (both in C);
- online depth calibration on fr3/long_office_household moved ATE from 3.35 to 2.34 cm, though the authors are unsure of the cause.

So a residual depth-vs-mocap scale disagreement of 0.4–1.5 % is within the documented range for these sensors. There is also an fr1-specific ambiguity in how the pre-registered depth maps to rays:
- the depth was registered to the colour grid with the Kinect's *factory* calibration;
- TUM recommends ROS-default intrinsics *without* undistortion for depth;
- this project undistorts the depth with TUM's colour calibration.

### Cited Findings
- **Sturm et al. 2012 (TUM benchmark paper)** **[PR, IROS 2012]** — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
  - Two different Kinects were used, "one for the 'fr1' sequences, and a different sensor for the 'fr2'".
  - Registration: the OpenNI driver registers depth to colour "by projecting the depth image to 3D and subsequently back-projecting it into the view of the color camera"; it "uses for this registration the factory calibration stored on the internal memory".
  - Intrinsics were estimated with OpenCV from checkerboard sequences (8 × 6 board with 20 mm squares; 8 × 7 board with 108 mm squares).
  - Depth validation: depth at "four distinct points on the checkerboard" was compared with "the real depth as computed by the checkerboard detector from the calibrated RGB camera". The two Kinects "do not exactly match the real depth … but have slightly different scale". The correction factor (Table II: ds = 1.035 for fr1, 1.031 for fr2) was "applied … already to the dataset".
  - Mocap accuracy: a 2 m rod's length had a standard deviation of 1.96 mm over the 7 × 7 m area. Marker-model fit was 0.60 mm (fr1) and 0.86 mm (fr2), implying orientation errors of about 0.34° and 0.49°, i.e. 30 mm and 43 mm at 5 m. "the pose estimates of the motion capture system cannot directly be used to generate (or evaluate) highly accurate 3D models of the scene."
  - Mocap-to-optical-frame calibration residual: 3.25 mm (fr1) and 4.03 mm (fr2).
  - Timing: mocap poses were "approximately 20 ms earlier than the color images" (corrected in the dataset). "the depth images arrive on average around 20 ms later than the color images" (timestamps left unmodified; `associate.py` provided).
  - The colour camera has a rolling shutter and automatic exposure.
  - ATE uses Horn's closed-form *rigid-body* alignment (no scale).
- **TUM file-format page** **[DOC]** — [TUM file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats)
  - Colour intrinsics:

    | Camera | fx | fy | cx | cy | d0–d4 |
    |---|---|---|---|---|---|
    | ROS default | 525.0 | 525.0 | 319.5 | 239.5 | none |
    | fr1 RGB | 517.3 | 516.5 | 318.6 | 255.3 | 0.2624, −0.9531, −0.0054, 0.0026, 1.1633 |
    | fr2 RGB | 520.9 | 521.0 | 325.1 | 249.7 | 0.2312, −0.7849, −0.0033, −0.0001, 0.9172 |
    | fr3 RGB | 535.4 | 539.2 | 320.1 | 247.6 | all zero |

  - "both the color and IR images of the Freiburg 3 sequences have already been undistorted, therefore the distortion parameters are all zero."
  - Depth correction factors 1.035 / 1.031 / 1.000. "We already pre-scaled the depth images of all sequences accordingly". Depth PNG scale is 5000 per metre.
  - "The color and depth images are already pre-registered using the OpenNI driver from PrimeSense, i.e., the pixels in the color and depth images correspond already 1:1."
  - "We recommend to use the ROS default parameter set (i.e., without undistortion), as undistortion of the pre-registered depth images is not trivial."
- **ORB-SLAM2 per-dataset settings** **[DOC]** — [TUM1.yaml](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM1.yaml); [TUM2.yaml](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM2.yaml); [TUM3.yaml](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM3.yaml)

  | Config | fx / fy / cx / cy | Distortion | DepthMapFactor |
  |---|---|---|---|
  | TUM1 | 517.306 / 516.469 / 318.643 / 255.314 | k1 0.262383, k2 −0.953104, p1 −0.005358, p2 0.002628, k3 1.163314 | 5000.0 |
  | TUM2 | 520.909 / 521.007 / 325.141 / 249.702 | calibrated | **5208.0** |
  | TUM3 | 535.4 / 539.2 / 320.1 / 247.6 | zero | 5000.0 |

- ORB-SLAM2's paper says the "depthmaps for freiburg2 sequences have a 4% scale bias, probably coming from miscalibration", which the authors "have compensated in our runs". The paper does not say how, and its TUM table is labelled "Translation RMSE" without stating the alignment. — [ORB-SLAM2](https://ar5iv.labs.arxiv.org/html/1610.06475)
- **Quenzel et al. 2017** — [Quenzel et al. 2017](https://www.ais.uni-bonn.de/papers/IROS_2017_Quenzel.pdf)
  - "the factory calibration exhibits a static deformation".
  - Causes listed include wrong camera calibration parameters, which "degrade the depth quality especially further away from the principal point", and "Different exposure and capture times of the cameras".
  - Tested on TUM fr3/long_office_household, described as an Xtion sequence, with factory intrinsics. ATE: 3.350 cm uncalibrated, 2.339 cm with their calibration, 4.460 cm with CLAMS.
  - Caveat from the authors: "the small reduction of the ATE from 3.3 cm down to 2.3 cm is not necessarily due to the depth calibration, but may stem from the frequent application of GBA."
- Already in C §1 (pointers only): BAD SLAM's intrinsics + depth-deformation optimisation (fr1/desk 3.6 → 1.7 cm) and its attribution of TUM difficulties to rolling shutter, RGB-depth asynchrony and depth distortion; RTAB-Map's TUM numbers "presented with the map scaled to minimize the error against the ground truth".
- **This project's fr1 preparation** **[PROJ]** — [s03_10_prepare_scene.py](<F:/ETH/Vision Algorithm/WP2/vamr_scripts/wp2v2_for_wp4/scripts/s03_10_prepare_scene.py>); [fr1_clean transforms.json](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/data/tool/data/pkg/fr1/fr1_clean/train/transforms.json>)
  - RGB *and* depth are undistorted with the TUM fr1 colour calibration, via `getOptimalNewCameraMatrix(K, D, (640,480), alpha=0)` and `initUndistortRectifyMap`; RGB is resampled with INTER_LINEAR, depth with INTER_NEAREST.
  - Depth scale is left unchanged (5000 = 1 m). The code records the assumption "TUM fr1 depth is registered to the raw colour pixel grid, so the same map is applied".
  - Resulting fr1 camera: PINHOLE, fl_x 546.755, fl_y 543.087, cx 320.084, cy 251.855, 639 × 479.
  - fr3 frames are byte copies of the TUM files, PINHOLE 535.4 / 539.2 / 320.1 / 247.6, 640 × 480.

### Inferences
- **fr1 has two published pixel-to-ray models for depth.** (A) is TUM's recommended ROS default: 525 / 525 / 319.5 / 239.5 on raw pixels, no undistortion. (B) is TUM's calibrated colour model with distortion, used by ORB-SLAM2 and, through undistortion, by this project. My computation (pure-Python inverse distortion on a 4-px grid; script in the session scratchpad at `F:\Temp\claude\s\844278073277\scratchpad\calc\rays2.py`, which may be cleared):
  - Ratio of lateral (x, y) coordinates, B vs A, by normalised radius: 1.027 at 0.1–0.2, 1.007 at 0.2–0.3, 0.998 at 0.3–0.4, 0.991–0.993 at 0.4–0.7 (the 0–0.1 bin, 1.078, is dominated by the principal-point offset).
  - Single least-squares lateral scale B/A over the whole image: 0.991.
  - A 15.8 px offset in cy (255.3 vs 239.5), about 1.75° of vertical ray tilt.

  The factory registration that produced the depth grid is undocumented, so neither model can be confirmed. A ~1 % lateral-scale disagreement plus a ~1.75° tilt is the same order as the project's 1.5 % fr1 disagreement, which makes it a candidate contributor. It is a radial warp, not a clean scale, so it cannot be the whole story. fr3 was undistorted by TUM and shows a smaller disagreement (0.4 %), which is consistent with this explanation. However, fr3's calibrated fx also differs from 525 by 2 %, so a pure focal-length explanation does not fit both scenes.
- **TUM's depth scale is tied to the RGB calibration it was measured with.** The ds factors were measured against checkerboard depth from the calibrated RGB camera. Checkerboard-pose depth scales 1:1 with the assumed focal length, so any focal-length error enters ds directly. The published depth scale is self-consistent with model B's fx, not independently tied to mocap.
- **ORB-SLAM2's fr2 adjustment is evidence of a residual bias on another TUM Kinect.** 5000 / 5208 = 0.960, i.e. ORB-SLAM2 uses fr2 depths 4.0 % smaller than the file's nominal metric depth. If their files were already pre-scaled, a 4 % residual remained after TUM's correction. The defensible summary is "TUM depth is metric to within about 1–4 %, depending on sensor", and the project's 1.5 % (fr1) and 0.4 % (fr3) sit inside that range.
- **A cheap check with no GPU.** On clean fr1, recompute the project's image + depth vs mocap scale fit with model A (raw images, 525 / 319.5 / 239.5, no undistortion of RGB or depth) and compare it with the current model B. If the 1.5 % changes materially, the bias lives in the intrinsics or registration, not in depth Z. Either way, it sets the floor for any scale-drift correction on fr1 (§3).
- **Depth timing produces a time shift, not a scale.** Depth arrives about 20 ms after colour on average (Sturm). For timestamp-associated pairs this should bias image + depth geometry by a time shift rather than a scale. The project's own diagnostic, "image-method poses about 13–17 ms early" (report §4), is of the same magnitude. I did not check the sign of the expected shift.

### Gaps
- The TUM page and paper do not say explicitly whether ds was applied by multiplying or dividing. ORB-SLAM2 does not say whether its fr2 files were pre-scaled, or that 5208 is its compensation (the config value is the evident mechanism).
- No published measurement of the residual depth-vs-mocap scale on fr1 after TUM's pre-scaling was found.
- Smisek 2011, Herrera 2012, Khoshelham & Elberink 2012 and Zhou & Koltun 2014 (SLAC) were not read. CLAMS gave only qualitative statements on the page fetched.
- I could not check whether RGB-D neural-SLAM evaluation scripts (GO-SLAM, LoopSplat, etc.) use scale-corrected (Sim(3)) alignment on TUM. The `gh` CLI is not installed and repository paths were unknown. If they do, their published RGB-D ATE would hide depth-scale bias.

---

## 5. Costs: loop detection, pose-graph optimisation and map updates vs photometric refinement

### Takeaway
On CPU, all loop and pose-graph machinery costs well under a second per event:
- VINS-Mono loop detection about 100 ms and PGO about 130 ms with a 2,000-keyframe database;
- ORB-SLAM2 essential graph about 0.3 s and full BA about 1.6 s (C).

In Gaussian systems, verification and registration dominate (LoopSplat 1.36 s per edge, Loopy-SLAM 12 s; C). Moving Gaussians or neural points is nearly free (VINGS-Mono pairing about 2 s per 1,000 frames). What costs time is re-optimising the map, from 100 to 26,000 iterations; Splat-SLAM's 2K refinement takes about 15 s. Photometric camera refinement in splatfacto adds only 6 parameters per camera, but it has to run inside every training, and (§1) it cannot address uniform scale.

### Cited Findings
- VINS-Mono timing (Intel i7-4790 at 3.6 GHz, large-scale test, keyframe database capped at 2,000): feature detector 15 ms, KLT tracker 5 ms, window optimisation 50 ms, loop detection 100 ms, pose-graph optimisation 130 ms. Motion-only VI-BA takes about 5 ms, against ">50ms" for full VIO on embedded computers. — [VINS-Mono](https://arxiv.org/abs/1708.03852)
- PIN-SLAM (KITTI, NVIDIA Quadro A4000): 0.14 s per frame (7.1 Hz); light version 0.09 s per frame (11.3 Hz). Odometry and map optimisation each take about 40 % of runtime. "When loops are detected and pose graph optimization is conducted, the run time per frame occasionally exceeds 200 ms." — [PIN-SLAM](https://arxiv.org/abs/2401.09101)
- LDSO: "loop closure only occurs very occasionally and the pose graph is running in a single thread, thus they do not affect much the computation time of the main thread". Point selection takes 21.8 ms per keyframe vs DSO's 12.6 ms (i7-4770HQ). — [LDSO](https://arxiv.org/abs/1808.01111)
- Co-SLAM on TUM: tracking 7.5 ms/iteration × 10, mapping including joint BA 19.0 ms/iteration × 20, 13.3 FPS. Replica runs at 17.4 FPS and ScanNet at 12.8 FPS. — [Co-SLAM](https://ar5iv.labs.arxiv.org/html/2304.14377)
- GLC-SLAM (Replica office0, RTX 3090): mapping 18 ms/iteration and 0.80 s/frame; tracking 16 ms/iteration and 1.07 s/frame; peak GPU 7.0 GiB. No per-module loop timing is given. — [GLC-SLAM](https://arxiv.org/abs/2409.10982)
- Splat-SLAM: 1.24 FPS on Replica room0 (RTX 3090, sequential tracking and mapping). The 2K-iteration final refinement takes about 15 s; 26K iterations are used on TUM and ScanNet. — [Splat-SLAM](https://arxiv.org/abs/2405.16544)
- 2DGS-SLAM: 0.92 FPS on ScanNet scene0000 (5,578 frames), 10.8 GB peak GPU, reported as about 6–7× faster than Loopy-SLAM and LoopSplat. — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
- VINGS-Mono: Gaussian–pose pairing "takes approximately two seconds for one thousand frames", plus a 100-iteration retrain. No PGO time is given. — [VINGS-Mono](https://arxiv.org/abs/2501.08286)
- Quenzel online depth calibration: "less than 0.5 s" per calibration on an i7-6700HQ. — [Quenzel et al. 2017](https://www.ais.uni-bonn.de/papers/IROS_2017_Quenzel.pdf)
- nerfstudio camera optimiser: one 6-vector per camera, optimised by Adam inside the normal 30,000-step splatfacto run. — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py); [method_configs.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/configs/method_configs.py)
- In C (pointers): ORB-SLAM2 loop fusion about 298 ms, essential graph about 282 ms, full BA about 1.64 s; LoopSplat 1.36 s per edge vs 12.0 s with FPFH + ICP; Loopy-SLAM about 12 s per registration; DVO-SLAM map update 135 ms; Open3D optimisation about 0.003 s; COLMAP BA from priors 53 s (Kyriazis).

### Inferences
- **The correction itself is not the cost.** For this project's offline problem (186–215 frames), any explicit drift fix (real loop edges plus PGO, a yaw-rate fit, a scale fit) costs seconds of CPU time. That is two to three orders of magnitude below one splatfacto training (about 8.6 min per run, per the earlier report). The GPU budget question is how many trainings are needed to *evaluate* a correction.
- **Joint vs explicit correction, by cost and verifiability.**
  - Joint photometric refinement adds no wall-clock time per training. But the pose correction then happens inside every run (every seed and every condition re-solves the poses), it cannot be checked before training, and it is confounded with map quality.
  - An explicit correction is computed once per input, reused across seeds, and can be gated on GPU-free trajectory diagnostics before any training.

  On this axis "fix first, then (optionally) refine jointly" is the cheaper and more auditable ordering, and it is the ordering the loop-closing systems above use.

### Gaps
- No source reports the runtime of the Gaussian-update step after a loop for LoopSplat, GLC-SLAM or 2DGS-SLAM.
- No source measures splatfacto's runtime overhead with the camera optimiser on vs off. The 6-parameters-per-camera argument suggests it is negligible, but this is not measured.
