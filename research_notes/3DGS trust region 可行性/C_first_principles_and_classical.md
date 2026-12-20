# C — First principles and classical evidence: how camera-pose errors become per-pixel residuals, and how classical direct / RGB-D / MVS systems select, weight and order pixel trust relative to pose estimation

Notes for the report writer. "Computed" numbers come from my own script (pure Python, exact homography for rotation, pinhole model, 640×480, principal point at the image centre): `F:\Temp\claude\s\174793706671\scratchpad\scripts_c\disp_pure.py` (scratch; may be cleared). Sources marked "(not re-fetched)" are standard references cited from background knowledge, not re-read in this session; every other source was opened and the quoted facts were checked in its text.

## Q1. Pose error → image displacement → photometric residual: which pixels to trust under rotation vs translation errors, and what a per-pixel mask cannot fix

### Takeaway
A rotation error moves every pixel by about f·δθ whatever its depth: ×1.0 at the centre and ×1.3–1.45 at the borders for pitch/yaw, and roll adds r·δθ. At this project's L5 levels (4.44° on fr3, 7.34° on fr1) every pixel is 35–80 px off, so no correctly placed subset of pixels exists to keep. A translation error moves pixels by f·|δt|/Z, so far pixels are more trustworthy. At L5 (7.46 cm on fr1, 12.6 cm on fr3), though, even pixels 4 m away move 10–17 px. Only at errors of about 1 cm or less does a "far pixels" mask leave a usable set (Z ≳ 1.3 m gives less than 3 px). The residual is about ∇I·d, so both the damage to the map and the information about the pose sit on high-gradient pixels. A mask can limit the damage. It cannot re-register any pixel and cannot see a rigid offset of the whole map (gauge). A mask that drops every misaligned pixel also removes the pose optimiser's signal.

### Cited Findings
- Instantaneous image-motion field: the rotational part does not depend on scene depth, and the translational part scales with inverse depth. — [Longuet-Higgins & Prazdny 1980](https://doi.org/10.1098/rspb.1980.0057) (not re-fetched). For the pinhole model see [Hartley & Zisserman](https://www.robots.ox.ac.uk/~vgg/hzbook/) and [Szeliski, 2nd ed.](https://szeliski.org/Book/) (not re-fetched).
- LSD-SLAM states the same thing for residual noise: "For pure rotation, depth noise has no effect on the residual noise and hence all normalization factors are the same. For z translation depth noise has no effect for pixels in the center of the image, while for x translation it only affects residuals with intensity-gradient in x direction." — [Engel et al. 2014 (LSD-SLAM), Fig. 4](https://jakobengel.github.io/pdf/engel14eccv.pdf)
- Direct methods linearise the residual to first order in the pose ("we need to compute the first order Taylor approximation of r_i(ξ)"). Because "the linearization is only valid for small ξ", they use a coarse-to-fine image pyramid, which handles "even large translational and rotational motions". — [Kerl et al. 2013, DVO (ICRA)](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- DSO says the linearisation of the image "is only valid in a 1-2 pixel radius", so the initial estimate must put the projected point within about 1–2 px of the truth. DSO uses a multi-scale pyramid and a constant-motion model, and if tracking fails it tries up to 27 small rotations at the coarsest level. — [Engel, Koltun, Cremers 2018 (DSO)](https://arxiv.org/abs/1607.02565)
- DSO also reports that geometric noise (for example from unmodelled rolling shutter) "has a much more severe effect" on the direct method than photometric noise. In its synthetic geometric-noise experiment the optimisation "fails entirely" for δ_g > 1.5 (pixel-scale distortion, as defined in the paper). — [DSO](https://arxiv.org/abs/1607.02565)
- DSO down-weights high-gradient pixels with w_p = c²/(c² + ‖∇I(p)‖²) and applies a Huber norm over an 8-pixel residual pattern. — [DSO](https://arxiv.org/abs/1607.02565)
- Rotation and translation are inherently confusable: under noise, "many quite different motion solutions" give flow fields close to the true one, and Adiv describes these ambiguities as algorithm-independent. — [Adiv 1989, IEEE TPAMI 11(5):477–489](https://dblp.org/rec/journals/pami/Adiv89); abstract summary at [scilit](https://scilit.net/publications/fbeb515450c1fba21eef36b0e99e806d). Only abstract-level information was retrieved.
- splatfacto (nerfstudio v1.1.5) trains with `main_loss = (1 − 0.2)·L1 + 0.2·(1 − SSIM)` (`ssim_lambda = 0.2`). The main loss has no depth term, and the camera-optimizer loss is added during training. — [splatfacto.py v1.1.5](https://github.com/nerfstudio-project/nerfstudio/blob/v1.1.5/nerfstudio/models/splatfacto.py)
- TUM intrinsics:
  - Freiburg 1 RGB: fx = 517.3, fy = 516.5, with non-zero distortion.
  - Freiburg 3 RGB: fx = 535.4, fy = 539.2, already undistorted.
  - Default: fx = 525.0.
  - Source: [TUM RGB-D file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats)

### Inferences

#### Derivation (compact, first principles)
1. **Error model.** The training camera is wrong by a small perturbation in the camera frame, δR = exp([ω]×) and δt. A true camera-frame point X_c is then modelled at X̃_c = δR·X_c + δt. Use normalised coordinates x = X/Z, y = Y/Z and pixels u = f·x + c_x. To first order:
   - d_u ≈ f[(1+x²)ω_y − x·y·ω_x − y·ω_z] + f(δt_x − x·δt_z)/Z
   - d_v ≈ f[−(1+y²)ω_x + x·y·ω_y + x·ω_z] + f(δt_y − y·δt_z)/Z
   - **Rotation part.** It does not depend on Z. At the principal point it is f·|ω⊥|. Toward the borders it grows by the factor (1+x²); with x_max = 320/547 = 0.585 that is ×1.34 to first order and ×1.45 exactly at 7.3°. Roll gives r·|ω_z|, where r is the distance from the centre: 0 at the centre, 320 px at the edge midpoints, 400 px at the corners.
   - **Translation part.** A lateral error gives f·|δt⊥|/Z, the same across the image at a given depth. An axial error gives a radial r·δt_z/Z, which is zero at the centre.
   - **Isotropic random errors** with RMS angle θ and RMS translation τ give an RMS displacement at the centre of √(2/3)·f·θ and √(2/3)·f·τ/Z.
2. **Residual.** If the map were the true scene, the render at the wrong pose is I(u + d(u)). The residual is then r(u) = I(u+d) − I(u) ≈ ∇I(u)ᵀd(u) while |d| stays inside the linear range (about 1–2 px, per DSO). Beyond that it saturates at the local contrast; a simple model for an edge of contrast ΔI and width w is ≈ ΔI·min(1, |d|/w). Only the component of d along ∇I matters (aperture effect, consistent with LSD-SLAM Fig. 4). With fixed wrong poses, a 3DGS map gets inconsistent targets for the same surface. It either blurs over the spread of d across views or, when the spread is larger than the texture scale, explains them with floaters or view-dependent colour.
3. **Gaussian-optimal soft weight (a principled "trust mask").**
   - Let the projected position carry displacement covariance Σ_d(u) = J_d(u,Z)·Σ_ξ·J_d(u,Z)ᵀ. Here J_d = ∂d/∂ξ is 2×6; its rotation columns do not depend on Z and its translation columns scale with 1/Z.
   - Then Var[r(u)] ≈ σ_I² + ∇Iᵀ·Σ_d·∇I, so the Gaussian-optimal weight is **w(u) = 1/(σ_I² + ∇I(u)ᵀ·Σ_d(u)·∇I(u))**.
   - For isotropic Σ_d = σ_d²·I this is DSO's form c²/(c² + ‖∇I‖²), up to scale, with c = σ_I/σ_d. LSD-SLAM uses the same propagation idea for depth variance; here it is applied to pose variance.
   - **Rotation error:** σ_d ≈ f·θ/√3 per axis and almost uniform, so the weight depends essentially only on ‖∇I‖.
   - **Translation error:** σ_d ∝ f·τ/Z, so textured pixels get weight ∝ Z² (far pixels trusted more). Axial errors also down-weight the border.
   - **Size of the knee c.** Assume σ_I ≈ 2–3 grey levels (8-bit; my assumption, not looked up).
     - At L5 rotation, σ_d is about 35–55 px per axis, so c ≈ 0.04–0.09 levels/px: every textured pixel is effectively masked and only flat regions keep weight.
     - At WP2's −1 dB level (σ_d ≈ 2–3 px), c ≈ 1 level/px, so weak edges keep weight.
     - So at L5 a principled soft mask reduces to "learn flat colour only". Texture can only come from correcting the pose.
4. **Gauge.** For any rigid G and every training view k and pixel u, r_k(u; G·map, T_k·G⁻¹) = r_k(u; map, T_k). A per-pixel weighting only multiplies these invariant residuals, so a rigid offset of the whole map and all cameras together is invisible to every mask and to the training loss. Only an anchor can see it: a pose prior, a fixed reference frame, mean-zero corrections, or the test-time protocol itself (rendering at the given test poses).
5. **Masking removes the pose signal.**
   - The pose gradient is g_k = Σ_u w(u)·r(u)·J_r(u) and the information is H_k = Σ_u w(u)·J_rᵀ·J_r, with J_r = ∇Iᵀ·J_d.
   - A hard mask that drops large-|r| pixels removes exactly the terms whose r ≈ ∇Iᵀd points along the correction.
   - With a redescending weight (Tukey, truncated least squares) and an initial |d| beyond the cut-off, g_k goes to 0 and the pose stays wrong.
   - splatfacto's L1 term is an M-estimator with IRLS weight 1/|r|: it down-weights large residuals but never to zero. Adding a hard trust mask turns it into a redescending estimator, so the DVO evidence about Tukey weights (Q2) applies.

#### Numeric tables for this project (computed)
**Table 1 — Displacement from rotation only [px]** (exact K·δR·K⁻¹; independent of depth). "Edge mid" is the right-edge midpoint for yaw; for roll it is r = 320 px.

| f [px] | δθ | yaw/pitch: centre / edge mid / corner | roll: centre / edge mid / corner | random axis (isotropic), RMS: centre / corner / image mean |
|---|---|---|---|---|
| 546.8 (fr1 undist.) | 0.3° | 2.9 / 3.9 / 3.9 | 0 / 1.7 / 2.1 | 2.3 / 3.3 / 2.7 |
| 546.8 | 0.5° | 4.8 / 6.4 / 6.6 | 0 / 2.8 / 3.5 | 3.9 / 5.5 / 4.5 |
| 546.8 | 2° (Mixed) | 19.1 / 26.2 / 26.7 | 0 / 11.2 / 14.0 | 15.6 / 22.0 / 17.9 |
| 546.8 | 4.44° | 42.5 / 59.7 / 60.9 | 0 / 24.8 / 31.0 | 34.7 / 49.1 / 39.9 |
| 546.8 | 7.34° (fr1 L5) | 70.4 / 102.3 / 104.5 | 0 / 41.0 / 51.2 | 57.5 / 81.8 / 66.3 |
| 535.4 (fr3) | 0.3° | 2.8 / 3.8 / 3.9 | 0 / 1.7 / 2.1 | 2.3 / 3.3 / 2.6 |
| 535.4 | 2° | 18.7 / 25.9 / 26.4 | 0 / 11.2 / 14.0 | 15.3 / 21.9 / 17.7 |
| 535.4 | 4.44° (fr3 L5) | 41.6 / 59.2 / 60.5 | 0 / 24.8 / 31.0 | 34.0 / 48.7 / 39.3 |
| 535.4 | 7.34° | 69.0 / 101.4 / 103.8 | 0 / 41.0 / 51.2 | 56.3 / 81.1 / 65.3 |
| 525.0 | 7.34° | 67.6 / 100.7 / 103.2 | 0 / 41.0 / 51.2 | 55.2 / 80.5 / 64.4 |

**Table 2 — Displacement from lateral translation, f·|δt|/Z [px]** (full magnitude in the image plane; for an isotropic random direction multiply by 0.816). Values for f = 535.4 are 2% below those for f = 546.8.

| f | \|δt\| | Z=0.5 m | 1.0 | 1.5 | 2.0 | 3.0 | 4.0 | Z needed for <1 px | Z needed for <3 px |
|---|---|---|---|---|---|---|---|---|---|
| 546.8 | 0.65 cm | 7.1 | 3.6 | 2.4 | 1.8 | 1.2 | 0.9 | 3.6 m | 1.2 m |
| 546.8 | 0.7 cm | 7.7 | 3.8 | 2.6 | 1.9 | 1.3 | 1.0 | 3.8 m | 1.3 m |
| 546.8 | 3 cm (Mixed) | 32.8 | 16.4 | 10.9 | 8.2 | 5.5 | 4.1 | 16.4 m | 5.5 m |
| 546.8 | 7.46 cm (fr1 L5) | 81.6 | 40.8 | 27.2 | 20.4 | 13.6 | 10.2 | 40.8 m | 13.6 m |
| 535.4 | 12.6 cm (fr3 L5) | 134.9 | 67.5 | 45.0 | 33.7 | 22.5 | 16.9 | 67.5 m | 22.5 m |

**Table 3 — Axial (forward/backward) error δt_z: radial displacement r·δt_z/(Z−δt_z) [px]**, at the corner (r = 400) / edge midpoint (r = 320). It is 0 at the centre.

| δt_z | Z=1 m | Z=2 m | Z=3 m |
|---|---|---|---|
| 0.7 cm | 2.8 / 2.3 | 1.4 / 1.1 | 0.9 / 0.7 |
| 3 cm | 12.4 / 9.9 | 6.1 / 4.9 | 4.0 / 3.2 |
| 7.46 cm | 32.2 / 25.8 | 15.5 / 12.4 | 10.2 / 8.2 |
| 12.6 cm | 57.7 / 46.1 | 26.9 / 21.5 | 17.5 / 14.0 |

**Table 4 — Rotation ↔ translation equivalence.** Lateral translation δt = Z·δθ that gives the same centre displacement as a pitch/yaw of δθ at scene depth Z.

| δθ | Z=1 m | 1.5 m | 2 m | 3 m |
|---|---|---|---|---|
| 0.3° | 0.5 cm | 0.8 | 1.0 | 1.6 |
| 0.5° | 0.9 | 1.3 | 1.7 | 2.6 |
| 2° | 3.5 | 5.2 | 7.0 | 10.5 |
| 4.44° | 7.7 | 11.6 | 15.5 | 23.2 |
| 7.34° | 12.8 | 19.2 | 25.6 | 38.4 |

- **What the 6 cm NF shift corresponds to.** Under rotation-only noise NF moves camera centres by about 6 cm. That equals absorbing 3.4° of rotation (Z = 1 m), 2.3° (1.5 m), 1.7° (2 m) or 1.15° (3 m). This is a modest share of the injected 4.4–7.3° RMS, so it is consistent with partial compensation.
- **What remains after compensation.** Suppose the translation compensates the rotation for depth Z0 = 1.5 m. The fraction of displacement left over is (1 + x²/f²) − Z0/Z:

  | scene depth Z | 1 m | 1.5 m | 2 m | 3 m |
  |---|---|---|---|---|
  | at the image centre | −0.50 | 0 | +0.25 | +0.50 |
  | at the right edge | −0.16 | +0.34 | +0.59 | +0.84 |

  The compensation is exact only near Z0 and near the image centre. Rotation and translation can be told apart only through depth variation and the wide-angle border pixels.

**Table 5 — Project anchors in pixels** (f = 546.8):
- **WP2 −1 dB point, rotation 0.3–0.5°:** 2.9–4.8 px (yaw, centre) or 2.3–3.9 px (isotropic RMS).
- **WP2 −1 dB point, translation 6–7 mm:** 3.3–3.8 px at Z = 1 m, 2.2–2.6 at 1.5 m, 1.6–1.9 at 2 m, 1.1–1.3 at 3 m.
- So both error types reach −1 dB at about 2–5 px of image displacement.
- **NF rigid map shift, 1.4–3.2 cm:** 5.1–11.7 px at Z = 1.5 m (3.1–7.0 px at 2.5 m). This is above the −1 dB band, consistent with the +0.9 to +3.1 dB that re-anchoring recovers.
- **Robust's 1.8–2.6 cm trajectory offset:** 6.6–9.5 px at 1.5 m (3.9–5.7 at 2.5 m). Consistent with its ≈3 dB loss on Clean.
- **Mixed (2° + 3 cm):** the rotation share is about 15.6 px isotropic RMS and the translation share about 8.9 px at 1.5 m, so rotation dominates.

#### Consequences for which pixels to keep or drop
- **Rotation errors.** Depth does not matter for trust. Border pixels are only a little worse (×1.3–1.5 for pitch/yaw; roll adds up to 51 px at 7.34°). Trust is set by the gradient, since the residual is ∝ ‖∇I‖·f·δθ. At L5 there is no correctly registered subset, so a mask only limits damage and the pose has to be corrected.
- **Translation errors.**
  - Lateral errors: weight should scale as Z². Axial errors: trust the centre more than the border.
  - At about 1 cm or less, pixels beyond ≈ 1.3 m are within 3 px, so a depth-gated mask is useful.
  - At 3 cm, only Z ≳ 5.5 m would be within 3 px, which is beyond the Kinect's useful range. At L5 no pixel is within 3 px.
- **High-gradient pixels.** They do the most damage when used to update the map, and they carry the most pose information (Fisher information ∝ ‖∇I‖²). Classical systems resolve this conflict by giving the pose update and the map update different pixel sets or weights (Q2).
- **What a mask cannot fix:**
  - (a) misregistration of every pixel under rotation error;
  - (b) a global rigid offset (gauge), which no residual can see;
  - (c) slowly varying, temporally correlated drift. Neighbouring frames then agree with each other, and residual-based masks measure disagreement, not absolute error;
  - (d) the rotation–translation ambiguity. Masks that keep only far pixels, only near pixels or only the image centre shrink the depth range and the perspective cue, and make it worse (Table 4);
  - (e) the pose signal. A mask that removes every misaligned pixel removes it.
- **One criterion in pixels.** WP2's −1 dB thresholds correspond to about 2–5 px for both error types. Together with DSO's 1–2 px linearisation radius and its failure at δ_g > 1.5, this suggests expressing trust as a single criterion in pixels (predicted |d|, or predicted residual variance) rather than as separate rotation and translation rules.

### Gaps
- I did not re-read Longuet-Higgins & Prazdny in this session; the derivation above stands on its own, and its sign convention is mine.
- The distribution of the injected rotation axes and translation directions in WP-L5 is unknown to me. The isotropic-RMS columns assume isotropy, and the full-magnitude columns are worst-case directions.
- I did not look up σ_I for the Kinect v1 RGB camera, so the knee values c are illustrative.
- I found no literature that measures 3DGS/NeRF PSNR against pixel displacement. The "−1 dB ≈ 2–5 px" equivalence comes from WP2's own thresholds.

## Q2. How classical direct VO/SLAM, RGB-D fusion and MVS choose and weight pixels, and whether weights are computed before, after, or with the pose

### Takeaway
The classical systems use three tiers:
1. Pose-independent pre-selection and priors, computed before the pose: gradient-based point selection, depth validity, sensor-noise models, time windows.
2. Residual-based robust weights re-estimated at every Gauss–Newton/IRLS iteration of pose estimation. They are heavy-tailed (Huber, Student-t) rather than hard-redescending, and use coarse-to-fine or ramped schedules.
3. After the pose converges: verification, pruning, and map integration with the final pose, plus re-integration when poses change.

Tracking (pose) and mapping (fusion or BA) often use different pixel sets or weights, and the map is always updated with the converged pose.

### Cited Findings
- **DVO.**
  - DVO registers consecutive RGB-D frames directly by minimising the photometric error over all pixels. It adds per-pixel weights from a t-distribution, w(r) = (ν+1)/(ν + (r/σ)²), and "determined degrees of freedom to ν = 5".
  - It solves with IRLS, "where the computation of weights and the estimates of ξ is alternated until convergence". The scale σ is recomputed in every IRLS iteration from a recursive equation that "converges in few iterations".
  - It also adds a constant-velocity motion prior.
  - Source: [Kerl et al. ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- **DVO evidence on weight functions.**
  - Residuals on TUM fr1/desk are not well fit by a Gaussian; a t-distribution "matches the observed residuals nicely".
  - Tukey weights "generally degrade the performance, because it overestimates the number of outlier pixels and thus neglects valuable information".
  - Average drift RMSE over the four TUM "desk" sequences: 0.0588 m/s with no weights, 0.1491 with Tukey, 0.0432 with the t-distribution, and 0.0428 with the t-distribution plus temporal prior.
  - With a synthetic moving object: least squares 5.0 cm/s, Tukey 2.7 cm/s, t-distribution 1.3 cm/s.
  - Source: [Kerl et al. ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- **DVO-SLAM** uses a bivariate t-distribution over (photometric, depth) residuals: "At each iteration we re-estimate the scale matrix Σ and the weights w_i using a standard expectation maximization algorithm for the t-distribution". The t-distribution "can be interpreted as an infinite mixture of Gaussians". The combined photometric and depth error "performs well in scenes with low texture as well as low structure". — [Kerl et al. IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- **DSO point selection (before the pose).**
  - N_p = 2000 candidate points per keyframe.
  - The image is split into 32×32 blocks with a region-adaptive threshold: the block's median gradient plus g_th = 7.
  - The highest-gradient pixel in each d×d block is taken if it is above threshold; this repeats with 2d and 4d blocks at lower thresholds, and d adapts to hit the target count.
  - Selection runs on the raw images.
  - Source: [DSO](https://arxiv.org/abs/1607.02565)
- **DSO outliers (after the pose).** Observations whose photometric error exceeds a threshold are removed; the threshold adapts to the frame's median residual and is looser for motion-blurred ("bad") frames. Observations of points not seen in the last two keyframes are dropped, and frames with less than 5% of their points visible in the newest keyframe are marginalised. — [DSO](https://arxiv.org/abs/1607.02565)
- **DSO tracking vs mapping sets.**
  - New frames are tracked only against the latest keyframe, using the active points projected into it and dilated into a semi-dense depth map.
  - The windowed photometric BA optimises the active points.
  - Candidate points are tracked separately by epipolar search, and their depth "only serves as initialization once the point is activated".
  - Order: the frame pose is estimated first, then the keyframe decision is made, then the window is optimised.
  - Source: [DSO](https://arxiv.org/abs/1607.02565)
- **LSD-SLAM.**
  - Depth and variance exist only for pixels "in the vicinity of sufficiently large intensity gradient, hence semi-dense".
  - Tracking minimises a variance-normalised photometric residual under a Huber norm with IRLS: "In each iteration, a weight matrix W = W(ξ(n)) is computed which down-weights large residuals".
  - The mapping component "uses tracked frames to either refine or replace the current keyframe" (pose first, then per-pixel depth filtering).
  - Source: [Engel et al. 2014](https://jakobengel.github.io/pdf/engel14eccv.pdf)
- **KinectFusion.**
  - Tracking uses all depth pixels, with projective data association re-evaluated at each ICP iteration. Correspondences are rejected by thresholds on distance (ε_d) and normal angle (ε_θ).
  - Fusion uses the tracked pose and a TSDF weight ∝ cos(θ)/R_k(x), although "letting W_Rk(p) = 1, resulting in a simple average, provides good results".
  - Source: [Newcombe et al. ISMAR 2011](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/ismar2011.pdf)
- **ElasticFusion.**
  - Tracking cost: E_track = E_icp + w_rgb·E_rgb with w_rgb = 0.1, solved by Gauss–Newton with a 3-level coarse-to-fine pyramid, against the predicted depth and colour of the active model.
  - "Only surfels which are marked as active model surfels are used for camera pose estimation and depth map fusion"; surfels not updated for longer than δt become inactive. Surfel fusion follows Keller et al.'s rules and happens after tracking.
  - Local loop closures are accepted only if the eigenvalues of Σ = (JᵀJ)⁻¹ are below a conservative threshold μ.
  - Sources: [Whelan et al. RSS 2015](https://www.roboticsproceedings.org/rss11/p01.pdf); the default surfel confidence threshold of 10 is from the [ElasticFusion README](https://github.com/mp3guy/ElasticFusion).
- **BundleFusion: filters applied after an alignment has been computed.**
  - A Kabsch fit on SIFT correspondences is rejected if its max residual is > 0.02 m or a covariance condition number is > 100.
  - Keypoint sets spanning < 0.032 m² are rejected as ambiguous.
  - Dense two-sided verification uses the computed T_ij on 80×60 downsampled frames, with τ_d = 0.15 m, τ_n = 0.9 and τ_c = 0.1. A pair is rejected if reprojection error is > 0.075 m or there are too few valid pixels.
  - For Kinect data the thresholds are looser: a dense reprojection threshold of 0.3 m and pruning of residuals > 0.16 m.
  - Source: [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- **BundleFusion: schedules, gauge and map updates.**
  - E_align = w_sparse·E_sparse + w_dense·E_dense, with "w_dense linearly increased"; "as the poses fall into the basin of convergence of the dense term, it becomes more reliable".
  - After each optimisation, all correspondences of the frame pair that causes r_max > 0.05 m are removed.
  - The reference frame's transform "is not a free variable".
  - The map is updated after the poses: frames are de-integrated at their old pose and re-integrated at the new one, in order of pose change.
  - Source: [Dai et al. 2017](https://arxiv.org/abs/1604.01093)
- **BAD SLAM.**
  - Geometric residuals use Tukey's biweight; photometric residuals, built from gradients for robustness to photometric changes, use Huber. Depth σ grows quadratically with depth (δ·d²/(b·f)).
  - Optimisation alternates: surfel normals, then surfel positions and descriptors, then keyframe poses, then (optionally) intrinsics, until "no keyframe moved".
  - Surfels are created in 4×4 px cells.
  - A pixel is an outlier if, projected into the other keyframes, it has n_C < n_min = min(3, 1+⌊0.2|K|⌋) consistent observations or more free-space violations than consistent ones (n_V > n_C).
  - Ablation: photometric-only residuals are "much worse" than with geometric residuals.
  - The convergence region of direct BA "is small", and the authors suggest coupling it "with a well-converging but inaccurate method … while acting as a refinement".
  - Source: [Schöps et al. CVPR 2019](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **COLMAP MVS.**
  - Per-pixel view selection (occlusion indicators Z) is inferred jointly with depth and normals by variational inference / generalised EM: the E-step runs forward-backward on a hidden Markov chain and the M-step uses PatchMatch.
  - There are two stages. The first estimates depth photometrically only. The second adds geometric consistency (forward-backward reprojection error ψ) by coordinate descent, holding all other images fixed.
  - Filtering keeps observations with at least s = 3 views that are both photometrically and geometrically consistent.
  - Fusion builds clusters of consistent pixels under depth, normal and reprojection constraints, and fuses clusters with at least 3 elements.
  - The paper notes that most earlier methods applied consistency "as a post-processing step".
  - Source: [Schönberger et al. ECCV 2016](https://demuc.de/papers/schoenberger2016mvs.pdf)

### Inferences
**When classical systems compute pixel trust, relative to the pose** (summary of the findings above):

| System | Before the pose (static, pose-independent) | Re-estimated every iteration (jointly with the pose) | After pose convergence (verify, prune, integrate) | Tracking vs mapping pixel sets |
|---|---|---|---|---|
| DVO / DVO-SLAM | all pixels with valid depth; image pyramid | t-distribution weights + scale (EM) each IRLS iteration; motion prior | keyframe and loop-closure validation (entropy ratio) | odometry; graph over keyframes |
| DSO | 2000 gradient-selected points per keyframe | Huber + gradient weight in every GN iteration | drop observations above a median-adaptive threshold; drop points unseen in 2 keyframes | tracking: projected and dilated active points; BA: active points; candidates separate |
| LSD-SLAM | semi-dense support around high gradient | variance-normalised Huber IRLS | keyframe depth filtering with the tracked pose | tracking on keyframe points; mapping refines keyframe depth |
| KinectFusion | all valid depth | ε_d / ε_θ data association every ICP iteration | TSDF fusion with the final pose | both use all pixels |
| ElasticFusion | active-model time window δt | ICP + 0.1·RGB, 3-level pyramid | fusion after tracking; loop closures gated on covariance eigenvalues | both on active surfels |
| BundleFusion | SIFT keypoints | sparse→dense ramp (w_dense increases) | Kabsch / condition / area / dense-verification filters; residual pruning after every solve; de-/re-integration | pose: sparse + 80×60 dense; map: full-resolution TSDF |
| BAD SLAM | keyframes; 4×4-cell surfels; multi-view n_C/n_V filter | Tukey (geometric) + Huber (photometric) inside alternating BA | surfel cleanup and merging with the same criteria | BA over keyframes only |
| COLMAP MVS | source-view pre-selection | view selection Z inferred jointly (GEM); stage 2 adds geometric consistency | filtering (≥3 consistent views) and fusion (clusters of ≥3) | n/a |

- **Why each tier sits where it does.**
  - Whether a residual is an outlier depends on the current pose, so robust weights are recomputed at every iteration. Weights fixed at a wrong pose would label correct pixels as outliers.
  - Information content and sensor validity do not depend on the pose, so they are computed once, beforehand, with no risk of circularity.
  - Verification is only meaningful once the alignment is inside its basin of convergence, so it comes afterwards. That is why BundleFusion ramps w_dense, COLMAP runs photometric then geometric, and DVO, ElasticFusion and DSO use coarse-to-fine.
- **Mapping the tiers onto a 3DGS trust mask.**
  - *Before pose correction:* only a pose-independent prior mask. Examples are depth validity and distance to depth discontinuities, saturation or specularity, a blur or rolling-shutter score from the image, and gradient structure.
  - *Jointly:* robust residual weights for the pose update, re-estimated every iteration, heavy-tailed, with a coarse-to-fine or blurred-render schedule, and never hard zeros at the start.
  - *After the poses have converged or been verified:* let the map learn high-gradient detail with weights from geometric multi-view consistency at the corrected poses. This mirrors "fusion after tracking". Fine-tuning the map after freezing the poses is the analogue of BundleFusion's de-/re-integration.
- **Separate weights for pose and map gradients in NF.** Use two losses, one per parameter group, with stop-gradient. This mirrors DSO, LSD-SLAM and ElasticFusion, where tracking and fusion are separate steps with different pixel sets or weights.
- **Depth residuals for the pose.** Every RGB-D system above uses depth or geometric residuals for pose: ICP in KinectFusion and ElasticFusion, the depth term in DVO-SLAM and BAD SLAM, and the dense geometric term in BundleFusion. BAD SLAM's ablation shows photometric-only is much worse. splatfacto's pose updates are photometric-only (L1 + SSIM), which plausibly explains why NF trades rotation for translation (Q4).
- **A classical argument for "Robust first, then NF".** BAD SLAM recommends coupling a well-converging but inaccurate method with a direct refinement. In this project that would mean starting the NF refinement from Robust's poses, which are about 2 cm off.

### Gaps
- Keller et al. 2013's fusion rules (I recall a radial confidence weight that falls with distance from the image centre) were not verified. The ElasticFusion shader files I tried returned 404, and the RSS paper only defers to Keller et al.
- In DVO's Table IV, PDF text extraction made the per-sequence rows (fr1/desk vs fr1/desk2) and the velocity column ambiguous. I quote only the four-sequence averages, which I checked against the row values.
- I did not extract BAD SLAM's front-end tracking details or BundleFusion's exact photometric and geometric dense-term weights.

## Q3. Estimation theory for alternating weights and parameters (IRLS / EM / trimmed LS / GNC): convergence, bias, confirmation bias, gauge and identifiability

### Takeaway
Re-weighting schemes are block-coordinate descent on a joint objective in (θ, w); this is the Black–Rangarajan duality. The family includes IRLS for M-estimators, EM for Student-t or mixture models, and C-steps for trimmed least squares. Each step lowers the cost, but the method only reaches a local minimum, which depends on the starting θ.

When the weights come from residuals of the very model being fitted, a wrong start down-weights the data that would correct it (confirmation bias). Hard redescending weights are the most exposed: on TUM, DVO found Tukey worse than no weighting. The remedies are:
- heavy-tailed rather than hard weights;
- coarse-to-fine or annealed schedules (GNC);
- trust evidence that does not come from the fitted model;
- explicit gauge fixing.

### Cited Findings
- **Black–Rangarajan duality.** A robust cost ρ(r) equals the minimum over a weight w ∈ [0,1] of w·r² + Φ_ρ(w) (an "outlier process"), and common robust costs satisfy the required conditions. The resulting joint problem "remains hard to solve, due to its non-convexity", and local optimisation from an initial guess yields "brittle solutions". — [Yang et al. 2020 (GNC), Sec. III](https://arxiv.org/abs/1909.08605), reviewing [Black & Rangarajan 1996](https://doi.org/10.1007/BF00131148) (original not re-fetched)
- **GNC.**
  - It alternates a weighted least-squares variable update with a closed-form weight update.
  - The control parameter μ starts from a convex surrogate and gradually restores the non-convex cost:
    - Geman–McClure: the surrogate is convex for large μ and recovers ρ at μ = 1.
    - Truncated least squares: the surrogate is convex as μ → 0 and recovers ρ as μ → ∞.
  - "The solution obtained at each iteration is used as the initial guess for the subsequent iteration".
  - It needs no initial guess and is robust to 70–80% outliers.
  - Source: [Yang et al. 2020](https://arxiv.org/abs/1909.08605)
- **Zach's lifting** treats the weights as auxiliary variables and "alternates updates on the estimates and the auxiliary variables; the approach still requires an initial guess". — description in [Yang et al. 2020](https://arxiv.org/abs/1909.08605); original [Zach 2014, ECCV](https://doi.org/10.1007/978-3-319-10602-1_50) (not re-fetched)
- **DVO / DVO-SLAM** alternate weights and pose (IRLS), re-estimate σ (or Σ via EM) every iteration, and found redescending Tukey weights "neglect valuable information" (numbers in Q2). — [Kerl ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf); [Kerl IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
- **Trimmed least squares.** A C-step fits on the h smallest residuals, recomputes all residuals and re-selects. It never increases the LTS objective and converges in finitely many steps, but only to a local optimum, which is why many random starts are used. — [Rousseeuw & Van Driessen 2006](https://doi.org/10.1007/s10618-005-0024-4) (not re-fetched)
- **Annealing and relative thresholds in classical systems:**
  - DSO's outlier threshold is relative to the median residual and looser for bad frames — [DSO](https://arxiv.org/abs/1607.02565).
  - BundleFusion ramps up w_dense once the poses are in the basin — [BundleFusion](https://arxiv.org/abs/1604.01093).
  - COLMAP runs photometric inference before adding geometric consistency — [Schönberger 2016](https://demuc.de/papers/schoenberger2016mvs.pdf).
- **Gauge.**
  - DSO names "absolute pose and scale" as the non-linear null-spaces of its energy and uses First-Estimate Jacobians, which are "required to maintain consistency" — [DSO](https://arxiv.org/abs/1607.02565).
  - BundleFusion fixes the reference frame's transform — [BundleFusion](https://arxiv.org/abs/1604.01093).
  - Gauge freedom in bundle adjustment is treated in depth by [Triggs et al. 2000](https://doi.org/10.1007/3-540-44480-7_21) (not re-fetched).
- **Identifiability and conditioning gates.**
  - BundleFusion rejects an alignment if any covariance condition number is > 100 — [BundleFusion](https://arxiv.org/abs/1604.01093).
  - ElasticFusion accepts a loop closure only if all eigenvalues of (JᵀJ)⁻¹ are < μ — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf).
  - Ambiguities between rotation and translation in motion recovery are intrinsic to the problem — [Adiv 1989](https://dblp.org/rec/journals/pami/Adiv89).

### Inferences
- **Fixed points.** Write the joint objective as E(θ, w) = Σ_u [w_u·r_u(θ)² + Φ(w_u)]. IRLS (and EM) alternates argmin over w with argmin over θ; each step does not increase E, so the iteration stops at a self-consistent pair (θ*, w(r(θ*))). Any pair in which the down-weighted pixels are exactly those that disagree with θ* is such a fixed point. Example in 3DGS: a misregistered view plus a mask that hides its misaligned edges. This is confirmation bias in formal terms.
- **Why 3DGS is more exposed than VO.** The fitted model includes the map, which has millions of degrees of freedom. It can partly memorise each misregistered view through view-dependent colour and floaters. Residuals against the jointly trained map then shrink even though the pose is still wrong. A residual-based mask computed late in training will therefore under-detect misregistration. Better trust signals are independent of the map being fitted:
  - multi-view geometric consistency from the depth images at the current poses (BAD SLAM's n_C/n_V test, COLMAP's forward-backward ψ);
  - sensor validity;
  - checks on held-out views or held-out pixels.
- **Schedules.** Start permissive (all pixels, heavy-tailed weights or a convex surrogate) and become more selective as the poses converge (GNC μ schedule, BundleFusion ramp, coarse-to-fine). For a 3DGS mask: anneal the threshold from loose to strict, and compute strict masks only after the pose updates have stalled.
- **Structured errors.** A whole-frame rotation error is not "outliers". Residual-based weights then act as model selection: they favour whichever pose explains the dominant group of pixels (for example the main depth plane), which feeds the compensation in Table 4.
- **Gauge anchoring.**
  - In NF the only gauge anchor is the weak pose-adjustment penalty (Q4), so map and cameras can drift together; the observed shift is 1.4–3.2 cm.
  - The choice of anchor matters. Fixing one noisy reference frame transfers that frame's whole error to the map.
  - An inner (mean-zero) constraint over N frames cuts the anchor error to about σ/√N when errors are zero-mean and i.i.d. Example: 7.46 cm/√500 ≈ 0.33 cm.
  - This fails under drift, where errors are correlated.
  - Hypothesis: if Robust's pose graph fixes a single frame, that could contribute to its constant 1.8–2.6 cm offset. This needs checking against the actual implementation.
- **Masks change identifiability.**
  - With H = Σ w·J_rᵀ·J_r and translation columns ∝ 1/Z, a far-pixel mask cuts translation information by 1/Z².
  - A centre-only mask removes the perspective cue x²/f².
  - Both make rotation and translation more coupled (a larger condition number of the per-frame 6×6 H).
  - A cheap classical safeguard is a conditioning gate on per-frame pose updates, in the style of BundleFusion and ElasticFusion.

### Gaps
- I did not fetch a primary source for formal IRLS convergence (for example Holland & Welsch 1977). The monotonicity argument above follows from the duality.
- In this pass I found no literature that quantifies confirmation bias specifically in joint radiance-field and pose optimisation. NeRF/3DGS robust losses belong to other researchers' scope.
- Beyond Yang et al.'s summary, I did not verify Zach 2014's claims about where its minima land compared with IRLS.

## Q4. "Trust region" in optimisation vs an image-space trust mask; is a trust-region bound on pose steps relevant to the observed failures?

### Takeaway
- **The optimisation term.** A trust region bounds each step, ‖p‖ ≤ Δ, around the current iterate, inside which a local quadratic model is trusted; Levenberg–Marquardt is a trust-region Gauss–Newton. It changes how the optimiser travels, not where the objective's minimisers are.
- **The image-space mask** changes the objective itself.
- **NF's failures** (rotation absorbed by translation, the whole map shifting) are properties of the objective's near-flat valleys and of gauge freedom. A step bound alone will not fix them.
- **The classical fixes** are:
  - (i) a geometric (depth) residual, so translation is observable on its own;
  - (ii) an explicit prior on pose corrections with per-axis covariance (MAP, as in DVO);
  - (iii) gauge fixing.
- **Current NF setup.** It has only a weak non-squared norm penalty and the step bound implied by Adam's learning rate, which is about two orders of magnitude looser than the errors at issue.

### Cited Findings
- Trust-region methods minimise a local model m_k(p) subject to ‖p‖ ≤ Δ_k and adapt Δ_k from the ratio of actual to predicted reduction. Levenberg–Marquardt can be derived and analysed as a trust-region method for nonlinear least squares. — [Nocedal & Wright, Numerical Optimization, 2nd ed., Ch. 4 and 10](https://link.springer.com/book/10.1007/978-0-387-40065-5) (not re-fetched)
- DVO's MAP motion prior enters the normal equations: "a large covariance matrix Σ will decrease the influence of the motion prior with respect to the image-based residuals, and vice versa". Without it, "we occasionally observed jumps in the estimated trajectories". — [Kerl et al. ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- nerfstudio v1.1.5 `CameraOptimizerConfig`:
  - `mode ∈ {off, SO3xR3, SE3}`, with `trans_l2_penalty = 1e-2` and `rot_l2_penalty = 1e-3`.
  - The loss is `pose_adjustment[:, :3].norm(dim=-1).mean()·1e-2 + pose_adjustment[:, 3:].norm(dim=-1).mean()·1e-3`: means of non-squared norms over cameras, translation first, then rotation.
  - Source: [camera_optimizers.py v1.1.5](https://github.com/nerfstudio-project/nerfstudio/blob/v1.1.5/nerfstudio/cameras/camera_optimizers.py)
- splatfacto adds this loss when training. — [splatfacto.py v1.1.5](https://github.com/nerfstudio-project/nerfstudio/blob/v1.1.5/nerfstudio/models/splatfacto.py)
- splatfacto's `camera_opt` parameter group uses Adam with lr = 1e-4, exponential decay to lr_final = 5e-7 over max_steps = 30,000, warm-up 1,000 steps from lr_pre_warmup = 0. — [method_configs.py v1.1.5](https://github.com/nerfstudio-project/nerfstudio/blob/v1.1.5/nerfstudio/configs/method_configs.py)
- Adam's effective per-parameter step is approximately bounded by the step size α in common cases. — [Kingma & Ba 2015](https://arxiv.org/abs/1412.6980) (not re-fetched)
- Geometric terms make pose estimation better conditioned in RGB-D systems:
  - ElasticFusion uses ICP as the main term, with RGB at a weight of 0.1 — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf);
  - DVO-SLAM's joint photometric + depth error — [Kerl IROS 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf);
  - BAD SLAM's ablation shows photometric-only is "much worse" — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf).
- BundleFusion leaves the reference transform out of the optimisation, which fixes the gauge. — [BundleFusion](https://arxiv.org/abs/1604.01093)

### Inferences
- **Adam's implicit trust region in NF is loose.**
  - Per step, |Δ| is about 1e-4 rad (0.0057°, about 0.055 px) or 1e-4 scene units.
  - Cumulatively, Σ lr_t ≈ 0.05 (warm-up) + 29,000·(1e-4 − 5e-7)/ln 200 ≈ 0.59 per parameter. That allows up to about 34° or about 0.6 scene units.
  - This is far beyond the 0.3–7.3° and 0.7–12.6 cm errors in play. The step size therefore neither stops the compensation nor defines the gauge.
- **Penalty scale.**
  - Convert to pixels with f = 546.8, Z = 1.5 m, and 1 scene unit ≈ 1 m. The latter is an assumption: nerfstudio's auto-scaling may give about 0.8 units/m for fr1/desk.
    - Rotation: 1e-3 per rad ≈ 1.8e-6 per pixel of displacement.
    - Translation: 1e-2 per unit ≈ 2.7e-5 per pixel.
  - So the penalty favours rotation corrections by about 12–15×. It is not what drives NF to translate; the near-degeneracy of the data term is (Table 4).
  - The penalty is a mean of norms, so shifting all cameras together costs the same as shifting them independently. It pins the gauge only weakly to the input poses, which makes a whole-map drift of a few cm cheap.
- **Would a pose-step trust region help?**
  - It would only slow drift along the valley. Trust-region methods still converge to stationary points of the same objective.
  - It matters in practice only combined with early stopping.
  - A *bound on the solution* is different: a hard constraint ‖Δξ_k‖ ≤ Δ_prior, or a Mahalanobis prior Δξᵀ·Σ_prior⁻¹·Δξ. This changes the objective and can forbid compensations larger than the expected noise.
  - Caveat: if Σ_prior is tuned with knowledge of the injected error type, it is an oracle. A GT-free method must take it from a sensing model, for example the covariance of Robust's pose graph.
- **What would address the observed failures (classical analogues):**
  1. A depth or geometric residual for the pose (point-to-plane against the rendered depth, or depth-to-depth). It makes translation observable independently of rotation.
  2. A MAP prior with per-axis covariance instead of one weak norm.
  3. Explicit gauge fixing: mean-zero corrections, or confidence-weighted anchor frames.
  4. An LM-style acceptance test per frame: accept a pose update only if it lowers the photometric plus geometric cost on held-out pixels of that frame. This also gives a principled per-frame "trust" signal.
- **Terminology.** The report should call the image-space idea a "trust mask" or "reliability weights" to avoid confusion with trust-region step control. All three can coexist:
  - the mask sets which pixels count (objective);
  - the trust region sets how far a pose may move per step (path);
  - the prior or bound sets where poses may end up (objective).

### Gaps
- I did not verify which dataparser and scene scale this project uses (scene units vs metres), so the penalty-per-pixel ratio is approximate.
- In this pass I found no experimental literature on trust-region step control specifically for joint NeRF/3DGS pose refinement.

## Q5. TUM RGB-D specifics that affect pixel trust

### Takeaway
- **fr1/desk timing artefacts are as large as WP2's −1 dB threshold.** At the sequence's average motion (0.413 m/s, 23.3°/s):
  - a half-frame RGB–depth offset is ≈ 0.39° / 6.9 mm (≈ 3.7 px);
  - the colour rolling-shutter skew is ≈ 0.61° (≈ 5.8 px top to bottom);
  - blur is 2–7 px for 10–30 ms exposures.
- **fr3/long_office_household** moves about half as fast (≈ 1.6–2.9 px).
- **Depth noise** (σ_Z ∝ Z², about 4 cm at 5 m) does not matter for reprojection-based trust checks: under 1 px for baselines up to 1 m.
- **Missing depth** occurs at occlusion and shadow edges and on shiny or dark surfaces. These are exactly where translation-error parallax is largest.
- **Consequence:** per-frame trust (speed, blur) and per-row trust (rolling shutter) are meaningful even in the Clean condition.

### Cited Findings
- **Sturm et al. 2012:**
  - TUM provides 640×480 colour and depth at 30 Hz from a Kinect, with ground truth from an 8-camera motion-capture system at 100 Hz.
  - The Kinect was "carefully calibrated and time-synchronized" to the motion-capture system.
  - The OpenNI driver registers depth to colour using the factory calibration, by projecting to 3D and back with a Z-buffer.
  - Source: [Sturm et al. IROS 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- "The Kinect provides the color and depth images in an un-synchronized way. This means that the set of time stamps from the color images do not intersect with those of the depth images." The `associate.py` default is `--max_difference 0.02` s. — [TUM tools](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/tools)
- **TUM file formats:**
  - Depth and colour are pre-registered 1:1.
  - Depth factor 5000; a value of 0 means missing.
  - fr1 RGB has distortion coefficients; fr3 colour and IR are already undistorted.
  - TUM warns: "We recommend to use the ROS default parameter set (i.e., without undistortion), as undistortion of the pre-registered depth images is not trivial."
  - Source: [TUM file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats)
- **Sequence statistics** — [TUM download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download):

  | Sequence | Duration | GT length | Avg. translational velocity | Avg. angular velocity | Trajectory extent |
  |---|---|---|---|---|---|
  | fr1/desk | 23.40 s | 9.263 m | 0.413 m/s | 23.327°/s | 2.42×1.34×0.66 m |
  | fr3/long_office_household | 87.09 s | 21.455 m | 0.249 m/s | 10.188°/s | 5.12×4.89×0.54 m |

- **BAD SLAM on TUM:**
  - Direct methods are "highly sensitive to rolling shutter, RGB and depth sensor synchronization, and calibration errors". On TUM, "the camera's depth and color streams are not synchronized", and ORB-SLAM2 is less affected by rolling shutter than direct methods.
  - Estimated Kinect v1 shutter times: about 30.5 ms for depth and 26.1 ms for colour.
  - In their simulation, worst-case asynchrony (colour rendered midway between two depth frames) and rolling shutter "both … significantly degrade the SLAM results when not modeled".
  - Optimising intrinsics and depth deformation "strongly improves" results on TUM.
  - They argue these problems are better solved in hardware: global shutter and synchronised capture.
  - Source: [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- DSO does not model rolling shutter and finds geometric noise much more harmful to direct methods than photometric noise. — [DSO](https://arxiv.org/abs/1607.02565)
- Per-frame drift is hard to measure on TUM because "the noise of the motion capture system has the same level of magnitude". — [Kerl et al. ICRA 2013](https://cvg.cit.tum.de/_media/spezial/bib/kerl13icra.pdf)
- **Kinect depth quality (Khoshelham & Elberink 2012):**
  - Random depth error "increases quadratically with increasing distance from the sensor and reaches 4 cm at the maximum range of 5 meters", ranging "from a few millimeters".
  - Depth resolution is about 2.5 cm at 3 m and close to 7 cm at 5 m; plane-fit scatter at 1 m is about 2 mm.
  - Recommended mapping range is 1–3 m; the operating range is 0.5–5.0 m.
  - Occluded and shadowed areas (caused by the projector–camera baseline) "appear as gaps"; smooth, shiny surfaces overexposed in the IR image leave gaps; strong light lowers speckle contrast and causes outliers or gaps.
  - Kinect RGB radial distortion reaches about 9 px in a corner.
  - Source: [Khoshelham & Elberink 2012](https://www.mdpi.com/1424-8220/12/2/1437)
- BAD SLAM models depth σ as ∝ d²/(b·f). — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)

### Inferences
**Table 6 — Timing artefacts as image displacement (computed).** f = 546.8; translation evaluated at Z = 1.5 m; average velocities from the TUM page (peak motion is larger). fr3 values with f = 535.4 would be about 2% smaller.

| effect (duration) | fr1/desk rotation | fr1/desk translation | fr3/loh rotation | fr3/loh translation |
|---|---|---|---|---|
| RGB–depth offset, half frame (16.7 ms) | 0.39° = 3.7 px | 6.9 mm = 2.5 px | 0.17° = 1.6 px | 4.2 mm = 1.5 px |
| RGB–depth offset at associate max (20 ms) | 0.47° = 4.5 px | 8.3 mm = 3.0 px | 0.20° = 1.9 px | 5.0 mm = 1.8 px |
| colour rolling-shutter top–bottom skew (26.1 ms) | 0.61° = 5.8 px | 10.8 mm = 3.9 px | 0.27° = 2.5 px | 6.5 mm = 2.4 px |
| blur, 10 ms exposure (assumed) | 2.2 px | 1.5 px | 1.0 px | 0.9 px |
| blur, 30 ms exposure (assumed) | 6.7 px | 4.5 px | 2.9 px | 2.7 px |
| inter-frame motion (33.3 ms) | 0.78° = 7.4 px | 13.8 mm = 5.0 px | 0.34° = 3.2 px | 8.3 mm = 3.0 px |

**Table 7 — Depth noise (computed).**
- σ_Z ≈ k·Z² with k ≈ 0.0016 m⁻¹ (fitted to 4 cm at 5 m):

  | Z | 0.5 m | 1 m | 1.5 m | 2 m | 3 m | 4 m |
  |---|---|---|---|---|---|---|
  | σ_Z | 0.4 mm | 1.6 mm | 3.6 mm | 6.4 mm | 14.4 mm | 25.6 mm |

- The reprojection error this causes across a lateral baseline B is f·B·σ_Z/Z² = f·B·k, which does not depend on Z:

  | B | 0.1 m | 0.3 m | 0.5 m | 1 m |
  |---|---|---|---|---|
  | error | 0.09 px | 0.26 px | 0.44 px | 0.87 px |

**Implications**
- **Even Clean fr1/desk is a few pixels off.** With clean poses, fr1/desk RGB pixels are misregistered relative to their depth, and to the GT timestamp, by a few px on average, comparable to WP2's −1 dB level. So per-frame trust from motion speed and sharpness makes sense. Speed can be estimated GT-free, from images or from the noisy input poses' relative motion. Per-row rolling-shutter trust makes sense during fast rotations. fr3 is about half as affected.
- **Depth-based consistency tests.** They are sub-pixel accurate wherever depth exists, so they are a good GT-free trust signal at the corrected poses. Their holes, however, fall at depth discontinuities and shiny surfaces, which coincide with high-parallax, high-gradient edges. "No depth" should be treated as "unknown", not "untrusted". Otherwise the mask removes exactly the edges that carry detail.
- **Possible fr1 misregistration from undistortion.** The project undistorted fr1 (fx ≈ 546.8). If the pre-registered depth was not warped with the same undistortion map (TUM warns this is not trivial), RGB–depth misregistration grows toward the borders; Kinect RGB distortion reaches about 9 px in a corner. Border pixels would then have unreliable depth-based trust. Worth checking in the pipeline.
- **Two "far pixel" rules conflict.** Beyond about 3 m, σ_Z ≥ 1.4 cm and quantisation is ≥ 2.5 cm, so depth losses and depth-based masks should down-weight far pixels. Translation-robustness logic, though, says far pixels are the safest. Under translation error, "trust far pixels" should therefore rely on photometric or multi-view consistency, not on depth accuracy.
- **Below the ground truth's resolution.** The ground truth itself carries mocap noise of the same order as per-frame motion estimates (DVO's remark), so effects below about a millimetre or 0.1° cannot be resolved on TUM.

### Gaps
- The pages I read do not document Kinect v1 RGB exposure times in the TUM recordings, so the blur rows are parametric.
- I did not open the source of BAD SLAM's rolling-shutter times (its ref. [52]).
- I took only average velocities; peak velocities, which would enlarge Table 6, were not extracted.
- I do not know how the project undistorted the fr1 depth images, or whether its RGB–depth association used TUM's `associate.py` (20 ms tolerance).
