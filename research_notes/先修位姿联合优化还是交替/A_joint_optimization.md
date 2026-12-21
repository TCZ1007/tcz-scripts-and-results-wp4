# A — Joint pose-and-map optimisation with noisy input poses (NeRF and 3DGS): noise tolerance, comparisons with frozen and pre-corrected poses, schedules, failure modes, depth constraints, and nerfstudio/gsplat internals

Conventions used in these notes:
- **Protocol tag on every number.**
  - **[TTO]**: before scoring, the test-view poses are optimised photometrically against the frozen model. This absorbs any global offset of the map and any residual test-pose error.
  - **[Sim3-test]**: test cameras are placed by a Sim(3)/Procrustes transform fitted on the training cameras. There is no photometric TTO.
  - **[fixed]**: rendered at the given test poses, with no TTO and no alignment. This is the project's protocol.
  - **[Proc]**: pose errors computed after Procrustes/Umeyama Sim(3) alignment of the training trajectory.
  - **[?]**: the protocol is not stated in the text I read.
- **Source tags.** "[code]" means verified in the official source at the stated git tag. "[preprint]" means the fetched arXiv page lists no peer-reviewed venue. Venues of well-known papers follow their usual citation and were not all re-checked.
- **Already covered in the earlier research** ([B_pose_map_joint_and_slam.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3DGS trust region 可行性/B_pose_map_joint_and_slam.md>), cited below as "B §n"). I did not re-collect these:
  - Robust GS gauge freedom and its TTO example (14.82 → 25.85 dB);
  - the NoPe-NeRF ScanNet ablation and 17.24 → 32.47 dB;
  - SPARF's match confidence, 30% pose freeze and DTU/Replica/LLFF numbers;
  - UP-NeRF; Heo et al. (hash grids); the CF-3DGS progressive-growing and depth-loss ablations; the InstantSplat ablation; JOGS;
  - BARF's LLFF Table 3; the nerfstudio camera-optimizer penalty weights.
- **Project numbers** (NF, Robust, Frozen, noise levels) come from the task brief and the earlier project report.

---

## 1. Per method: tested initial noise, basin of convergence, final pose error, PSNR with vs without pose refinement

### Takeaway
- **Photometric joint optimisation has a demonstrated basin of about 15° / 0.26 units only in one setting.** That setting is NeRF with a coarse-to-fine positional encoding (BARF), inward-facing synthetic scenes with 100 views, scored with TTO. Without coarse-to-fine, the same noise stalls at 6.2° rotation error.
- **Every controlled 3DGS study I found avoided the project's regime.** Each one did one of three things:
  - used far smaller per-frame noise (≤ 0.5–1°, ≤ 5 cm);
  - started from SfM or foundation-model pose estimates;
  - ran pose-free on forward-facing or sequential captures, where adjacent frames differ by small motions.

  The one 3DGS method shown on larger per-frame noise (Self-Calibrating GS, std up to 0.25 in unspecified units) still collapses on 4 of 8 NeRF-Synthetic scenes at the top level.
- **No paper tests 3DGS joint refinement at the project's noise levels under fixed-pose evaluation.** The project's L5 is 7.34° / 4.44° RMS rotation and 7.46 / 12.6 cm translation.
- **Almost every PSNR "with refinement" number in this literature is [TTO].** The only controlled 3DGS study without TTO ([Sim3-test]) shows refinement helps only above about 0.06–0.10° of initial error and costs 0.74 dB on accurate cameras.

### Cited Findings

**Summary table.** Details and sources are in the bullets below.

| Method (type) | Initial pose error tested | Final pose error | PSNR with refinement vs reference | Protocol |
|---|---|---|---|---|
| BARF (NeRF, c2f PE) | Blender: se(3) noise N(0, 0.15 I) ≈ 14.9° rot std, 0.26 trans; LLFF: identity | Blender 0.193° / 0.756 (×100) | Blender 27.50 vs GT-pose NeRF 29.40 dB; full-PE joint 22.12 dB | [Proc] + [TTO] |
| GARF (NeRF, Gaussian activations) | LLFF: identity only | LLFF mean 0.33° (BARF 0.84° in GARF's table) | LLFF 24.55 vs COLMAP-pose NeRF 21.99 dB | [Proc], TTO not described |
| L2G-NeRF (NeRF) | Blender: n_r 0.01–0.09, n_t 0.3–0.7 per scene; LLFF identity | Blender 0.15° (BARF 7.02°) | Blender 28.62 vs GT 29.42 dB; BARF 20.51 dB | [Proc] + [TTO] |
| CamP (Zip-NeRF + preconditioner) | 360: initial 0.565°, p 0.045, f 55.7 px; Synthetic: 1.640°, 0.691, 204 px | 360: 0.426–0.432°; Synthetic: 0.420° | 360: 18.50 → 28.22 dB; Synthetic: 14.92 → 28.29 dB | [TTO] (100 steps) |
| NeRF-- (NeRF, forward-facing) | BLEFF up to ±20° / ±20% | t010 r010: 4.45° | LLFF 22.48 vs COLMAP-NeRF 23.52 dB | Sim(3) + [TTO] |
| NoPe-NeRF (NeRF + mono depth) | identity / pose-free | ScanNet ATE 0.030; T&T 0.006 | ScanNet 31.86; T&T 26.34 dB | [TTO], Sim(3) |
| LocalRF (TensoRF, progressive) | identity, sequential video | not reported | T&T 22.85 (COLMAP init, refined) / 20.41 (self-calibrated) dB | [TTO] for self-calibrated |
| CF-3DGS (3DGS, sequential) | pose-free | T&T ATE 0.004 | T&T 31.28 dB | [TTO] |
| InstantSplat (3DGS + MASt3R init) | MASt3R init, 3–12 views | T&T ATE 0.0101 (12 views) | no 3DGS PSNR in v6 | [TTO] (500 iterations) |
| Look Gauss, No Pose (3DGS) | LLFF identity; localisation ±15°/axis, ±0.15; Replica tangent std 0.05 | LLFF joint 1.529°; localisation 98.7% < 5° | LLFF 25.19; T&T 31.24 dB | [TTO] (≤ 200 steps) |
| Self-Calibrating GS (3DGS) | noise std 0–0.3 (units not given) | 0.919° (Table 5) | 32.84 vs no-pose-opt 16.54 dB | [TTO] |
| Rethinking 3DGS for degraded inputs [preprint] | 0.052° (BA) + injected 0–0.5° | ≈ 0.062–0.074° for every start | −0.74 … +5.87 dB vs fixed cameras | [Sim3-test] |

**BARF (ICCV 2021).** LLFF numbers are in B §1.
- **Synthetic noise.** Camera poses get additive noise δp ~ N(0, 0.15 I) in se(3), which "corresponds to a standard deviation of 14.9° in rotation and 0.26 in translational magnitude." Intrinsics are known. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **Blender means (8 scenes, Table 2):**

  | Variant | Rotation error | Translation error (×100) | PSNR | SSIM | LPIPS |
  |---|---|---|---|---|---|
  | Full PE | 6.167° | 11.303 | 22.12 dB | 0.821 | 0.205 |
  | w/o PE | 0.202° | 0.768 | 26.78 dB | 0.917 | 0.087 |
  | BARF | 0.193° | 0.756 | 27.50 dB | 0.930 | 0.065 |
  | Reference NeRF (GT poses) | – | – | 29.40 dB | 0.936 | 0.057 |

  — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **Protocol.**
  - Pose errors: Procrustes on camera centres [Proc].
  - View synthesis: "an additional step of test-time photometric optimization on the trained models" [TTO]. The text does not say whether the GT-pose reference also received TTO.
  - LLFF test views: brought into the optimised frame by the Procrustes alignment. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **Basin.** BARF gives no noise level at which it fails. Appendix A's basin analysis is qualitative (a 2D, 0.5-pixel error contour). Full PE on LLFF makes the poses "diverge to incorrect camera poses." — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)

**GARF.** The arXiv page lists no venue; it is commonly cited as ECCV 2022.
- **Setting.** Gaussian activations replace positional encoding, so no coarse-to-fine schedule is needed. There is no Blender or noise experiment. LLFF is initialised at identity. — [GARF abstract](https://arxiv.org/abs/2204.05735); [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735)
- **LLFF Table 1 (per scene; the paper prints no means; means are my computation over 8 scenes):**

  | Method | Rotation error | Translation error (×10⁻²) | PSNR |
  |---|---|---|---|
  | BARF (GARF's run) | 0.84° | 0.42 | 23.33 dB |
  | GARF | 0.33° | 0.30 | 24.55 dB |
  | Reference NeRF (COLMAP poses) | – | – | 21.99 dB |

  - Worst BARF scene: horns, 3.50° vs GARF 0.03°.
  - Protocol: Sim(3) Procrustes against COLMAP poses [Proc]. TTO is not described [?]. — [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735)
- **Cross-paper inconsistency.** GARF's BARF mean (23.33 dB) differs from BARF's own LLFF mean (23.97 dB, B §1). Look Gauss, No Pose lists GARF LLFF at 24.55 dB / 0.280° / 0.269, a slightly different rotation error from my 0.33°. — [Look Gauss, No Pose](https://ar5iv.labs.arxiv.org/html/2410.08743)

**L2G-NeRF (CVPR 2023).**
- **Noise.**
  - Synthetic: ξ ~ N(0, nI) with scene-specific n_r / n_t, from chair 0.01 / 0.4 to ship 0.09 / 0.7. The perturbation is right-multiplied ("differs from BARF's," which left-multiplies), and no degree conversion is given.
  - LLFF: identity initialisation. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505); [abstract](https://arxiv.org/abs/2211.11505)
- **Means [Proc] + [TTO]:**

  | Dataset | Metric | Naive | BARF | L2G-NeRF | Reference NeRF |
  |---|---|---|---|---|---|
  | Synthetic (Table 2) | Rotation error | 6.06° | 7.02° | 0.15° | – |
  | Synthetic | Translation error (×100) | 70.58 | 29.84 | 0.61 | – |
  | Synthetic | PSNR | 12.57 dB | 20.51 dB | 28.62 dB | 29.42 dB (GT poses) |
  | LLFF (Table 3) | Rotation error | 86.77° | 0.55° | 0.46° | – |
  | LLFF | PSNR | 11.09 dB | 24.23 dB | 24.54 dB | 22.44 dB (SfM poses) |
  | iPhone "Toys" | Rotation error | 14.22° | 179.73° | 0.42° | – |
  | iPhone "Toys" | PSNR | 15.55 dB | 11.29 dB | 29.58 dB | 32.90 dB |

  — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)
- **Basin sweep (Ship, Appendix A.3):**
  - Base noise n_r = 0.01, n_t = 0.1, scaled by n_c = 2…9.
  - BARF fails at n_c = 4 (n_r = 0.04, n_t = 0.4); L2G-NeRF fails at n_c = 8.
  - Rotation only: BARF converges up to n_r = 0.16, L2G-NeRF up to 0.25.
  - Translation only: BARF up to n_t = 0.6, L2G-NeRF up to 1.1.
  - "In more noisy cases (such as random init), all methods cannot converge."
  - Stated limitation: it cannot recover from identity in inward-facing 360° scenes "where large displacements of rotation exist." — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)

**SPARF (CVPR 2023).** Already in B §1/§4. With 3 views and 15% noise on DTU, photometric-only refinement ends at 10.3°; full SPARF ends at 1.81°; poses are frozen after 30% of iterations.

**CamP (SIGGRAPH Asia 2023; venue not re-checked).**
- **Perturbations (no degree values given):**
  - Perturbed-360: look-at point and position + N(0, 0.005) each; focal × exp N(0, log 1.02); a shared distance/focal "dolly zoom" factor exp N(0, log 1.05). Initial errors (Table 2, "No camera opt." row): R 0.565°, p 0.045 world units, f 55.7 px.
  - Perturbed-Synthetic: N(0, 0.1), focal exp N(0, log 1.2), shared exp N(0, log 1.1). Initial errors: R 1.640°, p 0.691, f 204.4 px.
  - ARKit: phone poses, with no synthetic noise. — [CamP](https://arxiv.org/html/2308.10902)
- **Perturbed-360 (Table 2):**

  | Method | PSNR | R | p |
  |---|---|---|---|
  | No camera opt. | 18.50 dB | 0.565° | 0.045 |
  | SCNeRF | 25.13 dB | 0.672° | 0.047 |
  | SCNeRF + CamP | 26.57 dB | – | – |
  | SE3+Focal+Intrinsics | 27.59 dB | – | – |
  | SE3+Focal+Intrinsics + CamP | 28.22 dB | 0.432° | 0.022 |
  | FocalPose+Intrinsics + CamP | 28.14 dB | 0.426° | 0.016 |

  — [CamP](https://arxiv.org/html/2308.10902)
- **Perturbed-Synthetic (Table 3):**

  | Method | PSNR | Rotation error |
  |---|---|---|
  | No camera opt. | 14.92 dB | 1.640° |
  | SE3 | 18.96 dB | 1.382° |
  | SE3 + CamP | 21.37 dB | 0.957° |
  | FocalPose + CamP | 28.29 dB | 0.420° |

  — [CamP](https://arxiv.org/html/2308.10902)
- **ARKit (Table 5):** 21.12 dB without camera optimisation vs 25.97 dB with FocalPose+Intrinsics+CamP. — [CamP](https://arxiv.org/html/2308.10902)
- **Protocol.** Test cameras are estimated by TTO following BARF: Adam at learning rate 1e-3 for 100 steps, with FocalPose+Intrinsics and preconditioning for all methods. Procrustes is omitted because it "breaks when the focal length of a camera changes significantly" [TTO]. — [CamP](https://arxiv.org/html/2308.10902)
- **Internal inconsistency.** The text claims CamP improves PSNR "between 4.3 and 6.8dB for all camera parameterizations," but the Perturbed-360 table shows only about +0.5 to +1.4 dB. — [CamP](https://arxiv.org/html/2308.10902)

**NeRF-- (arXiv 2102.07064; venue not re-checked).** Added for the forward-facing basin.
- **BLEFF results.** The benchmark has 14 scenes × 16 trajectory variants, perturbed by ±aaa% translation and ±bbb° rotation.
  - Full 6-DoF noise: "both methods start failing at t020 r020."
  - Translation: NeRF-- and COLMAP "start breaking when translation noise >±20%." Rotation breaks above ±20°.
  - At t010 r010 (COLMAP vs NeRF--): rotation error 13.65° vs 4.45°; PSNR 33.92 vs 33.24 dB. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **LLFF:** NeRF-- 22.48 dB vs NeRF with COLMAP poses 23.52 dB. Protocol: Sim(3) Umeyama alignment, then "gradient-driven pose alignment" of each test view with the NeRF fixed [TTO]. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **Limitations:**
  - forward-facing only;
  - 360° Lego failed;
  - "track-to-object" motion gives no usable pose signal, even with less than ±20° rotation. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)

**NoPe-NeRF (CVPR 2023).** The ablation is in B §1.
- **Main results (pose-free) [TTO "Neighbour + opt"; Sim(3) for ATE]:**

  | Dataset | Method | PSNR | ATE |
  |---|---|---|---|
  | ScanNet | NoPe-NeRF | 31.86 dB | 0.030 |
  | ScanNet | BARF | 31.41 dB | 0.117 |
  | ScanNet | NeRFmm | 29.97 dB | 0.224 |
  | ScanNet | SC-NeRF | 30.60 dB | 0.098 |
  | Tanks & Temples | NoPe-NeRF | 26.34 dB | 0.006 |
  | Tanks & Temples | BARF | 23.42 dB | 0.078 |

  — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **Ground truth.** ScanNet uses the dataset-provided poses. T&T uses COLMAP poses as "ground truth."
- **COLMAP vs NoPe-NeRF on ScanNet** (RPE_t / RPE_r / ATE): 0.713 / 0.182 / 0.022 vs 0.808 / 0.180 / 0.030. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **Stated failure modes.** Prior methods "fail in dramatic camera motions"; COLMAP "performs poorly in low-texture scenes and sometimes fails." The authors hypothesise that one-stage joint optimisation from random initialisation can be trapped in local minima. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)

**LocalRF (CVPR 2023).**
- **Initialisation and losses.**
  - Starts from 5 identity poses. Each new frame is initialised from the previous pose, and one frame is added every 100 iterations.
  - Each frame gets 600 refinement iterations, with rotation lr 5e-3 and translation lr 5e-4.
  - Monocular depth (DPT) and RAFT optical-flow losses constrain the poses. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **Results.** No pose errors are reported, and there is no depth or flow ablation.
  - Static Hikes ablation: without progressive optimisation 14.55 dB vs full 18.83 dB.
  - Limitations: "sudden rotations can break pose estimation"; there is no global BA or loop closure ("not a complete SLAM system"). — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)

**CF-3DGS (CVPR 2024).**
- **Tanks & Temples (Tables 1–2):**

  | Method | PSNR | RPE_t (×100) | RPE_r | ATE |
  |---|---|---|---|---|
  | CF-3DGS | 31.28 dB | 0.041 | 0.069° | 0.004 |
  | NoPe-NeRF | 26.34 dB | 0.080 | 0.038° | 0.006 |
  | BARF | 23.42 dB | 1.046 | 0.441° | 0.078 |

  - Protocol: TTO initialised from the closest training pose [TTO]; Procrustes/Umeyama against COLMAP "GT" [Proc]. — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **Pose learning rate.** "The initial learning rate is set to 10^-5 and gradually decay to 10^-6 until convergence." The text does not explicitly say this applies only to poses. The local 3DGS runs 500 iterations and the pose step 300 steps. — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **Stated limitations.**
  - Restricted to "video streams or ordered image collections."
  - The pose step relies only on photometric loss, which the authors blame for its weaker RPE vs NoPe-NeRF.
  - Depth-estimator choice matters (Table 12): ZoeDepth 29.75 dB vs DepthAnything 31.60 dB. — [CF-3DGS](https://arxiv.org/html/2312.07504)

**InstantSplat (arXiv 2403.20309 v6; venue not confirmed).**
- **Initialisation.** MASt3R; no injected noise.
- **T&T ATE (3 / 6 / 12 views, Table 2):** InstantSplat-XL 0.0189 / 0.0164 / 0.0101; CF-3DGS 0.1937 / 0.1572 / 0.1031; NoPe-NeRF 0.2828 / 0.1431 / 0.1029. ATE is measured against COLMAP poses from all dense views, "with ground truth scale."
- **PSNR.** The v6 3DGS tables report SSIM and LPIPS only. With 2D-GS (3 / 6 / 12 views), InstantSplat gives 21.90 / 24.99 / 26.07 dB vs 15.09 / 19.88 / 23.70 dB without it. Protocol: [TTO], 500 iterations. — [InstantSplat](https://arxiv.org/html/2403.20309)
- **Settings and limitations.** 200 (S) / 1,000 (XL) optimisation iterations; the pose learning rate is not given. Limited to fewer than "hundreds of images." — [InstantSplat](https://arxiv.org/html/2403.20309)

**Look Gauss, No Pose (arXiv 2410.08743; venue not stated on the page).**
- **Localisation against a trained 3DGS (LLFF).** Initial rotation is drawn from U[−15°, 15°] per axis and translation from U[−0.15, 0.15]. Rot@5° = 98.7% and Pos@0.05 = 95.5% (mean 0.185 / 0.041), vs piNeRF-multi 80.8% / 76.0%. — [Look Gauss, No Pose](https://ar5iv.labs.arxiv.org/html/2410.08743)
- **Joint optimisation.**
  - LLFF from identity: 25.19 dB, 1.529°, 0.314. Baselines: BARF 23.09 dB / 1.580°, MRHE 24.79 dB / 0.384°.
  - Replica (tangent-space noise, std 0.05): 34.335 dB, ATE 0.051.
  - T&T: 31.24 dB vs CF-3DGS 31.28 dB.
  - Protocol: TTO up to 200 steps [TTO]; Procrustes for all pose metrics. There is no noise sweep. — [Look Gauss, No Pose](https://ar5iv.labs.arxiv.org/html/2410.08743)

**Self-Calibrating Gaussian Splatting (arXiv 2502.09563).**
- **Noise.** NeRF-Synthetic with Gaussian noise of std 0–0.3 on rotation angles, camera centres and focal lengths. The units and parameterisation are not stated. — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **Table 5 (noise level not stated):**

  | Method | PSNR | Position error | Orientation error |
  |---|---|---|---|
  | 3DGS, no pose optimisation | 16.54 dB | 0.2911 | 5.015° |
  | CamP | 19.07 dB | 0.1879 | 5.619° |
  | Self-Cal GS | 32.84 dB | 0.0082 | 0.919° |

  — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **Table 6, per noise level (Self-Cal GS only), PSNR in dB:**

  | Scene | Noise 0 | 0.1 | 0.15 | 0.2 | 0.25 |
  |---|---|---|---|---|---|
  | Ship | 30.91 | 28.66 | 20.96 | 16.80 | 15.10 |
  | Materials | 29.99 | – | – | – | 15.17 |
  | Mic | 35.34 | – | – | – | 18.78 |
  | Ficus | 34.85 | – | – | – | 18.54 |
  | Hotdog | 37.67 | – | – | – | 36.53 |
  | Chair | 35.81 | – | – | – | 34.35 |

  — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **Protocol and CamP failure.** Pose errors are computed after a "global rigid transformation"; rendering is scored after TTO "to adjust for a potential global offset" [TTO]. CamP "tend[s] to fall into local minima when the initial camera poses contain substantial errors." — [Self-Cal GS](https://arxiv.org/html/2502.09563)

**"Rethinking 3DGS for Degraded Inputs in the Era of Foundation Models" (arXiv 2611.38785, 28 Nov 2026) [preprint].** This is the closest controlled 3DGS study to the project.
- **Setup.**
  - Trainer and pose model: a gsplat-based trainer with a per-camera 6-DoF offset "applied on the left in the camera frame," and Adam at 1e-4 decayed to 1% over 7k steps.
  - Scenes: DTU scan69/106, CO3D 110/245, T&T Barn/Ignatius.
  - Starting point: BA cameras with 0.052° mean rotation error, plus injected noise. — [Rethinking](https://arxiv.org/html/2611.38785)
- **ΔPSNR, pose optimisation minus fixed cameras (Table A9) [Sim3-test]:**

  | Injected | Error before | Error after | ΔPSNR |
  |---|---|---|---|
  | 0° | 0.052° | 0.067° | −0.74 dB |
  | 0.02° | 0.059° | 0.067° | −0.63 dB |
  | 0.05° | 0.075° | 0.063° | −0.01 dB |
  | 0.1° | 0.117° | 0.065° | +1.23 dB |
  | 0.2° | 0.207° | 0.062° | +3.15 dB |
  | 0.5° | 0.497° | 0.074° | +5.87 dB |

  — [Rethinking](https://arxiv.org/html/2611.38785)
- **Evaluation.** "Test cameras are never optimized." A Sim(3) fitted between predicted and reference training cameras maps the reference test cameras into each method's frame [Sim3-test]. — [Rethinking](https://arxiv.org/html/2611.38785)
- **Pose-free comparison (Table 1b) [Sim3-test], PSNR in dB:**

  | Method | T&T | CO3D | Mip-NeRF 360 | DTU |
  |---|---|---|---|---|
  | COLMAP reference | 28.62 | 32.30 | 28.32 | 31.74 |
  | CF-3DGS | 16.42 | 14.04 | 14.48 | 16.83 |
  | MASt3R+GS | 20.12 | 24.52 | 18.35 | 25.12 |
  | 3R-GS | 22.12 | 25.92 | 20.68 | 25.89 |
  | Standard 3DGS on VGGT-Ω + SIFT-BA cameras (fixed) | 27.89 | 30.25 | 27.98 | 32.14 |

  For the last row, the VGGT-Ω + BA cameras reduce the mean rotation error from 0.567° to 0.068°. — [Rethinking](https://arxiv.org/html/2611.38785)

**3R-GS (arXiv 2504.04294; venue not verified).**
- **Setup.** Starts from MASt3R-SfM. The fetched text describes the baseline as gsplat 3DGS with camera optimisation on MASt3R-SfM poses.
- **Selected scenes (baseline → 3R-GS):**

  | Scene | PSNR | Rotation error |
  |---|---|---|
  | Truck | 20.91 → 24.82 dB | 0.83° → 0.16° |
  | bicycle | 17.52 → 24.89 dB | 1.07° → 0.09° |
  | DTU scan83 | 28.36 → 28.44 dB | 0.26° → 0.19° |

- **Protocol:** test poses by TTO [TTO]; pose metrics with Procrustes on camera locations. — [3R-GS](https://arxiv.org/html/2504.04294)

**TrackGS (arXiv 2502.19800).**
- **T&T means:** PSNR 26.18 dB vs CF-3DGS 17.40 dB. RPE_t / RPE_r / ATE: 0.020 / 0.133 / 0.004 vs 0.213 / 0.759 / 0.020.
- **Synthetic set:** COLMAP+3DGS 32.26 dB (ATE 0.00020), TrackGS 32.58 dB (0.00018), CF-3DGS 17.30 dB.
- **Protocol:** [TTO]; Umeyama alignment. — [TrackGS](https://arxiv.org/html/2502.19800)

**Gaussian Splatting on the Move (arXiv 2403.13327 v3; built on nerfstudio 1.1.0 Splatfacto).**
- Synthetic scenes have "translational and angular pose noise," with no magnitude stated. Baseline 13.97–20.95 dB vs full method 24.03–36.30 dB.
- In the factory scene the pose optimisation "converged to a local minimum" (24.03 dB). — [GS on the Move](https://arxiv.org/html/2403.13327v3)

**Neural RGB-D Surface Reconstruction (CVPR 2022; venue not re-checked).**
- Poses are initialised from BundleFusion and refined jointly with the depth/SDF and colour losses.
- Noise test on the synthetic "whiteroom" scene:
  - reconstruction stays robust "up to 5 cm and 5°";
  - pose refinement stays robust up to 3 cm and 3°;
  - at noise std ≥ 10 cm, "some cameras are initially positioned inside geometry, preventing our method from refining their position." — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)

**For basin scale: localisation against a fixed NeRF (iNeRF, IROS 2021).**
- Synthetic initial errors: rotation within [−40°, 40°] about a random axis, translation within [−0.2, 0.2] m per axis. After optimisation, 71% end below 5° and 73% below 5 cm.
- LLFF (±0.1 m): 55% / 39%.
- The loss "is non-convex over the 6DoF space of SE(3)." — [iNeRF](https://ar5iv.labs.arxiv.org/html/2012.05877)

**For the cost of not refining: frozen-noise 3DGS sensitivity on an indoor RGB-D scene (CF-Splat, arXiv 2610.22108).**
- Scene and noise: BundleFusion apt0, per-axis std 0°/0 cm, 0.1°/0.5 cm, 0.3°/2 cm and 1°/5 cm.
- Vanilla 3DGS PSNR at these levels: 28.08 / 26.56 / 23.00 / 19.62 dB.
- Protocol caveats:
  - "Camera pose perturbations are applied to both the input and test views."
  - The paper does not say whether poses were optimised [?]. — [CF-Splat](https://arxiv.org/html/2610.22108)

### Inferences
- **Scale mismatch with the literature.**
  - The project's rotation L5 (7.34° RMS on fr1) is about half of BARF's 14.9° std. BARF's recovery depends on three things the project lacks: coarse-to-fine positional encoding (full PE stalls at 6.17°), 100 inward-facing views, and TTO scoring.
  - Splatfacto has no frequency annealing. Its only coarse phase is the 4× / 2× image downscale for the first 6,000 steps (`num_downscales=2`, `resolution_schedule=3000`, [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)).
  - Every controlled refinement study on real scenes I found starts at ≤ 0.5–1°: Rethinking ≤ 0.5° (3DGS), constrained optimisation ≤ 0.6° (3DGS, see §2), CamP-360 0.565° (Zip-NeRF). The 3DGS methods that start from identity work on forward-facing or sequential captures where adjacent frames differ by small motions (Look Gauss, No Pose on LLFF; CF-3DGS).
  - I therefore found no evidence that a photometric 3DGS joint optimiser can correct several degrees of per-frame independent noise. The Mixed level (2° + 3 cm) sits at the edge of the NeRF evidence: Neural RGB-D, with depth, refines up to 3 cm / 3°. It lies outside the 3DGS evidence.
- **Pixel scale** (my conversion; f ≈ 540 px):
  - Rethinking's harm/benefit crossover of 0.06–0.10° is about 0.6–0.9 px.
  - The project's Mixed rotation of 2° is about 19 px, and L5 rotation about 70 px.
  - Photometric 3DGS refinement is therefore shown to work as a sub-pixel to few-pixel corrector. The project's injected errors are 20–100× larger.
- **Protocol dominates reported effect sizes.** CF-3DGS reports 31.28 dB on T&T in its own [TTO] evaluation, but scores 16.42 dB under Rethinking's [Sim3-test] and 17.40 dB in TrackGS's [TTO] re-run.
  - Frame sampling and reproduction also differ: TrackGS mentions sparser sampling, 20 fps → 4 fps. So not all of the gap is protocol.
  - Literature numbers should be read as upper bounds for a [fixed] protocol.

### Gaps
- GARF, CamP and Look Gauss, No Pose report no noise sweep. Self-Calibrating GS does not state its noise units. L2G-NeRF gives no degree equivalents.
- I found no 3DGS study that sweeps per-frame independent noise into the multi-degree / ~10 cm range, and none that scores refinement at the given test poses with no alignment.
- PoRF was read at abstract level only (see §2), and SPARF was not re-read (B §1).

---

## 2. Direct comparisons: joint refinement vs frozen noisy (or accurate) poses vs poses corrected beforehand and then frozen

### Takeaway
Three consistent patterns:
- **Large initial error, scored with TTO.** Joint refinement beats frozen noisy poses by a lot: about +4 to +16 dB for the stronger joint variants in CamP, the constrained-optimisation paper and Self-Calibrating GS. The weakest variant, CamP inside Self-Calibrating GS's table, gains +2.5 dB.
- **Accurate initial poses (COLMAP, BA, robot kinematics).** Joint refinement is neutral to harmful. The size of the harm depends on the protocol:

  | Protocol | Effect of joint refinement | Source |
  |---|---|---|
  | [TTO] | ±0.06 to ±0.7 dB | Nerfstudio paper; CamP |
  | [Sim3-test] | −0.74 dB | Rethinking |
  | [fixed], no alignment | about −5.6 dB mean on held-out views | Industrial-robot Nerfacto study |

  The [fixed] row is the project's protocol, and the project's own −4.4 to −4.6 dB is in line with it.
- **When a geometric or SfM pre-correction succeeds, "pre-correct, then train with frozen poses" matches or beats joint refinement.** Examples: COLMAP beats unconstrained joint by 1.9–3.9 dB in 3 of 4 scenes (coarse-SLAM study, [TTO]); task-specific joint methods trail fixed recovered cameras by 0.89 dB ([Sim3-test]); NoPe-NeRF's two-stage variant ≥ its own joint variant.
- **The best pipelines use joint optimisation only as a constrained refinement stage on top of a pre-correction.** Examples: a barrier-constrained refinement, MASt3R-SfM → 3R-GS, COLMAP → PoRF, BundleFusion → Neural RGB-D, COLMAP → Adam-SLAM then retrain.

### Cited Findings

**Summary table.** "Pre-corrected" means SfM, BA or geometric registration, then frozen-pose training.

| Study (setting) | Frozen noisy / input poses | Joint refinement | Pre-corrected, or two-stage (joint → frozen retrain) | Protocol |
|---|---|---|---|---|
| CamP, Perturbed-360 | 18.50 | 25.13–28.22 | unperturbed COLMAP, frozen: 28.27 | [TTO] |
| CamP, Perturbed-Synthetic | 14.92 | 18.96–28.29 | – | [TTO] |
| CamP, ARKit phone poses | 21.12 | 25.50–25.97 | – | [TTO] |
| CamP, unperturbed 360 (COLMAP init) | 28.27 (COLMAP frozen) | 27.60 (SCNeRF param) … 28.86 | (row = pre-corrected baseline) | [TTO] |
| Self-Calibrating GS, NeRF-Synthetic | 16.54 | CamP 19.07; theirs 32.84 | – | [TTO] |
| Coarse SLAM poses (Cafeteria / Office / Laboratory / Town) | 19.23 / 17.49 / 18.35 / 16.12 | unconstrained 26.89 / 23.96 / 26.11 / 20.18; constrained 29.05 / 26.07 / 28.64 / 24.52 | COLMAP 17.03 (failed) / 25.82 / 28.30 / 24.07 | [TTO], 500 iterations |
| Rethinking (BA cameras + injected noise) | fixed | −0.74 dB (0°) … +5.87 dB (0.5°) vs fixed | – | [Sim3-test] |
| Rethinking (21 pose-free scenes, matched recovered inputs) | – | task-specific joint methods −0.89 dB on average (18 of 21 pairs shrink) | standard 3DGS with fixed recovered cameras 29.28 dB, within 0.75 dB of COLMAP | [Sim3-test] |
| NoPe-NeRF (T&T / ScanNet) | – | 26.34 / 31.86 | two-stage "Ours-r" 26.73 / 31.88; COLMAP+NeRF 26.61 / 31.53 | [TTO] |
| CF-3DGS (T&T) | – | 31.28 | COLMAP+3DGS 30.20 | [TTO] |
| Look Gauss, No Pose (LLFF / T&T) | – | 25.19 / 31.24 | 3DGS+COLMAP 24.56 / 30.50 | [TTO] |
| LocalRF (T&T, 9 scenes) | COLMAP fixed 22.40 | COLMAP-init refined 22.85; self-calibrated 20.41; BARF COLMAP-init refined 9.62 | (COLMAP fixed is the pre-corrected row) | [TTO] for self-calibrated; [?] otherwise |
| BARF / GARF / L2G-NeRF (LLFF, joint from identity) | – | 23.97 / 24.55 / 24.54 | NeRF with SfM poses 22.56 / 21.99 / 22.44 | [Proc]; TTO for BARF and L2G-NeRF |
| NeRF-- (LLFF) | – | 22.48 | COLMAP-NeRF 23.52 | Sim(3) + [TTO] |
| Nerfstudio paper (Nerfacto, Nerfstudio dataset) | without pose optimisation 20.93 | 20.99 | – | [TTO] |
| Industrial robot study (Nerfacto, 6 datasets) | COLMAP 26.1–37.8; robot kinematics 26.6–37.1 | mean −5.6 dB (COLMAP), −5.7 dB (robot) | – | **[fixed]** |
| GS on the Move (Splatfacto, smartphone, COLMAP poses) | without pose optimisation 27.44 | 28.59 | – | [TTO] |
| Adam-SLAM "last mile" (Mip-NeRF 360-type scenes) | COLMAP 28.36 | refine cameras with 3DGS, then retrain: 28.79 | – | [?] |
| TrackGS (synthetic) | – | 32.58 | COLMAP+3DGS 32.26 | [TTO] |

All values in the table are PSNR in dB, except relative entries marked "vs fixed" and "mean −x dB."

**Details and sources**
- **CamP.**
  - With unperturbed COLMAP initialisation, joint refinement changes PSNR by −0.67 to +0.59 dB vs frozen COLMAP poses (27.60 SCNeRF; 28.48 SE3; 28.86 FocalPose+Intrinsics+CamP vs 28.27).
  - On perturbed 360, the best joint result (28.22) essentially recovers the frozen-COLMAP result (28.27), while rotation error stays at 0.43°.
  - Protocol: [TTO], 100 Adam steps. — [CamP](https://arxiv.org/html/2308.10902)
- **Constrained optimisation from coarse multi-camera SLAM poses (arXiv 2504.09129).**
  - Unconstrained joint optimisation gains 4.1–7.8 dB over fixed SLAM poses. COLMAP-posed 3DGS is still 1.9–3.9 dB better than unconstrained joint in Office, Laboratory and Town; COLMAP failed on Cafeteria at 17.03 dB.
  - The barrier-constrained, preconditioned method beats both.
  - Preparation time: COLMAP 4–12 h vs 5 min for the method.
  - Protocol: test poses refined with the 3DGS frozen, lr 5e-4 for 500 iterations, following InstantSplat [TTO]. The paper reports no ground-truth pose errors. — [Constrained GS](https://arxiv.org/html/2504.09129v1)
- **Rethinking (3DGS, [Sim3-test]).**
  - Standard 3DGS on recovered cameras (VGGT-Ω + SIFT + two BA rounds) reaches 29.28 dB over all pose-free scenes. That is +5.81 dB over 3R-GS and "within 0.75 dB of the COLMAP-pose reference."
  - With matched inputs, the task-specific methods' gain over standard 3DGS goes from +1.69 dB (native inputs) to −0.89 dB (recovered inputs).
  - 3R-GS "increases BA rotation error in 14 of 21 scenes." — [Rethinking](https://arxiv.org/html/2611.38785)
- **NoPe-NeRF.**
  - "Ours-r" first trains with all losses to estimate poses, then fixes them and trains a NeRF from scratch with the original NeRF settings.
  - Results: T&T 26.73 vs joint 26.34 vs COLMAP+NeRF 26.61; ScanNet 31.88 vs 31.86 vs 31.53 [TTO]. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **CF-3DGS vs COLMAP+3DGS (Table 7).** 31.28 vs 30.20 dB [TTO]. CF-3DGS is lower on Museum and Ballroom, and COLMAP+3DGS scores 20.91 dB on Horse. — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **LocalRF (Table 1).**
  - Joint refinement from COLMAP initialisation adds +0.45 dB for LocalRF (22.40 → 22.85).
  - For BARF and SCNeRF on long unbounded trajectories it is catastrophic: BARF 9.62 dB, SCNeRF 15.88 dB, vs 21.09 dB for COLMAP-fixed Mip-NeRF 360.
  - Fully self-calibrated LocalRF ends 1.99 dB below COLMAP-fixed LocalRF. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **Industrial-robot NeRF study (arXiv 2405.04345).**
  - Pose refinement in Nerfacto is "following the refinement approach of BARF."
  - With refinement, PSNR on held-out views falls on 11 of 12 configurations:
    - COLMAP poses: 31.3 → 25.0, 31.0 → 23.8, 32.1 → 23.1, 29.0 → 23.4, 26.1 → 27.3, 37.8 → 31.1 dB;
    - robot-kinematics poses: 31.3 → 25.1, 30.1 → 25.2, 31.3 → 23.2, 26.6 → 22.8, 33.3 → 28.1, 37.1 → 31.1 dB.
  - The mean change is −5.6 dB (COLMAP) and −5.7 dB (robot), my computation.
  - The authors' wording: "the pose refinement leads to a considerable deterioration," the poses "become less accurate due to the simultaneous optimization," and "the refined renders are rotated and shifted relative to the reference." They attribute this to "higher ambiguity" plus already-accurate inputs.
  - Protocol: held-out evaluation images; no test-time pose optimisation or alignment is described for the rendering metrics [fixed]. — [Industrial NeRF](https://arxiv.org/html/2405.04345)
- **Nerfstudio paper (Table 2).**
  - Nerfacto 20.99 / 0.663 / 0.389 vs "w/o pose" 20.93 / 0.659 / 0.393 (PSNR / SSIM / LPIPS).
  - Per-scene results are mixed. On "person," the variant without pose optimisation is higher (25.52 vs 25.17).
  - Evaluation "employ[s] Adam optimizers to optimize the evaluation camera poses" [TTO]. — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
- **Gaussian Splatting on the Move (Splatfacto, nerfstudio 1.1.0).** On 11 smartphone scenes with COLMAP poses, removing only pose optimisation from the full method lowers the average from 28.59 to 27.44 dB, a range of +0.19 to +3.51 dB per scene. The full method also compensates rolling shutter and motion blur. Test-frame poses are optimised with Gaussians fixed because of gauge freedom [TTO]. — [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **Adam-SLAM (arXiv 2508.20526).** Starts from the dataset's COLMAP calibration and alternates 3DGS training with per-camera fine-tuning. The model is then "retrained with the original 3DGS code." Average PSNR 28.36 → 28.79 dB; Kitchen regresses (31.55 → 31.50). — [Adam-SLAM](https://arxiv.org/html/2508.20526v1)
- **PoRF (ICLR 2024; abstract only).** Joint refinement from COLMAP poses (DTU) cuts rotation error by 78% and Chamfer distance from 3.48 to 0.85 mm. From ARKit poses (MobileBrick), F1 rises from 69.18 to 75.67, above the 75.14 obtained with the dataset's GT poses. — [PoRF](https://arxiv.org/abs/2310.07449)
- **Neural RGB-D.** Starting from BundleFusion (depth-based) poses, joint refinement gives:
  - pose error 0.033 m / 0.571° → 0.021 m / 0.144° (COLMAP: 0.038 m / 0.692°);
  - geometry, without vs with pose optimisation: C-ℓ1 0.049 → 0.044, IoU 0.655 → 0.747.
  - Not uniform: on Kitchen 2, position error worsened (0.083 m vs BundleFusion 0.050 m) while rotation improved. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)

### Inferences
- **The project's 1.5–3.5 dB deficit of NF vs pose-graph pre-correction is typical.** It matches the only comparable joint-vs-SfM numbers from coarse poses in 3DGS: COLMAP beats unconstrained joint by 1.9–3.9 dB, and that is under TTO, which favours joint methods. The literature does not suggest that a better-tuned plain joint optimiser would overtake a working geometric pre-correction. It suggests adding constraints or preconditioning, or using joint optimisation as a short refinement stage after pre-correction.
- **The size of the clean-input penalty tracks how much gauge the protocol forgives.** The effect of refining accurate poses is about zero with TTO (+0.06 dB in the Nerfstudio paper; −0.67 to +0.59 dB in CamP). It is −0.74 dB with Sim(3)-mapped test cameras, about −5.6 dB at fixed poses (industrial Nerfacto), and −4.4 to −4.6 dB in the project.
  - Most of the project's clean-input loss is therefore likely a whole-map misregistration that the training loss cannot see. This matches the industrial paper's "rotated and shifted" renders and the project's own +0.93 to +3.09 dB from GT-free rigid re-anchoring (earlier report).
  - The rest is a genuine sub-pixel degradation (Rethinking's −0.74 dB at matched alignment).
- **"Pre-correct → (optional short, constrained, anchored refinement) → freeze/retrain" has the most support.**
  - Supporting results: NoPe-NeRF Ours-r ≥ joint; Adam-SLAM refine-then-retrain gains +0.43 dB; Rethinking's fixed recovered cameras ≥ joint methods; the constrained method ≥ COLMAP ≥ unconstrained joint.
  - For the project, the natural candidate is Robust's pose-graph poses, followed by a low-learning-rate, anchored refinement only if the residual is above the crossover. Then freeze, or retrain from scratch, so that Gaussians densified around wrong poses are not kept.
- **Do not transfer [TTO] gains directly.** Gains such as CamP's +9.7 dB, Self-Cal GS's +16 dB and CF-3DGS's +1.1 dB over COLMAP are inflated relative to [fixed] scoring by an unknown but potentially large amount (see the CF-3DGS 31.28 vs 16.42 dB contrast in §1).

### Gaps
- **No paper runs all three arms (frozen noisy / joint / pre-corrected-then-frozen) under [fixed] evaluation.** The industrial study covers frozen-accurate vs joint only, and does not test noisy inputs.
- **No pose errors in the industrial study.** It reports PSNR/SSIM but no pose error after refinement in the extracted text (an evo-based MTE/MRE table exists for the input poses).
- **PoRF and Adam-SLAM protocols** for test views were not extracted.

---

## 3. Scheduling evidence: coarse-to-fine, delayed start, pose learning rate, freezing, staging, alternation

### Takeaway
- **Coarse-to-fine control of the map.** This is the best-quantified schedule: it decides whether NeRF joint optimisation converges at all at about 15° noise (BARF). Progressive growing is worth 4.3 dB in LocalRF (TensoRF) and 8.7 dB in CF-3DGS (3DGS).
- **Delayed start.** For 3DGS there is now a direct test, and it is a trade-off rather than a fix:
  - starting pose updates at step 3k shrinks the harm on accurate cameras (−0.74 → −0.17 dB);
  - but it also shrinks the gain on coarse cameras (+2.38 → +0.66 dB), because the Gaussians have already adapted.
- **Pose learning rate.** A higher rate moves the harm/benefit crossover to larger initial errors.
- **Freezing and two-stage retraining.** These never hurt in the reported comparisons, but the gains are small (+0.02 to +0.39 dB).
- **3DGS-specific guards.** Pipelines that work keep densification away from early pose updates: no clone/split/prune in warm-up, densification starting at 67% of training, or the map frozen during pose steps.

### Cited Findings
**Coarse-to-fine and progressive**
- **BARF (Blender, 14.9° noise).** Coarse-to-fine ramps α linearly from 20K to 100K of 200K iterations.
  - Full PE: 6.167° / 22.12 dB.
  - No PE: 0.202° / 26.78 dB.
  - BARF: 0.193° / 27.50 dB [Proc + TTO].
  - So coarse-to-fine buys convergence relative to full PE and +0.7 dB relative to no PE. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **GARF** removes the need for coarse-to-fine (Gaussian activations). Its LLFF means beat its own BARF run (0.33° vs 0.84°, 24.55 vs 23.33 dB; my averages). — [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735)
- **Progressive growing.**
  - LocalRF: 14.55 dB without vs 18.83 dB with progressive optimisation (Static Hikes). — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
  - CF-3DGS: 22.57 vs 31.28 dB (T&T, B §1). — [CF-3DGS](https://arxiv.org/html/2312.07504)

**Warm-up, delayed start and learning rate**
- **CamP.** Camera learning rate log-decays from 10⁻³ to 10⁻⁴. A warm-up multiplier is "cosine-decayed from 10⁻⁸ to 1 over the first 2,500 iterations" of 25,000. No ablation of the warm-up is given. — [CamP](https://arxiv.org/html/2308.10902)
- **Rethinking (3DGS, [Sim3-test]).**
  - Zero-gain crossover by learning rate (the initial error below which pose optimisation hurts): 3e-5 → 0.059°; 1e-4 → 0.072°; 3e-4 → 0.101°.
  - Delaying the pose start to step 3k: the loss on BA cameras goes from −0.74 to −0.17 dB, but the gain on raw VGGT-Ω cameras drops from +2.38 to +0.66 dB "because the Gaussians have already adapted to the initial cameras."
  - After about 3k steps, pose gradients lose alignment (cosine with the true correction near 0). The paper calls delay "not a simple fix." — [Rethinking](https://arxiv.org/html/2611.38785)
- **Step-size mechanism (Rethinking).**
  - Early sampled-view pose gradients point the right way on average (mean cosine +0.28 with the true correction; about 6 in 10 updates reduce error).
  - But an update with the correct direction still increases the error when its step exceeds 2‖e‖cos φ.
  - In the first 100 steps, 81% of the moves of unsampled cameras (driven by Adam momentum) oppose the correction. By step 500, the mean BA rotation error rises from 0.052° to 0.081°. — [Rethinking](https://arxiv.org/html/2611.38785)

**Pose learning rates used by the methods (as published)**

| Method | Pose learning rate and schedule | Source |
|---|---|---|
| BARF, Blender | 1e-3 → 1e-5 | [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405) |
| BARF, LLFF | 3e-3 → 1e-5 | [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405) |
| GARF, LLFF | 3e-3 → 1e-5 | [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735) |
| NoPe-NeRF | 5e-4, ×0.9 every 100 epochs | [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388) |
| NeRF-- | 1e-3, ×0.9 every 100 epochs | [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064) |
| LocalRF | rotation 5e-3, translation 5e-4, constant during the progressive stage | [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791) |
| CF-3DGS | 1e-5 → 1e-6 | [CF-3DGS](https://arxiv.org/html/2312.07504) |
| Look Gauss, No Pose | 1e-2 → 1e-4, cosine | [Look Gauss, No Pose](https://ar5iv.labs.arxiv.org/html/2410.08743) |
| TrackGS | R 5e-3, T 1e-2, ExponentialLR | [TrackGS](https://arxiv.org/html/2502.19800) |
| Constrained optimisation | 5e-3 base, preconditioned per group; cosine with restarts at iteration 1, max/6 and max/2 | [Constrained GS](https://arxiv.org/html/2504.09129v1) |
| Rethinking probe | 1e-4 → 1% over 7k steps | [Rethinking](https://arxiv.org/html/2611.38785) |
| nerfstudio Nerfacto default | 1e-3 → 1e-4 over 5k steps | [method_configs.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/configs/method_configs.py) |
| nerfstudio Splatfacto default | 1e-4, 1,000 warm-up steps from 0, exponential decay to 5e-7 at 30k | [method_configs.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/configs/method_configs.py) |
| gsplat `simple_trainer` | 1e-5 × √batch, weight decay 1e-6, decays to 1% over training | [simple_trainer.py v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py) |

**Freezing, two-stage and alternation**
- **NoPe-NeRF "Ours-r"** (joint, then frozen-pose retrain from scratch): +0.39 dB on T&T (26.34 → 26.73) and +0.02 dB on ScanNet (31.86 → 31.88) [TTO]. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **SPARF** freezes poses after 30% of iterations, and **JOGS** stops pose steps after 15k iterations (B §1).
- **Adam-SLAM.**
  - Schedule: 3,000 3DGS steps alternate with per-camera fine-tuning (100–1,000 steps per camera, with early stopping on a PSNR-progress EMA), then a final retrain.
  - Ablation (average PSNR): a single fine-tuning phase gives 28.49 vs 28.79 dB for the alternating version; an L1 camera loss gives 28.48.
  - "L1 can lead the system to diverge, some scenes ending up with trained cameras parameters worse than the input ones." — [Adam-SLAM](https://arxiv.org/html/2508.20526v1)
- **TrackGS.**
  - 500 warm-up steps with "no clone, split, or prune operations."
  - The focal-length learning rate is 0 for the first 100 steps.
  - In the 30k-step joint phase, camera parameters update "like bundle adjustment" after all cameras' losses are computed, while Gaussians are optimised per camera. — [TrackGS](https://arxiv.org/html/2502.19800)
- **3R-GS.**
  - The geometric (epipolar) weight λgeo = 2 decays to 0 after 3,000 iterations.
  - The fetched text describes a variant that detaches pose parameters during Gaussian splitting and keeps λgeo constant: 0.430° / 21.94 dB vs the full model's 0.195° / 24.02 dB (T&T).
  - Poses are predicted by a shared MLP from per-camera latent codes, not as free per-camera parameters. — [3R-GS](https://arxiv.org/html/2504.04294)
- **Constrained optimisation.** Pruning is disabled, and densification is "enabled starting at 67% of training." — [Constrained GS](https://arxiv.org/html/2504.09129v1)
- **CF-3DGS.** All Gaussian attributes are frozen during each pose step, to "separate the camera movement from the deformation, densification, pruning, and self-rotation" (B §1). — [CF-3DGS](https://arxiv.org/html/2312.07504)

### Inferences
- **For the project's setting, the schedule evidence points away from "joint from step 0 at a fixed learning rate."**
  - The brief says the project ran SO3xR3 at lr 1e-3, which is 10× Splatfacto's default (1e-4, with a 1,000-step warm-up) and 100× gsplat's default (1e-5).
  - Rethinking's trend implies that a 1e-3 rate on accurate (Clean) cameras puts the crossover well above 0.1°, so drift on Clean is expected. This is extrapolation beyond the tested 3e-4.
  - It is worth checking whether the project kept the default warm-up and decay when it overrode the learning rate.
- **A reasonable evidence-based ordering for a refinement stage after pre-correction:**
  1. Map-only warm-up.
  2. A short, low-learning-rate pose phase. Gradients should be accumulated over many cameras before each pose update (TrackGS's BA-style update, or alternation as in Adam-SLAM, JOGS and CF-3DGS). This avoids the one-camera-per-step momentum problem.
  3. Densification gated or deferred during pose updates.
  4. Freeze poses, then retrain or continue the map.

  Delay alone trades away the gain on noisy inputs (Rethinking), so it should not be the only guard.

### Gaps
- **No 3DGS ablation of freeze timing.** I found none that varies the freeze point (e.g., 10/30/50% of training), and none that compares simultaneous vs alternating updates at equal compute. JOGS gives no simultaneous-vs-alternating ablation (B §1).
- **No warm-up ablations.** Neither CamP's camera warm-up nor Splatfacto's 1,000-step warm-up is ablated in any source I read.

---

## 4. Failure modes: rotation–translation compensation, degeneracies, gauge/scale drift, large per-frame noise, and 3DGS-specific issues

### Takeaway
- **Correlated parameters (rotation vs translation, focal length vs depth) are documented as the main conditioning problem.** CamP, the constrained-optimisation paper and Adam-SLAM all add preconditioning or bounds. Classical SfM analysis says the bas-relief ambiguity persists "even with many images, unless a large amount of rotation is present."
- **Gauge freedom (7 DoF) is explicitly acknowledged in the Splatfacto-based literature.** In all of them it is "fixed" by test-time pose optimisation, which the project's protocol does not allow.
- **3DGS adds its own failure modes.**
  - Pose gradients are local (truncated Gaussian support).
  - Only one camera is rendered per step, so momentum moves unsampled cameras.
  - Anisotropic Gaussians and densification let the map absorb pose error.
  - Accurate inputs get disturbed by early, large rendering errors.

### Cited Findings
**Rotation–translation and focal–depth coupling**
- **CamP.**
  - Correlated rotation and translation hurt pose estimation (citing Kundu et al. and Li et al.), and focal length interacts with depth (citing Ponimatkin et al.).
  - Adam "may ignore differences between parameters." Per-parameter scaling "cannot remove correlations," hence a full whitening preconditioner P⁻¹ = Σ^(−1/2) with Σ = JᵀJ over projected proxy points.
  - The full preconditioner beats the diagonal one by 0.6 dB on perturbed 360 (e.g., SE3+Focal+Intrinsics 27.55 → 28.18 dB).
  - The preconditioner is computed once at initialisation and "becomes suboptimal as cameras move." — [CamP](https://arxiv.org/html/2308.10902)
- **Constrained optimisation.**
  - Intrinsics and poses have "inherent ambiguity in the perspective projection." The multi-camera "ensemble camera poses are over-parameterized."
  - Left-multiplying the error matrix makes the camera location rotate about the world origin, which is unstable.
  - Remedies:
    - log-barriers at ±2% on intrinsics, ±0.625° / ±2.5° on rotation terms, and ±0.125 m / ±0.5 m on translation terms;
    - sensitivity-based preconditioning from (JᵀJ)^(−1/2). — [Constrained GS](https://arxiv.org/html/2504.09129v1)
- **Adam-SLAM:** "f and z are highly correlated," a trade-off "between moving closer and zooming in." — [Adam-SLAM](https://arxiv.org/html/2508.20526v1)
- **Classical SfM (Szeliski & Kang, PAMI 1997):** "the bas-relief ambiguity is significant even with many images, unless a large amount of rotation is present." For perspective cameras, "three or more frames and a large amount of rotation are required for metrically accurate reconstruction." — [Szeliski & Kang](https://www.microsoft.com/en-us/research/publication/shape-ambiguities-in-structure-from-motion/)

**Degenerate motions and scene types**
- **NeRF--:** "track-to-object" motion gives no usable pose signal. Rotation noise above ±20° can fail. It is limited to forward-facing scenes, and 360° Lego failed. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **L2G-NeRF:** cannot recover from identity in inward-facing 360° scenes with large rotations. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)
- **LocalRF:** "sudden rotations can break pose estimation." — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **TrackGS:**
  - Photometric-only methods (iNeRF, NeRF--, BARF, GARF) "only yield satisfactory optimization when the initial pose is very close to the ground truth."
  - Local-constraint methods "often lead to pose drift, scale ambiguity."
  - With sparser frame sampling (20 → 4 fps), CF-3DGS-type relative-pose estimation becomes "highly prone to failure." — [TrackGS](https://arxiv.org/html/2502.19800)
- **Adam-SLAM:** a detailed region seen by few cameras gives a bad reconstruction, which "disturbs camera fine-tuning." — [Adam-SLAM](https://arxiv.org/html/2508.20526v1)

**Gauge and global drift**
- **GS on the Move (Splatfacto):**
  - Seven undetermined degrees of freedom remain. The ℓ2 pose penalty does not remove them entirely, so the scene "may slightly rotate and translate, which can cause the evaluation frames to be misaligned."
  - Their fix is to optimise test-frame poses with Gaussians frozen. — [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **Industrial Nerfacto study:** refined renders are "rotated and shifted relative to the reference," with −5.6 dB at fixed test poses. — [Industrial NeRF](https://arxiv.org/html/2405.04345)
- **Earlier notes (B §3):**
  - Robust GS: "gauge freedom."
  - MASt3R-SLAM: first pose fixed.
  - NoPe-NeRF: last-frame depth scale fixed to 1.0 against scale collapse.
  - InstantSplat: ∏σ = 1.

**Large per-frame noise: where methods break**
- **L2G-NeRF Ship sweep:** BARF fails at combined n_r = 0.04 / n_t = 0.4; L2G-NeRF at 0.08 / 0.8. Random initialisation fails for all methods. — [L2G-NeRF](https://ar5iv.labs.arxiv.org/html/2211.11505)
- **Self-Calibrating GS:** 4 of 8 scenes fall to 15–19 dB at noise 0.25; Ship drops to 20.96 dB already at 0.15. — [Self-Cal GS](https://arxiv.org/html/2502.09563)
- **Neural RGB-D:** pose refinement is robust to 3 cm / 3°. At ≥ 10 cm, cameras start "inside geometry." — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
- **NeRF--:** breaks beyond ±20° / ±20% on forward-facing scenes. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **GS on the Move:** one of four synthetic noisy-pose scenes converged to a local minimum. — [GS on the Move](https://arxiv.org/html/2403.13327v3)

**Accurate inputs disturbed by joint optimisation**
- **Rethinking:** −0.74 dB at the BA start. The mechanism is step size plus momentum, with 81% of unsampled-camera moves going the wrong way early and BA error rising 0.052° → 0.081° by step 500. "Early rendering errors can drive pose or exposure updates that disturb already accurate cameras." — [Rethinking](https://arxiv.org/html/2611.38785); [abstract](https://arxiv.org/abs/2611.38785)
- **Industrial Nerfacto study:** −5.6 / −5.7 dB [fixed]. — [Industrial NeRF](https://arxiv.org/html/2405.04345)
- **ZeroGS:**
  - The claim: "jointly optimizing explicit 3DGS and camera poses during training has limited effect when camera poses are close to ground truth and can even diverge the training [65]." — [ZeroGS](https://arxiv.org/html/2411.15779)
  - The citation does not back it: [65] is the gsplat paper, which reports no pose-optimisation experiment. — [gsplat paper](https://arxiv.org/html/2409.06765)
- **LocalRF:** BARF refining COLMAP poses on long T&T trajectories collapses to 9.62 dB. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)

**3DGS-specific mechanisms stated by authors**
- **3R-GS:**
  - The photometric loss "only provides gradients within a small local region."
  - "the optimization affects only one camera per training step."
  - Optimising poses individually "can distort originally correct local relative poses."
  - Adaptive density control "depends on gradient magnitude-based thresholds, which require manual tuning" once new objectives are added. — [3R-GS](https://arxiv.org/html/2504.04294)
- **Look Gauss, No Pose:**
  - 3DGS is "extremely sensitive to inaccurate camera poses, deteriorating even with very small distortions."
  - Gaussian support is cut off at a threshold, which limits how far gradients can reach.
  - Highly anisotropic Gaussians can fit training views without accurate geometry, so the authors add an anisotropy loss.
  - Default densification produces many semi-transparent Gaussians, which increases shape–radiance ambiguity. — [Look Gauss, No Pose](https://ar5iv.labs.arxiv.org/html/2410.08743)
- **CF-3DGS:** freezes the Gaussians during pose steps to separate camera motion from densification and pruning (B §1). — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **GS on the Move:** the early Splatfacto pose gradient was approximated from Gaussian-mean gradients and "neglects the effect of small camera motions on view-dependent colours and Gaussian precisions." — [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **PoRF:** a shared MLP that regresses pose updates is "more robust than optimizing each pose parameter directly." — [PoRF](https://arxiv.org/abs/2310.07449)

### Inferences
- **Why NF moved exact camera centres by 5–6 cm under rotation-only jitter.**
  - In nerfstudio v1.1.5, the rotation correction is applied to the orientation and leaves the camera centre fixed; the translation is added separately in world coordinates (§6). Any centre motion must therefore come from the translation parameters.
  - Near a single dominant depth Z, an image shift from a rotation error δθ is reproduced by a lateral centre shift δt ≈ Z·δθ. For example, 1.5° at Z ≈ 2 m gives about 5 cm.
  - So 5–6 cm of centre motion is what a partial translation absorption of a residual rotation error of about 1.5–2° would look like. This needs checking against the project's per-frame residual rotations.
  - Depth variation in the scene breaks the equivalence, but only weakly when the depth range is narrow relative to the mean depth. I have not checked whether that holds for fr1/desk and fr3. Szeliski & Kang's analysis implies that such ambiguities shrink only with "a large amount of rotation" across the views that observe the same structure.
- **The non-squared, mean-over-cameras penalty and the absence of any anchored camera leave the global gauge free.** No camera is fixed by default (§6). This is exactly the failure that GS on the Move hides with TTO and that the project's [fixed] protocol exposes.
  - A cheap structural remedy already exists in the code: `non_trainable_camera_indices` can fix one or more cameras.
  - Stronger remedies: a squared prior to the pre-corrected poses, or barrier bounds as in the constrained-optimisation paper.
- **Densification can lock in pose errors.** Splatfacto starts densifying at step 500 (`warmup_length=500`, `refine_every=100`, [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)). That is before the default camera learning-rate warm-up (1,000 steps) has even finished. Gaussians can be cloned or split to explain misregistered views before poses move, which supports "pre-correct then retrain from scratch" over continuing a jointly trained map.

### Gaps
- **No published measurement of rotation-to-translation absorption in a 3DGS joint optimiser.** By this I mean camera-centre drift under rotation-only noise; the project's own 5–6 cm figure appears to be novel evidence.
- **No primary source tested on desk-scale indoor RGB-D trajectories.** I found none quantifying forward-motion or small-rotation-window degeneracy for NeRF/3DGS pose refinement there.

---

## 5. Using depth (RGB-D or monocular) to constrain poses during joint optimisation

### Takeaway
- **Depth or geometric terms improve pose accuracy more reliably than rendering quality.**
  - With sensor depth (RGB-D), joint refinement from geometric initial poses is shown to work for errors up to about 3 cm / 3°, and depth terms cut tracking error by roughly a third on fr1/desk.
  - Monocular depth helps pose-free NeRF (NoPe-NeRF) but was neutral to harmful as an extra loss in 3DGS (CF-3DGS).
  - Correspondence and epipolar terms (3R-GS, PoRF, TrackGS, constrained optimisation, SPARF) give the largest pose-accuracy gains.
- **The evidence favours combining geometric and photometric terms rather than relying on either alone.**

### Cited Findings
- **NoPe-NeRF.**
  - Monocular depth with per-frame scale/shift and inter-frame point-cloud and surface-photometric losses. The ablation is in B §1: ScanNet w/o L_depth ATE 0.089 vs full 0.031, PSNR 31.20 vs 31.86 [TTO].
  - Loss weights: λ1 = 0.04 (depth), λ2 = 1.0 (point cloud), λ3 = 1.0 (surface photometric). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **CF-3DGS.**
  - Adding a depth loss to global 3DGS training lowered PSNR from 31.28 to 28.94 dB (B §1).
  - The choice of depth estimator for its local Gaussians matters: ZoeDepth 29.75 vs DepthAnything 31.60 dB.
  - Its weaker RPE vs NoPe-NeRF is attributed to relying on photometric loss only. — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **LocalRF.** Uses DPT mono depth (L_d, initial weight 0.1, per-frame shift-and-scale normalisation) and RAFT flow (L_f, weight 1) to constrain poses. No ablation isolates either term. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **Neural RGB-D (sensor depth, SDF).**
  - Joint pose refinement with colour (λ = 0.1), free-space (10) and truncated-SDF (6×10³) losses improves BundleFusion poses from 0.033 m / 0.571° to 0.021 m / 0.144° (synthetic average).
  - Robust to 3 cm / 3° initial noise; fails at ≥ 10 cm.
  - A photometric-only variant is not isolated. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
- **MonoGS on TUM (B §2).** Without the depth term, fr1/desk ATE is 2.39 vs 1.50 cm with it.
- **Compact 3DGS SLAM (search snippet; full text not read):**
  - Depth-only tracking "completely fails to track the camera trajectory, because the L1 depth loss doesn't provide adequate information."
  - RGB-only tracking worked with higher error, and "Both the RGB and depth work together." — [Compact 3DGS SLAM](https://arxiv.org/pdf/2403.11247)
- **Correspondence and epipolar constraints in 3DGS joint optimisation:**
  - 3R-GS (T&T): the full model reaches 0.195° / 24.02 dB, vs 0.805° / 20.49 dB for the first ablation row. — [3R-GS](https://arxiv.org/html/2504.04294)
  - TrackGS: 2D/3D track losses, T&T RPE_r 0.133 vs CF-3DGS 0.759. — [TrackGS](https://arxiv.org/html/2502.19800)
  - Constrained optimisation: soft epipolar (Sampson) loss (λ = 1e-3) plus reprojection term (λ = 5e-4). At 0.5° noise, epipolar error 1.72 → 1.21 and reprojection error 3.92 → 2.32. — [Constrained GS](https://arxiv.org/html/2504.09129v1)
  - PoRF: an epipolar loss from COLMAP matches, with a 78% rotation-error reduction on DTU. — [PoRF](https://arxiv.org/abs/2310.07449)
  - SPARF: correspondence only 1.98° vs photometric only 10.3° (B §4).
- **Project data (earlier report).** The first-round pilot E0 used depth-only pose BA. It produced depth-consistent poses that were "photometrically inconsistent," giving about −2.6 dB vs clean fixed poses. — [earlier report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>)

### Inferences
- **Depth should break the rotation–translation degeneracy that photometric 3DGS refinement suffers from.** A lateral translation changes the 3D position of every observed point, while a rotation about the camera centre does not change ranges. So RGB-D depth residuals (point-to-plane, as in Robust's pose graph) should break the degeneracy identified in §4.
- **The evidence (Neural RGB-D, MonoGS, Compact SLAM, project E0) says depth must be combined with a photometric or feature term.** It should not replace one, and its basin is still only a few centimetres and degrees.
- **For the project, the most promising "depth in joint optimisation" design is a geometric residual on the poses only.** Concretely: a point-to-plane or reprojection term between frame pairs, computed from sensor depth, added to the camera-parameter gradient, with the Gaussians updated by the photometric loss as now. Starting from Robust's poses keeps it inside the 3 cm / 3° basin.
- **A depth loss on the map** (CF-3DGS) is not supported by the 3DGS evidence as a pose stabiliser.

### Gaps
- **No 3DGS paper ablates sensor-depth residuals on camera poses** (as opposed to on the map) under injected pose noise. Neural RGB-D does not isolate the depth term. Compact 3DGS SLAM was read only as a search snippet.
- **No numbers found for LocalRF's depth and flow ablations, or for NoPe-NeRF's undistorted-depth vs plain-depth variants beyond B §1.**

---

## 6. How nerfstudio's camera optimizer (v1.1.5, SO3xR3) and gsplat's (1.4.0) pose gradients work, and reported results with them

### Takeaway
- **Parameterisation and defaults [code].**
  - nerfstudio v1.1.5 Splatfacto refines one zero-initialised 6-vector per training camera.
  - The rotation acts on the camera orientation (left-multiplied, camera centre fixed). The translation is added in world coordinates.
  - The prior is a weak, non-squared mean-norm penalty, and no camera is anchored.
  - Corrections apply only during training, with one camera per step. Evaluation renders at the given poses.
  - The Splatfacto default camera learning rate is 1e-4 with a 1,000-step warm-up, 10× lower than the brief's 1e-3. gsplat's own trainer defaults to 1e-5.
- **gsplat gradients [code].** gsplat 1.4.0 computes analytic gradients with respect to the view matrix: rotation through both the means and the covariances, translation through the means.
- **Reported results with these optimizers on noisy or accurate poses.** I found:
  - +1.15 dB on top of COLMAP for smartphone data (Splatfacto, [TTO]);
  - +0.06 dB (Nerfacto, [TTO]);
  - −5.6 dB on accurate poses (Nerfacto, [fixed]);
  - −0.74 dB on accurate BA cameras (gsplat-based probe, [Sim3-test]).
- **No public report covers Splatfacto SO3xR3 under injected per-frame noise with fixed-pose evaluation.**

### Cited Findings
**nerfstudio v1.1.5 `camera_optimizers.py` [code]**
- **Config:**
  - `mode: Literal["off", "SO3xR3", "SE3"] = "off"`; `trans_l2_penalty: float = 1e-2`; `rot_l2_penalty: float = 1e-3`.
  - The `optimizer` and `scheduler` fields are deprecated (default None, with a warning).
  - Parameter: `self.pose_adjustment = torch.nn.Parameter(torch.zeros((num_cameras, 6), device=device))`, so every camera starts at the identity correction.
  - `forward()` applies `exp_map_SO3xR3` (or `exp_map_SE3`) to the selected rows. Cameras in `non_trainable_camera_indices` are overwritten with the identity. — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py)
- **`apply_to_camera`** (used by Splatfacto):
  - rotation `torch.bmm(adj[..., :3, :3], camera.camera_to_worlds[..., :3, :3])`, i.e., R' = ΔR·R;
  - translation `camera.camera_to_worlds[..., :3, 3:] + adj[..., :3, 3:]`, with the source comment "Apply translation in world coordinate, independently of rotation."
  - `apply_to_raybundle` (Nerfacto) uses the same convention: origins + Δt, directions rotated by ΔR. — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py)
- **History (issue #3073, April 2024).**
  - Earlier versions applied the correction differently to cameras (`[R@dR, t+R@dt]`, from the original 3DGS PR) and to ray bundles.
  - Maintainers discussed left- vs right-multiplication. A contributor (oseiskar) supported "separate rotation around the camera frame origin + translation in world coordinates," which is what v1.1.5 implements.
  - The issue is closed, but no fixing PR is linked on the page. — [nerfstudio #3073](https://github.com/nerfstudio-project/nerfstudio/issues/3073)
- **Regulariser.** `pose_adjustment[:, :3].norm(dim=-1).mean() * trans_l2_penalty + pose_adjustment[:, 3:].norm(dim=-1).mean() * rot_l2_penalty`. This is a non-squared norm averaged over all cameras, including non-trainable ones. No camera is fixed by default. — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py)
- **Logged metrics:** `camera_opt_translation_max/mean` and `camera_opt_rotation_mean/max` (in degrees). — [camera_optimizers.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/cameras/camera_optimizers.py)

**nerfstudio v1.1.5 Splatfacto [code]**
- **Default and setup:** `camera_optimizer: CameraOptimizerConfig = field(default_factory=lambda: CameraOptimizerConfig(mode="off"))`, set up with `num_cameras=self.num_train_data`.
- **Training only:**
  - In `get_outputs`, `if self.training: assert camera.shape[0] == 1, "Only one camera at a time"; optimized_camera_to_world = self.camera_optimizer.apply_to_camera(camera)`;
  - `else: optimized_camera_to_world = camera.camera_to_worlds`. Evaluation cameras are never adjusted.
- **Rasteriser input:** `viewmat = get_viewmat(optimized_camera_to_world)` (R⁻¹ = Rᵀ, T⁻¹ = −RᵀT) is passed as `viewmats` to gsplat. The camera-optimizer regulariser is added to the loss only in training. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- **Densification defaults:** `warmup_length=500`, `refine_every=100`, `stop_split_at=15000`, `reset_alpha_every=30` (× refine_every = 3,000 steps), `num_downscales=2`, `resolution_schedule=3000`. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- **`method_configs.py` v1.1.5:**
  - Splatfacto and Splatfacto-big set `"camera_opt": AdamOptimizerConfig(lr=1e-4, eps=1e-15)` with `ExponentialDecaySchedulerConfig(lr_final=5e-7, max_steps=30000, warmup_steps=1000, lr_pre_warmup=0)`, and `max_num_iterations=30000`. They do not enable the camera optimizer (mode stays "off").
  - Nerfacto sets `camera_optimizer=CameraOptimizerConfig(mode="SO3xR3")` with lr 1e-3 → 1e-4 over 5,000 steps. — [method_configs.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/configs/method_configs.py)

**gsplat 1.4.0 [code]**
- **Autograd wrapper.** `_FullyFusedProjection` (and its packed variant) passes `ctx.needs_input_grad[4]  # viewmats_requires_grad` to the backward kernel and returns `v_viewmats = None` when the view matrix does not require grad. So pose gradients exist exactly when the caller's `viewmats` is attached to a parameter, as in Splatfacto's camera optimizer. — [_wrapper.py v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/gsplat/cuda/_wrapper.py)
- **Backward kernel:**
  - `pos_world_to_cam_vjp(R, t, means, v_mean_c, v_R, v_t, v_mean)` gives the mean path, contributing to both v_R and v_t.
  - `covar_world_to_cam_vjp(R, covar, v_covar_c, v_R, v_covar)` gives the covariance path, contributing to v_R only.
  - Per-camera reduction via `warpSum` and `gpuAtomicAdd` into `v_viewmats`. — [fully_fused_projection_bwd.cu v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/gsplat/cuda/csrc/fully_fused_projection_bwd.cu)
- **gsplat paper.** "gradients of the reconstruction loss are computed with respect to the rotation and translation components of the camera view matrix." Appendix A.2 gives the analytic gradients, but there is no pose-optimisation experiment. — [gsplat paper](https://arxiv.org/html/2409.06765)
- **gsplat `simple_trainer.py` (v1.4.0):**
  - Config: `pose_opt: bool = False`, `pose_opt_lr: float = 1e-5`, `pose_opt_reg: float = 1e-6` ("Regularization for camera optimization as weight decay"), and `pose_noise: float = 0.0` ("This is only to test the camera pose optimization").
  - Optimiser: Adam with `lr=cfg.pose_opt_lr * math.sqrt(cfg.batch_size)` and `weight_decay=cfg.pose_opt_reg`; `ExponentialLR(gamma=0.01 ** (1.0 / max_steps))`.
  - Noise injection: `pose_perturb.random_init(pose_noise)` adds fixed noise to every training camera.
  - Evaluation, trajectory rendering and viewer cameras are not adjusted. — [simple_trainer.py v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)
- **`CameraOptModule`:**
  - `torch.nn.Embedding(n, 9)` holds 3 translation values plus a 6D rotation (Zhou et al. Gram–Schmidt), added to a 6D identity.
  - `zero_init` sets zeros; `random_init(std)` uses `normal_(std)`.
  - `forward` returns `torch.matmul(camtoworlds, transform)`. This is right-multiplication, so the delta is in the camera frame and the camera centre moves by R·Δt. — [utils.py v1.4.0](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/utils.py)

**Reported results with these optimizers**
- **GS on the Move** (Splatfacto, nerfstudio 1.1.0):
  - +1.15 dB from pose optimisation on 11 smartphone scenes with COLMAP poses (27.44 → 28.59; full method also compensates rolling shutter and motion blur) [TTO].
  - Its pose gradient was approximated from Gaussian-mean gradients.
  - Factory scene: a local minimum.
  - Gauge drift is handled by optimising evaluation poses. — [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **Nerfstudio paper** (Nerfacto): +0.06 dB from pose optimisation [TTO]. — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
- **Industrial-robot study** (Nerfacto): −5.6 / −5.7 dB on accurate COLMAP / robot poses [fixed]. — [Industrial NeRF](https://arxiv.org/html/2405.04345)
- **Rethinking** (gsplat-based trainer):
  - Setup: 6-DoF offset, Adam 1e-4 → 1% over 7k steps.
  - Results: −0.74 dB on accurate BA cameras, +5.87 dB at 0.5° injected [Sim3-test].
  - The crossover rises with learning rate (0.059° / 0.072° / 0.101° at 3e-5 / 1e-4 / 3e-4). — [Rethinking](https://arxiv.org/html/2611.38785)
- **3R-GS baseline** (gsplat 3DGS with camera optimisation on MASt3R-SfM poses, per the fetched text): it underperforms 3R-GS by 0.1–7.4 dB per scene [TTO]. — [3R-GS](https://arxiv.org/html/2504.04294)
- **No reported PSNR effect.** A search for nerfstudio issues reporting SO3xR3 PSNR effects in Splatfacto found none with numbers; issue #3421 is about COLMAP registration, not the camera optimizer. — [nerfstudio #3421](https://github.com/nerfstudio-project/nerfstudio/issues/3421)

### Inferences
- **Adam momentum moves cameras that were not rendered.**
  - `pose_adjustment` is a single (N_cameras × 6) tensor, Splatfacto renders exactly one camera per step, and rows of unsampled cameras receive zero photometric gradient (only the tiny regulariser gradient).
  - With Adam, those rows keep moving on stale momentum for many steps after each visit. This is the mechanism Rethinking measured (81% of unsampled-camera moves were wrong early on). It is an inference that the same applies to nerfstudio, based on the code structure. It is not measured.
  - Possible mitigations:
    - per-camera optimiser state reset, or sparse/"lazy" Adam;
    - accumulating pose gradients over a sweep of cameras before stepping (TrackGS);
    - SGD with a small learning rate for poses.
- **Step size relative to the brief's 1e-3 learning rate.**
  - Adam's normalised step is about the learning rate per element. At 1e-3 that is about 0.057° of rotation per step, and 1e-3 dataparser units of translation per step; the metric size of the latter depends on the project's pose normalisation.
  - On Clean (‖e‖ ≈ 0), any step violates Rethinking's 2‖e‖cos φ condition. The optimizer can only add error, and without an anchor the errors accumulate as a common drift that [fixed] evaluation penalises.
  - Worth checking in the project:
    1. that the 1,000-step warm-up and decay to 5e-7 were active;
    2. the dataparser scale, to convert translation steps to cm.
- **Parameterisation choice.** nerfstudio's convention (orientation rotated, centre fixed, world-frame translation) avoids the constrained-optimisation paper's unstable "rotate the location about the world origin" mode. gsplat's right-multiplied camera-frame delta moves the centre by R·Δt. Neither removes rotation–translation correlation; only preconditioning (CamP), bounds or priors (constrained optimisation), or extra geometric residuals (§5) address it.

### Gaps
- **Splatfacto SO3xR3 has no published evaluation on TUM RGB-D or with injected per-frame pose noise.** The project's results appear to be the only such data.
- **The Splatfacto camera warm-up has no ablation.**
- **I did not check `exp_map_SO3xR3` in `pose_utils`/`lie_groups` at v1.1.5** (only that it is called), nor whether gsplat 1.4.0's SH colour evaluation propagates view-direction gradients to the camera position.
- **gsplat's documentation has no tutorial or results page on `pose_opt`/`pose_noise`.** The defaults above come from the code.
