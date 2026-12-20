# Classical 2D-to-3D line-based and edge-based camera pose estimation, with emphasis on translation when rotation is known

Notes compiled 2026-12-20. Scope: classical 2D-3D geometry / registration literature (not 3DGS-specific).
Conventions used throughout: camera model `x ~ K (R P + t)`; `l` = image line (homogeneous, pixels); `n = K^T l / ||K^T l||` = unit normal of the interpretation plane (plane through the optical centre and the image line); `P_i` = a 3D point on the 3D line, `d_i` = its 3D direction; `f` ≈ 535 px, `Z` = scene depth.

Source-quality notes:
- "Peer-reviewed" / "preprint" is marked on first mention of each source. Several peer-reviewed papers were read from author-hosted or arXiv copies.
- Numbers from Xu et al. 2017, Lu & Song 2015, Choi et al. 2013, Larsson et al. 2016 and Lepetit & Fua 2005 were read from `pdftotext` extractions of the PDFs. Tables in Lu & Song were layout-scrambled and decoded by row order; the decoding was cross-checked on one row (see Q4).
- Items labelled **(inference)** are my own derivations or arithmetic, not literature claims.

---

## Q1. Perspective-n-Line (PnL) and 2D-3D line registration: algorithms, minimal cases, degeneracies, accuracy vs PnP

### Takeaway
PnL is a mature problem: 3 lines are minimal (up to 8 solutions), 4 give a unique pose, linear (DLT-type) solvers need 5–9 lines, and every classical formulation solves rotation from line *directions* first and then gets translation from a *linear* system, which is exactly the decoupling the proposed idea relies on. Degeneracy is governed by line-direction diversity and by concurrency: parallel lines and lines meeting at one point (in 3D or in the image) leave translation undetermined.

### Cited Findings

**Basic constraint and the rotation-then-translation structure**
- Each 2D-3D line correspondence gives two scalar constraints on the pose, so at least three correspondences are needed for a finite solution set. — [Xu, Zhang, Cheng, Koch, TPAMI 2017, peer-reviewed (author copy)](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- In the DLT form, any 3D point `X` on the 3D line must project onto the image line: `l^T P X = 0` with `P ≈ [R | −RT]`; in Plücker form the line projects as `l ≈ P̄ L`, `P̄ ≈ [R | R[−T]×]`. — [Přibyl, Zemčík, Čadík, CVIU 2017, peer-reviewed (arXiv 1608.06891)](https://ar5iv.labs.arxiv.org/html/1608.06891)
- Liu, Huang & Faugeras showed rotation and translation "can be computed separately": rotation by a linear algorithm from ≥ 8 line correspondences or a nonlinear one from ≥ 3; then "the translation vector is obtained by solving a set of linear equations based on three or more line correspondences, or two or more point correspondences". — [Liu, Huang, Faugeras, TPAMI 12(1):28–37, 1990, peer-reviewed (abstract record)](https://scilit.com/publications/09b43603253cafb351a931f6da624796); conference version [CVPR 1988](https://mlanthology.org/cvpr/1988/liu1988cvpr-determination)
- In Xu et al.'s P3L solver the translation step is explicitly `n_i^T (R P_i + t) = 0, i = 0,1,2`, i.e. `N t = −[n_i^T R P_i]` with `N = [n_0 n_1 n_2]`; "In general cases, Rank(N) = 3, the translation vector can be solved". — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- "In the P3L problem, the rotation and translation are solved sequentially. Note that the rotation can be estimated even when the translation cannot be solved." — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)

**Algorithms and minimal numbers of lines** (table compiled from Přibyl et al.'s and Xu et al.'s related-work sections)

| Method | Type | Lines needed | Notes |
|---|---|---|---|
| Dhome et al. 1989; Chen 1990 | closed-form P3L | 3 | up to 8 solutions; cannot use redundant data, noise-sensitive |
| Liu, Huang, Faugeras 1990 (R_then_T); Kumar & Hanson 1994 (R_and_T) | iterative | ≥ 3 | need good initialisation, can hit local minima; R_and_T estimates both simultaneously |
| Ansar & Daniilidis 2003 | algebraic (lifting) | ≥ 4 | O(n²); fails in singular configurations, unstable under noise |
| Mirzaei & Roumeliotis 2011 | algebraic, global | ≥ 3 | 27 candidate solutions; O(n) but 78 ms / 10 lines |
| RPnL, Zhang et al. (cited as 2013 by Přibyl; ACCV 2012) | algebraic, subset-based | ≥ 4 | more accurate/robust than Mirzaei |
| ASPnL, Xu et al. 2017 | algebraic, subset-based | ≥ 4 | most accurate on small line sets, very sensitive to outliers |
| LPnL (DLT_LS / DLT_ENull / Bar_LS / Bar_ENull), Xu et al. 2017 | linear | ≥ 6 (ENull sometimes 4–5) | linear in n |
| DLT-Lines (Hartley & Zisserman) | linear | ≥ 6 | 12-entry `P`, each line contributes ≥ 2 points |
| DLT-Plücker-Lines, Přibyl 2015 | linear | ≥ 9 | better orientation, slightly larger reprojection error |
| DLT-Combined-Lines, Přibyl 2017 | linear | ≥ 5 | 12 ms for 1000 lines |

— [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891); [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- The general P3L polynomial has order 8 (vs order 4 for P3P); Xu et al. divide P3L into 12 configuration cases in which the order drops to 4, 2 or 1; "when three lines lie on a plane and form a triangle, the P3L problem degenerates to a P3P problem". — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- "the solutions to the P3L problem are not uniquely determined. Thus at least four line correspondences should be established for a unique pose solution." — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Open-source minimal solvers: PoseLib ships `p3ll` (3 lines), `p2p1ll` (2 points + 1 line), `p1p2ll` (1 point + 2 lines), each with up to 8 solutions at ≈ 1.6–1.8 µs, and `up2p` (2 points, upright/known gravity, 65 ns, 2 solutions, after Kukelova et al. ACCV 2010); upright solvers assume the remaining rotation is about the y-axis and require pre-rotating the input. — [PoseLib README (Debian source mirror)](https://sources.debian.org/src/poselib/2.0.5-2/README.md)
- The mixed point-line minimal problems P2P1L and P1P2L have dedicated fast solvers implemented in PoseLib. — [Hruby, Duff, Pollefeys, "Efficient Solution of Point-Line Absolute Pose", arXiv 2404.16552 (arXiv copy; venue not verified here)](https://ar5iv.labs.arxiv.org/html/2404.16552)
- LIMAP's localisation module combines P3P, P2P1LL, P1P2LL and P3LL (from PoseLib) in a hybrid RANSAC with local optimisation. — [Liu, Yu, Pautrat, Pollefeys, Larsson, "3D Line Mapping Revisited", CVPR 2023, peer-reviewed (arXiv 2303.17504)](https://ar5iv.labs.arxiv.org/html/2303.17504)

**Degenerate / ill-conditioned configurations**
- All three lines parallel (`Rank(V_w) = 1`): "the P3L problem has infinite solutions". — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Junction class: if "the three lines pass through a joint point in 3D space, or the projections of the lines form a junction, det(N) = 0 and t has infinite amount of candidate solutions"; the rotation is still solvable, "however the translation vector cannot be determined". — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Limited direction diversity: DLT-Lines works with 3 line directions; DLT-Plücker-Lines and DLT-Combined-Lines work unreliably with 3 directions, not at all with 2, and flawlessly only when the 3 directions are mutually orthogonal; Ansar and Mirzaei do not work in these cases. — [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891)
- Near-planar line sets: accuracy degrades at flatness ratio ≈ 1:10 and worse at 1:100; Mirzaei, all three DLT methods and LPnL_Bar_LS mostly stop working, only LPnL_Bar_ENull fully works. — [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891)
- Near-concurrent lines: DLT methods are fine as long as ≥ 3 lines are non-concurrent. — [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891)
- Triangulating 3D lines (relevant if the 3D line comes from the map instead of depth) is itself "more prone to unstable configurations": it is unstable when the line is nearly parallel to the epipolar plane, and two-view line triangulation is minimal so reprojection error cannot filter bad proposals. — [LIMAP, CVPR 2023](https://ar5iv.labs.arxiv.org/html/2303.17504)

**Accuracy under noise; comparison with points**
- Synthetic protocol used across this literature: 640 × 480 image, focal length 800 px, noise added to the *endpoints* of the projected lines; errors `Err_R` = max column angle (deg) and `Err_t = ||t − t_true|| / ||t_true||` (%); a pose is "correct" if `Err_R < 5°` and `Err_t < 5 %`. — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Small noisy sets are unstable: with n = 4 lines, ASPnL's correct rate is ≈ 94 % at σ = 10 px and Mirzaei's ≈ 77 %, "meanwhile the rest methods fail"; with n = 5, ASPnL, Mirzaei and the ENull methods are robust. — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- For 3–10 lines the non-linear methods (Mirzaei, RPnL, ASPnL) beat linear ones; for 100–10,000 lines the linear methods win, with LPnL_Bar_ENull and DLT-Combined-Lines the most accurate in orientation, position and reprojection error. — [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891)
- "longer edges are less affected by noise on their endpoints", which is why ASPnL picks the longest projected line as its rotation axis. — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Outliers: algebraic outlier rejection (AOR) breaks down between 40 % and 70 % outliers depending on the LPnL variant; P3L-based RANSAC keeps a 100 % correct rate up to 60 % outliers; Xu et al.'s practical advice is "When n < 10 use ASPnL, otherwise use RLPnL_ENull. If the outlier rate is high, P3L based RANSAC is necessary." — [Přibyl et al. 2017](https://ar5iv.labs.arxiv.org/html/1608.06891); [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- Combining points and lines (EPnPL / OPnPL) "consistently improve[s] the point only, and line only formulations" with negligible overhead; the paper introduces an algebraic line error "formulated as linear constraints on the line endpoints, even when these are not directly observable". — [Vakhitov, Funke, Moreno-Noguer, ECCV 2016, peer-reviewed (abstract-level)](https://link.springer.com/10.1007/978-3-319-46478-7_36); [project page](https://alexandervakhitov.github.io/pnpl)

### Inferences
- **(inference)** The proposed step ("rotation fixed, align reprojected 3D line with image line to get t") is literally the second stage of Liu–Huang–Faugeras 1990 and of every P3L solver (Xu Eq. 9). It is not new geometry; novelty, if any, lies in where the 3D lines come from and how associations are made.
- **(inference)** One line gives exactly one scalar equation on `t` once `R` is fixed (`n_i^T t = −n_i^T R P_i`). A single "sharpest" 3D line therefore fixes only one of the three translation components (the one along `n_i`); at least three lines with linearly independent `n_i` are required.
- **(inference)** The synthetic benchmarks (f = 800 px, cube or [4, 8] m depth, random line directions) are far more benign than a desk scene, where lines cluster in 2–3 Manhattan directions and on a few planes. Přibyl's finding that several solvers degrade with only 2–3 directions or near-planar sets is the relevant regime for fr1/desk and fr3/long_office.

### Gaps
- No source was found that reports a like-for-like numeric comparison "PnL with n lines vs PnP with n points at the same pixel noise". The closest evidence is Vakhitov et al. (points + lines beat either alone, abstract-level only) and Lu & Song's covariance theorem (Q4).
- CvxPnPL (Agostinho et al. 2019) and "newer" certifiable/learning-based PnL solvers were not retrieved; nothing about them is asserted here.
- The original Dhome 1989, Ansar & Daniilidis 2003 and Mirzaei & Roumeliotis 2011 papers were not read directly; their properties above are as summarised by Přibyl et al. and Xu et al.
- Hartley & Zisserman and Szeliski were not consulted directly (no online text fetched).

---

## Q2. The known-rotation case: translation from lines (or points) when R is given

### Takeaway
With R known, translation from lines is a linear least-squares problem needing ≥ 3 lines whose interpretation-plane normals span 3D; this is established (Liu–Huang–Faugeras 1990; Xu et al. 2017) and has close relatives in the known-gravity, known-orientation and Manhattan-world "decoupled" literature. The decisive caveat is my own derivation: a residual rotation error `δθ` is absorbed almost silently into a translation shift of about `Z·δθ` (≈ 1.3 cm at 1.5 m for 0.5°), so a translation-only refinement cannot beat the accuracy of the rotation it trusts.

### Cited Findings

**Lines with known / partially known rotation**
- Translation from lines given rotation is linear and needs three or more line correspondences (two or more for points). — [Liu, Huang, Faugeras 1990](https://scilit.com/publications/09b43603253cafb351a931f6da624796)
- The linear system is `N t = −[n_i^T R P_i]`; it is rank-deficient (`det N = 0`) when the three lines pass through one 3D point or their projections form a junction. — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- In linear PnL formulations the translation can be eliminated in closed form, `t = −(B^T B)^{-1} B^T A r`, leaving an optimisation over the three rotation parameters only (complexity per iteration independent of the number of lines). — [Xu et al. 2017](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf)
- PnL with a known vertical direction (IMU): the problem reduces to 4 DoF; a linear Plücker-coordinate formulation decouples the remaining 1-DoF rotation from the translation. — [Lecrosnier et al., "Camera pose estimation based on PnL with a known vertical direction", IEEE RA-L 2019, peer-reviewed (abstract-level; author list not verified here)](https://graz.elsevierpure.com/en/publications/camera-pose-estimation-based-on-pnl-with-a-known-vertical-directi); [DLR record](https://elib.dlr.de/132275/)
- Multi-camera absolute pose from 3D-2D line correspondences with known vertical direction ("often the case when the camera system is coupled with an IMU"). — [Horanyi & Kato, ICCV Workshops 2017, peer-reviewed](https://openaccess.thecvf.com/content_ICCV_2017_workshops/w35/html/Horanyi_Multiview_Absolute_Pose_ICCV_2017_paper.html)

**Points with known / partially known rotation**
- Known vertical direction + two 2D-3D point correspondences gives a closed-form minimal solver reducing to "one polynomial equation of degree two in one variable". — [Kukelova, Bujnak, Pajdla, ACCV 2010, peer-reviewed (abstract)](https://link.springer.com/doi/10.1007/978-3-642-19309-5_17)
- Fully known orientation: "When the orientation is fixed there remain three degrees of freedom in the camera pose. This means that with one point correspondence the problem is under-constrained and with two it is over-constrained"; dropping one coordinate "reduces to a simple linear system" ("1.5 point RANSAC"). Each correspondence constrains `t` to a cone; the method is guaranteed to remove only true outliers and handles outlier ratios > 99 %. — [Larsson, Fredriksson, Toft, Kahl, BMVC 2016, peer-reviewed](https://bmva-archive.org.uk/bmvc/2016/papers/paper045/paper045.pdf)
- In Larsson et al.'s real experiment the orientation prior was only approximately right: they tried 10 pre-set rotations per image and plot the remaining rotation error against an inlier threshold of 0.2°, i.e. known-orientation methods are operated with a rotation prior accurate to a fraction of a degree. — [Larsson et al. 2016](https://bmva-archive.org.uk/bmvc/2016/papers/paper045/paper045.pdf)
- Under the L∞ norm, triangulation, resectioning and homography estimation are quasi-convex; the "known-rotation problem" (structure and translations given rotations) is described as "the perhaps most interesting problem of this class". — [Kahl & Hartley, TPAMI 2008, peer-reviewed (record)](https://lup.lub.lu.se/record/788368); [Olsson, Larsson, Kahl, CVPR 2021, peer-reviewed](https://openaccess.thecvf.com/content/CVPR2021/papers/Olsson_A_Quasiconvex_Formulation_for_Radial_Cameras_CVPR_2021_paper.pdf); [Eriksson, CVPR 2018 tutorial slides](https://cs.adelaide.edu.au/~tjchin/tutorials/cvpr18/Part3.pdf)

**Decoupled "rotation first, then translation" pipelines on RGB-D**
- LPVO estimates drift-free rotation from lines and planes (Manhattan frame tracked with SO(3)-constrained mean shift) and then, "given the absolute camera orientation", recovers the 3-DoF translation by minimising a de-rotated reprojection error of tracked points, including points without depth; evaluated on the TUM benchmark. — [Kim, Coltin, Kim, ICRA 2018, peer-reviewed](https://mpil.sookmyung.ac.kr/wp-content/uploads/2020/08/2018_ICRA.pdf); [code](https://github.com/PyojinKim/LPVO)
- Monocular localisation in a prior LiDAR map with 2D-3D line correspondences: a VIO pose prior predicts the pose, 3D map lines are projected and matched to image lines with thresholds of 10° in angle and "around 20∼30 pixels" in point-to-line distance, then the full 6-DoF pose is refined by minimising point-to-infinite-line distances of projected 3D endpoints (Levenberg–Marquardt, sliding window of 10 frames, ≤ 40 correspondences per frame). With fewer than 8 correspondences the frame falls back to motion prediction; the authors note that few or parallel lines "cannot constrain the 6-DoF pose". Reported position errors 0.094–0.201 (table units not stated in the extracted text) on their own RealSense D435i 640 × 480 data; rotation errors not reported. — [Yu, Zhen, Yang, Zhang, Scherer, arXiv 2004.00740 (arXiv copy; venue not stated in the fetched text)](https://ar5iv.labs.arxiv.org/html/2004.00740)

### Inferences
All items in this subsection are **(inference)**: my own derivations from the constraint `r_i = n_i^T (R P_i + t) = 0`.

- **Observability.** Row `i` of the system is `n_i^T`. `n_i` is perpendicular to both the line direction `R d_i` and the viewing ray to the line, so one line says nothing about motion *along the line* or *along the viewing ray*. `t` is fully determined iff the `n_i` span R³.
  - All lines parallel (direction `d`): every `n_i ⟂ R d` → translation along the lines is unobservable (rank 2).
  - All lines through one 3D point / one image junction: every `n_i ⟂` the ray to that point → translation along that ray is unobservable (this is Xu et al.'s `det N = 0` case).
  - A line through the optical centre projects to a point and gives no constraint.
  - Coplanar lines are *not* degenerate for translation as long as there are ≥ 2 directions and they are not all concurrent.
- **Pixel ↔ metric conversion.** The pixel distance from a projected point to the image line is `d_px ≈ (f / Z) · (n^T X) · sqrt(1 + ρ²/f²)`, where `ρ` is the line's distance from the principal point in px. With f = 535 px: 1 px ↔ 0.9 mm at Z = 0.5 m, 2.8 mm at 1.5 m, 5.6 mm at 3 m. Equivalently a 2.4 cm lateral camera error is ≈ 13 px at 1 m, 8.6 px at 1.5 m, 4.3 px at 3 m; 1.8 cm is ≈ 6.4 px at 1.5 m.
- **Covariance.** `Cov(t) ≈ [ Σ_i (f/Z_i)² (1 + ρ_i²/f²) n_i n_i^T / σ_i² ]^{-1}`, with `σ_i` the perpendicular localisation error (px) of sample `i`. Consequences:
  - Near lines carry far more translation information than far ones (weight ∝ 1/Z²), the opposite of what is wanted for rotation.
  - A straight line of length `L` px fitted from edgels with independent noise `σ_e` has perpendicular offset error ≈ `σ_e / sqrt(L)`; a 100 px line at 1.5 m with σ_e = 0.5 px formally localises one translation component to ≈ 0.14 mm. Random noise is therefore irrelevant; systematic errors (3D line position, intrinsics/distortion, RGB–depth registration, rolling shutter, time sync) set the floor.
  - Depth direction is weak: `n_z ≈ ρ / sqrt(ρ² + f²) ≤ 0.35` for ρ ≤ 200 px at f = 535, so `σ(t_z) ≈ (f / ρ_rms) · σ(t_xy)`, roughly 3–5× worse than lateral.
  - Direction diversity matters through the conditioning of `Σ n_i n_i^T`; a desk scene dominated by two orthogonal horizontal edge directions plus a few verticals is adequately but not richly conditioned.
- **Effect of a residual rotation error.** If the trusted rotation is off by a small `δθ`, the right-hand side changes by `n_i^T (δθ × X_i)`. For points near depth `Z` in front of the camera, `δθ × X_i ≈ Z (δθ × e_z)` is the same vector for all lines, so the least-squares translation shifts by `δt ≈ −Z (δθ × e_z)` with almost zero residual.
  - Magnitude `|δt| ≈ Z · δθ` for pitch/yaw errors: at Z = 1.5 m, 1.3° → 3.4 cm, 0.77° → 2.0 cm, 0.5° → 1.3 cm, 0.34° → 0.9 cm; at Z = 1 m, 0.5° → 0.9 cm.
  - This is the same "pivot about the scene" coupling described in the task (2.4 cm / 1.3° ⇒ pivot depth ≈ 1.06 m; 1.8 cm / 0.77° ⇒ ≈ 1.34 m).
  - Therefore translation-only line alignment improves *reprojection consistency* but moves the camera centre to compensate for whatever rotation error remains. To gain 1 cm in camera-centre accuracy at 1.5 m the rotation must already be right to ≈ 0.4°, which is at the stated accuracy limit of the motion-capture ground truth (0.34–0.5°).
  - Roll errors (about the optical axis) cannot be absorbed by translation and show up as residuals instead.
- **What breaks the coupling.** Rotation shifts pixels by `f·δθ` regardless of depth; lateral translation shifts them by `f·t/Z`. For t = 2 cm, features at 0.8 m move 13.4 px and features at 3 m move 3.6 px. With lines/points spread over 0.5–3 m, a *joint* 6-DoF 2D reprojection refinement can separate R from t, whereas fixing R first throws that information away. In pixel terms the current errors (1.3° ≈ 12 px, 0.77° ≈ 7 px at f = 535) are large and easily measurable.
- **Where the 3D line comes from.** A 3D line back-projected from frame k's own depth with frame k's own pose is trivially consistent with frame k's image and carries no pose information; the 3D line must come from other frames or the map, so the scheme is frame-to-model registration and inherits the pose errors that built the model.

### Gaps
- No paper was found that analyses, in closed form or empirically, how a residual rotation error propagates into a lines-only translation estimate; the `Z·δθ` result above is my derivation. The general rotation–translation confusion for narrow fields of view is classically attributed to Adiv (TPAMI 1989), but only the abstract record was retrieved ([dblp](https://dblp.org/rec/journals/pami/Adiv89)), which does not state the field-of-view claim explicitly.
- Kneip, Kalantari, Bazin, Zhou and Camposeco were named in the brief; none of their papers was retrieved, so nothing is asserted about them. The decoupled-pipeline evidence here is LPVO only.
- Lecrosnier et al.'s numeric sensitivity to vertical-direction (IMU) noise could not be read (PDF returned HTTP 403).
- LPVO's TUM numbers were not extracted (PDF download failed).
- Kahl & Hartley's own known-rotation treatment was not read; only records and later descriptions were seen. Olsson–Eriksson–Hartley outlier removal was not found.

---

## Q3. Edge-based model tracking / 2D-3D edge registration

### Takeaway
RAPiD-style tracking already solves "align reprojected 3D edges with image edges" with a one-dimensional search along the edge normal, using only the perpendicular distance because of the aperture problem; its known weakness is wrong edge association in texture and clutter, handled by robust estimators, multiple hypotheses and fusion with points. For RGB-D, 3D-2D edge alignment with nearest-neighbour or distance fields (Canny-VO) is the modern equivalent, and on the two target sequences it reaches roughly 0.03 / 0.01 m/s translational RPE.

### Cited Findings

**RAPiD formulation and the aperture constraint** (all from [Lepetit & Fua, "Monocular Model-Based 3D Tracking of Rigid Objects: A Survey", Foundations and Trends in CGV 2005, peer-reviewed](https://infoscience.epfl.ch/record/64661/files/top.pdf?version=1); publisher page [here](https://nowpublishers.com/article/Details/CGV-001))
- RAPiD (Harris) samples "control points" along 3D model edges and areas of rapid albedo change; they "can also be generated on the fly as points on occluding contours".
- "Because of the aperture problem, the position m′ cannot be completely determined ... only the perpendicular distance l of m from the appropriate image edge is measured"; a one-dimensional search is made along the edge normal `n`.
- With `l = n^T (m′ − m)` and a linearised 6-vector motion `δp`, each control point gives one equation `n_i^T W_i δp = l_i`; the pose update is the linear least-squares solution of `l = A δp`.
- Original safeguards: ignore control points whose edge response is too weak (they may "latch on to a stronger nearby edge"); use edge polarity (dark-to-light vs light-to-dark) to reject wrong edges.
- "The main drawback of the original RAPiD formulation is its lack of robustness ... such errors are frequent. They arise from occlusions, shadows, texture on the object itself, or background clutter."

**Making it robust** (same survey)
- Drummond & Cipolla (TPAMI 2002) replace least squares with iteratively re-weighted least squares, and make "the influence of a control point ... inversely proportional to the number of edge strength maxima visible within the search path".
- Vacchetti, Lepetit & Fua (ISMAR 2004) use a robust estimator that keeps *all* gradient maxima along the search line as hypotheses.
- Armstrong & Zisserman (1995) group control points on the same edge into primitives and run RANSAC per primitive, dropping the whole primitive if too few control points survive; Simon & Berger (1998) compute a robust local residual per primitive and then a robust estimate over primitives.
- With a non-linear optimiser the true distance can be minimised: `p = argmin Σ_{i,j} ρ( dist(P_p M_i, m_{ij}) )`; Marchand & Chaumette (virtual visual servoing, 2002) give Jacobians for lines, circles and cylinder occluding boundaries.
- Explicit line-segment extraction and matching (Lowe 1992, Gennery 1992, Koller et al. 1993, Kosaka & Nakazawa 1995) matches segments by Mahalanobis distance on (midpoint, orientation, length) and re-estimates the pose by Levenberg–Marquardt, but these methods "seem to have fallen out of use and been replaced by RAPiD like algorithms ... attributed to bottom-up nature of the edge extraction process, which makes it unreliable".
- Direct fitting to image gradients (Kollnig & Nagel 1997; Marchand et al. 2001) "require a very good initial estimate to converge to the correct pose. Therefore, they are best used as a refinement step."
- Edge control points "provide absolute information and act as anchors", in contrast to optical-flow methods, which accumulate drift.
- Overall assessment: RAPiD-like trackers are fast and "naturally robust to light and scales changes, and specular effects", but "prone to catastrophic failures resulting in complete loss of track ... particularly true when the background becomes cluttered"; failures "are more frequent when tracking simple objects, such as a rectangular box, than more complex ones" because complex objects "provide a richer sampling of the set of possible orientations". Edge methods "can become confused in the presence of texture or of a cluttered background".
- Accuracy scale: with carefully imaged fiducials "one can easily get 1/10 pixel accuracy", and "a jitter of amplitude as small as 1/10 of a pixel is easily visible in AR applications".
- Vacchetti et al. fuse edges with interest points in one real-time tracker; with multiple edge hypotheses tracking is more robust, although the reprojected model sometimes jitters. — [Vacchetti, Lepetit, Fua, ISMAR 2004, peer-reviewed (record / search-level)](https://infoscience.epfl.ch/record/82156)

**3D-2D edge alignment for RGB-D (distance transform / nearest-neighbour fields)**
- Canny-VO: Canny edge pixels of a reference frame are back-projected with depth to 3D, projected into the current frame, and the pose minimises distances to the nearest 2D edge pixel; the residual is the point-to-tangent distance, i.e. the nearest-neighbour vector projected onto the local gradient direction (only the edge-normal component is used). — [Zhou, Li, Kneip, "Canny-VO", IEEE T-RO 2019, peer-reviewed (arXiv 2012.08228)](https://ar5iv.labs.arxiv.org/html/2012.08228)
- Problems of the plain Euclidean distance field: non-smooth (needs sub-gradient descent), registration bias under partial observation, and sensitivity of the L2 objective to outlier associations. Proposed replacements: approximate nearest-neighbour fields (ANNF) and oriented fields (ONNF, eight 45° gradient-orientation bins, each with its own field), the latter said to enlarge the convergence basin because neighbouring edges of different orientation are separated. — [Canny-VO](https://ar5iv.labs.arxiv.org/html/2012.08228)
- Robustness: IRLS with weights from a fitted residual distribution; a Student-t distribution fits best, with (ν, σ) = (2.2875, 1.1050) px on freiburg1, (2.7104, 1.0682) on freiburg2, (2.4621, 0.8330) on freiburg3 (residual histograms collected with ground-truth poses). — [Canny-VO](https://ar5iv.labs.arxiv.org/html/2012.08228)
- Convergence aids: three-level pyramid, decaying-velocity motion prior, reference-frame switch when median reprojection disparity exceeds a threshold; no quantitative basin size is given. Typical edge-point counts are 10³–10⁴ per frame. — [Canny-VO](https://ar5iv.labs.arxiv.org/html/2012.08228)
- TUM results (RPE RMSE; rotation deg/s, translation m/s), ORB-SLAM2 run tracking-only vs the three edge variants:

| Sequence | ORB-SLAM2 | EDF | ANNF | ONNF |
|---|---|---|---|---|
| fr1/desk | 2.393 / 0.051 | 2.966 / 0.073 | 6.312 / 0.075 | 1.923 / 0.031 |
| fr1/desk2 | 3.533 / 0.074 | 6.109 / 0.359 | 6.513 / 0.156 | 5.056 / 0.131 |
| fr3/long_office_household | 0.906 / 0.019 | 0.529 / 0.011 | 0.695 / 0.014 | 0.503 / 0.010 |

  ATE RMSE (m): fr1/desk 0.065 / 0.168 / 0.212 / 0.044; fr3/long_office_household 0.276 / 0.087 / 0.090 / 0.085. The authors attribute ORB-SLAM2's advantage on several freiburg1 sequences to motion blur from rapid rotation, and the large errors on fr3/structure_notexture_near (ONNF ATE 1.363) to ambiguous structure that leaves one degree of freedom unobservable. — [Canny-VO](https://ar5iv.labs.arxiv.org/html/2012.08228)
- A later paper's reproduction lists fr1/desk ATE as Canny-VO 0.044, RESLAM 0.036, ElasticFusion 0.020, EdgeVO 0.018, ORB-SLAM2 0.016. — [EdgeVO, arXiv 2302.09493 (arXiv copy; third-party reproduction)](https://arxiv.org/pdf/2302.09493)
- Kuse & Shen argue that photo-consistency methods "are plagued by a much smaller convergence basin" and that putting the distance transform in the energy "can significantly extend the influence of the edges"; the non-differentiable cost is optimised with a sub-gradient method; under large motion the method outperforms earlier ones at equal runtime. — [Kuse & Shen, ICRA 2016, peer-reviewed (abstract-level)](https://www.aminer.cn/pub/57d063c7ac44367354291089/robust-camera-motion-estimation-using-direct-edge-alignment-and-sub-gradient-method)
- 3D-3D ICP restricted to RGB-D edge points, frame-to-frame on TUM FR1 (translation / rotation RMSE, mean ± std):

| FR1 desk | SIFT keypoints | all points | occluding edges | RGB edges | high-curvature edges |
|---|---|---|---|---|---|
| translation | 13.2 ± 8.6 mm | 16.3 ± 8.0 mm | 7.3 ± 4.5 mm | 8.6 ± 5.2 mm | 10.5 ± 6.1 mm |
| rotation | 1.15 ± 0.78° | 0.95 ± 0.50° | 0.82 ± 0.48° | 0.70 ± 0.42° | 0.89 ± 0.48° |

  "ICP with occluding and RGB edges showed the best results ... occluding edges report smaller translational errors, while RGB edges are slightly better for rotational errors"; using all points is "nearly the worst". On FR1 floor (few occluding or high-curvature edges) the geometric-edge variants struggle and texture edges/points do better. — [Choi, Trevor, Christensen, IROS 2013, peer-reviewed](https://people.csail.mit.edu/cchoi/pub/Choi13iros_edge.pdf)

### Inferences
- **(inference)** The proposal maps onto RAPiD / Canny-VO with the rotation columns of the Jacobian removed: each edge sample gives `n_i^T J_t,i δt = l_i`. Nothing in that machinery requires straight lines; dense edgels with normal-only residuals already use every "sharp line" in the image and are robust to fragmentation and endpoint errors (Q5).
- **(inference)** Convergence basin in this project's units: the present pose errors correspond to roughly 7–12 px of rotation-induced shift and 4–13 px of translation-induced shift (Q2). That is inside the association gates used in practice (20–30 px and 10° in Yu et al.; pyramid levels in Canny-VO), so basin size is unlikely to be the limiting factor; wrong association to neighbouring parallel edges (keyboard rows, book spines, monitor bezels a few px apart) is the more plausible failure, and orientation binning (ONNF), polarity checks and Drummond-style down-weighting of ambiguous search paths are the classical countermeasures.
- **(inference)** Canny-VO's fitted residual scale of ≈ 0.8–1.1 px *at ground-truth poses* on TUM is a useful empirical floor: even with mocap poses, edge reprojection residuals on these sequences are about a pixel, i.e. ≈ 3 mm of lateral translation at 1.5 m per individual edgel, before averaging.
- **(inference)** Canny-VO is odometry without loop closure, and its ATE on fr1/desk (4.4 cm) and fr3/long_office (8.5 cm) is worse than the current "Robust" pipeline's 2.4 cm and 1.8 cm on its frame subsets (not like-for-like: different frame sets and a pose graph). Edge alignment is therefore not automatically more accurate than the existing SIFT + depth + pose-graph solution; its plausible value is as an extra local refinement term.

### Gaps
- Lowe 1991 (TPAMI) and Comport et al. 2006 (TVCG) were not read directly; the survey covers Lowe 1992 (IJCV), Marchand & Chaumette 2002 and Comport et al. 2003 instead. Harris's and Drummond & Cipolla's original papers were also only seen through the survey.
- No source gave a numeric search range (px) or convergence basin for RAPiD-style or distance-transform trackers; Canny-VO and Kuse & Shen make only qualitative claims.
- Classical chamfer matching (Barrow et al. 1977; Borgefors) and 2D-3D ICP on edge points were not sourced beyond their use inside Canny-VO / Kuse & Shen.
- Typical absolute pose accuracy (mm, deg) of RAPiD-style trackers on real data was not found.

---

## Q4. Lines vs points vs dense photometric alignment: which carries more translation information, and where lines help

### Takeaway
The literature's consistent position is that lines complement rather than replace points: fusing both provably and empirically lowers motion uncertainty, with the largest gains in low-texture, man-made scenes, while on textured desk sequences the gain is modest and sometimes negative. No source claims that lines alone give better translation than points in a textured scene.

### Cited Findings
- Theorem (Gaussian noise): "fusing points and lines produces smaller uncertainty in the MLE of pairwise motion than using each feature alone"; for a pure-line minimal sample the authors use 3 line matches because the 2-line SVD solution "is very sensitive to noise". — [Lu & Song, "Robust RGB-D Odometry Using Point and Line Features", ICCV 2015, peer-reviewed](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf); [CVF page](https://openaccess.thecvf.com/content_iccv_2015/html/Lu_Robust_RGB-D_Odometry_ICCV_2015_paper.html)
- TUM FR1, RPE RMSE per frame (weighted mean over 9 sequences): keypoint RGB-D SLAM 14.4 mm / 0.83°, edge ICP (Choi et al.) 13.4 mm / 0.60°, point+line (PLVO) 7.7 mm / 0.43°; PLVO's averages are "42.5% and 28.3% smaller than the second best one (Edge)". Per second: PLVO 43 mm vs DVO 58 mm ("34.9% smaller than DVO"). — [Lu & Song 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- On fr1/desk specifically the ranking differs: per frame, keypoints 11.7 mm / 0.73°, Edge 8.6 mm / 0.70°, PLVO 10.8 mm / 0.60°; per second, PLVO 39 mm vs DVO 30 mm (dense photometric alignment is better on this sequence). — [Lu & Song 2015, Table 2 (decoded from scrambled text; the Edge entry 8.6 mm / 0.70° matches Choi et al.'s RGB-edge result for FR1 desk)](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- Motivation given: lighting variation and uneven feature distribution are the two robustness problems; "line features are abundant indoors and less sensitive to lighting change than points". — [Lu & Song 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- Localisation with points + lines vs points only (median translation cm / rotation deg / recall % at 5 cm, 5°): 7Scenes 3.3 / 1.08 / 73.0 → 3.0 / 1.00 / 78.0; Cambridge 7.0 / 0.13 / 44.0 → 6.7 / 0.12 / 46.1; 7Scenes *Stairs* (repetitive, low texture) 5.2 / 1.46 / 46.8 → 3.7 / 1.02 / 71.1. — [LIMAP, CVPR 2023](https://ar5iv.labs.arxiv.org/html/2303.17504)
- LIMAP's rationale: lines "exhibit higher localization accuracy with less uncertainty in pixels", and man-made scenes contain abundant lines where point matching struggles. — [LIMAP, CVPR 2023](https://ar5iv.labs.arxiv.org/html/2303.17504)
- Monocular PL-SLAM (ORB-SLAM plus lines), evaluated on TUM RGB-D: lines improve ORB-SLAM "in poorly textured frames" and also systematically in sequences combining points and lines. — [Pumarola, Vakhitov, Agudo, Sanfeliu, Moreno-Noguer, ICRA 2017, peer-reviewed (abstract-level)](https://www.iri.upc.edu/publications/show/1836)
- Points + lines in a single PnP-type solver "consistently improve the point only, and line only formulations". — [Vakhitov et al., ECCV 2016](https://link.springer.com/10.1007/978-3-319-46478-7_36)
- Edge-only alignment is competitive with or better than a feature tracker on some TUM sequences and worse on others (Q3 table): better on fr3/long_office_household (0.010 vs 0.019 m/s), mixed on fr1/desk and fr1/desk2. — [Canny-VO, T-RO 2019](https://ar5iv.labs.arxiv.org/html/2012.08228)
- Photometric methods have a smaller convergence basin and are sensitive to illumination change and fast motion; edges are more stable under illumination change. — [Kuse & Shen, ICRA 2016 (abstract-level)](https://www.aminer.cn/pub/57d063c7ac44367354291089/robust-camera-motion-estimation-using-direct-edge-alignment-and-sub-gradient-method)
- Interest points "give information similar to optical flow, but with no need for ... brightness constancy or linearity assumptions"; edge methods use only a small fraction of pixels and are confused by texture and clutter. — [Lepetit & Fua 2005](https://infoscience.epfl.ch/record/64661/files/top.pdf?version=1)

### Inferences
- **(inference)** Information counting: a point gives 2 equations on pose, an edgel or a line sample gives 1 (normal direction only); an infinite line gives 2 for the full pose but only 1 for `t` once `R` is fixed. A line's advantage is sub-pixel perpendicular localisation through averaging along its length, not a new kind of constraint. In a textured desk scene with hundreds of SIFT matches, lines add redundancy mostly in directions already constrained.
- **(inference)** The present pipeline is 3D-3D (Kabsch on back-projected points, 5 cm inlier gate), so its residuals are dominated by depth noise, which grows quadratically with range (Q5). Any 2D reprojection residual, whether from points (PnP-style) or lines, replaces a centimetre-level depth-noise residual with a pixel-level one (≈ 3 mm per px at 1.5 m). The switch from 3D-3D to 2D-3D reprojection is probably a larger lever than the choice between lines and points.
- **(inference)** fr1/desk and fr3/long_office are textured, cluttered scenes: the regime where the literature shows the smallest benefit from lines and the highest risk of edge mis-association.

### Gaps
- No source directly compares the *translation* information content of lines, points and dense photometric residuals under matched conditions; the evidence is system-level benchmarks with many confounders.
- Pumarola et al.'s per-sequence TUM numbers (e.g. f3_long_office) were not retrieved. Gomez-Ojeda's stereo PL-SLAM, DVO's own tables and other point-line SLAM systems were not checked.
- Row assignment in Lu & Song's Table 2 was reconstructed from a layout-scrambled text extraction; only the desk row was cross-validated.

---

## Q5. Practical pitfalls: endpoints, occluding edges, texture vs geometric lines, fragmentation, depth at edges

### Takeaway
Use infinite-line (perpendicular / point-to-line) residuals, never endpoint correspondences; obtain 3D lines by robustly fitting many depth samples along the segment rather than back-projecting two endpoints; and treat depth-discontinuity edges with care, taking the foreground depth and discarding the background ("occluded") side. Texture edges on planes are the most reliable for 2D-3D alignment but have no counterpart in a purely geometric 3D line set.

### Cited Findings

**Endpoints and fragmentation**
- "Inconsistent endpoints. Due to partial occlusion, lines often have inconsistent endpoints across images"; "In each image there might be multiple line segments that belong to the same line in 3D"; endpoint-based triangulation performed much worse because endpoints "are often unmatched between line pairs". — [LIMAP, CVPR 2023](https://ar5iv.labs.arxiv.org/html/2303.17504)
- LIMAP optimises each 3D line as a 4-DoF infinite line (Plücker); the residual is the 2D perpendicular distance between projected and observed line, weighted by an angle-consistency term `exp(α(1 − cos∠))`, α = 10, with a Cauchy loss; endpoints are not optimised. — [LIMAP, CVPR 2023](https://ar5iv.labs.arxiv.org/html/2303.17504)
- Bundle adjustment with lines sums squared orthogonal distances from sample points/endpoints of the observed segments to the reprojected infinite line. — [Bartoli & Sturm, CVIU 2005, peer-reviewed (record / search-level)](https://hal.archives-ouvertes.fr/hal-00092589)
- Vakhitov et al.'s algebraic line error is formulated on line endpoints "even when these are not directly observable". — [Vakhitov et al., ECCV 2016](https://link.springer.com/10.1007/978-3-319-46478-7_36)
- Yu et al. minimise point-to-*infinite*-line distance of projected 3D endpoints, normalised by `sqrt(A² + B²)`; they keep a 3D line only if both endpoints project into view, do *no* occlusion check, and note that texture noise "yields fragmented 2D line segments" while some geometric edges are invisible on colour-homogeneous structures such as white walls. — [Yu et al., arXiv 2004.00740](https://ar5iv.labs.arxiv.org/html/2004.00740)

**3D lines from RGB-D depth**
- Back-projecting the two endpoints of a 2D segment "does not work well in practice for two reasons: 1) Depth corruption: depth information is not always available, especially on object boundaries when the depth is discontinuous, and 2) Perspective ambiguity because a line segment in [2D] does not necessarily correspond to a line segment in 3D". — [Lu & Song, ICCV 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- Their remedy: sample `n_s = min(100, ⌊length⌋)` points along the 2D segment, drop samples without depth, back-project, RANSAC-fit a 3D line with a Mahalanobis point-to-line distance, and reject the line if the inlier fraction is below 0.6; then refine by maximum likelihood. — [Lu & Song, ICCV 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- Kinect depth noise model used: `σ_d = c1 d² + c2 d + c3` with c1 = 2.73 × 10⁻³, c2 = 7.4 × 10⁻⁴, c3 = −5.8 × 10⁻⁴ (d in metres). — [Lu & Song, ICCV 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf)
- Kinect v1 lateral noise grows linearly with distance and axial noise quadratically, as functions of distance and surface angle. — [Nguyen, Izadi, Lovell, 3DIMPVT 2012, peer-reviewed (abstract)](https://computer.org/csdl/proceedings-article/3dimpvt/2012/4873a524/12OmNAlvHUP); summary in [Köppel, TU Wien thesis 2016](https://www.cg.tuwien.ac.at/research/publications/2017/koeppel-2016-baa/koeppel-2016-baa-thesis.pdf)

**Occluding / occluded edges and depth discontinuities**
- Edge taxonomy for RGB-D: occluding edges are depth-discontinuity points on the *foreground* object, occluded edges are the corresponding points on the *background*; plus boundary, high-curvature (ridge/valley, from surface-normal gradients) and RGB (Canny on colour, back-projected) edges. — [Choi, Trevor, Christensen, IROS 2013](https://people.csail.mit.edu/cchoi/pub/Choi13iros_edge.pdf)
- "the occluded and occluding edges are not always well defined": surfaces nearly parallel to the viewing direction return no depth, so the detector has to search across invalid pixels to pair the two sides. — [Choi et al., IROS 2013](https://people.csail.mit.edu/cchoi/pub/Choi13iros_edge.pdf)
- In 3D-3D edge ICP, occluding (foreground) edges gave the lowest translational error on FR1 desk (7.3 mm vs 8.6 mm for RGB edges and 13.2 mm for SIFT keypoints). — [Choi et al., IROS 2013](https://people.csail.mit.edu/cchoi/pub/Choi13iros_edge.pdf)
- Canny-VO guards against RGB–depth misalignment at edges by examining a 5 × 5 depth patch around each edge pixel and, at a discontinuity, selecting the smallest (foreground) depth; when changing reference frame, points whose geometric residual exceeds the median are discarded. It also notes inaccurate depth on reflective and transparent surfaces. — [Canny-VO, T-RO 2019](https://ar5iv.labs.arxiv.org/html/2012.08228)
- In model-based tracking, occluding contours are treated separately from fixed model edges: control points on them are generated on the fly from the model projection. — [Lepetit & Fua 2005](https://infoscience.epfl.ch/record/64661/files/top.pdf?version=1)

**Texture vs geometric edges; clutter**
- Occluding or high-curvature edges "are applicable in textureless scenes, while RGB edges can well represent textured scenes"; on FR1 floor, with few geometric edges, texture is what makes registration work. — [Choi et al., IROS 2013](https://people.csail.mit.edu/cchoi/pub/Choi13iros_edge.pdf)
- Wrong edge correspondences "arise from occlusions, shadows, texture on the object itself, or background clutter", and are more damaging for simple box-like geometry. — [Lepetit & Fua 2005](https://infoscience.epfl.ch/record/64661/files/top.pdf?version=1)
- Structure that constrains only some directions leaves a degree of freedom unobservable in edge alignment (fr3/structure_notexture_near). — [Canny-VO, T-RO 2019](https://ar5iv.labs.arxiv.org/html/2012.08228)

### Inferences
- **(inference)** Depth noise from Lu & Song's formula: ≈ 0.5 mm at 0.5 m, 2.9 mm at 1 m, 6.7 mm at 1.5 m, 11.8 mm at 2 m, 26 mm at 3 m. A 3D line fitted through ~100 depth samples at 1.5 m can be located far better than a single point, provided the samples lie on one surface; at 3 m single-sample noise (2.6 cm) already exceeds the translation error being corrected.
- **(inference)** Three kinds of image line behave differently for 2D-3D alignment:
  - *Texture lines on a plane* (book covers, posters, keyboard print): depth is well defined on both sides, 3D position is stable across views; the best candidates.
  - *Crease edges* (table rim, where two surfaces meet): real, view-independent 3D geometry, but depth near the crease is noisy or missing.
  - *Occluding edges*: the image edge belongs to the foreground object; depth samples straddle foreground and background, and mixing them gives a 3D line floating between surfaces. For curved objects (mugs, cables) the apparent contour is not a fixed 3D curve at all and moves over the surface with viewpoint; such edges must be excluded or handled as silhouettes.
- **(inference)** If "the sharpest 3D line" is taken from a 3DGS map rather than from depth, it has been reconstructed with the very poses under correction, so its position carries those errors (averaged over the views that saw it). Aligning one frame to it pulls that frame towards the map consensus, which helps consistency (what 3DGS rendering needs) but does not guarantee movement towards ground truth.
- **(inference)** Selecting only "sharp, fine" lines biases the sample towards thin structures and high-contrast texture, which are also where RGB–depth registration error, rolling shutter and motion blur matter most; Canny-VO's ≈ 1 px residual scale at ground-truth poses suggests a realistic systematic floor of about a pixel.

### Gaps
- Bartoli & Sturm 2005 and Vakhitov et al. 2016 were confirmed only at abstract/search level; the exact residual definitions should be re-checked in the PDFs before being quoted as formulas.
- No source quantified the error of 3D lines extracted at Kinect depth discontinuities (e.g. bias in mm), nor the RGB–depth registration error of the TUM fr1/fr3 sensors.
- Nothing was found on extracting lines from a 3D Gaussian map in the classical literature (out of scope here); the statement about map-derived lines is inference.
- Line3D++, LSD/EDLines/ELSED detector repeatability and line-descriptor matching failure rates were not researched.
