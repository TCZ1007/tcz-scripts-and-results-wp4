# C. Published 3DGS / NeRF works that inject the same kinds of pose degradation as our experiment

Compiled 2026-12-30. Extends, and does not repeat, `位姿修正效果与文献对比/C_drift_correction.md`, `.../D_evaluation_protocols.md` and `抖动与漂移的区分和联合修正/D_neural_mapping_noisy_poses.md`.

Status labels
- **[V]** read in the paper's full text or in the repository's own code or README in this session.
- **[E]** carried over from our earlier notes, not re-read.
- **[I]** my inference.
- Nothing was run. "Code public" means the files are visible on GitHub, not that they were tested.

---

## Directly quotable: published numbers on TUM fr1/desk or fr3/long_office_household with a similar pose degradation

### Takeaway
**Class a (same data and same kind of noise): no hit.** I found no paper that degrades the supplied poses of fr1/desk or fr3/long_office_household, builds a map from them, and reports the result before and after correction. The nearest is NAP3D, which perturbs fr3 frames by up to 10 cm and 5 deg, but it localises single images against a map built from clean poses and prints only differences between two methods. **No published number can therefore stand in for a 3DGS pose-correction baseline in our tables.** Classes b and c can be cited as context, in the text or in a separate, clearly labelled table.

Classes: **a** same data and noise; **b** same data, other or no noise; **c** other data, similar noise.

### Cited Findings

**Nearest miss to class a: NAP3D (arXiv 2512.15080, Dec 2025)** [V] — [NAP3D](https://arxiv.org/html/2512.15080)

| Item | Value |
|---|---|
| Data | fr3/long_office_household, more than 2000 associated frames |
| Map | depth-nerfacto trained on every other frame at ground-truth poses |
| Noise | 40 random frames; one perturbation each, translation in -10 to 10 cm, rotation in -5 to 5 deg |
| Extra conditions | 4 blur levels x 4 intrinsics shifts, 16 runs per scenario |
| Method | SIFT matches between the real image and a NeRF render, lifted to 3D with depth, RANSAC + Procrustes; baseline PnP-RANSAC |
| Alignment, TTO | none described; the error is measured against the known perturbation |
| Numbers | given only as mean differences between the two methods (Fig. 4): 3D RMSE lower by about 5.8–6.6 cm; translation error 8–14 cm *higher*; rotation up to about 1 deg |
| Frozen / clean pose rows | none |

Why it is not class a: the map is built from clean poses, each query is corrected alone, no map is rendered for scoring, and no absolute error is printed.

**Class b: same sequences, clean reference poses, no pose noise**

*EliGSiR, Table I (arXiv 2609.20348)* [V] — [EliGSiR](https://arxiv.org/html/2609.20348)

| Sequence, mapping poses | Method (map state) | PSNR | SSIM | LPIPS |
|---|---|---|---|---|
| fr3, **ground-truth poses** | SplaTAM | 19.42 | 0.703 | 0.445 |
| | RTG-SLAM | 14.46 | 0.553 | 0.614 |
| | VarSplat (+30k updates) | 16.44 | 0.574 | 0.510 |
| | EliGSiR | 21.52 | 0.757 | 0.320 |
| fr3, tracked poses | CaRtGS (own tracker) | 20.10 | 0.689 | 0.363 |
| | EliGSiR with live ORB-SLAM3 poses | 23.02 | 0.803 | 0.276 |
| fr1/desk (pose source not printed in the table block) | RTG-SLAM | 16.07 | 0.559 | 0.570 |
| | SplaTAM | 18.75 | 0.659 | 0.471 |
| | EliGSiR (+30k updates) | 20.60 | 0.729 | 0.408 |

- Held-out frames, the same split for all methods in a block; "Evaluation poses are fixed". The split size and the image resolution for Table I are not stated in the text I read. CaRtGS's score uses per-view pose refinement.
- The authors warn that absolute PSNR should not be compared across their own experiment blocks.
- For the separate 45-view split of Table II (fr3, EliGSiR 23.27 dB at mapping end), scoring is "after training-pose alignment".

*InRaST, Table 1 (arXiv 2612.10725)* [V]: seven systems re-run by one group, all frames, ATE in cm after SE(3) alignment, systems track their own poses. — [InRaST](https://arxiv.org/pdf/2612.10725)

| System | fr1/desk | fr3/office |
|---|---|---|
| MonoGS | 1.405 | 1.685 |
| GauS-SLAM | 1.755 | 1.457 |
| SplaTAM | 1.892 | 2.807 |
| LoopSplat | 1.926 | 3.806 |
| VarSplat | 2.383 | 3.762 |

(2DGS-SLAM is also listed, on every second frame. The rows of the new systems are shifted in the extraction and are left out.)

*RoMo-GS, Sec. 4.4.5 (arXiv 2610.24605)* [V]: given real ORB-SLAM3 poses on TUM, joint 3DGS pose optimisation lowers translational ATE "by about 2%" and rotational ATE "by about 0.4%" on average. No table with per-sequence values was found in the text. — [RoMo-GS](https://arxiv.org/html/2610.24605)

**Class c: other data, similar noise** (details in Q1 and Q2)

| Work | Noise, converted | Frozen → refined (clean) | Test views | Comparable? |
|---|---|---|---|---|
| Coarsely-posed 3DGS, Table 9 [V] | rotation 0.3 deg per pose | Group 0: 23.17 → 25.12 (25.43); Group 6: 21.00 → 23.06 (21.23) dB | TTO [E] | c |
| same | rotation 0.6 deg | 22.07 → 23.09; 20.58 → 21.94 dB | TTO [E] | c |
| Rethinking, Table A9 [V] | rotation 0.2 deg fixed angle | +3.15 dB | Sim(3) from training poses, no TTO | c |
| same | rotation 0.5 deg | +5.87 dB | same | c |
| same | none | **-0.74 dB** | same | c |
| Look Gauss, Table III [V] | mixed, about 2.9 deg and 0.05 units per axis | only refined: 34.34 dB, ATE 0.051 | alignment + TTO | c |
| Event-drone NeRF, Table IV [V] | drift 12 cm and 1.2 deg per m | ATE 67.69 → 18.22 cm (frames only) → 7.47 cm (with events) | Procrustes + photometric | c |

Sources: [2504.09129](https://arxiv.org/html/2504.09129), [2611.38785](https://arxiv.org/html/2611.38785), [2410.08743](https://arxiv.org/html/2410.08743), [2602.21101](https://arxiv.org/html/2602.21101).

**Checked and rejected (each looked like a hit)** [V]
- MonoGS convergence basin: rendered from synthetic Replica, not TUM. — [2312.06741](https://arxiv.org/html/2312.06741)
- GSplatLoc: reports TUM, but starts each frame from the previous frame's ground-truth pose; no injected noise. — [2412.20056](https://arxiv.org/html/2412.20056)
- Continuous Pose: injected correlated noise only on synthetic objects; its TUM part is SLAM. — [2311.17119](https://arxiv.org/html/2311.17119)
- DeepTAM: increasing pose noise, shown as a qualitative depth figure. — [1808.01900](https://arxiv.org/abs/1808.01900)
- NeuralBlox: added translation noise, but on a Redwood-trained setup, geometry only. — [2110.09415](https://arxiv.org/abs/2110.09415)
- Robust 3DGS-SLAM via Adaptive Kernel Smoothing: its noise is in the Gaussian map parameters. — [2511.23221](https://arxiv.org/abs/2511.23221)
- Robustness benchmarks: Robust-Ego3D perturbs Replica; SLAM Adversarial Lab and one GitHub benchmark that includes TUM corrupt images or depth, not poses. — [2501.14319](https://arxiv.org/html/2501.14319); [2603.17165](https://arxiv.org/html/2603.17165); [slam-robustness-benchmark](https://github.com/1morshed1/slam-robustness-benchmark) (search summary only, README not retrievable)

### Inferences
- **What may be quoted, and how** [I]
  - EliGSiR's ground-truth-pose rows are the best external check of our *frozen clean* level on fr3 and, with the pose-source caveat, fr1. They are online mappers, so they sit beside our numbers, not in the same ranking.
  - RoMo-GS is a published statement, on TUM, that joint 3DGS refinement adds almost nothing to ORB-SLAM3 poses. It supports keeping ORB-SLAM3 as the strong external reference. It does not say that ORB-SLAM3 beats 3DGS correction of *noisy* poses.
  - EliGSiR scoring higher with ORB-SLAM3 poses (23.02) than with motion-capture poses (21.52) is consistent with image-consistent poses rendering better than the reference. The evaluation-pose handling of the tracked run is not explained, so this should not be used as proof.
  - Class c numbers support qualitative claims only: refinement helps above some error and hurts clean poses. Differences in dB must not be placed in our tables.
- **Consequence.** A baseline value for our degradations has to come from a run on our degraded inputs. Existing runs count for this; the literature cannot replace them. [I]

### Gaps
- Numbers inside supplements, theses or non-arXiv papers that never mention the noise in title or abstract can be missed.
- EliGSiR's split and resolution, and its fr1/desk pose source, would need its project page or an e-mail to the authors.

**Searches for class a**
- Web: "fr1/desk" / "freiburg1_desk" + noise added to ground-truth poses; TUM RGB-D + neural implicit mapping + pose noise; "long_office_household" + perturbed poses / synthetic drift; GSplatLoc perturbation; BARF / bundle-adjusting NeRF + TUM; robustness benchmark perturbing TUM; TSDF / surfel / mesh + noisy odometry on TUM; pose graph + synthetic random-walk noise on TUM; given-pose 3DGS mapping on TUM, frozen vs optimised; NeRF refinement + freiburg; 3DGS / SDF back-end + perturbed TUM poses; 3DGS tracking perturbation on fr1/desk; learned trajectory denoising + injected yaw drift; splatfacto / nerfacto + freiburg3 + Gaussian noise.
- arXiv abstracts: TUM with noisy (camera) poses, pose noise, inaccurate poses, perturbed poses, pose refinement, pose perturbations, odometry drift, NeRF + pose, noise + mapping, Gaussian splatting + robustness; RGB-D, neural radiance, neural implicit and TSDF with the matching pose-noise terms.
- Full text searched for perturbation terms: 15 3DGS / neural SLAM papers, including MonoGS, SplaTAM, GS-SLAM, CG-SLAM, GS-ICP SLAM, Splat-SLAM, MM3DGS and SmallGS.

---

## Overall matrix (work x degradation)

"TTO" = test-time optimisation of the test poses.

| Work | Rotation jitter | Translation jitter | Mixed | Yaw / rotation drift | Translation drift | Scale drift | Pose error + blur / exposure | Clean control | Data, sensor depth | Test-view protocol | Closeness to our design |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Look Gauss, No Pose (IROS 2024) [V] | – | – | yes: se(3) Gaussian, std 0.05 | – | – | – | – | not in the Replica table | Replica; monocular DPT depth for initialisation only | alignment + TTO, up to 200 steps | **Closest runnable work for mixed jitter** |
| Coarsely-posed 3DGS (ICCV 2025) [V] | yes: 0.3 / 0.6 deg | no (points get 0.01 m noise) | – | – (real LiDAR-SLAM error in its own data) | – | – | – | **yes** | GarageWorld; LiDAR points | TTO of pose and exposure [E] | **Closest table layout**; no code |
| Rethinking 3DGS for Degraded Inputs (preprint, Nov 2026) [V] | yes: 0–0.5 deg, fixed angle, random axis | – | – | – | – | – | separate tasks | **yes, measures harm** | DTU, CO3D, T&T; no | Sim(3) from training cameras, test cameras never optimised | **Closest harm test and protocol** |
| Event-aided drone NeRF (T-RO 2026) [V] | – | – | – | yes: 0.2 / 0.4 / 0.8 / 1.2 deg per m (6-DoF) | yes: 2 / 4 / 8 / 12 cm per m | – | **yes: drift + blur** | true poses, separate table | synthetic + events; no | Procrustes + photometric registration | **Closest drift injection**; needs an event camera; NeRF |
| RigSplat (preprint, Dec 2026) [V] | (yes) | (yes) | – | **yes: Ornstein-Uhlenbeck (OU) drift + per-sweep jitter** | yes: OU, 5.0 cm in simulation | – | – | **yes** | driving; LiDAR | pose error after one rigid transform per run | **Only work found injecting jitter and drift together** |
| Neural RGB-D Surface Reconstruction (CVPR 2022) [V] | – | – | yes: robust to 3 cm / 3 deg, fails at 10 cm | – | – | – | – | not checked | synthetic "whiteroom"; **yes** | geometry and pose error | Closest input type (given poses + RGB-D); NeRF/SDF |
| NAP3D (preprint, Dec 2025) [V] | – | – | yes: up to 10 cm / 5 deg, single queries | – | – | – | blur and intrinsics shifts | – | **TUM fr3; yes** | pose error of single images | Same data, different task |
| GeoTrust-GS (GitHub only, May 2026) [V code] | – | – | yes: max 1 / 3 / 6 deg + 0.5 / 1 / 2 % of scene radius | – | – | – | – | clean frozen only | treehill, flowers; no | given poses | Same 3-level layout, but **unpublished**, and its anchors come from clean poses |
| SC-OmniGS (2025) [V] | sweep, scale 0.5–7 (1 deg base) | sweep, scale 0.5–1.3 | yes | – | – | – | – | yes | 360-degree cameras; no | not checked | Same factorial idea, wrong camera model |
| EF-3DGS [V] | – | – | se(3) Gaussian around COLMAP poses | – | – | – | – | in a figure | event camera | not checked | Low |
| Self-Calibrating GS, large FoV [V] | – | – | Gaussian, std 0–0.3 | – | – | – | – | std 0 included | fisheye, synthetic; no | TTO | Low |
| ProbProj (preprint, Dec 2026) [V] | – | – | every 3rd / 5th / 7th camera | – | – | – | – | – | Mip-NeRF 360; no | unperturbed neighbour frames | Poses stay fixed in this test |
| Triangulation-free BA (Kyriazis, preprint, Aug 2026) [V] | up to 32 deg | up to 160 mm | yes | real ARKit drift | real ARKit drift | – | – | **yes** | MobileBrick, ScanNet++, LaMAR; no | held-out views, poses frozen | Same pipeline shape as ours (correct first, then frozen 3DGS) |
| Robust-Ego3D / CorrGS (ICLR 2025) [V] | 1 / 3 / 5 deg | 1.25 / 2.5 / 5 cm | **yes** | – | – | – | separate sequences | yes | Replica; **yes** | SLAM ATE | **Looks identical, is a different task**: the camera really moves this way and no poses are given |
| gsplat `simple_trainer.py` [V code] | – | – | `pose_noise` option | – | – | – | – | by setting 0 | any COLMAP set; sparse depth loss | given poses | Same family as our Splatfacto baseline |

---

## Q1. Which works add synthetic per-frame noise to given poses, at what magnitudes, and report frozen vs refined vs clean?

### Takeaway
Four 3DGS items report frozen vs refined with a clean control: coarsely-posed 3DGS, Rethinking 3DGS, SC-OmniGS and the unpublished GeoTrust-GS. None uses TUM RGB-D, and none uses sensor depth to correct the poses. The nearest runnable one for mixed jitter is **Look Gauss, No Pose**.

### Cited Findings

**Look Gauss, No Pose (IROS 2024)** [V] — [arXiv 2410.08743](https://arxiv.org/html/2410.08743)
- Replica subsampled by 5, every eighth frame for testing (350 training and 50 test views per scene). "we perturb the poses by sampling gaussian noise in the tangent space with a standard deviation of 0.05".
- Refined, mean of 8 scenes: PSNR 34.335, SSIM 0.934, LPIPS 0.154, ATE 0.051. No frozen or clean row.
- Depth "only for initialization", from the monocular DPT network. Test poses optimised "for up to 200 steps"; pose metrics after Procrustes alignment.

**Coarsely-posed 3DGS (ICCV 2025)** [V] — [arXiv 2504.09129](https://arxiv.org/html/2504.09129)
- Device and camera-to-device poses get "random Gaussian noise limited to 0.3° in their orientations", points get noise "confined to 0.01 m"; second level "up to 0.6°". No translation noise on the poses is mentioned.

| Noise | Group 0: 3DGS | Group 0: theirs | Group 6: 3DGS | Group 6: theirs |
|---|---|---|---|---|
| none | 25.43 | 26.06 | 21.23 | 23.76 |
| 0.3 deg | 23.17 | 25.12 | 21.00 | 23.06 |
| 0.6 deg | 22.07 | 23.09 | 20.58 | 21.94 |

**Rethinking 3DGS for Degraded Inputs (preprint)** [V] — [arXiv 2611.38785, App. E.1](https://arxiv.org/html/2611.38785)
- "we rotate every training camera about its center by a fixed angle in a random direction"; six scenes, 7k steps, gsplat. Rotation only.

| Injected (deg) | Error before | Error after | PSNR, optimised minus frozen (dB) |
|---|---|---|---|
| 0 | 0.052 | 0.067 | **-0.74** |
| 0.02 | 0.059 | 0.067 | -0.63 |
| 0.05 | 0.075 | 0.063 | -0.01 |
| 0.1 | 0.117 | 0.065 | +1.23 |
| 0.2 | 0.207 | 0.062 | +3.15 |
| 0.5 | 0.497 | 0.074 | +5.87 |

**SC-OmniGS** [V]: uniform translation noise divided by the largest camera radius; rotation noise over [-1, 1) deg times a scale. The robustness test fixes one kind and sweeps the other. Baselines include frozen (3DGS, OmniGS) and refining methods (BARF, L2G-NeRF, CamP). — [arXiv 2502.04734, App. B.3](https://arxiv.org/html/2502.04734)

**GeoTrust-GS (repository only)** [V, code and README]
- Maxima of 1 / 3 / 6 deg and 0.5 / 1 / 2 % of the scene radius; angle and distance drawn uniformly, independently per training camera. — [pose_utils.py](https://github.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting/blob/HEAD/gaussian-splatting/utils/pose_utils.py)
- PSNR, treehill, clean 22.60; frozen / refined: 19.40 / 22.42, 17.99 / 22.27, 16.41 / 22.20. — [README](https://github.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting)
- Its geometric anchors read 3D points from the scene's COLMAP model, while noise is applied only to the training cameras. — [pose_match_utils.py](https://github.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting/blob/HEAD/gaussian-splatting/utils/pose_match_utils.py)

**Neural RGB-D Surface Reconstruction (CVPR 2022)** [V]: "we apply Gaussian noise to every camera's position and direction". Reconstruction robust to 5 cm and 5 deg, pose refinement to 3 cm and 3 deg; at 10 cm some cameras start inside geometry and refinement fails. — [arXiv 2104.04532, App. C.3](https://arxiv.org/html/2104.04532)

**Others** [V]: EF-3DGS ([2410.15392](https://arxiv.org/html/2410.15392)), Self-Calibrating GS ([2502.09563](https://arxiv.org/html/2502.09563)), ProbProj ([2612.18122](https://arxiv.org/html/2612.18122)); see the matrix.

### Inferences
- Std 0.05 in the tangent space is 2.9 deg per axis, about 5.0 deg and 8.7 cm RMS over three axes if Replica's metres are kept (rescaling in the loader was not checked). That is near our top level (4.4 deg, 7.5 cm). [I]
- All our rotation levels lie above Rethinking's break-even point (0.05–0.1 deg). It predicts a gain at every jitter level and a loss on Clean, under its aligned protocol. [I]
- GeoTrust-GS's recovery is not evidence for our setting: points triangulated with clean poses leak the true frame into the correction. [I]

### Gaps
- No 3DGS paper was found that scores rotation-only, translation-only and mixed jitter side by side in degrees and centimetres on real RGB-D data.

---

## Q2. Which works simulate accumulating drift, or use real drifting odometry, and correct it?

### Takeaway
Two works inject synthetic, path-growing or time-correlated drift and correct it inside a radiance field: the **event-aided drone NeRF** and **RigSplat**. Continuous Pose injects correlated errors that are not per metre. None injects pure yaw drift per metre or scale drift. The rest have real drift without a clean twin.

### Cited Findings
- **Event-aided drone NeRF (T-RO 2026), synthetic** [V] — [arXiv 2602.21101](https://arxiv.org/html/2602.21101)
  - Six uniformly spaced points each get a random 6-DoF perturbation, linearly interpolated in between; "The perturbations increase progressively with traveled distance". Levels per metre: (2 cm, 0.2°), (4 cm, 0.4°), (8 cm, 0.8°), (12 cm, 1.2°).
  - PSNR: theirs 29.88 (level 1) and 26.49 (level 4). Ev-DeblurNeRF without trajectory refinement drops to 14.82 at level 1, against 30.42 with true poses.
  - Refinement can give "globally shifted or rotated trajectories that are photometrically valid but misaligned with the ground-truth frame", so test poses are aligned and then registered photometrically.
- **RigSplat (preprint), synthetic** [V] — [arXiv 2612.17894, S2.3](https://arxiv.org/html/2612.17894)
  - 20 real drives: "add Ornstein–Uhlenbeck drift and per-sweep jitter to every pose", median frame-to-frame rotation change 1.1 mrad.
  - "both leave more rotation error than no correction: rig refinement 47% more, per-image refinement 31%". With the dataset's camera mountings kept, rig refinement removes 21 % of the added rotation error.
  - Simulation with OU drift of 1.5 mrad and 5.0 cm: removes 96.2 % and 94.8 % of rotation and translation drift "over 0.1 s".
- **Continuous Pose (CVPR 2024)** [E]: a subset of frames perturbed, the rest interpolated. — [arXiv 2311.17119](https://arxiv.org/html/2311.17119v3)
- **Real drift**
  - PINGS [V]: LiDAR odometry; camera poses refined by gradient descent in radiance-field training, then "pose graph optimization to correct the drift". — [arXiv 2502.05752](https://arxiv.org/html/2502.05752)
  - RoMo-GS [V]: ORB-SLAM3 poses on TUM, about 2 % lower ATE. — [arXiv 2610.24605](https://arxiv.org/html/2610.24605)
  - Kyriazis [E]: ARKit drift, 27.7 to 18.6 cm on the drifted chunk, about 2 cm worse on accurate ones. — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
  - Coarsely-posed 3DGS [E]: LiDAR-SLAM poses, Cafeteria 19.23 to 29.05 dB. — [arXiv 2504.09129](https://arxiv.org/html/2504.09129)

### Inferences
- **Correction to our earlier note.** `D_neural_mapping_noisy_poses.md` says no paper was found that injects jitter and drift together. RigSplat does, on driving data, but does not score each kind alone on the real drives. [I]
- Our top heading drift (0.41 deg per m) matches the drone paper's level 2 in rotation rate; our other two levels are below its mildest. Its drift changes direction at random, ours has one constant rate. [I]

### Gaps
- No injected scale drift given to a 3DGS mapper was found.

---

## Q3. Which robustness benchmarks exist, and do they offer perturbation code or a correction baseline?

### Takeaway
**Robust-Ego3D is the only public benchmark found with our jitter magnitudes, but it is not a noisy-pose benchmark.** Its noise moves the true camera, images are re-rendered along the shaken path, and a SLAM system must track it. It is a precedent for magnitudes, not a baseline.

### Cited Findings
- **Robust-Ego3D (ICLR 2025)** [V]
  - 120 motion-deviation sequences: rotation, translation and combined; zero-mean Gaussian per axis, std "1, 3, and 5 degrees at each pose frame" and "0.0125, 0.025, and 0.05 meters at each pose frame". — [arXiv 2501.14319](https://arxiv.org/html/2501.14319)
  - The perturbed trajectory is rendered into "clean but unstable sensor data streams". — [arXiv 2501.14319](https://arxiv.org/html/2501.14319)
  - Apache-2.0, last push 2025-11-29; motion-deviation data is a "nearly 200GB" Replica download. — [repository](https://github.com/Xiaohao-Xu/SLAM-under-Perturbation); [instructions](https://github.com/Xiaohao-Xu/SLAM-under-Perturbation/blob/HEAD/benchmark/Instructions.md)
  - CorrGS (their RGB-D 3DGS method) is in the paper; a file-tree search for "corrgs" in the repository returned nothing. — [repository](https://github.com/Xiaohao-Xu/SLAM-under-Perturbation)
- **SLAM Adversarial Lab** [V]: perturbs images and video transport, not poses. — [arXiv 2603.17165](https://arxiv.org/html/2603.17165)
- **Degrade3D** (search summary only): image corruptions for feed-forward models. — [arXiv 2612.02105](https://arxiv.org/abs/2612.02105)
- **gsplat** [V, code]: `pose_noise` draws one Gaussian offset per training image, combined with `pose_opt`; evaluation uses the supplied poses. — [simple_trainer.py](https://github.com/nerfstudio-project/gsplat/blob/main/examples/simple_trainer.py)

### Inferences
- Safe wording: "Robust-Ego3D perturbs the camera motion itself; we perturb only the supplied poses and keep the images." [I]

### Gaps
- No benchmark dedicated to noisy *supplied* poses for 3DGS was found.

---

## Q4. Which works test whether refinement harms accurate poses?

### Takeaway
Several, and most agree with our Clean result: refinement helps above a floor and hurts below it. Rethinking 3DGS gives the clearest curve.

### Cited Findings
- **Rethinking 3DGS** [V] — [arXiv 2611.38785](https://arxiv.org/html/2611.38785)
  - Error ends "near 0.065° regardless of where it started"; the gain "crosses zero between 0.05° and 0.1°".
  - Starting pose optimisation at step 3k cuts the clean loss from -0.74 to -0.17 dB, but the gain on coarse cameras from +2.38 to +0.66 dB.
  - The crossover depends on the learning rate: 0.059, 0.072 and 0.101 deg at 3e-5, 1e-4 and 3e-4.
  - Official 3R-GS "increases the rotation error in 14 of 21 scenes" (confirms a snippet our earlier notes could not verify).
- **RigSplat** [V]: with no injected error, its mountings settle 0.86–0.88 mrad and 16.7–17.1 mm from the truth. — [arXiv 2612.17894](https://arxiv.org/html/2612.17894)
- **Kyriazis** [V]: COLMAP triangulation plus prior-seeded BA worsens an accurate ARKit prior in all 15 ScanNet++ scenes. — [arXiv 2608.21008](https://arxiv.org/html/2608.21008)
- **Coarsely-posed 3DGS** [V]: the opposite, +0.63 and +2.53 dB on unperturbed poses. — [arXiv 2504.09129](https://arxiv.org/html/2504.09129)

### Inferences
- The learning-rate result is a published precedent for "a larger pose step size is worse on accurate poses and moves the break-even point". It is relevant to our step-size variants, on rotation error only. [I]
- The coarsely-posed gain on clean poses does not show that the *poses* improve: the method also refines intrinsics, adds geometric losses and scores after TTO. [I]

### Gaps
- None of these uses motion-capture reference poses, where part of the "harm" is disagreement between reference and images.

---

## Q5. Which works combine pose noise with exposure changes or motion blur?

### Takeaway
Only the event-aided drone NeRF was found to inject a controlled pose error on top of blurred images. No work was found that crosses injected pose noise with exposure changes.

### Cited Findings
- Event-aided drone NeRF [V]: drift added to blurred scenes at four levels; blur is not varied in that table. — [arXiv 2602.21101](https://arxiv.org/html/2602.21101)
- Robust Gaussian Splatting [V]: blur, pose error and colour together on ScanNet++ iPhone video; no injected noise; test poses and colour adapted at test time. — [arXiv 2404.04211](https://arxiv.org/html/2404.04211)
- RoMo-GS [V]: joint pose, velocity and blur model; the deblur model is off for its TUM rendering test. — [arXiv 2610.24605](https://arxiv.org/html/2610.24605)
- PINGS [V]: camera poses optimised together with exposure parameters. — [arXiv 2502.05752](https://arxiv.org/html/2502.05752)

### Gaps
- Supplements of deblurring papers were not searched for hidden pose-noise tests.

---

## Q6. For the closest works: is the code public, does it include the noise injection, does it take given poses and depth?

### Takeaway
**No work found is a drop-in baseline for the whole design.** If one external 3DGS method is to be *run*, the best candidate is **Look Gauss, No Pose**. It addresses jitter; nothing in it targets drift.

### Cited Findings

| Work | Code and licence | Noise injection in code | Takes given poses | Takes sensor depth | Obstacle |
|---|---|---|---|---|---|
| Look Gauss, No Pose [V] | [Schmiddo/noposegs](https://github.com/Schmiddo/noposegs), Inria/MPII licence, last push 2024-11-06 | **yes**, `cam_noise` ([code](https://github.com/Schmiddo/noposegs/blob/HEAD/scene/__init__.py)) | yes | precomputed DPT depth for initialisation | custom CUDA extensions; evaluation aligns and optimises test poses |
| 3R-GS [V README] | [zsh523/3rgs](https://github.com/zsh523/3rgs), no licence file seen, last push 2025-05-23 | no | expects MASt3R-SfM output | no | our poses would replace the MASt3R ones |
| gsplat [V] | [gsplat](https://github.com/nerfstudio-project/gsplat), Apache-2.0 | **yes**, `pose_noise` | yes | sparse depth loss | almost our Splatfacto baseline |
| Event-aided drone NeRF [V] | [event-sharp-nerf-drones](https://github.com/uzh-rpg/event-sharp-nerf-drones), MIT | **perturbed pose files** for four levels; no generator script seen | yes | no | needs events; NeRF |
| Coarsely-posed 3DGS [V] | [repository](https://github.com/eldentse/contrained-optimization-3dgs), MIT, **data only**: "Due to ongoing patent processing, we are not yet able to release the full implementation" | no | yes (paper) | LiDAR points (paper) | no code |
| Neural RGB-D [V] | [repository](https://github.com/dazinovic/neural-rgbd-surface-reconstruction), no licence detected | none seen | **yes** | **yes** | NeRF/SDF in TensorFlow; geometry-oriented |
| Robust-Ego3D [V] | [repository](https://github.com/Xiaohao-Xu/SLAM-under-Perturbation), Apache-2.0 | for camera motion | no | yes | different task |
| GeoTrust-GS [V] | [repository](https://github.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting) | **yes** | yes | no in the recipe | no paper found; clean-pose anchors |
| RigSplat, Kyriazis, Rethinking [V] | no code link found; Kyriazis: "We will release the code" | – | yes | LiDAR / no / no | no code |

### Inferences
**Use of each work** [I]
1. **Run, if a run is possible:** Look Gauss with our degraded poses, `cam_noise` off, Kinect depth instead of DPT, no test alignment and no TTO. It is photometric with a free gauge, so strict scoring will probably penalise a global shift; report aligned pose error beside it.
2. **Second option:** 3R-GS. Newer, but written for MASt3R input and known to worsen accurate poses.
3. **Not worth adding:** gsplat with `pose_opt`, too close to Splatfacto.
4. **Cite as design precedents:** coarsely-posed 3DGS (table layout), Rethinking (clean control, no test-pose optimisation), event-drone NeRF (drift per metre), RigSplat (jitter plus drift), Robust-Ego3D (magnitudes).

**What is unusual about our design, as far as these searches show** [I]
- heading drift isolated from translation drift, corrected from given poses with RGB-D;
- strict scoring at reference poses with no alignment.

### Gaps
- noposegs and 3R-GS were not built or run; compatibility with our CUDA and PyTorch versions is unknown.

**Searches for the general survey (Q1 to Q6)**
- Web: 3DGS noisy camera poses RGB-D; odometry drift yaw random walk; Robust-Ego3D; 3DGS pose-noise benchmark 2026; joint pose optimisation with blur and exposure; "noisy/imperfect poses" LiDAR odometry; ScanNet++ ARKit refinement; TUM perturbed initial poses; VIO/SLAM drift offline refinement; SC-OmniGS / BA-GS; neural RGB-D pose noise; refinement hurts accurate poses; "Ornstein-Uhlenbeck" / "drift per meter"; pose noise with blur or exposure.
- arXiv abstracts: "gaussian splatting" with noisy (camera) poses, inaccurate (camera) poses, imperfect poses, pose noise, pose perturbations, pose drift, noisy pose, pose errors.
- GitHub repositories: gaussian splatting + noisy pose / pose refinement / pose optimization / bundle adjustment; 3dgs pose noise.
