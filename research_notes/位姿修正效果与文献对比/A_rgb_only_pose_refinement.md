# A — RGB-only refinement of noisy camera poses while building NeRF / 3DGS maps: starting error, residual error, recovered PSNR, and evaluation protocol

Conventions used in these notes:
- **Recovery fraction** R = (PSNR_refined − PSNR_noisy) / (PSNR_reference − PSNR_noisy).
  - PSNR_noisy: the same pipeline trained on the perturbed poses, kept fixed.
  - PSNR_reference: trained on unperturbed poses (ground truth, or COLMAP/SfM where the paper treats COLMAP as ground truth).
  - Every R value marked "derived" is my arithmetic on the cited table values; the papers do not print it unless stated. R > 100 % means the refined model beats the reference.
- **Protocol tags** (same as the A/C notes of the previous topic):
  - [TTO]: test-view poses optimised photometrically with the scene frozen before scoring.
  - [Sim3-test]: test cameras placed by a Sim(3) fitted between estimated and ground-truth training cameras; no TTO.
  - [co-reg]: held-out frames carry poses estimated by the same pipeline or pose source; no TTO and no ground-truth alignment.
  - [fixed]: rendered at the given reference test poses, with no alignment and no TTO. This is the project's strict protocol.
  - [Proc]: pose errors reported after Procrustes / Sim(3) alignment.
  - [?]: not stated in the text I read.
- **Not re-collected here.** The following are already in [A](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/A_joint_optimization.md>) and [C](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/C_gauge_and_evaluation.md>) of the previous topic:
  - noise models and full tables of BARF, GARF, L2G-NeRF, CamP, NeRF--, NoPe-NeRF, LocalRF, CF-3DGS, InstantSplat, Look Gauss No Pose, TrackGS, 3R-GS, GS on the Move, "Rethinking" (Table A9) and the industrial-robot Nerfacto study;
  - NoPe-NeRF's Table 8 protocol comparison;
  - nerfstudio v1.1.5 camera-optimizer internals.

  A number from those notes is repeated here only where it enters a recovery fraction, with the original source link.
- **【project data】** marks the project's own numbers from the task brief. The setting is TUM fr1/desk and fr3/long_office_household, splatfacto 30k steps, under the strict [fixed] protocol.
  - Training-pose degradations: per-frame i.i.d. rotation jitter of 7.34 / 4.44° RMS (fr1 / fr3); translation jitter of 7.46 / 12.6 cm RMS; mixed noise of 2° + 3 cm.
  - Best pipeline (RGB-D edges + pose graph with a prior to the input, frozen cameras during mapping): R = 41 / 56 % (rotation), 46 / 49 % (translation), 42 / 44 % (mixed). Residual pose error, unaligned: camera centre 1.1–2.6 cm, rotation 0–1.5°.
  - nerfstudio SO3xR3 camera optimizer at lr 1e-3: R ≈ 0–19 % in place, and 14–51 % after a ground-truth-free rigid re-anchoring. It costs 4.4–4.6 dB on clean inputs.

---

## 1. Per method: data, injected noise, residual pose error, PSNR with noisy / refined / reference poses, and recovery fraction

### Takeaway
- **Six sources give all three PSNRs in one paper.** All their recovery fractions of 90 % or more come from [TTO]-scored or protocol-unstated evaluations, and mostly from synthetic, object-centred or 360° captures:

  | Method | Setting | Recovery |
  |---|---|---|
  | CamP | 0.565° start, mip-NeRF 360 | 99.5 % |
  | Self-Calibrating GS | ≈5° start, NeRF-Synthetic | 97 % |
  | SC-OmniGS | synthetic rooms and real indoor 360° | 97–108 % |
  | SPARF | 0.39° start, 3-view Replica | 139 % |
  | Barrier-constrained 3DGS | coarse SLAM poses, scored against COLMAP | 103–106 % |
- **The only recovery measured without TTO is 53 %.** It comes from RGB-only keypoint bundle adjustment followed by 3DGS trained on the fixed refined poses, on MobileBrick. The COLMAP-BA control recovers 67 %. The gap was 1.74 dB, from a 0.46° ARKit prior. The authors say this protocol "scores internal consistency rather than placement in the ground-truth frame."
- **Generic refiners run by other authors at larger noise recover little:**
  - CamP: 15 % (NeRF-Synthetic, ≈5° start) and −16 % to 0 % (360°-image scenes, where the noise magnitude in degrees cannot be determined from the text);
  - BARF: 24–60 %, and L2G-NeRF 1–62 %, both on the 360°-image scenes and measured against another model's references.
- **【project data】 The project sits between these groups.** Its strict-protocol 41–56 % falls between the two bands above. Its camera-optimizer result (≈0–19 % in place) sits in the band of the generic refiners. No published recovery fraction is measured under the strict protocol.

### Cited Findings

**Table 1a: sources where a recovery fraction can be computed.**
- PSNR values are in dB, copied from the cited tables. R is derived unless the paper states it.
- Residual pose errors are aligned ([Proc] or a global rigid transform) unless marked otherwise.

| # | Method (model) | Data | Starting error | PSNR noisy-fixed → refined (reference) | R (derived) | Residual pose error after refinement | Test-view protocol |
|---|---|---|---|---|---|---|---|
| 1 | CamP, SE3+Focal+Intrinsics+CamP (Zip-NeRF) | Perturbed-360: mip-NeRF 360 scenes, COLMAP = ground truth | look-at and position + 𝒩(0, 0.005), focal × exp 𝒩(0, log 1.02), dolly-zoom × exp 𝒩(0, log 1.05); initial 0.565° / 0.045 / 55.7 px | 18.50 → 28.22 (28.27 = unperturbed, no camera optimisation) | **99.5 %**. Other parameterisations: SCNeRF 67.9 %, SCNeRF+CamP 82.6 %, SE3+Focal+Intrinsics 93.0 %, FocalPose+Intrinsics+CamP 98.7 % | 0.432° / 0.022; FocalPose+Intrinsics+CamP 0.426° / 0.016 | [TTO], 100 Adam steps for every row, including "no camera opt." |
| 2 | Self-Calibrating GS (3DGS) | NeRF-Synthetic, 8 scenes, 100 train / 200 test | Gaussian noise of std 0.1 on rotation angles, centres and focal (units unstated; the level is inferred, see below); initial error of the frozen run 5.015° / 0.2911 | 16.54 → 32.84 (33.31 = own method at noise 0, mean of Table 6) | **97.2 %**. CamP row in the same table: 19.07 dB, 15.1 % | 0.919° / 0.0082 (CamP: 5.619° / 0.1879) | [TTO], iterations unstated |
| 3 | SC-OmniGS (omnidirectional 3DGS) | OmniBlender, 3 synthetic rooms, 25 train / 25 test | uniform translation noise plus rotation noise (magnitude in degrees not determinable from the text) | Barbershop 17.717 → 35.612 (35.485); Classroom 16.917 → 31.151 (31.552); Flat 18.768 → 34.129 (33.477). Reference = OmniGS without perturbation | **100.7 / 97.3 / 104.4 %** | per scene only, e.g., Barbershop 0.00025 (position) / 0.00024° | not described |
| 4 | SC-OmniGS, SfM initialisation | 360Roam: 8 real multi-room indoor scenes, ≈110 train / 37 test, SfM poses as ground truth | same | 15.619 → 24.910 (24.212 = OmniGS on SfM poses; 25.297 = SC-OmniGS unperturbed) | **108.1 %**, or 96.0 % against its own clean run | e.g., scene "Center": 0.102 / 0.0075° (RMSE; alignment not stated) | not described |
| 5 | Baselines in the SC-OmniGS table (NeRF-based, cross-model) | 360Roam (as row 4) | same | BARF 20.200, L2G-NeRF 20.507, CamP 14.253 | 53.3 / 56.9 / −15.9 % against the OmniGS references. OmniBlender (3 scenes): BARF 32.4 / 60.0 / 23.6 %; L2G 62.1 / 7.8 / 1.1 %; CamP 0.3 / −4.5 / −2.6 % | BARF "Center" 0.725 / 0.268° | not described |
| 6 | SPARF (NeRF + PDC-Net correspondence loss) | Replica, 3 views | COLMAP initialisation from PDC-Net matches: 0.39° / 3.01 (×100) | 25.03 (SPARF, fixed COLMAP poses) → 26.98 (26.43 = SPARF, fixed ground-truth poses) | **139 %** | 0.15° / 0.76. The other refiners end worse than the start: BARF 3.35°, RegBARF 3.66°, DistBARF 2.36°, SCNeRF 0.65°, DS-NeRF 1.30° | Sim(3) + [TTO], also applied to fixed-pose rows |
| 7 | Barrier-constrained, preconditioned 3DGS joint refinement, and unconstrained joint refinement | 4 scenes, coarse multi-camera SLAM poses; COLMAP 3DGS as reference | coarse SLAM poses; no ground-truth error reported | Office 17.49 → 23.96 unconstrained / 26.07 constrained (25.82); Laboratory 18.35 → 26.11 / 28.64 (28.30); Town 16.12 → 20.18 / 24.52 (24.07); Cafeteria 19.23 → 26.89 / 29.05 (COLMAP failed: 17.03) | Unconstrained **77.7 / 78.0 / 51.1 %**; constrained **103.0 / 103.4 / 105.7 %**; Cafeteria undefined | not reported | [TTO], 500 iterations |
| 8 | Triangulation-free GNC bundle adjustment on RGB keypoints, with a trust region, then 3DGS on fixed poses; control = COLMAP BA seeded by the prior | MobileBrick, 18 object scenes | ARKit prior 0.46° / 1.90 mm ([Proc]) | 16.55 → 17.48 ours, 17.71 control (18.29 = ground-truth poses) | **53 % / 67 %**, stated by the paper (derived: 53.4 / 66.7 %) | ours 0.246° / 1.61 mm; control 0.218° / 1.50 mm ([Proc]) | held-out frames; the authors say it "scores internal consistency rather than placement in the ground-truth frame" ([co-reg], my reading) |
| 9 | "Rethinking" probe (gsplat-based, Adam 1e-4) [preprint] | 6 scenes: DTU ×2, CO3D ×2, T&T ×2 | BA cameras (0.052°) plus a fixed-angle rotation of 0–0.5° in a random direction about each camera centre | only ΔPSNR (refined − fixed): −0.74 (0°), −0.63, −0.01, +1.23, +3.15, +5.87 (0.5°) | not computable from the source. **Inferred** 62 / 81 / 89 % at 0.1 / 0.2 / 0.5°, assuming every refined run ends 0.74 dB below the reference, as the 0° run does | 0.062–0.074° from every start | [Sim3-test] |
| 10 | **【project data】** best pipeline (RGB-D edges + pose graph, frozen cameras) | TUM fr1/desk, fr3/long_office | i.i.d. per frame: rotation 7.34 / 4.44° RMS; translation 7.46 / 12.6 cm; mixed 2° + 3 cm | (project tables) | 41 / 56 % (rotation), 46 / 49 % (translation), 42 / 44 % (mixed). SO3xR3 camera optimizer: ≈0–19 % in place, 14–51 % after GT-free re-anchoring | 1.1–2.6 cm, 0–1.5° **unaligned** | [fixed] |

**Sources and details for Table 1a**

- **CamP (row 1).**
  - Values are from Perturbed-360 (Table 2) and unperturbed mip-NeRF 360 (Table 1). — [CamP](https://arxiv.org/html/2308.10902)
  - Test cameras are estimated "using photometric test-time optimization" (Adam, lr 1e-3, 100 steps) for all methods. Procrustes is not used because it "breaks when the focal length of a camera changes significantly." — [CamP](https://arxiv.org/html/2308.10902)
  - The "ground truth" is COLMAP. Perturbed-Synthetic (14.92 → 28.29 dB, rotation 1.640° → 0.420°) has no unperturbed row in the table, so no recovery fraction can be computed for it. — [CamP](https://arxiv.org/html/2308.10902)
  - Derived: 9.72 / 9.77 = 99.5 %.
- **Self-Calibrating Gaussian Splatting (row 2).**
  - Table 5 (perturbed NeRF-Synthetic), PSNR / position error / orientation error:
    - 3DGS without pose optimisation: 16.54 / 0.2911 / 5.015°;
    - CamP: 19.07 / 0.1879 / 5.619°;
    - Self-Cal GS: 32.84 / 0.0082 / 0.919°.
  - Noise: "we add Gaussian noise with a standard deviation ranging from 0 to 0.3 to the camera poses." It perturbs "the rotation angles of camera extrinsics, the positions of the camera centers" and focal lengths. Units are not given.
  - Pose errors are measured "after accounting for a global rigid transformation." Test views are rendered "after a test-time optimization" to adjust for a global offset. — [Self-Cal GS](https://arxiv.org/html/2502.09563)
  - Table 6 (Self-Cal GS only, per noise level): the noise-0 column averages 33.31 dB over the 8 scenes (derived). The 0.1 column averages 32.84 dB (derived), which equals Table 5's value exactly; the 0.15 column averages 31.43 dB.
    - **Inferred:** Table 5 is at noise 0.1, and that level corresponds to a ≈5° orientation error before refinement.
    - Derived recovery: (32.84 − 16.54) / (33.31 − 16.54) = 97.2 %. For CamP: (19.07 − 16.54) / 16.77 = 15.1 %.
  - Caveats on the reference and on CamP:
    - The reference is the method's own noise-0 run, not vanilla 3DGS on ground-truth poses.
    - How CamP was implemented inside this 3DGS comparison is not described in the text I read.
    - CamP's orientation error ends higher than the injected 5.015°. The authors attribute this to CamP's "tendency to fall into local minima when the initial camera poses contain substantial errors." — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **SC-OmniGS (ICLR 2025; rows 3–5).**
  - **Data:**
    - OmniBlender: 3 synthetic single-room scenes, 25 train / 25 test views.
    - 360Roam: 8 real multi-room indoor scenes, about 110 train / 37 test views; SfM poses serve as ground truth.
  - **Perturbation (App. B.3):**
    - Translation: T_noise = α · T_scale · inv_r, with α "random samples from a uniform distribution over [−1,1)", T_scale = 0.5, and inv_r the inverse of the maximum camera-position radius.
    - Rotation: R_noise = β · R_scale, with R_scale = 0.5 and β a rotation direction whose components are sampled over an angle range of ±1°.
    - Whether the noise is drawn independently per frame is not stated explicitly. — [SC-OmniGS](https://arxiv.org/html/2502.04734v1)
  - **Table 1 (OmniBlender) and Table 2 (360Roam means):** the values are in Table 1a. "OmniGS, perturbed, fixed" is the noisy-fixed arm, and "OmniGS (no perturbation / SfM poses)" is the reference. — [SC-OmniGS](https://arxiv.org/html/2502.04734v1)
  - **What the paper does not say:**
    - The test-view protocol is not described.
    - Pose errors (Table 7, RMSE "in world units" and degrees) are reported per scene only, with no averages.
    - The perturbation sweep is plotted only (Fig. 5), with no numbers.
    - The limitations say: "All self-calibration methods fail to learn radiance fields without any pose priors." — [SC-OmniGS](https://arxiv.org/html/2502.04734v1)
  - Derived recovery: values as in Table 1a. The BARF, L2G-NeRF and CamP values in rows 3–5 are NeRF-type models scored against OmniGS references, so they mix pose recovery with model-capacity differences.
- **SPARF (CVPR 2023; row 6).**
  - Replica, Table 6, 3 views:
    - Initial poses come from COLMAP with PDC-Net matches, with "initial rotation and translation errors are 0.39° and 3.01."
    - Fixed ground-truth poses: SPARF 26.43 dB.
    - Fixed COLMAP poses: NeRF 20.99, DS-NeRF 23.52, SPARF 25.03 dB.
    - Refined, as rotation / translation / PSNR: BARF 3.35° / 16.96 / 20.73; RegBARF 3.66° / 20.87 / 20.00; DistBARF 2.36° / 7.73 / 22.46; SCNeRF 0.65° / 4.12 / 22.54; DS-NeRF 1.30° / 5.04 / 24.75; SPARF 0.15° / 0.76 / 26.98 dB.
  - The extracted table text was garbled, so the row-to-column alignment should be checked against the PDF.
  - The paper runs "an additional step of test-time photometric optimization on the trained models" to "factor out the pose error from the view synthesis quality". The same step is applied to the fixed-pose experiments "for fairness." Alignment uses a RANSAC-style Sim(3) search below 9 views. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
  - Derived: (26.98 − 25.03) / (26.43 − 25.03) = 139 %.
- **Barrier-constrained 3DGS from coarse SLAM poses (ICCV 2025; row 7).** PSNR values and the TTO protocol (lr 5e-4, 500 iterations, "following InstantSplat") are already in A §2. The reference is COLMAP-posed 3DGS, not ground truth. — [Constrained GS](https://arxiv.org/html/2504.09129v1)
  - Derived:
    - Office: (23.96 − 17.49) / (25.82 − 17.49) = 77.7 % unconstrained, 103.0 % constrained.
    - Laboratory: 78.0 % / 103.4 %.
    - Town: 51.1 % / 105.7 %.
- **Triangulation-free bundle adjustment with graduated non-convexity (arXiv 2608.21008, preprint; cited as "Kyriazis 2026" in the earlier project report; row 8).**
  - **Input:** "a casually captured phone video with per-frame camera pose priors from a mobile AR framework," rough intrinsics and sparse feature matches (Sec. 3.1). No sensor depth is mentioned.
  - **3DGS protocol (Sec. 4.5):** "every 8th frame held out, 7,000 steps at half resolution, poses held fixed, and initialization from a random point sphere rather than an SfM point cloud."
  - **Table 4** (mean of 18 MobileBrick scenes, PSNR / SSIM / LPIPS):

    | Pose source | PSNR | SSIM | LPIPS |
    |---|---|---|---|
    | ARKit prior | 16.55 | 0.554 | 0.389 |
    | Ours | 17.48 | 0.659 | 0.337 |
    | COLMAP BA from prior | 17.71 | 0.667 | 0.331 |
    | Ground truth | 18.29 | 0.702 | 0.314 |

    The text says refinement "recovers one half (ours) to two thirds (the control) of the ARKit-to-ground-truth PSNR gap."
  - **Noise floor:** on castle, models trained independently on identical poses differ by 0.39 dB, so "per-scene differences below ∼0.4 dB carry no signal."
  - **Refined beats ground truth on some scenes:** refined poses render better than the ground-truth poses on 5 scenes (ours) and 6 (control), and "rendering alone cannot certify that reading."
  - **Pose errors (Table 1, [Proc]):**
    - ARKit prior: 0.46° / 1.90 mm.
    - Ours: 0.246° / 1.61 mm.
    - COLMAP BA: 0.218° / 1.50 mm.
    - Ours without the trust region: 0.488° / 2.63 mm.
    - The ground truth itself is good to about 0.5° / 2 mm, so differences of that size are "not rankable." — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
  - **Abstract vs Table 1:** the abstract page gives the object-scale result as 0.265° / 1.80 mm from a 0.456° prior, which differs from Table 1's 0.246° / 1.61 mm. — [abstract](https://arxiv.org/abs/2608.21008)
- **"Rethinking 3DGS for Degraded Inputs" (arXiv 2611.38785, preprint; row 9).**
  - Table A9 reports only ΔPSNR ("pose optimization minus fixed cameras") and rotation errors, with no absolute PSNR.
  - Noise: "rotate every training camera about its center by a fixed angle in a random direction" (App. E.1). There is no translation noise. — [Rethinking](https://arxiv.org/html/2611.38785)
  - Inferred recovery (my assumption: the refined endpoint is the same for every start, 0.74 dB below the fixed-BA reference, because all starts end at 0.062–0.074° of rotation error):
    - R = Δ / (Δ + 0.74), giving 1.23 / 1.97 = 62 % at 0.1°, 3.15 / 3.89 = 81 % at 0.2°, and 5.87 / 6.61 = 89 % at 0.5°;
    - −1 % at 0.05°;
    - at 0.02° the frozen loss is only about 0.11 dB, and the ratio is meaningless (−573 %).

**Table 1b: methods where a recovery fraction cannot be computed, and why.**

| Method | Why no recovery fraction | Key numbers (details in A §1–§2 unless new) | Protocol |
|---|---|---|---|
| BARF (NeRF, coarse-to-fine positional encoding) | No row trains on the noisy poses kept fixed. | Blender: i.i.d. se(3) noise 𝒩(0, 0.15 I), "a standard deviation of 14.9° in rotation". Results: 6.167° / 22.12 dB with full positional encoding; 0.193° / 27.50 dB with BARF; reference NeRF 29.40 dB. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405) | [Proc] + [TTO] |
| L2G-NeRF | "Naive" is joint optimisation, not frozen poses: "a naïve extension of the original NeRF model that jointly optimizes poses." | Blender means, naive / BARF / L2G / reference: 6.06° / 7.02° / 0.15° rotation; 12.57 / 20.51 / 28.62 / 29.42 dB. LLFF: identity initialisation. Noise is scene-specific (n_r 0.01–0.09, n_t 0.3–0.7) and right-multiplied. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505) | [Proc] + [TTO], iterations not given |
| GARF | LLFF from identity; no noisy-fixed row. | LLFF 0.33° / 24.55 dB (my mean, A §1). — [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735) | [Proc]; TTO not described |
| SPARF on DTU (3 views) | No noisy-fixed row. | "15% of additive gaussian noise", initial "15° and 70". Results: BARF 10.33° / 10.71 dB; SPARF 1.81° / 17.74 dB vs SPARF on fixed ground-truth poses 18.30 dB (Tables 4, 7). — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738) | Sim(3) + [TTO] |
| NoPe-NeRF, CF-3DGS, InstantSplat, Look Gauss No Pose, TrackGS | Pose-free (identity, monocular depth or MASt3R initialisation); there is no noisy input to freeze. | Under [Sim3-test] re-evaluation on T&T: CF-3DGS 16.42, MASt3R+GS 20.12, 3R-GS 22.12, vs COLMAP reference 28.62 dB (A §1). — [Rethinking](https://arxiv.org/html/2611.38785) | [TTO] in their own papers |
| GS on the Move (Splatfacto plus their pose gradient) | No noise magnitudes and no clean-pose row. | Synthetic, with "a translational and angular pose noise variant": Splatfacto baseline 13.97–20.95 → 24.03–36.30 dB. Real smartphone data: 27.44 → 28.59 dB. — [GS on the Move](https://arxiv.org/html/2403.13327v3) | Evaluation-frame poses optimised "with fixed gaussians" [TTO] |
| 3R-GS vs gsplat camera-opt baseline | No noisy-fixed row and no COLMAP-3DGS row. | T&T means (my means over 4 scenes): baseline with camera optimisation on MASt3R-SfM poses 20.49 dB / 0.805° / ATE 0.124; 3R-GS 24.01 dB / 0.195° / 0.015. Mip-NeRF 360: 25.15 → 27.99 dB. DTU: 29.73 → 30.51 dB. — [3R-GS](https://arxiv.org/html/2504.04294v1) | "test-time rendering optimization to obtain optimal test poses" [TTO] |
| ProbProj (LiteGS plus a learned pose covariance; pose means fixed) | No reference and no standard refiner. | Every s-th camera perturbed (s ∈ {3, 5, 7}), magnitude not stated. Gains of +0.03 to +0.81 dB in "mean PSNR on unperturbed frames immediately neighboring the perturbed views" (Table 3). — [ProbProj](https://arxiv.org/html/2612.18122) | neighbouring unperturbed frames |
| Pose-graph camera estimation (RGB + GPS-scaled essential-matrix edges) vs COLMAP, drone scenes [preprint] | No noisy input and no ground-truth rendering reference. | Splat PSNR 16.71 vs 18.38 and 14.95 vs 17.60 dB. The text calls this a "1.7–2.7 dB PSNR deficit" of the pose-graph result. Column order is ambiguous in the extracted table, and the protocol is not described. — [arXiv 2610.14090](https://arxiv.org/html/2610.14090) | [?] |

**nerfstudio / gsplat camera optimisation: external quantitative evidence.**
- **Searches found no external evaluation of nerfstudio Splatfacto's SO3xR3 optimizer under injected per-frame noise.** The closest items, and the only statements found, are:
  - issue #3073 (inconsistent application of the adjustment between cameras and ray bundles); — [nerfstudio #3073](https://github.com/nerfstudio-project/nerfstudio/issues/3073)
  - the release notes listing "Camera pose optimization for Splatfacto" (#2891), which a search summary places in v1.1.1; I did not verify the version on the page; — [nerfstudio releases](https://github.com/nerfstudio-project/nerfstudio/releases)
  - in #2891, the author writes that enabling it on accurate poses "easily decreases quality"; — [nerfstudio #2891](https://github.com/nerfstudio-project/nerfstudio/issues/2891)
  - in #2863, a user writes "I tested camera opt with splatfacto, but not really improvement." — [nerfstudio #2863](https://github.com/nerfstudio-project/nerfstudio/issues/2863)
- **Published numbers with nerfstudio or gsplat optimizers:**
  - GS on the Move (Splatfacto-based; numbers above) [TTO];
  - Nerfacto on the Nerfstudio dataset: +0.06 dB [TTO]; — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
  - Nerfacto on accurate industrial-robot poses: −5.6 / −5.7 dB [fixed]; — [Industrial NeRF](https://arxiv.org/html/2405.04345)
  - the gsplat camera-optimisation baseline in 3R-GS (above) [TTO];
  - the gsplat-based Rethinking probe (row 9) [Sim3-test].
- **New from Rethinking App. E.1:** switching the pose optimiser to SGD at lr 1e-3 / 3e-3 gives +2.29 / +1.26 dB on raw VGGT-Ω cameras, but −2.62 / −4.56 dB on accurate BA cameras. With Adam, the zero-gain crossover is 0.059° / 0.072° / 0.101° at lr 3e-5 / 1e-4 / 3e-4. — [Rethinking](https://arxiv.org/html/2611.38785)

### Inferences
- **The recovery fraction is not a method constant.**
  - If refinement ends at a fixed floor (a residual error that does not depend on the start), then R ≈ 1 − floor/loss, so R rises with the size of the loss. The Rethinking numbers fit this pattern: an inferred 62 % → 89 % from 0.1° to 0.5° of injected rotation, with the same 0.06–0.07° endpoint.
  - CamP's 99.5 % recovers a 9.77 dB loss. The MobileBrick 53–67 % recovers a 1.74 dB loss, in which the 0.39 dB training-noise floor alone is 22 % of the gap.
  - So comparing the project's 41–56 % with any literature number needs matched loss sizes and noise floors, not just matched methods.
- **When TTO is applied to every arm (CamP, SPARF), the denominator excludes test-view misregistration.**
  - The global (gauge) offset is fitted away for the noisy-fixed model and for the refined model alike. R then measures only the recovery of map quality (blur and ghosting).
  - Under the strict protocol, the numerator must also pay for any gauge motion the refinement introduces, while the frozen-noisy baseline built from zero-mean i.i.d. jitter stays roughly registered.
  - So TTO-scored 95–100 % values are not the right target for the project's 41–56 %. The nearest non-TTO figure (53–67 %, internal consistency) is of the same size as the project's.
- **PSNR recovery does not certify pose recovery.**
  - CamP recovers 99.5 % of PSNR while rotation error only falls from 0.565° to 0.432° (both measured against COLMAP).
  - Refined models beat the reference in SPARF/Replica (139 %), SC-OmniGS (Barbershop, Flat, 360Roam) and the constrained 3DGS, and on 5–6 of 18 MobileBrick scenes.
  - On MobileBrick the "ground truth" is itself accurate only to about 0.5° / 2 mm. This parallels the project's own finding that image-consistent poses differ from motion capture by about 0.5–1 cm (earlier report).
- **Residual pose error compared on the same footing (unaligned).**
  - Literature residuals are almost all aligned (0.15–0.92° for the strong methods), so they cannot be compared with the project's unaligned 1.1–2.6 cm / 0–1.5°.
  - The only unaligned literature residual is the RGB-only GNC bundle adjustment on MobileBrick (see §4): 8° / 40 mm i.i.d. → 1.10° / 6 mm. That is a reduction of about 86 % / 85 %, and the residual rotation stays at about 14 % of the injected level from 8° to 32°.
  - 【project data】 The project reduces rotation L5 from 7.34° to at most 1.5° (at least −80 %) and translation L5 from 7.46 cm to 1.1–2.6 cm (−65 % to −85 %). The ratios are similar, at a different scale (room vs object).
  - The constant residual-to-injected ratio fits a component inherited from the noisy prior (for example, an anchor error that scales with the noise), but the paper does not say this; this is my reading.
- **Where the project's noise sits among the 3DGS results.**
  - The only 3DGS result with high recovery from a multi-degree start is Self-Calibrating GS (≈5° start, about the size of fr3's 4.44°). It is scored with TTO on synthetic object scenes with 100 views.
  - At the same level, the generic CamP refiner recovers 15 % and ends with a larger rotation error than it started with.
  - That is the closest published analogue of the project's camera-optimizer result (≈0–19 % in place).

### Gaps
- **Rethinking** prints only ΔPSNR, so its recovery fractions are inferred, not sourced.
- **Missing reference or noisy-fixed rows:**
  - CamP's Perturbed-Synthetic has no unperturbed reference row.
  - BARF and L2G-NeRF have no noisy-fixed row. BARF's own recovery fraction on i.i.d. noise is therefore unavailable; the only BARF fractions found are cross-model (SC-OmniGS).
- **Self-Calibrating GS:** noise units and the Table 5 noise level are not stated (0.1 is inferred by matching means), nor is CamP's implementation.
- **SC-OmniGS:** rotation-noise magnitude in degrees, the test-view protocol and mean pose errors are not stated.
- **Not extracted:** EF-3DGS (noise sweep only in Fig. 6, with TTO) and CF-Splat's Table VII (the section was beyond the fetched text; the vanilla-3DGS values are in A §1).
- **Qualitative only:** the BAGS (DeepRob) report on perturbed MipNeRF360 "kitchen". — [BAGS](https://deeprob.org/w25/reports/BAGS/)
- **No external quantitative test of Splatfacto SO3xR3 with injected noise was found**, so the project's 0–19 % has no direct external counterpart.

---

## 2. Which protocol each paper uses for test views, and ablations that quantify the protocol effect

### Takeaway
- **No paper I checked uses the strict protocol.** None renders held-out views of a pose-refined model at the given reference poses with no alignment and no TTO. Across the new sources:
  - most use TTO (Self-Cal GS, SPARF, CamP, 3R-GS, constrained GS, EF-3DGS, GS on the Move, Look Gauss, Robust GS, hybrid bundle-adjusting 3DGS);
  - Rethinking uses [Sim3-test];
  - the MobileBrick study uses held-out frames posed by the same source ("internal consistency");
  - ProbProj scores unperturbed neighbouring frames;
  - SC-OmniGS and RePose-NeRF do not say.
- **TTO is routinely applied to the noisy-fixed and ground-truth-pose baselines too** (CamP "for all methods", SPARF "for fairness"). The published recovery fractions therefore measure map quality with registration removed.
- **Quantified protocol effects span almost two orders of magnitude:**
  - +0.36 to +1.75 dB from evaluation-time pose alignment on top of a feed-forward model's own co-registered poses (SPFSplat);
  - +11.03 dB in one Robust GS example;
  - +15 to +21 dB from TTO vs GT-Sim(3) without TTO (NoPe-NeRF Table 8, in C §1);
  - CF-3DGS on T&T: 31.28 dB in its own [TTO] paper vs 16.42 dB under [Sim3-test].

### Cited Findings

**Protocol per paper.** Papers already tabulated in C §1 are listed only by name: BARF, NeRF--, GARF, NoPe-NeRF, LocalRF, CF-3DGS, InstantSplat, CamP, Nerfstudio, Robust GS, GS on the Move, NoPoSplat, ACE0.

| Paper | Pose-error alignment | How held-out views are posed and scored | TTO iterations | TTO on baselines too? | Source |
|---|---|---|---|---|---|
| Self-Calibrating GS | "after accounting for a global rigid transformation" | "after a test-time optimization" | not stated | not stated | [Self-Cal GS](https://arxiv.org/html/2502.09563) |
| SC-OmniGS | not stated (Table 7 is training cameras only) | not described | – | – | [SC-OmniGS](https://arxiv.org/html/2502.04734v1) |
| SPARF | Sim(3); a RANSAC-style camera-pair search below 9 views | Test poses moved by the alignment, then "test-time photometric optimization" with the NeRF fixed | not stated | yes, "for fairness" | [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738) |
| L2G-NeRF | "Procrustes analysis to find a 3D similarity transformation" | "test-time photometric pose optimization" | not given | not stated | [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505) |
| CamP | none (Procrustes rejected) | photometric TTO of test cameras | 100 (Adam, lr 1e-3) | yes, all methods | [CamP](https://arxiv.org/html/2308.10902) |
| 3R-GS | "Procrustes analysis on camera locations" (training poses) | "test-time rendering optimization to obtain optimal test poses" | not stated | not stated | [3R-GS](https://arxiv.org/html/2504.04294v1) |
| Constrained GS | – (no ground-truth poses) | Test poses refined with the 3DGS frozen | 500 (lr 5e-4) | yes | [Constrained GS](https://arxiv.org/html/2504.09129v1) |
| Look Gauss, No Pose | Procrustes for all pose metrics | "optimize the pose of each test frame for up to 200 steps" | ≤ 200 | – | [Look Gauss](https://arxiv.org/html/2410.08743v1) |
| Hybrid bundle-adjusting 3D Gaussians (arXiv 2410.13280) | – | Model frozen "while we register the camera poses for the test views" | 200 per loop | – | [Hybrid BA 3DGS](https://arxiv.org/html/2410.13280v1) |
| EF-3DGS | – | "freeze the 3DGS model, initialize the test poses with the poses of the nearest training frames," then photometric optimisation (iNeRF-style) | not stated | – | [EF-3DGS](https://arxiv.org/html/2410.15392) |
| Robust GS | – | "camera poses and the color transformation were optimized for 1000 steps" | 1000 | – | [Robust GS](https://arxiv.org/html/2404.04211) |
| Rethinking [preprint] | Sim(3) | "Test cameras are never optimized"; a Sim(3) "fitted between its predicted training cameras and the reference training cameras" [Sim3-test] | 0 | n/a | [Rethinking](https://arxiv.org/html/2611.38785) |
| Triangulation-free GNC BA (MobileBrick 3DGS) | Sim(3) for Table 1; separate unaligned arms (Table 8) | Every 8th frame held out; poses held fixed during training. "Held-out rendering scores internal consistency rather than placement in the ground-truth frame" | 0 (not mentioned) | n/a | [arXiv 2608.21008](https://arxiv.org/html/2608.21008) |
| ProbProj | Sim(3) for pose metrics (§5.1) | "mean PSNR on unperturbed frames immediately neighboring the perturbed views" | not stated | n/a | [ProbProj](https://arxiv.org/html/2612.18122) |
| Continuous Pose (arXiv 2311.17119) | Procrustes, as in BARF | TTO disabled for the real-data comparisons (supp. §7; paraphrased from the extraction, not a verbatim quote) | 0 (real data) | – | [Continuous Pose](https://arxiv.org/html/2311.17119) |
| RePose-NeRF [preprint] | not described | not described | – | – | [RePose-NeRF](https://arxiv.org/html/2511.08545) |
| SPFSplat (ICCV 2025, feed-forward, sparse view) | – | Main results use the model's own predicted target poses [co-reg]. EPA variant: target pose optimised with the Gaussians frozen | not stated | NoPoSplat reported only with EPA | [SPFSplat](https://arxiv.org/html/2508.01171v2) |
| 【project data】 | none | [fixed] | 0 | n/a | brief |

**Ablations and contrasts that quantify the protocol effect**

- **SPFSplat with and without EPA** (my differences from its tables). — [SPFSplat](https://arxiv.org/html/2508.01171v2)

  | Table | Setting | Without EPA (predicted poses) | With EPA | Change |
  |---|---|---|---|---|
  | 1 | RE10K average | 25.484 | 25.845 | +0.36 dB |
  | 2 | ACID average | 26.070 | 26.796 | +0.73 dB |
  | 4 | DTU zero-shot | 16.550 | 18.297 | +1.75 dB |
  | 5 vs 12 | Ablation without the reprojection loss (RE10K) | 19.836 | 21.914 | +2.08 dB |

  The authors say EPA "decouples rendering quality from pose estimation."
- **Already in C §1, not re-collected:**
  - NoPe-NeRF Table 8 (ScanNet 0079_00): nearest-pose + TTO scores +15.23 to +20.65 dB above GT-Sim(3) without TTO, and the spread between methods shrinks from 6.56 to 1.88 dB;
  - Robust GS Fig. 3: "Raw rendering PSNR=14.82" vs "Test time optim. PSNR=25.85";
  - NerfBaselines appearance-protocol changes of +1.40 to +3.86 dB;
  - single-view NVS alignment +7.52 dB (Flash3D). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388); [Robust GS](https://arxiv.org/html/2404.04211)
- **Same method, different protocols (cross-paper), CF-3DGS on T&T:**
  - 31.28 dB in its own [TTO] paper; — [CF-3DGS](https://arxiv.org/html/2312.07504)
  - 16.42 dB under [Sim3-test]; — [Rethinking](https://arxiv.org/html/2611.38785)
  - 17.40 dB in TrackGS's [TTO] re-run with sparser frame sampling (A §1). — [TrackGS](https://arxiv.org/html/2502.19800)
  - Frame sampling differs, so not all of the gap is protocol.
- **Pose-metric protocol (no rendering), MobileBrick, Table 8, unaligned medians:**
  - Classical refinement (annealed re-triangulation) "never anchors": at a 1° prior it leaves poses 32 mm from truth, while the untouched prior sits at 5 mm.
  - The introduction says Sim(3) alignment "forgives exactly the gauge and scale that a metric AR prior exists to supply." — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
- **Pose-noise studies that applied TTO to the fixed-noisy baseline as well:**
  - CamP: TTO for all methods, including no camera optimisation; — [CamP](https://arxiv.org/html/2308.10902)
  - SPARF: TTO on fixed-pose runs "for fairness." — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)

### Inferences
- **An ordering of the protocols, from most to least forgiving** (my synthesis):
  1. TTO started from a GT-aligned pose, or from the nearest training pose (absorbs gauge, per-view non-rigid error and intrinsics);
  2. co-registration or internal consistency (ACE0, SPFSplat without EPA, MobileBrick 3DGS; the gauge is removed because held-out poses come from the same solve);
  3. [Sim3-test] (gauge and scale removed using GT training poses);
  4. GT-free re-anchoring to the noisy input poses;
  5. strict [fixed].

  Only the last two charge a refinement for drifting away from the input frame. None of the literature recovery fractions is from step 4 or 5.
- **Protocol size against method differences.** The protocol effect (+0.4 to +21 dB) is as large as, or larger than, the method differences being reported (typically 0.5–4 dB). Under strict scoring, small-margin rankings among the refiners in Table 1a/1b should therefore not be assumed to hold.
- **The project's protocol is, as far as these searches show, unique in the pose-refinement literature.** Its numbers are best compared with literature numbers converted to "how much of the loss is map quality vs registration", not with headline PSNR.

### Gaps
- **No pose-refining (not pose-free) paper reports both TTO and [fixed] numbers for the same model with perturbed inputs.**
- **Missing TTO details:** iteration counts are missing for SPARF, L2G-NeRF, Self-Cal GS, 3R-GS, EF-3DGS and GS on the Move. Whether TTO was also applied to reference rows is unstated for Self-Cal GS and 3R-GS.
- **G3Splat** is reported (search snippet only) to give every pose and depth result with and without test-time pose refinement. I did not fetch its numbers. — [G3Splat](https://arxiv.org/pdf/2512.17547)

---

## 3. Results on indoor RGB-D-type data (ScanNet, ScanNet++, Replica, 360Roam, TUM RGB-D) with RGB-only refinement

### Takeaway
- **TUM RGB-D:** I found no study that refines perturbed poses with RGB only. The only RGB-only numbers on the project's sequences are monocular SLAM.
- **Indoor evidence that does exist:**
  - Sparse 3-view Replica (SPARF): R = 139 % [TTO], while five photometric refiners made a 0.39° start worse.
  - Dense Replica (Look Gauss No Pose): no reference rows.
  - Real multi-room 360° indoor (SC-OmniGS on 360Roam): 96–108 %, protocol unstated.
  - ScanNet: pose-free (NoPe-NeRF) or COLMAP-initialised (3R-GS) only.
  - ScanNet++: TTO-scored pose refinement (+0.79 dB), and pose-only bundle adjustment showing that refinement can degrade an accurate ARKit prior.
- **Depth-free pose sources can beat depth-based ones in rendering, under no-TTO co-registration.** On 7-Scenes: COLMAP and ACE0 21.2 dB vs KinectFusion 18.7 dB.

### Cited Findings
- **Replica, 3 views (SPARF, Table 6) [TTO].**
  - Start: COLMAP/PDC-Net poses at 0.39° / 3.01.
  - SPARF: fixed-COLMAP 25.03 → refined 26.98 dB (0.15°) vs fixed ground truth 26.43 dB.
  - The other refiners end at larger rotation errors than the start: BARF 3.35° (20.73 dB), RegBARF 3.66°, DistBARF 2.36°, SCNeRF 0.65°, DS-NeRF 1.30° (24.75 dB). NeRF on fixed COLMAP poses scores 20.99 dB.
  - The table extraction was garbled; verify the row alignment. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Replica, dense (Look Gauss, No Pose, Table III).**
  - Noise: "we perturb the poses by sampling gaussian noise in the tangent space with a standard deviation of 0.05" (units not stated).
  - Results: mean 34.335 dB, SSIM 0.934, LPIPS 0.154; ATE 0.051 after Procrustes; per-scene ATE from 0.009 (Office0) to 0.125 (Office4).
  - There are no 3DGS-with-noisy-poses or 3DGS-with-GT-poses rows, so R is not computable. Test views get TTO of up to 200 steps.
  - The text is inconsistent on the split: 400 frames with every 8th as test, vs subsampling "by a factor of 5" to 350 train / 50 test. — [Look Gauss](https://arxiv.org/html/2410.08743v1)
- **360Roam, real multi-room indoor, 360° camera (SC-OmniGS, Table 2):**
  - perturbed-fixed OmniGS 15.619 dB;
  - SC-OmniGS from SfM initialisation 24.910 dB, from random initialisation 24.343 dB;
  - OmniGS on SfM poses 24.212 dB; SC-OmniGS unperturbed 25.297 dB;
  - BARF 20.200, L2G-NeRF 20.507, CamP 14.253 dB.
  - Derived R is in Table 1a (108.1 % / 96.0 %; baselines 53.3 / 56.9 / −15.9 %). — [SC-OmniGS](https://arxiv.org/html/2502.04734v1)
- **ScanNet, pose-free (NoPe-NeRF; numbers in A §1 and C §1):**
  - Paper protocol (TTO from the nearest training pose): NoPe-NeRF 31.86 dB, BARF 31.41 dB, ATE 0.030 vs COLMAP's 0.022.
  - On scene 0079_00 with GT-Sim(3) and no TTO, the same models score 17.24 / 14.68 dB. NoPe-NeRF uses monocular depth (see §4). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **ScanNet, COLMAP vs 3R-GS (Table 5; the PSNR columns are not explicitly defined).** Rotation / ATE (m) / PSNR, COLMAP vs 3R-GS:

  | Scene | COLMAP | 3R-GS |
  |---|---|---|
  | 0079_00 | 3.55° / 0.014 / 30.78 | 2.45° / 0.014 / 32.58 |
  | 0301_00 | 133.83° / 0.169 / 23.63 | 9.30° / 0.009 / 30.11 |
  | 0418_00 | 5.03° / 0.012 / 29.03 | 4.34° / 0.012 / 31.62 |

  The paper's NVS evaluation uses TTO. — [3R-GS](https://arxiv.org/html/2504.04294v1)
- **ScanNet++ iPhone (Robust GS, Table 2) [TTO, 1000 steps of pose + colour]:**
  - no colour / no pose correction 21.71 dB;
  - colour transformation 23.08 dB;
  - plus pose optimisation 23.87 dB.

  The training poses are COLMAP poses, which may be inaccurate on blurry frames. No ground-truth reference or pose error is reported. — [Robust GS](https://arxiv.org/html/2404.04211)
- **ScanNet++ rooms, pose only (triangulation-free GNC BA):**
  - On 15 iPhone room captures, COLMAP triangulation plus prior-seeded BA "degrades an accurate ARKit prior in all 15, 0.55 degrees to 0.74 degrees by scene-mean". The GNC solve holds it at 0.57°. — [abstract](https://arxiv.org/abs/2608.21008)
  - At room scale, a 32° / 160 mm i.i.d. perturbation returns at 1.96° / 50 mm (unaligned).
  - At zero perturbation, the room solve loosens translation from 16.1 mm to 29.3 mm.
  - On drifted 60 s chunks, refinement removes part of the translation drift (27.7 → 18.6 cm on the one drifted chunk) and leaves rotation unchanged (0.60 → 0.59°). "The orientation prior pins our solve to a drifted prior." — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
- **7-Scenes, RGB-D frames used as RGB (ACE0) [co-reg]** (in C §1):
  - all frames: KinectFusion 18.7, COLMAP 21.2, ACE0 21.2 dB;
  - 200 frames: BARF 13.6, NoPe-NeRF 12.6, ACE0 21.0 dB. — [ACE0](https://arxiv.org/html/2404.14351)
- **Indoor RGB-D scene, cost of not refining (CF-Splat Table VII, vanilla 3DGS on BundleFusion apt0, A §1):**

  | Per-axis noise std | 0 | 0.1° / 0.5 cm | 0.3° / 2 cm | 1° / 5 cm |
  |---|---|---|---|---|
  | Vanilla 3DGS PSNR (dB) | 28.08 | 26.56 | 23.00 | 19.62 |

  "Camera pose perturbations are applied to both the input and test views." — [CF-Splat](https://arxiv.org/html/2610.22108)
- **TUM RGB-D, RGB-only SLAM only (Photo-SLAM, monocular):**
  - fr1/desk: ATE 1.539 cm, 20.972 dB;
  - fr3/office: ATE 1.257 cm, 19.591 dB.

  The rendering protocol is not stated (C §2). — [Photo-SLAM](https://ar5iv.labs.arxiv.org/html/2311.16728)
- **Search result.** GS-SLAM reports TUM and Replica ATE but no PSNR under perturbed poses, and a TUM pose-correction work relies on a depth sensor (search summary only). No RGB-only, perturbed-pose PSNR study on TUM surfaced. — [GS-SLAM](https://arxiv.org/pdf/2311.11700)

### Inferences
- **The two indoor RGB-only results with high recovery are far from the project's setting.**
  - SPARF (139 %) is a 3-view, TTO-scored result from a 0.39° start.
  - SC-OmniGS (96–108 %) uses 360° images, whose full field of view constrains rotation far better than a 62° perspective camera, with a protocol it does not state.
  - Neither speaks to 7° i.i.d. jitter on a handheld perspective RGB-D sequence under the strict protocol.
- **Indoor refinement can hurt accurate inputs.** Five of six photometric refiners on 3-view Replica, and classical BA on all 15 ScanNet++ rooms, made an accurate start worse. The room-scale GNC solve loosened translation from 16.1 to 29.3 mm at zero perturbation.
  - 【project data】 This matches the project's clean-input penalties (camera optimizer −4.4 to −4.6 dB on clean inputs; the earlier report's "image ≠ motion capture" effect).
- **Depth-based poses are not automatically a ceiling for rendering.** KinectFusion renders 2.5 dB worse than COLMAP on 7-Scenes under co-registration. COLMAP itself can fail on ScanNet (133.83° on 0301_00). An RGB-D pipeline's advantage is therefore robustness and metric scale, not guaranteed photometric optimality.
- **【project data】 The project's TUM numbers have no external counterpart.** There is no strict-protocol, RGB-only or RGB-D perturbed-pose study on fr1/desk or fr3/long_office_household.

### Gaps
- **No RGB-only refinement from injected per-frame noise on TUM RGB-D, ScanNet or ScanNet++ with all three PSNRs.** None was found under any protocol.
- **Look Gauss's Replica** has no noisy-fixed or ground-truth reference, and its noise units are unstated.
- **3R-GS's ScanNet PSNR columns** are not defined in the extracted text.
- **The MobileBrick study's 3DGS evaluation** is on object-scale scenes, not on its ScanNet++ rooms.

---

## 4. Reported failure regimes, and whether monocular-depth-prior methods count as "RGB-only"

### Takeaway
- **Photometric refinement has a demonstrated i.i.d. basin of about 15° RMS rotation only for BARF-type NeRFs** on synthetic inward-facing scenes with many views, scored with TTO. Combined rotation and translation noise breaks BARF much earlier (Ship: n_r = 0.04 / n_t = 0.4). Sparse views break it even from 0.39°.
- **Temporally correlated noise is tolerated far further** (BARF: 60° maximum deviation, rotation only). This makes i.i.d. per-frame jitter, as in the project, the harder regime.
- **In 3DGS:**
  - the high-recovery Self-Calibrating GS collapses on 4 of 8 scenes at noise 0.25;
  - photometric refinement of accurate cameras helps only above about 0.06–0.10°.
- **Correspondence-based RGB-only bundle adjustment has the widest basin reported for i.i.d. per-frame noise** (MobileBrick): 100 % of non-castle runs recover through 16° / 80 mm, 85 % at 32° / 160 mm. But it leaves an unaligned residual of about 14 % of the injected rotation.
- **NoPe-NeRF, CF-3DGS, InstantSplat, SPARF and the GNC bundle adjustment are RGB-only by sensor.** All of them inject learned geometric priors: monocular depth, MASt3R pointmaps or learned matches. None uses metric depth. They are best labelled "RGB + learned geometric prior" when compared with an RGB-D pipeline.

### Cited Findings

**Failure thresholds**

- **BARF (Blender, i.i.d. se(3) noise 𝒩(0, 0.15 I) ≈ 14.9° in rotation).** With coarse-to-fine it converges to 0.193°. With full positional encoding it stalls at 6.167° (22.12 vs 27.50 dB). [Proc] + [TTO] (A §1). — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **L2G-NeRF basin sweep (Ship, App. A.3).**
  - Combined noise: BARF fails at n_c = 4 (n_r = 0.04, n_t = 0.4); L2G-NeRF fails at n_c = 8 (0.08 / 0.8).
  - Rotation only: BARF up to n_r = 0.16, L2G up to 0.25.
  - Translation only: BARF up to n_t = 0.6, L2G up to 1.1.
  - "In more noisy cases (such as random init), all methods cannot converge."
  - No PSNR is given for the sweep, and the convergence criterion is undefined. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)
  - Units are not stated. Under BARF's convention (per-axis std in radians, where 0.15 corresponds to 14.9° = √3 × 0.15 rad), my conversions are:
    - n_r = 0.04 ≈ 4.0° RMS, 0.16 ≈ 15.9°, 0.25 ≈ 24.8°;
    - the per-scene Blender levels n_r = 0.01–0.09 ≈ 1.0–8.9° RMS.
- **Temporally correlated perturbation (Lego, circular trajectory; poses sampled on a subset of frames and interpolated; Table 11; RE / TE units not stated).**

  | Setting | Level | BARF | Their method |
  |---|---|---|---|
  | Rotation only | 30° | RE 0.067, 27.75 dB | RE 0.049, 28.22 dB |
  | Rotation only | 60° | RE 0.101, 26.82 dB | RE 0.050, 28.13 dB |
  | Rotation only | 90° | RE 12.103, 10.40 dB | RE 0.061, 28.03 dB |
  | Combined | 60° + 20% | RE 5.835, 11.63 dB | RE 0.077, 26.64 dB |
  | Combined | 90° + 30% | RE 46.352, 8.17 dB | RE 0.378, 22.10 dB |
  | Combined | 120° + 40% | RE 55.640, 7.7 dB | RE 16.122, 9.16 dB |

  No ground-truth-pose reference row is given.

  The authors: "BARF fails to register the camera frame under 20% translation and 60-degree rotation perturbation." — [Continuous Pose](https://arxiv.org/html/2311.17119)
- **SPARF, DTU, 3 views (Table 3):**
  - From "15% of additive gaussian noise" (initial 15° / 70), photometric-only refinement ends at 10.3° (10.7 dB);
  - correspondence-only at 1.98°;
  - photometric + correspondence at 1.85° (16.0 dB).
  - Replica, 3 views: BARF moved a 0.39° start to 3.35° (§3). — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Self-Calibrating GS (Table 6):**
  - Ship drops from 30.91 dB (noise 0) to 20.96 dB at 0.15;
  - at 0.25, Materials 15.17, Mic 18.78, Ship 15.10, Ficus 18.54 dB;
  - Chair 34.35 and Hotdog 36.53 dB hold. — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **RePose-NeRF [preprint]:** its own limitation is that it "struggles when pose noise exceeds 15°" (in the BARF 𝒩(0, 0.15 I) setting). — [RePose-NeRF](https://arxiv.org/html/2511.08545)
- **NeRF--:** breaks beyond ±20° / ±20 % on forward-facing scenes (A §1). — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **3DGS photometric refinement of accurate cameras** helps only above 0.059–0.101° of initial error, depending on learning rate. Delayed start trades the gain away (A §3). — [Rethinking](https://arxiv.org/html/2611.38785)
- **SC-OmniGS:** "All self-calibration methods fail to learn radiance fields without any pose priors" (multi-room, sparse views). — [SC-OmniGS](https://arxiv.org/html/2502.04734v1)
- **ProbProj:** "The potentially long adaptation phase is a limitation of ProbProj under large perturbations." — [ProbProj](https://arxiv.org/html/2612.18122)
- **Correspondence-based RGB-only bundle adjustment (MobileBrick; i.i.d. per-frame perturbations at 5 mm per degree; Tables 6–8).**
  - Recovery: 85 of 90 runs (all non-castle runs) at 16° / 80 mm; 72 at 32° / 160 mm (plain solve 48); 17 at 64° / 320 mm.
  - Unaligned medians (GNC):

    | Injected | 1° | 8° | 16° | 32° |
    |---|---|---|---|---|
    | Residual | 0.28° / 3 mm | 1.10° / 6 mm | 2.17° / 12 mm | 4.42° / 22 mm |

  - Classical annealed re-triangulation leaves 0.99° / 32 mm at a 1° prior. — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
- **Unverified (search snippet only):** CT-NeRF states that BARF-style methods begin to fail above about 20° of rotation error. The citation is ambiguous. — [CT-NeRF](https://arxiv.org/html/2404.13896v2)

**What the "RGB-only" pose-free methods actually use**
- **NoPe-NeRF:**
  - monocular depth (DPT) with per-frame scale and shift, plus inter-frame point-cloud and surface-photometric losses;
  - the last frame's depth scale is fixed to 1.0;
  - removing the depth loss on ScanNet raises ATE from 0.031 to 0.089 and lowers PSNR from 31.86 to 31.20 dB [TTO] (A §5). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **CF-3DGS:**
  - initialises each frame's local Gaussians from monocular depth;
  - swapping the estimator changes T&T PSNR from 29.75 dB (ZoeDepth) to 31.60 dB (DepthAnything) (Table 12);
  - adding a depth loss to global training lowered PSNR from 31.28 to 28.94 dB (A §5). — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **InstantSplat:** initialised from MASt3R pointmaps and poses; 3–12 views; TTO for 500 iterations (A §1). — [InstantSplat](https://arxiv.org/html/2403.20309)
- **LocalRF:** DPT monocular depth plus RAFT optical-flow losses on poses (A §1). — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **SPARF:** dense matches from a pretrained PDC-Net, and its Replica initial poses come from COLMAP on those matches. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **GNC bundle adjustment:** sparse feature matches plus an AR-framework pose prior. Its per-keypoint depths are optimised variables, not measurements. — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)

### Inferences
- **【project data】 Placing the project's noise against the published basins:**
  - Rotation L5 (7.34° / 4.44° RMS, i.i.d. per frame) is inside BARF's demonstrated basin (14.9°), but only for coarse-to-fine NeRF with about 100 inward-facing views and TTO scoring.
  - It is near or beyond BARF's combined-noise limit on Ship (≈4° plus translation).
  - Among 3DGS photometric methods, only Self-Calibrating GS (≈5°, TTO, synthetic) shows recovery at that level, and the generic CamP fails there.
  - Correspondence-based RGB-only bundle adjustment (MobileBrick) handles 8° i.i.d. comfortably in pose terms, and the project's RGB-D relative-pose edges are the geometric analogue.
  - So the failure-regime literature supports the project's choice of a geometric front end over photometric joint refinement at L5. It does not say how much PSNR a strict protocol would then recover.
- **Smooth noise is not comparable to i.i.d. jitter.** Correlated or smooth perturbations are tolerated at much larger magnitudes (BARF at 60° maximum deviation). Results on smooth drift therefore should not be read as evidence for i.i.d. jitter, or the reverse. The two use different metrics (maximum deviation vs RMS) on different scenes, so this is qualitative.
- **"RGB-only" is a sensor statement, not an information statement.**
  - Monocular depth (NoPe-NeRF, CF-3DGS, LocalRF) supplies relative depth up to a per-frame scale and shift.
  - MASt3R and PDC-Net supply learned correspondences or geometry.
  - None supplies metric depth, so none can fix scale the way sensor depth does, and all depend on the prior network: CF-3DGS moves 1.85 dB between depth estimators.
  - For a comparison with an RGB-D pipeline, I would put them in a separate "RGB + learned prior" row, and note that their published numbers are TTO-scored and mostly pose-free (recovery fraction undefined).
  - Under this reading, the cleanest "RGB-only" comparison points in Table 1a are CamP, Self-Calibrating GS, SC-OmniGS and BARF / L2G-NeRF (photometric) and the GNC bundle adjustment (sparse matches).

### Gaps
- **No 3DGS photometric refinement sweep with multi-degree i.i.d. noise and stated units** was found, other than Self-Calibrating GS (units unstated) and SC-OmniGS (plot only).
- **L2G-NeRF's and Self-Calibrating GS's noise units** are not stated, so my degree conversions are assumption-based.
- **The CT-NeRF ≈20° statement** was not verified in the full text.
- **The MobileBrick large-perturbation experiment** reports pose errors only. There is no 3DGS PSNR at 8–32° perturbation.
