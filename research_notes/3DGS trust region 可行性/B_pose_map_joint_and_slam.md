# B — Joint pose–map optimisation: which pixels drive pose updates vs map updates, and when are confidence / trust masks computed (pose-refining NeRF/3DGS and GS / neural RGB-D SLAM)

Conventions used in these notes:
- The venue or [preprint] tag follows a paper's first mention. Venues of well-known papers follow their standard citation and were not all re-checked on the fetched page. [preprint] means the fetched page lists no peer-reviewed venue.
- "[code]" marks behaviour verified in the official GitHub code, not only in the paper text.
- Numbers are copied from the cited table or page with dataset and setting. Units are as reported.
- Items under "Inferences" are my reasoning, not claims made by the sources. Project numbers (NF / Robust / Frozen, RMS errors) come from the task brief.

---

## 1. Pose-refining radiance fields (BARF, SCNeRF, CamP, SPARF, NoPe-NeRF, CF-3DGS, InstantSplat, Robust GS, UP-NeRF, 2025–26 successors): what weighting or masking is used, and is it computed before, after, or jointly with pose refinement?

### Takeaway
In pose-refining NeRF/3DGS the map-side photometric loss is almost always unmasked (BARF, CamP, NoPe-NeRF, CF-3DGS, Robust GS, JOGS).
- **Where trust weights exist, they sit on the pose signal.** They are computed before refinement from sources that do not depend on the pose estimate: dense matches with confidence ≥ 0.95 (SPARF), MASt3R confidence plus a depth-consistency co-visibility check (InstantSplat), and DINO features (UP-NeRF).
- **The map is protected from pose error by schedules, not masks.** Methods use coarse-to-fine encodings, freeze poses after 30% of iterations or after 15k iterations, or retrain the map from scratch with fixed poses.
- **No direct test of mask timing.** I found no ablation that compares computing a confidence mask before, after, or jointly with pose refinement.
- **The closest quantitative evidence on "joint" masks is UP-NeRF.** Letting an uncertainty/transient branch share gradients with the poses roughly doubles rotation error.

### Cited Findings
**BARF (ICCV 2021): coarse-to-fine, no pixel masks**
- **Why naive joint optimisation fails:** BARF attributes the failure to positional encoding. Gradient signals from sampled points "are incoherent (in terms of both direction and magnitude)" and "can easily cancel out each other." BARF has no pixel masking; its remedy is a smooth coarse-to-fine frequency mask ("dynamic low-pass filter"), with α ramped linearly from 20K to 100K of 200K iterations, L = 10. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **LLFF mean (Table 3):**

  | Setting | Rotation error | Translation error (×100) | PSNR |
  |---|---|---|---|
  | Naive full positional encoding | 84.509° | 31.598 | 11.03 dB |
  | BARF | 0.573° | 0.331 | 23.97 dB |
  | Reference NeRF with SfM poses | – | – | 22.56 dB |

  — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **Evaluation protocol:** BARF states that optimised scenes and poses are only defined "up to a 3D similarity transformation." Poses are pre-aligned to ground truth with Procrustes analysis on camera locations. Novel views use "test-time photometric optimization … to factor out the pose error." — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)

**SCNeRF (ICCV 2021): correspondence loss with a curriculum**
- **Correspondences:** The projected-ray-distance (PRD) loss uses correspondences from "an off-the-shelf non-differentiable feature matching algorithm" (not named). Algorithm 1 recomputes them every n iterations once the PRD phase starts.
- **Filters:** only a chirality check and a ray-distance threshold (η = 5.0). There is no confidence weighting. — [SCNeRF](https://ar5iv.labs.arxiv.org/html/2108.13826)
- **Curriculum:** the NeRF is learned first ("Learning coarse geometry first is crucial since it initializes the networks to a more favorable local optimum"). Camera parameters are then added in stages.
- **Effect of PRD:** +0.1 to 0.3 dB training-set PSNR on LLFF, e.g. Fern 30.9 → 31.1, Room 39.4 → 39.7. — [SCNeRF](https://ar5iv.labs.arxiv.org/html/2108.13826)

**CamP (SIGGRAPH Asia 2023; venue not re-verified): preconditioning, no masks**
- Joint camera/NeRF optimisation is ill-conditioned: "standard parameterizations exhibit large differences in magnitude with respect to small perturbations." CamP uses a whitening preconditioner that "removes correlations between camera parameters." The abstract mentions no per-pixel masking.
- **Results on Mip-NeRF 360:** RMSE −67% vs Zip-NeRF without camera optimisation, and −29% vs joint optimisation with SCNeRF's parameterisation. — [CamP abstract](https://arxiv.org/abs/2308.10902)

**Heo et al., "Robust Camera Pose Refinement for Multi-Resolution Hash Encoding" (ICML 2023)**
- **Diagnosed cause:** the interpolation gradient of hash encodings "is not continuous at the corners," causing gradient direction flips that "propagate through the gradient-based updates of the camera poses."
- **Remedies:**
  - cosine-smoothed interpolation weights with a straight-through estimator;
  - a per-level learning-rate curriculum on the hash tables (coarse levels first, ramp over [20K, 100K]);
  - no masking, and no pose/map gradient decoupling.
- **Hotdog ablation (NeRF-Synthetic, noisy poses):** full method 0.234° / 1.124 / 35.41 dB vs no components 2.779° / 6.423 / 25.41 dB. — [Heo et al.](https://ar5iv.labs.arxiv.org/html/2302.01571)

**SPARF (CVPR 2023): correspondence confidence computed BEFORE refinement**
- **Matches:**
  - PDC-Net dense matches are computed once "at the beginning of the training" for all view pairs.
  - Pixels are kept only if confidence w_p ≥ κ = 0.95, with an optional cyclic-consistency check below 1.5 px. Confidence acts as a hard threshold, not a continuous weight.
  - The loss is a Huber-robust reprojection loss on 1024 matches per random pair per iteration. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Depth-consistency loss:**
  - Rendered depth is back-projected into virtual poses interpolated between the two closest training views.
  - The visibility weight is the rendered transmittance, so occluded and out-of-view points get low weight.
  - Gradients flow through the pseudo-supervision "but not through the pose P̂_i." This is a stop-gradient that keeps this map-side loss from moving the poses. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Schedule:**
  - Stage 1 (first 30% of iterations): poses are refined jointly with the coarse MLP, using BARF coarse-to-fine positional encoding.
  - Stage 2: poses are frozen and the coarse and fine MLPs are trained.
  - I found no isolated ablation of the staging. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **DTU, 3 views, 15% pose noise (Tables 3–4):**

  | Variant | Rotation error | Translation error (×100) | PSNR |
  |---|---|---|---|
  | Photometric only | 10.3° | 51.5 | 10.7 dB |
  | Correspondence loss only | 1.98° | 6.6 | – |
  | Photometric + correspondence | 1.85° | 5.5 | 16.0 dB |
  | Full SPARF | 1.81° | 5.0 | 17.74 dB |

  SPARF reports that "BARF, RegBARF, and DistBARF completely fail to register the poses." — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Other datasets:**
  - Replica: SPARF 0.15° / 0.76 / 26.98 dB vs BARF 3.35° / 16.96 / 20.73 dB.
  - LLFF: SPARF 0.53° / 2.8 / 19.58 dB vs BARF 2.04° / 11.6 / 17.47 dB. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)

**NoPe-NeRF (CVPR 2023): unmasked geometric losses, two learning rates**
- **Losses:** each mono-depth map gets its own scale and shift. A Chamfer point-cloud loss and a surface-based photometric loss link consecutive frames. Neither loss uses masks, robust weights, or occlusion handling.
- **Optimisation:** NeRF, poses and distortion parameters are optimised jointly with two Adam optimisers (NeRF learning rate 1e-3, poses 5e-4).
- **Schedule:** after convergence, the inter-frame and depth losses are gradually down-weighted. A two-stage variant "Ours-r" fixes the learned poses and retrains the NeRF from scratch.
- **Scale gauge:** the last frame's depth scale is fixed to 1.0 to avoid scale collapse. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **ScanNet ablation (mean, Table 6):**

  | Variant | PSNR | ATE |
  |---|---|---|
  | Full | 31.86 | 0.031 |
  | w/o L_rgb-s | 31.05 | 0.156 |
  | w/o L_pc | 31.73 | 0.101 |
  | w/o L_depth | 31.20 | 0.089 |

  — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **Test views:** the NeRF is frozen and test poses are optimised photometrically. On ScanNet 0079_00 (Table 8), NoPe-NeRF scores 17.24 dB with Sim(3) alignment and no optimisation, vs 32.47 dB with nearest-training-pose init plus optimisation. BARF scores 14.68 vs 32.31 dB. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)

**CF-3DGS (CVPR 2024): freezes the map during pose steps**
- **Pose step:**
  - The relative pose comes from fitting a learnable SE(3) that warps a local 3DGS (built from DPT mono-depth) onto the next frame.
  - The full image is used with L1 + D-SSIM; there are no masks or per-pixel weights.
  - "We freeze all attributes of the pre-trained 3D Gaussian" to "separate the camera movement from the deformation, densification, pruning, and self-rotation." — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **Progressive growing vs none (Table 5, Tanks & Temples mean):** PSNR 31.28 vs 22.57, RPE_t 0.041 vs 0.116.
- **Adding a depth loss:** PSNR 28.94 vs 31.28 with RGB only ("the depth loss is not as effective as used in NeRFs").
- **Test views:** the 3DGS is frozen and each test pose is optimised, initialised from the nearest learned training pose. — [CF-3DGS](https://arxiv.org/html/2312.07504)

**InstantSplat (arXiv 2403.20309 v6, Jul 2025; venue not confirmed on the fetched page): confidence and co-visibility BEFORE joint optimisation**
- **Initialisation:**
  - MASt3R pointmaps, per-pixel confidence and a confidence-weighted global alignment supply the starting geometry and poses.
  - A co-visibility check projects points from higher-confidence views into each view and flags a pixel as redundant when |D_proj − D_orig| < θ. The flagged points are pruned before optimisation.
  - θ is not given, and the text contradicts itself on the direction of the inequality. — [InstantSplat](https://arxiv.org/html/2403.20309)
- **During optimisation:**
  - Per-point learning rates are scaled by O_norm = (1 − sigmoid(O_init))·β with β = 100, "prioritizing points with lower confidence." Confident points therefore move less.
  - The same photometric loss updates both Gaussians and cameras ("Gaussian Bundle Adjustment").
  - Test poses are optimised for 500 iterations with the model frozen. — [InstantSplat](https://arxiv.org/html/2403.20309)
- **Ablation (Tanks & Temples, 12 views, Table 4):**

  | Step added | SSIM | LPIPS | ATE |
  |---|---|---|---|
  | + focal averaging | 0.8406 | 0.1288 | 0.0115 |
  | + co-visibility initialisation | 0.8411 | 0.1313 | 0.0115 |
  | + confidence-aware optimiser | 0.8553 | 0.1277 | 0.0115 |
  | + Gaussian Bundle Adjustment | 0.8822 | 0.1050 | 0.0102 |

  The co-visibility step mainly gave speed: 150 → 181 FPS. — [InstantSplat](https://arxiv.org/html/2403.20309)
- **Only degeneracy remark:** a scale constraint ∏σ_e = 1 is enforced "to avoid the trivial optimum where σ_e = 0." — [InstantSplat](https://arxiv.org/html/2403.20309)

**Robust Gaussian Splatting (Darmon, Porzi, Rota-Bulò, Kontschieder) [preprint, arXiv 2404.04211]**
- **Method:** pose refinement works "by simply enabling gradient propagation to the pose parameters." The loss has no masking or robust weighting. Motion blur is modelled as a Gaussian distribution over poses, and colour as a per-image affine transform.
- **Gauge drift:** "our reconstructed world frame might drift over time, a problem known as gauge freedom." — [Robust GS](https://arxiv.org/html/2404.04211)
- **Test-time optimisation:** test-view poses and colour are optimised for 1000 steps. The Fig. 3 example goes from 14.82 to 25.85 dB PSNR.
- **ScanNet++ ablation (Table 2):** baseline 21.71, +colour 23.08, +pose 23.87, +motion 24.08 dB. — [Robust GS](https://arxiv.org/html/2404.04211)

**UP-NeRF (NeurIPS 2023): uncertainty branch isolated from pose gradients**
- **Pose signal:** comes from a DINO-feature surrogate field ("feature-surrogate bundle adjustment").
- **Isolation:** a 2D TransientNet is kept separate "to prevent unnecessary gradient flowing the pose parameters." The coarse model uses detached transient outputs.
- **Depth:** the depth weighting W^depth is "manually detached." Depth is used "only for initial pose estimation": its weight is (1 − w_{u,v}) with a u = 0.1 → v = 0.5 ramp.
- **Phototourism average (Table 3):**

  | Variant | Rotation error | Translation error | PSNR |
  |---|---|---|---|
  | Full | 1.053° | 0.129 | 23.73 dB |
  | w/o isolated TransientNet | 2.329° | 0.314 | 22.51 dB |
  | w/o feature loss L_feat | 143.4° | 6.193 | 13.01 dB |

  — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784); venue: [NeurIPS 2023 poster page](https://neurips.cc/virtual/2023/poster/71485)
- **Map absorbing pose error:** UP-NeRF describes the baseline without the candidate head as one that "tries to fit the scene by optimizing NeRF, rather than pursuing accurate pose optimization." — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784)

**JOGS [preprint, arXiv 2510.26117 v2, Jan 2026]: alternating schedule**
- **Schedule:** a pose step runs every k = 100 iterations with the Gaussians frozen, and only during the first m = 15,000 iterations.
- **Pose step:** a Lucas-Kanade-style per-Gaussian photometric alignment, with no pixel masks.
- **Rationale (stated, not demonstrated):** limiting pose optimisation "prevents error accumulation, as pose estimation errors could degrade reconstruction quality."
- **Results:** initialisation only vs full alternating, mean PSNR 25.39 → 25.96. There is no simultaneous-vs-alternating ablation. — [JOGS](https://arxiv.org/html/2510.26117v2)

**2026 successors (tangential: feed-forward or localisation)**
- **SG-Splat [preprint, Oct 2026; abstract only]:** residual pose errors "perturb canonical-space Gaussian transformation." It refines poses first (flow features plus differentiable BA), then corrects geometry from depth residuals, all "before Gaussian attribute reconstruction." It mixes ground-truth and predicted poses for "clean supervision for Gaussian attributes." — [SG-Splat](https://arxiv.org/abs/2610.35361)
- **DeltaSplat [preprint, Oct 2026]:** "camera estimation errors propagate into the predicted Gaussians" and "a 2D residual alone, however, underdetermines the 3D correction." It conditions residual-driven Gaussian updates on Plücker rays and rendered depth, reaching 26.64 dB on pose-free DL3DV. — [DeltaSplat](https://arxiv.org/abs/2610.09853)
- **"Rethinking Pose Refinement in 3DGS under Pose Prior and Geometric Uncertainty" (CVPR 2026 per arXiv comment; abstract only):** treats pose-prior uncertainty (Monte Carlo pose sampling) separately from map-side geometric uncertainty (Fisher-information PnP), for localisation against a fixed 3DGS. — [arXiv 2603.16538](https://arxiv.org/abs/2603.16538)
- **Look Gauss, No Pose (search snippet; full text not read):** 3DGS is "extremely sensitive to inaccurate camera poses, deteriorating even with very small distortions." — [Look Gauss, No Pose](https://arxiv.org/html/2410.08743v1)

### Inferences
- **Common pattern.** Trust or confidence enters the pose loss and is computed before refinement from quantities the pose cannot change (image features, network confidences, pre-matched correspondences). The map loss stays unmasked; schedules and freezing keep the map from absorbing pose error. A per-image trust region that gates map updates is therefore not standard practice. The closest analogues are:
  - InstantSplat's confidence-scaled per-point learning rates;
  - SPARF's stop-gradient on the depth-consistency loss.
- **Most of this literature cannot see the project's failure mode.** BARF, NoPe-NeRF, CF-3DGS, InstantSplat and Robust GS all evaluate novel views after test-time pose optimisation, which absorbs any global offset of the map. The gap this hides is large: 14.82 → 25.85 dB (Robust GS) and 17.24 → 32.47 dB (NoPe-NeRF). The project renders at fixed test poses, a stricter protocol, so NF's 1.4–3.2 cm whole-map shift goes largely unmeasured in these papers.
- **Option (a), computing the mask before pose correction, is only safe for single-view cues that do not depend on pose.** Examples: depth validity, depth discontinuities, image gradient or blur, and SPARF/MASt3R-style network confidences. A multi-view consistency mask built from the noisy input poses would mostly measure pose error:
  - Rotation L5 (7.34° RMS on fr1, ≈ 0.128 rad) displaces a point by about 12.8 cm per metre of depth; fr3's 4.44° gives about 7.7 cm/m.
  - Translation L5 RMS is 7.46 / 12.6 cm.
  - Both are well above typical consistency thresholds: 1% of depth in Splat-SLAM/GLORIE (Q2) and the project's own 5 cm RANSAC inliers.
- **InstantSplat's learning-rate scaling suggests a parameter-space alternative to a pixel mask.** Instead of masking pixels, slow or freeze updates of Gaussians that many views agree on. RTG-SLAM's stable/unstable split (Q2) is a second example of this design.

### Gaps
- **No direct test of mask timing:** I found no paper that ablates when a pixel confidence mask is computed (before vs after vs jointly with pose refinement). Order evidence is indirect:
  - CF-3DGS progressive vs non-progressive;
  - InstantSplat with vs without the joint Gaussian Bundle Adjustment;
  - JOGS initialisation vs alternating;
  - NoPe-NeRF "Ours-r" (numbers not extracted);
  - SPARF staging (no isolated ablation in the visible text).
- **Not researched:** GARF (ECCV 2022). CamP was read only at abstract level.
- **Abstract-only sources:** SG-Splat, DeltaSplat and the CVPR 2026 pose-refinement paper; their loss and mask details are unverified.

---

## 2. Gaussian-splatting / neural RGB-D SLAM: do tracking and mapping use different pixel masks or weights? How are uncertain or inconsistent pixels kept out of mapping, and when (keyframe insertion, after BA, every iteration)?

### Takeaway
Photometric GS and neural RGB-D SLAM systems almost always use different pixel sets for the two steps.
- **Tracking (pose updates) is restricted to pixels the current map explains well.** Examples: silhouette > 0.99; opacity weighting with an edge mask; an α³ soft mask with a depth-error inlier mask (< 50× median); depth-variance weights; dropping pixels whose loss exceeds 10× the median. Most of these are re-rendered from the current map at every tracking iteration.
- **Mapping uses all valid pixels, adds SSIM and isotropy terms, and uses masks mainly to decide where to add Gaussians.**
- **Mapping-side trust weights mostly appear where tracking is decoupled or learned**, and are computed after the pose estimate:
  - Splat-SLAM / GLORIE-SLAM: multi-view-consistent proxy depth after dense BA;
  - MASt3R-SLAM: confidence-weighted fusion;
  - LoopSplat: rigid submap correction after pose-graph optimisation.
- **Online-learned uncertainty shared by both steps** (WildGS-SLAM, UncLe-SLAM) comes with warm-ups and stop-gradients.

### Cited Findings
**Summary table (details and sources in the bullets below):**

| System | Pose-update pixels / weights | Map-update pixels / weights | Poses updated in mapping? | When mask / weight is computed |
|---|---|---|---|---|
| SplaTAM (CVPR 2024) | silhouette S > 0.99 (binary), valid depth; L1 depth + 0.5·L1 colour; no SSIM; Gaussian learning rates = 0 [code] | all pixels, no silhouette [code]; + SSIM; new Gaussians where S < 0.5 or (D_GT < D and depth error > 50× median depth error) | No: camera learning rates = 0 in mapping [code] | silhouette re-rendered every tracking iteration; densification mask once per new frame |
| MonoGS (CVPR 2024) | L1 RGB × opacity (continuous) × edge mask × RGB-boundary mask; depth only where opacity > 0.95 and depth > 0.01; λ_pho = 0.9; affine exposure [code] | RGB-boundary + depth-validity masks only; no opacity or edge mask [code]; isotropic regulariser; 8-keyframe window (TUM) + 2 random past keyframes | Yes: keyframe poses in the window are jointly optimised (Eq. 11) | edge mask from the observed image, pose-independent [code]; opacity from the current render each iteration |
| Gaussian-SLAM [arXiv 2312.10070] | soft mask α³ × inlier mask (depth error < 50× median of re-rendered depth error), valid depth; map frozen | L1 + SSIM colour, L1 depth, isotropic regulariser over all keyframes of the active submap; new Gaussians where α < 0.6 | not stated explicitly | masks every tracking iteration; seeding at keyframe insertion |
| LoopSplat (3DV 2025) | same α³ and 50× median inlier masks | same mapping loss | after pose-graph optimisation, submaps rigidly transformed, no re-optimisation | after loop closure |
| NICE-SLAM (CVPR 2022) | depth L1 / √(rendered depth variance) + 0.5·L1 colour; pixels with loss > 10× median removed | plain L1 depth + 0.2·L1 colour; no variance weighting | Yes: local BA over K keyframes (only the scene is optimised in the dynamic-object experiment) | every tracking iteration |
| Point-SLAM (ICCV 2023) | depth L1 / √variance + λ·colour; on TUM, 5K pixels sampled from the top-75K gradient pixels | plain L1, 10K uniform pixels; depth only first, colour for the last 60% | No | gradient preselection from the image; variance from the render |
| UncLe-SLAM | \|D − D̂\| / (Ŝ_D + β) | β-weighted residuals (learned aleatoric uncertainty) | NICE-SLAM-style | β learned online, fine stage only |
| CG-SLAM (ECCV 2024) | "low-uncertainty primitives" (mechanism not specified) | per-Gaussian uncertainty > 0.025 → opacity reduced; L_var term; spawn where opacity < 0.5 | – | over the keyframe window during mapping |
| RTG-SLAM (SIGGRAPH 2024) | not extracted | only "unstable" Gaussians optimised, only pixels they occupy rendered | – | per frame |
| DROID-SLAM (NeurIPS 2021) | learned per-pixel flow confidence; the same weights act on poses and depths in dense BA | (depth = same dense BA) | joint | predicted at each update by a network trained offline |
| GLORIE-SLAM / Splat-SLAM | dense BA with flow confidences (+ mono-depth DSPO layer) | proxy depth: DBA depth kept if consistent in ≥ 2 other keyframes (L2 < 0.01 × mean depth), else scale/shift-fitted mono depth | No | after tracking/BA; map deformed before each mapping phase |
| MASt3R-SLAM (CVPR 2025) | match confidence q = √(Q·Q), drop q < q_min, Huber ray error | pointmap confidence C as running-average fusion weight | backend Gauss-Newton over Sim(3), first pose fixed | per keyframe |
| WildGS-SLAM (CVPR 2025) | dense BA weighted by Σ/β² | render loss ÷ β² | No (final map refinement with poses fixed) | β from DINOv2 + MLP trained online; β off for the first 12 keyframes; gradients detached |

**SplaTAM (CVPR 2024)**
- **Tracking loss:** Σ_p (S(p) > 0.99)·(L1(D(p)) + 0.5·L1(C(p))), with no SSIM.
- **Mapping:** "we don't use the silhouette mask as we want to optimize over all pixels." SSIM is added, "the camera poses are fixed," and the optimised frames are the current frame, the latest keyframe and k−2 earlier keyframes with the most overlap.
- **Densification mask:** M(p) = (S(p) < 0.5) + (D_GT(p) < D(p))·(L1(D(p)) > 50·MDE), where MDE is the median depth error. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **[code] TUM config:**
  - tracking: `use_sil_for_loss=True`, `sil_thres=0.99`, `im=0.5`, `depth=1.0`, all Gaussian learning rates 0, camera rotation/translation learning rates 0.002, 200 iterations;
  - mapping: `use_sil_for_loss=False`, `sil_thres=0.5` only "For Addition of new Gaussians", camera learning rates 0.0000, 30 iterations;
  - `keyframe_every=5`, `mapping_window_size=20`. — [SplaTAM TUM config](https://raw.githubusercontent.com/spla-tam/SplaTAM/main/configs/tum/splatam.py)
- **Tracking-mask ablation (Replica Room 0, Table 5):**

  | Variant | ATE | Depth L1 | PSNR |
  |---|---|---|---|
  | Silhouette threshold 0.99 | 0.27 cm | 0.49 cm | 32.81 dB |
  | Silhouette threshold 0.5 | 1.30 cm | 0.74 cm | 31.36 dB |
  | No silhouette mask | 115.80 cm ("tracking completely fails") | – | – |
  | No velocity propagation | 2.95 cm | – | 25.40 dB |

  The mapping-stage mask was not ablated. — [SplaTAM](https://arxiv.org/html/2312.02126)

**MonoGS / "Gaussian Splatting SLAM" (CVPR 2024)**
- **Paper:**
  - Tracking "penalise[s] non-edge or low-opacity pixels" and optimises affine brightness parameters.
  - Mapping jointly optimises keyframe poses T_CW^k for all keyframes in the window together with the Gaussians (Eq. 11). The window holds 10 keyframes (Replica) or 8 (TUM), selected by covisibility (thresholds 0.95 / 0.90), plus 2 random past keyframes "to avoid forgetting."
  - An isotropic regulariser with λ_iso = 10 is applied. — [MonoGS](https://arxiv.org/html/2312.06741)
- **[code] `slam_utils.py`:**
  - Tracking RGB: `opacity * |image*mask − gt*mask|`, where mask = RGB-boundary mask × `viewpoint.grad_mask`.
  - Tracking RGB-D: depth term only where `gt_depth > 0.01` and `opacity > 0.95`; mix `alpha*l1_rgb + (1−alpha)*l1_depth` with alpha 0.95 by default.
  - Mapping: only the RGB-boundary mask and depth validity, with no opacity and no grad_mask.
  - Exposure: `exp(exposure_a)*image + exposure_b` on the rendered image (not applied during mapping initialisation). — [MonoGS slam_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_utils.py)
- **[code] `camera_utils.compute_grad_mask`:**
  - Built from the observed grayscale image only and never reads the pose.
  - Replica: per 32×32 block, gradient > block median × `edge_threshold`. Other datasets: gradient > global median × `edge_threshold`. — [MonoGS camera_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/camera_utils.py)
- **TUM RGB-D ablation (Table 3, ATE cm, fr1/desk / fr2/xyz / fr3/office):**

  | Variant | fr1/desk | fr2/xyz | fr3/office | Avg |
  |---|---|---|---|---|
  | w/o depth term E_geo | 2.39 | 0.62 | 4.98 | 2.66 |
  | w/o keyframe selection | 1.64 | 1.49 | 2.60 | 1.90 |
  | Full | 1.50 | 1.44 | 1.49 | 1.47 |

  — [MonoGS](https://arxiv.org/html/2312.06741)

**Gaussian-SLAM [arXiv 2312.10070; venue not confirmed]**
- **Tracking:** weights pixels by a soft mask M_α = α³ and an inlier mask that drops pixels with depth error > 50× the median re-rendered depth error. Pixels without valid depth are excluded, and "all the 3D Gaussian parameters are frozen."
- **Mapping:** L1 + SSIM colour, L1 depth and an isotropic regulariser over all keyframes of the active submap. New Gaussians are seeded where rendered α < 0.6. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **Tracking-mask ablation (TUM fr1/desk, Fig. 9):**

  | α mask | Inlier mask | ATE | PSNR |
  |---|---|---|---|
  | no | no | 12.77 cm | 22.96 dB |
  | yes | no | 2.68 cm | 24.01 dB |
  | no | yes | 8.96 cm | 23.66 dB |
  | yes | yes | 2.50 cm | 24.32 dB |

  — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **LoopSplat (3DV 2025):** builds on Gaussian-SLAM with the same α³ and 50×-median inlier masks for tracking and the same L1 + SSIM / depth / isotropic mapping loss. After pose-graph optimisation, keyframe poses become T_j ← T_ci·T_j and Gaussians are rigidly transformed (μ ← Rμ + t, Σ ← RΣRᵀ) without re-optimisation. — [LoopSplat](https://arxiv.org/html/2408.10154)

**NICE-SLAM (CVPR 2022) and Point-SLAM (ICCV 2023)**
- **NICE-SLAM tracking:**
  - Depth term weighted by rendered-depth variance, L_g_var = Σ|D − D̂|/√D̂_var, which "down-weights less certain regions" such as object edges, plus 0.5·L1 colour.
  - 5000 pixels per frame on TUM.
  - Pixels whose loss exceeds "10× the median loss value of all pixels in the current frame" are removed during tracking.
- **NICE-SLAM mapping:**
  - Plain L1 depth and colour, without variance weighting.
  - Local BA refines poses of K = 10 keyframes (TUM) with λ_p = 0.2.
  - In the dynamic-object experiment, only the scene representation is optimised during mapping; joint camera/scene optimisation in dynamic scenes is left as future work.
  - ScanNet ablation (mean ATE over 6 scenes): w/o local BA 37.74 cm vs full 9.63 cm. — [NICE-SLAM](https://ar5iv.labs.arxiv.org/html/2112.12130)
- **Point-SLAM tracking:**
  - Depth L1 / √(rendered variance) + λ_t·colour.
  - On TUM/ScanNet, 5K pixels are sampled from the top-75K by gradient magnitude.
  - No outlier-rejection rule.
- **Point-SLAM mapping:**
  - Plain L1, 10K uniform pixels on TUM; colour only for the last 60% of iterations.
  - "Keeping the map fixed" during tracking and no BA. — [Point-SLAM](https://ar5iv.labs.arxiv.org/html/2304.04278)

**Uncertainty-aware variants**
- **UncLe-SLAM (ICCVW 2023):**
  - Learns per-pixel aleatoric depth uncertainty β (Laplacian likelihood) online with an MLP on a 5×5 patch of measured depth and incidence angle, with no ground truth.
  - Mapping residuals are weighted by β. Tracking uses |D − D̂|/(Ŝ_D + β) and optimises only the extrinsics.
  - The β network is updated only in the fine stage, after 60% of mapping iterations.
  - No ablation isolates uncertainty in tracking vs mapping. — [UncLe-SLAM](https://ar5iv.labs.arxiv.org/html/2306.11048)
- **CG-SLAM (ECCV 2024):**
  - Uses per-pixel rendered and per-Gaussian depth uncertainty (Eqs. 10, 13). Gaussians with v_i > τ = 0.025 get reduced opacity (not deleted), and an L_var term pulls Gaussians toward observed depth.
  - Tracking claims to use "low-uncertainty primitives," but Sec. 3.4 gives no explicit mask.
  - Without the isotropy loss, tracking failed on Replica office-4. — [CG-SLAM](https://arxiv.org/html/2403.16095)
- **WildGS-SLAM (CVPR 2025):**
  - β comes from DINOv2 features and a shallow MLP trained online alongside mapping. The same β divides the dense-BA residuals (Σ/β²) and the colour and depth render losses (÷β²).
  - Gradients are detached between the uncertainty loss and the Gaussians, and between the render loss and the uncertainty MLP.
  - The first 12 keyframes run dense BA with β deactivated (two-stage initialisation).
  - The final map refinement keeps keyframe poses fixed.
  - Ablation (ATE): w/o β 3.89 / 5.11 / 1.91 cm vs 0.46 / 2.31 / 1.63 cm (Wild-SLAM / Bonn / TUM). This removes β from tracking and mapping at once, so the two effects are not separated. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)

**Decoupled or geometric trackers with separate map trust**
- **DROID-SLAM (NeurIPS 2021):**
  - The update operator predicts a flow revision and a confidence map w_ij ∈ ℝ₊^(H×W×2). Dense BA minimises a Mahalanobis error weighted by diag(w_ij) and solves poses and per-pixel inverse depths together (Schur complement), with no separate map-vs-pose mask.
  - The weights are learned only by backpropagating pose and flow losses through the BA layer.
  - Motivation: incorrect correspondences "caused by large moving objects … can degrade the accuracy"; global context helps "recognize and reject erroneous correspondence." — [DROID-SLAM](https://ar5iv.labs.arxiv.org/html/2108.10869)
- **GLORIE-SLAM [arXiv 2403.19549] — proxy depth for mapping:**
  - A keyframe pixel's depth is valid if it reprojects consistently into other keyframes (η = 0.01 × mean depth, n_c ≥ 2). Valid depths form a semi-dense map; the remaining pixels are filled with mono depth fitted by least-squares scale and shift.
  - Mapping uses tracker poses; only features and decoder are optimised.
- **GLORIE-SLAM — deformation after global updates:** points are re-anchored to their keyframe's new pose and depth ("only the locations of the points are updated and not the neural features") before each mapping phase.
- **GLORIE-SLAM ablation (Replica, Table 6):**

  | Configuration | PSNR | Depth L1 |
  |---|---|---|
  | No deformation, no mono prior | 25.52 | 9.21 |
  | + deformation | 30.89 | 3.55 |
  | Full | 31.04 | 3.24 |

  — [GLORIE-SLAM](https://arxiv.org/html/2403.19549)
- **Splat-SLAM [arXiv 2405.16544]:**
  - Same consistency-filtered proxy depth (η = 0.01, n_c ≥ 2, mono fill) and DROID-style tracking with flow-confidence weights, loop closure and global BA every 20 keyframes.
  - The Gaussian map does not feed back into tracking.
  - Mapping loss: photometric + proxy-depth L1 with λ = 0.8 and per-keyframe exposure (a_k, b_k); poses are not optimised.
  - Gaussians are deformed with their anchor keyframe before each mapping phase and after the final BA. — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **MASt3R-SLAM (CVPR 2025):**
  - Tracking weights ray residuals by match confidence q = √(Q·Q), drops q < q_min, and uses a Huber norm.
  - Pointmap fusion uses a different confidence, the pointmap confidence C, as a running-average weight. These are different confidences and thresholds for pose vs map.
  - The backend fixes the first pose "to remove gauge freedom." Loop closure on TUM reduces ATE from 0.064 m to 0.030 m (calibrated). — [MASt3R-SLAM](https://arxiv.org/html/2412.12392)
- **RTG-SLAM (SIGGRAPH 2024):** "We only optimize the unstable Gaussians and only render the pixels occupied by unstable Gaussians." Gaussians are added for new pixels and for pixels with large colour or depth error. The tracking method is not described in the abstract. — [RTG-SLAM abstract](https://arxiv.org/abs/2404.19706)
- **GS-ICP SLAM [arXiv 2403.12550; venue not confirmed]:** Generalized-ICP tracking that shares "a single Gaussian map for both tracking and mapping," with covariances exchanged between the two; up to 107 FPS. — [GS-ICP SLAM abstract](https://arxiv.org/abs/2403.12550)
- **Photo-SLAM (CVPR 2024):** "explicit geometric features for localization" plus a photometric Gaussian ("hyper primitive") map with geometry-based densification. LoopSplat's table marks it as decoupled. — [Photo-SLAM abstract](https://arxiv.org/abs/2311.16728); [LoopSplat Table 4](https://arxiv.org/html/2408.10154)
- **Survey verdict:** in RGB-D, radiance-field SLAM methods generally trail BAD-SLAM and ORB-SLAM2. Methods using "external trackers such as ORB3 and DROID, along with global BA and loop closure, perform best." — [Tosi et al. survey](https://arxiv.org/html/2402.13255)

### Inferences
- **In SLAM the trust region belongs to the pose step, not the map step.** Tracking excludes pixels the map cannot yet explain, because those pixels would pull the pose toward a wrong solution (SplaTAM 115.8 cm without the mask; Gaussian-SLAM 12.77 vs 2.50 cm on fr1/desk). Mapping keeps every valid pixel, because it must fill holes. The project's proposed trust region, which gates map updates, inverts this convention.
- **Literature precedent for gating map updates comes from three mechanisms:**
  - multi-view geometric consistency computed after pose estimation, then refreshed whenever poses change (GLORIE-SLAM / Splat-SLAM / LoopSplat);
  - learned per-pixel uncertainty, mainly for distractors or sensor noise (WildGS-SLAM, UncLe-SLAM);
  - per-Gaussian freezing or opacity reduction (RTG-SLAM, CG-SLAM, and InstantSplat's learning-rate scaling).
- **Timing pattern:**
  - Masks that depend on the map (silhouette, opacity, α, inlier) are recomputed at every pose iteration.
  - Image-only masks (MonoGS edges, Point-SLAM gradient sampling) are precomputed and do not depend on pose.
  - Map-side trust is computed after poses are estimated and re-derived when poses change (deformation before every mapping phase in GLORIE-SLAM / Splat-SLAM).
- **Most systems alternate.** The map is frozen during pose updates and poses are frozen during map updates: SplaTAM learning rates [code], Gaussian-SLAM, Point-SLAM, Splat-SLAM, and WildGS-SLAM's final refinement. MonoGS and NICE-SLAM are exceptions: they refine keyframe poses inside mapping with the unmasked mapping loss, and NICE-SLAM turns that off for dynamic scenes.

### Gaps
- **Co-SLAM, ESLAM and Loopy-SLAM mask details were not fetched.** Only their TUM ATE numbers appear (Q5).
- **Some internals and venues were not checked:** RTG-SLAM's tracking, Photo-SLAM internals beyond the abstract, and the GS-ICP SLAM and Gaussian-SLAM venues.
- **No ablation found that applies uncertainty in tracking only vs mapping only** (WildGS-SLAM and UncLe-SLAM toggle both together), and none that ablates SplaTAM's or MonoGS's choice of no masks in mapping.
- **CG-SLAM's tracking-side use of uncertainty is stated but not specified** in the text read.

---

## 3. Is there evidence that one (masked) photometric loss updating both poses and map gives degenerate solutions (map absorbing pose error, global drift / gauge shift, masks hiding misalignment)? Which remedies are used?

### Takeaway
Direct evidence is limited but points one way.
- **Photometric-only joint optimisation fails with sparse or noisy inputs** (SPARF, BARF).
- **Sharing gradients between an uncertainty branch and the poses hurts:** rotation error is ≈ 2.2× higher (UP-NeRF).
- **Map-side degrees of freedom degrade trajectories:** spherical harmonics, elongated Gaussians, high-frequency encodings (MonoGS, Gaussian-SLAM, CG-SLAM, BARF, Heo).
- **Joint optimisation has a gauge that can drift** (Robust GS, BARF, MASt3R-SLAM).
- **Remedies used:** stop-gradients or isolation, separate pose and map losses with alternation, coarse-to-fine or curricula, freezing poses after a warm-up, warm-up before masks take effect, regularisers against degenerate Gaussians, and gauge fixing.
- **"Masks hiding misalignment" has not been measured directly** for pose noise; UP-NeRF's isolation ablation is the closest evidence.

### Cited Findings
**Map absorbing pose error, and photometric-only failure**
- **SPARF (DTU, 3 views, 15% noise):** photometric loss alone ends at rotation 10.3° / translation 51.5 / 10.7 dB. The photometric loss "completely fails to register the poses," even with a mask loss. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **UP-NeRF:**
  - Without the candidate head, the model "tries to fit the scene by optimizing NeRF, rather than pursuing accurate pose optimization."
  - Removing the isolated transient network raises rotation error from 1.053° to 2.329° and translation from 0.129 to 0.314, and lowers PSNR from 23.73 to 22.51 dB (Phototourism). — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784)
- **MonoGS:**
  - Spherical harmonics may "incorrectly explain non-view directional effects caused by the camera motion, degrading the trajectory estimate" (Sec. 9.3).
  - Sec. 4.2 notes that optimising Gaussian positions helps "compensate for the sensor noise."
  - Without pruning (monocular TUM), average ATE is 46.6 cm vs 3.96 cm. — [MonoGS](https://arxiv.org/html/2312.06741)
- **Gaussian-SLAM:** without the isotropic regulariser, elongated Gaussians are "detrimental to pose optimization."
  - fr2/xyz ATE: 22.4 vs 1.3 cm;
  - TUM average: 9.9 vs 2.9 cm. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **CG-SLAM:** without the isotropy loss, Replica office-4 tracking failed. — [CG-SLAM](https://arxiv.org/html/2403.16095)
- **BARF and Heo et al.:** high-frequency encodings (positional encoding; hash grids) give incoherent or flipping pose gradients. Both fix this by coarse-to-fine control of map capacity (frequency mask; per-level learning-rate curriculum). — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405); [Heo et al.](https://ar5iv.labs.arxiv.org/html/2302.01571)
- **DeltaSplat [preprint]:** "camera estimation errors propagate into the predicted Gaussians." — [DeltaSplat](https://arxiv.org/abs/2610.09853)
- **SG-Splat [preprint]:** residual pose errors "perturb canonical-space Gaussian transformation," which the authors treat as noisy supervision for geometry and attributes. — [SG-Splat](https://arxiv.org/abs/2610.35361)
- **EgoGaussian (search snippet; full text not read):** opacity pruning to remove floaters yields "a very noisy signal for the pose optimization," so the two must be scheduled. — [EgoGaussian](https://arxiv.org/pdf/2406.19811)

**Gauge and global drift**
- **Robust GS:** with pose optimisation, "our reconstructed world frame might drift over time, a problem known as gauge freedom." The paper evaluates after 1000 steps of test-time pose and colour optimisation. — [Robust GS](https://arxiv.org/html/2404.04211)
- **BARF:** solutions are "up to a 3D similarity transformation." In 2D, "we anchor the warp of the first patch as identity." — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
- **MASt3R-SLAM:** "The first pose is fixed to remove gauge freedom." A small distance term is added to avoid degeneracy under pure rotation. — [MASt3R-SLAM](https://arxiv.org/html/2412.12392)
- **Scale gauge:**
  - NoPe-NeRF fixes the last frame's depth scale to 1.0 to avoid scale collapse. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
  - InstantSplat enforces ∏σ_e = 1 against "the trivial optimum where σ_e = 0." — [InstantSplat](https://arxiv.org/html/2403.20309)
- **CamP:** camera parameters are correlated, and joint optimisation is ill-conditioned; it fixes this with a decorrelating preconditioner. — [CamP](https://arxiv.org/abs/2308.10902)

**Masks and uncertainty interacting with the optimisation**
- **SpotLessSplats [arXiv 2406.20055 v2; page lists no venue]:**
  - Robust masks applied directly to 3DGS can overfit "to a premature 3DGS model."
  - "We find it important to apply masks gradually, because the initial residuals are random," hence Bernoulli-sampled, decaying mask application.
  - Adaptive densification "introduces variance in color residuals," and "opacity reset interferes with residual distribution tracking."
  - Camera poses come from COLMAP; the paper does not state whether they are optimised. — [SpotLessSplats](https://arxiv.org/html/2406.20055)
- **WildGS-SLAM:** detaches the uncertainty loss from the Gaussians and the render loss from the uncertainty MLP, and keeps β off for the first 12 keyframes. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)
- **SplaTAM:** with no silhouette mask, tracking against an incompletely reconstructed map fails (115.8 cm ATE on Replica Room 0). — [SplaTAM](https://arxiv.org/html/2312.02126)

**Remedies catalogued**
- **Stop-gradient or isolation:**
  - UP-NeRF: TransientNet isolated from poses; detached depth weights. — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784)
  - SPARF: depth-consistency loss does not flow into poses. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
  - WildGS-SLAM: detached uncertainty. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)
- **Separate pose and map losses with alternation:**
  - SplaTAM: tracking masks plus zero Gaussian learning rates; mapping unmasked with zero camera learning rates [code]. — [SplaTAM config](https://raw.githubusercontent.com/spla-tam/SplaTAM/main/configs/tum/splatam.py)
  - MonoGS: tracking opacity and edge mask; mapping unmasked [code]. — [MonoGS code](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_utils.py)
  - Gaussian-SLAM: map frozen during tracking. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
  - CF-3DGS: Gaussians frozen for the pose step. — [CF-3DGS](https://arxiv.org/html/2312.07504)
  - JOGS: pose step every 100 iterations with Gaussians frozen. — [JOGS](https://arxiv.org/html/2510.26117v2)
- **Coarse-to-fine or curricula:**
  - BARF: frequency ramp over 20K–100K iterations. — [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405)
  - Heo et al.: hash-level learning-rate curriculum. — [Heo et al.](https://ar5iv.labs.arxiv.org/html/2302.01571)
  - SCNeRF: geometry first, then cameras. — [SCNeRF](https://ar5iv.labs.arxiv.org/html/2108.13826)
  - UP-NeRF: u = 0.1 → v = 0.5 ramp. — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784)
- **Freeze poses after a warm-up:**
  - SPARF: after 30% of iterations. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
  - JOGS: after 15k iterations. — [JOGS](https://arxiv.org/html/2510.26117v2)
  - NoPe-NeRF: "Ours-r" retrains the map from scratch with the learned poses fixed. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
  - WildGS-SLAM: final map refinement with keyframe poses fixed. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)
- **Warm-up before masks take effect:**
  - WildGS-SLAM: β off for the first 12 keyframes. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)
  - SpotLessSplats: masks applied gradually. — [SpotLessSplats](https://arxiv.org/html/2406.20055)
- **Map regularisers that protect tracking:** isotropic regularisers in MonoGS, Gaussian-SLAM and CG-SLAM. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070); [MonoGS](https://arxiv.org/html/2312.06741); [CG-SLAM](https://arxiv.org/html/2403.16095)
- **Gauge fixing:** first pose fixed (MASt3R-SLAM); scale fixed (NoPe-NeRF, InstantSplat). — [MASt3R-SLAM](https://arxiv.org/html/2412.12392)
- **Rigid re-anchoring of the map when poses change:** LoopSplat rigid submap transform; GLORIE-SLAM / Splat-SLAM keyframe-anchored deformation (ScanNet PSNR 27.95 → 29.58 with deformation in Splat-SLAM). — [LoopSplat](https://arxiv.org/html/2408.10154); [Splat-SLAM](https://arxiv.org/html/2405.16544)

### Inferences
- **The project's NF results match known failure modes.**
  - The whole-map shift of 1.4–3.2 cm is a gauge-freedom drift (Robust GS's wording) that most papers hide with test-time pose optimisation.
  - The ≈ 6 cm centre motion under rotation-only noise fits the rotation–translation correlation that CamP preconditions against.
  - The literature fix for the gauge is to anchor, not to mask: a fixed first pose, or a prior / rigid re-alignment to the input cameras. This matches the project's finding that GT-free rigid re-anchoring of NF recovers +0.9 to +3.1 dB.
- **Option (c), with a residual-driven mask re-estimated during NF:**
  - Pose misalignment shows up as high residual at edges and texture, the same pixels MonoGS deliberately keeps for tracking because they carry pose information. A residual-based mask would down-weight them, weakening the pose gradient while the map fits the remaining pixels.
  - Without isolation, this is the UP-NeRF failure: rotation error ≈ 2.2× higher with shared gradients. This mechanism is my inference, not measured for pose-only noise.
  - If (c) is used, the literature pattern is:
    1. build the mask from quantities the pose and map cannot trivially change, or detach it;
    2. keep it off during a warm-up;
    3. apply it to the pose step (SLAM convention) rather than, or in addition to, the map step;
    4. freeze poses after a fixed budget.
- **Option (b), computing the mask after Robust's pose graph:**
  - This mirrors the GLORIE-SLAM / Splat-SLAM / LoopSplat pattern. It needs re-computation whenever poses change.
  - It cannot detect an error that is consistent across views, such as a smooth or systematic trajectory offset, because consistency checks pass under a common rigid motion. Robust's Clean-condition loss (1.8–2.6 cm trajectory error) is a pose-accuracy problem that a pixel mask computed after correction can only partly address, and only for the part of the error that is inconsistent between frames.

### Gaps
- **No paper found that directly measures "a mask hiding misalignment"** (mask weight anti-correlated with pose-error regions) under pose-only noise.
- **No paper found that ablates freezing the mask after warm-up versus re-estimating it, in a pose-refinement setting.**
- **Not fetched:** EgoGaussian and Look Gauss, No Pose (search snippets only); NoPe-NeRF "Ours-r" numbers.

---

## 4. Correspondence- or depth-consistency-based confidences vs photometric-residual-based confidences as trust weights

### Takeaway
- **For pose updates, correspondence signals with confidence clearly beat photometric-only signals** when initial errors are large. SPARF: 1.98° vs 10.3° rotation error on DTU with 3 views. DROID's learned flow confidences and MASt3R-SLAM's match-confidence gating are the SLAM equivalents.
- **For map updates, depth-consistency masks mainly protect geometry, not training-view PSNR.** Splat-SLAM: accuracy 2.64 vs 18.71 cm with filtering, PSNR 36.17 vs 36.21 dB. InstantSplat's co-visibility pruning changed quality negligibly.
- **Photometric-residual masks are documented to be fragile.** Problems include early or premature residuals, densification, opacity reset and colour-similar outliers. In the distractor setting they lose to semantic-feature masks (24.85 vs 26.08 dB).
- **No head-to-head comparison exists for trust weights under camera-pose noise.**

### Cited Findings
**Pose signal: correspondences vs photometric**
- **SPARF, DTU, 3 views, 15% noise:**

  | Variant | Rotation error | Translation error (×100) | PSNR |
  |---|---|---|---|
  | Correspondence loss only | 1.98° | 6.6 | – |
  | Photometric only | 10.3° | 51.5 | 10.7 dB |
  | Both | 1.85° | 5.5 | 16.0 dB |

  Correspondence confidence is a hard 0.95 threshold on PDC-Net confidence. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **SPARF with fixed ground-truth poses (DTU, 3 views, Table 2):**

  | Variant | PSNR | Depth error |
  |---|---|---|
  | Baseline | 16.27 dB | 0.39 |
  | Depth consistency only | 15.86 dB | 0.20 |
  | Correspondence only | 18.13 dB | 0.10 |
  | Both | 18.30 dB | 0.08 |

  — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **CF-3DGS** attributes its weaker RPE to "relying solely on photometric loss," noting that NoPe-NeRF's point-cloud loss improves pose accuracy. Adding a depth loss to CF-3DGS lowered PSNR (28.94 vs 31.28). — [CF-3DGS](https://arxiv.org/html/2312.07504)
- **UP-NeRF** relies on a DINO-feature pose surrogate. Without it, rotation error is 143.4° vs 1.053°. — [UP-NeRF](https://ar5iv.labs.arxiv.org/html/2311.03784)
- **DROID-SLAM's** confidence weights are learned end-to-end (no direct supervision) and applied jointly to poses and depths. — [DROID-SLAM](https://ar5iv.labs.arxiv.org/html/2108.10869)
- **MASt3R-SLAM** gates tracking residuals by match confidence (q < q_min dropped) and fuses pointmaps with pointmap confidence. Its fusion ablation (Table 5): confidence-weighted fusion gives the lowest uncalibrated ATE (0.097 m); calibrated, it ties the median fusion at 0.039 m. — [MASt3R-SLAM](https://arxiv.org/html/2412.12392)

**Map trust: geometric consistency**
- **Splat-SLAM proxy-depth ablation (Replica, 8-scene average, Table 5):**

  | Proxy depth variant | PSNR | Accuracy | Completion | Ratio |
  |---|---|---|---|---|
  | Mono depth only | 36.02 dB | 3.62 cm | 4.08 | 81.16 |
  | Multi-view, unfiltered | 36.21 dB | 18.71 cm | 4.06 | 80.29 |
  | Multi-view + consistency filter | 36.17 dB | 2.64 cm | 4.73 | 80.12 |
  | Full (filtered multi-view + mono fill) | 36.45 dB | 2.43 cm | 3.64 | 84.69 |

  — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **GLORIE-SLAM (Replica, Table 6):** re-anchoring points after pose and depth updates (deformation) dominates rendering quality (PSNR 25.52 → 30.89). The mono prior mainly helps completeness (completion ratio 78.84 → 83.40). — [GLORIE-SLAM](https://arxiv.org/html/2403.19549)
- **InstantSplat co-visibility (depth-consistency) pruning (Tanks & Temples, 12 views):** SSIM 0.8406 → 0.8411 and LPIPS 0.1288 → 0.1313. Its main benefit is efficiency (FPS 150 → 181, training 51 → 45 s). — [InstantSplat](https://arxiv.org/html/2403.20309)

**Map trust: rendered-variance and learned weights**
- **NICE-SLAM and Point-SLAM** use rendered depth variance, an uncertainty derived from the map itself, only in tracking. Mapping uses plain L1. — [NICE-SLAM](https://ar5iv.labs.arxiv.org/html/2112.12130); [Point-SLAM](https://ar5iv.labs.arxiv.org/html/2304.04278)
- **UncLe-SLAM** uses aleatoric uncertainty learned from sensor-side cues (measured depth, incidence angle) in both steps.
  - Its reported improvements over its NICE-SLAM-based baselines: TUM average ATE 31.11 → 22.77 cm; 7-Scenes 24.24 → 15.05 cm.
  - These settings differ from the standard sensor-depth TUM benchmark, so the numbers are not comparable with other tables. — [UncLe-SLAM](https://ar5iv.labs.arxiv.org/html/2306.11048)

**Photometric-residual masks (distractor setting)**
- **SpotLessSplats' critique:** RobustNeRF and NeRF-W style masks "rely solely on RGB residual errors" and "often misclassify transients with colors similar to their background." NeRF On-the-go's rendering-error supervision leads to "over- or under-masking."
- **Comparison (10 scenes from the RobustNeRF and NeRF On-the-go datasets):**

  | Method | Average PSNR |
  |---|---|
  | 3DGS baseline | 22.60 dB |
  | Residual filter | 24.85 dB |
  | Semantic agglomerative clustering (SLS-agg) | 26.08 dB |
  | Semantic MLP (SLS-mlp) | 26.11 dB |

  — [SpotLessSplats](https://arxiv.org/html/2406.20055)

### Inferences
- **For pose noise, a mask driven by the photometric residual cannot separate "pixel unreliable" from "pose wrong."** Both produce high residuals, concentrated at edges. Masks built from geometric consistency across views, computed after pose correction, are better aimed at the project's idea, because:
  - they are pose-aware;
  - they are deterministic, so there are no learned parameters that can collapse;
  - in Splat-SLAM / GLORIE-SLAM they are the standard tool for deciding which depths to trust in mapping.
- **Splat-SLAM's evidence predicts that such masks change geometry more than training-view PSNR.** The project's fixed-pose validation PSNR may therefore move less than expected. This is worth checking against the 0.3 dB decision threshold.
- **The consistency threshold must match the residual pose error after correction.** Splat-SLAM's 1% of depth is about 1–3 cm at 1–3 m, the same order as Robust's 1.8–2.6 cm residual. A mask tuned this way may discard a large share of pixels in some frames. The completion drop in Splat-SLAM's filtered-only row (completion 4.73, ratio 80.12) shows this cost, which mono or depth filling recovers.
- **For distractors or sensor noise, semantic or feature-based (WildGS-SLAM, SpotLessSplats) or sensor-model (UncLe-SLAM) confidences beat residual-only masks.** TUM fr1/desk and fr3/long_office_household are mostly static, so this matters less than pose consistency, apart from depth noise at edges, which NICE-SLAM and Point-SLAM handle with variance weights.

### Gaps
- **No primary source fetched on MVS-style (COLMAP) geometric-consistency filtering used as a 3DGS training mask.** The nearest fetched evidence is GLORIE-SLAM / Splat-SLAM and InstantSplat.
- **No study found that compares geometric vs photometric trust weights for mapping under pose noise** (as opposed to distractors).

---

## 5. Trajectory error vs rendering quality (TUM RGB-D, ScanNet, Replica)

### Takeaway
- **On TUM, the lowest-ATE systems use classical or learned trackers.** Examples: ORB-SLAM2 RGB-D 1.6 / 0.4 / 1.0 cm; DROID-based Splat-SLAM / GLORIE-SLAM (RGB-only) 1.6 / 0.2 / 1.4 cm; MonoGS RGB-D 1.50 / 1.44 / 1.49 cm (fr1/desk / fr2/xyz / fr3/office). Photometric frame-to-model GS-SLAM is often worse, e.g. SplaTAM 3.35 / 1.24 / 5.16 cm.
- **Rendering metrics are mostly measured on training or trajectory views and track ATE poorly across systems.** LoopSplat and SplaTAM both reach about 22.7–22.8 dB on TUM despite ATE 3.33 vs 5.48 cm.
- **Held-out views lose about 3–3.6 dB:** GLORIE-SLAM 20.99 → 17.65 dB; SplaTAM on ScanNet++ 27.98 → 24.41 dB.
- **Within one system, large trajectory differences can cost little training-view PSNR**, e.g. 12.77 vs 2.50 cm ATE for only 1.4 dB on fr1/desk in Gaussian-SLAM.

### Cited Findings
**TUM RGB-D ATE RMSE (cm), as reported**

Survey Table II (fr1/desk / fr2/xyz / fr3/office / average):

| Method | fr1/desk | fr2/xyz | fr3/office | Avg |
|---|---|---|---|---|
| ORB-SLAM2 | 1.6 | 0.4 | 1.0 | 1.0 |
| BAD-SLAM | 1.7 | 1.1 | 1.7 | 1.5 |
| RTG-SLAM | 1.7 | 0.4 | 1.1 | 1.1 |
| GO-SLAM | 1.5 | 0.6 | 1.3 | 1.1 |
| MonoGS (RGB-D) | 1.5 | 1.6 | 1.7 | 1.6 |
| ESLAM | 2.5 | 1.1 | 2.4 | 2.0 |
| CG-SLAM | 2.4 | 1.2 | 2.5 | 2.0 |
| Co-SLAM | 2.4 | 1.7 | 2.4 | 2.2 |
| GS-ICP SLAM | 2.7 | 1.8 | 2.7 | 2.4 |
| NICE-SLAM | 2.7 | 1.8 | 3.0 | 2.5 |
| Loopy-SLAM | 3.8 | 1.6 | 3.4 | 2.9 |
| Point-SLAM | 4.3 | 1.3 | 3.5 | 3.0 |
| SplaTAM | 3.4 | 1.2 | 5.2 | 3.3 |
| GS-SLAM | 3.3 | 1.3 | 6.6 | 3.7 |

RGB-only rows in the same table: DROID-SLAM 1.8 / 0.5 / 2.8; MonoGS monocular 4.2 / 4.8 / 4.4. — [Tosi et al. survey, Table II](https://arxiv.org/html/2402.13255)

LoopSplat Table 4 (fr1/desk / fr1/desk2 / fr1/room / fr2/xyz / fr3/office / average):

| Method | fr1/desk | fr1/desk2 | fr1/room | fr2/xyz | fr3/office | Avg |
|---|---|---|---|---|---|---|
| NICE-SLAM | 4.26 | 4.99 | 34.49 | 6.19 | 3.87 | 10.76 |
| Point-SLAM | 4.34 | 4.54 | 30.92 | 1.31 | 3.48 | 8.92 |
| Loopy-SLAM | 3.79 | 3.38 | 7.03 | 1.62 | 3.41 | 3.85 |
| SplaTAM | 3.35 | 6.54 | 11.13 | 1.24 | 5.16 | 5.48 |
| MonoGS | 1.59 | 7.03 | 8.55 | 1.44 | 1.49 | 4.02 |
| Gaussian-SLAM | 2.73 | 6.03 | 14.92 | 1.39 | 5.31 | 6.08 |
| LoopSplat | 2.08 | 3.54 | 6.24 | 1.58 | 3.22 | 3.33 |
| ORB-SLAM2 | 1.6 | 2.2 | 4.7 | 0.4 | 1.0 | 1.98 |
| Photo-SLAM (decoupled) | 2.60 | – | – | 0.35 | 1.00 | – |

— [LoopSplat](https://arxiv.org/html/2408.10154)

Numbers from the systems' own papers:
- **SplaTAM:** 3.35 / 6.54 / 11.13 / 1.24 / 5.16, average 5.48. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **MonoGS RGB-D:** 1.50 / 1.44 / 1.49 (fr1/desk / fr2/xyz / fr3/office); monocular 3.78 / 4.60 / 3.50. — [MonoGS](https://arxiv.org/html/2312.06741)
- **Gaussian-SLAM:** 2.6 / 1.3 / 4.6. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **NICE-SLAM:** 2.7 / 1.8 / 3.0 (best of 5 runs). — [NICE-SLAM](https://ar5iv.labs.arxiv.org/html/2112.12130)
- **CG-SLAM:** 2.43 / 1.20 / 2.45. — [CG-SLAM](https://arxiv.org/html/2403.16095)
- **Splat-SLAM and GLORIE-SLAM (RGB-only):** 1.6 / 0.2 / 1.4 / 2.8 / 4.2 (fr1/desk / fr2/xyz / fr3/office / fr1/desk2 / fr1/room), average 2.1. — [Splat-SLAM](https://arxiv.org/html/2405.16544); [GLORIE-SLAM](https://arxiv.org/html/2403.19549)
- **MASt3R-SLAM (RGB-only, fr1, metres):** calibrated desk 0.016, desk2 0.024, room 0.061, xyz 0.009, average over 9 sequences 0.030; uncalibrated average 0.060. — [MASt3R-SLAM](https://arxiv.org/html/2412.12392)

**Disagreements across papers:** reported numbers for the same method differ between papers.

| Method | Own paper | LoopSplat Table 4 | Other |
|---|---|---|---|
| NICE-SLAM fr1/desk | 2.7 | 4.26 | – |
| MonoGS fr1/desk | 1.50 | 1.59 | – |
| Gaussian-SLAM fr1/desk | 2.6 | 2.73 | – |
| Co-SLAM fr1/desk / fr2/xyz / fr3/office | – | – | 2.4 / 1.7 / 2.4 in the survey vs 2.7 / 1.9 / 2.6 in CG-SLAM's table |

— [NICE-SLAM](https://ar5iv.labs.arxiv.org/html/2112.12130); [LoopSplat](https://arxiv.org/html/2408.10154); [MonoGS](https://arxiv.org/html/2312.06741); [Gaussian-SLAM](https://arxiv.org/html/2312.10070); [survey](https://arxiv.org/html/2402.13255); [CG-SLAM](https://arxiv.org/html/2403.16095)

**Rendering on TUM, and which views are evaluated**
- **Gaussian-SLAM:** PSNR 24.01 / 25.02 / 26.13 dB (fr1/desk / fr2/xyz / fr3/office), average 25.05, rendered along the estimated trajectory. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **Splat-SLAM (keyframes, i.e. training views):** fr1/desk 25.61 / 0.84 / 0.18 (PSNR / SSIM / LPIPS); fr3/office 26.05 / 0.84 / 0.20; average 25.85 / 0.84 / 0.19. — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **LoopSplat (training views, "may be optimistic"):** TUM average 22.72 / 0.873 / 0.259 vs SplaTAM 22.80 / 0.893 / 0.178, despite ATE 3.33 vs 5.48 cm. — [LoopSplat](https://arxiv.org/html/2408.10154)
- **MonoGS:** metrics are computed "on every fifth frame" with keyframes excluded. Table 15 (Sec. 9.3; dataset/setting not confirmed in my extraction) gives PSNR 24.37 with spherical harmonics vs 21.89 without. The paper notes that SH can degrade the trajectory. — [MonoGS](https://arxiv.org/html/2312.06741)
- **GLORIE-SLAM (TUM, Table 9):** 20.99 dB on keyframes vs 17.65 dB on every-5th frames that include non-keyframes. — [GLORIE-SLAM](https://arxiv.org/html/2403.19549)
- **SplaTAM** reports no TUM rendering. It calls Replica training-view results "irrelevant" because methods can overfit training views. On ScanNet++ it reports novel-view PSNR 24.41 vs training-view 27.98 dB. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **Gaussian-SLAM on ScanNet++ novel views:** 21.47 vs SplaTAM 17.82 dB. — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)

**ATE vs PSNR inside one system**
- **SplaTAM (Replica Room 0, training views):**

  | Variant | ATE | PSNR |
  |---|---|---|
  | Full | 0.27 cm | 32.81 dB |
  | Silhouette threshold 0.5 | 1.30 cm | 31.36 dB |
  | No velocity propagation | 2.95 cm | 25.40 dB |

  — [SplaTAM](https://arxiv.org/html/2312.02126)
- **Gaussian-SLAM (TUM fr1/desk):** 12.77 cm / 22.96 dB with no tracking masks vs 2.50 cm / 24.32 dB with both.
- **Gaussian-SLAM isotropy ablation:**
  - fr2/xyz: 22.4 cm / 23.03 dB without the regulariser vs 1.3 cm / 25.02 dB with it.
  - fr1/desk: PSNR is higher without the regulariser (24.50 vs 24.01 dB) at nearly the same ATE (2.7 vs 2.6 cm). — [Gaussian-SLAM](https://arxiv.org/html/2312.10070)
- **NoPe-NeRF (ScanNet, test-time pose optimisation):** full 31.86 dB / ATE 0.031 vs w/o L_rgb-s 31.05 dB / ATE 0.156. A 5× worse ATE costs only 0.8 dB. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **Splat-SLAM (ScanNet, 7 scenes):** map deformation after pose updates raises PSNR from 27.95 to 29.58 dB. — [Splat-SLAM](https://arxiv.org/html/2405.16544)
- **WildGS-SLAM** is the one system here evaluated on held-out (separately captured static) views: Wild-SLAM MoCap PSNR 20.59 vs Splat-SLAM 17.23 dB. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)

### Inferences
- **Training- or trajectory-view PSNR lets the map absorb trajectory error.** In Gaussian-SLAM, 10 cm of extra ATE costs only 1.4 dB on fr1/desk; NoPe-NeRF with test-time pose optimisation shows a similar pattern. This explains why the SLAM and pose-free literature rarely penalises gauge or whole-map shifts.
- **The project's protocol is better suited to judging a trust-region method.** It uses held-out views rendered at the given pose, with a paired 0.3 dB rule across both scenes. Reporting camera-centre RMSE alongside validation PSNR, as the protocol already does, is needed because the two can diverge.
- **External benchmark scale for the project's numbers.** On fr1/desk, state-of-the-art RGB-D trackers reach about 1.5–1.7 cm ATE (ORB-SLAM2, MonoGS, BAD-SLAM, RTG-SLAM). Robust's 1.8–2.6 cm is in the range of GS-SLAM systems (LoopSplat 2.08, CG-SLAM 2.43, Gaussian-SLAM 2.6) but not at the top. This suggests headroom for better pose correction (e.g. loop closure, which halved MASt3R-SLAM's TUM ATE, 6.4 → 3.0 cm). That may matter more for the Clean-condition gap than any pixel mask. This is a cross-protocol comparison, so treat it as indicative only.

### Gaps
- **Sequence naming not verified:** "fr3/office" in these SLAM tables is assumed to be freiburg3_long_office_household, the project's scene. The fetched pages did not spell this out.
- **Missing TUM rendering:** I found no TUM rendering numbers for SplaTAM, NICE-SLAM or Point-SLAM. MonoGS's per-sequence TUM rendering breakdown was not extracted.
- **No held-out-view TUM rendering found for fr1/desk or fr3/office** in any SLAM paper fetched, beyond GLORIE-SLAM's non-keyframe average (17.65 dB).
- **No literature found that renders at fixed, unaligned test poses**, as the project does, for joint pose–map methods, so effect sizes for gauge shift under that protocol come only from the project itself.
