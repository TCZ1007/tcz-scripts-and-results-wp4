# Choosing between or blending error-component hypotheses (none / jitter / drift / both): multiple-model estimation, model selection, structured cross-validation, change detection, two-stage bias and noise-component estimation

*Scope: these notes cover general methods literature, not the project itself. "Fetched" means the full text was read in this session. "Abstract-level" means the claim comes from abstracts, catalogue records or search-result summaries, not from the full text. Notation used in the inferences: H0 = no error, HJ = jitter only, HD = drift only, HJD = both. σ_j² = jitter variance, σ_d² = drift (random-walk) variance per unit path length.*

## Q1. Multiple-model approaches (IMM, MMAE, GPB): how hypotheses run in parallel and are weighted or chosen, uses in odometry/SLAM/navigation, and batch (smoothing / pose-graph) analogues

### Takeaway
Multiple-model estimators run one filter or smoother per hypothesis. They weight the hypotheses by the Gaussian *predictive* likelihood of each model's innovations, and that likelihood contains a covariance-determinant term, so they do **not** simply favour the most flexible model the way "smallest post-fit residual" does. Batch analogues exist: the IMM fixed-interval smoother, EM over mode sequences with a bank of Kalman smoothers, discrete–continuous factor graphs (DC-SAM), and per-edge hypotheses (switchable constraints, max-mixtures). The key pitfall is that when *no* model in the bank describes the data, the posterior converges to the model closest in an information (KL-type) sense, with probability → 1. An unmodelled systematic residual therefore produces a confident wrong choice, and more data makes the choice more confident, not more correct.

### Cited Findings
- **GPB(N)** approximates the exponentially growing Gaussian mixture by collapsing mode histories older than N steps into a single Gaussian. It needs r^N parallel Kalman filters per step (r = number of models). GPB(1) runs r filters and collapses the r-term mixture. GPB(2) carries r² and is "generally accepted" to be near-optimal "at least in good SNR conditions". Source (fetched): [Pulford 2015, *A Survey of Manoeuvring Target Tracking Methods*, §4.4](https://arxiv.org/pdf/1503.07828)
- **IMM** runs only r filters, each started from a "mixed initial condition" (a probability-weighted combination of the mode-conditioned estimates). This "reduces the amount of processing almost to that of the GPB(1) approach while obtaining performance near that of the GPB(2) approach". [Pulford §4.4](https://arxiv.org/pdf/1503.07828)
- **IMM weighting formulas:**
  - Mode probability update: μ_j(k) = c⁻¹ Λ_j(k) Σ_i p_ij μ_i(k−1).
  - Mode likelihood: Λ_j(k) = p(y(k) | M_j(k), Y^{k−1}) = N{y(k); ŷ_j(k|k−1), S_j(k)}, with S_j = H P_j(k|k−1) Hᵀ + R and P_j(k|k−1) = F P_j0 Fᵀ + Q.
  - IMM "does not require an explicit manoeuvre detector since a range of possible manoeuvres are built into the model and these are selected by a probabilistic weighting".
  - Source: [Pulford §4.4](https://arxiv.org/pdf/1503.07828)
- **Model-set design is critical:**
  - IMM performance "may depend strongly on the choice of transition probabilities", and "careful selection of the different manoeuvre models is required".
  - Variable-structure MM (Li & Bar-Shalom) "avoids over-parametrising the dynamics (which can be as bad as having too few models)".
  - Source: [Pulford §4.4](https://arxiv.org/pdf/1503.07828)
- **When the true model is not in the bank (MMAE):**
  - Baram's MIT thesis (supervised by Sandell): identification procedures converge to the true model if it is in the set. Otherwise "the estimates converge to a model in the set, closest to the actual system in the information metric sense". Source (abstract-level): [Baram, DTIC ADA037972](https://apps.dtic.mil/sti/pdfs/ADA037972.pdf)
  - Hassani, Aguiar, Pascoal & Athans report that the posterior probability of the model closest to the true plant converges to one, and they give error bounds when the plant parameter lies outside the finite set. Source (abstract-level): [FEUP MMAE paper, IFAC 2008](https://paginas.fe.up.pt/%7Eapra/publications/IFAC2008_MMAE.pdf); [ECC 2013](https://paginas.fe.up.pt/%7Eapra/publications/ecc2013MMAE.pdf)
- **Batch analogue 1, the IMM fixed-interval smoother** (Helmick, Blair & Hoffman 1995, IEEE Trans. Inf. Theory 41(6):1845–1855):
  - It runs a forward and a backward multiple-model filter, with the backward filter built on the IMM concept, and fuses them. Source: [catalogue record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_crossref_primary_10_1109_18_476310)
  - It forms r² fused initial estimates, which are mixed into the priors of mode-matched smoothers. It is "a batch algorithm with high complexity", useful for "generating benchmark tracks".
  - In simulation it performed similarly to a single-model smoother but "seemed to produce larger spikes at the manoeuvre onset times".
  - Source for the last two points: [Pulford §4.6](https://arxiv.org/pdf/1503.07828)
- A 2021 "enhanced" smoother for Markovian switching systems claims to accurately approximate the Bayesian optimal smoother, improving on the forward/backward IMM approach. Source (abstract-level): [Li, Liu, Yang, Mihaylova, Deng, FUSION 2021](https://eprints.whiterose.ac.uk/177589/1/Fusion%202021-Enhanced%20Fixed-Interval%20Smoothing.pdf)
- **Batch analogue 2, EM over discrete mode sequences.**
  - The E-step computes "state estimates from a bank of Kalman smoothers tuned to the possible manoeuvre sequences". The M-step uses forward dynamic programming.
  - The batch EM version had better transient error than the recursive version.
  - Source: [Pulford §4.7](https://arxiv.org/pdf/1503.07828)
- **Batch analogue 3, hybrid factor graphs (DC-SAM).**
  - DC-SAM does MAP inference in discrete–continuous factor graphs by splitting the problem into discrete and continuous parts that are easier to solve. It also approximates the uncertainty of both the discrete and the continuous variables.
  - It is demonstrated on robust pose-graph optimisation and is implemented on GTSAM.
  - Sources: [Doherty, Lu, Singh, Leonard, RA-L 2022, arXiv 2204.11936](https://arxiv.org/abs/2204.11936v3); [code/README](https://marinerobotics.mit.edu/dcsam/md__r_e_a_d_m_e.html)
- **Per-edge hypotheses in pose graphs:**
  - Switchable constraints attach a switch variable to each loop closure, so that "the topology of the factor graph should be partially variable and subject to the optimization". [Sünderhauf, switchable constraints page](https://nikosuenderhauf.github.io/projects/switchableConstraints)
  - Max-mixtures model each edge as a Gaussian mixture combined by a max operator. [Olson & Agarwal, IJRR 2013](https://april.eecs.umich.edu/media/pdfs/olson2013ijrr.pdf)
  - The max-mixture objective has many local minima; Wang & Olson add SGD bootstrapping for Gauss–Newton. Source (abstract-level): [Wang & Olson, ICRA 2014](https://april.eecs.umich.edu/media/pdfs/wang2014icra.pdf)
  - Head-to-head comparisons of these back ends: [Sünderhauf & Protzel, ICRA 2013](https://nikosuenderhauf.github.io/assets/papers/ICRA13-comparisonRobustSLAM.pdf); [Latif, Cadena & Neira](https://www.academia.edu/103226913/Robust_graph_SLAM_back_ends_A_comparative_analysis)
- **Uses in robot odometry and navigation:**
  - IMM with two EKFs (no-slip and slip dynamics) plus an SVM-learned slip model detects and compensates wheel slip, and improved positioning over the conventional approach (Lee et al., IROS 2008, and a 2013 chapter). Source (abstract-level): [chapter record](https://www.springerprofessional.de/slip-compensation-of-mobile-robots-using-svm-and-imm/4081390)
  - An IMM bank of parallel EKFs over predefined "skidding modes" arising from different terrains or loss of traction. Source (abstract-level): [Salvi et al. 2024, arXiv 2409.20554](https://arxiv.org/html/2409.20554v1)
  - A single-model alternative inflates the wheel-odometry covariance step-wise whenever the Mahalanobis distance between the odometry measurement and the state estimate crosses fixed thresholds. Source (abstract-level): [UGV localisation, arXiv 2309.02569](https://arxiv.org/pdf/2309.02569)
- **Bayesian model averaging:**
  - "One ought to weight predictions from alternative explanations according to their posterior probabilities."
  - With large datasets one optimum is often "orders of magnitude more probable" than the others.
  - Source (fetched): [Rasmussen & Williams 2006, GPML ch. 5, §5.4.1](https://gaussianprocess.org/gpml/chapters/RW5.pdf)

### Inferences
- **The weighting already penalises flexibility.** The Gaussian mode likelihood is Λ_j = (2π)^{−m/2} |S_j|^{−1/2} exp(−½ ν_jᵀ S_j⁻¹ ν_j). Its −½ log|S_j| term is a built-in complexity penalty. A hypothesis with extra process noise (drift) has a larger S_j and must "pay" for it unless its innovations are correspondingly larger. This is the recursive form of the marginal-likelihood Occam factor (Q2). Multiple-model estimators therefore compare *predictive* likelihoods, not post-fit residuals. A "keep the hypothesis with the smallest error" rule is not what IMM or MMAE do.
- **A batch, static MMAE for the four hypotheses** (H0, HJ, HD, HJD) in a linearised pose graph works as follows:
  - Fit each hypothesis on the **raw** input and measurements.
  - Score it by log p(z|H) = −½ rᵀ S_H⁻¹ r − ½ log|S_H| − (m/2) log 2π, with S_H = J P_H Jᵀ + R, where P_H is the prior covariance of the hypothesised error components.
  - This is R&W's eq. (5.8) with K_f = J P_H Jᵀ. The log-determinant comes from one sparse Cholesky factorisation per hypothesis.
  - Posterior weights are proportional to prior × evidence. They can be used for averaging (BMA) instead of a hard choice.
- **The four hypotheses are nested.** HJD with σ_d² → 0 is HJ, and so on. A continuous equivalent of the four-model bank is one joint model with two variance components (σ_j², σ_d²), whose estimate lands either in the interior or on a boundary of the (σ_j², σ_d²) quadrant (Q5, Q6).
- **Baram's result predicts the observed failure.** Suppose the jitter-corrected trajectory carries a smooth systematic residual that no hypothesis models: it is neither in the input nor white. Then MMAE-style weights converge to whichever hypothesis is KL-closest to that residual, which is the drift hypothesis, and they do so with increasing confidence as loops accumulate. Adding loops makes the wrong choice more confident; it does not fix it.
- **Switching (IMM/GPB) is only needed if the error regime changes along the trajectory**, for example drift starting partway through. For a per-sequence global hypothesis, a static bank or a joint variance-component model is the better structure. IMM transition probabilities would be an extra, data-sensitive tuning knob (Pulford §4.4).

### Gaps
- No primary source was found that uses IMM or MMAE to separate per-frame jitter from accumulated drift in a pose graph. None was found for IMM-based *degeneracy* detection in LiDAR or visual SLAM either.
- Full texts of Helmick et al. 1995, Blom & Bar-Shalom 1988, Magill 1965, Bar-Shalom/Li/Kirubarajan 2001 and Gustafsson 2000 were not retrieved. The descriptions above rely on Pulford's survey and on catalogue or abstract pages.
- No source was retrieved on MMAE "lock-out" (mode probabilities collapsing to zero) or on the probability lower bounds commonly used against it.

## Q2. Model selection for nested estimation models (AIC, BIC, MDL, Bayes factors / marginal likelihood, GLRT, χ² tests on residuals, NIS/NEES): how they penalise parameters and how they break down with correlated or systematically biased residuals

### Takeaway
All likelihood-based criteria penalise flexibility: AIC by 2k, BIC by k ln n, MDL by a code-length term, the marginal likelihood by its log-det/Occam factor, and LR tests by χ² thresholds. All of them assume a correct residual model, meaning independent, correctly scaled noise and a true model inside the candidate set. Two kinds of residual violate that assumption in different ways:
- **Correlated residuals** reduce the effective sample size, so the penalties become too weak. Partial fixes are inflating by c-hat (QAIC) or modelling the correlation.
- **Systematic, reproducible residuals** make the larger model genuinely fit better, so every criterion, the marginal likelihood included, will select it. That is an identifiability (separability) problem that no penalty can fix.

Two further points:
- AIC-type criteria tend to false-alarm when the truth is the simpler (degenerate) model, while MDL/BIC-type criteria tend to miss weak real structure.
- Testing whether a variance component is zero is a boundary problem, with a non-standard null distribution and a point mass of the ML estimate at zero.

### Cited Findings
- **Fit improves monotonically with flexibility.** R&W decompose log p(y|X,θ) = −½ yᵀK_y⁻¹y − ½ log|K_y| − (n/2) log 2π into a data-fit term, a complexity penalty (½ log|K_y|) and a normalisation constant. "The data-fit decreases monotonically with the length-scale, since the model becomes less and less flexible", while the complexity penalty moves the opposite way. Source (fetched): [R&W §5.4.1, eq. 5.8](https://gaussianprocess.org/gpml/chapters/RW5.pdf)
- **Occam's razor in the marginal likelihood.** "It is a property of the marginal likelihood that it automatically incorporates a trade-off between model fit and model complexity." Also: "Even if the priors are 'flat' over complexity, the marginal likelihood will still tend to favour the least complex model able to explain the data." [R&W §5.2](https://gaussianprocess.org/gpml/chapters/RW5.pdf)
- **Competing interpretations of the same data:**
  - "Every local maximum corresponds to a particular interpretation of the data… One optimum corresponds to a relatively complicated model with low noise, whereas the other corresponds to a much simpler model with more noise."
  - With 7 data points it was "not possible for the model to confidently reject either".
  - Source: [R&W §5.4.1](https://gaussianprocess.org/gpml/chapters/RW5.pdf)
- **Behaviour under misspecification.** The marginal likelihood gives "the probability of the observations given the assumptions of the model", whereas LOO-CV estimates predictive probability "whether or not the assumptions of the model may be fulfilled". Wahba therefore argued that CV "should be more robust against model mis-specification". [R&W §5.4.2](https://gaussianprocess.org/gpml/chapters/RW5.pdf)
- **Computer-vision analogue (degeneracy detection = choosing a nested special case).** Source (fetched): [Kanatani 2004, IEEE TPAMI 26(10), §§6–9](https://iim.cs.tut.ac.jp/member/kanatani/papers/pamodel2.pdf)
  - Kanatani's criteria are G-AIC = Ĵ + 2(Nd + p)ε² and G-MDL = Ĵ − (Nd + p)ε² log ε². Here Ĵ is the residual, N the number of points, d the model-manifold dimension, p the number of parameters and ε the noise level.
  - In experiments, G-AIC "produces a sharp peak" but "judges a line to be an ellipse with some probability". It false-alarms in favour of the more general model.
  - G-MDL "judges a line to be a line almost 100%, but it judges an ellipse to be a line over a wide range". It misses real structure.
  - The noise level can be estimated from the residual of the general model, which "is still valid even if degeneracy occurs".
- **Overdispersion / lack of independence in AIC (QAIC):**
  - c-hat is Pearson χ² (or deviance) divided by the residual df of the *global* model. It is used as a variance-inflation factor, and the same c-hat is applied to the whole candidate set.
  - QAIC counts c-hat as one extra parameter (K+1). Larger c-hat favours fewer parameters.
  - c-hat ≫ 1 (above about 4) "probably indicate[s] lack-of-fit". The documentation recommends checking ranking stability over a range of c-hat values.
  - Sources: [AICcmodavg `c_hat` documentation](https://search.r-project.org/CRAN/refmans/AICcmodavg/html/c_hat.html); [MuMIn `QAIC` documentation](https://search.r-project.org/CRAN/refmans/MuMIn/html/QAIC.html)
- **LR test with a variance component on the boundary.** For a single variance component tested at zero, the asymptotic null distribution of the LR statistic is 0.5·δ₀ + 0.5·χ²₁ (Self & Liang 1987, JASA 82:605–610). Later work reports a misidentified alternative cone in some Self–Liang cases, and finds the mixture approximation poor in some random-effects simulations. Sources (abstract-level): [Self & Liang 1987 PDF](https://www.stat.cmu.edu/~brian/nynke/726-2007/F%20-%20Neuron%20Firing%20Features%20-%20Sommer/self-liang-87.pdf); [arXiv 2509.00223](https://arxiv.org/html/2509.00223v1)
- **Score/LM test for the presence of a random-walk component (KPSS).**
  - KPSS decomposes a series into deterministic trend + random walk + stationary error, and is the LM test of the hypothesis that the random walk has zero variance. [Wikipedia: KPSS test](https://en.wikipedia.org/wiki/KPSS_test)
  - The statistic is η = T⁻² Σ S_t² / σ̂², where S_t are partial sums of the residuals and σ̂² is a long-run (autocorrelation-consistent) variance estimate. It is linked to the LBI statistic of Nabeya & Tanaka (1988). [R VGAMextra `KPSS.test`](https://search.r-project.org/CRAN/refmans/VGAMextra/html/KPSS.test.html)
- **Pile-up at zero in the local level model** (random walk + white noise, the 1-D "drift + jitter" model). Source (abstract-level): [Shephard & Harvey 1990, JTSA 11(4):339–347](https://shephard.scholars.harvard.edu/publications/probability-estimating-deterministic-component-local-level-model)
  - The ML estimate of the signal-to-noise ratio q has a non-zero probability of a maximum at exactly zero, and this "crucially" depends on the initial conditions.
  - A fixed (non-diffuse) initial level "leads to a much higher probability of estimating q to be zero… it may lead to a deterministic level being found too often".
- **Pile-up when the true variance is small.** The Gaussian MLE of a random-walk coefficient variance has a large point mass at 0, and the problem is worst when the true variance is small. Median-unbiased estimators, obtained by inverting stability-test statistics, are more tightly concentrated near the true value. Source (abstract-level): [Stock & Watson 1998, JASA 93:349–358](https://collaborate.princeton.edu/en/publications/median-unbiased-estimation-of-coefficient-variance-in-a-time-vary/)
- **NIS and NEES.**
  - NEES requires ground-truth states; NIS needs only sensor data. Both are used as objectives for auto-tuning Kalman-filter noise parameters. [Chen, Heckman, Julier, Ahmed, FUSION 2018](https://arxiv.org/pdf/1807.08855)
  - A follow-up uses the cost |log(mean NIS or NEES / its expected dimension)|. [arXiv 1912.08601](https://arxiv.org/pdf/1912.08601)
  - A 2023 extension favours NIS because it needs only logged sensor data. [arXiv 2306.07225](https://arxiv.org/pdf/2306.07225)
- **Select-then-estimate performs poorly in the ambiguous regime.**
  - In Hansen's simulations, "No other estimator uniformly dominates the MLE" except the shrinkage estimator. The other estimators "have lower MSE for values of c near zero, but their MSE exceeds that of the MLE for moderate values of c".
  - "The poor MSE performance of the pretest and BMA estimators is a well-documented property of such estimators."
  - Source (fetched): [Hansen 2016, J. Econometrics 190:115–132, §9](https://users.ssc.wisc.edu/~behansen/papers/joe_16.pdf)
- **Detection is not identification (separability).** Source (fetched): [Zaminpardaz & Teunissen, "DIA-datasnooping and identifiability", J Geod (online 2018), §§3–4](https://pmc.ncbi.nlm.nih.gov/articles/PMC6383761/)
  - "A high probability of correct detection does therefore not necessarily imply a high probability of correct identification."
  - Two alternatives are *nonseparable* when Bᵀ C_i = Bᵀ C_j X_ij, i.e. the misclosure has the same distribution under both. This is equivalent to the extended design matrix [A C_i C_j] being rank-deficient.
  - "The issue of nonseparable hypotheses should already be tackled at the designing phase of the measurement experiment."

### Inferences
- **Why "keep the hypothesis with the smallest error" fails.** The post-fit (resubstitution) residual is monotone in nested flexibility (R&W), so by construction fit(HJD) ≥ fit(HD) and fit(HJD) ≥ fit(HJ) ≥ fit(H0). The rule therefore almost always picks "both". A legitimate version replaces the post-fit residual with one of:
  - (a) the marginal likelihood or evidence (log-det penalty);
  - (b) a penalised criterion (AIC, BIC or MDL);
  - (c) a held-out predictive error.

  Even these fail in the situation described next.
- **Why AIC, BIC, LR tests and evidence can all still choose a spurious drift.** Penalties are O(k) in log-likelihood units. A *systematic* residual of 1–2.5 cm seen by ~1000–2750 loop constraints gives a log-likelihood gain that grows roughly linearly with the number of loops. For large n, any reproducible residual therefore beats any fixed penalty. Asymptotically, every criterion selects the model KL-closest to the data-generating process, which is the misspecification regime described by R&W §5.4.2 and by Baram (Q1). R&W's "complex model with low noise vs simple model with more noise" example is the jitter-vs-drift ambiguity in miniature.
- **Correlated loop residuals reduce the effective sample size.** When loops share trajectory segments, their residuals are correlated and the effective n is much smaller than the number of loops. A crude correction is to inflate by c-hat = χ²/df of the most general model, as in QAIC. But if c-hat is well above 1, the *model* is wrong (Burnham–Anderson-style guidance via the AICcmodavg documentation), not just the penalty.
- **Kanatani's results give a decision-theoretic framing.**
  - An AIC-like (light) penalty is sharp but false-alarms when the truth is degenerate. That corresponds to a drift test firing on jitter-only inputs.
  - An MDL/BIC-like (heavy) penalty rarely false-alarms but misses weak real drift.
  - The penalty, or the threshold, should therefore be chosen from the measured costs of the two error types on controlled data. A false drift correction, for example, cost 0.50–1.28 cm on the jitter-only cells in the coordinator's description.
- **How to test σ_d² = 0 inside a joint model.** Two boundary-aware options:
  - an LR test using the 0.5·δ₀ + 0.5·χ²₁ null (in effect, halve the naive χ²₁ p-value);
  - a KPSS/LBI-type score test on the loop residuals ordered by path length.

  Expect ML pile-up at σ̂_d² = 0 when drift is small relative to jitter (Shephard–Harvey; Stock–Watson). That bias is conservative with respect to drift, which is the desirable direction when a false drift correction is costly. Note also that the pile-up depends on how the initial state is treated.
- **Check separability before testing.** If the "jitter-correction residual" signature and the drift signature are nearly parallel in loop-misclosure space, no criterion can decide between them. In that case the right output is a minimal identifiable drift (Q4) and a stated limitation, not a selected model.

### Gaps
- Burnham & Anderson (2002) was not retrieved directly; the QAIC details come from R-package documentation that cites it.
- No source was retrieved for AIC/BIC with an effective sample size under autocorrelation, for Lv & Liu (2014) on model selection in misspecified models, or for Leeb & Pötscher (2005) on post-selection inference.
- The χ² consistency bounds for NIS/NEES in Bar-Shalom, Li & Kirubarajan (2001) were not retrieved.
- Torr's GRIC (homography vs fundamental matrix selection) was not retrieved.

## Q3. Cross-validation with dependent or structured data: why CV selects spurious components when residuals are correlated, blocked / leave-cluster-out / h-block CV, failure modes and fixes

### Takeaway
Random or insufficiently separated CV underestimates prediction error and "will favour too complex models" when the data are dependent, and positively correlated errors are read as signal (undersmoothing). Blocked or buffered CV fixes this only if the blocks are substantially larger than the range of the residual autocorrelation. When the structure spans the whole sequence, or reappears in every fold, no within-sequence blocking yields independent folds. CV measures predictive gain "whether or not the assumptions of the model may be fulfilled". It will therefore correctly report that a drift model predicts held-out loops better, even when the "drift" is an artefact of a first-stage correction.

### Cited Findings
All Roberts et al. findings below were fetched from: [Roberts et al. 2017, *Ecography* 40:913–929](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)
- **Ignoring structure is costly.** Ignoring temporal or spatial structure "result[s] in serious underestimation of predictive error". If training and evaluation data are not independent, "error estimates will be too optimistic, and model selection will favour too complex models". Resubstitution "will favour overfitted models".
- **Overfitting to the dependence structure.** "The model may absorb structured residual variation with another predictor (e.g. time or space themselves or another covariate that correlates with them). This can mask both the first problem and the underlying model misspecification."
- **Block-size rules:**
  - Blocks must be "substantially larger than the range of the spatial autocorrelation in the model residuals".
  - For buffered leave-one-out, a buffer equal to the distance at which residual autocorrelation reaches zero suffices.
  - "The minimum blocking distance should be the extent of autocorrelation in model residuals", and "larger blocks than suggested by variograms… may be required".
  - Each block can be its own fold.
- **Cost of blocking.** Blocking may "induce extrapolations by restricting the ranges or combinations of predictor variables… thus overestimating interpolation errors".
- **Recommendation.** Use block CV "wherever dependence structures exist in a dataset, even if no correlation structure is visible in the fitted model residuals, or if the fitted models account for such correlations".
- **Simulation result (phylogenetic case, Box 3).** For model selection, GLS chose the correct structure in 60% of runs. Plain LM, random CV and unbuffered LOO did so in only 12–18% of runs, "more often choosing overly complex models". Blocked CV and buffered LOO also performed well.
- **Kernel regression with correlated errors.** Source (fetched): [De Brabanter, De Brabanter, Suykens, De Moor 2011, JMLR 12:1955–1976, §§1–2](https://jmlr2020.csail.mit.edu/papers/volume12/debrabanter11a/debrabanter11a.pdf); original review: [Opsomer, Wang & Yang 2001, *Statistical Science* 16(2):134–153](https://projecteuclid.org/euclid.ss/1009213287)
  - Data-driven selectors are "fooled" by correlation, "interpreting it as reflecting the regression relationship".
  - "The cyclical pattern in positively correlated errors is viewed as a high frequency regression relationship with small variance, and the bandwidth is set small enough to track the cycles resulting in an undersmoothed fitted regression curve." Negative correlation causes oversmoothing.
  - As correlation increases, "the bandwidth selected by CV becomes smaller and smaller".
  - The behaviour is reported for "most commonly used automated bandwidth selection methods" (Altman 1990, Hart 1991, Opsomer et al. 2001).
- **Fixes discussed by De Brabanter et al. (§3):**
  - leave-(2l+1)-out ("modified") CV;
  - bimodal kernels with K(0) = 0, which remove the correlation effect but increase the MSE of the estimate;
  - estimating the correlation structure with a parametric residual model, though "if the assumed parametric model is incorrect, these estimates can be far from the correct ones";
  - Hart's differencing approach.

  Source: [De Brabanter et al. 2011, §3](https://jmlr2020.csail.mit.edu/papers/volume12/debrabanter11a/debrabanter11a.pdf)
- **CV for time series.**
  - Standard K-fold CV is valid for *purely autoregressive* models with *uncorrelated errors*, and in simulations it outperformed out-of-sample evaluation. [Bergmeir, Hyndman & Koo 2018, CSDA 120:70–83](https://ideas.repec.org/a/eee/csdana/v120y2018icp70-83.html)
  - Practical rule from the `forecast` package: if a Ljung–Box test on the residuals is significant, cross-validated errors can underestimate the generalisation error and should not be used. [forecast `CVar` documentation](https://search.r-project.org/CRAN/refmans/forecast/html/CVar.html)
  - Bergmeir & Benítez (2012) recommended blocked CV for time series. [Monash record](https://research.monash.edu/en/publications/on-the-use-of-cross-validation-for-time-series-predictor-evaluati/)
- **h-block and hv-block CV.**
  - h-block CV (Burman, Chow & Nolan 1994) removes h observations on each side of each test point, shrinking the training set by 2h.
  - Racine (2000) showed that h-block CV is inconsistent in the sense of Shao (1993) and proposed hv-block CV, which uses validation sets of size 2v+1 with n_v/n_c → ∞.
  - Zheng (2019) argues that part of Racine's theoretical justification is mistaken; Racine's empirical results still favour hv-block.
  - Sources (abstract-level): [Zheng 2019, arXiv 1910.08904](https://arxiv.org/pdf/1910.08904); [Racine 2000 record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_proquest_journals_196656804)
- **Survey.** For CV procedures for model selection in general, see [Arlot & Celisse 2010, arXiv 0907.4728](https://arxiv.org/pdf/0907.4728).

### Inferences
- **CV answers a different question.** It asks "do extra drift parameters improve prediction of held-out loops?", not "is drift present in the input?". Suppose the jitter-corrected trajectory carries a smooth systematic residual shared by all loop blocks. Then a drift model fitted on 4/5 of the loops really does predict the remaining 1/5 better: CV is right about prediction and wrong about attribution.
  - The one-standard-error rule guards against *variance-driven* overfitting, not *bias-driven* selection.
  - A 6/7 confirmation rate is therefore the expected outcome, not bad luck.
- **No valid within-sequence block exists here.** By Roberts' block-size rule, a residual whose autocorrelation range is comparable to the trajectory length leaves no valid within-sequence blocking: all five contiguous loop blocks lie inside the residual's correlation range. The only independent unit is the sequence or degradation instance (leave-cluster-out). Drift parameters are sequence-specific, though, so they cannot be cross-validated across sequences. The independent units are better used to *calibrate the decision rule*, for example the null distribution of the drift statistic on jitter-only instances with known ground truth, than to validate the drift model.
- **Correlated residuals push selection towards drift.** De Brabanter and Opsomer explain the direction: positively correlated (smooth) residuals push data-driven selection towards *more* structure. Drift is exactly "more low-frequency structure".
- **Buffers help only with short-range correlation.** An h-block style buffer between training and test loops (for example, excluding test loops whose endpoints lie within h frames of training-loop endpoints) helps against short-range correlation. It does nothing against a trajectory-wide pattern.

### Gaps
- No source was found applying blocked CV to loop closures in pose-graph SLAM, or quantifying CV failure specifically for random-walk vs white-noise component selection.
- Burman, Chow & Nolan (1994), Racine (2000) and Shao (1993) were not read in full; the descriptions above are second-hand.
- The 2025 papers disputing CV validity for time series (Kansas City Fed working paper; arXiv 2512.05900) appeared in search results but were not checked.

## Q4. Fault detection and change detection in navigation (CUSUM, GLR, RAIM / integrity monitoring, DIA) applied to drift detection

### Takeaway
CUSUM (for a known post-change parameter), GLR (for an unknown one), χ²/residual integrity tests and w-tests are built for *detection*. *Identifying* which fault is present is harder. Slowly growing (ramp or drift) errors are a known weak spot because the estimator absorbs them into its states. Geodetic DIA (detection–identification–adaptation) theory offers concrete quantities for this: the minimal detectable bias (MDB), the minimal identifiable bias (MIB), and a separability test. It also gives explicit options when hypotheses cannot be separated: remeasure, adapt only the estimable functions, or declare the solution "unavailable".

### Cited Findings
- **The standard reference.** Basseville & Nikiforov (1993), *Detection of Abrupt Changes: Theory and Application*, covers CUSUM-type and GLR algorithms and compares them; the HAL record says it is downloadable from IRISA. [HAL record](https://hal.archives-ouvertes.fr/hal-00008518); [PDF mirror](https://members.cbio.mines-paristech.fr/~jvert/svn/bibli/local/Basseville1993Detection.pdf)
- **When to use CUSUM vs GLR.**
  - CUSUM is used when the post-change parameter θ₁ is known; GLR when it is unknown. [Linköping TSFS06 lecture 8](https://www.fs.isy.liu.se/Edu/Courses/TSFS06/OH/oh8.pdf)
  - The GLR test for abrupt changes in linear systems with Kalman filters is credited to Basseville & Nikiforov, and GLR is described as more robust than CUSUM when the post-change parameter varies. [Changepoint review, arXiv 1908.07136](https://arxiv.org/pdf/1908.07136)
- **Slowly growing errors.**
  - A Kalman filter tends to absorb a slow drift into its own error states ("adapts to slowly varying drift as a natural dynamic state"), which makes such errors hard to detect with high probability. Source (abstract-level): [MITRE analysis (Lee)](https://mitre.org/sites/default/files/pdf/lee_analysis.pdf)
  - Proposed responses (all abstract-level):
    - a sequential integrity monitor based on the innovation sequence: [Tanıl et al., ION GNSS+ 2018](https://www.aoe.vt.edu/content/dam/aoe_vt_edu/people/faculty/joerger/publications/tanil-gnss18-0154.pdf);
    - rate-detector algorithms for GPS/INS under slowly growing errors: [Bhatti & Ochieng, Imperial](https://spiral.imperial.ac.uk/entities/publication/14e53a6c-2821-43a0-afc5-18b12f4bfd7d);
    - a state-domain method (SRAIME) that detects slowly growing faults earlier than AIME: [*Satellite Navigation* 2023](https://satellite-navigation.springeropen.com/counter/pdf/10.1186/s43020-023-00108-3.pdf).
- **DIA formulas (data snooping).** Source (fetched): [Zaminpardaz & Teunissen, J Geod (online 2018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6383761/)
  - Misclosure: t = Bᵀy, where B is a basis of the null space of Aᵀ, with Q_tt = Bᵀ Q_yy B.
  - Detection: accept H₀ if ‖t‖²_{Q_tt} ≤ k_α.
  - Identification: Baarda's w-test, built from c_tiᵀ Q_tt⁻¹ t normalised by ‖c_ti‖_{Q_tt} with c_ti = Bᵀ c_i (eq. 7); the hypothesis with the largest |w_i| is selected.
  - MDB: |b_i,MDB| = λ(α, γ_CD, r) / ‖c_ti‖_{Q_tt} (eq. 17). It is the smallest bias "that can be detected given a certain CD probability", and it "provides information about correct detection and *not* about correct identification".
  - MIB: the smallest bias identifiable at a given probability of correct identification, computed numerically. It satisfies |b_MDB| ≤ |b_MIB|, and "the identification of mismodeling errors is thus more difficult than their detection".
- **DIA when hypotheses are nonseparable.** Same source (fetched): [Zaminpardaz & Teunissen, §4](https://pmc.ncbi.nlm.nih.gov/articles/PMC6383761/)
  - Nonseparability is equivalent to rank deficiency of [A C_i C_j].
  - The listed options are to remeasure; to adapt only estimable functions θ = Fᵀx with FᵀV = 0 (Theorem 2); or to "declare a solution for x to be unavailable".
  - "Such adaptation will still produce a biased result if done for the wrong hypothesis."
- **The DIA estimator.** Teunissen captures the whole estimation-plus-testing chain in one "DIA estimator" and studies its distribution, rather than the distribution under the hypothesis finally selected. He stresses that the MDB concerns detection, not identification. Source (abstract-level): [Teunissen, "Distributional theory for the DIA method", J Geod 2018](https://link.springer.com/10.1007/s00190-017-1045-7). Follow-up on MDB/MIB propagation into DIA estimators: [Teunissen 2024, J Geod](https://link.springer.com/article/10.1007/s00190-023-01740-2)

### Inferences
- **The pattern matches navigation integrity.** "The jitter test is reliable, the drift test after correction is not" is the classic integrity pattern: high-frequency faults are easy to detect, while slow ramps are absorbed by the estimator and look like legitimately estimated states.
- **A pose graph is a geodetic network.** The loop-closure discrepancies of the *uncorrected* input are misclosures t. The jitter hypothesis C_J (per-frame offsets) and the drift hypothesis C_D (offsets growing with path length) map to the signatures BᵀC_J and BᵀC_D. Then:
  - The principal angles between the two signature subspaces in the Q_tt metric give a direct, computable separability measure.
  - The MIB of drift given unknown jitter states the smallest drift that *can* be identified at all. If the 1–2.5 cm / 0.5–1.4° residual is below that MIB, the honest conclusion is that a drift of this size is not identifiable when jitter is present. That matches DIA's "unavailable" option.
- **A post-correction drift test is a test on a possibly wrong adaptation.** A drift statistic computed after a jitter correction tests the data after adapting to a hypothesis that may be wrong or incomplete, which "will still produce a biased result if done for the wrong hypothesis". This explains the spurious drift. The DIA view also implies that the false-alarm rate must be evaluated for the *whole chain* (the DIA estimator), not for the second test alone.
- **GLR-style test for drift on top of jitter.** Maximise the likelihood over the drift parameters in a model that *already contains* free jitter components (a joint test, Q5). Do not test the residual after the jitter has been removed.
- **CUSUM along the path.** A CUSUM on loop residuals ordered by path length could detect drift *onset* (non-stationary drift), but it needs an assumed post-change slope. GLR handles an unknown slope.

### Gaps
- No source was found applying DIA/MIB, RAIM-style or solution-separation monitoring to SLAM loop closures.
- Gustafsson (2000), Willsky & Jones (1976), and Page (1954) for CUSUM were not retrieved directly.
- The full text of Teunissen (2018) could not be fetched (publisher redirect); its claims above are abstract-level.

## Q5. Two-stage / sequential estimation: when a first-stage correction's residual is mistaken for a signal in the second stage, and joint estimation with continuous shrinkage instead of discrete selection

### Takeaway
"Estimate one component, subtract it, then test for another" is a generated-regressor scheme, and also a single truncated backfitting sweep. Second-stage inference that ignores first-stage estimation error is biased even asymptotically (Pagan; Murphy–Topel). When the two components' function spaces overlap ("concurvity"), the split is not unique and depends on the order of fitting. Joint models avoid order artefacts and give the decision a well-defined null: one model containing both components, with variance components or priors. Continuous shrinkage (Stein/Hansen) or Bayesian selection with a non-centred parameterisation replaces the hard choice, and shrinkage dominates pretest-style selection in risk.

### Cited Findings
- **Generated regressors.** Two-step procedures ignore that imputed regressors "are measured with sampling error", so tests based on the second-step covariance are biased even in large samples (Pagan 1984, Int. Econ. Rev. 25(1):221–247). Consistency of least squares is generally preserved, but the asymptotic variance differs. Sources (abstract-level): [EconBiz record](https://www.econbiz.de/Record/econometric-issues-in-the-analysis-of-regressions-with-generated-regressors/10005401052); [Wikipedia: Generated regressor](https://en.wikipedia.org/wiki/Generated_regressor)
- **Corrected covariances for two-step estimators.**
  - Murphy & Topel (1985, JBES 3(4):370–379) give corrected covariance estimators and show examples where the corrections "have a major impact on hypothesis testing". [IDEAS](https://ideas.repec.org/a/bes/jnlbes/v3y1985i4p370-79.html)
  - Hoffman (1987) extends this to multi-equation models and finds that ignoring the problem can be severe. [IDEAS](https://ideas.repec.org:443/a/tpr/restat/v69y1987i2p336-46.html)
- **Backfitting = Gauss–Seidel for the joint model.**
  - Backfitting is the Gauss–Seidel iteration for the normal equations of the *joint* additive model (Buja, Hastie & Tibshirani 1989, Ann. Stat. 17(2):453–510), and it converges for a class of smoothers that includes cubic splines. [Project Euclid](https://projecteuclid.org/euclid.aos/1176347115)
  - The solution is unique unless there is exact concurvity, i.e. linear dependence among the eigenvalue-1 eigenspaces of the component smoother matrices. With concurvity, multiple solutions exist. [arXiv 2209.07079](https://arxiv.org/pdf/2209.07079); [Wikipedia: Backfitting algorithm](https://en.wikipedia.org/wiki/Backfitting_algorithm)
- **Absorbed structure masks misspecification.** Structured residual variation absorbed by another component "can mask both the first problem and the underlying model misspecification". Source (fetched): [Roberts et al. 2017](https://www.biometrie.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf)
- **Shrinkage between restricted and unrestricted estimators (Hansen 2016).** Source (fetched): [Hansen 2016, eqs. 10–13, §5](https://users.ssc.wisc.edu/~behansen/papers/joe_16.pdf)
  - Estimator: θ* = w·θ̂ + (1−w)·θ̃, with weight w = (1 − τ/D)₊ and D = n(θ̂ − θ̃)ᵀ W (θ̂ − θ̃). Here θ̂ is the unrestricted and θ̃ the restricted MLE.
  - If D < τ, then w = 0 and θ* equals the restricted estimator. Otherwise θ* is a weighted average, with more weight on θ̂ as D/τ grows.
  - In the canonical case (W = V⁻¹, all parameters of interest), τ = p − 2, where p is the number of restrictions. This is James–Stein's choice. Global risk reduction requires p > 2 (Stein's condition).
  - If the shrinkage dimension exceeds two, the asymptotic risk is strictly smaller than that of the unrestricted MLE, everywhere in the parameter space. Pretest and BMA estimators show "poor MSE performance" for moderate deviations.
- **Bayesian selection of stochastic components.** Frühwirth-Schnatter & Wagner (2010, J. Econometrics 154(1):85–100) extend Bayesian variable selection to state-space models. They reparameterise the stochastic components (trend, slope, seasonal) in non-centred form with respect to location and scale, and use binary indicators to decide whether each component is stochastic or fixed. Sources (abstract-level): [EconPapers](https://econpapers.repec.org/RePEc:eee:econom:v:154:y:2010:i:1:p:85-100); [SSOAR PDF](https://ssoar.info/ssoar/bitstream/document/26176/1/ssoar-jecon-2009-1-fruhwirth-schnatter_et_al-stochastic_model_specification_search_for.pdf)
- **The joint "white noise + random walk" model is the classic local level / unobserved-components model.**
  - KPSS decomposition: [Wikipedia: KPSS test](https://en.wikipedia.org/wiki/KPSS_test)
  - ML estimation of the ratio q and its pile-up at zero: [Shephard & Harvey 1990](https://shephard.scholars.harvard.edu/publications/probability-estimating-deterministic-component-local-level-model)
  - Median-unbiased alternative: [Stock & Watson 1998](https://collaborate.princeton.edu/en/publications/median-unbiased-estimation-of-coefficient-variance-in-a-time-vary/)
- **Adapting to the wrong hypothesis.** Adaptation "will still produce a biased result if done for the wrong hypothesis"; for nonseparable hypotheses, only estimable functions should be adapted. Source (fetched): [Zaminpardaz & Teunissen 2018](https://pmc.ncbi.nlm.nih.gov/articles/PMC6383761/)

### Inferences
- **The generated-regressor problem here.** Stage 1 (jitter correction) produces a generated quantity. The stage-2 drift test then treats that output as data, so its null distribution ignores stage-1 estimation error. That error is smooth and low-frequency, which inflates the false-alarm rate, consistent with 7 of 12 jitter-only inputs firing. A Murphy–Topel-style fix propagates the stage-1 error covariance, (I − S)Σ(I − S)ᵀ for a linear stage-1 smoother S, into the stage-2 test statistic.
- **The backfitting view.** "Jitter, then drift" is one Gauss–Seidel sweep. Iterating "jitter given drift-corrected input" and "drift given jitter-corrected input" converges to the joint least-squares solution. If the jitter corrector's low-frequency leakage and the drift basis are (nearly) concurve, the split is weakly determined and depends on order and starting point. Iteration does not create the missing information.
- **A joint pose-graph model with variance components.**
  - Unknowns: corrected poses x, plus two error components in the input, per-frame jitter δ_i ~ N(0, σ_j² I) and drift d(s), a random walk in path length s with increments ~ N(0, σ_d² Δs).
  - Measurements: RGB-D relative poses and loop closures constrain x, and the input poses constrain x + δ + d.
  - Estimate (σ_j², σ_d²) jointly by EM, REML or VCE (Q6). The four hypotheses become the corners of the (σ_j², σ_d²) quadrant, and the decision becomes a boundary test (the Self–Liang 0.5·δ₀ + 0.5·χ²₁ mixture, or a KPSS/LBI-type score test).
  - In 1-D this is exactly Harvey's local level model. Because the model contains both components, the uncertainty of the jitter estimate is part of the null, which removes the generated-regressor bias.
  - It cannot remove bias coming from a *misspecified measurement model*, for example systematic RGB-D loop errors. That kind of bias can only be handled by calibrating on controlled data with known truth.
- **A shrinkage alternative to deciding.**
  - Compute the jitter-only solution θ̃ and the jitter+drift solution θ̂, both estimated jointly on the raw data.
  - Compute D = (θ̂ − θ̃)ᵀ Σ_Δ⁻¹ (θ̂ − θ̃), where Σ_Δ is the covariance of the difference.
  - Report θ* = θ̃ + (1 − (p−2)/D)₊ (θ̂ − θ̃), where p is the number of drift parameters (p > 2 is needed; a 6-DoF drift model gives p ≥ 6).
  - This is expected to help most in the band where drift is comparable to the stage-1 residual (about 1–2.5 cm). Hansen shows that pretest-style selection does worst in exactly that band.
- **Bayesian version.** A non-centred spike-and-slab on √σ_d², in the style of Frühwirth-Schnatter & Wagner, gives a posterior probability that drift is present *and* a model-averaged correction in one run. It is heavier to compute (MCMC), but conceptually clean.

#### Consolidated recommendation (draws on Q1–Q6; these are inferences, not sourced findings)
1. **Diagnose separability before any test (Q4).** Compute the principal angles between the jitter and drift signatures in loop-misclosure space, and estimate the MIB for drift under unknown jitter, preferably on the raw (uncorrected) problem. If a 1–2.5 cm drift is below the MIB, state it as a limitation ("drift of this size is not identifiable when jitter is present"). That is DIA's "unavailable" option, and no selection rule can beat it.
2. **Fit jointly, not sequentially (Q5).** Use one model with both components and estimated variance components (Q6). Make the decision with a boundary-aware test, or avoid a decision altogether with Hansen/James–Stein shrinkage or BMA weights.
3. **If a sequential pipeline is kept, calibrate its null on controlled data (Q3, Q4).** Use the jitter-only instances with known truth to obtain the null distribution of the post-correction drift statistic, and set the threshold for the desired false-alarm rate. This targets exactly the stage-1 artefact. Cross-validation within a sequence cannot do this.
4. **If a bank of four hypotheses is kept, score it by evidence, not residual (Q1, Q2).** Use the marginal likelihood with the log-det term, each hypothesis fitted *jointly on the raw data* rather than on the stage-1 output. Expect it to fail in the same way if an unmodelled systematic residual remains (Baram).
5. **The team member's proposal.** "Try jitter, then drift, then both, keep the smallest error" will almost always pick "both", because the RGB-D fit of nested models is monotone. Computational cost is not the problem; the criterion is. Four pose-graph solves plus a sparse log-det each, or a handful of EM iterations, is modest next to one PGO with 1000–2750 loops.
   - A principled sequential variant is forward-stepwise with an *absolute adequacy check*: accept the simplest hypothesis whose normalised χ²/df of measurement residuals is consistent with 1 (the c-hat logic).
   - This variant requires well-calibrated RGB-D measurement covariances, and must be evaluated on the jointly fitted model; otherwise the stage-1 systematic residual makes HJ fail the check even when it is true.

### Gaps
- No primary source was found that reports two-stage "jitter then drift" bias in SLAM or visual odometry specifically. The evidence above comes from econometrics, statistics and geodesy, and is applied by analogy.
- REML, the standard correction for variance-component bias caused by first estimating fixed effects, was not retrieved in this session.
- Continuous shrinkage priors for time-varying parameters (e.g. Bitto & Frühwirth-Schnatter 2019), horseshoe priors and Mallows model averaging (Hansen 2007) were not retrieved.

## Q6. Data-driven noise (variance-component) estimation that could set the relative weight of jitter vs drift automatically (adaptive Kalman filtering, EM, learned covariances in SLAM back ends, Stein-type risk)

### Takeaway
Noise-covariance identification has four classic families (Mehra 1972): Bayesian, maximum likelihood (including EM, Shumway & Stoffer 1982), correlation methods (Mehra's innovation correlation; autocovariance least squares) and covariance matching (Sage–Husa style). Batch EM / variational parameter learning has been demonstrated for robot trajectory estimation without ground truth. Identifiability conditions matter: ALS is unique only when its mapping matrix has full column rank. Recursive covariance matching (Sage–Husa) is prone to divergence. Geodesy's least-squares variance component estimation (LS-VCE), designed to estimate white-noise and coloured (flicker, random-walk) amplitudes in position time series, is the closest existing analogue to estimating jitter and drift weights. Simple moment diagnostics (variogram / Allan-type slopes) can separate a white (jitter) floor from random-walk (drift) growth.

### Cited Findings
- **Classification of methods.**
  - Four classes (Bayesian, covariance matching, maximum likelihood, correlation methods), following Mehra (1972, "Approaches to adaptive filtering", IEEE TAC 17(10):693–698) and Duník et al. (2017). Correlation methods "are often derived analytically with minimal extra assumptions". [arXiv 2412.06373, §1](https://arxiv.org/html/2412.06373v2)
  - Duník, Straka, Kost & Havlík (2017, Int. J. Adapt. Control Signal Process. 31(11):1505–1543) survey batch and recursive methods, focus on correlation methods, and compare them in simulation with MATLAB implementations. [CiNii record](https://cir.nii.ac.jp/crid/1363670319776961792)
  - An earlier comparison noted that newer methods had mostly been compared only with 1970s methods. [Duník, Šimandl, Straka 2009](https://kky-sw.zcu.cz/en/publications/DunikJindrich_2009_Methodsfor)
- **Autocovariance least squares (ALS).** ALS estimates Q and R by least-squares fitting of the theoretical to the sample innovation autocovariances. It was inspired by Mehra's innovation-correlation method and is solved as a constrained (SDP) problem. The estimates are unique and unbiased when the mapping matrix has full column rank. Sources (abstract-level): [Odelson, Rajamani & Rawlings 2006 (PDF copy)](https://typeset.io/pdf/the-autocovariance-least-squares-method-for-estimating-1cqkrfxn6x.pdf); [Rajamani et al., IFAC 2014](https://skoge.folk.ntnu.no/prost/proceedings/ifac2014/media/files/1290.pdf)
- **EM for state-space models.** Shumway & Stoffer (1982, JTSA 3(4):253–264) combine EM with conventional Kalman-smoothed estimates into "a simple recursive procedure" for maximum-likelihood estimation of the model parameters, including the noise covariances. Source (abstract-level): [IDEAS](https://ideas.repec.org/a/bla/jtsera/v3y1982i4p253-264.html)
- **Batch learning in robotics (ESGVI + EM).** Source (abstract-level): [Wong, Yoon, Schoellig, Barfoot, RA-L 5(4) 2020, arXiv 2003.09736](https://arxiv.org/abs/2003.09736v1)
  - Exactly Sparse Gaussian Variational Inference (ESGVI) plus EM learns the parameters of a white-noise-on-acceleration motion model and of an inverse-Wishart prior over measurement covariances. The prior also provides outlier rejection.
  - The authors report comparable trajectory accuracy when parameters are learned with or without ground truth, on a 36 km lidar localisation dataset.
- **Sage–Husa divergence.**
  - The Sage–Husa estimator and the Sage–Husa maximum-posterior estimator "will diverge after being disturbed", and modified versions drop the process-noise estimation. Source (abstract-level): [PMC7730514](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7730514/)
  - Robust implementations rely on heuristic safeguards: magnitude clipping, minimum-variance floors and re-symmetrisation. Source (abstract-level): [arXiv 2605.18704](https://arxiv.org/pdf/2605.18704)
- **LS-VCE on GNSS coordinate time series.** Amiri-Simkooei, Tiberius & Teunissen applied least-squares variance component estimation and found the noise best described as white + flicker. That model implies velocity uncertainties 3–6× larger than a white-only model would give. Source (abstract-level): [Amiri-Simkooei, Tiberius & Teunissen 2007, JGR](https://gnss.curtin.edu.au/wp-content/uploads/sites/21/2016/04/Amiri-Simkooei2007Assessment.pdf)
- **Allan-variance noise identification.**
  - On a log–log Allan-deviation plot, angle random walk (white noise on the rate) has slope −1/2, rate random walk +1/2, and bias instability is flat. Coefficients are read off the fitted lines at specific τ. [MathWorks: Inertial sensor noise analysis using Allan variance](https://au.mathworks.com/help/nav/ug/inertial-sensor-noise-analysis-using-allan-variance.html)
  - This is the standard IEEE 647/952 practice. [NAVI 2023](https://navi.ion.org/content/70/3/navi.563)
- **Noise level from the general model.** The noise level can be estimated from the residual of the most general model, and that estimate stays valid under degeneracy. Source (fetched): [Kanatani 2004](https://iim.cs.tut.ac.jp/member/kanatani/papers/pamodel2.pdf)
- **Stein-type risk.** Hansen's shrinkage estimator has a James–Stein-form asymptotic risk, so Stein's (1981) techniques apply. Source (abstract-level): [Hansen 2016](https://users.ssc.wisc.edu/~behansen/papers/joe_16.pdf)
- **NIS-based tuning without ground truth.** NIS-based auto-tuning needs only sensor data. [Chen et al. 2018](https://arxiv.org/pdf/1807.08855)

### Inferences
- **A moment ("variogram") estimator of both components, computed on the raw input with no first stage.**
  - For a loop between frames i and j, let s_ij be the path length between them and e_ij the discrepancy between the input trajectory's relative pose and the measured loop pose.
  - To first order, E‖e_ij‖² ≈ 2·σ_j²·(dims) + σ_d²·s_ij·(dims) + σ_loop², where "dims" stands for the dimension factors. Jitter is the intercept (the "nugget") and random-walk drift is the slope.
  - A deterministic, systematic drift (for example scale or heading bias) grows as s_ij², so a quadratic term separates it from random-walk drift.
  - With 1000–2750 loops spanning a wide range of s_ij, a weighted regression (or LS-VCE with σ ≥ 0 constraints) estimates both components in one shot:
    - intercept ≈ σ_loop² only and a positive slope → drift only;
    - slope ≈ 0 and an intercept clearly above σ_loop² → jitter only;
    - both clearly non-zero → both.
- **Time-series form of the same identity.** If y_t = level_t + ε_t with a random-walk level (increments η_t), then Δy_t = η_t + ε_t − ε_{t−1} is MA(1) with lag-1 autocorrelation −σ_ε²/(σ_η² + 2σ_ε²) ∈ [−0.5, 0]. It is −0.5 for pure jitter and 0 for pure drift. This is the structure-function / Allan-type diagnostic behind the local level model.
- **Caveats for the moment estimator:**
  - σ_loop² (loop measurement noise) must be known or estimated separately. Otherwise it is confounded with the jitter intercept.
  - Rotation drift couples into translation through lever arms, so rotation and translation need a joint model.
  - Unconstrained moment or VCE estimates can come out negative and must be constrained to be ≥ 0, the moment-estimator counterpart of ML pile-up.
  - Correlated loops (shared segments) call for GLS weights, or at least for computing uncertainty with a block bootstrap.
- **EM in the pose graph, Shumway–Stoffer / Wong-et-al. style.**
  - E-step: pose-graph optimisation under the current (σ_j², σ_d²), plus marginal covariances (or samples) of δ and d.
  - M-step: closed-form variance updates from E[δ_i δ_iᵀ] and E[Δd Δdᵀ].
  - The estimated σ_d² is a *continuous* "how much drift" that replaces the discrete choice.
  - ALS-type identifiability, i.e. full column rank of the mapping from (σ_j², σ_d², σ_loop²) to the residual moments, is the condition to check before trusting the split.
- **Online versus batch methods.** Sage–Husa-style online adaptation fits a per-sequence batch decision poorly and has documented divergence problems. ALS, EM and VCE are batch methods with clearer theory.
- **Stein-type shrinkage.** Hansen's estimator handles correlated estimation error through the covariance of the difference between the two estimators. It needs a reasonable estimate of that covariance, which the joint model provides.

### Gaps
- No source was found applying EM, ALS or VCE to separate per-frame jitter from path-length random-walk drift in pose graphs or visual odometry.
- SURE (Stein 1981), GCV (Craven & Wahba 1979; only mentioned in passing in R&W §5.3), Mehra (1970), Myers–Tapley (1976) and Mohamed–Schwarz (1999) were not retrieved. Their exact conditions, such as the known noise variance and independence that SURE requires, are therefore not verified here.
- Snippets suggested a non-negative LS-VCE follow-up and difficulties detecting random-walk noise in GNSS time series, but these could not be attributed reliably to a specific source and were left out.
- No source was retrieved for the identifiability conditions of joint Q/R estimation in Sage–Husa filters. The trade-off between Q and R seen through innovations is plausible, but it is unverified.
