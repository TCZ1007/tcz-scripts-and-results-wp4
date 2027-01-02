# B — RGB-D 3DGS SLAM and 3DGS mapping with loop closure / pose graph / BA as baselines for correcting inaccurate given poses

Compiled 2026-12-30. Marks used:
- **[T]** number read directly from the paper's table (arXiv HTML parsed by script). **[C]** read in the official source code. **[S]** obtained through a summarising fetch tool, so less certain. **[N]** carried over from our earlier notes, not re-checked.
- **Class a** = same data and similar injected noise; **class b** = same data, no injected noise; **class c** = other data.
- Nothing was installed or run. All statements on CUDA 12.8 / 12 GB are inferences from version files unless marked otherwise.
- "fr3/office" = freiburg3_long_office_household (confirmed for 2DGS-SLAM, LoopSplat-type configs and ProbProj; assumed elsewhere).

## 0. Directly quotable: published numbers usable without a rerun

### Takeaway
**No class a hit.** No Gaussian or neural RGB-D paper was found that starts from perturbed or drifting given poses on fr1/desk or fr3/office and reports the corrected result. What exists is class b: SLAM systems that ignore any given pose and run on the clean video. From those, **only the SE(3)-aligned ATE can be set next to ours, as an external reference line**. No published PSNR matches our protocol (held-out views at mocap poses, no alignment, no test-time optimisation).

### Cited Findings

**Table 0.1. Class b, quotable per-sequence values. RGB-D input, no injected noise.** ATE RMSE in cm, PSNR in dB, order fr1/desk / fr3/office.

| System | ATE | PSNR | Rendered views and poses | ATE alignment | Source |
|---|---|---|---|---|---|
| SplaTAM (no loop closure) | 3.35 / 5.16 [T] | 22.00 / 21.90 [T], measured by the Gaussian-SLAM authors | training views, estimated poses | rigid Horn, no scale [N, code]; code averages per-frame errors | [SplaTAM Tab. 1](https://arxiv.org/html/2312.02126); [Gaussian-SLAM Tab. 2](https://arxiv.org/html/2312.10070) |
| MonoGS RGB-D (window BA, no loop closure) | 1.50 / 1.49 [T], keyframes only, 3 runs | no per-sequence value in own paper; TUM mean 21.89 without SH, 24.37 with SH [T] | every 5th frame, keyframes excluded, at the tracked poses [C] | SE(3) for RGB-D [C] | [MonoGS Tab. 1, 15](https://arxiv.org/html/2312.06741); [eval_utils.py](https://github.com/muskie82/MonoGS/blob/main/utils/eval_utils.py) |
| Gaussian-SLAM | 2.6 / 4.6 [T, Tab. 10]; LoopSplat lists 2.73 / 5.31 | 24.01 / 26.13 [T] | along the estimated trajectory, on local submaps | rigid, no scale [N, code] | [Gaussian-SLAM](https://arxiv.org/html/2312.10070); [LoopSplat Tab. 4](https://arxiv.org/html/2408.10154) |
| **LoopSplat** (loop closure + submap PGO) | **2.08 / 3.22** [T] | **22.03 / 23.47** [T] | training views, estimated poses, merged global map after 30K refinement | rigid, no scale [C]; the code also writes an unaligned ATE | [LoopSplat Tab. 4, E.2](https://arxiv.org/html/2408.10154); [evaluate_trajectory.py](https://github.com/GradientSpaces/LoopSplat/blob/main/src/evaluation/evaluate_trajectory.py) |
| **2DGS-SLAM** (loop closure + PGO, TRO 2026) | **1.84 / 1.97** [T] | none on TUM | – | SE(3) [C] | [2DGS-SLAM Tab. III](https://arxiv.org/html/2506.00970); [eval_utils.py](https://github.com/PRBonn/2DGS-SLAM/blob/main/utils/eval_utils.py) |
| GauS-SLAM | 1.82 / 1.47 [T] | 23.73 / 24.92 [T] | not established here | not stated [N] | [GauS-SLAM Tab. 9](https://arxiv.org/html/2505.01934) |
| GS-ICP SLAM (30 FPS cap) | 2.7 / 2.7 [T] | TUM mean 20.72 [T] | not stated [N] | not stated [N] | [GS-ICP SLAM Tab. 2, 4](https://arxiv.org/html/2403.12550) |
| Photo-SLAM RGB-D (ORB-SLAM3 poses + 3DGS) | 2.603 / 1.001 [T] | 20.870 / 22.744 [T] | every tracked frame of the estimated trajectory, i.e. training and non-training views mixed [C] | evo, `align=True`, scale only by option [C] | [Photo-SLAM Tab. 2](https://arxiv.org/html/2311.16728); [Photo-SLAM-eval run.py](https://github.com/HuajianUP/Photo-SLAM-eval/blob/main/run.py) |
| ORB-SLAM3 RGB-D (run by the Photo-SLAM authors) | 1.724 / 1.698 [T] | – | – | same tool [inferred] | [Photo-SLAM Tab. 2](https://arxiv.org/html/2311.16728) |

**Table 0.2. Reruns under one common protocol: SEGS-SLAM (ICCV 2025), Tables 9 and 11 [T].** "we only calculate the average metrics over novel views for all methods … average across five runs … no training views are included … no masks". This is the most uniform per-sequence novel-view table found. The pose used for each novel view was not established; for SLAM output it is presumably the estimated pose. ATE alignment not established. — [SEGS-SLAM](https://arxiv.org/html/2501.05242)

| System (RGB-D) | ATE fr1/desk / fr3/office | PSNR fr1/desk / fr3/office |
|---|---|---|
| SplaTAM | 5.102 / 3.329 | 21.02 / 19.81 |
| MonoGS | 1.531 / 1.535 | 23.59 / 24.29 |
| GS-ICP SLAM | 3.539 / 2.972 | 15.67 / 19.25 |
| RTG-SLAM | 1.582 / 0.996 | 13.62 / 18.70 |
| Photo-SLAM | 3.578 / 1.696 | 20.14 / 20.68 |
| Photo-SLAM-30K | – | 21.78 / 21.84 |
| SEGS-SLAM (ORB-SLAM3-based) | 3.187 / 1.026 | 25.29 / 26.46 |
| ORB-SLAM3 | **5.056** / 1.143 | – |

Caution: the SplaTAM row is nearly the reverse of SplaTAM's own values (3.35 / 5.16), and ORB-SLAM3 on fr1/desk is 5.06 here against 1.7 elsewhere.

**Table 0.3. Closest published match in frame density and held-out views: On-the-fly NVS (Meuleman et al., ACM TOG 2025) [T].** — [On-the-fly NVS Tab. 1, 3, 5 and Sec. 5.1](https://arxiv.org/html/2506.05558)
- Data: fr1, fr2, fr3. The offline methods train on **every 3rd frame of fr1 and every 10th of fr3**. Every 30th frame is a held-out test view. RGB only.
- Only the **mean over the three sequences** is printed; no per-sequence table was found.

| Method | TUM mean PSNR / SSIM / LPIPS |
|---|---|
| COLMAP + 3DGS (30k) | 25.34 / 0.881 / 0.157 |
| COLMAP + 3DGS (7k) | 24.75 / 0.874 / 0.175 |
| GLOMAP + Taming 3DGS (7k) | 25.29 / 0.868 / 0.191 |
| On-the-fly NVS | 23.02 / 0.821 / 0.250 |
| Photo-SLAM | 19.30 / 0.700 / 0.382 |
| MonoGS (monocular use, no depth stated) | 16.60 / 0.682 / 0.381 |

- Test cameras get their pose from each method itself: test frames take part in pose estimation, only the Gaussian update is skipped for them. This is not our "mocap pose, no test-time optimisation". — [On-the-fly NVS](https://arxiv.org/html/2506.05558); the same protocol is described in [ProbProj](https://arxiv.org/html/2612.18122v2) as "test frames participate in pose optimization during training but do not update the scene representation".
- Per-sequence values from papers that reuse this protocol:
  - ProbProj [T/text], RGB, Sim(3)-aligned pose errors: fr1/desk PSNR 24.71 (On-the-fly NVS) → 26.31 dB (+ ProbProj). TUM mean 25.83 → 26.44 dB; APE 0.3243 → 0.1702 m. — [ProbProj](https://arxiv.org/html/2612.18122v2)
  - Hierarchical Incremental Beta Splatting [T]: fr1/desk 23.93 dB; ATE 0.55 % of the trajectory extent, against **COLMAP pseudo ground truth**, not mocap. — [Beta Splatting Tab. 13, 14](https://arxiv.org/html/2611.08288)

**Table 0.4. Given poses from a front end, then joint 3DGS pose refinement, on our two sequences: LGSBA (Sensors 2025) [S].** — [LGSBA](https://www.mdpi.com/1424-8220/25/13/4151)

| 30K iterations | fr1 desk PSNR | fr3 long office PSNR |
|---|---|---|
| 3DGS on ORB-SLAM poses (frozen) | 26.6830 | 27.8335 |
| LGSBA (3DGS + sliding-window pose refinement from ORB-SLAM poses) | 28.1143 | 28.6190 |

- Pose error (APE, cm): fr1 desk **1.3382 → 2.1502**, i.e. worse after 3DGS refinement. A second row labelled "fg2 long office" reads 0.8744 → 8.0663; its sequence is unclear. The paper itself says LGSBA "increased Absolute Pose Error (APE) and Root Mean Square Error (RMSE) in most scenarios". The table was garbled in extraction; check it by eye before citing.
- The article states no train/test split and no alignment. It mentions "controlled pose errors" but never describes them, so it is **not** a class a hit.
- Code: [worse-pose-but-better-3DGS](https://github.com/wla-98/worse-pose-but-better-3DGS) (ROS Noetic, CUDA 11.8).

**Class c, noise injected but other data**
- CF-Splat, BundleFusion apt0, 3DGS trained **without any pose correction**; per-axis standard deviations [T/text]: 0°/0 cm 28.08 dB; 0.1°/0.5 cm 26.56; 0.3°/2 cm 23.00; 1.0°/5 cm 19.62 dB. "Camera pose perturbations are applied to both the input and test views." — [CF-Splat Tab. VII](https://arxiv.org/html/2610.22108)
- Neural RGB-D, synthetic "whiteroom": pose refinement robust to 3 cm / 3° [N]. — [Neural RGB-D](https://ar5iv.labs.arxiv.org/html/2104.04532)
- Zhu et al., ICL-NUIM with simulated camera shake and depth noise (the true path is shaken, not the given poses): ATE 0.205 cm vs SplaTAM 0.739, Gaussian-SLAM 0.608, MonoGS 7.733 [S]. No TUM results. — [Zhu et al.](https://arxiv.org/html/2409.20111)

**Class b, but only fr3 and only a pose number**
- Gradient-SDF bundle adjustment, 30 keyframes, fr3/household: translation RMSE 2.1 cm after depth tracking → 0.6 cm after BA; BAD SLAM 1.5 cm [T]. This is a before → after pose correction, but the start is real tracking error of 2.1 cm, the map is an SDF, and fr1/desk is missing. — [Gradient-SDF Tab. 2](https://arxiv.org/html/2111.13652)

### Inferences: what may and may not be compared

| Number | May be set next to ours | May not |
|---|---|---|
| ATE in Tables 0.1 and 0.2 | Our ATE **after the same SE(3) alignment**, per sequence, labelled "published value, full 30 Hz video, no given poses" | Our unaligned pose error. Any claim that these systems "correct" our perturbation. Differences below about 1 cm (reruns of one system differ that much) |
| PSNR in Table 0.1 | Nothing directly | Our PSNR: training or mixed views, estimated poses, full resolution, other frames |
| PSNR in Table 0.2 | At most "typical novel-view PSNR of RGB-D GS-SLAM on this sequence", in text | A ranking against our PSNR: view selection and the pose of the view differ |
| PSNR in Table 0.3 | Mean level of 3DGS at a similar frame density, in text | Per-scene comparison; it includes fr2/xyz, and test poses are self-estimated |
| Table 0.4 | A **qualitative** precedent on the same sequences: photometric pose refinement inside 3DGS raised PSNR and worsened pose | A numerical baseline, since split and alignment are unknown |

- Why the class b ATE is independent of our noise level: these systems never read the given poses (apart from frame 0). Their line is therefore the same for every degradation, exactly like our ORB-SLAM3 reference.
- They also see more data: 595 frames on fr1/desk and 2585 on fr3/office in LoopSplat ([LoopSplat supplement, sub-table "(c) TUM-RGBD"](https://arxiv.org/html/2408.10154)), against our 186–215.
- **Quoted numbers cannot fill the gap of an external 3DGS baseline that starts from our poses.** They can only show where independent RGB-D GS systems land on the same sequences. A baseline in the strict sense needs a run (Section 1).

### Gaps
- **Searches run for class a, all negative**:
  1. noisy camera poses + TUM fr1/desk fr3/office + PSNR/ATE table;
  2. synthetic pose noise added to ground truth + freiburg1_desk + NeRF/Gaussian joint refinement;
  3. drifting odometry input + long_office_household + synthetic yaw drift;
  4. neural RGB-D reconstruction + noisy initial poses + TUM fr3/office;
  5. "TUM" + "noisy poses / pose noise / perturbed poses" + ablation 2026;
  6. bundle-adjusting NeRF/SDF + TUM + initial pose perturbation;
  7. Gaussian SLAM + corrupted odometry initial guess + TUM;
  8. held-out 3DGS on TUM at mocap poses, per scene;
  9. odometry prior / pose prior / loosely coupled / ARKit / VIO + 3DGS (three variants).
- Search does not prove absence. Papers that hide such a test in a supplement may be missed.
- Per-sequence results of On-the-fly NVS were not found in the arXiv HTML.

## 0b. Evidence that ORB-SLAM poses are a fair or strong reference against 3DGS tracking

### Takeaway
There is quotable support, mainly on ATE: several 3DGS papers state themselves that ORB-SLAM or decoupled tracking is more accurate on TUM. There is also counter-evidence that should not be hidden, especially on fr1/desk.

### Cited Findings
**Supporting**
- MonoGS supplement: "Though ORB-SLAM is best in terms of ATE (Tab.1 main), we find no significant difference across the rendering metrics". Its own table shows ORB poses + offline 3DGS at 25.12 dB (25.44 with SH) against MonoGS 21.89 (24.37 with SH), TUM mean. ORB-SLAM2 ATE mean 1.00 vs MonoGS 1.47 cm. [T] — [MonoGS](https://arxiv.org/html/2312.06741)
- GS-ICP SLAM: "decoupled methods exhibit better performances in tracking". TUM mean: ORB-SLAM3 1.3 and Photo-SLAM 1.3 cm against 2.4–4.0 cm for the coupled systems. [T] — [GS-ICP SLAM](https://arxiv.org/html/2403.12550)
- LoopSplat: "performs the best among coupled SLAM, further closing the gap to sparse solver-based SLAM". Five-sequence mean 3.33 cm vs ORB-SLAM2 1.98. [T] — [LoopSplat](https://arxiv.org/html/2408.10154)
- 2DGS-SLAM (TRO 2026): "still falls slightly short of ORB-SLAM2" on TUM; 2.74 vs 2.0 cm mean, 1.97 vs 1.0 on fr3/office. [T] — [2DGS-SLAM](https://arxiv.org/html/2506.00970)
- Dual Covariance GS-SLAM (Sept 2026): ORB-SLAM3 1.7 / 1.7 cm, best coupled system in its table 1.94 / 2.00–2.23. On six harder TUM sequences the mean is ORB-SLAM3 5.35 cm vs 7.12–22.33 for coupled systems. Without trajectory alignment, RPE over 1 s is 5.02 cm / 1.76° vs 4.05 / 2.20° for its own method and 10.92 / 3.73° for GS-ICP. [T] — [Dual Covariance GS-SLAM](https://arxiv.org/html/2609.25746)
- xr-splat, personal repository, fr1/desk, 16 held-out views: 3DGS on ORB-SLAM3 poses 23.85 dB vs COLMAP poses 23.98 dB; ATE 1.89 vs 2.04 cm, **Sim(3)**-aligned. Not peer-reviewed. [S] — [xr-splat](https://github.com/ingon-kim/xr-splat)
- LGSBA: 3DGS-based refinement of ORB-SLAM poses raised the pose error on most sequences (Table 0.4). [S] — [LGSBA](https://www.mdpi.com/1424-8220/25/13/4151)

**Contradicting**
- On fr1/desk alone, MonoGS (1.50 cm) is slightly better than ORB-SLAM2 (1.60) in MonoGS's table. — [MonoGS](https://arxiv.org/html/2312.06741)
- SEGS-SLAM's five-run rerun gives ORB-SLAM3 RGB-D **5.056 cm** on fr1/desk (1.143 on fr3/office); TUM mean 2.196 against MonoGS 1.502 and RTG-SLAM 0.985. — [SEGS-SLAM Tab. 11](https://arxiv.org/html/2501.05242)
- On Replica the order reverses: MonoGS 38.94 vs ORB+GS 37.11 dB. — [MonoGS](https://arxiv.org/html/2312.06741)
- MonoGS's authors read their own table as "no significant difference" in rendering, so the 3.2 dB gap must be cited as our reading of Table 15, not as their claim.

### Inferences
- A defensible sentence: "On TUM RGB-D, feature-based RGB-D SLAM is at least as accurate on average as 3DGS systems that track photometrically [GS-ICP, LoopSplat, 2DGS-SLAM], so ORB-SLAM3 is used as an external reference." Not defensible: "ORB-SLAM3 is better than 3DGS pose correction". No source compares it with 3DGS correction of *given noisy* poses.
- Our own ORB-SLAM3 error on fr1/desk should be printed, because published reruns range from 1.7 to 5.1 cm.

## 1. Can the system start tracking from an externally given pose?

### Takeaway
**2DGS-SLAM is the best fit: the released code already has a switch, `use_odom_init_guess`, that initialises each frame from the relative motion in the pose file.** LoopSplat and Gaussian-SLAM have an `odometry_type` switch whose `gt` mode takes the file's pose as is, and one clear place to add a prior. SplaTAM and MonoGS need a change of a few lines. All of them take the pose file of the dataset as "ground truth", so the perturbed poses can be fed by replacing `groundtruth.txt`.

### Cited Findings (all [C])

| System | How a frame is initialised | Flags and the place to change |
|---|---|---|
| **2DGS-SLAM** | previous estimate; with `Training.use_odom_init_guess: True`, `odom_rel = gt_pose @ inv(prev_gt_pose)`, `init_pose = odom_rel @ cameras[last_idx].T` | `utils/slam_frontend.py`, `run()`; default False, not listed in the TUM config. Frame 0 takes the file's pose. `utils/pgo.py` already has `add_pose_prior()` and `add_odometry_factor()`. `Dataset.frame_step` is 2 on TUM. — [slam_frontend.py](https://github.com/PRBonn/2DGS-SLAM/blob/main/utils/slam_frontend.py), [pgo.py](https://github.com/PRBonn/2DGS-SLAM/blob/main/utils/pgo.py), [TUM config](https://github.com/PRBonn/2DGS-SLAM/blob/main/configs/tum/base_config.yaml) |
| **LoopSplat** (same tracker as Gaussian-SLAM) | constant speed | `tracking.odometry_type`: `gt` / `const_speed` / `odometer` / `previous`; `help_camera_initialization`. Change: one more branch in `Tracker.track()`, `init_c2w = prev_c2ws[-1] @ inv(given[t-1]) @ given[t]`. Frames 0 and 1 take the file's pose. The loader re-bases all poses to frame 0. — [tracker.py](https://github.com/GradientSpaces/LoopSplat/blob/main/src/entities/tracker.py), [gaussian_slam.py](https://github.com/GradientSpaces/LoopSplat/blob/main/src/entities/gaussian_slam.py), [datasets.py](https://github.com/GradientSpaces/LoopSplat/blob/main/src/entities/datasets.py) |
| SplaTAM | constant velocity (`forward_prop=True`) | `tracking.use_gt_poses` (then no tracking at all); change `initialize_camera_pose()` in `scripts/splatam.py`. Frame 0 defines the frame. — [splatam.py](https://github.com/spla-tam/SplaTAM/blob/main/scripts/splatam.py) |
| MonoGS | previous pose, `viewpoint.update_RT(prev.R, prev.T)` | `tracking()` in `utils/slam_frontend.py`; no flag. "Initialise the frame at the ground truth pose" for frame 0. — [slam_frontend.py](https://github.com/muskie82/MonoGS/blob/main/utils/slam_frontend.py) |
| GS-ICP SLAM | previous pose, `initial_pose = self.poses[-1]`, then `self.reg.align(initial_pose)` | one line in `mp_Tracker.py`; no flag. — [mp_Tracker.py](https://github.com/Lab-of-AI-and-Robotics/GS_ICP_SLAM/blob/main/mp_Tracker.py) |
| RTG-SLAM | ICP relative pose, then an ORB-SLAM2 back end | `use_gt_pose` (no tracking); `use_orb_backend`. A prior would have to enter ICP and the ORB back end. — [tracker.py](https://github.com/MisEty/RTG-SLAM/blob/main/SLAM/multiprocess/tracker.py) |
| CG-SLAM | constant speed, `pose_guess @ delta_pose` | `tracking_so3()` in `CG_SLAM.py`; no flag. — [CG_SLAM.py](https://github.com/hjr37/CG-SLAM/blob/main/CG_SLAM.py) |

**Systems that use odometry or external poses by design**
- gtsam-splatfactors (personal repository, MIT): iSAM2 factor graph + gsplat. The README says wheel odometry can "plug in as standard GTSAM factors on the same graph"; `add_keyframe(image, depth)` takes no pose. Its fr1/desk ATE is **11.3 cm** after loop closure (18.9 without). [S] — [gtsam-splatfactors](https://github.com/jashshah999/gtsam-splatfactors)
- LGSBA: accepts key-frame poses "generated by any frontend algorithms" and refines them in a seven-frame window. [S] — [LGSBA](https://www.mdpi.com/1424-8220/25/13/4151)
- GSFusion reads the dataset poses; its README describes interpolating the ground-truth poses and no pose correction was seen. — [GSFusion](https://github.com/ethz-mrl/GSFusion)
- MM3DGS-SLAM and VIGS-SLAM use IMU data, which our setting does not have. — [MM3DGS-SLAM](https://github.com/VITA-Group/MM3DGS-SLAM); [VIGS-SLAM](https://github.com/cvg/VIGS-SLAM)

### Inferences
- **All these entry points use the given poses only as relative motion.** That suits drift: relative motion under our drift is almost exact. It suits independent jitter badly: the difference of two jittered poses carries √2 times the noise, about 6° and 11–18 cm at L5.
- **Frame 0 fixes the map's frame.** Under jitter, frame 0 is itself perturbed, so the whole map inherits its error and an unaligned score is ruined. A fair run must place the output by one rigid fit to the *given* trajectory (never to mocap), as done for ORB-SLAM3.
- LoopSplat with `odometry_type: gt` would be "given poses + LoopSplat's submap loop closure": tracking off, correction only by loops. As written it is broken for this use, because after a pose-graph update the next frames again take the raw given pose. The relative form above is needed.

### Gaps
- Pose input was not checked in the source of DROID-Splat, HI-SLAM2, WildGS-SLAM, Splat-SLAM, GauS-SLAM and Photo-SLAM.

## 2. Loop closure and update of the Gaussians

### Takeaway
LoopSplat and 2DGS-SLAM close loops, optimise a pose graph and move the Gaussians, with public code. SplaTAM, MonoGS and GS-ICP SLAM do not close loops, so they are weak candidates for drift.

### Cited Findings
- **LoopSplat** [C]: NetVLAD detection between submaps, 3DGS registration for loop edges, Open3D pose graph with identity odometry edges, then a rigid transform per submap for poses and Gaussians. A loop needs at least 4 submaps and a gap of more than 3. A new submap starts after 0.5 m or 50°. In the paper: 14 submaps / 7 loops on fr1/desk, 39 / 5 on fr3/office. — [lc.py](https://github.com/GradientSpaces/LoopSplat/blob/main/src/entities/lc.py); [LoopSplat supplement, sub-table "(c) TUM-RGBD"](https://arxiv.org/html/2408.10154)
- **2DGS-SLAM**: MASt3R (or ICP) relocalisation, GTSAM pose graph over all frames, splats move with their keyframe. `old_than_N_keyframe: 12`. [C/S] — [config](https://github.com/PRBonn/2DGS-SLAM/blob/main/configs/tum/base_config.yaml); [paper](https://arxiv.org/html/2506.00970)
- MonoGS has no explicit loop closure and refines a window of 8 keyframes. — [MonoGS](https://arxiv.org/html/2312.06741)
- RTG-SLAM corrects through ORB-SLAM2, so it is the same family as our existing reference. [C] — [tracker.py](https://github.com/MisEty/RTG-SLAM/blob/main/SLAM/multiprocess/tracker.py)
- CG-SLAM uses its "loop detector" to select keyframes for window BA; no pose graph was seen in the main file. [C] — [CG_SLAM.py](https://github.com/hjr37/CG-SLAM/blob/main/CG_SLAM.py)
- LightSplat (loop closure, 2.02 / 3.54 cm) and Zhu et al. (loop closure + Gaussian update): no code link found. [S] — [LightSplat](https://arxiv.org/html/2609.07274); [Zhu et al.](https://arxiv.org/html/2409.20111)

### Inferences
- LoopSplat corrects per submap (0.5 m / 50°). It cannot remove per-frame jitter through loops; only its tracker can.

## 3. Convergence limits and sparse frames

### Takeaway
Sparse frames are the main risk. Our training subset moves about as much between frames as our L5 noise, several times more than these trackers are tuned for.

### Cited Findings
- Average frame motion, TUM: 1.39 cm and 1.37° per frame; ScanNet++: 14.77 cm and 13.43°. LoopSplat uses 300 tracking iterations there. [T] — [LoopSplat Tab. B.1, C.1](https://arxiv.org/html/2408.10154)
- GauS-SLAM evaluates several systems only on the first 250 ScanNet++ frames, "as the large camera disparity in later frames often led to tracking failures". [T] — [GauS-SLAM Tab. 2](https://arxiv.org/html/2505.01934)
- SplaTAM loses accuracy without velocity propagation (0.27 → 2.95 cm, Replica) and fails at 10× motion (263 cm mean) [N]. — [SplaTAM](https://arxiv.org/html/2312.02126); [CorrGS](https://arxiv.org/html/2501.14319)
- MonoGS converges in 82 % of trials from 0.2–1.2 m translation offsets, but against a map trained with good poses and with 1,000 iterations; tracking uses 100 [N]. — [MonoGS](https://arxiv.org/html/2312.06741)
- ProbProj: on sequences with larger inter-frame motion "the original CF-3DGS often fails at the first pairwise tracking step". — [ProbProj](https://arxiv.org/html/2612.18122v2)
- 2DGS-SLAM's paper gives no low-frame-rate test. [S] — [2DGS-SLAM](https://arxiv.org/html/2506.00970)

### Inferences
- Path length and rotation from the TUM page [N], divided by our frame counts (assuming 215 for fr1 and 186 for fr3): about **4 cm / 2.5° per step on fr1 and 12 cm / 5° on fr3**. That is 3–8× the average TUM frame motion.
- So under drift a good relative prior helps a lot (it removes this step), while under L5 jitter the prior is no better than none on fr3 and worse on fr1.
- The literature's constant-velocity assumption gets weaker at this spacing. Expect failures on fr3 with subset-only input unless the prior is used.

### Gaps
- No paper reports any of these systems on fr3 at every 10th frame with RGB-D. This needs a trial run.

## 4. Code, licence, installation, VRAM

### Takeaway
2DGS-SLAM is recent, MIT-licensed, compiles against the installed PyTorch and is the lowest installation risk. The 2024 systems pin PyTorch 1.12–2.1 and CUDA 11.6–12.1, which do not support a Blackwell GPU, so their extensions must be rebuilt.

### Cited Findings
Repository data from the GitHub API on 2026-12-30.

| System | Licence | Last push | Pinned environment | VRAM / runtime reported |
|---|---|---|---|---|
| [2DGS-SLAM](https://github.com/PRBonn/2DGS-SLAM) | MIT | 2026-12-05 | "PyTorch 2.0+", tested CUDA 11.8 / 12.1; extensions built against the installed Torch | 10,822 MB peak, 0.92 FPS on ScanNet scene0000, A6000 [S] |
| [LoopSplat](https://github.com/GradientSpaces/LoopSplat) | MIT | 2025-02-03 | PyTorch 2.1.2, CUDA 12.1, faiss-gpu 1.8, three git rasteriser packages, hloc | tested on RTX 3090 / 4090 / A6000 |
| [Gaussian-SLAM](https://github.com/VladimirYugay/Gaussian-SLAM) | MIT | 2024-07-03 | not checked | – |
| [SplaTAM](https://github.com/spla-tam/SplaTAM) | BSD-3 | 2024-06-19 | PyTorch 1.12.1, CUDA 11.6 | open issue "CUDA OUT OF MEMORY" |
| [MonoGS](https://github.com/muskie82/MonoGS) | own Imperial College licence | 2024-08-07 | Python 3.7, PyTorch 1.12.1, CUDA 11.6 | several open memory issues |
| [GS-ICP SLAM](https://github.com/Lab-of-AI-and-Robotics/GS_ICP_SLAM) | MIT | 2026-06-20 | loose requirements | 30 FPS on TUM |
| [RTG-SLAM](https://github.com/MisEty/RTG-SLAM) | GPL-3.0 | 2025-12-09 | PyTorch 1.13.1, CUDA 11.7, pytorch3d, ORB-SLAM2 binding | – |
| [CG-SLAM](https://github.com/hjr37/CG-SLAM) | Apache-2.0 | 2026-03-13 | Python 3.8, any matching PyTorch; example cu118 | – |
| [GauS-SLAM](https://github.com/gaus-slam/gaus-slam) | MIT | 2025-05-28 | PyTorch 1.12.1, CUDA 11.6, pytorch3d | – |
| [Photo-SLAM](https://github.com/HuajianUP/Photo-SLAM) | GPL-3.0 | 2024-06-12 | C++ with OpenCV-CUDA, CUDA 11.8 | runs on laptop and Jetson in the paper |
| [DROID-Splat](https://github.com/ChenHoy/DROID-Splat) | Apache-2.0 | 2025-07-12 | CUDA above 12.1 recommended; has `mode=rgbd` | – |
| [HI-SLAM2](https://github.com/Willyzw/HI-SLAM2) | BSD-3 | 2026-10-15 | not checked | – |
| [WildGS-SLAM](https://github.com/GradientSpaces/WildGS-SLAM) | Apache-2.0 | 2026-01-06 | not checked | – |
| [Splat-SLAM](https://github.com/google-research/Splat-SLAM) | Apache-2.0 | 2025-01-05, **archived** | not checked | – |

### Inferences
- 12 GB is tight for 2DGS-SLAM with MASt3R (10.8 GB on a long ScanNet scene). Our subsets are far shorter. `reloc_method: 'icp'` exists in the config as an alternative.
- Setup effort, rough: 2DGS-SLAM low to medium; LoopSplat medium (three CUDA extensions, hloc, faiss); SplaTAM low to medium (one rasteriser); MonoGS medium (old Python); RTG-SLAM and Photo-SLAM high.

### Gaps
- No code was found or looked up successfully for GLC-SLAM, VarSplat and LightSplat (the GitHub search was rate-limited; treat as unknown).
- Whether any of these builds on CUDA 12.8 was not tested.

## 5. Verdict per candidate

### Takeaway
No candidate is a direct baseline out of the box in the strict sense. **First choice: 2DGS-SLAM with `use_odom_init_guess: True`. Second: LoopSplat with a relative-pose prior.** The rest are for citation, or a cheap extra (SplaTAM).

### Cited Findings
The facts behind each verdict are in Sections 0–4; no new sources here.

| Candidate | Verdict | Reason |
|---|---|---|
| **2DGS-SLAM** | baseline with small adaptation | prior switch exists, loop closure, moves the map, peer-reviewed, MIT, recent; quotable ATE 1.84 / 1.97 |
| **LoopSplat** | baseline with adaptation | one branch to add; best-known 3DGS loop closure; quotable ATE and PSNR per sequence |
| SplaTAM | optional, with adaptation | simplest edit, most cited; no loop closure, so it cannot repair drift by design |
| MonoGS | citation (ATE), optional run | best coupled ATE on these two sequences; no loop closure; old environment |
| Gaussian-SLAM | citation only | LoopSplat supersedes it with the same tracker |
| GS-ICP SLAM | citation only | one-line prior, but depth-only tracking and no loop closure |
| Photo-SLAM, RTG-SLAM, SEGS-SLAM | citation only | pose comes from ORB-SLAM, already covered by our reference |
| CG-SLAM, GauS-SLAM | citation only | no drift correction seen (CG-SLAM) or old environment (GauS-SLAM) |
| GS-SLAM, GLC-SLAM, LightSplat, Zhu et al., VarSplat | citation only | no usable code confirmed |
| Splat-SLAM, HI-SLAM2, WildGS-SLAM | citation only | RGB / monocular systems [Splat-SLAM verified as RGB-only; the others from earlier notes or background] |
| DROID-Splat | citation, possible run | has RGB-D mode, but learned dense BA ignores given poses as far as checked |
| gtsam-splatfactors | not suitable | 11.3 cm on fr1/desk, personal project |
| LGSBA | citation, qualitative | refines given poses on our sequences, but protocol undocumented and pose error rises |

### Inferences: what a fair comparison looks like
1. Same frames, same perturbed poses, same seeds as our methods; no mocap pose anywhere. The systems read `groundtruth.txt`, so it must contain the perturbed poses; reference poses stay in a separate file used only for scoring.
2. Export the corrected trajectory, place it by one rigid fit to the given trajectory, then train the same Splatfacto with frozen cameras. This isolates pose quality from the renderer, as done for ORB-SLAM3. The system's own map can be reported in addition.
3. Report the unperturbed input too, to show the damage or gain on clean poses.
4. Smallest useful set: 2DGS-SLAM on both scenes under yaw drift L5, translation drift L5, one jitter L5 and clean: 8 runs plus 8 Splatfacto trainings. Do a one-scene fr3 trial first, because of the frame spacing.
5. State the design limit openly: these systems were built for video at 30 Hz without given poses. A failure on sparse jittered input shows a mismatch of setting, not that the method is poor.

### Gaps
- Whether 2DGS-SLAM tracks our subset at all is unknown until it is tried.
- The effect of `use_odom_init_guess` is not reported in the paper as far as read (the last quarter of the page was not read by the summariser).
