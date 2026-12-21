# C — Gauge freedom and held-out-view evaluation when training poses are estimated, refined or noisy (pose-refining / pose-free NeRF and 3DGS, GS / neural RGB-D SLAM)

Conventions used in these notes:
- **TTO** = test-time optimisation: the held-out camera's pose (sometimes also its appearance or intrinsics) is optimised photometrically against the held-out image, with the trained scene frozen. **Strict protocol** = the project's protocol: render held-out views at the given reference poses, with no TTO and no alignment.
- "[code]" marks behaviour checked in the official repository, not only in the paper. A venue in brackets marked "not re-verified" was not confirmed on the fetched page.
- Numbers are copied from the cited table or page. Lines marked "derived" are my arithmetic on those numbers. "Inferences" are my reasoning, not claims made by the sources.
- **Facts already in the project's earlier notes are referenced, not re-collected.** They are: Robust GS's "gauge freedom" remark and its 14.82 → 25.85 dB TTO example; NoPe-NeRF's ScanNet 17.24 → 32.47 dB; BARF's Procrustes + TTO protocol; CF-3DGS and InstantSplat TTO; the nerfstudio v1.1.5 camera-optimizer penalty values (translation 1e-2, rotation 1e-3, non-squared norm, mean over cameras); and the SLAM rendering numbers for GLORIE-SLAM, LoopSplat, Splat-SLAM, Gaussian-SLAM, and SplaTAM's 24.41 / 27.98 dB. See [B notes](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3DGS trust region 可行性/B_pose_map_joint_and_slam.md>) and the [trust-mask report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>).
- Project numbers (NF re-anchoring gain of +0.93 to +3.09 dB, NF centre shifts, Clean ATE) come from the task brief and the trust-mask report, which cites [results.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>).

---

## 1. Which pose-refining / pose-free NeRF and 3DGS papers use test-time pose optimisation or alignment when computing held-out PSNR, and how large is the effect?

### Takeaway
- **Of the 14 papers checked that refine or estimate poses, 12 score held-out views only after per-view photometric TTO with the scene frozen.** GARF's text did not say, and ACE0 deliberately uses no TTO. TTO is usually initialised from a ground-truth Sim(3) / Procrustes alignment (BARF, NeRF--, SPARF) or from the nearest learned training pose (NoPe-NeRF, CF-3DGS). None reports the strict protocol for a jointly refined model.
- **Only one paper puts protocols side by side, and the effect is huge.** NoPe-NeRF's Table 8 shows that the paper's protocol (nearest-pose initialisation + TTO) scores 15–21 dB higher than a GT-Sim(3)-aligned render without TTO. It shrinks the PSNR spread between four methods from 6.6 dB to 1.9 dB. Changing only the TTO initialisation reverses the method ranking.
- **ACE0 is the only work found that scores novel views with no TTO and no GT alignment.** Test poses are co-registered by the method under test.

### Cited Findings

**Protocol used per paper**

| Paper | How the held-out view gets its pose | Scene frozen? | Source |
|---|---|---|---|
| BARF (ICCV 2021) | Procrustes on camera positions to GT, then photometric TTO | yes | already in [B notes](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3DGS trust region 可行性/B_pose_map_joint_and_slam.md>); [BARF](https://ar5iv.labs.arxiv.org/html/2104.06405) |
| NeRF-- [preprint 2021] | Sim(3) Umeyama alignment to the reference trajectory, then "a more fine-grained gradient-driven camera pose alignment by minimising the photometric error on the synthesised image, while keeping the NeRF model fixed" (App. B.4) | yes | [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064) |
| GARF (ECCV 2022) | Pose error is computed after Procrustes alignment ("following BARF and nerf--"). How test views are rendered is not stated in the text read. | – | [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735) |
| SPARF (CVPR 2023) | Test poses are moved into the optimised frame with the scale/rotation/translation of the alignment: Umeyama Sim(3) for ≥ 9 views, an exhaustive camera-pair RANSAC-style search for < 9 views because Umeyama was "very unstable". Then "test-time photometric optimization" "while keeping the NeRF model fixed". It is also run on fixed-pose baselines "for fairness". Iteration count is not stated. | yes | [SPARF App. B.2](https://ar5iv.labs.arxiv.org/html/2211.11738) |
| NoPe-NeRF (CVPR 2023) | "we minimise the photometric error of the synthesised images while keeping the NeRF model fixed. Each test pose is initialised with the learned pose of the training frame that is closest to it" | yes | [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388) |
| LocalRF (CVPR 2023) | Every 10th frame is a test image. "we estimate the test poses by adding iterations that only optimize the poses, without updating the intrinsic or the radiance fields' parameters." Initialisation is not stated. | yes | [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791) |
| CF-3DGS (CVPR 2024) | Nearest learned training pose, then TTO | yes | already in B |
| InstantSplat [arXiv 2403.20309] | Paper: 500-iteration TTO with the model frozen (already in B). [code] The current `scripts/run_eval.sh` runs `init_geo.py` → `train.py --optim_pose` → `render.py` (train) → `render.py --eval` → `metrics.py`, with the `init_test_pose.py` call commented out. How the current code obtains test poses was not verified. | yes (paper) | [run_eval.sh](https://raw.githubusercontent.com/NVlabs/InstantSplat/main/scripts/run_eval.sh) |
| CamP (SIGGRAPH Asia 2023) | "estimate the camera parameters of the test cameras using photometric test-time optimization". This is BARF's protocol without Procrustes, which "only takes into account the camera positions". All methods use FocalPose+Intrinsics with preconditioning, Adam lr 1e-3, 100 steps. | not stated | [CamP §6.1](https://arxiv.org/html/2308.10902v2) |
| Nerfstudio / Nerfacto (SIGGRAPH 2023) | Ablation (Table 2): "we adopt a test-time optimization procedure for the evaluation … we employ Adam optimizers to optimize the evaluation camera poses". The appearance code is then fitted on a random half of the image. The held-out set is 10% of images at equal intervals. The Mip-NeRF 360 comparison "does not include camera pose optimization"; Table 1's Nerfacto is "evaluated without pose optimization or per-image appearance embeddings". | – | [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264) |
| Robust GS [preprint 2404.04211] | 1000 steps of test pose + colour optimisation | yes | already in B |
| Gaussian Splatting on the Move [arXiv 2403.13327; venue not re-verified] | "optimize the poses and velocities of the evaluation frames with fixed gaussians", because the reconstruction may drift by a small rotation or translation (Sec. 3.6) | yes | [GS on the Move](https://arxiv.org/html/2403.13327v3) |
| NoPoSplat [arXiv 2410.24207] | "Evaluation-time pose alignment" (EPA): "freeze the Gaussians and optimize the target camera pose". It is "solely for evaluation purposes" and is applied to baselines for fairness, "especially ones that utilize ground truth camera poses". | yes | [NoPoSplat](https://arxiv.org/html/2410.24207) |
| ACE0 [ECCV 2024; venue not re-verified] | Every 8th view is a test view. "We let each method estimate the poses of all images of a scene". Nerfacto (30k iterations) is trained on the training poses and rendered at the method's own test poses. A test view with no pose gets the identity pose. No TTO. | n/a | [ACE0](https://arxiv.org/html/2404.14351) |

**Effect size: four protocols side by side (NoPe-NeRF Table 8, ScanNet 0079_00, PSNR / SSIM / LPIPS)**

| Method | Sim(3) + no opt. | Identity + opt. | Sim(3) + opt. | Neighbour + opt. (paper's protocol) |
|---|---|---|---|---|
| NoPe-NeRF | 17.24 / 0.62 / 0.58 | 13.38 / 0.39 / 0.70 | 32.47 / 0.84 / 0.41 | 32.47 / 0.84 / 0.41 |
| BARF | 14.68 / 0.55 / 0.66 | 19.56 / 0.65 / 0.57 | 17.82 / 0.60 / 0.61 | 32.31 / 0.83 / 0.43 |
| NeRFmm | 11.28 / 0.40 / 0.80 | 30.59 / 0.81 / 0.49 | 12.46 / 0.43 / 0.80 | 30.59 / 0.81 / 0.49 |
| SC-NeRF | 10.68 / 0.38 / 0.80 | 22.39 / 0.71 / 0.55 | 11.25 / 0.40 / 0.80 | 31.33 / 0.82 / 0.46 |

- NoPe-NeRF labels each column with the paper whose protocol it follows:
  - "Identity + opt." is BARF's: TTO started from identity matrices.
  - "Sim(3) + opt." is NeRFmm's: "first initialised using Sim(3) alignment with an ATE toolbox", then TTO.
  - "Sim(3) + no opt." is SC-NeRF's: Sim(3) alignment to COLMAP poses, no TTO. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- Derived:
  - Neighbour + opt. minus Sim(3) + no opt.: +15.23 (NoPe-NeRF), +17.63 (BARF), +19.31 (NeRFmm), +20.65 dB (SC-NeRF).
  - Spread across the four methods: 6.56 dB under Sim(3) + no opt. vs 1.88 dB under Neighbour + opt.
  - Starting TTO from the GT-Sim(3) pose (Sim(3) + opt.) instead of rendering there adds only +0.57 (SC-NeRF), +1.18 (NeRFmm) and +3.14 dB (BARF), but +15.23 dB for NoPe-NeRF.

**Joint refinement measured under TTO: CamP (Zip-NeRF base, all rows with 100-step test-camera TTO, PSNR / SSIM / LPIPS)**
- **Mip-NeRF 360 (Table 1):**
  - No camera optimisation: 28.27 / 0.825 / 0.196.
  - SCNeRF parameterisation: 27.60, or 28.52 with CamP.
  - SE3: 28.48, or 28.49 with CamP.
  - SE3+Focal+Intrinsics: 28.73, or 28.79 with CamP.
  - FocalPose+Intrinsics: 28.76, or 28.86 / 0.843 / 0.182 with CamP. — [CamP](https://arxiv.org/html/2308.10902v2)
  - Derived: joint refinement changes PSNR by −0.67 to +0.59 dB on real, well-posed data.
- **Perturbed-360 (Table 2):**
  - Noise: look-at point and camera position each perturbed by 𝒩(0, 0.005). Focal scaled by exp 𝒩(0, log 1.02), distance-plus-focal by exp 𝒩(0, log 1.05). Distortion initialised at 0. "Ground truth" is COLMAP. The paper does not say whether test cameras were perturbed.
  - Results: no camera optimisation 18.50 / 0.403 / 0.545; SCNeRF 25.13 (26.57 with CamP); SE3+Focal+Intrinsics 27.59 (28.22 / 0.822 / 0.202 with CamP); FocalPose+Intrinsics 27.60 (28.14 with CamP). — [CamP](https://arxiv.org/html/2308.10902v2)
  - Derived: the best refined model (28.22) is within 0.05 dB of the unperturbed, unrefined model (28.27).
- **Perturbed-Synthetic (Table 3):**
  - Noise: 𝒩(0, 0.1) on look-at and position; focal exp 𝒩(0, log 1.2). "We perturb the training cameras".
  - Results: no camera optimisation 14.92; FocalPose 26.80; FocalPose + CamP 28.29. — [CamP](https://arxiv.org/html/2308.10902v2)

**Joint refinement measured under TTO: Nerfstudio Table 2 (Nerfstudio Dataset, 10 in-the-wild captures; evaluation poses and appearance optimised at test time)**

| Variant | PSNR | SSIM | LPIPS |
|---|---|---|---|
| Nerfacto default | 20.99 | 0.663 | 0.389 |
| w/o pose optimisation | 20.93 | 0.659 | 0.393 |
| w/o pose optimisation and appearance | 22.53 | 0.671 | 0.411 |

Per-scene results go both ways: "person" scores 25.52 without pose optimisation vs 25.17 default; "plane" scores 21.83 vs 22.11. — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)

**Joint refinement measured under TTO: Gaussian Splatting on the Move**
- **Synthetic pose noise (Table 1):**
  - Splatfacto baseline: cozyroom 16.76, factory 15.09, pool 20.95, tanabata 13.97.
  - Their method: 36.30, 24.03, 34.68, 33.53.
  - Noise magnitude is not given, and the paper does not say whether the Splatfacto baseline also had pose optimisation or TTO.
  - Fig. 2: on factory, "the pose optimization case converged to a local minimum".
- **Real smartphone data (Table 3):** 27.44 dB without pose optimisation vs 28.59 for the full method. — [GS on the Move](https://arxiv.org/html/2403.13327v3)

**Other per-paper numbers**
- **LocalRF, Tanks and Temples (Table 1, PSNR):**

  | Pose setting | Results |
  |---|---|
  | COLMAP fixed | NeRF++ 19.59, Mega-NeRF 18.09, Nerfacto 16.85, Mip-NeRF 360 21.09, LocalRF 22.40 |
  | COLMAP refined | SCNeRF 15.88, BARF 9.62, LocalRF 22.85 |
  | Self-calibrated | BARF 11.78, LocalRF 20.41 |

  The TTO statement is made for the self-calibrated setting; the protocol of the "refined" rows is not stated in the text read. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- **NeRF-- (with its Sim(3) + TTO protocol):**
  - LLFF mean PSNR: COLMAP-NeRF 23.52 vs NeRF-- 22.48 (22.91 with refinement).
  - BLEFF t010r010: 33.92 vs 33.24.
  - On Roundtable, COLMAP's poses differ from GT by 179.10° (a mirrored-pose ambiguity). — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **ACE0, average PSNR (no TTO; test poses co-registered by each method):**

  | Dataset | Results |
  |---|---|
  | Mip-NeRF 360 | COLMAP 24.7, ACE0 22.9, NoPe-NeRF 13.5, DROID-SLAM 12.9, BARF 12.8 |
  | 7-Scenes (all frames) | KinectFusion 18.7, COLMAP 21.2 (fast 21.8), ACE0 21.2 |
  | 7-Scenes (200 frames) | BARF 13.6, NoPe-NeRF 12.6, ACE0 21.0 |
  | Tanks and Temples (150–500 images) | COLMAP 19.9, RealityCapture 18.2, DROID-SLAM 16.9, ACE0 18.1 |

  — [ACE0](https://arxiv.org/html/2404.14351)

**Protocol sensitivity outside pose refinement (same mechanism: per-view parameters fitted on test images)**
- **NerfBaselines, Photo Tourism mean PSNR.** P1 fits appearance embeddings on the left half of each test image; P2 uses the full test image.

  | Method | P1 | P2 | Change |
  |---|---|---|---|
  | WildGaussians | 24.56 | 25.96 | +1.40 |
  | gsplat | 23.66 | 26.28 | +2.62 |
  | Scaffold-GS | 23.50 | 25.97 | +2.47 |
  | NeRF-W re. | 21.75 | 25.61 | +3.86 |
  | GS-W | 21.38 | 23.55 | +2.17 |
  | K-Planes | 21.10 | 23.98 | +2.88 |

  WildGaussians drops from rank 1 to rank 3. "this protocol change has a large impact when only one method uses P2." SSIM and LPIPS are "more robust to the change of the protocol". — [NerfBaselines](https://arxiv.org/html/2406.17345)
- **"Aligning Misaligned Benchmarks for Single-View NVS"** [preprint, Oct 2026]:
  - The authors call target-pose TTO "inherently … ill-posed due to the complexity of the optimization landscape of camera poses vs render accuracy". Methods end up "evaluated at an arbitrary local optimum".
  - Flash3D under TTO only vs their image-matching (PnP-initialised) alignment:

    | Setting | TTO only | Image-matching alignment |
    |---|---|---|
    | RE10K | 14.52 / 0.578 / 0.504 | 22.04 / 0.788 / 0.278 |
    | Average over 5 datasets | 13.17 | 18.21 |

  - They also list "full-scene 3D reconstruction using training and test views" as a protocol some methods use, which "may be infeasible". — [Aligning Misaligned](https://arxiv.org/html/2610.38349); [abstract](https://arxiv.org/abs/2610.38349)

### Inferences
- **How common each protocol is (my sample of 14 radiance-field papers that estimate or refine poses):**
  - 12 report held-out PSNR after per-view TTO, and GARF is unverified.
  - 3 initialise TTO from a GT Sim(3) / Procrustes alignment (BARF, NeRF--, SPARF) and 2 from the nearest learned training pose (NoPe-NeRF, CF-3DGS).
  - 1 reports any no-TTO number (NoPe-NeRF Table 8, and still GT-Sim(3)-aligned). 1 uses a no-TTO, no-GT protocol as its main metric (ACE0).
  - **None renders held-out views of a jointly refined model at the given reference poses.** The strict protocol is unreported in this literature.
- **TTO is not one protocol.** Its outcome depends on the initialisation: from a GT-Sim(3) start, BARF, NeRFmm and SC-NeRF gain only 0.6–3.1 dB, but from the nearest training pose they gain 17.6–20.7 dB. Photometric TTO has a narrow basin. So "with TTO" numbers measure the scene and the TTO procedure together.
- **TTO compresses method differences and absorbs pose error of every kind.** That includes the global gauge offset, per-view non-rigid error and intrinsics error. This is why TTO gains (+11 to +21 dB in Robust GS and NoPe-NeRF) are an order of magnitude larger than a rigid re-anchoring gain (project: +0.93 to +3.09 dB).
- **Two classes of method, and only one has a well-defined strict protocol.**
  - Pose-free methods (NeRF--, NoPe-NeRF, CF-3DGS, InstantSplat, NoPoSplat, BARF from identity) live in an arbitrary frame. A "no alignment" render is undefined for them, so some anchor is unavoidable.
  - Pose-refining methods start from given poses (CamP, Nerfacto, GS on the Move, Robust GS, LocalRF "COLMAP refined"). For these the strict protocol is well-defined, yet every one checked still used TTO. The project's NF is in this second class.
- **On real, well-posed captures, published TTO-measured gains from joint refinement are small.** They are +0.06 dB (Nerfacto), −0.67 to +0.59 dB (CamP), +1.15 dB (GS on the Move: removing pose optimisation from the full blur/rolling-shutter model) and +0.45 dB (LocalRF refined vs fixed; the protocol of the refined row is not stated). These are of the same order as, or smaller than, the gauge penalty the project measured (0.93–3.09 dB). This is a cross-protocol comparison, so treat it as indicative.

### Gaps
- **Some protocols are unverified.** GARF's test-view protocol and InstantSplat's current code path for test poses were not established. Iteration counts for TTO in SPARF, LocalRF and NoPoSplat's EPA were not found.
- **I found no pose-refining paper (initialised from given poses) that reports both a TTO number and a given-pose number for the same model.** NoPe-NeRF's Table 8 is for pose-free methods and uses a GT Sim(3).
- **No CF-3DGS or InstantSplat with-vs-without TTO ablation was found.** A search returned nothing.
- **E3D-Bench was not used.** A search snippet said it applies TTO to all methods, but the fetched page (first 100k characters) did not describe the NVS pose protocol.

---

## 2. How do SLAM-based mapping papers (SplaTAM, MonoGS, Gaussian-SLAM, Photo-SLAM, Splat-SLAM, LoopSplat, WildGS-SLAM …) evaluate rendering: training views vs held-out views, which poses, any alignment?

### Takeaway
- **Most GS-SLAM papers report rendering on training or keyframe views, or on non-keyframes rendered at their tracked poses.** A tracked pose is itself a photometric optimisation against the map using that frame's image, so it is effectively TTO.
- **The closest thing to the strict protocol is SplaTAM's ScanNet++ novel-view evaluation.** It renders a second capture loop at GT poses expressed relative to the first SLAM frame (a first-frame anchor, no TTO). There, novel views score 3.6 dB below training views for SplaTAM and 6.3 dB below for 3DGS trained on GT poses.
- **An independent-trajectory benchmark shows training-trajectory evaluation hides overfitting.** SLAM&Render: GT-pose-rendered test trajectories score 3.2–4.7 dB below held-out frames of the training trajectory.
- **Trajectory accuracy is always reported after alignment.** It is rigid for RGB-D and similarity for monocular.

### Cited Findings

| System | Views evaluated | Pose used for rendering | Alignment | Source |
|---|---|---|---|---|
| SplaTAM (CVPR 2024) | Replica: "the rendering performance is evaluated on the same training views that were passed in as input". TUM-RGBD and ScanNet: ATE only, no rendering. ScanNet++: "a second capture loop for each scene to evaluate completely novel hold-out views" | ScanNet++ novel views: "we use the ground-truth pose of the novel view to align it with the origin of the SLAM map, i.e., the first SLAM frame". No TTO is mentioned. | first frame: "the tracking step is skipped, and the camera pose is set to identity" | [SplaTAM](https://arxiv.org/html/2312.02126) |
| MonoGS (CVPR 2024) [code] | `eval_rendering`: `interval = 5`, keyframes skipped (`if idx in kf_indices: continue`). Bug: `end_idx = len(frames) - 1 if iteration == "final" or "before_opt" else iteration` is always `len(frames) - 1`. | `render(frame, gaussians, pipe, background)` on the stored Camera objects. GT poses (`R_gt`, `T_gt`) appear only in `eval_ate`, so rendering uses the estimated (tracked) pose; this is my reading of the code. | ATE via evo `align_trajectory(traj_est, traj_ref, correct_scale=monocular)`: rigid for RGB-D, similarity for monocular; translational APE RMSE | [eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py) |
| Photo-SLAM (CVPR 2024) | not stated in the paper; "we ran each sequence five times and reported the average" | not stated | not stated; the evaluation repo README does not say either (it uses `evo`) | [Photo-SLAM](https://ar5iv.labs.arxiv.org/html/2311.16728); [Photo-SLAM-eval](https://github.com/HuajianUP/Photo-SLAM-eval) |
| WildGS-SLAM (CVPR 2025) | Wild-SLAM MoCap: "additional images of static scenes", subset chosen to "match the coverage of the dynamic sequence". Bonn and TUM: ATE only. | not described in the paper or the supplement | not described | [WildGS-SLAM](https://arxiv.org/html/2504.03886) |
| GLORIE-SLAM, Splat-SLAM, LoopSplat, Gaussian-SLAM | keyframes / training views; GLORIE also reports non-keyframes | estimated poses | – | already in [B notes](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/3DGS trust region 可行性/B_pose_map_joint_and_slam.md>) §5 |
| SLAM&Render [benchmark; IJRR per a search result, not re-verified] | held-out frames of the training trajectory vs separately recorded test trajectories with "significant viewpoint changes" | "An external Motion Capture System (MCS) was used to obtain the ground-truth camera poses". The pose source for training the NVS baselines is not specified; no SLAM-to-rendering pipeline. | not described | [SLAM&Render](https://arxiv.org/html/2504.13713v4) |

**Numbers**
- **SplaTAM, ScanNet++ (Table 3):**
  - Depth L1 is 2.07 cm on novel views vs 1.28 cm on training views. The 24.41 / 27.98 dB novel / training PSNR is already in B.
  - Point-SLAM scores 11.91 dB novel vs 14.46 dB training.
  - Supplementary Table S.2 (novel / training PSNR): 3DGS trained with GT poses 24.45 / 30.78; "Post-SplaTAM 3DGS" 25.14 / 27.67. — [SplaTAM](https://arxiv.org/html/2312.02126)
  - Derived: training-to-novel drops of −3.57 (SplaTAM), −6.33 (3DGS with GT poses) and −2.53 dB (Post-SplaTAM 3DGS).
- **Photo-SLAM, TUM, "Desktop" rows (ATE RMSE cm / PSNR / SSIM / LPIPS):**

  | Input | fr1/desk | fr2/xyz | fr3/office |
  |---|---|---|---|
  | RGB-D | 2.603 / 20.870 / 0.743 / 0.239 | 0.346 / 22.094 / 0.765 / 0.169 | 1.001 / 22.744 / 0.780 / 0.154 |
  | Monocular | 1.539 / 20.972 | 0.984 / 21.072 | 1.257 / 19.591 |

  — [Photo-SLAM](https://ar5iv.labs.arxiv.org/html/2311.16728)
- **WildGS-SLAM, held-out static views:** per-sequence PSNR from 19.16 (Table2) to 21.85 (ANYmal1), vs Splat-SLAM from 11.45 to 19.71. The averages, 20.59 vs 17.23, are already in B. — [WildGS-SLAM](https://arxiv.org/html/2504.03886)
- **SLAM&Render, 21k iterations, PSNR for natural / warm / dark lighting:**

  | Method | Held-out frames of the training trajectory (Table 5; every 10th frame skipped) | Independent test trajectory (Table 6) |
  |---|---|---|
  | GSplat | 18.43 / 18.75 / 24.99 | 14.42 / 15.35 / 21.53 |
  | FeatSplat | 19.45 / 20.01 / 25.13 | 14.71 / 15.29 / 21.91 |

  - "the test trajectory at SLAM&Render reveals that both baselines overfit to the training trajectory".
  - On the test trajectory, quality "does not improve beyond the 7k iteration and even slightly declines".
  - Sampling evaluation frames from the training trajectory "does not inform about trajectory overfitting". — [SLAM&Render](https://arxiv.org/html/2504.13713v4)
  - Derived: −3.22 to −4.74 dB.
- **Cross-paper disagreement:** SplaTAM's own ScanNet++ novel-view PSNR is 24.41 dB, but Gaussian-SLAM's table lists SplaTAM at 17.82 dB on ScanNet++ novel views (B §5, from [Gaussian-SLAM](https://arxiv.org/html/2312.10070)). Scene and split choices evidently differ.

### Inferences
- **Of the 8 GS-SLAM systems checked:**
  - 5 report rendering on training or keyframe views: SplaTAM on Replica, Gaussian-SLAM, Splat-SLAM, LoopSplat, and GLORIE-SLAM's keyframe numbers.
  - 2 render non-keyframes at estimated poses: MonoGS and GLORIE-SLAM.
  - 2 render a separate capture at GT poses anchored to the first frame: SplaTAM and, per B, Gaussian-SLAM on ScanNet++. Gaussian-SLAM's anchoring was not re-verified.
  - 2 do not specify: Photo-SLAM and WildGS-SLAM.
- **Non-keyframe evaluation at tracked poses is TTO-like.** The tracker has already fitted that frame's pose to the map using that frame's image. So MonoGS-style "held-out" numbers are not strict.
- **First-frame anchoring with GT test poses (SplaTAM ScanNet++) is the SLAM analogue of the strict protocol.** It is harsher than a whole-trajectory alignment, because drift accumulated away from the first frame is fully charged. The GT is used only to express the novel poses in the map frame through the first frame.
- **No SLAM paper found renders held-out TUM views at GT poses.** fr1/desk or fr3/long_office_household are not covered, so there is no external strict-protocol baseline for the project's scenes.

### Gaps
- **Pose sources not found:** Photo-SLAM's rendering protocol (frames, pose source), and the pose source of WildGS-SLAM's held-out static images.
- **Gaussian-SLAM's ScanNet++ novel-view protocol was not re-verified.** The reason for the 24.41 vs 17.82 dB disagreement was not established.
- **No numbers for SLAM-pose-trained vs GT-pose-trained rendering on independent test trajectories.** SLAM&Render reports none.

---

## 3. How do methods anchor the gauge (fixed first camera, priors to the initial poses, regularisers, scale from depth), and which papers discuss gauge freedom explicitly for NeRF/3DGS pose optimisation?

### Takeaway
Three patterns, cleanly split by community:
- **Hard anchor (SLAM and feed-forward).** The first camera is fixed or set to identity: SplaTAM, MonoGS [code], MASt3R-SLAM, NoPoSplat.
- **Soft prior toward the initial poses.** nerfstudio's penalty, gsplat's weight decay, and the GS-on-the-Move l2 penalty. Its authors say it fixes the gauge only up to "small perturbations" and therefore still use TTO.
- **No anchor during training, with the gauge removed at evaluation** by Sim(3) / Procrustes and TTO: BARF, NeRF--, SPARF, CamP, NoPe-NeRF.

**Scale.** Scale is fixed by depth only when depth enters the loss. Rigid (SE(3)) alignment is the norm for RGB-D and similarity (Sim(3)) for monocular. In classical visual-inertial estimation, fixing, a prior and a free gauge give similar accuracy (Zhang et al., RA-L 2018).

### Cited Findings
**Explicit gauge statements in NeRF/3DGS pose optimisation**
- **SPARF:** "both the scene geometry and camera poses are variable up to a 3D similarity transformation". No camera is named as fixed. Initial poses are rescaled so the scene is roughly centred at the origin. — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **CamP:**
  - "we recover the scene structure up to a similarity transform"; gauge is discussed only in related work.
  - "All camera parameterizations are implemented as residuals" on the initial (COLMAP) parameters. No pose prior or drift handling is described.
  - Regularisation is only a variance penalty on shared intrinsics (10⁻¹ focal, 10⁻² principal point, 10⁻² distortion) plus preconditioner damping λ = 10⁻¹, μ = 10⁻⁸. — [CamP](https://arxiv.org/html/2308.10902v2)
- **GARF:** "We fix the gauge freedom by anchoring the first patch as identity" (2D alignment). In the NeRF experiments, Procrustes is applied only at evaluation. The LLFF "groundtruth" poses are COLMAP estimates. — [GARF](https://ar5iv.labs.arxiv.org/html/2204.05735)
- **Gaussian Splatting on the Move:**
  - The problem has "seven undetermined degrees of freedom".
  - The l2 pose penalty "will fix this gauge invariance" but "leaves room for small perturbations".
  - Pose penalties "prevent the poses from drifting too far from their initial estimates".
  - Evaluation frames are therefore pose-optimised with fixed Gaussians (Sec. 3.6). — [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **NeRF--:** cameras are initialised at the origin looking along −z, and comparisons are made after Sim(3) alignment. No camera is stated to be fixed. — [NeRF--](https://ar5iv.labs.arxiv.org/html/2102.07064)
- **Already in B:** Robust GS ("gauge freedom"); BARF ("up to a 3D similarity transformation"); MASt3R-SLAM ("The first pose is fixed to remove gauge freedom").

**Hard anchors**
- **SplaTAM:** "For the first frame, the tracking step is skipped, and the camera pose is set to identity." — [SplaTAM](https://arxiv.org/html/2312.02126)
- **MonoGS [code]:**
  - In the backend's keyframe branch, `for cam_idx in range(len(self.current_window)): if self.current_window[cam_idx] == 0: continue` runs before appending `cam_rot_delta` / `cam_trans_delta` parameter groups.
  - In `map()`, `if viewpoint.uid == 0: continue` before `update_pose`.
  - So the first keyframe never moves. The code has no comment calling this gauge fixing. — [slam_backend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_backend.py)
- **NoPoSplat:** "we anchor the first input view as the global reference coordinate system". — [NoPoSplat](https://arxiv.org/html/2410.24207)
- **LocalRF:** "We start with five poses initialized as identity". Each new pose is initialised from the latest one. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)

**Soft priors toward the initial poses**
- **nerfstudio v1.1.5 Splatfacto [code]:**
  - Default `camera_optimizer: CameraOptimizerConfig = field(default_factory=lambda: CameraOptimizerConfig(mode="off"))`.
  - In `get_outputs`, `if self.training: optimized_camera_to_world = self.camera_optimizer.apply_to_camera(camera)`, `else: optimized_camera_to_world = camera.camera_to_worlds`.
  - The camera-optimizer loss is added only `if self.training`. Penalty values are already in the earlier notes. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py)
- **nerfstudio #2891 (the Splatfacto pose-optimisation change):**
  - The PR author disabled pose optimisation by default (enable with `--pipeline.model.camera-optimizer.mode=SO3xR3`).
  - The PR author changed the hyperparameters (and `splatfacto-big`) to match the "Gaussian Splatting on the Move" paper and called them a starting point for further tuning (paraphrase of the thread).
  - The PR author said optimisation is sensitive to `trans-l2-penalty` and `auto-scale-poses`.
  - A maintainer said delaying pose optimisation "might be useful for fixing a few bad local poses, but would not correct systematic drift in SfM/SLAM". — [nerfstudio #2891](https://github.com/nerfstudio-project/nerfstudio/issues/2891)
- **gsplat `simple_trainer.py` [code]:**
  - `pose_opt_lr: float = 1e-5`, multiplied by √batch_size.
  - `pose_opt_reg: float = 1e-6`, applied "as weight decay".
  - `pose_adjust.zero_init()`. — [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py)

**Scale**
- **Already in B:** NoPe-NeRF fixes the last frame's depth scale to 1.0; InstantSplat enforces ∏σ_e = 1.
- **NoPoSplat** observed "significant scale misalignment in the rendered novel views compared to the ground truth target views". It states that "the camera's focal length is critical to resolving this scale ambiguity". — [NoPoSplat](https://arxiv.org/html/2410.24207)
- **MonoGS [code]:** `correct_scale=monocular`, so RGB-D trajectories are aligned without scale. — [eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py)
- **rpg_trajectory_evaluation alignment options:**
  - `sim3` "(for vision-only monocular case)"; `se3` "(for vision-only stereo case)"; `posyaw` "(for visual-inertial case)"; `none`.
  - `align_num_frames` aligns on the first N poses (−1 = all).
  - Default: "trajectory alignment will be done using `sim3` and all the poses". — [rpg_trajectory_evaluation](https://github.com/uzh-rpg/rpg_trajectory_evaluation)

**Classical comparison of gauge handling**
- **Zhang, Gallego, Scaramuzza, "On the Comparison of Gauge Freedom Handling in Optimization-Based Visual-Inertial State Estimation" (RA-L 3(3):2710–2717, 2018):**
  - They compare three strategies: fixing the unobservable states, putting a prior on them, and letting them evolve freely.
  - "the accuracy and computational time of the three methods are similar, with the free gauge approach being slightly faster".
  - Free-gauge covariance "appears dramatically different" but is "tightly related" to the others.
  - The VI gauge is 4-DoF (yaw plus translation). — [EPFL Infoscience record](https://infoscience.epfl.ch/record/255637)

### Inferences
- **NF's anchor was designed for a TTO protocol.** It is the nerfstudio camera optimizer: a soft prior whose defaults were copied from GS on the Move. Those authors stated that the prior leaves "small perturbations" of the 7-DoF gauge, and evaluated with TTO for that reason. The project's strict protocol charges NF for exactly the residual its designers chose not to charge.
- **The nerfstudio penalty does not target the gauge.** It penalises each camera's adjustment, so a common rigid motion of all cameras costs about as much as independent motions (trust-mask report). The literature's gauge-specific alternatives are:
  - fixing one camera (MonoGS, MASt3R-SLAM, SplaTAM);
  - aligning afterwards (BARF / SPARF / NeRF-- style, or the project's GT-free re-anchoring).
- **Scale gauge in the project.** Stock Splatfacto's training loss is photometric, so the loss is invariant to a full similarity transform (7 DoF). Scale is pinned only weakly, by the depth-initialised point cloud and the pose prior. A rigid (SE(3)) re-anchor is the natural default for RGB-D, as in MonoGS and rpg's `se3`. A Sim(3) re-anchor is a useful sensitivity check for scale drift.
- **By Zhang et al., post-hoc re-anchoring is as good as anchoring during training, but only for the pure-gauge part of NF's deviation.** A free-gauge solution transformed into a fixed gauge has the same accuracy. But NF's rotation-to-translation compensation (centres moved 6.19 / 5.39 cm under Rotation L5) changes the residuals, so it is not a gauge motion. Rigid re-anchoring cannot remove it, which is consistent with re-anchoring recovering "much" but not all of NF's deficit.

### Gaps
- **No NeRF/3DGS study found that ablates gauge strategies on held-out PSNR** (first camera fixed vs prior vs free + post-hoc alignment).
- **Zhang et al.'s numeric results were not extracted.** The PDF was not machine-readable here; only the abstract-level claims are cited.
- **Other details not checked:** the gauge handling of DROID-SLAM, LoopSplat's pose graph and Gaussian-SLAM; and how nerfstudio's `auto_scale_poses` changes the metric strength of the 1e-2 translation penalty for fr1 vs fr3.

---

## 4. Are there robustness benchmarks or studies that inject synthetic pose noise and compare correction strategies under a strict (no test-time alignment) protocol? What did they find about joint refinement vs frozen poses vs pre-corrected poses?

### Takeaway
- **I found no published pose-noise study scored under the strict protocol.** Every study that injects noise and compares frozen vs jointly refined poses evaluates with TTO: BARF, SPARF, CamP, GS on the Move.
- **gsplat has a strict harness but no published numbers.** Its `pose_noise` option renders validation views at the raw given poses with no adjustment.
- **Under TTO, joint refinement recovers nearly all of the loss from heavy synthetic noise.** CamP Perturbed-360 gets back to within 0.05 dB of the noise-free model, and GS on the Move gains 9–20 dB.
- **On real, well-posed data the gains are ≤ ~1.2 dB.** Nerfstudio developers report that, without optimising evaluation poses, pose optimisation "easily decreases quality". The PR author added that "most of the error … is caused by just 'misaligned' evaluation images".
- **"Pre-corrected then frozen" (two-pass) is recommended by nerfstudio maintainers**, but I found no numbers for it.

### Cited Findings
**Synthetic-noise studies (all TTO-scored)**
- **CamP:** Perturbed-360 / Perturbed-Synthetic noise models and results are in Section 1. Without camera optimisation: 18.50 / 14.92 dB. With CamP-preconditioned joint refinement: 28.22 / 28.29 dB. — [CamP](https://arxiv.org/html/2308.10902v2)
- **SPARF:** DTU, 3 views, 15% pose noise (numbers already in B). Evaluated with TTO, which is also applied to fixed-pose runs "for fairness". — [SPARF App. B.2](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **Gaussian Splatting on the Move:**
  - A "translational and angular pose noise variant" of synthetic scenes; magnitude not given.
  - Splatfacto 13.97–20.95 dB vs their method 24.03–36.30 dB (Section 1).
  - Factory "converged to a local minimum".
  - Evaluation frames are pose-optimised with fixed Gaussians. — [GS on the Move](https://arxiv.org/html/2403.13327v3)

**gsplat strict harness [code]**
- `pose_noise: float = 0.0`, documented as "Add noise to camera extrinsics. This is only to test the camera pose optimization."
- Noise is injected only in `train()` (`camtoworlds = self.pose_perturb(camtoworlds, image_ids)`) via `pose_perturb.random_init(cfg.pose_noise)`. The training loop logs `pose_err = F.l1_loss(camtoworlds_gt, camtoworlds)`.
- `eval()` renders `camtoworlds = data["camtoworld"]` with no `pose_adjust`, no `pose_perturb` and no alignment.
- The eval-only checkpoint path does not load `pose_adjust`. — [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py)
- The gsplat paper's App. A.2 "Pose optimization" gives only gradient equations, and no table has a pose-optimisation row. — [gsplat paper](https://arxiv.org/html/2409.06765)

**Practitioner evidence (nerfstudio #2891, the Splatfacto camera-optimisation change)**
- **PR author's synthetic pose-noise test** (qualitative): without pose optimisation it "Looks terrible", with SO3xR3 it "Looks great".
- **Community observations:**
  - On two COLMAP datasets, PSNR dropped after about 3k iterations once pose optimisation took effect.
  - With ARKit poses, small errors were corrected but large ones were not, even after tuning.
  - With optimised poses, evaluation results were worse than with no pose optimisation, even though training PSNR rose.
- **PR author on why:**
  - Tripod benchmark data needs no further pose optimisation: "If pose optimization is enabled it easily decreases quality".
  - Evaluation poses would also need optimising, since "most of the error in, e.g., PSNR is caused by just 'misaligned' evaluation images".
  - Iterations spent on poses are taken away from the model, and a two-pass approach can fix this.
  - If evaluation images are used in training, results "are overly optimistic".
- **Maintainer's validation protocol:** optimise poses on all frames, retrain with the extracted poses, and compare on held-out images. Using all images in the first step makes validation "biased". — [nerfstudio #2891](https://github.com/nerfstudio-project/nerfstudio/issues/2891)

**nerfstudio #2863 (camera optimisation with Splatfacto on a driving dataset)**
- Reporter: "I tested camera opt with splatfacto, but not really improvement" (Nerfacto did improve).
- A maintainer: "I don't think camera opt would work with gaussian splatting by just back propagating gradients". The same maintainer called it "not a robust technique, one has to use it with cautions": because 3DGS optimises per image, the gradient does not capture cross-frame consistency.
- A user reported that poses exported from a pose-optimised Nerfacto trained worse without pose optimisation. Nerfacto and Nerfacto-big optimised poses differed by about 0.1–0.2 (units not given). — [nerfstudio #2863](https://github.com/nerfstudio-project/nerfstudio/issues/2863)

**Frozen vs refined on real data (TTO-scored)**
- LocalRF on Tanks and Temples: COLMAP fixed 22.40 vs refined 22.85 dB. — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
- Nerfacto: 20.93 vs 20.99 dB. — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
- CamP on Mip-NeRF 360: 28.27 vs up to 28.86 dB. — [CamP](https://arxiv.org/html/2308.10902v2)

**Search-level leads only (protocols not verified)**
- EF-3DGS (Gaussian pose noise at several levels): the method without pose optimisation "exhibits a drastic performance degradation". — [EF-3DGS](https://arxiv.org/pdf/2410.15392)
- CF-Splat reports degradation vs pose noise relative to 3DGS. — [CF-Splat](https://arxiv.org/pdf/2610.22108)
- Self-Calibrating GS tests noise up to σ = 0.3 and says a competitor falls into local minima. — [Self-Calibrating GS](https://arxiv.org/pdf/2502.09563)

### Inferences
- **The strict-protocol pose-noise comparison the project runs appears to be unpublished.** The nearest ready-made harness (gsplat `pose_noise`) is strict by construction. This is a contribution point, and it means the project's frozen / joint / pre-corrected effect sizes have no external benchmark to agree or disagree with.
- **What should survive the protocol change:**
  - Under heavy noise, joint refinement's advantage over frozen poses (≈ 10–20 dB with TTO) is far larger than any plausible gauge penalty. Its sign should survive the strict protocol, though the size will shrink.
  - On clean or near-clean data, TTO-measured gains (≤ 1.2 dB) are no larger than the project's 0.93–3.09 dB gauge penalty. The sign can flip, which is what nerfstudio users reported informally.
- **Pre-corrected-then-frozen has no gauge problem at evaluation if the pre-correction keeps the input frame.** The nerfstudio two-pass suggestion is one example; the project's Robust is another.

### Gaps
- **No published numbers for two-pass vs joint refinement under a strict protocol.** NoPe-NeRF's "Ours-r" (retrain with fixed learned poses) numbers were not extracted.
- **Protocols and numbers for EF-3DGS, CF-Splat and Self-Calibrating GS were not verified** (search snippets only).
- **Noise magnitudes for GS on the Move are not given.** Whether its Splatfacto baseline also received TTO is unknown.

---

## 5. GT-free ways to re-anchor a reconstruction to the reference frame (align optimised poses back to the input poses by Sim(3)/SE(3), anchor frames, priors): how much do they recover, and is re-anchoring legitimate under a strict protocol?

### Takeaway
- **Published evaluation anchors use ground truth or test images.** They are GT Sim(3) of all training cameras (BARF, NeRF--, SPARF), one GT pose (SplaTAM's first frame), or the test image itself (TTO).
- **GT-free anchors appear only inside methods:** a fixed first camera, priors toward the initial poses, rigid map re-anchoring after pose-graph updates, and co-registration of test images (ACE0).
- **I found no paper that reports a GT-free post-hoc rigid re-anchoring of a jointly refined radiance field to its input poses**, so the project's +0.93 to +3.09 dB has no published comparison.
- **Re-anchoring is legitimate under the strict protocol, provided four conditions hold:**
  - it uses only training inputs (input poses, optimised poses), never test images or GT;
  - it is fixed before scoring;
  - it is applied by one rule to all methods;
  - it is reported next to the raw number.
- **Why it differs in kind from TTO:** TTO uses the test image and also absorbs non-gauge error.

### Cited Findings
**GT-using alignment in published evaluation**
- **NoPe-NeRF "Sim(3) + no opt."** aligns test poses to COLMAP with no TTO: 17.24 / 14.68 / 11.28 / 10.68 dB for NoPe-NeRF / BARF / NeRFmm / SC-NeRF. That is 15–21 dB below the TTO protocol (Section 1). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **SplaTAM ScanNet++** uses one GT pose: "we use the ground-truth pose of the novel view to align it with the origin of the SLAM map, i.e., the first SLAM frame". — [SplaTAM](https://arxiv.org/html/2312.02126)
- **SPARF** found Umeyama "very unstable" with fewer than nine views and searched over camera pairs for the Sim(3) with the "lowest average camera alignment error". — [SPARF](https://ar5iv.labs.arxiv.org/html/2211.11738)
- **CamP** dropped Procrustes because it "only takes into account the camera positions". — [CamP](https://arxiv.org/html/2308.10902v2)

**GT-free anchors inside methods**
- **First camera fixed:** MonoGS [code] ([slam_backend.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/slam_backend.py)); SplaTAM identity ([SplaTAM](https://arxiv.org/html/2312.02126)); NoPoSplat first input view ([NoPoSplat](https://arxiv.org/html/2410.24207)); MASt3R-SLAM (B).
- **Priors toward the input poses:** the nerfstudio penalty (earlier notes); gsplat weight decay 1e-6 ([simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py)); the GS-on-the-Move l2 penalty, which "will fix this gauge invariance" but "leaves room for small perturbations" ([GS on the Move](https://arxiv.org/html/2403.13327v3)).
- **Rigid or keyframe-anchored re-anchoring of the map after pose updates** (already in B):
  - LoopSplat transforms submaps rigidly.
  - GLORIE-SLAM deformation on Replica: 25.52 → 30.89 dB.
  - Splat-SLAM deformation on ScanNet: 27.95 → 29.58 dB.
- **Co-registration instead of alignment:** ACE0 estimates poses for train and test images together. It argues that comparing against estimated "ground truth" is itself problematic: "Comparing poses on these datasets is problematic, as our pseudo ground truth is estimated rather than measured." — [ACE0](https://arxiv.org/html/2404.14351)
- **First-N-frames alignment** is a standard option in trajectory tooling (`align_num_frames`). — [rpg_trajectory_evaluation](https://github.com/uzh-rpg/rpg_trajectory_evaluation)

**Evidence on why TTO-style alignment is a different kind of step**
- **nerfstudio #2891:** using evaluation images in training gives results that "are overly optimistic". The proposed remedy was to optimise evaluation poses with fixed Gaussians. A maintainer called metrics after training on all images "biased". — [nerfstudio #2891](https://github.com/nerfstudio-project/nerfstudio/issues/2891)
- **NoPoSplat:** EPA "is solely for evaluation purposes and is not required" in applications. — [NoPoSplat](https://arxiv.org/html/2410.24207)
- **Aligning Misaligned:** TTO is "inherently … ill-posed" and leaves methods at "an arbitrary local optimum". Proper alignment changed Flash3D by +7.52 dB on RE10K. — [Aligning Misaligned](https://arxiv.org/html/2610.38349)
- **NerfBaselines:** fitting per-image parameters on the full test image (P2) adds +1.40 to +3.86 dB and reorders methods. — [NerfBaselines](https://arxiv.org/html/2406.17345)
- **NoPe-NeRF Table 8:** TTO results depend strongly on initialisation. NoPe-NeRF scores 13.38 dB from identity vs 32.47 dB from the nearest training pose. — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)

**Project data (for scale)**
- GT-free whole-map rigid re-anchoring of NF gives +0.93 to +3.09 dB on four core conditions, and camera-centre RMSE improves by 0.66–1.27 cm.
- On fr1 Clean, NF's unaligned centre RMSE is 1.97–2.07 cm vs aligned ATE 1.12–1.13 cm. — [trust-mask report](<F:/ETH/Vision Algorithm/scripts-and-results/reports/3DGS trust region 可行性.md>), citing [results.md](<F:/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v3-direct/docs/results.md>)

### Inferences
- **Legitimacy test (information flow).** A re-anchoring transform computed from the training cameras' input poses and the model's own optimised training poses uses nothing a deployed system would lack. It uses no test images, no test poses and no GT.
  - **It is the post-hoc form of gauge fixing.** It is equivalent in accuracy to anchoring during training (Zhang et al.) and to standard SLAM practice (a fixed first camera). It therefore belongs to the method, not the evaluation.
  - **Contrast with the other options:** TTO uses the test image; GT Sim(3) uses GT training poses; SplaTAM-style uses one GT pose.
  - **Reporting rules:**
    - name it as a method variant (e.g. "NF + re-anchor");
    - fix the rule before scoring;
    - apply the same rule to every method (it is a no-op when poses do not move, e.g. Frozen);
    - always report the raw strict number alongside.
- **What it can recover.** Only the pure-gauge component. TTO also absorbs per-view non-rigid error and wrong intrinsics, which is why TTO gains in the literature (+11 to +21 dB) dwarf re-anchoring gains (+0.9 to +3.1 dB, project). The remainder after re-anchoring is a real model or trajectory defect that the strict protocol rightly charges.
- **Design choices for the re-anchor (my recommendations):**
  - **Fit full poses, not positions only.** Use rotation and translation (e.g. chordal-mean rotation plus centroid, or SE(3) on poses). CamP's objection to Procrustes, and nearly linear desk trajectories, make positions-only fits weak for rotations about the trajectory's main axis.
  - **Use SE(3) for RGB-D, with Sim(3) as a sensitivity check.**
  - **Fit robustly (e.g. Huber).** A few cameras can move a lot.
  - **Prefer all frames over first-N frames.** It averages noise.
- **Noisy inputs.** Under perturbed input poses, the re-anchor aligns to the noisy input frame.
  - For zero-mean, independent per-frame noise, the anchor error shrinks roughly as σ/√N. For example, 7.34° RMS rotation noise over 200–600 training frames gives roughly 0.5–0.3°. This is an illustrative calculation, not measured.
  - For drift- or scale-type perturbations, the anchor inherits the systematic bias. Frozen inherits the same bias, so the comparison stays fair.

### Gaps
- **No published external benchmark for GT-free post-hoc re-anchoring** of a jointly pose-optimised NeRF/3DGS to its input poses, either as an evaluation step or as a method step, and no reported recovery outside this project.
- **No quantitative study found of positions-only vs full-pose alignment, or of all-frames vs first-N-frames anchoring,** for rendering metrics.

---

## 6. Which published conclusions would still hold under the strict protocol (held-out views rendered at their given reference poses; no TTO; no alignment)?

### Takeaway
**Likely to survive:**
- gauge-invariant trajectory-shape claims (aligned ATE / rotation / translation errors);
- claims already measured at given or co-registered poses without TTO (ACE0's rankings, SplaTAM's ScanNet++ novel views, the Nerfstudio paper's Mip-NeRF 360 comparison without pose optimisation, LocalRF's COLMAP-fixed rows);
- large-margin orderings (NoPe-NeRF > BARF > NeRFmm > SC-NeRF holds even under Sim(3) + no TTO).

**Not transferable:**
- absolute held-out PSNR of pose-free or pose-refining methods (TTO inflates it by 11–21 dB);
- orderings separated by less than about 2 dB under TTO;
- the claim that joint pose refinement improves real-capture quality (measured gains of 0.06–1.2 dB are no larger than the gauge penalty the project observed);
- GS-SLAM rendering claims measured on training or keyframe views (held-out drops are 2.5–6.3 dB).

### Cited Findings
- **TTO inflation and ranking instability:** NoPe-NeRF Table 8 (Section 1), and Robust GS 14.82 → 25.85 dB (already in B). — [NoPe-NeRF](https://ar5iv.labs.arxiv.org/html/2212.07388)
- **Real-data refinement gains under TTO:**
  - Nerfacto +0.06 dB. — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
  - CamP −0.67 to +0.59 dB. — [CamP](https://arxiv.org/html/2308.10902v2)
  - GS on the Move +1.15 dB. — [GS on the Move](https://arxiv.org/html/2403.13327v3)
  - LocalRF +0.45 dB (COLMAP refined vs fixed; the text read states TTO only for the self-calibrated setting). — [LocalRF](https://ar5iv.labs.arxiv.org/html/2303.13791)
  - Robust GS "+pose" +0.79 dB on ScanNet++ (23.08 → 23.87, already in B).
- **Heavy-noise refinement gains under TTO:** CamP +9.6 to +9.7 dB (Perturbed-360) and +13.4 dB (Perturbed-Synthetic); GS on the Move +8.9 to +19.6 dB. — [CamP](https://arxiv.org/html/2308.10902v2); [GS on the Move](https://arxiv.org/html/2403.13327v3)
- **Practitioner statement:** on tripod data pose optimisation "easily decreases quality" without evaluation-pose optimisation, and most PSNR error is "misaligned" evaluation images. — [nerfstudio #2891](https://github.com/nerfstudio-project/nerfstudio/issues/2891)
- **Strict-like protocols already in the literature:**
  - ACE0 (co-registered test poses, no TTO). — [ACE0](https://arxiv.org/html/2404.14351)
  - SplaTAM ScanNet++ (GT poses anchored at the first frame). — [SplaTAM](https://arxiv.org/html/2312.02126)
  - Nerfstudio's Mip-NeRF 360 comparison "does not include camera pose optimization". — [Nerfstudio](https://ar5iv.labs.arxiv.org/html/2302.04264)
- **The toolchain's own evaluation is strict:** nerfstudio v1.1.5 Splatfacto and gsplat render evaluation cameras at their given poses. — [splatfacto.py v1.1.5](https://raw.githubusercontent.com/nerfstudio-project/nerfstudio/v1.1.5/nerfstudio/models/splatfacto.py); [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/main/examples/simple_trainer.py)
- **Held-out vs training-view gaps in SLAM-style evaluation:** SplaTAM −3.57 dB, 3DGS with GT poses −6.33 dB (S.2), SLAM&Render −3.2 to −4.7 dB. — [SplaTAM](https://arxiv.org/html/2312.02126); [SLAM&Render](https://arxiv.org/html/2504.13713v4)

### Inferences

| Published claim | Measured under | Under the strict protocol | Why |
|---|---|---|---|
| Aligned pose accuracy (ATE after Sim(3)/SE(3), rotation/translation error after Procrustes): BARF, GARF, SPARF, NeRF--, NoPe-NeRF, SLAM ATE | gauge removed by alignment | Survives as a statement about trajectory shape, but does not predict strict PSNR | The global offset is removed by construction. Project NF on fr1 Clean: aligned 1.12–1.13 cm vs unaligned 1.97–2.07 cm. |
| Joint refinement recovers heavy synthetic pose noise (CamP Perturbed-360 reaches 28.22 vs 28.27 noise-free; GS on the Move +9 to +20 dB) | TTO | Sign likely survives, size shrinks | The benefit (≈ 10 dB) far exceeds a cm-level gauge penalty. Residual drift is still charged, and no strict data exist. |
| Joint refinement helps on real, well-posed captures (+0.06 to +1.2 dB) | TTO | Not guaranteed; sign can flip | The gains are no larger than the 0.93–3.09 dB gauge penalty the project measured. Practitioners report decreases on tripod data. |
| Pose-free methods reach ~30–32 dB held-out PSNR (NoPe-NeRF, BARF, NeRFmm, SC-NeRF on ScanNet; CF-3DGS; InstantSplat) | TTO from neighbour init | Does not transfer; undefined without an anchor | With Sim(3) + no TTO the same models score 10.7–17.2 dB. |
| NoPe-NeRF > BARF > NeRFmm > SC-NeRF | Neighbour + opt (spread 1.88 dB) | Survives under Sim(3) + no opt (17.24 > 14.68 > 11.28 > 10.68) | A large margin appears once TTO stops compressing differences. |
| Small-margin rankings (< ~2 dB) among pose-refining / pose-free methods | TTO | Not informative | Rankings reverse with the TTO initialisation (Identity + opt). |
| GS-SLAM rendering comparisons on training or keyframe views (e.g. LoopSplat 22.72 vs SplaTAM 22.80 dB on TUM, in B) | training views | Do not transfer | Held-out drops are 2.5–6.3 dB, overfitting is visible on independent trajectories, and tracked-pose non-keyframes are TTO-like. |
| SplaTAM > Point-SLAM on ScanNet++ novel views (24.41 vs 11.91 dB) | GT poses anchored at the first frame | Survives (already strict-like) | – |
| ACE0 ordering on Mip-NeRF 360 (COLMAP 24.7 > ACE0 22.9 ≫ NoPe-NeRF 13.5 ≈ DROID 12.9 ≈ BARF 12.8) | co-registered poses, no TTO | Survives (already strict-like within each method's frame) | It contrasts sharply with the TTO-based self-reports of BARF and NoPe-NeRF, though on different datasets. |
| Robust GS "+pose" ablation (+0.79 dB) | 1000-step TTO | Unknown and doubtful | The authors themselves note gauge drift. |

- **Implication for the project report.** "Our joint-refinement baseline underperforms" is not in conflict with the literature. The literature almost never measures what the strict protocol measures. The strict protocol is also the native evaluation of the project's own toolchain. The fair framing is:
  - the strict number, which is what a user who renders at given poses would get;
  - plus a GT-free re-anchored number, which is the method with its gauge fixed;
  - with TTO numbers, if shown at all, labelled as a third, more lenient protocol.

### Gaps
- **No published paper re-evaluates a jointly pose-refined radiance field under the strict protocol**, so every "would survive" verdict above is my inference from protocol mechanics and the few side-by-side tables.
- **No strict-protocol numbers exist for the project's scenes** (TUM fr1/desk, fr3/long_office_household) for any external method.
