# C: Photometric camera models, exposure estimation and auto-exposure behaviour in VO / SLAM / RGB-D mapping, and what is known about the TUM RGB-D colour cameras

These notes were compiled on 2026-12-21 for the WP4 exposure study. The study runs splatfacto on TUM fr1/desk and fr3/long_office_household with independent per-image exposure noise of up to ±1.27 EV, added on top of the sensor's native auto-exposure (AE), which is about 0.30 EV std.

**Scope.** The notes cover photometric handling outside NeRF/3DGS rendering papers: direct VO, RGB-D fusion, Gaussian/neural SLAM, and the sensors themselves.

**Not repeated here.** These facts are already in [D_drift_correction.md §3–4](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/D_drift_correction.md>) and [3DGS trust region 可行性.md](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>):
- TUM depth scale and calibration
- colour rolling shutter (≈26.1 ms)
- colour–depth asynchrony
- the bare statement in Sturm 2012 that the colour camera has a rolling shutter and automatic exposure

**Labels.**

| Label | Meaning |
|---|---|
| **[PR]** | Peer-reviewed paper |
| **[pre]** | arXiv preprint; venue not re-verified |
| **[CODE]** | Source code, read locally from a shallow clone at the commit in the link |
| **[DOC]** | Official documentation or web page |
| **[PAT]** | Patent |
| **[SNIP]** | Known only from a search-engine summary; the page itself was not read, so treat it as weaker |
| **[PROJ]** | This project's own files |

**Method.** Papers were read from `pdftotext` extractions of the arXiv/CVF PDFs. Everything under "Inferences" is my own reasoning, including all arithmetic. It is not a claim of the sources.

**Units.** EV means log₂ units. DSO's `a` is in natural-log units: 1 nat = 1.443 EV, 1 EV = 0.693 nat.

---

## 1. DSO's affine brightness model, offline photometric calibration (Engel et al. 2016), and online calibration of auto-exposure video (Bergmann et al. 2017) and successors

### Takeaway
**The standard model.** Direct VO uses the image-formation model I = G(t·V(x)·B(x)), with response G, vignetting V, exposure time t and irradiance B.

**DSO's affine term and its priors.** DSO adds a per-frame affine brightness transfer e^(−aᵢ)(Iᵢ − bᵢ). That is 2 parameters per frame, with the gain parametrised in the log domain. Their treatment depends on calibration:
- **Exposure times known:** strong priors pull a and b to zero (code weights λ_a = 10¹², λ_b = 10⁸).
- **No calibration:** a and b are left completely free, so they absorb the unknown AE.

**DSO ablation.** Known exposure times "seem to have little effect" on accuracy. Naive brightness constancy is clearly worst.

**What joint estimation recovers.** Estimating exposure from tracked points over many frames (Bergmann) recovers only exposure *ratios*: there is a global scale gauge, plus an exponential ambiguity when the response is unknown. Accuracy is shown only as plots, never as a number in EV. The demonstrated benefit is VO accuracy close to using ground-truth calibration.

**Plausibility limits in DSO's code.** DSO's tracker rejects a frame if its brightness factor relative to the reference exceeds |ln| = 1.5 (2.16 EV) in uncalibrated mode, or if |a| > 1.2 (1.73 EV) when priors are active.

### Cited Findings
**DSO, Engel, Koltun, Cremers (TPAMI 2018) [PR]** — [DSO](https://arxiv.org/abs/1607.02565)
- **Image formation.** Iᵢ(x) = G(tᵢ V(x) Bᵢ(x)). Each frame is "photometrically correct[ed] … as very first step" via I′ᵢ := tᵢBᵢ = G⁻¹(Iᵢ)/V.
- **Residual.**
  - E_pj = Σ_{p∈N_p} w_p ‖(I_j[p′] − b_j) − (t_j e^{a_j})/(t_i e^{a_i}) (I_i[p] − b_i)‖_γ.
  - The norm is Huber.
  - w_p = c²/(c² + ‖∇Iᵢ(p)‖²) "down-weights pixels with high gradient".
  - Each point contributes |N_p| = 8 residuals.
- **Why the gain is in the log domain.** "the scalar factor e^{−a_i} is parametrized logarithmically. This both prevents it from becoming negative, and avoids numerical issues arising from multiplicative (i.e., exponentially increasing) drift."
- **Priors.**
  - "If exposure times are known, we further add a prior pulling the affine brightness transfer function to zero: E_prior := Σᵢ (λ_a aᵢ² + λ_b bᵢ²)."
  - "If no photometric calibration is available, we set tᵢ = 1 and λ_a = λ_b = 0, as in this case they need to model the (unknown) changing exposure time of the camera."
- **Known bias.** "the ML estimator for a multiplicative factor … is biased if both xᵢ and yᵢ contain noisy measurements …; causing a to drift in the unconstrained case λ_a = 0. While this generally has little effect on the estimated poses, it may introduce a bias if the scene contains only few, weak intensity variations."
- **Keyframe rule.** "If the camera exposure time changes significantly, a new keyframe should be taken". This is measured by Δa := |log(e^{a_j − a_i} t_j t_i⁻¹)|. The score is a weighted sum with the optical-flow indicators, with threshold T_kf = 1.
- **Exposure range in the data.** Fig. 3, TUM monoVO sequence with an indoor and an outdoor part, about 200 s: exposure "varies by a factor of more than 500, from 0.018 to 10.5ms".
- **Ablation** (Fig. 15, TUM monoVO; 500 runs per configuration; components disabled cumulatively):
  - Configurations: exposure off (t = 1, λ = 0); then vignette off; then response off; then a = b frozen ("brightness constancy").
  - Result: "While known exposure times seem to have little effect on the accuracy, removing vignette and response calibration does slightly decrease the overall accuracy and robustness … A naïve brightness constancy assumption (as used in many other direct approaches like LSD-SLAM or SVO) clearly performs worst, since it does not account for automatic exposure changes at all."
- **Competing methods.** LSD-SLAM and SVO "consistently fail on most of the sequences. A major reason for this is that they assume brightness constancy (ignoring exposure changes), while both real-world datasets used contain heavy exposure variations."
- **EuRoC.** "no photometric calibration or exposure times are available, hence we omit photometric image correction and set (λ_a = λ_b = 0)."
- **Known failure mode.** In the real-time setting, new frames are tracked against the second-latest keyframe: "In some rare cases – in particular during strong exposure changes – this causes initial image alignment to fail."

**DSO code [CODE, commit 7b0c99f]**
- **Default prior weights.** `setting_affineOptModeA = 1e12; setting_affineOptModeB = 1e8; //-1: fix. >=0: optimize (with prior, if > 0)` — [settings.cpp L117–120](https://github.com/JakobEngel/dso/blob/7b0c99f01d238f801c625beaff90240bcb007198/src/util/settings.cpp#L117-L120)
- **Run modes** — [main_dso_pangolin.cpp L323–345](https://github.com/JakobEngel/dso/blob/7b0c99f01d238f801c625beaff90240bcb007198/src/main_dso_pangolin.cpp#L323-L345)
  - `mode=1` ("PHOTOMETRIC MODE WITHOUT CALIBRATION"): no photometric correction; both weights set to 0, i.e. a and b free with no prior.
  - `mode=2` ("PERFECT IMAGES"): both weights set to −1, i.e. a and b fixed.
- **Initialisation of a new frame.** Its affine parameters start from the previous frame's value: `aff_last_2_l = slast->aff_g2l`, then `aff_g2l_this = aff_last_2_l` for every motion hypothesis. They are then re-optimised against the frame's pixels. — [FullSystem.cpp L284–299, L368](https://github.com/JakobEngel/dso/blob/7b0c99f01d238f801c625beaff90240bcb007198/src/FullSystem/FullSystem.cpp#L284-L299)
- **Tracking rejection** — [CoarseTracker.cpp L701–715](https://github.com/JakobEngel/dso/blob/7b0c99f01d238f801c625beaff90240bcb007198/src/FullSystem/CoarseTracker.cpp#L701-L715)
  - Rejected if |a| > 1.2 or |b| > 200 when the corresponding prior is on.
  - Rejected in the prior-free mode if the relative brightness factor to the reference has |ln| > 1.5, or |Δb| > 200.

**Engel, Usenko, Cremers 2016: "A Photometrically Calibrated Benchmark for Monocular VO" [pre]** — [TUM monoVO](https://arxiv.org/abs/1607.02555)
- **Dataset size.** 50 sequences, 105 min, about 190,000 frames, with "exposure times for each frame, and a photometric calibration including camera response and vignetting".
- **Hardware.** uEye UI-3241LE-M-GL monochrome global-shutter cameras, 1280 × 1024, recorded at 20–50 fps. Some sequences have hardware gamma enabled.
- **Response calibration.** No smoothness prior on U = G⁻¹. The data are "1000 images covering 120 different exposure times, ranging from 0.05ms to 20ms in multiplicative increments of 1.05". U(255) = 255 fixes the scale. "If only a small number of images or exposure times is available, a regularized approach will be required."
- **Vignette calibration.** More than 700 images of a planar, mostly white Lambertian wall, with a dense (non-parametric) map.
- **Motivation.** Commodity cameras "often do not allow to either read or set parameters like the exposure time"; "Most direct methods however simply assume constant exposure time".
- **Known issue.** The SDK "only allows to asynchronously query the current exposure time. Thus, in some rare cases, the logged exposure time may be shifted by one frame."

**Bergmann, Wang, Cremers: "Online Photometric Calibration of Auto Exposure Video for Realtime VO and SLAM" (RA-L 2018) [PR]** — [Bergmann et al.](https://arxiv.org/abs/1710.02081)
- **Model.**
  - O = f(e·V(x)·L), with every scene point assumed Lambertian.
  - Vignetting is a radially symmetric sixth-order polynomial, V(x) = 1 + v₁R² + v₂R⁴ + v₃R⁶, centred at the image centre (3 parameters).
  - The response is EMoR with n = 4 PCA basis functions (Grossberg & Nayar).
  - Robust Huber energy.
- **Ambiguities.** There is an "exponential ambiguity" (f(x^{1/γ}), V^γ, e^γ, L^γ), fixed by constraining the response through one point. "only the exposure ratios but not the absolute exposure times can be recovered (as the physical scale of the radiances is unknown)".
- **Tracking.** "some datasets exhibit strong exposure changes between images and, therefore, the standard KLT tracker will fail". They therefore use gain-adaptive KLT, which solves jointly for the motion and "a gain ratio between frames … using the Schur complement".
  - About 500 features with 5 × 5 patches.
  - Forward–backward consistency filtering.
- **Offline mode.** Blocks of 200 frames overlapping by 30 frames. The 20 % of residuals with the largest errors are rejected and the block is re-optimised.
- **Online mode.**
  - Exposures of the latest M = 10 frames come from a *linear* weighted least-squares problem with radiances fixed (Eq. 3).
  - Radiances are initialised to the mean observed intensity.
  - A backend refines response and vignette on 100-frame blocks, optimising only every fifth exposure.
- **Results.**
  - On 27 TUM monoVO sequences × 10 DSO runs, online calibration "significantly reduces the alignment errors compared to using no calibration, yielding similar results to using the ground truth."
  - On EuRoC "Vicon room (difficult)", which "exhibits a lot of abrupt brightness changes", it fixes DSO failures: "the affine brightness optimization provided by DSO does not work well for drastic exposure changes."
  - Exposure accuracy is shown only in figures (ICL-NUIM with synthetic disturbances; TUM monoVO sequence 50); no numeric error is stated in the text.
- **Assessment of earlier work.**
  - Kim et al. [10] used "short feature tracks … assuming that the tracks are not affected by vignetting"; their response calibration "can only be successful … if heavy exposure changes are present", and they "can not recover the vignetting".
  - Grundmann et al. use long tracks "under the additional assumption that no vignetting is present".

**Predecessors and successors**
- **Kim, Frahm, Pollefeys, ICCV 2007** [SNIP] — [listing](https://mlanthology.org/iccv/2007/kim2007iccv-joint/). Tracks features while jointly estimating the radiometric response and the exposure difference between frames. The follow-up is Kim, Gallup, Frahm, Pollefeys, CVIU 114(5):574–582, 2010 — [dblp](https://dblp.org/rec/journals/cviu/KimGFP10.html).
- **Grundmann, McClanahan, Kang, Essa, ICCP 2013** [PR, abstract only] — [Google Research](https://research.google/pubs/post-processing-approach-for-radiometric-self-calibration-of-video/). "in video the camera response function (CRF) should be regarded time variant, as it changes with scene content and exposure". Their mixture model also counteracts "white-balance changes caused by proprietary camera firmware". The abstract gives no numbers.
- **Goldman & Chen, ICCV 2005** (PAMI 2010 version) [PR] — [Goldman & Chen](https://grail.cs.washington.edu/projects/vignette/vign.iccv05.pdf). Joint estimation of response, per-image exposure (gain), vignetting and radiance from overlapping panorama images.
  - "At f/2.8, points at the corner of the image receive just 60% of the light received at the center."
  - For re-rendering, the common "ideal" exposure is the geometric mean: t_new = (Πᵢ tᵢ)^{1/N}.
- **Miao & Yamaguchi, Sensors 21(21):7048, 2021** [PR] — [Miao & Yamaguchi](https://pmc.ncbi.nlm.nih.gov/articles/PMC8587156/). Stereo direct VO with a gamma-like response; "The inverse vignetting function and exposure time ratio between neighboring frames are estimated" (r_k = t_{k+1}/t_k, solved by least squares via SVD).
  - Exposure accuracy is graphical only.
  - The KITTI gain is small: Stereo DSO t_rel 1.0093 → 0.9985 (−1.1 %), r_rel 0.0030 → 0.0027. The authors call it "not very significant".
  - The calibration adds 309.7 ms per frame.
- **Zhang, Forster, Scaramuzza, ICRA 2017** [PR] — [Zhang et al.](https://rpg.ifi.uzh.ch/docs/ICRA17_Zhang.pdf). Comparing affine compensation with photometric compensation (known response): "the affine compensation performs as good as the photometric compensation in the direct image alignment, even if the latter uses a perfect photometric response function; in the direct feature matching, however, using the photometric compensation can achieve more success matches and a better matching accuracy".

### Inferences
- **The project's noise exceeds what DSO treats as plausible.** The injected noise is up to ±1.27 EV per frame, independently, so two frames can differ by up to 2.54 EV (1.76 nat). That exceeds DSO's uncalibrated tracking bound of |ln ratio| ≤ 1.5 nat (2.16 EV) and its calibrated bound |a| ≤ 1.2 nat (1.73 EV). DSO treats changes that large as tracking failure, so the injected degradation is harsher than the AE a direct-VO system is designed for. Even if the noise is uniform, its std is about 0.73 EV, which is 2.4× the native 0.30 EV.
- **DSO's two regimes map onto splatfacto's per-image gain.**
  - *Prior to zero* fits when the exposure is known or believed constant.
  - *Free with no prior* fits when it is unknown.
  - In both regimes DSO only ever uses *relative* factors (t_j e^{a_j})/(t_i e^{a_i}). The absolute level is a gauge.
- **Gauge-fixing options in the literature** for a per-image gain learned jointly with scene colour:
  - prior toward 0 (DSO, known exposure)
  - prior toward unity gain with σ_g = 0.1 (Brown & Lowe, §5)
  - a reference frame fixed at a = b = 0 (Splat-SLAM, VGGT-GS variant; §2)
  - the geometric mean of exposures, i.e. zero-mean log-gain (Goldman)

  The project's zero-mean log-gain constraint is the Goldman choice. DSO's note that an unconstrained multiplicative factor drifts when both sides are noisy is the same problem VGGT-GS calls the "common-darkening ambiguity" (§2).
- **Applying Bergmann-style calibration offline to TUM is feasible but limited.**
  - The KLT, linear-exposure solve and EMoR + 3-parameter vignette setup does not need exposure metadata.
  - It inherits the Lambertian assumption and the global scale gauge.
  - It still needs each frame's own pixels, so it does not solve the held-out prediction problem (§5).

### Gaps
- No source found gives a *numeric* accuracy, in EV or %, for exposure ratios estimated from tracked points on real AE video. Bergmann et al. and Miao & Yamaguchi show plots only.
- Kim et al. 2007 and 2010 were not read in full; only the listing and Bergmann's summary were used.
- Online photometric calibration in VO from 2022 onward did not surface in the one search spent on it.

---

## 2. Exposure handling in RGB-D fusion / SLAM and in Gaussian / neural SLAM

### Takeaway
**Classical RGB-D systems do not model exposure.**
- BundleFusion and BAD SLAM make the photometric term robust instead: luminance gradients, or gradient magnitudes with σ_p = 1/180.
- ElasticFusion uses raw intensity differences and moving-average surfel colours. Its live OpenNI2 driver switches AE and AWB **on** by default.

**Gaussian/neural SLAM systems that do model exposure use one of three families**, always applied to the rendered colour before the loss:

| Model | Parameters | Systems |
|---|---|---|
| Scalar affine per frame or keyframe, exp(a)·Î + b | 2 | MonoGS, Splat-SLAM, LoopSplat (enabled for ScanNet only), GauS-SLAM, VGGT-GS SLAM, arXiv 2601.00705; VarSplat for loop registration |
| 3×4 colour affine per keyframe | 12 | HI-SLAM2 |
| 8-D per-image latent fed to a shared MLP that outputs a 3×3 + 3 affine | 12 outputs | Point-SLAM (enabled on ScanNet) |

**Systems with no exposure model:** SplaTAM, Gaussian-SLAM, GS-ICP SLAM and Photo-SLAM, confirmed by grep of both paper and code.

**Evidence of effect on TUM.** The only TUM ablation found is VGGT-GS: ATE 3.04 → 3.13 cm without the affine term. No PSNR ablation on TUM was found.

**Evaluation conventions differ.**
- MonoGS scores non-keyframes with no exposure applied (neutral), as this project does.
- Splat-SLAM scores keyframes using each keyframe's own optimised exposure.

### Cited Findings
**Classical RGB-D**
- **BundleFusion (Dai et al., TOG 2017) [PR].** "For the dense photo-consistency term, we evaluate the error on the gradient ∇Iᵢ of the luminance of Cᵢ to gain robustness against lighting changes". Live capture is 30 Hz from a Structure Sensor plus iPad. — [BundleFusion](https://arxiv.org/abs/1604.01093)
- **BAD SLAM (Schöps et al., CVPR 2019) [PR]** — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
  - The photometric residual compares a per-surfel descriptor that "should be robust against photometric changes": "We use simple intensity gradient magnitudes". Each residual samples the surfel centre and 2 boundary points (Eq. 4).
  - The photometric σ_p is "empirically set … to 1/180 (for intensities in [0, 1])", because reflections and illumination changes "are hard to model mathematically".
  - Odometry: "For robustness against illumination changes, we use intensity gradients rather than pixel intensities for tracking."
  - Their benchmark uses synchronized global-shutter cameras; "No white balancing is used."
- **BAD SLAM live-input code [CODE, commit c66bdc8]** — [bad_slam_config.h L328–363](https://github.com/ETH3D/badslam/blob/c66bdc841658cc04f9feae229c746b32f4284102/applications/badslam/src/badslam/bad_slam_config.h#L328-L363)
  - The Structure Core visible camera uses a **fixed** exposure, default 0.016 s.
  - The Azure Kinect RGB exposure defaults to 0 = auto ("default is 8000us, 0 is auto-exposure").
- **ElasticFusion (Whelan et al., RSS 2015) [PR].** Tracking minimises "the photometric error (intensity difference) between pixels". Surfels store colour c ∈ ℕ³ and follow Keller et al.'s fusion, "where surfel colours follow the same moving average scheme". The paper does not mention exposure. — [ElasticFusion](http://www.roboticsproceedings.org/rss11/p01.pdf)
- **ElasticFusion code [CODE, commit e3b1a7e]**
  - On start, the OpenNI2 interface calls `setAutoExposure(true); setAutoWhiteBalance(true)`, via `getCameraSettings()->setAutoExposureEnabled` and `->setAutoWhiteBalanceEnabled`. — [OpenNI2Interface.cpp L128–129, L230–236](https://github.com/mp3guy/ElasticFusion/blob/e3b1a7e742d64c0d326f97c9b713c03ac77214f7/Tools/OpenNI2Interface.cpp#L128-L129)
  - A live-capture GUI toggle "ui.Auto Settings" (default `true`) switches both together. — [GUI.h L127–131](https://github.com/mp3guy/ElasticFusion/blob/e3b1a7e742d64c0d326f97c9b713c03ac77214f7/Tools/GUI.h#L127-L131); [LiveLogReader.cpp L128–131](https://github.com/mp3guy/ElasticFusion/blob/e3b1a7e742d64c0d326f97c9b713c03ac77214f7/Tools/LiveLogReader.cpp#L128-L131)

**Gaussian / neural SLAM**
- **MonoGS (Matsuki et al., CVPR 2024) [PR].** "We further optimise affine brightness parameters for varying exposure and penalise non-edge or low-opacity pixels." — [MonoGS](https://arxiv.org/abs/2312.06741)
- **MonoGS code [CODE, commit 6c9254c]**
  - Each camera has scalar `exposure_a`, `exposure_b`, each a 1-element tensor initialised to 0.0 and shared across RGB. — [camera_utils.py L56–61](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/camera_utils.py#L56-L61)
  - Both are optimised with Adam at lr 0.01, in per-frame tracking and in keyframe-window mapping. — [slam_frontend.py L147–159](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/slam_frontend.py#L147-L159); [slam_backend.py L457–470](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/slam_backend.py#L457-L470)
  - Applied as `exp(a)·render + b` in the tracking and mapping losses, except in the initialisation mapping step. — [slam_utils.py L56–60, L90–98](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/slam_utils.py#L56-L60)
  - When new Gaussians are coloured from a keyframe, the *same forward* transform `exp(a)·I + b` is applied to the GT image, followed by a clamp. — [gaussian_model.py L107–110](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/gaussian_splatting/scene/gaussian_model.py#L107-L110). My reading: this is not the inverse of the loss-side transform, so it is consistent only when a ≈ b ≈ 0.
  - Grep found no copying of the previous frame's exposure into a new frame.
  - **Evaluation** renders every 5th frame, `if idx in kf_indices: continue`, with **no exposure applied**. — [eval_utils.py L116–160](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/eval_utils.py#L116-L160)
- **Splat-SLAM (Sandström et al., 2024) [pre]** — [Splat-SLAM](https://arxiv.org/abs/2405.16544)
  - "Inspired by [MonoGS], we further use exposure compensation by optimizing an affine transformation for each keyframe": the loss uses (a_k C_k + b_k) against C_gt (Eq. 11).
  - "By default, MonoGS does not evaluate the rendering error on the mapped keyframes nor implement the exposure compensation during rendering evaluation. To compare our results fairly to MonoGS, we implement these details".
- **Splat-SLAM code [CODE, commit 16b0667]**
  - The first mapping frame "is reference for exposure" and is never compensated.
  - Other keyframes use exp(a)·render + b, with a and b learned by Adam at lr 0.01.
  - Evaluation runs on keyframes and applies each keyframe's optimised exposure for k > 0.
  - Links: [mapper.py L591–592](https://github.com/google-research/Splat-SLAM/blob/16b0667a44a3e00b2c14ebc43f92ad6b762d257e/src/mapper.py#L591-L592); [mapper.py L1097–1110](https://github.com/google-research/Splat-SLAM/blob/16b0667a44a3e00b2c14ebc43f92ad6b762d257e/src/mapper.py#L1097-L1110); [eval_utils.py L95–99](https://github.com/google-research/Splat-SLAM/blob/16b0667a44a3e00b2c14ebc43f92ad6b762d257e/src/utils/eval_utils.py#L95-L99)
- **HI-SLAM2 (IEEE T-RO, DOI 10.1109/TRO.2025.3626627) [PR]** — [HI-SLAM2](https://arxiv.org/abs/2411.17982)
  - "Real-world captures exhibit varying exposures across different views due to illumination changes and view-dependent reflectance".
  - "we address this challenge by optimizing per-keyframe exposure parameters through a 3×4 affine transformation matrix": Î′ = A·Î + b, with a 3×3 matrix A and a 3×1 bias b.
  - These parameters are used only in the offline refinement, "jointly optimized alongside camera poses and scene geometry", with Adam.
- **Point-SLAM (Sandström et al., ICCV 2023) [PR]** — [Point-SLAM](https://arxiv.org/abs/2304.04278)
  - "we learn a per-image latent vector which is fed as input to an exposure MLP … shared between frames … It outputs an affine transformation (3×3 matrix and 3×1 translation)".
  - The latent is 8-D, with one hidden layer of 128 units and softplus; both are optimised in tracking and mapping.
  - The paper activates this module on ScanNet.
- **LoopSplat (Zhu et al., 3DV 2025) [PR]** — [LoopSplat](https://arxiv.org/abs/2408.10154)
  - For 3DGS loop registration: "we optimize the camera pose parameters … and the exposure coefficients for selected viewpoints because the exposure of renders in different submaps can differ".
  - Tab. B.2 gives lr_exposure = 0.1 for Replica, TUM, ScanNet and ScanNet++.
- **LoopSplat code [CODE, commit 676e18f]**
  - `enable_exposure: False` for `TUM_RGBD`, `Replica` and `scannetpp`; `True` for `ScanNet`. — [tum_rgbd.yaml L35](https://github.com/GradientSpaces/LoopSplat/blob/676e18f950b2de6be39525a613120712b67768bb/configs/TUM_RGBD/tum_rgbd.yaml#L35); [scannet.yaml L35](https://github.com/GradientSpaces/LoopSplat/blob/676e18f950b2de6be39525a613120712b67768bb/configs/ScanNet/scannet.yaml#L35)
  - When enabled, scalar a and b are re-initialised to 0 for every tracked frame and applied as clamp(exp(a)·render + b). — [tracker.py L82–83, L147–151](https://github.com/GradientSpaces/LoopSplat/blob/676e18f950b2de6be39525a613120712b67768bb/src/entities/tracker.py#L147-L151)
- **VarSplat (Tran & Košecká, 2026) [pre].** In loop registration, "We optimize the relative pose and per-view exposure coefficients for the selected viewpoints". Evaluated on TUM RGB-D, Replica and ScanNet. — [VarSplat](https://arxiv.org/abs/2603.09673)
- **GauS-SLAM (Su et al., 2025) [pre]** — [GauS-SLAM](https://arxiv.org/abs/2505.01934)
  - "we employ a simple linear compensation method by introducing learnable compensation coefficients a, b for each frame": I = aI + b.
  - Limitation: "GauS-SLAM, similar to other Gaussian-based algorithms, exhibits significant sensitivity to motion blur and exposure variations. This limitation leads to suboptimal tracking performance on … TUM-RGBD and ScanNet".
- **arXiv 2601.00705 [pre].** v1 is titled "RGS-SLAM: Robust Gaussian Splatting SLAM with One-Shot Dense Initialization"; the current PDF is "Rethinking Densification in Gaussian SLAM: A Stationary Sampling Perspective". Its photometric losses include "an affine brightness model g_I(·) + b to account for exposure variation", where "g_I and b_I model exposure variation". — [arXiv 2601.00705](https://arxiv.org/abs/2601.00705)
- **VGGT-GS SLAM (Han et al., 2026) [pre]** — [VGGT-GS SLAM](https://arxiv.org/abs/2609.19628)
  - "Following DSO [23], we compensate exposure changes with Îᵢ(p) = exp(aᵢ)Iᵢ(p) + bᵢ", with per-frame parameters in joint BA.
  - "To address the common-darkening ambiguity between unconstrained exposure and learnable colors, an exposure-stabilized variant fixes a₁ = b₁ = 0 during local BA as a brightness reference … [and] freezes all estimated exposure parameters" during map refinement. The headline results use the unconstrained version.
  - Ablation on the TUM Freiburg-1 sequences: ATE RMSE 0.0304 m (full) vs **0.0313 m without the affine term**.
  - Novel-view synthesis (NVS) is evaluated on "every fifth frame, excluding mapping keyframes".
- **No exposure model found** by grepping the paper text and the code for "exposure":
  - SplaTAM — [paper](https://arxiv.org/abs/2312.02126), [code](https://github.com/spla-tam/SplaTAM)
  - Gaussian-SLAM — [paper](https://arxiv.org/abs/2312.10070), [code](https://github.com/VladimirYugay/Gaussian-SLAM)
  - GS-ICP SLAM — [paper](https://arxiv.org/abs/2403.12550), [code](https://github.com/Lab-of-AI-and-Robotics/GS_ICP_SLAM)
  - Photo-SLAM — [paper](https://arxiv.org/abs/2311.16728), [code](https://github.com/HuajianUP/Photo-SLAM). Its RealSense example only toggles `RS2_OPTION_ENABLE_AUTO_EXPOSURE` or sets manual exposure 150.
- **No exposure mention in the paper text** (code not checked): GLORIE-SLAM ([2403.19549](https://arxiv.org/abs/2403.19549)), GO-SLAM ([2309.02436](https://arxiv.org/abs/2309.02436)), NICER-SLAM ([2302.03594](https://arxiv.org/abs/2302.03594)), VINGS-Mono ([2501.08286](https://arxiv.org/abs/2501.08286)), 2DGS RGB-D SLAM ([2506.00970](https://arxiv.org/abs/2506.00970)).

### Inferences
- **Gradient terms are not fully exposure-invariant.** BundleFusion's and BAD SLAM's gradient terms are invariant to an additive offset but still scale with a multiplicative gain. A 2^0.3 ≈ 1.23 gain changes gradient magnitudes by 23 %. They are robust to AE (Huber, σ_p) rather than invariant to it.
- **Moving-average colour fusion sets the map colour to the linear mean of the observers' exposures.** ElasticFusion and Keller-style surfels have no exposure model, so the "neutral" map is the arithmetic-mean exposure of the observing frames, not the geometric mean.
- **The affine models in Gaussian/neural SLAM differ along three axes:**

  | Axis | Variants |
  |---|---|
  | Dimension | Scalar gain + offset (2 params) vs per-channel colour matrix (12 params; HI-SLAM2, Point-SLAM). The 12-parameter form can absorb white-balance shifts, which matter if Kinect AWB was on (§4). |
  | Where it is learned | Every tracked frame (MonoGS, GauS-SLAM, LoopSplat) vs keyframes only (Splat-SLAM, HI-SLAM2) |
  | Gauge anchoring | Free, initialised at 0 (MonoGS, LoopSplat, GauS-SLAM) vs a reference frame (Splat-SLAM; VGGT-GS variant) |

  None uses a temporal-smoothness prior between frames.
- **Evaluation convention.** MonoGS's NVS code is the closest published analogue of this project's scoring: held-out non-keyframes, neutral appearance, no exposure prediction. Splat-SLAM's keyframe evaluation uses exposures fitted to the evaluated frames' own pixels, which is the pixel-leaking convention to avoid. Reported PSNR numbers from the two conventions are not comparable.
- **Expected size of the effect.** The only quantitative TUM ablation (VGGT-GS) shows a 3 % ATE effect. Exposure compensation in SLAM is usually justified by robustness, not by large accuracy gains. Its effect on PSNR is unreported.

### Gaps
- No PSNR or SSIM ablation of exposure compensation on TUM fr1/fr3 was found in any Gaussian/neural SLAM paper.
- KinectFusion's and BundleFusion's colour integration into the TSDF was not verified.
- GauS-SLAM's and 2601.00705's exposure parametrisation was not checked in code (per channel? exp(a)?).
- No exposure-aware Gaussian SLAM with temporal priors on gains or with photometric calibration (response/vignetting) was found.

---

## 3. Temporal behaviour of real auto-exposure: rates of change, smoothness, abrupt jumps, and whether a temporal-smoothness prior on per-frame gains is justified

### Takeaway
**AE controllers are smooth by design.** They converge to a luma or illuminance target over several frames, with smoothing and holding times of about 1 s.

**Field reports still show large and sometimes abrupt changes:**
- the exposure ratio exceeds 500× across an indoor/outdoor sequence;
- "abrupt brightness changes" on EuRoC;
- built-in AE that "could change significantly when the position of the camera changed very little";
- a logged exposure that can be off by one frame.

**For TUM fr1 specifically**, the project's learned gains have 0.30 EV std and a lag-1 autocorrelation of 0.95. That is strongly smooth.

**Consequence.** A temporal-smoothness prior is justified for the *native* AE component, preferably robust rather than quadratic, but **not** for the injected component. That component is i.i.d. per frame by construction.

### Cited Findings
- **Range over a sequence.** Exposure varied "by a factor of more than 500, from 0.018 to 10.5ms" over a roughly 200 s TUM monoVO sequence with indoor and outdoor parts. — [DSO, Fig. 3](https://arxiv.org/abs/1607.02565)
- **Built-in AE vs controlled AE** (Zhang, Forster, Scaramuzza 2017) — [Zhang et al.](https://rpg.ifi.uzh.ch/docs/ICRA17_Zhang.pdf)
  - Setup: three MatrixVision Bluefox cameras (752 × 480) ran built-in AE, fixed exposure, and their gradient-based controller in 12 indoor/outdoor HDR environments.
  - "the exposure time variation of the built-in auto-exposure and that of our method have a similar trend. However, our method is more stable. During the test, we often observed that the exposure time of the auto-exposure could change significantly when the position of the camera changed very little".
  - Controller trade-off: "a large γ will make the exposure control more responsive but tend to overshoot, and a small one will have a smoother but slower behavior".
  - Conventional controllers use "heuristics based on image statistics, such as the mean intensity value and the intensity histogram".
- **Abrupt changes break standard tracking.** "some datasets exhibit strong exposure changes between images and, therefore, the standard KLT tracker will fail". EuRoC "Vicon room (difficult)" "exhibits a lot of abrupt brightness changes". — [Bergmann et al.](https://arxiv.org/abs/1710.02081)
- **DSO failure mode.** Rare tracking failures occur "in particular during strong exposure changes". — [DSO](https://arxiv.org/abs/1607.02565)
- **Exposure logs can be one frame off.** "the logged exposure time may be shifted by one frame" (asynchronous SDK query). — [TUM monoVO](https://arxiv.org/abs/1607.02555)
- **TUM VI (Schubert et al., IROS 2018).** "The relation of these measurements [illuminance from a TSL2561 light sensor] and the exposure times which are selected by the camera's auto exposure is approximately inversely proportional". The authors fit this law and use it to set both cameras' exposure: "results … are visually satisfying, but short video segments may be challenging". — [TUM VI](https://arxiv.org/abs/1804.06120)
- **Intel patent US9591195B2** (2014 priority, "Platform architecture for accelerated camera control algorithms") [PAT]. The AEC aims to "provide a smooth change in brightness over a sequence of consecutive frames" via "a set of exposure values converging from a first exposure to a second exposure", planned "for frame N through frame N+M". — [US9591195B2](https://patents.google.com/patent/US9591195B2/en)
- **Qualcomm patent US8659670B2** (2009 priority, "Motion information assisted 3A techniques") [PAT] — [US8659670B2](https://patents.google.com/patent/US8659670B2/en)
  - "the exposure convergence holding time 270 is about one second to prevent minor disturbances".
  - While panning, it "may be reduced by 40-60% of normal", and the exposure step size is increased "based on the panning speed".
- **Micron/Aptina SOC sensors of the MT9x112 family** [SNIP]. The AE unit adjusts gain and shutter width to maintain a user-defined luma target, with time-averaged luma measurements. This describes the MT9V112 register documentation, not verified for the MT9M112. — [MT9V112 doc](https://marcan.st/transf/mt9v112.pdf)
- **Response and white balance drift in video.** The CRF "changes with scene content and exposure", and firmware white-balance changes occur. — [Grundmann et al. 2013](https://research.google/pubs/post-processing-approach-for-radiometric-self-calibration-of-video/)
- **This project, TUM fr1 [PROJ].** "clean 上 so3_exp_linear 学到的增益标准差 0.30 EV，相邻帧自相关 0.95", i.e. on clean data the learned gains have std 0.30 EV and lag-1 autocorrelation 0.95. After removing this native component, the estimation error is 0.06 EV. — [HANDOFF.md L116](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)

### Inferences
- **The native AE behaves like a strongly correlated AR(1) process.** Treating the fr1 native AE as AR(1) with σ = 0.30 EV and ρ = 0.95 per training-frame step:
  - first differences have std 0.30·√(2(1−ρ)) ≈ **0.095 EV per step**;
  - the correlation length is −1/ln ρ ≈ **19.5 steps**.

  If the training frames are spaced k raw frames apart, the per-raw-frame values follow from that spacing, which I did not check. This is consistent with a rate-limited controller that has holding times of about 1 s (about 30 frames at 30 Hz).
- **The injected noise has no temporal structure.** If it is uniform on ±1.27 EV, its std is 0.73 EV and frame-to-frame differences have std ≈ 1.04 EV. That is about 11× the native first-difference std. Neighbours carry no information about a frame's injected component.
- **Use a heavy-tailed smoothness prior.** Abrupt AE jumps exist (Zhang; EuRoC). A smoothness prior on native gains should be Huber, Student-t, or allow breakpoints, not purely quadratic, so that a real jump (e.g. the camera turning toward a window) is not smeared over about 20 frames.
- **Smoothing must be in log space.** AE compensates illuminance roughly inversely (TUM VI), so log-gain is the natural domain for smoothing.

### Gaps
- No Kinect-v1 or Xtion-specific AE time constant, step limit or metering law was found. The MT9M112 register map was not retrieved; the claim that the Kinect RGB sensor is an MT9M112 rests only on the PrimeSense SDK enum in §4.
- No published distribution of frame-to-frame exposure ratios for any AE dataset was found. TUM monoVO and TUM VI ship per-frame exposures that could be analysed, but this was not done.

---

## 4. TUM RGB-D specifics: auto-exposure and white balance in the recordings, per-frame exposure metadata, and known photometric issues on fr1 and fr3

### Takeaway
**Auto-exposure was on.** TUM's own paper says the Kinect "automatically chooses the exposure time depending on the scene illumination".

**There was no way to turn AE or AWB off.** The 2011 recording stack (ROS Diamondback `openni_camera`, OpenNI 1) exposed no exposure, gain or white-balance controls. So AE, and very probably AWB, ran at the sensor's defaults; no source explicitly confirms AWB.

**There is no per-frame exposure metadata.** The ROS-bag topics are images, camera_info, accelerometer (`/imu`), `/tf` and mocap only. Kinect hardware does expose the shutter width in a CMOS register, readable with libfreenect, but the driver used did not publish it.

**The two sequences use different sensors.** fr1/desk comes from the fr1 Kinect; fr3/long_office_household comes from an **Asus Xtion**. Colour pipelines and AE may therefore differ between the two scenes.

**What papers report.** Papers attribute TUM's photometric difficulty to "exposure variations and motion blur", but none quantify the exposure variation. LoopSplat ships with exposure compensation off for TUM.

### Cited Findings
- **Sturm et al. 2012 [PR]** — [Sturm et al. 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf)
  - "All data was recorded at full resolution (640×480) and full frame rate (30 Hz) of the Microsoft Xbox Kinect sensor on a Linux laptop running Ubuntu 10.10 and ROS Diamondback … To access the color and depth images, we used the openni camera package in ROS".
  - On the rolling shutter: "As the Kinect automatically chooses the exposure time depending on the scene illumination, the strength of this effect can vary significantly in some of the sequences in the dataset."
  - The paper says nothing about white balance.
- **ROS Diamondback `openni_camera` documentation [DOC]** — [openni_camera (diamondback)](<https://whiteoak.umd.edu/roswiki/openni_camera(2f)diamondback.html>)
  - Dynamic-reconfigure parameters: image mode (Kinect: SXGA 15 Hz, VGA 30 Hz), debayering, depth mode, `depth_registration`, `depth_time_offset`, `image_time_offset`.
  - No exposure, gain or white-balance parameter exists.
  - "debayering: Only valid for Kinect, since Primesense device streams uses YUV."
  - The Diamondback API was deprecated as of Fuerte.
- **ROS Answers, 2011 [SNIP]** (the page now redirects to Robotics StackExchange, which refused fetching). The OpenNI API offered very limited access to camera properties, and the answerer knew of no way to change RGB exposure, gain or white balance through OpenNI. The answer pointed to libfreenect, whose developers had accessed the colour CMOS registers. — [ROS Answers #10207](https://answers.ros.org/question/10207/auto-white-balance-with-openni)
- **Later `openni2_camera` driver [SNIP].** It exposes `auto_exposure` and `auto_white_balance` via dynamic reconfigure. — [openni2_camera](https://index.ros.org/p/openni2_camera)
- **libfreenect [CODE, commit 09a1f09]**
  - Flags are "values written to the CMOS register": `FREENECT_AUTO_EXPOSURE = 1 << 14`, `FREENECT_AUTO_FLICKER = 1 << 7`, `FREENECT_AUTO_WHITE_BALANCE = 1 << 1`, `FREENECT_RAW_COLOR = 1 << 4`. — [libfreenect.h L110–121](https://github.com/OpenKinect/libfreenect/blob/09a1f098040d00e6070c18174904547ec31d2774/include/libfreenect.h#L110-L121)
  - The documented recipe for a static 33.333 ms exposure first turns off AE, auto-flicker **and** AWB. — [libfreenect.h L680–700](https://github.com/OpenKinect/libfreenect/blob/09a1f098040d00e6070c18174904547ec31d2774/include/libfreenect.h#L680-L700)
  - `freenect_get_exposure` reads CMOS register `0x0009` (shutter width) and converts it to µs. — [flags.c L96–146](https://github.com/OpenKinect/libfreenect/blob/09a1f098040d00e6070c18174904547ec31d2774/src/flags.c#L96-L146)
- **PrimeSense PS1080 SDK header** (shipped inside libfreenect's OpenNI2 driver) [CODE]. The image-CMOS enum lists `XN_IMAGE_CMOS_MT9M112 = 1`, `MT9D131 = 2`, `MT9M114 = 3`, and the depth CMOS `MT9M001`. — [PS1080.h L419–431](https://github.com/OpenKinect/libfreenect/blob/09a1f098040d00e6070c18174904547ec31d2774/OpenNI2-FreenectDriver/extern/OpenNI-Linux-x64-2.2.0.33/Include/PS1080.h#L419-L431)
- **MT9M112 datasheet listing [SNIP].** A 1/4-inch 1.3 MP SOC whose image-flow processor provides "Auto exposure, Auto white balance, Flicker detect/avoid". — [chipfind MT9M112](https://chipfind.net/datasheet/html/micron/mt9m112.html)
- **TUM file-format page [DOC].** It lists the bag topics: `/camera/depth/camera_info`, `/camera/depth/image`, `/camera/rgb/camera_info`, `/camera/rgb/image_color`, `/imu` ("accelerometer data from the Kinect"), `/tf` (mocap ground truth and frame transforms), plus mono images and point clouds. No exposure or gain topic is listed. — [TUM file formats](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats)
- **TUM download page [DOC]** — [TUM download](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download)
  - fr1/desk: "several sweeps over four desks in a typical office environment".
  - fr3/long_office_household: "The Asus Xtion sensor was moved along a large round through a household and office scene with much texture and structure. The end of the trajectory overlaps with the beginning so that there is a large loop closure."
- **TUM monoVO paper on TUM RGB-D.** The sequences "contain strong motion blur and rolling-shutter artifacts … Sequences are pre-rectified, the raw sensor data is not available." — [Engel et al. 2016](https://arxiv.org/abs/1607.02555)
- **BAD SLAM, Table 1.** TUM RGB-D has real data and RGB-D, but not global shutter and not synchronized cameras; the IMU is accelerometer only. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **GauS-SLAM.** It cites "challenging factors such as exposure variations and motion blur in the TUM-RGBD and ScanNet datasets", and its suboptimal TUM tracking is attributed to "sensitivity to motion blur and exposure variations". — [GauS-SLAM](https://arxiv.org/abs/2505.01934)
- **LoopSplat's released TUM config** sets `enable_exposure: False`. — [tum_rgbd.yaml](https://github.com/GradientSpaces/LoopSplat/blob/676e18f950b2de6be39525a613120712b67768bb/configs/TUM_RGBD/tum_rgbd.yaml#L35)
- **This project, TUM fr1 [PROJ].** Native AE: learned-gain std 0.30 EV, lag-1 autocorrelation 0.95. — [HANDOFF.md L116](<F:/ETH/Vision Algorithm/3DGS/HANDOFF.md>)

### Inferences
- **AWB was probably also on.** The recording driver offered no AE or AWB control, and the sensor family's on-chip processor implements both (libfreenect exposes both as register bits). So the fr1 images were probably captured with AWB running as well as AE. A scalar gain model then cannot absorb chromatic drift; a per-channel gain or 3×3 colour transform (HI-SLAM2, Point-SLAM style) would. This is unverified: whether the per-channel residuals of the project's scalar-gain fits drift over time is the empirical test.
- **The "native AE" estimate may contain more than exposure.** The Kinect streams Bayer, debayered on the host by the ROS driver (with a selectable algorithm); PrimeSense devices like the Xtion stream YUV. fr1 and fr3 therefore went through different colour pipelines, so native photometric statistics (0.30 EV on fr1) should not be assumed for fr3. Because the response curve is time-varying (Grundmann), part of the native "exposure" variation may be non-linear, i.e. not pure gain.
- **Exposure and motion artefacts are coupled.** Exposure time changes the rolling-shutter and blur strength (Sturm), so the AE gain correlates with motion-blur and rolling-shutter severity in the same frames. Dark (high-gain) frames are also the blurrier ones.
- **True exposures cannot be recovered after the fact.** Recovering them would need re-recording with libfreenect register reads. Anything else is estimation (§1 and §5).

### Gaps
- No source states explicitly whether AWB was on during the TUM recordings, or what Xtion firmware and driver settings fr3 used. fr3 postdates the IROS 2012 paper, and its recording stack is undocumented in the sources found.
- No paper was found that quantifies exposure variation in fr1/desk or fr3/long_office_household. The project's own 0.30 EV is the only figure.
- The Kinect RGB sensor's part number (MT9M112) could not be confirmed from a teardown; the OpenKinect hardware wiki timed out.

---

## 5. Estimating a held-out frame's exposure without its pixels: from temporal neighbours, spatial neighbours or scene statistics

### Takeaway
**VO and SLAM never need this,** because every tracked frame's exposure is estimated from its own pixels:
- DSO initialises it from the previous frame, then re-optimises;
- Bergmann et al. solve a linear least-squares problem per new frame;
- panorama gain compensation (Brown & Lowe; Goldman) solves jointly over overlaps.

**Published evaluation protocols either skip the problem or leak pixels.** MonoGS renders held-out non-keyframes with neutral exposure; Splat-SLAM scores keyframes with their own fitted exposure.

**No published accuracy for a pixel-free exposure predictor was found.** The literature does supply three ingredients:
- the smoothness of native AE;
- the AE control law (exposure ∝ 1/illuminance, or a luma target), which can be evaluated on a *neutral rendering* at the held-out pose;
- overlap-based gain models with a gauge.

**What my model calculation shows** (under stated assumptions):
- Averaging the two nearest training gains *must* fail under i.i.d. injected noise. It gives 0.52 EV error versus 0.30 EV for predicting zero.
- A smoother that models the noise variance can still beat zero, at about 0.18 EV.

### Cited Findings
- **DSO.** A new frame's affine parameters start from the previous frame (`aff_g2l_this = aff_last_2_l`) and are then optimised on the frame's pixels. A constant-brightness motion prior is the only temporal model. — [FullSystem.cpp L284–299, L368](https://github.com/JakobEngel/dso/blob/7b0c99f01d238f801c625beaff90240bcb007198/src/FullSystem/FullSystem.cpp#L284-L299)
- **Bergmann et al.** Online exposure for the newest M = 10 frames comes from a weighted *linear* least-squares problem, with tracked-point radiances fixed and initialised "with the average output intensities of the tracked points". This requires the frame's own tracked intensities. — [Bergmann et al.](https://arxiv.org/abs/1710.02081)
- **Brown & Lowe (IJCV 2007) [PR]: gain compensation from overlaps** — [Brown & Lowe](https://www.cs.ubc.ca/~lowe/papers/07brown.pdf)
  - e = ½ Σᵢ Σⱼ N_ij ((gᵢ Ī_ij − gⱼ Ī_ji)²/σ_N² + (1 − gᵢ)²/σ_g²), where Ī_ij is the mean of image i over its overlap with j.
  - Using the mean "gives some robustness to outliers, which might arise due to small misregistrations".
  - The prior exists because "g = 0 is an optimal solution". They choose "σ_N = 10.0, (I ∈ {0..255}) and σ_g = 0.1"; the problem is quadratic and solved in closed form.
- **Goldman & Chen.** A common output exposure for the whole set uses "the geometric mean of the individual exposures". — [Goldman & Chen](https://grail.cs.washington.edu/projects/vignette/vign.iccv05.pdf)
- **TUM VI.** AE exposure is "approximately inversely proportional" to measured illuminance; a least-squares fit of this law predicts the next exposure from the light sensor alone, without image pixels. — [TUM VI](https://arxiv.org/abs/1804.06120)
- **AE heuristics.** Conventional AE tracks "the mean intensity value and the intensity histogram". — [Zhang et al. 2017](https://rpg.ifi.uzh.ch/docs/ICRA17_Zhang.pdf). Micron SOC AE keeps a "user-defined luma target" [SNIP]. — [MT9V112 doc](https://marcan.st/transf/mt9v112.pdf)
- **Evaluation conventions in Gaussian SLAM**
  - MonoGS evaluates every 5th non-keyframe with no exposure applied. — [eval_utils.py](https://github.com/muskie82/MonoGS/blob/6c9254c319d8bff5caeef65259e6bb0941a9b9f6/utils/eval_utils.py#L116-L160)
  - Splat-SLAM evaluates keyframes with their own optimised exposure; the first keyframe is the reference. — [eval_utils.py](https://github.com/google-research/Splat-SLAM/blob/16b0667a44a3e00b2c14ebc43f92ad6b762d257e/src/utils/eval_utils.py#L95-L99)
  - VGGT-GS evaluates "every fifth frame, excluding mapping keyframes", without stating how exposure is set for those frames. — [VGGT-GS SLAM](https://arxiv.org/abs/2609.19628)
- **Limits of temporal prediction.** Built-in AE "could change significantly when the position of the camera changed very little". — [Zhang et al. 2017](https://rpg.ifi.uzh.ch/docs/ICRA17_Zhang.pdf)

### Inferences
**Model calculation (mine), done in pure Python.**
- *Model.* The native log₂ exposure xₜ is AR(1), with σ = 0.30 EV and ρ = 0.95 per training-frame step, taken from HANDOFF. A training gain is yⱼ = xⱼ + nⱼ, where nⱼ is i.i.d. with std s_n.
- *Set-up.* The held-out frame sits midway between two training frames, with 40 training frames on each side. The table gives the RMS error of the predicted native exposure.

| Injected/est. noise s_n per training gain | Predict 0 (neutral) | Mean of 2 nearest training gains | Optimal linear smoother (GP/Kalman, knows σ, ρ, s_n) |
|---|---|---|---|
| 0.06 EV (clean: estimation error only) | 0.300 | 0.064 | 0.061 |
| 0.20 EV | 0.300 | 0.149 | 0.099 |
| 0.40 EV | 0.300 | 0.287 | 0.138 |
| 0.73 EV (uniform ±1.27 EV) | 0.300 | **0.518** | **0.181** |

- *Sensitivity to ρ.* At s_n = 0.73 the smoother floor is 0.210 / 0.181 / 0.146 EV for ρ = 0.90 / 0.95 / 0.98.
- *Reading.* This reproduces the project's observation that interpolation helps on clean data and fails under injection. Interpolation transfers half the neighbours' injected variance (0.73²/2) into the prediction. A smoother that averages about 2 × 20 frames with the right weights still beats neutral, but only by about 0.12 EV.
- *Caveats.* The model assumes Gaussian noise, a held-out frame between training frames, and that the autocorrelation was measured at training-frame spacing. It also assumes the held-out GT images carry only native AE. **If the held-out GT frames were themselves perturbed by independent per-frame noise, no pixel-free predictor could beat the mean, by construction.**

**Other inferences.**
- **The noise level can be estimated GT-free from the training gains alone.** For the model above, Var(yₜ − yₜ₋₁) = 2σ²(1−ρ) + 2s_n², while lag-k autocovariances (k ≥ 1) equal σ²ρᵏ. Fitting them gives σ, ρ and s_n with no held-out pixels. The smoother can therefore be tuned without ground truth.
- **A scene-statistics predictor is robust to the injected noise.** Fit log₂ gainⱼ ≈ c₀ − c₁·log₂ L̄ⱼ over training frames, where L̄ⱼ is the mean (or metered) luminance of the *neutral rendering* at training pose j. This is the TUM VI law and the luma-target AE heuristic. Then predict the held-out gain from its neutral rendering. Because the injected noise is independent of content, the regression stays unbiased, and its coefficient error shrinks about as 0.73/√N for N training frames. Its accuracy is bounded by how well rendered luminance stands in for the Kinect's metering, which is unknown (centre-weighted? clipping?). It should be validated on the clean condition, where learned gains are about the truth (0.06 EV error). The residual can then be smoothed temporally, combining both predictors.
- **Spatial neighbours carry no direct information.** Frames that see the same surfaces constrain the *map radiance*, not a held-out frame's exposure. Exposure is a property of the capture. Overlap methods (Brown & Lowe, Goldman) need the frame's own pixels in the overlap. The only pixel-free route through space is the AE law above, via the content the held-out pose sees.
- **The gauge must match.** Any predicted held-out gain must be expressed in the gauge used in training. Zero-mean log-gain is Goldman's geometric-mean choice. If the training gains include injected noise, the zero-mean anchor is offset by about 0.73/√N EV, which is negligible for N in the hundreds.
- **Rough scale of the PSNR effect** (illustrative; assumes an otherwise perfect render and RMS image intensity ≈ 0.45 on [0, 1]). A pure-gain error of δ EV caps PSNR at about −20·log₁₀((2^δ − 1)·0.45):
  - δ = 0.30 → ≈ 19.7 dB
  - δ = 0.18 → ≈ 24.4 dB
  - δ = 0.06 → ≈ 34.4 dB
  - δ = 0.52 → ≈ 14.2 dB

  This is why the choice between neutral, interpolated and smoothed exposure prediction can move held-out PSNR by several dB.

### Gaps
- No VO/SLAM or RGB-D mapping paper was found that predicts a frame's exposure without its pixels and reports the accuracy, whether from time, overlap or scene statistics. NeRF/3DGS appearance-embedding interpolation for test views is outside this note.
- The Kinect v1 AE metering law (target luma, weighting, update rate) is undocumented in the sources found, so the content-based predictor's form is an assumption to be validated on the clean condition.
- The training-frame spacing behind the "lag-1 autocorrelation 0.95" was not checked. It sets the time scale of the smoother.
