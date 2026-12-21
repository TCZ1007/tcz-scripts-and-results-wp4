# A — Weighting noisy absolute poses against precise relative edges (B3's per-camera prior)

Written 2026-12-21 for WP4 v4 §14 (CPU screen of a component-weighted B3 prior, V0/V1/V2). Only this file was added; no project data, code or git state was changed, nothing was committed. To size the effects I ran a 1-D linear toy model in the scratchpad (§6, files at the end). It is calibrated only on numbers already in the project records (`outputs/backends/summary.md`, the B3 `solve_record.json` files); it reads no reference pose.

Labels: **[PR]** peer-reviewed paper, **[PP]** preprint, **[DOC]** software documentation, **[snippet]** only the abstract or a search snippet was seen, **[PROJ]** read from project files, **[TOY]** my 1-D toy model, **[INF]** my own inference.

---

## 0. Bottom line

1. **B1 already uses the standard design.** "Noisy absolute fixes + precise relative measurements" is normally done this way: relative factors between poses plus a unary prior on each pose.
   - Weights come from the sensor's own covariance (GPS satellite count or receiver noise indices), are rescaled per group by variance component estimation (geodesy), or are tuned by hand.
   - Fused estimates beat the absolute source alone by 1.6–10× in GVINS, and the drifting relative source by more (VINS-Fusion, GVINS; §1).
2. **Only the ratio σ_prior / σ_edge (per component) sets the solution**, apart from Huber.
   - V2 sets σ_prior to the true per-frame jitter, but keeps the nominal σ_edge = 5 cm / 3°. That is not the edges' real error against the reference, so the ratio V2 ends up with is arbitrary.
   - In the toy, V2 is worse than V0 on the jittered component: fr3 RotL5 rotation 0.76 → 1.32°, fr3 Mixed centres 1.44 → 1.93 cm, fr1 TransL5 centres 2.02 → 2.29 cm. **V2 will probably fail §14's "not worse than V0 by > 0.1 cm / 0.1°" clause.** [TOY]
3. **Covariance estimators that assume white noise are the wrong tool here.** This covers VCE/REML and EM/joint ML.
   - The edges' error against the reference is correlated: all lags share the same bias. So these estimators trust the edges too much; in the toy they set the prior σ 6–14× looser than the optimum.
   - Toy: fr1 Mixed 1.92 → 3.0 cm.
   - The literature says the same: correlated errors give over-confident weights (Abbeel et al. 2005, Petovello et al. 2009), and ML covariances collapse unless a prior is added (Khosoussi & Shames 2025; Wong et al. 2020). [PR/TOY]
4. **What works: pick σ_prior with a risk estimate computed against X itself.**
   - The evaluation target is the reference, and X = reference + zero-mean noise that is independent per frame. So the error against the reference can be estimated without ground truth: SURE / Mallows' C_p (needs σ_x), or K-fold cross-validation of the prior.
   - These are the classical selectors of a smoothing parameter (Craven & Wahba 1979).
   - V2's gap-1 statistic gives σ_x to within −6 … +7 % on jittered components. [PROJ]
   - In the toy, SURE lands within 0.01–0.16 (cm or °) of the oracle in every jittered cell of the edge-error model that matches the data. [TOY]
5. **Exact components should be gated (V1).**
   - The tight prior removes the 1.45–2.0 cm centre error on RotL5 and the 0.69–1.18° rotation error on TransL5. Toy residual ≈ 0.00; real SE(3) cross-coupling may leave a little.
   - V2's values on exact components (3.5–4.3 mm, 0.14–0.25°) are tight enough too (toy ≈ 0.01).
   - Do **not** run SURE/CV with σ̂ on those components. There σ̂ measures the edge floor, not X noise. [TOY/PROJ]
6. **Expected gains.** Toy, random-walk edge-error model, which is the only one of the three consistent with the measured Clean gap-1 residuals (§6.2):

   | where | expected change |
   |---|---|
   | exact components (V1) | −1.45…−2.0 cm and −0.69…−1.18° |
   | Mixed (σ chosen by SURE) | −0.4…−0.8 cm and −0.1…−0.45° |
   | jittered component of TransL5 / RotL5 | ≤ 0.3 cm, ≈ 0° (V0 is already near the optimum) |

   In Mixed the result can fall *below* the Clean B1 "floor" (fr1 ≈ 1.2 vs 1.90 cm). That floor is partly self-inflicted: with a 20 cm prior, B1 discards a clean X.
7. **Bias in the edges.** The edges' disagreement with the reference is mostly not a low-dimensional calibration. The floor diagnostic leaves ≈ 85 % unexplained, and scale explains ≈ 0.1 cm of B1.
   - Scale, hand-eye or time-offset nuisance parameters therefore buy little.
   - The real lever is the frequency split (complementary filter): X for low frequencies, edges for high. That split is set by the σ ratio, i.e. by point 4.

**Recommendation (details in §7):**
- Keep V1 as frozen.
- Add one post-hoc variant **V3**:
  - V1's gate for components without jitter;
  - for each jittered component, σ_prior chosen by SURE on a small grid, with 5-fold CV as a cross-check;
  - the prior split into a rotation term and a centre term, without the joint 6-D Huber.

---

## 1. Fusing absolute and relative measurements: what is done and how it is weighted

| system / field | absolute term | relative term | how the weights are set | reported effect |
|---|---|---|---|---|
| GTSAM [DOC] | `PriorFactor`, `GPSFactor`, `PoseRotationPrior`, `PoseTranslationPrior` (prior on one component only) | `BetweenFactor` | diagonal / full noise models per factor; Huber, Cauchy, DCS etc. available | – |
| VINS-Fusion global fusion [PP] | GPS position (unary) | VO/VIO relative pose between consecutive frames | GPS covariance "determined by the number of satellites"; VO covariance if the VO outputs one, else "the unified covariance"; local→global transform re-estimated after each optimisation | KITTI ATE: ORB-SLAM 0.18–12.48 m → fused 0.12–0.63 m. Outdoor: VIO 0.66–0.77 → 0.38–0.41 m (EKF-based MSF 0.58–0.66). Rotation "not better than ORB-SLAM": GPS does not measure it. |
| GVINS [PP as read] | raw GNSS pseudorange / Doppler | visual-inertial | variance = receiver noise index / sin²(elevation); robust norm in urban runs | RMSE GVINS 0.20 / 0.81 / 3.70 / 4.51 m; GNSS-only SPP 2.08 / 2.84 / 6.04 / 11.1 m; VIO-only 7.5 / 8.5 / 36.7 m / failed |
| LIO-SAM [PR] | GPS factor | LiDAR-inertial odometry | a GPS factor is added only when the pose covariance exceeds the GPS covariance; thresholds `poseCovThreshold`, `gpsCovThreshold` | – |
| COLMAP pose-prior mapper [DOC] | position-only prior per image | reprojection | per-axis std `--prior_position_std_x/y/z` (default 1 m each) or per-prior covariance; Sim(3) RANSAC alignment to the priors first; 3.11.1 had an optional robust loss with scale 7.815 (χ² 3 DOF, 95 %) | – |
| GNSS-supported aerial triangulation [snippet] | GNSS camera centres (+ IMU attitude) | tie points | a-priori σ, then group variances re-estimated by VCE "until all group variances are converging"; systematic GNSS error modelled by shift + drift parameters per strip; boresight calibration | – |
| Lhuillier 2012 (TPAMI) [snippet] | GPS | monocular SfM | argues the weighted-sum BA "requires a weight as input" and does not keep the reprojection error small; replaces it with BA constrained by an upper bound on the reprojection error | – |

[INF] B1 is the GTSAM / VINS-Fusion pattern with the input as "GPS on every pose". Every serious system derives the absolute weight from that source's own error model and keeps rotation and position separate when the source only knows one of them. Fixed, isotropic 20 cm / 10° is the hand-tuned end of the spectrum.

---

## 2. Estimating the weights from the data

| method | what it estimates | key assumption | numbers | fit for ~200 frames offline |
|---|---|---|---|---|
| **VCE / LS-VCE / MINQUE / REML** (Helmert, Förstner; Teunissen & Amiri-Simkooei 2008, [PR]) | one variance factor per observation group. Redundancy form: σ_g² = v_gᵀ P_g v_g / r_g, with r_g = n_g − tr(N⁻¹N_g); iterate (AirLeg [PP] uses the same ν_g = m_g − tr(H⁻¹H_g), with damping and bounds) | the stochastic model is correct (independent groups, white errors); LS-VCE is compared with MINQUE, BIQUE and REML, some of which are special cases of it | Robust HVCE, FGO GNSS/INS (Li et al. 2025, [PR snippet]): +46.4 / 38.3 / 26.6 % (N / E / U) vs FGO-only, with outlier exclusion. AirLeg (2026, [PP]): ATE 0.211 → 0.189 m, challenging 0.257 → 0.225 m | easy (one dense inverse per iteration). **Misleading here** because the edge errors are correlated (§6) |
| **EM / joint ML / MAP of covariances** (Khosoussi & Shames RSS 2025, [PR]; Wong et al. RA-L 2020, [PR]) | full noise covariance(s), alternating with the state. Closed form Σ* = (k S(x) + V⁻¹) / (k + ν − m − 1) | as above. "The ML estimate for the noise covariance can collapse to zero"; a Wishart prior "is particularly crucial in PGO". Wong et al. had to fix the determinant of Ψ | Khosoussi & Shames: RMSE close to the true-covariance reference on Manhattan (only in figures). Wong et al.: no-ground-truth learning 0.2335 m vs ground-truth 0.2376 m; Bicocca 2.33 m vs static 11.9 m | same caveat as VCE; needs a prior / floor |
| **Adaptive mixtures, EM** (Pfeifer & Protzel ICRA 2019, [PR]) | a Gaussian-mixture error model per sensor, refitted from residuals | residuals ≈ true errors | UWB 0.121 → 0.065 m; Chemnitz GNSS 30.0 (Gaussian) / 4.40 (DCS) → 2.56 m; worse on Berlin GM (13.38 → 15.67 m) | for outliers / multimodal errors; not our problem |
| **Adaptive Kalman** (Mehra innovation correlation; Mohamed & Schwarz 1999 IAE [PR snippet]; Odelson et al. 2006 ALS [PR snippet]) | Q, R from innovations (windows of 10–30 epochs) | white noise, a correct model | – | online versions of VCE; the batch methods above are simpler here |
| **Difference-based variance** (von Neumann 1941 MSSD; Rice 1984; Tong & Wang 2005 [PR]) | σ² of white noise riding on a smooth signal. Tong & Wang: regress s_k = Σ(y_i − y_{i−k})² / (2(n − k)) on d_k = k²/n² and take the intercept | errors white; signal smooth | Tong & Wang: asymptotically optimal rate in 1-D | **this is what V2 does** (robust lag-1 version on X ⊖ edges); accurate on jittered components (§6.1) |
| **Predictive tuning** (Abbeel et al. RSS 2005, [PR]) | KF noise parameters by maximising predictive accuracy | – | hand-tuned EKF 0.390 m RMS; learned 0.270–0.294 m; the ground-truth-free "measurement likelihood" criterion gave 0.294 m | idea transfers: tune what you are scored on |
| **CV / GCV / Mallows' C_p / SURE** (Craven & Wahba 1979 [PR]; Mallows 1973) | the smoothing parameter of a linear smoother, by minimising estimated prediction (C_p / SURE: in-sample) risk; GCV "does not require knowledge of σ²" | errors independent; **cross-validation "performs very badly when the errors are correlated"** (Opsomer, Wang & Yang 2001 [PR snippet]) | – | **matches our target exactly** (§6, §7) |
| Robust kernels with adaptation (Chebrolu et al. RA-L 2021; Agamennoni et al. 2015; DCS / SC / MM) | kernel shape α (Chebrolu: "the scale c … is fixed beforehand"); outlier weights | a known inlier σ | Chebrolu: ICP drift 2.03 % vs Huber 6.34 % (my best reading of a partly garbled table) | for outliers; does not set the inlier σ ratio |

Two warnings in the literature carry over directly:
- **Abbeel et al. 2005 [PR].** If the true per-reading σ² of a GPS is used in the filter, it "will work very poorly … because GPS errors are often correlated over time". The filter then "trust[s] the GPS too much relative to other sensors".
  - In our graph the edges play that role. Their internal residual (3.6 mm / 0.2°, edges-only solution Ye) is about half their gap-1 disagreement with the reference (7.3 mm / 0.53°, fr1; §6.1).
  - The extra part is shared between lags: in the floor diagnostic, direct and chained gap-3 edges agree to 0.35° while both miss the reference by ≈ 1.0° (`s00_diag` Part B, cited in `research_notes/误差地板诊断/A_fr1_scale_floor.md` §3).
- **Khosoussi & Shames 2025; Wong et al. 2020 [PR].** Joint ML of the state and the covariances is ill-posed without a prior: a covariance "can collapse to zero". For us that happens on exact components, where σ_x → 0 is the correct answer but is unbounded. V1 / V2's clamps handle this.

---

## 3. Per-component (decoupled) weighting

- **Separate precisions for rotation and translation are the norm.**
  - SE-Sync's generative model has a Langevin rotation noise with concentration κ_ij and a Gaussian translation noise with precision τ_ij; the ML cost is κ‖R_j − R_i R̃_ij‖²_F + τ‖t_j − t_i − R_i t̃_ij‖² [PR].
  - GTSAM has single-component prior factors (`PoseRotationPrior`, `PoseTranslationPrior`, `GPSFactor`) [DOC].
  - COLMAP's priors are position-only, with a separate std per axis [DOC].
- **A component prior helps only when that component is accurate.**
  - Gravity-aligned rotation averaging treats 2 of 3 rotation DOF as known: +13 AUC@1° over the SfM baseline and +23 over planar PGO.
  - Its supplement reports it stays better than standard rotation averaging only up to ≈ 0.7° of gravity error (Pan, Pollefeys, Barath, ECCV 2024) [snippet].
  - Likewise, VINS-Fusion's position-only GPS does not improve rotation [PP].
  - [INF] This is exactly V1's logic: clamp a component when the data say it is accurate, never otherwise.
- **How B1 builds the prior today** (`robust3dgs/v4p/fastpg.py`) [PROJ]: e = Log(X_i⁻¹ Y_i) / σ as a 6-D se(3) vector, c2w poses, with Huber (δ = 1) on the 6-D whitened norm. Three consequences:
  - **(a) Shared Huber weight.** Both components share one robust weight, so a large rotation residual also weakens the centre prior.
  - **(b) Calibrated σ turns Huber on.** Once σ equals the noise level, the whitened norm of a 3-D Gaussian is > 1 for most frames (mean chi₃ ≈ 1.6). The prior then becomes ≈ L1 with weight ≈ 0.6.
    - This silently undoes V2's calibration: toy V2 with Huber lands between V2 and V0.
    - Fix: use an L2 prior, or δ ≈ √χ²₃,0.95 ≈ 2.8 on each component's whitened 3-D norm [INF]. COLMAP 3.11.1 documents its optional prior-loss scale 7.815 as "chi2 for 3DOF at 95%".
  - **(c) Translation part.** It is V⁻¹(φ) R_Xᵀ (c_Y − c_X). This is zero when the centres agree, so exact centres stay decoupled, but it mixes slightly otherwise. A product SO(3) × R³ prior (rotation; camera centre in world) is cleaner.

---

## 4. Systematic bias of the relative measurements against the absolute frame

- **Common remedies.** Each estimates a low-dimensional calibration together with the poses:
  - one global Sim(3) or SE(3): COLMAP's prior alignment, VINS-Fusion's local→global transform;
  - shift and drift parameters per strip, plus boresight: GNSS aerial triangulation [snippet];
  - hand-eye transform plus time offset: Furrer et al. FSR 2017 [snippet];
  - per-segment pose offsets: Block-NeRF;
  - a slowly varying bias as a random-walk state: IMU bias in Forster et al. 2016 [PR]; "state augmentation" for time-correlated GNSS errors in Petovello et al. 2009 [PR snippet].
- **What the floor diagnostic found here** [PROJ] (`research_notes/误差地板诊断/A_fr1_scale_floor.md`):
  - fr1 scale −1.35 … −1.66 %, ≈ 0.1 cm of B1;
  - a 2° camera-frame offset, not carried by prior-anchored B1;
  - colour–depth timing, 0.12–0.15 cm;
  - ≈ 1.6 cm (≈ 85 %) unexplained.
  - [INF] Adding scale, hand-eye or time-offset nuisance parameters to B1 would buy ≈ 0.1–0.2 cm at most. They are identifiable, because X's noise is zero-mean, but not worth the complexity now.
- **The lever that matters is the frequency split.**
  - A complementary filter is a special case of a steady-state Kalman filter (Higgins 1975, [PR snippet]): one source is low-passed, the other high-passed, and the crossover is set by the two noise spectra.
  - B1's prior-plus-edge graph is exactly such a low-pass on X. Its cut-off length is ℓ ≈ (σ_p / σ_e) · √(Σ k²) ≈ 42 frames for translation and 35 for rotation with V0 (derivation in `research_notes/位姿图加回环处理漂移/B_backend_priors_and_drift.md` §3).
  - [INF] Suppose the edge error is a random walk with per-frame step √q and X is white with σ_x. Then the optimal ℓ* ≈ σ_x / √q and the minimal per-axis variance is ≈ σ_x √q / 2 (standard random walk + white noise Wiener/Kalman result).
  - Large jitter therefore wants weak priors (V0 is near-optimal), and mild jitter (Mixed) wants much stronger ones.
  - A random-walk "edge-bias state" would model this explicitly and estimate q; SURE/CV choose the same crossover without the extra states.
- **Continuous-time / GP motion priors** (Barfoot et al.) would add a smoothness prior on top of X. That is not needed while the edges, far more precise than any motion prior, are available. [INF]

---

## 5. NeRF / 3DGS / SLAM pose refinement with noise-matched priors

I found **no NeRF/3DGS paper that sets the pose-prior weight from an estimated input-noise level**. Closest:
- **Block-NeRF [PR].** Per-segment pose offsets with an ℓ2 penalty "scaled by 10⁵ at the start of training", decaying to 10⁻¹ after 5,000 iterations. PSNR 23.05 → 23.60 with pose optimisation.
- **PoRF, ICLR 2024 [snippet].** A shared MLP pose residual plus an epipolar loss. Rotation error −78 % on DTU (COLMAP poses). ARKit poses give F1 69.18 → 75.67, "outperforming that with the dataset provided ground-truth pose".
  - [INF] Image-consistent poses can beat the reference on image metrics. Our protocol renders at reference poses, so it penalises exactly that kind of move.
- **No pose prior at all:** BARF, SPARF and CamP use photometric or correspondence losses, or preconditioning.
- **Prior weights not given:**
  - Guo et al. (IROS 2025) feed LiDAR-IMU poses into COLMAP for 3DGS; the abstract gives no weights.
  - GS-GVINS weights its 3DGS factors by photometric loss next to RTK factors.
- **SLAM / GNSS systems** use sensor-reported covariances (§1). That is the practice that transfers.

---

## 6. Project numbers and a toy model

### 6.1 What the jitter test already measures [PROJ]

Source: k4 and k5 `solve_record.json` under `outputs/formal_prep_k45/traj/`. Values are medians of the gap-1 residual (norm), ranges over k4 / k5.

| scene, input | X: transl. (mm) / rot. (°) | ratio t / r | V2 σ per axis (÷ 2.175) | true σ per axis |
|---|---|---|---|---|
| fr1 Clean | 7.26–7.33 / 0.533–0.535 | 2.04–2.07 / 2.61–2.70 | (3.4 mm / 0.25°) | 0 |
| fr1 RotL5 | 8.58–8.93 / 8.84–9.03 | 2.43–2.51 / 43–46 | 3.9–4.1 mm / 4.06–4.15° | 0 / 4.24° |
| fr1 TransL5 | 92.2–94.9 / 0.533–0.535 | 26–27 / 2.6–2.7 | 4.24–4.36 cm / 0.245° | 4.31 cm / 0 |
| fr1 Mixed | 37.9–38.7 / 2.51–2.52 | 10.7–10.9 / 12.3–12.7 | 1.74–1.78 cm / 1.154–1.157° | 1.73 cm / 1.155° |
| fr3 Clean | 5.81 / 0.295–0.299 | 1.50–1.52 / 1.87–1.88 | (2.7 mm / 0.14°) | 0 |
| fr3 RotL5 | 7.66–9.28 / 5.69–5.84 | 1.98–2.43 / 35.6–37.2 | 3.5–4.3 mm / 2.62–2.69° | 0 / 2.56° |
| fr3 TransL5 | 148–153 / 0.295–0.299 | 38–40 / 1.9 | 6.82–7.02 cm / 0.137° | 7.27 cm / 0 |
| fr3 Mixed | 35.6–36.5 / 2.57–2.70 | 9.2–9.6 / 16–17 | 1.64–1.68 cm / 1.18–1.24° | 1.73 cm / 1.155° |

The edges-only solution Ye fits its own edges to 3.53–3.56 mm / 0.198–0.204° (fr1) and 3.82–3.86 mm / 0.157–0.160° (fr3). This is the "3.6 mm / 0.2°" figure.

Facts:
- V2's statistic recovers the jitter to −6 … +7 % on jittered components.
- On exact components it returns the edge-vs-reference disagreement (3.5–4.3 mm, 0.14–0.25°), not 0.
- Rotation jitter leaks into the translation statistic (fr1 7.3 → 8.6–8.9 mm). This is |δθ| × baseline from the camera-frame relative translation. The translation ratio still stays below 4 (≤ 2.5), so V1's gate works on these levels, with a margin of only ≈ 1.6×.

V0 / B3 errors to beat [PROJ] (`outputs/backends/summary.md`, k3–k5 medians, unaligned centre RMSE / rotation RMS):

| scene | B1 Clean | RotL5 | TransL5 | Mixed |
|---|---|---|---|---|
| fr1 | 1.90 cm / 1.19° | 2.00 cm / 1.55° | 2.09 cm / 1.18° | 1.96 cm / 1.25° |
| fr3 | 1.41 cm / 0.61° | 1.45 cm / 0.79° | 2.19 cm / 0.69° | 1.48 cm / 0.67° |

### 6.2 Toy model [TOY]

**Model.**
- One component at a time, 3 independent axes, N = 215.
- Edges at lags 1, 3 and 10, with 31 % of the lag-10 edges dropped to match the 561 gap edges of fr1 k4. Solver σ_e = 5 cm / 3°, L2 (one run also has Huber, δ = 1 on the 3-D whitened norm).
- Input X = truth + white noise σ_x.
- Edges = increments of an "edge-implied error" b + white internal noise (2.3–2.5 mm / 0.10–0.13° per axis).
- Three models for b, each scaled so that V0 on Clean reproduces the B1 floor:
  - **RW**: random walk;
  - **SMOOTH**: squared-exponential Gaussian process, length 25 frames;
  - **WHITE**: independent per frame.
- 12 noise draws per cell (30 in the first run).

**Selectors compared.**
- V0, V1, V2;
- the oracle (best σ_p on a 41-point grid, using the truth);
- VCE with 2 groups (prior, edges) and with 4 groups (one per lag);
- leave-one-out CV and 5-fold CV of the prior;
- SURE with the true σ_x, and SURE with V2's statistic as σ̂ ("SURE-V2s").

**Validation.** Toy V0 matches the published B3 values:
- within 0.1 cm on all centre cells except fr3 TransL5 (toy 1.84–1.94 vs 2.19);
- within 0.16° on all rotation cells;
- except the cross-component leaks a 1-D model cannot produce (RotL5 centres 1.90 vs 2.00; fr3 TransL5 rotations 0.61 vs 0.69).

**Which b model fits the data.** It must reproduce the Clean gap-1 disagreement of 7.3 / 5.8 mm and 0.53 / 0.30° (§6.1):

| b model | predicted gap-1 disagreement (fr1 / fr3) | verdict |
|---|---|---|
| RW | 7.0 / 6.1 mm, 0.46 / 0.26° | fits |
| SMOOTH | 3.7 / 4.1 mm, 0.22 / 0.15° | too small |
| WHITE | 25 / 18 mm, 1.5 / 0.8° | far too large |

**→ RW is the working model**; SMOOTH and WHITE bracket it.

Results, RW model (3-D RMS; cm for centres, ° for rotations):

| cell (jittered component) | V0 | V2 | V2 + Huber | VCE | 5-fold CV | SURE-V2s | oracle |
|---|---|---|---|---|---|---|---|
| fr1 TransL5 centres | 2.02 | 2.29 | 2.03 | 3.65 | 1.78 | 1.71 | 1.66 |
| fr1 Mixed centres | 1.92 | 1.94 | 1.89 | 3.02 | 1.38 | 1.16 | 1.15 |
| fr3 TransL5 centres | 1.84 | 2.38 | 2.24 | 2.92 | 1.98 | 1.97 | 1.81 |
| fr3 Mixed centres | 1.44 | 1.93 | 1.88 | 2.04 | 1.11 | 0.98 | 0.97 |
| fr1 RotL5 rotations | 1.39 | 1.52 | 1.49 | 2.65 | 1.41 | 1.39 | 1.33 |
| fr1 Mixed rotations | 1.20 | 1.21 | 1.16 | 2.23 | 0.94 | 0.78 | 0.78 |
| fr3 RotL5 rotations | 0.76 | 1.32 | 1.12 | 1.34 | 0.79 | 0.79 | 0.74 |
| fr3 Mixed rotations | 0.64 | 1.20 | 1.15 | 1.15 | 0.57 | 0.53 | 0.52 |

- "V2 + Huber" comes from the first run (30 draws, different seed), so its noise draws differ from the other columns.
- The oracle σ_p (at σ_e = 5 cm / 3°) is ≈ 2–3× σ_x for TransL5 / RotL5 and ≈ 3–4× σ_x for Mixed (fr1 Mixed centres 5.4 cm, rotations 3.3°). V0's 20 cm / 10° is far too loose for Mixed; V2's σ_x is too tight everywhere.

Exact components (σ_x = 0), RW model:

| cell | V0 | V1 | V2 | SURE-V2s | CV |
|---|---|---|---|---|---|
| RotL5 centres (fr1 / fr3) | 1.90 / 1.42 | 0.00 | 0.02 / 0.01 | 0.32 / 0.30 | 0.00 |
| TransL5 rotations (fr1 / fr3) | 1.18 / 0.61 | 0.00 | 0.01 / 0.00 | 0.21 / 0.12 | 0.00 |

Under SMOOTH the gains are larger (oracle fr1 Mixed 0.91 cm / 0.62°). Under WHITE, SURE-V2s and CV both fall back to ≈ V0: no gain and no loss on jittered components. On exact components, CV then fails (picks loose, 1.9 cm), while V1 still gives 0.

### 6.3 Reading [INF]

- **V1 is safe.** It changes nothing on jittered components and removes the exact-component error. It should pass §14.
- **V2's exact-component part is fine; its jittered-component part is not.** It over-weights X because σ_e stays nominal. On fr3 the loss (+0.5 cm Mixed, +0.56° RotL5) survives the Huber softening. Prediction: V2 fails the "not worse than V0 by > 0.1" clause on fr3.
- **VCE and EM-type estimators under-weight X here** (implied σ_p 40–150 cm). The edges' correlated error is invisible to a white-noise model. Do not screen them.
- **SURE with V2's σ̂ is close to the oracle on jittered components** under RW and SMOOTH, and harmless under WHITE.
  - 5-fold CV is slightly worse but needs no σ̂.
  - Both rely on X's noise being white and independent of the edges. That holds for the injected jitter, not for drift (Opsomer et al. 2001), so use them only in B3's jitter branch.
- **What weighting cannot do.** Where σ_x ≫ the edge error (TransL5, RotL5), the optimum is near V0 and the floor remains. Where X is mild (Mixed), the right weight goes below the Clean B1 floor.

---

## 7. Recommendation

**Screen (CPU, existing edges, same cells as §14):**

1. **V1 as frozen.**
   - Better: split the prior into a rotation term (SO(3), σ_R) and a camera-centre term (R³, world frame, σ_C), so that the components don't share a Huber weight.
   - Keep 1 mm / 0.05° for components the jitter test calls clean.
2. **V2 as frozen**, to confirm or refute the toy prediction (worse on the jittered component, mainly fr3).
3. **New post-hoc variant V3 ("SURE-weighted").**
   - **Clean components:** V1's gate, unchanged.
   - **Jittered component c**, with σ_e kept at 5 cm / 3°: choose σ_c from the grid {1, 1.5, 2, 3, 4, 6} × σ̂_c, capped at V0. Here σ̂_c is V2's statistic (median gap-1 residual ÷ 2.175).
   - **Criterion:** minimise

     SURE_c(σ_c) = Σ_i ‖r_{i,c}‖² − 3N σ̂_c² + 2 σ̂_c² tr(S_c),

     where:
     - r_{i,c} is the converged prior residual of frame i: the rotation part Log(R_Xᵀ R_Y), or the centre difference;
     - tr(S_c) = Σ_i tr([H⁻¹]_{ii,c}) / σ_c², with H the Gauss–Newton matrix of the converged problem and the prior L2 (no Huber).
     - One dense inverse of a 6N × 6N matrix (≈ 1,300²) per grid point.
   - **Mixed:** choose the two components coordinate-wise, rotation first, then centres.
   - **Tie-break:** when SURE values are within their noise, take the looser σ (one-standard-error rule). This avoids small losses in the high-jitter cells (toy: fr3 TransL5 +0.13 cm).
   - **Cross-check with 5-fold CV:** hold out the priors of frames i ≡ f (mod 5), re-solve, and score the held-out ‖r_{i,c}‖². If SURE and CV pick σ values more than 2 grid steps apart, report it: it signals non-white X noise or a bad σ̂.
4. **Report the chosen σ_c per cell** next to the errors, so the frequency split is visible.

**Pitfalls to avoid:**
- **Overconfidence.**
  - Don't set σ_e from the edges' internal residual or covariance (Hessian or VCE). That makes the edges dominate and pulls the result to the image frame, i.e. the floor (toy, RW: VCE +0.6 to +1.6 cm). Use internal edge covariances only for *relative* weighting among edges, if at all.
  - Don't pair a calibrated σ_p with a nominal σ_e (V2).
  - Don't keep Huber δ = 1 on a calibrated multi-DOF prior.
- **Edge bias leaking in.** Any rule that tightens the edges, or loosens the prior beyond what SURE picks, moves the result toward the image frame. Scale, hand-eye or time-offset calibrations of the edges are small here (≈ 0.1–0.2 cm) and are not a substitute for the right σ ratio.
- **Unidentifiable components.**
  - Joint ML of σ_x and σ_e collapses without a floor.
  - On exact components σ̂ measures the edge floor, so gate them (V1) rather than estimating them.
  - The translation jitter statistic picks up rotation jitter × baseline (fr1 RotL5 7.3 → 8.8 mm). The ratio stays < 4 here, but a rotation-invariant translation statistic would remove the dependence:
    - lengths |c_{i+1} − c_i| vs |t_{i,i+1}|, or
    - world-frame centre differences against Ye.
- **Scope.** SURE/CV assume X's noise is independent per frame. Use them only in the jitter branch, never for drift inputs (E1's domain), where they would follow the drift (Opsomer et al. 2001).

**Expected size of the gain** (toy, RW model; real SE(3) runs may differ by ±0.2–0.3):

| cell | component | V0 / B3 | expected | change |
|---|---|---|---|---|
| RotL5 | centres | 2.00 / 1.45 cm | ≈ 0–0.3 cm | V1 (cross-coupling not modelled) |
| RotL5 | rotations | 1.55 / 0.79° | ≈ unchanged | – |
| TransL5 | rotations | 1.18 / 0.69° | ≈ 0–0.2° | V1 |
| TransL5 | centres | 2.09 / 2.19 cm | −0.3 cm (fr1) / ±0.1 cm (fr3) | V3 |
| Mixed | centres | 1.96 / 1.48 cm | ≈ 1.2–1.4 / ≈ 1.0–1.1 cm | V3 |
| Mixed | rotations | 1.25 / 0.67° | ≈ 0.8–0.95 / ≈ 0.55° | V3 |

[INF] For rendering, B3's PSNR loss on Mixed scaled with centre error in earlier rounds (≈ +0.6 dB per 0.45 cm, FROZEN_RULES P2). By that slope, the Mixed improvement could be worth ≈ +0.5–1 dB. This is an extrapolation, not a measurement.

---

## 8. Sources

Factor graphs / fusion
- Qin, Cao, Pan, Shen 2019, VINS-Fusion global fusion — https://ar5iv.labs.arxiv.org/html/1901.03642
- Cao, Lu, Shen, GVINS — https://ar5iv.labs.arxiv.org/html/2103.07899
- Shan et al. 2020, LIO-SAM (via the earlier note) — https://arxiv.org/pdf/2007.00258
- COLMAP FAQ (pose priors) — https://colmap.github.io/faq.html ; COLMAP 3.11.1 `bundle_adjustment.h` — https://raw.githubusercontent.com/colmap/colmap/3.11.1/src/colmap/estimators/bundle_adjustment.h
- GTSAM `PoseRotationPrior` / `PoseTranslationPrior` — https://docs.ros.org/en/api/gtsam/html/classgtsam_1_1PoseRotationPrior.html , https://docs.ros.org/en/api/gtsam/html/classgtsam_1_1PoseTranslationPrior.html
- Rosen et al., SE-Sync — https://ar5iv.labs.arxiv.org/html/1611.00128
- Lhuillier 2012, TPAMI 34(12) (abstract) — https://mlanthology.org/cvpr/2011/lhuillier2011cvpr-fusion
- GPS-supported aerial triangulation / VCE (ISPRS XVII Congress, B3; OCR page) — https://goobi.tib.eu/viewer/fulltext/1667397796/226
- Pan, Pollefeys, Barath 2024, Gravity-aligned rotation averaging — https://arxiv.org/abs/2410.12763

Noise / weight estimation
- Teunissen & Amiri-Simkooei 2008, LS-VCE, J. Geodesy 82 — https://doi.org/10.1007/s00190-007-0157-x
- Li et al. 2025, Robust HVCE for FGO GNSS/INS, IEEE TIM 74 (abstract) — https://pure.bit.edu.cn/en/publications/robust-helmert-variance-component-estimation-for-fgo-based-multi-/
- Xu et al. 2026, AirLeg (VCE in BA) — https://arxiv.org/html/2611.32523
- Khosoussi & Shames 2025, Joint state and noise covariance estimation, RSS — https://arxiv.org/html/2502.04584v3
- Wong, Yoon, Schoellig, Barfoot 2020, RA-L — https://ar5iv.labs.arxiv.org/html/2003.09736
- Pfeifer & Protzel 2019, ICRA — https://ar5iv.labs.arxiv.org/html/1811.04748
- Abbeel, Coates, Montemerlo, Ng, Thrun 2005, RSS — https://roboticsproceedings.org/rss01/p38.pdf
- Mohamed & Schwarz 1999, J. Geodesy 73 (abstract) — https://link.springer.com/doi/10.1007/s001900050236 ; Odelson, Rajamani, Rawlings 2006, Automatica 42 (via tech report) — https://sites.engineering.ucsb.edu/~jbraw/jbrweb-archives/tech-reports/twmcc-2003-04.pdf
- Tong & Wang 2005, Biometrika 92 — https://www.math.hkbu.edu.hk/~tongt/papers/Biometrika2005.pdf ; von Neumann 1941 — https://www.projecteuclid.org/euclid.aoms/1177731677
- Craven & Wahba 1979, Numer. Math. 31 — https://sites.stat.washington.edu/courses/stat527/s13/readings/cravenwabha79.pdf
- Opsomer, Wang, Yang 2001, Statistical Science 16 (abstract) — https://projecteuclid.org/euclid.ss/1009213287
- Chebrolu et al. 2021, RA-L — https://ar5iv.labs.arxiv.org/html/2004.14938 ; Agamennoni, Furgale, Siegwart 2015 (abstract) — https://www.aminer.cn/pub/55c35990683a451f09d2d61b/self-tuning-m-estimators
- Higgins 1975, IEEE TAES 11(3) (bibliographic) — https://allaboutcircuits.com/uploads/articles/A_comparison_of_complementary_and_kalman_filtering.pdf
- Petovello et al. 2009, J. Geodesy 83; Forster et al. 2016; DCS / SC / MM — as cited in `research_notes/位姿图加回环处理漂移/B_backend_priors_and_drift.md`
- Furrer et al. 2017, FSR (abstract) — https://tisl.cs.utoronto.ca/publication/201709-fsr-hand_eye_calibration/

NeRF / 3DGS
- Tancik et al. 2022, Block-NeRF — https://ar5iv.labs.arxiv.org/html/2202.05263
- Bian et al. 2024, PoRF (abstract) — https://arxiv.org/abs/2310.07449
- Guo et al. 2025, 3DGS with LiDAR-IMU pose priors (abstract) — https://arxiv.org/abs/2511.06765
- GS-GVINS — https://arxiv.org/html/2502.10975v1 ; SPARF — https://arxiv.org/html/2211.11738v3 ; CamP — https://ar5iv.labs.arxiv.org/html/2308.10902

**Not verified from full text:**
- Lhuillier's weight analysis;
- Ackermann's shift/drift accuracy figures;
- Furrer's numbers;
- Higgins' crossover derivation (scanned PDF);
- the exact RMSE values in Khosoussi & Shames (figures only);
- PoRF's tables.

## Files (scratchpad, may be cleared)
`F:\Temp\claude\s\844278073277\scratchpad\prior_weighting\`:

| file | content |
|---|---|
| `toy_prior_weight.py` / `toy_out.txt` | V0, V2, σ sweep and Huber |
| `toy_selectors.py` / `toy_selectors_out.txt` | oracle, VCE, CV |
| `toy_sure.py` / `toy_sure_out.txt` | V1, SURE |
| `pdftext.py` | stdlib PDF text dump used to read Abbeel 2005 and Tong & Wang 2005 |
