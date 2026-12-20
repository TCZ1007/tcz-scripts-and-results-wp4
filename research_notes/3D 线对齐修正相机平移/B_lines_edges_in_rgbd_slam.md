# Line- and edge-based motion estimation in visual / RGB-D odometry and SLAM (with TUM RGB-D numbers)

Notes compiled 2026-12-20. Scope: how VO / SLAM / registration systems use line segments and image edges to estimate or refine camera motion, what they report on TUM RGB-D (especially fr1/desk and fr3/long_office_household), and what is reusable in a CPU Python/OpenCV pipeline.

Conventions used below:
- "fr3/office" in almost every paper = `freiburg3_long_office_household`.
- ATE = absolute trajectory error (translation RMSE after rigid alignment), RPE = relative pose error. LC = loop closure, BA = bundle adjustment, LM = local mapping.
- **[PR]** = peer-reviewed venue confirmed from the source I read; **[pre]** = arXiv preprint or venue not verified in this session.
- Numbers were read from the papers' own PDFs (text-extracted locally) unless stated. Where a table was quoted by a third party, that is said.
- Method of reading: several PDFs could not be parsed by the fetch tool; I extracted text with `pdftotext -raw`. The Canny-VO tables come out scrambled in layout mode; the row assignment used here is the content-stream order and was cross-checked against the Canny-VO column re-printed in the EdgeVO paper (13 of 13 common sequences agree).

---

## 1. Point + line systems and rotation-decoupled (Manhattan / Atlanta world) methods: how is translation estimated once rotation is fixed, and how accurate are they?

### Takeaway
"Fix the rotation, then solve only the 3-DoF translation" is an established design (LPVO, Structure-SLAM, PlanarSLAM, ManhattanSLAM, Zhou et al. 2016, L-SLAM), and the translation step is always a small least-squares problem over *many* features — point reprojection error, plus line endpoint-to-2D-line distance, plus plane terms — never a single line. These methods get their rotation from a Manhattan frame, which is essentially unavailable on fr1/desk (1 of 613 frames has a Manhattan frame in ManhattanSLAM's own table), so their rotation trick does not transfer to this data, and on cluttered sequences they are on par with, not better than, ORB-SLAM2.

### Cited Findings

**Translation with fixed rotation — exact residuals**
- LPVO (Kim, Coltin & Kim, ICRA 2018 **[PR]**): rotation is tracked drift-free from lines (vanishing directions) and planes (surface normals) with an SO(3)-constrained mean shift; then "it estimates translation by minimizing a de-rotated reprojection error from tracked points", i.e. feature correspondences between consecutive frames are transformed into a pure translation using the known rotation, and the error "is only a function of the translational camera motion". Description taken from the authors' own summary in the L-SLAM paper — [L-SLAM, ECCV 2018](https://openaccess.thecvf.com/content_ECCV_2018/papers/Pyojin_Kim_Linear_RGB-D_SLAM_ECCV_2018_paper.pdf).
- LPVO uses tracked points *without* depth as well for the 3-DoF translation ("We newly use tracked points with no depth information to recover the 3-DoF translation"), per the paper summary surfaced by search — [LPVO paper (Sookmyung repository)](https://scholarworks.sookmyung.ac.kr/bitstream/2020.sw.sookmyung/151351/1/Low-Drift_Visual_Odometry_in_Structured_Environments_by_Decoupling_Rotational_and_Translational_Motion.pdf).
- LPVO needs "at least one plane and a pair of lines parallel to the Manhattan world axes" visible to track drift-free rotation; code is MATLAB (mexopencv, KLT tracking), MIT licence, simplified example code only — [LPVO GitHub](https://github.com/PyojinKim/LPVO).
- L-SLAM (Kim, Coltin & Kim, ECCV 2018 **[PR]**): after LPVO gives rotation and an initial translation, it measures the distance to orthogonal planes and "simultaneously update[s] the 3-DoF camera translation and the 1-D distance of the associated global planes in the map within a linear Kalman filter" — i.e. translation is corrected by *plane offsets*, not lines — [L-SLAM, ECCV 2018](https://openaccess.thecvf.com/content_ECCV_2018/papers/Pyojin_Kim_Linear_RGB-D_SLAM_ECCV_2018_paper.pdf).
- Zhou, Kneip, Rodriguez & Li, "Divide and conquer" (ACCV 2016 **[PR]**): rotation from the orthogonal structure; translation "from three simple 1D density alignment steps that can be executed in parallel" (one per Manhattan axis) — [Springer chapter abstract](https://rd.springer.com/chapter/10.1007/978-3-319-54193-8_1); ManhattanSLAM's related-work section describes it the same way ("using 1-D density alignments for translation estimation") — [ManhattanSLAM](https://arxiv.org/abs/2103.15068).
- Structure-SLAM (Li et al., RA-L accepted Aug 2020 **[PR]**, monocular): "After obtaining the rotation matrix, we use the points and line segments to estimate the 3-DoF translational motion, which requires less features than the full 6-DoF estimation"; the point term is the reprojection error e = p − π(R·P + t) and "we fix the rotation and only optimize the translation using the right half of the Jacobian matrix" — [Structure-SLAM](https://arxiv.org/abs/2008.01963).
- PlanarSLAM / "RGB-D SLAM with Structural Regularities" (Li, Yunus, Brasch, Navab & Tombari, ICRA 2021 **[PR]**): rotation from a sphere mean-shift over plane normals and vanishing directions of refined 3D lines; then "points, lines and planes are used to estimate the translation". Point term: reprojection error with R fixed. Line term: the normalised 2D line l = (a,b,c) from the detected endpoints, residual = point-to-line distance of the two *projected 3D endpoints* of the matched 3D line, e = l·π(R·P_x + t). Plane term: difference of (azimuth, elevation, distance) parameters. All terms are summed with inverse covariances and Huber losses and solved for t only — [PlanarSLAM paper](https://arxiv.org/abs/2010.07997); code GPLv3 — [PlanarSLAM GitHub](https://www.github.com/yanyan-li/PlanarSLAM).
- PlanarSLAM follows the decoupled estimate with a refinement over the local map because the decoupled step alone is clearly worse ("Ours/-wo" column, see table below) — [PlanarSLAM paper](https://arxiv.org/abs/2010.07997).
- ManhattanSLAM (Yunus, Li & Tombari **[pre: arXiv 2103.15068, venue not verified here]**): when a Manhattan frame is observed, rotation is taken drift-free from it and translation solves t = argmin Σ e_z over z ∈ {points, lines, planes}: "We fix rotation and only update the translation during the optimization process"; parallel/perpendicular plane constraints are not used for translation "since they only provide rotational information" — [ManhattanSLAM](https://arxiv.org/abs/2103.15068).

**Point + line RGB-D odometry without a Manhattan assumption**
- Lu & Song, "Robust RGB-D odometry using point and line features" (ICCV 2015 **[PR]**): 3D lines are built by sampling up to 100 points along each 2D LSD-type segment, discarding samples with no depth, back-projecting the rest with their uncertainty, RANSAC-fitting a 3D line with a Mahalanobis point-to-line distance, and rejecting the line if fewer than 60% of samples are inliers; matching uses SURF (points) and MSLD (lines); motion is from RANSAC over mixed minimal sets (3 points / 3 lines / 1 point + 2 lines / 2 points + 1 line) followed by a maximum-likelihood refinement over all inlier points and lines — [Lu & Song ICCV 2015 PDF](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf), [CVF page](https://openaccess.thecvf.com/content_iccv_2015/html/Lu_Robust_RGB-D_Odometry_ICCV_2015_paper.html).
- Lu & Song TUM fr1 results (frame-to-frame VO, no LC), RPE RMSE per frame — fr1/desk: Kpoint 11.7 mm / 0.73°, Edge (Tykkälä-type edge VO as cited by them) 8.6 mm / 0.70°, PLVO 10.8 mm / 0.60°; fr1/desk2: 17.6 / 8.9 / 11.5 mm; fr1/xyz: 5.8 / 4.7 / 5.3 mm. Per second: fr1/desk PLVO 39 mm vs DVO 30 mm (DVO is better on fr1/desk); weighted mean over fr1: PLVO 43 mm/s vs DVO 58 mm/s — [Lu & Song ICCV 2015 PDF](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf).
- Proença & Gao, "Probabilistic RGB-D odometry based on points, lines and planes under depth uncertainty" (**[pre]** arXiv v3, Jan 2018): fr1/desk RPE per second — points 34 mm / 2.4°, points+lines 30 mm / 2.2°, points+planes 28 mm / 1.9°, all 23 mm / 1.7°; fr1/desk ATE — points 64 mm, points+lines 53 mm, points+planes 50 mm, all 40 mm (odometry only, no map optimisation or LC) — [Proença & Gao](https://arxiv.org/abs/1706.04034).
- SPLODE (Proença & Gao **[pre: arXiv 1708.02837]**): fr1/desk RPE per second — points 32 mm / 2.4°, lines only 41 mm / 2.2°, all 29 mm; line-only odometry with three 3D-line fitting schemes gives 42 / 41 / 40 mm (direct endpoint back-projection / RANSAC Euclidean / RANSAC Mahalanobis), i.e. the fitting scheme barely matters on fr1/desk — [SPLODE](https://arxiv.org/abs/1708.02837).
- "Point-line-based RGB-D SLAM and bundle adjustment uncertainty analysis" (**[pre]** arXiv 2102.07110; ORB-SLAM2 extended with LSD + LBD lines, relocalisation and loop closing kept): ATE fr3/office 0.010 m (ORB-SLAM2 0.010, PL-SLAM 0.020, ElasticFusion 0.017, DVO-SLAM 0.035), fr1/desk2 0.022 (ORB-SLAM2 0.024), fr1/xyz 0.009 (0.010), fr1/room 0.030 (0.059), fr1/360 0.068 (0.228). Mean tracking time rises from 53–61 ms (ORB-SLAM2) to 72–83 ms — [arXiv 2102.07110](https://arxiv.org/abs/2102.07110).
- PL-SLAM (Pumarola et al., ICRA 2017 **[PR]**, *monocular*, keyframe trajectory, similarity-aligned, loop closing on): f3 long office 1.97 cm vs ORB-SLAM 4.05 cm; f1 xyz 1.21 vs 1.38 cm; a line-only initialisation variant gives 5.33 cm on f3 long office. Runs ~20 fps — [PL-SLAM ICRA 2017 PDF](http://www.iri.upc.edu/people/fmoreno/Publications/2017/pdf/Pumarola_icra2017.pdf).

**Accuracy of Manhattan-world methods on TUM (ATE RMSE, m; global BA / LC disabled for ORB-SLAM2-type baselines in both tables)**

From the PlanarSLAM paper, Table I ([source](https://arxiv.org/abs/2010.07997)); "-wo" = decoupled tracking only, no refinement; × = tracking failure:

| Sequence | PlanarSLAM | PlanarSLAM-wo | ORB-SLAM2 | PS-SLAM | LPVO | L-SLAM | DVO | InfiniTAM |
|---|---|---|---|---|---|---|---|---|
| fr3/snot-far | 0.022 | 0.026 | × | 0.020 | 0.075 | 0.141 | 0.213 | 0.037 |
| fr3/snot-near | 0.025 | × | × | 0.013 | 0.080 | 0.066 | 0.076 | 0.022 |
| fr3/cabinet | 0.035 | 0.057 | 0.075 | 0.067 | 0.520 | 0.291 | 0.690 | 0.035 |
| fr3/large-cabinet | 0.071 | 0.813 | 0.124 | 0.079 | 0.279 | 0.140 | 0.979 | 0.512 |

From the ManhattanSLAM paper, Table I ([source](https://arxiv.org/abs/2103.15068)); BA and LC of ORB-SLAM2 and SP-SLAM disabled; "MF" = number of frames in which a Manhattan frame was detected:

| Sequence | ManhattanSLAM | Structure-SLAM | PlanarSLAM ("RGBD-SLAM [12]") | ORB-SLAM2 | SP-SLAM | L-SLAM | frames total / with MF |
|---|---|---|---|---|---|---|---|
| fr1/xyz | 0.010 | × | × | 0.010 | 0.010 | – | 798 / 1 |
| **fr1/desk** | **0.027** | × | × | **0.022** | 0.026 | – | **613 / 1** |
| fr2/xyz | 0.008 | × | × | 0.009 | 0.009 | – | 3669 / 0 |
| fr2/desk | 0.037 | × | × | 0.040 | 0.025 | – | 2965 / 26 |
| fr3/s-nt-far | 0.040 | 0.281 | 0.022 | × | 0.031 | 0.141 | 793 / 688 |
| fr3/s-t-near | 0.012 | 0.014 | – | 0.011 | 0.010 | 0.156 | 1056 / 564 |
| fr3/cabinet | 0.023 | – | 0.035 | × | × | 0.291 | 1111 / 985 |

- "In the fr1 and fr2 sequences where scenes are cluttered and contain few or no MFs, MW-based methods S-SLAM, RGBD-SLAM and L-SLAM cannot track as they need an MF for every frame" — [ManhattanSLAM](https://arxiv.org/abs/2103.15068).
- "As depth data in the TUM RGB-D sequences is captured from real-world scenes, it is not as accurate as sequences from the ICL-NUIM dataset. Hence, MW-based methods suffer due to noisy surface normals" — [ManhattanSLAM](https://arxiv.org/abs/2103.15068).
- Manhattan methods "usually need two planes, or alternatively, one plane and a vanishing direction to be visible at all times to estimate a good Manhattan frame" — [PlanarSLAM paper](https://arxiv.org/abs/2010.07997).
- L-SLAM's own TUM table covers only structured fr3 sequences (e.g. fr3/str_tex_far: ORB-SLAM2 0.024, LPVO 0.174, L-SLAM 0.212 — point-based is far better when texture is present) and no fr1/desk or fr3/office — [L-SLAM, ECCV 2018](https://openaccess.thecvf.com/content_ECCV_2018/papers/Pyojin_Kim_Linear_RGB-D_SLAM_ECCV_2018_paper.pdf).
- Typical cost: PlanarSLAM tracking takes 43.7 ms mean per frame on TUM RGB-D on an i7-8700 CPU without GPU (mean per step: feature extraction 20.5 ms, rotation 3.0 ms, translation 5.4 ms, refinement 13.1 ms) — [PlanarSLAM paper](https://arxiv.org/abs/2010.07997).

### Inferences
- (Inference) No surveyed system corrects translation from *one* sharp line. Every "rotation first, then translation" method solves t from tens to hundreds of point/line/plane residuals with a robust loss. This matches the geometry: with rotation fixed, a 3D line whose image is a 2D line constrains only the component of the camera translation normal to the line's interpretation plane (the plane through the camera centre and the 3D line); moving the camera anywhere within that plane leaves the projected line unchanged. One line therefore gives 1 of 3 translation DoF; at least three lines with linearly independent interpretation-plane normals (or lines plus points) are needed. Lu & Song's choice of 3 line matches as a minimal set ([source](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)) is consistent with this.
- (Inference) The residual that would implement the user's idea already exists in PlanarSLAM / Structure-SLAM / ManhattanSLAM: point-to-line distance between a detected 2D line and the projected endpoints (or sampled points) of a 3D line, optimised over t only. It is a few lines of code on top of a 3D line fitted from depth (Lu & Song sampling + RANSAC).
- (Inference) The Manhattan route to a drift-free rotation is not usable on fr1/desk (1/613 MF frames) and was not evaluated by these authors on fr3/long_office_household; a rotation-first scheme on this data must get rotation from somewhere else (e.g. feature-based relative rotation), and any residual rotation error leaks directly into the translation solve: 1° of rotation error is ≈ 9 px at f ≈ 535 px, which at 1 m depth is indistinguishable from ≈ 1.7 cm of lateral translation (own arithmetic from the stated focal length).
- (Inference) On texture-rich, cluttered sequences such as fr1/desk and fr3/office, adding lines to a point system changes ATE by millimetres at most (fr3/office 0.010 vs 0.010; fr1/desk2 0.022 vs 0.024 in arXiv 2102.07110; fr1/desk RPE 34 → 30 mm/s in Proença & Gao). The large gains from lines/planes are on low-texture sequences (fr3/cabinet, structure_notexture).

### Gaps
- I did not open the LPVO paper PDF itself (the mirror failed with a TLS error and the repository link returned an HTML stub); the translation formulation is quoted from the authors' L-SLAM summary and README, not from the LPVO equations. LPVO/OPVO numbers on fr1/desk or fr3/office were not found (their evaluations target structured scenes).
- The Zhou et al. 2016 full text (accuracy numbers, exact 1-D density alignment procedure) was not accessible; only the abstract-level description is cited.
- PL-SLAM (Gomez-Ojeda et al. 2019, stereo), PL-VO and PL-VINS were not read in this session. From background knowledge they are stereo / visual-inertial systems evaluated on EuRoC/KITTI rather than TUM RGB-D, so they likely contribute no fr1/desk or fr3/office numbers — unverified.
- No Manhattan-frame availability figure was found for fr3/long_office_household.
- Atlanta-world methods were not covered.

---

## 2. Edge-based direct alignment (D-EA, REVO, RESLAM, Canny-VO, EdgeVO, Edge SLAM): residuals, convergence basin, robustness, and how depth at edges is used

### Takeaway
All RGB-D edge methods do the same thing the user proposes, at pixel level and for thousands of edge pixels: back-project Canny edge pixels of a reference frame with sensor depth, reproject them into the current frame and minimise the distance to the nearest detected edge, read from a precomputed distance transform (or nearest-neighbour field). They have a larger convergence basin and better illumination robustness than photometric alignment, but they are explicitly reported to be weaker than ORB features on the blurred, rolling-shutter fr1 sequences, and they are biased or unobservable when edges are few, clustered, or all parallel.

### Cited Findings

**Residual and optimisation**
- D-EA (Kuse & Shen, ICRA 2016 **[PR]**): direct edge alignment for 6-DoF tracking; "We propose to use the Distance Transform in the energy formulation which can significantly extend the influence of the edges for tracking"; the non-differentiable cost is handled with a sub-gradient method; 30 Hz single-threaded; comparable to the previous method under nominal conditions and better under large motion; photo-consistency methods are described as having a much smaller convergence basin and being sensitive to noise, illumination change and fast motion — [HKUST project page](https://uav.hkust.edu.hk/edge-based-motion-estimation/); code repository — [mpkuse/rgbd_odometry](https://github.com/mpkuse/rgbd_odometry).
- RESLAM (Schenk & Fraundorfer, ICRA 2019 **[PR]**): "we reproject the set of edge pixels with a valid depth E_i from F_i to F_j and try to align with the closest edge detected in F_j"; because edges are detected once, the Euclidean distance to the closest edge is precomputed with the distance transform, and the residual of an edge pixel is E = D_j(τ(ξ_ji, p_i, Z_i(p_i))), i.e. the DT value at the reprojected position, minimised with a Huber loss in a 3-level coarse-to-fine scheme at up to 640×480 — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf).
- RESLAM adds a sliding-window optimisation over keyframes that refines edge depths, poses and intrinsics, plus Fern-based loop closure with an edge-based verification and relocalisation; implemented in C++ "using OpenCV for edge detection, distance transform computation"; 30–35 Hz on an i7-4790 CPU — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf).
- RESLAM initialisation matters: "simply starting with identity can result in slow convergence speeds, convergence to a local minimum or low accuracy", so five motion hypotheses (no motion from last KF / last frame, constant, double, half velocity) are evaluated and the lowest-cost one is used — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf).
- Canny-VO (Zhou, Li & Kneip, IEEE T-RO **[PR]**, arXiv 2012.08228): 3D–2D edge alignment where the Euclidean distance field (EDF) is replaced by approximate nearest-neighbour fields (ANNF) and *oriented* nearest-neighbour fields (ONNF, separate fields per gradient-orientation bin). The residual is the point-to-tangent distance: the vector to the nearest edge point projected onto the local gradient direction of the model point (the 2D analogue of point-to-plane ICP). Residuals are weighted by a learned probabilistic sensor model (a t-distribution fits best) — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Canny-VO on orientation: ONNF is "less affected by ambiguous associations arising from nearby edges: the distance to the region of attraction of neighbouring edges in the oriented distance field is much larger than in the non-oriented case", which "provoke[s] an enlargement of the convergence basin"; it also removes the registration bias that distance-field methods show when the model is only partially observed — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Canny-VO uses 10³–10⁴ edge points per reference frame, no windowed BA, a separate reference-frame preparation thread at 10 Hz, and reaches ≈ 25 Hz with three pyramid levels on a Core i7-4770 — [Canny-VO](https://arxiv.org/abs/2012.08228). It is not open-source according to the EdgeVO authors — [EdgeVO](https://arxiv.org/abs/2302.09493).
- EdgeVO (**[pre]** arXiv 2302.09493, Feb 2023): keeps only a small, spatially spread subset of edges per keyframe chosen by a sub-matrix (information) selection with partitioning, removes outliers by appearance similarity, jointly refines inverse depths of active edges in local mapping; ≈ 80 Hz on an i5-8400 — [EdgeVO](https://arxiv.org/abs/2302.09493).
- REVO (Schenk & Fraundorfer, IROS 2017 **[PR]**) is the VO predecessor of RESLAM, with Canny or machine-learned (SE, HED) edges; its BMVC 2017 **[PR]** extension adds an ICP point-to-plane depth term (E+D) and optimisation over spatially close reference frames (E+D+Opt) — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf), [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf).
- Edge SLAM (Maity et al. **[pre: arXiv 1901.04210]**) is *monocular*: it tracks edge points with bi-directional optical flow and refines with three-view geometry, so it is not a 3D–2D depth-based alignment; on fr3/str_notex_far it reports 6.71 cm ATE where ORB-SLAM cannot initialise, and loop closing reduced one example from 9.5 cm to 1.75 cm — [Edge SLAM](https://arxiv.org/abs/1901.04210).

**Convergence basin and large inter-frame motion**
- "Through our experiments we found that edge-based methods have a larger convergence basis than direct ones", and feature-based ORB-SLAM2 and DVO "drop severely when increasing inter-frame motion" — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- Frame-skipping experiment on fr1/desk (frame-to-frame VO, ATE m / RPE m/s) — [REVO IROS 2017, Table III](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf):

| fr1/desk | DVO | ORB-SLAM2 | D-EA | REVO Canny | REVO SE | REVO HED |
|---|---|---|---|---|---|---|
| every 2nd frame (15 fps): ATE | 0.510 | 0.248 | 0.407 | 0.087 | 0.179 | 0.083 |
| every 2nd frame: RPE m/s | 0.268 | 0.095 | 0.202 | 0.040 | 0.099 | 0.042 |
| every 3rd frame (10 fps): ATE | 0.611 | 0.452 | 0.654 | 0.214 | 0.984 | 1.647 |
| every 3rd frame: RPE m/s | 0.396 | 0.128 | 0.200 | 0.111 | 0.382 | 0.603 |

- On fr1/desk2 at every third frame all methods exceed 1 m ATE, "which we attribute to the rapid motion changes not being sufficiently covered at 10 fps" — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).

**Illumination, blur, rolling shutter**
- Edges are "more stable under varying lighting conditions than raw intensity values"; REVO's advantage over DVO is attributed "to the edges being more stable under changing lighting conditions" — [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf), [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- Lu & Song's point+line odometry beats keypoint-only and DVO under both constant and varying lighting in their corridor tests — [Lu & Song ICCV 2015 PDF](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf).
- Blur hurts edge alignment specifically on fr1: "Since edge alignment methods rely on accurate Canny edge detections, it is not surprising to see [ORB-SLAM2] performs better on several sequences in freiburg 1, in which significant image blur due to aggressive rotations occurs. This problem would be less apparent if using a more advanced device, e.g. Kinect V2, which is equipped with a global shutter RGB camera" — [Canny-VO](https://arxiv.org/abs/2012.08228).
- On a blurred fr1/desk frame, "especially Canny shows many double detections at blurry edges, while the learning-based methods [SE, HED] still deliver clear contours"; machine-learned edges were best in 16 of 21 scores — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- A new reference frame's 3D edge map "might be not accurate enough because of low-quality depth measurements (e.g. by reflective surfaces) or inaccurate Canny edge detections (e.g. caused by image blur). The successive tracking is possibly affected" — [Canny-VO](https://arxiv.org/abs/2012.08228).

**How depth at edges is handled**
- Canny-VO: for each edge pixel "a local patch (5 × 5 pixels) is visited and the smallest depth is selected in the case of a depth discontinuity", so that "we always retrieve the foreground pixel despite possible misalignments caused by extrinsic calibration errors (between the depth camera and the RGB camera) or asynchronous measurements (RGB and depth) under motion"; depths in the patch are sorted and clustered and the pixel depth is replaced by a nearer cluster centre if one exists — [Canny-VO](https://arxiv.org/abs/2012.08228).
- REVO: "depth measurements at borders with strong depth jumps are often noisy and can give near or far values. If only edges at strong depth jumps are detected this might be problematic. However, in practice this is not an issue because most of the edges are detected on planar surfaces (walls, tables,..) or at very small depth jumps, where the measurements are typically correct. Further, the influence of edges with a wrong depth is down-weighted during the optimization" — [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf).
- EdgeVO: "the edges without depth information are culled since they cannot be directly used for re-projection", then only edges above Canny's high gradient threshold are kept — [EdgeVO](https://arxiv.org/abs/2302.09493).
- RESLAM: only edges with valid depth are used; the edge depths are refined afterwards in the sliding window; alignment failure (too few valid edges or high mean reprojection error) occurs with "very aggressive motions or reflective or sunlit surfaces, where no depth can be estimated" — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf).
- Line-segment systems: "lines tend to be detected on depth discontinuities, where noise is more severe", and endpoints' depth pixels "are noisy, may be missing or correspond instead to the background, for lines tend to be detected on the object contours where depth is discontinuous"; hence 3D lines are fitted by RANSAC over depth samples along the segment rather than from the two endpoints — [Proença & Gao](https://arxiv.org/abs/1706.04034), [SPLODE](https://arxiv.org/abs/1708.02837), [Lu & Song ICCV 2015 PDF](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf).

**Degenerate / ambiguous structure**
- On fr3/structure_texture_near, edge alignment fails because of "an ambiguous structure. Only one edge is detected in the conjunction of two planes with homogeneous color, which notably leads to a tracking failure, as at least one degree of freedom of the motion simply becomes unobservable" — [Canny-VO](https://arxiv.org/abs/2012.08228).
- "Parts of a scene that show a high concentration of features or edges such as a keyboard on a white desk or a poster on wall, typically introduce bias in the motion estimates due to uneven spatial distribution" — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- EdgeVO motivates edge selection by the same effect: "too many edges and uneven distribution may lead to unstable optimization values" — [EdgeVO](https://arxiv.org/abs/2302.09493).

### Inferences
- (Inference) The user's "align a sharp reprojected 3D line to the image line" is a sparse special case of 3D–2D edge alignment. The mature form of the residual is Canny-VO's: signed distance to the nearest image edge *of similar orientation*, measured along the edge normal, with a robust (t-distribution / Huber) weight. Restricting to translation only is trivial (drop the rotational columns of the Jacobian), exactly as in PlanarSLAM/Structure-SLAM.
- (Inference) With a pose that is already within ~2 cm / ~1° (a few pixels to ~10 px of reprojection error at 0.5–3 m), the starting point is well inside the basin of a distance-transform residual, so the convergence-basin weakness shown by the frame-skipping table is less relevant to *refinement* than to tracking. The relevant limit is instead the accuracy floor of edge alignment on this sensor (next section): the published edge-only systems are *less* accurate than ORB features on fr1/desk, so a pure edge refinement is not expected to beat a good point-based pose there without local mapping / multi-frame optimisation.
- (Inference) Picking edges "on planar surfaces or small depth jumps" (texture edges: posters, book covers, keyboard lettering, desk-top markings) and avoiding occluding contours is what REVO relies on implicitly; an explicit filter (reject edge pixels whose 5×5 depth patch is bimodal, or take the foreground cluster as Canny-VO does) is the documented remedy for depth holes and foreground/background mixing.
- (Inference) Dominant parallel line directions (desk edge, monitor frame, keyboard rows) leave translation along those directions weakly constrained; orientation-binned residuals (ONNF) help with wrong associations between neighbouring parallel edges but do not restore the missing DoF. A spread of edge orientations and image positions is needed, as EdgeVO's selection enforces.

### Gaps
- The Kuse & Shen paper itself (IEEE Xplore) was not accessible; its own TUM table is not reproduced here. Its numbers below come from the REVO authors' re-runs.
- I found no quantitative study of edge-alignment accuracy as a function of blur length or rolling-shutter skew; statements above are qualitative.
- No paper found that isolates "translation-only edge alignment after rotation correction" on TUM; the decoupled methods in section 1 use line segments, not dense edge pixels.
- The licence of the D-EA code and of the REVO repository was not checked.

---

## 3. Reported accuracy on TUM RGB-D, especially fr1/desk and fr3/long_office_household; what is achievable with and without loop closure

### Takeaway
With global optimisation / loop closure, the best published ATE RMSE is 1.6–2.1 cm on fr1/desk and 1.0–2.2 cm on fr3/office (ORB-SLAM2, BundleFusion, BAD SLAM, ElasticFusion); without loop closure, good systems reach about 1.6–3 cm on fr1/desk and 2–3.5 cm on fr3/office, while pure edge/line odometry is at 4–6 cm and 8–13 cm. A trajectory at 2.4 cm (fr1/desk) is already within about 1 cm of the best full-SLAM results, and the dataset's rolling shutter, unsynchronised depth and depth distortion are cited by the BAD SLAM authors as the reason direct/dense methods cannot do better here.

### Cited Findings

**Full SLAM systems, ATE RMSE (cm), whole sequence, loop closure / global optimisation on**

| Method | type | fr1/desk | fr3/office | source |
|---|---|---|---|---|
| ORB-SLAM2 (RGB-D) | features + BA + LC | 1.6 | 1.0 | [ORB-SLAM2, Table III](https://arxiv.org/abs/1610.06475) |
| BundleFusion | sparse-then-dense global | 1.6 | 2.2 | as reported in [BAD SLAM, Table 2](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| BAD SLAM (with intrinsics + depth-deformation optimisation) | direct BA | 1.7 | 1.7 | [BAD SLAM, Table 2](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| BAD SLAM (fixed intrinsics) | direct BA | 3.6 | 2.5 | same |
| ElasticFusion | dense, map-centric | 2.0 | 1.7 | [ORB-SLAM2, Table III](https://arxiv.org/abs/1610.06475) |
| DVO-SLAM | dense + pose graph | 2.1 | 3.5 | [ORB-SLAM2, Table III](https://arxiv.org/abs/1610.06475) |
| RGB-D SLAM (Endres) | features + pose graph | 2.6 (2.3 in BAD SLAM's table) | 3.2 | [ORB-SLAM2, Table III](https://arxiv.org/abs/1610.06475); [BAD SLAM, Table 2](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| Kintinuous | dense | 3.7 | 3.0 | [ORB-SLAM2, Table III](https://arxiv.org/abs/1610.06475) |
| VoxelHashing | dense | 2.3 | 2.3 | [BAD SLAM, Table 2](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) |
| RGBDTAM | direct | – | 2.7 | as listed in [RESLAM, Table II](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf) |
| RESLAM (VO + LM + LC) | edges | – (fr1/desk2: 4.8) | 3.5 | [RESLAM, Table II](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf) |
| Point-line RGB-D SLAM (arXiv 2102.07110) | points + lines + BA + LC | – (fr1/desk2: 2.2) | 1.0 | [arXiv 2102.07110, Table II](https://arxiv.org/abs/2102.07110) |
| PL-SLAM (monocular, Sim(3)-aligned keyframes) | points + lines | – | 1.97 | [PL-SLAM ICRA 2017](http://www.iri.upc.edu/people/fmoreno/Publications/2017/pdf/Pumarola_icra2017.pdf) |

**Odometry / no loop closure, ATE RMSE (cm), whole sequence**

| Method | setting | fr1/desk | fr3/office | source |
|---|---|---|---|---|
| ORB-SLAM2 | loop modules deactivated (re-run by EdgeVO authors) | 1.6 | 2.1 | [EdgeVO, Table I](https://arxiv.org/abs/2302.09493) |
| ORB-SLAM2 | BA and LC disabled (re-run by ManhattanSLAM authors) | 2.2 | – | [ManhattanSLAM, Table I](https://arxiv.org/abs/2103.15068) |
| ORB-SLAM2 | "ORB2 (VO)" as run by REVO authors | 9.1 | – | [REVO BMVC 2017, Table 1](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf) |
| ORB-SLAM2 | tracker only (`mbOnlyTracking=true`), run by Canny-VO authors | 6.5 | 27.6 | [Canny-VO, Table IV](https://arxiv.org/abs/2012.08228) |
| ManhattanSLAM | no LC, no global BA | 2.7 | – | [ManhattanSLAM, Table I](https://arxiv.org/abs/2103.15068) |
| EdgeVO | edges, local mapping, no LC | 1.8 | 3.3 | [EdgeVO, Table I](https://arxiv.org/abs/2302.09493) |
| RESLAM | loop modules deactivated (re-run by EdgeVO authors) | 3.6 | 7.8 | [EdgeVO, Table I](https://arxiv.org/abs/2302.09493) |
| RESLAM | VO only / VO + local mapping / VO + LC | – | 13 / 7.8 / 4.2 | [RESLAM, Table II](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf) |
| REVO | edge VO | – (fr1/desk2: 8.2) | 11.0 | as listed in [RESLAM, Table II](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf) |
| REVO | edges only / depth only / E+D / E+D+Opt | 6.1 / 7.2 / 5.7 / 3.0 | – | [REVO BMVC 2017, Table 1](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf) |
| Canny-VO | EDF / ANNF / ONNF edge alignment, tracking only | 16.8 / 21.2 / 4.4 | 8.7 / 9.0 / 8.5 | [Canny-VO, Table IV](https://arxiv.org/abs/2012.08228) |
| D-EA (Kuse & Shen) | re-run by REVO authors | 16.4 | – | [REVO BMVC 2017, Table 1](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf) |
| DVO (odometry) | re-run by REVO authors | 18.3 | – | [REVO BMVC 2017, Table 1](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf) |
| ElasticFusion | numbers taken from its paper by EdgeVO | 2.0 | 1.7 | [EdgeVO, Table I](https://arxiv.org/abs/2302.09493) |
| Proença & Gao | points / +lines / +planes / all, odometry only | 6.4 / 5.3 / 5.0 / 4.0 | – | [Proença & Gao](https://arxiv.org/abs/1706.04034) |

**RPE**

| Method | fr1/desk | fr3/office | unit | source |
|---|---|---|---|---|
| ORB-SLAM2 tracker only | 0.051 / 2.39° | 0.019 / 0.91° | m/s, deg/s | [Canny-VO, Table III](https://arxiv.org/abs/2012.08228) |
| Canny-VO EDF | 0.073 / 2.97° | 0.011 / 0.53° | m/s, deg/s | same |
| Canny-VO ANNF | 0.075 / 6.31° | 0.014 / 0.70° | m/s, deg/s | same |
| Canny-VO ONNF | 0.031 / 1.92° | 0.010 / 0.50° | m/s, deg/s | same |
| REVO edges / E+D / E+D+Opt | 0.034 / 0.035 / 0.034 | – | m/s | [REVO BMVC 2017, Table 1](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf) |
| DVO / ORB2(VO) / ICP / D-EA (REVO's runs) | 0.044 / 0.062 / 0.102 / 0.107 | – | m/s | same |
| DVO / ORB2 / D-EA / REVO-Canny KF / REVO-Canny frame-to-frame | 9.9 / 8.2 / 11.4 / 10.4 / 8.5 | – | mm per frame (30 Hz) | [REVO IROS 2017, Table II](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf) |
| Kpoint / Edge / PLVO | 11.7 mm, 0.73° / 8.6 mm, 0.70° / 10.8 mm, 0.60° | – | per frame | [Lu & Song ICCV 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf) |
| PLVO vs DVO | 39 vs 30 | – | mm/s | same |
| Proença & Gao (all features, depth fusion) | 23 mm / 1.7° | – | per second | [Proença & Gao](https://arxiv.org/abs/1706.04034) |
| SPLODE points / lines / all | 32 / 41 / 29 mm (≈ 2.2–2.4°) | – | per second | [SPLODE](https://arxiv.org/abs/1708.02837) |

**Statements on the accuracy floor of this dataset**
- "all the state-of-the-art systems are very close together in terms of accuracy. Since the ATE is given in cm, the differences are often in the mm-range, which is probably below the groundtruth accuracy" — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf); REVO makes the same remark about RPE differences in the mm range — [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf).
- On TUM RGB-D "the feature-based ORB-SLAM2 outperforms all direct methods. This is likely caused by effects such as rolling shutter, asynchronous RGB and depth frames, and depth distortion"; "the camera's depth and color streams are not synchronized"; BAD SLAM's own result improves from 3.6 to 1.7 cm on fr1/desk only when intrinsics and a depth-deformation model are optimised, showing that "the depth camera's inaccurate (internal) calibration affects SLAM methods" — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf).
- Synthetic re-renderings of TUM scenes (average ATE, cm; clean → asynchronous RGB-D → rolling shutter → both): BundleFusion 0.34 → 1.10 → 1.10 → 1.48; DVO-SLAM 0.32 → 2.33 → 5.10 → 4.94; ElasticFusion 1.11 → 1.98 → 2.70 → 3.19; ORB-SLAM2 0.47 → 0.60 → 3.25 → 3.49; BAD SLAM 0.15 → 0.40 → 0.99 → 1.01. Kinect v1 shutter (first-to-last scanline) times used: ≈ 30.5 ms depth camera, ≈ 26.1 ms colour camera — [BAD SLAM, Table 3 and text](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf).
- ORB-SLAM2 authors note that freiburg2 depth maps "have a 4% scale bias, probably coming from miscalibration" which they compensated — [ORB-SLAM2](https://arxiv.org/abs/1610.06475). The benchmark page lists depth correction factors 1.035 (fr1), 1.031 (fr2), 1.000 (fr3) already applied to the released depth images, intrinsics fr1 517.3/516.5, fr3 535.4/539.2 (fr3 images already undistorted), and says depth is pre-registered 1:1 to colour — [TUM RGB-D file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats).
- Small-loop effect: REVO's optimisation over spatially close reference frames "reduces drift and closes small loops, which drastically lowers the ATE of short sequences such as fr1/rpy, fr1/desk and fr1/desk2" (fr1/desk 5.7 → 3.0 cm) but "does not reduce the RPE" — [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf).

**Conflicts between sources**
- ORB-SLAM2 "without loop closure" on fr1/desk ranges from 1.6 cm ([EdgeVO](https://arxiv.org/abs/2302.09493)) and 2.2 cm ([ManhattanSLAM](https://arxiv.org/abs/2103.15068)) to 6.5 cm ([Canny-VO](https://arxiv.org/abs/2012.08228)) and 9.1 cm ([REVO](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf)); on fr3/office from 2.1 cm (EdgeVO) to 27.6 cm (Canny-VO). The settings differ: EdgeVO and ManhattanSLAM switch off loop closing (and global BA) but keep local mapping; Canny-VO states it uses only the tracker with `mbOnlyTracking=true`. The 6–28 cm values therefore describe ORB-SLAM2 without its local map optimisation, not its normal no-LC accuracy (my reading of the stated settings).
- RESLAM on fr3/office: 3.5 cm (all modules), 7.8 cm (VO + LM) in its own paper; EdgeVO's re-run with loops off gives 7.8 cm, consistent.
- RGB-D SLAM on fr1/desk: 2.6 cm in ORB-SLAM2's table vs 2.3 cm in BAD SLAM's table.

### Inferences
- (Inference) Realistic targets on the *full* sequences: with loop closure / global BA ≈ 1.6–2 cm (fr1/desk) and ≈ 1–2 cm (fr3/office); without loop closure but with local mapping ≈ 1.6–2.7 cm (fr1/desk) and ≈ 2–3.5 cm (fr3/office); frame-to-frame or keyframe-only odometry ≈ 4–6 cm and ≈ 8–13 cm. No published line- or edge-based method beats ORB-SLAM2 on either sequence; the best edge system without LC (EdgeVO) roughly ties on fr1/desk (1.8 vs 1.6) and is worse on fr3/office (3.3 vs 2.1).
- (Inference) The project's current 2.4 cm on fr1/desk (pose graph, no LC) is in the same band as ManhattanSLAM (2.7), ORB-SLAM2 without LC/BA (2.2) and BAD SLAM with fixed intrinsics (3.6). The published numbers leave at most ≈ 0.5–0.8 cm of headroom to the best full-SLAM results (1.6–1.7 cm), and the papers attribute that floor to sensor effects, not to the choice of feature.
- (Inference) The project's fr3 subset (186 frames ≈ 18.6 s of an ≈ 87 s sequence) is not comparable to published fr3/office ATEs, which are over the whole sequence and dominated by long-loop drift (13 cm VO → 3.5 cm with LM + LC in RESLAM). On an 18 s window a 1.8 cm RMSE is not obviously good or bad relative to the literature; RPE-type numbers (Canny-VO ONNF: 0.010 m/s and 0.50°/s on the full sequence) are the more comparable reference.
- (Inference) Sensor-effect budget from the numbers given for this project and the Kinect shutter time: 26.1 ms colour readout × 0.41 m/s ≈ 1.1 cm of camera travel and × 23°/s ≈ 0.6° (≈ 5–6 px at f ≈ 535) of rotation between first and last scanline; a 20 ms colour–depth offset × 0.41 m/s ≈ 0.8 cm. These are the same size as the remaining 1.8–2.4 cm / 0.8–1.3° error, so a global-shutter single-pose model cannot be expected to remove it by better image alignment alone.
- (Inference) Published rotation numbers are RPE per second or per frame, not absolute orientation RMS, so the project's 1.3° / 0.77° absolute rotation error cannot be compared directly; the per-second rotation RPE of good systems on fr1/desk is 1.7–2.4°/s and on fr3/office 0.5–0.9°/s, which indicates fr1/desk rotation is inherently about 3–4× noisier than fr3/office for every method.

### Gaps
- No absolute-orientation (rotation ATE) numbers for fr1/desk or fr3/office were found in any of the papers read.
- No published results exist for 10 Hz sub-sampled versions of these sequences except REVO's every-third-frame fr1/desk experiment (frame-to-frame VO, no pose graph).
- The original BundleFusion, ElasticFusion and DVO-SLAM papers were not opened; their numbers are quoted from the ORB-SLAM2, BAD SLAM and RESLAM comparison tables.
- The column labelled "SLAM [4]" in REVO IROS Table II (fr1/desk ATE 0.026 m) could not be attributed with certainty (presumably ORB-SLAM2 in full SLAM mode) and is not used above.
- Ground-truth (motion-capture) accuracy and time-alignment error for these sequences were not sourced here beyond the RESLAM/REVO remark that mm-level differences are below ground-truth accuracy.
- 2023–2026 learning-based RGB-D SLAM (neural / Gaussian) trajectory numbers were out of scope and not collected. Two recent preprints surfaced by search but not read: "ROEVO: Robust Organized Edge Feature-based Visual Odometry Using RGB-D Cameras" ([arXiv 2608.09112](https://arxiv.org/pdf/2608.09112)) and "Line-Augmented cuVSLAM" ([arXiv 2610.20958](https://arxiv.org/pdf/2610.20958)).

---

## 4. Reusable tools for a Python / OpenCV CPU pipeline: detectors, descriptors / matchers, 3D line fitting from depth, libraries, licences

### Takeaway
Everything needed for a translation-only line/edge refinement is available on CPU with permissive licences: OpenCV Canny + distance transform (what RESLAM uses), OpenCV LSD or ELSED for segments, depth-sampled RANSAC 3D line fitting (Lu & Song recipe), PoseLib for point+line RANSAC and robust refinement, and LIMAP if a full line-mapping stack is wanted. The learned detectors/matchers (DeepLSD, SOLD2, GlueStick) are MIT-licensed code but GPU-oriented, and GlueStick inherits SuperPoint's non-commercial restriction; the SLAM codebases themselves are mostly GPLv3 C++ or MATLAB.

### Cited Findings

| Tool | What it gives | Licence / availability | Notes relevant here | Source |
|---|---|---|---|---|
| OpenCV `LineSegmentDetector` (LSD) | sub-pixel line segments | In OpenCV core; "Implementation has been removed from OpenCV version 3.4.6 to 3.4.15 and version 4.1.0 to 4.5.3 due original code license conflict. restored again after Computation of a NFA code published under the MIT license" | Check the installed OpenCV version; LSD is the detector used by PlanarSLAM-type systems and arXiv 2102.07110 | [OpenCV docs](https://docs.opencv.org/4.12.0/javadoc/org/opencv/imgproc/LineSegmentDetector.html) |
| OpenCV contrib `line_descriptor` (LBD `BinaryDescriptor`, `LSDDetector`) | LBD descriptors and matching | A user on OpenCV 4.1.0 got a "not implemented" error in `BinaryDescriptor`; a maintainer said the code was removed for a licence conflict | Status in current 4.x / 5.x builds not confirmed — test before relying on it | [OpenCV forum thread](https://answers.opencv.org/question/215411/error-the-functionfeature-is-not-implement) |
| OpenCV contrib `ximgproc` Fast Line Detector | segments | A forum answer suggests "Fast line detector in contrib module" as the LSD substitute | Not verified further | [OpenCV forum thread](https://answers.opencv.org/question/217613/linesegmentdetector-original-code-license-conflict) |
| ELSED (`pyelsed`) | very fast segment detector | Apache-2.0; `pip install git+https://github.com/iago-suarez/ELSED.git`; `segments, scores = pyelsed.detect(img)`; described as "the fastest line segment detector in the literature" | CPU; needs OpenCV dev libs to build | [ELSED GitHub](https://github.com/iago-suarez/ELSED) |
| DeepLSD | learned attraction/distance field + LSD-style extraction; optional refinement of *existing* segments from any detector | MIT (code and models); models `deeplsd_wireframe` (indoor) and `deeplsd_md` (generic); full install (Ceres, GFlags, GLog) needed for the refinement step | Paper: learned detectors are "highly accurate and fast, but lack robustness to noise and low illumination"; refinement reduced line localisation error by up to 32% for HAWP/TP-LSD, but "execution time … grows linearly with the number of lines, and requires running two networks" | [DeepLSD GitHub](https://github.com/cvg/DeepLSD), [DeepLSD paper (CVPR 2023)](https://arxiv.org/abs/2212.07766) |
| GlueStick | joint point + line matcher (GNN) | Code MIT, but "the SuperPoint backbone has a non-commercial license, so the overall system is non-commercial" | Trained on LSD lines; generalises to SOLD2 lines, slightly better with LSD | [GlueStick GitHub](https://github.com/cvg/GlueStick), [GlueStick paper (ICCV 2023)](https://arxiv.org/pdf/2304.02008) |
| SOLD2, LineTR, L2D2, endpoint matching (SuperPoint + NN / SuperGlue) | learned line detection / description / matching | Built into LIMAP; individual licences not checked | — | [LIMAP GitHub](https://github.com/cvg/limap) |
| LIMAP | line triangulation / mapping from posed images, point–line association, line-assisted localisation, joint point+line BA, hybrid RANSAC | BSD-3-Clause; Python 3.10–3.13; "tested on Linux, macOS and Windows"; CUDA needed for deep detectors/matchers; LBD needs separate install | Supports building the line map from depth: "each image has a corresponding depth map (e.g. from an RGB-D sensor), which can be leveraged with robust line fitting to generate the 3D line proposals"; `--use_dense_depth` option in the 7Scenes runner | [LIMAP GitHub](https://github.com/cvg/limap), [LIMAP paper](https://arxiv.org/abs/2303.17504) |
| PoseLib | minimal solvers and LO-RANSAC with robust non-linear refinement | BSD-3-Clause; Python bindings (`pip install .`; PyPI badge shown) | Line solvers p3ll, p2p1ll, p1p2ll, p2p2pl; `estimate_absolute_pose_pnpl(p2d, p3d, l2d_1, l2d_2, l3d_1, l3d_2, camera, ransac_opt, bundle_opt, initial_pose=None)` with separate point/line thresholds; losses TRIVIAL/TRUNCATED/HUBER/CAUCHY…; upright (known-gravity) solvers up2p, up1p2pl, up4pl. No known-full-rotation, translation-only solver is listed | [PoseLib GitHub](https://github.com/PoseLib/PoseLib) |
| RESLAM | edge-based RGB-D SLAM (C++; OpenCV, Eigen, Ceres, Sophus) | GPLv3; "will most likely not be developed any further"; tested on Ubuntu 15.10–17.04 | Reference implementation of DT edge residual + local mapping | [RESLAM GitHub](https://github.com/fabianschenk/RESLAM) |
| PlanarSLAM | point+line+plane RGB-D SLAM with decoupled translation step (C++) | GPLv3 | Reference for the t-only line residual | [PlanarSLAM GitHub](https://www.github.com/yanyan-li/PlanarSLAM) |
| LPVO | decoupled rotation / translation VO (MATLAB + mexopencv) | MIT; simplified example code | — | [LPVO GitHub](https://github.com/PyojinKim/LPVO) |
| Canny-VO | — | "Canny-VO is not open-sourced" | Must be re-implemented (DT / NN field with orientation bins) | [EdgeVO](https://arxiv.org/abs/2302.09493) |

**3D line fitting from depth (recipes with reported effect)**
- Sample ≤ 100 points along the 2D segment, drop samples without depth, back-project, RANSAC 3D line with Mahalanobis distance, require ≥ 60% inliers, then maximum-likelihood line fit — [Lu & Song ICCV 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf).
- Same sampling but RANSAC with plain Euclidean point-to-line distance, argued to be "more adequate to remove outliers than the Mahalanobis metric … due to the high uncertainties … at depth discontinuities", followed by weighted least squares — [Proença & Gao](https://arxiv.org/abs/1706.04034).
- Effect on fr1/desk line-only odometry is small: 42 mm/s (endpoints only) vs 41 (Euclidean RANSAC) vs 40 (Mahalanobis RANSAC); larger on fr2/large_no_loop (85 vs 74 vs 75 mm/s) where depth is sparser — [SPLODE](https://arxiv.org/abs/1708.02837).
- Proença & Gao also release a depth denoising / temporal fusion filter (`OMG_Depth_Fusion`) used before feature extraction — [Proença & Gao](https://arxiv.org/abs/1706.04034).

**Line localisation quality in pose estimation**
- LIMAP's hybrid point+line localisation (P3P, P2P1LL, P1P2LL, P3LL from PoseLib in hybrid RANSAC) improves 7Scenes from 3.3 cm / 1.08° / 73.0% (HLoc points) to 3.0 cm / 1.00° / 78.0% (median error and recall at 5 cm / 5°), and joint point-line refinement on Hypersim reduces median relative pose error from 0.188 to 0.146 — [LIMAP paper](https://arxiv.org/abs/2303.17504).
- An independent 2024 review found that learned line-segment detectors "show a significant variability to their end-parameters, leading to apparent missed or irrelevant detection" — [IPOL review of line segment detection](https://ipol.im/pub/art/2024/481).

**Runtime at 640×480 on CPU (from the SLAM papers, all on TUM)**
- REVO: tracking ≈ 9 ms per frame, distance transform ≈ 15 ms per keyframe on a desktop i7-4790 (fr1/desk, 573 frames, 57 keyframes) — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- RESLAM 30–35 Hz; Canny-VO ≈ 25 Hz; EdgeVO ≈ 80 Hz — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf), [Canny-VO](https://arxiv.org/abs/2012.08228), [EdgeVO](https://arxiv.org/abs/2302.09493).
- Adding LSD + LBD lines to ORB-SLAM2 costs ≈ 19–28 ms extra tracking time per frame — [arXiv 2102.07110](https://arxiv.org/abs/2102.07110).

### Inferences
- (Inference) The lowest-risk CPU prototype is: `cv2.Canny` on the target frame → `cv2.distanceTransform` (optionally one DT per gradient-orientation bin, after Canny-VO) → back-project selected reference edge pixels or sampled 3D line points with sensor depth → minimise robust DT residuals over t only (rotation fixed) with SciPy least squares. All pieces are BSD/Apache-type OpenCV functions; nothing GPL is needed. For ≈ 200 frames this is seconds to minutes of CPU time given the per-frame timings above.
- (Inference) For a segment-based variant, OpenCV LSD (if the installed build is ≥ 4.5.4 or a 3.4.16+ build) or ELSED for detection, the Lu & Song depth-sampling RANSAC for 3D lines, and the PlanarSLAM endpoint-to-line residual avoid the need for a line descriptor/matcher altogether when the prior pose is within a few pixels (association by proximity and orientation).
- (Inference) DeepLSD/GlueStick/SOLD2 are unnecessary for a refinement step with a good prior, cost a GPU or slow CPU inference, and (GlueStick) carry a non-commercial restriction; their main potential value on this data is cleaner edges under blur, by analogy with REVO's finding for learned edge detectors — not something the DeepLSD paper itself demonstrates.
- (Inference) PoseLib has no "translation-only given rotation" estimator; the upright solvers assume only a known gravity direction. A t-only solve must be written directly (it is linear-ish and small).

### Gaps
- Current status of `cv2.line_descriptor` (LBD) and `cv2.ximgproc` EdgeDrawing / EDLines / FastLineDetector in the pip `opencv-contrib-python` wheels was not verified (the OpenCV class documentation page returned HTTP 403).
- No CPU inference timings were found for DeepLSD, SOLD2 or GlueStick, and no benchmark of any line detector on motion-blurred 640×480 Kinect images.
- Licences of SOLD2, LineTR, L2D2, the REVO repository and the D-EA repository were not checked.
- LightGlue-based line matching ("LightGlue-lines") was not found as a distinct released tool in this session.

---

## 5. Failure modes specific to this data (fr1/desk fast handheld motion, rolling shutter, repetitive parallel lines, depth holes at edges)

### Takeaway
Each of the four suspected failure modes is documented in the literature for exactly this sensor and sequence family: blurred Canny edges and rolling shutter are named by the Canny-VO authors as the reason features beat edges on fr1; clustered edges such as "a keyboard on a white desk" are named by the REVO authors as a source of bias; a single dominant edge makes a motion DoF unobservable; and lines sit preferentially on depth discontinuities where depth is noisy, missing, or belongs to the background.

### Cited Findings
- Blur (fr1): ORB-SLAM2 "performs better on several sequences in freiburg 1, in which significant image blur due to aggressive rotations occurs" than edge alignment — [Canny-VO](https://arxiv.org/abs/2012.08228). Concretely, on fr1/desk2 the best edge variant is at 18.7 cm ATE vs 9.3 cm for the ORB tracker, and on fr1/360 24.2 vs 13.9 cm — [Canny-VO, Table IV](https://arxiv.org/abs/2012.08228).
- Blur creates double edges: on a blurred fr1/desk image "Canny shows many double detections at blurry edges" — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- Blur also removes point features: in fr1/360 "several RGB images are blurred due to sudden rotations, causing few detected feature points", and lines/planes help there (ATE 116 mm points → 91 mm all) — [Proença & Gao](https://arxiv.org/abs/1706.04034). PL-SLAM is motivated by "motion blurred images where feature points are vanished out" — [PL-SLAM ICRA 2017](http://www.iri.upc.edu/people/fmoreno/Publications/2017/pdf/Pumarola_icra2017.pdf).
- Rolling shutter and RGB–depth asynchrony: the Kinect v1 colour camera reads out over ≈ 26.1 ms and the depth camera over ≈ 30.5 ms; the streams "are not synchronized"; in controlled synthetic tests rolling shutter alone raises average ATE from 0.47 to 3.25 cm for ORB-SLAM2 and from 0.32 to 5.10 cm for DVO-SLAM, and asynchrony alone from 0.32 to 2.33 cm for DVO-SLAM — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf). "handling rolling shutter is computationally complex and introduces degenerate cases" — same source.
- Canny-VO explicitly designs its depth lookup around "asynchronous measurements (RGB and depth) under motion" and RGB–depth extrinsic misalignment, by taking the foreground depth in a 5×5 patch — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Fast motion at reduced frame rate: at every third frame (10 fps) on fr1/desk, frame-to-frame ATE rises to 0.21 m (REVO-Canny), 0.45 m (ORB-SLAM2), 0.61 m (DVO) — [REVO IROS 2017, Table III](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf).
- Clustered / repetitive edges: "a keyboard on a white desk or a poster on wall, typically introduce bias in the motion estimates due to uneven spatial distribution" — [REVO IROS 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_iros_2017.pdf). Non-oriented distance fields suffer "ambiguous associations arising from nearby edges" — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Weak constraint from a single / dominant edge: "Only one edge is detected in the conjunction of two planes with homogeneous color, which notably leads to a tracking failure, as at least one degree of freedom of the motion simply becomes unobservable" — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Partially observed curves bias distance-field registration unless orientation is used (ONNF "reports an almost zero bias") — [Canny-VO](https://arxiv.org/abs/2012.08228).
- Depth at edges: "depth measurements at borders with strong depth jumps are often noisy and can give near or far values" — [REVO BMVC 2017](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_bmvc_2018.pdf); "lines tend to be detected on depth discontinuities, where noise is more severe. Moreover, features may have missing depth measurements" — [Proença & Gao](https://arxiv.org/abs/1706.04034); line endpoints' depths "may be missing or correspond instead to the background" — [SPLODE](https://arxiv.org/abs/1708.02837).
- Noisy real depth degrades structure-based estimates on TUM: "MW-based methods suffer due to noisy surface normals" — [ManhattanSLAM](https://arxiv.org/abs/2103.15068).
- Reflective / sunlit surfaces with no depth and "very aggressive motions" cause alignment failure in RESLAM — [RESLAM paper](https://github.com/fabianschenk/fabianschenk.github.io/raw/master/files/schenk_icra_2019.pdf).
- Calibration: fr1 colour images carry non-zero distortion coefficients (0.2624, −0.9531, −0.0054, 0.0026, 1.1633) whereas fr3 images are already undistorted; the benchmark recommends the ROS default intrinsics because undistorting pre-registered depth "is not trivial" — [TUM RGB-D file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats).

### Inferences
- (Inference) Rolling shutter bends straight lines only under rotation/translation during readout: with ≈ 23°/s and 26.1 ms readout, the top and bottom scanlines differ by ≈ 0.6° of camera rotation, i.e. a vertical line is sheared by ≈ 5–6 px over the image height at f ≈ 535 px. That is larger than the sub-pixel accuracy a line detector offers and of the same order as the reprojection error implied by the current pose error, so a straight-line model fitted over the whole image height is biased on fr1/desk; short segments, or residuals evaluated per edge pixel with a per-row pose correction, are less affected. No surveyed line/edge system models this.
- (Inference) For fr1/desk specifically, lens distortion matters for straight lines: fr1 images are not undistorted, so either undistort the colour image (and accept depth registration error) or project 3D line samples through the distortion model; a pinhole-only reprojection of long lines would add a systematic curved offset.
- (Inference) Lines that are useful for translation refinement on this data are *texture* edges on planar, depth-continuous surfaces at short range (book and poster borders, printed text, keyboard key rows taken as an ensemble), detected in sharp frames; occluding contours (monitor silhouette, desk front edge against the floor, cables) combine all three problems — depth holes, foreground/background ambiguity, and view-dependent position.
- (Inference) Desk scenes have two dominant horizontal line directions plus verticals; when the reference lines are mostly parallel, translation along the dominant direction and along the viewing rays in the interpretation planes is poorly constrained, so a line-only translation solve should be regularised toward the prior pose or combined with point residuals, as PlanarSLAM/Structure-SLAM do.
- (Inference) Frame selection is a cheap mitigation: evaluate edge sharpness (e.g. gradient magnitude at detected edges or Canny double-edge rate) and use only sharp frames as line/edge references, in the spirit of Canny-VO's separate reference-frame thread and REVO's quality-based keyframe insertion.

### Gaps
- No source quantifies how often fr1/desk frames are too blurred for sub-pixel line localisation, nor the colour-camera exposure time; the "23°/s, 0.41 m/s" figures come from the task description, not from a source read here.
- No published per-row (rolling-shutter-aware) line or edge alignment for Kinect v1 data was found in this session.
- The effect of fr1 lens distortion on line-based refinement was not found in the literature read; it is an inference from the calibration table.
- The colour–depth time offset (~20 ms) is from the task description; the benchmark's file-format page does not discuss synchronisation, and BAD SLAM only states the streams are unsynchronised.
