# A — Robot-mounted RGB-D datasets as a generalisation check for WP4 (TUM fr2/pioneer, OpenLORIS-Scene, alternatives)

Conventions:
- Plain bullets with a link are facts from a fetched page or a file I read. **(snippet)** marks something seen only in a search-result excerpt. **[derived]** marks my arithmetic on cited numbers, or the output of my script over a public file. **(subagent)** marks a result that a helper agent reported with the URL given and that I did not re-check. **Inference:** marks my own reasoning.
- No dataset was downloaded. I got archive sizes from HTTP `HEAD` requests (2026-12-21). The OpenLORIS ground-truth text files that ship in the MIT-licensed tools repo (`openloris-scene-tools/benchmark/data/gt_<scene>_1.txt`, 0.5–8.6 MB) were streamed through a statistics script and not saved. The script is `F:\Temp\claude\s\844278073277\scratchpad\robot_ds\scripts\gt_stats.py`.
- "Project" means the WP1–WP4 TUM tooling (`tum_lib.py`, `s03_10_prepare_scene.py`, `v2_common.py` in `experiments/wp4-v3-direct/code/wp4v3_bundle_20261216d/wp2gen/`).

---

## 0. Bottom line

- **Cheapest robot check: TUM fr2/pioneer_slam3**, with fr2/pioneer_slam as the second sequence.
  - The layout, timestamps, depth format and ground-truth convention are the same as fr1/fr3.
  - The only new pieces are the fr2 intrinsics and distortion (reuse the existing fr1/desk undistortion path) and the frame-gate constants.
  - The archive is 1.44 GB.
  - Ground truth covers about 94% of the sequence duration.
  - The scene is hard for rendering: low texture, distant walls with no depth, and dropped frames (about 19–23 Hz instead of 30 Hz).
- **Most realistic robot data, with odometry as plain text: OpenLORIS-Scene `office1-*`.**
  - It is the only OpenLORIS scene with motion-capture ground truth: 240 Hz, 6-DoF, with gaps of at most 0.28 s.
  - Wheel odometry comes as `odom.txt`.
  - Costs:
    - a 10.6 GB tar;
    - a new reader (`color.txt` and `aligned_depth.txt`, depth ×1000, 848×480);
    - a base_link → camera extrinsic;
    - very short sequences (12–53 s);
    - a CC BY-ND 4.0 licence.
- Nobody has published per-sequence 3DGS or NeRF PSNR on the pioneer sequences. On OpenLORIS office, published 3DGS-SLAM PSNRs do not state their view or pose protocol. **Our numbers will not be comparable to the literature, so compare only against our own clean baseline on the same sequence.**

---

## 1. TUM RGB-D fr2/pioneer_* (Robot SLAM category)

### 1.1 Per-sequence facts

| | pioneer_360 | pioneer_slam | pioneer_slam2 | pioneer_slam3 | fr1/desk (ours) | fr3/long_office (ours) |
|---|---|---|---|---|---|---|
| Duration (s) | 72.75 | 155.72 | 115.63 | 111.91 | 23.40 | 87.09 |
| Duration with ground truth (s) | 72.00 | 145.86 | 109.49 | 105.04 | 23.35 | 87.10 |
| GT share of duration [derived] | 99.0 % | 93.7 % | 94.7 % | 93.9 % | 99.8 % | 100 % |
| GT trajectory length (m) | 16.118 | 40.380 | 21.735 | 18.135 | 9.263 | 21.455 |
| Avg. translational velocity (m/s) | 0.225 | 0.261 | 0.190 | 0.164 | 0.413 | 0.249 |
| Avg. angular velocity (deg/s) | 12.053 | 13.379 | 12.209 | 12.339 | 23.327 | 10.188 |
| Trajectory dimensions (m) | 4.24×4.38×0.06 | 5.50×5.94×0.07 | 4.98×5.34×0.07 | 5.29×5.25×0.07 | 2.42×1.34×0.66 | 5.12×4.89×0.54 |
| Images (Dou et al. 2024, Table 2) | not listed | 2921 | 2113 | 2544 | | |
| Effective image rate [derived] | – | 18.8 Hz | 18.3 Hz | 22.7 Hz | | |
| tgz bytes (`HEAD`) | 660,816,325 | 1,626,343,043 | 1,183,281,970 | 1,438,276,880 | 344,011,403 | 1,483,556,251 |
| bag bytes (`HEAD`) | 786,678,766 | 1,954,156,042 | 1,424,921,321 | 1,723,114,858 | | |

Sources:
- Durations, GT length, velocities and dimensions: [TUM download page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/download).
- Image counts: [Dou et al., Sensors 24(3):835, Table 2 "Amount of Images"](https://www.mdpi.com/1424-8220/24/3/835). The fetched table was flattened, so the column mapping is the fetch tool's inference. I found no published count for pioneer_360; at the 18–23 Hz rate of the other three it would be about 1,330–1,650 images [derived estimate].
- fr1/fr3 archive bytes: the project's frozen constants.
- The summary table on the download page (0.73/1.82/1.33/1.60 "GB") gives the *bag* sizes in GiB [derived from the `HEAD` bytes]. All four tgz together are 4.91 GB [derived].

Descriptions on the download page:
- All four: "This sequence was recorded from a Kinect mounted on top of a Pioneer robot."
- pioneer_360: "joysticked on the spot for a (more than) 360-degree turn". The paper says instead "we drove the robot in a loop around the center of the (mostly) empty hall".
- pioneer_slam: "joysticked through a maze of tables, containers and other walls, so that several loops have been closed for map building".
- pioneer_slam2 and pioneer_slam3: "joysticked through a large hall".

### 1.2 Platform, sensor, ground truth

Platform ([Sturm et al. IROS 2012](https://cvg.cit.tum.de/_media/spezial/bib/sturm12iros.pdf); text extracted from the PDF):
- "a Kinect that was mounted on an ActivMedia Pioneer 3 robot".
- "We aligned the Kinect horizontally, looking forward into the driving direction of the robot, so that the horizon was roughly located in the center of the image."
- "the motion of the Kinect is not strictly restricted to a plane because occasional tremors (as a result of bumps and wires on the floor) deflected the orientation of the Kinect."
- "we joysticked the robot manually through the scene."
- fr2 is "a large industrial hall", 10×12 m², recorded with a different Kinect from fr1.
- The search-and-rescue set-up has "several office containers, boxes, and other feature-poor objects". It is shared by pioneer_slam, pioneer_slam2 and pioneer_slam3.

Sensor (same paper, and the [TUM main page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset)):
- Kinect v1 at 640×480 and 30 Hz.
- Depth is registered to colour by the OpenNI driver using the factory calibration.
- "the Kinect uses a rolling shutter for the color camera"; it "automatically chooses the exposure time".
- Depth noise is "around 1 cm until 2 m distance and around 5 cm in 4 m distance".

Motion capture:
- MotionAnalysis, "eight Raptor-E cameras" (1280×1024, up to 300 Hz). Ground truth is published at 100 Hz (TUM main page).
- Calibration check: the length of a 2 m stick had a standard deviation of 1.96 mm "over the entire motion capture area of 7 × 7" m.

Accuracy statements (Sturm 2012, §VI):
- The point-model error is 0.60 mm (fr1) and 0.86 mm (fr2), hence "we expect an error in the estimated orientations of around 0.34 deg and 0.49 deg, respectively".
- The checkerboard-corner error is 3.25 mm (fr1 Kinect) and 4.03 mm (fr2 Kinect).
- Overall: "relative error on a frame-to-frame basis in the ground truth data is lower than 1 mm and 0.5 deg … absolute error over the whole motion capture area is lower than 10 mm and 0.5 deg".
- Warning: "the pose estimates of the motion capture system cannot directly be used to generate (or evaluate) highly accurate 3D models of the scene" (30 mm / 43 mm error at 5 m).

Format ([file_formats page](https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats)):
- Identical to fr1/fr3: `timestamp tx ty tz qx qy qz qw`, the "optical center of the color camera with respect to the world origin".
- Depth: 16-bit PNG "scaled by a factor of 5000", "pre-registered using the OpenNI driver".
- fr2 RGB intrinsics: fx 520.9, fy 521.0, cx 325.1, cy 249.7, d = (0.2312, −0.7849, −0.0033, −0.0001, 0.9172).
- Only "the Freiburg 3 sequences have already been undistorted". TUM recommends ROS default intrinsics "without undistortion, as undistortion of the pre-registered depth images is not trivial".

Time synchronisation (Sturm 2012):
- Motion capture was "approximately 20 ms earlier than the color images", and this was corrected in the dataset.
- Depth arrives about 20 ms later than colour, and those timestamps were left unmodified, so use association.

**Depth-scale ambiguity for fr2.**
- TUM lists ds = 1.031 for fr2 and says "We already pre-scaled the depth images of all sequences accordingly, so that no action on your side is necessary."
- Yet ORB-SLAM2's `TUM2.yaml` uses `DepthMapFactor: 5208.0`, while `TUM1.yaml` and `TUM3.yaml` use 5000.0 ([raw config](https://raw.githubusercontent.com/raulmur/ORB_SLAM2/master/Examples/RGB-D/TUM2.yaml)). That is 4.2% different [derived].
- On fr2_desk, ORB-SLAM3's ATE is 0.019 m with 5208 and 0.092 m with 5000 ([arXiv 2611.16472](https://arxiv.org/html/2611.16472v1)).

### 1.3 Ground-truth coverage

- fr2 sequences can have large gaps. fr2/desk has a duration of 99.36 s but only 69.15 s "with ground-truth" (download page). Its ground truth "covers 2174 of its 2893 frames" under 20 ms association ([arXiv 2611.16472](https://arxiv.org/html/2611.16472v1)).
  - **Inference:** "Duration with ground-truth" behaves like covered time rather than span, so the pioneer sequences have ground truth for 93.7–99.0% of their duration. Whether the missing 0.75–9.86 s sit at the start and end or in the middle cannot be told without the file.
- The pioneer trajectories span at most 5.50×5.94 m, inside the 7×7 m calibrated area [derived]. The documented "left the motion capture area" problem applies to fr2/large_*, not to pioneer: "ground truth pose information only exists in the beginning and in the end" (Sturm 2012).
- Fontana et al. "had to discard some sequences because the complete ground truth was not available" and kept fr3/long_office_household, fr2/pioneer_slam and fr2/pioneer_slam3 ([arXiv 2003.12841](https://arxiv.org/pdf/2003.12841), §4.4). This is weak evidence that slam and slam3 are usable; the paper does not say which sequences were discarded.
- Dropped frames:
  - The effective image rate is 18.3–22.7 Hz [derived from Dou et al.].
  - RGBDTAM: "For the first 9 sequences there were missing frames that led to tracking failure". That these 9 include the four pioneer sequences is the subagent's inference from table order (subagent; [arXiv 1703.00754](https://arxiv.org/abs/1703.00754)).
  - Endres et al.: "short periods of sensor outage" (subagent; [T-RO 2014](https://cvg.cit.tum.de/_media/spezial/bib/endres2013tro.pdf)).

### 1.4 Known difficulties and SLAM accuracy

Stated reasons:
- "Due to the large dimensions of the hall, the Kinect could not observe the depth of the distant walls for parts of the sequence" and "highly challenging for methods that rely on distinctive keypoints" (Sturm 2012).
- "4 sequences recorded in an indoor garage with a low texture environment"; "All of the methods showed low accuracy - frequently losing tracks and incorrectly re-localizing" ([Merzlyakov & Macenski 2021](https://ar5iv.labs.arxiv.org/html/2107.07589)).

ATE RMSE (m):

| Method (source) | 360 | slam | slam2 | slam3 |
|---|---|---|---|---|
| ORB-SLAM3 RGB-D, mean of 10 live runs (Merzlyakov & Macenski, Table IV) | 1.059 | 2.118 | 1.709 | 1.992 |
| OpenVSLAM RGB-D (same) | 0.048 | 0.188 | 1.224 | 0.106 |
| RTAB-Map RGB-D (same) | 0.038 | 0.351 | 0.044 | 0.716 |
| ElasticFusion, RGBDTAM (RKD-SLAM and RGBDTAM tables) | fail | fail | fail | fail (subagent) |
| Wheel odometry only, average pose error ([LOSS-SLAM, Table III](https://arxiv.org/html/2404.04377)) | – | 0.202 | 0.341 | – |

Other reports: ORB-SLAM3 on slam3 is 0.0290 m in [PLoS One 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12431212/) (subagent), and 40.57 cm monocular in Dou et al. (subagent). **Inference:** the same method's numbers differ by up to two orders of magnitude between papers, so pioneer SLAM numbers from the literature are not usable as references.

### 1.5 Robot odometry

- Download page, for each pioneer sequence: "The bag files contain additionally the laser scan and the odometry data of the robot."
- **Inference:** the odometry is not in the tgz. The paper lists the tgz contents as `rgb/`, `depth/`, `rgb.txt`, `depth.txt`, the accelerometer file and `groundtruth.txt`. I could not verify the topic names: the file_formats page lists only the camera topics, `/imu` and `/tf`.
- Using odometry therefore needs the bag (1.72 GB for slam3) and a bag reader.
- It has been used: LOSS-SLAM uses "the provided wheel odometry". Endres et al. note "the sequences contain wheel odometry and the motion is roughly restricted to a plane" (subagent).

---

## 2. OpenLORIS-Scene ([paper, ICRA 2020](https://ar5iv.labs.arxiv.org/html/1911.05603); [website](https://lifelong-robotic-vision.github.io/dataset/scene.html); [download index](https://raw.githubusercontent.com/lifelong-robotic-vision/OpenLORIS-Scene/master/download.md); [tools, MIT](https://github.com/lifelong-robotic-vision/openloris-scene-tools))

### 2.1 Facts

Robots:
- A "customized Segway Deliverybot S1" for every scene except market, and a "Gaussian Scrubber 75" for market.
- Sensors are "front-facing, at the height of about one meter". The robot moves "at human walking speed or slower".

Sensors:
- D435i colour, depth and depth aligned to colour, all 848×480 at 30 FPS. D435i accelerometer at 250 Hz, gyroscope at 400 Hz.
- T265 fisheye cameras at 848×800, 30 FPS.
- Wheel odometry at 20 Hz (40 Hz for market).
- Hokuyo laser at 40 Hz; the laser is not in the packages.

Sequences:
- "There are 22 sequences in total. The accumulated length of the data is 2244 seconds."
- Office: 7 sequences, 225 s. Corridor: 5, 679 s. Home: 5, 438 s. Cafe: 2, 147 s. Market: 3, 755 s.

Ground truth:
- Office: "OptiTrack … an MCS which wholly covers all the sequences", "in a rate of 240 Hz, with outliers removed".
- Corridor and cafe: "a variant of hector_mapping".
- Home and market: "laser-based SLAM system combined with multi-sensor fusion".
- Laser ground truth compared with mocap "gives an ATE of 3 cm".

Synchronisation:
- Streams from the same RealSense are hardware-synchronised.
- Other streams are synchronised in software; "the standard deviation of offsets ranges from 1.7 ms (MCS to T265) to 7.4 ms (odometry to T265)".
- Random biases were added to all timestamps.

Office content:
- office-1: a U-shaped route.
- office-2: unchanged scene, route reversed.
- office-3: a turn-around.
- office-4 and office-5: "the illumination is different".
- office-6: object changes.
- office-7: persons.

Package format (from `extract_data_from_bag.py` and `fix_packages.py` in the tools repo):
- Per sequence: `color/`, `depth/` and `aligned_depth/` PNG folders, with `color.txt`, `depth.txt` and `aligned_depth.txt` lists (`<ts> color/<ts>.png`).
- `groundtruth.txt` (`#Time px py pz qx qy qz qw`) and `odom.txt` (pose and twist).
- `d400_accelerometer.txt`, `d400_gyroscope.txt` and `sensors.yaml` (intrinsics and extrinsics; I did not read the values).
- Depth is "scaled by a factor of 1000".
- Known fixes: odometry twist, IMU info, and the first ground-truth points of home1-1. One depth frame is missing in office1-6.

Ground-truth frame:
- The benchmark files say `frame: base_link`.
- The tools give the base_link → `d400_color` transform: t = (0.2265, −0.0511, 0.916) m, q = (−0.4968, 0.4999, −0.4951, 0.5082) (`openloris_tf_data.py`). The same transform is used for office, corridor, cafe and home.
- **Inference:** the quaternion is the standard body → optical rotation, so `d400_color` is the optical frame, about 0.92 m above the base.

Licence and download:
- Licence: "CC BY-ND 4.0 … you can do anything with the data, even for commercial purposes, except distributing derivative datasets".
- Download from Hugging Face or Baidu; the Google Drive links have been dead since December 2025.
- Hugging Face sizes: `office1-1_7-package.tar` 10,618,337,280 B (all 7 office sequences in one tar); cafe 7.47 GB; home 18.97 GB; corridor 13.85 + 19.70 GB; market 41.53 GB; `groundtruth.zip` 11,076,559 B.

### 2.2 Ground-truth statistics [derived, my script over `gt_<scene>_1.txt`]

| office | 1-1 | 1-2 | 1-3 | 1-4 | 1-5 | 1-6 | 1-7 |
|---|---|---|---|---|---|---|---|
| Span (s) | 27.00 | 30.00 | 12.00 | 29.00 | 53.00 | 36.00 | 38.00 |
| Path (m) / mean speed (m/s) | 5.26 / 0.195 | 5.80 / 0.193 | 0.41 / 0.034 | 6.05 / 0.209 | 10.51 / 0.198 | 5.34 / 0.148 | 6.00 / 0.158 |
| Gaps > 50 ms (count, total, max) | 0 | 10, 1.13 s, 0.271 s | 0 | 1, 0.22 s | 3, 0.48 s, 0.283 s | 0 | 0 |
| z std (mm) / tilt mean, p99 (deg) | 4.6 / 1.06, 1.60 | 4.3 / 0.98, 1.82 | 0.9 / 1.25, 1.58 | 3.3 / 1.01, 1.63 | 2.8 / 1.11, 1.51 | 3.6 / 0.97, 1.97 | 5.0 / 0.82, 1.50 |

- The office ground truth is 240 Hz and 6-DoF. The spans add up to 225 s, matching the index. At 30 FPS the sequences hold about 360–1590 frames, 6750 in total [derived].
- Cafe and home ground truth is planar: z and tilt are exactly constant, so it is x, y, yaw only.
  - Cafe is 40 Hz.
  - Home is irregular, with median spacing of 10–24 Hz and gaps up to 0.35 s.
- Corridor ground truth is also planar, with a constant 0.30° tilt (re-aligned into the mocap frame). It is 40 Hz, at 0.8–1.2 m/s, over 62–221 m paths.
- **Inference:** only office is usable for rendering at ground-truth poses. Elsewhere the ground truth has no roll, pitch or height, and its ATE is about 3 cm.

### 2.3 Published results on OpenLORIS

- [BDGS-SLAM (Sensors 2025), Table 5](https://pmc.ncbi.nlm.nih.gov/articles/PMC12610981/), office1-1 to 1-7, averages (ATE / PSNR):
  - SplaTAM 0.115 / 22.14; Photo-SLAM 0.099 / 23.21; DG-SLAM 0.087 / 23.40; BDGS 0.075 / 25.22.
  - BDGS per sequence: 24.58–25.72 dB.
  - The PSNR reference is "proxy GT" from inpainting. Which frames are rendered and which poses are used is not described.
- CR-GS SLAM ([arXiv 2612.06255](https://arxiv.org/html/2612.06255)) reports PSNR 23.84 / 27.83 / 22.51 on corridor1-2 / 1-3 / 1-4. Its protocol is only "averaged over the full sequence" (subagent).
- Wheel odometry ATE on office:
  - Wheel odometry alone: 0.040 (1-1), 0.043 (1-3), 0.090 (1-5), 0.072 (1-7) m.
  - RVWO (stereo + wheels, SE(2)): 0.020 / 0.022 / 0.081 / 0.022 m.
  - Source: [RVWO, IROS 2023, Table II](https://hellovuong.github.io/portfolio/rvwo_paper.pdf) (subagent).
- OpenLORIS odometry has a quirk: DRE-SLAM could not run because the "wheel encoder data is in an inappropriate data format" ([arXiv 2108.01654](https://arxiv.org/abs/2108.01654), subagent).

---

## 3. Other candidates (short)

| Dataset | Robot? | GT and coverage | Format and cost | Verdict |
|---|---|---|---|---|
| [ETH3D SLAM](https://www.eth3d.net/slam_documentation) | No: "A custom camera rig" with global shutter and synchronised cameras | Vicon (some sequences use SfM); `groundtruth.txt` "for training datasets" only | TUM-like (`rgb.txt`, `depth.txt`, `associated.txt`, `calibration.txt`), depth /5000, "All images are undistorted", about 27.1 Hz | Best GT and format, but handheld: a non-robot fallback |
| [Bonn RGB-D Dynamic](https://www.ipb.uni-bonn.de/data/rgbd-dynamic-dataset/index.html) | Not stated (handheld per its paper, not checked) | OptiTrack Prime 13; GT needs the conversion T_g = T_ROS⁻¹ T_0 T_ROS T_m | "same format as the TUM RGB-D Dataset"; 24 dynamic + 2 static sequences | People and balloons break static mapping. No. |
| [ICL-NUIM](https://www.doc.ic.ac.uk/~ahanda/VaFRIC/iclnuim.html) | No: synthetic, "handheld trajectories" | Perfect | TUM-compatible PNGs, 882–1510 frames, CC BY 3.0 | Synthetic. No. |
| [ScanNet++](https://scannetpp.mlsg.cit.tum.de/scannetpp/) | No | Laser scan plus registered DSLR; no mocap | Application and token | No. |
| M3DGR indoor (subagent; [repo](https://github.com/sjtuyinjie/M3DGR)) | Differential-drive robot with wheel odometry at 20 Hz | OptiTrack "1mm, 360Hz"; per-frame coverage not stated | ROS1 bags 1.22–2.14 GB each; D435i aligned depth at 15 Hz, rolling-shutter RGB | Closest modern competitor, but needs bag extraction |
| LuViRA (subagent; [repo](https://github.com/ilaydayaman/LuViRA_Dataset)) | MiR200 robot, no wheel odometry | Qualisys < 0.5 mm, drops frames during occlusion | Aligned PNG plus `associations.txt`; CC BY 4.0; 4.2×2.5 m area, 20–50 s | Area too small |
| VCU-RVI robot-lab, PUC-USP, SLAM&Render (subagent) | Robot / robot / arm | mocap | Bags without licence / no download link found / TUM-style tabletop arm | No |

Robot datasets with only LiDAR-SLAM or position-only ground truth fail the every-frame-pose requirement (subagent): CID-SIMS, Ground-Challenge, Kimera-Multi, ROVER, GrandTour, MIT Stata. M2DGR has no depth topic, and Robot@Home has no ground-truth trajectory.

---

## 4. Published 3DGS / NeRF results on these sequences

- **Pioneer:** no per-sequence PSNR, SSIM or LPIPS was found in any NeRF or 3DGS paper (subagent).
  - The searches covered OpenAlex full-text matches for `pioneer_*`, and web queries combining 3DGS/NeRF with the sequence names.
  - Only [InRaST (arXiv 2612.10725, Nov 2026)](https://arxiv.org/abs/2612.10725) touches pioneer_360. Its appendix pools PSNR with other sequences and gives depth L1 "41.6 against 13.1 cm", using SLAM-estimated poses (subagent; the PDF is over 10 MB and I did not re-check it).
- **OpenLORIS:** see §2.3. Both 3DGS-SLAM papers score their own SLAM poses with an unstated view protocol.
- **Inference:** none of these numbers comes from our protocol (held-out frames rendered at mocap poses), so they cannot anchor our results.

---

## 5. What would have to change in the project's tooling

| Item | Current (fr3 / fr1) | fr2/pioneer_slam3 | OpenLORIS office1-x |
|---|---|---|---|
| Raw layout | `rgb/`, `depth/`, `rgb.txt`, `depth.txt`, `groundtruth.txt` | identical | `color/`, `aligned_depth/`, `color.txt`, `aligned_depth.txt`, `groundtruth.txt`: rename in `associate()` |
| Archive check (D01) | tgz bytes and duration constants per scene | 1,438,276,880 B; 111.91 s | 10,618,337,280 B scene tar, one `.7z` per sequence; durations 12–53 s |
| Image size and intrinsics | 640×480; fr3 without distortion; fr1 K, D → `undist_params()` → K′ (639×479) | fr2 K and D (§1.2) through the **existing fr1 undistortion path** (new FR2_K and FR2_D constants) | 848×480 (the "640×480" checks must change); K and D from `sensors.yaml` or camera_info (not checked) |
| Depth unit | ×5000 (`DEPTH_UNIT_SCALE_FACTOR` 2e-4) | ×5000 per TUM, but ORB-SLAM uses 5208: **check before freezing** | ×1000 (1e-3) |
| GT convention | colour optical centre in the mocap world; `pose_c2w` then GL_FLIP | identical | base_link: T_wc = T_wb · T_bc, with T_bc from `openloris_tf_data.py` (§2.1) |
| Association | 20 ms RGB↔depth and RGB↔GT, 100 Hz GT | unchanged; frames in GT gaps (about 6%) drop out automatically | 240 Hz GT, so the 20 ms rule works; frames in the ≤ 0.28 s gaps drop out |
| Frame budget | fr3: STEP 10 (2000–3009 associated → 200–300); fr1: STEP 2 (200–400) | about 2,390 associated expected → STEP 10 gives about 239 (2544 images × 93.9%) [derived] | 360–1590 frames per sequence: STEP 3–4, or concatenate office1-1 and 1-2 (same static scene, opposite route). **Inference:** they share one mocap world, because the benchmark's `evaluate.py` aligns the first sequence and applies that transform to the others. |
| Odometry (robot priors) | none | only in the `.bag` (1,723,114,858 B); topic names unverified | `odom.txt` at 20 Hz in the package |
| Licence | CC BY 4.0 | CC BY 4.0 | CC BY-ND 4.0: no redistribution of degraded derivatives |

**Inference:** pioneer needs one new `select_fr2()` modelled on `select_fr1()`, plus constants; I estimate under a day including the D01–D04 checks. OpenLORIS needs a reader, a pose transform and new resolution and depth constants; I estimate 2–3 days, mostly checks.

---

## 6. Inferences and risks

- **Ground-truth accuracy caps PSNR the same way on all TUM data.**
  - A 0.49° orientation error (fr2) is about 4.5 px at fx 521, and 0.34° (fr1) is about 3.1 px [derived].
  - This is an upper bound that applies equally to the fr1/fr3 data already in use. Constant offsets are absorbed by the map.
  - It is not a reason to prefer one dataset over the other, but it is a reason to report pioneer numbers only *relative to the pioneer clean baseline*.
- **Far field without depth (pioneer).**
  - With a forward-looking camera in a 10×12 m hall and a 5 m `DEPTH_MAX`, distant walls get no initial points.
  - Expect floaters and lower absolute PSNR.
  - Low texture also weakens any feature- or photometric-based pose correction that WP4 relies on (B3 refinement). That makes the pioneer data a harder stress test, which is useful, but plan for "the method does not help here" as a possible outcome.
- **Motion statistics for continuous-motion priors.**
  - pioneer_slam3 moves 5.5 mm and 0.41° per frame at the nominal 30 Hz, but 7.2 mm and 0.54° per *image* at the effective 22.7 Hz.
  - pioneer_slam moves 13.9 mm and 0.71° per image at 18.8 Hz [derived].
  - Images are irregularly spaced, so a motion prior must use timestamps, not frame indices.
  - Planarity:
    - pioneer trajectories have 6–7 cm height extent, and the paper notes tremor;
    - OpenLORIS office has a z standard deviation of 3–5 mm and tilt p99 ≤ 2.0° [derived].
  - An SE(2)-plus-small-tilt prior fits both datasets. A hard SE(2) constraint fits neither exactly.
- **Real drift instead of synthetic drift.**
  - Wheel odometry is a natural, realistic "degraded pose" source:
    - TUM, in the bag: 0.202 / 0.341 m average pose error on slam / slam2 (LOSS-SLAM);
    - OpenLORIS `odom.txt`: about 0.04–0.09 m ATE on office (RVWO, subagent).
  - It could complement the injected smooth scale and yaw drift.
- **Unverified items that a 1.44 GB download settles in under an hour:**
  - the exact pioneer image and association counts;
  - where the GT gaps are;
  - which depth factor (5000 or 5208) gives consistent cross-frame depth under the GT poses (D04 machinery);
  - the bag topic names for odometry.
  - For OpenLORIS, still unverified: the `sensors.yaml` intrinsics and distortion, D435i auto-exposure behaviour, and whether office1-1 to 1-6 contain any people.

---

## 7. Recommendation

1. **Use TUM fr2/pioneer_slam3 as the robot generalisation check, and add fr2/pioneer_slam if a second sequence is wanted.**
   - **Why slam3:**
     - least frame loss (22.7 Hz);
     - compact 5.29×5.25 m footprint with loops, so held-out views are well covered;
     - an expected ~239 selected frames at the existing STEP 10, inside the 200–300 gate;
     - kept in Fontana's "complete ground truth" selection;
     - 1.44 GB download.
   - **Why not the others as the main sequence:**
     - pioneer_360 is rotation-dominant in a "(mostly) empty hall" with distant walls beyond depth range.
     - pioneer_slam2 has the most frame loss (2113 images in 115.63 s) and would sit at the edge of the frame gate (about 200 selected).
   - **Order of work:**
     1. Download the tgz.
     2. Run the existing D01–D04 checks with the fr2 constants, including the 5000 vs 5208 depth-factor test.
     3. Then freeze and run the clean baseline plus the same degradation grid as fr3.
2. **Add OpenLORIS-Scene office only if robot priors with real odometry become part of WP4.**
   - Use office1-1 + 1-2 (static, opposite routes) as one map.
   - office1-4 and 1-5 give a *real* illumination-change test.
   - It gives modern sensors, 240 Hz 6-DoF mocap, `odom.txt` and a service-robot viewpoint.
   - It costs a 10.6 GB tar, a new reader and very short sequences. Do not use its corridor, home, cafe or market scenes for rendering evaluation, because their ground truth is planar LiDAR-SLAM.
3. **Not recommended unless both of the above fail:**
   - ETH3D SLAM: the best ground truth and format, but handheld. It is a fallback if the user only wants "another real dataset".
   - Bonn: dynamic scenes.
   - ICL-NUIM: synthetic.
   - ScanNet++: no mocap.
   - M3DGR, LuViRA and VCU-RVI: bag extraction, unverified coverage, or too small an area.
