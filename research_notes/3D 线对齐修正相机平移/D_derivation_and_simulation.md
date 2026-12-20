# D — Derivation and Monte-Carlo simulation: how accurately can camera translation be estimated from 2D-3D line alignment with (approximately) known rotation, compared with point-based estimators, in the TUM fr1/desk and fr3/long_office setting

Notes for the report writer (written 2026-12-20).

**How to read the sources.** Three kinds of statement appear, and each is labelled:
- **[Derivation]** — my own algebra, given in full so it can be checked.
- **[Simulation]** — my own Monte-Carlo runs. Scripts and raw outputs are in `F:\Temp\claude\s\174793706671\scratchpad\line_trans_sim\` (`sim.py`, `extra.py`, `make_tables.py`, `results.json`, `results_e3b.json`, `extra.json`, `tables.md`). This is scratch space and may be cleared; the essential code is quoted in Q4.
- **Literature** — cited with a link. The TUM benchmark paper was read in full text (PDF text extracted locally); the other papers were checked only through abstracts and search summaries, and that is said where it applies.

Simulation numbers are for a synthetic scene with independent noise. They are not measurements on the TUM data. Where they disagree with the measured project numbers, that is pointed out (Q5).

Convention everywhere: `X_B = R·X_A + t`. Frame A carries the 3D structure (depth image or map), frame B is the image being aligned. Translation error is `‖t_est − t_true‖`.

---

## Q1. Constraint from one 2D-3D line with known rotation; what is observed; least-squares solution and covariance; ill-conditioned configurations

### Takeaway
With rotation known, one 2D-3D line gives exactly one linear equation on translation: the component of t along the normal n of the line's interpretation plane. Translation along the line and along its viewing direction is invisible to that line, so at least three lines with independent normals are needed, and the solution is ill-conditioned whenever the image lines (nearly) pass through one common image point — parallel 3D lines (one vanishing point) or lines meeting at one corner.

### Cited Findings

**Constraint (derivation).**
- Let the image line in B be `ℓ = (a, b, c)ᵀ` in pixel coordinates with `a² + b² = 1`, so `ℓᵀ(u, v, 1)ᵀ` is the signed pixel distance of a pixel from the line. A camera-frame point X projects onto the line iff `ℓᵀ K X = 0`. So the plane through the camera centre and the image line (the interpretation plane) has normal `m = Kᵀℓ`, unit normal `n = m/‖m‖`. — [Derivation]; the back-projection of an image line to the plane `Pᵀℓ` is the standard result in Hartley & Zisserman, *Multiple View Geometry*, ch. 8 ([book site](https://www.robots.ox.ac.uk/~vgg/hzbook/); the exact result number was not re-checked in this session).
- `‖m‖ = f·κ` with `κ = sqrt(1 + ρ²/f²)` and `ρ = a·cx + b·cy + c` the pixel distance of the line from the principal point. For this camera (f = 547 px, 640×480) `1 ≤ κ ≤ 1.24`. — [Derivation]
- For every point P on the 3D line (frame A): `nᵀ(R P + t) = 0`. Writing the line as `P = P₀ + s·d` this splits into two scalar equations: `nᵀR d = 0` (rotation only, no t) and `nᵀ(R P₀ + t) = 0`. — [Derivation]
- With R known, the second equation is one linear equation in t: `nᵀt = −nᵀR P₀`. The first equation does not contain t; it is the equation the classical methods use to solve rotation, and it is violated when the assumed rotation is wrong. — [Derivation]

**What one line does not see (derivation).**
- n is orthogonal to the line direction `R d` and to the viewing direction `X₀ = R P₀ + t` of any point of the line. Replacing t by `t + α·R d + β·X₀` leaves the residual unchanged to first order. So one line observes 1 degree of freedom of t and leaves 2 unobserved: sliding along the line, and moving toward or away from it along the line of sight. — [Derivation]
- Stacking K lines gives `N t = −b` with rows `nᵢᵀ`. A unique solution needs `rank(N) = 3`, i.e. at least three lines whose normals are linearly independent. — [Derivation]
- Classical result that agrees: once rotation is known, translation follows from a linear system that needs three or more line correspondences (or two or more point correspondences). — [Liu, Huang & Faugeras, TPAMI 1990, abstract](https://scilit.com/publications/09b43603253cafb351a931f6da624796) (abstract only; full text not read)

**Least squares in pixel units and its covariance (derivation).**
- Pixel residual of 3D point `P_ij` (point j on line i): `r_ij = ℓᵢᵀ π(X_ij) = mᵢᵀX_ij / Z_ij = f·κᵢ·nᵢᵀ(R P_ij + t) / Z_ij`, with `Z_ij` the depth in B. Its derivative with respect to t is `f·κᵢ·nᵢᵀ / Z_ij` (the extra term is proportional to r and vanishes at the solution). — [Derivation]
- Weighted least-squares solution: `t̂ = −A⁻¹ Σ_ij w_ij nᵢnᵢᵀ R P_ij`, with `A = Σ_ij w_ij nᵢnᵢᵀ` and `w_ij = κᵢ²/Z_ij²`. — [Derivation]
- Covariance for independent residual noise σ (px): **`cov(t̂) = (σ²/f²)·( Σ_ij κᵢ² nᵢnᵢᵀ / Z_ij² )⁻¹`**. This is the formula `σ² (Σ nᵢnᵢᵀ/dᵢ²)⁻¹` with `dᵢ = Zᵢ/(f·κᵢ)`, the metres-per-pixel at the line. — [Derivation]
- Rule of thumb from that formula: K lines at depth Z, two endpoint residuals each, normals spread evenly in the image plane give `σ_tx ≈ σ_ty ≈ σ·Z/(f·√K)`. For σ = 0.3 px, Z = 1.5 m, K = 12 this is 0.24 mm per lateral axis. — [Derivation]
- Translation along the optical axis is weaker. `n_z = −ρ/(f·κ)` is small for a narrow field of view, so the axial component is observed only through the spread of line positions in the image. In the simulation the axial RMSE is about twice the combined lateral RMSE (0.075 cm against 0.038 cm for K = 12). — [Derivation] and [Simulation, E5]
- Formula against Monte Carlo (plain least squares, exact rotation, exact 3D lines, σ = 0.3 px, 1000 trials, depths 0.5–3 m), translation RMSE in cm:

| line directions | K | formula `sqrt(mean trace cov)` | Monte-Carlo RMSE | Monte-Carlo median |
|---|---|---|---|---|
| mixed (3 Manhattan directions) | 6 | 0.596 | 0.584 | 0.112 |
| mixed | 12 | 0.088 | 0.084 | 0.057 |
| mixed | 24 | 0.052 | 0.054 | 0.038 |
| table (2 horizontal directions) | 12 | 0.225 | 0.226 | 0.066 |
| table | 24 | 0.059 | 0.060 | 0.042 |
| mostly parallel (90 % one direction) | 12 | 4.19 | 5.33 | 0.156 |
| mostly parallel | 24 | 1.04 | 1.21 | 0.063 |

  The formula matches where the problem is well conditioned. In the ill-conditioned rows the error distribution has a heavy tail (median far below RMSE), and the first-order formula and a 1000-trial RMSE are both dominated by a few near-degenerate scenes. — [Simulation, E5]

**Ill-conditioned configurations (derivation, with simulation).**
- `N` loses rank iff some direction v satisfies `nᵢᵀv = 0` for all i, i.e. iff all image lines pass through the single image point `K v` (which may be at infinity). Translation along v is then unobservable. — [Derivation]
- Case 1: all 3D lines parallel with direction d. Then `v = R d`, the image lines meet at the vanishing point, and translation along the lines is unobservable. A desk seen so that only edges of one direction are matched (front and back table edge, keyboard, monitor base) is this case. — [Derivation]
- Case 2: all 3D lines meet at one 3D point (edges leaving one desk corner). Then v is the viewing direction of that corner, and translation toward or away from the corner is unobservable. — [Derivation]
- Two families of parallel lines (table edges in both horizontal directions) are **not** degenerate, as long as each family has lines at different image positions. Each family fixes the two components orthogonal to its direction. — [Derivation]; simulation confirms: "table" K = 12 median 0.066 cm, K = 24 RMSE 0.060 cm, close to "mixed". With K = 6 the two-direction case has a heavy tail (RMSE 15 cm, median 0.12 cm). — [Simulation, E2/E5]
- Lines in one direction only, σ = 0.3 px, exact rotation: median error 8.2 / 5.0 / 2.9 cm for K = 6 / 12 / 24 when started 2 cm from the truth. The unobservable component is not corrected, and noise makes it drift. — [Simulation, E2 "allpar"]
- "Mostly parallel" (90 % one direction): median looks fine (0.16 cm at K = 12) but the 90th percentile is 7.5 cm and RMSE 5.4 cm at K = 12. Only K = 24 gives a usable 90th percentile (0.29 cm). — [Simulation, E2]
- Narrow depth range or all lines near the image centre weakens the axial component further (smaller spread of `n_z`). — [Derivation]

### Inferences
- In a desk scene a line set is safe only if it contains at least two clearly different 3D directions, spread over the image. A conditioning check on `Σ w nnᵀ` (smallest eigenvalue, or condition number) is needed before the result is trusted; the median-versus-RMSE gap in the tables shows that failures are rare but very large when the check is missing.
- Even in good configurations the forward/backward component of translation is two to three times less accurate than the sideways components.

### Gaps
- Real line detections on fr1/desk and fr3/long_office were not analysed. How many lines, in how many directions, with what image spread, is unknown here; the "mixed", "table" and "mostly parallel" mixes are assumptions.
- The exact Hartley & Zisserman result number for the line back-projection was not re-checked.

---

## Q2. Sensitivity to a residual rotation error δθ

### Takeaway
A rotation error is converted into a translation error of about δθ × (effective scene depth): 1.0 m lever arm for points and 1.2–1.4 m for lines in the simulated 0.5–3 m scene. To get 0.5 cm translation, rotation must be right to about 0.2–0.3°; for 0.2 cm, to about 0.08–0.12°. Fixing rotation first only beats estimating all six parameters together if rotation is known to about 0.03–0.05°.

### Cited Findings
- Let the assumed rotation be `R_k = Exp(δθ)·R`. Then `R_k P = (X − t) + δθ × (X − t)` with `X = R P + t` the true point in B, and the line residual becomes `nᵀΔt + nᵀ(δθ × X) − nᵀ(δθ × t)` because `nᵀX = 0`. — [Derivation]
- The least-squares translation error is therefore **`Δt = −A⁻¹ Σ_ij w_ij nᵢnᵢᵀ (δθ × X_ij) + δθ × t`**. The last term is δθ times the baseline (a few cm × a few mrad, negligible). The first term is a weighted mean of `δθ × X`, of size `δθ·Z` for a rotation axis perpendicular to the optical axis. — [Derivation]
- Same mechanism for points: Kabsch gives `t = c_B − R c_A`, so `Δt = −δθ × (R c_A)`, i.e. δθ times the distance of the point centroid. This is the lever-arm coupling seen in the measured data (translation/rotation error ratio ≈ 1.0 m on fr1, 1.5 m on fr3). — [Derivation]
- Because the weights are `1/Z²`, near structure dominates. For depths uniform in 0.5–3 m the weighted depth `E[1/Z]/E[1/Z²]` is 1.07 m, not the mean depth 1.75 m. — [Derivation]
- First-order formula against noise-free solves (1000 trials, δθ = 0.3°), lever arm `‖Δt‖/δθ` in metres:

| estimator | random axis (RMS) | axis ⊥ optical axis (RMS) | axis = optical axis (RMS) |
|---|---|---|---|
| points, translation-only reprojection, N = 128 | 0.96 | 1.18 | 0.06 |
| lines, K = 12 mixed | 1.37 (formula 1.37) | 1.64 (formula 1.64) | 0.49 (formula 0.49) |

  — [Simulation, `extra.py`]
- Lines have a longer lever arm than points. A roll error (about the optical axis) cannot be imitated by a translation when points surround the image centre, so it averages out for points (0.06 m). Each line measures only one component, and the axial direction is weakly constrained, so part of the roll error leaks into translation (0.49 m). — [Simulation, `extra.py`]; explanation is [Derivation]
- With noise, the simulated translation RMSE of the translation-only estimators is dominated by this term as soon as δθ ≥ 0.1° (see Q4): points N = 128 give 0.05 / 0.18 / 0.54 / 1.18 cm at 0° / 0.1° / 0.3° / 0.6°; lines K = 24 give 0.05 / 0.20 / 0.62 / 1.31 cm. — [Simulation, E1/E2]
- Rotation accuracy needed, single depth Z, axis ⊥ optical axis (`δθ = Δt/Z`): — [Derivation]

| target translation error | Z = 1 m | Z = 1.5 m | Z = 2 m |
|---|---|---|---|
| 0.5 cm | 0.29° | 0.19° | 0.14° |
| 0.2 cm | 0.11° | 0.076° | 0.057° |

- Same in the simulated 0.5–3 m scene with a random error axis (lever arms from the table above): points 0.30° for 0.5 cm and 0.12° for 0.2 cm; lines 0.21° for 0.5 cm and 0.084° for 0.2 cm. — [Simulation, `extra.py`]
- Break-even against joint estimation. With exact rotation the translation-only estimators reach 0.048 cm (128 points) and 0.054 cm (24 lines); the 6-parameter estimators on the same data reach 0.065 cm and 0.077 cm. A translation-only step is better only if `lever × δθ` stays below the difference in quadrature: δθ ≲ 0.026° (128 points), 0.05° (40 points), 0.023° (24 lines), 0.054° (12 lines). — [Simulation, E1/E2; arithmetic mine]
- Exception: a scene with almost no depth variation (all points at 1.35–1.65 m). There the 6-parameter point refinement is no better than Kabsch (0.29 cm against 0.27 cm, N = 128) because rotation and translation are nearly indistinguishable, and a known rotation gives 0.06 cm. The break-even rises to about 0.12°. — [Simulation, E1 planar]

### Inferences
- "Correct rotation first, then translation from lines" inherits the rotation error in full. With the rotation accuracy this project has measured (0.4–0.6° per edge), the translation step cannot get below about 0.5–1.4 cm whatever the features. That is the level the pipeline already has.
- After the translation has absorbed a rotation error, a point at depth Z is still misprojected by about `f·δθ·|1 − Z_eff/Z|` pixels. This depth-dependent leftover is exactly the signal a joint 6-parameter fit uses to separate rotation from translation, so the leftover is information being thrown away by the two-step scheme whenever the scene has depth variety.
- The translation error is not independent of the rotation error; it compensates it. For rendering, the scene at the effective depth stays aligned even though both pose components are wrong.

### Gaps
- The break-even figures assume independent noise and depth variety of 0.5–3 m. They were not tested on real frames.

---

## Q3. Sensitivity to errors in the 3D line itself, compared with 3D points from depth

### Takeaway
An error in the 3D line passes into translation one-to-one when it is sideways to the viewing ray or shared by the whole map, and is suppressed by baseline/depth (about 1/30 here) when it is along the ray of a nearby reference frame. Aligning to a map that was built with poses wrong by 1–2 cm reproduces that 1–2 cm; depth noise on a line taken from the neighbouring depth frame costs almost nothing. The insensitivity to depth noise comes from using a reprojection residual, and point reprojection has it too.

### Cited Findings
- Replace `P_ij` by `P_ij + e_ij`. Then `Δt = −A⁻¹ Σ_ij w_ij nᵢnᵢᵀ R e_ij`. — [Derivation]
- Common shift e of all lines (a map built from a pose that is off by e): `Δt = −R e` in every observable direction. The map error is copied into the pose. Simulation: shift 1 cm → translation RMSE 1.00 cm; 2 cm → 2.00 cm, for K = 12 and K = 24 alike. — [Derivation] and [Simulation, E3]
- Independent shift per line (each line from a different, differently wrong keyframe), fixed norm 1 cm: RMSE 1.30 cm (K = 12) and 0.99 cm (K = 24) with the robust kernel; 1.15 and 0.85 cm with plain least squares. For 2 cm: 2.7 / 2.2 cm (robust), 2.3 / 1.7 cm (plain). Averaging is poor because the `1/Z²` weights let a few near lines dominate (effective number of lines ≈ 0.42·K for depths 0.5–3 m) and because the axial component amplifies inconsistencies (axial 1.0 cm against lateral 0.5 cm at K = 12). — [Simulation, E3/E3b]; the 0.42·K figure is [Derivation] (`E[w]²/E[w²]` with `w = 1/Z²`)
- Depth error along the reference ray (3D line back-projected from the depth image of frame A): `e = δZ·P/Z_A`, and `nᵀR P = nᵀ(X − t) = −nᵀt`, so the contribution is `−δZ·(nᵀt)/Z_A`. It is scaled by baseline/depth: 5 cm / 1.5 m = 1/30, so 1 cm of depth noise acts like 0.3 mm. — [Derivation]
- Simulation of that case (3D line = PCA fit to 20 depth samples with σ_z = 0.0015·Z², line detection noise 0.3 px in both images): RMSE 0.127 cm (K = 12) and 0.072 cm (K = 24), against 0.084 and 0.054 cm for exact 3D lines. — [Simulation, E3]
- Occluding edges with mixed depth (30 % of lines; 30 % of their depth samples carry background depth, 0.2–1.0 m too far; naive PCA fit, robust kernel in the pose solve): RMSE 0.228 cm, median 0.119 cm (K = 12); 0.111 / 0.074 cm (K = 24). — [Simulation, E3]
- Occluding edges dropped because depth is missing (30 % of lines removed): median 0.113 cm and 90th percentile 0.30 cm at K = 12, but RMSE 200 cm because a few trials are left with a degenerate set; K = 24: RMSE 0.097 cm. — [Simulation, E3]
- Sideways offset of the 3D line (30 % of lines displaced by 2 px·Z/f, about 5.5 mm at 1.5 m, random sign): RMSE 0.50 cm, median 0.32 cm (K = 12); 0.28 / 0.18 cm (K = 24). A sideways error is not suppressed by anything. — [Simulation, E3]
- Comparison with 3D points from depth. In the 3D-3D (Kabsch) residual the depth noise of both frames enters at full size with no baseline suppression: RANSAC + Kabsch gives 0.20 cm (N = 128) and 0.37 cm (N = 40), against 0.065 and 0.125 cm for 6-parameter reprojection refinement of the same matches. — [Simulation, E1]
- Depth noise reported for the TUM Kinects: "around 1 cm until 2 m distance and around 5 cm in 4 m distance". — [Sturm et al., IROS 2012, Sec. VI-B](https://cvai.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- Depth and colour are not captured together: depth images arrive on average about 20 ms later than colour images, and the colour camera has a rolling shutter. — [Sturm et al., IROS 2012, Sec. VI-D](https://cvai.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- fr1/desk moves at 0.413 m/s and 23.3 °/s on average. — [TUM RGB-D dataset download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)

### Inferences
- The assigned noise model σ_z = 0.0015·Z² gives 0.6 cm at 2 m and 2.4 cm at 4 m. The TUM paper's "1 cm at 2 m, 5 cm at 4 m" corresponds to roughly 0.0025–0.003·Z². The main simulation follows the assignment; the pessimistic scenario in Q4 uses 0.0045·Z².
- Frame-to-map line alignment cannot make a pose more accurate than the map's own geometry. If the map lines come from poses wrong by 1–2 cm, the result is 1–2 cm (coherent error) or about 1 cm from 12–24 lines (independent errors). It makes the pose consistent with the map, which helps rendering sharpness but is not the same as correcting the pose.
- Frame-to-frame alignment against a line lifted from the neighbouring depth image is nearly immune to depth noise, including mixed foreground/background depth, as long as the baseline is small. The danger there is sideways displacement: an image edge and the 3D edge not being the same physical curve (rounded object contours, depth-edge versus colour-edge mismatch, splat blur in a 3DGS map). 2 px of such mismatch on a third of the lines already costs 0.3–0.5 cm.
- 20 ms at 23.3 °/s is 0.47° of camera rotation, about 4.5 px, between the colour and the depth exposure on fr1/desk on average. This is a candidate for systematic 3D error in every depth-based 3D point or line. It was not simulated.

### Gaps
- No measurement of how far a line extracted from the project's 3DGS map sits from the true edge. This number decides the frame-to-map case and cannot be simulated.
- The colour/depth time offset and rolling shutter were not modelled.
- fr3/long_office velocity figures were not retrieved (the page fetch was truncated before that entry).

---

## Q4. Monte-Carlo comparison of translation estimators

### Takeaway
With independent noise and exact rotation every reprojection-type estimator is sub-millimetre to about 1 mm: 128 points 0.05 cm, 24 lines 0.05–0.07 cm, 12 lines 0.08–0.13 cm, against 0.20 cm for RANSAC + Kabsch. With rotation wrong by 0.1° / 0.3° / 0.6° all translation-only estimators degrade to about 0.2 / 0.55–0.75 / 1.2–1.5 cm, lines slightly worse than points. Six-parameter refinement is unaffected (0.06–0.13 cm), and adding lines to it matters only when points are few or clustered.

### Cited Findings

**Simulation assumptions (all [Simulation]; `sim.py`).**
- Camera: f = 547 px, 640×480, principal point (319.5, 239.5), no distortion.
- Motion per trial: rotation 1–3° about a random axis, translation 2–8 cm in a random direction (roughly a gap-3 edge).
- Points: N pixels uniform in the image (20 px margin), depths independent uniform 0.5–3 m. Keypoint noise 0.5 px per axis in each image. Depth noise σ_z = 0.0015·Z² in each frame. Gross outliers with probability 10 % or 20 %: the match in B is replaced by a uniform random pixel with random depth.
- Lines: K segments, image length 60–200 px, midpoint uniform in the image, depth uniform 0.5–3 m, directions drawn from a random Manhattan frame (camera pitched 20–45°, random yaw). "mixed" = the three directions equally likely; "parallel" = 90 % one horizontal direction, 5 % each other; "table" = two horizontal directions; "allpar" = one direction.
- Line observation in B: each endpoint moved perpendicular to the line by independent N(0, σ_l²), σ_l = 0.2 / 0.3 / 0.5 px, plus ±5 px sliding along the line. Line outliers (0 % or 10 %): the whole observed line displaced sideways by ±5–40 px (a neighbouring parallel edge).
- 3D line given to the estimator: exact ("ideal"), or a PCA fit to 20 noisy depth samples in frame A ("depth"), or the variants of Q3.
- "Known" rotation: `R_k = Exp(δθ·a)·R_true`, a = random unit axis, δθ = 0°, 0.1°, 0.3°, 0.6°.
- Estimators: (a) 3-point RANSAC, 100 iterations, 5 cm inlier threshold, Kabsch refit twice; (a2) known rotation, t = mean of `X_B − R_k X_A` over the RANSAC inliers; (b) translation-only, symmetric reprojection error of the points (A→B and B→A, using both depths); (c) the same residual over all six parameters; (d) translation-only from lines, residual = pixel distance of the two projected 3D endpoints from the observed line; (d6) the same over six parameters; (e) points + lines, translation-only; (e6) points + lines, six parameters.
- Robust loss for (b)–(e6): Cauchy with scale 2 px, iteratively reweighted Gauss-Newton with step halving, all matches used (no pre-filtering by RANSAC). Weights 1/σ² with σ = 1 px for point residuals and σ_l for line residuals.
- Initial value: the RANSAC + Kabsch pose when points exist; in line-only experiments, 2 cm from the true translation in a random direction (and 0.6° from the true rotation for d6).
- No prior on t except in the column marked "prior" (Gaussian, 2 cm, centred on the initial value). An unobservable direction therefore keeps its initial error, or drifts if noise makes it weakly observable.
- 1000 trials per setting. Seeds: `20261220 + crc32(repr(key)) mod 10⁶` with key = ('pts', N, outlier rate), ('lines', K, mode), ('both', N, K, mode), ('hard', N, K); the same seed is reused across σ_l, outlier rate and 3D-line source, so those comparisons share scenes. `extra.py` uses seeds 20261220 (solver check), 20261221 (lever arm), 20261227 (evaluation floor), 1000 trials each.
- Solver check: the reweighted Gauss-Newton solver agrees with `scipy.optimize.least_squares` to 3×10⁻⁸ (m, rad) on 30 random 6-parameter point + line problems. — [Simulation, `extra.py`]
- RMSE is dominated by rare gross failures in several cells; the median is given in square brackets and both should be read.

**Essential code (quoted from `sim.py`).**
```python
def res_points(R, t, D):                       # symmetric reprojection, px
    rAB = proj(D['XA'] @ R.T + t) - D['uvB']
    rBA = proj((D['XB'] - t) @ R) - D['uvA']
    r = np.concatenate([rAB.ravel(), rBA.ravel()])
    return r, np.full(len(r), 1.0 / SIG_PT_RES ** 2)

def res_lines(R, t, Pest, l, sig_l):           # l: (K,3) image lines, a^2+b^2=1; Pest: (K,2,3) 3D endpoints
    uv = proj(Pest.reshape(-1, 3) @ R.T + t)
    ll = np.repeat(l, 2, axis=0)
    r = ll[:, 0] * uv[:, 0] + ll[:, 1] * uv[:, 1] + ll[:, 2]     # point-to-line distance, px
    return r, np.full(len(r), 1.0 / sig_l ** 2)

# inside irls(): Cauchy weights and normal equations (c = 2 px)
w = isig2 / (1 + (r / c) ** 2)
A = J.T @ (w[:, None] * J) + lam * np.eye(p); g = J.T @ (w * r) + lam * (x - xp)
dx = -np.linalg.pinv(A, rcond=1e-9, hermitian=True) @ g

# predicted covariance used in the formula check:  m = K^T l / Z ,  cov = sig^2 (sum m m^T)^-1
m = np.c_[F*ll[:,0], F*ll[:,1], CX*ll[:,0] + CY*ll[:,1] + ll[:,2]] / XB[:, 2:3]
```

**Table 4.1 — points only, depths 0.5–3 m. Translation RMSE in cm [median]; rotation median in degrees.** — [Simulation, E1]

| N | outliers | (a) RANSAC + Kabsch | rot (a) | (c) 6-param reprojection | rot (c) | (a2) 3D-3D, known R: 0° / 0.1° / 0.3° / 0.6° | (b) t-only reprojection, known R: 0° / 0.1° / 0.3° / 0.6° |
|---|---|---|---|---|---|---|---|
| 128 | 10 % | 0.190 [0.166] | 0.045° | 0.062 [0.054] | 0.023° | 0.098 / 0.270 / 0.761 / 1.511 | 0.046 / 0.177 / 0.540 / 1.175 |
| 128 | 20 % | 0.203 [0.175] | 0.047° | 0.066 [0.057] | 0.025° | 0.107 / 0.274 / 0.766 / 1.523 | 0.050 / 0.179 / 0.547 / 1.194 |
| 40 | 10 % | 0.345 [0.292] | 0.077° | 0.116 [0.099] | 0.044° | 0.181 / 0.310 / 0.774 / 1.516 | 0.085 / 0.196 / 0.563 / 1.213 |
| 40 | 20 % | 0.370 [0.313] | 0.084° | 0.125 [0.106] | 0.045° | 0.191 / 0.317 / 0.784 / 1.531 | 0.094 / 0.204 / 0.576 / 1.239 |
| 20 | 20 % | 0.533 [0.424] | 0.120° | 0.206 [0.159] | 0.068° | 0.275 / 0.372 / 0.799 / 1.525 | 0.141 / 0.236 / 0.613 / 1.284 |
| 10 | 20 % | 9.10 [0.586] | 0.174° | 7.66 [0.271] | 0.112° | 9.07 / 9.07 / 9.10 / 9.20 | 5.19 / 5.21 / 5.27 / 5.46 |
| 6 | 20 % | 36.5 [0.724] | 0.237° | 38.3 [0.475] | 0.181° | 23.8 / 23.8 / 23.8 / 23.9 | 19.4 / 18.6 / 19.8 / 20.5 |
| 128, planar 1.35–1.65 m | 20 % | 0.271 [0.226] | 0.079° | 0.288 [0.239] | 0.085° | 0.059 / 0.223 / 0.651 / 1.298 | 0.060 / 0.239 / 0.696 / 1.389 |
| 40, planar | 20 % | 0.491 [0.398] | 0.141° | 0.539 [0.431] | 0.150° | 0.106 / 0.239 / 0.653 / 1.294 | 0.106 / 0.253 / 0.697 / 1.384 |

- Lateral / axial split at N = 128, 20 % outliers (RMSE cm): (a) 0.179 / 0.095; (b) exact R 0.023 / 0.045; (b) at 0.3° 0.540 / 0.086; (c) 0.048 / 0.045. A rotation error goes almost entirely into the sideways translation. — [Simulation, E1]
- 90th percentile for few points (20 % outliers): N = 10: (a) 1.21 cm, (c) 0.65 cm; N = 6: (a) 2.09 cm, (c) 1.81 cm. The huge RMSE values at N ≤ 10 come from RANSAC failing in a minority of trials (fewer than 10 %, since the 90th percentile is not affected). — [Simulation, E1]

**Table 4.2 — lines only, exact 3D lines, σ_l = 0.3 px, rotation "known". Translation RMSE cm [median]; braces = RMSE with the 2 cm prior.** The starting error is 2 cm. — [Simulation, E2]

| directions | K | line outliers | R exact | R off 0.1° | R off 0.3° | R off 0.6° | 6-param, lines only: t RMSE [median], rot median |
|---|---|---|---|---|---|---|---|
| mixed | 3 | 0 % | 288 [0.40] {0.72} | 650 [0.66] {1.01} | 1698 [1.69] {2.23} | 8749 [3.26] {4.01} | – |
| mixed | 6 | 0 % | 0.59 [0.11] {0.21} | 0.46 [0.29] {0.39} | 1.11 [0.82] {1.02} | 2.54 [1.66] {2.06} | 1.82 [0.30], 0.096° |
| mixed | 12 | 0 % | 0.084 [0.057] | 0.25 [0.22] | 0.73 [0.65] | 1.52 [1.39] | 0.154 [0.106], 0.043° |
| mixed | 24 | 0 % | 0.054 [0.038] | 0.20 [0.19] | 0.62 [0.59] | 1.31 [1.23] | 0.077 [0.060], 0.024° |
| mixed | 6 | 10 % | 2.33 [0.15] {2.09} | 2.39 [0.34] {2.16} | 2.77 [0.93] {2.60} | 4.39 [1.86] {3.40} | 8.88 [0.57], 0.159° |
| mixed | 12 | 10 % | 0.34 [0.072] | 0.44 [0.24] | 0.87 [0.68] | 1.71 [1.42] | 1.15 [0.15], 0.058° |
| mixed | 24 | 10 % | 0.072 [0.048] | 0.22 [0.20] | 0.64 [0.59] | 1.35 [1.25] | 0.21 [0.077], 0.031° |
| parallel | 6 | 0 % | 15.1 [0.97] {0.90} | 62 [1.94] {1.04} | 1371 [4.98] {1.83} | 7528 [11.2] {3.05} | 27.2 [1.78], 0.132° |
| parallel | 12 | 0 % | 5.36 [0.16] {0.69} | 9.70 [0.38] {0.92} | 50 [1.06] {1.97} | 1194 [2.21] {3.55} | 6.38 [0.32], 0.059° |
| parallel | 24 | 0 % | 1.24 [0.063] {0.34} | 2.61 [0.23] {0.58} | 11.9 [0.68] {1.59} | 44.7 [1.42] {2.95} | 1.46 [0.11], 0.034° |
| parallel | 24 | 10 % | 13.4 [0.081] {1.81} | 13.3 [0.24] {1.87} | 18.1 [0.71] {2.34} | 57.0 [1.46] {3.30} | 13.8 [0.15], 0.043° |

- Dependence on line noise at exact rotation, mixed, no outliers: K = 12 gives 0.056 / 0.084 / 0.140 cm for σ_l = 0.2 / 0.3 / 0.5 px; K = 24 gives 0.036 / 0.054 / 0.089 cm. Linear in σ_l, as the covariance formula says. — [Simulation, E2]
- Three lines are useless in practice: with exact rotation the median is 0.40 cm but the 90th percentile is 10.5 cm; with the 2 cm prior and rotation off by 0.3° the RMSE is 2.2 cm, worse than the 2 cm it started from. — [Simulation, E2]
- Six lines do not tolerate 10 % outliers (RMSE 2.3 cm, 90th percentile 1.2 cm); twelve lines tolerate 10 % outliers at the median (0.072 cm) but not in the tail (RMSE 0.34 cm); twenty-four do (RMSE 0.072 cm). — [Simulation, E2]
- Mostly parallel sets with the 2 cm prior and rotation off by 0.3° end at 1.6–2.0 cm, i.e. no gain over the starting error. — [Simulation, E2]

**Table 4.3 — source of the 3D line (mixed, σ_l = 0.3 px, no line outliers, robust kernel). RMSE cm [median].** — [Simulation, E3]

| 3D line source | K = 12, R exact | K = 12, R off 0.3° | K = 24, R exact | K = 24, R off 0.3° |
|---|---|---|---|---|
| exact | 0.084 [0.057] | 0.73 [0.65] | 0.054 [0.038] | 0.62 [0.59] |
| fitted to depth of frame A | 0.127 [0.086] | 0.74 [0.65] | 0.072 [0.053] | 0.62 [0.60] |
| 30 % occluding edges, mixed depth, naive fit | 0.228 [0.119] | 0.79 [0.72] | 0.111 [0.074] | 0.66 [0.62] |
| 30 % occluding edges dropped | 200 [0.113] | 177 [0.75] | 0.097 [0.071] | 0.67 [0.61] |
| 30 % of lines 2 px sideways | 0.50 [0.32] | 0.90 [0.76] | 0.28 [0.18] | 0.68 [0.61] |
| map shifted 1 cm (all lines together) | 1.00 [1.00] | 1.24 [1.20] | 1.00 [1.00] | 1.19 [1.13] |
| map shifted 2 cm | 2.00 [2.00] | 2.13 [2.10] | 2.00 [2.00] | 2.10 [2.06] |
| each line shifted 1 cm independently | 1.30 [0.99] | 1.53 [1.29] | 0.99 [0.79] | 1.21 [1.09] |
| each line shifted 2 cm independently | 2.73 [2.10] | 2.93 [2.28] | 2.16 [1.72] | 2.28 [1.91] |

**Table 4.4 — points + lines (20 % point outliers, 10 % line outliers, σ_l = 0.3 px, 3D lines fitted to depth, "mixed" directions). Translation RMSE cm [median].** — [Simulation, E4]

| N | K | (a) Kabsch | (c) points, 6-param | (e6) points + lines, 6-param | known R exact: (b) points / (d) lines / (e) both | known R off 0.3°: (b) / (d) / (e) |
|---|---|---|---|---|---|---|
| 128 | 12 | 0.204 [0.177] | 0.065 [0.057] | 0.064 [0.054] | 0.049 / 0.252 [0.104] / 0.048 | 0.541 / 0.801 / 0.560 |
| 128 | 24 | 0.200 [0.173] | 0.064 [0.055] | 0.061 [0.050] | 0.048 / 0.098 [0.062] / 0.045 | 0.543 / 0.647 / 0.560 |
| 40 | 12 | 0.370 [0.316] | 0.123 [0.102] | 0.121 [0.092] | 0.091 / 0.339 [0.102] / 0.084 | 0.572 / 0.864 / 0.624 |
| 40 | 24 | 0.374 [0.304] | 0.127 [0.107] | 0.093 [0.074] | 0.095 / 0.096 [0.064] / 0.066 | 0.574 / 0.641 / 0.592 |
| 20 | 12 | 0.528 [0.422] | 0.203 [0.159] | 0.237 [0.119] | 0.141 / 0.255 [0.101] / 0.114 | 0.611 / 0.830 / 0.660 |
| 20 | 24 | 0.539 [0.429] | 0.204 [0.160] | 0.119 [0.085] | 0.143 / 0.090 [0.061] / 0.075 | 0.615 / 0.644 / 0.614 |
| 10 | 12 | 2.93 [0.60] | 2.89 [0.27] | 0.53 [0.15] | 1.58 [0.15] / 0.31 [0.11] / 0.20 [0.085] | 2.35 / 0.89 / 0.74 |
| 10 | 24 | 4.90 [0.59] | 4.62 [0.27] | 0.13 [0.093] | 4.09 [0.16] / 0.095 [0.063] / 0.084 [0.058] | 4.20 / 0.65 / 0.63 |
| 6 | 12 | 42.8 [0.76] | 43.6 [0.47] | 43.4 [0.16] | 19.8 [0.23] / 0.82 [0.10] / 8.48 [0.092] | 19.3 / 1.11 / 7.61 |
| 6 | 24 | 31.3 [0.78] | 31.9 [0.50] | 38.2 [0.096] | 13.6 [0.24] / 0.11 [0.063] / 0.088 [0.060] | 13.6 / 0.64 / 0.63 |

- With mostly parallel lines the line-only columns blow up (RMSE 3–17 cm at K = 12–24 and N ≥ 20, exact rotation) but the combined estimators stay at the point-only level or slightly better (N = 40, K = 24: (e6) 0.097 cm against (c) 0.128 cm), because the points fix the direction the lines cannot see. — [Simulation, E4, `tables.md`]
- At N = 6 the 6-parameter combined solve (e6) has a good median (0.10–0.16 cm) but a catastrophic RMSE: it starts from the RANSAC pose, which has failed in a minority of trials, and does not recover. The translation-only line solve is given the rotation and is nearly linear in t, so the bad start does not matter and it is stable with 24 lines. — [Simulation, E4]

**Table 4.5 — pessimistic point scenario: keypoint noise 1 px, depth noise 0.0045·Z², points in three clusters (σ 70 px) each with its own depth ±15 %, 20 % outliers; lines spread over the whole image, σ_l = 0.5 px, 10 % outliers, 3D lines fitted to the noisier depth, "mixed". Translation RMSE cm [median]; rotation median.** — [Simulation, E4hard]

| N | K | (a) Kabsch, rot | (c) points 6-param, rot | (e6) points + lines 6-param, rot | known R exact: (b) / (d) / (e) | known R off 0.3°: (b) / (d) / (e) |
|---|---|---|---|---|---|---|
| 128 | 12 | 0.73 [0.39], 0.15° | 0.37 [0.24], 0.10° | 0.20 [0.14], 0.060° | 0.16 / 0.35 [0.16] / 0.11 | 0.67 / 0.86 / 0.63 |
| 128 | 24 | 0.77 [0.39], 0.15° | 0.38 [0.24], 0.11° | 0.14 [0.11], 0.047° | 0.16 / 0.15 [0.10] / 0.092 | 0.67 / 0.66 / 0.61 |
| 40 | 12 | 1.35 [0.71], 0.28° | 0.73 [0.45], 0.19° | 0.28 [0.19], 0.079° | 0.30 / 0.51 [0.16] / 0.16 | 0.72 / 1.17 / 0.64 |
| 40 | 24 | 1.43 [0.70], 0.27° | 0.71 [0.40], 0.18° | 0.17 [0.13], 0.055° | 0.29 / 0.15 [0.10] / 0.12 | 0.72 / 0.64 / 0.59 |
| 20 | 12 | 2.01 [1.03], 0.40° | 1.05 [0.62], 0.27° | 0.38 [0.22], 0.090° | 0.44 / 0.46 [0.16] / 0.20 | 0.80 / 0.91 / 0.67 |
| 20 | 24 | 2.08 [1.01], 0.41° | 1.07 [0.67], 0.28° | 0.20 [0.15], 0.061° | 0.44 / 0.15 [0.10] / 0.13 | 0.81 / 0.65 / 0.61 |

### Inferences
- Ranking with independent noise and well-spread points: 6-parameter reprojection of points (c) ≈ points + lines (e6) < translation-only with exact rotation (slightly better still, but needs rotation to 0.03–0.05°) < RANSAC + Kabsch (about 3× worse than (c)) < any translation-only estimator with rotation off by ≥ 0.1°.
- In information terms, with exact rotation 12 good lines are worth roughly 30–40 points and 24 lines roughly 100 points. Lines are not intrinsically more accurate than points for translation; a line gives one equation, a point two.
- The benefit of moving from Kabsch to a reprojection residual (factor 3) is larger than any benefit of adding lines to well-spread points (0–25 %).
- The pessimistic scenario is the only one whose Kabsch errors (median 0.4–1.0 cm, 0.15–0.41°) are near the project's measured 1.1 cm / 0.44–0.58°. In that scenario lines cut the 6-parameter error by a factor 2–5. The gain comes from the lines covering the whole image at independent depths while the points sit in three clusters; that coverage is an assumption of the simulation, not a property of lines.

### Gaps
- Line noise 0.2–0.5 px, 10 % line outliers and "lines evenly spread at independent depths" are assumed, not measured on TUM frames. Real line matching across frames or against a 3DGS map may have far more outliers and systematic offsets.
- The symmetric point residual counts nearly the same information twice; the weight 1 px per residual compensates approximately. The relative weighting of points and lines was not tuned.
- The robust kernel scale (2 px) is fixed. With a rotation error of 0.6° (about 5.7 px of misfit) or 3D errors of 1 cm (3.6 px at 1.5 m) it treats good data as outliers; this is part of why some robust results are worse than plain least squares (Table 4.3 against E3b).

---

## Q5. Is there a regime where lines beat points for translation? Scarce keypoints, missing depth at the line, and the best achievable accuracy given the uncertain reference

### Takeaway
Lines help in two regimes: fewer than about 10–20 usable point matches, and points that are clustered or noisy while lines are well spread in at least two directions. With 40 or more well-spread points they add at most about 25 %. In no regime does "translation-only from lines after fixing rotation" beat a joint six-parameter fit unless rotation is already right to about 0.03–0.05°, which is ten times finer than the motion-capture reference can confirm.

### Cited Findings
- Well-spread points, independent noise: lines add nothing at N = 128 ((c) 0.064–0.065 cm against (e6) 0.061–0.064 cm) and at most 27 % at N = 40 with 24 lines (0.127 → 0.093 cm); with 12 lines the gain at N = 40 is nil (0.123 → 0.121 cm). — [Simulation, E4]
- Scarce keypoints: at N = 10 the point-only 6-parameter fit has median 0.27 cm, 90th percentile 0.6 cm and occasional gross failures (RMSE 2.9–4.6 cm); with 24 mixed lines the combined fit gives RMSE 0.13 cm (median 0.093 cm), and lines alone with exact rotation give 0.095 cm. At N = 6 point-only estimation fails outright in the tail (RMSE 30–45 cm, median 0.5–0.8 cm), while 24 lines with exact rotation give 0.11 cm. — [Simulation, E1/E4]
- Clustered, noisier points: point-only 6-parameter RMSE 0.37 / 0.73 / 1.05 cm for N = 128 / 40 / 20; with 12 lines 0.20 / 0.28 / 0.38 cm; with 24 lines 0.14 / 0.17 / 0.20 cm. Rotation improves in step (0.10–0.27° → 0.05–0.09°). — [Simulation, E4hard]
- Lines alone need a good set: 24 lines in mixed directions tolerate 10 % outliers (0.072 cm with exact rotation); 12 do so only at the median; 6 or fewer, or 90 % parallel sets, fail in the tail. — [Simulation, E2]
- Whatever the features, a rotation error of 0.3° costs 0.54–0.57 cm with points and 0.62–0.86 cm with lines in the translation-only setting; 0.6° costs 1.2 and 1.3–1.7 cm. — [Simulation, E1/E2/E4]
- Missing depth at occluding edges, frame-to-frame use: a line matched between two images without depth gives no constraint on the relative pose at all, known rotation or not. The two interpretation planes intersect in some 3D line for every translation. — [Derivation]; consistent with the standard statement that line correspondences constrain camera motion only from three views on (Hartley & Zisserman, trifocal tensor chapter, [book site](https://www.robots.ox.ac.uk/~vgg/hzbook/); not re-read in this session)
- So an edge without depth is usable only against an existing 3D line (map), or the line is dropped. Dropping 30 % of the lines costs little if enough remain (K = 24: 0.072 → 0.097 cm) but pushes a 12-line set into occasional degeneracy (median 0.11 cm, RMSE 200 cm). — [Simulation, E3]
- Mixed foreground/background depth on 30 % of the lines, used naively, is tolerated in the small-baseline frame-to-frame case (0.127 → 0.228 cm at K = 12, 0.072 → 0.111 cm at K = 24). — [Simulation, E3]
- Best achievable in simulation: about 0.06 cm and 0.025° with 128 well-spread matches and independent noise; about 0.14–0.4 cm and 0.05–0.09° in the pessimistic scenario with lines; about 0.4–1.1 cm without lines there. — [Simulation, E1/E4hard]
- Reference accuracy, as stated by the dataset authors: expected orientation error "around 0.34 deg and 0.49 deg" for the fr1 office and fr2 hall set-ups; "the relative error on a frame-to-frame basis in the ground truth data is lower than 1 mm and 0.5 deg measured in the optical center of the Kinect"; absolute error "lower than 10 mm and 0.5 deg"; the dataset is valid for systems whose errors are "significantly above these values". — [Sturm et al., IROS 2012, Sec. VI-C](https://cvai.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- The same paper warns that the motion-capture poses "cannot directly be used to generate (or evaluate) highly accurate 3D models of the scene", giving 30 mm and 43 mm error at 5 m from the orientation error alone. — [Sturm et al., IROS 2012, Sec. VI-C](https://cvai.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
- Evaluation floor, simulated. Reference poses given independent per-frame errors; a **perfect** estimator then appears to have the following per-edge errors (1000 trials): — [Simulation, `extra.py`]

| reference error per pose (RMS angle; position per axis) | apparent rotation error, RMS [median] | apparent translation error, RMS [median] |
|---|---|---|
| 0.10°; 0.5 mm | 0.14° [0.12°] | 0.12 cm [0.11] |
| 0.34°; 0.5 mm | 0.46° [0.42°] | 0.12 cm [0.11] |
| 0.50°; 0.5 mm | 0.68° [0.61°] | 0.13 cm [0.11] |
| 0.34°; 3 mm | 0.46° [0.42°] | 0.73 cm [0.64] |

- If the reference rotation is fed to a translation-only estimator as the "corrected rotation" (an oracle test), the estimator's true translation error becomes 0.69 cm median (0.90 RMS) for 0.34° per-pose reference error and 1.05 cm median (1.38 RMS) for 0.5°, with 128 clean matches; for 0.10° it is 0.20 cm median. The reference's rotation error is turned into translation error through the same lever arm. — [Simulation, `extra.py`]

### Inferences
- **Regimes where lines are worth adding**: low-texture frames with fewer than about 20 inlier matches; frames whose matches sit in one or two image regions; and scenes with at least two line directions spread over the image. In all of them lines should enter a joint six-parameter cost together with whatever points exist, not a separate translation-only step.
- **Regimes where they are not**: frames with 40+ well-distributed matches (the gain is inside the noise of any evaluation against motion capture); line sets dominated by one direction; three to six lines; lines whose 3D position comes from a map that is itself 1–2 cm off.
- **What can be verified against motion capture.** If the reference's frame-to-frame error is at the authors' bound (0.34–0.5° per pose, independent between frames), per-edge rotation errors below about 0.4–0.6° cannot be distinguished from reference noise, and the project's measured gap-1 rotation errors (0.58° on fr1, 0.44° on fr3) are already at that floor. Translation is the cleaner yardstick: its floor is about 1–2 mm if the authors' "< 1 mm frame-to-frame" holds, and about 6–7 mm if the position noise is "several mm" per axis.
- **The measured coupling suggests the rotation errors are real.** Reference orientation noise cannot create translation errors with a lever arm of a metre (it only acts through the few-cm baseline), yet the measured translation and rotation errors correlate at 0.8 with ratio 1.0–1.5 m. Dividing the measured translation error by the lever arm gives 1.12 cm / 1.0 m = 0.64° (fr1) and 1.11 cm / 1.5 m = 0.42° (fr3), essentially the measured rotation errors. So the estimator's own rotation error accounts for most of the measured value and the reference's frame-to-frame orientation noise is probably well below 0.34°. This is an inference from the project's summary statistics, not a measurement.
- **Independent-noise simulation does not reproduce the measured error level.** It gives 0.2–0.4 cm and 0.05–0.08° for RANSAC + Kabsch (N = 40–128), three to twelve times better than measured. Only clustered points with three-fold depth noise get close. The real errors are therefore dominated by something other than independent pixel and depth noise: poor spatial distribution of inlier matches, depth errors at keypoints on object edges, the 20 ms colour/depth offset, rolling shutter, or matches that pass the 5 cm test while being wrong. Which of these dominates is not known. Any of them would affect lines as well as points.
- **An oracle test with motion-capture rotation is a trap.** It would show 0.7–1 cm translation error at the authors' orientation bound even with a flawless translation estimator, and could wrongly be read as "translation from lines does not work". Conversely, if such a test gives clearly less than 0.5 cm, that is evidence the reference rotation is much better than its stated bound.
- Expectation, with its limits: in the pessimistic scenario, the one closest to the measured error level, joint reprojection refinement of the points halves the Kabsch error (to 0.4–1.0 cm) and 12–24 well-spread lines bring it to 0.15–0.4 cm. Whether real frames behave like that scenario is untested. Reaching 0.1–0.2 cm would need rotation right to 0.05–0.1°, which the reference cannot confirm.

### Gaps
- Whether real frames in these sequences are in the "scarce or clustered points" regime was not measured. The number and image spread of RANSAC inliers per frame pair would answer it.
- The time correlation of the motion-capture orientation error is unknown; "independent between frames" is the pessimistic assumption. The paper's figures are for the fr1 and fr2 set-ups; nothing was found for fr3.
- Systematic effects (colour/depth time offset, rolling shutter, depth distortion, line/edge mismatch in a 3DGS map) were not simulated, and they are the likely dominant error sources.

---

## Q6. Context from the literature for the formulas

### Takeaway
The two-step scheme "rotation from line directions, then a linear solve for translation" is a classical method from 1988–1990, with the same count of three lines for translation as derived here. Verified literature support in this session is limited to abstracts; the quantitative claims in these notes rest on the derivations and simulations above.

### Cited Findings
- Liu, Huang & Faugeras: rotation and translation of the camera are computed separately from 2D-3D line (and point) correspondences. Rotation comes first, by a linear algorithm from eight or more lines or a nonlinear one from three or more; translation then comes from linear equations using three or more line correspondences or two or more point correspondences. The authors note good results under noise when more than the minimum number is used. — [TPAMI 12(1), 1990, abstract](https://scilit.com/publications/09b43603253cafb351a931f6da624796); [CVPR 1988 version](https://mlanthology.org/cvpr/1988/liu1988cvpr-determination) (abstracts only)
- Kumar & Hanson, "Robust methods for estimating pose and a sensitivity analysis", CVGIP: Image Understanding 60(3), 1994, pp. 313–342: analyses pose from matched 3D model and 2D image landmarks, develops robust techniques for data with fewer than 50 % outliers, and studies sensitivity to wrong camera parameters. — [journal index record](https://acnpsearch.tweb-dev.unibo.it/singlejournalindex/41599905); [Springer-indexed citing record](https://link.springer.com/article/10.1007/s001380050049) (search summary only)
- Xu, Zhang, Cheng & Koch, "Pose Estimation from Line Correspondences: A Complete Analysis and a Series of Solutions", TPAMI 39(6), 2017: the three-line minimal problem leads to a polynomial whose order can be reduced to 4, 2 or 1 depending on the 3D line configuration. — [author manuscript](https://www.ece.ualberta.ca/~lcheng5/papers/XuEtAl_TPAMI17.pdf) (search summary only)
- The three-line pose problem in general needs an eighth-order univariate equation and has at most 8 solutions. — [Zhou, Koppel & Kaess, RA-L 2021](https://www.ri.cmu.edu/app/uploads/2022/10/Zhou21ral.pdf) (search summary only)
- Kahl & Hartley, "Multiple-View Geometry Under the L∞-Norm", TPAMI 30(9), 2008: triangulation, resectioning and homography estimation become quasi-convex problems solvable by second-order cone programming; a later tutorial lists an "L∞ known rotation problem" as an established topic. — [publication record](https://lup.lub.lu.se/record/788368); [CVPR 2018 tutorial slides](https://cs.adelaide.edu.au/~tjchin/tutorials/cvpr18/Part3.pdf) (search summary only)
- TUM benchmark facts used above (depth noise, reference accuracy, time offsets). — [Sturm et al., IROS 2012](https://cvai.cit.tum.de/_media/spezial/bib/sturm12iros.pdf) (full text read)

### Inferences
- The proposal is sound in principle and matches a known classical decomposition. What the classical papers do not change is the arithmetic of Q2: the translation step is exactly as good as the rotation it is given, multiplied by the scene depth.
- With known rotation the translation problem is linear (lines) or convex-like (points), so there is no local-minimum risk. The weakness of the two-step scheme is accuracy, not convergence.

### Gaps
- I could not confirm from a readable source the often-repeated statement that Kumar & Hanson found simultaneous estimation of rotation and translation more accurate than the decoupled scheme. My simulation supports that statement for this setting, but the citation should be treated as unverified.
- Hartley & Zisserman was cited from memory (line back-projection `Pᵀℓ`; no two-view constraint from lines). Result and page numbers were not checked.
- No paper was found in this session that gives the covariance of known-rotation translation from lines in closed form; the formula in Q1 is my derivation, checked against Monte Carlo.
