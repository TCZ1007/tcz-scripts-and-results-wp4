# A: Published 3DGS methods that refine given, inaccurate poses: quotable numbers and runnable baselines

Status 2026-12-30. Nothing was installed or run.

**Verification marks**
- **[P]** read on the primary source (paper HTML/PDF, or source code fetched from the repository).
- **[P-x]** primary source read through an extraction tool; check the table before printing it.
- **[S]** secondary source or search summary only.
- **[I]** my inference or arithmetic.

**Comparability classes** (requested by the coordinator)
- **a**: same data (TUM fr1/desk or fr3/long_office_household) and similar injected or drifting input poses.
- **b**: same data, other pose error.
- **c**: other data.

**Our setting:** no alignment, no test-time pose optimisation (TTO), held-out views at mocap poses.

---

## 0. Directly quotable

### Takeaway
- **No class (a) hit was found.** I found no paper that starts from perturbed or drifting per-frame poses on fr1/desk or fr3/long_office_household, refines them with a 3DGS map, and reports pose error or PSNR. This is "not found in the searches listed below", not proof that none exists.
- **Two class (b) sources are useful as context, not as a baseline column:**
  - LGSBA: 3DGS on ORB-SLAM poses, without and with photometric pose refinement, on both of our sequences.
  - MonoGS supplement, Table 15: 3DGS trained on ORB-SLAM poses against coupled 3DGS tracking, mean over TUM.
- **The closest match in noise is on other data.** Look Gauss, No Pose perturbs Replica poses with std 0.05 in the tangent space, about 5 deg and 8.7 cm RMS [I]. That is close to our L5, but it is scored after Procrustes with 200 TTO steps and has no frozen row.
- No published number found here can stand next to ours in the same table column.

### Cited Findings

#### 0.1 Class (b): LGSBA, on both of our sequences
Pipeline: ORB-SLAM keyframe poses, then 3DGS, then refinement of the poses with a sliding-window rendering loss. PSNR in dB at 30k iterations.

| Sequence | 3DGS, COLMAP poses | 3DGS, ORB-SLAM poses | Scaffold-GS, ORB-SLAM poses | LGSBA (poses refined) |
|---|---|---|---|---|
| fr1/desk | 26.1006 | 26.6830 | 30.6417 | 28.1143 |
| fr3/long office | 28.5634 | 27.8335 | 28.3261 | 28.6190 |

- COLMAP and ORB-SLAM columns: Table 1 of the preprint. Other columns: Table 2 of the preprint, which matches Table 1 of the journal version. [P-x] — [LGSBA preprint](https://www.preprints.org/frontend/manuscript/ddecffbfbb0306ab43042be32552275f/download_pub); [LGSBA, Sensors 25(13):4151](https://www.mdpi.com/1424-8220/25/13/4151)

Pose error against motion capture (preprint Table 3; Table 2 in the journal version), APE in cm:

| Sequence | Before LGSBA (ORB-SLAM) | After LGSBA |
|---|---|---|
| fr1/desk | 1.3382 | 2.1502 |
| fr3/long office | 0.8744 | 8.0663 |

- The row labels are garbled in the extracted table. The before/after assignment follows the journal text, which says fr2/desk rises "from 0.46 cm to 4.17 cm"; those are the first values of the two rows. **Check the PDF before quoting.** [P-x] — [LGSBA preprint](https://www.preprints.org/frontend/manuscript/ddecffbfbb0306ab43042be32552275f/download_pub); [LGSBA, Sensors](https://www.mdpi.com/1424-8220/25/13/4151)
- Authors: "LGSBA slightly increased APE and RMSE compared to the poses estimated directly by ORB-SLAM. However, from the rendering perspective, LGSBA significantly improved the final image quality." [P-x] — [LGSBA preprint](https://www.preprints.org/frontend/manuscript/ddecffbfbb0306ab43042be32552275f/download_pub)
- Not stated: train/test split, resolution, TTO, trajectory alignment. [P-x] — [LGSBA, Sensors](https://www.mdpi.com/1424-8220/25/13/4151)
- Input error is real ORB-SLAM error (about 1 cm), not injected noise. PSNR may be on training views; the paper does not say. [I]

#### 0.2 Class (b): MonoGS supplement, "Mapping Performance with ORB-SLAM"
Table 15, mean over TUM RGB-D, RGB-D input. [P] — [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741)

| Method | PSNR | SSIM | LPIPS |
|---|---|---|---|
| MonoGS, no SH | 21.89 | 0.733 | 0.327 |
| MonoGS, with SH | 24.37 | 0.804 | 0.225 |
| ORB+GS, no SH | 25.12 | 0.837 | 0.161 |
| ORB+GS, with SH | 25.44 | 0.842 | 0.146 |

- ORB+GS: "We have run RGB-D ORB-SLAM to recover the poses and train 3DGS with the poses and sensor depth of the keyframes, equivalent to performing offline splatting." [P] — [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741)
- **The authors do not claim that ORB+GS is better.** Same section: "Though ORB-SLAM is best in terms of ATE (Tab.1 main), we find no significant difference across the rendering metrics." The table shows +1.07 dB for ORB+GS with SH and +3.23 dB without [I]. On Replica the order reverses (37.11 against 38.94 dB). [P] — [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741)
- The main paper renders every fifth frame and excludes keyframes; whether this also holds for ORB+GS is not stated. The ORB-SLAM version is not named in that section. No per-sequence values. [P] — [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741)

#### 0.3 Class (b): tracking error of ORB-SLAM and 3DGS trackers on our sequences
These support ORB-SLAM3 as a strong reference. They do not test pose correction. ATE RMSE in cm.

| Source | Method | fr1/desk | fr3/office |
|---|---|---|---|
| MonoGS, Table 1 (RGB-D) | ORB-SLAM2 | 1.60 | 1.00 |
| same | MonoGS | 1.50 | 1.49 |
| Dual Covariance GS SLAM, Table I | ORB-SLAM3 | 1.7 | 1.7 |
| same | Photo-SLAM (ORB-SLAM3 front end) | 2.6 | 1.0 |
| same | GS-ICP SLAM | 2.7 | 2.7 |
| same | SGAD-SLAM | 2.2 | 2.0 |
| same | authors' method | 1.94 | 2.23 |
| Geometry-Aware Online Mapping, Table IV | ORB-SLAM3 front end (RGB-D) | 1.53 | 0.90 |

- Sources: [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741) [P-x]; [Dual Covariance GS SLAM](https://arxiv.org/html/2609.25746) [P]; [Geometry-Aware Online Mapping](https://arxiv.org/html/2608.14902) [P]
- On harder TUM sequences the gap is larger: Table II average ATE is 5.35 cm for ORB-SLAM3, against 7.12 to 22.33 cm for the coupled 3DGS systems. [P] — [Dual Covariance GS SLAM](https://arxiv.org/html/2609.25746)
- Counter-evidence: on Replica ORB-SLAM3 is worse (0.97 cm against 0.36 cm for SplaTAM, Table V). On fr1/desk MonoGS (1.50) is slightly better than ORB-SLAM2 (1.60). [P] — [Dual Covariance GS SLAM](https://arxiv.org/html/2609.25746); [Gaussian Splatting SLAM](https://arxiv.org/html/2312.06741)

#### 0.4 Other near misses on TUM

| Paper | What it does on TUM | Why it is not class (a) |
|---|---|---|
| ProbProj (2612.18122), Table 1 | Mean over fr1/desk, fr2/xyz, fr3/office. On-the-fly NVS 25.83 dB, APE 0.3243 m, RPE_r 0.760 deg; with ProbProj 26.44 dB, 0.1702 m, 0.586 deg. Text: desk 24.71 to 26.31 dB | Incremental reconstruction of RGB keyframes. The injected-noise tests are on Garden, Bonsai and Counter only. Sim(3)-aligned. Test frames take part in pose optimisation. No frozen or clean row |
| NAP3D (2512.15080) | fr3/long_office_household; random perturbation of -10 to 10 cm and -5 to 5 deg; 40 frames x 16 sensor conditions | **Same sequence and similar magnitude**, but it localises single query frames in a NeRF and does not correct a trajectory or its map. Results are a heatmap and text, no table, no PSNR. Its translation error is 8 to 14 cm worse than PnP |
| GSplatLoc (2412.20056) | fr1/desk 0.931 cm / 1.126 deg; fr3/office 1.197 cm / 0.808 deg | Each frame starts from the ground-truth pose of the previous frame; localisation in a given map; no PSNR |
| On-the-fly NVS (2506.05558), Table 1 | TUM mean 23.02 dB; COLMAP+3DGS 30k 25.34 dB | Pose-free input; averages over sequences only |

- Sources: [ProbProj](https://arxiv.org/html/2612.18122) [P-x]; [NAP3D](https://arxiv.org/html/2512.15080v1) [P-x]; [GSplatLoc](https://arxiv.org/html/2412.20056v2) [P-x]; [On-the-fly NVS](https://arxiv.org/html/2506.05558v1) [P-x]

#### 0.5 Class (c): similar noise, other indoor data. Look Gauss, No Pose on Replica
- Noise: "we perturb the poses by sampling gaussian noise in the tangent space with a standard deviation of 0.05." [P-x] — [paper](https://arxiv.org/html/2410.08743v1)
- Code check: the run script sets `cam_noise=0.05`. The loader right-multiplies each training pose by an independent `SE3.Random(sigma=std)`, and lietorch draws `exp(sigma * randn(6))`. [P] — [noposegs run script](https://raw.githubusercontent.com/Schmiddo/noposegs/main/run/noposegs.sh); [scene/__init__.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/scene/__init__.py); [lietorch groups.py](https://raw.githubusercontent.com/princeton-vl/lietorch/master/lietorch/groups.py)
- **Conversion [I]:** 0.05 rad per axis gives sqrt(3) x 0.05 rad = 4.96 deg RMS rotation, and 0.05 per axis gives 8.7 cm RMS translation if Replica units are metres. Our L5 is about 4.4 deg and 7.5 to 12.6 cm.
- Results, Table III, 8 scenes, about 350 training and 50 test views: mean **34.335 dB**, SSIM 0.934, LPIPS 0.154, RPE_t 1.274, RPE_r 0.283, ATE 0.051. Range over scenes: 28.17 to 42.35 dB, ATE 0.009 to 0.125. Units are not stated. [P-x] — [paper](https://arxiv.org/html/2410.08743v1)
- Protocol: Procrustes for pose metrics; the script renders with `align_cameras test_time_opt_steps=200`. No frozen-noisy row, no clean row, no baseline on Replica. [P] — [paper](https://arxiv.org/html/2410.08743v1); [run script](https://raw.githubusercontent.com/Schmiddo/noposegs/main/run/noposegs.sh)
- If ATE is in metres, 5.1 cm remains after alignment, from about 8.7 cm injected. [I]

#### 0.6 Class (c): GeoTrust-GS, the only complete frozen / refined / clean noise table found in a repository
- Student-style repository, no paper found. Per-camera local noise with presets light 1 deg / 0.5 %, medium 3 deg / 1 %, heavy 6 deg / 2 % of the scene radius (maximum values, not RMS). [P] — [pose_utils.py](https://raw.githubusercontent.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting/main/gaussian-splatting/utils/pose_utils.py)
- Treehill, 10k iterations. Clean: 22.600 dB. Frozen noisy (light / medium / heavy): 19.403 / 17.989 / 16.414 dB. Full method: 22.416 / 22.270 / 22.198 dB. Plain Adam pose optimisation at medium: 19.698 dB. [P] — [README](https://raw.githubusercontent.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting/main/README.md)
- **Weakness:** its geometric anchors are the 3D points of the original COLMAP model, which was built with the clean poses. [P] — [pose_match_utils.py](https://raw.githubusercontent.com/however-yang/GeoTrust-GS-Sparse-Geometric-Trust-Region-Pose-Refinement-for-Robust-3D-Gaussian-Splatting/main/gaussian-splatting/utils/pose_match_utils.py) The high recovery therefore uses information that a noisy input would not have [I]. Not recommended for citation.

### Inferences
- **LGSBA supports our main observation on our own two sequences.** Photometric pose refinement raised PSNR (+1.43 dB on fr1/desk, +0.79 dB on fr3) while the error to mocap grew (1.34 to 2.15 cm, and 0.87 to 8.07 cm). Under our fixed mocap test poses, such a drift would be penalised.
- **The ORB-SLAM3 argument that the sources support:** ORB-SLAM poses followed by offline 3DGS is an established reference pipeline (MonoGS supplement, LGSBA, Photo-SLAM). On TUM its ATE is at least comparable to 3DGS trackers and its rendering is not worse.
- **What the sources do not support:** "ORB-SLAM3 is better than 3DGS pose correction". None of them gives a 3DGS method a noisy trajectory to correct. ORB-SLAM3 also ignores the given poses, so it answers "discard the input and re-estimate", not "correct the input".
- PSNR from these papers should not go in the same column as ours: split, resolution, TTO or alignment differ, or are unknown.

### Gaps
- LGSBA: split and alignment unknown; the Table 3 row labels need a check in the PDF.
- Class (a) search was limited to web search plus the papers it returned. arXiv has no full-text search, so a noise ablation hidden in a supplement could be missed.
- **Searches run for class (a)** (paraphrased): 3DGS with "pose noise" on fr1/desk and PSNR; NeRF or RGB-D bundle adjustment with perturbed poses on fr3/office; GSplatLoc with TUM pose perturbation; simulated odometry drift with 3DGS on TUM; SLAM perturbation benchmarks; implicit surface with noisy poses on freiburg1_desk; perturbed or corrupted given poses with ATE and PSNR; colour map optimisation with pose noise on fr3; MBA-SLAM, I2-SLAM and Deblur-SLAM with given trajectories; ScanNet, Replica and 7-Scenes per-frame noise in deg and cm; convergence basin on TUM; synthetic drift or noisy odometry with 3DGS and pose graph; neural SDF "TUM RGB-D" with "pose noise"; ORB-SLAM3 poses against coupled 3DGS (two variants).
- One of these searches returned a public GitHub repository that appears to be this project's own. It was excluded as a source.

---

## 1. Which candidates accept an arbitrary noisy pose per frame, and how does the code do it?

### Takeaway
Four public code bases take given per-frame poses and refine them, and are realistic to adapt: **3R-GS**, **Look Gauss, No Pose (noposegs)**, **gsplat simple_trainer** and **BAD-Gaussians**. noposegs is the only one with a TUM RGB-D reader. Many other relevant papers have no usable code.

### Cited Findings

**3R-GS** (official code: [zsh523/3rgs](https://github.com/zsh523/3rgs), linked from the [project page](https://zsh523.github.io/3R-GS); earlier searches missed it)
- Poses are read from plain files: `mast3r/camera_poses.npy` and `camera_intrinsics.npy`, plus `pointcloud.ply`. MASt3R itself is not part of the code, so any pose array can be supplied. [P] — [mast3r.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/datasets/mast3r.py)
- The loader also needs `pose_gt_train.npy`, `pose_gt_test.npy`, split lists, a COLMAP `sparse` folder for intrinsics, and at least 150,000 points (sampled without replacement). For non-DTU scenes the point positions are then replaced by random N(0, 1.5) values. [P] — [mast3r.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/datasets/mast3r.py)
- The epipolar loss needs correspondence files (`corr_i.npy`, `corr_j.npy`, `ei.npy`, `ej.npy`, weights, masks, depth maps) indexed on a 512-pixel-wide grid. It is active only for the first 3,000 steps. [P] — [mast3r.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/datasets/mast3r.py); [trainer.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/trainer.py)
- Pose model: a shared MLP on per-camera embeddings (lr 15e-5) or free per-camera deltas (lr 1e-5). A `pose_noise` option exists. [P] — [trainer.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/trainer.py)
- An unofficial MIT-licensed fork advertises input of arbitrary poses and matches (README read, code not reviewed). [P] — [565353780/3r-gs](https://github.com/565353780/3r-gs)

**Look Gauss, No Pose** (official code: [Schmiddo/noposegs](https://github.com/Schmiddo/noposegs), IROS 2024)
- Each camera stores a reference pose and a separate working pose with a 6-vector delta (lietorch SE3, Adam, retraction after each step). Noise is applied to the working pose only. [P] — [cameras.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/scene/cameras.py); [scene/__init__.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/scene/__init__.py)
- **It has a `TUMReader`** with fr1, fr2 and fr3 intrinsics that reads `rgb.txt` and `groundtruth.txt` and holds out every n-th frame. [P] — [dataset_readers.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/scene/dataset_readers.py)
- Given noisy poses are not a command-line input. They must be written into the working pose, for example through the existing `Scene.load`, which copies stored poses into the cameras. [P for the function, I for its use] — [scene/__init__.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/scene/__init__.py)
- Losses are L1, SSIM, opacity and anisotropy. Depth is used only to initialise points (monocular DPT). [P] — [train_nopose.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/train_nopose.py); [paper](https://arxiv.org/html/2410.08743v1)
- `train.py` has a `coarse_to_fine` switch that starts at low resolution and doubles it every 1,000 steps. This is the nearest thing to BARF-style coarse-to-fine for 3DGS found in public code. [P] — [train.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/train.py)

**gsplat simple_trainer**
- `--pose_opt` (per-camera delta, Adam 1e-5) and `--pose_noise` (fixed noise on training cameras) are in v1.4.0; see the earlier note A_joint_optimization.md, section 6. [P, earlier] — [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)

**BAD-Gaussians** (official code: [WU-CVGL/BAD-Gaussians](https://github.com/WU-CVGL/BAD-Gaussians), ECCV 2024)
- Nerfstudio plug-in. Takes dataparser poses and right-multiplies a learned SE(3) trajectory per image (2 knots linear, 4 knots cubic) to model blur. Both regularisation weights are 0 and the loss hook is empty, so nothing ties poses to the input. [P] — [bad_camera_optimizer.py](https://raw.githubusercontent.com/WU-CVGL/BAD-Gaussians/main/bad_gaussians/bad_camera_optimizer.py)

**GS on the Move** (official code: [SpectacularAI/3dgs-deblur](https://github.com/SpectacularAI/3dgs-deblur))
- Pose refinement is Nerfstudio's SO3xR3 optimiser in a fork, which we already have. [P] — [train.py](https://raw.githubusercontent.com/SpectacularAI/3dgs-deblur/main/train.py)
- **Bug in its pose-noise data:** the line `pose[:3, 3] + rand3() * pos_noise_scale` discards its result, so the synthetic "pose noise" sets contain rotation noise only. [P] — [process_synthetic_inputs.py](https://raw.githubusercontent.com/SpectacularAI/3dgs-deblur/main/process_synthetic_inputs.py)

**Need COLMAP or estimate poses themselves**
- Hybrid bundle-adjusting 3D Gaussians: code public, COLMAP input. [P] — [Bistu3DV/hybridBA](https://github.com/Bistu3DV/hybridBA)
- LGSBA: ORB-SLAM3, ROS Noetic and MonoGS stack. [P] — [worse-pose-but-better-3DGS](https://github.com/wla-98/worse-pose-but-better-3DGS)
- GloSplat: runs its own global SfM; "The full codebase will be open-sourced upon acceptance." [P-x] — [GloSplat](https://arxiv.org/html/2603.04847)
- CF-3DGS, TrackGS and InstantSplat are pose-free; see the earlier notes.

**No usable code found**

| Method | State of the repository | Source |
|---|---|---|
| Constrained optimisation (ICCV 2025) | Dataset only; code withheld "Due to ongoing patent processing" | [repo](https://github.com/eldentse/contrained-optimization-3dgs) [P] |
| Energy-GS (CVPR 2026) | README and licence only | [SkylerGao/ENGS](https://github.com/SkylerGao/ENGS) [P] |
| JOGS | README and licence only | [repo](https://github.com/Alen-2022/JOGS-Joint-Optimization-of-Pose-Estimation-and-3D-Gaussian-Splatting) [P] |
| TrackGS | Project web page only | [repo](https://github.com/shidongbo97/TrackGS) [P] |
| SC-OmniGS | Web page only; 360-degree cameras | [repo](https://github.com/chenyingshu/sc-omnigs) [P] |
| PN-3DGS | "Code coming soon." | [repo](https://github.com/JFcy/PN-3DGS) [P] |
| Robust GS (Darmon et al.) | No link or release statement in the paper | [paper](https://arxiv.org/html/2404.04211) [P-x] |
| Self-Calibrating GS | No repository link found in a search | [paper](https://arxiv.org/html/2502.09563v2) [S] |

### Inferences
- 3R-GS can be fed our noisy poses without running MASt3R if we write the expected files. Its epipolar term then needs our SIFT matches converted to its 512-grid format, or MASt3R matches.
- Drift: all four usable methods refine per-camera poses with a local photometric loss, and 3R-GS adds epipolar pairs. None contains loop closure or a drift model.

### Gaps
- No public port of CamP preconditioning to 3DGS surfaced. This was not searched exhaustively: part of the GitHub queries hit the rate limit.
- Deblur-GS was not checked in code.

---

## 2. Which perturbation did each paper test, and how much did it recover?

### Takeaway
None of the runnable candidates was tested on TUM with injected noise. The two informative results are Look Gauss on Replica (about our L5, section 0.5) and Energy-GS, where 3R-GS and plain 3DGS pose optimisation diverge from large noise.

### Cited Findings

| Method | Perturbation | Outcome | TUM? | Depth |
|---|---|---|---|---|
| Look Gauss, No Pose | Replica, std 0.05 tangent space per frame | 34.34 dB, ATE 0.051 (section 0.5) | reader in code, not in paper | initialisation only |
| 3R-GS | none injected; MASt3R-SfM poses | see earlier notes | no | no depth loss on poses |
| gsplat simple_trainer | `pose_noise` option, no published table | none | no | optional |
| BAD-Gaussians | none found in the README or code read | not established | not established | no |
| Energy-GS | "inaccurate" poses, magnitude not given in the summary read | see below | no | RGB only |
| Hybrid BA | "imperfect" poses, no magnitude; no pose errors | T&T 25.17 dB against 24.92 for Scaffold-GS | no | no |
| Robust GS | none injected; COLMAP errors | see earlier notes | no | no |

- Sources: [Look Gauss](https://arxiv.org/html/2410.08743v1); [3rgs](https://github.com/zsh523/3rgs); [BAD-Gaussians](https://github.com/WU-CVGL/BAD-Gaussians); [Hybrid BA](https://arxiv.org/html/2410.13280v1); [Robust GS](https://arxiv.org/html/2404.04211)
- **Energy-GS comparison [S]:** lego PSNR for BARF / 3R-GS / 3DGS with pose optimisation / Energy-GS is 26.92 / 12.48 / 10.76 / 30.35 dB. On hotdog, rotation error is 0.653 / 105.194 / 5.875 / 0.054 deg. On the real garden scene 3R-GS leads (25.23 against 22.16 dB). — [paper notes page](https://en.papernotes.org/CVPR2026/3d_vision/energy-gs_image_energy-guided_pose_alignment_gaussian_splatting_with_redesigned_/); paper: [CVF](https://openaccess.thecvf.com/content/CVPR2026/html/Gao_Energy-GS_Image_Energy-guided_Pose_Alignment_Gaussian_Splatting_with_redesigned_pose_CVPR_2026_paper.html)
- Noise levels and recoveries of CamP, Self-Calibrating GS, SC-OmniGS and "Rethinking" are in the earlier notes and are not repeated.

### Inferences
- Expect plain photometric baselines, including 3R-GS, to correct L3 and perhaps L4, and to fail or drift at L5. This rests on Energy-GS [S] and the earlier notes, not on a TUM test.

### Gaps
- The Energy-GS paper itself could not be fetched (HTTP 403), so its noise magnitude and protocol are unverified.

---

## 3. Code state, licence and installation risk on the RTX 5070 Ti laptop (Blackwell)

### Takeaway
gsplat-based code (gsplat simple_trainer, 3R-GS) carries the lowest risk. noposegs needs several CUDA extensions compiled. BAD-Gaussians needs a port to a current Nerfstudio. No VRAM figures were published for our image size.

### Cited Findings

| Code | Rasteriser | Stated environment | Last commit | Licence |
|---|---|---|---|---|
| [3rgs](https://github.com/zsh523/3rgs) | gsplat, pinned commit ec3e715 | Python 3.11, CUDA 12.1 | 2025-05-23 | no licence file in the repository |
| [noposegs](https://github.com/Schmiddo/noposegs) | own fork of diff-gaussian-rasterization, plus cudaops, lietorch, simple-knn | torch 2.2; "should work with all versions 11.8+" | 2024-11-06 | Inria non-commercial research |
| [BAD-Gaussians](https://github.com/WU-CVGL/BAD-Gaussians) | gsplat through Nerfstudio | Nerfstudio 1.0.3, torch 2.1.2, CUDA 11.8 | 2025-04-27 (last push) | Apache-2.0 |
| [3dgs-deblur](https://github.com/SpectacularAI/3dgs-deblur) | forks of Nerfstudio and gsplat | at least 8 GB VRAM | 2024-10-22 | Apache-2.0 |
| [hybridBA](https://github.com/Bistu3DV/hybridBA) | custom CUDA | Ubuntu 18.04, CUDA 11.6 | 2024-11-14 | not checked |
| [LGSBA](https://github.com/wla-98/worse-pose-but-better-3DGS) | MonoGS-style | WSL2 Ubuntu 20.04, ROS Noetic, CUDA 11.8 | 2025-01-09 | LICENSE.md present, not read |

- Look Gauss reports "around 30 minutes on a single RTX 3090". [P-x] — [paper](https://arxiv.org/html/2410.08743v1)

### Inferences
- The pinned torch versions (2.1, 2.2) predate Blackwell support, so every pin must be raised and the extensions rebuilt. The Python code itself should need few changes for 3rgs.
- 12 GB should be enough for about 200 images at 640 x 480. noposegs also caps the map at 256,000 Gaussians in its scripts. Not measured.

### Gaps
- No report was found of 3rgs or noposegs running on CUDA 12.8 or later.

---

## 4. Does the paper score with test-time pose optimisation or Sim(3) alignment?

### Takeaway
Yes for every candidate where the protocol was found. Each must be re-scored with our own evaluator; its published PSNR cannot be used beside ours.

### Cited Findings
- **3R-GS code:** aligns test cameras to the training trajectory with a scaled Umeyama fit, then runs 100 Adam steps of pose optimisation per test image before scoring. [P] — [trainer.py](https://raw.githubusercontent.com/zsh523/3rgs/main/src/trainer.py)
- **noposegs code:** `render.py` defaults to no alignment and 0 TTO steps. The paper scripts switch on alignment and 200 steps. **Our protocol is therefore the default of the code.** [P] — [render.py](https://raw.githubusercontent.com/Schmiddo/noposegs/main/render.py); [run script](https://raw.githubusercontent.com/Schmiddo/noposegs/main/run/noposegs.sh)
- **Robust GS:** 1,000 steps on pose offsets and colour. [P-x] — [paper](https://arxiv.org/html/2404.04211)
- **Hybrid BA:** 200 iterations per loop with the model frozen. [P-x] — [paper](https://arxiv.org/html/2410.13280v1)
- **gsplat simple_trainer:** evaluation cameras are not adjusted (earlier note). [P, earlier] — [simple_trainer.py](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)

### Inferences
- For any baseline we run, exporting the corrected poses and then training and scoring them with our Splatfacto pipeline separates pose quality from differences between trainers.

### Gaps
- BAD-Gaussians' evaluation protocol was not read.

---

## 5. Verdict per candidate

### Takeaway
- **Quoting only:** no direct baseline exists. Use LGSBA and the MonoGS supplement in the text, labelled as class (b).
- **If one external method may be run:** 3R-GS is the most recognisable and lowest-risk choice. noposegs is the second choice and is closer to our noise and data.

### Cited Findings
Facts behind these verdicts are cited in sections 0 to 4. Effort figures are my estimates of a person's working time, not sourced.

| Candidate | Verdict | Effort [I] | Main reason |
|---|---|---|---|
| 3R-GS ([code](https://github.com/zsh523/3rgs)) | **Baseline with adaptation, first choice** | 1 to 2 days | Official, gsplat-based, reads any pose array. Needs input files, matches in its format, and TTO and Umeyama removed from scoring |
| Look Gauss, No Pose ([code](https://github.com/Schmiddo/noposegs)) | **Baseline with adaptation, second choice** | 2 to 3 days | Tested near our L5; TUM reader; our protocol is its default. Risk: compiling four CUDA extensions |
| gsplat simple_trainer `--pose_opt` ([code](https://raw.githubusercontent.com/nerfstudio-project/gsplat/v1.4.0/examples/simple_trainer.py)) | Direct, but weak as an external baseline | 0.5 day | Runs with our install; conceptually the same as our SO3xR3 arm |
| BAD-Gaussians ([code](https://github.com/WU-CVGL/BAD-Gaussians)) | With adaptation, only for the blur question | 1 to 2 days | Handles blur plus poses on fr1/desk, but has no anchor to the input frame |
| GS on the Move ([code](https://github.com/SpectacularAI/3dgs-deblur)) | Citation only | - | Same optimiser as ours |
| LGSBA ([paper](https://www.mdpi.com/1424-8220/25/13/4151)) | Citation, **class (b) numbers** | - | Both our sequences; pose error rises while PSNR rises |
| MonoGS supplement ([paper](https://arxiv.org/html/2312.06741)) | Citation, **class (b) numbers** | - | ORB-SLAM poses plus offline 3DGS as a reference pipeline |
| Hybrid BA, GloSplat, TrackGS, CF-3DGS, InstantSplat | Citation only | - | COLMAP or pose-free input |
| Constrained optimisation, Energy-GS, JOGS, PN-3DGS, Robust GS, Self-Calibrating GS, SC-OmniGS | Citation only | - | No usable code |
| GeoTrust-GS | Do not use | - | No paper; anchors come from the clean COLMAP model |

### Inferences
- **On the current problem (Method A at a changed learning rate is weaker than default Splatfacto):** no quoted number can replace that baseline. The default-setting run is itself the fair internal reference and should be reported, because a reader will ask for it.
- A defensible structure without new training: (1) frozen poses and default Splatfacto pose optimisation as the 3DGS baselines, wherever those runs exist; (2) ORB-SLAM3 as an external reference that ignores the input poses; (3) LGSBA and MonoGS cited in the text, to show that photometric refinement can raise PSNR while pose error grows and that ORB-SLAM poses with offline 3DGS are an accepted reference.

### Gaps
- Effort and VRAM are unverified until an install is attempted.
