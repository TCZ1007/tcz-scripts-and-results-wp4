# B — Depth-assisted (RGB-D) pose correction before or during NeRF / 3DGS / neural-implicit mapping: quantitative results, and reference trajectory accuracy on TUM fr1/desk and fr3/long_office_household

How this was compiled (read before using the numbers):
- Fetched in this session: Neural RGB-D (ar5iv), the GO-Surf supplementary (ar5iv) and project page, Efficient Implicit Neural Reconstruction Using LiDAR (ar5iv), BID-NeRF, SplaTAM, Compact 3DGS SLAM v1, Scene Coordinate Reconstruction Priors v1, the Xu et al. perturbation benchmark (ar5iv, first 100k characters), CorrGS / Robust-Ego3D (first 100k characters), VarSplat, Facet-SLAM and GauS-SLAM (arXiv HTML), 2DGS-SLAM (PDF converted with pdftotext), the MonoGS evaluation code and the TUM tools page. Pages were read through a summarising fetch tool; tables flagged "garbled" below could not be read cleanly.
- Values marked **(earlier note)** were collected and cross-checked in earlier project research notes ([C_global_optimisation_in_slam.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/位姿图加回环处理漂移/C_global_optimisation_in_slam.md>), [A_loop_detection_rgbd.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/位姿图加回环处理漂移/A_loop_detection_rgbd.md>), [B_alternating_tracking_mapping.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/B_alternating_tracking_mapping.md>), [A_joint_optimization.md](<F:/ETH/Vision Algorithm/scripts-and-results/research_notes/先修位姿联合优化还是交替/A_joint_optimization.md>)). I repeat the primary-source link but did not re-fetch them.
- **Project data** = numbers from the task brief or from the project's earlier report ([先修位姿联合优化还是交替.md](<F:/ETH/Vision Algorithm/scripts-and-results/reports/先修位姿联合优化还是交替.md>)), for comparison only.
- Units are cm and degrees unless stated. "Aligned" means the estimated trajectory was fitted to ground truth (SE(3) or Sim(3)) before the error was computed. "fr3/office" in the papers is freiburg3_long_office_household (earlier note).
- The earlier report's TUM table already holds SplaTAM, Gaussian-SLAM, MonoGS, Photo-SLAM, GS-ICP SLAM, Splat-SLAM, GLORIE-SLAM, ORB-SLAM2 and BAD SLAM. Section 3 extends it and does not repeat those rows except as anchors.

## 1. How much do depth-assisted joint refinement and geometric pre-correction reduce pose error, and how much do maps improve?

### Takeaway
Depth-assisted joint refinement inside neural RGB-D reconstruction has only been shown from small starting errors: BundleFusion-quality poses (3.3 cm / 0.57°) or injected noise of at most 3 cm / 3°. From there it brings camera error down to 1.4–2.1 cm / 0.14° on synthetic scenes, which is 36–57 % less position error and about 75 % less rotation error. Chamfer-ℓ1 improves by 10 % (Neural RGB-D) to 49 % (a LiDAR-depth implicit reconstruction with about ±2.9° / ±10 cm uniform noise). No paper in this family reports held-out PSNR. I found no injected-noise experiment at the project's 4–7° / 7–13 cm level. On real ScanNet the refinement of BundleFusion poses is shown only qualitatively, because ScanNet's "ground truth" is itself BundleFusion output.

### Cited Findings

**Table 1. Depth-assisted pose refinement with numbers**

| Study (venue) | Data and depth | Start poses / injected noise | Pose error after | Map-quality change | Protocol notes | Source |
|---|---|---|---|---|---|---|
| Neural RGB-D (CVPR 2022) | 10 synthetic indoor scenes, RGB-D, SDF + colour | BundleFusion 0.033 m / 0.571°. COLMAP on the same scenes: 0.038 m / 0.692° | 0.021 m / 0.144° (Table 2) | Without → with pose optimisation: C-ℓ1 0.049 → 0.044, IoU 0.655 → 0.747, NC 0.908 → 0.918, F-score 0.868 → 0.924 (Table 1) | Error definition and alignment not stated; no PSNR | [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532) |
| Neural RGB-D noise sweep | "whiteroom", Gaussian noise on each camera's position and direction | std up to ≥ 10 cm | "The pose refinement is robust up to a noise level of 3 cm and 3°" | Reconstruction "robust to camera position and orientation errors of up to 5 cm and 5°"; at ≥ 10 cm std "some cameras are initially positioned inside geometry, preventing our method from refining their position" | Figures 9–10 only, no table | [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532) |
| GO-Surf (3DV 2022) | Same 10 synthetic scenes, RGB-D feature grid | Same BundleFusion poses (per-scene values identical to Neural RGB-D's) | Per scene 0.005–0.026 / 0.085–0.205; my mean 0.0141 / 0.142° | No with/without-pose ablation | Supplementary Tables 1–2. Units are not printed, but the BundleFusion and NeuralRGBD columns reproduce Neural RGB-D's m / ° averages | [GO-Surf supplementary](https://ar5iv.labs.arxiv.org/html/2206.14735) |
| Efficient Implicit Neural Reconstruction Using LiDAR (ICRA 2023) | 8 Replica scenes; simulated sparse LiDAR, 15,000 points per frame sampled from GT depth | GT plus uniform noise: rotation U(−0.05, 0.05) "radius" (presumably rad, i.e. ±2.9°), translation U(−0.1, 0.1) m | Not reported (Fig. 8 qualitative) | Without → with pose refinement: Replica C-ℓ1 0.049 → 0.025, F-score 0.693 → 0.934; 9-Synthetic C-ℓ1 0.044 → 0.030, F 0.553 → 0.920 (Table III) | No PSNR | [Yan et al.](https://ar5iv.labs.arxiv.org/html/2302.14363) |

**Neural RGB-D, details**
- Per-scene position / rotation error (m / °), BundleFusion → COLMAP → Neural RGB-D:
  - Breakfast room 0.037/0.697 → 0.009/0.210 → 0.007/0.135
  - Green room 0.027/0.546 → 0.014/0.227 → 0.012/0.104
  - Grey-white room 0.056/1.891 → 0.029/0.296 → 0.014/0.146
  - ICL living room 0.022/0.382 → 0.029/0.836 → 0.007/0.109
  - Kitchen 1 0.038/0.327 → 0.103/0.941 → 0.030/0.114
  - Kitchen 2 0.050/0.566 → 0.043/1.154 → 0.083/0.450
  - Morning apartment 0.008/0.165 → 0.017/0.380 → 0.005/0.093
  - Staircase 0.039/0.643 → 0.043/0.305 → 0.016/0.123
  - Thin geometry 0.009/0.126 → 0.079/2.400 → 0.010/0.037
  - White room 0.045/0.375 → 0.018/0.167 → 0.028/0.133
  - Source: [Neural RGB-D, Appendix Tables 8–9](https://ar5iv.labs.arxiv.org/html/2104.04532)
- My check of those per-scene values: their means are 0.0331 m / 0.572° (BundleFusion) and 0.0212 m / 0.1444° (Neural RGB-D), which match Table 2. Position improves in 8 of 10 scenes and rotation in 10 of 10.
- Refinement is not uniformly positive. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
  - Kitchen 2 position gets worse (0.050 → 0.083 m) while rotation improves.
  - Morning apartment has a higher IoU without pose optimisation (0.787 vs 0.716).
- How poses are optimised: Euler angles plus a translation vector per frame, in the same objective as the network. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
  - Loss weights: colour λ1 = 0.1, free-space λ2 = 10, truncated SDF λ3 = 6×10³ against observed depth.
- ScanNet: poses are initialised from BundleFusion, i.e. the original ScanNet reconstructions. Joint optimisation "leads to substantially reduced misalignment artifacts". This is shown only qualitatively (Fig. 3, scenes 2, 5, 12 and 50), with no metrics. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
- Rendering: there is no PSNR or other image metric; Appendix E has only a brief qualitative look at view synthesis. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)

**GO-Surf, details**
- Per-scene position / rotation, BundleFusion → GO-Surf. — [GO-Surf supplementary](https://ar5iv.labs.arxiv.org/html/2206.14735)
  - Complete kitchen 0.050/0.566 → 0.017/0.137 (Neural RGB-D: 0.083/0.450)
  - Kitchen 0.038/0.327 → 0.026/0.145
  - Breakfast room 0.037/0.697 → 0.009/0.137
  - Morning apartment 0.008/0.165 → 0.005/0.101
  - Grey white room 0.056/1.891 → 0.013/0.205
  - White room 0.045/0.375 → 0.024/0.157
  - Green room 0.027/0.546 → 0.014/0.085
  - Staircase 0.039/0.643 → 0.015/0.144
  - Thin geometry 0.009/0.126 → 0.011/0.146
  - ICL living room 0.022/0.382 → 0.007/0.167
- Treat these per-scene values as approximate. — [GO-Surf supplementary](https://ar5iv.labs.arxiv.org/html/2206.14735) vs [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
  - In the same extraction the COLMAP column disagrees with Neural RGB-D's own COLMAP values, e.g. "Complete kitchen" 0.009/0.210 vs 0.043/1.154.
  - One NeuralRGBD entry also differs: White room rotation 0.146 vs 0.133.
- Neither the supplementary nor the project page says how GO-Surf initialises or optimises poses. The project page mentions only that sequential mapping runs "with GT camera poses". — [GO-Surf project page](https://jingwenwang95.github.io/go_surf/)
- A search-engine summary of the main PDF says GO-Surf takes BundleFusion poses as initialisation, refines them, and beats NeuralRGB-D in translation and rotation error. I did not verify this in the full text. — [GO-Surf PDF](https://arxiv.org/pdf/2206.14735)

**ScanNet's reference poses are BundleFusion output**
- 2DGS-SLAM notes that ScanNet's ground truth is "generated by BundleFusion [11] rather than a high-precision motion capture system". — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
- Scene Coordinate Reconstruction Priors measures ScanNet pose errors against pseudo-GT that "comes with the dataset, estimated by BundleFusion". — [SCR priors](https://arxiv.org/html/2510.12387v1)

**Classical geometric RGB-D pipelines: pose gains from their own ablations (earlier note)**
- **BundleFusion** (fr1/desk / fr3/office): sparse only 1.9 / 2.9 → sparse + local dense 1.7 / 2.8 → full global sparse + dense 1.6 / 2.2. — [BundleFusion Table 4](https://arxiv.org/abs/1604.01093)
- **ElasticFusion**: frame-to-model tracking only 2.2 / 2.5 → full 2.0 / 1.7. — [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf)
- **BAD SLAM**: fixed factory intrinsics 3.6 / 2.5 → 1.7 / 1.7 with intrinsics and depth-deformation calibration. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
  - The offline variant never skips BA iterations and runs 25 extra BA iterations; it "performs slightly better than the real-time settings".
- **DVO-SLAM**, fr1/desk RPE drift: frame-to-frame 0.036 → frame-to-keyframe 0.030 → with pose-graph optimisation 0.024 m/s. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
  - Average ATE over the fr1 sequences: 0.19 m frame-to-frame vs 0.07 m with keyframes and pose-graph optimisation.
- **RTG-SLAM**, fr1/desk: ICP front end alone 5.39 cm → 1.66 cm with its ORB-style back end. — [RTG-SLAM](https://arxiv.org/html/2404.19706)
- **Redwood** (Choi et al. 2015: offline, geometry-only fragments plus a robust pose graph): 2.7 / 3.0 cm. It fails on fr3/nst (192.9 cm). — [BundleFusion Table 4](https://arxiv.org/abs/1604.01093)
- **KinFu** (pure frame-to-model ICP): 5.7 cm on fr1/desk, 42.0 cm on fr1/desk2. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)

**Map gains when geometric poses feed a separate map (earlier note)**
- **MonoGS's TUM table**: ORB-SLAM poses plus offline 3DGS give 25.12 dB; MonoGS itself (windowed joint pose + map) gives 21.89 dB. Neither uses SH, and both are scored on every fifth non-keyframe at estimated poses. — [MonoGS](https://arxiv.org/html/2312.06741)
- **LightSplat on fr1/desk** (rendering protocol not recorded) — [LightSplat](https://arxiv.org/abs/2609.07274):
  - without loop closure: 6.54 cm, 18.6 dB;
  - with loop closure: 2.70 cm, 20.9 dB;
  - loop closure plus map refinement: 2.02 cm, 21.7 dB.
- **HI-SLAM2** (monocular): offline joint pose + map refinement moves Replica ATE 0.32 → 0.26 cm and PSNR 37.25 → 38.71 dB. — [HI-SLAM2](https://arxiv.org/abs/2411.17982)
- **Real-data caution** (preprint, RGB-only BA): on 15 ScanNet++ rooms, COLMAP triangulate-then-BA seeded with ARKit priors made all 15 worse (0.55° → 0.74°). — [Kyriazis 2026](https://arxiv.org/abs/2608.21008)

### Inferences
- **Every depth-assisted joint-refinement result found starts inside about 3 cm / 3°.**
  - That is either BundleFusion-quality input or Neural RGB-D's stated basin.
  - In the project (project data), the Mixed level (2° + 3 cm per frame) sits at the edge of that basin.
  - Rotation jitter (7.34° / 4.44° RMS) and translation jitter (7.46 / 12.6 cm RMS) are 1.5–4× beyond it.
- **The LiDAR study's noise is the only injected level found in the same range as the project's translation jitter.**
  - Its uniform noise would be about 2.9° / 10 cm RMS if applied independently to each of three components. This is my arithmetic and that per-component reading is an assumption.
  - It reports reconstruction metrics only.
- **On a good start, depth-assisted joint refinement removes about 36–57 % of position error and about 75 % of rotation error** (synthetic scenes, Neural RGB-D and GO-Surf).
- **The project's correction belongs to a different family.** It does not start a local optimiser from the input pose. Relative poses come from SIFT matches lifted by depth, and the input enters only as a prior. The literature equivalent is the geometric front-end family (BundleFusion, ORB-SLAM, Redwood), not Neural RGB-D- or GO-Surf-style joint refinement.
- **Map gains in this family are reported only as geometry.** Chamfer-ℓ1 improves by 10–49 % and F-score by 0.06–0.24; no held-out PSNR is reported. The project's metric, the share of the PSNR loss recovered, has no published counterpart.
- **On ScanNet, refined poses can only be scored against BundleFusion itself.** Papers therefore fall back on qualitative misalignment (Neural RGB-D) or NVS PSNR as a proxy (SCR priors, §2).

### Gaps
- I found no paper that injects several degrees or about 10 cm of per-frame i.i.d. noise into RGB-D inputs and reports both the corrected pose error and held-out PSNR.
- I did not read GO-Surf's main-text description of pose refinement. Its numbers come from a supplementary extraction with one inconsistent column.
- BundleSDF was not researched. It is object-level, and its ADD/ADD-S metrics are not comparable with scene camera errors.
- Open3D's reconstruction system and coloured ICP (Park et al., ICCV 2017): the paper PDF returned HTTP 403, and I found no TUM numbers for Open3D's pipeline. The closest is Redwood (Choi 2015) at 2.7 / 3.0 cm. That Open3D builds on Choi 2015 is background knowledge, not verified here.
- "Splat-based 3D Scene Reconstruction with Extreme Motion-blur" (arXiv 2607.16926) fits the topic but gave no numbers on its abstract page. It aligns consecutive RGB-D frames "through optical flow and ICP, then refines camera poses and 3D geometry by adjusting Gaussian positions for optimal depth alignment". — [abstract](https://arxiv.org/abs/2607.16926)
- Neural RGB-D's per-noise-level errors exist only in figures.

## 2. Depth-assisted versus RGB-only pose refinement in the same setup

### Takeaway
Almost every same-setup ablation found shows that adding depth to a photometric or feature term improves pose accuracy, typically 1.5–5×, and that depth alone fails. The exceptions are DVO on textured scenes and MonoGS on fr2/xyz, and the effect on held-out PSNR is small.
- **SplaTAM** (Replica): 1.38 → 0.27 cm; depth only 86 cm.
- **MonoGS**: fr1/desk 2.39 → 1.50 cm, fr3/office 4.98 → 1.49 cm.
- **BID-NeRF**: converged tests 25 → 87.5 %.
- **ACE0 with an RGB-D prior** (ScanNet): ATE 26.6 → 18.3 cm, but splatfacto PSNR only +0.4 / +0.6 dB.
- **Exceptions**:
  - DVO's RGB-only odometry is the most accurate on scenes with both structure and texture.
  - MonoGS without depth is better on fr2/xyz.
  - A naive way of adding depth (DSAC* loss in ACE0) made ACE0 worse.

### Cited Findings

**Table 2. Same-setup ablations**

| Study | Setting | RGB only | RGB + depth | Depth only | Source |
|---|---|---|---|---|---|
| SplaTAM (CVPR 2024), Table 4 | Replica Room 0, frame-to-model 3DGS tracking and mapping | ATE 1.38 cm, depth L1 12.58 cm, PSNR 31.30 dB | ATE 0.27 cm, depth L1 0.49 cm, PSNR 32.81 dB | ATE 86.03 cm: "With only depth our method completely fails to track" | [SplaTAM](https://arxiv.org/html/2312.02126) |
| MonoGS, RGB-D tracking with / without the depth term (earlier note) | TUM fr1/desk, fr2/xyz, fr3/office | 2.39 / 0.62 / 4.98 cm | 1.50 / 1.44 / 1.49 cm | — | [MonoGS](https://arxiv.org/html/2312.06741) |
| BID-NeRF (arXiv 2023), Table 1 | Blender objects, iNeRF-style localisation against a trained NeRF; initial translation 0.5–1.2 m, rotation < 45°; success = translation error cut to ≤ 10 % of initial; 1000 steps × 2048 rays | 25 % converged (fine model), 75 % (coarse) | 87.5 % (fine), 95.83 % (coarse) | — | [BID-NeRF](https://arxiv.org/html/2310.03563v1) |
| Scene Coordinate Reconstruction Priors (ICCV 2025), Table 1 | ScanNet; ACE0 from unposed images; errors vs BundleFusion pseudo-GT after least-squares alignment; Splatfacto PSNR on held-out 1/7 and 60/60 splits | ACE0: registration 98.1 %, ATE/RPE 26.6 / 4.0 cm, median 19.7 cm / 9.0°, PSNR 30.2 / 22.3 dB | With Laplace NLL depth prior: 98.9 %, 18.3 / 3.5 cm, 12.8 cm / 4.4°, 30.6 / 22.9 dB. Naive variant (ACE0 + DSAC* loss): 96.2 %, 29.2 / 6.0 cm, 20.9 cm / 5.9°, 30.0 / 21.9 dB | — | [SCR priors](https://arxiv.org/html/2510.12387v1) |
| DVO (IROS 2013), Table I (earlier note) | Translational drift (m/s), structure + texture scenes, near / far | 0.0176 / 0.0170 | 0.0407 / 0.0390 | 0.0677 / 0.0855 | [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) |

**Caveats on Table 2**
- SplaTAM: the checkmark columns of Table 4 were garbled in extraction. Row assignment follows the text, which says colour-only has "more than 5x the error". The colour-only depth L1 of 12.58 cm suggests depth was also removed from mapping. PSNR is on training views. — [SplaTAM](https://arxiv.org/html/2312.02126)
- BID-NeRF: the text's "70 % increase" (25 → 95.83 %) mixes the depth term with the coarse model, so it is not a depth-only number. — [BID-NeRF](https://arxiv.org/html/2310.03563v1)
- SCR priors: the RGB-D rows use measured depth; the RGB rows use none. The paper says the naive variant "performs worse than the default ACE0 on ScanNet". The fetched text did not say whose poses place the held-out frames. — [SCR priors](https://arxiv.org/html/2510.12387v1)
- DVO: combining RGB and depth is best on structure-only or texture-only scenes. The authors say it "performs slightly worse than the RGB-only odometry on the datasets with structure and texture. Nevertheless, it shows a better generalization… The depth term also helps to stabilize the estimate in case of sudden intensity changes due to auto-exposure." — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)

**Other same-setup evidence**
- **Different pipelines on the same synthetic scenes** (not an ablation): COLMAP, RGB SfM, 0.038 m / 0.692° vs BundleFusion, RGB-D, 0.033 m / 0.571°. Per scene, COLMAP is better in position on 5 of 10 scenes and worse on the rest, e.g. Kitchen 1 0.103 vs 0.038 m and Thin geometry 0.079 vs 0.009 m. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
- **BAD SLAM** (earlier note): photometric-only residuals are "much worse", and both residuals together beat depth only. No numbers could be extracted. — [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)
- **MonoGS basin test** (earlier note): adding depth raises the success rate only from 0.79 to 0.82. — [MonoGS](https://arxiv.org/html/2312.06741)
- **Monocular vs RGB-D systems** (gauges differ):
  - GO-SLAM fr1/desk: 1.6 (mono) vs 1.5 cm (RGB-D). — [GO-SLAM](https://arxiv.org/abs/2309.02436)
  - MonoGS fr1/desk / fr3/office: 3.78 / 3.50 (mono) vs 1.50 / 1.49 cm (RGB-D). — [MonoGS](https://arxiv.org/html/2312.06741)
  - MonoGS's evaluation code aligns with `correct_scale=monocular`, i.e. SE(3) for RGB-D and Sim(3) for monocular. — [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py)
- **Compact 3DGS SLAM** (v1 HTML) has no RGB-only or depth-only ablation. — [Compact 3DGS SLAM](https://arxiv.org/html/2403.11247v1)
  - Its only tracking-loss ablation removes the reprojection loss: Replica room0 ATE 0.30 → 0.27 (units not given).
  - TUM: fr1/desk 2.95 cm, fr3/office 4.88 cm.
  - The earlier note's snippet ("Depth-only tracking completely fails…") could not be confirmed in v1.

### Inferences
- **Depth's role is to constrain translation and scale and to stabilise; it does not replace the image term.**
  - With global BA, RGB-only systems come close to RGB-D on fr1/desk (GO-SLAM 1.6 vs 1.5 cm). But their scale error is removed by Sim(3) alignment.
  - Under the project's unaligned protocol, metric depth is the only source of scale. So the RGB-vs-RGB-D gap would be larger there than these tables show.
- **Pose gains turn into small held-out PSNR gains in SCR priors**: ATE −31 % for +0.4 / +0.6 dB, about 0.05–0.07 dB per cm of ATE.
  - This is far below the project's own ~1.3 dB/cm (project data, earlier report).
  - A plausible reason is that their errors are measured against an imperfect pseudo-GT, and their test frames are probably placed in the method's own frame. The latter was not confirmed.
  - So the two sensitivities are not comparable.
- **How depth is added matters.**
  - Naive DSAC*-style depth hurt ACE0.
  - Depth-only tracking fails (SplaTAM).
  - The project's own first-round depth-only BA lost about 2.6 dB (project data).
  - All three point to depth as a complement to correspondence or photometric terms. That is how the project's SIFT-plus-depth design already uses it.

### Gaps
- I found no same-setup ablation of depth vs RGB-only for offline (non-SLAM) refinement of noisy input poses before 3DGS on real RGB-D data.
- BAD SLAM's Figure 5 ablation is a cumulative plot; no per-variant numbers.
- BID-NeRF covers only synthetic objects and gives no final error values.

## 3. Achievable trajectory accuracy on TUM fr1/desk and fr3/long_office_household

### Takeaway
With images and depth alone, the best published systems reach about 1.0–1.7 cm ATE RMSE on these two sequences. Examples: ORB-SLAM2 1.6 / 1.0, GO-SLAM 1.5 / 1.3, MonoGS 1.50 / 1.49, RTG-SLAM 1.66 / 1.13, BAD SLAM 1.7 / 1.7, BundleFusion 1.6 / 2.2.

Gaussian, 2D-Gaussian and triangle-splatting systems from 2025–2026 sit at 1.8–2.1 cm on fr1/desk and 1.5–3.4 cm on fr3/office: GauS-SLAM 1.82 / 1.47, 2DGS-SLAM 1.84 / 1.97, VarSplat 1.80 / 3.36, TS-SLAM 1.77 / 1.83 and Facet-SLAM 2.13 / 2.07.

All numbers are aligned (TUM tool and MonoGS: rigid SE(3)) or alignment-unspecified. They cover the full 30 Hz stream or its keyframes. RPE is almost never reported; DVO-SLAM's fr1/desk drift of 0.024 m/s is the only value found.

### Cited Findings

**Evaluation protocol**
- **TUM tools.** — [TUM tools](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/tools)
  - evaluate_ate.py aligns the trajectories "using singular value decomposition".
  - Its `--scale` is a fixed "scaling factor for the second trajectory (default: 1.0)"; the page does not describe estimating scale.
  - evaluate_rpe.py computes "the error in the relative motion between pairs of timestamps". The default delta unit is seconds, which "is useful for estimating the drift".
- **MonoGS** — [MonoGS eval_utils.py](https://raw.githubusercontent.com/muskie82/MonoGS/main/utils/eval_utils.py):
  - computes ATE with evo using `align_trajectory(..., correct_scale=monocular)`, i.e. SE(3) for RGB-D and Sim(3) for monocular;
  - takes the RMSE of the translation part, on keyframes only;
  - renders every fifth frame, skipping keyframes, at the tracked frame.
- **SplaTAM** does not state its alignment and reports no PSNR on TUM. — [SplaTAM](https://arxiv.org/html/2312.02126)
- **VarSplat** computes ATE "on keyframes", does not state the alignment, and scores TUM rendering on training views ("we evaluate input training views"). — [VarSplat](https://arxiv.org/html/2603.09673)
- **GauS-SLAM** uses the EVO toolkit, alignment not stated. — [GauS-SLAM](https://arxiv.org/html/2505.01934v1)
- **Facet-SLAM** reports "the ATE capped at 30 FPS (camera rate)", alignment not stated. — [Facet-SLAM](https://arxiv.org/html/2611.23935)
- **2DGS-SLAM** uses "the ATE RMSE [74]" (the TUM definition). — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
- **Monocular systems** use scaled alignment, e.g. MASt3R-SLAM (earlier note). — [MASt3R-SLAM](https://arxiv.org/abs/2412.12392)

**Table 3. Extension of the earlier report's TUM table: ATE RMSE (cm), RGB-D input unless marked mono**

| System (year) | Family | Loop closure / global optimisation | fr1/desk | fr3/office | Source | Note |
|---|---|---|---|---|---|---|
| BundleFusion (2017) | sparse SIFT + dense global BA | yes | 1.6 | 2.2 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | earlier note |
| ElasticFusion (2015) | ICP + RGB, surfel deformation | local loops | 2.0 | 1.7 | [ElasticFusion](https://www.roboticsproceedings.org/rss11/p01.pdf) | reruns give 2.53 / 2.52 ([RTG-SLAM](https://arxiv.org/html/2404.19706)) |
| DVO-SLAM (2013) | dense photometric + depth, pose graph | yes | 2.1 | 3.5 | [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) | fr1/desk RPE 0.024 m/s |
| Redwood / Choi et al. (2015) | offline geometric fragments + robust pose graph | yes | 2.7 | 3.0 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | earlier note |
| VoxelHashing | frame-to-model ICP | no | 2.3 | 2.3 | [BundleFusion Table 4](https://arxiv.org/abs/1604.01093) | earlier note |
| Kintinuous | ICP + RGB, deformation | yes | 3.7 | 3.0 | [2DGS-SLAM Table III](https://arxiv.org/abs/2506.00970) | same values in ORB-SLAM2's and ElasticFusion's tables (earlier note) |
| RTAB-Map, ORB2 odometry / F2M odometry | feature / ICP odometry + loop closure | yes | 1.9 / 2.9 | 1.7 / 2.1 | [RTAB-Map Table 6](https://arxiv.org/abs/2403.06341) | 2DGS-SLAM lists 2.9 / 2.1 |
| BAD SLAM, factory intrinsics | direct RGB-D BA | yes | 3.6 | 2.5 | [BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf) | 1.7 / 1.7 once calibrated |
| ORB-SLAM3 RGB-D (reruns) | features + BA | yes | 1.7 | 1.7 | [Photo-SLAM](https://arxiv.org/abs/2311.16728), [GS-ICP SLAM](https://arxiv.org/abs/2403.12550) | earlier note; ORB-SLAM2's published fr3 value is 1.0 |
| KinFu | frame-to-model ICP | no | 5.7 | — | [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf) | earlier note |
| NICE-SLAM | neural grid, photometric + depth | no | 4.26 | 3.87 | [VarSplat Table 3](https://arxiv.org/html/2603.09673), [2DGS-SLAM](https://arxiv.org/abs/2506.00970) | GO-SLAM's table gives 2.7 on fr1/desk (earlier note) |
| ESLAM | neural planes | no | 2.47 | 2.42 | [VarSplat](https://arxiv.org/html/2603.09673), [2DGS-SLAM](https://arxiv.org/abs/2506.00970) | RTG-SLAM rerun 2.49 / 2.74 |
| Co-SLAM | hash grid | partial global BA | 2.40 | 2.40 | [VarSplat](https://arxiv.org/html/2603.09673) | RTG-SLAM rerun 2.92 / 3.55 |
| Point-SLAM | neural points | no | 4.34 | 3.48 | [2DGS-SLAM](https://arxiv.org/abs/2506.00970), [GauS-SLAM](https://arxiv.org/html/2505.01934v1) | VarSplat lists 4.8 on fr3; RTG-SLAM rerun 2.56 / 3.37 |
| MIPS-Fusion | neural submaps | — | 3.00 | 4.6 | [VarSplat](https://arxiv.org/html/2603.09673) | |
| Loopy-SLAM (2024) | neural points + loop closure | yes | 3.79 | 3.41 | [2DGS-SLAM](https://arxiv.org/abs/2506.00970) | |
| GO-SLAM (2023) | DROID + loop closure + full BA | yes | 1.5 | 1.3 | [VarSplat](https://arxiv.org/html/2603.09673) | earlier note |
| LoopSplat (2024) | 3DGS submaps + loop closure | yes | 2.08 | 3.22 | [2DGS-SLAM](https://arxiv.org/abs/2506.00970) | |
| RTG-SLAM (2024) | ICP + ORB-style back end | back end | 1.66 | 1.13 | [RTG-SLAM](https://arxiv.org/html/2404.19706) | earlier note |
| CG-SLAM (2024) | 3DGS, uncertainty-aware | window BA | 2.43 | 2.45 | [VarSplat](https://arxiv.org/html/2603.09673) | |
| GLC-SLAM (2024) | 3DGS + loop closure | yes | 1.85 | 3.53 | [GLC-SLAM](https://arxiv.org/abs/2409.10982) | earlier note |
| GS-SLAM (Yan et al., 2024) | 3DGS | no | 3.3 | 6.6 | [Facet-SLAM Table I](https://arxiv.org/html/2611.23935) | |
| Compact 3DGS SLAM (2024) | 3DGS | no | 2.95 | 4.88 | [Compact 3DGS SLAM](https://arxiv.org/html/2403.11247v1) | |
| GauS-SLAM (2025) | 2D Gaussian surfels | no | 1.82 | 1.47 | [GauS-SLAM Table 9](https://arxiv.org/html/2505.01934v1) | 1.46 in its Table 2 |
| 2DGS-SLAM (2025, Zhong et al.) | 2DGS, MASt3R loops | yes | 1.84 | 1.97 | [2DGS-SLAM Table III](https://arxiv.org/abs/2506.00970) | desk2 2.76, room 5.98, xyz 1.16, average 2.74 |
| VarSplat (2026) | 3DGS with per-Gaussian variance | yes | 1.80 | 3.36 | [VarSplat Table 3](https://arxiv.org/html/2603.09673) | |
| TS-SLAM (Triangle Splatting SLAM, 2026) | triangle splatting | — | 1.77 | 1.83 | as listed in [Facet-SLAM Table I](https://arxiv.org/html/2611.23935) | |
| Facet-SLAM (Nov 2026) | triangle splatting, real time | — | 2.13 (Jetson 2.26) | 2.07 (Jetson 1.87) | [Facet-SLAM Table I](https://arxiv.org/html/2611.23935) | |
| LightSplat (2026) | 3DGS + loop closure | yes | 2.02 | 3.54 | [LightSplat](https://arxiv.org/abs/2609.07274) | earlier note |
| Mono, Sim(3): DROID-SLAM / MASt3R-SLAM / Splat-SLAM | learned dense BA | yes | 1.8 / 1.6 / 1.6 | — / — / 1.4 | [DROID-SLAM](https://arxiv.org/abs/2108.10869), [MASt3R-SLAM](https://arxiv.org/abs/2412.12392), [Splat-SLAM](https://arxiv.org/abs/2405.16544) | earlier note |

**Less reliable values** (from a search-engine extraction, not verified in the full text):
- NGM-SLAM (RGB-D) 1.72 / 1.00. — [NGM-SLAM](https://arxiv.org/pdf/2405.05702)
- GS4 1.86 / 1.95. — [GS4](https://arxiv.org/pdf/2506.06517)

**The same system is reported with different numbers in different papers' tables (reruns differ)**
- GS-ICP SLAM: 2.7 / 2.7 in its own paper, 3.94 / 3.26 in Facet-SLAM's table, 2.84 / 2.49 in LightSplat's (earlier note).
- Photo-SLAM: 2.60 / 1.00 in its own paper, 2.30 / 0.96 in Facet-SLAM's.
- MonoGS: 1.50 / 1.49 in its own paper; 1.59 / 1.49 (VarSplat, 2DGS-SLAM), 1.44 / 1.61 (Facet-SLAM), 1.47 / 1.49 (GauS-SLAM).
- Sources: [Facet-SLAM](https://arxiv.org/html/2611.23935); [VarSplat](https://arxiv.org/html/2603.09673); [GauS-SLAM](https://arxiv.org/html/2505.01934v1); [2DGS-SLAM](https://arxiv.org/abs/2506.00970)

**Other findings**
- 2DGS-SLAM's authors say their system beats the classical baselines such as ElasticFusion on TUM "but still falls slightly short of ORB-SLAM2". — [2DGS-SLAM](https://arxiv.org/abs/2506.00970)
- **RPE values found**:
  - DVO-SLAM on fr1/desk: 0.036 m/s frame-to-frame, 0.030 frame-to-keyframe, 0.024 with pose-graph optimisation. — [DVO-SLAM](https://cvg.cit.tum.de/_media/spezial/bib/kerl13iros.pdf)
  - FR1 weighted means, not fr1/desk alone: per-frame RPE of 14.4 mm / 0.83° for keypoint RGB-D SLAM and 7.7 mm / 0.43° for a point-and-line VO. — [Lu & Song 2015](https://yan-lu.github.io/pdf/lu_ptln_iccv2015.pdf) (earlier note)

### Inferences
- **Bands.** Rows are scored differently, so the bands are approximate.
  - **Best** (global BA or loop closure, and calibration for BAD SLAM): 1.0–1.7 cm.
  - **Mid**: about 1.7–2.5 cm on fr1/desk, with fr3/office spread from 1.5 to 3.5 cm. This covers 2025–2026 splatting SLAM, ElasticFusion, DVO-SLAM, ESLAM, Co-SLAM, CG-SLAM and the loop-closing 3DGS systems.
  - **Photometric frame-to-model 3DGS without loop closure**: 2.6–3.4 cm on fr1/desk and 4.6–6.6 cm on fr3/office (SplaTAM, Gaussian-SLAM, Compact 3DGS SLAM, GS-SLAM).
  - **Pure frame-to-model ICP**: 5–6 cm on fr1/desk (KinFu 5.7, RTG-SLAM's ICP alone 5.39).
- **On fr1/desk no RGB-D system goes below 1.5 cm, while fr3/office reaches 1.0 cm** (ORB-SLAM2, Photo-SLAM).
  - One candidate cause is the depth-vs-mocap scale mismatch on fr1 (about 1.5 % in project data vs about 0.4 % on fr3).
  - SE(3) alignment cannot remove a scale mismatch.
  - Faster motion on fr1 (rolling shutter and RGB/depth asynchrony, which BAD SLAM blames) is the other candidate.
  - Not tested.
- **Comparability with the project.**
  - The SLAM numbers use all frames, or keyframes, of the 30 Hz stream and are aligned.
  - The project scores 215 / 186 training frames without alignment.
  - The earlier report found that SE(3) alignment of the project's B3 trajectories removes only 0.02–0.04 cm (project data). So the project's unaligned error can be compared roughly with these aligned ATEs.
- **Rows here are only a rough ranking.** Reruns of the same system differ by up to about 1.2 cm, e.g. GS-ICP SLAM fr1/desk 2.7 vs 3.94. Differences under about 0.5 cm between rows from different papers are not meaningful.

### Gaps
- I found no RPE for fr3/long_office_household and no rotation ATE for most systems.
- Most 3DGS papers do not state their ATE alignment.
- I found no COLMAP or GLOMAP ATE on either sequence (earlier note).
- One arXiv paper's table (arXiv 2012.03683) lists 0.0493 m/s on fr1/desk, but the snippet did not say which method that row is.

## 4. Robustness experiments with perturbed poses or odometry in RGB-D 3DGS / neural SLAM

### Takeaway
I found no RGB-D 3DGS SLAM paper that perturbs the initial poses or odometry fed to the system and reports the corrected error. The closest experiments either perturb the true camera path or remove the motion prior. They show that photometric frame-to-model trackers break at per-frame deviations of about 3° or 2.5 cm, or without constant-velocity initialisation. A correspondence-based tracker that lifts matches with depth stays at a few centimetres in the same tests.

### Cited Findings
**Xu et al. 2024, "Customizable Perturbation Synthesis for Robust SLAM Benchmarking"** (Replica, 8 scenes) — [Xu et al.](https://ar5iv.labs.arxiv.org/html/2402.08125)
- **What is perturbed: the true path.** "We perturb the original trajectories… by introducing additional translation and orientation deviations", and the perturbed trajectory becomes ground truth.
  - Per-frame Gaussian deviations: rotation σ = 1, 3, 5° (about x, y, z); translation σ = 0.0125, 0.025, 0.05 m.
  - "Faster motion" subsamples frames at 2×, 4× and 8×.
  - ATE alignment is not stated.
- **Clean RGB-D ATE (m)**: ORB-SLAM3 0.0823, iMAP 0.1209, NICE-SLAM 0.0147, Co-SLAM 0.0090, GO-SLAM 0.0046, SplaTAM-S 0.0045.
- **Faster motion** (Table VII; some cells missing, so column alignment is partly uncertain):
  - GO-SLAM 0.0046 / 0.0046 / 0.0050 at 2× / 4× / 8×;
  - SplaTAM-S 0.0184 at 2×;
  - NICE-SLAM 0.1702;
  - Co-SLAM 0.1062 rising to 0.9510.
  - The ORB-SLAM3 row (0.0823 clean, then 0.0186) looks misaligned.
- **Trajectory deviations** (Table IX garbled, no per-setting numbers):
  - "a mere 3-degree random deviation in camera pose leads to an unacceptable ATE score";
  - "a random deviation of 2.5 cm in the translation vector leads to a significant increase in trajectory estimation error";
  - SplaTAM-S "encounters failures in 9 out of 15 settings under trajectory-level deviations".

**CorrGS / Robust-Ego3D** (Xu et al., arXiv January 2025) — [CorrGS](https://arxiv.org/html/2501.14319)
- **Sparse-view videos, 10× faster than the Replica-based sequences** — average ATE:
  - CO-SLAM 148.48 cm and SplaTAM 262.81 cm;
  - CorrGS 3.60 cm and CorrGS-L 0.45 cm. CorrGS lifts correspondences to 3D using depth;
  - GO-SLAM fails on several sequences, with 0.43 cm on the runs that succeed.
- **SplaTAM at normal (1×) speed without the linear-motion (constant-velocity) initialisation:** 0.36 → 5.68 cm with 40 pose iterations, and 15.30 cm with 200.
- **Rigid pose deviations**: "even minor pose deviations (e.g., 2.5 cm in translation) significantly degrade trajectory estimation across most models"; combined deviations cause "complete pose tracking failure". These results are figure-only, with no table.

**SplaTAM's own ablations** (Table 5, Replica Room 0) — [SplaTAM](https://arxiv.org/html/2312.02126)
- Without velocity propagation: 0.27 → 2.95 cm.
- Silhouette threshold 0.5: 1.30 cm. No silhouette mask: 115.80 cm.
- Limitations section: "sensitive to motion blur, large depth noise, and aggressive rotation".

**Other**
- **MonoGS basin test** (earlier report): from 0.2–1.2 m translation offsets against a trained map, 79 % (RGB) and 82 % (RGB-D) of runs converge to within 1 cm. — [MonoGS](https://arxiv.org/html/2312.06741)
- **Checked, no pose-perturbation experiment**:
  - GauS-SLAM and VarSplat: none, which their own pages confirm. — [GauS-SLAM](https://arxiv.org/html/2505.01934v1); [VarSplat](https://arxiv.org/html/2603.09673)
  - RoGER-SLAM: perturbs sensor input (noise, low light), not poses. — [RoGER-SLAM](https://arxiv.org/html/2510.22600v1)
  - RGS-SLAM: correspondence-based initial seeding, ">30 %" less drift. — [RGS-SLAM](https://arxiv.org/html/2601.00705)
  - Dual Covariance GS SLAM: ICP against map Gaussians with an RGB-D noise-model covariance, about 60 FPS, claims "robust tracking"; the abstract has no numbers. — [Dual Covariance GS SLAM](https://arxiv.org/abs/2609.25746)

### Inferences
- **These experiments are not the project's setting.** They perturb the real motion or remove the motion prior. The project perturbs only the input poses; its images are clean.
  - A SLAM system run on the project's images while ignoring the input poses would get its usual 1–2 cm aligned ATE whatever the injected jitter.
  - That image-only ATE is the right reference for the project's residual (§3).
  - The project also avoids the alignment step, because its prior anchors the gauge to the input frame.
- **Where input poses serve as the start of a local photometric or depth refinement** (Neural RGB-D style, or tracking against a map), the basins found are:
  - 3 cm / 3° (Neural RGB-D);
  - the 3° / 2.5 cm level at which trackers start to break (Xu et al.);
  - a constant-velocity prior (SplaTAM, CorrGS).
  - All of these sit below the project's Rotation and Translation jitter levels and around the Mixed level.
- **Lifting correspondences with depth looks like the robust design.** CorrGS (3.60 cm vs 148–263 cm under 10× motion) is the closest published analogue of the project's SIFT-plus-depth relative poses.

### Gaps
- I found no experiment that perturbs odometry or prior poses fed to an RGB-D 3DGS or neural SLAM system and reports the corrected trajectory.
- The per-setting numbers in Xu et al.'s Table IX are unreadable.
- CorrGS's motion-deviation results exist only as figures.

## 5. Placing the project's RGB-D pre-correction (objective)

### Takeaway
The project's correction is a geometric RGB-D front end with a prior anchor.
- **Start error**: larger than in any depth-assisted refinement study found.
- **End error**: 1.1–2.6 cm / 0–1.5° unaligned (project data). That is the band of complete RGB-D SLAM systems without photometric BA or depth calibration, and 0.5–1 cm above the best image-plus-depth systems (1.0–1.7 cm, aligned, full stream).
- **PSNR**: no published study scores held-out views at the given reference poses without alignment or test-time optimisation. The project's recovery of 41–56 % of the PSNR loss therefore has no direct counterpart.

### Cited Findings

| Dimension | Project (project data) | Closest literature |
|---|---|---|
| Start error | Per-frame i.i.d. rotation jitter 7.34° / 4.44° RMS, translation jitter 7.46 / 12.6 cm RMS, Mixed 2° + 3 cm (fr1 / fr3) | Neural RGB-D refinement robust up to 3 cm / 3°, reconstruction up to 5 cm / 5°, fails at ≥ 10 cm ([Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)); BundleFusion start 3.3 cm / 0.57° (same); uniform ±0.05 rad / ±0.1 m ([Yan et al.](https://ar5iv.labs.arxiv.org/html/2302.14363)); 1–5° / 1.25–5 cm true-path deviations break most trackers ([Xu et al.](https://ar5iv.labs.arxiv.org/html/2402.08125)) |
| End error | Camera centres 1.1–2.6 cm, rotation 0–1.5°, unaligned; clean inputs unchanged | Synthetic joint refinement 2.1 cm / 0.144° (Neural RGB-D) and about 1.4 cm / 0.142° (GO-Surf), alignment unstated ([Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532), [GO-Surf](https://ar5iv.labs.arxiv.org/html/2206.14735)); TUM best 1.0–1.7 cm aligned, mid 1.7–2.9 cm (Table 3) |
| Map | Recovers 41 / 56 % (rotation), 46 / 49 % (translation), 42 / 44 % (Mixed) of the PSNR loss | Geometry only: C-ℓ1 −10 % ([Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)) and −49 % ([Yan et al.](https://ar5iv.labs.arxiv.org/html/2302.14363)); +0.4 / +0.6 dB from depth in a pose-free pipeline ([SCR priors](https://arxiv.org/html/2510.12387v1)); +3.2 dB for ORB-SLAM poses + offline 3DGS vs MonoGS's joint optimisation ([MonoGS](https://arxiv.org/html/2312.06741)) |
| Protocol | Held-out views rendered at mocap reference poses; no alignment; no test-time pose optimisation | Aligned ATE; rendering on training views (VarSplat, SplaTAM Replica), on non-keyframes at tracked poses (MonoGS), or after test-time optimisation (earlier report) |
| Reference limits | TUM mocap orientation about 0.34–0.5°; fr1 image+depth geometry about 1.5 % shorter than mocap | BAD SLAM blames rolling shutter, RGB/depth asynchrony and depth distortion for TUM limits; calibration alone moves it 3.6 → 1.7 cm on fr1/desk ([BAD SLAM](https://openaccess.thecvf.com/content_CVPR_2019/papers/Schops_BAD_SLAM_Bundle_Adjusted_Direct_RGB-D_SLAM_CVPR_2019_paper.pdf)) |

### Inferences
- **For translation jitter**, the residual is a small fraction of the input. 1.1–2.6 cm against 7.46–12.6 cm RMS means roughly 65–90 % of the injected centre error is removed (my arithmetic on the brief's ranges). By start error, this exceeds anything shown for depth-assisted joint refinement.
- **For rotation jitter**, the input centres are exact (earlier report). The correction turns 4–7° of rotation error into at most 1.5° but adds about 1–2.6 cm of centre error. The fair yardsticks are:
  - for rotation: the synthetic 0.14° results and TUM's own orientation accuracy;
  - for centres: the image-only SLAM ATE (1.0–1.7 cm best). Introduced centre error at that level is what image-plus-depth geometry delivers.
- **Remaining headroom is about 0.5–1 cm** against the best systems. Those systems have:
  - the full 30 Hz stream (more and smaller-baseline constraints);
  - global BA with a dense or photometric term (BundleFusion, BAD SLAM, DVO);
  - loop closure;
  - in BAD SLAM's case, intrinsic and depth-distortion calibration.
  - The earlier report's estimate that images and mocap disagree by about 0.5–1 cm (project data) suggests part of that headroom cannot be reached under the strict protocol.
- **The literature supports a joint depth-plus-photometric refinement only as a stage after the geometric correction**, inside Neural RGB-D's 3 cm / 3° basin. It does not support one started from the noisy input. Same-setup ablations (§2) favour depth combined with an image term, not depth alone.

### Gaps
- I found no strict-protocol study (held-out views at reference poses, no alignment, no test-time optimisation) of RGB-D pose correction. The project's "% of PSNR loss recovered" metric is not used elsewhere, so a direct ranking on mapping quality is not possible.
- I found no published per-frame i.i.d. noise sweep on TUM with RGB-D correction to compare the 41–56 % recovery against.
