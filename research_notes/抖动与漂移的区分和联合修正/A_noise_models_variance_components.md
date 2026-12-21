# Noise models, variance components and joint estimation of white (per-frame) noise and drift in trajectories

Researcher A notes (state estimation, geodesy, robotics). Sources read December 2026. "Snippet level" marks a finding that I could verify only from an abstract or a search-engine summary, not from the full text. Equations under "Inferences" are my own derivations from the cited models unless a source is attached.

Notation used in all Inferences (1-D per error component for clarity; on SE(3) read differences as Lie-algebra errors under a small-error approximation):
- true pose x_i, input pose x̃_i, input error e_i = d_i + w_i, with jitter w_i iid N(0, σ_w²) and drift d_i;
- s_i = cumulative path length (or frame index, or rotation angle) at frame i; ℓ_i = s_i − s_{i−1};
- drift models: random walk (RW) d_i − d_{i−1} ~ N(0, q ℓ_i); constant rate (CR) d_i = b s_i; Gauss–Markov (GM) d_i = φ_i d_{i−1} + η_i with φ_i = exp(−ℓ_i/L_c), Var η_i = σ_d²(1 − φ_i²);
- relative measurement (edge at gap 1, 3, 10, or loop) z_ij = (x_j − x_i) + v_ij, v_ij ~ N(0, σ_g²) with g the edge group;
- comparison residual r_ij = (x̃_j − x̃_i) − z_ij = (e_j − e_i) − v_ij. It is computable before any correction.

## 1. How white noise and drift are represented as noise terms or states (Kalman smoothers, factor graphs, GNSS, photogrammetry), and how both are estimated jointly in one batch

### Takeaway
In IMU/VIO, GNSS and photogrammetry the slowly varying error is an augmented state (or a handful of functional "drift parameters") driven by its own white process noise, while the frame-wise independent error stays as white measurement noise on the factor that ties the observation to that state; both are solved in one batch MAP / least-squares problem, and none of these fields uses a sequential "denoise first, then fit drift to the residual" scheme. The Markov (state-space) form keeps the batch problem sparse; the equivalent dense-covariance form (Q_y = σ_w² I + σ_rw² Q_rw) is what variance-component methods use on single time series.

### Cited Findings
- IMU preintegration (Forster, Carlone, Dellaert, Scaramuzza, IEEE T-RO 2017): IMU measurements are "affected by additive white noise η and a slowly varying sensor bias b" (Eq. 27). Biases are "slowly time-varying quantities. Hence, we model them with a 'Brownian motion', i.e., integrated white noise": ḃ^g(t) = η^bg, ḃ^a(t) = η^ba (Eq. 46). Integrated between keyframes i and j: b_j = b_i + η^bd, with zero mean and covariance Δt_ij·Cov(η^b) (Eq. 47). "The model (47) can be readily included in our factor graph, as a further additive term ... for all consecutive keyframes": ‖r_b,ij‖² = ‖b^g_j − b^g_i‖²_Σbgd + ‖b^a_j − b^a_i‖²_Σbad (Eq. 48). The white noise enters the covariance of the preintegrated measurement; when the bias estimate changes, the preintegrated measurement is corrected to first order (Eq. 44) instead of re-integrated, and poses, velocities and biases are solved together as one MAP problem with iSAM2 — [Forster et al., arXiv 1512.02363](https://arxiv.org/abs/1512.02363)
- GNSS factor graphs estimate nuisance states next to position: receiver clock bias, tropospheric delay and carrier-phase bias are typical states (snippet level) — [Review of Factor Graphs for Robust GNSS Applications, arXiv 2112.07794](https://arxiv.org/pdf/2112.07794.pdf). Integer ambiguities have been modeled as a random-walk process whose process-noise variance is inflated when a cycle slip is detected (snippet level) — [MERL TR2025-102](https://merl.com/publications/docs/TR2025-102.pdf). GNSS errors in urban canyons are described as non-Gaussian and "highly time-correlated", which motivates batch factor graphs over the EKF (snippet level) — [Wen & Hsu, arXiv 2106.01594](https://arxiv.org/pdf/2106.01594)
- GPS-supported aerial triangulation: GPS camera positions are introduced "into the combined blockadjustment appropriately weighted"; "Linear drift parameters are treated as unknown parameters in the combined adjustment", either per block, per strip, or as "(3) several independent sets of parameters for certain subdivisions of the GPS trajectory"; "the matrix structure of normal equations is not altered at all. It is only the unknown drift parameters which require some attention" — [XVIIth ISPRS Congress 1992, Part B3, p. 705 (Ackermann, "Operational rules and accuracy models for GPS-aerotriangulation"; the scanned page itself does not show the author line)](https://goobi.tib.eu/viewer/fulltext/1667397796/705)
- Geodetic position time series: the covariance of a single series is a sum of components, Q_y = σ_w² I + σ_f² Q_f + σ_rw² Q_rw (Eq. 11), with the random-walk cofactor matrix Q_rw = f_s⁻¹·[min(i, j)] (Eq. 13; random walk "is derived by integrating white noise" and "is supposed to be zero at initial time t0"), and all components are estimated together by least-squares variance component estimation (LS-VCE) — [Amiri-Simkooei, Tiberius & Teunissen 2007, JGR 112, B07413](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Same paper: "white noise is mainly present at high frequencies, flicker noise at medium frequencies, and random walk noise at low frequencies"; and there is a "duality" between functional and stochastic model, since unmodelled variations can either be put into the functional model as deterministic signals (they used harmonic functions) or be captured as power-law noise in the stochastic model — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Sparsity requires a Markov state: priors defined by linear time-varying SDEs driven by white noise give an exactly sparse (block-tridiagonal) inverse kernel matrix (Theorem 1); for the white-noise-on-acceleration prior "we must estimate a stacked state with both position and velocity. Marginalizing out the velocity variables fills in the inverse kernel matrix, thereby destroying the sparsity"; with a linear measurement model "this GP approach is equivalent to classical, discrete-time smoothing (at the measurement times)" — [Barfoot, Tong & Särkkä, RSS 2014](https://www.roboticsproceedings.org/rss10/p01.pdf)
- Systematic error parameters estimated jointly with the trajectory in SLAM: graph-based maximum-likelihood estimation of robot poses, landmarks and odometry calibration parameters (wheel radii, wheel base) in one problem (snippet level) — [Kümmerle, Grisetti & Burgard, "Simultaneous Parameter Calibration, Localization, and Mapping", Advanced Robotics 26(17), 2012](https://iris.uniroma1.it/retrieve/e383531e-b844-15e8-e053-a505fe0a3de9/Kuemmerle_Postprint_Simultaneous_2012.pdf); workshop version [ARSO 2011](https://www.ipb.uni-bonn.de/wp-content/papercite-data/pdf/kuemmerle11arso.pdf)
- Visual odometry drift has itself been modeled as wide-band (white) noise plus a first-order Gauss–Markov process (snippet level) — [Jiang, Klette & Wang 2011, "Statistical modeling of long-range drift in visual odometry"](https://unpaywall.org/10.1007%2F978-3-642-22819-3_22)

### Inferences
Catalogue of error models as factor-graph elements (direct transfer of the cited constructions; path length s replaces time):
- Jitter: white noise on the input-pose factor, Log((D_i·x_i)⁻¹·x̃_i) ~ N(0, Σ_w).
- Random-walk drift: a drift state D_i ∈ SE(3) per frame with a between factor Log(D_{i−1}⁻¹ D_i) ~ N(0, ℓ_i Σ_q). This is Forster's bias factor (Eq. 48) with Δt replaced by ℓ_i.
- Constant drift rate: D_i = Exp(β s_i) with one global 6-vector β. This is Ackermann's "linear drift parameters" in the functional model. Per-segment β_k is his option (3).
- Drift whose rate wanders (integrated random walk): state (D_i, β_i), β_i = β_{i−1} + N(0, ℓ_i Σ_β). The discrete transition covariance is Barfoot's WNOA block Q_i = [[ℓ³/3, ℓ²/2], [ℓ²/2, ℓ]] ⊗ Σ_β ([RSS 2014, Eq. 31](https://www.roboticsproceedings.org/rss10/p01.pdf), Δt → ℓ). Constant-rate drift is the limit Σ_β → 0 with an uncertain initial β.
- Bounded drift (Gauss–Markov): d_i = φ_i d_{i−1} + η_i. It is stationary with variance σ_d² and correlation length L_c. Over a record shorter than L_c it is indistinguishable from a random walk.
- Rotation drift couples into translation: if the rotation error random-walks, the induced translation error is the path integral of (rotation error × displacement), an integrated random walk whose variance grows faster than linearly with s. This is the reason to use an SE(3) drift state (or explicit rotation–translation coupling) rather than independent per-axis random walks.

Joint batch problem for "input poses + RGB-D edges + loops" (assembled from the pieces above; not found as such in the literature, see Q6):
```
min over {x_i, D_i (, β_i)}:
   Σ_i  ‖Log((D_i x_i)^-1 x̃_i)‖²_{Σ_w}                    (input factor, jitter)
 + Σ_i  ‖Log(D_{i-1}^-1 D_i) [− β_{i-1} ℓ_i]‖²_{ℓ_i Σ_q}    (drift process, RW or rate model)
 + Σ_(i,j)∈edges∪loops ‖Log(z_ij^-1 x_i^-1 x_j)‖²_{Σ_g}     (relative measurements, per gap group g)
 + gauge: D_0 = I  (the input defines the frame; see Q5)
```
- The posterior then gives both components directly: drift = D̂_i, jitter = Log((D̂_i x̂_i)⁻¹ x̃_i). There is no second test on a residual.
- The problem stays sparse: a tridiagonal drift chain plus the existing edge pattern. It has twice the pose variables, so each solve should cost a small constant factor more than the jitter-only graph (my estimate, not measured).
- Why the sequential scheme confounds the components: a jitter-only graph treats the input error as white. At low frequencies the relative edges carry almost no information (see Q5), so the input prior dominates there. The input's drift therefore passes through, and so does the low-frequency band of the white jitter itself. The result is a smooth, bounded residual with variance about σ_w² × (fraction of the band below the edge/prior crossover). Over a short sequence it looks like drift. In the joint model the RW prior gives low-frequency error its own spectrum (∝ q/ω²) and the loops observe it, so the split between "drift" and "leftover jitter" is made by the likelihood and not by a post-hoc test.
- Equivalence: for a linear-Gaussian model the joint MAP equals a fixed-interval Kalman smoother on the augmented state (x, D) ([Barfoot et al. 2014](https://www.roboticsproceedings.org/rss10/p01.pdf) state this GP/smoother equivalence for linear measurement models). The factor-graph form is preferred because loops make the graph non-chain.

### Gaps
- I did not access the GTSAM CombinedImuFactor documentation or g2o docs; the bias-random-walk construction above is taken from Forster et al. 2017 only.
- I did not find a factor-graph paper that models GNSS pseudorange errors explicitly as Gauss–Markov states (the search found only ambiguity random walks and general "time-correlated" handling).
- The full text of Kümmerle et al. 2012 and Jiang et al. 2011 was not read; both claims are snippet level.

## 2. Allan / Hadamard variance and spectral analysis: separating white noise from random walk and bias instability; use on a single trajectory residual or on relative-pose residuals; limitations

### Takeaway
Allan-type variances separate noise types by how the variance of averaged increments scales with averaging length τ. If the trajectory error is treated as "phase", per-frame jitter is white PM (ADEV ∝ τ⁻¹), random-walk drift is white FM (∝ τ^−½), a random-walking drift rate is RW FM (∝ τ^+½), and a linearly changing drift rate gives ∝ τ⁺¹ (removed by the Hadamard variance). A constant drift rate (frequency offset) is invisible and must be estimated as a trend. The tools need long, evenly sampled, roughly stationary records and only identify dominant slopes. For one short sequence they are diagnostics; the equivalent model-based statistics are the lag-1 autocorrelation of gap-1 residuals and the structure function (variogram) of relative-pose residuals vs. gap, which can be computed from gap-1/3/10 edges and loops.

### Cited Findings
- El-Sheimy, Hou & Niu (IEEE Trans. Instrum. Meas. 57(1):140–149, 2008) describe the Allan variance as a method of representing the RMS random-drift error of inertial sensors as a function of averaging time (abstract level) — [IEEE Xplore 4404126](https://ieeexplore.ieee.org/document/4404126/keywords)
- Power-law noise types and Allan-variance exponents: with S_y(f) ∝ f^α and σ_y²(τ) ∝ τ^μ, white PM α = 2, μ = −2; flicker PM α = 1, μ ≈ −2; white FM α = 0, μ = −1; flicker FM α = −1, μ = 0; random-walk FM α = −2, μ = +1 (ADEV slope = μ/2). "The log σ versus log τ slopes are the same for the two PM noise types, but are different on a Mod sigma plot": MDEV slopes −1.5 (white PM) vs −1.0 (flicker PM) — [Riley, NIST SP 1065 Handbook of Frequency Stability Analysis, 2008](https://tf.nist.gov/general/pdf/2220.pdf)
- Drift: without drift removal "the Allan deviation plot has a +τ dependence at long τ, a sign of linear frequency drift". "The most important advantage of the Hadamard variance is its insensitivity to linear frequency drift". Because it uses the third difference of phase it converges for flicker-walk FM (α = −3) and random-run FM (α = −4) and "is also unaffected by linear frequency drift", but it has lower confidence for a given τ — [NIST SP 1065](https://tf.nist.gov/general/pdf/2220.pdf)
- Transfer functions: for πτf ≪ 1 the Allan variance's transfer function behaves as (πτf)², so it converges for noise down to α = −2 (random-walk FM); the Hadamard variance's behaves as (πτf)⁴, so it converges down to α = −4 — [NIST SP 1065 §5.27](https://tf.nist.gov/general/pdf/2220.pdf)
- Lag-1 autocorrelation identification: "For frequency data, white PM noise has ρ1 = −1/2, flicker PM noise has ρ1 = −1/3, and white FM noise has ρ1 = 0". The method estimates δ = r1/(1 + r1), differences the data until δ < 0.25, and has "excellent discrimination for all common power law noises ... including difficult cases with mixed noises" — [NIST SP 1065 §5.5.4–5.5.5](https://tf.nist.gov/general/pdf/2220.pdf)
- Estimating a constant offset (the analogue of a constant drift rate): "A least squares linear fit to the phase data (optimum for white PM noise)"; "The average of the first differences of the phase data (optimum for white FM noise)". The optimal trend estimator therefore depends on which noise dominates — [NIST SP 1065 §5.18](https://tf.nist.gov/general/pdf/2220.pdf)
- Confidence: the equivalent χ² degrees of freedom depend on variance type, number of points and noise type; "Highly correlated data have a smaller edf than does the same number of points of uncorrelated (white) noise". Total variances need bias corrections for flicker and random-walk FM that depend on τ/T (T = record length) — [NIST SP 1065](https://tf.nist.gov/general/pdf/2220.pdf)
- Practical limits: with sparse or gapped sampling "mixed noise types would make correction difficult" and "Sparsely sampled data are therefore not recommended for the purpose of stability analysis". The handbook also stresses separating deterministic factors (aging, environment) from the stochastic noise processes — [NIST SP 1065](https://tf.nist.gov/general/pdf/2220.pdf)
- Separating the noise of individual units from pairwise comparisons (three-cornered hat, σ_a² = ½(σ_ab² + σ_ac² − σ_bc²)): it "may fail by producing negative variances for units that have widely differing stabilities, if the units are correlated, or for which there are insufficient data ... This problem is most likely to arise at long tau". It is appropriate when the reference is 3 to 10 times more stable than the unit under test — [NIST SP 1065 §10.14](https://tf.nist.gov/general/pdf/2220.pdf)
- Allan variance applied to visual odometry: Jiang, Klette & Wang model VO drift as wide-band noise plus a first-order Gauss–Markov process and analyze it with Allan variance; they also argue that the usual offset-ratio drift measure has drawbacks (snippet level) — [Jiang et al. 2011](https://unpaywall.org/10.1007%2F978-3-642-22819-3_22). A Politecnico di Milano thesis applies Allan variance to the position noise of a drone's stereo VO across 16 experiments, with ARW, RRW and Gauss–Markov terms (snippet level) — [Chiarlo 2021](https://www.politesi.polimi.it/handle/10589/175832)

### Inferences
Mapping trajectory error onto the clock vocabulary (phase x ↔ error e(s); frequency y ↔ error increment per unit path):

| error component in e(s) | clock noise analogue | ADEV slope (τ in path length) | visible in AVAR? |
|---|---|---|---|
| per-frame jitter w | white PM | −1 | yes; same slope as relative-measurement noise |
| random-walk drift (RW) | white FM (IEEE-952 "random walk" in the integrated quantity) | −½ | yes |
| bounded Gauss–Markov drift | white FM for τ ≪ L_c, then white-PM-like for τ ≫ L_c | −½ turning to −1 | yes, if T ≫ L_c |
| constant drift rate b (CR) | frequency offset | none | no; estimate as a trend |
| drift rate that changes linearly / random-walks | linear frequency drift / RW FM | +1 / +½ | yes; Hadamard removes the linear part |

Relative-pose residuals are first differences of e, so they give these statistics without a reference trajectory:
- Structure function (variogram) of the comparison residuals: D(Δs) = E[r_ij²] = 2σ_w² + σ_g² + q·Δs + b²·Δs² for Δs = s_j − s_i. The intercept ("nugget") is jitter plus edge noise, the linear term is RW drift, and the quadratic term is constant-rate drift. A GM drift gives 2σ_d²(1 − e^{−Δs/L_c}) instead of qΔs, saturating at a "sill". Loops supply the long-Δs end of the curve.
- Allan variance from the structure function: σ²(τ) = [4D(τ) − D(2τ)]/(2τ²). Check: jitter (D = 2σ_w²) gives 3σ_w²/τ², i.e. white PM; RW (D = qτ) gives q/τ, i.e. white FM; CR (D = b²τ²) gives 0. This needs residuals at gaps τ and 2τ; gaps 1/3/10 are not in a 1:2 ratio, so either compose edges or bin loop residuals by gap.
- Lag-1 autocorrelation of the gap-1 residual sequence r_{i,i+1}: γ0 = 2σ_w² + q + σ_1², γ1 = −σ_w², γk≥2 = 0. Hence ρ1 = −σ_w²/(2σ_w² + q + σ_1²) ∈ [−½, 0]: −½ means pure jitter (NIST white PM in "frequency data") and 0 means no jitter (white FM). γ1 identifies σ_w² even when the edge noise σ_1² is unknown, provided edge noises are independent between edges.
- Key confound: independent relative-measurement noise adds a τ-independent term to D, i.e. a white-PM-like floor in AVAR. Allan variance alone therefore cannot tell input jitter from edge noise. The lag-1 covariance, cycle misclosures or VCE (Q3) are needed. This is the same structure as the three-cornered-hat problem.
- Constant drift rate is invisible to AVAR and Hadamard. It must be a trend (functional) parameter. Following the NIST optimality statement, its least-squares estimate should be weighted by the full noise model: endpoint/first-difference averaging if RW dominates, line fit if white dominates. Under pure RW the BLUE of the rate has variance q/S (S = total path), independent of how densely frames are sampled. A constant rate b is detectable against RW only if b·S ≫ √(q·S), i.e. the deterministic drift over the sequence must clearly exceed the typical RW excursion.
- Limitations specific to one short trajectory:
  - Only about S/τ independent samples exist at averaging length τ, so the confidence intervals at the long-τ end (where drift lives) are very wide.
  - Drift in SLAM depends on motion (rotation, texture, depth range), so the process is not stationary in time; path length or rotation angle is a better abscissa, and segments with different motion should not be pooled blindly.
  - Edge noise is not constant across gaps (larger gap, less overlap), so the "nugget" differs per gap group.
  - Loop residuals sample long gaps very unevenly, and many loops overlap, so their effective degrees of freedom are far below their count.

### Gaps
- IEEE Std 952-1997 / IEEE Std 1293 were not accessible; the slopes above come from NIST SP 1065, which uses the clock (phase/frequency) convention. Translating to IEEE-952 inertial names (angle random walk, bias instability, rate random walk, rate ramp) is a relabeling I did not verify against the standard text.
- I found no paper that applies Allan or Hadamard variance to a SLAM trajectory error after loop closure, or to pose-graph relative-pose residuals; the variogram/AVAR use on relative residuals above is my derivation.
- The content of El-Sheimy et al. 2008 beyond the abstract, and of Jiang et al. 2011, was not read.

## 3. Variance component estimation (Helmert, Förstner, MINQUE/BIQUE, REML, LS-VCE; Kubik, Koch, Teunissen): estimating several noise variances from residuals, SLAM / pose-graph / bundle-adjustment applications, identifiability and redundancy

### Takeaway
VCE estimates several variance factors (white jitter, random-walk intensity, edge noise per gap group, loop noise) from least-squares residuals. At convergence the group estimator is σ̂_k² = (weighted residual sum of squares of group k)/(redundancy of group k). LS-VCE handles arbitrary cofactor structures (white, random walk, flicker) and returns the precision N⁻¹. Identifiability needs redundancy in every group and linearly independent cofactor matrices in residual space, and a misspecified model biases correlated-noise components upward. Robotics has joint state/noise-covariance estimators (Khosoussi & Shames 2025; Wong et al. 2020; Lu et al. 2022), but they estimate one covariance per i.i.d. measurement type; temporally correlated drift has to enter through states (Q1) or dense cofactor matrices.

### Cited Findings
- LS-VCE estimator (as restated by Amiri-Simkooei et al. 2007, Eqs. 3–7): σ̂ = N⁻¹ l with n_kl = ½ tr(Q_y⁻¹ P_A^⊥ Q_k Q_y⁻¹ P_A^⊥ Q_l) and l_k = ½ ê^T Q_y⁻¹ Q_k Q_y⁻¹ ê − ½ tr(Q_k Q_y⁻¹ P_A^⊥ Q_0 Q_y⁻¹ P_A^⊥), where ê = P_A^⊥ y and P_A^⊥ = I − A(A^T Q_y⁻¹ A)⁻¹ A^T Q_y⁻¹. "The inverse of the normal matrix N automatically gives the covariance matrix of the estimated (co)variance components", Q_σ̂ = N⁻¹ (Eq. 7). It is iterated, each cycle's estimates being the next initial guess — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Properties claimed for LS-VCE: "In contrast to MLE which gives biased estimators, LS-VCE provides unbiased and minimum variance estimators. The unbiasedness property is independent of the (unspecified) distribution of the data". It iterates Newton–Raphson-like rather than by downhill simplex, can "incorporate any number of noise components", and supports hypothesis testing (w-test) of single components. The MLE of noise components "can be solved in several ways [see Kubik, 1970; Koch, 1986; Ou, 1989; Yu, 1996; Grodecki, 1999, 2001]" — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Teunissen & Amiri-Simkooei (J. Geodesy 82:65–82, 2008) present LS-VCE as one least-squares framework for the functional and the stochastic model, relate it to MINQUE, BIQUE and REML, note that REML and Bayesian approaches need the complete probability distribution while LS-VCE does not, and derive the estimator for elliptically contoured distributions (normal and Student as special cases) (abstract/snippet level) — [Springer, J Geod 2008](https://link.springer.com/article/10.1007/s00190-007-0157-x); [TU Delft repository](https://repository.tudelft.nl/islandora/object/uuid%3A1012257e-c0c9-4843-929c-72034cc2e42a)
- Results and pitfalls on real GPS series:
  - a combination of white plus flicker noise was generally preferred, and "we hardly observed that the strict white plus random walk was the preferred noise model";
  - with misspecification, flicker and random-walk variances "systematically converge to their final estimates from one side" and are "overestimated (biased upward)", while white noise is biased downward, mainly because of ignored high-frequency (AR(1)) noise;
  - "if the correlated noise in the time series is flicker noise and one tries to estimate the amplitude of the random walk noise, then the result will be biased";
  - "undetected offsets in the time series can mimic random walk noise";
  - a negative estimated variance "is an indication that this noise model is most likely not the preferred model and can be excluded";
  - AR(1) noise must be included "to avoid the overestimation (upward bias) of power law noise".
  — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Coloured noise and rate uncertainty: Williams (J. Geodesy 76:483–494, 2003) gives the general covariance matrix of power-law noise and empirical equations relating rate (velocity) uncertainty to noise amplitudes, sampling interval and series length; coloured noise drastically increases rate uncertainty compared with a white-noise assumption (snippet level) — [Williams 2003](https://link.springer.com/doi/10.1007/s00190-002-0283-4)
- Joint state and noise-covariance estimation in SLAM (Khosoussi & Shames, arXiv 2502.04584, v3 Aug 2025):
  - formulation: measurements z_i = h_i(x) ⊞ ε_i, ε_i ~ N(0, Σ), information P = Σ⁻¹; MAP with Wishart prior minimizes −log det P + ⟨M(x), P⟩ with M(x) = (k·S(x) + V⁻¹)/(k + ν − m − 1) and S(x) = (1/k)Σ r_i r_i^T;
  - closed-form update P* = M(x)⁻¹ (or its diagonal / eigenvalue-clipped variants), applied by block-coordinate descent;
  - well-posedness: if S(x) is singular the unconstrained ML problem "is unbounded below", which happens when k < m, or at points such as the odometry-only PGO estimate where residuals are zero;
  - T measurement types decouple into T separate covariance problems (odometry vs loop closures);
  - experiments: on Manhattan PGO (3,500 poses, 5,598 measurements) the Wishart-prior variants come close to g2o with the true covariance, and the N(0, I) baseline's 2-Wasserstein error is more than 20× theirs;
  - noise is assumed i.i.d. per measurement type, so temporal correlation is not modeled.
  — [Khosoussi & Shames, arXiv 2502.04584](https://arxiv.org/html/2502.04584v3)
- Wong, Yoon, Schoellig & Barfoot (RA-L 5(4), 2020) learn the power-spectral density Q_c of a white-noise-on-acceleration prior and the parameters of an inverse-Wishart prior on measurement covariances by EM inside exactly sparse Gaussian variational inference "using only noisy measurements (i.e., no groundtruth)". They train on a 16 km route and test on a 20 km route of a 36 km lidar-localization dataset, show "comparable trajectory estimation performance between learning parameters with and without groundtruth", and apply the method to pose-graph optimization with many false loop closures — [Wong et al., arXiv 2003.09736](https://arxiv.org/abs/2003.09736)
- Automatic covariance tuning in pose-graph optimization by alternating minimization, re-scaling measurement covariances analytically and component-wise (snippet level) — [Lu et al., arXiv 2203.04424](https://arxiv.org/abs/2203.04424v2)
- Kalman-filter noise identification: the autocovariance least-squares (ALS) method fits theoretical to sample autocovariances of the innovations to estimate process and measurement noise covariances; the estimate exists and is unique if and only if the ALS regression matrix has full column rank (tech-report snippet level) — [Odelson, Rajamani & Rawlings, TWMCC 2003-04 (Automatica 42:303–308, 2006)](https://sites.engineering.ucsb.edu/~jbraw/jbrweb-archives/tech-reports/twmcc-2003-04.pdf). Simpler necessary and sufficient uniqueness conditions are in Rajamani & Rawlings (snippet level) — [TWMCC 2007-02](https://sites.engineering.ucsb.edu/~jbraw/jbrweb-archives/tech-reports/twmcc-2007-02.pdf)
- Random walk plus white noise (local level model): the level is deterministic when the signal-to-noise ratio q = 0; Shephard & Harvey study the ML estimator of q when the true q is zero and find that its properties "depend heavily on the initial conditions" (abstract level) — [Shephard & Harvey 1990, J. Time Series Analysis 11(4):339–347](https://econpapers.repec.org/RePEc:bla:jtsera:v:11:y:1990:i:4:p:339-347)
- Likelihood-based vs risk-based tuning of a smoother: Wahba (Ann. Statist. 13(4):1378–1402, 1985) derives a generalized maximum likelihood (GML) estimate of the smoothing parameter from the partially improper prior behind the smoothing spline and compares it with GCV. GCV did better asymptotically for smooth true functions; under a correct stochastic model GCV's estimate has about twice the asymptotic variance of GML's (Stein 1990) (snippet level) — [Wahba 1985](https://projecteuclid.org/euclid.aos/1176349743)
- Correlated errors break CV-type selectors: with positively correlated errors cross-validation tends to select too small bandwidths (undersmoothing), because the selector interprets the correlation as regression structure; remedies are to model the correlation parametrically or to use modified/partitioned CV (snippet level) — [Opsomer, Wang & Yang 2001, Statistical Science 16(2):134–153](https://projecteuclid.org/euclid.ss/1009213287)
- Photogrammetry: Förstner's lecture notes contain a chapter "Variance Component Estimation with Observational Groups" (snippet level, contents not read) — [Förstner lecture notes](https://www.ipb.uni-bonn.de/html/staff/WolfgangFoerstner/lecturenotes/main-Lecturenotes.pdf). Bonn bundle-adjustment lecture slides note that the F-test on the variance factor often fails in practice because the redundancy is high (snippet level) — [Photogrammetry II slides, BA part 2](https://www.ipb.uni-bonn.de/html/teaching/photo12-2021/2021-pho2-10-BA-part2.pptx.pdf)

### Inferences
- Förstner's group estimator is the fixed point of LS-VCE (derived from the formulas above with Q_0 = 0 and disjoint groups Q_y = blockdiag(σ_k² C_k), σ_k² being the variance factor of group k). Using Q_y⁻¹ P_A^⊥ Q_y = (P_A^⊥)^T, the condition N σ = l reduces at convergence to
  `σ̂_k² = Ω_k / r_k,   Ω_k = ê_k^T C_k^-1 ê_k,   r_k = m_k − tr(A_k N_x^-1 A_k^T W_k),   Σ_k r_k = m − n,`
  where r_k is the group redundancy (sum of the redundancy numbers of group k), W_k = (σ_k² C_k)⁻¹ and N_x = A^T W A. The precision follows from Q_σ̂ = N⁻¹. For weakly coupled groups the relative standard deviation of the variance factor σ̂_k² is at best √(2/r_k): r_k = 200 gives about 10%, r_k = 20 about 32%.
- Pose-graph use: groups = {input-prior factors (jitter)}, {drift-process pseudo-observations (RW intensity q, or Σ_β)}, {gap-1 edges}, {gap-3}, {gap-10}, {loops}. Each iteration is one MAP solve, then Ω_k and r_k. The r_k need the diagonal blocks of the residual (redundancy) matrix, i.e. marginal covariances of the variables touched by each factor (sparse inverse or stochastic trace estimation), then σ_k is updated. Groups with r_k ≈ 0, such as an odometry chain without loops (Khosoussi's zero-residual case), give undefined or exploding estimates.
- Residual-domain LS-VCE, i.e. separating the components before correcting anything. Stack all comparison residuals r = B e − v, with B the edge–node incidence matrix (+1 at j, −1 at i) over all edges and loops. Then
  `E[r] = A β  (constant-rate drift; A_ij ≈ Jacobian · (s_j − s_i)),`
  `Cov(r) = σ_w² B B^T + q B K B^T + Σ_g σ_g² I_g,   K = [min(s_a, s_b)] (anchor d_0 = 0).`
  The entries of B K B^T equal the overlap length of the two edges' path intervals. The entries of B B^T are nonzero only for edges sharing a node (−1 for head-to-tail neighbours, +1 for edges sharing their start or end node). Edge noise is diagonal. So:
  - jitter is identified by the covariance of residuals of edges that share a frame;
  - RW drift by the covariance of residuals of edges whose intervals overlap without sharing frames (gap-3 and gap-10 edges over gap-1 chains, nested loops);
  - edge noise by the diagonal excess, or equivalently by cycle misclosures, in which e cancels exactly.

  With only a gap-1 chain, q and σ_1² both appear only in γ0 and are not separable; overlapping multi-gap edges and loops make the three cofactor matrices linearly independent. The BLUP of each component is then the usual collocation formula, e.g. d̂ = q K B^T Cov(r)⁻¹ (r − Aβ̂). This is the dense equivalent of the factor-graph formulation in Q1, practical for a few thousand frames per axis.
- Model selection (none / RW / CR / RW+CR / GM) can use likelihood-ratio or w-tests within LS-VCE. A negative or insignificant component is dropped (Amiri-Simkooei). Two cautions apply. First, with thousands of edges and loops, global tests become extremely sensitive (the "high redundancy" remark), so decisions should use an effect-size threshold (e.g. predicted RMS drift over the sequence) and not only significance. Second, by the Shephard–Harvey result, a small true q is often estimated as 0, and the estimate is sensitive to how the initial condition (d_0, gauge) is handled.
- Misspecification transfers directly. If the real drift is bounded/GM, or the edge noise is correlated between edges sharing a frame, a white+RW model will overestimate q, by analogy with the flicker vs. random-walk bias and the AR(1) caveat. Including a short-memory (AR(1)/GM) term on edges, or a per-frame edge-noise term, is the analogue of Amiri-Simkooei's fix.
- SURE vs REML for the jitter prior strength: SURE, like GCV, is a risk estimate that assumes white noise of known variance. By the Opsomer et al. result, positively correlated input error (drift) makes such selectors undersmooth, i.e. follow the input's low-frequency drift. REML/LS-VCE with an explicit RW component chooses the jitter-to-edge ratio and the drift intensity jointly from the same likelihood.

### Gaps
- Full text of Teunissen & Amiri-Simkooei 2008 was not accessible (Springer authentication redirect); the formulas above are the version restated in Amiri-Simkooei et al. 2007. Koch's textbook, Förstner (1979) and Förstner & Wrobel (2016), Helmert-type VCE derivations and Kubik (1970) were not accessed.
- I found no paper that applies VCE to a pose graph in order to separate per-frame prior noise from a random-walk drift component; the robotics papers found estimate covariances per measurement type only.
- Mehra (1970) identifiability bounds for Q/R estimation were not verified; only the ALS uniqueness condition (snippet) is cited.
- The probability that the ML estimate of q is exactly zero (Shephard & Harvey) was not obtained; only the abstract was read.

## 4. Continuous-time and Gaussian-process motion priors (STEAM, Anderson & Barfoot, WNOA/WNOJ, splines, Furgale et al.): how they separate smooth motion from measurement noise, and how drift relates to them

### Takeaway
GP / continuous-time priors model the true motion as a smooth random process: white noise on acceleration (WNOA) gives cubic-spline-like smoothing, and jerk-based priors are smoother still. They separate motion from white measurement noise by frequency content, with the ratio of Q_C to the measurement covariance setting the crossover. They do not by themselves separate drift from motion, because drift is also smooth. The transferable idea is to put the GP prior on the error: jitter = white kernel, random-walk drift = Wiener kernel, wandering drift rate = integrated Wiener kernel (the WNOA block), constant rate = linear kernel. The correction is then GP regression with a sum of kernels, and the hyperparameters are learned by marginal likelihood or EM.

### Cited Findings
- STEAM / GP regression: the trajectory is a one-dimensional GP defined by a linear time-varying SDE ẋ = A(t)x + v(t) + F(t)w(t), w(t) ~ GP(0, Q_C δ(t − t′)) with power-spectral density Q_C. The inverse kernel matrix is exactly sparse (block-tridiagonal). For the constant-velocity (WNOA) prior p̈ = w, Q_i = [[⅓Δt_i³ Q_C, ½Δt_i² Q_C], [½Δt_i² Q_C, Δt_i Q_C]] (Eq. 31). Many common covariance functions (Matérn class, squared exponential) can be exactly or approximately represented as linear SDEs — [Barfoot, Tong & Särkkä, RSS 2014](https://www.roboticsproceedings.org/rss10/p01.pdf)
- Hyperparameters (same paper): Q_C "affect the smoothness and length scale of the class of functions we are considering as motion priors". The standard approach is "a training dataset (with groundtruth), and perform optimization using the log marginal likelihood (log-evidence)", which is cheap because of the sparsity. Alternatively the parameters can be computed directly from training data; they fitted Gaussians to state accelerations to get a diagonal Q_C — [Barfoot et al. 2014](https://www.roboticsproceedings.org/rss10/p01.pdf)
- Extension to nonlinear continuous-time estimation as exactly sparse GP regression (Anderson, Barfoot, Tong & Särkkä) (snippet level) — [arXiv 1412.0630](https://arxiv.org/pdf/1412.0630)
- Temporal basis functions: Furgale, Tong, Barfoot & Sibley (IJRR 34(14):1688–1710, 2015; ICRA 2012 precursor) move the full MAP problem into continuous time and use basis-function (spline) coefficients as the estimated state (snippet level) — [Furgale et al. ICRA 2012](https://furgalep.github.io/bib/furgale_icra12.pdf); [IJRR 2015 record](https://api.crossref.org/works/10.1177%2F0278364915585860)
- Learning Q_c without groundtruth by EM (E-step = ESGVI state inference, M-step = closed-form or gradient update of Q_c and inverse-Wishart parameters) — [Wong et al. 2020](https://arxiv.org/abs/2003.09736)
- Smoothing splines as Bayesian estimates under a partially improper (integrated Wiener) prior, with GML vs GCV for the smoothing parameter — [Wahba 1985](https://projecteuclid.org/euclid.aos/1176349743)

### Inferences
- How a motion prior separates motion from noise: under WNOA the posterior is a smoothing-spline-type filter whose effective cutoff is set by Q_C relative to the measurement covariance. Error components above the cutoff (jitter) are removed and those below (true motion and drift) are kept. Drift lives below the cutoff with the motion, so a motion prior cannot remove it; only measurements that see low frequencies (loops, absolute references) can.
- Drift as a GP on the error (sum-of-kernels view of the input error e(s)):
  - jitter: k_w(s, s′) = σ_w² δ(s − s′);
  - RW drift: k_q = q·min(s, s′), the Wiener process, = Forster's bias random walk with s for t;
  - wandering drift rate: the integrated Wiener kernel, whose discrete form is exactly the WNOA Q_i above with Δt → ℓ;
  - constant rate with Gaussian prior on b: k_b = σ_b² s s′;
  - bounded drift: k_GM = σ_d² exp(−|s − s′|/L_c), Matérn-½, also a linear SDE and therefore sparse in the STEAM sense.

  The correction is then GP regression of the comparison residuals (Q3, residual-domain form), and each component's posterior mean is K_k B^T Cov(r)⁻¹ r. The hyperparameters (σ_w², q, σ_b², σ_d², L_c, σ_g²) are learned by type-II ML (= REML/LS-VCE in the Gaussian case) or EM as in Wong et al.
- Spectral crossover between jitter and RW drift: discrete RW has spectrum ≈ q/ω² at low ω, jitter has a flat σ_w². They are equal at ω* = √q/σ_w, i.e. length scale L* = 2π σ_w/√q. Example (hypothetical numbers): σ_w = 1 cm and RW reaching 2 cm RMS after 100 frames (q = 4·10⁻⁶ m²/frame) give ω* ≈ 0.2 rad/frame and L* ≈ 31 frames. Below L* the error is mostly drift, above it mostly jitter. A sequence must be many L* long, and loops must span many L*, for the two to be separated with useful precision.
- Why leftover jitter can look like drift: jitter low-passed by a jitter-only smoother is a stationary, bounded, smooth process (GM-like, variogram with a sill). RW drift has a variogram that keeps growing. On a record only a few correlation lengths long, the two variograms are statistically hard to tell apart, which is the same RW-vs-flicker-vs-GM confusion reported in geodesy (Q3).
- Splines (Furgale) vs GP (Barfoot) for drift: a low-order spline drift with few knots is a functional (deterministic) model like Ackermann's per-segment drift. A GP/RW drift is a stochastic model. The "duality" in Amiri-Simkooei et al. implies both can fit the same data, and their parameters trade off. If both are used (trend + RW), the trend should be restricted (e.g. one constant rate) to keep it identifiable against the RW.

### Gaps
- I did not verify the WNOJ prior paper (Tang, Yoon & Barfoot) or the SE(3) "Full STEAM ahead" paper (Anderson & Barfoot 2015) beyond the arXiv 1412.0630 snippet, nor how Kalibr/Furgale handle IMU biases as splines with random-walk regularization.
- I found no robotics paper that places a GP prior on the error of a given input trajectory, as opposed to on the motion.

## 5. Observability and identifiability: when can drift and per-frame noise be jointly estimated from relative measurements plus loop closures without an absolute reference; what stays unobservable; role of independent references (IMU, GNSS, wheel odometry)

### Takeaway
Relative measurements observe only differences of the error. A global rigid transform is gauge (6-DoF for RGB-D, 4-DoF for visual-inertial), low-frequency error is observable only through long-baseline relations (loops), and errors common to all visual measurements (e.g. a scale factor) are unobservable from loops. With an input prior whose error is white + RW:
- jitter is identifiable from short-range redundancy (node-shared covariance);
- RW drift is identifiable from overlapping long edges and loops;
- edge noise is identifiable from cycle misclosures;
- RW vs bounded drift vs constant rate needs a record many correlation lengths long;
- a per-frame error that is consistent across all visual edges of a frame cannot be told apart from input jitter.

Independent sensors break these symmetries: GNSS fixes low-frequency position, IMU gravity fixes roll/pitch, and wheel odometry adds a relative sensor with different systematic errors.

### Cited Findings
- Gauge freedom: visual-inertial state estimation "is possible up to a four degrees-of-freedom (DoF) transformation", and the three ways of handling it (fixing the unobservable states, a prior on them, or free gauge) gave similar accuracy and time, with free gauge slightly faster (snippet level) — [Zhang, Gallego & Scaramuzza, RA-L 3(3):2710–2717, 2018](https://www.research-collection.ethz.ch/handle/20.500.11850/334931)
- Noise covariance is not estimable without redundancy: the ML covariance problem is unbounded if the residual scatter matrix S(x) is singular, e.g. when there are fewer measurements than the dimension, or at the odometry-only PGO estimate, where residuals are zero; the paper adds eigenvalue floors or a Wishart prior to prevent collapse — [Khosoussi & Shames, arXiv 2502.04584](https://arxiv.org/html/2502.04584v3)
- Drift parameters need cross-connections: with per-strip drift parameters, extra control is needed (two vertical control chains, or cross-strips) "in order to prevent numerical singularities or near-singularities in the combined adjustment"; "That cross-strip version is highly recommended as the standard case for GPS aerial triangulation"; "Cross-strips may not be needed, if there are no serious signal interruptions". The GPS camera stations "act essentially as if the camera air stations were 'ground' control points", and ground control is then needed "only for providing the datum reference" — [ISPRS Congress 1992 B3 p. 705](https://goobi.tib.eu/viewer/fulltext/1667397796/705). In the OEEPE practice, "some additional GPS controlled cross-strips had to be flown" to avoid singularities, and drift parameters were usually applied per strip (snippet level) — [Ackermann, OEEPE workshop 1996](https://ifpwww.ifp.uni-stuttgart.de/publications/1996/wien96_oeepe.pdf). A later thesis summarizes the requirement as at least four ground control points plus cross-strips at the beginnings and ends of the strips, citing Gruen et al. (1993) and Ackermann et al. (1993) (secondary, snippet level) — [Corumluoglu 1998, Newcastle thesis](https://theses.ncl.ac.uk/jspui/bitstream/10443/200/1/corumluoglu98.pdf)
- Separating per-source noise from pairwise differences needs at least three independent sources and fails with correlated sources, disparate magnitudes or too little data, mostly at long averaging times — [NIST SP 1065 §10.14](https://tf.nist.gov/general/pdf/2220.pdf)
- Uniqueness of process/measurement noise covariances from innovations requires a full-column-rank ALS matrix (snippet level) — [Odelson et al.](https://sites.engineering.ucsb.edu/~jbraw/jbrweb-archives/tech-reports/twmcc-2003-04.pdf)
- Random walk vs other low-frequency noise: if the correlated noise is actually flicker noise, the estimated random-walk amplitude is biased; undetected offsets mimic random walk — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Independent sensors as the source of observability for slowly varying errors: IMU biases are random-walk states estimated jointly with poses because the IMU and camera measurements constrain them together — [Forster et al. 2017](https://arxiv.org/abs/1512.02363). Odometry calibration (systematic) parameters are estimated jointly with poses and landmarks in graph SLAM, using the exteroceptive constraints (snippet level) — [Kümmerle et al. 2012](https://iris.uniroma1.it/retrieve/e383531e-b844-15e8-e053-a505fe0a3de9/Kuemmerle_Postprint_Simultaneous_2012.pdf)

### Inferences
What each component needs (relative edges at gaps 1/3/10, loops, input prior, no IMU/GNSS):

| quantity | what identifies it | needs |
|---|---|---|
| global rigid transform | nothing (gauge) | anchor: the input frame defines it (D_0 = I); a drift already present at frame 0 is indistinguishable from correct input |
| input jitter σ_w² | covariance between residuals of edges sharing a frame (γ1 = −σ_w² for gap-1) | input prior plus at least a gap-1 chain; no loops needed |
| edge noise σ_g² per gap | diagonal excess or cycle misclosures (input error cancels) | cycles: multi-gap edges or loops |
| RW drift intensity q | covariance of residuals of overlapping edges and loops vs overlap length (variogram slope) | overlapping multi-gap edges for short scales, loops for long scales |
| constant drift rate b | mean of residuals ∝ Δs (variogram curvature) | loops or long chains; detectable only if b·S ≫ √(q·S) |
| RW vs bounded (GM) drift | variogram keeps growing vs saturates | record and loop spans ≫ correlation length |

Frequency-domain view of observability: an edge at gap Δ sees an error component of frequency ω through |1 − e^{−iωΔ}|² = 4 sin²(ωΔ/2). This tends to 0 as ω → 0, and is blind at ω = 2πk/Δ (mixed gaps 1/3/10 fill each other's zeros). Short-gap edges therefore carry almost no information about low-frequency error. Without loops, low-frequency input drift can be checked only against the relative edges' own accumulated error (VO random walk ∝ σ_g²·S/Δ), and drift below that level is unobservable. Loops at span L add information down to wavelengths ~L.

Unobservable or confounded even with loops (inferences, to be checked against data):
- A per-frame error that enters all visual edges of a frame consistently cancels in all edge-only cycles, exactly like a node error. In the comparison residuals it has the same B Bᵀ structure as input jitter. Input jitter and such a "visual-side jitter" are therefore not separable from relative data. Possible physical sources in RGB-D: an RGB–depth time offset in a frame, a frame's depth bias, motion blur.
- A systematic error common to all visual measurements, e.g. a global depth scale error, scales edges and loops alike, so loops stay consistent. Against a metric input it produces residuals ∝ displacement, which a constant-rate drift model will absorb. Drift-rate estimates are therefore only as good as the visual measurements' systematic calibration.
- Drift within loop-free stretches is constrained only by the stretch endpoints (like strips without cross-strips). Per-segment drift parameters need loops at segment beginnings and ends (the Ackermann rule).
- With very many loops the likelihood is very sharp, so model error (correlated edge noise, outlier loops) can be mistaken for drift. Robust loop handling and an AR/GM term on edges reduce this (Q3).

Role of independent references: they supply low-frequency information that is independent of the visual measurement errors. GNSS gives absolute position, so drift is directly observable and the input jitter vs. GNSS noise can be separated via the three-cornered-hat logic. An IMU gives gravity, which makes roll/pitch drift observable (VI gauge reduces to 4-DoF) and a short-term motion model independent of vision. Wheel odometry gives a second relative sensor whose systematic errors differ from vision's, which allows calibration of one against the other (Kümmerle). With RGB-D only, the input prior plus the loops are the only low-frequency information, and the identifiability table above is the limit.

### Gaps
- I did not find a formal observability analysis for "prior trajectory with white + RW error + relative visual measurements + loops"; the table above is derived, not cited.
- I did not verify the classic SLAM observability papers (e.g. Huang et al. on EKF-SLAM unobservable directions, Hesch et al. on VINS 4-DoF) beyond the Zhang/Gallego/Scaramuzza snippet.
- I did not search for RGB-D–specific systematic errors (depth scale, RGB–depth synchronization) or their effect on loop consistency; the related inferences are unverified.

## 6. Literature on correcting a given prior trajectory that contains both white noise and drift, using relative visual measurements, by jointly estimating both error components

### Takeaway
The closest established literature is GPS-supported aerial triangulation. There, GNSS camera positions are a prior trajectory with white noise plus strip-wise shift/drift, corrected jointly in the bundle adjustment from image tie points, with the drift made estimable by cross-strips and ground control. Robotics offers the building blocks: joint estimation of bias/calibration states with the trajectory (IMU bias random walk, odometry calibration in SLAM, GNSS bias states) and joint learning of noise parameters (Wong et al. 2020; Khosoussi & Shames 2025). I found no paper that corrects an RGB-D input trajectory containing both jitter and drift by jointly estimating both components from relative poses and loops, so that formulation has to be assembled from these pieces.

### Cited Findings
- GPS-supported aerial triangulation: GPS camera positions are weighted observations; linear drift parameters per block, per strip or per trajectory subdivision are unknowns of the same adjustment; cross-strips (or extra control) prevent singularities and are "highly recommended as the standard case"; there is "very little propagation of errors in a block" — [ISPRS Congress 1992 B3 p. 705](https://goobi.tib.eu/viewer/fulltext/1667397796/705); further description that drift parameters "can also correct datum transformation and cycle-slip effects" (snippet level) — [ISPRS Congress XXIX part 3, p. 691](https://isprs.org/proceedings/XXIX/congress/part3/691_XXIX-part3.pdf); OEEPE practice with cross-strips and per-strip drift (snippet level) — [Ackermann 1996](https://ifpwww.ifp.uni-stuttgart.de/publications/1996/wien96_oeepe.pdf)
- Joint calibration of systematic errors with the trajectory in graph SLAM — [Kümmerle et al. 2012](https://iris.uniroma1.it/retrieve/e383531e-b844-15e8-e053-a505fe0a3de9/Kuemmerle_Postprint_Simultaneous_2012.pdf)
- Bias random-walk states jointly estimated with poses in VIO — [Forster et al. 2017](https://arxiv.org/abs/1512.02363)
- Noise-parameter learning jointly with the trajectory, without groundtruth, including pose graphs — [Wong et al. 2020](https://arxiv.org/abs/2003.09736); per-measurement-type covariance estimation jointly with PGO — [Khosoussi & Shames 2025](https://arxiv.org/html/2502.04584v3)
- Single-series separation of white noise, flicker noise and random walk (with periodic signals and AR(1) as extra components) by LS-VCE — [Amiri-Simkooei et al. 2007](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- Characterization of VO drift as white + Gauss–Markov via Allan variance (snippet level) — [Jiang et al. 2011](https://unpaywall.org/10.1007%2F978-3-642-22819-3_22); [Chiarlo 2021](https://www.politesi.polimi.it/handle/10589/175832)

### Inferences
Analogy map from GPS aerial triangulation to the RGB-D case:

| aerial triangulation | trajectory correction |
|---|---|
| GPS camera positions | input poses |
| GPS white noise | jitter |
| per-strip shift + linear drift | drift model (piecewise linear in s, i.e. per-segment β_k) |
| image tie points / bundle adjustment | RGB-D relative edges at gaps 1/3/10 |
| cross-strips at strip ends | loops spanning segment ends |
| ground control points | none (gauge from input) |

Lessons from that practice:
- Drift parameters per segment are only well conditioned if loops connect segment ends.
- Without such loops they become near-singular, which shows up as huge posterior variance of β_k, a useful automatic check.
- A functional drift (few parameters) is cheap and robust but cannot follow a wandering drift. A random-walk state chain follows it but needs the VCE machinery (Q3) to set q.

Candidate formulations, in increasing complexity, all single-batch:
1. Pose graph with the input prior and one global constant-rate drift β (6 parameters), with Σ_w and β estimated jointly.
2. The same with per-segment β_k (Ackermann option 3).
3. The full state-space model with D_i random walk (and optionally β_i), with σ_w², q, σ_g² by REML/LS-VCE or EM.
4. The residual-domain LS-VCE / GP-collocation version (Q3) as a cheap pre-analysis that tells which components are present before any pose correction.

Model choice should use likelihood/w-tests plus an effect-size threshold, and should report the posterior variance of the drift parameters as an identifiability diagnostic.

### Gaps
- No paper found for the exact problem (RGB-D input trajectory with jitter + drift, joint estimation from relative poses and loops).
- I did not search the "integrated sensor orientation" (GNSS/IMU exterior orientation with systematic-error parameters in bundle adjustment, e.g. the OEEPE ISO test), the "ground-truth trajectory refinement" literature (refining mocap/GNSS-INS reference trajectories with SLAM), or the INS "random-walk plus white noise" smoothing literature (Rauch–Tung–Striebel smoothers with colored-noise state augmentation); these are the most likely places for closer precedents.
- The ISPRS 1992 page excerpt does not show the author line; the attribution to Ackermann rests on the search index and the matching ISPRS proceedings page number.
